# Field Sensitivity

A Java static analysis tool may know that **two variables point to the same object**, yet still must answer another question: *which field of that object was the value written to?* If the tool treats every field of an object as a single shared memory slot, it can mix data from `userInput` with `safeQuery`, or conflate a `null` field with another field that is definitely non-`null`. **Field sensitivity** is the ability to distinguish such fields in the analysis's memory model.

This lesson belongs to the **Analysis Sensitivity** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. In the context of static analysis of Java source code and bytecode, field sensitivity directly affects how tools reason about data flow, nullness, abstract interpretation, and bug/security rules. It also explains certain *false positive* warnings and limitations when integrating tools into IDEs, builds, and CI.

After this lesson, you will be able to:

- Distinguish **field-sensitive** from **field-insensitive**, and understand why this is a **heap representation** choice rather than just reading variable names.
- Interpret `obj.field`, `obj.field = value`, and `ClassName.staticField` operations via **object – field – value** relationships.
- Combine field sensitivity with alias/points-to, flow sensitivity, and interprocedural analysis to trace a write–read path.
- Explain why merging fields can introduce false positives, whereas overly strong updates in a merged model can cause false negatives.
- State limitations regarding arrays, inherited/hidden fields, reflection, concurrency, and framework-driven data, and evaluate Java warnings based on evidence.

## 1. One Object Has Multiple Memory Slots to Distinguish

Consider a simple Java class:

```java
final class CustomerInfo {
    String username;
    String trackingCode;
}

CustomerInfo info = new CustomerInfo();
info.username = null;
info.trackingCode = "ORDER-123";

int size = info.trackingCode.length(); // 9
```

In this example, both `username` and `trackingCode` have type `String`, yet they are **two distinct fields**. `username` holding `null` does not make `trackingCode` become `null`. Provided nothing modifies `trackingCode` in between, the `length()` call is safe **with respect to a null receiver**.

At the conceptual memory level:

```text
Reference info ──────► Object O1: CustomerInfo
                         ├── username     = null
                         └── trackingCode = "ORDER-123"
```

**Field-sensitive analysis** keeps `(O1, username)` and `(O1, trackingCode)` distinct. A **field-insensitive analysis** may collapse both fields into a single abstract location `(O1, *)`, where the value must cover both `null` and a non-`null` reference. If analyzing nullness with a lattice containing `NULL`, `NON_NULL`, and `MAYBE_NULL`, the merged slot is very likely to become `MAYBE_NULL`.

Result:

| Modeling Approach | State at `trackingCode` Read | Conclusion That Can Be Drawn |
| --- | --- | --- |
| **Field-sensitive**, knowing the object and assignments | `trackingCode = NON_NULL` | No NPE from `trackingCode` being null along this path |
| **Field-insensitive** per object, merging both fields | Merged slot may be `MAYBE_NULL` | Cannot rule out NPE; may emit a spurious warning |

This is an **illustrative example** of one field-insensitive design. Not every field-insensitive analyzer produces the exact same warning: some use type information, custom rules, or local reasoning to retain precision in certain cases.

### Reference Variable, Object, and Field Are Three Distinct Concepts

- `info`: local variable holding a **reference**.
- `O1`: concrete object created by `new CustomerInfo()`.
- `username` and `trackingCode`: two **member storage slots** of the same object.
- `info.trackingCode`: an **access path** consisting of a base reference and a field.

The statement `info = new CustomerInfo()` changes the **reference value of variable** `info`. The statement `info.trackingCode = "X"` changes the **contents of a field on the object** `info` points to. The two operations have different effects on data flow.

## 2. Precise Definition: Field Sensitivity Is a Property of the Heap Model

An abstract heap model can map an **abstract object** and a **field** to an abstract value:

\[
H : Obj^\# \times Field \longrightarrow Value^\#
\]

The `#` symbol reminds us this is an abstract representation, which may summarize multiple runtime objects or values. For example:

```text
H(O1, username)     = NULL
H(O1, trackingCode) = NON_NULL
```

This is a **field-sensitive** representation: field identity/name is a dimension of the model.

