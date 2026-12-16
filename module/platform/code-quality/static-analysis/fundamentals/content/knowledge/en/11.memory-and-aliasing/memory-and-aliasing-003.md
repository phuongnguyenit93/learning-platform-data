# Points-To Analysis and Sets of Abstract Objects

In the **Memory and Aliasing** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, a recurring question is: **can two reference variables in Java point to the same object?** This seemingly simple question directly affects how a static analyzer evaluates field writes, array mutations, virtual method calls, resource leaks, and untrusted data flows reaching security APIs.

**Points-to analysis** computes an **approximation of the set of objects that a reference variable or expression may point to**. Because a program can create vast numbers of objects at runtime, analyzers typically group concrete objects into **abstract objects** and track them in an **abstract heap**.

This lesson explains the underlying idea, computations, precision trade-offs, and usage in the Java ecosystem. It connects to the module's broader goal: understanding the principles of static analysis on source code and bytecode, control flow, data flow, abstract interpretation, bug/security detection, warning triage, and recognizing *false positives* before integrating tools into IDEs, builds, and CI.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **reference variable**, **runtime object**, **abstract object**, **points-to set**, and **alias relation**.
2. Interpret `PT(x)`, the *may-alias* relation, and conditions for proving *no-alias*; avoid equating points-to set intersection with definite aliasing.
3. Compute simple points-to sets across `new`, assignments, field reads/writes, and control-flow merge points.
4. Understand how **allocation-site abstraction**, **field sensitivity**, **flow sensitivity**, and **context sensitivity** affect results.
5. Distinguish **strong update** from **weak update** and explain why one abstract object can represent multiple runtime objects.
6. Connect points-to analysis to the call graph, interprocedural analysis, nullness, taint, and security warnings.
7. Read a points-to result in the context of model assumptions and limitations.

## 2. Starting from Java References and Aliasing

Examine this runnable program:

~~~java
public class AliasBasics {
    static final class Box {
        int value;

        Box(int value) {
            this.value = value;
        }
    }

    public static void main(String[] args) {
        Box first = new Box(1);
        Box second = first;
        second.value = 7;

        System.out.println(first.value);    // 7
        System.out.println(first == second); // true

        second = new Box(9);
        System.out.println(first.value);    // 7
        System.out.println(first == second); // false
    }
}
~~~

Initially, `first` holds a reference to the object created at `new Box(1)`. The statement `second = first` copies the **reference value**; both variables point to the same object. Thus `second.value = 7` changes the state of the object observed by `first`. After `second = new Box(9)`, the two variables reference two distinct objects.

**Aliasing** means two reference expressions or locations can point to the **same memory location or object**. In Java, aliasing can exist among local variables, fields, array elements, parameters, and return values.

Diagram immediately after `second = first`:

~~~mermaid
flowchart LR
    A["first"] --> O["Box#1: value = 7"]
    B["second"] --> O
~~~

Diagram after `second = new Box(9)`:

~~~mermaid
flowchart LR
    A["first"] --> O1["Box#1: value = 7"]
    B["second"] --> O2["Box#2: value = 9"]
~~~

**Note:** In Java, `==` on two object references compares **reference identity**, not field content. This differs from `equals` in classes that define value comparison.

### 2.1. Java Passes Arguments by Value

~~~java
static void mutate(Box box) {
    box.value = 10;           // affects the shared object
}

static void rebind(Box box) {
    box = new Box(99);        // only reassigns the local parameter variable
}
~~~

Java is **pass-by-value**, even for reference-type parameters: the method receives a copy of the reference value. Modifying `box.value` can affect the caller; reassigning variable `box` does not change the caller's variable to another object. Points-to analysis models **which heap object they both point to**, without changing pass-by-value rules.

## 3. Concrete Objects and Abstract Objects

An application can create an unbounded number of **dynamic allocations** through loops or method invocations. A finite static analyzer cannot assign a separate identifier to every runtime object across all executions.

Example:

~~~java
static void createMany(int count) {
    for (int i = 0; i < count; i++) {
        StringBuilder builder = new StringBuilder();
        builder.append(i);
    }
}
~~~

The same `new StringBuilder()` expression can execute many times, producing many distinct objects. **Allocation-site abstraction** represents objects created at **a single allocation site in code** with one abstract label, such as `O_builder`.

In other words:

~~~text
Runtime:
    iteration 1: new at site S -> concrete object r1
    iteration 2: new at site S -> concrete object r2
    iteration 3: new at site S -> concrete object r3

Abstract heap:
    site S -> abstract object O_S
    O_S represents {r1, r2, r3, ...}
~~~

The term **"abstract object"** does not mean a Java object inspectable in a debugger. It is an **element in the analysis model** that can represent one or many real objects.

Some analyses use different groupings: by **allocation site + call context**, by class type, by object creation chain (*object sensitivity*), or by more complex heap shape domains. **The set of abstract objects is determined by the analysis strategy**, not a list of actual runtime objects.

### 3.1. Why Can One Abstract Object Cause Confusion?

~~~java
StringBuilder first = null;
StringBuilder last = null;

for (int i = 0; i < 2; i++) {
    StringBuilder current = new StringBuilder(); // same site S
    if (i == 0) {
        first = current;
    }
    last = current;
}
System.out.println(first == last); // false
~~~

