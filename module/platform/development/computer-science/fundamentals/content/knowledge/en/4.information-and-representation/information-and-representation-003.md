# Bits, Bytes, Storage Units, and Number of Representable States

## 1. From Information to Bit Sequences

In a learning application, a learner's name, scores, lesson completion status, images, and videos are all **information**. A computer does not directly store meanings like "completed", "score 9", or "red." It stores **data represented according to conventions**, typically in the form of bit sequences.

For example, a record indicating a lesson is completed might be represented by bit `1`, and not completed by bit `0`. Yet the two symbols `0` and `1` do not inherently carry that meaning: another program could just as easily adopt the opposite convention. Meaning comes from **data types, formats, and data usage contracts**.

This topic lays the foundation for the *Information and Representation* section of computer science. After this lesson, the reader will be able to:

1. Distinguish **bit**, **byte**, **bit pattern**, and **represented value**.
2. Calculate how many states can be encoded with `n` bits, as well as the minimum number of bits needed for a set of states.
3. Read binary numbers, understand the bounds of unsigned integers, signed integers, and character encodings.
4. Convert consistently between **b/B**, **kB/KB**, **MB**, **GB** and **KiB**, **MiB**, **GiB**.
5. Estimate data size and transfer rate; recognize overhead arising from storage and organizational layout.
6. Apply representation thinking to choosing data structures, algorithms, files, networks, and databases.

General mental model:

~~~text
Information to express
       |
       v
Choose value set and encoding rules
       |
       v
A bit pattern: 0 and 1
       |
       v
Store in RAM/storage device or send over network
       |
       v
Decode by the same rules -> recover value/meaning
~~~

If two sides use different encoding rules, **the exact same bit sequence** can be interpreted as **two different values**. This is the root cause of many bugs involving data types, character encodings, file formats, and network communication.

## 2. What Is a Bit? Why Do Computers Use Two States?

**Bit** stands for *binary digit*. A logical bit takes one of two values: **0** or **1**.

In digital hardware, these logical values are realized through distinguishable physical states, such as voltage regions in an electronic circuit. They do not have to correspond literally to 0 V and 1 V. Circuits have detection thresholds, tolerance margins, and noise immunity mechanisms. At the software layer, programmers generally work with abstract 0/1 values rather than manipulating voltage levels directly.

A single bit can represent:

- A **true/false** choice.
- An **on/off** state.
- Two **yes/no** states.
- One digit at any position in a binary representation.
- A component of a larger bit pattern interpreted as a number, text, or other data.

A bit is a very small unit. To represent more than two possibilities, we combine **multiple bits**.

### One Bit Does Not Necessarily Mean a Boolean Variable Occupies Exactly One Bit of Memory

Informationally, a two-valued quantity can be **encoded with one bit**. In an actual program, however, a Boolean value may occupy one byte or more due to data layout, memory alignment, object models, and runtime conventions.

Distinguish between:

- **Minimum bits in terms of representation:** how many logical options must be distinguished?
- **Actual storage size:** how many bytes are the data type and system allocating?

These two numbers do not have to be equal.

## 3. Why Can n Bits Represent at Most 2^n States?

With one bit there are 2 possibilities: `0`, `1`. With two bits, each possibility for the first bit combines with 2 possibilities for the second bit, yielding 4 patterns:

~~~text
00
01
10
11
~~~

With three bits, each two-bit pattern can have `0` or `1` appended, yielding 8 patterns:

~~~text
000  001  010  011
100  101  110  111
~~~

By the **multiplication rule in combinatorics**, `n` independent positions, each with 2 choices, create:

\[
\underbrace{2 \times 2 \times \cdots \times 2}_{n\ \text{positions}}
=2^n
\]

This is the **number of distinct bit patterns that can be formed**. Mapping each pattern to one state allows at most `2^n` states to be represented unambiguously.

| Number of bits `n` | Possible patterns `2^n` | Example meaning |
| ---: | ---: | --- |
| 1 | 2 | Two on/off states |
| 2 | 4 | Four directions or four choices |
| 3 | 8 | Up to eight status codes |
| 4 | 16 | One hexadecimal digit |
| 8 | 256 | One byte by modern convention |
| 10 | 1,024 | Codes for up to 1,024 values |
| 16 | 65,536 | Two-byte bit pattern |
| 32 | 4,294,967,296 | Four-byte bit pattern |
| 64 | 18,446,744,073,709,551,616 | Eight-byte bit pattern |

**Adding one bit doubles the number of representable patterns.** For instance, going from 8 bits to 9 bits increases patterns from 256 to 512, not just adding one pattern.

> The word "at most" is crucial: a system may **leave patterns unused** or reserve certain patterns for special signals, errors, or future values. Thus, "having 256 bit patterns" does not mean every 8-bit format has 256 valid business values.

### Quick Proof by Induction

