# Effects of Mutating an Object Through Another Reference

In Java, two variables with **different names** can still point to the **same object** in memory. When one variable mutates the **state of that object**, the other variable will observe the change because both access the same object. This relationship is called **aliasing**.

This is a core issue of the **Memory and Aliasing** chapter in the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. If a static analyzer tracks only variable names without knowing where references may point together, it can draw wrong conclusions about field values, data safety, null possibilities, resource states, or updates occurring via other method calls. This lesson connects the Java object model with **points-to analysis, heap abstraction, data-flow analysis, abstract interpretation, the CFG**, and how to read warnings in IDEs, builds, and CI.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **reference variable**, **heap object**, **field value**, and **reference reassignment**.
2. Accurately predict when a change through `a` appears when reading through `b`, as well as when they do not affect each other.
3. Explain **may-alias**, **must-alias**, **points-to** sets, and why a single allocation site can represent multiple objects at runtime.
4. Trace by hand the effect of a heap write using **strong update** or **weak update**.
5. Recognize aliasing effects via method parameters, arrays, collections, fields, shallow copies, and mutable objects.
6. Connect aliasing to Java warnings about nullness, taint, resources, business logic, and false positives.

## 1. A Reference Variable Is Not the Object Itself

Consider a self-contained runnable Java program:

```java
public class AliasDemo {
    static final class Box {
        int value;

        Box(int value) {
            this.value = value;
        }
    }

    public static void main(String[] args) {
        Box first = new Box(10);
        Box second = first;

        second.value = 20;
        System.out.println(first.value);  // 20

        second = new Box(30);
        System.out.println(first.value);  // 20
        System.out.println(second.value); // 30
    }
}
```

Let us separate each step:

1. `new Box(10)` creates an object, temporarily labeled **H1** in the diagram.
2. `first` receives a reference to H1.
3. `Box second = first` **copies the reference value**, creating no extra `Box`; both `first` and `second` point to H1.
4. `second.value = 20` writes the field of H1. Since `first` also points to H1, reading `first.value` yields `20`.
5. `second = new Box(30)` creates another object **H2**, then changes the value of **variable `second`** to point to H2. It does not change `first`, nor does it turn H1 into H2.

Diagram at two points in time:

```text
After "second = first":

first  ─────┐
             ├──> H1: Box { value = 10 }
second ─────┘

After "second.value = 20":

first  ─────┐
             ├──> H1: Box { value = 20 }
second ─────┘

After "second = new Box(30)":

first  ─────────> H1: Box { value = 20 }
second ────────> H2: Box { value = 30 }
```

**Central rule:** mutating an **object's contents** through one alias can be seen through another alias; **reassigning a reference variable** changes only the reference stored in that variable.

### 1.1. Three Easily Confused Operations

| Operation | What changes? | What does another alias observe? |
|---|---|---|
| `b = a;` | Reference value stored in `b` | `a` is unchanged; `a` and `b` may now point to the same object |
| `b.value = 7;` | Field `value` of the object pointed to by `b` | Any alias to the **same object** can read the new field value |
| `b = new Box(7);` | Creates a new object and reassigns `b` | `a` still points to the old object, if previously aliased |
| `b = null;` | Variable `b` is assigned the null reference | `a` does not automatically become null; the old object is not automatically deleted |
| `b.setValue(7);` | Depends on method implementation | If the method mutates the shared object, other aliases see the effect |

The `=` sign in Java **does not mean deep copying an object**. It assigns the **value** of the right-hand side to the variable or storage location on the left-hand side. For a reference type, that value is a reference (or `null`).

### 1.2. Primitive Variables Do Not Cause Aliasing to a Shared Object

```java
int x = 5;
int y = x;
y = 9;

System.out.println(x); // 5
System.out.println(y); // 9
```

`x` and `y` are two `int` variables holding two independent values. In the Java model, there is no shared mutable `int` object such that `y = 9` affects `x`.

Likewise, two **reference variables** whose fields in two distinct objects happen to hold the same primitive value are **not** aliases for that reason. Aliasing is a question about **object/memory-location identity**, not merely equal current values.

## 2. Equal Values Do Not Mean the Same Object

