# The Stored-Program Model and von Neumann Architecture

## Why Does a Computer Need the Stored-Program Model?

A computer is a system that executes instructions to transform data. To do that, the hardware needs a way to represent a program, a place to store both the program and data, and a mechanism for the processor to fetch each instruction and carry it out. The **stored-program model** solves this problem by storing program instructions in memory as binary values just like data.

This idea forms the foundation of the von Neumann architecture. Instead of designing separate circuitry for every program, a computer can load a different program into memory and use the same processor to execute it. The hardware provides basic operations; the program determines which combination of operations is performed and in what order.

Within computer system foundations, this model helps explain the relationship between binary representation, the CPU, memory, I/O devices, and how the operating system loads and manages programs. It is also the starting point for understanding memory performance, caches, and architectural variants in modern computers.

## The Stored-Program Model

In the stored-program model, **both instructions and data are represented as bits and stored in the memory system**. The CPU reads an instruction from memory, decodes its meaning, fetches the required operands, performs the operation, and writes the result back to registers or memory.

A program is therefore not an abstract entity outside the computer when it runs. Once loaded, the program has a concrete representation in memory. The CPU uses a special register, commonly called the **Program Counter (PC)**, to determine the address of the next instruction to fetch.

Core characteristics of the model include:

- **Instructions are stored in memory:** the program's machine code occupies addressable memory locations.
- **Data is also stored in memory:** constants, variables, buffers, and data structures are represented by bits in memory.
- **The CPU executes in a cycle:** the CPU fetches an instruction, decodes it, executes it, and moves to the next instruction, unless a branch, function call, interrupt, or event alters control flow.
- **Programs can be replaced without changing the CPU:** loading a different sequence of instructions causes the same hardware to perform a different task.
- **Addresses enable organized access:** the CPU and related components use addresses to specify the location of instructions or data to read or write.

The fact that instructions and data are both represented as bits does not mean the CPU confuses them. The CPU interprets a region of bits as an instruction when fetching it through the instruction execution path; it interprets bits as data when an instruction requests reading or processing that value. The usage context and instruction set determine the interpretation.

## Components in the von Neumann Architecture

The classical von Neumann architecture describes a system consisting of a CPU, memory, input/output devices, and the interconnection system between them. In the basic model, instructions and data reside in the same memory space and share a communication path to exchange information with the CPU.

~~~mermaid
flowchart LR
    CPU["CPU<br/>Control Unit · ALU · Registers"]
    MEM["Memory<br/>Instructions and data"]
    IO["I/O Devices<br/>Keyboard · Display · Storage"]
    BUS["Interconnection System<br/>Address · Data · Control"]
    CPU <--> BUS
    BUS <--> MEM
    BUS <--> IO
~~~

The diagram above is a logical model for understanding data exchange flows. Real computers may use multiple buses, memory controllers, point-to-point links, or on-chip interconnection networks instead of a single physical bus.

| Component | Role | Examples or details |
|---|---|---|
| CPU | Executes instructions and coordinates processing | Control Unit, ALU, registers |
| Control Unit (CU) | Decodes instructions and issues control signals | Selects operations, controls read/write, coordinates execution steps |
| Arithmetic Logic Unit (ALU) | Performs arithmetic and logic operations | Add, subtract, AND, OR, compare, bit shift |
| Registers | Temporarily hold values the CPU needs to access quickly | PC, IR, general-purpose registers, status register |
| Main memory | Stores programs and data currently in use | RAM; contents are typically lost when power is off |
| Input/Output (I/O) devices | Exchange data with the external environment | Keyboard, display, storage drives, network interface card |
| Interconnection system | Transfers addresses, data, and control signals | Buses or high-speed interconnects |

### CPU: Where Instructions Are Interpreted and Executed

The CPU can be viewed through three main component groups:

1. **Control Unit** reads and decodes opcodes, then coordinates the necessary components to execute the instruction.
2. **ALU** handles arithmetic and logic operations. Some CPUs also include specialized units such as a floating-point unit or vector unit.
3. **Registers** hold operands, addresses, intermediate results, and execution status. Register access is typically faster than RAM access.

Several important registers in the instructional model:

- **PC (Program Counter):** holds the address of the next instruction to fetch. Its name and update behavior depend on the instruction set architecture.
- **IR (Instruction Register):** represents the instruction currently being decoded or executed in the basic CPU model.
- **General-purpose registers:** hold operands and intermediate results for CPU processing.
- **Status register (flags/status):** stores conditions such as zero result, carry, or overflow, depending on the architecture.
- **SP (Stack Pointer):** points to the top of the stack according to the architecture's convention.

