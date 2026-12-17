# Boxing, Unboxing, and Dynamic Value Representations Where Applicable

> **Chapter:** Data Representation  
> **Scope:** Runtimes of programs and software in general, independent of programming language. This lesson explains how a value is converted between direct storage and general object/value representations, why some runtimes require boxing and unboxing, and how systems represent dynamically typed values.

## 1. Why Are Boxing and Unboxing Needed?

During execution, programs process many kinds of values: integers, floats, characters, booleans, object references, data structures, and heterogeneous data. Each kind can have different sizes, storage mechanisms, and operational rules.

Some software components need to work with multiple kinds of values through **a common storage or transport interface**. For example:

- A list needs to hold numbers, strings, and objects together.
- An event queue needs to store payloads of varying types.
- A generic API needs to accept values whose concrete type is determined only at runtime.
- A reflection system needs to represent values for runtime type inspection and dynamic manipulation.
- A library or communication boundary needs to standardize how diverse values are passed.

One solution is converting a value with a concrete representation into a more general form. In certain models, this operation is called **boxing**. When the concrete representation must be retrieved again, the system performs **unboxing**.

Not every runtime requires boxing. A system can store values directly, use tagged unions, virtual registers, pointers, or another representation without creating separate box objects. Therefore, the goal of this lesson is understanding **representation problems and trade-offs**, rather than assuming a single technique is mandatory.

After this lesson, you should be able to:

1. Distinguish direct values, references, and boxed values.
2. Explain boxing and unboxing from a runtime representation perspective.
3. Recognize tagged values, tagged unions, boxed objects, and several dynamic value representations.
4. Analyze lifetime, identity, aliasing, memory management, and errors during unboxing.
5. Evaluate overhead and identify when a data boundary can trigger boxing.

## 2. First: How Is a Value Represented?

Conceptually, a value can be described by:

- **Payload (content):** the information the program needs, such as the number 42 or character 'A'.
- **Type:** rules of interpretation and valid operations on the payload.
- **Storage:** register, stack, heap, data region, object, or elsewhere.
- **Access method:** whether the value is read directly, via reference, handle, or lookup.
- **Lifetime:** when the value is created, remains valid, and is reclaimed.

For example, the integer 42 can be stored directly in a register or fixed-size memory slot. An object describing the number 42 can also be stored elsewhere while a variable holds only a reference to that object.

~~~mermaid
flowchart LR
    A["Numeric value 42"] --> B["Direct representation"]
    A --> C["Boxed representation"]
    B --> D["Payload sits directly in storage slot"]
    C --> E["Variable holds reference/handle"]
    E --> F["Box object holds payload and metadata"]
~~~

These are two conceptual representations. Actual implementations may use registers, stack, heap, handles, tagged pointers, or other optimizations.

### 2.1. Direct Values

In direct (unboxed) representation, the payload is stored directly in the data slot used by the program. For example, an integer may occupy a machine word or part of a word per architecture and runtime conventions.

Common advantages:

- No wrapper object needed merely to hold the payload.
- Fewer levels of indirection when accessing and manipulating.
- Easy contiguous placement in homogeneous arrays or data regions.

Limitation: direct representation often requires knowing size and interpretation rules upfront. If a single storage slot must hold diverse value types, the runtime needs an additional way to distinguish type and size.

### 2.2. Reference Values

In reference representation, a variable stores an address, pointer, or handle pointing to data managed elsewhere. The data may be a complex object, a heap region, or a runtime-managed structure.

A reference is not the payload itself. Reading content may require one level of indirection. References can also carry identity: two variables pointing to the same object can observe shared state mutations.

### 2.3. Do Not Equate Stack with Direct Values, or Heap with Boxing

Direct values can reside on the stack, in registers, or in arrays; boxed objects are commonly allocated on the heap in many models, though this is not an absolute rule. Runtimes can optimize and place boxed objects on the stack, eliminate allocations, or represent payloads differently as long as observable behavior remains unchanged.

**Storage location** and **value representation** are two distinct dimensions to separate.

## 3. Boxing — Converting a Value to a Boxed Form

**Boxing** is the operation of converting a value with a concrete representation into a more general representation, typically by creating an object/container holding the payload alongside information needed for the runtime to identify or operate on it.

Conceptual model:

~~~text
value = 42
box_obj = box(value)
~~~

After the operation:

