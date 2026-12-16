# Merging Objects by Allocation Site and Lost Information

In Java, a `new Box(...)` statement can execute thousands of times, creating thousands of **distinct runtime objects**. Static analysis cannot always create a separate record for every allocation at runtime: programs contain loops, recursion, unknown inputs, and calls across libraries. A common approximation is **merging objects created at the same allocation site** (*allocation-site abstraction*) into **one abstract object**.

This merging makes memory analysis finite and usually fast enough, yet at a cost: the tool may **no longer distinguish two concrete objects**, losing information about fields, alias relationships, and update order. When reading a warning about the value of `a.value`, we need to know whether `a` can truly point to the same object as `b`, or merely **point to the same abstract representative** because both objects were allocated from the same line of code.

This lesson belongs to the **Memory and Aliasing** chapter of the module on static analysis of Java source code and bytecode. The goal is to understand **what is preserved and what is lost** by allocation-site merging, how it affects data-flow analysis, nullability, taint, and false-positive warnings, along with techniques to increase precision when needed.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **concrete object**, **allocation site**, and **abstract object**.
2. Explain why two references pointing to separate objects can still share the same **points-to** set at the analysis level.
3. Trace by hand a Java example in which merging by allocation site loses exact field values.
4. Distinguish **may-alias** from **must-alias**, and **strong update** from **weak update**.
5. Understand the impact of loops, factories, interprocedural calls, aliasing, and context sensitivity.
6. Recognize mechanisms to reduce information loss such as object/context sensitivity, recency abstraction, field-sensitive analysis, and unique-object tracking.
7. Read Java warnings in IDEs/builds/CI with awareness of heap model limits.

## 2. Three Conceptual Layers: Concrete Objects, Sites, and Abstract Representatives

### 2.1. Concrete Objects in a Single Execution

Consider this Java class (the following `static` method snippets are understood as placed inside an appropriate class):

```java
final class Box {
    int value;

    Box(int value) {
        this.value = value;
    }
}

static Box fresh(int n) {
    return new Box(n);  // Allocation site S1.
}

static void demo() {
    Box left = fresh(1);
    Box right = fresh(2);

    System.out.println(left == right); // false
    System.out.println(left.value);    // 1
    System.out.println(right.value);   // 2
}
```

Each time execution reaches `new Box(n)`, the JVM allocates a new object (assuming the call completes normally). The two calls `fresh(1)` and `fresh(2)` create two distinct concrete objects:

```text
Call fresh(1) -> concrete object o1: value = 1
Call fresh(2) -> concrete object o2: value = 2

left  -> o1
right -> o2
o1 != o2
```

Sharing the same `Box` type and being created in the body of `fresh` **does not** make them the same runtime object. Java compares reference identity using `==` in the example; the result is `false`.

### 2.2. An Allocation Site Is a Position in Code

An **allocation site** is the statement or intermediate instruction location that creates an object, typically identified from:

- A `new` expression in Java source code;
- The corresponding `new` instruction in JVM bytecode;
- An array allocation site such as `new int[n]` or corresponding array-creation instructions;
- Locations modeled separately for objects created inside library APIs or via special calls.

In the example, both `o1` and `o2` are created at **S1**, i.e., the same `new Box(n)` expression. A site is not a concrete heap address, not a machine address, and not a line number in a stack trace. When using bytecode, it is usually identified by **method + instruction offset**, or an equivalent IR key.

Do not mistake `left = fresh(1)` and `right = fresh(2)` for two allocation sites: those are **two distinct call sites**, whereas in a context-insensitive analysis both reach the same `new` statement inside `fresh`.

### 2.3. An Abstract Object Represents Multiple Objects

In an **allocation-site-based** model, we create a single representative `H_S1` for the set of objects that may be allocated from site `S1`:

```text
Concrete objects:                Abstract heap:

o1  (site S1) ----\
                  +----------> H_S1
o2  (site S1) ----/
o3  (site S1) ----/
...               /
```

`H_S1` is a **summary object**, not a real Java object. It is an element in the analyzer's abstract memory. The number of allocations at runtime may be huge, yet one site needs only one representative under this level of abstraction.

This is a **many-to-one approximation**: differences between `o1` and `o2` are no longer fully preserved inside `H_S1`.

## 3. Points-To Sets and the Proper Meaning of May-Alias

A points-to analysis builds a mapping:

\[
PT(v) = \{\text{abstract objects that } v \text{ may point to}\}.
\]

In the `fresh` example, a context-insensitive analysis may infer:

```text
PT(left)  = {H_S1}
PT(right) = {H_S1}
```

From this, one **must not conclude** `left == right` at runtime. In the real program, both receive freshly created objects from two different calls, so `left != right`.

Two intersecting points-to sets usually establish only **aliasing possibility under the abstract model** (*may-alias*); that **is not proof of must-alias**.

| Observation | Valid conclusion (within an appropriate sound model) | What cannot be concluded |
| --- | --- | --- |
| `PT(a) ∩ PT(b) = ∅` | Can prove no-alias within the scope of objects covered by the model. | Says nothing about objects missing from the model or covered by false assumptions. |
| `PT(a) ∩ PT(b) ≠ ∅` | **May alias** under the approximation. | Does not prove `a == b` at runtime. |
| `PT(a) = PT(b) = {H_S1}` | Both may point to objects represented by site `S1`. | Does not prove they point to the **same instance**. |
| Evidence `a == b` on the path considered | Must-alias on that path, if neither reference changes before the use site. | Does not imply the relation still holds after later reassignments or calls. |

Two objects at **two different sites** are not naturally merged in the basic model:

```java
Box a = new Box(10); // S2
Box b = new Box(20); // S3
```

Here, `PT(a) = {H_S2}` and `PT(b) = {H_S3}`. If `H_S2` and `H_S3` truly represent separate allocation regions and no assignment creates an alias, we can distinguish them. **Sharing class `Box` is not enough to merge** under allocation-site abstraction; merging by **type** is a coarser abstraction.

## 4. Running Example: Site-Based Merging Loses Field Information

Let us extend `fresh`:

```java
static Box fresh(int n) {
    return new Box(n);         // S1
}

static int example() {
    Box left = fresh(1);
    Box right = fresh(2);

    left.value = 10;
    right.value = 20;

    return left.value;
}
```

### 4.1. What Happens in Concrete Execution

Assignments and values:

| Point in time | `left` | `right` | `o1.value` | `o2.value` |
| --- | --- | --- | --- | --- |
| After the two `fresh` calls | `o1` | `o2` | `1` | `2` |
| After `left.value = 10` | `o1` | `o2` | `10` | `2` |
| After `right.value = 20` | `o1` | `o2` | `10` | `20` |
| At `return left.value` | `o1` | `o2` | **`10`** | `20` |

Without concurrent interference, the method always returns `10`. The reason is that two executions reaching `new Box(n)` create two distinct objects.

### 4.2. What the Analyzer Retains When One `H_S1` Represents Both

A field-sensitive analysis using only allocation-site abstraction may store:

```text
PT(left)  = {H_S1}
PT(right) = {H_S1}

Abstract heap:
    H_S1.value -> set of values observable across instances from S1
```

Suppose the value domain is a **finite set** and writing to a summary object's field uses a **weak update**. Then reading `left.value` may yield an approximation containing `10` and `20`; if initialization values are also retained, the approximation may include `1` and `2` as well. Exactly which set remains depends on the algorithm, flow sensitivity, and other exclusions; the **common point** is that a site-only model no longer has enough information to conclude specifically `left.value == 10`.

```mermaid
flowchart TD
    A["fresh(1) -> o1, fresh(2) -> o2"] --> B["Both allocated at S1"]
    B --> C["PT(left) = PT(right) = {H_S1}"]
    C --> D["Write left.value = 10"]
    D --> E["Write right.value = 20"]
    E --> F["H_S1.value keeps multiple possibilities"]
    F --> G["Reading left.value may lose precision"]
```

This phenomenon is **conflation**: the tool combines concrete objects that are actually distinct, allowing facts from one instance to "spill over" into another instance in the analysis result.

### 4.3. Example of a Spurious Warning

```java
static boolean check() {
    Box first = fresh(10);
    Box second = fresh(-5);
    return first.value < 0;
}
```

At runtime, the result is always `false`: `first` receives an object with `value = 10`, while the negative object is in `second`. However, if an analyzer knows only `PT(first) = PT(second) = {H_S1}` and merges field values, it may retain the possibility `first.value < 0`.

If a rule warns "a path handling a negative value may be reachable" based solely on this spurious possibility, it may be a **false positive due to heap merging**. One should not conclude the code actually has a bug merely from an allocation-site collision.

