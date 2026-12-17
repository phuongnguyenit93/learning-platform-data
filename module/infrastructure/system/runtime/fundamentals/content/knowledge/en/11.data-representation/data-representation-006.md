# Pointers, References, Identifiers, and Null Values

## 1. Why Must These Concepts Be Distinguished?

When a program processes data, it typically does not copy the entire object every time it is needed. Instead, it keeps a way to locate the data: an address, a reference, a handle, or an identifier. These representations allow multiple parts of a program to access the same object, pass data between components, and manage resource lifetimes.

However, they also raise critical questions:

- Do two variables with the same value point to the same object?
- Is a reference the same as a pointer in every system?
- Can an identifier be used directly as a memory address?
- Does a null value mean uninitialized data or an expired resource?
- Why can a once-valid address become dangerous after memory is freed?

This lesson belongs to the **Data Representation** chapter of **RUNTIME_FUNDAMENTALS** — understanding language-independent runtimes. Runtime here means the runtime of **programs and software in general**, not belonging to any single programming language. Concepts are presented at the level of data models and execution environments; individual platforms may implement them differently.

**Key point:** pointers, references, handles, and identifiers can all help locate or identify data, yet they are not the same concept. A null value denotes absence under a specific contract; it does not explain on its own why the data is absent or whether a resource remains valid.

## 2. Four Questions to Separate

When examining a variable or data field, separate four questions:

1. **What is the value?** Does the variable hold a number, string, structure, address, token, or an absent value?
2. **Where does the data reside?** If data exists, in which memory region or resource is it stored?
3. **Which object is it?** Is there a way to identify a specific entity over time or across components?
4. **Is the data still valid?** Does the memory region, object, or resource still exist and remain permitted for access?

Some concepts answer more than one question, yet you should not infer the answer to one question solely from information belonging to another.

| Concept | Focus | Example |
| --- | --- | --- |
| **Value** | Represented content | Number 42, string "hello", coordinates |
| **Address** | Location in an address space | Virtual address of a memory region |
| **Pointer** | Value representing location/reference to data or position | Pointer to a structure in memory |
| **Reference** | Relationship allowing access to an object/data | Reference to a live object |
| **Handle** | Indirect token used to request or access a resource | File, socket, or graphics object handle |
| **Identifier (ID)** | Value used to distinguish or look up an entity | Customer ID, session ID, object ID |
| **Null/empty value (null/none/absent)** | Represents a case with no value per contract | No object assigned to a reference field |

## 3. Values, Memory Regions, and Addresses

A value manipulated by a program must have a representation in the execution environment. For some simple values, data can be held directly in a register or memory cell. For large structures or objects with independent lifetimes, a variable can hold a locating value to access data stored elsewhere.

An **address** identifies a location in an address space. On systems with virtual memory, the address a program normally observes is a **virtual address**, not necessarily a physical address in RAM. Memory management hardware and the operating system cooperate to map virtual addresses to physical pages or corresponding backing stores.

```text
Variable in execution context
┌─────────────────────────────┐
│ Virtual address value: 0x...│
└──────────────┬──────────────┘
               │ locates
               v
Process address space
┌─────────────────────────────┐
│ Memory region holding data  │
│ field A = 10                │
│ field B = "sample"          │
└─────────────────────────────┘
               │
               v
     Memory mapping mechanism
               │
               v
         RAM / backing store
```

This diagram illustrates a general access path. Not every address value is permitted for reading/writing; page permissions, memory region lifetime, and process state all affect accessibility.

**An address is not the data itself.** A pointer may contain locating information; to read the content there, the runtime/CPU must still perform a valid access according to platform rules.

## 4. Pointers

A **pointer** is a value interpreted as locating information to access a memory region, object, or data element. In a simple model, a pointer holds an address. On certain architectures or protected environments, pointer representations can also carry metadata, bounds, permissions, or authentication info.

Pseudocode example:

```text
record = allocate_record()
record_pointer = address_of(record)

record_pointer.field = 42
```

This is an illustrative model, not syntax of a specific language. `record_pointer` holds the locator for the data region; field access requires the region to still be valid and permissions to allow it.

### 4.1. What Can a Pointer Point To?

Depending on the model, a pointer can locate:

- A value or object.
- The first element of a data sequence.
- A dynamically allocated memory region.
- A system- or device-mapped memory region.
- A function or code entry point in environments supporting function pointers.
- No valid location, if its representation is currently null or a special state.

