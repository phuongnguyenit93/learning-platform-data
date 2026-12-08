# From Registers to Memory: Cell Organization and Read/Write Signals

Computers must store state at multiple scales: one bit in a sequential circuit, a group of bits in a CPU register, a word in a register file, and millions to billions of bits in memory. Despite differences in capacity and technology, every storage operation must answer three questions: **which address is selected, what data is read or written, and which control signals permit the operation**.

In digital logic, registers are built from storage elements such as latches or flip-flops. A memory array organizes many bits into rows and columns; an address decoder selects a row, bitlines carry data, and read/write signals control transfer direction. Understanding this structure connects logic gates and sequential circuits to register files, SRAM, DRAM, and the CPU's memory interface.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish latches, flip-flops, registers, and memory arrays.
- Explain how capacity is organized by number of addresses and bits per word.
- Calculate the number of address bits needed for an array with a given word count.
- Describe the roles of the address decoder, wordline, bitline, and sense amplifier.
- Distinguish address lines, data lines, and control lines.
- Explain the functions of chip select, output enable, and write enable.
- Describe read and write sequences in asynchronous memory.
- Distinguish SRAM and DRAM in terms of cell structure, reading behavior, and refresh requirements.
- Explain differences between synchronous and asynchronous memory interfaces.
- Identify setup time, hold time, access time, and bus contention risks.
- Analyze examples connecting multiple memory chips and selecting address regions.

## 1. From One Bit of State to Registers

Combinational circuits only produce outputs from current inputs. To preserve state over time, a circuit needs storage elements. Two basic types are latches and flip-flops.

### Latches

A latch is a *level-sensitive* state-storage element. When the enable signal is at its active level, input data can pass to the output; when enable closes, the latch holds the previous value.

### Flip-flops

A flip-flop typically samples inputs on the rising or falling edge of a clock (*edge-triggered*). After the active edge, the output holds its state until the next qualifying clock edge.

### Registers

An n-bit register combines n storage elements to hold an n-bit data word. A register commonly includes extra control signals:

- `CLK`: synchronous clock.
- `RESET`: brings the register to a defined state per design.
- `LOAD` or `EN`: permits loading a new value.
- `D[n-1:0]`: data input.
- `Q[n-1:0]`: stored state output.

```mermaid
flowchart LR
    D[Data input n bits] --> REG[n-bit register]
    CLK[Clock] --> REG
    EN[Load / Enable] --> REG
    RESET[Reset] --> REG
    REG --> Q[Data output n bits]
```

If `EN` is inactive, the register holds its old value. If `EN` is active at the clock edge, the register loads input data according to the circuit's rules.

### How does a register differ from a memory array?

Registers are usually placed close to the datapath and exist in small numbers, accessed via dedicated select/enable signals. A memory array has many addressed locations; an address decoder selects the location to read or write. A CPU's register file sits in between: a set of registers organized as an array with read/write ports.

## 2. Memory Array Organization: Word Count and Word Width

A memory can be described by two numbers:

- **Word count (depth):** number of selectable locations.
- **Word width (width):** number of bits in each location.

For example, a `16 × 8` memory has 16 words, each 8 bits wide:

\[
Capacity = 16\times 8 = 128\ bits = 16\ bytes
\]

Because there are 16 locations, 4 address bits are needed:

\[
Address\ bits = \log_2(16)=4
\]

Address `0000` selects the first word; `1111` selects the 16th word. Each read returns the 8 bits of the selected word.

| Organization | Words | Bits per Word | Total Capacity | Address Bits |
|---|---:|---:|---:|---:|
| `8 × 8` | 8 | 8 | 64 bits | 3 |
| `16 × 8` | 16 | 8 | 128 bits | 4 |
| `256 × 8` | 256 | 8 | 2,048 bits | 8 |
| `256 × 16` | 256 | 16 | 4,096 bits | 8 |
| `1024 × 32` | 1,024 | 32 | 32,768 bits | 10 |

