# Records, Objects, and Type Metadata When Supported by the Model

While a program is running, data is more than raw bytes sitting in memory. The runtime and software components may need to know which fields a byte region represents, what each field means, which type an object belongs to, how to access a property, and whether type checks can be performed at runtime. Some models provide **type metadata** to support these tasks; other models keep only the data needed for execution without storing complete type information.

This lesson belongs to the **Data Representation** chapter of **RUNTIME_FUNDAMENTALS**: understanding the runtime of programs and software in general, independent of any single programming language. We will distinguish **records**, **objects**, and **type metadata**, and examine how these concepts affect memory layout, data validation, behavior invocation, debugging, and data exchange across components.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain records and objects from the perspective of runtime data representation.
2. Distinguish field structure, object identity, values, and references.
3. Describe why field layout, alignment, padding, and size depend on the data model/ABI.
4. Explain what type metadata is, what information it can hold, and when the runtime needs it.
5. Distinguish static types, dynamic types, type descriptions in binary files, and metadata retained at runtime.
6. Recognize models that do not retain complete metadata, such as type erasure or raw byte data.
7. Distinguish in-memory layout from serialization formats or exchange protocols.
8. Analyze risks in type casting, misinterpreting metadata, field access, and object sharing.

## 1. Records, Objects, and Data Types

### 1.1. What Is a Record?

A **record** is a data structure composed of multiple **fields** grouped under a model. Each field has its own position and meaning; fields may hold numbers, characters, flags, references, or other structures.

Example of a record describing a job:

```text
JobRecord
  id          : job identifier
  created_at  : creation timestamp
  priority    : priority level
  state       : status
  retry_count : retry count
```

Records group related values into a structured unit. The runtime may access fields by offset or via a schema description, depending on the model. A record may simply be plain data without methods, an object header, or runtime type metadata.

### 1.2. What Is an Object?

An **object** is a data entity recognized and used according to the execution environment's model. In some systems, an object has its own identity, lifetime, mutable state, and associated behavior. In other systems, the word "object" may refer merely to a data region or structured value.

An object can contain fields just like a record, yet the concept of an object sometimes also includes:

- **Identity:** distinguishing this entity from another, even when contents match.
- **State:** the values currently held by the entity.
- **Behavior:** operations that can be performed on or through the entity.
- **Lifetime:** when it is created, used, and terminated.
- **Relationships:** references to other objects, parent/child components, or interfaces.

Not every object model includes all of these characteristics. An immutable object may not change state; a record value may be compared by value without independent identity.

### 1.3. Records and Objects: Two Intersecting Perspectives

| Perspective | Record | Object |
| --- | --- | --- |
| Focus | Grouping data fields. | Entity managed under a runtime model. |
| Components | Fields and values. | May include fields, identity, behavior, and metadata. |
| Comparison | Usually comparable by field contents if defined by the model. | Comparable by identity or by value depending on contract. |
| Lifetime | Depends on storage region and data management. | May be managed by the runtime as a lifecycle-tracked entity. |
| Behavior | Behavior is not necessarily attached to the record. | May have methods or operations tied to the object type. |
| Metadata | May be described by an external schema or lack runtime metadata. | May carry a descriptor, class/type information, or header, though not mandatory. |

An object can contain a state record; a record can be stored inside an object; a data structure can be represented as an object in one runtime yet as a byte sequence in another. Therefore, **records and objects are not two opposing memory kinds**. They are overlapping modeling concepts.

### 1.4. Example of Identity vs. Value

Suppose two objects have identical contents:

```text
Object A: { name = "Lan", score = 90 }
Object B: { name = "Lan", score = 90 }
```

If the model compares by **value**, A and B can be considered equal because their fields match. If compared by **identity**, A and B remain two distinct entities because they were created separately.

This distinction affects:
- Using objects as keys in a hash table.
- Checking whether two references point to the exact same entity.
- Observing state mutations through another reference.
- Copying objects and sharing references.
- Determining lifetimes and ownership.

Do not infer identity rules merely from two memory regions having identical contents.

## 2. Field Representation and Memory Layout

