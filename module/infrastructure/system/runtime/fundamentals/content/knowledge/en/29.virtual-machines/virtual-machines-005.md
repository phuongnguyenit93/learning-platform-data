# Metadata, Type Information, and Runtime Checks

A virtual machine or runtime often needs more information than the instruction bytes and data directly processed by a program. It needs to know which module a code region belongs to, what type an object has, where fields reside, which methods can be invoked, whether a reference is valid, and whether the current operation violates any safety rules. These descriptive details are collectively called **metadata**.

**Type information** is a crucial part of metadata. It describes value or object kinds, data layouts, relationships between types, and permitted operations. The runtime can use this information to validate casts, access fields, perform dynamic method dispatch, check array bounds, support reflection, manage memory, and diagnose errors.

Metadata and runtime checks form part of the execution contract. They allow the runtime to verify whether an operation is valid under its model, though they also consume memory and time. Missing, mismatched-version, or corrupted metadata can cause programs to misbehave, reject valid modules, or introduce safety vulnerabilities.

This lesson belongs to the **Virtual Machines** chapter of **RUNTIME_FUNDAMENTALS**: studying the runtime of programs and software in general, not tied to a single programming language. The focus is on the role of metadata and type information in the execution environment, how the runtime uses them, and which checks are performed while a program runs.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what metadata is and why runtimes need metadata beyond instruction bytes.
2. Distinguish metadata for modules, executable code, data types, objects, and running frames.
3. Describe contents typically found in type descriptors and object metadata.
4. Explain runtime type information, reflection, and dynamic dispatch.
5. Distinguish static checking, pre-execution verification, and runtime checks.
6. Identify type, cast, null, bounds, access, and arithmetic checks.
7. Explain stack maps, source maps, and metadata serving GC or diagnostics.
8. Describe the lifecycle, caching, unloading, and versioning of metadata.
9. Evaluate performance overhead, memory cost, and security risks of runtime checks.
10. Propose ways to test metadata and runtime check paths.

## 1. Metadata in Execution Environments

**Metadata** is data describing other data, code, or resources. It helps the runtime understand how to interpret, verify, link, and manage what is being executed.

A program may contain:
- Machine instructions or bytecode.
- Constants and static data.
- Module descriptions and dependencies.
- Type descriptions and object layouts.
- Symbol tables and linking information.
- Method, field, and access-control information.
- Maps of reference locations on the stack.
- Debug, source location, and exception information.
- Versioning, capability, and signature information.

Not every runtime retains every kind of metadata. Some metadata exists only at build or load time; some is kept throughout execution; some may be discarded once the runtime finishes verification or optimization.

### 1.1. Metadata vs. Business Data

For instance, a user object may hold business data such as an identifier, name, and status. The object's or type's metadata may describe:
- Which type descriptor the object belongs to.
- At which offset the name field resides.
- What representation type the identifier field has.
- Which methods can be invoked.
- Which inheritance or interface implementation relationships the type has.
- How the object can be relocated or reclaimed by the runtime.

Metadata is not the user's business content. It describes how the runtime understands and manages that data.

### 1.2. Metadata Can Be Stored in Many Places

| Location | Example Metadata | Purpose |
| --- | --- | --- |
| Artifact/module | Module identity, dependencies, exports, version. | Loading and linking components. |
| Code section | Stack maps, exception tables, source locations. | Verifying and executing code. |
| Type table | Type identity, field layout, method signatures. | Type checking and dispatch. |
| Object header | Type reference, lock state, or GC state depending on runtime. | Identifying and managing objects. |
| Runtime registry | Loaded modules, class/type caches, handle tables. | Lookup and lifecycle management. |
| Debug data | File, line, symbols, and inline frames. | Diagnostics and profiling. |

Metadata can reside in files, separate memory regions, object headers, runtime tables, or be generated during loading. Layout is an implementation detail; the meaning and trustworthiness of the information are what matter.

### 1.3. Path from Artifact to Runtime

```mermaid
flowchart TD
    A["Artifact / module"] --> B["Read metadata"]
    B --> C["Verify structure and version"]
    C --> D["Create runtime descriptors"]
    D --> E["Link dependencies and code"]
    E --> F["Execute program"]
    F --> G["Runtime checks / dispatch / GC"]
    G --> H["Update caches and runtime state"]
```

Metadata is typically read or constructed during loading. Afterward, the runtime can hold normalized descriptors to avoid re-parsing raw data on every operation.

## 2. Common Categories of Metadata

Metadata spans multiple scopes. Classifying by what it describes clarifies who produces it, who consumes it, and when it can be freed.

### 2.1. Module Metadata

Module metadata describes a unit that can be loaded, linked, or managed independently:
- Module name or identity.
- Version and ABI compatibility.
- Dependencies and imports/exports.
- Entry point.
- Required permissions or capabilities.
- Resource descriptions.
- Checksums, signatures, or provenance information if present.

