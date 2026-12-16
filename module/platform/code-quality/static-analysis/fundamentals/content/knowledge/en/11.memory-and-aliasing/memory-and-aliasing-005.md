# Distinguishing Object Fields, Array Elements, and Static State

> **Context:** This lesson belongs to the **Memory and Aliasing** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module explores the principles of static analysis for Java source code and bytecode—control-flow graphs, data flow, abstract interpretation, bug and security detection, how to interpret warnings and false positives, and integrating tools into IDEs, builds, and CI. This lesson focuses on three common forms of data access: **`object.field`**, **`array[index]`**, and **`ClassName.staticField`**; and explains why a tool cannot reason accurately if it ignores **aliasing** relationships between references.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **local/parameter variables holding references**, **instance fields**, **array elements**, and **`static` fields** in Java.
2. Explain **aliasing**: two expressions referencing the same object/array, and distinguish *reassigning a reference* from *mutating data in the referenced object*.
3. Trace by hand the effects of `a.field = ...`, `arr[i] = ...`, and `Counter.total = ...` on other expressions.
4. Describe how static analysis builds **points-to** relations, identifies **allocation sites**, **heap locations**, **field sensitivity**, and **array-index sensitivity**.
5. Distinguish **strong update** and **weak update** when a reference may point to multiple objects.
6. Recognize real-world bugs: null dereference, array index errors, array store errors, misuse of static state, resource leaks, and untrusted data flows through fields/arrays.
7. Read Java warnings containing heap/alias information, verify execution paths, and evaluate false positives during analysis in IDEs, builds, and CI.

## 1. Four Value Storage Places Easily Confused

Example:

```java
final class Order {
    int quantity;                  // Instance field
    static int totalOrders;        // Static field of the class
}

static void example() {
    Order order = new Order();     // Local variable holding a reference
    int[] counts = new int[3];    // Local variable holding an array reference

    order.quantity = 4;           // Write an object field
    counts[1] = 8;                // Write an array element
    Order.totalOrders = 1;        // Write a static field
}
```

These expressions all use `=`, yet the **logical addresses** they modify are not the same.

| Expression | Logical object/region holding the value | Data lookup key | Depends on reference aliasing? |
| --- | --- | --- | --- |
| `order` | Local variable of the current call | Local variable/slot `order` | Its value is a reference; reassigning does not change the old object |
| `order.quantity` | Instance field of the object pointed to by `order` | **Object + field `quantity`** | **Yes**: aliases to the same object see the same field |
| `counts[1]` | Element belonging to an array object | **Array object + index `1`** | **Yes**: aliases to the same array see the same element |
| `Order.totalOrders` | Static field bound to the class once loaded/initialized | **Runtime class + static field** (class loader must be considered) | Does not require a specific `Order` instance |

Do not read the table as an exact physical layout of the JVM: the physical placement of fields or arrays depends on the runtime/VM. In static analysis, we use **logical memory addresses**, which suffice to distinguish where writes and reads target.

### 1.1. A Reference Variable Is Not an Object

```java
Order first = new Order();
Order second = first;
```

Here there are **two reference variables** yet **one `Order` object**. Both `first` and `second` point to that object.

Conversely:

```java
Order first = new Order();
Order second = new Order();
```

There are **two distinct objects** even though both carry type `Order` and their initial fields have the same default values.

### 1.2. Java Passes Arguments by Value, Including References

```java
static void replace(Order order) {
    order = new Order(); // Only changes the reference copy in the callee
    order.quantity = 99;
}

static void mutate(Order order) {
    order.quantity = 7; // Mutates the shared object
}

static void demonstrate() {
    Order original = new Order();
    original.quantity = 1;

    replace(original);
    System.out.println(original.quantity); // 1

    mutate(original);
    System.out.println(original.quantity); // 7
}
```

The parameter `order` receives a **copy of the reference value**. Thus `order = new Order()` does not reassign `original` at the caller; however, `order.quantity = 7`, while both references still point to the same object, modifies the field.

This is the foundation for analyzing aliasing and interprocedural side effects.

## 2. Instance Fields: Depending on the Exact Receiver Object

Each object has its own **instance field state**, except when the same object is accessed through multiple aliases.

```java
final class Account {
    int balance;
}

static void example() {
    Account alice = new Account();
    Account bob = new Account();
    Account alias = alice;

    alice.balance = 100;
    bob.balance = 50;
    alias.balance += 20;

    System.out.println(alice.balance); // 120
    System.out.println(bob.balance);   // 50
    System.out.println(alias.balance); // 120
}
```

At `alias.balance += 20`, `alias` points to the same object as `alice`, so that write is equivalent to updating `alice.balance`. `bob`, however, points to a different object and is unaffected.

A logical address notation can write:

```text
o1 = alice's Account object
o2 = bob's Account object

Heap[o1, balance] = 120
Heap[o2, balance] = 50

PointsTo(alice) = {o1}
PointsTo(alias) = {o1}
PointsTo(bob)   = {o2}
```

**Having the same field name does not mean the same memory cell.** The expressions `alice.balance` and `bob.balance` both mention `balance` yet have different receivers.

### 2.1. Field Access Paths Can Traverse Multiple References

```java
final class Customer {
    Profile profile;
}

final class Profile {
    String email;
}

static String readEmail(Customer customer) {
    return customer.profile.email;
}
```

To reason about `customer.profile.email`, at least two dereferences must be checked:

1. Can `customer` be `null`?
2. Can `customer.profile` be `null`?

Even if both are non-`null`, the `email` value can still be `null`. The state of the **pointed-to `Profile` object** determines the result, not just the variable name `customer`.

### 2.2. Default Field Values

An ordinary instance field has a default value according to Java rules:

| Field type | Default value |
| --- | --- |
| `boolean` | `false` |
| `byte`, `short`, `int`, `long` | `0` appropriate to type |
| `float`, `double` | `0.0` appropriate to type |
| `char` | `'\u0000'` |
| Reference types, including arrays | `null` |

Example:

```java
final class Message {
    String body;  // null before being assigned another value
    int retries;  // 0
}

static int length(Message message) {
    return message.body.length(); // Compiles, yet can throw NPE
}
```

Default values of fields **differ from definite assignment of local variables**. The fact that `javac` accepts reading `message.body` does not prove the application initialized `body` according to its contract.

Blank `final` fields have additional definite assignment rules in constructors/initializers; they should not be equated with non-`final` fields.

## 3. Array Elements: Depending on Array Object and Index

In Java, **arrays are objects**; the variable `int[] values` holds a reference to an array object. Each element has its own state by **index**, yet all belong to the same array object.

```java
static void example() {
    int[] numbers = new int[3];
    int[] alias = numbers;
    int[] other = new int[3];

    numbers[0] = 10;
    alias[1] = 20;
    other[0] = 99;

    System.out.println(numbers[0]); // 10
    System.out.println(numbers[1]); // 20
    System.out.println(other[0]);   // 99
}
```

Logical distinction:

```text
a1 = array object of numbers and alias
a2 = array object of other

Heap[a1, index 0] = 10
Heap[a1, index 1] = 20
Heap[a2, index 0] = 99
```

**The index is part of the memory location.** If an analysis merges all elements into a single state, writing `numbers[1] = 20` can lose exact information about `numbers[0]`.

### 3.1. Array Checks Involve Distinct Error Kinds

```java
static int readAt(int[] data, int index) {
    return data[index];
}
```

Tools must distinguish:

- `data == null` → `NullPointerException`;
- `index < 0` → `ArrayIndexOutOfBoundsException` when array is non-`null`;
- `index >= data.length` → `ArrayIndexOutOfBoundsException`;
- `0 <= index < data.length` and `data != null` → valid element access.

An explicit validation measure:

```java
static int readAt(int[] data, int index) {
    if (data == null) {
        throw new IllegalArgumentException("data must not be null");
    }
    if (index < 0 || index >= data.length) {
        throw new IllegalArgumentException("invalid index");
    }
    return data[index];
}
```

The method **changed its error-handling policy** to `IllegalArgumentException` on invalid input; that differs from saying all errors vanished. On the path reaching `data[index]`, these conditions allow proving there are no null or out-of-bounds index errors.

### 3.2. Reference Array Elements Can Be `null`

```java
static int firstNameLength() {
    String[] names = new String[2];
    return names[0].length(); // NPE because names[0] defaults to null
}
```

The array `names` was created, its length is 2, and index 0 is valid—yet the **reference element** `names[0]` defaults to `null`. Nullability of the **array** and nullability of the **elements** are two independent properties.

### 3.3. Array Store Check Differs from Index Check

Java allows covariance for reference arrays, but element type checking occurs at runtime:

```java
static void demonstrateArrayStore() {
    String[] strings = new String[1];
    Object[] objects = strings;

    objects[0] = "ok";              // Valid
    // objects[0] = Integer.valueOf(1); // ArrayStoreException at runtime
}
```

Uncommenting the last line compiles because the static type of `objects` is `Object[]`, yet the runtime array object is `String[]`. Writing an `Integer` is incompatible and throws `ArrayStoreException`.

This is a case where the **static type of the reference is insufficient** to know whether a write succeeds; the actual array object type must be considered.

### 3.4. Multidimensional Arrays Are Arrays of References to Arrays

```java
static void nested() {
    int[][] matrix = new int[2][];
    matrix[0] = new int[] {1, 2};
    // matrix[1] remains null
    System.out.println(matrix[0][1]); // 2
}
```

`matrix` points to the outer array. Each element of the outer array is a reference to **an inner array**, and may be `null`. Additionally, two elements of the outer array can point to the same inner array:

```java
int[] row = new int[] {1, 2};
int[][] matrix = new int[][] {row, row};
matrix[0][0] = 9;
System.out.println(matrix[1][0]); // 9
```

Array aliasing analysis must recognize that `matrix[0]` and `matrix[1]` both point to `row`, rather than assuming rows are independent.

## 4. Static Fields: State Bound to a Class, Not an Instance

A `static` field belongs to the **class declaration** in Java semantics. Multiple instances of the same class can read/write the same static state; callers can also access it without creating any instance.

```java
final class VisitCounter {
    static int visits = 0;
    int ownVisits = 0;

    void visit() {
        visits++;
        ownVisits++;
    }
}

static void example() {
    VisitCounter first = new VisitCounter();
    VisitCounter second = new VisitCounter();

    first.visit();
    first.visit();
    second.visit();

    System.out.println(VisitCounter.visits); // 3
    System.out.println(first.ownVisits);      // 2
    System.out.println(second.ownVisits);     // 1
}
```

Here:

- `ownVisits` is an instance field: `first` and `second` have separate values.
- `visits` is a static field: both `visit()` calls read/write the **same static variable** corresponding to the loaded runtime class.

It should be accessed as `VisitCounter.visits` to make clear this is class state, rather than via an instance variable.

### 4.1. Static Does Not Mean "One Single Shared Variable Across Every JVM"

In a normal Java program, each loaded class definition has its corresponding static state; **different class loaders** can load classes of the same name into distinct runtime types/classes, keeping their static states separate. Two separate JVM processes do not share static fields simply by running the same source code.

Therefore, when a tool models `Config.current`, the logical address of the field should be tied to **runtime class identity**, not an arbitrary `Config` object.

### 4.2. `static final` Does Not Mean Deeply Immutable State

