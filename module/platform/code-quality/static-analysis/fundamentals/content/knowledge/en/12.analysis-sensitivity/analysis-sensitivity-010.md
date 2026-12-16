# Choosing Granularity by the Question and Risk Under Check

In Java static analysis, **more detailed analysis is not always the best choice**. A rule checking naming conventions may not need to know how variable values change across statements. Conversely, determining whether untrusted HTTP data passes through callbacks, service classes, and SQL queries may require tracking multiple methods, objects, control branches, and heap effects.

That level of detail is commonly described by forms of **analysis sensitivity**. Choosing sensitivity is an engineering problem: retaining enough information to answer the **question about the program property** of interest while keeping runtime, memory, warning counts, and coverage acceptable.

This lesson belongs to the **Analysis Sensitivity** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. We will choose sensitivity according to real Java risks such as `NullPointerException`, resource leaks, untrusted data reaching security sinks, arithmetic errors, and shared-state accesses. This mindset applies when reading findings, distinguishing **false positives**, and deciding which analyses to run in IDEs, builds, or CI.

## 1. Before Choosing Granularity, Define the Question

The exact same code snippet can be inspected for different purposes:

~~~java
static int readLength(String input) {
    String value = input;

    if (value == null) {
        value = "guest";
    }

    return value.length();
}
~~~

Possible questions include:

1. **Syntax:** is there a call to `length()`?
2. **Control flow:** is there any branch reaching `value.length()` without passing through the default assignment?
3. **Nullness:** is there any normal path reaching `length()` when `value == null`?
4. **Interprocedural:** if `input` came from another call, does the caller guarantee `NON_NULL`?
5. **Property proof:** which assumptions about parameters, exceptions, and environment state must hold to conclude no NPE exists?

To spot occurrences of `length()`, an AST suffices. To conclude nullness safety, relevant paths and assignments must be tracked. One should not apply expensive techniques like interprocedural symbolic execution to every question when a simpler analysis already provides the needed proof.

**Practical principle:** choose sensitivity according to **the property to prove or risk to detect**, not a desire to enable every advanced option.

## 2. Sensitivity Is Not a Single Slider

Analysis methods span multiple independent or interacting axes. A tool can be **flow-sensitive** yet **context-insensitive**, or track contexts well without keeping every intraprocedural path separate.

| Sensitivity Axis | Question Distinguished | Example Lost Information Without Distinction |
| --- | --- | --- |
| **Flow-sensitive** | Do facts change with statement order and program points? | Merging an earlier `null` assignment with a later non-null assignment. |
| **Branch/path-sensitive** | Are differing conditions or correlations kept across branches/paths? | Combining contradictory branches into an infeasible error path. |
| **Context-sensitive** | Are two calling contexts of the same method distinguished? | Merging a guaranteed non-null call with a null-argument call. |
| **Object-sensitive** | Are receiver objects and allocation contexts distinguished? | Mixing states of two instances created through the same factory method. |
| **Field-sensitive** | Are different fields of an object tracked separately? | Merging `safe` and `unsafe` into one unknown state. |
| **Alias/heap-sensitive** | Which references may point to the same object, and which slot is written? | Treating a write through an alias as wrongly mutating every object. |
| **Interprocedural** | Do data and effects cross calls/callbacks? | Losing a `source → helper → sink` path. |
| **Exception-aware** | Are abrupt termination flows and cleanup modeled? | Missing a resource leak path when a callee throws an exception. |
| **Concurrency-aware** | Can operations interleave across multiple threads? | Assuming all reads happen on a single sequential schedule. |

The first four axes are mentioned most often when discussing *analysis sensitivity*, yet practical risk selection also relies on supporting models for exceptions, strings, arithmetic, libraries, callbacks, and the heap.

**Distinguish carefully:** *interprocedural* refers to scope spanning multiple methods; *context-sensitive* is the ability to **distinguish contexts** within that scope. An analysis can be interprocedural while still merging all callers of a callee into one state.

## 3. Flow Sensitivity: Does Assignment Order Matter?

Consider:

~~~java
static int simpleLength() {
    String name = null;   // D0
    name = "Java";        // D1
    return name.length(); // U
}
~~~

Java executes `D0` then `D1`. At `U`, `name` is definitely `"Java"`.

A simple **flow-insensitive** analysis might collect `name`'s assignments across the method into `{null, "Java"}` without distinguishing timing. If the NPE rule interprets that set as `MAYBE_NULL` at `U`, it may **over-warn**.