Ultimately, a record or object must be represented according to rules specified by the runtime, compiler, ABI, or data format. For an in-memory structure, fields may be placed at various offsets.

### 2.1. Field Layout

Illustrative example of a record with three fields:

```text
Record:
  status : 1 byte
  count  : 4 bytes
  total  : 8 bytes
```

A hypothetical layout might be:

```text
Offset   Content
0        status
1..3     padding
4..7     count
8..15    total
```

Padding can be inserted to satisfy field **alignment** requirements. Thus, total record size can exceed the sum of its field sizes.

This is only an example. Actual layout depends on alignment rules, ABI, compiler, packing options, architecture, and data types. Never use offsets from an example to directly read an arbitrary structure.

### 2.2. Alignment and Padding

**Alignment** is a requirement or recommendation regarding the address at which a data type should be placed. For example, an 8-byte value may be required to reside at an address divisible by 8 on a given ABI. If the preceding field ends at an unsuitable offset, padding is added to advance the next field to an appropriate position.

Reasons for alignment:
- Hardware can access aligned data more efficiently.
- Some architectures or operations mandate concrete alignment.
- ABIs need consistent layout across independently compiled components.
- SIMD/vector or atomic operations may impose their own requirements.

| Factor | Impact on layout |
| --- | --- |
| Field size | Determines the bytes occupied by data under its representation. |
| Alignment | Determines valid or optimal starting offsets. |
| Inter-field padding | Creates gaps to align the subsequent field. |
| Tail padding | Helps each element in a record array align properly. |
| Packing option | May reduce padding while introducing unaligned access or ABI incompatibility. |
| Architecture/ABI | Defines sizes, alignment, and calling/exchange conventions. |

Do not change packing on one side of a binary interface without ensuring the other side uses the exact same convention.

### 2.3. Nested Records and Arrays of Records

A field may contain another record or a reference to another record. If embedded directly, the child record's size and alignment can affect the parent record's layout. If holding only a reference, the child data region can sit elsewhere in memory.

```text
CustomerRecord
  customer_id
  address:
    street
    city
    postal_code
  orders_reference
```

In this example, `address` could be a directly nested record; `orders_reference` could be a pointer or handle to an order collection stored elsewhere. Actual representation depends on schema and runtime.

An array of records typically spaces elements by stride—the byte distance from the start of one element to the start of the next. Stride can include tail padding. When accessing the i-th element, the runtime or machine code computes the address from base, index, and stride according to defined rules.

### 2.4. Layout Can Be an Implementation Detail

A public interface may commit to field names and meanings without committing to byte order or offsets. Conversely, a binary ABI may commit to a concrete layout because independent components must access the same structure.

Distinguish:
- **Logical schema:** which fields exist and their meanings.
- **In-memory layout:** how bytes and fields are arranged at runtime.
- **ABI layout:** binary arrangement/conventions components must obey to interoperate.
- **Wire format:** representation used when transmitting or storing data.

These four layers can relate to each other yet are not automatically identical.

## 3. References, Pointers, and Object Identity

A field can hold data directly or a reference to other data.

### 3.1. Inline Value vs. Reference

```mermaid
flowchart LR
    A["Record A"] --> V["Value field: number 42"]
    A --> R["Reference field"]
    R --> O["Object B in another memory region"]
```

With an **inline value**, the value's bytes sit straight inside the containing record's region. With a **reference**, the field stores information allowing lookup of another object or data region. A reference can be an address, offset, handle, index, or another token form.

| Characteristic | Inline value | Reference |
| --- | --- | --- |
| Data location | Resides inside the container. | Resides in another region or is managed via a handle. |
| Copying the record | May copy field bytes directly per rules. | May copy only the reference, leaving both copies pointing to one object. |
| Identity | Usually tied to the stored value. | Can preserve the target object's identity. |
| Lifetime | Usually follows the container's lifetime. | Can be independent, longer, or shorter than the container. |
| Risks | Wrong layout, padding, representation. | Dangling references, use-after-free, aliasing, reference cycles. |