When the word count is a power of 2, the number of address bits equals the base-2 logarithm of the word count. If the number of locations is not a power of 2, the physical address needs at least \(\lceil\log_2 N\rceil\) bits, though some address codes will not correspond to valid locations.

### Addresses select words, not individual bits

In a `16 × 8` memory, 4 address bits select one of 16 rows/words. 8 data lines carry the 8 bits read or written simultaneously. Address and data are separate concepts: increasing word width does not necessarily increase the number of address bits.

## 3. Main Blocks in a Memory Array

A digital memory array can be modeled using these blocks:

- **Memory cells:** elements storing individual bits.
- **Address decoder:** decodes the address into row or column select signals.
- **Wordline:** line selecting a row of memory cells.
- **Bitline:** line carrying read/write signals for bit columns.
- **Sense amplifier:** amplifies and resolves small bitline signals during a read.
- **Write driver:** drives bitlines to write new values.
- **Control logic:** combines chip select, read/write, enable, and timing.

```mermaid
flowchart TB
    ADDR[Address bits] --> DEC[Address decoder]
    DEC --> WL[Wordline select]
    CTRL[Control signals] --> CTRLLOGIC[Control logic]
    CTRLLOGIC --> WL
    DIN[Data input] --> WD[Write drivers]
    WD --> BL[Bitlines]
    WL --> ARRAY[Memory cell array]
    BL <--> ARRAY
    ARRAY --> SA[Sense amplifiers]
    SA --> DOUT[Data output]
```

This diagram is a conceptual model. Real circuits may split the decoder into row and column decoders, use multiple banks/subarrays, precharge circuits, column-grouped sense amplifiers, and dedicated timing circuits.

## 4. Address Decoder and Selecting the Right Memory Cell

An address decoder takes a binary code and activates exactly one select line out of a set of output lines. With 4 address bits, a 4-to-16 decoder has 16 outputs; at any time, only the output corresponding to the valid address is active.

Example:

| Address A3 A2 A1 A0 | Selected Output |
|---|---|
| `0000` | `Y0` |
| `0001` | `Y1` |
| `0010` | `Y2` |
| `0111` | `Y7` |
| `1111` | `Y15` |

In an array organized by rows and columns, part of the address bits may select the row and the rest select the column. The exact split depends on array dimensions and circuit design.

### Why not wire every memory cell straight to the output?

If all cells drove the data lines simultaneously, multiple values would contend on the same wire. The decoder ensures only the selected row participates in the read/write operation; column selection or multiplexers route the right bit/word onto the data bus.

## 5. Wordline, Bitline, and Internal Read/Write Paths

In an SRAM/DRAM array, memory cells are arranged in rows and columns:

- A **wordline** typically controls the access transistors of cells in a row.
- **Bitlines** run vertically along columns, carrying signals to and from memory cells.
- When a wordline is selected, cells connect to bitlines through access transistors.
- The sense amplifier reads small voltage or charge differences on bitlines and produces clear logic levels.

```text
                 Bitline 0    Bitline 1    Bitline 2    Bitline 3
                    |            |            |            |
Wordline 0  ------ [cell] ----- [cell] ----- [cell] ----- [cell]
                    |            |            |            |
Wordline 1  ------ [cell] ----- [cell] ----- [cell] ----- [cell]
                    |            |            |            |
Wordline 2  ------ [cell] ----- [cell] ----- [cell] ----- [cell]
                    |            |            |            |
Wordline 3  ------ [cell] ----- [cell] ----- [cell] ----- [cell]
```

The drawing illustrates row/column connectivity and omits full transistor and amplifier details. Each intersection represents one bit cell; multiple bit cells on the same row are usually selected together to form a word.

## 6. Three Signal Groups of a Memory Interface

A basic parallel memory interface typically has three signal groups.

### Address bus