## 5. Strong Update and Weak Update: The Mechanism of Information Loss

When updating abstract memory, there are two important state transitions:

- **Strong update:** completely replaces the old information of a **location definitely being written**.
- **Weak update:** retains old information and adds the new effect, because the write may affect only **some** of the concrete locations covered by the abstract representative.

### 5.1. When Strong Update Is Possible

```java
Box box = new Box(1); // site S4, in a local example
box.value = 7;
int result = box.value;
```

If the analysis proves `box` points to a **single unique concrete object** at the write point, with no interfering aliases/effects and the object is not merged with other instances, it can do:

```text
H_S4.value before write = {1}
H_S4.value after strong update = {7}
```

Hence `result == 7` can be inferred. However, **just having a singleton points-to set `{H_S4}` does not always make a strong update valid**. A site inside a loop or factory can represent multiple instances even when the points-to set has only one abstract element.

### 5.2. When Weak Update Must Be Used

Suppose `H_S1` represents both `o1` and `o2`. Writing `left.value = 10` actually changes only `o1`'s field, **not `o2.value`**. If the engine replaces all of `H_S1.value` with `{10}`, it can drop the true value of `o2`.

A simple conservative transfer is:

\[
\operatorname{FieldAfter}(H_{S1}, value)
\supseteq
\operatorname{FieldBefore}(H_{S1}, value)\ \cup\ \{10\}.
\]

Here `⊇` emphasizes that the result must preserve enough possibilities; the exact representation of a weak update depends on the abstract domain. With a simplified value-set domain:

```text
Before: H_S1.value = {1, 2}
Write left.value = 10
After:  H_S1.value = {1, 2, 10}
```

Then writing `right.value = 20`:

```text
H_S1.value = {1, 2, 10, 20}
```

This set is **broader** than the true heap at the end of the example (when only `10` and `20` remain), yet still covers the required possibilities. A more sophisticated analyzer may eliminate `1` and `2` via separate reasoning; the key point is that merging prevents automatically replacing all instances with the single value just written.

### 5.3. Update Decision Table

| Case | Usually sound update form | Reason |
| --- | --- | --- |
| Primitive local variable `x = 3` | Strong update on variable `x` | A single local variable slot is explicitly assigned. |
| Field of a proved unique object | May strong update | Exact memory region receiving the write is known. |
| `PT(p) = {H}` yet `H` summarizes multiple instances | Usually weak update on `H`'s field | Cannot assume all instances were written. |
| `PT(p) = {H1, H2}` | Usually weak update on all candidate regions | Unknown which region the write affects. |
| Reference may be `null` | Must add exception/NPE path | Cannot assume the write always succeeds. |
| Write through an unknown library call | Requires conservative effect or summary | Exact heap locations modified are unknown. |

**May-alias differs from must-alias:** may-alias usually forces the analyzer to retain multiple possibilities; a **must-alias** proof together with a unique region and necessary singleton conditions can permit a stronger write.

## 6. Loops: One Site Creating Many Instances

```java
import java.util.ArrayList;
import java.util.List;

static List<Box> makeBoxes(int count) {
    List<Box> list = new ArrayList<>();
    for (int i = 0; i < count; i++) {
        list.add(new Box(i));   // S5: one site, multiple executions
    }
    return list;
}
```

If `count == 3`, `new Box(i)` at `S5` executes three times, creating three objects `o0`, `o1`, and `o2` with `value` equal to `0`, `1`, and `2`, respectively. In a site-based analysis, all three may be merged into `H_S5`.

```text
Runtime, count = 3:
    list[0] -> o0(value=0)
    list[1] -> o1(value=1)
    list[2] -> o2(value=2)

Site-based abstract heap:
    H_S5.value -> {0, 1, 2} or an interval covering them
    list elements may point -> H_S5
```

With only `H_S5.value ∈ [0,2]`, the analyzer may fail to prove `list.get(0).value == 0`, even though that holds in the example above when there are no later updates. Proving it requires additional information about **allocation order, element indices**, or relationships between elements and loop iterations.

### 6.1. Merging So the Algorithm Terminates

The clear benefit of this approach: for a loop with an unknown iteration count, the analyzer still uses a finite number of abstract representatives bounded by the number of sites in the program. Instead of creating infinitely many `o0, o1, o2, ...` in the model, the tool updates `H_S5`.