Not every reference is a machine pointer. Runtimes can use indirect handles, compressed references, or managed references to support moving objects and checking permissions.

### 3.2. Aliasing

**Aliasing** occurs when multiple variables or fields reference the same data region/object. A thread or component mutating through one reference can cause another party to observe the changed state.

```mermaid
flowchart TB
    A["Variable p"] --> O["Shared object"]
    B["Field owner.current"] --> O
    C["Variable q"] --> O
```

Aliasing can be beneficial by avoiding copies of large data. Yet it makes mutation rights and lifetimes harder to reason about. Determine:
- How many parties hold references?
- Which party is permitted to mutate?
- Is synchronization needed under concurrent access?
- Who decides when the object is freed?
- Can the object be replaced with a new version without affecting existing reference holders?

### 3.3. Copy Semantics and Reference Semantics

When assigning or passing a value, the runtime can:
- Copy the data content.
- Copy a reference to the same object.
- Transfer ownership.
- Perform a *shallow copy* or a *deep copy*.
- Use copy-on-write mechanisms.

These choices affect how multiple components observe and mutate data. A shallow copy may create a new record whose internal reference fields still point to the old objects. A deep copy may duplicate the entire object graph, though cycles and identity must be handled.

Do not assume assignment or parameter passing always copies the entire object. Check the contract of the runtime model or API.

## 4. What Is Type Metadata?

**Type metadata** is information describing data types that tools or the runtime can use beyond the data values themselves. Metadata can exist in binary files, in runtime memory, in external schemas, or only in development tools.

Depending on the model, metadata can describe:
- Type name or identifier.
- Size and alignment.
- Field list, field types, and offsets.
- Element type if an array or collection.
- Inheritance, interface, or protocol relationships.
- Supported operations/methods.
- Initialization and destruction rules.
- Reference management, garbage collection, or tracing info.
- Serialization/deserialization rules.
- Schema version and compatibility.

There is no requirement that every runtime preserve all of this information. Some systems keep minimal metadata strictly for execution; some provide full reflection; some strip names and type info after compilation.

### 4.1. Metadata Differs from Object Data

Suppose an object holds two fields:

```text
Person:
  age = 30
  active = true
```

The values `30` and `true` are **state data**. The information that `Person` has an integer field `age` and a boolean field `active`, its size, and each field's offset is **type metadata** if stored or exposed by the runtime.

A hypothetical type descriptor:

```text
TypeDescriptor:
  type_id: Person
  size: ...
  alignment: ...
  fields:
    - name: age
      type: Integer
      offset: ...
    - name: active
      type: Boolean
      offset: ...
```

This is an illustrative representation, not a standard format. Metadata can use numeric IDs, lookup tables, stripped info, or runtime-specific structures.

### 4.2. Where Does Metadata Live?

| Location | Example | Who can use it? |
| --- | --- | --- |
| Object/executable files | Symbol tables, type descriptions, debug info, load metadata. | Linker, loader, debugger, analysis tools. |
| Runtime memory | Type descriptors, class metadata, method tables, GC maps. | Runtime, dispatcher, collector, reflection API. |
| External schemas | JSON Schema, database schemas, IDLs, protocol specs. | Validators, serializers, clients/servers, migration tools. |
| Application-managed metadata | Registries, type ID mapping tables, plugin configs. | Application or host. |
| No metadata retained | Byte data and layouts known via external contract. | Direct-access code or schema-driven decoders. |

Debug information may hold variable names and detailed types without necessarily being loaded at runtime. Conversely, a runtime may keep minimal metadata for the garbage collector or dynamic dispatch even when debug info has been stripped.

### 4.3. Metadata Is Not Always Complete or Trustworthy

Metadata can:
- Be stripped to reduce binary size.
- Retain only IDs or offsets without field names.
- Change across versions.
- Fail to reflect dynamic values or external data.
- Be unverified if arriving from untrusted sources.
- Be valid only within a specific ABI/runtime scope.

Therefore, the mere existence of metadata does not prove data is valid or safe. Check the source, version, scope, and how metadata is validated.

## 5. Static Types, Dynamic Types, and Runtime Metadata

