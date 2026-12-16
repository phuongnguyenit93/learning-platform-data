# Object Sensitivity at a Conceptual Level

In the **Analysis Sensitivity** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, we examine an important design choice when analyzing object-oriented programs: **should a method be analyzed once across all receiver objects, or should results be distinguished according to the object that received the call?**

**Object sensitivity** is a form of **interprocedural context sensitivity**. The core idea is: when analyzing a Java instance method call, the tool can use the **receiver object** (the value of `this` inside the callee) or a **history of abstract receiver objects** to define the **analysis context**. As a result, information belonging to different objects does not always have to be mixed into a single method state.

This topic is useful for static analysis of Java source code and bytecode, call graphs, data-flow analysis, points-to analysis, abstract interpretation, detecting `NullPointerException`s, resource leaks, and tracing untrusted data. However, object sensitivity **is not a silver bullet**: effectiveness depends on how abstract objects are defined, heap allocation contexts, and the goal of each rule.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what **context sensitivity** is and why the same Java method can require **multiple analysis contexts**.
2. Distinguish **context-insensitive**, **call-site-sensitive**, and **object-sensitive** analyses using simple examples.
3. Interpret the ideas of **1-object sensitivity**, **2-object sensitivity**, and **depth k**, while recognizing that exact definitions can vary across analyzers.
4. Distinguish **runtime objects**, **allocation-site abstract objects**, and **receiver contexts**.
5. Explain the relationships among object sensitivity, **points-to**, **call graphs**, **method summaries**, **heap/field sensitivity**, and **dynamic dispatch**.
6. Recognize when object sensitivity can reduce *false positives*, when it does not help, and the trade-offs with **time/memory**.
7. Read Java warnings with call paths spanning multiple classes and determine whether a discrepancy stems from **merged contexts**, **merged objects**, **missing library models**, or **infeasible paths**.

## 2. Why Does the Same Method Need Multiple Contexts?

Look at the following Java classes:

~~~java
final class Box {
    private final String text;

    Box(String text) {
        this.text = text;
    }

    String read() {
        return text;
    }
}

class Example {
    void demo(String maybeNull) {
        Box fixedBox = new Box("fixed");   // site A
        Box unknownBox = new Box(maybeNull); // site B

        String fixed = fixedBox.read();
        String unknown = unknownBox.read();

        System.out.println(fixed.length());
        // unknown.length(); // possible NullPointerException
    }
}
~~~

At the two calls `fixedBox.read()` and `unknownBox.read()`:

- The **resolved method declaration** is the same `Box.read()`.
- The **receiver objects** differ: one object created at site A, one object created at site B.
- The **state of field `text`** can differ: object A definitely holds `"fixed"`, whereas object B may hold `null`.
- The return value depends on **the receiver's own field**.

If the tool stores only one shared state for `Box.read()` such as “return may be null” and applies it uniformly to every call, it may falsely warn at `fixed.length()`. An analysis that knows the **receiver object at each call site** can prove `fixed` is non-null.

Yet an important distinction is needed: **seeing a tool analyze this example accurately does not prove it uses object sensitivity**. A context-insensitive analysis **with a field-sensitive heap model, good points-to, and summaries relational in `this`** can also deduce both results accurately. Object sensitivity is **one mechanism** among several to avoid mixing information, not a necessary condition in every scenario.

### 2.1. Analysis Context Differs from Java Object

An actual execution has distinct `fixedBox` and `unknownBox` objects. In static analysis:

- **Runtime object**: a Java instance allocated during a concrete run.
- **Abstract object**: an abstract representation of one or more runtime instances; often named after its **allocation site**.
- **Analysis context**: a label attached by the tool to an **analysis instance of a method**, e.g., “`Box.read` when `this` may point to abstract object A”.

This does not mean the tool generates extra Java methods or clones runtime objects. It simply maintains **multiple analysis states/summaries** for the same method code.

## 3. Context-Insensitive and Object-Sensitive

### 3.1. Context-Insensitive

In a simple model, the tool creates **one** analysis instance for `Box.read()`:

~~~text
method: Box.read
context: single / global

Receivers encountered: O_A, O_B
Merged return fact: NON_NULL ∪ MAYBE_NULL
Coarse result: MAYBE_NULL
~~~

When the shared result is applied without distinguishing receivers, a warning at `fixed.length()` can be a *false positive*. Detailed modeling varies by tool; the snippet above simply illustrates merging **receiver-dependent facts** too early.

### 3.2. Receiver-Based Context Separation (Object-Sensitive)

In a simple 1-object-sensitive view, each analysis instance uses an **abstract receiver label**:

~~~text
(Box.read, receiver = O_A):
    this.text = NON_NULL
    return = NON_NULL

(Box.read, receiver = O_B):
    this.text = MAYBE_NULL
    return = MAYBE_NULL
~~~

When returning to the caller:

~~~text
fixedBox.read()   -> summary/context O_A -> fixed NON_NULL
unknownBox.read() -> summary/context O_B -> unknown MAYBE_NULL
~~~

Diagram:

~~~mermaid
flowchart TD
    A["Caller: fixedBox.read()"] --> C1["Box.read @ O_A"]
    B["Caller: unknownBox.read()"] --> C2["Box.read @ O_B"]
    C1 --> R1["return NON_NULL"]
    C2 --> R2["return MAYBE_NULL"]