Two distinct runtime objects are created at the **same site S** across two loop iterations. In an analysis that does not distinguish individual allocations, `PT(first) = {O_S}` and `PT(last) = {O_S}`. Their intersection is non-empty, yet in this concrete program `first` and `last` **do not alias at the comparison point**.

This is why **a singleton points-to set by abstract site is not enough to prove must-alias** when the site can create multiple runtime objects.

## 4. What Is a Points-To Set?

We commonly denote:

\[
PT(x) \subseteq O
\]

where `O` is the set of **abstract objects**, and `PT(x)` is the set of objects that reference `x` **may** point to within the analysis scope.

Example:

~~~java
class Node { }

static void choose(boolean flag) {
    Node a = new Node(); // site A
    Node b = new Node(); // site B
    Node x;

    if (flag) {
        x = a;
    } else {
        x = b;
    }
    use(x);
}
~~~

Assuming an allocation-site model yields:

~~~text
PT(a) = {O_A}
PT(b) = {O_B}

On the true branch:
    PT(x) = {O_A}
On the false branch:
    PT(x) = {O_B}

After the merge point:
    PT(x) = {O_A, O_B}
~~~

At `use(x)`, without knowing which value `flag` takes, the analyzer keeps **both possibilities**. In **a single execution** of the method, `x` receives only one reference; having two elements in the set does not mean `x` simultaneously points to two objects.

### 4.1. May-Alias, No-Alias, and Must-Alias Relations

Suppose `PT(x)` and `PT(y)` are computed conservatively:

- **No-alias:** if `PT(x) ∩ PT(y) = ∅`, the analyzer can conclude `x` and `y` **do not point to the same non-null heap object** within the sound model.
- **May-alias:** if `PT(x) ∩ PT(y) ≠ ∅`, there is a **possibility under the abstract approximation** that the two expressions alias; this conclusion can over-report because sharing an abstract object label does not imply sharing a runtime object.
- **Must-alias:** requires stronger evidence that in **every runtime state considered at that point**, the two expressions denote **the exact same single object** (or same memory location under the lvalue definition in use). It cannot be inferred solely from non-empty intersection, or even from two singleton sets under allocation-site abstraction.

Illustrative table:

| Points-to sets | Generally sound conclusion | What **cannot** be automatically concluded |
|---|---|---|
| `PT(x)={O_A}`, `PT(y)={O_B}`, `A≠B` | Do not alias the same heap object | No inference about value equality of the two objects |
| `PT(x)={O_A}`, `PT(y)={O_A,O_B}` | May alias | Definitely alias |
| `PT(x)=PT(y)={O_S}` | May alias | Definitely alias if `O_S` represents multiple real objects |
| `PT(x)={O_A,O_B}`, `PT(y)={O_B,O_C}` | May alias via `O_B` | The two variables can point to all elements simultaneously |
| `PT(x)=∅` | No modeled heap target | `x` is definitely `null` |

**Important note regarding `null`:** `null` **is not a heap object**. An analyzer can track nullness separately: for example, `PT(x)={O_A}` yet `x` still **may be null** on another path. An empty set can also result from unreachable code or uninitialized analysis knowledge, depending on how `⊥`/"unknown" is interpreted; an empty set must not automatically be equated with `null`.

## 5. Abstract Heap and Fields

The set `PT(x)` describes **which objects a variable points to**. To know where `x.next` points, the analyzer needs to model the **fields of abstract objects**.

Let:

\[
HEAP(o, f) = \text{set of targets possibly stored in field } f \text{ of } o
\]

Here `o` is an abstract object and `f` is the semantically resolved field name/identifier.

Example:

~~~java
class Node {
    Node next;
}

static void link() {
    Node root = new Node();  // site R
    Node child = new Node(); // site C
    root.next = child;
    Node copy = root.next;
    use(copy);
}
~~~

A simple model:

~~~text
PT(root)  = {O_R}
PT(child) = {O_C}
HEAP(O_R, next) = {O_C}
PT(copy)  = {O_C}
~~~

Diagram:

~~~mermaid
flowchart LR
    R["root"] --> OR["O_R"]
    OR -->|next| OC["O_C"]
    C["child"] --> OC
    P["copy"] --> OC
~~~

If objects have multiple fields, the model tracks individual fields or merges them, depending on **field sensitivity**.

### 5.1. Field Sensitivity and Field Insensitivity

- **Field-sensitive:** distinguishes `obj.left` and `obj.right`; data through `left` does not automatically flow to `right`.
- **Field-insensitive:** merges several or all fields of an object; faster and simpler, but prone to giving unrelated fields the same target sets.

~~~java
class Pair {
    Object left;
    Object right;
}

Pair pair = new Pair();
pair.left = new StringBuilder();
pair.right = new Object();
~~~

If the analysis is **field-insensitive**, it may merge the targets of `left` and `right` into one "shared field," causing alias or taint warnings to become overly broad. Field sensitivity keeps the two sets separate, though precision still depends on abstract objects and path conditions.

### 5.2. Array Elements

~~~java
Object[] items = new Object[2];
items[0] = new StringBuilder();
items[1] = new Object();
~~~

An analysis may:

1. Merge all elements of an array into one **array-element abstraction**: simple, but easily confuses `items[0]` and `items[1]`.
2. Distinguish elements at known constant indices: more accurate, but higher cost.
3. Combine interval/index analysis to determine the set of indices that may be accessed.