### 5.1. Static Types

A **static type** is type information determined or checked prior to execution, typically during analysis or code generation. It helps tools catch mismatches before the program runs and select appropriate code generation.

However, static type information may not survive intact into the runtime. After optimization or metadata stripping, the program may retain only machine operations and finalized layouts.

### 5.2. Dynamic Types

A **dynamic type** is the actual type of a value or object at runtime under a supporting model. A runtime may allow checking the actual type, dispatching by type, or querying a type description.

Conceptual example:

```text
value = receive_input()

if runtime_type_of(value) == "Text":
    process_text(value)
else if runtime_type_of(value) == "Number":
    process_number(value)
else:
    reject(value)
```

This is pseudocode illustrating introspection; not every runtime provides such a type query function. A system may use tags, type IDs, descriptors, or other checking rules.

### 5.3. Runtime Type Information (RTTI)

**RTTI** is the common name for mechanisms exposing partial type information at runtime. Depending on the platform, RTTI can support:
- Determining an object's dynamic type.
- Checking type relationships or castability.
- Locating appropriate methods or interfaces.
- Supporting reflection and debugging tools.
- Handling dynamically loaded data types.

RTTI does not equate to full reflection. A runtime may know which descriptor an object belongs to without letting you enumerate every field or invoke every method by name.

### 5.4. Type Erasure

**Type erasure** is an implementation approach where portions of concrete type information are no longer retained or visible at runtime. For instance, multiple types may be represented using the same reference form or general data structure after compilation.

Type erasure can shrink metadata and simplify execution models, yet limits querying the original type. When data checks are required, the runtime may rely on tags, schemas, protocols, or application-level validation.

### 5.5. Comparison

| Aspect | Static type | Dynamic type / runtime metadata |
| --- | --- | --- |
| When determined | Before execution or during code generation. | While the value/object exists. |
| Goal | Checking, optimizing, and guiding code generation. | Runtime checking/dispatch/inspection by actual type. |
| Must store type names at runtime? | No. | No; may retain only tags or IDs. |
| Can it be stripped? | Yes, once used for code generation. | May be stripped down or unsupported. |
| Example task | Checking field compatibility before building an executable. | Checking object type when receiving data or invoking dynamic methods. |

Do not view static and dynamic types as mutually exclusive models. A system can check static types at build time while retaining partial dynamic metadata to serve the runtime.

## 6. Object Headers, Descriptors, and Method Tables

Some runtimes place metadata or a reference to metadata near the object's data region. Others store info in external tables or infer it from handles. This is an implementation decision.

### 6.1. Object Header

In some managed object models, the memory region may start with an **object header** containing info such as:
- Reference to a descriptor or class metadata.
- Status flags, hash, or synchronization info.
- Garbage collector tracking info.
- Size or special state depending on runtime.

Following the header may be the object's data fields. Yet **not every object has the same kind of header**. A plain record or POD structure may hold only fields; a runtime may place headers externally or use indirect handles.

```mermaid
flowchart TB
    O["Object representation region"]
    O --> H["Header / metadata reference (if present)"]
    O --> F["Data fields"]
    H --> D["Type descriptor or class metadata"]
    D --> M["Field, method, GC info..."]
```

This diagram illustrates one common design, not a mandatory layout.

### 6.2. Type Descriptor

A descriptor can store shared type descriptions for many objects of the same type. Instead of duplicating field names and method descriptions inside every object, the runtime stores one descriptor and each object keeps a reference to it.

Benefits:
- Reduces metadata duplication.
- Enables type-based dispatch or introspection.
- Supports cast checks and type relationship checks.
- Assists collectors in identifying references inside objects if needed by the runtime.
- Supports serializers or debuggers when corresponding metadata exists.

Descriptors are typically shared, so the runtime must manage their lifetimes and access safety if metadata can be dynamically loaded or unloaded.

### 6.3. Method Tables and Dynamic Dispatch

Some models support invoking behavior dynamically by type. In that case, the runtime may consult a method table, vtable, interface table, or equivalent registry to locate the right call target.

