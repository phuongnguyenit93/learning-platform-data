# Interfaces and Contracts Across Layers: ISA, ABI, API, and Protocols

## 1. Why Do Systems Need Interfaces?

A program does not operate in isolation. Source code calls libraries, libraries coordinate with the operating system, the operating system drives the CPU and devices, and networked programs exchange data with other machines. Every boundary needs a set of rules so both sides understand each other.

That set of rules consists of an **interface** and a **contract**. An interface specifies how one component interacts with another; a contract also defines meaning, preconditions, outputs, errors, and the responsibilities of both sides.

Four concepts commonly appear at different layers:

- **ISA (Instruction Set Architecture):** the contract between low-level software and the processor. An ISA specifies machine instructions, registers, memory access semantics, exceptions, and architectural state.
- **ABI (Application Binary Interface):** the binary-level contract between compiled components. An ABI specifies how functions are called, arguments passed, results returned, data laid out, and programs linked.
- **API (Application Programming Interface):** the interface a library, operating system, or service exposes to other programs. An API describes callable operations and how to use them.
- **Protocol:** the set of rules enabling entities to exchange messages, typically over a network or communication channel. A protocol defines data formats, message ordering, state transitions, and error handling.

These layers are related yet non-interchangeable. A program may call the right API yet fail to run if the ABI is incompatible; two machines may use the same high-level API yet must obey the same protocol to communicate across a network.

In **Computer Science System Foundations**, distinguishing these contracts connects computer architecture, compilation, operating systems, libraries, network programming, and software compatibility.

## 2. Four Interface Types at Different Boundaries

| Concept | Primary Boundary | What Does It Govern? | Examples |
|---|---|---|---|
| ISA | Low-level software ↔ CPU | Machine instructions and architectural state | x86-64, AArch64, RISC-V |
| ABI | Compiled binary components ↔ each other | Calling conventions, data layout, linking | System V AMD64 ABI, Windows x64 ABI |
| API | Application code ↔ library/service | Operation names, data types, usage semantics | POSIX `read()`, C++ standard library |
| Protocol | Peers ↔ each other over a channel | Message format, ordering, state, errors | TCP, HTTP, DNS, TLS |

You can visualize an application's path:

~~~mermaid
flowchart TD
    APP["Application code"]
    API["API: operations and semantics"]
    ABI["ABI: binary conventions"]
    ISA["ISA: CPU instructions and state"]
    CPU["CPU microarchitecture executes instructions"]
    PROTO["Protocol: messages exchanged with peer"]
    APP --> API --> ABI --> ISA --> CPU
    APP --> PROTO
~~~

This diagram illustrates conceptual boundaries. In real programs, an API may call multiple libraries; libraries may invoke system calls; protocols are encoded into bytes and sent across multiple network layers. One interface can sit inside another.

## 3. ISA: Contract Between Software and the CPU

An **Instruction Set Architecture (ISA)** is the set of architectural rules software can rely on when executing instructions on a CPU. An ISA defines the machine model visible to software, not the complete physical construction of the CPU.

An ISA typically specifies:

- Instructions and instruction encodings.
- Architectural registers, their widths, and their roles.
- Addressing modes and effective address calculation.
- How load/store instructions access memory.
- Arithmetic rules, status flags, and overflow handling.
- Memory models, ordering visibility of certain operations, and atomic semantics.
- Exception, interrupt, and privilege-level transition mechanisms.
- Properties such as endianness or architecturally defined extensions.

For instance, an add instruction in an ISA might take two operands from registers and write the result to a destination register. The ISA specifies the architectural result and side effects; a concrete CPU may implement it through many internal steps.

### 3.1. ISA Examples

Three common ISAs:

- **x86-64:** the 64-bit extension of the x86 family; widely used in servers and personal computers.
- **AArch64:** the 64-bit execution state of the Arm architecture; found in mobile devices, laptops, and servers.
- **RISC-V:** an open ISA with a small base instruction set and optional extensions.

A program compiled into x86-64 machine code cannot be executed directly by an AArch64 CPU merely because both have 64-bit registers. Machine code must match the target CPU's ISA or be translated by a compatibility/emulation layer.

### 3.2. ISA vs. Microarchitecture

The ISA is the contract visible from software. **Microarchitecture** is how a CPU implements that contract.

Two CPUs can both support x86-64 while differing in:

- Number of cores and hardware threads.
- Pipelines and pipeline depth.
- Cache sizes and organization.
- Branch prediction and out-of-order execution.
- Number of execution units and instruction throughput.
- Power draw and performance.

