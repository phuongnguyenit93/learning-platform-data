# Bits, Bytes, Machine Words, and Decimal/Binary Storage Units

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, data representation is the starting point for understanding how the CPU computes, how memory stores data, and how data moves across a network. From a sequence of bits, a system can interpret an integer, a character, a machine instruction, a pixel's color, or part of a packet. Understanding measurement units also helps analyze disk capacity, memory size, transmission speeds, and storage costs in large systems.

After this lesson, you will be able to:

- Explain bits, bytes, octets, and why the same sequence of bits can carry multiple meanings.
- Read and convert basic binary, decimal, and hexadecimal representations.
- Distinguish a **machine word** from a byte, pointer, register, memory block, and address width.
- Accurately convert between **kB/MB/GB/TB** (decimal) and **KiB/MiB/GiB/TiB** (binary).
- Distinguish **bits per second** from **bytes per second** and explain capacity and speed discrepancies in real-world scenarios.

## 1. From Physical Signals to Bits

A **bit** (short for *binary digit*) is the fundamental unit of information with two conventional states: `0` and `1`. Digital circuits implement these two states via electrical signal levels, the state of a memory element, or other physical mechanisms. We use `0` and `1` as a **logical model**; they do not mean that every storage location literally holds the text character "0" or "1".

For example:

- A bit can represent an *off/on* state, a *false/true* state, or part of a number.
- Two bits have four patterns: `00`, `01`, `10`, `11`.
- With `n` bits, the number of **distinct bit patterns** is `2^n`, if each bit can independently take one of two values.

| Number of bits | Number of bit patterns | Example usage |
| ---: | ---: | --- |
| 1 | 2 | A true/false flag |
| 4 | 16 | One hexadecimal digit |
| 8 | 256 | One byte in modern systems |
| 16 | 65,536 | A 16-bit data field |
| 32 | 4,294,967,296 | A 32-bit value |
| 64 | `2^64` | A 64-bit value |

**Note:** `2^n` is the number of possible patterns; it does not by itself determine the numeric value range. For instance, eight bits can be interpreted as an unsigned integer from `0` to `255`, or a signed integer from `-128` to `127` using *two's complement* representation.

### 1.1. Binary Is a Positional Number System

The decimal system uses base 10: positions from right to left have weights `10^0`, `10^1`, `10^2`, … The binary system uses base 2: the weights are `2^0`, `2^1`, `2^2`, …

For example:

```text
Bit position:   7 6 5 4 3 2 1 0
Bit sequence:   1 0 1 1 0 1 1 0
Weight:       128 64 32 16 8 4 2 1

10110110₂ = 128 + 32 + 16 + 4 + 2 = 182₁₀
```

Subscript notation indicates the base: `10110110₂` is a binary number; `182₁₀` is a decimal number. In source code, languages commonly write binary numbers with the `0b` prefix and hexadecimal numbers with the `0x` prefix:

```text
0b10110110 = 0xB6 = 182
      1011 0110
         B    6     (each hex digit corresponds to 4 bits)
```

Hexadecimal (base 16) uses `0`–`9` and `A`–`F` corresponding to values 10–15. Because each hex digit represents exactly four bits, hex makes reading bytes, memory addresses, color codes, or binary data much more concise.

### 1.2. Bits Do Not Carry Their Own Data Type

The same sequence `11111111` can have different meanings:

| Interpretation rule | Result |
| --- | --- |
| 8-bit unsigned integer | `255` |
| 8-bit signed integer, two's complement | `-1` |
| One byte of raw data | `0xFF` |
| Part of an image, audio, or text encoding | Depends on format and context |

Two's complement is the standard signed integer representation: with `n` bits, the value range is `-2^(n-1)` to `2^(n-1)-1`. Therefore, *knowing the number of bits is not enough to know the value*; you also need to know the type, encoding convention, and reading order of the data. This matters when a compiler generates machine code, when reading a binary file, or when two machines exchange packets.

## 2. Byte: A Group of Bits Used for Storage and Addressing

In almost all modern computer systems, **1 byte (B) = 8 bits (b)**. One byte has `2^8 = 256` patterns, from `00000000` to `11111111`. The term **octet** always denotes *exactly eight bits* and frequently appears in network protocol specifications; historically, however, a "byte" had widths other than eight bits on some machines.

