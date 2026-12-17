# Distinguishing API, ABI, Protocols, and Data Formats

Two software components can "talk" to each other in multiple ways. A library provides functions for a program to call; a binary module must agree on how to pass arguments and return results; two services must agree on how to send messages; and exchanged data needs a representation that both sides understand. These contracts are related, yet they live at different layers: **API**, **ABI**, **protocol**, and **data format**.

This lesson belongs to the **ABI and Interoperability** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Language** module. Within this module, runtime refers to the runtime of programs and software in general, not belonging to any single programming language. This lesson focuses on interaction boundaries between components: from source code and binary modules within the same process to messages across processes or systems; explaining what must stay compatible, what can change, and how to test during upgrades.

After this lesson, you will be able to:

- Distinguish API, ABI, protocol, and data format by contract layer.
- Explain why two programs using the same API can still be binary-incompatible.
- Identify ABI elements such as calling conventions, symbols, type layouts, and ownership.
- Distinguish a protocol from transport and data format.
- Understand how FFI, dynamic linking, and plugin boundaries depend on the ABI.
- Analyze source compatibility, binary compatibility, and wire compatibility.
- Design safe versioning and upgrades across components.
- Choose the right type of testing for APIs, ABIs, protocols, and formats.

## 1. Four Layers of Interaction Contracts

When one component uses another, both sides must agree on how to invoke operations, pass data, or interpret messages. Contracts can be divided into four layers:

| Layer | Primary Question | Examples |
|---|---|---|
| **API (Application Programming Interface)** | With what operations does a programmer call or use the component? | Functions, methods, public types, interfaces, client libraries |
| **ABI (Application Binary Interface)** | Under what rules does compiled machine code call each other and exchange binary data? | Calling convention, symbols, registers/stack, struct layout, object format |
| **Protocol** | How do two endpoints exchange messages and control the communication session? | HTTP, DNS, TLS, RPC protocols, IPC protocols |
| **Data format** | How are bytes or data structures encoded and interpreted? | JSON, CBOR, Protocol Buffers, XML, CSV, binary file formats |

~~~mermaid
flowchart TD
    A["Component A wants to use Component B"] --> B["API: published operations and types"]
    B --> C["ABI: binary calling and representation rules"]
    C --> D["Protocol: message exchange rules"]
    D --> E["Data format: data representation"]
    E --> F["Bytes / values interpreted by the receiver"]
~~~

The diagram illustrates the questions to solve, not that every interaction passes through all four layers in strict order. A function call within the same process typically needs an API and an ABI, without needing a network protocol. Two services can use a protocol and a data format without sharing an ABI.

### 1.1. An Example Showing the Difference

Suppose an application needs to save a record:

- The API specifies a `save_record(record)` operation and a `Record` type.
- The ABI specifies where the function call passes pointers/arguments, how the return value is shaped, how the struct is aligned, and who frees memory.
- The protocol specifies which message the client sends to the server, how authentication works, and how timeouts and errors are represented.
- The data format specifies how fields of `Record` are encoded into JSON, protobuf, or a custom byte layout.

The same API can be implemented with different ABIs. The same protocol can carry many data formats. The same data format can be sent over multiple protocols or stored in files.

## 2. API: Contract at the Usage Level

An **API** describes what a component allows another party to use and how the caller requests that functionality. An API can include:

- Public functions and methods.
- Types, interfaces, constants, and enums.
- Parameter, return value, and error rules.
- Pre/postconditions, side effects, and resource lifecycles.
- APIs of libraries, operating systems, services, or devices.

API is a broad concept. In this lesson, when contrasted with ABI, API primarily refers to the contract visible to the source code author: operation names, data types, and usage semantics.

### 2.1. An API Is Not Just Function Signatures

Two functions with identical names and parameters can still have different API semantics. For example:

- A function may return a result immediately or merely acknowledge that the request was queued.
- A function may take ownership of a buffer or only borrow the buffer for the duration of the call.
- A function may throw an error, return an error code, or invoke a callback.
- A function may be thread-safe or restricted to a specific thread.
- A function may be safe to retry or produce non-idempotent side effects.

