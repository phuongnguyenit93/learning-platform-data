# Variable Initialization Checks and Differences from Java Compiler Rules

> **Context:** This lesson belongs to the **Data Flow** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module explores how to statically analyze Java source code and bytecode: control-flow reasoning, data flow, abstract interpretation; bug and security risk detection; evaluating warnings and false positives; and integrating tools into IDE, build, and CI. This lesson clarifies two easily confused questions: **"Does Java allow reading a variable at this location?"** and **"Has the variable's value been initialized meaningfully for business logic and safely for use?"**

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the Java compiler's **definite assignment (DA)** rules and **definite unassignment (DU)** cases related to `final` variables.
2. Distinguish local variables, parameters, fields, and array elements when evaluating initialization state.
3. Track the "definitely assigned" state through `if/else` branches, `return/throw` paths, loops, short-circuit expressions, and `try/catch/finally`.
4. Describe a **must-analysis** style data-flow analysis on a CFG, including `IN`/`OUT` sets, intersection-based merging, and loop handling.
5. Recognize what **`javac` guarantees at compile time**, what requires additional static analysis tools, and what can only be verified by testing or environment conditions.
6. Read initialization, nullability, or default-value warnings, verify real paths, and avoid mislabeling findings as false positives.

## 1. "Variable Initialization" Can Carry Three Different Meanings

When seeing a `variable might not have been initialized` warning, beginners often think an unassigned variable always holds "garbage". In Java, that is **not true for every category of variable**. Moreover, "having a value according to the JVM" is not enough to conclude the value fits business logic.

Separate three layers of meaning:

| Check layer | Question to answer | Example |
| --- | --- | --- |
| **Language validity** | Can Java prove a local variable has been assigned on every path reaching the read? | Reading `int total` declared locally but assigned in only one branch |
| **JVM-level value** | Which default value does an object/field or array element hold before explicit assignment? | Field `int count` defaults to `0`; field `String name` defaults to `null` |
| **Business contract validity** | Is the current value actually valid, non-`null`, within allowed range, and not a misleading default? | `name.length()` while `name` is still `null`; treating `count == 0` as if data were loaded |

The Java compiler applies type rules and **definite assignment** to reject certain invalid code. Advanced static analysis tools can further ask whether a value has been **established in its expected state**, even when the code compiles cleanly.

In the examples below, standalone `static` methods are understood to be members of a Java class; lines commented "compile error" are kept as counterexamples and should not be uncommented when running.

Key point: **DA does not mean null-safety or business-validity**. A reference variable that is definitely assigned can still hold `null`; a field initialized to `0` by the JVM can still be unconfigured.

## 2. Definite Assignment: The Compiler's Rule

**Definite assignment (DA)** is an analysis mandated by Java language rules. Before reading the value of a **local variable** at a location, the compiler must determine that the variable **has definitely been assigned** on every relevant control path leading to the read site.

If this is not satisfied, Java rejects the code at **compile time**. This is not an optional IDE or plugin warning.

### 2.1. Assigning in One Branch Is Not Enough

```java
static int shippingFee(boolean express) {
    int fee;

    if (express) {
        fee = 50;
    }

    return fee; // Compile error: variable fee might not have been initialized
}
```

When `express == false`, the `if` branch is skipped. There is a path reaching `return fee` where the variable has not been assigned. Hence, the compiler rejects it.

Two fixes with different meanings:

```java
static int shippingFee(boolean express) {
    int fee = 0; // Convention: non-express fee is 0
    if (express) {
        fee = 50;
    }
    return fee;
}
```

Or:

```java
static int shippingFee(boolean express) {
    int fee;
    if (express) {
        fee = 50;
    } else {
        fee = 0;
    }
    return fee;
}
```

Both are valid Java. However, assigning `0` by default is only a valid business solution if `0` is genuinely the right shipping fee for the non-express case.

### 2.2. Assigning in Both Branches Is Valid

```java
static String formatStatus(boolean enabled) {
    String label;
    if (enabled) {
        label = "ACTIVE";
    } else {
        label = "INACTIVE";
    }
    return label; // Assigned on every path reaching here
}
```

At the join point after `if/else`, both true and false branches carry the fact "`label` has been assigned". The compiler can establish DA.

An equivalent way using the conditional expression:

```java
static String formatStatus(boolean enabled) {
    String label = enabled ? "ACTIVE" : "INACTIVE";
    return label;
}
```