- The payload still represents the value 42.
- A wrapper object or representative structure may be created.
- The box variable holds a reference/handle to that representation.
- The runtime can record type, size, or other metadata needed for generic operations.

~~~mermaid
flowchart TD
    A["Direct value: 42"] --> B["Boxing"]
    B --> C["Create boxed representation"]
    C --> D["Metadata: type, management state if needed"]
    C --> E["Payload: 42"]
    C --> F["Reference/handle to box"]
~~~

### 3.1. Why Do Runtimes Need Boxing?

Situations where boxing may be necessary or beneficial:

| Situation | Representation issue | Possible role of boxing |
|---|---|---|
| **Heterogeneous lists** | One container holds multiple value types | Standardizes elements into a shared object form |
| **Generic APIs** | API must store or return values whose concrete type varies | Adapts values to fit a single uniform interface |
| **Reflection/dynamic invocation** | Tools must inspect and manipulate values at runtime | Wraps value together with type information |
| **Event/message payloads** | Queue receives diverse message types | Stores payloads under a unified contract |
| **Library boundaries** | One side requires reference/object form | Converts value to match the interface contract |

These scenarios are examples; not all strictly require boxing. A runtime can use tagged values, unions, handles, or another dynamic representation to solve the same problems.

### 3.2. Does Boxing Always Allocate on the Heap?

Not necessarily in every case. A traditional model may create objects on the heap, yet optimizers can perform:

- **Escape analysis:** determining that the box does not escape the required scope.
- **Scalar replacement:** replacing the box object with individual component values.
- **Stack allocation:** keeping data in a locally scoped region if permitted by the model.
- **Allocation elimination:** removing allocation if the object never needs to exist as an observable entity.
- **Immediate/tagged representation:** encoding the value directly inside a tagged word without creating a separate box.

Therefore, when analyzing performance, distinguish **boxing at the semantic/type level** from **actual object allocation after optimization**.

## 4. Unboxing — Retrieving the Concrete Value

**Unboxing** is the operation of extracting the payload from a boxed representation and returning it to the concrete form required by subsequent operations.

~~~text
box_obj = box(42)
value = unbox(box_obj, integer_type)
~~~

The runtime or executing component must know the expected type to interpret the payload accurately. Depending on the model, unboxing may:

- Inspect the box's tag/descriptor.
- Verify whether the actual type matches the expected type.
- Read the payload and copy it into a direct storage slot.
- Return the value or a reference to the inner data region.
- Signal an error if the box is null, wrong type, or no longer valid.

~~~mermaid
flowchart TD
    A["Reference/handle to box"] --> B["Unboxing"]
    B --> C["Check box and actual type"]
    C --> D{"Compatible type?"}
    D -->|Yes| E["Read payload"]
    D -->|No| F["Report type error / invalid value"]
    E --> G["Concrete value"]
~~~

### 4.1. Unboxing Is Not Always Type Casting

Unboxing and conversion are two distinct operations:

- **Unboxing:** extracting a value stored inside a boxed representation and restoring its concrete form per contract.
- **Conversion/cast:** transforming a value from one type or value domain to another type/domain.

For instance, retrieving integer 42 from an integer box is unboxing. Turning 42 into floating-point 42.0 is conversion. A runtime may perform both steps back-to-back, yet not every conversion should be called unboxing.

### 4.2. Errors That Can Occur

| Situation | Why it fails | Handling to define |
|---|---|---|
| Empty/null box | No payload to read | Check null/optional before unboxing |
| Wrong type | Actual payload does not match expected type | Check tag/descriptor, report type error |
| Invalidated payload | Object lifetime ended or handle is invalid | Enforce ownership and lifetime |
| Layout/version mismatch | Reader assumes different structure than creator | Validate format and version |
| Unrepresentable value | Accompanying conversion overflows or loses precision | Explicitly define conversion rules |

Unboxing can be safe if types and lifetimes are guaranteed by the type system or runtime. When data arrives from dynamic/untrusted sources, validate before accessing payload.

## 5. Example: A Generic Container

Suppose a system has a list holding multiple kinds of values:

~~~text
items = []
items.add(12)
items.add("report")
items.add(true)
~~~

If the container stores only generic object references, the runtime may need to convert integer 12 and boolean true into boxed representations, whereas the string is already a reference object. When reading back:

~~~text
number = unbox(items[0], integer)
title = cast_reference(items[1], string)
flag = unbox(items[2], boolean)
~~~

This is merely an illustrative model. Another runtime might store elements as **tag + payload** without creating a separate box object per element.

### 5.1. Data After Boxing

| Element | Initial value | Possible representation |
|---|---|---|
| 0 | Integer 12 | Integer box or tagged value |
| 1 | String "report" | Reference to existing string object |
| 2 | Boolean true | Boolean box or immediate/tagged value |

A generic container does not necessarily create boxes for every element. Some types are already references; small values may be encoded directly; some runtimes use one uniform representation.

### 5.2. Boxing Can Alter Identity and Aliasing

When a value is boxed into an object, the runtime must specify whether identity is meaningful. One boxing operation may create a new object; another boxing of the same payload may create a different object. Some runtimes cache certain values or use immediate representations where separate objects do not exist in the way learners might expect.

Therefore:

- Do not assume two boxes with identical payloads share the same identity.
- Do not assume reference comparison equals value comparison.
- Do not assume unboxing and re-boxing preserves identity.
- Check the contract of the concrete model whenever identity is observable.

## 6. Dynamic Value Representations

A **dynamic value** is a value whose concrete type must be determined or checked at runtime, rather than being completely fixed by the storage location's representation.

A runtime supporting dynamic values must know how to distinguish payload kinds to execute operations properly. Several strategies exist.

### 6.1. Tagged Union / Tagged Value

A value is represented by a **tag** indicating its kind and a **payload** holding the data or reference:

~~~text
DynamicValue:
    tag: INTEGER
    payload: 42
~~~

Other examples:

~~~text
{ tag: STRING, payload: reference_to_text }
{ tag: BOOLEAN, payload: true }
{ tag: OBJECT, payload: reference_to_object }
~~~

When executing an operation, the runtime reads the tag to select the appropriate rule. For addition, it may add two numbers, concatenate strings, or raise an error if the type combination is unsupported.

~~~mermaid
flowchart TD
    A["Dynamic value"] --> B["Tag: data kind"]
    A --> C["Payload: data or reference"]
    B --> D["Select operation rule"]
    C --> E["Read data per tag"]
    D --> F["Execute operation"]
    E --> F
~~~

The advantage is explicit interpretation. Costs can include storing the tag, branch checks, and sizing the payload region flexibly enough.

### 6.2. Uniform Object Representation

A system may represent almost all values as generic object references. Each object can carry a header or descriptor so the runtime knows its type, size, and operations.

~~~text
reference -> object
              +----------------------+
              | type / object header |
              | payload              |
              +----------------------+
~~~

In this model, numeric or boolean values may need boxing into objects to conform to the reference interface. The benefit is a unified reference model across the runtime; trade-offs include allocations, indirection, and metadata overhead.

### 6.3. Immediate Values and Tagged Pointers

Some runtimes encode certain value kinds directly inside a machine word or reserve a few bits to distinguish immediate values from pointers. Small values, null, booleans, or range-limited integers can be represented without separate heap objects.

This concept is commonly called an **immediate value** or a form of **tagged pointer/value**. It can reduce allocations, though value ranges and pointer alignment/dereferencing rules depend on architecture, ABI, and runtime.

### 6.4. NaN-Boxing

Some systems exploit special bit patterns in floating-point formats to encode tags and payloads for other value types. One well-known technique is **NaN-boxing**.

This is a specialized implementation technique dependent on floating-point representation, architecture, and runtime conventions. It is not a general trait of all dynamic values and should not be treated as the default mental model when learning runtimes.

### 6.5. Handles or Indirect Reference Tables

The runtime can store a handle/index inside the value and use it to look up a table containing objects or metadata. This decouples the observed value from the object's physical address, which is useful in certain memory management, object relocation, or isolation environments.

Costs include an extra lookup step and table/handle management. Handles may need generation/version counters to detect stale handles pointing to reclaimed and reused slots.

### Comparing the Strategies

| Strategy | Main components | Advantages | Trade-offs |
|---|---|---|---|
| Tagged union/value | Tag + payload | Clear type, easy checks | Space for tag and branch checks |
| Uniform object | Shared object reference | Unified execution model | May require boxing, headers, and indirection |
| Immediate/tagged value | Tag and payload packed in one word | Avoids separate boxes for suitable values | Limited range, architecture-dependent |
| NaN-boxing | Float bit patterns shared with tags | Packs multiple types into one word | Complex and relies on format assumptions |
| Handle table | Handle/index + lookup table | Decouples identity from real address | Extra lookup and handle lifecycle management |