A good API must document behavior and constraints, not merely list functions.

### 2.2. Source-Level API

A source-level API is typically published via headers, interface declarations, packages/modules, documentation, or schemas. Developers use it to write and compile calling code.

Conceptual example:

~~~text
open_document(path) -> DocumentHandle
read_document(handle, buffer, capacity) -> ReadResult
close_document(handle) -> Result
~~~

These signatures show the names and shape of the operations, yet the documentation still needs to clarify:

- Which encoding does `path` use, and in which namespace is it resolved?
- Does the caller or the library own `buffer`?
- Can `ReadResult` represent partial reads and EOF?
- Can the handle be used concurrently from multiple threads?
- Can `close_document` fail or be called multiple times?

### 2.3. Service API

A service API may publish endpoints, operations, request/response schemas, and an error model. When invoked across processes or a network, a service API is typically realized via a specific protocol.

For instance, an API with a `CreateOrder` operation may be invoked over HTTP, a message broker, or IPC. The API describes the business capability; the protocol specifies how requests and responses are transmitted.

## 3. ABI: Contract at the Binary Level

An **ABI (Application Binary Interface)** specifies how compiled components interact at a level executable by the CPU, linker, loader, and runtime. The ABI matters when an executable calls a shared library, plugin, native module, system runtime library, or code compiled with another toolchain.

An ABI typically includes one or more of the following parts:

- Calling conventions and argument/return-value passing rules.
- Which registers are caller-saved or callee-saved.
- Stack frame, stack alignment, and cleanup rules.
- Size, alignment, padding, and layout of data types.
- Symbol naming, mangling, visibility, and symbol versioning.
- Representation of enums, booleans, floating-point values, pointers, and aggregates.
- Exception/unwind rules, RTTI, or object model rules if applicable.
- Ownership and allocator boundaries for memory/resources.
- Thread-local storage, callbacks, and cross-thread calling rules.
- Binary object formats and dynamic linking conventions.

An ABI depends on the CPU architecture, operating system, binary format, compiler/toolchain, and involved runtime. A library cannot simply claim "same ABI" without specifying the supported platform scope and version.

### 3.1. Calling Convention

The calling convention defines how both sides execute a function call at the machine level. It can specify:

- Which arguments are placed in registers.
- Which arguments are placed on the stack.
- Whether the return value resides in registers, memory, or via a hidden pointer.
- Which registers must be preserved.
- How the stack is aligned.
- Whether the caller or the callee is responsible for adjusting the stack.
- How variadic arguments are passed.

If caller and callee use incompatible calling conventions, the callee may read wrong arguments, return wrong results, or corrupt register/stack state.

### 3.2. Data Layout in an ABI

An ABI specifies how a data type is laid out in memory. Properties may include:

- Size of each scalar type.
- Alignment of the type.
- Offset of each field in a struct/record.
- Padding between fields or at the end of a struct.
- Representation of enums and bit-fields.
- Layout rules for unions, arrays, and aggregates.

For example, two compilers can parse the same source-level struct declaration yet produce different layouts if their ABIs, packing options, or targets differ. If one side writes a field at offset 8 and the other reads at offset 4, data is misinterpreted.

### 3.3. Symbols and Linking

When a binary references a library function, the linker/loader must locate the matching symbol. The ABI covers:

- Symbol names generated by the compiler.
- Whether the symbol is exported.
- Which symbol version is required.
- Which shared library provides the symbol.
- Relocation and load-address rules.

Changing a symbol name or removing an export can prevent older binaries from loading/linking, even if equivalent functionality still exists under a new name.

### 3.4. An ABI Is More Than Calling Conventions

Calling conventions are critical, but an ABI is broader. A function may be invoked properly yet still break at a later step if the two sides disagree on:

- Struct layout.
- Which allocator allocates and frees memory.
- Exception/unwind rules across module boundaries.
- Object/vtable layouts.
- Buffer ownership and lifetime.
- Symbol versions or runtime binaries.

