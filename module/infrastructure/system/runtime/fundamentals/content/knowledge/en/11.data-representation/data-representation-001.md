# Bits, Bytes, Machine Words, and Data Width

## 1. Why Understanding Data Width Matters

When a program stores a value, transmits data, performs computations, or accesses memory, the system must represent information in units that hardware and the execution environment can process. The concepts of **bit**, **byte**, **machine word**, and **data width** describe those fundamental units.

Understanding width properly helps explain why a value may occupy multiple bytes, why the same calculation may require multiple steps on different CPUs, why data overflows or gets aligned in memory, and why data formats must specify byte order when transmitting between systems.

This lesson belongs to the **Data Representation** chapter of the **RUNTIME_FUNDAMENTALS — Understanding language-independent runtimes** module. Runtime in this module refers to the runtime of programs and software in general, not specific to any single programming language. The concepts presented here form the foundation of CPUs, memory, data formats, and execution environments.

After this lesson, learners will be able to:

- Distinguish between bit, byte, octet, and machine word.
- Calculate capacity and value ranges from bit width.
- Distinguish between register width, operation width, address width, and data bus width.
- Understand the impact of signed/unsigned interpretation, overflow, and alignment.
- Explain byte order (endianness) when storing or transmitting multi-byte data.
- Identify width assumptions that can break software when migrating across platforms.

## 2. Bit: The Binary Unit of Information

A **bit** (binary digit) is the binary unit of information, having only two states denoted as 0 and 1. Digital hardware can represent these two states using voltage levels, circuit states, magnetization, or other physical mechanisms. The numbers 0 and 1 are logical representations; they should not be equated with a fixed voltage level across all devices.

One bit can represent two possibilities. With n independent bits, the number of possible combinations is:

\[
2^n
\]

Examples:

| Number of bits | Number of combinations | Value range if treated as unsigned integer |
| ---: | ---: | ---: |
| 1 | 2 | 0 to 1 |
| 2 | 4 | 0 to 3 |
| 4 | 16 | 0 to 15 |
| 8 | 256 | 0 to 255 |
| 16 | 65,536 | 0 to 65,535 |

Bits can also represent status flags, options, components of a character code, or parts of a data field. Not every group of bits is interpreted as an integer; its meaning depends on the conventions of the format or program.

### 2.1. Bit Positions and Significance

In a group of bits, positions typically carry different weights if the group is interpreted as a binary number. With 8 bits:

~~~text
Bit:       1  0  1  1  0  0  1  0
Weight:   128 64 32 16  8  4  2  1
Value:    128 + 32 + 16 + 2 = 178
~~~

In many documents, bits are numbered starting from 0 at the least significant bit (LSB) to higher indices. This is a common convention, though when reading a protocol or hardware diagram you must still check the specific numbering scheme.

## 3. Byte and Octet

A **byte** is the basic unit of data used by many systems to organize memory and files. In modern computers, a byte typically consists of **8 bits**. The term **octet** refers specifically to a group of 8 bits, which is useful when you need to express width unambiguously without depending on how a particular architecture defines a byte.

In most mainstream software:

\[
1\ \text{byte} = 8\ \text{bits}
\]

Therefore:

- 1 byte has 256 distinct bit patterns.
- 2 bytes have 16 bits and 65,536 bit patterns.
- 4 bytes have 32 bits.
- 8 bytes have 64 bits.

A byte is typically the addressable unit of memory: each address points to one byte. However, this is a common characteristic rather than a mandatory rule for all historical or specialized hardware architectures.

### 3.1. Storage Capacity Units and Notation

When referring to storage capacity, distinguish bits from bytes:

- **b** is typically used for bits, e.g., Mb/s (megabits per second).
- **B** is typically used for bytes, e.g., MB (megabytes).
- 1 byte = 8 bits under the common octet convention.

Two ways of using prefixes must also be distinguished:

| Unit | Value |
| --- | ---: |
| 1 kB (kilobyte) | 1,000 bytes |
| 1 KiB (kibibyte) | 1,024 bytes |
| 1 MB (megabyte) | 1,000,000 bytes |
| 1 MiB (mebibyte) | 1,048,576 bytes |
| 1 GB (gigabyte) | 1,000,000,000 bytes |
| 1 GiB (gibibyte) | 1,073,741,824 bytes |

In some contexts, people use KB/MB in powers of 2 even though the standard SI prefix notation denotes multiples of 1,000. When reading memory, file, or network specifications, always check which unit convention is being used.