A program conforming to the ISA runs correctly on both CPUs, even if execution times differ. Software may only rely on behavior published in the ISA; internal pipeline details must not be treated as a stable contract.

## 4. ABI: Contract Between Binary Components

An **Application Binary Interface (ABI)** specifies how compiled components interoperate at the machine level. An ABI allows a library function to be called by a separately compiled program, provided both adhere to the same conventions.

An ABI typically covers:

- **Calling convention:** whether arguments are passed in registers or on the stack, and where return values are placed.
- **Register convention:** which registers the caller must preserve and which the callee must restore.
- **Stack convention:** stack frame layout, stack alignment, and return-address rules.
- **Data layout:** data type sizes and alignments, struct padding, and representation of special types.
- **Symbol convention:** symbol naming rules, name mangling, and visibility.
- **Object/binary format:** object file format, relocations, and linking rules.
- **Dynamic linking:** how shared libraries are located and loaded.
- **Runtime conventions:** exception unwinding, thread-local storage, or other runtime rules.
- **System-call convention:** how programs pass requests from user mode into the kernel on a given platform.

Not every ABI document bundles all of these into a single specification, yet all belong to a platform's binary compatibility surface.

## 5. Calling Convention: Passing Arguments and Returning Results

Consider the C function:

~~~c
long add(long a, long b) {
    return a + b;
}
~~~

At the source level, we see two parameters `a`, `b` and one return value. At the ABI level, the compiler must decide:

- Where is `a` placed upon entering the function?
- Where is `b` placed?
- Is the result returned via a register or memory?
- Which registers may the function freely modify?
- How must the stack be aligned?
- How do caller and callee coordinate the return address?

For example, under the System V AMD64 ABI commonly used on Linux x86-64:

- The first six integer or pointer arguments are typically passed in `RDI`, `RSI`, `RDX`, `RCX`, `R8`, `R9`.
- Qualifying integer return values typically go in `RAX`.
- Certain registers like `RBX`, `RBP`, `R12`–`R15` are callee-saved.
- Registers like `RAX`, `RCX`, `RDX`, `RSI`, `RDI`, `R8`–`R11` are caller-saved.
- The stack must meet ABI alignment requirements at call boundaries.

This is a convention of one specific ABI, not a universal rule for every x86-64 CPU. The Windows x64 ABI uses different argument registers and shadow space rules.

### 5.1. Caller-Saved vs. Callee-Saved

- **Caller-saved:** if the caller still needs a register's value after the call, the caller must save it before calling.
- **Callee-saved:** if the callee uses any register in this group, the callee must restore its original value before returning.

These conventions allow independently compiled functions to interoperate without clobbering each other's state. If one side follows a different ABI, arguments may be misread or preserved registers overwritten.

## 6. ABI Also Governs Data Layout

An ABI is not just function-calling rules. It also specifies how data is laid out in memory.

Example:

~~~c
#include <stdint.h>

struct Record {
    uint8_t  kind;
    uint32_t length;
    uint16_t flags;
};
~~~

The compiler may insert padding between fields to satisfy alignment requirements. Therefore, the total size of `struct Record` does not necessarily equal the sum of its field sizes.

Two programs need matching layout conventions when sharing structs across:

- Shared libraries.
- Shared memory.
- Fixed-format binary files.
- Communication between separately compiled native components.

Never assume `sizeof(struct)` is identical across all compilers, architectures, and ABIs. When data must remain stable across platforms or over time, define an explicit serialization format rather than dumping raw struct layouts to files or sending raw struct bytes over a network.

### 6.1. C and C++ Name Mangling

C++ allows multiple functions with the same name but different parameter lists (overloading). Compilers typically encode function names together with type information into symbol names—called **name mangling**—so the linker can distinguish them.

The `extern "C"` linkage specifier requests C-style linkage for a declaration, typically producing unmangled symbol names compatible with C code:

~~~cpp
extern "C" int calculate(int value);
~~~

However, `extern "C"` alone does not guarantee ABI compatibility across arbitrary compilers, operating systems, or architectures. Data type rules, struct layouts, calling conventions, and runtimes must still match.

## 7. Same ISA, Different ABI Can Still Break Binary Compatibility

An x86-64 machine can run either Linux or Windows. Both use the x86-64 ISA, yet native programs are typically built for their respective OS's ABI, executable format, system libraries, and system-call interface.

For example:

- Linux x86-64 programs typically use ELF and the System V AMD64 ABI.
- Windows x64 programs typically use PE/COFF and the Windows x64 calling convention.
- System libraries and system-call mechanisms also differ.