## 4. Why Can the Same API Have Different ABIs?

Suppose a library publishes functions with identical names and signatures across two builds. Users' source code still compiles successfully, yet the new binary may be incompatible with a previously built executable.

Changes that can break an ABI include:

- Changing the calling convention.
- Changing the size or alignment of a public type.
- Adding a field to a struct directly allocated by callers.
- Reordering fields or changing field types.
- Changing how an aggregate is returned.
- Changing symbol naming/mangling or visibility.
- Changing object layouts or vtables.
- Changing the allocator/ownership contract across the boundary.

### 4.1. Source Compatibility vs. Binary Compatibility

| Scenario | Source Compatibility | Binary Compatibility |
|---|---|---|
| Add a new function, keep existing ones | Usually preserved | Usually preserved if existing symbols/layouts do not change |
| Rename a function while keeping implementation | Old source must be updated | Old binaries may fail to find the symbol |
| Add a field to a public struct | May require source edits depending on usage | May break ABI layout and size |
| Change internal implementation, keep API and ABI | Preserved | Can be preserved |
| Change calling convention | Source may still look identical | Breaks ABI |

These are general tendencies; exact outcomes depend on API design, compilation, and platform compatibility mechanisms.

### 4.2. Opaque Handles Reduce ABI Coupling

Instead of having callers allocate a struct with a public layout, a library can return an opaque handle:

~~~text
handle = library_create(config)
library_do_work(handle)
library_destroy(handle)
~~~

The caller does not know the object's internal layout. The library can alter internal structures without forcing callers to know fields or object sizes, provided function ABIs and handle semantics remain compatible.

Opaque handles do not eliminate all ABI issues, but they hide layout and centralize ownership on one side.

## 5. Cross-Language ABIs and FFI

A **Foreign Function Interface (FFI)** is a mechanism enabling a component written or compiled in one language/runtime environment to call a component in another environment. For FFI to work, both sides must agree on an ABI and how data types map between them.

Examples:

- A high-level runtime calling a native library.
- A native plugin dynamically loaded by a host.
- A separately compiled computation module called by an application.
- A system library providing an API to multiple languages.

### 5.1. Problems FFI Must Solve

| Issue | Question |
|---|---|
| Calling convention | Under what rules do both sides pass arguments and return results? |
| Type mapping | How do numbers, booleans, enums, structs, and strings correspond? |
| Memory ownership | Who allocates and who frees? Which allocator is used? |
| Lifetime | Until what point must buffers/handles remain alive? |
| Error mapping | How are exceptions, error codes, and panics/failures transferred across the boundary? |
| Callbacks | Which thread do callbacks run on, and can they nest? |
| Thread safety | Can native functions be called concurrently? |
| String encoding | Do strings use UTF-8, UTF-16, or another encoding? |
| Alignment | Do passed memory regions meet alignment requirements? |

### 5.2. The C ABI Is Commonly Used as a Boundary

A C ABI can serve as a relatively simple boundary across toolchains because it typically avoids language-specific object model details. Nevertheless, target platform, calling convention, type widths, struct layouts, symbol naming, and ownership must still be agreed upon.

One must not assume all compilers or platforms share a single unchanging C ABI. The exact supported ABI must be specified.

### 5.3. Why Can a C++ ABI Be Complex?

An ABI for a language with a rich object model may also need to specify:

- Name mangling.
- Class/struct layout and multiple inheritance.
- Vtables and virtual dispatch.
- RTTI.
- Exception propagation and unwind metadata.
- Template instantiation and symbol visibility.

Different toolchains or runtimes may be ABI-incompatible in these areas. A simple C boundary or protocol messages can reduce coupling when interoperating across different build environments.

### 5.4. Do Not Let Exceptions Arbitrarily Cross an FFI Boundary

Exceptions or error mechanisms specific to one runtime are not necessarily compatible with another runtime. The boundary should explicitly define how errors are transferred: error codes, status objects, result structures, or an agreed-upon ABI exception mechanism.