No single strategy is best for every runtime. Choice depends on number of value kinds, payload sizes, GC requirements, architecture, access speed, and compatibility.

## 7. Dynamic Typing and Boxing Are Not the Same Concept

A dynamically typed program does not necessarily box every value. It can use tagged values or immediate representations. Conversely, a statically typed system can still box a value when passing through generic APIs, interfaces, or object containers.

| Concept | Question answered | Example |
|---|---|---|
| **Dynamic typing** | How is a value's type determined/checked at runtime? | Operation inspects actual tag before executing |
| **Boxing** | How is a value converted to a general representation? | Integer wrapped into an object |
| **Unboxing** | How is the concrete value retrieved? | Reading integer payload from a box |
| **Type conversion** | How is a value transformed to another domain/type by rule? | Integer to floating-point |
| **Type erasure** | Which type info is omitted from runtime representations? | Container drops concrete type parameter at runtime |

These concepts can combine, yet cannot substitute for one another. For instance, a statically typed API may still box a value to store it in an object container; a dynamic language may keep integers as immediate values without allocating boxes.

## 8. Object Header, Metadata, and Payload

In object models, a box can contain more than just the payload:

~~~text
+----------------------------------+
| Object header / type descriptor  |
| GC / runtime metadata (if needed)|
| Payload                          |
| Padding / alignment (if needed)  |
+----------------------------------+
~~~

Headers can support:

- Identifying object type or data structure.
- Determining size or descriptor for field traversal.
- Helping the garbage collector locate references.
- Storing status flags, hashes, locks, or synchronization info in some models.
- Supporting runtime dispatch or reflection.

Not every object header holds all of the above. Some metadata lives outside the object in auxiliary tables; some runtimes use pointer tagging or handles. Header size and layout are implementation details.

### Alignment and Padding

Objects may require alignment to byte/word boundaries for proper CPU and runtime access. If the payload is small, header and padding can exceed the useful data itself. Thus, boxing many small values can drastically increase memory consumption compared to storing them directly in a homogeneous array.

## 9. Identity, Value, and Aliasing After Boxing

When a value is turned into an object, clarify what **equality comparison** means:

- **Value equality:** two values have identical contents per type rules.
- **Reference/identity equality:** whether two references point to the exact same object.
- **Structural equality:** two structures have equivalent contents under recursive comparison.

Conceptual example:

~~~text
a = box(42)
b = box(42)
~~~

Two boxes may hold the same payload 42 yet be two distinct objects if each boxing operation allocates a new object. A runtime may cache certain values or use immediate representations, altering the identity model.

### 9.1. Aliasing and Mutable Data

If two references point to a box holding a mutable object, modifying content via one reference becomes visible through the other. If the box holds an immutable value or unboxing copies the payload, behavior differs.

Therefore, check:

- Does boxing copy the payload or merely wrap a reference?
- Does unboxing return a copy or an internal reference?
- Is the payload mutable?
- Can two variables alias the same box?
- Is a comparison testing value equality or identity?

Do not infer from the word "box" that payloads are always deep-copied. Boxing typically describes a representation conversion; copying and sharing policies depend on data type and runtime contract.

## 10. Lifetime and Memory Management of Boxes

If boxing creates an object, that object has a lifetime requiring management. Some environments require manual deallocation; others use reference counting, tracing garbage collection, ownership, or allocation regions.

### 10.1. How Are Boxes Kept Alive?

In garbage-collected models, a box stays alive while reachable from GC roots or references deemed reachable under collector rules. Roots may include active stack frames, runtime-tracked registers, global variables, handles, or runtime structures.

~~~mermaid
flowchart TD
    R["GC root / live reference"] --> B["Box holding value"]
    B --> P["Payload"]
    B --> M["Metadata"]
    X["No valid reference path left"] --> G["Eligible for reclamation"]
~~~

This diagram illustrates only reachability principles. Actual reclamation timing is decided by the collector; "no remaining references" does not necessarily mean immediate memory deallocation.

### 10.2. Unboxing Does Not Automatically Free the Box

