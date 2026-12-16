# Counterexamples and Inputs That Can Be Used to Reproduce Bugs

## Learning Objectives

After this lesson, you will be able to:

- Explain a **counterexample** in symbolic execution: an input model and path that can violate the property under check.
- Distinguish **path condition**, **error condition**, solver results **SAT/UNSAT/UNKNOWN**, and **concrete inputs** used for reproduction.
- Starting from a simple Java snippet, formulate path constraints, find a satisfying model, and verify it with a runnable test.
- Specify sufficient reproduction details beyond method parameters: code version, object/heap state, external data, configuration, time, environment, and execution schedule when needed.
- Classify warnings into true counterexamples, **spurious counterexamples** due to imprecise models, cases with no solution in the examined scope, and unproven cases.
- Connect symbolic execution with CFGs, data flow, abstract interpretation, Java bugs, and security risks to read warnings in the IDE, build, and CI.

This lesson belongs to the **Symbolic Execution** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module focuses on static analysis of Java source code and bytecode, from control flow, data flow, and abstract interpretation to bug detection rules, security, false positives, and integrating tools into development workflows. Here, the focus goes beyond simply receiving a warning: **pinpointing when, with what data, and along which path a problem can occur**.

## 1. What Is a Counterexample?

Suppose a method's requirement is **"never perform integer division by 0."** A tool may:

1. Treat input values as symbolic variables, e.g., `request = r`.
2. Follow Java branches and collect conditions to reach the division.
3. Append the condition that makes the denominator equal to 0.
4. Ask a **constraint solver** to find a value for `r` satisfying all conditions.
5. Use the found value to run the real program and check whether the error occurs.

A **counterexample** for a property `P` is a concrete case proving **`P` does not hold within the specified scope**. In program checking, a useful counterexample typically includes:

| Component | Question |
|---|---|
| **Violation point** | At which statement is the bug or requirement violated? |
| **Path** | At which branches must the true or false edge be taken? |
| **Path condition (PC)** | Which constraints must hold for that path to be feasible? |
| **Solution model** (*model*) | What values did the solver assign to symbolic inputs? |
| **Reproduction setup** | What object state, Java version, data, and environment are needed? |
| **Observed outcome** | Does the actual run violate the required property? |

**A counterexample produced by a solver is a candidate that must be interpreted according to program semantics.** If the analysis model simplifies Java, omits external state, or follows an infeasible path, a valid model solution may not trigger a bug when running the real program.

### Generic Warning vs. Counterexample

The message "`divisor` may equal 0" is a **suspicion**. The message "calling `costPerUnit(1)` through branches `request >= 1` and `request <= 3` reaches division with `divisor == 0`" carries **more concrete evidence**. Paired with a reproducing test and observed outcome, the team has a solid basis to confirm, fix, and prevent regressions.

## 2. Java Example: From Division-by-0 Warning to Reproducing Input

Consider the Java class:

```java
class Pricing {
    static int costPerUnit(int request) {
        if (request < 1 || request > 3) {
            return -1;
        }

        int divisor = request - 1;
        return 100 / divisor;
    }
}
```

For `request` in the range 1 to 3, the denominator is `request - 1`. With `request == 1`, integer division `100 / 0` causes Java to throw `ArithmeticException`.

A manual trace:

```text
Call: Pricing.costPerUnit(1)
request < 1             -> false
request > 3             -> false
passes check branch     -> continues
divisor = request - 1   -> 0
100 / divisor           -> ArithmeticException (division by zero)
```

Here the **minimal reproducing input in terms of parameter count** consists only of a single integer `request = 1`. No server, network data, or database assumptions are needed because the example depends only on the method parameter and Java division semantics.

### Constructing a Simplified CFG

```text
                         [Entry, request = r]
                                 |
                     [r < 1 || r > 3 ?]
                        /           \
                      true          false
                       |              |
                 [return -1]     [d = r - 1]
                                      |
                                  [100 / d]
                                      |
                                   [return]
```

The error path consists of the **false** edge of the input check and the state `d == 0` at the division. This is a combination of **control flow (CFG)** and **data flow**: `divisor` gets its value from `request - 1`.

## 3. Formulating the Path Condition and Violation Condition

Symbolic execution treats `request` as symbol `r` instead of immediately choosing a value like `1`. After the check branch, the tool accumulates constraints.

**Step 1 — condition to get past the early-return branch:**