Not every system permits all forms of pointers. Some environments restrict pointer arithmetic; some use safe pointers or capabilities; some do not allow application code to manipulate raw addresses.

### 4.2. A Pointer Does Not Guarantee the Object Is Alive

A pointer value can retain the exact same bit pattern after the memory region has been freed. At that point, it can become a **dangling pointer**. The mere existence of an address value does not mean the old memory region still belongs to the original object.

### 4.3. Null Pointers

A **null pointer** is a special pointer value defined by convention not to locate any accessible object/memory region under that pointer contract. Checking for null before accessing is a way to detect the absence of a target reference.

Null does not equate to address 0 in every architecture or representation. Some systems use specialized bit representations; do not fabricate or compare raw addresses assuming null is always numeric 0.

## 5. References

A **reference** is a representation or relationship allowing one part of a program to access another object/data. This term has varying usages across platforms:

- In some models, a reference is an **alias** for an existing object; it is not treated as an independent variable that can be freely reassigned to point elsewhere.
- In some memory-managed runtimes, a reference is a value used to access an object; the runtime can update its locator when the object moves.
- In systems documentation, the word reference is sometimes used broadly to denote a link to a resource.

Thus, you cannot assert that **a reference is always a pointer**, or that **a reference can never be null**. Always read the contract of the model in use.

### 5.1. References Can Abstract Location

In runtimes with a moving garbage collector, references can be managed so that when an object relocates, application code still accesses the right object. The reference value seen by the application is not necessarily a fixed physical address.

Some systems use handles, object tables, or indirection to achieve a similar goal. The objective is to decouple **identity/reference relationship** from current physical location.

### 5.2. References vs. Pointers: Similarities and Differences

| Aspect | Pointer | Reference |
| --- | --- | --- |
| Primary meaning | Value that locates or carries access info | Relationship/value enabling object access |
| Can it be null? | Usually has a null pointer form if supported | Model-dependent; some must always bind to an object, some are nullable |
| Can target change? | Rule-dependent; pointers can usually be reassigned | Semantics-dependent; some references are fixed aliases |
| Address arithmetic | Some models allow pointer arithmetic | Usually more abstract, not necessarily permitting address arithmetic |
| Lifetime | Does not guarantee object is alive on its own | Also needs lifetime rules; some runtimes enforce safety |
| Physical representation | May be an address or metadata-rich structure | May be an address, handle, slot, or other internal form |

This is a general conceptual comparison. Languages and runtimes may define the term *reference* differently; do not use this table to infer concrete rules of a specific ABI or language.

## 6. Handle: Indirectly Locating a Resource

A **handle** is a value/token a program uses to request a system or runtime to access a resource. Handles usually do not expose the resource's internal address.

Examples:

- Handle to an open file.
- Handle to a network socket.
- Handle to a graphics object or device resource.
- Session ID in a service.
- Index into a runtime-managed object table.

A handle can be implemented as an integer, a small structure, a token with metadata, or a wrapper object. The program passes the handle to an API; the system verifies whether the handle is valid and belongs to an authorized context.

```text
Application
   |
   | handle = 73
   v
System / runtime API
   |
   v
Handle management table
   ├─ 73 → file resource A
   ├─ 74 → socket B
   └─ 75 → object C
```

This is an illustrative handle table model. A system might use per-process tables, authenticated tokens, or other mechanisms.

### Why Use Handles Instead of Exposing Direct Addresses?

- The system retains control over the resource's internal structure.
- The resource can move or change implementation while the handle retains its meaning.
- Permissions and scope can be verified every time an API receives the handle.
- The resource can be closed, revoked, or invalidated through a single management point.

However, a handle does not automatically guarantee ongoing validity. A handle may have been closed, expired, revoked, or belong to a different process/session.

## 7. An Identifier Is Not an Address

An **identifier** is a value used to distinguish or look up an entity within a scope. Examples: order code, user ID, session number, UUID of a business object, or resource code.

Identifiers typically do not permit directly reading data at a memory address. Instead, the program uses them to look up entries in a table, database, registry, or service:

```text
customer_id = "C-1042"

customer = customer_registry.lookup(customer_id)
```

The ID identifies the customer under the system's contract. The actual customer object may live in memory, a database, or another service; its location can change while the ID remains stable.

### Types of Identifiers