In classical CPU diagrams, one may also encounter MAR (*Memory Address Register*) and MDR/MBR (*Memory Data Register/Memory Buffer Register*). MAR holds the address being accessed; MDR holds the data being exchanged with memory. This is a useful way to describe operating principles, though they are not necessarily software-visible register names on modern CPUs.

### Memory and the Interconnection System

Memory is organized into addressable locations. With **byte-addressable memory**, each address typically identifies one byte. A multi-byte value occupies multiple consecutive addresses; how bytes are combined into a number depends on the byte-ordering convention (*endianness*).

In the traditional bus model, three signal groups can be distinguished:

- **Address bus:** indicates the memory location or device the CPU wants to access. In the simple model, the CPU drives the address outward.
- **Data bus:** carries the content being read or written; usually supports bidirectional exchange.
- **Control bus:** carries signals such as read, write, completion acknowledgment, interrupt request, or ready status.

Address bus width affects how many locations can be addressed within a given space. Data bus width affects how much data can be transferred per exchange. However, actual memory capacity also depends on addressing design, controller limits, mapping schemes, and hardware configuration.

I/O devices can be accessed via **memory-mapped I/O**: device control registers appear within an address space that the CPU can read or write using memory operations. Some architectures also have a separate I/O port space. Therefore, one should not assume every device is accessed with the same RAM read/write instruction.

## The Fetch–Decode–Execute Cycle

The CPU executes programs through a cycle commonly called **fetch–decode–execute**. This model helps visualize how a sequence of bits in memory becomes hardware action.

~~~mermaid
flowchart TD
    A["PC determines instruction address"] --> B["Fetch: read instruction from memory"]
    B --> C["Send instruction to decode path"]
    C --> D["Decode: identify operation and operands"]
    D --> E["Fetch operands if needed"]
    E --> F["Execute: perform operation"]
    F --> G["Write-back: write result if needed"]
    G --> H["Update PC or handle control flow"]
    H --> A
~~~

A single instruction execution can be described by the following steps:

1. **Fetch:** the CPU uses the address in PC to request the instruction contents from memory. The instruction is placed into the decode stage or instruction register in the simple model.
2. **Update PC:** the CPU usually updates PC to point to the next sequential instruction. For fixed-length instructions, the update may add a fixed amount; for variable-length instructions, the CPU must determine the appropriate length. A branch instruction can replace PC with the target address.
3. **Decode:** the control unit identifies the opcode, operand types, and how to access operands.
4. **Fetch operands:** if the instruction needs data from registers, memory, or a device, the CPU performs the corresponding operations. Not every instruction needs to read RAM.
5. **Execute:** the ALU or appropriate functional unit performs the operation, computes an address, checks a condition, or handles control.
6. **Write-back:** the result is written to a register or memory as specified by the instruction.
7. **Move to the next step:** the CPU continues fetching the instruction at the new PC. If an interrupt or exception occurs, the CPU may transfer to the corresponding handler according to the architecture's mechanism.

This is a conceptual cycle. Modern CPUs often divide work into multiple stages and overlap instruction execution (*pipelining*). Some CPUs also issue or complete multiple instructions per cycle, perform speculation, and reorder execution internally. Even so, observable results must still obey the architectural rules that programs rely on.

### Example: Incrementing a Value in Memory

Suppose a hypothetical CPU has 4-byte instructions and supports the following instructions. This is pseudocode for an illustrative instruction set, not the syntax of a specific processor.

~~~asm
0x1000: LOAD  R1, [0x2000]   ; read value at address 0x2000 into R1
0x1004: ADD   R1, R1, #1     ; increment R1 by 1
0x1008: STORE [0x2000], R1   ; write R1 back to address 0x2000
0x100C: HALT                ; stop the illustrative program
~~~

Assume initially **PC = 0x1000**, memory location **0x2000** holds **41**, and instructions have a fixed length of 4 bytes. Main progression:

| Instruction | Action | State after execution |
|---|---|---|
| LOAD R1, [0x2000] | CPU reads data at 0x2000 | R1 = 41, PC = 0x1004 |
| ADD R1, R1, #1 | ALU adds 41 + 1 | R1 = 42, PC = 0x1008 |
| STORE [0x2000], R1 | CPU writes value in R1 to memory | M[0x2000] = 42, PC = 0x100C |
| HALT | CPU stops illustrative execution flow | Program terminates |