The runtime uses this to decide whether a module can be loaded, which dependencies are needed, and which symbols are exposed to other modules.

### 2.2. Code Metadata

Code metadata describes code structure and interpretation:
- Function or method boundaries.
- Code block sizes and locations.
- Exception handler tables.
- Stack maps or safepoint maps.
- Source locations.
- Inlining or optimization information.
- Input/output types of certain instructions or functions.

Code metadata can support the verifier, interpreter, JIT compiler, garbage collector, debugger, and profiler.

### 2.3. Type Metadata

Type metadata describes kinds of values:
- Type identity.
- Kind: primitive, record, array, reference, interface, or other.
- Size and alignment if layout is fixed.
- List of fields and offsets.
- Method signatures.
- Base type/interface relationships.
- Generic or parameterized type rules if retained by the runtime.
- Access rules and attributes.

Not every type has a fixed size. A reference type may represent only a handle; a dynamic type may require a descriptor carrying extra information.

### 2.4. Object Metadata

Object metadata attaches to a specific instance or data region:
- Type descriptor reference.
- Lock or synchronization state if the runtime uses object headers for this purpose.
- GC mark/age/generation bits depending on the collector.
- Hash or identity token if needed.
- Forwarding state when an object is relocated in certain collectors.

One should not assume every object shares the same object header or that all runtimes store GC state inside headers. Some runtimes use side tables, handle tables, or separate metadata.

### 2.5. Execution Metadata

Execution metadata relates to active execution:
- Stack frame layout.
- Instruction pointer position.
- Register maps.
- Local variable locations.
- Exception state.
- Continuation or coroutine state.
- Safepoint information.

The runtime uses this to transfer control, unwind stacks, safely pause threads, collect garbage, or resume execution.

### 2.6. Debug and Diagnostic Metadata

Debug info can map compiled code addresses back to source files, lines, symbols, or inline frames. It helps:
- Produce stack traces.
- Set breakpoints.
- Inspect local variables if information remains.
- Analyze crash dumps.
- Measure time by function or source location.

Debug metadata may be stripped in optimized or production builds to reduce size. That does not mean runtime metadata essential for safety can be arbitrarily removed.

## 3. Type Descriptors and Type Information

A **type descriptor** is a runtime structure describing a type. The runtime can use descriptors to determine how to interpret a value, verify type compatibility, and perform operations on objects.

### 3.1. Contents of a Type Descriptor

A conceptual descriptor may contain:

| Field | Meaning |
| --- | --- |
| Type ID | Type identifier within a runtime/module domain. |
| Kind | Type kind: scalar, array, record, reference, interface... |
| Size | Instance size if fixed. |
| Alignment | Data alignment requirements. |
| Field table | Field names/IDs, types, and offsets. |
| Method table | Method signatures and entry or dispatch slots. |
| Base/interface relation | Relationships with other types. |
| Flags | Abstract, final, value/reference, or other attributes. |
| Version/module owner | Origin and version defining the type. |

This is a general model. Specific runtimes may use linked tables, compressed descriptors, or index encodings rather than storing all fields verbatim.

### 3.2. Type Identity

Two types with the same name are not necessarily the same type. Identity may depend on:
- The defining module or assembly.
- Loader context or namespace.
- Version.
- Type parameters.
- Runtime-generated identity.
- Structural vs. nominal typing rules of the system.

For example, two independent modules might both define a type named `Record` with different layouts or meanings. Comparing solely by name can cause erroneous acceptance.

### 3.3. Nominal and Structural Types Conceptually

- **Nominal identity:** two types are considered compatible based on identity or declared relationships.
- **Structural compatibility:** two types may be considered compatible if their structure and required operations match according to rules.

The runtime does not necessarily decide all compatibility itself. Some rules are checked by a verifier or compiler before running; the runtime retains metadata to perform the remaining checks.

### 3.4. Layout and Offsets

If a type descriptor describes a record with multiple fields, it can supply offsets so the runtime or compiled code can access fields. Offsets must match the object's actual layout.

If metadata states a field sits at offset 16 while the object was allocated with a different layout, the runtime could read wrong data or write out of bounds. Hence, layout metadata must be generated, verified, and used consistently.

### 3.5. Type Metadata Is Not Object Data

The descriptor describes the type; the object holds the values of an instance. Many objects can reference the same descriptor.

```mermaid
flowchart TD
    T["Type descriptor: Customer"] --> A["Object instance A"]
    T --> B["Object instance B"]
    T --> C["Object instance C"]
    A --> D["Field values A"]
    B --> E["Field values B"]
    C --> F["Field values C"]
```

This separation avoids duplicating the entire method table or field metadata inside each object. However, objects still need a way for the runtime to identify the corresponding descriptor, directly or indirectly.

## 4. Object Layout and Object Headers