A **flow-sensitive** analysis stores facts per program point:

| Location | Nullness Fact for `name` |
| --- | --- |
| After `D0` | `NULL` |
| After `D1` | `NON_NULL` |
| At `U` | `NON_NULL` |

No enumeration of all path combinations is needed: the order of the two assignments suffices.

### When Is Flow Sensitivity Valuable?

- Checking `NullPointerException` after assignments/guards and before dereferences.
- Tracking resource open/close state at each point.
- Reaching definitions, definite assignment, or read-before-initialization rules.
- Determining whether data is sanitized or transformed **before** reaching a sink.

Pure syntactic checks or order-independent rules may not need this granularity.

**Limitation:** flow sensitivity does not by itself resolve multi-variable relations, aliases, or contradictory paths. An analyzer stepping faithfully in statement order can still merge branches too aggressively.

## 4. Path Sensitivity: Preserving Constraints Across Branches

Consider the method:

~~~java
static int safeLength(String input) {
    boolean present = input != null;

    if (present) {
        return input.length();
    }

    return 0;
}
~~~

In actual execution, the `present == true` branch occurs only when `input != null`. Therefore `input.length()` **does not dereference null** on these normal paths.

An analyzer separating the facts:

~~~text
input   = MAYBE_NULL
present = MAYBE_TRUE_OR_FALSE
~~~

without preserving the correlation `present ⇔ (input != null)`, may conclude `input` is still `MAYBE_NULL` on the true branch. That is a candidate **false positive** due to lost inter-variable correlation.

A **path-sensitive** analysis or one with an appropriate relational domain can record:

~~~text
Path A: present == true  AND input != null
Path B: present == false AND input == null
~~~

As a result, the error condition on Path A:

~~~text
present == true AND input != null AND input == null
~~~

is **unsatisfiable**.

### A CFG Path Need Not Be Feasible

~~~java
if (x > 10) {
    if (x < 5) {
        dangerousOperation();
    }
}
~~~

The CFG has edges linking both true branches. Yet the path condition `x > 10 ∧ x < 5` is contradictory. An analysis not tracking path conditions may enter `dangerousOperation` even though it is unreachable on that path.

### Branch Sensitivity Differs from Full Path Sensitivity

A tool may refine directly from `if (input != null)` along the **true/false** edges, yet still miss indirect relations routed through a Boolean variable like `present`. Precision levels vary:

- **Branch refinement:** adds simple facts along edges of a condition.
- **Relational analysis:** keeps relations across variables, such as `present ⇒ input != null`.
- **Symbolic/path-sensitive analysis:** tracks path formulas, sometimes using an SMT solver.

Not every analyzer labeled “path-sensitive” keeps all paths forever. To prevent **path explosion**, tools may merge states, cap depth, or drop facts at selected points.

## 5. Context Sensitivity: Same Method, Two Different Calls

Consider:

~~~java
static int requireLength(String value) {
    return value.length();
}

static void demo() {
    int safe = requireLength("hello");
    int risky = requireLength(null);
}
~~~

At the first call, `value` is definitely non-null. At the second call, `value == null` and an NPE occurs upon dereference.

A **context-insensitive** interprocedural analysis may merge parameters across both call sites:

~~~text
requireLength.value = MAYBE_NULL
~~~

If this fact is used to warn at every call site without re-refining, `requireLength("hello")` can be falsely flagged. A **context-sensitive** analysis distinguishes at least two contexts:

~~~text
Context C1: value = NON_NULL  -> safe at length()
Context C2: value = NULL      -> NPE at length()
~~~

### When Should Context Be Tracked?

- A helper called with data having different properties across sites.
- A generic method processing multiple data sources where only some are tainted.
- A factory or interface method called on different receiver types.
- Library summaries whose effects depend on arguments, such as returning non-null when a condition holds.

### Ways to Distinguish Contexts

| Approach | Idea | Limitations |
| --- | --- | --- |
| **Call-site sensitivity** | Distinguishes by one or a few recent call sites | Context count grows fast when call chains are deep. |
| **Object sensitivity** | Distinguishes by receiver object or allocation context | Useful for OO Java, yet requires points-to. |
| **Value-/predicate-based contexts** | Distinguishes by key input properties | Requires selecting relevant facts and merge policies. |
| **Method summaries** | Summarizes relations between preconditions and postconditions | Overly coarse summaries can still lose facts. |

Not every tool exposes direct controls for context depth. Option names, algorithms, and support scope must be verified against the exact tool version.

