//! RISC-V psABI prologue/epilogue save-restore millicode (`+save-restore`).
//!
//! These helpers match the LLVM `compiler-rt` / RISC-V psABI calling convention:
//! - `__riscv_save_N` is called with return address in `t0` (`jal t0, __riscv_save_N`),
//!   decrements `sp` by the 16-byte-aligned frame size, saves `ra` and `s0..=s{N-1}`,
//!   and returns via `jr t0`.
//! - `__riscv_restore_N` is tail-called (`tail __riscv_restore_N`), restores `ra` and
//!   `s0..=s{N-1}`, increments `sp`, and returns via `ret`.

#[cfg(all(target_arch = "riscv32", not(target_feature = "e")))]
core::arch::global_asm!(
    r#"
    .option push
    .option norelax

    .section .text.__riscv_save_0,"ax",@progbits
    .weak __riscv_save_3, __riscv_save_2, __riscv_save_1, __riscv_save_0
    .type __riscv_save_0, @function
    __riscv_save_3:
    __riscv_save_2:
    __riscv_save_1:
    __riscv_save_0:
        addi sp, sp, -16
        sw   ra, 12(sp)
        sw   s0, 8(sp)
        sw   s1, 4(sp)
        sw   s2, 0(sp)
        jr   t0
    .size __riscv_save_0, . - __riscv_save_0

    .section .text.__riscv_save_4,"ax",@progbits
    .weak __riscv_save_7, __riscv_save_6, __riscv_save_5, __riscv_save_4
    .type __riscv_save_4, @function
    __riscv_save_7:
    __riscv_save_6:
    __riscv_save_5:
    __riscv_save_4:
        addi sp, sp, -32
        sw   ra, 28(sp)
        sw   s0, 24(sp)
        sw   s1, 20(sp)
        sw   s2, 16(sp)
        sw   s3, 12(sp)
        sw   s4, 8(sp)
        sw   s5, 4(sp)
        sw   s6, 0(sp)
        jr   t0
    .size __riscv_save_4, . - __riscv_save_4

    .section .text.__riscv_save_8,"ax",@progbits
    .weak __riscv_save_11, __riscv_save_10, __riscv_save_9, __riscv_save_8
    .type __riscv_save_8, @function
    __riscv_save_11:
    __riscv_save_10:
    __riscv_save_9:
    __riscv_save_8:
        addi sp, sp, -48
        sw   ra, 44(sp)
        sw   s0, 40(sp)
        sw   s1, 36(sp)
        sw   s2, 32(sp)
        sw   s3, 28(sp)
        sw   s4, 24(sp)
        sw   s5, 20(sp)
        sw   s6, 16(sp)
        sw   s7, 12(sp)
        sw   s8, 8(sp)
        sw   s9, 4(sp)
        sw   s10, 0(sp)
        jr   t0
    .size __riscv_save_8, . - __riscv_save_8

    .section .text.__riscv_save_12,"ax",@progbits
    .weak __riscv_save_12
    .type __riscv_save_12, @function
    __riscv_save_12:
        addi sp, sp, -64
        sw   ra, 60(sp)
        sw   s0, 56(sp)
        sw   s1, 52(sp)
        sw   s2, 48(sp)
        sw   s3, 44(sp)
        sw   s4, 40(sp)
        sw   s5, 36(sp)
        sw   s6, 32(sp)
        sw   s7, 28(sp)
        sw   s8, 24(sp)
        sw   s9, 20(sp)
        sw   s10, 16(sp)
        sw   s11, 12(sp)
        jr   t0
    .size __riscv_save_12, . - __riscv_save_12

    .section .text.__riscv_restore,"ax",@progbits
    .weak __riscv_restore_12, __riscv_restore_11, __riscv_restore_10, __riscv_restore_9
    .weak __riscv_restore_8, __riscv_restore_7, __riscv_restore_6, __riscv_restore_5
    .weak __riscv_restore_4, __riscv_restore_3, __riscv_restore_2, __riscv_restore_1
    .weak __riscv_restore_0
    .type __riscv_restore_12, @function
    __riscv_restore_12:
        lw   s11, 12(sp)
        addi sp, sp, 16
    __riscv_restore_11:
    __riscv_restore_10:
    __riscv_restore_9:
    __riscv_restore_8:
        lw   s10, 0(sp)
        lw   s9,  4(sp)
        lw   s8,  8(sp)
        lw   s7,  12(sp)
        addi sp, sp, 16
    __riscv_restore_7:
    __riscv_restore_6:
    __riscv_restore_5:
    __riscv_restore_4:
        lw   s6,  0(sp)
        lw   s5,  4(sp)
        lw   s4,  8(sp)
        lw   s3,  12(sp)
        addi sp, sp, 16
    __riscv_restore_3:
    __riscv_restore_2:
    __riscv_restore_1:
    __riscv_restore_0:
        lw   s2,  0(sp)
        lw   s1,  4(sp)
        lw   s0,  8(sp)
        lw   ra,  12(sp)
        addi sp, sp, 16
        ret
    .size __riscv_restore_12, . - __riscv_restore_12

    .option pop
    "#
);