```java
import java.util.ArrayList;
import java.util.List;

final class Registry {
    static final List<String> NAMES = new ArrayList<>();
}

static void example() {
    Registry.NAMES.add("Alice"); // Valid: mutates list content
}
```

`final` here prevents **reassigning the `NAMES` field**, yet does not make the referenced `ArrayList` object immutable. Other callers reading `Registry.NAMES` can observe the added contents.

Same logic:

```java
final class Settings {
    static final int[] FLAGS = new int[2];
}

static void setFlag() {
    Settings.FLAGS[0] = 1; // Valid even though FLAGS is static final
}
```

An analyzer checking data immutability cannot look solely for the `final` keyword; it must examine **mutation through aliases** of the object stored by the field.

### 4.3. Static State and Initialization Order

```java
final class Limits {
    static int maxConnections = 10;
    static String endpoint;

    static void use() {
        System.out.println(endpoint.length()); // Can throw NPE
    }
}
```

`maxConnections` is explicitly initialized to 10 when the class is initialized. `endpoint` has no other assignment, so it defaults to `null`. Being static does not guarantee a field is "already configured."

A deeper analyzer may need to consider static initializers, class initialization order, execution paths prior to configuration, or methods writing to static fields. Circular initialization between classes, special class loaders, and reflection complicate the problem further.

### 4.4. Static State Creates Hidden Dependencies Between Calls

```java
final class FeatureSwitch {
    static boolean enabled;

    static void enable() {
        enabled = true;
    }

    static boolean isEnabled() {
        return enabled;
    }
}
```

A call `FeatureSwitch.enable()` affects the result of **every subsequent call** to `FeatureSwitch.isEnabled()` within the same matching class/JVM state. No parameter or return value passes between the two calls, yet they are coupled via **static heap state**.

This is why interprocedural analysis that tracks only arguments and return values misses certain state dependencies.

## 5. Three Access Forms, Three Kinds of Logical Memory Addresses

We can place them side by side:

```java
final class Bucket {
    int value;
    static int total;

    Bucket(int value) {
        this.value = value;
    }
}

static void update(Bucket bucket, int[] array) {
    bucket.value = 10;
    array[0] = 20;
    Bucket.total = 30;
}
```

Conceptual diagram:

```mermaid
flowchart TD
    B["Variable bucket"] --> O["Bucket object o1"]
    O --> F["o1.value = 10"]
    A["Variable array"] --> AR["Array object a1"]
    AR --> I["a1[0] = 20"]
    CL["Runtime class Bucket"] --> ST["Bucket.total = 30"]
```

The writes in `update` can be modeled as:

```text
WriteField(o1, "value", 10)
WriteArray(a1, 0, 20)
WriteStatic(Bucket, "total", 30)
```

**A shared key consisting only of the name `value` or index `0` cannot be used across all objects.** If two objects share a field named `value`, they still have different logical addresses. If two arrays both have an element at index 0, those elements remain independent unless the two references actually point to the same array.

### Summary Comparison Table

| Criterion | Instance field | Array element | Static field |
| --- | --- | --- | --- |
| Typical syntax | `obj.field` | `arr[i]` | `Type.field` |
| Needs an instance reference? | Yes, except implicitly via `this` which still represents an instance | Yes, arrays are objects | No instance needed |
| Logical location key | Object + field name | Array object + index | Runtime class + field name |
| Causes NPE on null receiver? | Possibly | Possibly | Accessing via class name requires no instance dereference |
| Specific bugs to check | Nullable fields, aliasing, initialization | NPE, index bounds, array runtime type, nullable elements | Initialization order, global sharing, data races |
| Varies across instances? | Yes | Yes across arrays | Shared across all instances in the same runtime class |
| What analysis needs to know | Receiver points-to and field | Array points-to, index, and runtime type | Class identity, static initialization, reading/writing calls |

**Note on Java:** Java allows accessing a static field via a reference expression syntactically, though this style is misleading. For a receiver expression, it can still be evaluated for side effects even though the resulting access is static; therefore, `Type.field` should be preferred and static accesses must not be simplified as completely free of receiver evaluation.

## 6. Aliasing: When Two Expressions Point to the Same Location

**Aliasing** occurs when two expressions can point to the same object or the same logical memory location.

```java
final class Item {
    int quantity;
}

static void example() {
    Item a = new Item();
    Item b = a;
    Item c = new Item();

    a.quantity = 1;
    b.quantity = 2;

    System.out.println(a.quantity); // 2
    System.out.println(c.quantity); // 0
}
```

In the example:

- `a` and `b` are **must-aliases** right after `b = a`: they definitely reference the same `Item`, as neither has been reassigned.
- `a` and `c` are **must-not-aliases**: each object was created by a separate `new` expression in the execution considered.
- In programs with branches or library calls, a pair of references may be **may-aliases**: depending on the path, they may point to the same or different objects.

### 6.1. Must-Alias, May-Alias, and Must-Not-Alias

| Relation | Meaning | Consequence for writes |
| --- | --- | --- |
| **Must-alias** | Definitely point to the same object in all feasible states considered | Writing through one reference definitely affects reads through the other |
| **May-alias** | There is at least one feasible state, or a state where the model has not ruled out pointing to the same object | Must be conservative: writing *may* affect |
| **Must-not-alias** | Cannot point to the same object under the proved model | Writing one does not affect the instance slots of the other |

Static analysis usually must handle **may-alias** conservatively. A result `PointsTo(a) ∩ PointsTo(b) != ∅` indicates *aliasing is not ruled out*; there might not actually exist a runtime path causing aliasing if the points-to sets are over-approximations.

## 7. Points-To Analysis: Which Variable Can Point to Which Object?

In many analyzers, **points-to analysis** assigns each reference variable a **set of abstract objects** that the variable may point to.

Example:

```java
static void choose(boolean flag) {
    Item first = new Item();
    Item second = new Item();

    Item selected;
    if (flag) {
        selected = first;
    } else {
        selected = second;
    }

    selected.quantity = 5;
}
```

Let `o1` and `o2` be abstract objects corresponding to the two `new Item()` sites:

```text
PointsTo(first)    = {o1}
PointsTo(second)   = {o2}
PointsTo(selected) = {o1, o2} at the join point
```

This does **not** mean a single runtime call makes `selected` point to both simultaneously. It means **across different execution paths**, `selected` may point to `o1` or `o2`.

### 7.1. What Is an Allocation Site?

A common abstraction uses the **allocation site**—the code location containing `new`—to name objects that may be created there.

```java
static Item createMany(int count) {
    Item last = null;
    for (int i = 0; i < count; i++) {
        last = new Item(); // Same allocation site, multiple runtime objects
    }
    return last;
}
```

Each loop iteration can create a distinct runtime object, yet a simple *allocation-site-sensitive* analysis may represent these multiple objects with the **same abstract object**. This is a trade-off to keep the state space finite.

Consequence: two non-aliasing concrete objects can still be **merged into the same abstract object**, causing the tool to treat them as may-aliases and over-report.

### 7.2. Points-To Is an Approximation, Not a Perfect Runtime Map

Let `PT(v)` be the set of abstract objects that variable `v` may point to. For a sound over-approximating analysis, every runtime object that can flow through the variable must be represented by a suitable element in `PT(v)`.

Therefore:

- `PT(a) = {o1}` indicates the reference may point to objects represented by `o1`; **insufficient** to conclude there is only one runtime object if `o1` summarizes multiple objects.
- `PT(a) ∩ PT(b) = ∅` is a basis for ruling out aliasing if the points-to sets cover soundly.
- `PT(a) ∩ PT(b) != ∅` only states **aliasing is possible**, not necessarily a proved runtime bug.

## 8. Strong Update and Weak Update: When Can Information Be "Overwritten"?

This is a very important distinction in heap analysis.

If a write definitely targets **a single concrete logical memory cell**, the tool can use a **strong update**: replacing the old state with the new state.

If a write **may** target multiple cells, the tool usually must use a **weak update**: keeping both the old state and the new state for every cell that could be affected.

### 8.1. Strong Update with a Distinguishable Single Object

```java
static void strong() {
    Item target = new Item();
    target.quantity = 1;
    target.quantity = 8;
    System.out.println(target.quantity); // 8
}
```

If the analysis knows `target` is a unique object, with no aliasing/uncertain side effects, and the write completes:

```text
Before write: Heap[o1, quantity] = {1}
After write:  Heap[o1, quantity] = {8}
```

There is no need to retain `1`: the second write definitely updates that exact cell.

### 8.2. Weak Update When the Receiver May Be One of Two Objects

```java
static void weak(boolean flag) {
    Item first = new Item();
    Item second = new Item();

    first.quantity = 1;
    second.quantity = 2;

    Item selected = flag ? first : second;
    selected.quantity = 9;

    System.out.println(first.quantity);
    System.out.println(second.quantity);
}
```

Two runtime cases:

| `flag` | `first.quantity` after write | `second.quantity` after write |
| --- | --- | --- |
| `true` | 9 | 2 |
| `false` | 1 | 9 |

If the analysis **merges paths** before the write, it knows only `selected ∈ {o1,o2}`. To avoid missing possibilities:

```text
Before write:
  Heap[o1, quantity] = {1}
  Heap[o2, quantity] = {2}

Weak update:
  Heap[o1, quantity] = {1, 9}
  Heap[o2, quantity] = {2, 9}
```

This is the set of **possible** values when the two branches are not distinguished. It preserves old values because in each runtime path one object is not written.

**Do not strong-update both cells to `9`:** that would be wrong, because on the `flag=true` branch `second.quantity` remains 2, and on the `flag=false` branch `first.quantity` remains 1.

### 8.3. Path-Sensitive Analysis Can Be More Precise

If the analyzer maintains two separate states:

```text
Branch flag = true:
  selected = o1
  strong update o1.quantity := 9

Branch flag = false:
  selected = o2
  strong update o2.quantity := 9
```

It can know each case accurately before joining. The cost is **additional states/paths**.

Note: A points-to set with a single abstract object is **not always** eligible for a strong update if that abstract object represents multiple runtime objects from the same allocation site. One must prove the write targets a **sufficiently distinguished concrete address**, not merely count elements in the abstract set.

### 8.4. Comparison Table

| Criterion | Strong update | Weak update |
| --- | --- | --- |
| Favorable condition | A single, definite, distinguishable write target | One or more targets that may be written |
| How state changes | Overwrites old value | Merges old and new information for soundness |
| Precision | Higher when valid | More conservative; prone to extra states |
| Risk if misused | May miss real values/paths | Often increases false positives |
| Example | `target.quantity = 8` on a unique object | `selected.quantity = 9` when `selected` may be 2 objects |

## 9. Field-Sensitive and Field-Insensitive Analysis

A heap analyzer can distinguish each **field name** or merge fields to save cost.

### 9.1. Field-Sensitive

```java
final class Pair {
    String left;
    String right;
}

static void example() {
    Pair pair = new Pair();
    pair.left = "ok";
    // pair.right remains null
    System.out.println(pair.left.length());  // 2
}
```

A field-sensitive analyzer maintains:

```text
Heap[pair, left]  = NonNull
Heap[pair, right] = Null
```

It knows `pair.left.length()` does not dereference null on this path.

### 9.2. Field-Insensitive

A very coarse analyzer may merge the states of `Pair`'s reference fields:

```text
Heap[pair, any reference field] = MaybeNull
```