For `n = 1`, there are exactly two patterns. Assume `n` bits have `2^n` patterns. Appending one bit to the end of each pattern offers two choices, giving `2 \times 2^n = 2^{n+1}` patterns. Hence the formula holds for all integers `n ≥ 1`. Mathematically, the empty bit sequence for `n = 0` has one unique pattern, so the formula also holds at `n = 0`.

## 4. How Many Bits Are Needed to Represent M States?

Consider the inverse problem: a system has **M distinct states**, and we need the smallest bit count `n` such that every state can have its own code.

The condition is:

\[
2^n \ge M
\]

For `M ≥ 1`, the minimum number of bits in a fixed-length code model is:

\[
n_{\min}=\left\lceil\log_2 M\right\rceil
\]

The notation \(\lceil x\rceil\) means **rounding up to the nearest integer (ceiling)**.

**Example 1 — Five lesson states.** Suppose a lesson has states:

`NEW`, `IN_PROGRESS`, `PASSED`, `FAILED`, `ARCHIVED`.

- 2 bits give `2^2 = 4` patterns: **not enough**.
- 3 bits give `2^3 = 8` patterns: **enough**.
- Codes `000`, `001`, `010`, `011`, `100` can be assigned to the five states.
- The three codes `101`, `110`, `111` are unused and can be reserved or treated as invalid.

**Example 2 — One thousand classification labels.** Since `2^9 = 512 < 1,000 ≤ 1,024 = 2^10`, at least **10 bits** are needed to represent 1,000 distinct labels with fixed-length codes.

**Example 3 — One thousand one hundred states.** `2^10 = 1,024` is insufficient; **11 bits** are required, giving `2^11 = 2,048` patterns.

**Example 4 — Only one state.** If there is only one possible outcome, theoretically zero bits are needed to distinguish it from others: `ceil(log2 1) = 0`. In actual files or protocols, length, structure, and metadata may still be needed to interpret or transport the data.

A method without a calculator:

1. Determine the exact number of states **M**, avoiding double-counting or omissions.
2. Find two consecutive powers of 2 bracketing **M**.
3. Pick the smallest exponent satisfying `2^n ≥ M`.
4. Check whether unused patterns remain, or whether error codes or format expansion are needed.

### Not Every Yes/No Flag Is an Independent State

Suppose a record has four independent attributes: **viewed**, **downloaded**, **bookmarked**, **shared**. Each attribute has two possibilities, so the system has `2^4 = 16` combinations and can be encoded in 4 bits.

Conversely, if only **one of the five states** above can be selected, the number of possibilities is 5, not `2^5 = 32`. Using five independent flags for mutually exclusive choices can produce nonsensical combinations, such as being both `NEW` and `ARCHIVED` simultaneously.

**Counting valid states accurately must happen before deciding the bit count.**

## 5. Binary System: From Bit Patterns to Integers

Humans usually write numbers in **decimal**, using digits 0–9 and powers of 10. Computers conveniently operate in **binary**, using digits 0, 1 and powers of 2.

For example, the binary sequence `1101₂` represents:

\[
1\cdot 2^3 + 1\cdot 2^2 + 0\cdot 2^1 + 1\cdot 2^0
=8+4+0+1=13_{10}
\]

Positions counted from right to left have weights `1, 2, 4, 8, 16, 32, ...`:

~~~text
Weight:    128  64  32  16   8   4   2   1
Bit:         0   0   0   0   1   1   0   1
             \_________________________/
                 00001101₂ = 13₁₀
~~~

Because `00001101₂` and `1101₂` represent the same unsigned integer, **how many bits are used to store it** and **how the number is written** are two separate issues. The integer 13 can be stored in 4 bits, 8 bits, 16 bits, or more depending on the format; leading zeros do not alter the value of an unsigned representation.

### Unsigned Integer

With `n` bits used solely for non-negative integers, the minimum value is 0 and the maximum value is:

\[
\sum_{i=0}^{n-1}2^i=2^n-1
\]

| Width | Patterns | Unsigned integer range |
| --- | ---: | --- |
| 4 bits | 16 | 0 to 15 |
| 8 bits | 256 | 0 to 255 |
| 16 bits | 65,536 | 0 to 65,535 |
| 32 bits | 4,294,967,296 | 0 to 4,294,967,295 |

A common mistake is assuming "8 bits can store the number 256" because there are 256 states. In fact, that is **256 values counted from 0 to 255**. The value 256 requires at least 9 bits in unsigned binary representation.

## 6. The Same 8 Bits Can Mean Different Things: Signed Numbers and Text

The 8-bit sequence `11111111` is one of 256 possibilities, yet its **decoded value** depends on the rule:

| Interpretation | Value of `11111111` |
| --- | --- |
| 8-bit unsigned integer | 255 |
| 8-bit signed integer in **two's complement** | −1 |
| A byte in a data stream | Byte with decimal value 255, possibly part of a file or encoded payload |

### Two's Complement Representation

For an `n`-bit signed integer in two's complement, the representable range is:

\[
-2^{n-1}\le x\le 2^{n-1}-1
\]

With 8 bits: **−128 to 127**. There are 256 values in total: 128 negative numbers, zero, and 127 positive numbers.

Examples:

~~~text
01111111  ->  127
00000000  ->    0
11111111  ->   -1
10000000  -> -128
~~~

Two's complement is widespread, but one must distinguish **bit representation rules** from **a language's overflow rules**. Addition on a fixed integer range may be defined to wrap modulo `2^n`, raise an error, or behave otherwise. For example, Python uses arbitrary-precision integers for ordinary arithmetic; it does not automatically turn `127 + 1` into `−128` just because an example discusses 8 bits.

### Text Is Code Points and Encoded Bytes

A computer does not know byte `01000001` "is the letter A" without knowing the encoding table. In ASCII and UTF-8, the character **A** is encoded as byte `0x41` (binary `01000001`, decimal 65). Yet an unsigned integer type can still treat the exact same byte as the number 65.

Unicode defines **code points** for text; UTF-8 is a way of encoding code points into **variable-length byte sequences**.

| Text | Unicode code points in example | UTF-8 bytes | Byte count |
| --- | ---: | --- | ---: |
| `A` | 1 | `41` | 1 |
| `á` form U+00E1 | 1 | `C3 A1` | 2 |
| `中` | 1 | `E4 B8 AD` | 3 |
| `🙂` | 1 | `F0 9F 99 82` | 4 |

Identical-looking text can use **different sequences of code points**. For example, the letter "á" can be stored as the single code point U+00E1 or the sequence `a` (U+0061) plus a combining acute accent (U+0301). Both usually render identically while differing in code-point count and byte count. Therefore:

- **Byte count** is not synonymous with **Unicode code point count**.
- **Code point count** is not always synonymous with **user-perceived characters**, also called *grapheme clusters*.
- When communicating over networks, saving files, or enforcing size limits, specify whether the limit applies to **bytes**, **code points**, or **visible character clusters**.

Python example:

~~~python
chuoi = "á"
print(len(chuoi))                   # 1 code point in this example
print(len(chuoi.encode("utf-8")))   # 2 bytes
print(chuoi.encode("utf-8").hex())  # c3a1

so = 13
print(bin(so))                     # 0b1101
print(format(so, "08b"))           # 00001101
~~~

`0b` is the prefix indicating a binary literal in Python; `0x` indicates hexadecimal notation. One hex digit corresponds to exactly **4 bits**, so one byte is commonly written as **two hex digits**, such as `0xAF`.

## 7. What Is a Byte? How Do Bits and Bytes Relate?

In modern computer systems, **1 byte = 8 bits**. The term *octet* likewise refers specifically to an 8-bit group, often seen in network protocol specifications. Historically, some architectures used bytes of different widths, but when referring to RAM, SSD, and file sizes today, we almost always mean 8-bit bytes.

One byte has:

\[
2^8=256\ \text{bit patterns}
\]

Thus a byte can hold **a value from 0 to 255** when interpreted as an unsigned integer, or follow another representation rule depending on the system.

| Symbol | Name | Conversion |
| --- | --- | --- |
| `b` | bit | One binary digit |
| `B` | byte | 8 bits |
| 2 B | Two bytes | 16 bits |
| 4 B | Four bytes | 32 bits |
| 8 B | Eight bytes | 64 bits |

**Uppercase vs. lowercase matters:** `b` is bit, `B` is byte. Because 1 B = 8 b, confusing them can cause an **8× error** in capacity or speed calculations.

Examples:

- 80 bits = **10 bytes**.
- 15 bytes = **120 bits**.
- A 16-bit pattern consists of **2 bytes**.
- An 8-byte sequence is **64 bits** long and can form `2^64` distinct patterns if every bit is used independently.

### Byte Is the Storage Unit; Machine Word Depends on Architecture

Besides bytes, computers have the concept of a **machine word** and register width. A "64-bit" CPU typically processes integers, registers, or addresses under 64-bit architectural rules. That **does not mean every character or data item on the machine takes 8 bytes**, nor does it prove all physical memory addresses utilize all 64 bits.

## 8. Decimal vs. Binary Storage Units

A common source of confusion is **kilo/mega/giga** versus **kibi/mebi/gibi** prefixes.

The SI system uses decimal prefixes:

- **kilo (k)** = `10^3` = 1,000.
- **mega (M)** = `10^6` = 1,000,000.
- **giga (G)** = `10^9` = 1,000,000,000.
- **tera (T)** = `10^12` = 1,000,000,000,000.

The IEC binary prefix system:

- **kibi (Ki)** = `2^10` = 1,024.
- **mebi (Mi)** = `2^20` = 1,048,576.
- **gibi (Gi)** = `2^30` = 1,073,741,824.
- **tebi (Ti)** = `2^40` = 1,099,511,627,776.