~~~

Rather than mixing data from A and B inside the called method, we gain the opportunity to keep important facts separate. **Precision increases when receiver labels genuinely distinguish the objects a rule cares about.**

## 4. Role of `this` and Dynamic Dispatch

In a Java instance method, `this` refers to the receiver object. Example:

~~~java
class Counter {
    private int count;

    Counter(int count) {
        this.count = count;
    }

    int current() {
        return this.count;
    }
}
~~~

In `a.current()`, `a` is the receiver; inside `current()`, `this` refers to the object `a` referenced at the time of the call. An object-sensitive analysis can specialize the state of `this`.

This connects to **virtual call resolution**:

~~~java
interface Handler {
    String handle(String input);
}

final class PassThrough implements Handler {
    public String handle(String input) {
        return input;
    }
}

final class ConstantHandler implements Handler {
    public String handle(String input) {
        return "constant";
    }
}
~~~

If receiver `handler` can point to both `PassThrough` and `ConstantHandler`, the analyzer must consider **possible runtime targets**; static type `Handler` alone does not determine the implementation.

**Points-to analysis** helps approximate the set of abstract receivers. Using possible runtime types, the analyzer can narrow the call graph. After identifying target methods, **object sensitivity** can further separate contexts of each method by receiver.

Three questions must not be conflated:

1. **Which declaration does the call reference?** Overload, type, and symbol resolution at compile time.
2. **Which runtime implementations can execute?** Call graph, points-to, and dynamic dispatch.
3. **Within each implementation, what context information is kept separate?** Object sensitivity or another context-sensitivity strategy.

## 5. Which “Objects” Does Points-To Analysis Provide?

A points-to analysis typically denotes:

\[
PT(x) = \{o_1,o_2,\ldots\}
\]

The set `PT(x)` contains the **abstract objects** that reference expression `x` may point to. Tools often name abstract objects after their **allocation site** (location of `new` in source/bytecode).

~~~java
class Item {
    void touch() { }
}

static void demo(boolean chooseA) {
    Item a = new Item(); // allocation site A
    Item b = new Item(); // allocation site B
    Item selected = chooseA ? a : b;
    selected.touch();
}
~~~

A model distinguishing the two sites can yield:

~~~text
PT(a) = {O_A}
PT(b) = {O_B}
PT(selected) = {O_A, O_B}
~~~

At `selected.touch()`, the analyzer can create contexts `Item.touch @ O_A` and `Item.touch @ O_B`. These are **two analysis possibilities**; in any single run, `selected` holds only **one reference**.

### 5.1. One Abstract Object Can Represent Multiple Instances

~~~java
static void repeat() {
    for (int i = 0; i < 100; i++) {
        Item item = new Item(); // always the same allocation site S
        item.touch();
    }
}
~~~

There may be 100 distinct runtime `Item` objects, yet standard allocation-site abstraction merges them into **one** `O_S`. Therefore, 1-object-sensitive analysis on `O_S` can create only **one context `Item.touch @ O_S`**.

**Core limitation:** object sensitivity cannot separate objects already **merged by the heap model** merely by counting occurrences of the same abstract receiver. Raising precision may require **context-sensitive heap abstraction**, allocation-region analysis, unique-object tracking, or other techniques.

### 5.2. Do Not Infer Must-Alias from the Same Context

Two variables having `PT(x)=PT(y)={O_S}` does not prove they definitely reference **the same runtime object**, because `O_S` can represent multiple distinct instances. Hence, sharing an object-sensitive context does not prove `x == y` always holds.

When reading warnings, distinguish **“two receivers may belong to the same abstract object”** from **“two receivers are definitely the same instance”**.

## 6. The Idea of k-Object Sensitivity

An analyzer can use **one or more levels of receiver-object history** to determine context. Common terminology:

- **1-object-sensitive:** an instance method's context is chosen by the **single current abstract receiver**.
- **2-object-sensitive:** context can also distinguish **one additional level of receiver/context provenance**.
- **k-object-sensitive:** remembers up to `k` elements of the chain associated with the abstract receiver.

Conceptual notation examples:

~~~text
Context-insensitive:
    Worker.process @ []

1-object-sensitive:
    Worker.process @ [O_Worker]

2-object-sensitive:
    Worker.process @ [O_Worker, O_Parent]

k-object-sensitive:
    Worker.process @ [O_0, O_1, ..., O_(k-1)]
~~~

**This is only an intuitive notation**, not a mandatory formula for every implementation. Variants exist for how contexts are constructed, how object allocation contexts are chosen, element ordering, constructor handling, static methods, and depth truncation. In Java points-to research, object sensitivity is often paired with **heap contexts** and **abstract receiver histories**; implementations may distinguish *method context length* from *heap context length*.

### 6.1. Why Can Increasing k Help?

Suppose a program has multiple **Parent** objects, each creating a **Worker** inside its constructor:

~~~java
final class Worker {
    private final String label;

    Worker(String label) {
        this.label = label;
    }

    String read() {
        return label;
    }
}

final class Parent {
    private final Worker worker;

    Parent(String label) {
        this.worker = new Worker(label); // allocation site W
    }