There is no requirement to write the shortest form; what must be guaranteed is that **every path actually reaching the read has performed an assignment**.

### 2.3. `return` and `throw` Paths Do Not Need to Reach the Join Point

```java
static int requirePositive(int value) {
    int result;

    if (value <= 0) {
        throw new IllegalArgumentException("Must be positive");
    } else {
        result = value;
    }

    return result; // Valid: the unassigned path terminates abruptly
}
```

The `value <= 0` branch throws an exception and **never reaches `return result`**. Only the remaining path reaches the read site, and `result` is assigned on that path. The same applies to an early `return` branch.

**Do not unconditionally merge every branch into a join point.** The analysis must know which branches actually reach that node.

## 3. Local Variables, Parameters, Fields, and Array Elements

Java rules **differ by variable kind**:

| Variable kind | Initial value | Readable before explicit assignment? |
| --- | --- | --- |
| **Local variable in method/block** | No usable default value | No; must satisfy DA |
| **Method/constructor parameter** | Passed a value when invoked | Yes; parameters are considered assigned at body entry |
| **Instance field** | JVM assigns default value on object creation | Yes for ordinary fields; still risks using a wrong default |
| **`static` field** | Default value when class is prepared/initialized | Yes for ordinary fields; consider initialization timing and contracts |
| **Array element** | Assigned default value on array creation | Yes; must check index bounds, element value, and nullability |
| **Blank `final` field/local** | Constrained by special assignment rules | Must satisfy DA before reading and DU at assignment sites per Java rules |

Distinguishing examples:

```java
final class Counters {
    int amount;       // Defaults to 0
    String label;     // Defaults to null

    void show() {
        System.out.println(amount); // Valid, prints 0 if not otherwise assigned
        // System.out.println(label.length()); // Compiles, may throw NPE
    }
}

static void readArray() {
    int[] numbers = new int[2];
    String[] names = new String[2];

    System.out.println(numbers[0]); // 0
    System.out.println(names[0]);   // null
}
```

Meanwhile:

```java
static void readLocal() {
    int count;
    // System.out.println(count); // Compile error because not definitely assigned
}
```

A primitive field defaulting to `0` does not prove "configuration was loaded". An analyzer can check additional invariants such as "`configure()` must be called before `start()`", provided the tool has sufficient models and rules for that API.

### 3.1. Assigning `null` Still Counts as Assigned

```java
static int unsafeLength() {
    String message = null;      // Already assigned!
    return message.length();    // Can throw NullPointerException
}
```

Under DA, `message` is completely valid to **read**: it holds an explicitly assigned `null` value. The bug lies in the **object usage condition**, not in definite assignment state.

Hence, if an IDE displays `Possible null pointer dereference`, do not mistake it for "variable might not have been initialized". The two rule sets answer two different questions.

### 3.2. `final` Does Not Mean "Non-Null"

```java
static String describe(final String value) {
    return value.toUpperCase();
}
```

Parameter `value` is `final`, meaning code inside the method body cannot reassign the parameter, yet callers can still pass `null`. `final` constrains **reassignment**, not **value validity**.

For blank `final` fields, constructors or initializers are responsible for satisfying assignment rules before appropriate initialization completes:

```java
final class Ticket {
    private final int priority;

    Ticket(boolean urgent) {
        if (urgent) {
            priority = 10;
        } else {
            priority = 1;
        }
    }

    int priority() {
        return priority;
    }
}
```

If you remove the `else` branch without assigning `priority` along another path, the compiler rejects it because the blank `final` field is not definitely assigned when the constructor completes normally. Alongside DA, the compiler also enforces **definite unassignment (DU)** to forbid reassigning blank `final` variables in disallowed positions.

## 4. Reading Initialization State via Control Flow

A **control-flow graph (CFG)** describes statement blocks and control edges between them. For DA, we need to know which variables are definitely assigned upon **entering** and **leaving** each block.

Code:

```java
static int select(boolean fast) {
    int result;
    if (fast) {
        result = 100;
    } else {
        result = 200;
    }
    return result;
}
```

Can be represented as:

```mermaid
flowchart TD
    A["Entry: result unassigned"] --> B{"fast?"}
    B -->|"true"| C["result = 100"]
    B -->|"false"| D["result = 200"]
    C --> E["Join: result definitely assigned"]
    D --> E
    E --> F["return result: valid"]
```