Object layout is how data fields are arranged in an instance's memory region. The runtime needs to know layout to access fields, perform type checks, scan references, or relocate objects.

### 4.1. What Parts Can an Object Contain?

Conceptual model:

```text
+------------------------------+
| Object metadata / type ref   |
+------------------------------+
| Runtime state (optional)     |
+------------------------------+
| Field 1                      |
+------------------------------+
| Field 2                      |
+------------------------------+
| Reference fields             |
+------------------------------+
| Padding / alignment          |
+------------------------------+
```

Actual layout depends on the runtime, architecture, collector, and object kind. Some systems use object headers; some use side metadata or handle indirection.

### 4.2. Object Header

An object header can store a type pointer, mark bits, lock state, identity hash, or GC info. Headers help the runtime quickly identify objects and manage common operations.

Headers also have costs: every object takes extra bytes, potentially affecting cache locality and memory footprint. A runtime may optimize headers by object size or use side tables to balance overhead.

### 4.3. Array Metadata

Arrays typically require metadata beyond the payload:
- Element type.
- Length.
- Rank/dimensions if multidimensional.
- Stride or layout.
- Mutability or storage representation flags if supported by the runtime.

Bounds checks use length to validate indices. GC can use element type to know which elements are references requiring scanning.

### 4.4. Layout Can Vary Across Runtimes

A data type may be represented differently between:
- 32-bit and 64-bit.
- Debug and optimized runtimes.
- Object reference and value representations.
- Managed heap and native memory.
- Runtime or ABI versions.

Do not serialize objects by dumping raw internal memory bytes unless the format is explicitly designed as a versioned wire/storage format.

## 5. Method Metadata and Dynamic Dispatch

Metadata does not only describe data; it also describes callable behavior. The runtime needs to find the right implementation when a call depends on the object's actual runtime type.

### 5.1. Method Descriptor

A method descriptor may describe:
- Method identity or name.
- Parameter count and types.
- Return type.
- Access flags.
- Static/instance semantics.
- Exception or effect metadata if supported by the system.
- Entry point or dispatch slot.
- Owner type.

The runtime can use descriptors to verify calls, support reflection, or locate the right method implementation.

### 5.2. Static Dispatch vs. Dynamic Dispatch

- **Static dispatch:** the implementation is determined beforehand or at compile/link time based on known information.
- **Dynamic dispatch:** the implementation is selected at runtime based on the object's actual type or descriptor.

Dynamic dispatch typically requires a method table or equivalent lookup mechanism.

### 5.3. Vtables and Interface Tables

Some runtimes use virtual method tables (vtables) or interface tables. These structures look up a method entry by slot or interface identity.

```mermaid
flowchart TD
    C["Call site: invoke method slot 2"] --> O["Object"]
    O --> T["Type descriptor"]
    T --> V["Method dispatch table"]
    V --> M["Implementation entry"]
    M --> R["Execute method"]
```

This is a conceptual model. Runtimes may use inline caches, lookup caches, interface dispatch tables, or direct calls once the type is proven invariant.

### 5.4. Dynamic Dispatch and Caching

Looking up a method on every call can be costly. The runtime may cache results at the call site:
- Monomorphic: the call site typically observes one type.
- Polymorphic: the call site observes a small set of types.
- Megamorphic: the call site observes many different types.

Caches must be invalidated or updated when modules/types are loaded, replaced, or unloaded. If a cache retains an entry pointing to unloaded code, a call may jump to an invalid address.

### 5.5. Type Metadata and Interface Compatibility

When an object is used through an interface or protocol, the runtime can verify whether the object's descriptor provides the required methods. Checking may occur at load, verify, cast, or dispatch time depending on the model.

Not every system uses class inheritance. Metadata can describe interfaces, traits, protocols, capabilities, or equivalent function tables.

## 6. Runtime Type Information and Reflection

**Runtime Type Information (RTTI)** is type information available while the program runs. **Reflection** is the ability to inspect or manipulate parts of program structure through runtime metadata.

### 6.1. What Is RTTI Used For?

- Checking an object's actual type.
- Verifying cast operations.
- Identifying supported interfaces.
- Selecting handlers by data type.
- Supporting serializers/deserializers.
- Supporting debuggers and diagnostics.
- Checking whether a plugin or module provides required capabilities.

RTTI can be complete or retain only partial info. Some runtimes strip field or method names to shrink metadata while keeping type identity and layout needed for execution.

### 6.2. Reflection

Reflection may allow a program to:
- Enumerate types or methods.
- Read field metadata.
- Instantiate objects by type descriptor.
- Invoke methods by name or descriptor.
- Read annotations/attributes.
- Inspect modules and dependencies.

Reflection is powerful, yet can increase retained metadata, hinder optimization, and widen the access surface. Systems may restrict reflection or require pre-registering queryable types.

### 6.3. Reflection Does Not Mean Modifying Everything