A field-insensitive model **merging fields** of each abstract object can be written:

\[
H_{\mathrm{FI}} : Obj^\# \longrightarrow Value^\#
\]

For example:

```text
H_FI(O1) = MAYBE_NULL
```

Every read or write to a field may affect that merged slot. Some analyses also merge fields **across multiple objects**, but that is an additional choice about **object sensitivity**; it should not be confused with the minimal definition of field-insensitivity.

**A terminology note:** Field sensitivity does not apply only when fields have **different names**. Tools must distinguish **field identity** resolved through the declaring class and type information, especially when classes or inheritance hierarchies have fields with the same name. Conversely, if an analyzer only extracts the string name `"value"` without knowing which field it is, results can be inaccurate even if it calls itself “field-aware.”

### Sensitivity Is a Precision Choice, Not a Guarantee of All Properties

A field-sensitive tool can separate `O1.username` from `O1.trackingCode`, yet still not know:

- Which object `info` actually points to if there are multiple assignment paths.
- Whether another method modifies the field through an alias.
- Whether the field can be changed from another thread.
- Whether a framework or reflection sets the field after object creation.
- Whether a control path is feasible.

Field sensitivity helps **avoid one specific kind of information merging**; it does not replace alias analysis, CFGs, data flow, or runtime contracts.

## 3. Load/Store Queries in a Field-Sensitive Model

In Java, **reading a field** is a *field load*; **writing a field** is a *field store*. Given:

```java
CustomerInfo info = new CustomerInfo();
info.username = "An";              // Store
String name = info.username;         // Load
```

We can interpret this in three steps:

1. Determine `Pts(info)`: the set of abstract objects `info` may point to.
2. Identify the exact field `CustomerInfo.username` being accessed.
3. Read/write the slots `H(O, username)` corresponding to objects `O` in `Pts(info)`.

Pseudocode for a **field-sensitive load** (omitting null/exceptions):

```text
load(base, field):
    result := BOTTOM
    for each object O in pointsTo(base):
        result := join(result, H[O, field])
    return result
```

For a **field-sensitive store**, we must know whether the write definitely affects a single location or can only possibly affect one of several locations. This is the distinction between **strong update** and **weak update** explained later.

If keeping only one merged slot per object, `load(info, username)` and `load(info, trackingCode)` would both read `H_FI(O1)`, even though Java actually reads two distinct fields.

## 4. Nullness Example: Why Merging Fields Creates Spurious Warnings

Consider the method:

```java
final class Config {
    String optionalNote;
    String endpoint;
}

static int endpointLength() {
    Config config = new Config();
    config.optionalNote = null;
    config.endpoint = "/health";

    return config.endpoint.length();
}
```

A field-sensitive reasoning trace:

```text
After new Config():
    H(O_config, optionalNote) = NULL     // Default value
    H(O_config, endpoint)     = NULL     // Default value

After config.optionalNote = null:
    H(O_config, optionalNote) = NULL
    H(O_config, endpoint)     = NULL

After config.endpoint = "/health":
    H(O_config, optionalNote) = NULL
    H(O_config, endpoint)     = NON_NULL

At config.endpoint.length():
    receiver = NON_NULL
```

If a tool merges both fields and uses a conservative join, the shared slot's state becomes `MAYBE_NULL`. This creates the conditions for a **possible null dereference** warning, even though according to the actual operations in the snippet, `endpoint` definitely holds a non-`null` string at the point of use.

However, **one must not blame every nullness warning on field-insensitivity**. If a function is called between the assignment and the read whose side effects the tool does not know, or if `config` could point to another object, the warning may be based on a genuinely feasible path.

### How to Design a Test Proving the Difference

To verify whether a warning relates to field sensitivity:

1. Use **two fields of the same type** to minimize interference from type filtering.
2. Write `null` to field A and a non-null value to field B.
3. Read only B; check that no intervening writes/aliases/calls exist.
4. Try moving field A to another object, or removing field A from the sample; observe whether the report changes.
5. If the tool exposes a trace or abstract state, inspect whether reading B mixes in facts from A.