Thus, sharing an ISA does not mean a binary runs unmodified across all operating systems. The ABI, executable format, runtime, and OS services must match, or a compatibility layer / virtual machine must provide an alternative environment.

## 8. System Call ABI: Boundary Between User Mode and Kernel Mode

Applications normally call library or OS APIs. For certain operations, the library forwards requests down to the kernel through a **system call**.

Distinguish three things:

1. **API:** the interface application code calls, such as POSIX `read()`.
2. **Library wrapper:** the library function performing checks/adaptations and preparing arguments.
3. **System-call ABI:** the rules for passing the syscall number, arguments, and retrieving results when entering the kernel on a specific platform.

On Linux x86-64, the `syscall` instruction uses a specific register convention for the syscall number and arguments. That is the platform's system-call ABI, distinct from standard C function calling conventions. Other architectures use their own kernel-entry instructions and register conventions.

Not every API maps one-to-one to a single system call. A library may do part of the work in user space, invoke multiple system calls, use mechanisms like vDSO, or apply platform-specific optimizations.

## 9. API: The Interface Programs Use

An **Application Programming Interface (API)** describes the operations a component provides to another component. An API can be:

- A library API, such as functions in the C standard library.
- An OS API, such as POSIX.
- A framework API, such as a runtime interface.
- A network service API, such as an HTTP endpoint.
- An internal API between modules within one application.

A good API does more than list function names and parameter types. It must define usage semantics.

An API contract typically specifies:

- Operation names, parameters, data types, and return values.
- Valid input preconditions.
- Side effects and state mutations.
- Error rules and how error codes are retrieved.
- Data ownership, buffer lifetimes, and deallocation rules.
- Behavior under concurrent or multi-threaded calls.
- Timeouts, retries, and resource limits.
- Cross-version compatibility.

If documentation only writes `send(data)` without stating whether data is copied or referenced, callers might free buffers too early or hold memory longer than needed.

## 10. POSIX API Example: `read()`

A familiar API on Unix-like systems is `read()`:

~~~c
#include <unistd.h>
#include <errno.h>
#include <stdio.h>

ssize_t n = read(fd, buffer, capacity);

if (n > 0) {
    // n bytes were read.
} else if (n == 0) {
    // EOF: no more bytes to read at this time.
} else {
    // Error; errno describes the cause.
    perror("read");
}
~~~

The contract of `read()` has several crucial details:

- It attempts to read up to `capacity` bytes from a file descriptor.
- A positive return value indicates the actual bytes read, which can be fewer than requested.
- When `capacity` is greater than 0, `0` typically indicates EOF on a file or stream.
- `-1` indicates an error; `errno` provides error details.
- Some situations may return `EINTR`; the program must handle it per application requirements.
- On sockets or pipes, a single read does not necessarily correspond to one application-protocol message.

This shows how an API contract includes both success behavior and edge cases. Knowing just the function signature is not enough to use it safely.

## 11. How Do APIs and Protocols Differ?

An API describes the operations a caller wants to perform. A protocol describes how peers exchange data to execute or coordinate those operations.

For example, a payment API might expose:

~~~text
createPayment(account, amount, currency)
~~~

When executed over a network, client and server must agree on a protocol:

- What message format encodes the request?
- How are account, amount, and currency represented?
- Which method and path are used?
- Which status codes and response bodies does the server return?
- How are authentication, timeouts, retries, and idempotency handled?

A network API is typically layered atop one or more protocols. A REST API may use HTTP; an RPC API may use gRPC over HTTP/2; other systems may use custom binary protocols.

The boundary between API and protocol is not always absolute: network API docs often describe both endpoints and parts of the wire format. What matters is distinguishing the caller's operation view from byte-exchange rules between peers.

## 12. Protocols Govern Messages and Exchange State

A network protocol typically specifies:

- **Framing:** how message start and end boundaries are determined.
- **Encoding:** how numbers, strings, optional fields, and binary data are serialized.
- **Message types:** request, response, acknowledgment, or control message kinds.
- **State machine:** which messages are valid in each connection state.
- **Ordering:** required message order or sequence numbers.
- **Error handling:** error codes, retries, connection closing, and recovery.
- **Timeout/liveness:** wait thresholds and how dead peers are detected.
- **Security:** authentication, integrity, confidentiality, and replay protection where needed.
- **Versioning:** how versions are negotiated or kept compatible.

TCP provides an ordered byte stream, not application-level message boundaries. If an application sends two messages back-to-back, the receiver might read them in one `read()` or across multiple `read()` calls. Application protocols must define framing, such as length prefixes, delimiters, or explicit frame headers.

