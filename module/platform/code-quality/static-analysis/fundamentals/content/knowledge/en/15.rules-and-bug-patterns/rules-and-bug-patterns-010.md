# Reading Noncompliant Examples, Compliant Examples, and Rule Applicability Conditions

## Learning Objectives

Documentation for a static analysis rule usually comes with two code snippets: a **noncompliant example** (*noncompliant/violating example*) and a **compliant example** (*compliant example*). They help recognize a bug pattern, yet **they are not the complete definition of the rule**. Applying it accurately to real Java code requires reading *code-type scope*, *API contracts*, *path conditions*, *exceptions*, *data/resource ownership*, and *what the analyzer can actually prove*.

This lesson belongs to the **Rules and Bug Patterns** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module, aimed at understanding static analysis on Java source code and bytecode—from CFGs and data flow to abstract interpretation, bug/security detection, false-positive handling, and integrating rules into the IDE, build, and CI.

After this lesson, you can:

1. Read a rule as a **conditional contract** rather than memorizing a syntactic pattern.
2. Analyze a noncompliant example by its **error-triggering execution path** and a compliant example by its **protective invariant**.
3. Accurately determine **when a rule applies**, when a case falls out of scope, and when a tool lacks enough evidence to conclude.
4. Identify factors that alter outcomes: statement order, exception edges, aliasing, method summaries, ownership, taint sources/sinks, and configuration.
5. Distinguish **true positive**, **false positive**, **false negative**, and **unanalyzed / inconclusive**.
6. Build a checklist and test matrix to evaluate a Java rule warning in the IDE, build, and CI.

## 1. Do Not Confuse "Documentation Examples" with "Rule Trigger Conditions"

Suppose a tool's documentation says:

> Resource opened but not closed.

and shows an unclosed `BufferedReader`. One cannot conclude from that alone a naive rule saying "whenever `newBufferedReader` appears without the word `close` in the same method, emit a warning."

In practice, the conclusion depends on these questions:

- Was the resource **successfully created**?
- Does this method hold the **right and obligation to close** the resource, or was ownership transferred away?
- Is there a **normal or exceptional exit path** where the resource is neither closed nor transferred?
- Does closing happen **via a helper, wrapper, or try-with-resources**?
- Does the analyzer model the API accurately and see interprocedural call paths?

A noncompliant example in documentation proves only **one case** satisfying the reporting condition. A compliant example demonstrates **one way** to avoid or resolve the issue. Between the two lie many cases with different applicability conditions.

### 1.1. Framework for Reading a Rule Completely

| Element | What to extract while reading | Verification questions |
| --- | --- | --- |
| **Name/ID/version** | Exact rule, implementation, and configuration? | Did the rule change semantics between versions? |
| **Purpose** | Kind of defect or property ensured | Avoiding NPE, leak, or SQL injection? |
| **Scope** | Source, bytecode, files, classes, methods, data types/APIs | Does the rule inspect only known resource types or every `AutoCloseable`? |
| **Applicability precondition** | Condition required before evaluating violation | Is the caller responsible for closing the resource? |
| **Violation condition** | Which path/operation breaks the contract | Is there a feasible path through `readLine` exiting unclosed? |
| **Noncompliant example** | Concrete case proving the issue | Which input triggers the error path? |
| **Compliant example** | How the contract is satisfied within stated scope | Does the fix also cover exception paths? |
| **Exceptions & transfers** | Acceptable cases that resemble the bug pattern | Is returning a resource to an obligated caller valid? |
| **Analysis limits** | What the tool does not model or cannot prove | Does it analyze across methods/aliases/reflection? |
| **Warning handling** | Fix code, add contract, refine model, review, or suppress | Is there evidence of a real violating path? |

**Severity is not proof that a bug occurred.** Severity describes impact/priority under tool policy; *confidence* and path feasibility are separate questions.

## 2. Primary Illustrative Rule: Potential Resource Leak

We construct a **conceptual rule** named `RESOURCE_NOT_RELEASED` to focus on how to read rules, without tying it to any real product or official rule ID. Intent:

> If a method acquires ownership of a closeable resource, it must not leave its scope of responsibility along a feasible execution path without attempting to close or validly transferring ownership.

A simplified logical sketch:

```text
Violation on path p if:
    acquired(r, p)
    AND callerOwns(r, p)
    AND exitsScope(p)
    AND NOT closedOrTransferredAsContracted(r, p)
```

This is purely a **teaching formula**: a specific analyzer might check *must-close* obligations, verify `close()` on all paths, classify resources by API type, or support dedicated ownership annotations.