The points-to set of `items` describes the **array object**; data at `items[i]` requires an additional model of **element contents**. These two levels must not be conflated.

## 6. Basic Points-To Propagation Rules

We can start with a **flow-insensitive, inclusion-based** analysis (simple Andersen-style). All constraints are solved simultaneously over the analyzed method/program. Assume the following statements have appropriate reference types:

| Statement | Simple points-to constraint |
|---|---|
| `x = new T();` at site S | `O_S ∈ PT(x)` |
| `x = y;` | `PT(y) ⊆ PT(x)` |
| `x = y.f;` | For each `o∈PT(y)`: `HEAP(o,f) ⊆ PT(x)` |
| `x.f = y;` | For each `o∈PT(x)`: `PT(y) ⊆ HEAP(o,f)` |
| `x = (T)y;` | Typically filters `PT(y)` by runtime types compatible with `T` |
| `x = factory();` | Requires return/summary/call-target information for `factory` |

Example:

~~~java
class Box {
    Box child;
}

Box a = new Box(); // site A
Box b = new Box(); // site B
Box alias = a;
alias.child = b;
Box result = a.child;
~~~

In the model above:

~~~text
PT(a)      = {O_A}
PT(b)      = {O_B}
PT(alias)  ⊇ PT(a) = {O_A}

HEAP(O_A, child) ⊇ PT(b) = {O_B}
PT(result) ⊇ HEAP(O_A, child) = {O_B}
~~~

Constraints are solved until no set changes further. The `⊆` sign denotes an **inclusion constraint**, because the tool may discover additional targets from other statements or methods.

**Must distinguish:** in this flow-insensitive approach, `x = y` **adds a constraint** rather than deleting `x`'s previous targets. It does not express the exact reference value after each statement. To state "after `x = y`, variable `x` points only to `PT(y)` on this path," one must use a **flow-sensitive** analysis with appropriate update semantics.

## 7. Runnable Java Example: Minimal Points-To Solver

The following program simulates a set of `alloc`, `copy`, `store-field`, and `load-field` constraints using fixed-point iteration. It **does not parse or compile** input Java code; operations are supplied manually to focus on the principle.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

public class TinyPointsTo {
    static final class Op {
        final String kind;
        final String left;
        final String right;
        final String field;

        Op(String kind, String left, String right, String field) {
            this.kind = kind;
            this.left = left;
            this.right = right;
            this.field = field;
        }
    }

    private final Map<String, Set<String>> pointsTo = new HashMap<>();
    private final Map<String, Set<String>> heap = new HashMap<>();
    private final List<Op> operations = new ArrayList<>();

    static String location(String object, String field) {
        return object + "." + field;
    }

    void alloc(String target, String site) {
        operations.add(new Op("alloc", target, site, null));
    }

    void copy(String target, String source) {
        operations.add(new Op("copy", target, source, null));
    }

    void store(String owner, String field, String source) {
        operations.add(new Op("store", owner, source, field));
    }

    void load(String target, String owner, String field) {
        operations.add(new Op("load", target, owner, field));
    }

    Set<String> read(Map<String, Set<String>> map, String key) {
        return map.getOrDefault(key, Set.of());
    }

    boolean addAll(Map<String, Set<String>> map,
                   String key, Set<String> values) {
        return map.computeIfAbsent(key, k -> new HashSet<>())
                  .addAll(values);
    }

    void solve() {
        boolean changed;
        do {
            changed = false;

            for (Op op : operations) {
                switch (op.kind) {
                    case "alloc":
                        changed |= addAll(
                            pointsTo, op.left, Set.of(op.right));
                        break;

                    case "copy":
                        changed |= addAll(
                            pointsTo, op.left,
                            read(pointsTo, op.right));
                        break;

                    case "store":
                        for (String owner : read(pointsTo, op.left)) {
                            changed |= addAll(
                                heap,
                                location(owner, op.field),
                                read(pointsTo, op.right));
                        }
                        break;

                    case "load":
                        for (String owner : read(pointsTo, op.right)) {
                            changed |= addAll(
                                pointsTo,
                                op.left,
                                read(heap, location(owner, op.field)));
                        }
                        break;

                    default:
                        throw new IllegalStateException(op.kind);
                }
            }
        } while (changed);
    }

    void show(String variable) {
        System.out.println(variable + " -> "
            + new TreeSet<>(read(pointsTo, variable)));
    }

    public static void main(String[] args) {
        TinyPointsTo analysis = new TinyPointsTo();

        analysis.alloc("a", "O_A");
        analysis.alloc("b", "O_B");
        analysis.copy("c", "a");
        analysis.copy("d", "a");
        analysis.store("c", "child", "b");
        analysis.load("e", "d", "child");

        analysis.solve();
        analysis.show("a");
        analysis.show("b");
        analysis.show("c");
        analysis.show("d");
        analysis.show("e");
    }
}
~~~

Compile and run with **JDK 11+**:

~~~bash
javac TinyPointsTo.java
java TinyPointsTo
~~~

Expected output:

~~~text
a -> [O_A]
b -> [O_B]
c -> [O_A]
d -> [O_A]
e -> [O_B]
~~~

**Interpretation:** Both `c` and `d` can point to `O_A`; writing `c.child = b` causes `HEAP(O_A,child)` to contain `O_B`. Then `e = d.child` retrieves `O_B`.

Limitations of the example:

- **Flow-insensitive:** does not track assignment timing, statement order, branches, or exception paths.
- **Field-sensitive by field name**, but does not distinguish contexts and does not handle arrays.
- **Monotone may-analysis:** only adds elements to sets; has no removal and does not infer must-alias.
- **Does not model `null`, types, casts, class hierarchy, or dispatch**.
- For a finite graph with finitely many variables/sites/fields and monotone element addition, the solver reaches a fixed point; this is an illustration, not a production points-to engine.

The code helps observe the constraint-solving mechanism. In real applications, tools must also lower AST/bytecode into constraints and handle methods/libraries.

## 8. Flow Sensitivity: How Does Statement Order Matter?

A **flow-insensitive** analysis views constraints across the entire analyzed region without distinguishing "before/after" each statement. Thus:

~~~java
Box a = new Box(); // O_A
Box b = new Box(); // O_B
Box x = a;
x = b;
use(x);
~~~

A flow-insensitive analysis may yield `PT(x) = {O_A,O_B}`. Meanwhile, **right at the call `use(x)` in this sequential snippet**, a flow-sensitive analysis can infer `PT(x) = {O_B}`, because `x = b` replaced the old value.

### 8.1. At CFG Merge Points

~~~java
Box x;
if (flag) {
    x = new Box(); // O_A
} else {
    x = new Box(); // O_B
}
use(x);
~~~

Even a flow-sensitive analysis must **join** the two states after `if/else`:

\[
PT_{\mathrm{after}}(x)
=
PT_{\mathrm{true}}(x)\cup PT_{\mathrm{false}}(x)
=
\{O_A,O_B\}
\]

A set with two sites here is reasonable because which branch executed is unknown. **Flow-sensitive does not mean path-sensitive**: preserving correlation between `flag` and `x` at later conditions requires additional path information.

### 8.2. Strong Update on Local Variables

When `x` is a local reference variable, `x = b` updates **variable slot `x`** at the point under consideration. In a flow-sensitive model, we can use:

~~~text
PT_after(x) = PT_before(b)
~~~

This is a **strong update** on a local variable location (replacing the old state). It says nothing directly about fields on the heap. Fields can be aliased in more complex ways, since they belong to objects that can be referenced by multiple variables.

## 9. Strong Update and Weak Update on the Heap

Examine:

~~~java
class Holder {
    Object payload;
}

static void update(Holder target, Object value) {
    target.payload = value;
}
~~~

At `target.payload = value`, we want to update the abstract heap for field `payload`. There are two situations:

**Strong update:** there is sufficient evidence that the write affects **a single abstract memory location representing exact one single concrete location across all considered states**; the old field value can then be replaced:

~~~text
HEAP_after(O, payload) = PT(value)
~~~

**Weak update:** if `target` may point to multiple objects, or an abstract object represents multiple real objects, the statement modifies only **one real object** per execution. Erasing all old field values of the abstract object could drop values still present in other objects. Thus the union must be retained:

~~~text
HEAP_after(O, payload)
    = HEAP_before(O, payload) ∪ PT(value)
~~~

### 9.1. Example Requiring Weak Update

~~~java
class Cell {
    String value;
}

static void updateOne(Cell[] cells) {
    for (int i = 0; i < cells.length; i++) {
        Cell c = new Cell();  // same allocation site S
        c.value = "old";
        cells[i] = c;
    }

    cells[0].value = "new";
    System.out.println(cells[1].value);
}
~~~

If `cells.length` is at least 2 and two distinct elements were created via `new` in the loop, the first object is written `"new"`, while the second object still has `"old"`.

An allocation-site model may merge multiple `Cell` objects into `O_S`. If it **strong-updates** `HEAP(O_S,value) = {"new"}`, the analyzer will **lose `"old"`** on the remaining objects. With a weak update, the set must keep both `"old"` and `"new"`.

**A set `PT(cells[0]) = {O_S}` is a singleton abstract object, but does not prove there is only one runtime object at site S.** Therefore, it does not automatically grant permission for a strong update.

### 9.2. When Can a Strong Update Be Valid?

An analyzer can perform a strong update if it proves sufficient conditions, such as:

- The object belongs to a **singleton abstract location** that genuinely represents **one** concrete location at the point of analysis;
- The write location is uniquely identified across all feasible states;
- There is no heap summary or unresolved aliasing situation where deleting old values breaks soundness;
- Execution semantics and the concurrency model (if any) allow assuming that state is not affected by unmodeled interference.

Different analyzers apply different conditions. With allocation-site heap abstraction, **weak updates are more frequently required** than for local variables.

### 9.3. Field Writes and Taint

If a field holds validated safe data, yet another alias writes untrusted data into the field, ignoring aliasing causes a **false negative** in security analysis. Conversely, a weak update on an abstract site representing many objects can retain "phantom" taint, causing a **false positive**. This is a trade-off to understand when reading warnings.

## 10. Context Sensitivity and Object Sensitivity

A method can be called many times from many locations or on many receiver objects. Without distinguishing contexts, an analysis can merge completely unrelated objects.

~~~java
static class Box {
    Object payload;
}

static Box makeBox(Object input) {
    Box box = new Box();  // same allocation site M
    box.payload = input;
    return box;
}

static void demo() {
    Box first = makeBox("clean");
    Box second = makeBox(new Object());
}
~~~