Similarly, memory should not be freed in runtime B using runtime A's allocator unless the ABI explicitly allows it. A common safe rule is that the allocating component also provides the corresponding deallocation operation.

## 6. Protocol: Message Exchange Contract

A **protocol** specifies how communicating parties exchange messages and which interaction states/flows they must follow.

A protocol can define:

- How sessions begin and end.
- Message types and valid sequences.
- Message framing or message boundaries.
- Handshake, authentication, and negotiation.
- Request/response or publish/subscribe patterns.
- Timeouts, retries, acknowledgements, and flow control.
- Error responses and session state.
- Version compatibility rules.

Protocols can run over TCP, UDP, QUIC, pipes, shared memory, or other transports. The transport provides how bytes are moved; the protocol defines the meaning and interaction rules of those bytes.

### 6.1. Protocol Is Not Synonymous with Transport

For example:

- TCP provides an ordered byte stream and reliable delivery at the transport layer.
- HTTP defines request/response semantics at the application layer.
- TLS provides channel security and authentication as configured.
- An RPC protocol may define methods, messages, status, and metadata.

HTTP can run over different transports depending on version; protocol and transport are distinct layers even when often implemented together.

### 6.2. Message Framing

If the transport is a byte stream, both sides must know where one message ends. A protocol may use:

- A length prefix.
- A delimiter.
- A fixed-size header containing payload length.
- Chunked framing.
- A frame structure with header and body.

Without agreed-upon framing, the receiver may merge two messages or split one message across multiple reads.

### 6.3. Protocol State Machine

A protocol may require a sequence such as:

1. Connect.
2. Handshake/version negotiation.
3. Authentication.
4. Send valid requests.
5. Receive responses or acknowledgements.
6. Close session.

If one side sends a message in an invalid state, the peer may reject it, close the connection, or return a protocol error.

## 7. Data Format: Data Representation Contract

A **data format** defines how data is represented as bytes or structures that can be stored/transmitted and decoded back.

Examples:

- JSON and XML: structured text formats.
- CSV: text representation of tabular data.
- CBOR: general-purpose binary format.
- Protocol Buffers: binary format with schema and field numbers.
- Avro: schema-based serialization format.
- Custom file formats: headers, chunks, indexes, and payloads following a defined structure.

### 7.1. What Questions Does a Data Format Answer?

- Which fields exist?
- What type is each field?
- Is a field required or optional?
- How are integers and floating-point numbers encoded?
- What encoding do strings use?
- How do null, missing, and default values differ?
- How are byte order, alignment, or field tags specified?
- How is the schema identified/versioned?

A data format does not dictate whether to send over TCP or write to a file. One format can be used across many transports and applications.

### 7.2. Format Is Not Synonymous with Schema

The format defines how representation works. The schema describes the structure and meaning of a specific kind of data. JSON is a format; a schema might specify that a JSON object must have `id`, `created_at`, and `status` with specific types and constraints.

One format can be used with many schemas. Conversely, the same logical schema can be represented in JSON, protobuf, or another format.

### 7.3. Encoding and Representation

Both sides must agree on:

- Character encoding, typically UTF-8 or UTF-16 depending on the format.
- Byte order (endianness) if multi-byte binary numbers exist.
- Signed/unsigned and width of integers.
- Floating-point representation.
- Time units, timezone, and precision.
- Decimal/currency representation.
- Binary payload representation.

Without agreement, both sides may parse the bytes yet interpret the values differently.

## 8. How Do Protocols and Data Formats Differ?

A protocol often carries or references a data format, yet the two concepts do not replace each other.

| Criterion | Protocol | Data Format |
|---|---|---|
| Focus | How parties interact and exchange | How data is represented |
| Specifies | Message types, framing, state, handshake, errors, flow control | Fields, types, encodings, tags, byte layout |
| Usable independently? | Needs a message representation but can support multiple formats | Can be stored in files or transmitted over many protocols |
| Examples | HTTP, DNS, TLS, RPC protocols | JSON, CBOR, protobuf, XML |
| Impact of change | Client/server state machine and interoperability | Ability to parse/interpret payload |