## 6. Field Sensitivity: Do Not Merge Distinct Fields

Consider an object with two fields:

~~~java
final class Credentials {
    String userName;
    String optionalNote;
}

static int nameLength() {
    Credentials c = new Credentials();
    c.userName = "alice";
    c.optionalNote = null;
    return c.userName.length();
}
~~~

A very coarse **field-insensitive** analysis may treat reference fields of `c` as one abstract slot, mixing `"alice"` and `null` into `MAYBE_NULL`. It may then over-warn at `c.userName.length()`.

**Field-sensitive** analysis tracks separately:

~~~text
c.userName     = NON_NULL
c.optionalNote = NULL
~~~

Thus `optionalNote` being null does not automatically put `userName` at risk of being null.

Field sensitivity helps when checking:

- Nullness of multiple independent fields.
- Taint flowing through a specific field, such as `request.query`, rather than every field on an object.
- Ownership and typestate of resources stored inside objects.
- Field invariants before and after calls.

Yet separating fields is still insufficient if two references can point to **the same object**, or a call can mutate a field outside the analyzed scope.

## 7. Object and Alias Sensitivity: Distinguishing Two Instances

Consider a factory:

~~~java
final class Box {
    String value;
}

static Box makeBox() {
    return new Box();       // Allocation site O
}

static int independentBoxes() {
    Box first = makeBox();
    Box second = makeBox();

    first.value = "safe";
    second.value = null;

    return first.value.length();
}
~~~

Across **two executions of `makeBox()`**, Java allocates **two distinct objects**. With no other aliases in the example, `second.value = null` does not alter `first.value`.

An **allocation-site based** and **context-insensitive** points-to analysis may merge both objects into the same abstract location `O` because both come from one `new Box()` line. In that model, `O.value` mixes `NON_NULL` and `NULL`.

Analysis sensitive to **allocation context** or **objects** can distinguish the two instances at their specific call sites, reducing spurious warnings at `first.value.length()`.

### Distinguishing May-Alias and Must-Alias

- **Must-alias:** two references definitely point to the same object at the current point.
- **May-alias:** two references may point to the same object on at least one path.
- **No-alias:** the tool has proof they cannot point to the same object.

A write through a may-alias usually requires a **weak update**: preserving both old and new possible values. When a single unique abstract location is known to be written, a **strong update** can replace the old state.

| Situation | Reasoning to Consider |
| --- | --- |
| `b = a; b.value = null;` | `a` and `b` must-alias; the write affects the shared object. |
| `target = flag ? a : b;` | `target` may point to either; may-alias handling needed. |
| Two factory calls from one allocation site | Can merge in a context-insensitive model. |
| Object passed to an unknown callback | Callback may retain or mutate references; effect model needed. |

**Not every “object-sensitive” analysis is automatically exact**: it still depends on context depth, abstract allocation, aliases, reflection cases, and implementation limits.

## 8. Interprocedural Sensitivity: Data Paths Across Classes

Consider a realistic data flow in a Java application:

~~~java
final class InputService {
    String receive(javax.servlet.http.HttpServletRequest request) {
        return request.getParameter("name");
    }
}

final class Formatter {
    String prepare(String value) {
        return value.trim();
    }
}

final class UserService {
    String handle(String raw, Formatter formatter) {
        return formatter.prepare(raw);
    }
}
~~~

The snippet illustrates a request API from the legacy Java Servlet ecosystem; projects using Jakarta Servlet have a different namespace. The key point is not the package name, but the **data path** `HTTP parameter → receive → handle → prepare`.

For **nullness**, if `getParameter("name")` returns `null` when the parameter is absent, `Formatter.prepare` can throw an NPE. To catch this across classes, the tool needs a return model for `getParameter`, call-edge linking, and state propagation for `raw/value`.

For **taint**, even though `prepare` calls `trim()`, stripping whitespace **is not SQL parameterization**. If untrusted data after `prepare` continues into concatenated SQL, the risk path remains.

### Polymorphic Call Graphs Complicate the Problem

~~~java
interface Validator {
    String validate(String raw);
}

final class SafeValidator implements Validator {
    public String validate(String raw) {
        return raw == null ? "guest" : raw;
    }
}

final class UnsafeValidator implements Validator {
    public String validate(String raw) {
        return raw.trim();
    }
}
~~~

At `validator.validate(input)`, if the runtime type is unknown, analysis must examine feasible implementations. Analyzing only the safe implementation can **miss** an NPE; assuming every implementation can be called everywhere can produce **spurious warnings**.