With **context-insensitive** allocation-site abstraction, both `first` and `second` may point to `O_M`, even though the two calls create two distinct runtime objects. If the `payload` field is merged, the two data flows can also be mixed.

### 10.1. Distinguishing Precision Axes

| Property | Question | Example |
|---|---|---|
| **Flow-sensitive** | Does it distinguish state before/after each statement? | `x=a; x=b` points to `b` at the end |
| **Context-sensitive** | Does it distinguish different calls to the same method? | `makeBox` from site 1 and site 2 |
| **Object-sensitive** | Is context specialized by receiver/object? | Calls of the same method on different receivers |
| **Field-sensitive** | Does it separate an object's fields? | `obj.left` differs from `obj.right` |
| **Array-sensitive** | Does it distinguish array elements? | `items[0]` and `items[1]` |
| **Path-sensitive** | Does it retain correlated branch conditions? | `if(flag) x=a; else x=b` followed by checking `flag` again |
| **Heap-sensitive** | By what characteristics does the abstract heap distinguish objects? | Allocation site, context, type, or allocation region |

An analysis can be flow-insensitive yet context-sensitive; or flow-sensitive and field-sensitive yet context-insensitive. There is no single "accurate" flag.

### 10.2. Trade-Offs When Increasing Context

Distinguishing contexts reduces erroneous merging of allocations, returns, and field effects. However, the number of contexts can grow sharply with long call chains, recursion, and numerous classes/receivers; analyzers usually cap context depth, reuse summaries, or select a **context suited** to the query.

**Context sensitivity does not automatically eliminate all false positives.** If multiple objects are created in a loop at the same allocation site and in the same context, they may still be merged.

## 11. Fixed Points and Constraint Propagation Algorithms

Points-to analysis often needs to solve a system of mutually dependent constraints:

~~~java
Node x = new Node();
Node y = x;
Node z = y;
~~~

`PT(x)` propagates to `PT(y)`, and then to `PT(z)`. In large programs, relations may contain cycles:

~~~java
Node a = new Node();
Node b = new Node();
a.next = b;
b.next = a;
~~~

The constraint system can be solved using a **worklist** algorithm:

1. Initialize the `PT` set for each variable and the target set for each abstract field.
2. Add targets from identified allocation statements.
3. Whenever `PT(x)` or `HEAP(o,f)` grows, update dependent constraints.
4. Repeat until no new elements are added: reaching a **fixed point**.
5. Use the results for alias queries, heap reads, call graphs, or downstream analyses.

With a **finite set of variables, sites, and fields** and rules that only union targets (monotone), the growing chain has only finitely many additions before stabilizing. Many large-scale points-to analyses optimize via worklists, inclusion graphs, indexing, BDDs, or specialized data structures; they do not necessarily require widening like infinite numeric domains.

**A model's fixed point does not mean a perfect model.** It indicates the constraints have stabilized, not that the points-to results match the exact runtime objects on every execution.

## 12. Points-To and Virtual Method Calls

Points-to plays a vital role in constructing the **call graph** for Java.

~~~java
interface Processor {
    void process();
}

class FastProcessor implements Processor {
    public void process() {
        System.out.println("fast");
    }
}

class SafeProcessor implements Processor {
    public void process() {
        System.out.println("safe");
    }
}

class Runner {
    static void run(boolean safeMode) {
        Processor p;
        if (safeMode) {
            p = new SafeProcessor();
        } else {
            p = new FastProcessor();
        }
        p.process();
    }
}
~~~

At the call `p.process()`:

- The **static type** of `p` is `Processor`; the compiler knows the interface method signature.
- The **runtime type** of the receiver can be `SafeProcessor` or `FastProcessor`.
- A points-to analysis can yield `PT(p)={O_SafeProcessor,O_FastProcessor}`.
- The call graph can add edges from the call site to **both implementations** of `process()`.

~~~mermaid
flowchart TD
    C["Call site: p.process()"] --> P{"PT(p)?"}
    P -->|O_Safe| S["SafeProcessor.process()"]
    P -->|O_Fast| F["FastProcessor.process()"]
~~~

Using **Class Hierarchy Analysis (CHA)** without precise points-to information may force the analyzer to consider many more valid subclasses. **Rapid Type Analysis (RTA)**, points-to-based call graphs, and other techniques use varying levels of information to narrow call targets.

### 12.1. Interprocedural Consequences

The dependency is bidirectional:

- Points-to helps determine the **callees** of a dynamic call.
- Callee summaries/side effects modify the **heap and points-to** in the caller.
- New results may uncover additional call targets, requiring recomputation of summaries or constraints.

Consequently, some analyzers construct the call graph and points-to sets **simultaneously to a fixed point**, rather than computing one once and assuming it never changes.

### 12.2. No Single Guaranteed Runtime Target

If `PT(p)` contains two receiver types, that does not mean both methods run in **a single** invocation of `p.process()`. A conservative call graph records **possible targets**; the actual path depends on the value of `safeMode` and other conditions.

## 13. Passing References Through Calls and Method Summaries

Consider:

~~~java
class Holder {
    Object value;
}

static void assign(Holder target, Object input) {
    target.value = input;
}

static Object read(Holder target) {
    return target.value;
}

static void execute() {
    Holder original = new Holder();
    Holder alias = original;
    Object payload = new Object();

    assign(alias, payload);
    Object result = read(original);
    use(result);
}
~~~