### 8.1. Example: HTTP and JSON

An HTTP request might use:

- HTTP as the request/response protocol.
- TCP or QUIC as the transport depending on version.
- TLS to protect the channel if configured.
- JSON as the data format for the body.

Replacing JSON with protobuf may keep part of the HTTP protocol while changing the payload contract and requiring both client and server to understand the new format.

### 8.2. A Protocol May Define Its Own Format

A protocol may directly specify binary frame structure, field tags, and encoding. In that case, the protocol and data format are specified together, yet they remain two conceptual aspects: how to interact and how to represent data.

## 9. API, ABI, Protocol, and Format at Boundaries

Not every boundary requires all four layers.

| Boundary | Contracts Typically Needed | Examples |
|---|---|---|
| Functions within the same module | API and internal calling rules; compiler handles ABI per build | Helper functions |
| Executable calling a shared library | Public API and compatible ABI | Application using a native library |
| Host loading a plugin | Plugin API, ABI, lifecycle, and version contract | Native plugin |
| Two processes on the same machine | IPC protocol and data format; may use ABI-like rules if sharing memory layout directly | Pipes, sockets, shared memory |
| Two services over a network | Service API, protocol, data format, and transport/security | RPC or HTTP services |
| Long-term storage | Data format/schema and durability contract | Database files, configuration files |
| Kernel and user process | System-call API and syscall ABI | Process calling kernel services |

### 9.1. Shared Memory Does Not Automatically Create a Safe Protocol

Two processes may map the same memory region, yet they must still agree on:

- Layout of data structures.
- Size and alignment.
- Offsets instead of process-local pointers.
- Synchronization and memory ordering.
- Ownership and lifetime.
- Versioning when structures change.

A virtual pointer in process A cannot by default be interpreted at the same address by process B. Shared-memory protocols typically use relative offsets or handles and inter-process synchronization primitives.

### 9.2. Do Not Send Raw Structs Over a Network as a Stable Format

A raw in-memory struct may contain padding, pointers, enum representations, or ABI-dependent alignment. Sending that raw memory over a network or saving it to a file typically creates a compiler/architecture-coupled format.

If a durable or cross-platform format is needed, define explicit serialization instead of treating internal memory layout as a wire format.

## 10. Compatibility: Four Types to Distinguish

Terms like "backward compatible" or "compatible" must clarify at which layer compatibility applies.

| Type | Condition to Preserve | Examples of Breaking Changes |
|---|---|---|
| **Source compatibility** | Existing source code continues to compile and use the API as before | Renaming functions, removing types, changing signatures |
| **Binary compatibility** | Already-compiled binaries can continue linking/loading/calling properly | Changing symbols, calling conventions, layouts |
| **Protocol/wire compatibility** | Peers of different versions can still exchange messages | Changing framing, state machines, or field semantics |
| **Data/schema compatibility** | Old/new data can still be parsed and interpreted under agreed rules | Changing field types, reusing tags, changing meaning |

A change can preserve source compatibility while breaking binary compatibility. A protocol change can keep JSON format yet change the state machine so older clients can no longer communicate. A file may parse successfully while a field's meaning changed, leading to semantic errors.

### 10.1. Backward and Forward Compatibility

- **Backward compatibility:** a newer version can read/understand data or interactions produced by an older version.
- **Forward compatibility:** an older version can handle data or interactions from a newer version according to a defined policy, typically by ignoring unknown parts or preserving extension fields.

Both terms must be tied to a specific compatibility dimension: binary, protocol, or schema. There is no single blanket definition that guarantees all four layers.

### 10.2. Additive Changes Are Not Always Safe

Adding an optional field may be safe in a format with explicit unknown-field rules. However, adding a field to a public ABI struct can change size/layout and break binary compatibility.

Similarly, adding a new message type to a protocol may be safe if old peers know to return an error or ignore it; yet it can break if the protocol requires every peer to understand every message.