```mermaid
flowchart LR
    C["Call through interface"] --> R["Dispatch mechanism"]
    R --> T["Descriptor / method table"]
    T --> A["Implementation function A"]
    T --> B["Implementation function B"]
```

Table names and structures vary by runtime. Not every function call goes through a method table; many calls are resolved directly at link time or devirtualized into direct calls.

## 7. What Does the Runtime Use Type Metadata For?

### 7.1. Type Checking and Casting

The runtime can use metadata to verify whether a value belongs to an expected type or compatible relationship. A cast operation can:
- Check the descriptor and return the reference if valid.
- Convert the value to a different representation.
- Merely change interpretation without transforming bytes.
- Fail if types are incompatible.

Distinguish **checked type casts** from **reinterpretation**. Reading the same bytes under a different type does not turn the data into a valid value of the new type.

### 7.2. Reflection and Introspection

**Reflection** typically allows querying or manipulating metadata of types, fields, methods, or properties at runtime. **Introspection** is the ability to observe the structure/state of an object or system; its scope can be narrower than reflection.

Example tasks:
- Displaying object fields in a debugger.
- Generating forms from metadata.
- Logging with type names and property names.
- Building generic serializers.
- Implementing plugin registries or dependency injection.
- Inspecting interfaces exposed by a module.

Reflection may be restricted due to security, performance, stripped metadata, or lack of runtime model support.

### 7.3. Garbage Collection and Memory Management

A garbage collector may need to know which locations inside an object or stack may hold references. Type metadata or GC maps help the collector distinguish references from ordinary numeric data.

Not every system with type metadata uses garbage collection; nor does every garbage collector need full public-style type metadata. Some runtimes use tags, compiler-generated maps, conservative scanning, or other management mechanisms.

### 7.4. Serialization and Deserialization

Metadata/schemas help convert objects into transmittable data or reconstruct them from saved data. Serializers need to know which fields to export, data types, wire names, versions, and conversion rules.

However, **memory layout is not a wire format**. Never send raw bytes of an object containing headers, pointers, padding, or internal addresses over a network expecting another system to decode it.

### 7.5. Debugging and Profiling

Metadata helps tools:
- Map code addresses back to function names or source lines.
- Display types and fields in debuggers.
- Analyze object graphs.
- Track allocations by type.
- Determine sizes and layouts.
- Interpret stack traces and runtime state.

Debug information can reside in separate files rather than being kept in the running image.

## 8. Record/Object Layout and Serialization Are Two Different Concerns

A common design mistake is treating in-RAM structures as a data transmission format. The two models serve different goals.

| Criterion | In-memory layout | Serialization / wire format |
| --- | --- | --- |
| Purpose | Optimize access and execution within a runtime/ABI. | Exchange, store, or restore data. |
| Addresses | May contain pointers or process-dependent references. | Usually uses IDs, offsets, or address-independent structures. |
| Padding | May exist due to alignment. | Usually explicitly defined or omitted. |
| Endianness | Depends on architecture and ABI. | Specified by format/protocol or text encoding. |
| Metadata | May reside outside the object or be stripped. | Schema/version may be attached or specified separately. |
| Compatibility | Often depends on ABI, compiler, runtime, and version. | Depends on versioning and wire compatibility rules. |
| Lifetime | Tied to process/runtime. | Can persist long-term outside the process. |

### 8.1. Example: Do Not Send Raw Object Bytes

Suppose an object in RAM contains:
- An internal header.
- A pointer to a string.
- Runtime flags.
- A numeric field.
- Padding.

If you write the raw byte region to a file, the pointer address is meaningful only in the old process; header and padding may differ in another runtime. When read on another machine, those bytes will not form a valid object.

The proper approach is defining a wire format, for example:

```json
{
  "id": "job-42",
  "priority": 3,
  "state": "queued"
}
```

The serializer converts logical state into a well-defined format. The deserializer validates schema, types, required fields, and version before constructing a new object.

### 8.2. Schema Versioning

When record structures evolve, previously saved data or legacy messages may still exist. Specify:
- Is the new field required?
- How is a removed old field handled?
- Where are default values applied?
- Can unknown fields be ignored?
- Is data migration needed?
- Are reader and writer versions compatible?