Some runtimes allow reading metadata only; some allow dynamic instantiation or invocation; some support modifying structure or loading modules at runtime. These privileges differ.

Just because metadata is readable does not mean every field can be safely mutated or every method invoked without permission, state, and lifetime checks.

### 6.4. Metadata Trimming and Reflection

If a build process removes metadata deemed unused, reflection may fail to locate types or methods accessed only dynamically by name.

Applications using reflection, plugins, or serializers need to declare metadata dependencies or use proper preserve/registration mechanisms. This is a trade-off between artifact size, optimization potential, and runtime flexibility.

## 7. Runtime Type Checking

Runtime checks verify whether an ongoing operation conforms to actual types and state. They complement checks performed prior to running.

### 7.1. Type Check

A type check verifies whether a value or object belongs to an expected or compatible type under runtime rules.

For example:
- A handler requires an object implementing a specific interface.
- A value received from another module must be verified before use.
- A message is deserialized into a registered type.
- A dynamic call needs to resolve the matching method.

If a type check fails, the runtime may return an error, throw an exception, reject the module, or take a fallback branch depending on the contract.

### 7.2. Cast Check

A cast converts a value from one type view to another. Some casts change interpretation without runtime checks; others require verifying type identity or layout.

A **checked cast** verifies compatibility and reports an error if invalid. An **unchecked cast** skips part of the check and places responsibility on the caller; misuse can cause invalid data access or delayed failures.

### 7.3. Null/Reference Check

If an operation requires a valid reference, the runtime may check whether the reference is null before access. Null checks turn invalid accesses into clearly identifiable errors at the point of execution.

Some runtimes use null sentinels; others use handles or tagged representations. Checking mechanics depend on representation, while the principle is never dereferencing a reference that does not point to a valid object.

### 7.4. Bounds Check

A bounds check verifies that an index falls within valid bounds of an array or bounded data region.

The basic rule for an array of length N is that the index must be non-negative and strictly less than N. This check prevents out-of-bounds reads/writes per runtime semantics.

### 7.5. Access Check

An access check verifies that the caller has permission to access a field, method, module, or resource per visibility/capability policies. Some permissions are verified at load or link time; others require runtime checks because identity or capabilities are only known then.

Access control should not rely solely on method names or self-declared caller metadata. The runtime must rely on trusted metadata sources and enforceable policies.

### 7.6. Arithmetic and Conversion Checks

The runtime may check for:
- Integer overflow or underflow.
- Division by zero.
- Lossy numeric conversions.
- Invalid floating-point conversions.
- Allocation sizes exceeding limits.
- Overflow in offset or length calculations.

Not every runtime checks every case. Some operations have wraparound semantics; some raise errors; some rely on the caller. Understanding the contract is essential rather than assuming all arithmetic is guarded.

## 8. Bounds, Null, and Type Checks in a Single Operation

A data access operation may require multiple checking layers:
1. Is the reference null?
2. Is the object still valid and within the current runtime domain?
3. Does the type permit accessing this field?
4. Is the offset within the layout?
5. Is the index within bounds?
6. Does the caller have permission to perform the operation?

Not every operation needs all steps; the compiler or verifier can prove certain conditions ahead of time. The runtime can eliminate redundant checks if safety proof exists.

### 8.1. Element Access Example

```text
function read_item(array_ref, index):
    if array_ref is null:
        fail_null_reference()

    if index < 0 or index >= array_ref.length:
        fail_bounds()

    return array_ref.data[index]
```

This pseudocode shows two common checks. In an actual runtime, null or bounds checks may be merged, hoisted, or eliminated if the compiler proves the conditions already hold.

### 8.2. Check Ordering and Observable Errors

If multiple conditions fail simultaneously, check ordering can determine which error is reported first. One runtime may specify an exact order; another may permit compiler optimizations provided guaranteed semantics are preserved.

When debugging, distinguish the root bug from where a check detected it. A bad index might result from an overflow calculation in an earlier step.

### 8.3. Check Elimination

A compiler or JIT can eliminate checks when it proves:
- A reference is non-null within a scope.
- An index lies within bounds.
- A type has already been verified.
- A method target does not change.
- Access permissions were previously verified.

Check elimination improves performance yet must keep invariants and assumptions valid. If an assumption is invalidated by dynamic loading or deoptimization, the runtime must fall back to a safe execution path.

## 9. Verifier vs. Runtime Checks

Some checks run before code executes; others must execute right at the time of the operation.

### 9.1. Pre-Execution Verification

The verifier can check:
- Valid bytecode or instruction structure.
- Stack depth and value kinds on the stack.
- Valid branch targets.
- Consistent parameter and return types.
- Verifiable access permissions.
- No control path entering invalid data regions.
- Consistency between metadata and code sections.

Verification rejects malformed artifacts prior to execution. However, it cannot know all dynamic values or environmental states that will appear later.