Then it might report a null dereference on `pair.left` even though that field was assigned a non-null constant. This is a **false positive due to lost field distinction**.

However, not every field-insensitive analyzer **necessarily** uses this exact model; it is merely an intuition illustrating the merging of memory cells.

### 9.3. Being Field-Sensitive Can Still Lack Object Sensitivity

If an analysis distinguishes `left` from `right`, yet **merges all `Pair` objects** into the same abstract object, it can still mix `pairA.left` and `pairB.left`.

Thus there are at least two separate axes:

- **Object distinction**: which concrete/abstract receiver object?
- **Field distinction**: which field of that receiver?

Precision along only one dimension can still produce spurious warnings along the other.

## 10. Array-Index Sensitivity and "Unknown Index" Elements

Similar to fields, array analysis can distinguish exact indices or merge elements.

### 10.1. Explicitly Known Indices

```java
static void example() {
    String[] values = new String[2];
    values[0] = "ready";
    // values[1] = null by default

    System.out.println(values[0].length()); // 5
}
```

An index-sensitive model maintains:

```text
Array[a1, 0] = NonNull
Array[a1, 1] = Null
```

Thus `values[0].length()` is null-safe.

### 10.2. Index as an Unknown Input

```java
static void storeAt(String[] values, int index, String text) {
    values[index] = text;
}
```

To track accurately, the tool must determine:

- Can `values` be `null`?
- Is `index` within `[0, values.length - 1]`?
- Which elements can be written?
- Can `text` be `null`?
- Can the array object alias an array in the caller?

If `index` is unknown, a simple analysis may **weak-update multiple elements** or use a cell `Array[a1, unknownIndex]` representing an arbitrary element.

Then, writing `null` at one index can cause the tool to warn that another index might also receive `null`, even though real execution never writes to that index.

### 10.3. Distinguishing Error Possibilities from Success Possibilities

```java
static int get(String[] values, int i) {
    return values[i].length();
}
```

Possibilities to separate:

1. `values == null`: error when accessing the array;
2. `values != null` yet invalid index: array bounds error;
3. Valid index yet `values[i] == null`: element dereference error;
4. Valid index and non-`null` element: returns length.

If a checker reports "possible null dereference" when the path would fail earlier due to an invalid index, the **failure point and error kind** must be analyzed separately. One should not automatically treat every path with a `null` value as reaching a dereference if an earlier exception is actually thrown.

## 11. Heap Abstraction: Why Must We Approximate?

Java objects can be created in loops, stored in collections, passed through parameters, returned from libraries, cached globally, and referenced by multiple threads. The number of runtime objects can be huge.

A static analyzer cannot by default create a separate abstract node for **every object that may be allocated**. Instead, it uses **heap abstraction**—grouping objects or memory cells according to a rule.

Common abstraction approaches:

| Abstraction approach | Idea | Trade-off |
| --- | --- | --- |
| **Allocation-site abstraction** | One `new` location represents many objects created there | Easy to implement; can mix objects from loop iterations |
| **Object-sensitive abstraction** | Keeps additional context based on receiver/object | Higher state cost; can reduce spurious aliases |
| **Field-sensitive heap** | Distinguishes fields of each abstract object | More accurate for fields; higher memory cost |
| **Array-insensitive heap** | Merges multiple elements of an array | Compact; can over-report at specific indices |
| **Summary objects** | Represents a group of objects not individually distinguished | Requires weak updates to preserve soundness |
| **Escape analysis** | Infers whether an object escapes method/thread scope | Useful for optimization and state safety; model-dependent |

No single heap domain is optimal for all rules. A data-flow security checker may care more about field taint than exact numeric values; a bounds checker cares about array indices; a lifecycle checker needs to know which object/resource is closed and who owns it.

### 11.1. Example of a Spurious Warning from Merging Two Objects

```java
static void independent() {
    Item safe = new Item();
    Item unsafe = new Item();

    safe.quantity = 1;
    unsafe.quantity = 0;

    System.out.println(10 / safe.quantity); // Divides by 1, safe
}
```

On the real path, `safe` differs from `unsafe` because of two distinct `new` statements. The division has denominator `1`.

If an analyzer merges the two objects into one abstract object and keeps `quantity ∈ {0,1}`, it may report division by 0. One must check **receiver distinction** before calling that a real runtime bug.

Because the two objects are created at two distinct allocation sites, an ordinary allocation-site-sensitive analysis will distinguish them; the false positive here is an example of a **coarser heap model**, not an inherent property of every analyzer.

## 12. Interprocedural Heap Flow: Data Traveling Through Fields and Arrays

Interprocedural analysis does not transfer data only via arguments and return values. A callee can update an object or array owned by the caller:

```java
final class Credentials {
    String token;
}

static void attach(Credentials credentials, String raw) {
    credentials.token = raw;
}

static int tokenLength(Credentials credentials) {
    return credentials.token.length();
}

static int caller(String input) {
    Credentials credentials = new Credentials();
    attach(credentials, input);
    return tokenLength(credentials);
}
```

When `input == null`, `attach` sets the field to `null`; afterward `tokenLength` throws `NullPointerException`.

An interprocedural analyzer needs to propagate:

```text
caller.input
  -> attach.raw
  -> Heap[credentials-object, token]
  -> tokenLength.credentials.token
  -> .length()  // possible NPE
```

If it models only return values and omits the **heap effect** of `attach` (which returns `void`), the tool can miss the bug. Without knowing `credentials` across the two calls is the **same object**, the tool also struggles to connect the flow accurately.

### 12.1. Side Effects Still Occur If a Callee Throws an Exception After Writing