\[
\neg(r<1 \lor r>3).
\]

By propositional logic and integer ordering, this is equivalent to:

\[
r\ge 1\ \land\ r\le 3.
\]

**Step 2 — symbolic value of the denominator:**

\[
d=r-1.
\]

**Step 3 — error-causing condition:**

\[
d=0.
\]

Combining them, the counterexample problem is:

\[
\underbrace{r\ge1 \land r\le3}_{\text{path}}
\quad\land\quad
\underbrace{(r-1)=0}_{\text{violation}}.
\]

The system has solution:

\[
\boxed{r=1}.
\]

This value is a **model** of the constraints. The solver may return the solution in its own representation; the user translates the solution into the Java call `Pricing.costPerUnit(1)` to reproduce.

### Role of the Path Condition

If we only asked "is there any `r` such that `r-1=0`?", we would also get `r=1` in this example. Yet in another program, the division could sit behind a condition that excludes that exact value. Thus, **conditions to reach the dangerous site must be combined with the violation condition**.

Example:

```java
static int safeDivision(int r) {
    if (r <= 1) {
        return 0;
    }
    return 100 / (r - 1);
}
```

Reaching the division requires `r > 1`, whereas dividing by 0 requires `r - 1 == 0`, i.e., `r == 1`. The system `r > 1 \land r == 1` is **unsatisfiable**. Semantics-accurate analysis can refute the division-by-0 suspicion at this statement.

## 4. SAT, UNSAT, and UNKNOWN: What Does the Solver Actually Answer?

In symbolic execution tools, constraints are typically sent to an **SMT solver** (*Satisfiability Modulo Theories*) or a suitable solver.

| Result | Meaning for the submitted constraint problem | Must not be interpreted as |
|---|---|---|
| **SAT** | At least one model satisfies the analysis model's constraints | Guaranteed to reproduce on every JVM and environment |
| **UNSAT** | No model satisfies **that constraint system**, assuming accurate solver conclusion | The entire program is proven bug-free |
| **UNKNOWN** | Solver established neither SAT nor UNSAT, e.g., due to processing limits, timeout, or theory support | Definitely safe or definitely buggy |

Illustrative SMT-LIB example using **32-bit signed bit-vectors** to model Java `int` for `costPerUnit`:

```smt
(set-logic QF_BV)
(declare-const request (_ BitVec 32))

; Path to division: 1 <= request <= 3 (signed comparisons).
(assert (bvsge request (_ bv1 32)))
(assert (bvsle request (_ bv3 32)))

; Denominator equals 0 under 32-bit bit-vector subtraction.
(assert (= (bvsub request (_ bv1 32)) (_ bv0 32)))

(check-sat)
(get-model)
```

This system can return `sat` with `request = 1`. This is a **condition-encoding model**, not Java code and not the result of having executed a solver inside this lesson. When analyzing multiple operations, the tool must encode Java's rules properly rather than assuming unbounded mathematical integers by default.

### Inspecting Limited UNSAT Results

If a tool returns UNSAT specifically for the constraint "take branch X then divide by 0," it only refutes **the queried error path within the encoded model**. A bug on another branch Y, an exception from a library call, or a bug caused by external data can still exist. If the tool has not traversed all paths, complete program safety cannot be inferred.

## 5. A Counterexample Must Be a Feasible Path, Not Just a Branch Sequence

Consider the Java code:

```java
static int classify(int x) {
    if (x > 10) {
        if (x < 0) {
            return 100 / 0; // An expression with an error if executed.
        }
    }
    return 1;
}
```

Syntactically and by types, the division expression here is valid; if executed, it throws `ArithmeticException`. Yet entering the inner branch in the same run requires simultaneously:

\[
x>10\quad\land\quad x<0,
\]

an **unsatisfiable** condition. An analyzer that only matches the pattern `100 / 0` without checking path conditions may warn at a place unreachable along the given branches.

Similarly, a tool may trace a **structurally valid** CFG edge sequence whose constraints along the chain **contradict one another**. Path existence in the CFG is only a necessary condition: **a path with a constraint solution compatible with real semantics is a valid reproduction candidate**.

### Two Levels of Feasibility

1. **Feasible in the symbolic model:** the solver returns SAT for the encoded constraints.
2. **Feasible in the real program:** corresponding Java runtime state and behavior actually traverse that path and violate the property.