## 4. Machine Word

A **machine word** is a data unit with a natural or primary width for a processor architecture. It is often related to the width of general-purpose registers, integer processing paths, or how the CPU operates on data. Some architectures have a 16-, 32-, or 64-bit machine word; others have different concepts and widths.

Machine word does not always equate to:

- The size of every CPU register.
- The size of every arithmetic operation.
- The width of virtual or physical addresses.
- Pointer size across every ABI.
- Data bus width or cache line size.

These parameters may correlate, yet they remain distinct properties. For example, a CPU with 64-bit general-purpose registers may support fewer than 64 physical address bits; a memory bus may transfer data in chunks wider or narrower than the machine word; an arithmetic operation may support 128-bit operands through multiple instructions.

### 4.1. Why Does the Machine Word Matter?

Natural width can affect:

- The number of bits a CPU can conveniently process in certain operations.
- The size or organization of certain registers.
- The cost of processing integers larger than the machine word.
- How the ABI passes parameters, returns results, and lays out data.
- Data structures and the sizes of certain system fields.

However, you cannot simply know a CPU is "32-bit" or "64-bit" and deduce everything about how software uses memory. You must also examine the instruction set architecture, ABI, OS, and the platform's data model.

## 5. Data Width and Value Range

**Data width** is the number of bits used to represent a value or data field. With n bits, there are 2ⁿ bit patterns in total. The specific value range depends on how those patterns are interpreted.

### 5.1. Unsigned Integers

With n unsigned bits, every pattern is interpreted as a number from 0 to:

\[
2^n - 1
\]

Examples:

| Width | Minimum value | Maximum value |
| ---: | ---: | ---: |
| 8 bits | 0 | 255 |
| 16 bits | 0 | 65,535 |
| 32 bits | 0 | 4,294,967,295 |
| 64 bits | 0 | 18,446,744,073,709,551,615 |

### 5.2. Signed Integers

Many modern computers represent signed integers using **two's complement**. With n bits, the value range is:

\[
-2^{n-1}\ \text{to}\ 2^{n-1}-1
\]

Examples:

| Width | Minimum value | Maximum value |
| ---: | ---: | ---: |
| 8 bits | -128 | 127 |
| 16 bits | -32,768 | 32,767 |
| 32 bits | -2,147,483,648 | 2,147,483,647 |
| 64 bits | -9,223,372,036,854,775,808 | 9,223,372,036,854,775,807 |

With the same 8 bits, unsigned interpretation yields values from 0 to 255; two's complement interpretation yields values from -128 to 127. **Bits do not carry a sign on their own**: the sign meaning comes from the interpretation convention.

### 5.3. Widening and Narrowing Width

When converting a value from a narrower field to a wider field, the system needs an extension rule:

- **Zero extension:** pads 0 bits on the most significant side; typically used when widening unsigned numbers.
- **Sign extension:** replicates the sign bit on the most significant side; typically used to preserve the value of signed two's complement numbers.

When narrowing width, high-order bits may be discarded or the system may check whether the value fits within the allowed range. The outcome depends on the conversion rules and the execution environment.

Example with 8 bits:

~~~text
0000 1010  (10 unsigned)
-> zero-extend to 16 bits:
0000 0000 0000 1010