Extracting the payload does not necessarily make the box disappear. The box may remain referenced elsewhere or reused. Conversely, if no access path remains after unboxing, the box may become eligible for collection in a GC-managed runtime.

### 10.3. Handles and Moving Garbage Collectors

A collector can relocate objects to reduce fragmentation or optimize layout. If a program holds raw addresses, those addresses can go stale after relocation. Runtimes may use handles, update references, or enforce pinning rules to keep references valid.

For a box accessed via handle, obey the runtime's contract rather than assuming the handle is a fixed address.

### 10.4. Lifetime Risks

- Retaining boxes in caches too long, inflating live memory.
- Passing raw references outside managed regions and using them after reclamation.
- Reusing old handles after slots have been recycled.
- Calling unbox on invalidated references.
- Boxing a pointer to short-lived data and keeping the box longer than that data.

Boxing does not eliminate responsibility for managing the lifetime of the payload or objects referenced by the payload.

## 11. Performance and Memory Overhead

Boxing can increase costs through:

1. Allocating a wrapper object or structure.
2. Writing headers, tags, metadata, and padding.
3. Accessing payloads via an extra indirection step.
4. Increasing pressure on the allocator or garbage collector.
5. Reducing locality when many boxes are scattered across memory.
6. Unboxing requiring type checks and potential payload copies.

### 11.1. Conceptual Comparison Example

Suppose you need to store 1,000 integers:

| Storage approach | Conceptual structure | Potential cost |
|---|---|---|
| Direct integer array | Payloads lie contiguously | Minimal per-element metadata, good locality |
| Array of box references | Each element holds a reference to a box object | Extra objects, headers, pointers, and indirection |
| Tagged value array | Each element holds tag and payload | Tag cost, yet may avoid separate objects |

No fixed slowdown multiplier applies universally. Results depend on word size, layout, allocator, GC, CPU caches, boxing frequency, optimization capability, and workload.

### 11.2. Boxing Can Be Optimized Away

Source code or IR may show a boxing operation, yet final optimized machine code does not necessarily perform an actual allocation. If a box does not escape scope, the runtime may keep the payload in registers or replace it with individual fields.

Thus, when benchmarking:

- Inspect generated code or profiles to confirm actual allocations.
- Measure allocation rate and GC activity.
- Compare identical workloads under matching optimization conditions.
- Do not draw conclusions solely from seeing a `box` operation in source code or IR.

### 11.3. Excessive Boxing and GC Pressure

If a tight loop allocates a new box for every small value, temporary object volume can spike. This forces the allocator and collector to work harder, increasing latency or response-time jitter.

Ways to reduce overhead include:

- Using homogeneously typed data structures where appropriate.
- Avoiding round-trips between direct and boxed forms inside hot loops.
- Using reusable buffers or storage regions with clear ownership.
- Reducing temporary object creation on frequent execution paths.
- Measuring to determine whether optimization is actually warranted.

Do not eliminate boxing at all costs if generic objects significantly simplify APIs, type safety, or extensibility.

## 12. Boundaries That Commonly Trigger Boxing

Boxing often occurs when a value crosses a boundary expecting a different representation:

| Boundary | Requirement | What to check |
|---|---|---|
| **Typed ↔ generic API** | Generic API must hold values of varying types | Does real boxing occur or specialization/tagged value? |
| **Value ↔ object interface** | Interface accepts only generic references/objects | Does conversion allocate a box or hold a reference? |
| **Reflection/dynamic invocation** | Tool needs value paired with type info | How are wrapping and unbox errors defined? |
| **Heterogeneous container** | Single container accepts multiple types | Separate boxes, tags, or unions? |
| **Event/message boundary** | Payload needs common transport form | Is it serialized or merely boxed in-process? |
| **FFI/ABI boundary** | Two components use different calling conventions and layouts | Is marshalling/copying/converting/boxing involved? |

### Boxing Differs from Serialization

This is a critical boundary:

- **Boxing** converts a value's representation within one runtime or internal interface; the box generally remains an object/value of the same execution environment.
- **Serialization** converts data into a storable or transmittable format across boundaries, usually requiring encoding and decoding.

A payload may be boxed and then serialized, yet the two operations are not synonymous. A boxed object holding internal pointers generally cannot be sent raw over a network as a durable format.

### Boxing Differs from Marshalling