The number of elements in the abstract heap therefore does not scale directly with loop trip counts. **In exchange**, properties that vary per instance can be merged together.

### 6.2. Do Not Confuse Allocation Sites with Usage Sites

In `makeBoxes`, one site in a loop creates many instances. Conversely, one instance can be used through multiple references:

```java
Box a = new Box(4);
Box b = a;            // Two variables pointing to the same instance.
b.value = 9;
System.out.println(a.value); // 9
```

This is **true aliasing**, not merging. If an analysis tries to separate `a` and `b` into two objects merely because they are two variable names, it will be **unsound**. Memory analysis must both recognize when **two access paths can target the same region** and avoid conflating distinct instances.

## 7. Allocations via Factories and Interprocedural Calls

Factory calls are a classic situation where two objects are **distinct at runtime** yet analyzed as the same site.

```java
static Box createForUser(int value) {
    return new Box(value);   // S6
}

static void caller() {
    Box userA = createForUser(3);
    Box userB = createForUser(8);
    // Two calls in caller at different sites, both passing through S6.
}
```

An analysis that does not distinguish callers can produce:

```text
Summary(createForUser):
    return -> H_S6
    H_S6.value depends on parameter value

Caller:
    PT(userA) = {H_S6}
    PT(userB) = {H_S6}
```

Summaries help reuse interprocedural analysis work, yet do not preserve the property that **each call creates a fresh instance** without an additional model for freshness, context, or object identity.

### 7.1. Impact When Applying a Summary

Suppose a summary of `createForUser` states "returns object `H_S6`, field `value` receives the argument." When applied twice with `3` and `8`, if `H_S6` is a multi-instance summary object, field updates must be conservative. The result may contain both `3` and `8`.

A stronger summary can express:

```text
returns fresh object
returned.value = input value
returned object does not alias previously reachable heap
```

If the engine supports **freshness** and instantiates per call site, it can preserve the needed distinction. However, one must verify that the factory truly allocates anew; a method named `create` might still return a cached object or singleton.

### 7.2. Potential Loss of Security Information

Example with a field holding data:

```java
final class Message {
    String body;

    Message(String body) {
        this.body = body;
    }
}

static Message wrap(String body) {
    return new Message(body); // S7
}

static void process(String external) {
    Message safe = wrap("constant");
    Message untrusted = wrap(external);

    consumeForReview(safe.body);
    // untrusted.body is not passed to consumeForReview here.
}
```

Suppose `external` is untrusted data, and `consumeForReview` is a **sink tracked by a security rule**. At runtime, `safe.body` is the constant string `"constant"`, independent of `untrusted.body`.

If an analyzer merges both `Message` instances into `H_S7`, and then marks `H_S7.body` as `TAINTED` due to the second call, it may report `consumeForReview(safe.body)` receives untrusted data. That may be a **false positive due to heap conflation**.

Yet one cannot fix it by arbitrarily clearing `H_S7.body`'s taint label: doing so could miss **a case that genuinely reads the untrusted object elsewhere**. The solution is to increase instance-distinction precision or prove independence from the taint flow.

## 8. Ways to Reduce Lost Information

No single technique suffices for all Java code. The precision axes below can be combined, at varying costs.

### 8.1. Context Sensitivity and Object Sensitivity

A **context-insensitive** analysis usually merges a method's state across calls from different callers. A **context-sensitive** analysis can distinguish:

```text
(call site A, allocation S6) -> H_A_S6
(call site B, allocation S6) -> H_B_S6
```

When two calls to `createForUser` come from two different call sites, a context-aware model can separate the two representatives. However, the same call site can still execute multiple times inside a loop; adding call context alone **does not automatically separate every instance**.

For object-oriented code, **object-sensitive analysis** uses context from the receiver / receiver allocation chain to distinguish calls to the same code on different receiver objects. It can improve both call-graph and heap precision, though it does not completely eliminate merging.

### 8.2. Recency Abstraction: Most Recent Object vs. Older Objects

One approach splits a site into:

- **Recent object:** represents the **most recently allocated** object from that site under conditions permitted by the model.
- **Summary object:** represents **previously allocated objects**.

```text
S8:
    R_S8 -> most recent instance
    O_S8 -> older instances

new at S8:
    move previous recent object into the old/summary set
    new recent represents the allocation that just occurred
```

If there is proof that `R_S8` represents exact one instance and references to recent are updated consistently, the analysis can **strong-update** fields of recent. Older objects in the summary still normally require weak updates.