    String fetch() {
        return worker.read();
    }
}

class Example {
    void run(String maybeNull) {
        Parent safe = new Parent("safe");      // site P1
        Parent unknown = new Parent(maybeNull);// site P2

        String a = safe.fetch();
        String b = unknown.fetch();
    }
}
~~~

If the abstract heap **names `Worker` solely by allocation site W** without context, both `Worker` instances created when calling `new Parent(...)` at the two different locations can still merge into `O_W`. Even with 1-object sensitivity on `Worker.read()`, both receivers point to `O_W`, and `label` values can mix.

One solution is **context-sensitive heap abstraction**: representing the `Worker` object with its allocation context, such as:

~~~text
Worker created at W in Parent P1 context -> O_(W,P1)
Worker created at W in Parent P2 context -> O_(W,P2)
~~~

Now the receivers of `Worker.read()` can be separated into two abstract objects, keeping `"safe"` and `maybeNull` apart.

**Do not conclude that only 2-object sensitivity solves this example.** A 1-object-sensitive strategy **combined with an appropriate heap context** can also separate the two `Worker`s. Conversely, increasing method-context depth **without improving heap abstraction** may still leave the same `O_W` and fail to help.

### 6.2. Increasing k Does Not Always Create New Precision

If all call paths originate from the same abstract receiver object or objects already merged at the allocation site, a longer context may simply repeat identical information. Adding context without separating states relevant to the rule only increases cost.

## 7. Call-Site Sensitivity vs. Object Sensitivity

Another common context strategy is **call-site sensitivity** (*call-string sensitivity*): distinguishing contexts by **recent call locations**.

Look at:

~~~java
final class Echo {
    String echo(String text) {
        return text;
    }
}

class Demo {
    void run(String maybeNull) {
        Echo shared = new Echo();
        String a = shared.echo("fixed");  // call site C1
        String b = shared.echo(maybeNull); // call site C2
    }
}
~~~

Both calls use the **same receiver `shared`**. With 1-object sensitivity based on the receiver abstract object, both typically fall into the **same context `Echo.echo @ O_shared`**. Thus, if intraprocedural analysis simply merges parameter states, results can mix `NON_NULL` and `MAYBE_NULL`.

A **1-call-site-sensitive** analysis can create two contexts:

~~~text
Echo.echo @ [C1]
Echo.echo @ [C2]
~~~

In this example, call-site sensitivity directly separates the two calls despite the shared receiver. Object sensitivity **does not automatically resolve two calls on the same instance receiving different arguments**.

However, a **parameterized method summary** like `return == argument` can also keep precise results at both call sites without extra contexts. One should evaluate **the exact mechanism needed** rather than assuming deeper contexts are always better.

### 7.1. Quick Comparison Table

| Characteristic | Context-Insensitive | Call-Site-Sensitive | Object-Sensitive |
|---|---|---|---|
| Context attachment | Does not distinguish caller/receiver | By one or more most recent call sites | By receiver/chain of abstract receivers |
| Two calls **different receivers** to same method | Easily merged | Can separate if call sites differ | Can separate if abstract receivers differ |
| Two calls **same receiver**, different call sites | Easily merged | Can separate | Does not separate at 1-object level |
| Calls across multiple classes/instances | Data easily mixed | Keeps a slice of the call-site chain | Can leverage object ownership/allocation structure |
| Practical precision | Depends on heap, summaries, and data domain | Depends on depth and call paths | Depends on receiver points-to and heap context |
| Cost | Typically lower | Grows with call contexts | Grows with receiver contexts and heap contexts |

**No strategy dominates in all cases.** The choice depends on program style, call graph, libraries/frameworks, target bug classes, and analysis budget.

## 8. Do Not Confuse Object Sensitivity with Other Sensitivity Axes

Multiple sensitivity axes must be clearly distinguished:

| Name | Key Question | Example |
|---|---|---|
| **Object sensitivity** | For which receiver is the same method analyzed separately? | `accountA.read()` vs. `accountB.read()` |
| **Call-site sensitivity** | From which location does the call to the same method originate? | `echo(x)` at site C1/C2 |
| **Flow sensitivity** | Does state differ before vs. after an assignment? | `x = a; x = b; use(x)` |
| **Path sensitivity** | Are correlations between branch conditions preserved? | `if(flag) x=a; ... if(flag) ...` |
| **Field sensitivity** | Are different fields of an object kept separate? | `user.name` vs. `user.email` |
| **Array sensitivity** | Are array elements distinguished by index? | `items[0]` vs. `items[1]` |
| **Heap sensitivity** | Which runtime objects are merged into one abstract object? | Site S, or site S + context P |
| **Type sensitivity** | How does context relate to the receiver object's type? | Separating by receiver type instead of site |
| **Value sensitivity** | Does it specialize by values/arguments? | `parse("123")` vs. `parse(raw)` |

For instance:

~~~java
Box x = new Box("a");
Box y = new Box("b");
Box z = x;
z = y;
use(z);
~~~

**Flow sensitivity** can determine that `z` at `use(z)` was reassigned to `y`. Object sensitivity does not replace tracking **assignment order in the caller**.

With:

~~~java
if (flag) {
    x = first;
} else {
    x = second;
}

if (flag) {
    x.handle();
}
~~~