## 11. Versioning and Safe Upgrades

Versioning must identify which layer is versioned and how both sides negotiate or detect versions.

### 11.1. ABI Versioning

Techniques may include:

- Keeping old symbols and adding new symbols.
- Platform-level symbol versioning.
- Exporting a single stable ABI entry point.
- Opaque handles and sized/versioned function tables.
- A plugin manifest declaring the ABI version.
- Separating major ABI versions for incompatible changes.

One should not assume incrementing a package version suffices to protect the ABI. Loaders and binary consumers need a way to identify the actual ABI.

### 11.2. Protocol Version Negotiation

Two peers can negotiate versions or capabilities upon connection. It must be defined:

- Which versions are supported?
- What is the response if there is no overlap?
- Can individual capabilities be enabled?
- Which changes are permitted within the same version?
- How long are older versions supported?

### 11.3. Schema Evolution

For schema-based formats, common rules are:

- Add new fields in ways old readers can ignore.
- Specify clear defaults for new readers reading old data.
- Do not reuse deleted field IDs/tags in numeric-tag formats.
- Do not change field types in ways that make byte representations incompatible.
- Define how unknown enum values are handled.
- Distinguish absent fields from explicit null if the format supports it.

These rules depend on the format and schema registry; they cannot be applied identically to every JSON, binary, or file format.

### 11.4. Rolling Deployment

In multi-instance systems, clients and servers may be upgraded at different times. A common sequence is:

1. Deploy servers capable of understanding both old and new formats/protocols.
2. Upgrade clients to use the new capability.
3. Monitor version ratios and compatibility errors.
4. Stop producing the old format.
5. Remove old support only after no consumer needs it.

This is the expand-and-contract pattern. For plugin ABIs, similar rules apply to host/plugin upgrades and when to retire an older ABI.

## 12. Error Semantics Are Part of the Contract

Two sides can agree on how to call functions and parse data yet still be incompatible if they interpret errors differently.

### 12.1. API Error Contract

An API should describe:

- Error types/codes.
- Conditions under which they occur.
- Whether an error is retryable.
- Whether side effects may have already occurred.
- Which resources must be closed.
- Whether the caller can safely invoke again.

### 12.2. Protocol Error Contract

A protocol must specify:

- How error messages are structured.
- Whether an error closes the session.
- Which request ID is echoed in the response.
- Whether acknowledgements exist.
- Whether retries can produce duplicates.
- Which error codes are transient/permanent.

### 12.3. Data Format Parse Errors

A format must define how to handle:

- Missing required fields.
- Fields with the wrong type.
- Unrecognized fields.
- Invalid encodings.
- Out-of-range numbers.
- Truncated payloads or trailing bytes.

"Parsed successfully" should not be equated with business-valid data. Schema validation and business validation are separate layers.

## 13. Ownership, Lifetime, and Memory Boundaries

ABI/FFI boundaries are error-prone when the two sides do not agree on who owns resources.

### 13.1. Ownership Models

- **Caller-owned:** the caller allocates and is responsible for freeing.
- **Callee-owned:** the library retains and manages the resource internally.
- **Transfer ownership:** one side transfers ownership to the other.
- **Borrowed/view:** the recipient may only use it for a specified period and must not free it.
- **Shared ownership:** multiple parties hold references under a lifecycle management mechanism.

The contract must state clearly which model applies to each parameter and result.

### 13.2. Allocator Boundary

If module A allocates memory and module B frees it with a different allocator, heap corruption or runtime errors can occur. One design approach is providing create/destroy functions within the same library or specifying a shared allocator.

### 13.3. Handles Instead of Internal Pointers

Opaque handles let a library control layout and lifetime. For shared memory or IPC, using offsets/IDs can be safer than process-local pointers. For network protocols, send IDs or serialized data instead of pointers.

### 13.4. Callback Lifetime

If a library retains a callback after the registration function returns, define:

- Until when must the callback object/context remain alive?
- Who unregisters it?
- Can the callback run concurrently with unregistration?
- Can the callback be invoked during shutdown?
- On which thread does the callback execute?