This tests a **hypothesis about the model**; it is not a full content QA pass or tool performance benchmark.

## 5. Relationship with Alias Analysis and Points-To

**Field sensitivity** and **alias analysis** answer two different questions:

- **Alias/points-to:** can `a` and `b` point to **the same object**?
- **Field sensitivity:** on a single object, are `fieldA` and `fieldB` tracked **separately**?

Consider:

```java
final class RecordState {
    int count;
    int limit;
}

RecordState first = new RecordState();
RecordState second = first;  // Aliases the same object

first.count = 5;
second.limit = 10;

System.out.println(first.limit);  // 10
System.out.println(second.count); // 5
```

Variables `first` and `second` **must alias** at the access points. Yet the two fields `count` and `limit` remain **distinct**. The model must understand that:

```text
Pts(first)  = {O1}
Pts(second) = {O1}

H(O1, count) = 5
H(O1, limit) = 10
```

If a tool understands aliases yet merges fields, it can mix up 5 and 10. Conversely, if a tool tracks fields yet **fails to detect aliases**, it may think `first.limit` was never written or `second.count` does not hold 5.

### Same Field, Different Objects

```java
RecordState a = new RecordState();
RecordState b = new RecordState();

a.count = 5;
b.count = 10;

System.out.println(a.count); // 5
System.out.println(b.count); // 10
```

Both accesses target `RecordState.count`, yet on **two distinct objects**. Field sensitivity **alone** does not guarantee distinguishing `a.count` and `b.count`: separate object representations, or at least an adequate points-to model, are needed.

Two-dimensional table:

| | **Preserves Object Identity** | **Merges Multiple Objects** |
| --- | --- | --- |
| **Field-sensitive** | Distinguishes `(O1,count)` and `(O2,count)`; distinguishes `count` from `limit` | Can distinguish field names yet mix `count` values across objects |
| **Field-insensitive** | Can distinguish two objects, yet each object has one merged field slot | Can merge both objects and fields, typically very coarse |

**Important point:** “Field-sensitive” is not synonymous with “object-sensitive” in the sense of **receiver-object-based context sensitivity** in interprocedural analysis. Both terms contain *sensitive*, yet they describe two different modeling choices.

## 6. Strong Update and Weak Update on Fields

A write `obj.field = value` normally changes that field's contents at runtime. In abstract analysis, a tool is **not always** permitted to replace the entire old state with the new state, because `obj` may point to multiple objects or an abstract object representing multiple runtime objects.

### Strong Update: Knowing the Exact Slot Being Written

```java
RecordState state = new RecordState();
state.count = 1;
state.count = 7;
int result = state.count; // 7
```

With a model distinguishing the newly allocated object and field `count`, with no intervening alias/call, the analyzer can perform a **strong update**:

```text
H(O1, count) = 1
H(O1, count) := 7  // Precisely overwrites the old value
load(O1, count) = 7
```

The old value `1` is replaced at the same location; it can no longer reach the final read on this path.

### Weak Update: Possibly Writing One of Several Slots

```java
static int update(boolean flag) {
    RecordState first = new RecordState();
    RecordState second = new RecordState();
    first.count = 1;
    second.count = 2;

    RecordState selected = flag ? first : second;
    selected.count = 9;

    return first.count;
}
```

When `flag` is unknown:

```text
Pts(selected) = {O1, O2}
```

At runtime, each invocation writes `count` of only **one** of the two objects. A **path-insensitive** analysis must not overwrite both `H(O1,count)` and `H(O2,count)` with `9`. It must retain the possibility of **being written or not being written**:

```text
H(O1, count) ∈ {1, 9}
H(O2, count) ∈ {2, 9}
```

That is an example of a **weak update**, usually approximated using a join. If the tool tracks separate paths for `flag`, it can strong-update on **each specific path** and then join results at the merge point.

### Merging Fields Makes Weak Updates Coarser