If `result = 200` is removed, the false-branch edge enters the join in an unassigned state; at the join, `result` is no longer guaranteed assigned on **all** paths.

### 4.1. Must-Analysis: Merging via Intersection

To visualize the algorithm, consider the set of local variables currently **definitely assigned**. Let:

- `IN[B]`: set of variables definitely assigned upon entering basic block `B`.
- `OUT[B]`: set of variables definitely assigned upon leaving `B` along the corresponding edge.
- `GEN[B]`: variables definitely assigned within `B`, across appropriate completion paths of the block.

A simple model, without throwing expressions or intra-block branches, can be written:

```text
IN[B]  = intersection of OUT[P] over reachable predecessors P of B
OUT[B] = IN[B] union GEN[B]
```

**Why intersection?** A variable is "definitely assigned" only if it was assigned on **every reachable path**, not just one path. This is a **must** analysis. By contrast, querying "might the variable have been assigned on at least one path?" is a **may-analysis** and typically merges via union.

| Path reaching join | Variable `a` | Variable `b` |
| --- | --- | --- |
| Branch 1 | Assigned | Assigned |
| Branch 2 | Assigned | Unassigned |
| **After join (intersection)** | **Definitely assigned** | **Not guaranteed** |

In real code, assignments inside expressions may **fail to complete** due to exceptions, and boolean conditions can yield different facts for `true`/`false` edges. Thus, an accurate analyzer needs transfer functions aware of **control edges**, rather than merely flagging "block contains `=`".

### 4.2. A Concrete Reasoning Step

```java
static int total(boolean addTax) {
    int base = 100;
    int result;

    if (addTax) {
        result = base + 10;
    } else {
        result = base;
    }

    return result;
}
```

At entry after the two declarations, `base` is in the DA set and `result` is not. After the true branch, `result` is added; after the false branch, it is added as well. The intersection of both outgoing states contains `result`, so `return result` is valid.

This partly explains **why data-flow analysis cares about paths**. It does not simply count lines containing assignments; it checks whether assignments **cover all still-reachable predecessors**.

## 5. Subtleties: Short-Circuit Expressions, Branches, and Loops

### 5.1. `&&` and `||` May Skip the Right-Hand Operand

`&&` evaluates its right-hand side only if the left-hand side is `true`; `||` evaluates its right-hand side only if the left-hand side is `false`.

Illustrative **invalid** example:

```java
static int missingOnShortCircuit(boolean enabled) {
    int score;
    boolean accepted = enabled && ((score = 5) > 0);
    return score; // Compile error: enabled=false skips the assignment
}
```

If `enabled == false`, the right side of `&&` never runs, leaving `score` unassigned. An analyzer that merely spots `score = 5` in the same method would draw the wrong conclusion.

Conversely, inside a branch where the condition evaluated to `true`, Java can leverage constraints from the expression:

```java
static void printAssignedOnTrue(boolean enabled) {
    int score;
    if (enabled && ((score = 5) > 0)) {
        System.out.println(score); // Valid: true branch guarantees RHS executed
    }
}
```

Java's DA rules track **assignments relative to true/false outcomes of boolean expressions**, not strictly statement-by-statement sequentially. That is why short-circuit expressions require subtler analysis than a naive CFG model.

### 5.2. A Loop Might Execute Zero Times

```java
static int lastValue(int remaining) {
    int last;

    while (remaining > 0) {
        last = remaining;
        remaining--;
    }

    return last; // Compile error: remaining might be <= 0 initially
}
```

`last` cannot be proven assigned before `return` because the `while` condition may be false on the very first check.

One fix when a default value is acceptable:

```java
static int lastValue(int remaining) {
    int last = 0;
    while (remaining > 0) {
        last = remaining;
        remaining--;
    }
    return last;
}
```

Yet if `0` is not a valid result when there are no elements, the API should express that explicitly, e.g., with `OptionalInt` or an exception per contract. Initializing "just to satisfy DA" does not guarantee business correctness.

### 5.3. Loops and Fixed Points

In general CFG analysis, a loop has a back edge returning to the loop header. `IN/OUT` states must be updated until reaching a **fixed point** (*fixpoint*): further iterations do not change results.

In "definitely assigned variables" analysis, the domain of variable sets is finite for a given method and variable set. When designing the algorithm, carefully choose initial values and merge rules to ensure a safe solution; **never assume an assignment inside a loop body runs at least once**. The Java compiler follows DA rules specifically defined in the language specification, not necessarily matching a generic data-flow framework's pseudocode verbatim.