If the tool merges both paths after the first branch and forgets the correlation with `flag`, it may retain both `first` and `second` at the call inside `flag == true`. Object sensitivity can analyze each receiver separately **once** the call graph includes them, yet does not by itself prove the second receiver is **infeasible on this path**. That belongs to path sensitivity/flow conditions.

## 9. How Does Object Sensitivity Interact with Points-To Analysis?

In object-oriented static analysis, **points-to** determines which abstract objects a receiver belongs to. Object sensitivity can in turn make **points-to more precise** by avoiding merging results across contexts.

This relationship can be cyclic:

~~~mermaid
flowchart TD
    A["Points-to: PT(receiver)"] --> B["Possible dynamic call targets"]
    B --> C["Analyze callee under object context"]
    C --> D["Context-specific return/heap effects"]
    D --> E["Update points-to in caller"]
    E --> A
~~~

Example:

~~~java
final class Bucket {
    Object value;

    Object get() {
        return value;
    }
}
~~~

If the tool has two abstract receivers `O_A` and `O_B` with distinct field values, context-specific summaries of `get()` can separate **return targets** per receiver. Yet if the model already merged `O_A` and `O_B` into a single abstract object, this technique may not suffice.

### 9.1. Context-Specific Method Summaries

An illustrative summary representation:

~~~text
Summary Bucket.get @ O_A:
    returnPointsTo = HEAP(O_A, value)

Summary Bucket.get @ O_B:
    returnPointsTo = HEAP(O_B, value)
~~~

If the summary does not preserve constraints relative to `this` and uses a single return points-to set for all receivers, the result can be overly broad.

A **relational summary**, such as `return = this.value`, applied at each call site can also be precise enough without storing multiple separate summaries. Both strategies have their uses; one should not mechanically equate **summary count** with **result precision**.

### 9.2. Object Sensitivity and Strong/Weak Updates

Object sensitivity can narrow the set of abstract objects affected by a field write:

~~~java
void setValue(String value) {
    this.value = value;
}
~~~

Yet **a separate context does not automatically allow a strong update** on the abstract heap. If an abstract receiver represents multiple runtime objects, writing a field on one object may still require a **weak update** to preserve values that may reside in other objects.

**Sufficient evidence of a unique memory location** is required for a safe strong update. Extra context can help narrow the heap abstraction, but the runtime singleton/strong-update condition remains a separate question.

## 10. Runnable Java Example: When Do Different Receivers Produce Different Results?

The following program lets us observe **runtime behavior**, then use its results to discuss analysis models. It is not a points-to tool, yet clearly illustrates the problem requiring object-sensitive contexts.

~~~java
public class ReceiverContextDemo {
    static final class Profile {
        private final String label;

        Profile(String label) {
            this.label = label;
        }

        String readLabel() {
            return label;
        }

        String echo(String input) {
            return input;
        }
    }

    public static void main(String[] args) {
        Profile safe = new Profile("known");
        Profile unknown = new Profile(null);

        String first = safe.readLabel();
        String second = unknown.readLabel();

        System.out.println("safe.length=" + first.length());
        System.out.println("unknownIsNull=" + (second == null));

        // Same receiver, yet two call sites carry different inputs:
        String a = safe.echo("hello");
        String b = safe.echo(null);

        System.out.println("echoA=" + a);
        System.out.println("echoBIsNull=" + (b == null));
    }
}
~~~

Run with JDK 11+:

~~~bash
javac ReceiverContextDemo.java
java ReceiverContextDemo
~~~

Output:

~~~text
safe.length=5
unknownIsNull=true
echoA=hello
echoBIsNull=true
~~~

### 10.1. Explanation Using Abstract Contexts

If the tool distinguishes the two objects created at **two separate allocation sites**, an object-sensitive model can produce:

~~~text
Profile.readLabel @ O_safe:
    this.label = NON_NULL
    return = NON_NULL

Profile.readLabel @ O_unknown:
    this.label = NULL
    return = NULL
~~~

As for `safe.echo("hello")` and `safe.echo(null)`, **the receiver is the same `O_safe`**. 1-object sensitivity does not by itself distinguish those two calls. To keep the arguments distinct, one can use:

- Relational summary `return == input`;
- Call-site or value-based context (if supported by the tool);
- Sufficiently precise caller analysis when applying the summary at each call.

A **flow- and field-sensitive** tool can also distinguish `safe.label` and `unknown.label` without multiple method contexts. The example only illustrates **an opportunity for precision gain**, not proof that one specific algorithm is mandatory.

## 11. Why Is Object Sensitivity Important for Object-Oriented Java?

In real Java systems, many components are modeled as **instances with their own state**:

- Services and repositories holding dependencies or configuration;
- HTTP/DB clients holding credentials, endpoints, and connection states;
- Parsers and validators holding processing modes;
- Caches holding tenant- or user-partitioned data;
- Builders, streams, iterators, and resource holders storing state in fields;
- Handlers and strategies implementing an interface in different ways.

When the same instance method is called on different receivers, the outcome can depend on **`this`'s fields** or the callee held by the receiver.

~~~java
final class ApiClient {
    private final String endpoint;

    ApiClient(String endpoint) {
        this.endpoint = endpoint;
    }

    String destination() {
        return endpoint;
    }
}
~~~