| Identifier type | Typical scope | Example |
| --- | --- | --- |
| **In-code name** | Module, namespace, or program scope | Function name, variable name |
| **Runtime object ID** | Single runtime or object lifetime | Object ID, slot ID |
| **PID** | OS/namespace scope and point in time | Process ID |
| **Handle** | Resource table or process scope | File handle |
| **Business ID** | Application or data domain scope | Customer ID, order ID |
| **Global ID** | Broader distributed scope by convention | UUID or other global identifier |

A PID is not the memory address of a process. A customer ID is not a pointer to a customer struct. A handle can be a form of identifier used for access, yet it also carries lifecycle and permission rules.

## 8. Addresses, Identifiers, and Object Identity

**Identity** answers the question: are two observations referring to the exact same entity? Identity can be expressed via an address, a stable ID, a handle, or a runtime-managed relationship, yet these forms are not equivalent.

### 8.1. Addresses Can Change While Identity Persists

In runtimes with a moving garbage collector, an object can be relocated from one memory region to another to reduce fragmentation or optimize heap management. The runtime updates valid references so they continue accessing the same object. In that situation:

- Virtual/physical addresses can change.
- Object identity remains the same object under the runtime model.
- Application code should not rely on old addresses if the runtime does not guarantee address stability.

### 8.2. Identical Addresses at Two Different Times Do Not Guarantee the Same Identity

A freed memory region can be reallocated by the allocator to a new object. The old address and the new address may match, yet the new object is not the old object.

This is a source of **use-after-free** bugs and identity confusion when comparing addresses alone.

### 8.3. IDs Can Be More Stable Than Addresses, Yet Still Require Scope

A business ID can survive restarts, data migrations, or server changes. Still, it has meaning only within its defined system/namespace. Two different systems can generate the same local ID; therefore, when exchanging data, a namespace or global identification scheme is required.

## 9. Value Comparison vs. Identity Comparison

Two variables may:

1. Have the same value yet be two distinct objects.
2. Reference the same object so changes through one variable are visible through the other.
3. Have identical IDs in two different scopes without representing the same entity.

Example:

```text
first = create_record(name = "Lan")
second = create_record(name = "Lan")

value_equal(first, second)      // may be true
same_object(first, second)      // may be false

alias = reference_to(first)
same_object(first, alias)       // true in this model
```

Pseudocode distinguishes two comparison kinds:

- **Value equality:** are the contents of two values equal according to comparison rules?
- **Identity equality:** do two references represent the exact same object?

Not every data type defines identity; for immutable value types or optimized data, the runtime may not expose an observable notion of identity. Use the right comparison per the data contract.

## 10. Aliasing: Multiple Access Paths to the Same Data

**Aliasing** occurs when multiple variables, references, or handles can access the same data region/resource.

```text
reference_A ─────┐
                ├────> same object
reference_B ─────┘
```

If one access path modifies the object, the other path can observe that change. This is useful for sharing data, yet also introduces risks:

- One component modifies data, causing another component to unexpectedly observe new state.
- Multiple threads writing concurrently cause race conditions without synchronization.
- It becomes unclear who is responsible for freeing the resource.
- A reference is retained beyond the object's lifetime, leading to a dangling reference.
- Caches or data copies become stale when the shared source mutates.

### Aliasing Example

```text
record_A = reference_to(shared_record)
record_B = reference_to(shared_record)

record_A.status = "completed"

// record_B.status also observes "completed"
```

If the goal is to create two independent records, copy them under appropriate rules instead of creating another alias. A *shallow copy* may still retain references to nested objects; a *deep copy* attempts to duplicate the nested structure as well, though cycles, resources, and cost must be considered.

## 11. What Does a Null Value Express?

**Null** is a special value or state indicating that a reference/object field currently has no valid target under its contract. Representation names can be `null`, `nil`, `none`, `nullptr`, or another form depending on the system.

Conceptual example:

```text
selected_customer = null

if selected_customer is null:
    show_message("No customer selected")
else:
    process(selected_customer)
```

Here, null expresses "no customer has been selected yet." It does not mean customer with ID 0, nor an empty customer with default fields.

### Null Is Part of the Data Contract

A field can be designed as:

- **Required to have a value:** null state is invalid.
- **Nullable/optional:** null is a valid state handled explicitly.
- **Having a default value:** when data is absent, the system substitutes a default according to rules.
- **Using a sentinel:** a special value defined by convention to indicate no result.

Do not treat every data field as nullable. If a field is required, receiving null should typically be caught at the input boundary or upon initialization.

## 12. Null, Missing, Uninitialized, Invalid, and Expired Differ