## 6. Exceptions Can Abort an Assignment Before Completion

Consider expression evaluation order in an assignment:

```java
int result = Integer.parseInt(text);
```

To assign `result`, Java must finish evaluating `Integer.parseInt(text)`. If the call throws `NumberFormatException`, the assignment **does not complete** along the exception path.

### 6.1. Two Paths from the Same Assignment

```java
static int parseOrZero(String text) {
    int result;
    try {
        result = Integer.parseInt(text);
    } catch (NumberFormatException error) {
        result = 0;
    }
    return result; // Valid: every path reaching here assigned it
}
```

The normal path from `parseInt` assigns `result`. The `NumberFormatException` path enters `catch` and assigns `result` as well. Uncaught exception types propagate outward; that path never reaches `return result`.

A conceptual CFG:

```mermaid
flowchart TD
    A["Entry: result unassigned"] --> B["Call parseInt(text)"]
    B -->|"Returns value"| C["Assign result = parsed value"]
    B -->|"NumberFormatException"| D["catch: assign result = 0"]
    B -->|"Other uncaught exception"| E["Exceptional exit from method"]
    C --> F["Join: result definitely assigned"]
    D --> F
    F --> G["return result"]
```

For an analyzer, the **success path** and **exception path** can carry different state sets. That is why tracking exception edges is essential when analyzing initialization, cleanup, and resources.

### 6.2. `finally` Cannot Rely on an Assignment That Might Not Finish

```java
static void report(String text) {
    int parsed;
    try {
        parsed = Integer.parseInt(text);
    } finally {
        // System.out.println(parsed); // Compile error: parsed might not have been initialized
        System.out.println("parse attempted");
    }
}
```

If `parseInt` throws an exception, `finally` still executes in normal Java control flow, and `parsed` has not received a value. Hence it cannot be validly read on all paths entering `finally`.

If you need to record success or failure, represent state explicitly:

```java
static void report(String text) {
    Integer parsed = null;
    try {
        parsed = Integer.parseInt(text);
    } finally {
        if (parsed == null) {
            System.out.println("not parsed");
        } else {
            System.out.println("parsed=" + parsed);
        }
    }
}
```

The second version **compiles** because `parsed` is assigned `null` at declaration. Still, `null` now means "no result yet", and using a wrapper creates nullability management obligations. To reflect success/failure more cleanly, use a dedicated result structure or place handling logic inside `try/catch`.

## 7. Differences Between Java Rules and Advanced Static Analysis

The two tool groups overlap in data-flow techniques, yet **differ in goals, scope, and semantics**.

| Aspect | Java compiler rules (`javac`) | Supplemental static analysis |
| --- | --- | --- |
| **Goal** | Verify code obeys language rules, including DA/DU | Detect bugs, nullability, contract-based initialization state, resources, taint, and logic errors |
| **Enforcement** | Relevant DA/DU violations cause **compile errors** | Usually emits warnings or build failures per project policy |
| **Scope** | DA/DU rules on variables and constructs specified by Java | Can track fields, object state, interprocedural calls, and libraries |
| **Inputs** | Java source, type system, control structures | Source/AST, bytecode, CFG, method models, annotations, configuration |
| **Inference** | Standardized language rules | Can use must/may analysis, abstract interpretation, path sensitivity, heuristics |
| **`null` value** | Assigning `null` satisfies DA for reference variables | Can warn on dereferencing a potentially `null` value |
| **Field default values** | Regular fields get JVM defaults; blank `final` has special rules | Can warn when a field has not received a business-meaningful value |
| **Error conclusion** | "This code is invalid under language rules" | "There may be a risky path/state under the tool's model" |
| **False positive** | DA errors should not be called bug-finder false positives: they are language validity rules | Can flag infeasible paths or miss framework preconditions |
| **False negative** | Not designed to catch all runtime bugs | Can miss bugs due to depth limits, library models, reflection, or heuristics |

Key point: **the compiler does not promise to prove every property of a program**. A method using only DA-compliant local variables can still dereference `null`, use a field in an invalid state, or pass untrusted data to a dangerous sink.

### 7.1. Valid Code That Is Still Dangerous