The address bus indicates the location to access. With \(k\) address bits, up to \(2^k\) distinct addresses can be represented. Addresses may be byte addresses or word addresses depending on the architecture.

### Data bus

The data bus carries data between the CPU/memory controller and the memory chip. With an 8-bit bus, a basic transfer carries 8 bits; protocols may transfer multiple beats or bytes in one transaction.

Data lines are typically functionally bidirectional:

- During a read, memory drives data onto the bus.
- During a write, the CPU or memory controller drives data into memory.

### Control signals

Control signals indicate whether the chip is selected and which operation is occurring. Common names in asynchronous memory:

| Signal | Common Meaning | Effect |
|---|---|---|
| `CS` or `CE` | Chip Select / Chip Enable | Selects or enables the memory chip |
| `OE` | Output Enable | Allows the chip to drive read data out |
| `WE` | Write Enable | Permits writing data into the chip |
| `CLK` | Clock | Synchronizes operations in synchronous interfaces |
| `BYTE_EN` / `BE` | Byte Enable | Selects which byte lanes are read/written |

Names, polarities, and timing vary by chip type. Many asynchronous SRAMs use active-low signals labeled `CS#`, `OE#`, `WE#`; the `#` suffix usually denotes an active-low signal. Do not assume modern DRAM/DDR interfaces share this same simple set of control pins.

## 7. Active-High and Active-Low Signals

An **active-high** signal is active at logic level 1. An **active-low** signal is active at logic level 0.

For example, if `WE#` is active-low:

- `WE# = 1`: no write requested.
- `WE# = 0`: write enable is active.

An overbar such as \(\overline{WE}\), suffix `#`, or prefix `nWE` is commonly used to indicate active-low. Always read the convention in the specific datasheet or schematic.

## 8. Read Cycle in Asynchronous SRAM

For a typical asynchronous SRAM with active-low `CS#`, `OE#`, and `WE#`, a conceptual read operation proceeds as follows:

1. The controller places the address on the address bus.
2. Selects the chip by pulling `CS#` low.
3. Keeps `WE#` inactive so no write occurs.
4. Enables output by pulling `OE#` low.
5. Waits for the address and control signals to stabilize for the access time.
6. The SRAM drives valid data onto the data bus.
7. The controller samples data within the valid window.
8. Releases `OE#`/`CS#` at the end of the cycle; chip outputs return to high-impedance per spec.

Illustrative read control levels:

| Signal | Level During Read |
|---|---|
| `CS#` | 0 — chip selected |
| `OE#` | 0 — output enabled |
| `WE#` | 1 — not writing |
| Address | Target read address, stable |
| Data bus | SRAM drives data out |

Chips may define different timings and signal priorities. The table above is a typical educational example, not a substitute for a datasheet.

### Conceptual read timing

```text
Time       ---------------------------------------------------->

Address   ----< valid address held stable >---------------------
CS#       --------\______________________/----------------------
OE#       ------------\____________/----------------------------
WE#       -------------------------------------------------------  (inactive)
Data      ZZZZZZZZZZZZ<------ valid data ---------->ZZZZZZZZZZZZ
                         ^ sample in valid window
```

`Z` denotes the high-impedance state of the bus when the chip is not driving data. Delay from valid address to valid data is commonly specified as access time; delays from changes in `CS#` or `OE#` may have separate parameters.

## 9. Write Cycle in Asynchronous SRAM

In a write operation, the CPU or memory controller drives data onto the data bus and asserts write enable.

1. Place the destination address on the address bus.
2. Place the data to write on the data bus.
3. Select the chip via `CS#`.
4. Assert `WE#` per the chip's write timing.
5. Hold address and data stable for the required setup/hold windows.
6. End the write pulse and release control signals.
7. After the write cycle, the cell stores the new value; read back only after satisfying recovery time and related timing.

Illustrative write control levels:

| Signal | Level During Write |
|---|---|
| `CS#` | 0 — chip selected |
| `WE#` | 0 — write enabled |
| `OE#` | Usually 1/inactive to prevent the chip driving the bus while externally written |
| Address | Target address, stable per timing |
| Data bus | CPU/controller drives data in |

### Conceptual write timing

```text
Time       ---------------------------------------------------->

Address   ----< valid address held stable >---------------------
Data      ----< valid write data held stable >------------------
CS#       --------\______________________/----------------------
WE#       ------------\____________/----------------------------
OE#       -------------------------------------------------------  (inactive)
                         ^ write event / latching window per chip
```

The exact instant the chip latches data depends on the datasheet: some chips latch on the rising edge ending the write pulse, while others specify a level-sensitive write window and release order for `WE#`/`CS#`. Always use the timing diagram of the specific device.

## 10. Setup Time, Hold Time, and Access Time

Timing parameters specify when data and controls must remain stable for proper circuit operation.

- **Setup time:** duration data/address must be stable before a latching edge or event.
- **Hold time:** duration data/address must remain stable after a latching edge or event.
- **Access time:** delay from a trigger event or valid address until output data becomes valid, as defined in the datasheet.
- **Write pulse width:** minimum width of a write pulse.
- **Cycle time:** minimum time between two consecutive access cycles.
- **Output disable time:** time from releasing output control until the chip stops driving the bus.

```mermaid
sequenceDiagram
    participant C as Controller
    participant M as Memory
    C->>M: Drive address and control
    Note over C,M: Wait access time
    M-->>C: Data valid
    C->>C: Sample data
    C->>M: Release chip/output enable
```

If data changes too early or is sampled too early, the circuit can read wrong values or violate timing. In synchronous circuits, setup/hold violations can push flip-flops into metastability or capture indeterminate values during the relevant window.

## 11. Bus Contention and High-Impedance

A data bus may be connected to multiple memory chips. Only the selected chip may drive the bus during a read. All other chips must remain in high-impedance (`Z`) or be isolated via multiplexers/buffers.

**Bus contention** occurs when two drivers drive the same line to different levels—for example, one chip drives logic 1 while another drives logic 0. This can draw large currents, corrupt data, and damage hardware.

Measures to prevent contention:

- Use chip select so only one appropriate chip is enabled.
- Time output enable assertions properly.
- Ensure the previous chip has released the bus before a new chip drives it.
- Use multiplexers or enabled bus transceivers when the architecture requires isolation.
- Check turn-around time when switching from read to write or write to read.

Not all modern buses use internal tri-state logic; many designs use muxes or point-to-point interconnects to avoid multiple drivers on the same physical wire.

## 12. SRAM: Storing Bits with Latches and Transistors

**Static RAM (SRAM)** stores each bit using a feedback circuit that holds state, commonly a 6-transistor (6T) cell in standard CMOS SRAM.

A typical 6T cell consists of:

- Two cross-coupled inverters forming a latch holding one of two stable states.
- Two access transistors connecting storage nodes to a pair of bitlines when the wordline is activated.

While powered, an SRAM cell holds data without periodic refresh. On a read, bitlines are precharged and the cell creates a voltage difference across the bitline pair; a sense amplifier detects the difference. On a write, write drivers force the bitlines to the new value and the wordline opens to update the latch.

Advantages:

- Low latency, suitable for caches and register files.
- No periodic refresh needed like DRAM.
- Cell/array interfaces can support fast access.

Disadvantages:

- Each bit needs multiple transistors, larger area than DRAM.
- Lower storage density and higher cost per bit.
- Leakage and power consumption still exist; "static" does not mean zero power draw.

SRAM is commonly used in CPU caches, buffers, and some register files. Do not assume every register file is 6T SRAM; some are built from flip-flops or specialized multi-port structures to support simultaneous reads/writes.

## 13. DRAM: Storing Bits as Capacitor Charge

**Dynamic RAM (DRAM)** commonly uses a 1T1C cell: one access transistor and one tiny capacitor representing a bit via charge level.