```java
final class Box {
    int value;
    Box(int value) { this.value = value; }
}

Box a = new Box(5);
Box b = new Box(5);

System.out.println(a.value == b.value); // true
System.out.println(a == b);             // false
```

In this example, two objects have the same field value yet distinct identities. `a.value = 20` does not change `b.value`.

For two reference variables, `a == b` checks whether they hold the **same reference value** (or are both null). Conversely, `a.equals(b)` is governed by the implementation of `equals`; a class may define **content equality** without requiring two references to point to the same object. `equals` is also a method call that can throw an exception if the receiver is null.

| Expression | Question | Does it prove aliasing? |
|---|---|---|
| `a == b` with both non-null | Do both references point to the same object? | Yes, at the point of comparison |
| `a != b` | Are the two reference values different? | Can prove **not the same object** at that point |
| `a.equals(b)` | Under the `equals` contract, are the two objects equal? | **Not necessarily** |
| `a.value == b.value` | Do the two fields currently hold the same value? | **No** |
| `a.getId() == b.getId()` | Do two calls return the same integer? | **No**; call side effects must also be considered |

Note that conclusions from `a == b` or `a != b` pertain to the **reference values read at that point**. The program may reassign either variable after the comparison; fields on the heap may also be mutated.

## 3. Distinguishing Object Mutation from Method Parameter Reassignment

In Java, **arguments are passed by value** (*pass by value*). When an argument is a reference, the method receives **a copy of the reference value**. That does not prevent the callee from mutating the shared object, yet the callee cannot directly reassign the caller's reference variable by assigning to the local parameter.

```java
public class ParameterAliasDemo {
    static final class Box {
        int value;
        Box(int value) { this.value = value; }
    }

    static void mutate(Box p) {
        p.value = 7;
    }

    static void rebind(Box p) {
        p = new Box(99);
    }

    public static void main(String[] args) {
        Box callerRef = new Box(1);

        mutate(callerRef);
        System.out.println(callerRef.value); // 7

        rebind(callerRef);
        System.out.println(callerRef.value); // still 7
    }
}
```

Two-step memory trace:

- `mutate(callerRef)`: parameter `p` and `callerRef` both point to H1, so `p.value = 7` updates H1.
- `rebind(callerRef)`: `p = new Box(99)` only reassigns **local parameter `p`**. `callerRef` in the caller still points to H1 with `value = 7`.

An interprocedural analyzer needs summaries that distinguish:

```text
mutate(p):
    heap effect: writes field value of objects in points-to(p)
    reference p in caller: not reassigned

rebind(p):
    local parameter p is reassigned
    old object pointed to by callerRef: not modified by that assignment
```

Inferring from method names `mutate`/`rebind` is insufficient; one must inspect the **method body, bytecode, or method summary**.

### 3.1. Object Fields Passed Across Multiple Call Levels

```java
static void levelOne(Box box) {
    levelTwo(box);
}

static void levelTwo(Box box) {
    box.value = 42;
}
```

If `Box` is a suitably declared mutable class, the effect on the object can propagate through `levelOne → levelTwo` and be observed by the initial caller. An analyzer examining only the CFG of `levelOne` and assuming `levelTwo` leaves the heap untouched risks missing the side effect.

With dynamic dispatch, the callee set must be determined via the **call graph**; each implementation may write different fields. Interprocedural summaries must describe the heap locations that may be modified (*modifies set*).

## 4. Points-To Analysis: Representing Objects a Reference May Point To

A static tool does not always know the exact runtime class or concrete object a reference variable points to. It uses **points-to analysis** to assign each variable a set of **abstract objects** that may be referenced.

Example:

```java
Box left = new Box(10);  // H1
Box right = new Box(20); // H2
Box selected = flag ? left : right;
```

`flag` is an unknown `boolean` input; labels H1 and H2 are illustrative names for two distinct allocation sites.

```text
pointsTo(left)     = {H1}
pointsTo(right)    = {H2}
pointsTo(selected) = {H1, H2}

       left ───────────> H1: Box(value=10)
                              ^
                             /
                     selected?
                             \
                              v
       right ──────────> H2: Box(value=20)
```