```java
final class ConnectionSettings {
    private String endpoint; // JVM defaults to null

    void connect() {
        System.out.println(endpoint.length()); // Valid at compile time
    }

    void configure(String endpoint) {
        this.endpoint = endpoint;
    }
}
```

If callers invoke `connect()` before `configure()`, a `NullPointerException` can occur. An analyzer with an object-lifecycle or nullability model can catch this. `javac` does not reject it because field `endpoint` has a language-valid default state of `null`.

A better design is **immutable initialization via constructor** with input validation:

```java
import java.util.Objects;

final class ConnectionSettings {
    private final String endpoint;

    ConnectionSettings(String endpoint) {
        this.endpoint = Objects.requireNonNull(endpoint, "endpoint");
    }

    void connect() {
        System.out.println(endpoint.length());
    }
}
```

The new structure eliminates the requirement to call `configure()` before `connect()`. `requireNonNull` enforces the contract immediately upon object creation.

### 7.2. Do Not "Fix" Warnings by Assigning Dummy Values

Suppose an analyzer warns `timeoutMillis` may still be 0 at an API call:

```java
final class ClientConfig {
    int timeoutMillis; // Defaults to 0, but application requires > 0

    void execute() {
        sendWithTimeout(timeoutMillis);
    }

    private void sendWithTimeout(int timeoutMillis) {
        // Illustrative example using config
    }
}
```

Adding `int timeoutMillis = 0;` **does not fix the root cause**: the value before and after is still 0. You must clarify the contract, valid default value, configuration order, or required parameter mechanism.

This demonstrates that "syntactically initialized" and "validly configured" are two distinct properties.

## 8. Bytecode and Compiled-Code Checkers

Once Java source compiles validly, mandatory DA rules were already checked during source compilation. In JVM bytecode, local variables are represented by **local-variable slots**, load/store instructions, and jump paths. The JVM verifier enforces **type safety and execution-frame state** rules—a mechanism distinct from the Java language's DA algorithm.

Bytecode analysis tools can further check:

- Whether a reference value can be `null` at a method call.
- Code patterns causing resource leaks along exception edges.
- Value/type consistency across branches, loops, and calls.
- Value chains from data sources to dangerous operations.
- Bugs in bytecode compiled from Kotlin, Scala, code generators, or other compilers, if supported by the tool.

**Do not assume a bytecode checker is supposed to "re-find" the exact local-variable DA errors `javac` already prevented in valid source.** Bytecode checkers typically solve broader or different problems from language-level DA; invalid bytecode can also be rejected separately by the JVM verifier.

This also explains why two tools both called "static analysis" report different warning sets: one checks Java source validity rules, while the other inspects post-compilation program representations and practical bug models.

## 9. Abstract States to Distinguish When Reading Reports

In a static analysis model, we may need to track multiple **independent** properties of the same variable:

| Property | Suggested abstract domain | Question |
| --- | --- | --- |
| **Assignment state** | `Unassigned` / `DefinitelyAssigned` / `MaybeAssigned` (illustrative model) | Has a value been assigned on all relevant paths? |
| **Nullability** | `Null` / `NonNull` / `MaybeNull` | Can the reference be `null`? |
| **Value range** | `[min, max]` or `Unknown` | Is the number within the allowed domain? |
| **Taint** | `Trusted` / `Untrusted` / `Unknown` | Did the value originate from an untrusted source? |
| **Resource state** | `Open` / `Closed` / `MaybeOpen` | Has the resource been closed on every exit path? |

For example, after:

```java
String token = null;
```

Variable `token` has state **assigned** and value **definitely `null`**. The two properties do not contradict: a standard analyzer can pass DA cleanly while a null-dereference rule flags an error if code calls `token.length()`.

After:

```java
int quantity = userInput;
```

The variable is assigned, yet its value range may be unknown and we do not yet know whether `userInput` is trusted. Thus an arithmetic or security check may still need further evaluation.

**Abstract interpretation** provides the foundation for representing these properties via approximate facts, combining and updating them over the CFG. Soundness/completeness of an analysis depends on its abstract domain, transfer functions, assumptions, and checked rules.

## 10. Difference Between "Rejected by DA" and "Potentially False Positive Warning"

This often causes confusion while fixing code.

### 10.1. Java Can Reject Code Even When the Author Knows an External Invariant

```java
static int pairedConditions(boolean flag) {
    int value;
    if (flag) {
        value = 10;
    }
    if (!flag) {
        value = 20;
    }
    return value; // Compiler can reject under DA rules
}
```