**Marshalling** prepares data across component/process/ABI boundaries, potentially including layout conversion, copying, ownership management, and encoding handling. Boxing may be one step in marshalling, yet does not encompass the entire process.

## 13. Type Safety and Dynamic Value Validation

When a data slot can hold multiple kinds, the runtime must prevent interpreting a payload under the wrong type.

### 13.1. Checking Tags Before Operations

For example, a dynamic addition operation might execute:

~~~text
dynamic_add(left, right):
    if left.tag == INTEGER and right.tag == INTEGER:
        return tagged_integer(left.value + right.value)

    if left.tag == STRING and right.tag == STRING:
        return tagged_string(concatenate(left.value, right.value))

    report error "addition unsupported for these two types"
~~~

This is an illustrative policy. A runtime might allow implicit type coercion, string-number concatenation, or other rules. What matters is that rules are explicit and verified before reading the payload under a concrete layout.

### 13.2. Type Confusion

If the runtime trusts an incorrect tag or reads a payload under an incompatible structure, **type confusion** can occur: data is interpreted as a different type. Depending on the environment, consequences can range from logic bugs and invalid memory access to security vulnerabilities.

Countermeasures:

- Validate tags/descriptors before unboxing.
- Check payload bounds and validity.
- Never treat unvalidated input data as arbitrary pointers or handles.
- Verify versions/layouts at module or process boundaries.
- Maintain invariants between tag and payload whenever creating/updating values.

### 13.3. Null, Optional, and Missing Values

A runtime may distinguish several concepts:

- No reference (null).
- No value (none/absent).
- Uninitialized value.
- Dynamic value carrying an error tag or undefined state.

Do not collapse all of these into a single empty value. If a slot can hold null or a number, unboxing must clearly define what happens upon encountering null. With an optional wrapper, verify presence before reading the payload.

## 14. Dynamic Values in Interpreters and VMs

An interpreter may use a generic `Value` structure to represent data processed by the program:

~~~text
Value:
    tag
    payload

tag can be:
    INTEGER
    FLOAT
    BOOLEAN
    STRING
    OBJECT
    NULL
~~~

When the VM executes `ADD`, it reads both operands' tags to pick a rule. When executing `LOAD`, `STORE`, `CALL`, or `RETURN`, it must preserve the exact same representation convention so values are never misread.

~~~mermaid
flowchart TD
    A["Bytecode: ADD"] --> B["Fetch two Values"]
    B --> C["Read left and right tags"]
    C --> D{"Tag pair supported?"}
    D -->|Yes| E["Apply addition semantics"]
    D -->|No| F["Raise runtime error"]
    E --> G["Produce result Value"]
    F --> H["Propagate error per VM rules"]
~~~

A VM can use tagged unions, boxed objects, virtual registers, or another strategy. Do not assume every interpreter allocates a heap object for every value. Many VMs store numbers and booleans directly inside the value structure while using references only for strings/objects.

### 14.1. Generic Execution and Specialization

A runtime may initially handle generic values via tags, then optimize hot execution paths once actual types are observed. For example, if a site consistently receives integers, the runtime can generate a specialized path to skip type checks or boxing.

Specialization must guarantee correct behavior if input types change. The runtime can guard assumptions, fall back to the generic path, or recompile. This is a dynamic optimization option, not a prerequisite for having dynamic values.

## 15. Common Misconceptions

| Misconception | Appropriate understanding |
|---|---|
| "Every runtime boxes all values." | Many runtimes store values directly or use tagged representations. |
| "Boxing always creates a heap object." | Optimizers may eliminate allocation, stack-allocate, or use immediate representations. |
| "Unboxing is type casting." | Unboxing extracts payload from a boxed form; conversion transforms type/value range under separate rules. |
| "Dynamic languages always box." | Dynamic values can pack tag and payload directly in a word or shared struct. |
| "Static languages never box." | Statically typed values may still need general form at APIs or object boundaries. |
| "Two boxes with the same payload share identity." | They can be two distinct objects; separate value equality from reference identity. |
| "Once unboxed, the box is automatically freed." | The box may remain referenced or only become eligible for reclamation later. |
| "Boxing always deep-copies data." | It may wrap a reference or copy payload depending on the contract. |
| "Boxing and serialization are the same." | Boxing changes representation inside a runtime; serialization produces a storage/wire format. |
| "Tagged values and boxed objects are identical." | Tagged values can hold tag and payload inline; boxed objects are usually reference entities. |
| "More boxing always slows programs by a fixed factor." | Overhead depends on actual allocations, optimizations, caches, GC, and workload. |