- A charged capacitor represents one logic state and a low-charge state represents the other according to the design's encoding.
- Charge leaks over time, requiring periodic **refresh**.
- On a read, charge sharing slightly shifts bitline voltage; a sense amplifier amplifies and resolves the value.
- Traditional DRAM reads are destructive: cell charge is altered during sensing, so the value must be **restored** after reading.

Advantages:

- Small cell, high bit density.
- Lower cost per bit than SRAM.
- Well suited for large-capacity main memory.

Disadvantages:

- Requires refresh and complex row, bank, and timing management.
- Access latency is typically higher than SRAM.
- Has constraints such as activate, precharge, refresh, and inter-command timing limits.

### Comparing SRAM and DRAM

| Property | SRAM | DRAM |
|---|---|---|
| Typical storage element | Feedback latch, commonly 6T | Capacitor + transistor, commonly 1T1C |
| Refresh | No periodic refresh needed while powered | Requires periodic refresh |
| Read | Usually non-destructive to logic data | Read alters charge, requires restore |
| Density | Lower | Higher |
| Latency | Usually lower | Usually higher |
| Applications | Caches, buffers, some register files | System main memory |

Actual metrics depend on technology generation and design; the comparison table describes typical traits.

## 14. From Asynchronous Memory to Synchronous Memory

### Asynchronous memory

In asynchronous memory, operations are driven primarily by changes in addresses and control signals. The chip responds after an access time; there is not necessarily a shared clock latching every access command.

For example, asynchronous SRAM typically has `CS#`, `OE#`, `WE#`, address, and data. The controller must hold signals long enough per the chip's timing.

### Synchronous memory

In synchronous memory, operations are tied to a clock. Commands or addresses are latched at clock edges per the protocol; data appears after a specified number of cycles or latency.

SDRAM/DDR SDRAM are examples of synchronous memory. Modern DDR interfaces are not simply `CS#`, `OE#`, `WE#` like asynchronous SRAM; they feature command/address buses, clocks, data strobes, bank/row/column commands, and numerous timing constraints.

### Comparison

| Feature | Asynchronous | Synchronous |
|---|---|---|
| Control | Address/control change, wait per chip delay | Commands and data tied to clock |
| Timing | Based on access time and pulse width | Based on clock period, latency, and inter-command timing |
| Interface | Can be simple for small SRAMs | Usually has controller and more complex protocol |
| Examples | Asynchronous SRAM | SDRAM, DDR SDRAM |

## 15. Memory Controllers and the CPU's Role

The CPU usually does not directly drive individual transistors inside DRAM chips. A **memory controller** receives requests from cores/caches or the interconnect, translates addresses into operations matching the memory interface, and manages timing.

For DRAM, the controller can:

- Map addresses to channel, rank, bank, row, and column per system mapping.
- Schedule activate/read/write/precharge commands.
- Enforce inter-command timing and refresh intervals.
- Reorder requests to exploit row buffers and improve throughput.
- Coordinate ECC or data protection mechanisms if supported by the platform.

Thus, a CPU load instruction may traverse caches and the memory controller before reaching DRAM. This lesson focuses on the logic principles of cells and read/write signals; modern DRAM controllers contain far more detail than a basic SRAM interface.

## 16. Byte Enable and Partial-Word Writes

A CPU may need to write a single byte or part of a 32/64-bit word. Memory or the interconnect may support **byte enable** signals to select which byte lanes get updated.

Example of a 32-bit word with four bytes:

```text
Data word:   [ byte 3 ][ byte 2 ][ byte 1 ][ byte 0 ]
Byte enable:    BE3       BE2       BE1       BE0
```

If `BE1` is asserted, only byte 1 is written; other bytes remain unchanged. Names and polarities of byte enables depend on the bus. If a memory chip does not support per-byte writes, the controller may have to perform read-modify-write: read the whole word, modify the target byte, and write the full word back. This requires synchronization to avoid lost updates when multiple agents access memory.