These states are often lumped together as "having no value", yet their causes and handling differ:

| State | Meaning | Example | Typical handling needed |
| --- | --- | --- | --- |
| **Null** | Explicit null value present per contract | Reference field assigned null | Check for null and handle the no-target case |
| **Missing/absent** | Field or data was not provided | JSON lacks the `middleName` key | Apply required/optional/default rules |
| **Uninitialized** | Storage region has not been initialized as required | Variable has not received a valid value | Initialize before reading; detect undefined state |
| **Invalid** | A value exists but violates the contract | Malformed handle or invalid ID | Reject, validate, or return an error |
| **Expired/revoked** | Resource was once valid but expired/was revoked | Expired token, closed handle | Refresh, reopen, or report resource unavailable |
| **Dangling** | Reference remains while object/memory lifetime ended | Pointer after free | Do not access; fix lifetime management |
| **Not found** | Lookup completed without finding an entity | ID does not exist in registry | Return not-found status; do not silently turn into null if contract differs |

### Example: Missing Field vs. Null Field

Suppose an API receives profile update data:

```json
{
  "displayName": null
}
```

An API contract may interpret:

- Key `displayName` absent: do not request changing the current name.
- Key present with null value: request clearing the display name or resetting to unnamed state.
- Key present with a string: update to the new name.

If the system conflates missing and null into the same state, it may accidentally erase data when the caller intended to leave it untouched. Exact semantics must be defined by the protocol/API.

## 13. Sentinel Values and Optional Representation Types

Some systems use a **sentinel value** — a special value indicating no data or end of sequence. For example, a special numeric code, a negative index, or a terminating character may be used by convention.

Sentinels can be efficient, yet are safe only if that value **cannot simultaneously be valid data** within the domain in question.

For example, if 0 is a valid result, do not use 0 to denote "not found" unless an additional disambiguation convention exists.

A clearer pattern in many models is using an **optional/maybe value**: a structure with two logical states — holding a value or holding no value.

```text
Optional<Record>
  ├─ Some(record)   // object present
  └─ None           // no object
```

For operation outcomes that may fail, a discriminating structure may be needed:

```text
Result<Record, Error>
  ├─ Success(record)
  └─ Failure(error)
```

Optional answers "is there a result?". Result answers "did the operation succeed or fail?". Some APIs need both dimensions, e.g., succeeding with not-found differs from a database access error.

## 14. Lifetime: Why Can a Reference Become Invalid?

A reference is safe only while the object it represents still exists and remains permitted for access. Lifetimes can be managed via:

- **Manual management:** the component creating the resource is responsible for freeing it at the right time.
- **Ownership/borrowing:** ownership and borrowing rules control who may use or mutate a resource over a period.
- **Reference counting:** tracking reference counts and reclaiming when no strong references remain.
- **Garbage collection:** the runtime determines objects are no longer reachable per collector rules and reclaims them.
- **Handle registry:** resources are managed through a table; a handle can be closed or revoked independently of stored token values.

No single strategy fits every resource kind. Files, sockets, OS locks, and memory regions may require explicit close/release operations even in garbage-collected runtimes.

### 14.1. Dangling Pointer/Reference

A reference becomes dangling when the object's lifetime ends while the reference is still retained. Accessing through it can cause undefined behavior, memory errors, or reading/writing a different object by mistake.

```text
1. pointer_A → memory region of object X
2. object X is freed
3. pointer_A still holds the old address
4. memory region may be allocated to object Y
5. accessing pointer_A may touch memory that is no longer X
```

### 14.2. Use-After-Free

**Use-after-free** is accessing a memory region after it has been freed. This is not merely a null dereference: the pointer may be **non-null** yet still invalid.

### 14.3. Expired or Reused Handles

A handle may be closed and its index reused for another resource. If the program keeps the old handle and reuses it, it may inadvertently operate on the new resource. Some systems use generation counters or unpredictable tokens to detect stale handles; others rely on management tables and lifecycle rules.

## 15. Ownership and Borrowing Help Control References

When multiple components access data, determine **who is responsible for lifetime** and **who is permitted to mutate**.

- **Ownership:** identifies the component responsible for creating, maintaining, or releasing a resource per contract.
- **Borrowing:** allows another component to use the resource within time/permission bounds without transferring ownership.
- **Immutable/shared access:** multiple parties may read concurrently when no conflicting mutation occurs.
- **Exclusive mutable access:** a single party has exclusive permission to modify over a defined period.