This is part of the API contract and can impact ABI/FFI.

## 14. Security at Interaction Boundaries

A compatible interface does not mean a secure one. Boundaries between modules, processes, or services are where data validation and access control must be enforced.

### 14.1. Validate All Data Crossing the Boundary

Do not trust:

- Lengths and offsets from messages.
- Unknown enums or tags.
- Caller-supplied pointers/handles.
- File paths and resource identifiers.
- Schema versions.
- Integers that could overflow when computing buffer sizes.

### 14.2. ABI Boundary

Verify pointer validity within process capabilities, alignment, size, ownership, and lifetime. A bad pointer can cause memory corruption rather than returning a clean error.

### 14.3. Protocol/Data Format Boundary

Limit payload size, nesting depth, field counts, compression ratios, and parsing time. Defend against message replay, authentication bypass, deserialization gadgets, or resource exhaustion according to the threat model.

### 14.4. Do Not Use Compatibility to Justify Keeping Dangerous Behavior

If an older version has a vulnerability, there must be policies to deprecate, restrict, or block that version. Compatibility must be balanced with security and operability.

## 15. Testing Each Compatibility Layer

No single test proves that API, ABI, protocol, and data format are all compatible.

| Layer | Appropriate Testing | What to Verify |
|---|---|---|
| API | Compile-time tests, API contract tests, behavior tests | Does old source still compile and behavior remain right? |
| ABI | ABI diff, link/load tests, old binary with new library, cross-toolchain tests | Are symbols, layouts, calling conventions, and ownership compatible? |
| Protocol | Contract tests, interoperability tests, mixed-version integration tests | Do old/new peers exchange states and messages properly? |
| Data format | Golden files/vectors, schema compatibility checks, round-trip tests | Are byte representation and semantics preserved? |

### 15.1. ABI Testing with Old Binaries

A critical test is keeping an executable or plugin compiled from a previous version and running it against the new shared library. Recompiling the whole application against new headers can hide ABI breaks.

### 15.2. Version-Matrix Protocol Testing

Test old clients with new servers and new clients with old servers across supported combinations. Tests must cover valid messages, error messages, timeouts, retries, and unknown fields/capabilities.

### 15.3. Golden Data and Round-Trip Testing

Keep a set of verified sample bytes. Newer versions must be able to read older data; if format stability is required, re-serialized data must also meet defined compatibility rules.

A successful round-trip does not by itself prove compatibility: a writer and reader sharing the same bug can still read data they produced themselves. Golden vectors from independent versions/implementations help catch such issues.

## 16. Comprehensive Example: Host and Plugin

A host application allows loading third-party plugins. The host and plugin run in the same process.

### 16.1. Contracts to Agree Upon

- **API:** what initialization, processing, and shutdown operations must the plugin provide?
- **ABI:** what calling convention do entry points use, what layout does the function table have, and which symbols are exported?
- **Data format:** what schema represents configuration or internal messages?
- **Protocol:** if the plugin communicates with a helper process, what message framing, handshake, and error contract do both sides use?

### 16.2. Example Versioned Function Table

~~~text
PluginDescriptor:
    abi_version
    descriptor_size
    initialize
    process
    shutdown
~~~

The host can inspect `abi_version` and `descriptor_size` before calling function pointers. A real design must specify calling conventions, alignment, entry point symbols, ownership, callback lifetimes, and handling of unknown fields.

### 16.3. When a Plugin Is Split into a Separate Process

If the plugin moves into its own process:

- The host no longer invokes function pointers directly via an ABI in the same address space.
- Both sides need an IPC protocol.
- Data must be serialized in a defined format.
- Pointers and internal objects must be replaced by IDs, transferable handles, or serialized data.
- Failure isolation and restarts become part of the lifecycle contract.

Business functionality may remain identical, yet the interaction boundary has shifted from an ABI to a protocol/data format.

## 17. Choosing the Appropriate Boundary