The set `{H1,H2}` does not mean `selected` points to **two objects at once** in a single run; it means there are execution paths where `selected` points to H1 and other paths where it points to H2.

### 4.1. May-Alias and Must-Alias

Two variables `x` and `y` are called:

- **May-alias:** there exists a feasible runtime state where `x` and `y` point to the **same object**.
- **Must-alias:** in all feasible runtime states at the point considered, `x` and `y` point to the **same object**. Under the *object alias* notion, both are typically required to be non-`null`; both being null is merely two equal reference values, pointing to no object.

With a **sound over-approximating** points-to analysis:

- If `pointsTo(x)` and `pointsTo(y)` share no abstract object (and the heap model is complete), **no-alias** can be proved.
- If they share an element, **aliasing is a possibility**, not yet proof that a real execution path exists where both variables simultaneously point to the same object.
- If both have the set `{H}`, that **is not sufficient by itself** to prove must-alias: `H` may summarize **multiple runtime objects**, or the two points-to sets may represent non-simultaneous possibilities.

In particular, aliasing between variables depends on the **program point** and **path**. Two variables may be must-aliases before a reassignment and no longer be must-aliases afterward.

### 4.2. An Allocation Site Can Represent Multiple Objects at Runtime

```java
static Box[] createTwo() {
    Box[] values = new Box[2];

    for (int i = 0; i < 2; i++) {
        values[i] = new Box(i); // Same allocation site in source.
    }

    return values;
}
```

In one call, the loop creates **two distinct Box objects** even though it uses the same `new Box(i)` line. If points-to analysis groups objects by **allocation site**, both `values[0]` and `values[1]` may be represented as pointing to the **same abstract object `H_loop`**.

```text
pointsTo(values[0]) = {H_loop}
pointsTo(values[1]) = {H_loop}
```

Yet the two actual elements still point to **two distinct Boxes**. Thus **a singleton points-to set does not by default prove must-alias** if the element in the set is a summary node representing multiple runtime allocations. Precision depends on the tool's ability to distinguish allocations, contexts, loops, and array elements.

## 5. Writes Through Aliases: Strong Update and Weak Update

To infer field values after a write, the analyzer needs to know **which objects can receive that write**.

### 5.1. Strong Update: Target Location Known with Certainty

```java
Box only = new Box(1);
only.value = 0;
int answer = only.value; // 0
```

If the tool proves `only` points to **one distinguishable concrete object**, the write `only.value = 0` can **completely replace** the old information:

```text
Before write: H1.value = {1}
After write:  H1.value = {0}  // strong update
```

A strong update is safe when the written heap location is precisely identified, or uniqueness is known well enough that no other objects are merged into the same abstraction. For clearly identified local primitives, reassignment is also normally a strong update on the local variable.

### 5.2. Weak Update: Multiple Locations May Be Written

```java
Box a = new Box(1); // H1
Box b = new Box(2); // H2

Box target = flag ? a : b;
target.value = 0;
```

Suppose the two objects are genuinely distinct. After the write:

| `flag` | `a.value` | `b.value` |
|---|---:|---:|
| `true` | `0` | `2` |
| `false` | `1` | `0` |

A path-insensitive analysis may store:

```text
pointsTo(target) = {H1, H2}

Before:
    H1.value = {1}
    H2.value = {2}

After weak update:
    H1.value = {0,1}
    H2.value = {0,2}
```

These two sets are an **approximation** of the possibilities after the write. They do not express the correlation "**exactly one of H1, H2 was written 0**" in this program. If the analyzer later reads both `a.value` and `b.value`, losing correlation can create spurious value combinations and a false positive warning.

An interval-domain interpretation:

- `H1.value ∈ [0,1]`.
- `H2.value ∈ [0,2]`.

This is a **weak update** because the old value of each location cannot be completely erased: there exists a path on which that location was not written.

### 5.3. Strong Update on a Single Abstract Object Also Has Conditions

Suppose `pointsTo(target) = {H_loop}`, where `H_loop` represents all objects created via a `new` statement inside a loop. When calling `target.value = 0`, only **one** runtime object can be written, whereas `H_loop` summarizes **many** objects. Replacing the entire state `H_loop.value` with `{0}` could erase the values of other unmodified objects.