These rules can be checked at compile time, at runtime, or enforced via APIs and design conventions.

Conceptual example:

```text
owner creates resource R
    |
    +-- lend read-only access to consumer A
    |
    +-- lend read-only access to consumer B
    |
    +-- wait until all borrows end
    |
    +-- release resource R
```

If A or B retains a reference after the owner releases R, the program can create a dangling reference. Ownership/borrowing contracts help define when it is safe to end a lifetime.

In garbage-collected runtimes, memory reclamation may be handled by the collector; however, closing files, finishing transactions, or releasing locks still typically requires explicit procedures.

## 16. Null Dereference and Common Bugs

**Null dereference** occurs when a program attempts to access data through a pointer/reference that is currently null. The system may raise an exception, fault, or equivalent error.

Example:

```text
customer = lookup_customer(customer_id)

// If not found, customer may be null
print(customer.address.city)
```

If `lookup_customer` does not find the customer and returns null, accessing `address` without checking will fail.

### Distinguishing the Bugs

| Bug | Condition | Example |
| --- | --- | --- |
| **Null dereference** | Access via a null value | Reading a field of an unassigned object |
| **Dangling reference** | Reference remains after object lifetime ended | Using a pointer after free |
| **Out-of-bounds** | Index/address lies outside permitted region | Accessing element past array end |
| **Invalid handle** | Token does not represent a valid resource in current context | Using a closed handle |
| **Stale ID** | Identifier points to deleted or replaced record/resource | Stale cache ID |
| **Type confusion** | Interpreting a data region as the wrong type | Reading object under mismatched layout |

These bugs can lead to crashes, wrong results, data leaks, or security vulnerabilities. Checking for null addresses only **one** class of errors.

## 17. Designing APIs Safely Around References and Null Values

A clear API should express:

1. Which parameters are required and which may be absent.
2. Whether null is valid and what it means.
3. If an object is not found, what state the API returns.
4. If a system error occurs, how errors are distinguished from absence of data.
5. Who owns the resource and when references/handles expire.
6. Whether the return value is a copy, alias, pointer, handle, or ID.

### A Clear Result Contract

```text
lookup_customer(id) -> Result<Optional<Customer>, LookupError>

Success(Some(customer))  // found
Success(None)            // no matching record
Failure(error)           // unable to complete lookup operation
```

This is a result-type model, not syntax of a specific language. It distinguishes three cases: found, not found, and operation failed. If an API returns null for all three, callers struggle to decide whether to retry, notify the user, or treat it as a normal business case.

### Avoid Ambiguous Sentinels

If a function returns an integer and uses -1 to signal an error, guarantee -1 is never a valid result. If the domain can span all integers, use a stateful result type or a discriminating field.

### Document Lifetimes

For APIs returning handles or references to resources, state:

- When the resource is created and who owns it.
- Which operation closes/releases it.
- Whether the handle can be reused after closing.
- Whether references remain valid after the container/owner is destroyed.
- Whether synchronization is required when multiple threads access it.

## 18. Null Data at System and Protocol Boundaries

When data crosses JSON, RPC, databases, files, or message brokers, absence can be represented in multiple ways:

- Missing field.
- Field with null value.
- Empty string.
- Empty array.
- Sentinel value.
- Error/not-found status placed in a separate envelope.

These are not synonymous.

| Representation | Common meaning | Avoid confusing with |
| --- | --- | --- |
| Missing field | Not provided or not applicable | Request to delete value |
| Null | Field present with no value per contract | Empty string or default value |
| Empty string `""` | String present with length 0 | Missing field |
| Empty array `[]` | List present currently with zero elements | Missing list |
| Special ID | Sentinel by convention | Valid ID sharing the same value |
| Error response | Operation did not complete | Success with empty result |

For example, an empty recipient list may mean "send to nobody", whereas a missing recipient field may mean "not yet specified". APIs must define this clearly so sender and receiver do not interpret them differently.

## 19. Diagnosing Reference and Identity Bugs

When a program mis-accesses or loses data, check in order:

1. **Current value:** is the field null, missing, a sentinel, or an apparently valid value?
2. **Representation kind:** is it a pointer, reference, handle, or ID?
3. **Scope:** which address space does the address belong to? Which process, session, namespace, or system does the handle/ID belong to?
4. **Lifetime:** was the object created, is it still alive, or was it closed/revoked?
5. **Access permissions:** does the current component have read/write permission on the resource?
6. **Aliasing:** is another component modifying or freeing the data concurrently?
7. **Identity:** are we comparing contents or the exact same entity?
8. **Data source:** if looking up via ID, did the registry/database return the right record and version?