When multiple `ApiClient`s hold different endpoints, merging `endpoint` values across all receivers can make the analysis see connection paths that do not exist for a specific client. Using appropriate contexts and heap abstractions can limit such mixing.

**Do not assume a class name like `ApiClient` implies safe or unsafe.** Security rules must rely on values, API contracts, data sources, and actual usage sites.

## 12. Interprocedural Example: Receiver Determines the Data Path

Consider the code:

~~~java
interface Repository {
    String load();
}

final class FixedRepository implements Repository {
    public String load() {
        return "fixed";
    }
}

final class UnknownRepository implements Repository {
    private final String value;

    UnknownRepository(String value) {
        this.value = value;
    }

    public String load() {
        return value;
    }
}

final class UserService {
    private final Repository repository;

    UserService(Repository repository) {
        this.repository = repository;
    }

    String name() {
        return repository.load();
    }
}

class UseCase {
    void process(String maybeNull) {
        UserService safe = new UserService(new FixedRepository());
        UserService uncertain =
            new UserService(new UnknownRepository(maybeNull));

        String a = safe.name();
        String b = uncertain.name();

        System.out.println(a.length());
        // b.length(); // possible NullPointerException
    }
}
~~~

At both calls `safe.name()` and `uncertain.name()`, the declared method is `UserService.name()`; however:

- `safe` holds `repository` as a `FixedRepository` instance.
- `uncertain` holds `repository` as an `UnknownRepository` instance.
- Virtual call `repository.load()` has a **set of possible targets** depending on `this.repository`.
- The result of `name()` depends on the `load()` method of the runtime target.

An interprocedural analyzer may need:

1. **Points-to on receiver `UserService`** to distinguish the two abstract `this` objects.
2. **Abstract heap for field `repository`** to identify the corresponding repository kind.
3. **Call graph** for `Repository.load()` to determine implementation targets.
4. **Method summaries** for `load()` to track return nullness.
5. **Per-call-site or object-context state** sufficient to avoid mixing unrelated results.

With good precision, the tool can prove `a != null` while keeping `b = MAYBE_NULL`.

### 12.1. What Happens If the Analyzer Merges Both Receivers?

A coarse model might aggregate:

~~~text
UserService.name @ global:
    this.repository -> {FixedRepository, UnknownRepository}
    return -> MAYBE_NULL
~~~

This result is conservative, yet if applied as a shared state to `a`, it can produce a false warning at `a.length()`. Better contexts and heap abstractions **can** mitigate this.

However, if the analysis already separates the `repository` heap of the two `UserService`s and `name()`'s summary is sufficiently relational, it can still produce the right result **without object-sensitive method cloning**. This is why evaluation must be based on the tool's **specific merging mechanism**.

## 13. Interaction with Source/Bytecode and Method Symbols

Object sensitivity is an **analysis strategy**, not a direct syntactic feature of Java. Source code contains:

- `receiver.method(arguments)` expressions;
- Class/interface, method, and field declarations;
- Parameters, returns, and `new` operations;
- Inheritance/override relationships.

JVM bytecode expresses calls via instructions such as `invokevirtual`, `invokeinterface`, `invokespecial`, or `invokestatic`; `new` creates objects; field reads/writes use dedicated instructions. The analyzer constructs CFGs, call graphs, and points-to/abstract heaps from these elements.

### 13.1. Why It Does Not Apply Equally to Every Method

- **Instance methods:** have an explicit receiver and `this` in the callee; a natural fit for object sensitivity.
- **Constructors:** operate on the newly created receiver and related object contexts; context selection depends on the solver.
- **Static methods:** **have no `this` receiver**; an object-sensitive analysis must use a different rule (e.g., inherited context, call-site context, or empty context), depending on the framework.
- **Private/final methods:** simplify dynamic dispatch; yet receiver state and heap can still govern outcomes.
- **Reflection/proxies/lambdas/DI:** introduce indirect invocation mechanisms that may require specialized modeling before selecting proper abstract receivers.

**Do not infer receiver identity from visible variable names** while skipping symbol resolution and allocation sites. Two differently named variables can point to the same object; two same-named variables in different scopes can point to different objects.

## 14. When Does Object Sensitivity Help Security Rules?

### 14.1. Avoiding State Mixing Across Data-Processing Objects

Suppose each `MessageProcessor` instance holds a different `Repository`; one instance processes trusted data, while the other receives untrusted input. If instance methods and field effects are merged too early, taint can “bleed” to an actually unrelated object, creating **false positives**.

Object-sensitive contexts combined with appropriate heap abstractions can distinguish:

~~~text
Processor O_clean:
    repository = R_clean
    input taint = CLEAN

Processor O_untrusted:
    repository = R_untrusted
    input taint = MAYBE_TAINTED
~~~

Yet caution is needed: **object sensitivity does not create a sanitizer** and does not guarantee an input path is safe. It only helps distinguish relationships among receivers, fields, arguments, and callees.

### 14.2. JDBC Example: Source → Sink Is Still Needed

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;

final class QueryService {
    private final Connection db;

    QueryService(Connection db) {
        this.db = db;
    }