Even when `Pts(obj)` contains a single abstract object, a **field-insensitive** model may represent both `obj.count` and `obj.limit` with one slot. If the tool writes `obj.count = 9` and **completely erases** `limit` info in the merged slot, it risks missing the possibility that `limit` still holds its old value. To preserve *soundness* of the merged model, writes typically must keep values of **unwritten fields**, leading to weak updates and coarser inference.

An abstract object can also represent multiple objects created at **the same allocation site** inside a loop. Then `Pts(obj) = {O_loop}` does not by itself permit a strong update: a single `O_loop` node in the model can cover multiple runtime locations. Sufficient conditions for strong updates must examine **location identity precision**, not just points-to set length.

## 7. Field Sensitivity Differs from Other Types of Sensitivity

The names of **analysis sensitivity** levels reflect which information is kept separate rather than merged.

| Sensitivity Type | Distinguishing Question | Example Precision Loss When Merged |
| --- | --- | --- |
| **Field-sensitive** | Are fields `obj.a` and `obj.b` distinct? | `obj.a` tainted causes `obj.b` to be considered tainted |
| **Flow-sensitive** | Does state differ **before** and **after** an assignment? | Reassigned `obj.a` still allows old value everywhere |
| **Path-sensitive** | Which `if` branch was taken; which conditions hold? | Value existing only in branch A combined with condition only in branch B |
| **Context-sensitive** | Are calls to the same method from different callers/receivers distinguished? | Data from one invocation bleeds into another |
| **Object/heap-sensitive** | Are different allocated objects or object contexts distinguished? | `a.count` and `b.count` merged even when `a != b` |
| **Index-sensitive** for arrays | Are `array[0]` and `array[1]` tracked separately? | Writing `array[0]` makes the tool think `array[1]` changed |

Sensitivity axes **can be combined**. An analyzer can be field-sensitive yet flow-insensitive; or flow-sensitive while merging multiple fields into one slot. There is no rule that enabling field sensitivity automatically enables the others.

### Example: Field-Sensitive but Not Path-Sensitive

```java
final class Pair {
    String left;
    String right;
}

static String choose(boolean flag) {
    Pair pair = new Pair();
    if (flag) {
        pair.left = "L";
    } else {
        pair.right = "R";
    }
    return pair.left;
}
```

A field-sensitive analysis knows `left` differs from `right`. Yet if it only keeps a merged state after `if`, it must still admit `pair.left` can be `null` when `flag == false` (the default of a newly created field). At `return pair.left`, **null is a valid outcome of the method**, not automatically a false-positive warning.

If the caller immediately invokes `choose(flag).length()`, the `flag == false` path exists and causes an NPE; field sensitivity cannot substitute for branch conditions. This example highlights that **keeping fields separate does not eliminate path uncertainty**.

## 8. Field Identity: Same Name Does Not Mean Same Field

Java allows different classes to declare fields with the same name. With inheritance, a field declared in a subclass can **hide** a field of the same name in a superclass; field access does not use polymorphic dispatch like virtual method calls.

```java
class Parent {
    int value = 1;
}

class Child extends Parent {
    int value = 2;
}

Child child = new Child();

System.out.println(child.value);           // 2: Child.value
System.out.println(((Parent) child).value); // 1: Parent.value
```

Both operations here use **the same `Child` object** at runtime, yet access **two different fields**: `Child.value` and `Parent.value`. A model relying solely on the string name `"value"` can confuse them.

In source code, the analyzer needs **symbol resolution** to identify the field declaration. In Java bytecode, field-access instructions use **field references** containing class, name, and descriptor information, rather than just a bare name.

| Access Kind | Relevant Java Bytecode | What Must Be Modeled |
| --- | --- | --- |
| Instance field read | `getfield` | Receiver object + resolved field |
| Instance field write | `putfield` | Receiver object + resolved field |
| Static field read | `getstatic` | Static field of declaring class/type |
| Static field write | `putstatic` | Static field of declaring class/type |

The table is a conceptual description of instructions, not a concrete bytecode dump. When reading real bytecode, field reference linking, access rules, class initialization, exceptions, and JVM stack semantics must be considered.

### Static Fields Are Not Per-Instance Fields