An **intraprocedural** analysis of `execute` alone, without knowing the effects of `assign`/`read`, can hardly conclude that `result` relates to `payload`. **Interprocedural** analysis needs to map:

~~~text
Caller actual alias    -> assign formal target
Caller actual payload  -> assign formal input
assign writes target.value
Caller actual original -> read formal target
read returns target.value
Caller result          <- read return
~~~

Because `alias` and `original` point to the same object, the field write in `assign` is visible through `read(original)`.

A **method summary** can express:

~~~text
assign(target, input):
    mayWrite(HEAP(PT(target), "value"), PT(input))

read(target):
    returnPointsTo ⊇ HEAP(PT(target), "value")
~~~

This is **illustrative** notation, not a standard API. In an implementation, one must distinguish strong/weak updates, null conditions, exceptions, and field types. A summary missing the side effect of `assign` can miss interprocedural data-flow paths.

## 14. Points-To and Security Analysis: Sources, Heap, Sinks

One reason points-to is crucial is **taint analysis**: tracking untrusted data across variables, fields, arrays, and calls to sensitive APIs.

Suppose parameter `untrustedName` is supplied by the caller from an untrusted source:

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;

class RequestBox {
    String name;
}

class Repository {
    static void saveName(RequestBox request, String name) {
        request.name = name;
    }

    static void query(Connection connection, RequestBox request)
            throws SQLException {
        String sql =
            "SELECT id FROM users WHERE name = '" + request.name + "'";

        try (Statement statement = connection.createStatement()) {
            try (var rows = statement.executeQuery(sql)) {
                while (rows.next()) {
                    System.out.println(rows.getLong(1));
                }
            }
        }
    }
}

class Controller {
    static void handle(Connection db, String untrustedName)
            throws SQLException {
        RequestBox original = new RequestBox();
        RequestBox alias = original;

        Repository.saveName(alias, untrustedName);
        Repository.query(db, original);
    }
}
~~~

### 14.1. Data Path Passing Through an Alias

~~~mermaid
flowchart TD
    S["Source: untrustedName"] --> A["saveName(alias, untrustedName)"]
    A --> H["HEAP(O_RequestBox, name) = tainted"]
    H --> B["query(db, original)"]
    B --> Q["sql = constant + original.name"]
    Q --> K["Sink: Statement.executeQuery(sql)"]
~~~

The analyzer needs to verify:

1. **Data source:** `untrustedName` genuinely receives untrusted data; **variable name** alone does not prove a taint source.
2. **Parameter aliasing:** `alias` and `original` can point to the same `RequestBox`.
3. **Interprocedural side effect:** `saveName` writes `request.name`; this is a **heap write**, not a return value.
4. **Field read:** `query` reads `original.name`, which may retrieve the data written through the alias.
5. **Propagation through string concatenation:** the value enters the SQL string.
6. **Sink API:** `java.sql.Statement.executeQuery(String)` receives the concatenated SQL query.
7. **Execution conditions:** is the path through the call sites and sink feasible under the CFG/call graph?

If points-to misses the aliasing relationship, the tool may **miss SQL injection (false negative)**. If distinct objects are merged into one abstract site, the tool may report taint even when clean and dirty data live in separate runtime objects (**false positive**).

### 14.2. Proper Fix

The way to prevent SQL injection risk in a value position is to use **`PreparedStatement`**, `?` placeholders, and parameter binding:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

class SafeRepository {
    static void query(Connection db, RequestBox request)
            throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";

        try (PreparedStatement ps = db.prepareStatement(sql)) {
            ps.setString(1, request.name);
            try (var rows = ps.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getLong(1));
                }
            }
        }
    }
}
~~~

Parameter binding passes the value as **SQL data**, rather than concatenating it into SQL syntax. `?` placeholders cannot be used arbitrarily to substitute table or column names; for structurally dynamic SQL, an allowlist of identifiers or query redesign is required.

**Points-to does not detect SQL injection by itself.** It supplies alias/heap information to other data-flow and semantic analyses. Concluding a vulnerability still requires sources, sinks, taint propagation, sanitizer models, and feasible execution paths.

## 15. Other Rules Supported by Points-To

### 15.1. Resource Leaks

~~~java
InputStream stream = openStream();
InputStream alias = stream;
closeIfNeeded(alias);
~~~

To know whether a resource is closed, the tool needs to understand that `stream` and `alias` can refer to the same resource. It also needs a **summary of `closeIfNeeded`**, exception-path analysis, resource ownership, and open/closed state. Points-to alone does not prove a resource is closed on every path.

### 15.2. Collection and Iterator Mutations

~~~java
List<String> a = new ArrayList<>();
List<String> b = a;
b.add("x");
System.out.println(a.size()); // 1
~~~

If an analysis tracks collection state changes without recognizing that `a` and `b` alias, size inference can be wrong. Conversely, two distinct lists must not be overly merged if a rule needs to know which collection was mutated.

### 15.3. Nullness and Dereference

~~~java
Holder h = getHolder();
h.value.toString();
~~~

The points-to set of `h` helps determine **which objects** may be accessed. However, detecting `NullPointerException` also requires checking:

- Can `h` be `null`?
- Can `h.value` be `null`?
- Is there already a strong enough guard on the current control-flow path?
- Could an alias write `null` into `value` between the guard and the call?