    void unsafeSearch(String name) throws SQLException {
        String sql =
            "SELECT id FROM users WHERE name = '" + name + "'";

        try (Statement st = db.createStatement()) {
            try (var rows = st.executeQuery(sql)) {
                while (rows.next()) {
                    System.out.println(rows.getLong(1));
                }
            }
        }
    }

    void safeSearch(String name) throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";

        try (PreparedStatement ps = db.prepareStatement(sql)) {
            ps.setString(1, name);
            try (var rows = ps.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getLong(1));
                }
            }
        }
    }
}
~~~

If `name` comes from an untrusted source, SQL injection risk in `unsafeSearch` arises from **concatenating the value into the SQL string** before `Statement.executeQuery(String)`. `safeSearch` binds the value via `PreparedStatement.setString`.

Object sensitivity helps distinguish `QueryService` instances or dependencies when they differ, yet **does not by itself classify the two methods as safe/unsafe**. A security analyzer still needs to:

1. Identify **sources** of untrusted data.
2. Accurately resolve **API symbols/overloads** and runnable callees.
3. Track taint across arguments, returns, heap/fields, and calls.
4. Identify **sinks** and proper mitigations according to API semantics.
5. Check path feasibility, exceptions, and branch conditions.
6. Evaluate **library summaries** and call-graph/points-to limitations.

Do not confuse “taint summary of an instance” with “every call site on that instance definitely receives equally trusted input.” The same receiver can process different inputs over time.

## 15. Object Sensitivity and Data Flow: Same-Receiver Taint Example

~~~java
final class Copier {
    String copy(String input) {
        return input;
    }
}

class Example {
    void run(Copier copier, String untrusted) {
        String safe = copier.copy("constant");
        String risky = copier.copy(untrusted);
    }
}
~~~

If `untrusted` is tainted, the two results have different states at the call sites. Both calls share the **same receiver** `copier`, so **increasing object sensitivity by receiver alone** does not necessarily separate taint between `safe` and `risky`.

A **relational summary**:

~~~text
Copier.copy(input):
    return.taint = input.taint
~~~

applied at each call site can yield accurate results. This is a key example to avoid mistakenly expecting object sensitivity to fix every interprocedural false positive.

### 15.1. Ask: “What Was Merged?”

When encountering a suspicious warning, pinpoint clearly:

- Were **two different receivers** mixed?
- Were **two call sites on the same receiver** mixed?
- Were **two heap instances at the same allocation site** mixed?
- Were **two conditional paths** mixed?
- Were **two fields/array elements** mixed?

Object sensitivity directly targets **receiver context**. Other forms of merging may require call-site, path, field, flow, or heap sensitivity, or better summaries.

## 16. Cost and Scalability

In large programs, a method may be called through many abstract receiver objects. Each context can entail:

- A separate input/output state;
- Separate points-to sets;
- Separate or specialized method summaries;
- More call-graph edges processed per context;
- More fixed-point update rounds when recursion or dependency cycles exist.

Increasing depth `k` can cause receiver context chains to grow rapidly with the number of possible abstract object elements, especially in dependency injection, callbacks, frameworks, deep object graphs, and allocation-heavy code.

### 16.1. Cost Is Not Determined by k Alone

A `k=2` analyzer with sophisticated heap-context abstraction can be much more expensive than a `k=2` analyzer using aggressive merging strategies. Runtime also depends on:

- Counts of allocation sites, methods, fields, and call sites;
- Points-to solver style (inclusion-based, unification-based, demand-driven);
- Worklist/solver and summary caching strategies;
- Resource budgets, depth caps, and library handling;
- Re-analysis frequency upon code edits;
- Whether data requires deep interprocedural analysis and path sensitivity.

Therefore, no single “object-sensitive is N times slower” factor applies across all tools and projects.

### 16.2. When Should Depth Be Increased?

A pragmatic criterion: increase depth only when **there is evidence that a shorter context is merging objects or calls that the rule needs to distinguish**. If a false positive stems from an unmodeled sanitization chain, increasing `k` is unlikely to help.

## 17. Reading Warnings Potentially Affected by Object Sensitivity

Suppose a tool produces a hypothetical warning:

~~~text
POSSIBLE_NULL_DEREFERENCE
File: UseCase.java
Call: safe.name()
Resolved method: UserService.name()
Possible targets: FixedRepository.load(), UnknownRepository.load()
Return nullness: MAYBE_NULL
Dereference: a.length()
~~~

How to read it:

1. **Verify the exact receiver:** which instance is `safe` at the call site? Which abstract objects can `PT(safe)` contain?
2. **Verify field points-to:** can `safe.repository` truly point to `UnknownRepository`, or did the tool merge the two `UserService`s?
3. **Verify context:** by which receiver did the tool create contexts for `UserService.name()`? Does it use context? Does the heap context separate instances created at different sites?
4. **Verify the call graph:** which runtime targets was `repository.load()` linked to? Do subclasses, proxies, or reflection add extra targets?
5. **Verify summaries:** `FixedRepository.load()` always returns `"fixed"`; `UnknownRepository.load()` can return `null`. Is there a relational summary or only a global return merge?
6. **Check path conditions:** are both targets truly feasible at `safe.name()`?
7. **Classify the issue:** if the tool routed `uncertain`'s target into `safe` due to receiver merging, it may be a false positive from **context/heap abstraction**. If `safe` can genuinely hold an unknown repository, the warning may be valid.