```java
final class Metrics {
    static int globalCount;
    int localCount;
}

Metrics a = new Metrics();
Metrics b = new Metrics();

a.localCount = 1;
b.localCount = 2;
Metrics.globalCount = 9;
```

Here:

- `a.localCount` and `b.localCount` are **two distinct instance-field slots**, assuming `a` and `b` are two separately allocated objects.
- `Metrics.globalCount` is **one static field** keyed by loaded class identity, not a separate copy inside each instance.

Field-sensitive analysis must preserve the distinction between instance and static fields; a naive model like “every field is addressed by receiver object” will not handle static fields accurately. In environments with multiple class loaders or corresponding classes, runtime class identity and analysis scope can also matter.

## 9. Nested Fields, Access Paths, and Aliases

Java objects often hold references to other objects:

```java
final class Address {
    String city;
}

final class Customer {
    Address address;
    String displayName;
}

Address shared = new Address();
shared.city = "Huế";

Customer a = new Customer();
Customer b = new Customer();
a.address = shared;
b.address = shared;
a.displayName = "Lan";
b.displayName = "Minh";

b.address.city = "Đà Nẵng";

System.out.println(a.address.city); // Đà Nẵng
System.out.println(a.displayName);  // Lan
```

In the example:

- `a` and `b` are two distinct `Customer` objects.
- `a.address` and `b.address` hold the **same reference** to `Address`.
- `a.displayName` and `b.displayName` are two separate instance fields of the two `Customer` objects.
- `b.address.city = ...` writes to the `city` field of the **shared `Address` object**, so reading via `a.address.city` sees the new value.

A field-sensitive model that **does not understand `address` aliasing** can still fail. The model must follow the path:

```text
a ─► Customer O1 ──address──► Address O3 ──city──► "Đà Nẵng"
b ─► Customer O2 ──address──► Address O3

a.displayName = "Lan"
b.displayName = "Minh"
```

**Access-path sensitivity** can represent paths such as `a.address.city`; an object-and-field heap representation can traverse multiple load steps. Representing long paths and heap aliases may require summarization, depth bounds, or points-to analysis to prevent unbounded cost growth.

### `final` Does Not Make the Entire Object Graph Immutable

```java
final class User {
    final Address address;

    User(Address address) {
        this.address = address;
    }
}

Address address = new Address();
address.city = "Hà Nội";

User user = new User(address);
address.city = "Đà Lạt";

System.out.println(user.address.city); // Đà Lạt
```

`final` prevents reassigning the `user.address` field under valid initialization rules, yet **does not** make the referenced `Address` object immutable. Field-sensitive analysis must separate “reference field cannot change” from “fields inside the target object can change.”

## 10. Arrays and Collections: Field Sensitivity Is Not Enough

Java arrays are not accessed like instance fields with distinct names per element. Two references to the same array, two different indices, and index conditions all affect reads and writes:

```java
int[] numbers = {2, 4, 6};
int[] alias = numbers;

alias[0] = 10;
System.out.println(numbers[0]); // 10
System.out.println(numbers[1]); // 4
```

To distinguish `numbers[0]` from `numbers[1]`, an analyzer needs some level of **index/array-element sensitivity** or a sufficiently precise array-contents model. Field sensitivity for `obj.field` **does not automatically** separate two array elements.

Similarly, a `Map<String, String>` can store multiple values by **key**; a tool wanting to know `map.get("user")` differs from `map.get("query")` needs library models or key sensitivity. A `List` has elements by index; a `StringBuilder` mutates internal contents via `append` calls. None of these structures should be treated like explicit Java fields.

**Practical conclusion:** the problem of “keeping separate parts of data distinct” is broader than field sensitivity; the right choice depends on data types, API operations, and required precision.

## 11. Security Example: One Input Field Does Not Taint Every Other Field

Consider a web application using two `String` fields:

```java
final class QueryContext {
    String rawInput;
    String safeSql;
}

void execute(HttpServletRequest request, Connection connection)
        throws SQLException {
    QueryContext context = new QueryContext();

    context.rawInput = request.getParameter("q");
    context.safeSql = "SELECT COUNT(*) FROM users";

    try (Statement statement = connection.createStatement();
         ResultSet rows = statement.executeQuery(context.safeSql)) {
        // Process results...
    }
}
```