#[cfg(all(target_arch = "riscv64", not(target_feature = "e")))]
core::arch::global_asm!(
    r#"
    .option push
    .option norelax

    .section .text.__riscv_save_0,"ax",@progbits
    .weak __riscv_save_1, __riscv_save_0
    .type __riscv_save_0, @function
    __riscv_save_1:
    __riscv_save_0:
        addi sp, sp, -16
        sd   ra, 8(sp)
        sd   s0, 0(sp)
        jr   t0
    .size __riscv_save_0, . - __riscv_save_0

    .section .text.__riscv_save_2,"ax",@progbits
    .weak __riscv_save_3, __riscv_save_2
    .type __riscv_save_2, @function
    __riscv_save_3:
    __riscv_save_2:
        addi sp, sp, -32
        sd   ra, 24(sp)
        sd   s0, 16(sp)
        sd   s1, 8(sp)
        sd   s2, 0(sp)
        jr   t0
    .size __riscv_save_2, . - __riscv_save_2

    .section .text.__riscv_save_4,"ax",@progbits
    .weak __riscv_save_5, __riscv_save_4
    .type __riscv_save_4, @function
    __riscv_save_5:
    __riscv_save_4:
        addi sp, sp, -48
        sd   ra, 40(sp)
        sd   s0, 32(sp)
        sd   s1, 24(sp)
        sd   s2, 16(sp)
        sd   s3, 8(sp)
        sd   s4, 0(sp)
        jr   t0
    .size __riscv_save_4, . - __riscv_save_4

    .section .text.__riscv_save_6,"ax",@progbits
    .weak __riscv_save_7, __riscv_save_6
    .type __riscv_save_6, @function
    __riscv_save_7:
    __riscv_save_6:
        addi sp, sp, -64
        sd   ra, 56(sp)
        sd   s0, 48(sp)
        sd   s1, 40(sp)
        sd   s2, 32(sp)
        sd   s3, 24(sp)
        sd   s4, 16(sp)
        sd   s5, 8(sp)
        sd   s6, 0(sp)
        jr   t0
    .size __riscv_save_6, . - __riscv_save_6

    .section .text.__riscv_save_8,"ax",@progbits
    .weak __riscv_save_9, __riscv_save_8
    .type __riscv_save_8, @function
    __riscv_save_9:
    __riscv_save_8:
        addi sp, sp, -80
        sd   ra, 72(sp)
        sd   s0, 64(sp)
        sd   s1, 56(sp)
        sd   s2, 48(sp)
        sd   s3, 40(sp)
        sd   s4, 32(sp)
        sd   s5, 24(sp)
        sd   s6, 16(sp)
        sd   s7, 8(sp)
        sd   s8, 0(sp)
        jr   t0
    .size __riscv_save_8, . - __riscv_save_8

    .section .text.__riscv_save_10,"ax",@progbits
    .weak __riscv_save_11, __riscv_save_10
    .type __riscv_save_10, @function
    __riscv_save_11:
    __riscv_save_10:
        addi sp, sp, -96
        sd   ra, 88(sp)
        sd   s0, 80(sp)
        sd   s1, 72(sp)
        sd   s2, 64(sp)
        sd   s3, 56(sp)
        sd   s4, 48(sp)
        sd   s5, 40(sp)
        sd   s6, 32(sp)
        sd   s7, 24(sp)
        sd   s8, 16(sp)
        sd   s9, 8(sp)
        sd   s10, 0(sp)
        jr   t0
    .size __riscv_save_10, . - __riscv_save_10

    .section .text.__riscv_save_12,"ax",@progbits
    .weak __riscv_save_12
    .type __riscv_save_12, @function
    __riscv_save_12:
        addi sp, sp, -112
        sd   ra, 104(sp)
        sd   s0, 96(sp)
        sd   s1, 88(sp)
        sd   s2, 80(sp)
        sd   s3, 72(sp)
        sd   s4, 64(sp)
        sd   s5, 56(sp)
        sd   s6, 48(sp)
        sd   s7, 40(sp)
        sd   s8, 32(sp)
        sd   s9, 24(sp)
        sd   s10, 16(sp)
        sd   s11, 8(sp)
        jr   t0
    .size __riscv_save_12, . - __riscv_save_12

    .section .text.__riscv_restore,"ax",@progbits
    .weak __riscv_restore_12, __riscv_restore_11, __riscv_restore_10, __riscv_restore_9
    .weak __riscv_restore_8, __riscv_restore_7, __riscv_restore_6, __riscv_restore_5
    .weak __riscv_restore_4, __riscv_restore_3, __riscv_restore_2, __riscv_restore_1
    .weak __riscv_restore_0
    .type __riscv_restore_12, @function
    __riscv_restore_12:
        ld   s11, 8(sp)
        addi sp, sp, 16
    __riscv_restore_11:
    __riscv_restore_10:
        ld   s10, 0(sp)
        ld   s9,  8(sp)
        addi sp, sp, 16
    __riscv_restore_9:
    __riscv_restore_8:
        ld   s8,  0(sp)
        ld   s7,  8(sp)
        addi sp, sp, 16
    __riscv_restore_7:
    __riscv_restore_6:
        ld   s6,  0(sp)
        ld   s5,  8(sp)
        addi sp, sp, 16
    __riscv_restore_5:
    __riscv_restore_4:
        ld   s4,  0(sp)
        ld   s3,  8(sp)
        addi sp, sp, 16
    __riscv_restore_3:
    __riscv_restore_2:
        ld   s2,  0(sp)
        ld   s1,  8(sp)
        addi sp, sp, 16
    __riscv_restore_1:
    __riscv_restore_0:
        ld   s0,  0(sp)
        ld   ra,  8(sp)
        addi sp, sp, 16
        ret
    .size __riscv_restore_12, . - __riscv_restore_12

    .option pop
    "#
);