```text
1 bit:     1
1 byte:    1 0 1 1 0 1 1 0    = 8 bits
            └──── 0xB6 ────┘

4 bytes:  [B0][B1][B2][B3]    = 32 bits
8 bytes:  [B0][B1] ... [B7]   = 64 bits
```

Most modern architectures organize memory as **byte-addressable**: each consecutive address points to one byte. Thus, address `0x1001` is typically the byte immediately following the byte at `0x1000`, even though the CPU can load or store multiple bytes in a single instruction.

### 2.1. A Byte Is Storage Space; "Characters" and "Numbers" Are Interpretations

A byte should not be equated with a character. In ASCII, the character `A` has code `0x41`, so it occupies one byte when stored as ASCII or UTF-8. In UTF-8, however, the character `é` is encoded using two bytes `C3 A9`; many other characters use three or four bytes. Text length measured in characters, Unicode code points, and bytes can differ.

Similarly, four bytes are not inherently a 32-bit integer. They only become a number when a program applies the appropriate type and decoding rule. For example, `00 00 80 3F` can be the IEEE 754 floating-point value `1.0` if read as a 32-bit `float` in *little-endian* byte order.

### 2.2. Distinguishing Uppercase and Lowercase Symbols

| Symbol | Common meaning | Example |
| --- | --- | --- |
| `b` | bit | `100 Mb/s`: one hundred megabits per second |
| `B` | byte | `100 MB`: one hundred megabytes |
| `Mb` | megabit | Capacity in bits, decimal |
| `MB` | megabyte | Capacity in bytes, decimal |
| `MiB` | mebibyte | Capacity in bytes, binary |

Because a modern byte consists of eight bits, `1 MB = 8 Mb` when both use decimal prefixes. However, `1 MiB` does not equal `1 MB`. A single wrong case or an omitted letter `i` can cause calculation errors in storage capacity and bandwidth.

## 3. Machine Word and Architecture Width

A **machine word** (often shortened to *word*) is a group of bits whose width is defined within the context of a specific architecture or machine instruction set. It is typically tied to the natural width of arithmetic operations or general-purpose registers, but **there is no single word size common to all CPUs**.

| Illustrative context | Common width | Number of bytes if 1 byte = 8 bits |
| --- | ---: | ---: |
| 16-bit architecture | 16 bits | 2 B |
| 32-bit architecture | 32 bits | 4 B |
| 64-bit architecture | 64 bits | 8 B |

This is an introductory model, **not a rule defining every term in every instruction set**. For example, x86 documentation still calls 16 bits a `WORD`, 32 bits a `DWORD`, and 64 bits a `QWORD`, even when a program runs on an x86-64 CPU. In other documentation, "word" may be defined with a different size; always read the definition for the specific platform.

### 3.1. A 64-Bit CPU Does Not Mean "Everything Is 8 Bytes Long"

A 64-bit system can simultaneously process 8-, 16-, 32-, and 64-bit values as well as wider vectors. The sizes of `char`, `int`, `long`, pointers, or data structures also depend on the programming language, data model, and operating system ABI (*application binary interface*).

In particular, you must separate:

- **Register / operation width:** the number of bits a specific register or instruction operates on.
- **Pointer width:** the number of bytes used to store an address in a given program environment.
- **Supported physical/virtual address width:** the number of virtual or physical address bits implemented by the CPU and operating system.
- **Data bus width and cache line size:** other characteristics of the memory subsystem.

In a simple byte-addressed model, `32` distinct address bits can address `2^32` bytes, i.e., **4 GiB** of address space. However, you cannot conclude from "64-bit CPU" that a machine can physically install exactly `2^64` bytes of RAM: hardware, operating systems, and address organization each impose their own limits; some architectures also have physical address extension mechanisms.

The C example below lets you observe data sizes in the active execution environment:

```c
#include <limits.h>
#include <stdint.h>
#include <stdio.h>

int main(void) {
    uint32_t x = 0x12345678u;
    printf("Bits per C byte: %d\n", CHAR_BIT);
    printf("uint32_t takes: %zu C bytes\n", sizeof x);
    printf("Pointer takes: %zu C bytes\n", sizeof(void *));
    return 0;
}
```