Therefore, "the points-to set has only one element" **differs from** "the abstract object represents exact one runtime object." Evidence of uniqueness is required before a strong update; otherwise, retain a weak update or split into a finer abstraction.

## 6. Fields, Arrays, and Collections: Mutations via Other Access Paths

Aliasing does not reside only in two local variables. It can appear through **fields**, **array elements**, **collection elements**, or **nested objects**.

### 6.1. Fields Pointing to a Shared Object

```java
static final class Holder {
    Box box;
}

Box shared = new Box(1);
Holder one = new Holder();
Holder two = new Holder();

one.box = shared;
two.box = shared;

one.box.value = 5;
System.out.println(two.box.value); // 5
```

`one` and `two` do not alias each other, yet **`one.box` and `two.box` both point to `shared`**. A heap analyzer must maintain relationships along field paths:

```text
one ──> Holder H1 ──box──┐
                         ├──> Box H3 { value = 5 }
two ──> Holder H2 ──box──┘
```

A **field-sensitive analysis** can separate `H1.box` from `H1.otherField`; a field-insensitive analysis typically merges multiple fields and can create spurious alias possibilities. The required precision depends on the checking rule.

### 6.2. Arrays Containing References

```java
Box shared = new Box(4);
Box[] slots = {shared, shared};

slots[1].value = 8;

System.out.println(slots[0].value); // 8
```

Here, **two distinct array element positions** store references to **one Box**. Mutating the Box's field through `slots[1]` causes `slots[0]` to read the new value.

Conversely, `slots[1] = new Box(8)` only **replaces array element at index 1** to point to a different object; `slots[0]` still points to the old object.

An **array-insensitive** analyzer may merge elements of the same array into one abstract region, causing excess aliasing even when indices differ. Proving two elements do not alias requires additional facts about index values, assignments, and object allocation sources.

### 6.3. Collections and Shallow Copy

```java
import java.util.ArrayList;
import java.util.List;

public class ShallowCopyDemo {
    static final class Box {
        int value;
        Box(int value) { this.value = value; }
    }

    public static void main(String[] args) {
        List<Box> original = new ArrayList<>();
        original.add(new Box(1));

        List<Box> copied = new ArrayList<>(original);
        copied.get(0).value = 9;

        System.out.println(original.get(0).value); // 9

        copied.set(0, new Box(20));
        System.out.println(original.get(0).value); // still 9
        System.out.println(copied.get(0).value);   // 20
    }
}
```

`new ArrayList<>(original)` creates **a new List object** with its own backing structure, yet the `Box` elements share the **same references** at copy time. Therefore:

- Mutating an **element's field** in `copied` affects the object `original` still points to.
- Replacing an **element slot** in `copied` with `set` does not automatically alter `original`'s structure.

This is the difference between **shallow copy** and **deep copy**. If two collections must not share mutable objects, elements must be copied according to an appropriate contract, not merely by creating a new collection.

## 7. Mutable Objects, Immutable Values, and the `final` Keyword

Not every shared reference leads to an observable change. That also depends on whether the object is **mutable** and whether the operation is **reassigning a reference** or **mutating the object**.

### 7.1. `String` Differs from `StringBuilder`

```java
String first = "A";
String second = first;

first = first + "B";
System.out.println(second); // A

StringBuilder builderA = new StringBuilder("A");
StringBuilder builderB = builderA;

builderB.append("B");
System.out.println(builderA); // AB
```

- `String` is immutable: `first + "B"` produces a new string value or semantically equivalent result, then **reassigns variable `first`**. `second` still points to `"A"`.
- `StringBuilder` is mutable: `append` changes the state of the **same object**; every alias to it can see the new content.

One should not infer that "`String` does not alias": two `String` variables can still point to the same object. The difference is that `String`'s API does not allow mutating the string object's **content**.

### 7.2. `final` Locks Reference Reassignment, Not Object Freezing

```java
final StringBuilder buffer = new StringBuilder("Hi");

// buffer = new StringBuilder("Other"); // Invalid: reassigning final.
buffer.append("!");                     // Valid: mutating object content.

System.out.println(buffer);             // Hi!
```