```java
static void saveThenFail(Credentials credentials, String raw) {
    credentials.token = raw;
    throw new IllegalStateException("not saved");
}

static int caller(Credentials credentials) {
    try {
        saveThenFail(credentials, null);
    } catch (IllegalStateException error) {
        return credentials.token.length(); // Possible NPE
    }
    return 0;
}
```

Along the path where `saveThenFail` reaches `throw`, the field was already assigned `null` before the exception propagated to the caller. A summary stating only "callee throws exception, returns no value" while omitting **mutation on the exceptional path** will be unsound regarding field state.

When fixing business logic, one can **validate before mutating**, or choose a rollback mechanism if operation atomicity is required.

## 13. Static State Across Multiple Methods: Hard-to-See Dependencies

```java
final class GlobalConfig {
    static String url;

    static void initialize(String value) {
        url = value;
    }

    static int urlLength() {
        return url.length();
    }
}

static void example(String input) {
    GlobalConfig.initialize(input);
    GlobalConfig.urlLength();
}
```

If `input == null`, field `url` can be `null` and `urlLength()` causes an NPE. Yet there is no direct argument passed from `initialize` to `urlLength`; data flows through a **static field**.

Flow path:

```text
input
  -> GlobalConfig.initialize(value)
  -> GlobalConfig.url = value
  -> GlobalConfig.urlLength()
  -> GlobalConfig.url.length()
```

### 13.1. Difference from Instance Fields

```java
final class Config {
    String url;

    void initialize(String value) {
        url = value;
    }

    int urlLength() {
        return url.length();
    }
}
```

In the instance version, two calls relate to the same state only if executed **on the same `Config` object** (or an alias of it). In the static version, calls against the same runtime class reference the same `GlobalConfig.url` field even without an instance.

### 13.2. Impact on Testing and CI

A mutable static variable can create test-order dependencies:

```java
final class Flags {
    static boolean ready;
}

static boolean check() {
    return Flags.ready;
}
```

If test A sets `Flags.ready = true` and does not restore it, test B may see `true` instead of the default `false`. When run in isolation, test B sees `false`. This is **shared mutable state** causing flakiness, not a violation of Java rules.

Better design typically passes configuration via constructors or interfaces and manages lifecycle explicitly. If static mutable state is unavoidable, tests must reset it and ownership/initialization state must be clearly defined.

## 14. Concurrency: Both Static State and Objects Can Be Shared

**Static fields are not the only source of concurrency issues.** Any object or array shared across threads can suffer a data race if accesses are not properly synchronized.

```java
final class Stats {
    static int globalCount;
    int localCount;

    void add() {
        globalCount++;
        localCount++;
    }
}
```

If multiple threads call `add()` concurrently:

- `Stats.globalCount` is shared across all instances of the class and can suffer a data race.
- `localCount` can also suffer a data race if the **same `Stats` object** is used by multiple threads.
- If each object is owned by only one thread, incrementing `localCount` may avoid races across those threads.

The statement `x++` consists of read, compute, and write; **it is not an atomic operation merely because the variable has type `int`**.

### 14.1. `volatile` Does Not Make `++` Atomic

```java
final class Counter {
    static volatile int count;

    static void increment() {
        count++; // Not atomic even though count is volatile
    }
}
```

`volatile` provides visibility and ordering guarantees under the Java Memory Model, yet does not turn a read–modify–write increment into an atomic operation. For concurrent counters, one can use:

```java
import java.util.concurrent.atomic.AtomicInteger;

final class Counter {
    static final AtomicInteger COUNT = new AtomicInteger();

    static void increment() {
        COUNT.incrementAndGet();
    }
}
```

When statically analyzing concurrent code, a heap/alias model **is insufficient** without modeling synchronization, thread interactions, and Java Memory Model guarantees.

### 14.2. Do Not Assume Soundness Beyond Tool Scope

An analyzer that models only **single-threaded** programs may conclude a field does not change between two reads in a method. In an unsynchronized multithreaded program, another thread can modify that field.

Therefore, when applying static analysis conclusions to production Java, check whether the tool supports concurrency, `volatile` models, locks, atomics, and data races within the scope of the rule considered.

## 15. Nulls, Resources, and Untrusted Data on the Heap

To see how the same alias knowledge helps check multiple bug categories, compare three examples.

### 15.1. Null Dereference Through Aliasing

```java
final class Box {
    String text;
}

static void example() {
    Box first = new Box();
    Box same = first;
    same.text = null;

    // first.text.length(); // NPE if uncommented
}
```

Because `first` and `same` are must-aliases, assigning through `same.text` modifies the field read by `first.text`. Without alias awareness, an analyzer can **miss** the risk or predict stale state.

### 15.2. Resource Ownership Through Object Fields

```java
final class Handler implements AutoCloseable {
    private final java.io.InputStream stream;

    Handler(java.io.InputStream stream) {
        this.stream = stream;
    }

    int nextByte() throws java.io.IOException {
        return stream.read();
    }

    @Override
    public void close() throws java.io.IOException {
        stream.close();
    }
}
```

Resource state is stored in the **`stream` field**, not in a local variable of `nextByte`. A leak/use-after-close checker must link:

```text
Handler object h1
  -> field stream
  -> InputStream resource r1
  -> state Open/Closed
```

If two `Handler` instances hold the same `InputStream`, closing through one handler can affect the other. **Ownership cannot be inferred solely from field names**; API contracts or alias analysis are needed.

### 15.3. Taint Flowing Through Array Elements and Static Fields

```java
final class RequestCache {
    static String[] recentNames = new String[2];
}

static void saveUntrusted(String userInput) {
    RequestCache.recentNames[0] = userInput;
}

static String loadName() {
    return RequestCache.recentNames[0];
}
```

If `userInput` originates from an HTTP request, untrusted data flows through:

```text
userInput (tainted)
  -> static field RequestCache.recentNames
  -> array object referenced by static field
  -> array element [0]
  -> return loadName()
  -> sensitive sink (if caller uses it unsafely)
```