### 9.2. Runtime Checks

Runtime checks handle things knowable only while running:
- Does the actual value have the right type?
- Is the current index within bounds?
- Is the reference null?
- Is the handle still alive?
- Is the current permission/capability still valid?
- Does an operation exceed resource limits?

### 9.3. Comparison

| Criterion | Pre-Execution Verification | Runtime Check |
| --- | --- | --- |
| Timing | Load, link, or verify phase. | While the operation executes. |
| Inputs | Code structure and static metadata. | Current values, objects, and state. |
| Goal | Reject invalid artifacts before running. | Guard operations depending on dynamic data. |
| Cost | Can be paid before execution. | May be incurred on the execution path. |
| Limitation | Cannot know all future values. | Can increase latency and requires runtime error handling. |

Both layers complement one another. A runtime must neither rely on runtime checks to replace all structural code verification, nor assume the verifier has proven all dynamic data valid.

## 10. Stack Maps, Safepoints, and Memory Management Metadata

A garbage collector or memory manager needs to know which memory locations currently hold valid references. For compiled code, this information is not always easily inferred from instruction bytes alone.

### 10.1. Stack Map

A stack map describes, at specific execution points, which stack/register slots hold references that the runtime must inspect. It can be used to:
- Locate live objects.
- Relocate objects in a moving collector.
- Update references after object relocation.
- Pause and scan threads at safepoints.

### 10.2. Safepoint

A safepoint is a point where the runtime can coordinate to perform global operations such as GC, deoptimization, or profiling. At a safepoint, the runtime can determine frame state and reference locations from metadata.

Not every runtime implements safepoints the same way. Some collectors use handshakes or concurrent scanning; the common idea is that the runtime needs sufficiently accurate execution state to manage objects safely.

### 10.3. Wrong Metadata Can Cause Memory Corruption

If a stack map falsely marks a slot as a reference or omits a live reference:
- GC may fail to reclaim or mistakenly reclaim live objects.
- GC may interpret numeric data as a pointer.
- A moving collector may fail to update a reference.
- Objects may be collected too early or retained longer than intended.

Therefore, stack maps and GC metadata must match the actual code version and layout.

### 10.4. Metadata for the Object Graph

Type descriptors help the collector know which fields are references. For objects with mixed field types, the collector must distinguish pointers from scalars. This metadata allows scanning the object graph without guessing from byte values.

## 11. Metadata for Exceptions, Stack Traces, and Debugging

The runtime needs metadata to explain what happened when an error occurs or a debugger pauses execution.

### 11.1. Exception Table

Code metadata can describe protected instruction ranges and corresponding handlers. When an error occurs, the runtime finds the matching handler by execution position and error kind.

### 11.2. Unwind Metadata

Unwind metadata describes how to restore a prior frame or locate caller information. It can be used for exception propagation, stack traces, profilers, and crash diagnostics.

### 11.3. Source Mapping

Compiled or JIT code may no longer correspond directly instruction-for-instruction to source lines. Source mapping maps execution addresses back to files, lines, functions, or inline frames.

### 11.4. Local Variable Metadata

A debugger may need to know whether a local variable lives in a stack slot, register, or elsewhere. Optimizations may eliminate, merge, or move variables so they lack a single fixed location. Thus, debug metadata may not yield exact values for every variable at every moment.

### 11.5. Debug Metadata Is Not Always Present in Production

Production builds may keep part of symbols or source mappings external to the artifact to shrink size. When diagnosing crashes, exact build identities must be retained to match symbols to the corresponding binary.

## 12. Metadata Lifecycle: Creation, Loading, Caching, and Release

Metadata has its own lifecycle. A type descriptor may be created on module load, used throughout execution, and released only when no objects, code, or callbacks still depend on it.

### 12.1. Stages

```mermaid
flowchart TD
    A["Build metadata"] --> B["Load artifact"]
    B --> C["Parse / validate"]
    C --> D["Create runtime descriptors"]
    D --> E["Register types and symbols"]
    E --> F["Execute / cache lookups"]
    F --> G["Invalidate dependent caches"]
    G --> H["Unload when no longer referenced"]
    H --> I["Release metadata memory"]
```

### 12.2. Metadata Caches

The runtime may cache:
- Type lookups.
- Method dispatch.
- Symbol resolution.
- Reflection results.
- Layout/field offsets.
- Permission/capability checks.
- Parsed metadata.

Caches reduce repeated lookups yet require invalidation when modules or types change. Stale caches can point to unloaded methods or grant obsolete permissions.

### 12.3. Module Unloading

If the runtime supports module unloading, it must verify there remain no:
- Objects whose types belong to that module.
- Methods currently executing inside the module's code.
- Callbacks/function pointers pointing into the module.
- Stack frames or continuations depending on the code.
- Cached descriptors or reflection handles referencing it.
- Native resources managed by the module.