**Nullness and points-to complement each other**, yet they are two different kinds of information.

### 15.4. Concurrency and Data Races

If two threads can write to the same field of the **same object**, alias/points-to helps detect **that the object may be shared**. However, concluding a race requires examining **happens-before**, synchronization, atomicity, access ordering, and thread models. Two may-alias variables do not suffice to prove a data race.

## 16. Limitations That Easily Cause False Positives or False Negatives

| Cause | Risk of wrong conclusion | What to examine |
|---|---|---|
| **Allocation-site abstraction merging multiple objects** | Spurious may-alias; weak-update spreads taint | Context/object sensitivity; check sites inside loops |
| **Flow-insensitivity** | Keeps both pre- and post-assignment values | Flow-sensitive analysis where needed |
| **Field-insensitivity** | Mixes `left` and `right` data | Use field sensitivity |
| **Array-insensitivity** | Mixes `[0]` and `[1]` elements | Separate indices when feasible |
| **Not tracking heap writes in callees** | Misses data flowing through aliases | Interprocedural method summaries |
| **Incomplete dynamic dispatch** | Misses callees or adds too many | Types, receiver points-to, call graph |
| **Reflection, JNI, native code, proxies** | Missing side effects or allocation targets | Library, framework, and extension-point models |
| **Missing exact classpath/JDK** | Misresolves field kinds, types, overloads, or APIs | Align with the build |
| **Unmodeled concurrency** | Assumes heap cannot change while another thread writes | Appropriate memory/happens-before model |
| **Confusing `PT=∅` with `null`** | Misses or falsely reports NullPointerException | Track nullness separately; understand bottom/unknown meaning |
| **Strong update when abstract object is non-unique** | Loses values that may exist; false negative | Check uniqueness conditions and use weak updates when needed |

### 16.1. Soundness vs. Precision

A **sound may-points-to** analysis aims to cover **all actual runtime objects that may be referenced** (within its stated scope and assumptions). Abstract sets are permitted to be larger than strictly necessary, which can produce *false positives*. However, dropping targets merely because they look uncommon, without proof, leads to *false negatives* and loss of soundness.

Higher precision generally requires more time, memory, and program information. Therefore, points-to analysis results should be read **together with configuration and assumptions**.

## 17. Reading a Warning with an Alias Path

Suppose an analyzer emits an illustrative warning:

~~~text
POTENTIAL_SQL_INJECTION at Repository.query(...)
Source: Controller.handle parameter untrustedName
Trace:
  saveName(alias, untrustedName)
  alias -> O_RequestBox
  original -> O_RequestBox
  write O_RequestBox.name
  read original.name
  concatenate SQL
  Statement.executeQuery(String)
~~~

During triage, ask:

1. **Is the source untrusted?** Does `untrustedName` come from a request/user input or a controlled constant?
2. **Do the two variables really alias in this context?** If `alias = original` precedes the call with no reassignment, that is strong evidence. If they merely share `O_S` from a site inside a loop, it may be a spurious alias.
3. **Is the heap object abstracted too broadly?** Were multiple instances merged into one site?
4. **Does the field write occur before the field read on the same path?** Check the CFG, exceptions, early returns, and assignment timing.
5. **Are strong/weak updates appropriate?** Improperly merging fields can drop or fabricate taint.
6. **Does the call graph have the right callees?** Do overloads, overrides, proxies, or frameworks alter the target?
7. **Are the sink and mitigation valid?** Calling `PreparedStatement.executeQuery()` with parameter binding differs from concatenating strings into `Statement.executeQuery(String)`.
8. **What are the tool's limitations?** Is it flow/context/field/path-sensitive? Do missing dependencies or library models affect it?

For a may-alias warning, express it as **"possible"** unless must-alias or a concrete data path is proved. A warning with a clearly explained alias path is usually easier to review than a generic message like "sensitive data may leak."

## 18. Integrating Points-To into IDEs, Builds, and CI

A Java quality inspection workflow can be deployed in steps:

1. **Choose the concrete question:** taint through fields, resource leaks, dynamic dispatch, or side-effect analysis? Each problem has different points-to requirements.
2. **Define scope and precision budget:** intraprocedural or interprocedural, flow-sensitive or not, how field-sensitive, how much context sensitivity?
3. **Ensure the right environment:** source level, JDK, classpath, bytecode, dependencies, annotation processing, and needed library/reflection models.
4. **Prepare rule test cases:** two variables definitely aliased; two distinct allocation sites; two objects from the same site across a loop; aliasing via parameters; aliasing via fields/arrays; polymorphic call graph.
5. **IDE feedback:** prioritize fast enough analysis. If code is half-typed or missing classpath entries, do not interpret under-approximated points-to sets as proof of no-alias.
6. **Build/CI checks:** run reproducible rulesets, manage time/memory budgets and baselines, and report source locations/witness paths when supported by the tool.
7. **Warning review:** verify aliasing, call paths, API types, and value propagation before fixing bugs or adding narrow suppressions.

Java tools such as **PMD**, **Error Prone**, **SpotBugs**, and security analyzers use AST, bytecode, CFG, data-flow, and heap analysis techniques to varying degrees. **Do not assume they all share the same points-to algorithm or context-sensitivity configuration**; verify the actual capabilities of the version and rules in use.

## 19. Practice Exercises

### Exercise 1 — Aliasing at Different Points in Time