| Unit | Exact byte count | System |
| --- | ---: | --- |
| 1 kB | 1,000 B | Decimal SI |
| 1 KiB | 1,024 B | Binary IEC |
| 1 MB | 1,000,000 B | Decimal SI |
| 1 MiB | 1,048,576 B | Binary IEC |
| 1 GB | 1,000,000,000 B | Decimal SI |
| 1 GiB | 1,073,741,824 B | Binary IEC |
| 1 TB | 1,000,000,000,000 B | Decimal SI |
| 1 TiB | 1,099,511,627,776 B | Binary IEC |

In informal writing, people often write **KB** for kilobyte, though usage varies across products. Under strict SI conventions, **kB = 1,000 bytes**, whereas **KiB = 1,024 bytes**. When precision is required, prefer unambiguous prefixes or state the exact byte count.

### Why Does a 1 TB Drive Show Around 931 GiB?

Manufacturers may advertise 1 TB in decimal:

\[
1\ \mathrm{TB}=10^{12}\ \mathrm{B}
\]

If the operating system displays capacity in GiB, we compute:

\[
\frac{10^{12}}{2^{30}}\approx 931.32\ \mathrm{GiB}
\]

Or:

\[
\frac{10^{12}}{2^{40}}\approx 0.9095\ \mathrm{TiB}
\]

The figure `931.32 GiB` **is not evidence that the drive lost nearly 69 GB**; part of the display difference comes from **different units**. Still, actual usable capacity can be lower due to partitioning, filesystem structures, over-provisioning, and device reporting conventions.

**Takeaway:** never subtract a number in **GiB** directly from a number in **TB** and conclude data "disappeared." Convert both to the same unit first.

### Quick Conversions

\[
1\ \mathrm{GiB}=1024\ \mathrm{MiB}=1\,073\,741\,824\ \mathrm{B}
\]

\[
1\ \mathrm{MiB}=1024\ \mathrm{KiB}=1\,048\,576\ \mathrm{B}
\]

\[
1\ \mathrm{GB}=1000\ \mathrm{MB}=1\,000\,000\,000\ \mathrm{B}
\]

In resource reports, display **value, unit, and measurement method**, e.g. "Process RAM: 512 MiB at measurement time", rather than just "memory: 512 MB."

## 9. Storage Size Differs from Data Transfer Rate

File size indicates **how many bytes or bits** exist. Transfer rate indicates **how many bits or bytes can be transferred per unit of time**.

Common symbols:

| Symbol | Meaning |
| --- | --- |
| `Mb/s`, `Mbps` | Megabits per second, usually calculated with M = 1,000,000 |
| `MB/s` | Megabytes per second, 1 MB/s = 8 Mb/s under SI prefixes |
| `MiB/s` | Mebibytes per second, 1 MiB/s = 1,048,576 B/s |
| `Gb/s`, `Gbps` | Gigabits per second, 1 Gb/s = 1,000 Mb/s |

Example of a connection rated at **100 Mb/s**:

\[
\frac{100\,000\,000\ \text{bits/s}}{8}
=12\,500\,000\ \text{bytes/s}
=12.5\ \mathrm{MB/s}
\]

Converted to binary units:

\[
\frac{12\,500\,000}{1\,048\,576}
\approx 11.92\ \mathrm{MiB/s}
\]

That is the **theoretical data rate from the nominal figure**. Actual application throughput can be lower due to protocol headers, latency, retransmissions, server limits, Wi-Fi, disk speed, and link sharing. Do not assume a "100 Mbps" internet plan downloads files at 100 MB/s.

### Estimating File Download Time

Suppose you need to download a **500 MB** file over an ideal **100 Mb/s** link, ignoring overhead:

\[
T=\frac{500\ \mathrm{MB}\times8\ \mathrm{Mb/MB}}{100\ \mathrm{Mb/s}}
=40\ \mathrm{s}
\]

If the file is **500 MiB**, the bit count is `500 × 1,048,576 × 8`, so the ideal time on a 100 Mb/s link is about **41.94 seconds**, not exactly 40 seconds.

**Rule:** for accurate estimates, convert size and rate to **matching unit systems** (such as bits and bits/second) before dividing.

## 10. Where Do Image, Audio, and Video Sizes Come From?

Bit count is typically derived from **number of information elements** times **bits per element**. However, distinguish **raw** data from files containing headers, structure, metadata, and compression algorithms.

### 10.1. Raster Images

A raster image consists of **pixels**. For instance, the RGB color model uses red, green, and blue channels. If each channel uses 8 bits, each pixel takes:

\[
8+8+8=24\ \text{bits}=3\ \text{bytes}
\]

Each channel has 256 levels, so the number of possible RGB triples is:

\[
256^3=2^{24}=16\,777\,216
\]

This is the count of **channel value combinations**, not necessarily the number of colors distinguishable by the human eye under all viewing conditions.

For a **1920 × 1080 pixel**, 8-bit/channel RGB image, raw pixel data is:

\[
1920\times1080\times3
=6\,220\,800\ \mathrm{B}
\]

This equals roughly **6.22 MB** or **5.93 MiB**. PNG, JPEG, or other file formats can be larger or smaller depending on compression, image content, metadata, and storage rules. JPEG in particular uses transforms and lossy compression, so file size cannot be calculated solely from pixel dimensions.

Adding an 8-bit alpha channel may require **32 bits (4 bytes)** per pixel in uncompressed 8-bit/channel RGBA. Some formats use 10, 12, or 16 bits/channel or floating-point numbers.

### 10.2. Uncompressed PCM Audio

For PCM audio, basic data size depends on:

\[
\text{bytes}
=\frac{\text{samples/s}\times\text{bits/sample}\times\text{channels}\times\text{seconds}}{8}
\]

For example, 1 minute of **44,100 samples/second**, **16 bits/sample**, **2-channel stereo** audio:

\[
\frac{44\,100\times16\times2\times60}{8}
=10\,584\,000\ \mathrm{B}
\]

That is **10.584 MB** or roughly **10.09 MiB** of raw sample data. A WAV file may include additional headers and metadata; compressed formats like MP3/AAC calculate size differently.

### 10.3. Video

A raw video stream can be viewed as consecutive image frames. At 30 frames/second with 1920 × 1080 RGB frames at 24 bits/pixel, the theoretical size per second is:

\[
6\,220\,800\times30
=186\,624\,000\ \mathrm{B/s}
\]

That is roughly **186.6 MB per second**, excluding audio and metadata. Real video formats usually use non-RGB color representations plus intra-frame and inter-frame compression, so output bitrates can be far smaller. Bitrate and codec specs are usually more useful than raw frame formulas when estimating compressed video sizes.

## 11. Number of States and File Size Are Not the Same Quantity

Suppose there are **1,000,000 lessons**, each storing one of **5 states**:

- Theoretically, `ceil(log2 5) = 3 bits` are needed per state.
- If tightly bit-packed, the total is `3 × 1,000,000 = 3,000,000 bits`.
- Pure state data then takes `3,000,000 / 8 = 375,000 bytes` = **375 kB**, about **366.21 KiB**.
- If each state uses one byte, **1,000,000 bytes = 1 MB** is needed, ignoring other overhead.
- If stored as strings like `"IN_PROGRESS"`, size depends on encoding, length, delimiters, indexes, and data structures.

The **minimum number of bits to distinguish states** is an **information lower bound**; it does not automatically equal the space used by a file, database table, or in-memory object.

Specifically:

1. **Alignment and padding:** systems may lay out data on byte or machine-word boundaries, inserting empty space for convenient access.
2. **Metadata:** files need headers; records may carry keys, lengths, versions, value types, checksums, and more.
3. **Indexes and management structures:** databases add pages, indexes, logs, and administrative metadata.
4. **Compression:** exploits repetitive patterns and distributions to use fewer bytes, at the cost of computation and decoding constraints.
5. **Reliability:** error-checking bits, replicas, error-correcting codes, or redundancy data may be added.

The tightest bit representation is not always the **best choice**. For instance, 3-bit/state packing saves space but makes updating individual states, handling concurrent access, or indexing queries more complex than using one byte or an explicit field.

## 12. Bit Packing: Working with Independent Flags

If you have 8 independent Boolean properties, you can pack them into 1 byte, each bit serving as one flag.

Suppose the convention is:

| Bit (low to high) | Binary mask | Meaning |
| ---: | --- | --- |
| 0 | `00000001` | Viewed |
| 1 | `00000010` | Liked |
| 2 | `00000100` | Bookmarked |
| 3 | `00001000` | Downloaded |

Bits 4–7 are reserved. Each flag is an independent condition; a lesson can simultaneously be "viewed" and "bookmarked."

In Python:

~~~python
DA_XEM = 1 << 0
DA_THICH = 1 << 1
DA_DANH_DAU = 1 << 2
DA_TAI = 1 << 3

trang_thai = 0
trang_thai |= DA_XEM       # set bit 0
trang_thai |= DA_DANH_DAU  # set bit 2
print(format(trang_thai, "08b"))  # 00000101

co_danh_dau = (trang_thai & DA_DANH_DAU) != 0
print(co_danh_dau)  # True

trang_thai &= ~DA_XEM      # clear bit 0
print(format(trang_thai, "08b"))  # 00000100
~~~

Here:

- `1 << k`: shifts bit 1 left by `k` positions, creating a mask for bit `k`.
- `|` (OR): turns on bits present in the mask.
- `&` (AND): tests whether a bit is currently set.
- `~`: flips bits according to the language's operator semantics; used with `&` to clear a flag.

Python uses arbitrary-precision integers and `~` follows signed infinite-bit semantics; the example above only affects targeted bits via the AND operation. In fixed-width fields, valid bit counts and corresponding bounding masks must be accounted for explicitly.

### Status Codes and Flag Sets Are Different Designs