Schema versioning is a data contract; it does not automatically equate to class versioning or memory layout.

## 9. Type Metadata Across Different Models

Not all runtimes keep type information the same way. The following table outlines general models.

| Model | Metadata possibly retained at runtime | How data is accessed |
| --- | --- | --- |
| Minimal native machine code | Very little; some info remains only in debug files. | Machine code uses offsets, addresses, and ABI conventions. |
| Managed object model runtime | Descriptors, class metadata, method tables, GC metadata. | Runtime uses metadata or headers to manage objects. |
| Bytecode virtual machine | Type tables, class/method metadata, module descriptors. | VM verifies, loads, and executes under the bytecode model. |
| Reflection-enabled runtime | Names, fields, methods, and type relationships. | Reflection/introspection APIs query metadata. |
| Type-erased runtime | Only partial tags or no original generic types. | Relies on shared representations, static checks, or auxiliary metadata. |
| Schema-driven data | Metadata may live outside objects, in schemas or registries. | Parsers/serializers consult schemas to interpret records. |
| Bare-metal / firmware | May have no dynamic type metadata. | Code accesses data via predetermined layouts and addresses. |

### 9.1. Native Models Do Not Mean Typeless

A native program may have made heavy use of type information during build time. The compiler can use types for checking, optimization, and computing access offsets, then strip type metadata from the runtime image. Therefore, "no runtime reflection" does not mean the program never had a type model.

Conversely, a native program can retain RTTI, descriptors, or runtime-supplied metadata. This capability depends on ABI, toolchain, and runtime, not an automatic trait of all machine code.

### 9.2. Dynamic Metadata Has Costs

Retaining metadata can increase:
- File size or runtime memory footprint.
- Load and initialization time.
- Lookup or dispatch overhead.
- Attack surface if dynamic introspection or type loading is exposed.
- Management complexity when plugins or modules are unloaded.

In return, metadata supports reflection, validation, generic serialization, debugging, and memory management. Design must balance functional needs against overhead and trust boundaries.

## 10. Type Checking and Data Safety

Type metadata is useful, yet cannot replace input data validation.

### 10.1. Declared Types Do Not Guarantee Valid Values

A field described as an integer can still hold a value outside business bounds, such as a negative retry count or an ID of 0 when forbidden by contract. Types constrain representation domain or value category at one level; validation must check business invariants.

Examples:
- Integer type does not guarantee quantity is non-negative.
- String type does not guarantee content is a valid email address.
- Timestamp type does not guarantee time falls within an acceptable window.
- Reference type does not guarantee the target object is still alive.
- Enum type does not guarantee values received from external data belong to the supported set if the wire format permits unknown values.

### 10.2. Type Confusion

**Type confusion** is a bug where data is interpreted or processed as a type different from its actual type per contract. Causes include unsafe casts, mismatched metadata, layout version mismatches, faulty tag checks, or forged data.

Consequences can include:
- Reading wrong offsets or sizes.
- Calling wrong methods/target addresses.
- Bypassing permission checks.
- Interpreting data bytes as references.
- Corrupting state or causing security vulnerabilities.

### 10.3. Validating Tags and Descriptors

For a value that can take multiple forms, the runtime may use a tag or descriptor to determine interpretation:

```text
TaggedValue:
  tag: TEXT | NUMBER | RECORD | OBJECT
  payload: corresponding data
```

Before reading the payload, the consumer must confirm the tag matches and check sizes/bounds. If data originates externally, never trust a tag simply because it is present in the message; validate structure and values.

### 10.4. Casts, Reinterpretation, and Validation

| Operation | Meaning | Risks to control |
| --- | --- | --- |
| Checked cast | Verifies whether object is compatible with target type. | Handling failure cases and subtype/supertype rules accurately. |
| Numeric conversion | Converts values between numeric forms. | Overflow, precision loss, rounding, range. |
| Reinterpretation | Interprets the same bytes under another structure. | Alignment, aliasing, endianness, size, and validity. |
| Deserialization | Constructs structures from external data. | Schema, size, tag, version, and validation. |
| Reflection-based access | Accesses fields/methods via metadata. | Access permissions, missing names, untrusted metadata. |