Suppose HTTP input is modeled as a **tainted source**, while a fixed SQL literal is considered uninfluenced by the request. Both fields of `context` are `String`s, yet have different value sources:

```text
H(O_context, rawInput) = TAINTED
H(O_context, safeSql)  = UNTAINTED
```

A **field-sensitive** model can prove that the data path from `rawInput` **does not flow into** `safeSql` in the given code. The call `executeQuery(context.safeSql)` receives a fixed string. There is no path concatenating user input into SQL syntax here.

A field-insensitive model may merge both `String` fields and see:

```text
H_FI(O_context) = MAYBE_TAINTED
```

It may then report **possible SQL injection** even though the field passed to the sink actually holds a constant string literal. This is a **potential false positive due to field merging**, provided no other alias/side effect mutates `safeSql`.

Conversely, if the code actually reads:

```java
context.safeSql =
        "SELECT * FROM users WHERE name = '" + context.rawInput + "'";
```

then field-sensitive analysis **must** propagate taint from `rawInput` to `safeSql` through the string concatenation expression. Separating two fields does not mean values cannot flow from one field to the other.

In real applications, one **should not** build SQL from untrusted input via string concatenation. When passing values, use proper parameterization:

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, context.rawInput);
    try (ResultSet rows = statement.executeQuery()) {
        // Process results...
    }
}
```

**Lesson on evidence:** Field sensitivity helps identify **which field carries tainted data**, yet concluding SQL injection risk still requires a source–sink model, operation chain, aliases, path conditions, and JDBC API contracts. A warning means only “possible” if the path to the sink has not been fully verified.

## 12. How Does Field Sensitivity Affect False Positives and False Negatives?

A heap model built to be **sound yet coarse** typically retains more possibilities than actually occur. That can increase **false positives**:

- Two `String` fields are merged, causing a safe field to be treated as potentially tainted.
- One `nullable` field causes another field to be treated as possibly null.
- Writing one field makes the tool assume every field on the object may have changed.

**False negatives** can occur if a merged model is updated **unsoundly**, or if the analyzer misses side effects, aliases, reflection, callbacks, or framework call edges. Example:

```java
final class RequestState {
    String raw;
    String finalQuery;
}
```

Suppose a tool merges `raw` and `finalQuery` into a single slot, and after `finalQuery = "SELECT 1"` it **strong-updates** the shared slot to `UNTAINTED`, while `raw` still holds user data. If a later path reads `raw` to build dangerous SQL, erasing the taint state can cause the engine not to warn. **That is a bug in how the abstract model is updated**, not an inevitable consequence that field-insensitivity always causes false negatives.

To remain sound, a sound field-insensitive model usually uses conservative updates (e.g., weak updates), accepting **precision loss**. Field sensitivity reduces field merging, yet it can still suffer false negatives if alias, exception, or library models are incomplete.

### Sensitivity Does Not Equal Soundness

- **Precision:** how many spurious warnings occur due to an overly broad model?
- **Soundness (within model scope):** are all genuinely relevant behaviors covered?
- **Scalability:** can the analysis run on the project within CI budgets?

A highly sensitive tool can be **more precise** yet run slowly or exceed budgets. A less sensitive tool can be fast and sound in its model, yet emit many false positives. Do not rank tools solely by the presence of “field-sensitive” in their description.

## 13. Bytecode, Reflection, and Frameworks Make the Problem Harder

### Bytecode Accesses Fields via Instructions and Bound Symbols

In Java source code, an analyzer sees `customer.address.city` as a field access chain via the AST. In bytecode, the corresponding access becomes a sequence of instructions such as `getfield`, `putfield`, and operand stack operations. A bytecode analyzer must accurately model **the receiver object, referenced field, and data path through the stack**.

Same-named fields across different classes must not be automatically treated as one field. Conversely, different fields on the same object must be separated by exact identity if field-sensitive mode is chosen.

### Reflection and Generated Code

```java
Field field = target.getClass().getDeclaredField(fieldName);
field.setAccessible(true);
field.set(target, newValue);
```

Here the field name `fieldName` is runtime data. If the analyzer does not know the value or does not model reflection, it may fail to determine which field is written. A conservative handling may **invalidate** (*havoc*) the state of possible fields, turning many values unknown.

Some frameworks use dependency injection, data binding, serialization/deserialization, or annotation processing to set fields without explicit assignments in source code. One must not deduce “this field is never modified” just because `obj.field = ...` is absent in the same file. Analysis must account for generated code, configuration, callbacks, call graph, and execution scope.

### Concurrency and Shared Mutable State

```java
final class SharedSettings {
    String host = "localhost";
    String token;
}
```

If multiple threads share `SharedSettings` and can write `host` or `token`, a field-sensitive analysis must still account for the Java Memory Model and interference possibilities. Field sensitivity distinguishes **which field** is modified; it does not by itself prove accesses do not occur concurrently, have visibility guarantees, or are synchronized.

The linear examples in this lesson assume no interfering paths outside the illustrated snippet. In real programs, one must determine whether an object escapes, whether other threads can access it, and whether proper synchronization exists.

## 14. Cost and Sensitivity Choices

Field-sensitive analysis must store and propagate more information because each field is tracked separately. With `N` abstract objects and `F` distinct fields, a **dense table model** could have roughly `N × F` cells, compared to `N` cells when each object has a single merged field state. This is an **illustrative model**, not a fixed cost formula for every engine: real implementations often use sparse structures, state sharing, heap summaries, or track only relevant fields.

Costs and benefits typically depend on:

- **Number of same-type / same-role fields:** many independent `String` fields are easily mixed in field-insensitive analysis.
- **Number of objects and aliases:** the larger the points-to sets, the more heap cells may be read/written.
- **Access depth:** `a.b.c.d` can require multi-step traversal.
- **Interprocedural call paths:** summaries may need to describe which fields are read/written.
- **Reflection, dynamic binding, frameworks:** missing models can negate the benefits of field sensitivity.
- **Latency budget:** IDEs prioritize fast feedback; CI security scans can afford higher costs for critical areas.

A practical strategy is to apply deep analysis only where rules require **heap-data precision**, using coarser initial results to filter candidates. However, one cannot arbitrarily use a coarse model as a pre-filter that **drops real buggy paths** if the goal is soundness. Multi-phase analysis designs must ensure filtering conclusions are sound under the corresponding model.

### Comparing When It Is Worth Using

| Situation | What Does Field Sensitivity Help With? | What Else Might Still Be Needed? |
| --- | --- | --- |
| Multiple nullable/nonnull fields on one object | Prevents nullness contamination between fields | Path and side-effect analysis |
| Input field and query/sql field on one object | Separates security data paths | Taint propagation, API models, callers |
| Two objects sharing a `status` field | Preserves field identity, avoids merging with other fields | Points-to / object partitioning |
| Chain `customer.address.city` | Follows step-by-step field accesses | Alias/heap graph, depth bounds |
| Write through receiver with multiple targets | Tracks field cells that may be modified | Weak updates, path sensitivity |
| Array or Map holding multiple elements | Field sensitivity alone is insufficient | Index/key sensitivity, library summaries |

## 15. Reading Warnings in IDE, Build, and CI

When a Java warning appears on `obj.safeField.length()` or at a security sink reading `obj.field`, do not immediately conclude **field sensitivity is insufficient** or **the analyzer is wrong**. Trace the events and conditions:

1. **Identify the exact read location:** which reference is `obj`, which class owns `field`, and is it an instance or static field?
2. **Trace the write–read path:** which assignments target that field, and can they reach the read via the CFG?
3. **Check aliases:** does another reference point to the same object and possibly write that field?
4. **Separate other fields' data:** is the warning mixing information from another field of the same type but different name/identity?
5. **Check other sensitivities:** are paths, assignment order, callers/contexts, and objects being distinguished?
6. **Check exceptions/external models:** could reflection, generated code, dependency injection, callbacks, or concurrency alter state?
7. **Gather evidence:** trace, source-to-sink path, reproducing test, minimal example, or comparison results across config changes.
8. **Decide:** fix a real bug, improve the model, add tests/contracts, or suppress locally with evidence if confirmed a false positive.

**In the IDE**, tracing field definitions and assignments helps reconstruct a small heap model. **In build/CI**, tools must analyze the right source/bytecode and dependencies; reports should record Java version, rules, sensitivity settings, and witness paths. Tools like PMD, SpotBugs, Error Prone, or dedicated SAST engines offer varying levels of heap analysis; **do not assume** every tool provides field-sensitive interprocedural analysis.

When a configuration change reduces warning counts, verify whether it reduced **false positives** or caused the analysis to **miss data paths**. Low warning counts alone do not prove high precision.

## 16. Self-Check Exercises

### Exercise 1: Two Fields of the Same Type

```java
final class Details {
    String optional;
    String required;
}