### 17.1. Root-Cause Analysis Patterns

| Symptom | Cause Worth Checking | Improvement Direction |
|---|---|---|
| Every instance of a class returns the same state | Context-insensitive summary, merged heap | Object context or relational summary |
| Two instances from the same `new` still mix | Allocation-site abstraction too coarse | Context-sensitive heap / allocation partitioning |
| Two call sites on the same receiver mix | Object sensitivity does not split by call site | Argument-based summary, call-site context |
| Two `if/else` paths mix wrongly | Path-insensitive | Condition refinement / trace partitioning |
| `obj.a` and `obj.b` cross-contaminate taint | Field-insensitive | Field-sensitive model |
| Interface call has strange targets | Overly broad call graph, missing receiver types | Points-to, dispatch resolution, and classpath |
| A callback is ignored | Call graph missing edges | Framework/reflective call modeling |
| False safety after field write | Invalid strong update on merged abstract heap | Singleton check and weak update |

**The goal of triage** is not to turn on every sensitivity blindly, but to identify **which exact information relationship was merged**, causing the false warning.

## 18. Designing Experiments to Measure Object Sensitivity Benefits

To compare two analysis modes on the same Java project, small test cases can be designed:

**Pattern A — different receivers:** two objects at two allocation sites, one with a definitely non-null field, one with a potentially null field; call the same method on both receivers. This favors testing object-context effectiveness.

**Pattern B — same receiver, different arguments:** call the same method twice with `"fixed"` and `null`; aims to demonstrate object sensitivity **does not automatically separate** two call sites.

**Pattern C — same allocation site, multiple instances:** create two objects at the same `new` inside a loop; check whether the abstract heap merges them and whether a longer context actually separates them.

**Pattern D — receiver with dependencies:** two service instances hold two different repositories, then call `repository.load()`; inspect the call graph and per-context return results.

**Pattern E — security taint:** two processor instances differ only in data source, yet the same processor can handle both clean and tainted input; check whether the tool keeps accurate boundaries between receiver state and argument state.

Metrics to track:

| Metric | Meaning |
|---|---|
| True positives | Verified real issues |
| False positives | Warnings not reflecting bugs in context |
| False negatives on labeled tests | Known hazardous cases missed by analysis |
| Call graph size | Number of callees/edges considered possible |
| Number of method contexts | Degree of analysis state branching |
| Number of abstract heap objects | Granularity of heap partitioning |
| CPU/memory/CI duration | Cost of raising precision |
| Evidence quality | Can receiver, field, call path, source/sink be explained? |

Results are meaningful only when using **the same tool version, JDK, dependencies, ruleset, and inputs**. If multiple settings change simultaneously, warning differences cannot be attributed solely to object sensitivity.

## 19. Bringing It into IDE, Build, and CI

Java analyzers vary in sensitivity support depending on architecture and version. Do not assume Checkstyle, PMD, Error Prone, SpotBugs, or a given security tool provides a simple “enable k-object sensitivity” switch.

A sensible workflow:

1. **Identify rule requirements:** e.g., distinguishing receiver state when tracking nullness or taint across instance calls; if only checking AST style, object sensitivity may be unnecessary.
2. **Identify available analysis settings:** does the tool support points-to, heap context, call graph, interprocedural summaries, object sensitivity, or an equivalent strategy?
3. **Align Java semantics:** use matching JDK, source level, classpath, module path, bytecode, and dependency versions; differences in types/overrides can alter receiver/callee sets.
4. **In the IDE:** prioritize fast feedback, local scope, or cached summaries. For files being edited, receiver/field resolution may be incomplete; do not interpret missing info as proof of no-alias or safety.
5. **In the build:** analyze with full dependencies and a stable ruleset; measure context counts and resources.
6. **In CI:** enforce time/memory limits, monitor false positives and new warning trends, and store call-path/receiver evidence if supported.
7. **Review results:** if false warnings occur, determine whether the cause is receiver, heap, call site, or path; prefer fixing models/summaries over blanket suppression.
8. **Check regressions:** whenever increasing sensitivity, track both false-positive reductions and false-negative risks from semantic flaws or budget caps.

A more sensitive mode can **distinguish more states**, yet may also slow down analysis, exhaust memory, or hit timeouts. CI results must be recorded alongside analysis completion status—never equate “no warnings” with “proven safe” if the tool did not finish.

## 20. Self-Check Exercises

### Exercise 1 — Two Receivers, One Method

~~~java
final class Holder {
    private final String content;

    Holder(String content) { this.content = content; }

    String get() { return content; }
}

Holder first = new Holder("ok"); // site A
Holder second = new Holder(null); // site B
String x = first.get();
String y = second.get();
~~~

**Question:** Which contexts can 1-object sensitivity create for `Holder.get()`? How are the nullness of `x` and `y` deduced if the heap abstraction separates sites A and B?

### Exercise 2 — Same Receiver, Two Call Sites

~~~java
final class Identity {
    String pass(String input) { return input; }
}

Identity shared = new Identity();
String a = shared.pass("ok");
String b = shared.pass(null);
~~~

**Question:** Why does 1-object sensitivity not automatically preserve both distinct results? Which two mechanisms can help?