Unloading is safe only once all dependencies and borrowers have been drained or invalidated.

### 12.4. Metadata Lifetime vs. Object Lifetime

A type descriptor may need to outlive individual object instances. If an object still exists after its descriptor is freed, the runtime cannot determine layout or methods properly. Conversely, a descriptor may outlive objects because caches or module registries retain references.

Clear ownership or reference tracking is required across modules, descriptors, objects, and caches.

## 13. Metadata Versioning and Compatibility

Metadata produced by one compiler, build tool, or module may be read by a different runtime version. Both sides must agree on schema and semantics.

### 13.1. Schema Version

The metadata format needs versioning so the runtime knows:
- How to read fields.
- Which fields are mandatory.
- Default values for new fields.
- How to handle unknown fields.
- Which features are supported.
- Which structures are deprecated.

### 13.2. Compatibility

We can distinguish:
- **Backward compatibility:** newer runtimes read older metadata.
- **Forward compatibility:** older runtimes handle newer metadata within defined limits.
- **Semantic compatibility:** identical fields do not change meaning in ways that break behavior.

Do not assume simply skipping unknown fields achieves forward compatibility. A new field may alter semantics or be mandatory for safety.

### 13.3. Type Identity Across Versions

A redefined type may keep its name while changing field layout, method contracts, or semantics. The runtime must determine identity and compatibility by version/module context, not merely by name comparison.

### 13.4. Caches and Versions

Cache keys should include sufficient identity/version/generation info so lookup results from an older module are not reused for a newer module. On reload or hot swap, invalidation must happen before old code/metadata is released.

## 14. Runtime Checks and Performance Overhead

Runtime checks enhance safety and diagnostics yet can add instructions, branches, memory lookups, or synchronization.

### 14.1. Sources of Overhead

- Null checks prior to dereferencing.
- Bounds checks prior to array access.
- Type lookups or cast validations.
- Access control checks.
- Dynamic dispatch through method tables.
- Handle validation.
- Metadata lookups and cache misses.
- Synchronization when loading or updating metadata.
- Exception construction when a check fails.

### 14.2. Check Elimination and Hoisting

A compiler/JIT can:
- Eliminate proven checks.
- Hoist checks out of loops if conditions are invariant.
- Combine multiple bounds checks.
- Use inline caches for dynamic dispatch.
- Specialize code by observed types.
- Deoptimize if assumptions cease to hold.

Optimizations remain valid only while preserving committed runtime semantics. When new modules load or type hierarchies change, certain assumptions may require invalidation.

### 14.3. Metadata Footprint

Retaining excessive metadata increases:
- Artifact size.
- Load/parse time.
- Runtime RAM usage.
- Number of cache entries.
- Unloading and invalidation costs.
- Reflection and diagnostic surface area.

Metadata trimming can shrink footprint but must retain info actually required by reflection, plugins, serializers, GC, or debuggers.

### 14.4. Measure Instead of Guessing

When runtime checks become a performance suspect, measure:
- Number of checks on the hot path.
- Metadata cache hits/misses.
- Dynamic dispatch distribution.
- Time spent in lookups.
- Branch behavior.
- Load time and metadata memory.
- Check failure rate.
- Exception/error path cost.

Do not remove safety checks just because a tiny microbenchmark reveals overhead. Identify which checks are genuinely bottlenecks and can be safely proved away to optimize.

## 15. Security and Trustworthiness of Metadata

Metadata can originate from external artifacts, plugins, or modules. If the runtime trusts bad metadata, consequences can be severe, such as reading/writing wrong offsets, calling wrong code, or bypassing access policies.

### 15.1. Validate Metadata on Load

The runtime should verify:
- Header and schema version.
- Offsets/lengths lie within valid regions.
- Entry counts do not exceed limits.
- Cross-references among descriptors are valid.
- Field layouts stay within object sizes.
- Method entries point to valid code.
- Dependencies and symbols exist.
- Signatures or provenance if required by the threat model.

### 15.2. Integer Overflow in Offsets/Sizes

When calculating `offset + length` or `count * element_size`, arithmetic can overflow. Checked arithmetic and bounds validation are needed before allocating or reading data.

### 15.3. Forged Metadata

A plugin may declare untrusted type identities, capabilities, or access flags. The runtime must verify permissions using trusted sources, policies, and actual state; do not treat self-declared module metadata as proof of authorization.

### 15.4. Type Confusion

Type confusion happens when the runtime or code interprets data under a different type from its actual type. Causes may include:
- Skipped type checks.
- Wrong or stale descriptors.
- Invalid casts.
- Layout mismatches across versions.
- Reused handles.
- Uninvalidated dispatch caches.

Type confusion can lead to out-of-bounds memory reads/writes or invoking wrong methods. Checking type identity and lifetime is vital to runtime safety.