### 2.1. Noncompliant Example

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ResourceRuleExamples {
    private ResourceRuleExamples() {}

    // Noncompliant example: resource is opened yet never closed.
    public static String firstLineUnsafe(Path path) throws IOException {
        BufferedReader reader =
                Files.newBufferedReader(path, StandardCharsets.UTF_8);
        return reader.readLine();
    }
}
```

`Files.newBufferedReader` returns an open `BufferedReader` upon success; the caller is normally responsible for closing this resource. `readLine()` reads data and **does not automatically close** the reader. When the method returns, the local reference `reader` goes out of scope without `close()` or a resource-transfer protocol.

Path-by-path analysis:

| Path | `newBufferedReader` | `readLine` | Reader closed? | Evaluation |
| --- | --- | --- | --- | --- |
| Open fails and throws exception | Did not return a reader | Does not run | No owned reader acquired | Not a leak of this reader |
| Open succeeds; read succeeds | Reader allocated/opened | Returns line or `null` at EOF | **No** | **Violation** |
| Open succeeds; read throws `IOException` | Reader opened | Throws exception | **No** | **Violation on exceptional path** |

One does not need to know the exact file contents to spot the normal violating path. Yet when a tool warns, still verify whether the **API actually creates a close-requiring resource**, whether the caller is the owner, and what contract governs the reader leaving scope.

### 2.2. Building the CFG of the Noncompliant Example

```mermaid
flowchart TD
    E([Entry]) --> O{"Files.newBufferedReader succeeds?"}
    O -- "no; IOException" --> NO["Exit; no resource acquired"]
    O -- "yes: reader OPEN" --> R{"reader.readLine()"}
    R -- "normal" --> N["Return line; reader still OPEN"]
    R -- "IOException" --> X["Exit via exception; reader still OPEN"]
    N --> V["Path leaves close obligation unmet"]
    X --> V
```

**Core point of the rule:** the obligation begins only after the method **receives an open resource**. A rule should not demand closing a resource that was never successfully created.

## 3. Compliant Example: try-with-resources

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class SafeResourceUsage {
    private SafeResourceUsage() {}

    public static String firstLine(Path path) throws IOException {
        try (BufferedReader reader =
                     Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            return reader.readLine();
        }
    }
}
```

`try-with-resources` is designed in Java to **call `close()` automatically** upon exiting the `try` block, whether the body returns or throws an exception. When compiled, the compiler emits corresponding cleanup logic; thus a bytecode analyzer observes closing paths where source shows only a `try` header.

| Path | Reader opened successfully? | Executes `close()` on block exit? | Conclusion |
| --- | --- | --- | --- |
| Open fails | No | No unacquired resource to close | Compliant |
| Read succeeds and `return` | Yes | **Yes** | Close-call obligation fulfilled |
| Read throws `IOException` | Yes | **Yes** on block exit | Close-call obligation fulfilled |
| `close()` itself throws exception | Yes | **Attempted** | Check contract and close failure handling; not "never closed" |

**Distinguish "attempts to call `close()`" from "closes successfully."** If `close()` itself throws an exception, one cannot conclude from `try-with-resources` syntax alone that every OS resource was definitely freed. Yet for typical rules checking **whether closing was invoked on all paths**, this code satisfies the obligation. Java also supports **suppressed exceptions** when both the `try` body and `close()` throw.

### 3.1. Why Not Just Append `close()` at the End of the Method?

```java
static String stillUnsafe(Path path) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);
    String line = reader.readLine(); // May throw IOException.
    reader.close();                  // Skipped if readLine throws.
    return line;
}
```

The successful read path closes, yet the exception edge between `readLine()` and `close()` bypasses cleanup. A **compliant example** must handle the paths considered by the rule, not just illustrate a happy-path execution.

One can use `finally`:

```java
static String usingFinally(Path path) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);
    try {
        return reader.readLine();
    } finally {
        reader.close();
    }
}
```

For `AutoCloseable`/`Closeable`, `try-with-resources` is usually cleaner and handles closing exceptions per standard Java semantics. The `finally` snippet illustrates exit-path control, though it is not completely identical to `try-with-resources`'s *suppressed exceptions* behavior.

## 4. Applicability Conditions: Not All Code Lacking `close()` Violates the Rule

A rule is accurate only when it knows **who bears closing responsibility**.

### 4.1. Transferring Ownership to the Caller

```java
static BufferedReader openForCaller(Path path) throws IOException {
    return Files.newBufferedReader(path);
}
```

If the API contract states clearly that **the caller receives the reader and must close it**, returning the unclosed resource here is an **intentional ownership transfer**, not necessarily a leak in `openForCaller`.