Recency is useful for loops that create, initialize, and use a new object, yet becomes harder when recent **escapes**, or when there are multiple branches, aliases, recursive calls, or concurrency. One must not aggressively treat every recent node as a singleton when those assumptions are not guaranteed.

### 8.3. Field Sensitivity

A **field-sensitive** analysis keeps separate information for each field:

```text
H_S9.id      -> ...
H_S9.status  -> ...
H_S9.token   -> ...
```

A **field-insensitive** analysis may merge information across multiple fields of the same object, causing even greater precision loss. However, **field sensitivity does not separate two instances from the same site**: `H_S9.status` can still merge the `status` state of multiple distinct objects.

Similar strategies appear for **array sensitivity / index sensitivity**: separating array elements by index or merging all elements into one region. These strategies are partially orthogonal to allocation-site abstraction.

### 8.4. Flow Sensitivity

A **flow-sensitive** analysis respects statement order and maintains states before and after each CFG point. It knows **when** updates occur. A **flow-insensitive** analysis typically merges effects across the whole method or analysis scope, thus losing assignment-order information.

Yet flow sensitivity alone **is not enough** to separate `o1` and `o2` if both were already merged into `H_S1`. One can have a very flow-sensitive analysis that still must weak-update at a summary object.

### 8.5. Escape and Uniqueness Information

If an analysis proves an object **has not escaped**, has no external aliases, and is allocated only once along the path considered, **unique/singleton** information can be used to update more accurately. Conversely, an object stored in a static field, shared collection, returned to a caller, or passed to an unknown call can escape, complicating identity tracking.

| Technique | Added distinction | Common limitation |
| --- | --- | --- |
| Basic allocation-site | Different `new` sites | Merges multiple runs of the same site |
| Context-sensitive | Some distinct call sites | Multiple calls in the same context still merge |
| Object-sensitive | Context by receiver | Depends on receiver/heap precision |
| Recency | Most recent instance vs. old set | Complex under escape, branches, and concurrency |
| Field-sensitive | Different fields | Does not automatically separate instances |
| Flow-sensitive | Order of effects | Does not fully solve site merging |
| Uniqueness/escape analysis | Unique or non-escaping objects | Requires sufficiently strong alias and lifetime proofs |

Increasing precision means increasing representatives, tracked relations, storage cost, and sometimes fixed-point iteration cost. Hence analyzers usually choose a **level sufficient for the class of warnings targeted**.

## 9. Two Kinds of Lost Information to Distinguish

"Lost information" is not just merged field values. There are at least two important categories:

### 9.1. Loss of Identity and Distinctness

```java
Box a = fresh(1);
Box b = fresh(2);
```

A site-only model cannot preserve the proof that "the two `fresh` calls create **two distinct instances**," even though that is a property of the concrete code. Loss of identity leads to spurious may-aliases, which in turn affects field updates and conclusions about object operations.

### 9.2. Loss of Values and Relationships Between Properties

```java
Box a = fresh(1);
Box b = fresh(2);
int difference = b.value - a.value;
```

At runtime `difference == 1`. If both reads consult `H_S1.value ∈ {1,2}` and the analyzer does not preserve the relationship between each instance and its initialization argument, it may infer `difference` lies in a wider set such as `{-1,0,1}` (under a model combining all possibilities).

This is a **loss of correlation** between two allocation paths and two reads, even though each individual value is retained in a sound set. Adding a stronger relational numeric domain may not solve it if **object identities were merged earlier**.

### 9.3. False Positives and False Negatives

When an analyzer merges **conservatively**, it typically retains extra unrealistic possibilities, leading to false positives. **One should not say site-based merging necessarily misses bugs**: a sound over-approximation still covers real paths within its model.

False negatives can appear if **handling of the merged region is unsound**, such as wrongly using a strong update to discard values of other instances, or missing a real call target or heap effect. Asserting that `H_S1.value == 20` after only one instance is written is overly strong if other instances still hold old values.

## 10. How to Read Memory and Alias Warnings in Java

Suppose a tool reports that `first.value` may be negative, even though the author sees `first` initialized with a positive value. Before suppressing, investigate:

1. **Allocation site:** do `first` and other objects originate from the same `new` statement in a factory or loop?
2. **Points-to:** which allocation sites are in `first`'s representative set? Does it share a representative with another reference?
3. **True or spurious alias:** is there any path where `first == second` actually holds, or is it merely due to site abstraction not distinguishing calls?
4. **Mutated field:** are there any writes or calls changing `value` through another reference?
5. **Update kind:** did the tool have to weak-update because of a summary object, or did it have evidence for a strong update?
6. **Call model:** is the factory modeled as always returning a new object? Does caching or a singleton actually exist?
7. **Path conditions:** are there branches where the object escapes, is shared, is modified by another thread, or gets reassigned?
8. **Execution evidence:** is there a valid input and operation sequence reproducing the issue? If not, which invariant proves the warning spurious?

### 10.1. Distinguishing Model Limits from Real Bugs

| Observation | Possibility | Inspection direction |
| --- | --- | --- |
| Two factory calls at two call sites, each executing `new` | Possibly merged by site-only model | Check freshness and context sensitivity |
| Two variables assigned `b = a` | True aliasing | Check all writes through both names |
| Factory sometimes returns a cached object | Possible real alias despite distinct callers | Read contract/implementation; do not assume fresh |
| Field write after an unmodeled library call | Unknown heap effect | Check library summaries and escape |
| Taint warning from another instance at the same site | Possible false positive from heap conflation | Check object identity, source, and sink |
| Warning disappears when a wrong strong update is used | Possible false negative | Verify singleton/must-alias before trusting the result |

### 10.2. What Can Code Review Do?

Often there is no need to alter valid code just to silence an analyzer. One can:

- Supply reliable contracts for factories, e.g., **returns a fresh object** if the API genuinely guarantees it.
- Avoid obscuring important object independence behind helpers lacking appropriate summaries.
- Choose checkers with points-to/context/heap analyses suited to the bug class sought.
- When a false positive is proved, record a clear justification and suppress in a narrow scope, without disabling the entire rule.
- Run reproducing tests and verify data paths; **absence of warnings is not proof the program is safe**.

## 11. Analyzing from Bytecode and Integrating Tools into Builds/IDEs/CI

At the JVM bytecode level, analysis typically starts from allocation instructions such as `new`, `newarray`, `anewarray`, or `multianewarray`, combined with local slots, the operand stack, and constructor calls. One source statement may produce multiple IR operations; hence an allocation-site identifier is usually tied to a specific instruction or IR node.

Not every runtime object is visible via a `new` instruction right inside the source method under analysis: libraries, reflection, environment-provided objects, strings, boxing, callbacks, or native code may require **abstract heap regions and special summaries**. If the model omits those sources, points-to conclusions can be incomplete.

| Where used | How to choose analysis level | What to watch out for |
| --- | --- | --- |
| **IDE** | Prioritize fast feedback; use local points-to/heap or existing summaries | Warnings may be coarse when factories/aliases span many methods |
| **Build** | Can analyze bytecode or source with full classpath | Verify configured plugins/tasks; complete dependencies help resolve calls |
| **CI** | Allocate higher budget to critical rules, new issues, and interprocedural source–sink paths | Check coverage, model assumptions, timeouts, and false positives |
| **Deep scan** | Increase context sensitivity, heap analysis, and dynamic dispatch precision as needed | Memory, time, and state count increase |

Commands like `mvn verify` or `gradlew check` **do not automatically run every points-to or alias analysis tool**; only plugins/tasks wired into the pipeline execute. And even an analyzer with a heap model does not necessarily use exact allocation-site abstraction: some tools use other abstractions or combine multiple techniques.

## 12. Practice Exercises with Answers

### Exercise 1. Two Factory Calls

```java
static Box fresh(int n) {
    return new Box(n); // S1
}

Box first = fresh(4);
Box second = fresh(9);
```

**Question:** Can `first == second` occur at runtime? What sets might a context-insensitive site-based points-to analysis produce?

**Answer:** Given the body of `fresh` above and normal call completion, the two calls always allocate new objects, so `first != second`. The analysis may yield `PT(first) = PT(second) = {H_S1}`. Sharing the representative does not prove the two references alias at runtime.

### Exercise 2. Two Distinct Sites

```java
Box a = new Box(1); // S2
Box b = new Box(2); // S3
```

**Question:** Must `a` and `b` be merged because both have type `Box`?

**Answer:** No. In an allocation-site analysis, `PT(a) = {H_S2}` and `PT(b) = {H_S3}` can remain distinct; sharing a type is not enough to merge. A purely type-based analysis would be coarser in this case.