| Need | Typically Appropriate Boundary | Reason |
|---|---|---|
| Fast function calls in the same process | API + ABI | Avoids serialization/IPC overhead when both sides share an address space |
| High-performance native plugins | Stable ABI, narrow entry point, opaque handles | Direct calls while requiring binary compatibility management |
| Components in different toolchains or languages | FFI via a defined ABI or IPC | Chosen based on performance, isolation, and deployment requirements |
| Two processes on the same machine needing fault isolation | IPC protocol + data format | Does not share pointers or runtime memory |
| Two independently deployed services | Service API + protocol + data format | Enables independent upgrades and deployments |
| Long-term data storage | Versioned data format/schema | Data must remain readable after programs change |
| Untrusted boundary | Authenticated/bounded protocol and validated format | Can validate input and isolate faults |

No single option is best in all cases. An ABI reduces overhead but increases coupling to platform/toolchain. Protocols improve isolation and independent deployment, at the cost of serialization, network/IPC latency, and additional failure modes.

## 18. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "API and ABI are the same." | API is the usage contract; ABI is the binary-level interaction rules. |
| "Same header means ABI compatible." | Identical headers do not guarantee compatible calling conventions, layouts, symbols, and runtimes. |
| "Successful compilation proves old binaries work." | Rebuilding against new headers can hide ABI breaks; old binaries must be tested. |
| "ABI is only how arguments are passed." | ABI also covers layout, symbols, linking, unwinding, ownership, and other rules. |
| "All C ABIs are identical across all platforms." | ABIs depend on architecture, OS, toolchain, and target. |
| "A protocol is a data format." | Protocol defines interaction; format defines payload representation. |
| "TCP defines application message structure." | TCP provides a byte stream; the application/protocol must define framing and semantics. |
| "JSON defines an API by itself." | JSON is a format; an API/schema must specify fields and semantics. |
| "Sharing a data format lets two services automatically communicate." | Protocol, endpoints, authentication, state, and error contracts are still needed. |
| "A raw struct is a good wire format." | Padding, pointers, alignment, and platform-dependent ABIs make raw memory layouts brittle. |
| "Adding a field is always backward compatible." | Depends on format/schema; adding a field to a public ABI struct can break binary compatibility. |
| "Opaque handles solve all ABI problems." | They reduce layout coupling, yet calling conventions, symbols, ownership, and versioning are still required. |
| "Incrementing the major version is enough." | Detection mechanisms, negotiation, symbol/version policies, and support windows are needed. |

## 19. Takeaways and Application

When designing an interaction boundary, answer:

1. **What does the caller see?** What operations, types, semantics, and error contracts does the API expose?
2. **How do binaries call each other?** How does the ABI specify calling conventions, layout, symbols, ownership, and runtime requirements?
3. **How do endpoints exchange messages?** What framing, handshake, state, timeouts, retries, and error responses does the protocol define?
4. **How is data represented?** What encoding, fields, types, versioning, and unknown-field behaviors do the format and schema specify?
5. **At which layer is compatibility required?** Source, binary, protocol/wire, or data/schema compatibility?
6. **Who owns memory and resources?** Are buffers, pointers, handles, callbacks, and lifetimes clearly defined?
7. **In what order do upgrades occur?** Are mixed-version deployments, negotiation, deprecation, and rollback paths covered?
8. **With what evidence is it tested?** Do compile tests, old-binary tests, mixed-version contract tests, and golden data exist?

**API** states how a component is used. **ABI** states how binaries interact. **Protocol** states how parties exchange messages and control communication sessions. **Data format** states how data is represented and interpreted. A system may use all four layers, yet each layer requires its own contract and compatibility strategy.

In **RUNTIME_FUNDAMENTALS**, runtime interoperability does not depend merely on two components offering the same functionality. They must also agree on how calls are made, how data is laid out, how messages are transmitted, and how bytes are understood. Clearly separating API, ABI, protocol, and format helps choose appropriate boundaries and avoid compatibility failures when upgrading and connecting independently built components — independent of any specific programming language.