The caller fulfills its responsibility:

```java
static String load(Path path) throws IOException {
    try (BufferedReader reader = openForCaller(path)) {
        return reader.readLine();
    }
}
```

However, **merely using `return` does not prove ownership is safely managed across the whole application**. A clear contract at the receiver and actual cleanup paths are needed. An analyzer unaware of ownership transfer may report a false positive at `openForCaller`; conversely, an analyzer assuming "every return is a safe transfer" may miss leaks at callers.

### 4.2. Resource Parameter Owned by the Caller

```java
static String readFromBorrowed(BufferedReader reader) throws IOException {
    return reader.readLine();
}
```

This example is **not automatically noncompliant** because `readFromBorrowed` may merely **borrow** the reader to read and return control to the caller. If the contract is borrowing, this method **should not close it**: the caller may still need it after the call returns.

Yet if the API is explicitly defined as "takes ownership and must close," the exact same body becomes a violation. That is why **identical source code under different applicability conditions** yields opposite conclusions.

### 4.3. Not Every `AutoCloseable` Has the Same Leak Cost

Some objects implement `AutoCloseable` where `close()` has negligible resource-management effect; some APIs have lifecycles managed by a framework. Real rules often rely on API lists, summaries, or framework conventions rather than assuming every `AutoCloseable` causes a severe leak.

Examples:

- **File-backed readers** can hold OS file handles and must be closed properly.
- **Framework-provided `InputStream`s** may be owned by the framework; closing them unilaterally can break the protocol.
- **In-memory-only readers** may have less severe `close` semantics; still, do not ignore API contracts because of that.

**Never use `System.gc()` as a resource-management strategy.** The garbage collector gives no guarantee of timely handle release; resource ownership must be designed explicitly.

## 5. A Three-Part Reading Workflow: Noncompliant – Compliant – Applicability

For `RESOURCE_NOT_RELEASED`, we can compile a "rule profile":

| Question | Answer extracted from examples |
| --- | --- |
| **What is the resource?** | `BufferedReader` opened from a file |
| **When does the obligation start?** | After `Files.newBufferedReader` returns an open reader |
| **Who is responsible?** | The method owning the reader, unless ownership is explicitly transferred |
| **Hazardous action?** | Leaving scope while resource remains open and untransferred |
| **Violating paths?** | Normal `return` and `readLine` throwing an exception in the unsafe version |
| **Invariant of compliant example?** | Every exit from `try` after acquiring the reader attempts `close()` |
| **Valid exceptions?** | Returning resource to caller per ownership contract, or borrowing unowned resource |
| **Info analyzer needs?** | Acquisition APIs, CFG/exception edges, close/helper calls, aliases, ownership |
| **Triage evidence?** | Trace from open to exit; presence/absence of close/transfer on real paths |

### 5.1. A Reusable Decision Flowchart

```mermaid
flowchart TD
    A["Rule warning encountered"] --> B{"Is code within rule scope and APIs?"}
    B -- "No" --> N["Not applicable per rule contract"]
    B -- "Yes" --> C{"Does applicability precondition hold?"}
    C -- "No" --> N
    C -- "Yes" --> D{"Feasible path violating postcondition?"}
    D -- "Yes, with evidence" --> V["True positive: fix bug"]
    D -- "No, proven" --> F["False positive if tool still reports"]
    D -- "Undetermined" --> U["Unknown: check model, limits, gather evidence"]
    V --> R["Add tests/contracts and regression check"]
    F --> R
    U --> R
```

This workflow applies to nullness, resource leaks, security taint, invariants, and many other rules. "True positive" here denotes cases where the warning genuinely describes a **feasible error path** under the evaluated contract and scope, not merely because the tool printed a warning.

## 6. Distinguishing Three "Not Reported as a Violation" Cases

An absence of warnings can stem from very different reasons:

| Case | Meaning | Example |
| --- | --- | --- |
| **Compliant** | Code is in scope and **satisfies the contract** | Reader closed via try-with-resources on relevant paths |
| **Not applicable** | Rule precondition/scope does not hold | Method only reads a reader **borrowed** from caller per contract |
| **Not analyzed / inconclusive** | Tool lacked data, skipped the rule, or could not decide | Callee containing `close` absent from call graph, or job timed out |

If a rule did not run because a package was excluded, **that is not proof the code is compliant**. Conversely, compliant code may still be flagged by a tool whose model lacks information, creating a **false positive**.

A tool doc snippet may be labeled "Compliant Solution" because it fixed the contract locally. When applying it to a project, ensure **inputs and surrounding conditions still match the example's assumptions**.