### Exercise 3 — Allocation Site in a Loop

~~~java
Node first = null;
Node last = null;
for (int i = 0; i < 2; i++) {
    Node n = new Node(); // site S
    if (i == 0) first = n;
    last = n;
}
~~~

**Question:** If `PT(first) = PT(last) = {O_S}`, can we conclude `first == last`? Will increasing object-context depth without changing heap abstraction definitely help?

### Exercise 4 — Receiver with Dependencies

~~~java
interface Cache { String get(); }

class StaticCache implements Cache {
    public String get() { return "fixed"; }
}

class NullableCache implements Cache {
    public String get() { return null; }
}

class Service {
    final Cache cache;
    Service(Cache cache) { this.cache = cache; }
    String fetch() { return cache.get(); }
}
~~~

**Question:** If two `Service`s hold two different `Cache`s, what pieces of information must an analyzer combine to reason about `fetch()` separately per receiver?

### Exercise 5 — Choosing the Right Sensitivity Dimension

**Question:** Identify the primary sensitivity axis in each case: (a) two different call sites on the same receiver, (b) two different fields of the same object, (c) two branches conditioned on a boolean variable, (d) two consecutive assignments to a local, (e) the same method on two different abstract receivers.

### Exercise 6 — Call Graph, Points-To, and Return

~~~java
interface Converter { Object convert(Object x); }
class Keep implements Converter {
    public Object convert(Object x) { return x; }
}
class Replace implements Converter {
    public Object convert(Object x) { return new Object(); }
}
~~~

**Question:** For a call `converter.convert(input)` with `PT(converter)={O_Keep,O_Replace}`, which call targets are needed? How do object contexts help? Why can we not claim the return value always aliases `input`?

### Exercise 7 — Heap Context and Depth

**Question:** Two `Parent` instances are created at two different sites, yet each `Parent` creates a `Worker` at **the same site inside its constructor**. If all `Worker`s merge into `O_W`, why might merely lengthening the method context over `O_W` fail to help? What kind of information needs improvement?

### Exercise 8 — False Positive Triage

A `NullPointerException` warning appears at `fixed.length()`, while the source code shows `fixed` comes from a constant instance whose field is initialized to a non-null string. Analysis logs indicate the two instances were merged at one abstract allocation site.

**Question:** What should you check before enabling higher-level object sensitivity? Is increasing `k` guaranteed to fix the warning?

### Suggested Answers

1. `Holder.get @ O_A` and `Holder.get @ O_B`. If field states are kept separate, `x` is `NON_NULL` and `y` is `NULL` in the example. No assumption of concurrent execution is needed.
2. Both receivers are `O_shared`, so the 1-object context is identical. Either a **relational summary `return==argument`** or **call-site sensitivity** (or input-based specialization) can help.
3. **No**: a single abstract object `O_S` can represent two runtime objects created across two iterations. Merely lengthening contexts when every element remains `O_S` does not guarantee separating them. Appropriate heap abstraction is needed to distinguish them.
4. Requires **`PT(this)`**, field `this.cache`, runtime targets of `Cache.get()`, method summaries of implementations, and a strategy keeping receiver/heap states separate.
5. (a) **Call-site sensitivity**; (b) **field sensitivity**; (c) **path sensitivity**; (d) **flow sensitivity**; (e) **object sensitivity**.
6. Both `Keep.convert` and `Replace.convert` must be considered if both targets are feasible. Object contexts can separate receiver states/effects per target; `Keep`'s result can alias `input`, whereas `Replace` creates a new object, so one cannot universally assert the return aliases `input`.
7. The `Worker` objects still share `O_W`, so receiver-based method contexts cannot distinguish them. **Context-sensitive heap allocation**, or partitioning the abstract heap by `Worker` provenance, is needed.
8. Check allocation sites, heap context, receiver points-to, field models, summary application, classpath, path constraints, and rule bugs. **There is no guarantee** raising `k` helps if the abstract heap still merges both instances or if the false positive has another cause.

## 21. Summary

**Object sensitivity** is a way of **distinguishing interprocedural analysis contexts by receiver or chain of abstract receivers**. It is particularly useful in Java programs where method behavior strongly depends on **instance-specific state**.

Key points to remember:

- **Analysis context is not a runtime object.** One abstract receiver can represent many instances, especially when created at the same allocation site.
- **1-object sensitivity** on the current receiver and **k-object sensitivity** on a context chain are common concepts, yet exact computations depend on the analyzer and heap-context strategy.
- **Different receivers** provide an opportunity for separation. **Same receiver, different call sites** are not automatically separated by object sensitivity.
- **Heap abstraction, points-to, and call graph** determine which receiver data is visible; object sensitivity can in turn sharpen these results via interprocedural analysis.
- **Method summaries, call-site/path/flow/field sensitivity** address issues that object sensitivity does not handle directly.
- **Increasing `k`** does not automatically raise quality; higher costs and actual results must be measured on specific rules and corpora.
- **Security warnings** still require verifying sources, sinks, data flow across fields/arguments/returns, control paths, and tool assumptions.

When you see two calls to the same Java method whose results are merged by an analysis, ask: **“Which abstract receivers do they use, were the receivers merged by the heap abstraction, and does the issue lie in method context or in another sensitivity dimension?”**