Humans can reason that either `flag` or `!flag` must hold, yet Java's DA rule system is not a general theorem prover for arbitrary relationships between two independent `if` statements. A clearer, easier-to-verify formulation is:

```java
static int pairedConditions(boolean flag) {
    int value;
    if (flag) {
        value = 10;
    } else {
        value = 20;
    }
    return value;
}
```

This is an **intentional limitation of language rules**. Never label it a "static analysis false positive" to demand bypassing a compiler error.

### 10.2. A Nullability Warning Can Be a Genuine False Positive

```java
static int lengthOrZero(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

At `input.length()`, the `input == null` branch already returned. If a tool warns "`input` may be `null` here" with no other path altering the reference, that finding can be a **false positive** caused by not tracking path constraints.

Check the key question: **Is there any feasible path reaching the call with `input == null`?** In this example, no. Unlike compiler DA errors, nullability rules are supplemental analyses and vary in precision.

### 10.3. Field State Warnings Require Checking Contracts

```java
final class Session {
    private String userId;

    void setUserId(String userId) {
        this.userId = userId;
    }

    void publish() {
        System.out.println(userId.length());
    }
}
```

Warning that `userId` may be `null` is reasonable if `new Session(); publish();` is possible. Yet if a framework guarantees `setUserId` is called before `publish`, an analyzer unaware of that contract may over-report. When triaging, look for **evidence of call order and framework configuration**, instead of automatically suppressing.

Even if the framework always calls the setter, the setter might still receive `null`. Complete evidence must verify **both ordering and values**.

## 11. Reading Initialization Warnings and Fixing Root Causes

An illustrative warning:

```text
Rule: FIELD_MAY_BE_UNINITIALIZED
Location: ConnectionSettings.java:17
Message: "endpoint" may still be null when connect() is invoked
Possible trace:
  new ConnectionSettings()
  -> connect()
  -> endpoint.length()
```

The rule name is illustrative; each tool uses its own IDs and inference methods.

A solid triage workflow:

1. **Identify variable kind:** local, parameter, field, static field, array element, or blank `final`?
2. **Separate rule type:** DA/DU compile error, nullability warning, unconfigured field, range analysis, or API state warning?
3. **Trace the real path:** which branches reach the read, which paths `return/throw` early, and are there exception/cleanup edges?
4. **Determine pre-read state:** assigned on all paths? Can it be `null`? Is there a default sentinel meaning unconfigured?
5. **Check sources and contracts:** does data come from constructor, setter, framework, reflection, dependency injection, loader, or a specific caller?
6. **Construct a counterexample:** which concrete input or call sequence triggers the bug? Did the tool make a false assumption producing an infeasible path?
7. **Fix root cause:** structure branches clearly, require constructor arguments, validate inputs, change state representation type, or adjust analyzer models.
8. **Verify:** recompile, add tests for risky paths, run rules in IDE/build/CI; suppress only with narrow scope and clear justification.

**Especially avoid** adding `= null` or `= 0` solely to silence a compiler error without checking whether those are valid values. That workaround lets code compile while remaining broken for business logic and harder to detect.

## 12. Where DA and Data-Flow Analysis Fit in a Java Workflow

| Stage | Primary checks | What results to address |
| --- | --- | --- |
| **Editor / IDE** | Java compiler diagnostics, analyzer plugin warnings | Fix DA/DU errors first; check value/path warnings while coding |
| **Maven/Gradle compile** | `javac` and language rules | DA/DU errors fail the build per compiler rules |
| **Static analysis in build** | Source or bytecode analysis, nullability, API rules, data flow | High-severity bugs, evidenced warnings, false-positive classification |
| **Pull request / CI** | Compiler + tests + static-analysis rules on unified scope | Block build errors and new findings per agreed policy |
| **Deep / scheduled analysis** | Interprocedural analysis, library models, historical reports | Subtle bugs and quality trends over time |

A conceptual pipeline:

```text
Edit Java code
    |
    v
Compiler syntax, type, and DA/DU checks
    |
    v
Advanced static analysis (source/bytecode)
    |
    v
Automated tests, review path-backed warnings
    |
    v