A taint analyzer must track **static fields, array objects, and elements alike**. Tracking only arguments and return values can miss flows passing through the heap.

## 16. Reading Heap/Alias Warnings in IDEs, Builds, and CI

An illustrative report:

```text
Rule: POSSIBLE_NULL_DEREFERENCE
Sink: AccountService.java:88 (profile.email.length())

Trace:
  account.profile -> Profile object p1
  alias           -> Profile object p1
  alias.email = null
  account.profile.email.length()

Reason:
  write and read may target same instance field
```

Rule names and line numbers are illustrative only. To evaluate a warning, inspect in order:

1. **Identify the memory cell:** Is this a local variable, `obj.field`, `arr[index]`, or `Class.staticField`?
2. **Find the receiver/array object:** Can the read and write expressions point to the same object?
3. **Read points-to sets:** Is the shared element a feasible alias or only due to allocation-site abstraction merging multiple runtime objects?
4. **Determine the write type:** Is a strong update allowed, or must a weak update be used?
5. **Determine path conditions:** Does any branch ensure the value is reassigned before the read? Is there a real path reaching the sink?
6. **Account for earlier errors:** Can a null receiver, bad index, or callee exception block the path before the sink?
7. **Consider static and interprocedural flow:** Can other methods, tests, or static initializers alter the state?
8. **If multithreaded:** Can another thread modify the state? Is the tool's synchronization model adequate?
9. **Reproduce:** Construct a test with specific objects/arrays/aliases and call order, or prove the warned path infeasible.
10. **Resolve:** Fix data/contracts/ownership, improve analyzer precision, or add a minimal justified suppression.

### Example of a False Warning Due to Index-Insensitive Analysis

```java
static int safeFirst() {
    String[] names = new String[2];
    names[0] = "Ada";
    names[1] = null;

    return names[0].length(); // 3
}
```

If the tool merges `names[0]` and `names[1]` into a single cell with state `MaybeNull`, it may warn on `names[0].length()`. In this code, the indices and assignments are explicit, so **element 0 can be proved non-null** at the usage site. That is a false positive caused by a coarse array-insensitive model.

### Example of a True Warning Due to Aliasing

```java
static int unsafe() {
    Box first = new Box();
    first.text = "ready";

    Box alias = first;
    alias.text = null;

    return first.text.length(); // NPE
}
```

The tool needs to connect `alias.text` with `first.text`; otherwise it may think `"ready"` still holds and miss a real bug.

### Triage Table by Warning Kind

| Warning | Heap property to inspect | Fixing the root cause |
| --- | --- | --- |
| Field may be null | Receiver points-to, aliases, and all writes to the field | Initialize/check contracts or object invariants |
| Array may be accessed out of bounds | Array object, `length`, index range | Guard bounds properly, ensure valid index |
| ArrayStoreException | Runtime type of the array object and assigned value | Use appropriate array type, reduce risky covariance |
| Static field not ready | Class initialization, writer methods, shared state | Design immutable configuration, explicit initialization |
| Resource leak / use after close | Ownership and aliasing of field/resource | Manage lifecycle, try-with-resources, and close contracts |
| Untrusted data reaches sink | Taint through fields, arrays, statics, and returns | Use context-appropriate safe APIs and purpose-built validation |
| Data race | Shared object set, threads, locks/volatile/atomics | Synchronize or design immutably per the Java Memory Model |

## 17. A Manual Walkthrough of Heap State Construction

Let us simulate a small snippet, similar to how an analyzer propagates state through a CFG.

```java
final class Cell {
    String text;
}

static int inspect(boolean chooseFirst) {
    Cell first = new Cell();
    Cell second = new Cell();

    first.text = "A";
    second.text = null;

    Cell selected = chooseFirst ? first : second;
    selected.text = "READY";

    return first.text.length();
}
```

### Step 1: Name Abstract Objects

```text
o1 = object from new Cell() for first
o2 = object from new Cell() for second
```

### Step 2: State Before the Branch

```text
PT(first) = {o1}
PT(second) = {o2}

Heap[o1, text] = {"A"}
Heap[o2, text] = {null}
```

### Step 3: After the Selection

```text
PT(selected) = {o1, o2}
```

Because `chooseFirst` can be true or false, `selected` can point to either object. Yet in **any concrete execution**, `selected` points to only one object.

### Step 4: Weak Update in a Path-Insensitive Analysis

```text
selected.text = "READY"

Heap[o1, text] = {"A", "READY"}
Heap[o2, text] = {null, "READY"}
```

### Step 5: Check `first.text.length()`

`first` points only to `o1`. The abstract value of `o1.text` is `{"A", "READY"}`, both non-`null`. Therefore, even after a weak update, the tool can prove **no NPE at `first.text.length()`** in this example.

Actual outcomes:

| `chooseFirst` | `first.text` | Result of `length()` |
| --- | --- | --- |
| `true` | `"READY"` | 5 |
| `false` | `"A"` | 1 |

The weak-update model above has enough information to know the result belongs to `{1,5}`, even though it no longer knows the **exact relationship** between `chooseFirst` and the length. This is an important point: **approximation does not always cause a warning**, provided the properties needing proof are still preserved.

### Step 6: What If Abstract Fields Were Merged?

If a field-insensitive or object-insensitive analyzer merges `o1.text` with `o2.text`, the `null` value from `second` can enter `first.text`'s set. Then a null dereference warning may appear even though no error path exists in the actual code.

## 18. Self-Check Exercises

### Exercise 1 — Two Variables, One Object

```java
final class Point {
    int x;
}

static void run() {
    Point a = new Point();
    Point b = a;
    a.x = 2;
    b.x += 3;
    System.out.println(a.x);
}
```