The example shows that the CPU fetches instructions starting from address region 0x1000 onward, while data is accessed at 0x2000. Both are addressable memory contents. The LOAD and STORE instructions describe how the program asks the CPU to exchange data; the CPU itself still uses the fetch-and-decode cycle to know what to do.

## Addresses, Instruction Representation, and Data

CPUs do not store programs as Vietnamese statements or C source code. A compiler or assembler translates the program into **machine code** matching the target architecture's instruction set. Each machine instruction has an encoding, usually consisting of an opcode and information about operands or addressing.

Examples of information types an instruction may encode:

- the operation to perform, such as addition or loading data;
- source and destination registers;
- an immediate value;
- an address or relative offset;
- the addressing mode, such as direct, register-indirect, or PC-relative.

Different architectures may use fixed-length or variable-length instructions, different numbers of registers, and different addressing modes. Therefore, an executable compiled for one CPU architecture does not run directly on another by default. A suitably compiled program, compatibility layer, or appropriate emulation/translation mechanism is required.

### Address Space and Byte Order

An address is a numeric identifier the CPU uses to specify a location to access. An address does not necessarily correspond directly to a directly visible standalone RAM cell: in modern systems, virtual addresses can be mapped through a **Memory Management Unit (MMU)** to physical addresses.

When storing multi-byte numbers, two common conventions are:

- **Little-endian:** the least significant byte is placed at the lowest address.
- **Big-endian:** the most significant byte is placed at the lowest address.

For example, consider the 32-bit number **0x12345678** stored starting at address **0x1000**:

| Address | Little-endian | Big-endian |
|---|---:|---:|
| 0x1000 | 0x78 | 0x12 |
| 0x1001 | 0x56 | 0x34 |
| 0x1002 | 0x34 | 0x56 |
| 0x1003 | 0x12 | 0x78 |

Byte order affects how multi-byte data is interpreted when exchanged between systems or reading binary files. It does not change the meaning of the stored-program model: both instructions and data remain encoded as bits, and the architecture's rules determine how those bits are interpreted.

## von Neumann Architecture vs. Harvard Architecture

Both the von Neumann architecture and the Harvard architecture describe how processors and memory are organized, but they differ in how memory for instructions and data is arranged.

| Criterion | von Neumann | Harvard |
|---|---|---|
| Instruction and data memory | Share a single memory space in the classical model | Have separate instruction and data memory or spaces |
| Access paths | Instructions and data can contend for the shared path | Instructions and data can be accessed simultaneously via separate paths |
| Address organization | Can share a common address space | Can have separate address spaces and access methods |
| Typical advantage | Flexible; relatively unified programming model and memory organization | Increases parallel access capability; each memory type can be optimized separately |
| Typical trade-off | Instruction and data accesses can compete for resources | Hardware and access model can be more complex |

In a pure Harvard architecture, instructions and data reside in separate spaces. Some microcontrollers use clearly separated program memory and data memory. This is useful when instructions and data must be read simultaneously or when the two memory types have different characteristics.

Many modern CPUs are more accurately described as **modified Harvard**. At the programming-model level, programs usually see a unified address space. Inside the CPU, however, the instruction cache (I-cache) and data cache (D-cache) near the core may be separated to support concurrent access. Lower-level caches or main memory may be organized as shared. Consequently, one should not conclude that a modern CPU must keep all instructions and data on a single RAM chip, or that separating I-cache and D-cache means it no longer uses the stored-program model.

## The von Neumann Bottleneck and Its Performance Impact

In the classical model, the CPU shares the communication path to memory for both fetching instructions and reading/writing data. If the CPU can process faster than memory can supply instructions and data, the CPU must wait. This limitation is commonly called the **von Neumann bottleneck**.

This bottleneck is not solely a bus-width issue. Performance also depends on access latency, bandwidth, memory parallelism, data layout, cache hit rate, and how well the CPU can hide waiting time. A program with many random memory accesses can be slow even if it performs few arithmetic operations.

Common techniques used to reduce CPU wait time include:

- **Memory hierarchy:** placing storage tiers with different speeds, capacities, and costs according to distance from the CPU, such as registers, L1/L2/L3 caches, RAM, and secondary storage.
- **Caches:** holding copies of recently used or likely-to-be-reused instructions or data. On a *cache hit*, the CPU avoids an access to a slower memory tier.
- **Splitting I-cache and D-cache:** allowing the CPU to fetch instructions and access data simultaneously at the core-adjacent cache level.
- **Prefetching:** predicting regions of data or instructions needed soon and loading them in advance to reduce wait time.
- **Pipelining and parallel execution:** overlapping processing stages or exploiting multiple execution units to increase the number of instructions completed per unit time.
- **Data-access-friendly layout:** improving spatial and temporal locality, such as sequentially processing contiguous elements instead of unnecessary scattered accesses.