~~~java
Box a = new Box();
Box b = a;
Box c = new Box();

b = c;
use(a, b, c);
~~~

**Question:** Right at `use`, which pairs of variables definitely alias in this sequential flow? What set `PT(b)` might a flow-insensitive analysis yield?

### Exercise 2 — Two Objects at the Same Allocation Site

~~~java
Box first = null;
Box second = null;

for (int i = 0; i < 2; i++) {
    Box x = new Box(); // S
    if (i == 0) first = x;
    if (i == 1) second = x;
}
~~~

**Question:** Does `PT(first) = PT(second) = {O_S}` prove `first == second`? Why?

### Exercise 3 — Computing Field Points-To

~~~java
Node a = new Node(); // A
Node b = new Node(); // B
Node c = a;
c.next = b;
Node d = a.next;
~~~

**Question:** Compute `PT(c)`, `HEAP(O_A,next)`, and `PT(d)` in a simple field-sensitive model.

### Exercise 4 — Strong/Weak Update

An abstract object `O_S` represents multiple `Cell` objects created at the same site S in a loop. Initially `HEAP(O_S,value)={"old"}`. A statement writes field `value="new"` of **one** runtime object represented by `O_S`.

**Question:** After the write, should a strong update or a weak update be used? What is the resulting set?

### Exercise 5 — Virtual Method Call Targets

~~~java
interface Job { void run(); }
class EmailJob implements Job { public void run() {} }
class BatchJob implements Job { public void run() {} }

Job j;
if (sendEmail) {
    j = new EmailJob(); // E
} else {
    j = new BatchJob(); // B
}
j.run();
~~~

**Question:** Which targets should points-to and the call graph include at `j.run()`? Are both `run` methods invoked in a single execution?

### Exercise 6 — Taint Through Aliasing

~~~java
class Data { String text; }

static void fill(Data target, String input) {
    target.text = input;
}

static String fetch(Data source) {
    return source.text;
}

Data left = new Data();
Data right = left;
fill(right, requestInput);
String value = fetch(left);
~~~

**Question:** If `requestInput` is tainted, can `value` carry taint? What interprocedural information is needed to prove the propagation path?

### Exercise 7 — Distinguishing Nullness from Points-To

A variable `x` has `PT(x) = {O_A}`, but on another branch it is assigned `null`.

**Question:** Can we conclude `x` is always non-null? What else needs to be modeled?

### Exercise 8 — Flow-Insensitive False Positive

~~~java
Object a = new Object(); // A
Object b = new Object(); // B
Object x = a;
x = b;
check(x == a);
~~~

**Question:** Could a flow-insensitive analysis consider the comparison `x==a` feasible? What can a flow-sensitive analysis conclude in this sequential snippet?

### Suggested Answers

1. At `use`, `b` and `c` reference the same object created at site C; `a` points to the object at site A. A flow-insensitive analysis may retain `PT(b)={O_A,O_C}` because it does not distinguish old and new assignments.
2. **No**. Site S executes twice and creates two distinct runtime objects. `O_S` is an abstract element representing both; intersecting points-to sets leads only to an approximate may-alias.
3. `PT(c)={O_A}`, `HEAP(O_A,next)={O_B}`, `PT(d)={O_B}`.
4. Use a **weak update** so values of other objects sharing the abstract site are not erased. The result is `{"old","new"}`, assuming the domain stores string values at this level.
5. `PT(j)={O_E,O_B}`. The call graph contains targets `EmailJob.run` and `BatchJob.run`. Each execution selects only one receiver object in this snippet.
6. **Yes**, `value` can be tainted. We need actual–formal mapping between the caller and `fill`/`fetch`, points-to proving `left`/`right` share the same object, a model of `Data.text`, and heap write/read summaries.
7. **No**. `null` is not a heap object and may require a separate nullness state; `PT(x)={O_A}` does not rule out `null`.
8. A flow-insensitive analysis may keep `O_A` in `PT(x)` and treat `x==a` as feasible. Given statement order and no other operations, a flow-sensitive analysis can determine `x` points only to `O_B` at `check`, while `a` points to `O_A`, so the comparison is false.

## 20. Key Takeaways

- **Points-to analysis** computes sets of **abstract objects** that a reference may point to; it is a **may-analysis approximation**, not an exact list of runtime objects.
- **Allocation-site abstraction** keeps the analysis finite, but can merge multiple runtime objects created at the same `new` expression.
- **Intersecting points-to sets indicate possible aliasing under the model; they do not prove must-alias**. Disjoint sets can prove no-alias if the model is sound and complete for the objects under consideration.
- **The abstract heap** holds field and array-element information. Writing through one alias can affect data read through another alias.
- **Strong update** is valid only when the written location is proved sufficiently precise and unique; **weak update** keeps old values alongside new ones when an abstract object may represent multiple concrete locations.
- **Flow, context, field, array, and path sensitivity** are independent axes governing precision and cost.
- Points-to supports **call graphs, interprocedural data flow, taint, nullness, and resource analysis**, yet does not replace semantic, control-flow, or library-model analysis.
- When reading Java warnings, examine the **path across variables, abstract objects, fields, call sites, and sinks**, and check whether an abstract object is conflating distinct runtime objects.

**Core question:** "Which objects **may** these references reach together, which **concrete objects is the analyzer merging** into a single abstract object, and how does that merging change write/read facts or warnings?"