The two levels align when the model is faithful enough to the program and the input state can be constructed. If the analysis over-approximated too broadly or omitted environmental preconditions, a SAT model can still become a **spurious counterexample** upon reproduction.

## 6. Turning a Solver Model into a Java Test Case

For `Pricing.costPerUnit`, concrete input `1` can be tested with **JUnit Jupiter (JUnit 5)**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class PricingTest {
    @Test
    void requestOneCurrentlyTriggersDivisionByZero() {
        assertThrows(
            ArithmeticException.class,
            () -> Pricing.costPerUnit(1)
        );
    }

    @Test
    void nearbyInputsShowTheBoundary() {
        assertEquals(-1, Pricing.costPerUnit(0));
        assertEquals(100, Pricing.costPerUnit(2));
        assertEquals(50, Pricing.costPerUnit(3));
        assertEquals(-1, Pricing.costPerUnit(4));
    }
}
```

**Note on test purpose:** `requestOneCurrentlyTriggersDivisionByZero` **reproduces the current buggy behavior**, not a fix acceptance test. Once business requirements are settled (e.g., whether `request==1` should be rejected with an informative exception or return a special value), add or update tests to assert **the expected behavior**. A test "expecting a bug" should not be kept as a permanent quality criterion.

### A Concise Reproduction Ticket

```text
Entry point:  Pricing.costPerUnit(int)
Version:      commit/build recorded by investigating team
Environment:  Java and corresponding project configuration
Input:        request = 1
Path:         request < 1: false; request > 3: false
State:        divisor = 0 before 100 / divisor
Observed:     ArithmeticException
Property:     No integer division by 0
Test:         PricingTest.requestOneCurrentlyTriggersDivisionByZero
```

For a real bug, record **filename, line number, and source version** alongside this template, as those details vary across projects and builds. Do not assume line numbers or Java versions from the example.

## 7. More Than Just an Integer: Counterexamples for Null and Compound Conditions

Consider:

```java
class DisplayName {
    static int length(String name, boolean useFallback) {
        if (name == null && useFallback) {
            return "Guest".length();
        }
        return name.length();
    }
}
```

Calling `name.length()` can throw `NullPointerException`. Yet the method already checks `name == null`, so why is there still a bug?

The path to `name.length()` must **not** take the early `return`:

\[
\neg(name=null \land useFallback).
\]

The error condition is:

\[
name=null.
\]

Combined:

\[
name=null\ \land\ \neg useFallback.
\]

A concrete input:

```java
DisplayName.length(null, false); // NullPointerException.
```

Whereas:

```java
DisplayName.length(null, true); // Returns 5.
```

In this example, **the counterexample is a tuple of values** `(name=null, useFallback=false)`; writing only "`name` can be null" is insufficient to identify the path. This is a strength of symbolic execution: linking logical conditions directly to the cause of the exception.

### Reproducing Test and Control Case

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class DisplayNameTest {
    @Test
    void nullWithoutFallbackThrows() {
        assertThrows(
            NullPointerException.class,
            () -> DisplayName.length(null, false)
        );
    }

    @Test
    void nullWithFallbackReturnsGuestLength() {
        assertEquals(5, DisplayName.length(null, true));
    }
}
```

One should not automatically "fix" this by always returning `0` when `name==null` without confirming the contract. One might require `name` to be non-null, change the condition to `if (name == null) ...`, or report an explicit input error; **a counterexample verifies behavior, it does not define business policy**.

## 8. Choice of Arithmetic Domain Determines Reproducibility

Java `int` is a **32-bit** signed integer with deterministic overflow semantics. If the solver uses mathematical integers `\mathbb Z` and ignores overflow, counterexamples or safety proofs may fail to match the JVM.

Example:

```java
static boolean wraps(int x) {
    return x + 1 < x;
}
```

With `x = Integer.MAX_VALUE`, `x + 1` becomes `Integer.MIN_VALUE`, so the expression returns `true`. Using unbounded mathematical integers, `x+1<x` is unsatisfiable; yet with Java's **32-bit bit-vectors**, a solution exists.

| Model | Constraint `x + 1 < x` | Conclusion |
|---|---|---|
| Unbounded mathematical integers without overflow | `x + 1` is always greater than `x` | UNSAT |
| Java `int` with 32-bit overflow | `x=Integer.MAX_VALUE` wraps addition around | SAT |

Therefore, when reproducing arithmetic counterexamples, verify whether the tool handles **signedness, bit width, overflow, integer division, casts, and implicit conversions** accurately relative to source/bytecode.