`final` on a reference variable prevents **reassigning that variable** after it has been initialized per Java rules. It **does not make the object immutable** and does not prove another alias cannot mutate the object.

A truly immutable class requires proper design: state cannot be changed through its API, and references to mutable components are not exposed in ways that break immutability. With `record`, reference components do not automatically become deeply immutable either.

## 8. Representing Aliasing in AST, JVM Bytecode, CFG, and IR

A Java analyzer can start from source or from bytecode. The representation levels differ, yet all must preserve the **local reference → object → field/array element** model.

| Representation | Information visible | What else must be resolved |
|---|---|---|
| **AST + semantic model** | Variables, fields, methods, `new`, expressions like `a.value` | Correct symbol resolution, types, reference origin, aliases across calls |
| **JVM bytecode** | Local slots, operand stack, `new`, `getfield`, `putfield`, `aaload`, `aastore`, calls | Tracking references across stack/slots, object/array identity, dynamic dispatch |
| **CFG** | Conditional paths, loops, exceptions | Knowing which paths execute heap writes before reads |
| **IR / SSA** | Def–use, local versions, field or memory loads/stores | Not confusing **local reference versions** with **heap state versions** |
| **Points-to / heap abstraction** | Object abstraction sets and field states | Deciding may-alias, weak/strong updates, summaries, and precision |

### 8.1. Pseudobytecode for a Field Write

Consider:

```java
static void set(Box target) {
    target.value = 0;
}
```

At the JVM level, the method body may correspond to core operations:

```text
aload_0                       ; push reference target from local slot 0
iconst_0                      ; push int 0
putfield Box.value:I          ; write field value on object target
return
```

This is a condensed presentation; exact bytecode depends on the class and compiler. `putfield` writes to the **referenced object**, not to the **Java variable name**. When the method is called from two places with two different objects, the same `putfield` instruction can write to two different heap locations on two runs.

If `target == null`, the field access throws `NullPointerException`. If `target` has multiple points-to targets, the tool must examine which objects can be written along normal paths. Exception paths preserve side effects that occurred before the throw point, yet `putfield` does not write a field into an object when the receiver is null.

### 8.2. Local SSA Does Not Automatically Solve Heap Aliasing

```java
Box a = new Box(1);
Box b = a;
b.value = 9;
int result = a.value;
```

Renaming locals in SSA may produce `a0` and `b0`, yet that **does not make the two objects distinct**. Two SSA values can hold the same reference. The analysis needs a model:

```text
a0 = ALLOC Box(1)       // Abstract object H1
b0 = a0                 // Same reference
STORE_FIELD(b0, value, 9)
r0 = LOAD_FIELD(a0, value)  // Must observe value 9.
```

If an analyzer stores only `state[a0]` and `state[b0]` without a **heap state**, it can miss the effect of `STORE_FIELD` on reference `a0`. Some IRs use **memory SSA**, alias sets, or separate memory models to handle this kind of dependency.

## 9. Aliasing Flowing Through the CFG and Different Paths

Consider this Java snippet:

```java
static int updateAndRead(boolean chooseLeft) {
    Box left = new Box(1);
    Box right = new Box(2);

    Box chosen = chooseLeft ? left : right;
    chosen.value = 0;

    return left.value;
}
```

Because `left` and `right` are created at two distinct `new` sites in this method, they are **two distinct runtime objects**. Outcomes:

- `chooseLeft == true`: `chosen` aliases `left`, the write sets `left.value = 0`; returns `0`.
- `chooseLeft == false`: `chosen` aliases `right`, `left.value` remains `1`; returns `1`.

The CFG and aliasing relationships must be combined:

```text
                 [chooseLeft?]
                 /          \
              true          false
                |              |
         chosen -> left   chosen -> right
                |              |
                +------+-------+
                       |
                [chosen.value = 0]
                       |
                [return left.value]

State after join:
    left.value ∈ {0, 1}
    right.value ∈ {0, 2}
```

Because the set `{0,1}` contains both actual results, a path-insensitive analysis can still be **sound**. However, it cannot prove the relationship between `chooseLeft` and the return value once it has merged the two paths and lost condition information.

### 9.1. Aliasing Can Change After Reassignment