## 7. Second Rule-Reading Exercise: Null Dereference

To see that the workflow is not tied to resources, consider a conceptual rule `POSSIBLE_NULL_DEREFERENCE`:

> At an operation requiring a non-null reference, report if a feasible execution path reaches that operation with a `null` reference, within supported scope and models.

### 7.1. Noncompliant Example

```java
import java.util.Map;

static int lookupLengthUnsafe(Map<String, String> names, String key) {
    String name = names.get(key);
    return name.length();
}
```

With `names = Map.of()` and `key = "missing"`, `Map.get` returns `null` and `name.length()` throws `NullPointerException`. We assume `names` is non-null to focus on **the `get` result**; if `names == null`, a failure occurs earlier.

| Rule element | In the example |
| --- | --- |
| **Nullable source** | Return value from `Map.get(key)` |
| **Sink requiring non-null** | `name.length()` |
| **Error-path condition** | Key has no mapping or maps to null |
| **Concrete counterexample** | `Map.of()` and key `"missing"` |
| **Cause** | Missing check on `get` result before dereference |

### 7.2. Compliant Example

```java
static int lookupLength(Map<String, String> names, String key) {
    String name = names.get(key);
    if (name == null) {
        return 0;
    }
    return name.length();
}
```

At `return name.length()`, the `name == null` branch has already exited, so the remaining path guarantees `name != null`. A *flow-sensitive* analyzer handling that guard can infer `NON_NULL`.

**How do applicability conditions change?**

- If the API has precondition `names != null`, callers must satisfy the contract; to guard defensively, add `Objects.requireNonNull(names)` or define appropriate null behavior.
- If `Map.get` is **proven** to return non-null for this key on all paths reaching the sink, a warning is a false positive even without an inline guard.
- If a getter is **called twice** instead of storing in local `name`, the second call may return a different value due to data/side effects/concurrency; guarding the first call does not automatically guard the second.
- If the analyzer lacks a model for `Map.get` or drops correlations between branches and values, the result may be *maybe null* or *unknown*.

### 7.3. A Snippet Looking Compliant Yet Still Broken

```java
static int wrongGuard(Map<String, String> names, String key) {
    String name = names.get(key);
    if (name != null || name.length() > 0) {
        return name.length();
    }
    return 0;
}
```

When `name == null`, the left side of `||` is `false`, so Java **evaluates the right side** `name.length() > 0` and throws NPE. One cannot deem a guard valid merely because "it checks null" when **operators and evaluation order** are wrong.

Conversely, fixing it to `name != null && name.length() > 0` prevents calling `length` when null, yet check whether returning 0 for an empty string is intended: **null safety does not prove business correctness**.

## 8. Third Rule-Reading Exercise: Untrusted Data Reaching SQL

Security rules typically have more intricate **data-source preconditions** than local rules. Consider conceptual rule `TAINTED_SQL_QUERY`:

> If data from an untrusted source flows into **executed SQL syntax** along a path without appropriate sanitization, there is a SQL injection risk.

### 8.1. Noncompliant Example with Caller-Supplied Source

Suppose `userInput` originates from an HTTP parameter that the application **does not control**:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

static void queryUnsafe(Connection connection, String userInput)
        throws SQLException {
    String sql =
            "SELECT id FROM accounts WHERE owner = '" + userInput + "'";
    try (Statement statement = connection.createStatement();
         ResultSet results = statement.executeQuery(sql)) {
        while (results.next()) {
            System.out.println(results.getLong("id"));
        }
    }
}
```

Here, the risk is not a missing `close()`, since the code uses try-with-resources. The risk is that **data can control SQL syntax** via string concatenation prior to execution.

A taint-tracking rule must determine:

```text
Source: untrusted HTTP parameter -> userInput
Propagation: userInput -> string concatenation -> sql
Sink: Statement.executeQuery(sql)
Safety condition: values must not be mixed directly into SQL syntax
```

Merely seeing `queryUnsafe` take a `String` parameter **does not prove it comes from HTTP**. If the analyzer cannot trace callers, the rule may not apply or may warn only under a configuration assuming inputs are untrusted. This illustrates the difference between **applicability conditions** and **suspicious-looking syntax**.

### 8.2. Compliant Example Using Parameterized Queries

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static void querySafe(Connection connection, String userInput)
        throws SQLException {
    String sql = "SELECT id FROM accounts WHERE owner = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, userInput);
        try (ResultSet results = statement.executeQuery()) {
            while (results.next()) {
                System.out.println(results.getLong("id"));
            }
        }
    }
}
```