## 17. Combining Multiple Chips to Expand Capacity

There are two basic expansion methods:

### Increasing word count (depth expansion)

Combine multiple chips of the same data width, with each chip handling a range of addresses. Higher address bits feed an external decoder to activate the right chip via chip select.

Example combining two `256 × 8` chips into `512 × 8`:

- Each chip has 256 words, requiring 8 internal address bits.
- The 9th address bit selects chip 0 or chip 1.
- Both chips share the lower 8 address bits and the 8-bit data bus.
- A decoder uses the upper address bit to generate appropriate `CS#` signals.

### Increasing word width (width expansion)

Connect multiple chips in parallel to widen the data bits for the same address.

Example combining two `256 × 8` chips into `256 × 16`:

- Both chips receive the same address.
- One chip supplies the low byte D[7:0].
- The other chip supplies the high byte D[15:8].
- Select and read/write signals are coordinated so both chips operate together.

### Combining both

Chips can be arranged in rows and columns to expand both depth and width. Ensure chips are selected properly, the bus has no contention, and timings across chips are compatible.

## 18. Memory Map and Address Decoding

The CPU issues addresses within an address space. The system uses a decoder to determine whether an address region belongs to RAM, ROM, devices, or reserved space.

Example of how a 16-bit address space might be partitioned:

| Illustrative Address Range | Device |
|---|---|
| `0x0000–0x7FFF` | RAM |
| `0x8000–0xBFFF` | ROM/Flash |
| `0xC000–0xC0FF` | Memory-mapped I/O device registers |
| `0xC100–0xFFFF` | Reserved or other devices |

The decoder inspects upper address bits to generate chip selects for each region. Inside a chip, the remaining bits select the specific location. If two devices are simultaneously enabled for an address and both drive the bus, bus contention or corrupted data can occur.

Memory-mapped I/O uses the same load/store address space to access device registers. However, I/O accesses can have side effects and require different memory ordering or cache attributes than normal RAM.

## 19. Design Example: A 32 × 8 Memory Array

Design a memory array with 32 words, each 8 bits wide.

### Step 1: calculate address bits

\[
Address\ bits = \log_2 32 = 5
\]

There are 5 address lines `A4..A0` and 8 data lines `D7..D0`.

### Step 2: row selection

A 5-to-32 decoder takes `A4..A0` and activates one of 32 wordlines. Each wordline connects to 8 bit cells in the row.

### Step 3: read

When `CS#` and `OE#` are active and `WE#` is inactive, the selected row connects cells to bitlines. Sense amplifiers produce 8 data bits and output drivers place them onto the bus.

### Step 4: write

When `CS#` and `WE#` are active, the controller drives 8 bits of data in. Write drivers force bit levels onto bitlines; the selected wordline permits updating the 8 cells in the word.

### Step 5: verify

- Capacity: \(32\times8=256\) bits = 32 bytes.
- Valid address codes: `00000` to `11111`.
- Decoder outputs: 32.
- Data bits per word access: 8.
- Only one wordline is selected in a basic access.

## 20. Common Mistakes When Designing and Reading Schematics

**Confusing address bit count with data width.** 5 address bits select 32 words; an 8-bit data bus indicates each word has 8 bits.

**Confusing `OE#` with `WE#`.** Output enable allows the chip to drive data out; write enable allows updating contents. Wrong activation can cause unintended writes or bus contention.

**Failing to check signal polarity.** Active-high `WE` and active-low `WE#` have opposite active levels.

**Allowing multiple chips to drive the data bus simultaneously.** Unselected chips must release the bus or be isolated via mux/buffer circuits.

**Sampling data too early.** Changing the address does not mean output data is already valid; required access time and setup must be awaited.

**Changing address/data too early during a write.** Violating setup/hold or write pulse width can corrupt data.

**Assuming DRAM needs no restore after a read.** Traditional DRAM reads alter cell charge; sense amplifiers and control circuits must restore it.