Caches do not eliminate RAM, nor do they guarantee every access is fast. If required data is not in cache, the CPU must still fetch it from a lower tier. Therefore, performance analysis must consider both the amount of computation and how the program accesses memory.

~~~mermaid
flowchart TD
    R["CPU Registers<br/>Fastest · small capacity"] --> L1["L1 Cache"]
    L1 --> L2["L2 Cache"]
    L2 --> L3["L3 Cache if present"]
    L3 --> RAM["Main Memory (RAM)"]
    RAM --> SSD["Secondary Storage<br/>SSD or HDD"]
~~~

The diagram illustrates a common hierarchy order, not a mandatory configuration for every computer. Caches may be shared across cores or organized in different ways.

## How Does This Model Appear in the Operating System?

When a user launches a program, the operating system and program *loader* prepare the environment for the CPU to execute machine code. Depending on the system, the steps typically include:

1. Reading the executable file metadata and verifying its format and target architecture.
2. Creating an address space for the process and mapping code, data, heap, stack regions, and required libraries.
3. Loading needed contents from the file into physical memory or setting up mappings so contents are loaded on access.
4. Initializing state, including the execution entry point and stack.
5. Transferring control to the CPU at the program's entry point.

The CPU continues operating according to the instruction set rules. The operating system can pause one process and switch to another. During a *context switch*, the operating system saves the necessary CPU state of the current process—such as PC, registers, and management metadata—and restores the state of the next process. Thus, multiple processes can take turns using the CPU even though at any given moment each core executes one instruction stream in the standard architectural view.

Virtual address spaces give processes isolated address regions and support memory protection. The MMU and page tables translate virtual addresses into physical addresses and enforce access permissions. For instance, a code region can be marked read-only and executable, while a data region has read/write permissions. This organization supports process isolation and reduces the risk of one program accidentally overwriting another program's memory.

Thus, the stored-program model explains how the CPU fetches and executes instructions; the operating system adds program loading, address mapping, memory protection, and CPU time-sharing across processes.

## Common Misconceptions

- **"Instructions and data are identical in every situation."** Both are bits in memory, but the CPU interprets them according to context and instruction set rules. A bit sequence does not self-identify as opcode or data.
- **"The CPU always reads RAM for every instruction."** The CPU usually fetches data through cache levels. Many operands are already in registers; lower memory tiers are accessed only when needed.
- **"von Neumann means there is only one memory chip."** It is a logical organization model. Real systems can have multiple RAM modules, caches, controllers, and storage devices.
- **"Every instruction takes one CPU cycle."** Execution time depends on the instruction, microarchitecture, caches, pipeline, data dependencies, and many other factors.
- **"Modern computers abandoned the von Neumann architecture because they have separate I-cache and D-cache."** Many systems still preserve a programming model with a unified address space while using a modified Harvard structure inside the CPU.
- **"PC always increments by exactly one unit."** PC is updated according to instruction length and architectural rules; branches, function calls, interrupts, or exceptions can alter control flow.

## How to Apply This When Analyzing a System

When explaining a running program, you can sequentially ask:

1. Where is the program's machine code located in the address space, and how was it loaded?
2. Which instruction is PC currently pointing to? How will the next instruction be determined?
3. Does the instruction need operands from registers, cache, RAM, or an I/O device?
4. Which operation will the CPU perform, and where will it write the result?
5. Could memory access be limited by latency, bandwidth, or cache misses?
6. What access permissions do the OS and MMU enforce on that memory region?

These questions connect computer architecture to broader computer science topics: compilers generate machine code, operating systems load and schedule processes, memory systems govern performance, and I/O devices move data between the computer and the external environment.

## Key Takeaways

The stored-program model places programs and data in memory as bits so the CPU can fetch, decode, and execute instructions. The von Neumann architecture describes the classical organization in which instructions and data share a memory system and communication path. This model makes computers flexible because the same hardware can run many different programs.

As CPUs grew faster, supplying instructions and data became a performance-limiting factor. Caches, the memory hierarchy, pipelining, and prediction techniques help reduce wait times. Modern computers typically combine a von Neumann programming model with modified Harvard characteristics at the microarchitectural level. Understanding this distinction helps explain more accurately how a program is stored, executed, and optimized on real systems.