```java
Box a = new Box(1);
Box b = a;

if (changeTarget) {
    b = new Box(2);
}

b.value = 5;
```

Before the `if`, `a` and `b` are must-aliases. After the `if`, if `changeTarget` is unknown, they are **may-aliases**: one path still shares H1, while on the other path `b` points to H2. Updating `b.value` may affect `a.value`, though not with certainty.

A **flow-insensitive** analyzer may maintain broad points-to sets across the entire method and lose the fact that "before `if` they are must-aliases." A **flow-sensitive** analyzer tracks state in statement order and is typically more accurate.

### 9.2. Exceptions and Short-Circuiting Also Matter

```java
if (chosen != null && chosen.value > 0) {
    chosen.value = 0;
}
```

The right-hand side of `&&` is evaluated only when `chosen != null`. If non-null, the write inside the block can affect all aliases of the chosen object. If `chosen` is null, no field read/write happens through `chosen` in the condition or the block body. An analyzer that ignores short-circuit branches may report a false NPE, while an analyzer that merges branches and forgets the heap write may miss side effects.

## 10. Security Analysis: Taint Through Shared Objects

Untrusted input can be stored in an object's field and later used in another method through an **alias**, even if the reference variables have completely different names.

```java
public class TaintAliasDemo {
    static final class Payload {
        String text;
    }

    static void attach(Payload item, String untrusted) {
        item.text = untrusted;  // Writes data to the heap.
    }

    static String fetch(Payload otherReference) {
        return otherReference.text; // Reads same field via alias.
    }

    static void example(String requestValue) {
        Payload payload = new Payload();
        Payload alias = payload;

        attach(alias, requestValue);
        String outgoing = fetch(payload);

        sensitiveSink(outgoing);
    }

    static void sensitiveSink(String value) {
        // Hypothetical API: actual risk depends on the concrete sink type.
    }
}
```

If `requestValue` is an untrusted data source and `sensitiveSink` requires validated input, the taint path must be tracked as follows:

```text
requestValue (taint source)
        |
        v
attach(alias, requestValue)
        |
        v
heap object H1: Payload.text = tainted
        |
        v
fetch(payload)  // payload and alias point to H1
        |
        v
outgoing = tainted
        |
        v
sensitiveSink(outgoing)
```

If an analyzer fails to recognize that `alias` and `payload` both point to H1, it can **miss a real taint flow** (*false negative*). Conversely, if the analyzer merges distinct objects into one heap abstraction, it can propagate taint to unrelated objects, causing a **false positive**.

Note: **tainted does not automatically mean exploitable**. Security conclusions depend on the actual sink, processing, encoding, business constraints, and sanitizer contract. Marking a field as sanitized must also track the right object and **the right write point**.

### 10.1. When a Sanitizer Updates an Object Through an Alias

Suppose a method `sanitizeInPlace(Payload p)` genuinely rewrites `p.text` according to an appropriate sanitization contract. If `p` aliases `payload`, that action can alter the taint state of `payload.text`.

However, an analyzer must not treat every call named `sanitize` as safe: it must know whether the method can throw an exception before writing, whether it actually writes the required field, and whether the sanitization policy matches the sink. If the points-to set of `p` has multiple possible objects, one must not arbitrarily **strong-update all objects to safe**.

## 11. Aliasing, Resources, and Concurrency

### 11.1. A Resource Can Be Closed Through Another Reference

Two references can point to the same stream, socket, or connection. If a method closes the resource object through the first alias, the resource state accessed by the second alias has also changed.

```java
static void closeAlias(java.io.InputStream stream)
        throws java.io.IOException {
    java.io.InputStream other = stream;
    other.close();
    // stream and other may still hold the same reference,
    // but the resource state has been close()d.
}
```

Continuing to read from `stream` may fail or exhibit different behavior depending on the stream type and API contract. **Do not equate "reference variable is still non-null" with "resource is still open."** Resource-state analysis must bind open/closed state to the **resource object**, not just variable names.

Regarding ownership, a method may borrow a resource rather than owning the responsibility to close it. Resource-leak warnings must consider **who owns the resource** and both normal/exceptional paths, not merely whether `close()` appears on the first variable name.