static int read() {
    Details d = new Details();
    d.optional = null;
    d.required = "READY";
    return d.required.length();
}
```

Why might a field-insensitive model warn of an NPE? What does a field-sensitive model conclude assuming no other side effects?

### Exercise 2: Aliases and Field Sensitivity

```java
final class Counters {
    int success;
    int failure;
}

Counters a = new Counters();
Counters b = a;
a.success = 8;
b.failure = 3;
int x = b.success;
```

What does `x` equal? What minimal facts must the analysis model know to deduce it accurately?

### Exercise 3: Same Field, Different Objects

```java
Counters first = new Counters();
Counters second = new Counters();
first.success = 1;
second.success = 2;
```

Why is field sensitivity by itself insufficient to conclude `first.success == 1` and `second.success == 2`?

### Exercise 4: Weak Update

```java
Counters first = new Counters();
Counters second = new Counters();
first.success = 1;
second.success = 2;
Counters target = flag ? first : second;
target.success = 9;
```

If `flag` is unknown, what is the set of possible values for `first.success`? Why must both objects not be strong-updated in a branch-merging model?

### Exercise 5: Field Hiding

Why can `((Parent) child).value` differ from `child.value`, even though both expressions reference the **same** `Child` object? What requirement does this place on field identification?

### Exercise 6: Security and Overly Coarse Models

An analyzer sees `ctx.rawInput` is tainted and flags `statement.executeQuery(ctx.safeSql)`, even though `ctx.safeSql` is only assigned a constant string in the analyzed snippet. Before suppressing, what causes must you rule out? How does field sensitivity help?

### Suggested Answers

1. A field-insensitive model may merge `optional = null` and `required = NON_NULL` into one `MAYBE_NULL` slot, emitting a spurious warning. Field-sensitive analysis keeps `required` separate and sees `"READY"` is non-null at the call site.
2. `x == 8`. It needs to know `a` and `b` alias the same object, `success` and `failure` are different fields, and no overwrite of `success` occurs on the path to the read.
3. Because both accesses have the same field identity `Counters.success` yet belong to **two different objects**. `O_first` and `O_second` must be distinguished via points-to/heap abstraction and assignment flow.
4. `first.success` can be `1` or `9`: if `flag` is false, the write affects `second`. A path-insensitive analysis must retain both the written and unwritten possibilities; strong-updating both would drop real states.
5. Java allows a subclass field to hide a same-named superclass field; field access is resolved by the declaration/compile-time type of the expression. Tools must identify by **field symbol**, not just literal name.
6. Check aliases, writes via other methods, reflection/frameworks, paths, source–sink models, and whether `safeSql`'s value can change. Field sensitivity keeps the `rawInput` and `safeSql` slots separate; it does not replace the remaining checks.

**Key takeaway:** **Field sensitivity** allows static analysis to keep **different fields of the same object** separate. It avoids mixing nullness, constant values, and taint, yet is only effective when properly combined with **points-to, aliases, CFG, strong/weak updates, symbol resolution, and library models**. When reading a Java warning, verify *which object, which field, where the value came from, and whether any other write path is feasible* before concluding a bug or false positive.