## 13. HTTP Example: API Above, Protocol Below

A client may invoke a high-level API such as:

~~~text
client.get("/v1/users/42")
~~~

The HTTP library translates the call into bytes conforming to HTTP. Conceptually, an HTTP/1.1 request looks like:

~~~http
GET /v1/users/42 HTTP/1.1
Host: example.test
Accept: application/json
~~~

The server responds per HTTP rules, e.g., with a status code, headers, and body. The body may contain JSON:

~~~json
{
  "id": 42,
  "name": "Lan"
}
~~~

The API client may return a `User` object to application code, while the wire protocol uses bytes, headers, and bodies. The API abstraction spares the app from assembling raw HTTP bytes, yet designers must still understand timeouts, status codes, retries, payload sizes, and error handling.

## 14. How an Operation Crosses Multiple Contracts

Consider a program sending an HTTP request to a server.

1. Application code calls the HTTP client API, e.g., `client.get(url)`.
2. The API defines parameters, response types, exceptions, and timeouts.
3. The compiler emits a function call adhering to the linked library's ABI.
4. The library builds request bytes conforming to the HTTP protocol.
5. The library calls a socket API like `send()` or an async equivalent.
6. The library wrapper forwards the operation into the kernel via the system-call ABI.
7. The kernel uses ISA-defined mechanisms to execute code, manage memory, schedule, and run the network stack.
8. The network stack encapsulates data via TCP/IP and the NIC sends frames.
9. The server receives bytes, parses the protocol, and invokes the corresponding server-side API handler.
10. The response travels back through the layers; the client turns protocol results into API types.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant API as HTTP client API
    participant Lib as Library / ABI
    participant Kernel as Kernel / system call
    participant Net as TCP/IP and NIC
    participant Peer as Remote server

    App->>API: get(url)
    API->>Lib: Function call per ABI
    Lib->>Lib: Build HTTP request bytes
    Lib->>Kernel: Socket API / system call
    Kernel->>Net: Push data into network stack
    Net->>Peer: Send data per network protocol
    Peer-->>Net: HTTP response bytes
    Net-->>Kernel: Received data
    Kernel-->>Lib: Socket read result
    Lib-->>API: Parse response
    API-->>App: Object / response / error
~~~

The ISA is neither a network layer nor an application API. It is the foundational contract allowing the CPU to execute local steps; the protocol is the exchange contract between two peers. This example shows how one high-level operation crosses multiple distinct interfaces.

## 15. Contracts Are More Than Format: Semantics and Lifecycle

An interface can be syntactically valid yet still misused if two sides disagree on semantics.

Questions a contract must answer:

| Aspect | Questions to Clarify |
|---|---|
| Inputs | Which values are valid? Are there size limits? |
| Outputs | What does the result represent? Can it be partial? |
| Errors | Are errors returned via codes, exceptions, or responses? Can they be retried? |
| Ownership | Who allocates and who frees buffers? |
| Timing | From what point is a timeout measured? |
| Concurrency | Can calls run in parallel? Is ordering guaranteed? |
| Idempotency | Does re-sending the same request repeat side effects? |
| Security | Who is authorized to call? Is data authenticated and protected? |
| Resources | Are there quotas, rate limits, or connection caps? |

For instance, an API `transfer(amount)` may accept the right numeric type yet remain underspecified without defining currency units, rounding, limits, idempotency, and timeout behavior.

## 16. Source Compatibility, Binary Compatibility, and Protocol Compatibility

"Compatibility" must be specified with respect to a layer.

| Compatibility Type | Meaning | Examples of Breaking Changes |
|---|---|---|
| Source compatibility | Old source code still compiles against the new API | Deleting a function, renaming, changing parameter types |
| Semantic/API compatibility | Old code still gets the behavior promised by the contract | Changing default behavior or error semantics |
| ABI compatibility | Old binaries still call the new library per conventions | Changing calling conventions or public struct layout |
| Protocol compatibility | Old and new peers can still communicate | Changing framing or interpreting fields incompatibly |

A change can preserve source compatibility while breaking the ABI. For example, a header keeps the same function name while changing the layout of a struct passed across a library boundary. Recompiled code works, yet old binaries read corrupted data.

Likewise, a server might keep an endpoint while altering the meaning of a JSON field; old clients still send valid requests yet experience different behavior. Compatibility checks must examine both syntax and semantics.

## 17. Versioning and Evolving Contracts

Software evolves while components are rarely upgraded simultaneously. Contracts need an evolution strategy.

Common practices include:

- Adding optional fields with well-defined defaults.
- Preserving the meaning of existing fields.
- Never reusing retired field numbers or reserved names.
- Defining how unrecognized fields are handled.
- Providing version or capability negotiation when necessary.
- Maintaining deprecation windows and end-of-support policies.
- Testing old clients against new servers and vice versa.

Not every protocol should ignore unknown fields. Some formats allow skipping non-critical extensions; control or security-relevant fields may need to be rejected if unrecognized. Behavior must be specified in the protocol.

Semantic versioning helps communicate library API changes, yet does not automatically guarantee ABI or protocol compatibility. Explicit compatibility policies are needed at each layer.

## 18. Common Mistakes at Interface Boundaries

- **Confusing ISA with ABI:** CPUs sharing an ISA can still be binary-incompatible due to differing ABIs and operating systems.
- **Confusing API with ABI:** APIs describe programming-level usage; ABIs describe binary interoperability.
- **Confusing network APIs with protocols:** a client API can hide wire details, yet peers still must obey the protocol.
- **Assuming identical struct layouts:** padding, alignment, type sizes, and endianness can differ.
- **Assuming one `read()` receives a whole message:** TCP is a byte stream; framing and read loops are required.
- **Ignoring return values and errors:** operations can partially complete or fail.
- **Changing semantics without changing versions:** older peers can misinterpret messages even when parsing succeeds.
- **Holding buffers too briefly or freeing too early:** another component may still reference the memory.
- **Relying on microarchitectural details:** optimizations relying on behavior not guaranteed by the ISA can break on other CPUs.
- **Assuming valid syntax implies authorization:** authentication and permission checks must still be enforced.

## 19. Inspecting and Observing Contracts

Different tools inspect different layers on Linux:

| Tool | Used to Inspect |
|---|---|
| `objdump -d program` | Machine instructions and compiler-generated code |
| `readelf -h -l -s program` | ELF headers, segments, and symbols |
| `nm -D library.so` | Symbols exported by a shared library |
| `ldd program` | Shared libraries an executable depends on (use only on trusted binaries) |
| `strace -f ./program` | System calls and return results |
| `curl -v URL` | HTTP-level requests and responses |
| `tcpdump` or Wireshark | Network packets and protocol flows |

These tools answer different questions:

- If a program fails to start due to a missing symbol, check the binary format, dynamic linker, and ABI.
- If a function receives wrong argument values, check calling conventions and data types across the ABI boundary.
- If an API returns an error, check the API contract and error codes.
- If two services fail to communicate, check DNS, connectivity, framing, versions, and protocol state.
- If a message is valid yet rejected, check authentication, authorization, and business rules.

Do not infer a bug at one layer solely from symptoms at another. For example, HTTP 500 does not prove TCP failed; an undefined symbol error usually stems from binary linking, not the CPU's ISA.

## 20. Process for Designing a Durable Interface

When designing a library, module, or service, follow these steps:

1. Identify the two components and the boundary across which they communicate.
2. Identify the contract layer: ISA, ABI, API, or protocol.
3. Specify data, types, encodings, limits, and ordering.
4. Specify success behavior, errors, timeouts, and edge cases.
5. Define resource ownership, buffer lifetimes, and concurrency safety.
6. Define security requirements and input validation.
7. Establish versioning and compatibility policies.
8. Provide documentation, examples, and contract tests.
9. Test across relevant versions, compilers, operating systems, or peers.
10. Monitor errors at the exact boundary using logs, traces, and observability tools.

For public ABIs, exercise extra caution when altering layouts or calling conventions because released binaries can persist for years. For network protocols, account for clients and servers deploying on independent schedules.

## 21. Key Takeaways

- An ISA specifies machine instructions and architectural state software uses to control the CPU.
- Microarchitecture is how a CPU implements an ISA; many different CPUs can implement the same ISA.
- An ABI specifies how binaries interoperate: calling conventions, registers, stack, data layout, symbols, and linking.
- Sharing an ISA does not guarantee binary compatibility if the ABI, executable format, or OS environment differs.
- An API describes operations exposed by a library, OS, or service, along with semantics and error handling.
- A protocol defines how peers exchange messages: framing, encoding, state, ordering, and errors.
- A single high-level operation can cross API, ABI, system-call ABI, ISA, and multiple protocols at different layers.
- Contracts must specify data, semantics, ownership, timeouts, concurrency, and security.
- Source, ABI, and protocol compatibility are separate properties; a safe change at one layer can break another.
- Designing durable interfaces requires versioning, contract testing, and observability at the right boundaries.