1111 0110  (-10 in 8-bit two's complement)
-> sign-extend to 16 bits:
1111 1111 1111 0110
~~~

## 6. Register Width, ALU, and Operations

CPUs have many types of registers serving different purposes: general-purpose registers, address registers, program counter, status registers, vector registers, and control registers. They do not necessarily have the same width.

The **ALU (Arithmetic Logic Unit)** or equivalent execution units perform arithmetic and logical operations. The operand width supported by a unit can vary by instruction type. A CPU may support 8-, 16-, 32-, and 64-bit integer addition while also supporting wider vectors through specialized units.

Therefore, the phrase "64-bit CPU" usually describes an important architectural characteristic, but it does not mean every calculation, every register, and every piece of data is 64 bits wide. Operations wider than the natural width can be executed via multiple instructions or specialized units.

### Example: Adding two 64-bit numbers on a processor with a 32-bit datapath

A system can represent a 64-bit number using two 32-bit parts. When adding:

1. Add the low 32 bits and capture the carry bit if present.
2. Add the high 32 bits.
3. Add the carry from the low part.
4. Combine the two parts into the 64-bit result.

This is a conceptual example; real CPUs may have instructions supporting wide numbers, register pairs, or other mechanisms. The important takeaway is that **data width does not necessarily equal the width of a single operation**.

## 7. Address Width and Pointer Size

Address width indicates the number of bits used to represent an address in an address space. With n address bits, theoretically 2ⁿ distinct address values can be represented. However, the usable address space also depends on architecture, OS, partitioning, policies, and the number of bits actually implemented.

You must distinguish:

- **Virtual address width:** the number of meaningful bits in an address used by a process.
- **Physical address width:** the number of bits the system uses to locate a position in physical memory or the hardware address space.
- **Pointer size:** the number of bits/bytes the ABI uses to represent a pointer in a specific data model.
- **Machine word width:** the natural width of certain architectural operations or registers.

These values are often related, yet not necessarily equal. For example, a 64-bit architecture may implement fewer bits for virtual/physical addresses; an ABI may use 64-bit pointers even though not all bits participate in address translation.

### Data Model and ABI

Some 64-bit systems use a data model where basic integer types and pointers have different widths. Thus, you cannot infer the size of every data type solely from the label "64-bit". The ABI (Application Binary Interface) specifies many details such as type sizes, alignment, parameter passing, and struct layout so that binary components remain compatible.

When software communicates across libraries, plugins, or binary files, having two components both run on a 64-bit CPU is not enough to guarantee ABI compatibility. They must also agree on calling conventions, data layout, formats, and other rules.

## 8. Bus Width and Cache Line

A **data bus** is the transmission path for data between components. Bus width indicates how many bits are transferred in a single transfer unit according to the bus specification. External CPU buses, memory buses, and device interconnects can have different widths.

A **cache line** is the unit of data that the cache system typically loads, stores, or manages together. Cache line size is usually larger than a single byte or machine word, though the exact value depends on the CPU. Accessing a small value can bring the entire cache line into cache.

| Property | Description | Should not be confused with |
| --- | --- | --- |
| Machine word width | Natural/primary data unit of the architecture. | Bus width. |
| Register width | Number of bits in a specific register. | Width of all registers. |
| ALU/operand width | Size of data processed by an operation or execution unit. | Data sizes always used by applications. |
| Bus width | Number of bits transferred in one transfer unit per bus design. | Address width or pointer size. |
| Cache line | Data block managed together by the cache. | A single variable or a machine word. |

These characteristics affect performance, yet memory throughput cannot be derived simply by multiplying bus width by clock frequency. Transfer rate, channel count, protocol, latency, cache, controllers, and concurrency also play a role.

## 9. Data Alignment

**Alignment** is a requirement or convention to place data at an address that satisfies a certain boundary. For example, a 4-byte value may be required to start at an address divisible by 4; an 8-byte value may require an address divisible by 8 on certain ABIs/architectures.

Alignment can enable hardware to access memory efficiently or be required for certain instructions to function properly. Exact rules depend on the CPU, ABI, data type, and configuration. Some architectures support unaligned access at a potential performance cost; other architectures or operations require alignment and can raise a fault if violated.

### 9.1. Padding in Data Structures

When a structure contains multiple fields with different alignment requirements, the compiler or data layout mechanism may insert **padding** between fields or at the end to satisfy alignment.

Conceptual example with a byte and a 32-bit field:

~~~text
Without padding (hypothetical):
offset 0: field A (1 byte)
offset 1: field B (4 bytes)  <- starts at an unaligned address

With padding to 4-byte align field B:
offset 0: field A (1 byte)
offset 1-3: padding (3 bytes)
offset 4: field B (4 bytes)
~~~

This hypothetical example shows two fields whose content totals 5 bytes, yet the structure can occupy 8 bytes. Actual layout depends on ABI alignment rules and structure packing.

### 9.2. Alignment and Performance

Unaligned access can:

- Require more memory accesses if data crosses a word/cache line boundary.
- Increase latency or the number of auxiliary instructions.
- Be unsupported by certain instructions/architectures.
- Affect the atomicity of read/write operations in certain cases.

You should not blindly assume that reading/writing a multi-byte value is always atomic. Atomicity depends on size, alignment, architecture, OS, and synchronization rules.

## 10. Overflow: When Results Exceed the Representable Range

With a fixed width, the number of bit patterns is finite. When a mathematical result falls outside the representable value range, an **overflow** or an out-of-range conversion occurs. How it is handled depends on the data type and execution model.

Example with 8-bit unsigned integers:

\[
250 + 10 = 260
\]

However, the 8-bit unsigned range is only 0 to 255. If the operation uses modulo-256 semantics, the stored result is:

\[
260 \bmod 256 = 4
\]

For signed integers, behavior on overflow depends on the language, runtime, operation type, and platform. Some environments define wraparound, some raise an error/trap, and some treat certain cases as having no guaranteed behavior. You must not generalize a single rule from hardware or from how one specific language handles it.

### 10.1. Why Does Overflow Matter to the Runtime?

Overflow can cause:

- Counters to wrap back to small values, breaking boundary logic.
- Miscalculation of memory allocation sizes.
- Miscalculation of offsets when accessing arrays or files.
- Incorrect permission, time, or quantity checks.
- Conditions for security vulnerabilities when input sizes exceed expectations.

For example, if a program computes the number of bytes to allocate by multiplying element count by element size, the result can overflow before the allocator receives the request. Consequently, the allocated buffer is smaller than the data to be written into it.

### 10.2. Checking Before the Operation

A safe mindset is to verify whether an operation stays within range before executing it:

~~~text
if element_count > limit / size_per_element:
    report size limit exceeded error
else:
    total_size = element_count * size_per_element
~~~

This is illustrative pseudocode, not syntax of a specific language. In real implementations, you must use appropriate types and also handle negative values, type conversions, offset additions, and allocator limits.

## 11. Byte Order (Endianness)

When a multi-byte value is stored in memory or transmitted over a format, it must be specified which byte comes first. **Endianness** describes the byte ordering of a multi-byte value.

Suppose a 32-bit number in hex is:

\[
0x12345678
\]

If stored as four bytes:

~~~text
Most significant -> least significant byte:
12 34 56 78
~~~

- **Big-endian:** the most significant byte is placed at the lower address.
- **Little-endian:** the least significant byte is placed at the lower address.

| Increasing address | Big-endian | Little-endian |
| --- | --- | --- |
| A | 12 | 78 |
| A + 1 | 34 | 56 |
| A + 2 | 56 | 34 |
| A + 3 | 78 | 12 |

Endianness only changes the byte order when representing a multi-byte value; it does not change the mathematical value of the number when interpreted consistently under the same convention.

### 11.1. Why Must Byte Order Be Agreed Upon?

When two systems exchange data, sender and receiver must agree on byte order. Otherwise, the same four bytes can be interpreted as different values.

For example, the byte sequence `12 34 56 78`:

- Interpreted as big-endian yields 0x12345678.
- Interpreted as little-endian as a 32-bit number in the same byte order yields 0x78563412.

Network protocols often define their own byte order, commonly big-endian network byte order for certain multi-byte numeric fields. Not all file formats or protocols use the same order; always consult the specification.

### 11.2. Endianness Is Not Bit Order

The byte order of a multi-byte number differs from the bit order within a byte or the bit transmission order on the wire. A protocol can specify byte order while separately specifying bit order. You should not use the term "big-endian" without clarifying whether you mean bytes, bits, or protocol field order.

## 12. Data Width in Memory and Formats

A data field can be stored in various forms:

- A flag bit packed within a byte or word.
- A 16/32/64-bit integer.
- A variable-length byte sequence.
- A structure with fields, padding, and alignment.
- A floating-point value according to a defined format.
- A pointer or address with an ABI-defined width.

Storage width does not necessarily equal computation width. For example, 8-bit data may be widened into a 32-bit register before computation; a 64-bit integer may be processed via multiple 32-bit operations; a 12-bit field may be packed into two bytes to save space.

### 12.1. Bit Packing

When storing multiple small values, you can pack them into a single byte or word. For example, four Boolean flags can be stored in the low four bits of a byte. This saves memory but requires mask and shift operations to read/write each flag.

~~~text
One byte:  b7 b6 b5 b4 b3 b2 b1 b0
           0  0  0  0  1  0  1  1

Three flags stored at bits 0, 1, 2:
flag_0 = bit 0
flag_1 = bit 1
flag_2 = bit 2
~~~

When multiple threads concurrently update flags within the same byte, proper synchronization is required because read-modify-write operations can affect neighboring bits. Saving memory does not automatically guarantee concurrency safety.

### 12.2. Padding and Binary Formats

You should not dump an arbitrary in-memory structure directly to a file or network and assume another machine shares the exact same layout. ABI, alignment, padding, endianness, and pointer width can differ.

A stable binary format typically defines explicitly:

- The size of each field in bits/bytes.
- Numeric types and signedness interpretation.
- Byte order.
- Field offsets and padding rules.
- Format versioning and how unknown fields are handled.
- Length limits and data validation rules.

This is why a protocol or file format should describe data representation independently of a program's internal memory layout.

## 13. Impact on Runtime and Compatibility

Data width affects many aspects of program execution:

| Activity | Impact of width |
| --- | --- |
| **Computation** | Operand bit count, extension rules, overflow, and number of operations required. |
| **Memory allocation** | Element size, total capacity, padding, and alignment. |
| **Address access** | Pointer/address width, offset calculation, and address space limits. |
| **Binary linking** | ABI, type sizes, parameter passing, and relocation. |
| **Storing/reading data** | Byte order, field sizes, and format versioning. |
| **Network communication** | Bit/byte units, byte order, and protocol framing/packing rules. |
| **Performance** | Operation count, alignment, cache lines, bandwidth, and data locality. |

### Example: Migrating software from a 32-bit to a 64-bit environment

When moving to an environment with a different address model and ABI, issues that can arise include:

- Larger pointers, increasing the size of structures containing many pointers.
- Changed padding/alignment, altering structure layout.
- Overflow or truncation when storing addresses in integer fields that are too narrow.
- ABI changes rendering older binary libraries incompatible.
- Differences in representing platform-dependent integer widths.

Not all data doubles in size. An 8-bit field can remain 8 bits; a file format specifying a 32-bit integer remains 32 bits even when the program runs on a 64-bit CPU. What changes are the types and rules governed by the ABI/architecture.

## 14. Common Misconceptions

**"A byte is always one machine word."** No. A byte is typically 8 bits; machine word width is architecture-dependent and usually larger.

**"A 64-bit CPU means every value occupies 8 bytes."** No. Data size depends on type, ABI, format, and purpose. A byte is still a byte.

**"A 64-bit CPU means physical addresses are always 64 bits wide."** No. The number of implemented physical address bits can be smaller; virtual and physical address spaces also differ.

**"Bus width is register width."** No. Bus, register, ALU, machine word, and cache line are separate properties.

**"The same sequence of bytes always has the same numeric value."** No. You need to know the width, signedness, endianness, and field interpretation.

**"Overflow always wraps to 0."** No. Wraparound is just one rule in certain models; others may trap, report an error, or leave the result undefined.

**"Aligned data makes operations always atomic."** No. Alignment may be a prerequisite for some operations, but it does not guarantee atomicity by itself.

**"You can write an in-memory struct directly to a file to use on any machine."** No. Padding, alignment, endianness, pointer size, and ABI may differ.

## 15. Self-Check Scenarios

**Scenario A — How many states does one byte have?** Under the 8-bit byte convention, how many distinct bit patterns exist? **256 patterns**, from 00000000 to 11111111.

**Scenario B — 12-bit unsigned integer.** What is the maximum representable value? **2¹² − 1 = 4095.**

**Scenario C — 8-bit signed integer in two's complement.** What is the value range? **-128 to 127.**

**Scenario D — 64-bit CPU.** Can you conclude that all physical addresses have 64 meaningful bits? **No.** Implemented physical address width is a separate architectural property.

**Scenario E — Same bytes, different endianness.** Four bytes `01 02 03 04` are interpreted as a 32-bit integer. What hex values do big-endian and little-endian yield? **Big-endian: 0x01020304; little-endian: 0x04030201.**

**Scenario F — Structure with padding.** Can a structure containing a 1-byte field and a 4-byte field occupy 8 bytes instead of 5? **Yes**, if the second field requires 4-byte alignment and the ABI inserts 3 bytes of padding.

**Scenario G — Allocation size overflow.** A program multiplies element count by element size without checking for overflow. What is the risk? **Calculating a smaller size than needed**, then writing past the allocated memory buffer.

## 16. Key Takeaways

A **bit** is the binary unit of information; a **byte** is the common data unit, typically 8 bits; a **machine word** is a unit with a natural or primary width for an architecture. Data width determines the number of bit patterns and value range, while interpretation also depends on signedness, format, and system conventions.

When analyzing a program, distinguish between register, ALU, address, pointer, bus, and cache line widths. Also check overflow, alignment, padding, and endianness whenever data is stored or exchanged. These rules form the foundation of runtimes and software in general, independent of programming language.