### Useful Evidence

| Evidence | Helps determine |
| --- | --- |
| Stack trace and fault point | Which access path caused the error |
| Resource creation/closure logs | Lifetime and order of operations |
| ID/handle with namespace | Which resource is being referenced |
| Handle generation/version | Whether token is stale or reused |
| Memory sanitizer or runtime diagnostics | Use-after-free, out-of-bounds, or memory corruption |
| Request/correlation ID | What state propagated across components |
| Schema and actual payload | Whether missing, null, and empty values were misinterpreted |

Do not log raw memory addresses or sensitive tokens indiscriminately. When observability is needed, use controlled diagnostic IDs and prevent logs from becoming an information leak.

## 20. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "A pointer is the data it points to." | A pointer is locating information; the data resides at the located region. |
| "Every reference is a raw address." | Runtimes may use handles, object tables, or metadata-bearing representations. |
| "References can never be null." | That depends on the reference model's contract; some are nullable and some are not. |
| "A non-null pointer is definitely valid." | It can still be dangling, out-of-bounds, stale, or lack access permission. |
| "Same address means same object." | Memory can be reused; identity cannot be inferred from address alone. |
| "An ID is an object's address." | An ID is typically a lookup key or logical identifier, not a memory address. |
| "Two objects with equal values are the same object." | Value equality and identity equality are two different comparisons. |
| "Null, missing, and uninitialized are all the same." | They describe distinct states requiring separate handling. |
| "Null checks are enough to prevent memory bugs." | There are also dangling pointers, out-of-bounds, use-after-free, invalid handles, and race conditions. |
| "A garbage collector automatically closes all resources safely." | GC manages memory by reachability; files, sockets, and locks typically require explicit lifetimes. |
| "As long as a handle is a number, the resource is still open." | The handle may be closed, revoked, or reused. |

## 21. Self-Check

**Question 1.** A variable holds the virtual address of an object. Can you conclude that this value is the object's content itself?

**Question 2.** Two variables have identical data content yet were created as two separate objects. How can value equality and identity equality yield different results?

**Question 3.** A pointer is non-null, yet its memory region has already been freed. What is this state called, and why does a null check miss it?

**Question 4.** An API receives a customer ID and looks it up in a database. Is the ID a pointer to the customer structure in RAM?

**Question 5.** A file handle remains stored in a variable after the file is closed. Can you keep using that handle?

**Question 6.** In an update API, a missing field means "keep unchanged", while null means "clear". Why must these two states be distinguished?

**Question 7.** An object is moved by the garbage collector to another memory region. Why can valid references still access the right object?

**Question 8.** A function returns null when a record is not found and also returns null when the database encounters an error. What is the flaw in this design?

### Suggested Answers

1. **No.** An address locates the data region; reading content requires accessing valid memory under permission and lifetime rules.
2. Value equality can be **true** because contents match; identity equality can be **false** because they are two distinct objects.
3. **Dangling pointer/reference.** The value is non-null yet the object's lifetime has ended; null checks only catch the absence of a target under the null convention.
4. **No.** An ID is a logical identifier for lookup; the object may live in a database, cache, or another memory region.
5. You should not. A closed handle may no longer be valid or may have been reused; follow the API contract and handle errors.
6. Because the two states carry different business meanings; merging them can accidentally delete data when the caller meant to preserve it.
7. The runtime manages references and updates/indirections for locating the object; identity remains intact even as location changes.
8. Callers cannot tell **not found** apart from **operation error**; they might ignore errors or retry improperly. Use a result type with explicit states.

## 22. Key Takeaways

When encountering a value used to access or identify data, ask:

1. Is it an **address/pointer**, **reference**, **handle**, or **identifier**?
2. Does it indicate a current location or a stable entity identity?
3. Is the object/resource still alive and permitted for access?
4. Can multiple variables access that data concurrently, and who owns its lifetime?
5. What does null mean in the contract: unspecified, not found, cleared, or failed operation?

Pointers and references provide access to data; handles provide access to resources through a management layer; identifiers help distinguish or look up entities. Null is merely an absence state under a contract, not proof that any non-null reference is valid. Distinguishing these concepts helps design clear APIs, manage lifetimes, avoid memory bugs, and understand how **runtimes of programs/software in general** represent and access data.