Additional Java details worth checking:

- **`long`** uses 64 bits and must not be encoded like 32-bit `int`.
- **`double`/`float`** have NaN, infinities, negative zero, and rounding rules; not identical to mathematical reals.
- **Integer division** truncates toward 0; e.g., `-3 / 2 == -1` in Java.
- **Unboxing** a `null` wrapper throws `NullPointerException`, even if the expression looks purely arithmetic.
- **Arrays** have finite length; negative indices throw `ArrayIndexOutOfBoundsException`, and accessing a `null` array reference can throw `NullPointerException`.

## 9. Reproducing Inputs Are Sometimes State, Not Just Parameters

A method may depend on field state, the heap, or prior operations:

```java
class Basket {
    private final java.util.List<String> items =
            new java.util.ArrayList<>();

    void add(String item) {
        items.add(item);
    }

    String first() {
        return items.get(0);
    }
}
```

The bug-triggering input for `first()` is not an argument because the method **takes no parameters**. The state needed to reproduce is **the `items` list being empty**, e.g.:

```java
Basket basket = new Basket();
basket.first(); // IndexOutOfBoundsException.
```

And a control case:

```java
Basket basket = new Basket();
basket.add("pen");
String first = basket.first(); // "pen"
```

The symbolic model may need the constraint:

\[
items.size()=0
\]

at the call site `get(0)`. If the solver only returns "`items.size() == 0`," the investigator must construct a **sequence of operations** leading to that state. When state originates from a database, cache, or interprocedural calls, generating reproduction data is much harder than supplying a single `int` variable.

### Data Structures with Aliasing

If two parameters point to the same object, the model must preserve **alias** relations. If the tool allocates two distinct objects when the real program shares one, field mutations along one path may not reflect accurately on another.

For example, a counterexample may require "`a == b` are the same reference" rather than just listing fields of `a` and `b`. With arrays, lists, maps, and nested structures, a complete reproduction model must specify **which objects are allocated, which pointer relations exist, element values, and operation order**.

## 10. Reproduction Environment and Nondeterministic Dependencies

Argument values are not always sufficient. A quality reproduction ticket should record conditions that can affect the execution path:

| Condition group | Practical example | How to stabilize tests |
|---|---|---|
| **Code version** | Commit containing buggy logic, corresponding bytecode | Record build identifier, test exact artifact |
| **Java & library versions** | Library APIs and behaviors, language level | Record JDK/runtime and dependency versions |
| **Configuration** | Feature flags, environment, system properties | Set test configuration explicitly |
| **Time, time zone** | Expiration or date logic | Inject `Clock` or controllable time source |
| **Locale, encoding** | Number/date parsing, string matching | Set `Locale` and charset if relevant |
| **External data** | Database, files, HTTP responses, cache | Use fixtures, mocks, or isolated environments |
| **Randomness** | ID generation, random choices | Use a seed or controllable random object |
| **Concurrency** | Race conditions, thread schedules, locks | Record event ordering, synchronization barriers, appropriate stress tests |

You do not need to record everything for every bug. Record only assumptions and dependencies that can affect the outcome, sufficiently for others to rerun. A report saying "it failed on my machine" without required state is rarely a useful reproduction.

### Example with Time

```java
import java.time.Clock;
import java.time.Instant;

class Expiry {
    static boolean expired(Instant deadline, Clock clock) {
        return !Instant.now(clock).isBefore(deadline);
    }
}
```

Here, symbolic inputs can be `deadline` and current time. To reproduce independently of the real machine clock:

```java
Clock fixed = Clock.fixed(
    Instant.parse("2026-01-01T00:00:00Z"),
    java.time.ZoneOffset.UTC
);

boolean result = Expiry.expired(
    Instant.parse("2025-12-31T23:59:59Z"),
    fixed
); // true
```

Instead of relying on system time, the test supplies a fixed `Clock`. For security bugs involving token expiration, access locks, or session lockout rules, stabilizing time helps separate logic bugs from environmental drift.

## 11. Generating Counterexamples from Requirements, Assertions, and Error Paths

In symbolic execution, a general formulation is:

\[
\text{Counterexample constraints}
=PC\land\neg P,
\]

where `PC` is the path condition and `P` is the desired property at the check point. If `PC\land\neg P` has a solution, we have a candidate violating `P` on the path under consideration.