- **Single-choice enum:** only one state is valid at a time; 5 states theoretically require 3 bits.
- **Independent flag set:** multiple flags can be active at once; 5 independent flags have `2^5 = 32` combinations and require 5 bits to represent all of them.

Do not arbitrarily share one encoding between both patterns. Poor encoding can permit contradictory combinations or make data evolution difficult.

## 13. Byte Order (Endianness): Why Knowing the Format Matters

For multi-byte data, two systems can arrange bytes in different orders.

Suppose a 16-bit integer has hexadecimal value `0x1234`. It consists of two bytes `0x12` and `0x34`.

~~~text
Logical 16-bit value: 0x1234

Low address -----> High address

Big-endian:         12  34
Little-endian:      34  12
~~~

- **Big-endian:** the more significant byte is stored first in increasing address order.
- **Little-endian:** the less significant byte is stored first.

**The mathematical value remains 0x1234** if decoded according to the matching rule. If one side writes little-endian while the other reads as big-endian, the decoded value will be wrong.

Python lets you specify byte order when converting:

~~~python
gia_tri = 0x1234

print(gia_tri.to_bytes(2, byteorder="big").hex())     # 1234
print(gia_tri.to_bytes(2, byteorder="little").hex())  # 3412

du_lieu = bytes.fromhex("3412")
print(int.from_bytes(du_lieu, byteorder="little"))   # 4660
~~~

This example discusses **byte order**, not necessarily the transmission order of individual bits on a wire. Network formats, binary files, and protocols must agree on **width, numeric type, byte order, encoding, and version**.

## 14. Not All 2^n Patterns Are Valid: Redundancy and Error Detection

The count `2^n` is the number of theoretical bit patterns, yet a **code** may intentionally use only a subset to leave room for error checking or extension.

For example, to transmit 7 data bits with **one parity bit**, we have an 8-bit block that encodes only `2^7 = 128` independent data combinations. The eighth bit is computed from the other seven so the total number of 1 bits in the block is even by convention.

~~~text
7-bit data:         1011001
Count of 1 bits:    4 (even)
Even parity bit:    0
8-bit transmitted:  10110010
~~~

If a single bit flips during transmission, the parity rule is violated and the receiver can **detect the error**. However, if an even number of bits flip, parity will not detect it. Nor does it indicate which bit is wrong, so it cannot inherently correct the error.

Mechanisms such as checksums, CRCs, and error-correcting codes add rules and redundant data to achieve varying degrees of detection or correction. We must distinguish:

1. **Total physical bit patterns that can appear.**
2. **Valid codewords under the rules.**
3. **Messages or values the system intends to distinguish.**

For business states, unused patterns should also be handled explicitly: rejected, flagged as format errors, or reserved for future use. Never interpret them as arbitrary states.

## 15. Number of Representable Patterns Differs from Actual Information Content

The formula `2^n` counts bit strings that **can** be formed. It does not say those strings occur with equal probability.

If a source produces 8 **equally likely** outcomes, 3 bits is the minimum fixed-length code and corresponds to **3 bits of information** per outcome in the ideal model.

However, if a source mostly emits one value while others are rare, the **probability distribution** affects average compressibility. Variable-length codes can assign short codes to frequent outcomes and long codes to rare ones, provided the receiver can decode them uniquely. You cannot assume every 256-state source carries 8 bits of new information per observation.

In information theory, the Shannon entropy of a discrete random variable is:

\[
H(X)=-\sum_i p_i\log_2 p_i
\]

where `p_i` is the probability of state `i`, with the convention that the term equals 0 when `p_i = 0`. Entropy measures average uncertainty, in **bits**, and does not exceed `log2 M` if the source has `M` possible states.

For example, with 8 equally likely states, `H = 3` bits. If one state almost always occurs, then `H < 3` bits. This principle underlies many lossless compression algorithms, although an individual file's size also depends on length, structure, and format overhead.

### A Misconception Related to Information Security

A 128-bit secret key has a maximum space of `2^128` patterns. Yet if a system generates keys using a weak generator capable of producing only a tiny subset or a predictable distribution, **actual unpredictability** does not reach 128 bits. Similarly, an eight-character password does not automatically possess "64 bits of entropy" merely because each character is stored in one byte.

**Representation length**, **valid state count**, and **uncertainty of generated values** are three separate questions.

## 16. How Does Data Representation Affect Algorithms and Data Structures?

In algorithm courses, an arithmetic operation is often treated as unit cost. On real computers, representation can alter both **memory** and **execution time**.

### 16.1. Size Scales with Element Count

If each element takes `s` bytes and there are `n` elements, raw data requires roughly:

\[
S_{\mathrm{raw}}=n\times s\ \text{bytes}
\]

Using a contiguous array of 32-bit integers, one million elements require roughly:

\[
1\,000\,000\times4=4\,000\,000\ \mathrm{B}=4\ \mathrm{MB}
\]