`PreparedStatement` passes `userInput` as a **parameter value** rather than concatenating it into SQL syntax. With standard JDBC usage and a compliant driver, input cannot alter query structure through that parameter slot.

**Key applicability conditions:**

- `?` placeholders bind **data values**; they cannot arbitrarily replace table/column names or SQL structure; dynamic identifiers require an allowlist and suitable query design.
- Using `PreparedStatement` while still **concatenating untrusted data into the SQL string before preparing** remains hazardous.
- "Untrusted input" and "safely handled for the specific sink" must be modeled; a function stripping whitespace or replacing arbitrary characters is not automatically a SQL sanitizer.
- Rules may be limited by call graphs, frameworks, query builders, or library models; absence of warnings does not prove absence of SQL injection.

### 8.3. Same Syntax, Different Context

If a method uses only a **constant SQL literal** without concatenating user or tainted data, a *taint-to-SQL* rule has no **feasible taint source** on that path. Yet another rule—such as *query performance* or *SQL correctness*—may still check it; "rule A not applicable" does not mean "all rules are safe."

## 9. Comparing Applicability Conditions Across Rule Families

| Rule family | Precondition | Core violation | Compliant case to ensure |
| --- | --- | --- | --- |
| **Nullness** | Value may be null and will be dereferenced | Path to sink with null ref | Guard/contract guarantees non-null at sink |
| **Resource lifecycle** | Resource acquired and owned for closing by scope | Exit path without close/transfer | Close on relevant paths or proper ownership transfer |
| **Taint/security** | Untrusted source and path to sink | Data reaches sink without sink-appropriate safety handling | Parameterization or sink-specific sanitizer |
| **Array bounds** | Array access at an index | `index < 0` or `index >= length` on feasible path | Guard `0 <= index < length`, non-null array |
| **Numeric range** | Operator or API has arithmetic precondition | Zero divisor, negative size, overflow, out-of-range | Prove range matches Java type semantics |
| **Lock discipline** | Field/state has a locking protocol | Read/write path not holding the right lock | Same lock or proven equivalent synchronization |
| **Ignored result/purity** | Method returns an important result without desired side effects | Discarding result needed by logic | Use return value or confirm discarding is intentional per contract |

Some rules need inspect only **one method**; others require tracking multiple methods, heap, aliases, or environment. Do not apply the same technical checklist to every rule family: read **the property being proved** first.

### 9.1. Small Example of "Ignored Result"

```java
static String normalizedWrong(String input) {
    input.trim(); // String is immutable; trim result is discarded.
    return input;
}

static String normalizedRight(String input) {
    return input.trim();
}
```

For `input="  abc  "`, the first returns the string with whitespace intact, while the second returns `"abc"`. This example assumes `input != null`; if `input == null`, both versions risk NPE.

A rule checking **ignored results of pure/value-returning methods** catches `input.trim()`. Yet a `void` call with side effects—like logging or `list.add(value)`—is not the same class. **Applicability includes API semantics**, not just the syntax "method called without assigning to a variable."

## 10. Pinpointing the Exact Violating Path: From Source to CFG and State

A systematic way to read a finding is writing four clauses:

```text
Entry conditions:     what holds at the start of the path
Path conditions:      guards that must hold to reach the sink
Program state:        how data, aliases, ownership, heap, locks stand
Violation condition:  which safety requirement breaks at sink/exit
```

For resources:

```text
Entry: valid path and file open succeeds
Path: readLine returns normally
State: reader=OPEN, owner=firstLineUnsafe, no transfer
Violation: method exits with resource still OPEN
```

For nullness:

```text
Entry: names=Map.of(), key="missing"
Path: Map.get returns null
State: name=NULL
Violation: call name.length()
```

For taint:

```text
Entry: userInput comes from untrusted HTTP source
Path: input concatenated directly into SQL
State: SQL string syntax influenced by input
Violation: Statement.executeQuery receives concatenated SQL
```

### 10.1. Which Conditions Are Real, and Which Come from Tool Approximation?

An analyzer can merge branches:

```java
static int example(boolean enabled) {
    String name;
    boolean canRead;
    if (enabled) {
        name = "ok";
        canRead = true;
    } else {
        name = null;
        canRead = false;
    }
    return canRead ? name.length() : 0;
}
```

The two real pairs are `(canRead=true,name=NON_NULL)` and `(canRead=false,name=NULL)`. An independent domain might track `canRead∈{true,false}` and `name∈{NULL,NON_NULL}`, creating the **spurious state** `(true,NULL)` and reporting NPE. Tracing the example's full paths shows no branch dereferences null. That is a classic mechanism behind **false positives** from lost correlation.