### 11.2. Data Races and the Java Memory Model

Aliasing within a single thread explains why two references read the same field. However, if **multiple threads** concurrently read and write a mutable object without proper synchronization, conclusions about **which value will be observed** also depend on the Java Memory Model.

```java
final class Counter {
    int value;
}

Counter shared = new Counter();
Counter alias = shared;
```

If two threads use `shared` and `alias` without synchronization, they can cause a data race when reading/writing `value`. A check `alias.value > 0` does not prove a subsequent read of `shared.value` sees the same value in the presence of a race.

Use `volatile`, synchronization, atomic types, or confinement properly as required; one cannot conclude thread safety merely from knowing two variables alias, nor infer that every read necessarily sees the latest value in chronological order. This lesson focuses on basic heap/alias analysis; verifying concurrent programs requires additional models.

## 12. Why Does a Stabilized Analyzer Still Report False Warnings?

Points-to analysis can reach a **fixed point** on the CFG/call graph yet still retain a broader set of abstract objects than reality. Common causes include:

- **Context-insensitive:** merges objects or states from multiple callers of the same method.
- **Flow-insensitive:** does not distinguish references before/after reassignment.
- **Allocation-site abstraction:** a `new` inside a loop may represent multiple runtime objects.
- **Field-insensitive / array-insensitive:** merges different fields/indices into one abstract location.
- **Missing call graph/summaries:** misses side effects, callbacks, reflection, or dynamic dispatch.
- **Limited path sensitivity:** does not preserve which condition causes two references to alias.
- **Exceptions:** fails to propagate heap state properly along `catch`, `finally`, and potentially throwing calls.

**Soundness** in an over-approximating model means missing no real aliases or behaviors within the tool's stated assumptions; **precision** measures how few spurious possibilities are retained. Large points-to sets can cause false positives; missing call edges or unsound summaries can hide real heap updates.

A report of "possible mutation through alias" is a **may** warning, not an assertion that the object is definitely mutated on every path. Conversely, no warnings does not automatically prove no aliasing: the tool may not support the scenario or the rule may be disabled.

### 12.1. How to Read Java Warnings in IDEs, Builds, and CI

When encountering warnings such as "object may be modified," "possible stale value," "tainted value reaches sink," "resource might already be closed," or "null dereference," investigate:

1. **Which variables and which objects?** Identify local references, fields, array/collection elements, and the objects they can point to; do not match variable names alone.
2. **Which operation actually modifies the heap?** Distinguish `ref = other` from `ref.field = ...` and calls like `ref.update()`.
3. **What is the receiver's points-to set?** How many abstract objects are there? Are any spurious due to overly broad CHA/points-to?
4. **Must-alias or may-alias?** Do they share the object on all paths, only some paths, or can they never alias?
5. **Strong or weak update?** Did the analyzer accidentally overwrite old state of a summary node or retain too much old state?
6. **Control flow and exceptions?** Does the write always execute? Do guards, `return`, `throw`, or `finally` alter ordering or reachability?
7. **What are the effects of called methods?** Inspect the call graph, actual implementations, method summaries, side effects, and ownership.
8. **Is the analysis environment complete?** Are classpath, generated bytecode, Java version, dependencies, annotations, IDE config, and CI config consistent?
9. **Can a feasible bug path be reproduced?** If so, fix the logic or ownership. If it is only an over-approximation, record concrete evidence before suppressing.

For alias-related warnings, one way to clarify code is to **limit sharing of mutable state**, copy objects properly when needed, use immutable types, or document parameter mutation contracts. However, refactoring should follow business needs; one should not mechanically deep-copy every object, as that carries cost, can break object identity, or may be unsuitable for resources.

## 13. Self-Check Exercises

### Exercise 1 — Mutation and Rebinding

```java
Box a = new Box(2);
Box b = a;
b.value = 6;
b = new Box(9);
```

After the four statements, what are the values of `a.value` and `b.value`? Do `a` and `b` still alias?

### Exercise 2 — Method Receiving a Reference

```java
static void change(Box p) {
    p.value = 3;
    p = new Box(100);
}

Box original = new Box(1);
change(original);
```