CI quality gate and merge decision
```

**The compiler is the baseline line of defense**, while supplemental static analysis evaluates properties beyond language validity. Some tools run during compilation; others need post-build bytecode; stages can be arranged differently depending on tooling.

Never use "`javac` compiled cleanly" to claim fields are definitely non-null, all configs are valid, or security data flows are verified.

## 13. Self-Check Exercises

### Exercise 1 — Distinguishing Compiler and Analyzer

For each snippet, state whether Java compiles it and what an advanced analyzer might need to check.

**Snippet A**

```java
static int a(boolean flag) {
    int result;
    if (flag) result = 1;
    return result;
}
```

**Snippet B**

```java
static int b(String value) {
    String text = null;
    return text.length();
}
```

**Snippet C**

```java
final class LimitHolder {
    int limit;
    int getLimit() {
        return limit;
    }
}
```

### Exercise 2 — Early Exit Branch

Is the following method valid under DA? Why?

```java
static int nonnegative(int n) {
    int answer;
    if (n < 0) {
        throw new IllegalArgumentException("negative");
    }
    answer = n;
    return answer;
}
```

### Exercise 3 — Loops

Why does this fail DA? Write two fixes with two different contracts:

```java
static int last(int count) {
    int value;
    while (count > 0) {
        value = count;
        count--;
    }
    return value;
}
```

### Exercise 4 — Assignments and Exceptions

Explain why `return parsed` is valid below:

```java
static int parseOrDefault(String input) {
    int parsed;
    try {
        parsed = Integer.parseInt(input);
    } catch (NumberFormatException error) {
        parsed = -1;
    }
    return parsed;
}
```

In the `report` example in Section 6.2, if you read `parsed` inside `finally` of a `try/finally` structure without a `catch` assigning a default, does Java accept it? Trace the path when `parseInt` throws an exception before the assignment completes.

### Exercise 5 — Finding a False Positive

An analyzer warns `input` may be `null` at `input.length()` in:

```java
static int size(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

Describe the condition that must hold for the warning to genuinely be a false positive. Can DA be cited to prove safety?

### Answer Hints

- **Exercise 1:** A does not compile because `flag=false` leaves `result` unassigned. B compiles because `text` was assigned `null`, yet `length()` will throw NPE. C compiles; field `limit` defaults to 0 and may not fit the configuration contract.
- **Exercise 2:** Valid; the `n < 0` path throws an exception, while the path reaching `return` assigned `answer = n`.
- **Exercise 3:** The loop may execute zero times. You can either (1) define a valid default value and initialize the variable, or (2) reject `count <= 0` and guarantee at least one iteration before using the result.
- **Exercise 4:** In `parseOrDefault`, the success path assigns `parsed`; the `NumberFormatException` path is caught and assigns `-1`, so `return` is valid. In `report` using `try/finally` without a compensating `catch`, `parseInt` can throw before assigning; `finally` still runs, so `parsed` is not definitely assigned and cannot be read there under DA.
- **Exercise 5:** The `input == null` branch already returned, so no path reaches `input.length()` with `null` unless something alters the reference. DA only proves a variable has a value, **not that it is non-`null`**; flow-sensitive nullability reasoning is required.

## 14. Key Takeaways

- **Definite assignment** is a mandatory Java rule: local variables must be definitely assigned before being read; blank `final` adds DA/DU constraints.
- **Parameters already have values at invocation**, while **fields and array elements have default values**; ordinary locals cannot be read before DA.
- **Assigned does not mean safe:** `null`, `0`, or type-valid values can still violate contracts.
- A DA analysis is a **must-analysis**: at join points, keep variables definitely assigned on **all** reachable paths. Exit branches, short-circuit expressions, loops, and exception edges all affect results.
- The compiler rejects DA errors per language specification; supplemental analyzers assess nullability, object state, value ranges, and security, and can produce false positives/false negatives.
- Read warnings by **variable kind, rule type, path, state at read point, preconditions, and business contract**; never assign dummy values just to silence warnings.

**Glossary:** definite assignment (DA), definite unassignment (DU), local variable, field default, must-analysis, may-analysis, CFG, control-flow join, exceptional edge, short-circuit evaluation, fixpoint, abstract interpretation, nullability, range analysis, bytecode verifier, false positive.

**Conceptual references in the Java specification:** Java Language Specification, Chapter 16 (*Definite Assignment*); Section 4.12.5 (*Initial Values of Variables*); branch control and expression evaluation rules in the JLS. Compiler rules are specified for Java and are not equivalent to a general bug checker.