This is only the **numeric data size**, excluding container headers, allocator metadata, and other components. A list of boxed integer objects in a managed-object runtime can consume substantially more memory.

### 16.2. Choosing Data Width

If a counter is guaranteed to stay within 0 to 100, unsigned encoding requires at least 7 bits because `2^6 = 64 < 101 ≤ 128 = 2^7`. Storing it in one byte is typically convenient.

If the counter can reach 1,000,000, at least 20 unsigned bits are needed because `2^19 = 524,288` and `2^20 = 1,048,576`. In practice, a 32-bit type is often selected for convenient manipulation and headroom.

Before narrowing a data type, verify **future value ranges**, intermediate arithmetic, overflow rules, and stored format compatibility.

### 16.3. Big-O and Representation Size

In the RAM model common in introductory algorithms, an operation on a **suitably sized machine word** is treated as `O(1)`. When manipulating huge integers with millions of bits, the cost of addition, multiplication, and storage is no longer independent of number length; **bit complexity** must be considered.

Likewise, two structures both achieving `O(1)` average lookup in element count can still differ in memory footprint, cache locality, RAM accesses, and object overhead. Understanding bits and bytes connects algorithm analysis with CPU, OS, and database realities.

### 16.4. Optimization Must Be Balanced

Packing one million flags into a bitset saves memory compared to one million Boolean objects. However, a database needing to filter, index, and concurrently update individual flags across transactions may be better served by explicit fields.

Prioritize:

1. **Correctness of the data model.**
2. **Clarity and maintainability.**
3. **Measuring actual costs** when space or performance becomes an issue.
4. **Optimizing representation** when measured gains outweigh added complexity.

## 17. A Workflow for Solving Information Representation Problems

When asked "how many bits/bytes are needed?", proceed in order:

**Step 1 — Identify what needs to be represented.** Is it an integer, mutually exclusive states, independent flags, text, pixels, audio samples, or a whole record?

**Step 2 — Count valid possibilities.** If there are `M` mutually exclusive states to distinguish, `ceil(log2 M)` gives the lower bound on bits for fixed-length codes. For independent flags, total combinations equal the product of each flag's possibilities.

**Step 3 — Decide encoding rules.** Signed or unsigned? Two's complement or another format? UTF-8 text or another encoding? Are reserved codes or error checks required?

**Step 4 — Convert to bytes and storage units.** Divide by 8 when bits are packed; if stored as separate bytes or aligned, calculate per actual layout. Distinguish `kB` from `KiB`.

**Step 5 — Scale to the entire dataset.** Multiply by element count, record count, pixel count, or samples over time. Add metadata, indexes, overhead, and compression if estimating real file size.

**Step 6 — Check the consuming systems.** Does reading/writing occur in RAM, storage, network, or database? Compatibility, endianness, type limits, and transport constraints can affect the answer.

A calculation with the right bit count but wrong unit convention or wrong packing assumption will yield an incorrect size conclusion.

## 18. Common Misconceptions

| Claim | Issue | Accurate Understanding |
| --- | --- | --- |
| "8 bits can store the number 256." | Confuses count of values with maximum value | 8 unsigned bits hold 256 values, from 0 to 255 |
| "1 KB is definitely 1,024 bytes." | Mixes decimal and binary prefixes | Use 1 kB = 1,000 B; 1 KiB = 1,024 B when clarity matters |
| "100 Mbps is 100 MB/s." | Confuses bits with bytes | 100 Mb/s = 12.5 MB/s theoretical |
| "One Unicode character equals one byte." | Ignores UTF-8 variable length | One UTF-8 code point uses 1–4 bytes |
| "A Boolean always takes 1 bit of RAM." | Confuses information lower bound with memory layout | Actual size depends on type and runtime |
| "A 24-bit image has 24 colors." | Confuses bit count with combinations | 24 bits allow `2^24` combinations |
| "Two files displaying the same text have identical bytes." | May differ in Unicode normalization or encoding | Inspect actual bytes and encoding rules |
| "A 1 TB drive showing 931 GiB lost 69 GB." | Subtracts two different units | Convert both to the same unit first |
| "2^n patterns always mean 2^n usable states." | Some patterns may be invalid or reserved | Check encoding rules, not just length |
| "Compression can always shrink any file." | Cannot map all fixed-length strings to shorter ones uniquely | Compressibility depends on data properties and format |

## 19. Worked Practice Exercises

### Exercise 1. Designing Codes for 12 States

**Problem:** A system has 12 mutually exclusive states. What is the minimum bit count? If 4 bits are used, how many patterns remain unused?

**Solution:** `2^3 = 8 < 12 ≤ 16 = 2^4`. **4 bits** are needed. Out of 16 patterns, 12 are used and **4 patterns** remain unassigned.

### Exercise 2. Maximum Value of 10 Unsigned Bits

**Problem:** An unsigned integer uses exactly 10 bits. What is the maximum value? Can it store 1,024?