Not every property is expressed via Java's `assert` statement. Properties can be:

- No division by 0.
- No method invocation on a `null` reference.
- Array indices always within bounds.
- Output does not violate a business postcondition.
- Untrusted data does not reach a sensitive operation without required validation.
- Resources do not remain open on return or exception paths, per the analyzed contract.

### Do Not Confuse Java `assert` with Always-Enabled Checks

```java
static int normalize(int x) {
    assert x >= 0 : "negative";
    return x;
}
```

Java's `assert` statement is **typically disabled by default** at runtime unless assertions are enabled (e.g., via JVM option `-ea`). A symbolic tool may treat `x >= 0` as a condition to prove, yet a reproducing test relying on `AssertionError` must specify **assertions enabled**. Do not describe `normalize(-1)` as "always throws" while ignoring this configuration.

In JUnit, framework methods like `assertEquals` and `assertThrows` execute as normal framework checks, independent of Java's `assert` keyword toggle mechanism.

### Security Contract Example

Consider code intentionally written with a loose authorization condition:

```java
static boolean canDelete(boolean isAdmin, boolean isOwner) {
    return isAdmin || isOwner;
}
```

If the business requirement is **"only administrators may delete,"** the tool checks the property:

\[
canDelete\Longrightarrow isAdmin.
\]

To find a violation, solve:

\[
(isAdmin\lor isOwner)\land\neg isAdmin.
\]

The solution `isAdmin=false`, `isOwner=true` is a counterexample against the **stated requirement**. Yet if the real policy allows owners to delete, it is **not a bug**. Tools can evaluate correctness only when **specification `P` matches system intent**. Reproducing inputs confirm behavior; humans must confirm the contract.

## 12. Why Do Spurious Counterexamples Occur?

A **spurious counterexample** is a case allowed by the model that violates a property, yet **no corresponding concrete behavior exists in the real program's scope**. It can arise from:

- **Merging states too early:** an abstract domain merges values from branches, producing impossible combinations.
- **Losing correlations between variables:** the tool knows `x` and `y` lie in some intervals but drops the constraint `x == y`.
- **Overly broad library models:** the tool assumes a method can return `null` even though its contract guarantees non-null.
- **Inaccurate alias or heap modeling:** the model treats two references as independent when they actually share the same object, or vice versa.
- **Encoding diverging from Java semantics:** ignoring `int` overflow, Unicode differences, unboxing, exceptions, or evaluation order.
- **Insufficient environmental constraints:** the solver assigns a state that cannot be constructed via public APIs or valid configurations.

### Example of Lost Correlation

```java
static boolean impossible(int x) {
    int y = x;
    return x != y;
}
```

There is no write between `y=x` and `x!=y`. The result is always `false`. If an analysis stores only independent intervals for `x` and `y`, it may treat `x=0`, `y=1` as possible and warn "the true branch can occur." This is a **spurious state** because it violates the assignment `y=x`.

A symbolic model **preserving the equation `y=x`** submits the condition:

\[
y=x\land x\ne y,
\]

receiving `UNSAT`. The contrast illustrates the value of relational analysis and of **verifying counterexamples against real paths**.

### How to Handle Spurious Counterexamples

1. Read the full **path** and model, not just a single input number.
2. Attempt reproduction on the exact reported code and environment.
3. Look for missing constraints: variable relations, branch conditions, library contracts, heap state.
4. Where possible, **refine the model** and re-solve (*refinement*).
5. Document reasons clearly when classifying a false positive; do not dismiss an entire warning category because of one wrong example.

In techniques such as **counterexample-guided abstraction refinement (CEGAR)**, the conceptual loop is: analyze with an abstract model → obtain a counterexample → check feasibility → if spurious, refine the model → re-analyze. CEGAR is an engineering framework; not every Java tool uses it.

## 13. Not Every Path Can Be Solved: Practical Limits

Symbolic execution improves the ability to produce evidence-backed counterexamples, yet faces several challenges:

| Limit | Cause | Impact on reproduction |
|---|---|---|
| **Path explosion** | Many `if`s, loops, calls cause path counts to grow rapidly | Tool may explore only a subset of paths |
| **Unbounded loops** | Cannot unroll all iteration counts | Uses unroll limits, summaries, or invariants; counterexamples apply only within examined scope |
| **Libraries, native code, reflection** | Missing source or full semantics | Must use models/summaries; risk of inaccuracy |
| **Heap, aliasing, large objects** | Complex structures and pointer relations | Model may be hard to materialize as constructible Java state |
| **Concurrency** | Thread schedules, memory model, races | A single set of input values is insufficient to reproduce |
| **Strings, regex, floating-point** | Hard solver theories | May return UNKNOWN or consume heavy resources |
| **External environment** | Files, databases, network, time | Requires fixtures and reproduction setup |