Conversely, if a rule fails to model that `Map.get` can return null and wrongly asserts non-null, it can miss real bugs (**false negative**).

**Having a trace in a report does not mean the trace is feasible.** Check whether constraints along that path can hold simultaneously under Java semantics or reflect an artifact of over-approximation.

### 10.2. Models in Source vs. Bytecode Can Differ

An AST rule recognizes `try-with-resources`, `&&`/`||`, or method calls. A bytecode rule sees:

- Compiler-generated CFG branches.
- `close()` logic inside `finally` emitted from try-with-resources.
- Auto-unboxing/boxing, `invokevirtual`, `invokeinterface`.
- Exception paths and method termination edges.

Do not judge a bytecode warning solely because **no `close` keyword appears in source**: compiler and analyzer may represent cleanup differently. Conversely, an analyzer lacking an ownership model may still misread a resource exiting via `return`.

## 11. False Positives, False Negatives, and "Inconclusive"

Distinguish:

| Result | Accurate interpretation | Example |
| --- | --- | --- |
| **True positive** | Feasible violating path exists per rule's contract | Reader opened then exits unclosed; `Map.get` returns null then `length()` called |
| **False positive** | Analyzer warns yet violating path is infeasible or outside applicability conditions | Ownership validly transferred yet tool calls it a leak; spurious null state from join |
| **False negative** | Real violation exists yet analyzer misses it within expected scope | Bad summary claims helper closed the resource |
| **Unknown / inconclusive** | Insufficient evidence to decide bug or safety | Solver timeout, unmodeled external method |
| **Not analyzed** | Rule did not run or code was excluded | File outside scanned build/profile |

Pitfall to avoid: **absence of warnings does not prove code is compliant** when the rule did not run, missed relevant paths, or lacked key models. Similarly, **a warning on a best-practice rule does not necessarily mean a runtime exception**: it may signal quality risk or an unclear contract.

### 11.1. What Does a False-Positive Counterproof Require?

Suppose a tool reports a resource leak at `openForCaller`. Saying "I know the code works" is not enough. Strong evidence includes:

1. **API contract:** method returns the resource and transfers close responsibility to the caller.
2. **Data path:** return value is captured by caller; reference is not lost before transfer.
3. **Caller cleanup:** in relevant usages, caller uses `try-with-resources` or equivalent cleanup.
4. **Rule model:** tool did not track ownership transfer or callers sat outside scope.
5. **Conclusion limits:** claim applies only to analyzed paths; if another caller fails to close, a system-level leak still exists.

Without step (5), suppressing at the callee can mask leaks at other call sites.

### 11.2. What Must Be Verified for a True Positive?

For `firstLineUnsafe`:

1. `newBufferedReader` opens successfully.
2. `reader` is not transferred and is used only for reading.
3. After reading, the method returns or throws without calling close.
4. The path exists in the program, not blocked by a guard/throw before acquisition.
5. Violates the resource's lifecycle requirement per API contract.

One does not need a specific leaked file-descriptor count in production to recognize the violating path; conversely, small tests cannot prove **every** resource source is managed safely.

## 12. A Small Test Suite to Verify Resource-Closing Contracts

Unit tests cannot easily observe every OS file handle directly. We can use a resource **tracking `close` invocations** to illustrate behavior on normal and exceptional paths.

```java
import java.util.function.Supplier;

final class ResourceContractProbe {
    static final class Probe implements AutoCloseable {
        boolean closed;
        final boolean failOnRead;

        Probe(boolean failOnRead) {
            this.failOnRead = failOnRead;
        }

        String read() {
            if (failOnRead) {
                throw new IllegalStateException("read failed");
            }
            return "ok";
        }

        @Override
        public void close() {
            closed = true;
        }
    }

    // Illustrative contract: factory creates resource and method takes ownership.
    static String unsafe(Supplier<Probe> factory) {
        Probe probe = factory.get();
        return probe.read(); // Does not call close after receiving ownership.
    }

    static String safe(Supplier<Probe> factory) {
        try (Probe probe = factory.get()) {
            return probe.read();
        }
    }
}
```

JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ResourceRuleTest {
    @Test
    void missingCleanupOnNormalExit() {
        var probe = new ResourceContractProbe.Probe(false);
        assertEquals("ok", ResourceContractProbe.unsafe(() -> probe));
        assertFalse(probe.closed); // At return time, close has not been called.
    }

    @Test
    void tryWithResourcesClosesOnNormalExit() {
        var probe = new ResourceContractProbe.Probe(false);
        assertEquals("ok", ResourceContractProbe.safe(() -> probe));
        assertTrue(probe.closed);
    }

    @Test
    void tryWithResourcesClosesOnExceptionalExit() {
        var probe = new ResourceContractProbe.Probe(true);
        assertThrows(IllegalStateException.class,
                () -> ResourceContractProbe.safe(() -> probe));
        assertTrue(probe.closed);
    }

    @Test
    void unprotectedReadFailureSkipsClose() {
        var probe = new ResourceContractProbe.Probe(true);
        assertThrows(IllegalStateException.class,
                () -> ResourceContractProbe.unsafe(() -> probe));
        assertFalse(probe.closed);
    }
}
```

These tests verify **`close()` invocations in a controlled model**; they do not replace static analysis for all resource kinds. The `Supplier<Probe>` pattern simulates only a factory contract **transferring ownership to the caller**; if a real factory returns a borrowed resource, do not blindly transfer this conclusion.

The test uses `var` (Java 10+). Replace with `ResourceContractProbe.Probe` if targeting older Java. This lesson provides illustrative code only, **without running JUnit, builds, or Content QA**.

## 13. Use a Test Matrix Rather Than a Single Example Pair

To understand applicability conditions, turn rule docs into a **test matrix** covering positive, negative, and exceptional cases:

| Case | Context | Expectation for conceptual resource rule | What must be proved |
| --- | --- | --- | --- |
| A | Open reader, read and return, no close | **Violation** | Path leaves reader OPEN on exit |
| B | Open reader, read throws exception, no close | **Violation** | Exception edge bypasses cleanup |
| C | Try-with-resources, normal return | **Compliant** | Close called upon exiting block |
| D | Try-with-resources, body throws exception | **Compliant on close obligation** | Close is still attempted |
| E | Open fails, no reader acquired | **No obligation created for this reader** | Acquisition did not succeed |
| F | Return reader to ownership-taking caller | **Potentially compliant** | Transfer contract and caller cleanup |
| G | Method only reads borrowed reader | **Close obligation not auto-applied** | Caller retains ownership |
| H | Closed via helper or wrapper | **Semantics-dependent** | Helper actually closes the same resource |
| I | Method has multiple `return`/`throw` paths | **Every path must be checked** | No path misses obligation |
| J | Resource outside analyzer scope/model | **Inconclusive** | Do not mistake for compliance proof |

Writing such a suite clarifies **what the rule actually checks** and where tool assumptions lie. When upgrading config/analyzers, representative cases help detect shifts in detection capability and false positives.

### 13.1. Reading Outputs from Multiple Tools

For example, an AST tool may recognize try-with-resources yet fail to track ownership transfers across callbacks. A bytecode tool may trace post-compile cleanup paths yet understand only a limited API set. An interprocedural tool may analyze helper `closeReader(reader)`, whereas an intraprocedural tool sees an opaque call without a summary.

**Do not assume all tools must agree.** Check rule type, classpath, call depth, library models, JDK version, and what information each tool actually uses.

## 14. Triage Workflow in the IDE, Build, and CI

When seeing a warning on real code:

1. **Read the exact rule ID and version.** Look up the official spec for the triggered rule itself, rather than guessing from a similarly named rule.
2. **Rewrite applicability conditions as a verification question.** "Was the resource acquired, am I the owner, and is there an unclosed/untransferred exit path?" rather than just "this file lacks close."
3. **Determine scope and artifact.** Source or bytecode analysis? Which JARs and classpath are scanned? Is the method in a module with the rule enabled?
4. **Sketch a simplified CFG.** Mark acquisitions, guards, returns, throws, `try/catch/finally` blocks, call sites, and sinks/exits.
5. **Annotate path states.** Resource `OPEN/CLOSED/TRANSFERRED`; references `NULL/NON_NULL`; taint `TRUSTED/UNTRUSTED` per rule.
6. **Check aliases and interprocedural calls.** Does closing happen in a helper? Do multiple references point to the same resource? Did the call graph miss targets?
7. **Look for a counterexample or counterproof.** Is there a real violating path, or does the warning condition exist only from joins/missing model info?
8. **Fix per contract.** Use try-with-resources, non-null guards, parameterized queries, or the right pattern per rule; avoid "changing code just to silence the warning" in ways that break business behavior.
9. **Add appropriate boundary tests.** Cover both normal and exceptional paths; tests do not replace all-path proofs yet prevent regressions.
10. **Document decisions and re-verify.** Record rule ID, data paths, scope, commit, verified results, and suppression rationale if any.

### A Useful Review Note Template

```text
Rule: RESOURCE_NOT_RELEASED (illustrative, not a product ID)
Location: firstLineUnsafe(Path)
Acquisition: Files.newBufferedReader
Ownership: method acquires and keeps reader
Exit paths: normal return; readLine throws IOException
Cleanup on those paths: none
Conclusion: feasible violating path under lifecycle contract
Fix: try-with-resources
Regression: normal return + exceptional exit
Validation scope: described Java example; no specific analyzer run
```

In CI, a fixed issue should be re-checked under the **same scan scope**, not merely by comparing warning counts. If an issue vanishes due to file exclusions or timeouts, do not mark it "fixed."

### When Is Suppressing Appropriate?

Consider narrowly scoped suppression only after verifying **the rule does not apply, the analyzer misread the contract, or a clear counterproof exists**. The note should state *why* the violating path cannot occur and the *limits* of that conclusion.

Never suppress a resource-leak warning just because "GC will clean it up" or a SQL-injection warning just because "there is no dangerous data in tests." Those claims do not establish the rule's safety conditions.

## 15. Self-Check

**Question 1.** Can a resource-leak rule be defined solely as "no `close()` in the same method"?

**Answer:** No. One must consider acquisition, ownership, exit paths, helper/try-with-resources cleanup, and potential ownership transfer.

**Question 2.** In `firstLineUnsafe`, does the path where opening succeeds yet `readLine` throws `IOException` matter to the rule?

**Answer:** Yes. The method acquired an open reader yet exited via exception without closing or transferring ownership. Exceptional paths can also violate lifecycle obligations.

**Question 3.** Why is placing `reader.close()` after `reader.readLine()` not enough?

**Answer:** If `readLine()` throws an exception, `close()` never runs. Handle all relevant exit paths, such as with try-with-resources.

**Question 4.** When a method returns a `BufferedReader` for the caller to use, is that always a leak?

**Answer:** No. If the contract transfers ownership to the caller and the caller must close it, returning can be valid. Inspect the receiver and contract, not just `return` syntax.

**Question 5.** Is a method receiving a `BufferedReader` parameter, reading it, and not closing it automatically wrong?

**Answer:** No. It may merely borrow the reader; if the caller owns it, the callee closing it unilaterally can break the contract. If the method takes ownership, the conclusion flips.

**Question 6.** When `Map.get` returns null and `name.length()` is called, what are the precondition and sink of the nullness rule?

**Answer:** There is a nullable result source; the sink is `length()`, requiring non-null. A map missing the key creates a real NPE path.

**Question 7.** Why is `name != null || name.length() > 0` a broken guard?

**Answer:** When `name` is null, the left side is false and `||` forces evaluation of the right side, causing an NPE.

**Question 8.** In SQL injection, why is a method parameter `String userInput` not enough to prove taint?

**Answer:** One must show the value originates from an untrusted source or is marked tainted under the model. Type `String` does not define trustworthiness.

**Question 9.** Does `PreparedStatement` prevent every SQL injection if a developer still concatenates a user-supplied table name into SQL?

**Answer:** No. Parameterization protects **bound values**; dynamic identifiers/syntax require separate controls, typically allowlists and appropriate query structure.

**Question 10.** Distinguish "compliant," "not applicable," and "not analyzed."

**Answer:** Compliant means code is within rule scope and satisfies the contract; not applicable means rule preconditions/scope do not hold; not analyzed means the tool has not evaluated the code, so safety cannot be inferred.

**Question 11.** If an analyzer warns of a resource leak at `openForCaller` even though ownership transfers properly, what could be happening?

**Answer:** Likely a false positive because the tool does not model transfers, yet verify callers actually close it and no other caller leaks it.

**Question 12.** A warning disappears from CI after excluding the package containing the code. Can we record it as "fixed"?

**Answer:** No. The rule no longer inspects that scope; distinguish true bug fixes from scope changes or incomplete results.

## Takeaways

- **Read rules in three layers:** noncompliant examples show **one error path**; compliant examples show **one way to ensure safety**; applicability conditions define **when conclusions may be drawn**.
- **Ask contract questions before concluding:** who owns the resource, is data actually null/tainted, what is the sink, are exceptional paths handled?
- **The same syntax can yield different conclusions in different contexts:** returning a resource to transfer ownership differs from abandoning it; reading a borrowed resource differs from owning it.
- **No warnings does not mean safe**, and a warning is not necessarily a true positive if the model lacks path, ownership, or call-graph details.
- When integrating Java rules into the **IDE, build, and CI**, trace **rule ID → applicability conditions → violating path or counterproof → fix and tests**, rather than copying "wrong/right" snippets and suppressing without grounds.