Context, object, and points-to sensitivity help narrow targets, yet limits of classpath, dependency injection, plugins, reflection, and dynamically loaded classes must be cross-checked.

## 9. Taint Analysis: Where Is Detail Needed for Security Checks?

Suppose an application passes untrusted data into a SQL query:

~~~java
static void search(java.sql.Statement statement, String userInput)
        throws java.sql.SQLException {
    String sql =
        "SELECT * FROM users WHERE name = '" + userInput + "'";
    statement.executeQuery(sql);
}
~~~

When `userInput` originates from an external source, the data can alter SQL syntax. Taint analysis must track:

~~~mermaid
flowchart LR
    A["Source: HTTP data"] --> B["Assignment / parameter"]
    B --> C["Helper / callback / field"]
    C --> D["SQL string construction"]
    D --> E["Sink: executeQuery(sql)"]
~~~

Required granularity depends on the question:

- Only need to catch **string concatenation then `executeQuery` in the same method**? Intraprocedural checking may suffice.
- Data flows through **controller → service → repository**? Requires interprocedural analysis and source/sink models.
- Same helper called with **trusted and untrusted data**? Context sensitivity can cut spurious warnings.
- Data resides in **`request.userName`** while another field is `request.logTag`? Field sensitivity prevents inaccurate taint spread.
- Data flows through **collections or callbacks**? Requires heap, alias, callback, and real call-target models.
- Analyzer must confirm **a bug path is real** after multiple sanitization branches? May need path sensitivity and sanitizer models.

The SQL fix in the example should use **`PreparedStatement`** with placeholders and parameter binding rather than direct string concatenation. Increasing tool sensitivity cannot substitute for fixing the code.

### Sanitizers Must Be Meaningful for the Sink

Not every string transformation clears taint:

~~~java
String normalized = userInput.trim();
~~~

`trim()` strips leading/trailing whitespace; it does not ensure safety for SQL, HTML, shell, or file paths. A sanitizer model should be recognized only when the transformation enforces the safety property **for that specific sink and usage context**.

In practice, cutting security-rule false positives requires both accurate path analysis and accurate models of protective APIs. Raising path/context sensitivity with faulty source/sink/sanitizer models can still yield wrong answers.

## 10. Resources: Abrupt Exit Paths Matter More Than Arbitrary Depth

Consider:

~~~java
static String firstLine(java.nio.file.Path path)
        throws java.io.IOException {
    java.io.BufferedReader reader =
        java.nio.file.Files.newBufferedReader(path);

    String line = reader.readLine(); // May throw IOException
    reader.close();
    return line;
}
~~~

If `readLine()` throws `IOException`, `reader.close()` never executes along that path. An analysis inspecting only **normal exit** paths can miss the unclosed resource possibility.

Preferred idiom:

~~~java
static String firstLineSafe(java.nio.file.Path path)
        throws java.io.IOException {
    try (java.io.BufferedReader reader =
             java.nio.file.Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
~~~

`try-with-resources` handles closing under Java semantics on block exit, including across multiple exception paths. Closing itself can throw exceptions, and Java supports suppressed exceptions, so detailed modeling still matters in strict resource rules.

Here, the highest-value choices are usually:

1. **Flow sensitivity** to know whether the resource is `OPEN` or `CLOSED` at each point.
2. **Exception-aware CFG** to account for throw and cleanup paths.
3. **Interprocedural/ownership model** when resources are returned or transferred to callers.

Retaining every path-condition formula is unnecessary if the primary goal is spotting unclosed exit paths in a straightforward method.

## 11. Arithmetic and Arrays: Choosing the Right Value Domain Beats Adding Arbitrary Context

~~~java
static int read(int[] values, int index) {
    if (index >= 0 && index < values.length) {
        return values[index];
    }
    return -1;
}
~~~

Proving `index` lies within `[0, values.length - 1]` requires preserving **value constraints linked to array length**. Knowing only that `index` is an `int` is insufficient. Branch checks, `values`'s nullness, and `ArrayIndexOutOfBoundsException` possibilities must be checked separately.

If `values == null`, evaluating `values.length` causes an NPE right inside the condition, even though `values[index]` on the true branch is bounds-checked.

### Java `int` Overflow

~~~java
static boolean wraps(int x) {
    int next = x + 1;
    return x == Integer.MAX_VALUE && next < 0;
}
~~~

With `x == Integer.MAX_VALUE`, `int` addition overflows to `Integer.MIN_VALUE` and the expression returns true. An analyzer using unbounded mathematical integers without modeling overflow may wrongly reject this path.

When checking arithmetic risks, choosing **bit-vector, interval, and inter-variable relational domains** plus Java semantics can matter more than raising context depth. An exact solver operating on an **incorrectly encoded** formula still gives wrong answers about the program.

## 12. Concurrency: Do Not Reason from a Single Sequential CFG

~~~java
final class Counter {
    int count;

    void increment() {
        count++;
    }
}
~~~

If only one thread calls `increment`, each read and write can be analyzed sequentially. If multiple threads access the same instance without synchronization, `count++` is not an atomic update; operations can interleave and lose updates.

A **thread-insensitive** analysis ignoring shared paths may over-confidently deduce that two calls to `increment` always add `2` to `count`.

When the risk is data races, visibility, or deadlocks, information is needed on:

- Which objects/fields may be **shared across threads**.
- Call paths to **`Thread.start`**, `Executor`, callbacks, and task-spawning APIs.
- Synchronization, locksets, or **happens-before** relations.
- Conflicting reads/writes and possible interleavings.

Increasing intraprocedural flow sensitivity **does not automatically produce** a sound concurrency model. Depending on the tool, checking these properties may require specialized analyzers or complementary runtime testing.

## 13. Precision, Soundness, Coverage, and Cost

When comparing analysis configurations, do not collapse everything into a single word “accurate.” There are at least four distinct dimensions:

| Criterion | Question | Signals to Observe |
| --- | --- | --- |
| **Precision / warning accuracy** | Among findings, how many are genuinely grounded? | False positives, triage effort, reproducibility. |
| **Soundness within scope** | Under declared properties and assumptions, does the tool cover all relevant behaviors? | Model limits, exceptions, libraries, runtime semantics. |
| **Coverage** | How much code, calls, and execution paths were inspected? | Method counts, classpath, callbacks, entry-point scope, timeouts. |
| **Cost** | How much time and memory did the analysis consume? | Build time, RAM, path/context counts, solver query counts. |

A **false positive** is a finding corresponding to no real bug within the defined scope. A **false negative** is a real bug within target scope that goes unreported.

A conservative analysis (*sound* under its model and assumptions) typically accepts spurious warnings to avoid missing modeled behaviors. Yet raising sensitivity **does not guarantee** reducing false positives in every tool: changes in engine, budgets, timeouts, summaries, or models can complicate outcomes.

Conversely, setting path limits too tight can prevent the tool from **exploring** enough buggy paths. Then zero findings **is not** proof the program is safe.

### Why Can Very Sensitive Analysis Be Expensive?

Suppose there are `n` independent binary conditions. Keeping every path separate can grow branch combinations as `2` to the power `n`. Loops, polymorphism, contexts, and aliases expand the state space further.

Control measures include:

- Merging states at suitable points.
- Using method summaries and library models.
- Capping context or depth; re-analyzing high-risk areas.
- Using abstract domains like nullness/interval/taint instead of full symbolic expressions everywhere.
- Prioritizing paths to critical sinks while recording coverage limits.
- Using caching and incremental analysis in IDE/build/CI.

These optimizations are engineering decisions, not guarantees of completeness for arbitrary Java programs.

## 14. Risk-Based Sensitivity Selection Matrix

The following table is a **starting-point guide**, not a mandatory configuration for any specific tool. Granularity and escalation order must be adjusted after reviewing project evidence.

| Question / Risk | Useful Starting Analysis Level | When to Increase Detail? |
| --- | --- | --- |
| Naming, syntax, or banned API rules | AST, types, and basic call-site checks | When polymorphism or wrapper APIs must be resolved. |
| Null dereference in one method | Flow-sensitive + branch refinement + nullness | When multi-variable relations, aliases, or calls are needed. |
| False positive from contradictory paths | Selective path predicates / symbolic reasoning | When guards span multiple methods or fields. |
| Resource leak in a method | Flow-sensitive typestate + exceptional CFG | When ownership transfers across methods/fields/callbacks. |
| SQL injection or command injection | Interprocedural taint + source/sink models | When callbacks, polymorphism, aliases, or conditional sanitizers exist. |
| Index, overflow, division-by-zero bugs | Numeric domains + Java arithmetic semantics + guards | When complex multi-variable relations need SMT/bit-vectors. |
| Field states wrongly merged | Field-sensitive + points-to | When multiple instances share an allocation site or alias via factories. |
| Helper called with varied inputs | Context-sensitive or conditional summaries | When merging callers creates significant noise. |
| Race on shared objects | Thread/escape/lock/happens-before analysis | When executors, callbacks, or multiple aliases to shared state exist. |
| Fast bug detection in IDE | Lightweight ruleset, higher detail at changed lines | When a finding needs deep traces, carries high risk, or is reproducible. |

### Do Not Confuse “Severe” with “Always Maximum Settings”

A security warning with severe impact along a simple code path may be handled well by moderate interprocedural taint. A seemingly minor nullness bug inside a widely used library may warrant deep context/alias analysis because of its **broad blast radius**.

Raise sensitivity when it addresses a **specific missing assumption**, such as unknown callback targets or missing correlation between guard and receiver; avoid turning on extra sensitivity merely to feel the analysis is “stronger.”

## 15. Step-by-Step Decision Process

~~~mermaid
flowchart TD
    Q["1. Define property and sink/use site"] --> R{"Need values changing over time?"}
    R -->|Yes| F["Enable flow-sensitive / typestate"]
    R -->|No| T["Check AST/type/basic rules"]
    F --> B{"Do branches lose correlation?"}
    T --> B
    B -->|Yes| P["Raise branch/path/relational reasoning"]
    B -->|No| C{"Facts cross multiple methods?"}
    P --> C
    C -->|Yes| I["Interprocedural + call models"]
    C -->|No| H{"Fields, aliases, callbacks present?"}
    I --> H
    H -->|Yes| A["Field/object/points-to/callback sensitivity"]
    H -->|No| E["Test on real findings"]
    A --> E
    E --> M["Compare coverage, warnings, and cost"]
    M --> Z["Pick sufficient level; document assumptions and limits"]
~~~

The diagram is only a **decision framework**, not a claim that every property must pass sequentially through every step. For concurrency, exceptions, or numeric overflow, specialized models are needed immediately when those risks apply.

### Step 1: Write Down Exactly What You Want to Prove

For example: “No normal path reaches `receiver.call()` with `receiver == null`” is more concrete than “code is safe.” For resources, specify ownership scope and which exit paths must close them. For security, identify sources, sinks, and sanitizer conditions.

### Step 2: Pinpoint Which Information Is Missing

Read the finding or trace and ask:

- Did the tool know assignment order yet lack **branch correlation**?
- Did it analyze the callee yet wrongly merge **two call sites**?
- Did it separate variables yet mix **two fields or two objects**?
- Did it omit **exception paths** or **callbacks**?
- Did it use an arithmetic domain failing to reflect **Java overflow**?

Choosing the sensitivity that fixes the exact deficiency is far more likely to pay off than enabling every feature.

### Step 3: Measure Cost and Quality

Use a representative set of findings containing both verified real bugs and false positives. Compare:

~~~text
Baseline:
  - runtime / memory
  - new and existing findings
  - real bugs caught
  - verified false positives
  - uncovered methods, classes, and paths

Deeper configuration:
  - what changed in the finding set?
  - which issues were resolved?
  - were there timeouts or lost coverage?
  - did it slow down IDE/build/CI excessively?
~~~

Do not compare **total warning counts** alone. A drop in warnings can mean false positives were eliminated, or that paths were skipped due to timeouts or depth limits.

### Step 4: Document the Decision

An analysis decision can be recorded like this:

> Nullness rule in input-handling module: use flow-sensitive, branch refinement, and library summaries; enable selective context analysis for helpers currently experiencing call-merging noise. Maintain exception-aware CFG for resource handling. Do not claim coverage of unmodeled reflection/callbacks; manually review related findings.

This is a **policy phrasing template**, not configuration syntax for a specific analyzer.

## 16. Three Practical Selection Scenarios

### Scenario A: Nullness False Positive from Indirect Guard

~~~java
static int count(String text) {
    boolean exists = text != null;
    if (!exists) {
        return 0;
    }
    return text.length();
}
~~~

**Observation:** the tool reports an NPE at `text.length()` even though the `!exists` branch already returned.

**Explanation:** a coarse analysis may keep `text = MAYBE_NULL` without linking `exists` to `text != null`.

**Targeted upgrade:** branch/conditional-relation reasoning or symbolic path constraints. Increasing object sensitivity here does not fix the cause because there are no two objects to distinguish.

**Verification:** the condition at the use is `exists == true`, and how `exists` was assigned forces `text != null`. Thus the NPE path is infeasible assuming no intervening mutations.

### Scenario B: False Positive from Merged Objects

~~~java
final class Session {
    String token;
}

static Session create() {
    return new Session();
}

static int example() {
    Session a = create();
    Session b = create();

    a.token = "ok";
    b.token = null;

    return a.token.length();
}
~~~

**Observation:** the tool sees `token` can be null at `a.token` because instances are merged under the same allocation site in `create`.

**Targeted upgrade:** distinguish allocation/object contexts and preserve field sensitivity. Path sensitivity over `if` branches alone will not help because this snippet has no conditional branches.

**Verification:** two calls to `create` allocate two distinct instances, neither stored nor cross-referenced in the example. `a.token.length()` is safe.

### Scenario C: Vulnerability Flowing Through a Callback

~~~java
@FunctionalInterface
interface Handler {
    void accept(String data);
}

static void register(Framework framework, Handler handler) {
    framework.onInput(handler);
}

Handler handler = data -> repository.executeSql(
    "SELECT * FROM users WHERE name = '" + data + "'"
);
register(framework, handler);
~~~

This is an **illustrative** snippet with application-provided `Framework` and `repository`. It is not standalone code with all declarations needed to compile.

**Observation:** the tool does not report a taint path because it does not know `framework` invokes `Handler.accept` when receiving HTTP data.

**Targeted upgrade:** add framework/callback models, sources/sinks, and interprocedural analysis. If the callback has multiple implementations, call-graph/points-to precision must be good enough not to drop targets. Raising pure SMT depth inside a single method **will not** discover missing callback edges.

**Remediation:** replace string concatenation with parameterized SQL statements; simultaneously update analysis models so similar paths are caught next time.

## 17. Coordinating Across IDE, Build, and CI

Each environment has a different budget and purpose.

| Environment | Goal | Organizational Suggestion |
| --- | --- | --- |
| **IDE** | Fast feedback on edited code | Lightweight rules and incremental analysis; allow on-demand deep runs on suspect methods/findings. |
| **Local build** | Catch bugs before commit | Stable ruleset, predictable runtime; expand in sensitive modules. |
| **CI pull request** | Block new bugs with clear risk | Compare against baseline; consistent source/bytecode analysis; prioritize findings with evidence and appropriate severity. |
| **Periodic/deep CI** | Expensive interprocedural or security scans | Larger budgets, audit callbacks/heap/paths, triage and track quality trends. |

These are workflow layering suggestions, not a guarantee that any given Java tool supports every mode.

### Ensuring Comparable Results

When changing settings, record:

- Analyzer and ruleset versions.
- JDK version, classpath, source/bytecode artifacts.
- Entry points, call graph, and library/framework models.
- Context/path/heap levels, timeouts, solver budgets.
- How `UNKNOWN` or unexplored paths are handled.
- Finding baseline and suppression reasons.

If IDE and CI differ in JDK/classpath, a change in findings may come from **different program models**, not better sensitivity.

### Do Not Let Suppression Replace Model Improvement

When a finding is a false positive, document which path was wrongly assumed, which guard or contract guarantees safety, and consider appropriate models or annotations. Suppress **narrowly by scope** only after gathering evidence. Blanket suppression to achieve “0 warnings” hides newly introduced bugs.

## 18. Common Misconceptions

| Claim | Accurate Understanding |
| --- | --- |
| “More sensitive analysis is always better.” | Must balance property, precision, coverage, cost, and model limits. |
| “Path-sensitive eliminates all false positives.” | Library models, aliases, contexts, and approximations can still over-warn. |
| “Interprocedural means context-sensitive.” | Can traverse methods while still merging all callers. |
| “Flow-sensitive suffices for all branch correlations.” | Inter-variable relations or path conditions may still be required. |
| “Field-sensitive distinguishes every object.” | Separating fields differs from separating instances and aliases. |
| “Fewer warnings mean more accurate bug detection.” | Could be due to timeouts, skipped paths, or disabled rules. |
| “High-risk code should always run whole-program SMT.” | Match models/sensitivity to bug paths; avoid path explosion and resource exhaustion. |
| “Solver returning UNSAT means code is totally safe.” | UNSAT refutes only the queried formula/path under the encoded model. |
| “Increasing context depth fixes unmodeled callbacks.” | Callback targets and invocation edges must be identified first; depth does not synthesize edges. |
| “An analyzer emitting zero warnings means zero bugs.” | Rule scope, semantics, models, timeouts, and entry points all have limits. |

## 19. Self-Check Exercises with Answers

### Exercise 1: Need Flow Sensitivity or Context Sensitivity?

~~~java
String value = null;
value = "ready";
System.out.println(value.length());
~~~

**Question:** Which sensitivity directly prevents a spurious NPE warning?

**Answer:** **Flow sensitivity**. The analysis must know the `"ready"` assignment occurs after the `null` assignment and before the use; distinguishing multiple callers is unnecessary.

### Exercise 2: Guard Stored in a Boolean Variable

~~~java
boolean valid = text != null;
if (valid) {
    text.trim();
}
~~~

**Question:** If the tool loses the relation `valid ⇔ text != null`, what should be prioritized?

**Answer:** Branch/path-sensitive analysis or a suitable relational domain. Enabling field sensitivity alone does not directly solve this issue.

### Exercise 3: Two Call Sites

~~~java
static int size(String value) {
    return value.length();
}

size("Java");
size(null);
~~~

**Question:** What can happen in a context-insensitive interprocedural analysis?

**Answer:** It may merge the parameter into `MAYBE_NULL`, then apply that conclusion to both the safe call and the NPE call. Context-sensitive analysis or conditional summaries separate them better.

### Exercise 4: Two Fields on the Same Object

~~~java
Credentials c = new Credentials();
c.userName = "alice";
c.optionalNote = null;
return c.userName.length();
~~~

**Question:** Do we need to distinguish fields or objects first?

**Answer:** **Field sensitivity** is directly required: `userName` and `optionalNote` are two distinct fields of the same `c`. Object sensitivity does not fix field mixing if the analyzer treats all fields as one slot.

### Exercise 5: Two Instances from One Factory

**Question:** Two calls to `makeBox()` both execute the same `new Box()` line. Why can allocation-site abstraction over-warn?

**Answer:** Because two concrete objects can map to the same abstract object. When one object is assigned `null`, the other object's abstract value gets mixed. Context-sensitive allocation or better instance separation reduces noise.

### Exercise 6: Resources and Exceptions

~~~java
var reader = java.nio.file.Files.newBufferedReader(path);
String text = reader.readLine();
reader.close();
return text;
~~~

**Question:** Is increasing path sensitivity on `if` branches enough to catch the issue?

**Answer:** Not enough. **Exception edges** from `readLine()` and resource open/close states must be considered. A CFG with exception flow combined with typestate is much more directly relevant.

### Exercise 7: Security Path Through a Callback

**Question:** A rule misses an HTTP source flowing through a framework callback to a SQL sink. Should you increase object depth or add a callback model?

**Answer:** First **add callback/call-graph models and taint propagation**. Object/context sensitivity helps further only if multiple targets or objects still mix once the call edge exists.

### Exercise 8: Arithmetic Risk

~~~java
int y = x + 1;
if (x == Integer.MAX_VALUE && y < 0) {
    report();
}
~~~

**Question:** Why does an accurate arithmetic model matter more than blindly adding contexts?

**Answer:** Because Java `int` wraps around at 32 bits. An unbounded mathematical integer model can wrongly prune the path. Raising context does not fix mismodeled overflow semantics.

### Exercise 9: Choices in CI

**Question:** After enabling a very deep analysis, findings drop by half while dozens of methods time out. Can you conclude false positives decreased?

**Answer:** No. You must compare verified findings, coverage, and timeout statistics. Reduced findings may stem from unanalyzed paths, risking false negatives.

### Exercise 10: Determining Sufficiency

**Question:** A package-naming rule needs no runtime data. Is there any reason to always enable symbolic path analysis for this rule?

**Answer:** No direct benefit for the property under check. Name and AST structural analysis is the right fit; deep analysis resources should be reserved for risks requiring state or paths.

## 20. Key Takeaways

**Analysis sensitivity is a set of choices about what information to distinguish**: statement order, path conditions, calling contexts, instances, fields, aliases, heap, exceptions, and concurrent execution. Each axis addresses a different kind of information loss; enabling one axis does not replace the others.

When choosing granularity, start from the **question and risk**: do you need to know whether a reference is null, whether data reaches a sink, whether a resource is closed on all relevant paths, or whether multiple threads can write the same object? Raise sensitivity at the exact point where evidence is missing, measure **false positives, false negatives, coverage, time, and memory**, and document scope and assumptions clearly.

A good analysis configuration for Java is not the one with the most options enabled, but the one that **provides strong enough evidence for the decisions you need to make** in IDE, build, and CI, at a controllable cost and reliability level.