## 16. Practice Exercises

### Exercise 1 — Distinguishing Representations

A system has three storage approaches:

- A: integer sits directly inside a machine slot.
- B: variable holds a reference to an object containing a header and integer payload.
- C: a word contains tag `INTEGER` and payload `42`.

Classify A, B, and C as direct representation, boxed object, and tagged value. Which one necessarily requires a separate heap object? Explain why having a tag does not automatically determine heap allocation.

**Guided answer:** A is direct representation; B is a boxed object if created to wrap the number; C is a tagged value. B may be heap-allocated in standard models, though optimizations can alter placement; C does not necessarily require a separate object.

### Exercise 2 — Boxing and Conversion

An integer value 42 is boxed. Later the system needs to use it as a floating-point number.

1. Which step is boxing?
2. Which step is unboxing?
3. Which step is conversion?
4. If the integer is too large to represent exactly in the floating-point format, which rules must be defined?

**Guided answer:** Wrapping the integer into a box is boxing; extracting the integer payload is unboxing; transforming the payload to floating-point is conversion. Rounding, overflow, or precision loss must be defined per chosen semantics.

### Exercise 3 — Reading Dynamic Values

Given two values:

~~~text
left  = { tag: INTEGER, payload: 8 }
right = { tag: STRING, payload: "8" }
~~~

Propose how a runtime might handle addition. State at least two valid policies that could be designed, and explain why you must not blindly assume the runtime converts the string into a number.

### Exercise 4 — Analyzing Identity and Aliasing

An execution creates two boxes from the same value 100. Describe cases where the two boxes:

- Have identical payloads yet different identities.
- Are the exact same object due to caching/reuse.
- Contain references to the same mutable object.

Explain how to distinguish value equality from reference identity.

### Exercise 5 — Memory Overhead

A container holds 10,000 integers. Compare:

- Direct integer array, each element taking 8 bytes.
- Reference array, each reference taking 8 bytes, each box having a 16-byte header and 8-byte payload.

Ignoring padding, allocator metadata, and extra alignment, calculate the nominal footprint of elements and boxes in the second approach compared to the first.

**Verification answer:** Direct array takes 80,000 bytes. Boxed approach takes 80,000 bytes for references plus 240,000 bytes for boxes, totaling 320,000 bytes—4× larger under these assumptions. This is a model calculation, not a prediction for every real runtime.

### Exercise 6 — Diagnosing Unboxing Errors

A dynamic container returns a value tagged `STRING`, yet the caller tries to unbox it as `INTEGER`. Determine:

1. Why does the error occur?
2. What must the runtime verify before reading the payload?
3. What information should the error message provide?
4. Why should the payload not be read using integer layout merely because the caller expected an integer?

## 17. Checklist for Inspecting Boxing and Dynamic Values

When encountering a runtime, VM, or generic API, ask:

1. **How are values represented?** Direct payload, reference, tag, union, or handle?
2. **When is boxing needed?** API boundaries, containers, reflection, events, or communication?
3. **Does boxing trigger real allocation?** Can it be optimized out, stack-allocated, or replaced by immediate values?
4. **What does unboxing validate?** Tag, type, null, version, layout, and lifetime?
5. **Does unboxing copy?** Is the result a new value or a reference to inner data?
6. **How is identity defined?** Can two boxes with identical payloads be the same object?
7. **Who manages lifetimes?** GC roots, ownership, reference counts, handles, or cleanup?
8. **How are dynamic values encoded?** Tagged union, object model, immediate value, NaN-boxing, or handle table?
9. **Where does overhead lie?** Allocation, headers, indirection, type checks, GC, and cache locality?
10. **Is the boundary truly boxing?** Or is it conversion, serialization, or marshalling?
11. **Is the data trustworthy?** Are tags and payloads validated prior to operations?
12. **What does runtime evidence show?** What do allocation profiles, GC metrics, traces, and post-optimization machine code reveal?

Boxing and unboxing are ways of converting between concrete and general representations; dynamic values are a broader design space for how runtimes identify and operate on diverse data kinds. Separating **payload, tag, reference, identity, lifetime, and conversion boundaries** lets you understand the costs and behavior of different systems without assuming they share a single language or storage strategy.