## 11. Comprehensive Example: A Job Record in the Runtime

Suppose a system processes a job queue. Each job has an ID, creation time, priority, and payload. The runtime can represent a job as a record or an object; the choice depends on identity, lifecycle, and resource management needs.

### 11.1. Logical Model

```text
Job:
  id          : identifier
  created_at  : timestamp
  priority    : integer
  status      : state
  payload     : reference to payload data
```

Fields describe the logical model. Payload is referenced separately to avoid copying large data into every job record.

### 11.2. Hypothetical Metadata

```text
TypeDescriptor: Job
  field_count: 5
  fields:
    id         -> Identifier
    created_at -> Timestamp
    priority   -> Integer
    status     -> JobState
    payload    -> Reference<Payload>
```

The descriptor can be used to generate forms, validate schemas, serialize, or display the object in a debugger. A minimal runtime might omit this descriptor; the application can still access fields via compiled layout.

### 11.3. Processing Flow

```mermaid
flowchart TD
    A["Receive job data"] --> B["Decode per schema"]
    B --> C{"Valid structure and types?"}
    C -->|No| X["Reject data"]
    C -->|Yes| D["Create Job record/object"]
    D --> E["Attach payload and initial status"]
    E --> F["Enqueue job"]
    F --> G["Worker reads and updates status"]
    G --> H["Serialize result or event"]
```

In this flow, the schema can be applied before creating the object; runtime metadata can support introspection or serialization after the object exists. Those two roles do not necessarily use the same metadata structure.

### 11.4. Points to Determine

- Are jobs compared by ID or by object identity?
- Is payload copied or shared via reference?
- Who owns the payload and when is it freed?
- Can status be updated concurrently by multiple workers?
- Does the serializer export all fields or only public ones?
- How are older schema versions read?
- Does the runtime retain enough metadata for debuggers to display fields?
- How is external data validated before creating the object?

## 12. ABI Compatibility and Boundaries Between Components

When two independently built components exchange records or objects directly through memory, they must agree on an **ABI** (*application binary interface*) or equivalent contract.

An ABI may specify:
- Sizes and alignments of data types.
- Offsets and order of fields in public structures.
- How values and references are passed.
- How results are returned and errors handled.
- Calling conventions and register preservation.
- Symbol naming and linking conventions.
- Cross-version compatibility rules.

If the two sides use different layouts, one side may read the wrong field even though both believe they are accessing a record with the same name.

### 12.1. Do Not Pass Internal Objects Across Incompatible Boundaries

An object may contain:
- Pointers valid only in the current process.
- Runtime-private headers.
- Vtables or descriptors meaningful only in the running image.
- References to heap or GC-managed objects.
- Padding and internal synchronization state.

Therefore, do not share raw object bytes directly across different processes, machines, or runtime versions unless an explicit ABI/IPC contract is designed. Typically convert to a wire format or use schema-based IPC APIs.

### 12.2. Record Changes and Binary Compatibility

Adding fields, changing types, altering alignment, or reordering fields can break the ABI. If an older component accesses fixed offsets while a newer component altered layout, it may read garbage or overwrite another field.

Risk mitigation techniques:
- Use opaque handle APIs instead of exposing internal layouts.
- Version structures or interfaces.
- Include size/version fields in structures if required by contract.
- Keep wire schemas stable and convert at boundaries.
- Test compatibility across independently compiled builds.
- Change layouts only when all consumers update in a coordinated plan.

## 13. Common Misconceptions