**Solution:** The maximum value is `2^10 − 1 = 1,023`. It cannot store `1,024` in 10 unsigned bits; at least 11 bits are required.

### Exercise 3. How Many Bits Are in a 2 MiB File?

**Problem:** Convert 2 MiB to bytes and bits.

**Solution:**

\[
2\ \mathrm{MiB}=2\times2^{20}=2\,097\,152\ \mathrm{B}
\]

\[
2\,097\,152\times8=16\,777\,216\ \mathrm{bits}
\]

The answer is **2,097,152 bytes** and **16,777,216 bits**.

### Exercise 4. Why Does Download Speed Differ from the Network Plan Number?

**Problem:** A link is rated at 80 Mb/s. What is the theoretical speed in MB/s? At least roughly how long will a 100 MB file take at full theoretical speed?

**Solution:** `80 / 8 = 10 MB/s`. In the ideal model, `100 / 10 = 10 seconds`. In practice there is overhead and other limits, so actual time can be longer.

### Exercise 5. Computing Size of a Status Table

**Problem:** There are 2,000,000 accounts, each holding one of 6 status choices. Compute the theoretical size if packed with the minimum bit count and compare with using 1 byte/account.

**Solution:** 6 states require `ceil(log2 6) = 3 bits`. Total `2,000,000 × 3 = 6,000,000 bits = 750,000 B = 750 kB`. Using one byte per account requires `2,000,000 B = 2 MB`. Packing reduces raw status data to 37.5% of one byte/state, excluding metadata, indexes, and access costs.

### Exercise 6. Counting Bytes in Vietnamese Text

**Problem:** Why does `A` occupy 1 UTF-8 byte while precomposed `á` occupies 2 bytes? Does this contradict the definition of a byte?

**Solution:** No. A byte is always 8 bits, but UTF-8 uses **different byte counts to encode different code points**. `A` (U+0041) encodes to `41`; `á` (U+00E1) encodes to `C3 A1`. Distinguish the byte unit from text encoding rules.

### Exercise 7. Comparing Raw Image vs. Compressed File

**Problem:** A 100 × 100 pixel image has three RGB channels, 8 bits each. How many bytes is the raw pixel data? Can you determine the exact size of a PNG file from this?

**Solution:** `100 × 100 × 3 = 30,000 B = 30 kB` of raw pixels. You **cannot** deduce the exact PNG size from these parameters alone: file size depends on content, filters, compression level, and other format components.

### Exercise 8. Distinguishing States from Flags

**Problem:** An order has exactly one of four states `NEW`, `PAID`, `SHIPPED`, `DONE`. A lesson has four independent flags `VIEWED`, `LIKED`, `SAVED`, `SHARED`. How many bits do each theoretically require?

**Solution:** The order has 4 mutually exclusive choices and needs only **2 bits**. The lesson has `2^4 = 16` flag combinations and needs **4 bits** to represent all combinations.

### Exercise 9. When Are 8 Bits No Longer Enough?

**Problem:** A system encodes 256 event types in one byte and wants to add a 257th event. Can a new byte code be assigned while distinguishing all 257 types?

**Solution:** No, if requiring **one fixed byte code per type** and all 256 codes are already used. One must move to a longer representation, such as 9 bits or 2 bytes, or design an extensible/variable-length format. If using an escape code, the decoding protocol must be updated and compatibility considered.

### Exercise 10. Reasoning About Entropy

**Problem:** A sensor always sends state `0` on every reading. It can still be stored as one bit per reading. Does this mean each reading carries 1 bit of new information?

**Solution:** No. If the state is always guaranteed to be 0, the **source entropy is 0 bits** per observation under that model. Storing 1 bit is just a formatting choice; source uncertainty does not increase.

## 20. Self-Check Before Reporting a Capacity Number

Answer these questions in order before concluding how many bits a system needs:

1. How many **valid values** are there? Are the choices mutually exclusive or independent?
2. Am I counting **bit patterns**, **numeric values**, **characters**, **bytes**, or **records**?
3. Is the data **fixed-width**, **variable-length**, or **compressed**?
4. Are unused bit patterns reserved for errors or extensions?
5. If numeric, is the type **signed or unsigned**, and what is the maximum bound?
6. If text, which **encoding** is used? Are we referring to bytes, code points, or displayed characters?
7. If storage size, are prefixes **decimal** or **binary**?
8. If transfer rate, are units **bits/second** or **bytes/second**?
9. Have I accounted for **headers, padding, metadata, indexes, and redundancy**?
10. Does the result still hold when changing platforms, protocols, runtimes, or scaling the state count?

Bits and bytes are tiny units that directly connect **logic, combinatorics, data representation, algorithms, and computer operation**. The `n bits → 2^n patterns` principle reveals encoding limits; binary notation and data type rules define **what those patterns mean**; capacity units tell us **how much storage and transfer time are needed**. Understanding all three layers enables accurate data design, prevents conversion bugs, and supports well-founded estimates.