**Assuming SRAM needs zero power.** SRAM does not need periodic refresh, yet still requires power to retain state and consumes static/leakage current.

**Using asynchronous SRAM signals to describe DDR.** DDR has its own command protocol, clocks/strobes, and timings; it cannot be reduced to simple `CS#`, `OE#`, `WE#`.

## 21. Workflow for Analyzing a Memory Interface

1. **Read organization:** determine depth, width, total capacity, and valid addresses.
2. **Identify cell/array:** latch, flip-flop, SRAM, or DRAM; number of banks/rows/columns if specified.
3. **Separate signals:** mark address, data, and control; determine data bus direction during read/write.
4. **Check polarity:** active-high or active-low; when is the chip selected?
5. **Trace a read:** identify stable address, enable signals, access time, and sampling instant.
6. **Trace a write:** identify input data, write pulse, setup/hold, and write completion instant.
7. **Check the bus:** ensure only one driver is active and turn-around time is adequate.
8. **Check timing:** cross-check datasheet, clock, and controller timing budget.
9. **Check chip expansion:** verify decoder, chip select, byte enable, and memory map regions.
10. **Verify:** read/write test patterns, check data, and observe signals with an appropriate logic analyzer or simulator.

## Self-Check Questions

1. How do latches and flip-flops differ in how they respond to control signals?
2. How many bits of capacity does a `64 × 16` memory have, and how many address bits does it require?
3. What role does the address decoder play in a memory array?
4. How do a wordline and a bitline differ?
5. Distinguish address bus, data bus, and control signals.
6. In an active-low asynchronous SRAM, what operation do `CS#=0`, `OE#=0`, `WE#=1` indicate?
7. Why must an unselected chip release the data bus while another chip is reading?
8. How do SRAM and DRAM differ in storage element and refresh?
9. Why does a traditional DRAM read require restoring data?
10. What time intervals do setup time, hold time, and access time describe?
11. Combining two `256 × 8` chips to build `512 × 8` requires how many extra chip-select address bits?
12. Why cannot the `CS#/OE#/WE#` pin table of asynchronous SRAM be applied directly to DDR SDRAM?

### Answer Hints

- Latches are level-sensitive to enable; flip-flops typically sample on a clock edge.
- `64 × 16` has 1,024 bits = 128 bytes; 64 words require 6 address bits.
- The decoder converts an address code into a select signal for the right row or group of locations.
- Wordline selects a row; bitline carries data along a column.
- Address selects the location, data carries the value, and control defines the operation and timing.
- This is a read cycle: chip selected, output enabled, and write disabled.
- If two drivers drive opposite levels, bus contention can corrupt data and cause large currents.
- SRAM uses feedback latches and no periodic refresh; DRAM uses capacitors and requires refresh.
- Cell charge changes when read, so the value must be restored after sensing.
- Setup/hold are stability requirements around a latching event; access time is delay until output becomes valid.
- 1 upper address bit is needed to select one of the two chips.
- DDR uses a synchronous protocol with command/address, clocks, strobes, and its own timing rules.

## Key Takeaways

Registers store a group of bits using latches or flip-flops; memory arrays organize many words into rows and columns and use decoders to select locations. The address bus specifies where to access, the data bus carries values, and control signals decide whether the chip is selected and whether a read or write occurs. In typical asynchronous SRAM, `CS#`, `OE#`, and `WE#` are usually active-low; reading requires output enable and write disable, while writing requires write enable with stable address/data meeting timing. Wordlines open a row of cells, bitlines transfer signals, and sense amplifiers resolve read data. SRAM uses feedback latches and needs no periodic refresh; DRAM uses capacitors, requiring refresh and restore after reads. Always check polarity, setup/hold, access time, and high-impedance states to avoid misreads or bus contention. For DDR and synchronous memory, adhere to the controller/chip's specific command protocol and timing.