### 15.5. Reflection and Access Control

Reflection can expand discovery of internal structures. The runtime must define which metadata can be viewed, which methods invoked, and which capabilities allowed. Hiding field names does not substitute for real access control.

## 16. Comprehensive Example: Loading a Module and Checking Types

Suppose the runtime loads a module providing a document-processing plugin. The module declares types, methods, and capabilities it requires.

### 16.1. Loading and Creating Descriptors

1. The runtime reads module identity and schema version.
2. Checks dependencies and symbols.
3. Parses type descriptors and method metadata.
4. Verifies layouts, access flags, and method entries.
5. Registers types in the runtime registry.
6. Builds or updates lookup caches.

### 16.2. Object Creation and Dispatch

When the plugin creates an object, the runtime attaches or associates the object with the matching type descriptor. When the application invokes a method through an interface, the runtime verifies compatibility or looks up the dispatch entry via metadata.

```mermaid
flowchart TD
    A["Load plugin module"] --> B["Validate metadata"]
    B --> C["Register type descriptors"]
    C --> D["Create plugin object"]
    D --> E["Check interface compatibility"]
    E --> F["Resolve method dispatch"]
    F --> G["Execute plugin method"]
    G --> H["Runtime checks and resource tracking"]
```

### 16.3. Unloading the Plugin

When intending to unload:
- Stop dispatching new requests to the plugin.
- Cancel the plugin's callbacks and subscriptions.
- Wait for active methods to finish.
- Release objects belonging to the plugin.
- Invalidate dispatch/reflection caches.
- Confirm no function pointers or frames still reference plugin code.
- Release descriptors and unload the module.

Skipping a step can leave the runtime holding references to freed metadata or code.

## 17. Testing Metadata and Runtime Checks

Metadata testing must verify both the validity of descriptive data and how the runtime consumes it. A metadata file parsing cleanly does not prove layouts, type relations, or method entries match actual code.

### 17.1. Testing Metadata Structure

- Check schema version and required fields.
- Check offsets, lengths, counts, and size calculations for overflow.
- Check that all references across type descriptors, modules, and methods point to valid entries.
- Check that field layouts stay within object size and meet alignment.
- Check that symbols and method entries belong to valid code regions.
- Check for truncated metadata, duplicate IDs, or unsupported enums/flags.

### 17.2. Testing Type and Runtime Checks

- Successful and failing casts across valid/invalid type relations.
- Null references, invalid handles, and stale objects.
- Boundary indices: negative, equal to length, greater than length, and huge values.
- Access checks with callers having and lacking capabilities.
- Arithmetic overflow in lengths, offsets, and allocation sizes.
- Dynamic dispatch across multiple types and after cache invalidation.

### 17.3. Testing Metadata Lifecycle

- Load and unload modules when no borrowers remain.
- Reject unloading while frames, objects, callbacks, or function entries remain in use.
- Reload modules with new versions and confirm stale caches are no longer used.
- Verify descriptors are freed only after the last referencing object finishes.
- Test reflection when metadata is trimmed or preserved only via registration.

### 17.4. Testing GC and Execution Metadata

- Verify stack maps match code versions and register/frame layouts.
- Verify references are updated when a collector relocates objects.
- Verify live objects are not collected due to missing reference metadata.
- Test exception unwinding and source mapping on optimized builds if supported by the runtime.

### 17.5. Fuzzing and Fault Injection

The metadata parser is an input boundary. Fuzzing can generate artifacts with bad offsets, huge counts, circular references, missing fields, unknown versions, or overlapping sections. The runtime must reject invalid data without out-of-bounds reads, unbounded allocations, or leaving partial registry state.

Fault injection is also useful when loading fails midway: verify the module registry, symbol tables, descriptor caches, and temporary resources roll back or clean up consistently.

### 17.6. Performance Testing

Measure load/verify time, metadata memory, type lookups, casts, dynamic dispatch, cache hits/misses, and hot-path runtime checks. Compare debug/optimized builds and realistic workloads. When optimizing checks, maintain tests proving semantics and invariants remain unchanged.