On common systems where `CHAR_BIT = 8`, `uint32_t` takes 4 bytes. A pointer usually takes 4 bytes in a 32-bit environment and 8 bytes in a 64-bit environment, though programs should check rather than assume. `sizeof` returns size in units of *C bytes*; `CHAR_BIT` indicates how many bits each C byte contains.

### 3.2. How Is a Multi-Byte Word Arranged?

A multi-byte value can be placed into memory in different byte orders, called **endianness**. For the 32-bit value `0x12345678` at increasing addresses:

```text
Address        +0      +1      +2      +3
Little-endian  78      56      34      12
Big-endian     12      34      56      78
                (each cell is one byte written in hex)
```

**Little-endian** places the least significant byte at the lowest address; **big-endian** places the most significant byte at the lowest address. Both represent **the exact same value** when decoded properly. Endianness concerns the order of *bytes* in a multi-byte value, and does not by itself determine the transmission order of individual bits on a wire.

Network protocols and file formats may specify a byte order independent of the processing machine. Programs must convert or use appropriate read/write functions; simply concatenating bytes in the order they appear can produce incorrect results.

### 3.3. A Machine Word Is Not the Unit of Memory Allocation

Systems programming also frequently encounters **pages** (memory pages) and **cache lines**. They serve different purposes:

| Concept | Role | Common example (not fixed) |
| --- | --- | --- |
| Byte | Basic unit of data/addressing on most modern machines | 8 bits |
| Machine word | Bit width defined by architecture/ISA convention | 32 or 64 bits |
| Cache line | Block of data transferred between cache levels | 64 B |
| Memory page | Unit of virtual memory mapping and protection | 4 KiB |

Even when the CPU operates on an 8-byte word, loading data from RAM can involve a much larger cache line, and the operating system manages virtual memory in pages. Address *alignment* and *padding* bytes in data structures can therefore make the actual memory footprint larger than the sum of the field sizes.

## 4. Two Capacity Unit Systems: Decimal and Binary

Both measurement systems use the **byte (B)** as the base unit, but their multiplication rules differ:

- **Decimal system (SI):** each step is **1,000** times larger than the previous one. The prefixes are written `k` (kilo), `M` (mega), `G` (giga), `T` (tera).
- **Binary system (IEC):** each step is **1,024 = 2^10** times larger than the previous one. The prefixes are `Ki` (kibi), `Mi` (mebi), `Gi` (gibi), `Ti` (tebi).

| Scale | Decimal | Number of bytes | Binary | Number of bytes |
| --- | --- | ---: | --- | ---: |
| Base | 1 B | 1 | 1 B | 1 |
| Thousand / `2^10` | 1 kB | 1,000 | 1 KiB | 1,024 |
| Million / `2^20` | 1 MB | 1,000,000 | 1 MiB | 1,048,576 |
| Billion / `2^30` | 1 GB | 1,000,000,000 | 1 GiB | 1,073,741,824 |
| Trillion / `2^40` | 1 TB | 1,000,000,000,000 | 1 TiB | 1,099,511,627,776 |

Note on notation: in large integer counts like **1,024 B**, the separator groups three digits (meaning **one thousand twenty-four bytes**), rather than representing a fractional decimal value.

Why are there two systems? Powers of 2 are convenient for structures such as memory cell counts, address ranges, and page sizes; powers of 10 are convenient for SI-standard measurement and advertising product capacities. In practice, both are used across hardware, operating systems, networking, and applications.

### 4.1. How to Convert Units Properly

**Convert to bytes first**, then divide by the factor of the target unit:

```text
Number of kB  = bytes / 1,000
Number of MB  = bytes / 1,000,000
Number of GB  = bytes / 1,000,000,000

Number of KiB = bytes / 1,024
Number of MiB = bytes / 1,048,576
Number of GiB = bytes / 1,073,741,824
```

For example, **1 GB** is defined as `1,000,000,000 B`:

```text
1 GB = 1,000,000,000 / 1,073,741,824 GiB
     ≈ 0.9313 GiB
```

In the reverse direction:

```text
1 GiB = 1,073,741,824 B
      ≈ 1.0737 GB
```

Because `1,000^3` and `1,024^3` differ, the discrepancy becomes noticeable at the GB/TB scale. You should not use the ratio 1,024 for all conversions: `1 GiB = 1,024 MiB`, but `1 GiB` is not `1,024 GB`.

### 4.2. Why Can a "1 TB" Drive Show About "931 GB"?

A manufacturer may advertise a **1 TB = 1,000,000,000,000 B** drive using SI units. If the operating system divides that exact byte count by `2^30`, it obtains:

```text
1,000,000,000,000 B / 1,073,741,824 B/GiB
≈ 931.32 GiB
```

Some interfaces display values in multiples of 1,024 while still labeling them "GB", leading users to think the drive is missing nearly 69 GB. **This unit difference explains most of the discrepancy**; partitioning, file systems, reserved regions, and pre-existing data on the drive can cause additional differences. Different operating systems and tools also have different display conventions.

Similarly:

```text
500 GB (SI) = 500,000,000,000 B ≈ 465.66 GiB
16 GiB      = 17,179,869,184 B  ≈ 17.18 GB (SI)
```

When reading RAM, storage drive, or cloud service specifications, check the documentation defining the units: some products use the "GB" label by convention while calculating the underlying size in powers of 2.

## 5. Data Capacity and Transfer Rate Are Different Quantities

**Capacity** answers "how much data is there?". **Data transfer rate** (*data rate*) answers "how much data per unit of time?". Common units:

- `MB`, `MiB`, `GB`, `GiB`: amount of data.
- `Mb/s`, `Gb/s`: megabits/gigabits per second; common in network link speed specifications, usually decimal.
- `MB/s`, `MiB/s`: megabytes/mebibytes per second; commonly seen in file copy speeds, disk read/write speeds, and monitoring tools.

If all units are SI, since `1 B = 8 b`:

```text
100 Mb/s ÷ 8 = 12.5 MB/s
1 Gb/s   ÷ 8 = 125 MB/s
80 MB/s  × 8 = 640 Mb/s
```

This is a **unit conversion limit**, not a guarantee of actual file download speed. Network protocols use part of the bandwidth for packet headers, acknowledgments, retransmissions, and control traffic; the network, CPU, cache, disk, and server can also become bottlenecks.

Suppose you must transfer a file of exactly `1 GB = 10^9 B` over a connection with an ideal data rate of `100 Mb/s = 10^8 b/s`:

```text
Amount to transfer = 1,000,000,000 × 8 = 8,000,000,000 bits
Ideal time         = 8,000,000,000 / 100,000,000 = 80 seconds
```

Actual time is usually longer. If "1 GB" is replaced with "1 GiB", the bit count changes as well and the ideal time increases to about `85.9` seconds.

**Bandwidth is not latency.** A link advertised at `1 Gb/s` can still incur significant wait time to establish a connection or receive a response. For distributed systems, you need to consider **bytes per request**, **throughput per second**, and **latency** together.

## 6. Three Scenarios Requiring Accurate Unit Calculations

### Scenario A: Estimating Buffers or Disk Reads

A system reads in **4 KiB** chunks:

```text
4 KiB = 4 × 1,024 B = 4,096 B = 32,768 bits
```

If documentation only writes "4 KB", verify whether it means **4,000 B** (SI) or **4,096 B** (legacy convention). For 10,000 blocks of 4 KiB, total data is `40,960,000 B ≈ 39.06 MiB`. Confusing 4,000 and 4,096 B per block accumulates into a significant error when processing many blocks.

This is also why specifications such as memory page size or file system block size must be read in exact units rather than relying solely on the letter "K".

### Scenario B: Calculating Raw Image Size

Suppose an image is **1,920 × 1,080 pixels**, with each RGB pixel using **24 bits = 3 bytes**, ignoring alpha channels, compression, metadata, or row padding bytes:

```text
Pixel count = 1,920 × 1,080 = 2,073,600
Byte count  = 2,073,600 × 3 = 6,220,800 B
            ≈ 6.22 MB
            ≈ 5.93 MiB
```