**Finding no counterexample within the explored bound does not prove correctness.** When exploring only paths with up to `k` loop iterations, report the scope as "bounded" rather than claiming all runs are safe.

### Symbolic Execution and Concolic Execution

**Pure symbolic execution** represents inputs symbolically and explores path constraints. **Concolic execution (concrete + symbolic)** both executes a concrete input and tracks symbolic expressions; it then negates a branch condition and uses a solver to generate a new input to explore another path.

Example with `Pricing.costPerUnit`:

1. Start with `request=2`, running to the safe division.
2. Record branch conditions and expression `request-1`.
3. Seek another input steering toward state `divisor=0`.
4. Solver proposes `request=1`.
5. Rerun with `1` to observe `ArithmeticException`.

This illustrates the workflow; a real concolic engine also needs exploration strategies, path management, library summaries, and time budgets.

## 14. Workflow from a Warning to a Reproducible Counterexample

A practical workflow when triaging warnings from a Java static analysis tool:

**Step 1 — identify the property.** Does the warning concern null dereference, out-of-bounds, division by 0, cast, resource leak, or a security policy? Write down clearly what counts as a violation.

**Step 2 — find the entry point and scope.** Is this a direct method call, a request-handling controller, a background worker, or a branch reached after several calls?

**Step 3 — reconstruct path and constraints.** Record `if`, `switch`, loops, `null` checks, and data formulas; do not forget early `return` branches blocking paths to the bug.

**Step 4 — find a model.** For satisfiable problems, obtain a candidate input or state. Distinguish SAT, UNSAT, UNKNOWN; record solver assumptions and exploration scope.

**Step 5 — concretize.** Turn the model into constructible Java values, objects, arrays, strings, files, database records, configuration, and call sequences.

**Step 6 — run to confirm.** Add a reproducing test, observe the exception, return value, or postcondition violation; keep the exact code revision and environment.

**Step 7 — minimize the counterexample.** When there is lots of data, try shrinking values, operation counts, and related state while preserving the bug. A minimal counterexample helps read the path and find the root cause.

**Step 8 — confirm policy and fix.** A counterexample proves behavior, but what to fix depends on the specification. Add tests for the **expected** outcome, fix the code, and rerun tests/analysis.

**Step 9 — report with appropriate confidence.** Classify as reproducible true positive, model-induced false positive, insufficient data, or unverified warning. For security issues, avoid putting real data or sensitive information in public reports.

### Short Report Template

```text
Warning ID:       <rule or finding>
Property:         <what must always hold>
Error site:       <method, line, code version>
Entry point:      <API/call and preconditions>
Path:             <true/false branches, loops>
Path condition:   <logical expression>
Error condition:  <violating condition>
Solver/model:     <SAT/UNSAT/UNKNOWN; values if SAT>
State:            <heap/database/file/config/thread schedule if needed>
Reproduction:     <test code or concrete steps>
Observed result:  <exception/value/behavior>
Conclusion:       <confirmed/unconfirmed/false positive>
Recommendation:   <fix per contract, regression test>
```

In the IDE, developers can jump from a warning to the relevant method. In build or CI, retaining the model, commit, fixtures, and a regression test helps other team members verify the issue and prevent regressions. **Severity** alone should not be treated as proof that a concrete reproducing input exists.

## 15. Self-Check Exercises

The following exercises use Java semantics and assume snippets belong to a valid class. Determine paths, constraints, reproducing inputs, or reasons why no counterexample exists.

### Exercise A — Division by 0 After Guard Branch

```java
static int a(int n) {
    if (n < 2) {
        return -1;
    }
    return 10 / (n - 2);
}
```

Question: for the path through division, what condition must hold? Is there an input causing division by 0?

### Exercise B — No Solution

```java
static boolean b(int n) {
    if (n > 100) {
        return n < 0;
    }
    return false;
}
```

Question: is there any input making the method return `true`?

### Exercise C — Counterexample Requiring Two Parameters

```java
static int c(String text, boolean skip) {
    if (text == null && skip) {
        return 0;
    }
    return text.length();
}
```