## 18. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| "Metadata is only for debuggers." | Metadata also supports load/link, type checks, dispatch, GC, exceptions, and runtime management. |
| "A type descriptor is the object." | The descriptor describes the type; the object stores values of an instance. |
| "Two types with the same name are the same type." | Identity may depend on module, loader context, version, and type parameters. |
| "Every runtime stores a type pointer in the object header." | Some use side tables, handles, or detached metadata. |
| "Reflection allows editing every field and calling every method." | Reflection privileges depend on the runtime, access policies, and supported APIs. |
| "Once the verifier runs, runtime checks are unnecessary." | Dynamic values and state may still require checks during execution. |
| "Every runtime check has to run every single time." | Compilers/JITs can eliminate or merge checks once conditions are proven. |
| "Bounds checks are just wasted overhead." | They prevent out-of-bounds access; remove only with safety proof. |
| "Metadata caches never need invalidation." | Module reload/unload can leave old entries pointing to invalid code or descriptors. |
| "Unloading a module just means freeing its file or memory map." | Objects, frames, callbacks, handles, and caches referencing the module must be drained. |
| "New metadata is always compatible with old metadata." | Schema and semantics require versioning and explicit compatibility rules. |
| "Metadata declared by a plugin can serve as access rights." | Capabilities and access policies must be verified by the runtime or a trusted source. |
| "A non-null pointer means a valid object." | Valid type identity, lifetime, and handle state are needed; a null check is only one layer. |
| "Type confusion is only a compiler bug." | Stale metadata, bad caches, invalid casts, or layout mismatches can also cause type confusion. |

## 19. Self-Check Exercises

### Exercise 1. Distinguishing Metadata and Object Data

An object stores a customer ID and order status. The runtime also needs to know the object's type and field offsets.

- Which parts are business data?
- Which parts are metadata?
- Why should object memory not be copied directly as a wire format?

**Hint:** Customer ID and status are object data; type identity and field layout are metadata. Layout depends on runtime/architecture/version, so serialization needs its own schema.

### Exercise 2. Type Identity

Two plugins both declare a type named `Document`, yet one plugin has a different field layout.

- Why is comparing names insufficient?
- What information should metadata identity include?
- What must the runtime do before casting or dispatching?

**Hint:** Consider module/loader identity, version, and type relationships; verify descriptor compatibility before use.

### Exercise 3. Bounds Checks

An index calculation overflows prior to accessing an array.

- Why must the bounds check still validate the final index?
- Can the check be omitted just because the index was computed from valid inputs?
- What else must be checked in size calculations?

**Hint:** Valid inputs do not guarantee intermediate arithmetic will not overflow. Use checked arithmetic and validate the index after computation.

### Exercise 4. Runtime Metadata and GC

A moving collector relocates an object, yet a reference in a register is not updated.

- Which metadata helps the collector find references?
- What are the consequences of an incorrect stack map?
- Why must metadata match the code version?

**Hint:** Stack maps/safepoint maps describe reference locations. The old reference may point to memory no longer holding the object; maps must match actual code and layout.

### Exercise 5. Dynamic Dispatch Cache

The runtime caches a plugin's method entry. The plugin is later unloaded and a new module is loaded.

- What risk does the old cache pose?
- When must invalidation happen?
- Which references must be tracked while a method is running?

**Hint:** The cache could point to unloaded code or an incompatible new module. Drain frames/callbacks, invalidate caches, and unload only once no borrowers remain.

### Exercise 6. Verifier and Runtime Checks

A module passes verification yet receives an index over the network at runtime.

- What did the verifier prove?
- What remained unknown at load time?
- Which runtime checks are needed when accessing the array?

**Hint:** The verifier validates code structure and consistency; it cannot know future index values. Null/lifetime checks where applicable and bounds checks at access time are required.

### Exercise 7. Metadata Versioning

A new runtime adds a mandatory field to type metadata. An old module lacks that field.

- How should the runtime handle it?
- When can a default be used?
- When must the module be rejected?

**Hint:** Base decisions on schema version and semantics. If a default preserves the contract it may be acceptable; if the missing field breaks safety guarantees or causes incompatible layout, reject it.

### Exercise 8. Reflection and Trimming

An application looks up a plugin type by name at runtime. The build process stripped metadata for types without static references.

- Why can reflection fail?
- How should metadata be declared or preserved?
- What is the trade-off with artifact size?

**Hint:** Dynamic dependencies are invisible to static build tools. Preservation/registration metadata for plugins is needed; artifacts may grow larger while keeping reflection functional.

## Takeaways

- Metadata describes modules, code, types, objects, and execution state; it supports loading, linking, dispatch, GC, and diagnostics.
- Type descriptors describe identity, kind, layout, fields, methods, and type relations; objects store instance values.
- Object headers are one implementation approach, not a mandatory rule across all runtimes.
- RTTI and reflection allow inspecting or discovering structure at runtime; capabilities and permissions depend on the runtime.
- Runtime checks may include type, cast, null, bounds, access, arithmetic, handle, and resource limit checks.
- Pre-execution verification validates code structure; runtime checks validate dynamic values and state.
- Stack maps and safepoint metadata help the runtime locate references in frames/registers during memory management.
- Metadata caches accelerate lookups yet require invalidation when types/modules change or unload.
- Metadata versioning must ensure both structural and semantic compatibility.
- Untrusted metadata must be validated; bugs in layout, type identity, or stale caches can cause type confusion.
- Runtime checks have overhead, yet should be eliminated only when the compiler/runtime proves safety conditions hold.
- These principles apply to **runtimes of programs and software in general**, not tied to any single programming language.