A PNG/JPEG image saved to disk can be smaller or larger than the raw pixel data depending on content, encoding algorithm, and auxiliary metadata. **Bits per pixel** determines the sample data before considering compression formats.

### Scenario C: Estimating Memory for Application Data

Suppose there are 1,000,000 records, each occupying **exactly 200 B** in a fixed serialization format:

```text
1,000,000 × 200 B = 200,000,000 B
                  = 200 MB
                  ≈ 190.73 MiB
```

If the same data is loaded as one million objects in a programming language, actual RAM usage can be much higher due to object headers, pointers, alignment, allocators, collections, and index structures. Therefore, you must distinguish **serialized data size** from **in-process memory representation**.

## 7. How to Verify a Capacity Calculation in a Real System

When encountering a technical specification or a number reported by a program, determine the following in order:

1. **What is being measured?** Bits, bytes, items, characters, memory region size, or rate per second?
2. **What is the base unit?** `b` or `B`; `MB` or `MiB`; `Mb/s` or `MB/s`?
3. **What is the multiplier?** `1,000` (SI) or `1,024` (IEC)?
4. **Is there overhead?** Metadata, padding, pages, packets, file system structures, encoding, compression, or in-memory objects?
5. **Are data sources consistent?** Device documentation, APIs, measurement tools, and UIs may choose different display conventions.

For example, to calculate the capacity needed for `n` tightly packed values of width `w` bits:

```text
Total bits    = n × w
Minimum bytes = ceil((n × w) / 8)    (assuming 8 bits per byte)
```

If each value is stored in a fixed-width field or with extra alignment, the actual bytes used may exceed this minimum. This formula also illustrates why data types, memory layout, and wire formats directly impact performance and infrastructure cost.

## 8. Common Misconceptions

| Common misconception | Accurate understanding |
| --- | --- |
| "1 byte is one character." | One byte stores 8 bits on modern systems; a UTF-8 character can require 1–4 bytes. |
| "8 bits is always a number from 0 to 255." | That is the **unsigned** range; the same bit pattern can be interpreted under another type. |
| "A 64-bit machine has 8-B words, pointers, `int`, and cache lines." | These are independent concepts whose sizes depend on architecture and ABI. |
| "1 KB definitely equals 1,024 bytes." | Under SI, `1 kB = 1,000 B`; `1 KiB = 1,024 B`. Non-standardized `KB` often causes ambiguity. |
| "1 GB equals 1 GiB." | `1 GB = 10^9 B`, whereas `1 GiB = 2^30 B`. |
| "A 100 Mbps network downloads files at 100 MB/s." | `100 Mb/s` corresponds to at most `12.5 MB/s` before protocol overhead and real-world limits. |
| "A 1 TB drive showing 931 GB has lost data." | `1 TB` in SI equals about `931.32 GiB`; display conventions and reserved space also matter. |
| "Little-endian reverses all bits of a number." | Endianness usually describes **byte order** within a multi-byte value. |

## 9. Self-Check Examples

**Example 1 — Two interpretations of eight bits.** The sequence `11010010₂` has an unsigned value of `128 + 64 + 16 + 2 = 210`, written in hex as `0xD2`. If this is an 8-bit signed integer in two's complement, the value is `210 - 256 = -46`.

**Example 2 — Converting capacity.** `2 GiB = 2 × 2^30 = 2,147,483,648 B ≈ 2.147 GB`. Divide by `10^9` to get SI GB, do not divide by `2^30` again.

**Example 3 — Converting speed.** An `800 Mb/s` link has an ideal converted rate of `800 / 8 = 100 MB/s`. If a tool reports `90 MB/s`, examine measurement units, overhead, and bottlenecks before concluding the link is faulty.

## Key Takeaways

A **bit** is a binary digit; a **byte** is a group of eight bits on modern computers; a **machine word** is an architecture-context width and should not be inferred from a single "64-bit" label. **kB, MB, GB, TB** follow powers of 10; **KiB, MiB, GiB, TiB** follow powers of 2. **b** and **B** differ by a factor of eight, and the **/s** suffix converts capacity into rate.

These distinctions form the foundation for subsequent topics in computer systems: data encoding, data type and compiler design, virtual memory, cache optimization, file systems, networking, and storage or communication challenges in distributed systems.