### Exercise 3. Weak Update on a Summary Object

Suppose `H_S4.value = {2, 5}`, representing multiple objects. The write `p.value = 8` occurs when `PT(p) = {H_S4}`, without proof that `H_S4` contains only one instance.

**Question:** Can the entire set be replaced with `{8}`? What result does a simple weak update produce?

**Answer:** An automatic strong update is not allowed, because other objects in `H_S4` may still hold `2` or `5`. A simple set-based weak update produces `{2, 5, 8}`; an analyzer may refine this if additional evidence exists.

### Exercise 4. Loop Allocation

```java
List<Box> list = new ArrayList<>();
for (int i = 0; i < 3; i++) {
    list.add(new Box(i));  // S5
}
```

**Question:** How many concrete instances are created at `S5`? How many representatives exist under site-only abstraction?

**Answer:** Three concrete instances, yet one representative `H_S5` in a site-only model. Instance-specific information can be merged, making it harder to infer `list.get(0).value` precisely.

### Exercise 5. True Alias or Spurious Alias?

```java
Box a = new Box(1);
Box b = a;
b.value = 7;
```

**Question:** What is `a.value` after the assignment? Is this a false positive from merging?

**Answer:** `a.value == 7` because `b` is a true alias of `a`. This is not erroneous merging. An analyzer that ignores the write through `b` would miss a real effect.

### Exercise 6. Taint from Another Object

```java
Message safe = wrap("ok");
Message unsafe = wrap(userInput);
consumeForReview(safe.body);
```

Suppose `wrap` always executes `return new Message(...)` at the same site and `userInput` is untrusted data.

**Question:** Why might an analyzer spuriously report `safe.body` as tainted? What information is needed to rule out the warning?

**Answer:** Both instances are merged in `H_wrap`, so taint from `unsafe.body` can spill into shared information about `safe.body`. We need per-call instance distinction or proof of freshness and that `safe` does not alias `unsafe`, while ensuring real data paths continue to be tracked.

### Exercise 7. Is a Strong Update Safe?

An analysis knows only `PT(p) = {H}`, and `H` represents multiple objects created from the same site in a loop.

**Question:** Can `H.field` be strong-updated because the points-to set has only one element?

**Answer:** No. A singleton **abstract points-to set** does not prove there is only **one concrete object**. Strong update additionally requires proof that the write target is a unique/must-target cell and does not summarize other instances.

### Exercise 8. Choosing a Technique to Improve Precision

A factory allocates at the same `new`, is called from two distinct places, and a spurious warning occurs because facts from the two results are merged.

**Question:** Which technique can help? If the factory is called multiple times inside **the same loop**, does the answer change?

**Answer:** **Call-site context-sensitive** analysis can separate the two cases at the two distinct call sites. When the same call site executes repeatedly in a loop, that alone is insufficient; recency abstraction, uniqueness/escape reasoning, or index/path-sensitive analysis may be needed if cost permits.

## 13. Summary

1. **An allocation site is a location in code, not a runtime instance.** One site can create many distinct objects across loops, recursion, or multiple factory calls.
2. **Site-based merging** uses one abstract representative for multiple instances, giving analyzers a finite and scalable heap model.
3. **Shared points-to does not prove must-alias.** Two references can be genuinely distinct even when both point to `H_S1` in the model.
4. **Field values and inter-object relationships can be lost.** Merging facts from separate instances can produce false positives, especially in nullability and taint analysis.
5. **Weak update** is usually necessary when writing to a summary object; **strong update** is valid only with sufficient proof of a unique target region and write semantics.
6. **Context sensitivity, recency, field/flow sensitivity, and uniqueness** improve different kinds of precision, yet increase cost, and no single technique solves all cases automatically.
7. **Real-world Java** includes heaps, aliases, arrays, libraries, bytecode, concurrency, and dynamic dispatch; analysis accuracy depends on how well the model covers relevant behaviors.

**Conclusion:** Merging objects by allocation site is a central trade-off in memory analysis: **simplifying unbounded runtime instances into finitely many representatives**, at the cost of losing identity, field values, and correlations across distinct objects. Understanding where information is lost helps read Java static analysis warnings more carefully, choose ways to raise precision when false positives arise, and avoid overly optimistic abstract updates that miss real bugs in IDEs, builds, and CI.