What is the output? Why can `a.x` and `b.x` not be treated as two independent memory cells?

### Exercise 2 — Distinguishing Instance and Static Fields

```java
final class Counter {
    int own;
    static int all;
}

static void run() {
    Counter x = new Counter();
    Counter y = new Counter();

    x.own = 1;
    y.own = 2;
    Counter.all = 3;
}
```

Identify the three logical memory cells modified. If `x` and `y` are two distinct instances, does assigning `x.own` change `y.own`?

### Exercise 3 — Array Aliasing and Indices

```java
static void run() {
    int[] a = new int[2];
    int[] b = a;

    b[0] = 7;
    a[1] = 9;
    System.out.println(a[0] + b[1]);
}
```

What is the output? List the states of `Array[a1,0]` and `Array[a1,1]`.

### Exercise 4 — Choosing Strong or Weak Update

```java
static void run(boolean flag) {
    Item first = new Item();
    Item second = new Item();

    first.quantity = 1;
    second.quantity = 2;

    Item target = flag ? first : second;
    target.quantity = 5;
}
```

At the join point, what is `PT(target)`? Using a path-insensitive analysis, what are the possible states of the two fields after the assignment?

### Exercise 5 — Null Array Elements

```java
static int length(String[] values) {
    if (values != null && values.length > 0) {
        return values[0].length();
    }
    return 0;
}
```

What does the current check guarantee? What additional condition is needed to avoid an NPE from element `values[0]`?

### Exercise 6 — `static final` and Mutation

```java
final class Holder {
    static final java.util.List<String> DATA = new java.util.ArrayList<>();
}

static void add() {
    Holder.DATA.add("x");
}
```

Why does `add()` compile? What does `final` guarantee, and what does it not guarantee?

### Exercise 7 — Spurious Aliasing and Warnings

An analyzer merges multiple objects created at the same allocation site into one abstract object. Two runtime objects do not actually share fields, yet the checker reports a field may be null because another object has a null field. What kind of discrepancy might this be, and what evidence is needed to verify it?

### Exercise 8 — Taint Through the Heap

```java
final class Cache {
    static String[] values = new String[1];
}

static void store(String input) {
    Cache.values[0] = input;
}

static String load() {
    return Cache.values[0];
}
```

If `input` is untrusted data, trace the propagation path through the static field and array element. Is an analyzer that tracks only return values sufficient?

### Exercise 9 — Concurrency

Two threads concurrently call `Counter.increment()` on a `static volatile int count` field performing `count++`. Can we be certain that after two calls `count` increases by exactly 2? Why?

### Suggested Answers

- **Exercise 1:** Prints `5`. `a` and `b` are must-aliases, both writing/reading the same `x` field of the same object.
- **Exercise 2:** `Heap[object-x, own] = 1`; `Heap[object-y, own] = 2`; `Static[Counter, all] = 3`. Instance fields of two separate objects do not affect each other.
- **Exercise 3:** Prints `16`. Both variables point to one array: `[0]=7` and `[1]=9`.
- **Exercise 4:** `PT(target) = {o1,o2}`. Weak update yields `first.quantity ∈ {1,5}`, `second.quantity ∈ {2,5}`.
- **Exercise 5:** It guarantees only that the array is non-null and has at least one element; `values[0] != null` must be checked before `.length()`, or a contract disallowing null elements must be used.
- **Exercise 6:** `final` prevents reassigning the `DATA` field, not mutating the `ArrayList` object the field points to.
- **Exercise 7:** It may be a false positive caused by *heap abstraction* merging distinct objects; check object identity, object creation paths, true aliasing possibility, and paths to the sink.
- **Exercise 8:** `input → store parameter → Cache.values → array[0] → load return`. Analysis solely via returns without heap/static effects misses an important data flow.
- **Exercise 9:** No. `volatile` does not make `count++` atomic; both threads can read the same old value and overwrite each other's result. Use atomic increment or appropriate synchronization.

## 19. Summary

- `obj.field` is addressed by **receiver object + field name**; `array[i]` by **array object + index**; `Type.staticField` by **runtime class + static field name**. Local variables holding references are distinct from heap data.
- **Aliasing** causes two references to see the same field/array write; **reassigning a reference variable** does not by itself alter the previous object.
- **Points-to analysis** estimates which objects a reference may point to. Results are typically over-approximations: an alias that is not ruled out does not necessarily occur on real execution paths.
- **Strong update** is valid when definitely writing to one concrete cell; **weak update** preserves both old and new values when the write target is uncertain, avoiding missed paths.
- **Field sensitivity, object sensitivity, and array-index sensitivity** are distinct precision choices; excessive merging can produce false positives.
- **Static mutable state** creates hidden dependencies across methods, instances, and tests; `static final` does not guarantee the referenced object is immutable.
- Heap analysis must also account for **nullability, index bounds, runtime array types, side effects on exception paths, resource ownership, taint, and concurrency**, depending on rule goals.
- Read warnings in IDEs/builds/CI by tracing **logical memory cell, receiver, aliases, pre/post-write states, control flow, and feasibility conditions**; do not suppress a warning merely because no bug was seen in a single run.

**Terms to remember:** instance field, array element, static field, reference, heap, object identity, alias, must-alias, may-alias, must-not-alias, points-to set, allocation site, heap abstraction, field sensitivity, array-index sensitivity, strong update, weak update, escape analysis, nullability, taint, ownership, Java Memory Model, false positive.

**Suggested further reading:** *Java Language Specification* sections on variables, field access, array access, assignment, class initialization, and the memory model; introductory material on *pointer/points-to analysis* and *heap abstractions* in static analysis. The abstract states in this lesson illustrate principles and do not claim any specific tool uses the exact same data domain or guarantee level.