| Misconception | More accurate understanding |
| --- | --- |
| "Records and objects are mutually exclusive concepts." | Objects can contain records; records can form the state part of objects. |
| "Every object has a header and vtable." | Those are specific implementation choices; many records/objects have no such header. |
| "Type names always exist at runtime." | Metadata may be stripped or reduced to IDs/offsets. |
| "Having type metadata guarantees data is valid." | Metadata describes structure; validation must still check values and business invariants. |
| "Same content means the same object." | Value equality differs from identity. |
| "Copying an object always copies all nested data." | It may be a shallow copy, deep copy, copy-on-write, or reference copy. |
| "In-RAM layout can be used directly as a network format." | Pointers, padding, headers, endianness, and ABI prevent internal layout from being a stable wire format. |
| "Reflection always exists in every runtime." | Reflection is a model-dependent feature; metadata may be stripped or unavailable. |
| "Type erasure eliminates all checking ability." | Some tags or auxiliary metadata may remain; available info depends on implementation. |
| "A cast only changes a type label." | A cast may check, convert, or merely reinterpret bytes; know the exact operation. |
| "ABI only cares about function names." | ABIs also define layout, calling conventions, alignment, arguments, return values, and many binary details. |

## 14. Self-Check Exercises

### Exercise 1. Record or Object?

A structure containing ID, status, and creation time is stored in an array. It has no methods or separate identity beyond its business ID.

- Can it be described as a record?
- What must be known before calling it an object?
- Is the entity's identity defined by the business ID or the memory region address?

**Hint:** It can be described as a record because the focus is on fields. If the runtime manages it as an object, you need to know the identity and lifetime model. A business ID does not automatically equate to an address or runtime identity.

### Exercise 2. Padding and ABI

A record has a 1-byte field followed by an 8-byte field. Why can the total size exceed 9 bytes?

- What gaps can alignment introduce?
- Why should offsets not be hard-coded when the ABI is unspecified?

**Hint:** The 8-byte field may need to start at an offset divisible by its alignment, introducing inter-field padding and possibly tail padding. Offsets depend on ABI and layout flags.

### Exercise 3. Identity and Value

Two objects have identical fields yet were created separately.

- Can they be equal by value?
- Do they necessarily share the same identity?
- How does copying a reference differ from deep copying?

**Hint:** They can be equal by value yet differ in identity. Copying a reference creates an alias to the same object; deep copying can create a new entity and copy the data graph per rules.

### Exercise 4. Stripped Metadata

A native program cannot query field names at runtime yet still reads data accurately.

- Does that prove the program had no types during build time?
- What minimal information might the runtime still hold?

**Hint:** No. The compiler may have used types to generate code and then stripped metadata. The runtime can still know offsets/sizes via generated code, or retain minimal tags/descriptors if needed.

### Exercise 5. Serialization

An object has a reference field pointing to a string on the heap. Why is writing raw object bytes to a file and reading them in another process unsafe?

- What does the reference depend on?
- How should the wire format represent the string?
- How does schema versioning help?

**Hint:** Heap addresses are meaningful only within the old address space. Wire formats should encode content or address-independent identifiers, with schemas and versioning rules.

### Exercise 6. Type Confusion

An external message declares a `RECORD` tag, yet its payload is shorter than the record's minimum size.

- Should you trust the tag and read fields immediately?
- What checks are needed before accessing fields?
- How far does schema metadata help?

**Hint:** No. Check length, version, required fields, offsets/bounds, and value validity. Schemas describe structure, yet the schema itself must also be trusted and applied properly.

## Key Takeaways

- **Records** focus on grouping data fields; **objects** may also carry identity, state, behavior, and lifecycle under a runtime model.
- Records and objects can overlap; not every object has a header, vtable, or dynamic type metadata.
- In-memory layout depends on field sizes, alignment, padding, ABI, and runtime rules.
- References can create aliases to the same object; mutation rights, ownership, and lifetimes must be specified.
- **Type metadata** can describe type IDs, fields, offsets, methods, type relationships, GC, or serialization; support varies by runtime.
- Static types can be used during code generation and stripped afterward; dynamic types/RTTI exist only to the extent supported by the environment.
- Reflection, type erasure, object headers, and descriptors are modeling/implementation choices, not universal features.
- Internal layout does not automatically serve as a wire format; schemas, serialization, and versioning are needed at storage/communication boundaries.
- Metadata does not replace validation: external data, casts, references, and versions still must be verified.
- These principles apply to **runtimes of programs and software in general**, not tied to any single programming language.