Question: give an input tuple causing `NullPointerException`.

### Exercise D — Java Overflow

```java
static boolean d(int x) {
    return x + 1 < x;
}
```

Question: is there an input yielding `true`? Why might a mathematical integer model give a different answer?

### Exercise E — Heap State as Input

```java
static String e(java.util.List<String> names) {
    return names.get(0);
}
```

Question: besides `names != null`, what state is needed for `IndexOutOfBoundsException`? Suggest a reproducing case.

### Exercise F — Proving a Branch Unreachable

```java
static boolean f(int x) {
    int y = x + 1;
    if (x > 0 && x < 10) {
        return y == 0;
    }
    return false;
}
```

Question: given path condition `1 <= x <= 9`, is there any input making `y==0`? Does overflow need to be considered in this range?

### Exercise G — SAT Is Not Yet a Complete Reproduction

A tool reports "`cache.get(key)` may return `null`" and the SAT model states `key="A"`. At runtime the cache is populated only during startup initialization, which the tool skipped. What additional information must be gathered to confirm the warning?

### Exercise H — Choosing an Appropriate Conclusion

Solver returns `UNKNOWN` after analyzing 30 paths; no test has reproduced the bug. Can we conclude "no bugs" or "bug definitely exists"? What should be done next?

### Exercise I — Distinguishing Counterexamples and Specifications

In `canDelete(isAdmin, isOwner)` from section 11, if the policy allows **administrators or owners** to delete, is `(false,true)` still a counterexample to the real policy?

### Answers and Explanations

| Exercise | Answer |
|---|---|
| **A** | Reaching division requires `n >= 2`; denominator is 0 when `n - 2 == 0`, so **`n=2`** is a counterexample and triggers `ArithmeticException`. |
| **B** | **No**. The path returning true requires `n>100 \land n<0`, which is unsatisfiable. `UNSAT` for this path does not automatically prove other program properties. |
| **C** | **`(text=null, skip=false)`**. Because the early-return branch runs only when both `text==null` and `skip==true`. |
| **D** | **`x=Integer.MAX_VALUE`**. In Java `int`, adding 1 overflows to `Integer.MIN_VALUE`; over `\mathbb Z` without overflow, `x+1<x` has no solution. |
| **E** | Requires a **non-null but empty** list. For example, `e(new java.util.ArrayList<>())` causes `IndexOutOfBoundsException`. |
| **F** | **No** on the selected path: `x` is 1 to 9, so `y` is 2 to 10, never 0. No overflow occurs in this numeric range. |
| **G** | Must know cache state at the call site, initialization mechanism, prior mutations, environment, path to `get`, and whether `key="A"` can truly be absent. A SAT model for `key` alone is insufficient. |
| **H** | **Conclude neither direction**. UNKNOWN is unresolved; expand or adjust scope, check the model, add constraints/tests, or manually review critical paths. |
| **I** | **No**. That input still makes the function return true, yet it complies with the new policy. A counterexample has meaning only relative to **the property being proven**. |

## 16. Checklist Before Closing a Warning with a Counterexample

- **Is the specification clear?** What counts as an error and what is permitted?
- **Has the path been described?** Are branch conditions, early `return`s, loops, and exception conditions included?
- **What did the solver actually return?** SAT, UNSAT, or UNKNOWN; within what scope were constraints solved?
- **Does the model match Java semantics?** Bit width, overflow, nullness, arrays, heap, strings, library calls, and evaluation order.
- **Can the input be constructed?** Parameter values, object structures, database/cache/file state, code version, configuration.
- **Is there a reproducing test on a real JVM?** Does the observed result match the exact point and violation type stated by the rule?
- **Could this be a spurious counterexample?** Did the model drop correlations, aliasing, or environmental preconditions?
- **Is there a test for the expected behavior after fixing?** Not just keeping a test proving the old bug.
- **Is the report transferable?** Others need sufficient evidence to repeat and evaluate it without relying on the author's machine.

**Key takeaway:** a good counterexample in symbolic execution is **the bridge from a static warning to verifiable behavior**: a path, constraint set, input model, and corresponding reproduction. `SAT` supplies a bug candidate **in the model**, `UNSAT` refutes the **examined** constraints, and `UNKNOWN` yields no conclusion. To confirm a real Java bug or security risk, one must preserve accurate semantics and environmental state, reproduce on real code, and compare against system requirements.