What is `original.value`? Why does `original` not point to the object created inside `change`?

### Exercise 3 — May-Alias and Weak Update

```java
Box left = new Box(4);
Box right = new Box(8);
Box selected = flag ? left : right;
selected.value = 0;
```

When `flag` is unknown, write the sets of possible values for `left.value` and `right.value` after the write. Why can we not conclude both are definitely 0?

### Exercise 4 — Allocation-Site Summary Node

A loop runs twice and creates two `Box` objects at the same `new Box(...)` statement. An analyzer stores both references in the set `{H_loop}`. Is there enough evidence that the two references are must-aliases? Why can a strong update on all of `H_loop` be unsafe?

### Exercise 5 — Copying a Collection

Given `List<Box> copy = new ArrayList<>(original)` where `original` holds one `Box`. If `copy.get(0).value = 5` runs, does the element in `original` change? If `copy.set(0, new Box(7))` runs afterward, does `original`'s structure change?

### Exercise 6 — Taint Across the Heap and Interprocedurally

```java
Payload p = new Payload();
Payload q = p;
attach(q, requestValue);
String result = fetch(p);
sensitiveSink(result);
```

Suppose `requestValue` is untrusted. Describe the taint propagation path and the kinds of information the analyzer needs in order not to miss that path.

### Exercise 7 — `final` and Immutability

Can a `final StringBuilder buffer` call `buffer.append("x")`? Does this violate the variable's `final` modifier? Why does `String` behave differently from `StringBuilder` when shared across multiple references?

### Suggested Answers

- **Exercise 1:** `a.value == 6`, `b.value == 9`. After `b = new Box(9)`, the two variables point to two distinct objects.
- **Exercise 2:** `original.value == 3`. Parameter `p` initially points to the caller's object, so modifying the field takes effect; reassigning `p` changes only the local parameter variable.
- **Exercise 3:** `left.value ∈ {0,4}`, `right.value ∈ {0,8}`. There are two independent branches; only one object is selected for writing in a given execution. Weak updates retain the old value on the object that might not be written.
- **Exercise 4:** No. `H_loop` can represent multiple runtime objects from the same site. Updating one object does not mean replacing all objects summarized in `H_loop`.
- **Exercise 5:** Yes, because both lists initially contain the same `Box` reference. `set` replaces only the element slot in `copy`, not the element slot in `original`.
- **Exercise 6:** Taint flows from `requestValue` through `attach(q,...)` into `Payload.text` of the shared object, and then `fetch(p)` reads that field and passes it to the sink. Points-to/aliasing, heap field state, and interprocedural summaries are required.
- **Exercise 7:** Yes. `final` prevents reassigning the reference variable, yet allows mutating a mutable object. `String` does not permit mutating object content via its API; `StringBuilder` allows mutating the same object and other aliases observe it.

## 14. Summary and Practical Principles

| Question to answer | Correct distinction |
|---|---|
| Do two variables have the same field value? | **Value equality** does not prove aliasing |
| Can two references point to the same object? | **May-alias**, inferred from object flow and paths |
| Do two references definitely point to the same object? | **Must-alias**, requiring stronger proof than intersecting points-to sets |
| Does assigning `b = new Object()` affect `a`? | Does not automatically change `a`; reassigns the local/reference location |
| Does assigning `b.field = v` affect `a.field`? | Yes, if `a` and `b` point to the **same object** at the relevant write/read points |
| Can old field state be erased? | **Strong update** if the exact heap location is known; otherwise typically **weak update** |
| Does passing a reference to a method copy the object? | No; Java passes a **copy of the reference value** |
| Why do excess alias warnings occur? | Abstract heap, points-to, and path/context sensitivity may be overly broad |

**Key takeaway:** a reference is a **way to reach an object**, not a copy of the object. When multiple access paths lead to the same object, a field write or state-mutating call through one path can affect reads through another path. To reason accurately in Java, a static analyzer must connect **symbol → points-to → heap location → reads/writes**, preserving CFG edges and interprocedural effects. Understanding may/must-alias, strong/weak updates, and heap abstraction limits helps identify real bugs, control false positives, and evaluate warning quality in IDEs, builds, and CI.
