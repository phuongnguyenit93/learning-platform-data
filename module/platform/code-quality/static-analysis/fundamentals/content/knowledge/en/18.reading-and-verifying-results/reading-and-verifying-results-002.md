# Reading Data-Flow Paths, Call Chains, and Related Locations

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, we study static analysis of Java source code and bytecode, from CFG, data flow, and abstract interpretation to bug detection and security risk rules. Reading a warning is not just looking at a red-underlined line. Especially with **interprocedural** analysis, a tool may report a sequence of events starting at a method receiving data, passing through several parameter transfers, assignments, or object mutations, and ending at a dangerous operation.

The **Reading and Verifying Results** chapter focuses on three interconnected skills:

- **Reading data-flow paths:** how are values or properties such as `TAINTED`, `MAYBE_NULL`, or resource states propagated and transformed?
- **Reading call chains:** which method calls which; at a call site, how do arguments map to parameters?
- **Reading related locations:** where are the primary finding location, source, intermediates, guards, merge points, sink, and code segments needing verification?

The goal is not to blindly trust or dismiss a warning, but to **reconstruct an evidence-backed argument**: what the tool proved, what can only happen due to approximation, what assumptions are missing, and what code change fixes the actual issue.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **primary location** from **secondary/related locations** in a finding.
2. Identify the **source, propagation, call, return, field/heap access, transformation, and sink** of a data-flow path.
3. Trace **caller arguments → callee parameters → return/side effects → caller** across multiple Java methods.
4. Distinguish a **static call chain** from a **runtime stack trace**.
5. Check branch conditions, guards, alias states, exceptions, and library models before confirming whether a path is feasible.
6. Verify a warning using tests, API contracts, and Java semantic analysis; know when to conclude **true positive, false positive, or insufficient information**.
7. Read IDE, build, and CI results alongside commit, classpath, artifact, rule profile, and scan scope details.
8. Write a triage note or bug report detailed enough for others to reproduce, fix, and re-verify.

## 2. What Does “Path” Mean in Static Analysis Reports?

The word *path* can be used in at least three senses:

| Path Type | Description | Typical Question |
| --- | --- | --- |
| **Control-flow path** | Sequence of statements/basic blocks traversable in the CFG | Does a guard execute before the dereference? |
| **Data-flow path** | Chain of definitions, assignments, parameter passing, fields, and returns causing information to flow from one point to another | Can HTTP data reach `executeQuery`? |
| **Call path/chain** | Sequence of call sites connecting callers and callees in the call graph | How does `Controller` call `Service` and then `Repository`? |

These three path types are **related but not identical**. A data-flow path often crosses call sites, but a call graph edge only proves or approximates that a method **may be called**—it **does not automatically prove** that sensitive data is passed to the sink.

Example:

~~~java
static void dispatch(String input) {
    validate(input);
    sendConstant();
}

static void sendConstant() {
    useInSensitiveSink("fixed value");
}
~~~

Here there is a call chain to `useInSensitiveSink`, but if `sendConstant` genuinely passes only a constant string, there is no data path from `input` to the sink's argument in this example. **A call chain cannot substitute for data-flow evidence.**

### 2.1. Analysis Paths Differ from Executed Paths

A static analyzer can display a **potential** path without executing the program. If it uses over-approximation, some combinations of conditions after path merging may be **infeasible** at runtime.

Conversely, a test or runtime stack trace is an **observation from one concrete run**. An error path reproduced by a test provides different evidence than a path appearing only in an abstract state space.

When reading a finding, identify the **type of evidence** instead of assuming every trace step actually happened.

## 3. Anatomy of a Finding: What to Read First?

An illustrative report, not tied to the exact syntax of any specific scanner:

~~~text
Rule: java/possible-sql-injection
Severity: High
Primary location: UserRepository.findByName(...)
  operation: Statement.executeQuery(sql)
Message: Untrusted data may reach SQL text

Related location 1: HttpAdapter.handle(...)
  source: request parameter
Related location 2: SearchService.searchByName(...)
  argument 1 -> parameter name
Related location 3: SearchService.searchByName(...)
  transformation: name.trim()
Related location 4: UserRepository.findByName(...)
  SQL string concatenation
Trace status: potential path; feasibility not independently confirmed
~~~

Fields typically needing attention:

| Component | Meaning | What to Verify |
| --- | --- | --- |
| **Rule ID and message** | Kind of issue the tool looks for | What property does the rule actually detect? |
| **Severity/priority** | Priority level set by rule or organization | Does it depend on exploitability and real context? |
| **Primary location** | Main point attached to the finding; often the faulty operation or fix site | Is this the sink, dangerous use, or declaration point? |
| **Related locations** | Supporting code points for the argument | Which source, guard, call site, return, or assignment matters? |
| **Flow steps / trace** | A sequence of data transfers or execution according to the model | Does each step match actual data and branches? |
| **Path condition/assumptions** | Conditions required for the path to occur, if provided by the engine | Are there contradictory constraints or missing preconditions? |
| **Confidence/status** | Confidence level, reproducibility, or exploration scope | “Possible” differs from “confirmed with witness” |
| **Source range** | File, line, column, symbol, and module | Does it match the exact code/bytecode version being run? |

**The primary location is not always the source or sink.** For taint findings, it is often at the sink; for nullness, at the dereference; for resource rules, at an exit path or resource-opening call; for architectural rules, at a dependency edge. Exact conventions depend on the engine.

### 3.1. Why Fixing Only the Red-Underlined Line Is Often Not Enough

A SQL injection warning at `executeQuery(sql)` might originate from string concatenation many lines earlier inside a helper in another module. Patching by inserting ad-hoc validation near the sink may fail to address the root cause. Reviewers need to trace **how data reaches the sink**, then choose the right property-preserving fix such as SQL parameterization.

## 4. Cross-Method Example: Taint Path to SQL

Consider three Java classes; assume the `requestName` parameter receives a value from an HTTP request and is therefore considered an **untrusted source**. This example intentionally uses unsafe SQL concatenation to illustrate data flow.

~~~java
final class HttpAdapter {
    static void handle(
            java.sql.Connection connection,
            String requestName) throws java.sql.SQLException {

        String supplied = requestName;
        new SearchService().searchByName(connection, supplied);
    }
}

final class SearchService {
    void searchByName(
            java.sql.Connection connection,
            String rawName) throws java.sql.SQLException {

        String normalized = rawName.trim();
        new UserRepository().findByName(connection, normalized);
    }
}

final class UserRepository {
    void findByName(
            java.sql.Connection connection,
            String name) throws java.sql.SQLException {

        String sql =
                "SELECT id FROM users WHERE name = '" + name + "'";

        try (java.sql.Statement statement = connection.createStatement();
             java.sql.ResultSet rows = statement.executeQuery(sql)) {

            while (rows.next()) {
                // Read results.
            }
        }
    }
}
~~~

In the example, `handle` is a **hypothetical** entry point receiving HTTP input. If static analysis lacks a framework model/annotation marking that parameter as a source, the analyzer may **not automatically know** `requestName` is untrusted.

### 4.1. Reading the Steps of a Data-Flow Trace

| Step | Location | Action | What Is Preserved/Passed? |
| ---: | --- | --- | --- |
| 1 | `HttpAdapter.handle`, parameter `requestName` | **Source** | String from untrusted origin |
| 2 | `String supplied = requestName` | **Assignment** | `supplied` depends on `requestName` |
| 3 | `searchByName(connection, supplied)` | **Call argument** | Passes `supplied` to the corresponding callee argument |
| 4 | `SearchService.searchByName`, parameter `rawName` | **Parameter binding** | `rawName` receives the same string reference value |
| 5 | `rawName.trim()` | **Transformation** | Result can still depend on original data |
| 6 | `findByName(connection, normalized)` | **Call argument** | Passes normalized variable to repository |
| 7 | `UserRepository.findByName`, parameter `name` | **Parameter binding** | `name` can still contain user data |
| 8 | `"..." + name + "'"` | **Concatenation** | Input is placed into SQL query text |
| 9 | `statement.executeQuery(sql)` | **Sink** | SQL statement is sent to the driver for execution |

Because `trim()` only strips certain leading/trailing whitespace characters, it is **not a sanitizer guaranteeing safety for SQL syntax**. A sound taint rule can continue propagating `TAINTED` from `rawName` to `normalized`.

### 4.2. Diagram Connecting Data and Calls

~~~mermaid
flowchart TD
    A["HttpAdapter.handle: requestName / source"]
    B["supplied = requestName"]
    C["SearchService.searchByName(supplied) / call"]
    D["rawName / parameter"]
    E["normalized = rawName.trim()"]
    F["UserRepository.findByName(normalized) / call"]
    G["name / parameter"]
    H["sql = prefix + name + suffix"]
    I["Statement.executeQuery(sql) / sink"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
~~~

The diagram shows **a data-flow path**, not proof that a specific HTTP request ran. During verification, check at each call site which argument maps to which parameter, what the actual callee is, and whether any branch stops the data flow from continuing.

### 4.3. Why Severity Does Not Substitute for Exploitability

An engine might mark this rule “High” because concatenating untrusted data into SQL is a major risk. However, actual impact still depends on whether input can reach the endpoint, database permissions, query target, prior constraints, and the environment.

We do not need to prove the system was already attacked to fix an unsafe concatenation pattern. Nevertheless, when writing reports, distinguish **a risk with a plausible path** from **an attack event that has already occurred**.

## 5. Call Chains: Tracking Caller, Callee, and Context

In Java, every call site must be read from both sides:

~~~text
Caller:
  service.searchByName(connection, supplied)
          ^            ^          ^
          receiver     arg 0      arg 1

Callee:
  void searchByName(Connection connection, String rawName)
                                 ^                 ^
                             param 0           param 1
~~~

The illustrative argument numbering here **does not count the receiver** as an independent positional argument; some bytecode/IR representations assign a separate index to the receiver. Therefore, when reading external models or `argument 0` locations, check **the specific tool's convention** to avoid mislabeling parameters.

### 5.1. Three Places Where Data Flow Easily Breaks

**Across calls:** Warnings can be missed if the analyzer fails to link `supplied` to `rawName`.

**Across return values:** If a helper returns a transformed input variable, the analyzer must connect the `return` expression to the value received at the caller.

**Through heap/side effects:** A callee might return nothing (`void`) yet mutate a field or element of an object. Looking only at returns is insufficient for some data paths.

### 5.2. Reading Calls Through Interfaces

~~~java
interface Formatter {
    String format(String value);
}

static String render(Formatter formatter, String input) {
    return formatter.format(input);
}
~~~

The actual callee may be one of multiple implementations. When reading a call path, ask:

- Which classes can the receiver point to according to points-to/class hierarchy?
- Are all implementations included on the classpath?
- Do proxies, reflection, or dependency injection select the class at runtime?
- Did the tool pick **one proven target** or list **multiple possible targets**?
- Does any external summary assert or deny data propagation through the callee?

**A call graph edge is a call possibility, not necessarily a call that occurred.** Do not assume every dispatch branch reported by an analyzer is a feasible execution path.

### 5.3. Call Chain vs. Runtime Stack Trace

| Static Call Chain | Runtime Stack Trace |
| --- | --- |
| Inferred from source/bytecode, class hierarchy, points-to, and models | Observed frames at the moment of an exception or stack capture |
| Can contain multiple possible call targets | Describes a single sequence of frames from a specific run |
| Can step over library summaries without opening method bodies | Shows only live frames; may miss already-completed tasks |
| Can introduce spurious paths or miss real ones due to modeling | Provides evidence of one execution, but does not represent all inputs |

With queues, callbacks, or asynchronous tasks, a data-flow path can connect **two different call stacks** via storage, serialization, or messaging, rather than forming a single continuous runtime stack.

## 6. Reading Related Locations by Role

Some report formats display lists of “related locations”, “secondary locations”, “flows”, or “steps”. Do not treat all of these locations as defects.

| Location Type | How to Interpret | Specific Check |
| --- | --- | --- |
| **Source location** | Where the tracked data/object property originates | HTTP input or already-verified data? |
| **Definition/assignment** | Where a new value is created or overwritten | Is the variable overwritten later? |
| **Call site** | Where the caller passes data into the callee | Right overload, receiver, and parameter? |
| **Parameter location** | Callee receives data at the parameter | Right index and variable? |
| **Return location** | Data returns to the caller | Does the return depend on the input in question? |
| **Field/array access** | Propagation through heap state | Any aliasing, mutation, or same object? |
| **Guard/path condition** | Branch constraining the path | Does the guard definitely run before the sink? |
| **Sanitizer/transform** | Transformation treated by the tool as filtering/blocking taint | Matches the policy and sink context? |
| **Sink/unsafe use** | Operation whose use can trigger the defect | `executeQuery`, `length()` on null, `read()` on resource |
| **Exceptional exit** | A path terminating via an exception | Does `finally` or cleanup run? |

**The primary location may be the fix site, but sources/guards/call sites usually explain why it was reported.** A “related” location is a **link in the reasoning chain**, not necessarily a buggy line of code.

### 6.1. Do Not Look Only at Line Numbers

A bytecode analyzer might only display the nearest source line because:

- Multiple expressions or calls exist on the same Java line.
- The compiler generates bridge/synthetic methods, lambdas, or auxiliary bytecode.
- The debug line number table is incomplete.
- Displayed source does not match the artifact's bytecode.
- Generated code, annotation processors, or instrumentation altered the instruction flow.

When a red-highlighted line looks wrong, verify the **method signature, class, module, line/column range, bytecode artifact, and commit**; do not hastily conclude the scanner is wrong.

## 7. Reading Data Flow Across Assignments, Returns, Fields, and Aliases

### 7.1. Assignment and Overwrite

~~~java
static String example(String input) {
    String value = input;     // depends on input
    value = "fixed";          // overwritten with constant
    return value;             // no longer depends on input
}
~~~

A **flow-sensitive** analysis can prove the return value no longer carries taint from `input`. If the report still preserves `input → return`, check whether the rule is flow-insensitive, whether aliasing/side effects exist, or whether another path changes the conclusion.

### 7.2. Returning Through a Helper

~~~java
static String copy(String value) {
    return value;
}

static String downstream(String requestValue) {
    return copy(requestValue);
}
~~~

Here the data-flow path goes from `requestValue` to parameter `value`, through `return value`, and back to the return of `downstream`. The string content does not need to change for a **taint property** to propagate through a call.

### 7.3. Data Through Fields and Aliases

~~~java
final class RequestContext {
    String payload;
}

static void store(RequestContext ctx, String input) {
    ctx.payload = input;
}

static String load(RequestContext ctx) {
    return ctx.payload;
}
~~~

If the caller actually uses **the same object** for both calls:

~~~java
RequestContext ctx = new RequestContext();
store(ctx, requestValue);
String result = load(ctx);
~~~

then data can flow through `ctx.payload`. A trace might record “write field”, “heap store”, and “read field” rather than only “assignment”.

However, if the two calls receive two distinct, non-aliased objects, do not assume data flows from one object to the other. Conversely, if the analyzer **cannot prove distinctness**, a may-analysis may preserve aliasing possibility and emit a spurious warning.

### 7.4. Collections and Arrays

~~~java
static String firstItem(java.util.List<String> items) {
    return items.get(0);
}
~~~

If data was inserted into `items` earlier, a taint path can travel through `List.add` and `List.get`. The tool needs models for collections/heap; if it only reads the return value of `add` and ignores the effect on the list, the trace may break.

Furthermore, calling `get(0)` on an empty list throws `IndexOutOfBoundsException`. That is a **different** property from whether the retrieved value is tainted.

## 8. Checking Branch Conditions: Is the Path Actually Feasible?

A data-flow path must align with a **control-flow path**. At each branch, check:

1. Which condition must hold to enter the branch?
2. Is there a guard that terminates the path via `return` or `throw`?
3. Can those conditions be satisfied simultaneously, or are they contradictory?
4. Does any assignment or mutation between the guard and the sink invalidate the condition?
5. Does an exception path or `finally` block make control flow behave differently than expected?

### 8.1. A Null Guard Can Block an Error Path

~~~java
static int safeLength(String name) {
    if (name == null) {
        return 0;
    }

    return name.length();
}
~~~

If `name == null`, the method returns before calling `length()`. On the path to the dereference, we have the condition `name != null`. A nullness analyzer with proper branch filtering can prove there is no NPE at `length()`.

If a finding still appears, possible causes include:

- The scanner does not recognize the guard.
- Another path reaches the same use.
- A different version of the artifact/source is being inspected.
- Unusual nullness model or CFG.

Do not conclude false positive before verifying the **exact method, exact path, and exact bytecode**.

### 8.2. Contradictory Conditions Create Spurious Paths

~~~java
static boolean impossible(int x) {
    if (x > 10) {
        if (x < 0) {
            return true;
        }
    }
    return false;
}
~~~

The path to `return true` requires:

~~~text
PC = (x > 10) ∧ (x < 0)
~~~

This formula is `UNSAT` over Java `int`, so the path is infeasible. If a warning relies on this path, it may result from overly broad approximation or lack of path-condition analysis.

### 8.3. A Guard Does Not Automatically Make Data Safe for Every Sink

~~~java
static void query(
        java.sql.Statement statement,
        String name) throws java.sql.SQLException {

    if (name == null || name.isBlank()) {
        return;
    }

    String sql = "SELECT id FROM users WHERE name = '" + name + "'";
    statement.executeQuery(sql);
}
~~~

The guard only proves `name` is neither null nor blank on the path to the query. It **does not** prove the string is safe to concatenate into SQL syntax. A SQL injection warning remains justified.

**Nullness validation and SQL parameterization are two distinct properties.**

## 9. Reading the Sink in Context, Not Seeking a “Universal Sanitizer”

A taint path reaching a sink only makes sense when you understand the **final parser or API**.

| Sink | How Is Dangerous Data Used? | Usually Appropriate Protection |
| --- | --- | --- |
| `Statement.executeQuery` with concatenated SQL | Data becomes text of the SQL statement | `PreparedStatement` with value parameters |
| HTML response text | Data may be interpreted as markup | HTML text encoding or DOM `textContent` |
| HTML attribute | Data may break out of attribute value syntax | HTML attribute encoding and fixed attribute names |
| URL/HTTP client | Input may choose server-side request destination | Control scheme/host/redirects/egress; URL component encoding as needed |
| Process invocation | Data may be interpreted by shell/argument parser | Avoid shell, separate arguments, allowlist executables/options |
| File path | Data may navigate outside intended directory | Server-controlled paths, symlink/race checks |
| Logging | Data may forge log structure or expose secrets | Structured logging, length limits, character control |

**There is no single encoder/sanitizer applicable to all sinks.** For instance, `String.trim()` is not a SQL sanitizer; HTML-encoding a URL does not prove the server is permitted to connect to that destination.

### 9.1. Fixing the SQL Example with `PreparedStatement`

~~~java
final class UserRepository {
    void findByNameSafely(
            java.sql.Connection connection,
            String name) throws java.sql.SQLException {

        String sql = "SELECT id FROM users WHERE name = ?";

        try (java.sql.PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, name);

            try (java.sql.ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    // Read results.
                }
            }
        }
    }
}
~~~

Here, `name` is passed as a **parameter value** and is not concatenated directly into SQL syntax. This protects the value position in the example, though it **does not** substitute for authorization, business validation, or handling dynamic table/column names.

After fixing, triage should verify the actual call chain goes to **`findByNameSafely`**, with no remaining calls to the string-concatenation version elsewhere.

## 10. Nullness Example: Tracing Returns and Library Contracts

Consider:

~~~java
interface CustomerDirectory {
    String findDisplayName(long customerId);
}

static int displayNameLength(
        CustomerDirectory directory, long customerId) {

    String name = directory.findDisplayName(customerId);
    return name.length();
}
~~~

A finding like `possible-null-dereference` typically shows:

~~~text
Call: directory.findDisplayName(customerId)
Return abstract value: MAYBE_NULL
Assignment: name = return value
Unsafe use: name.length()
~~~

When reading this:

1. **Where does the return value come from?** A concrete implementation or an unresolved interface?
2. **Is there a nullness contract?** Any `@Nullable` annotation, documentation saying null is returned when not found, or tool summary?
3. **Is there a guard after the assignment?** If so, does it execute on all paths before `length()`?
4. **Is there any call/mutation that alters nullness information?**
5. **How should it be verified?** If the API permits null, fix the caller; if the API guarantees non-null under a verified contract, adjust the model/scanner.

An illustrative fix:

~~~java
static int displayNameLength(
        CustomerDirectory directory, long customerId) {

    String name = directory.findDisplayName(customerId);
    if (name == null) {
        return 0;
    }
    return name.length();
}
~~~

Returning `0` when not found is just an **illustrative business decision**, not mandatory for every API. One could choose to throw an exception or return an `Optional` according to the product contract.

### 10.1. A `String` Signature Does Not Prove Non-Null

Java reference types allow `null` unless additional conventions/checks apply. For an SDK without an observable implementation, an analyzer may use `MAYBE_NULL` so it **does not miss potential bugs**, leading to a warning needing review.

An annotation alone does not prove a library actually obeys the contract, and a `@NonNull` declaration does not automatically inject a runtime check without a specific mechanism.

## 11. Resource Leak Example: Exit Paths and Exceptional Paths

Reading resource findings differs from taint: instead of source-to-sink data strings, we track **resource state across statements**.

~~~java
static int firstByte(
        java.nio.file.Path path,
        boolean skip) throws java.io.IOException {

    java.io.InputStream stream =
            java.nio.file.Files.newInputStream(path);

    if (skip) {
        return -1; // Early exit: not closed yet
    }

    int result = stream.read();
    stream.close();
    return result;
}
~~~

A resource analysis tool might display:

~~~text
1. Files.newInputStream(path)  -> resource acquired
2. stream assigned             -> state OPEN
3. if (skip) true              -> early return
4. method exits                -> close not observed
~~~

The path with `skip=true` leads to an early return while the stream is still open. In addition, if `stream.read()` throws `IOException`, the subsequent `stream.close()` **never executes**, creating an uncleaned exception path.

### 11.1. Fixing with `try-with-resources`

~~~java
static int firstByteSafely(
        java.nio.file.Path path,
        boolean skip) throws java.io.IOException {

    try (java.io.InputStream stream =
                 java.nio.file.Files.newInputStream(path)) {

        if (skip) {
            return -1;
        }
        return stream.read();
    }
}
~~~

`try-with-resources` performs resource closing per Java semantics upon exiting the block, including `return` and exception paths, provided opening the resource succeeded. During review, still check the **API's ownership contract**: not every `InputStream` reference is owned by the caller.

### 11.2. Why Can the Warning Location Be at `return`?

For a resource leak, the acquisition point is the **origin of the closing obligation**, whereas `return` or an exceptional exit may be the **violation point**. Hence the primary location may be `return`, while a related location is `newInputStream`; you need to understand both to fix it properly.

## 12. Checking Heap, Aliasing, and Side Effects in Traces

Some warnings cannot be explained using local variables alone.

~~~java
final class Holder {
    String value;
}

static void save(Holder holder, String requestValue) {
    holder.value = requestValue;
}

static void consume(Holder holder) {
    useSensitiveValue(holder.value);
}
~~~

If the caller passes the same `holder` to `save` and `consume`, a data path may exist from `requestValue` to `useSensitiveValue` via the `value` field.

However, verify:

- Are the two references **definitely the same object**?
- Does any call overwrite `holder.value` before `consume`?
- Can another thread or callback modify the field?
- Do library summaries accurately model getters/setters or collections?

### 12.1. When Two Variables Are Aliases

~~~java
Holder a = new Holder();
Holder b = a;

save(a, requestValue);
consume(b);
~~~

Because `a == b`, there is a data-flow path through the field. If the tool is unaware of aliasing, it may miss it.

Conversely:

~~~java
Holder a = new Holder();
Holder b = new Holder();

save(a, requestValue);
consume(b);
~~~

With two separately allocated objects as above and no other action creating an alias, there is **no** field-flow path from `a` to `b` in this snippet. An overly coarse heap may-analysis might still retain the possibility of aliasing and emit a spurious warning.

### 12.2. Side Effects Through Opaque Calls

~~~java
if (holder.value != null) {
    externalMutator(holder);
    return holder.value.length();
}
~~~

If `externalMutator` can set `holder.value = null`, the earlier null guard is **insufficient** to protect the subsequent dereference. A safe trace must consider heap mutation summaries and call graph completeness.

**Never assume a `void` method does nothing.** A callee can mutate objects, invoke callbacks, or throw exceptions.

## 13. Distinguishing False Positive, False Negative, and “Insufficient Information”

A finding does not necessarily have only two states—“true” and “false”—on initial review.

| Classification | Indicator | Example |
| --- | --- | --- |
| **Well-grounded true positive** | Feasible path/clear contract and violated property | Actual request input reaches concatenated SQL |
| **False positive** | Reported path contradicts guards or combines impossible states | `x>10` and `x<0` must both hold on the same path |
| **Insufficient information** | Missing classpath, external model, inputs, or path condition | SDK provides only an interface; nullability unclear |
| **Potential false negative** | Rule misses call targets/flows or code outside scope | Worker module was not scanned |

**False negatives** are often harder to spot from a single finding because they are **real bugs that should have been reported but did not appear**. You must check scanner coverage, library models, tests, and unanalyzed paths.

### 13.1. Reasoning Accurately About Approximations

- **Over-approximation:** may add infeasible paths. A warning from a “may reach sink” path needs real verification.
- **Under-approximation:** may find a true witness without exploring everything. Finding no bugs does not prove absence of bugs.
- **Missing models:** may both add spurious paths and miss real ones. You cannot label an analysis sound just because the tool finished running.

### 13.2. Do Not Conclude False Positive Just Because Reproduction Is Hard

An attack path may require specific database state, user privileges, configuration, race conditions, or rare call sequences. If no reproducing test exists yet, mark it **unverified**, do not declare the warning wrong on your own.

Similarly, do not automatically conclude true positive from every trace edge if the analyzer has not proved the path conditions are feasible.

## 14. Distinguishing Call Ordering from Asynchronous Events

In multithreaded or message-driven programs, a data path is not always a nested call chain.

~~~java
static void accept(String input, java.util.Queue<String> queue) {
    queue.add(input);
}

static void consume(java.util.Queue<String> queue) {
    String value = queue.poll();
    if (value != null) {
        useSensitiveValue(value);
    }
}
~~~

If the same queue is used and data is unchanged, data flow may go from `accept` to `consume`. However, **`consume` is not necessarily called directly by `accept`**. Data travels through queue state, possibly at a different time and on a different call stack.

In real systems, data flow can cross Kafka, JMS, HTTP, databases, caches, or serialization. The analyzer needs models of these boundaries to stitch the path; otherwise, the trace may break or report incomplete context.

### 14.1. Timing and Occurrence

A `publish → consume` trace is feasible only if the message is actually published, the subscriber receives it, filter conditions pass, and states align. On the same call/data-flow diagram, **actual chronological order** may differ from display order. Do not treat engine-synthesized steps as a guaranteed runtime execution trace.

## 15. Checking Locations in Source and Bytecode

When a scanner reports a location:

~~~text
module: worker
class: com.example.batch.ReportJob
method: execute(...)
file: ReportJob.java
line: 47
column: 13
~~~

cross-check:

1. Does the **module** actually belong to the production/test artifact under inspection?
2. Do the **class and method signature** match the right overload, generic bridge, or implementation?
3. Do the **file and line** belong to the scanned commit, or does local source differ from an older artifact?
4. Does the **bytecode instruction** correspond to the reported expression?
5. Could **generated source** or template mapping shift the highlighted line away from where the fix belongs?
6. Is the **highlighted point** the source, propagated value, call site, or sink?

A warning at `Line 47` does not prove **line 47 alone** contains the whole bug. For example, the bug may originate from an incorrect annotation on a declaration, pass through 4 methods, and manifest at the sink.

### 15.1. SARIF or UI Reports Differ in How Locations Are Grouped

Some engines export results structured as **primary location**, **related locations**, **code flows**, **thread flows**, or similar fields. UIs may:

- Show a single line first, then expand the path when selected.
- Collapse multiple loop iterations on the same symbol.
- Hide steps inside libraries because source is unavailable.
- Attach the location only to a parent expression rather than the exact token.

**Read the meaning of each step**, not just its step number, and check the exporter's documentation if you need to assert the exact semantics of a specific field.

## 16. End-to-End Triage Workflow for a Finding

A workflow applicable in code review:

### Step 1 — Lock Down Scope and Versions

Record the commit, module, JDK, dependency versions, source set, rule profile, scan status, and analyzed `.java`/`.class` artifacts. Without matching versions, any reasoning about lines and call chains easily goes wrong.

### Step 2 — Identify the Property and Primary Location

Is the warning SQL injection, nullness, resource leak, path traversal, or a style rule? Is the primary location the sink/unsafe use or an exit path? Define **what constitutes a violation** for that rule.

### Step 3 — Identify the Origin of the Obligation or Source

For taint: where does input originate? For nullness: which call can return null? For resources: where is the resource opened, and who owns closing it?

### Step 4 — Trace Each Edge in the Trace

For every step, verify:

~~~text
current value
  -> assignment/call/field/return/transform
  -> next value
~~~

If there is a call, read both caller and callee. If through a field, check aliasing and mutation. If you encounter `UNKNOWN`, note the missing evidence.

### Step 5 — Construct the Path Conditions

Examine `if`, `switch`, loop guards, exceptions, early returns, and invariants. Ask whether conditions can hold simultaneously and whether merge points lose correlations.

### Step 6 — Understand the Sanitizer or Guard

Is the protection **appropriate for the sink**? `trim()` is not a SQL sanitizer, a null guard does not sanitize HTML, and HTML encoding does not prevent backend SSRF.

### Step 7 — Confirm Evidence

If possible, write a reproducing test **in an isolated environment without unintended side effects**. Use inputs matching the contract and observe the exception/result at the exact site. If context is lacking, explicitly note the inconclusive status.

### Step 8 — Fix the Root Cause and Re-Scan

Replace concatenated SQL with `PreparedStatement`, handle nullable contracts, close resources with `try-with-resources`, or fix data flow. Re-run the rule at the **exact same scope** and confirm the finding disappeared because the code was fixed, **not because the rule was disabled or the module excluded**.

### Step 9 — Record the Review Outcome

Document the classification, path evidence, missing conditions, fix commit, added tests, and rationale if suppressed. An unverified finding should not be “closed” as a false positive merely to lower warning counts.

## 17. Path Verification Note Template

~~~text
Finding:
  rule: possible-sql-injection
  primary: UserRepository.findByName -> Statement.executeQuery
  module/source set: api/main
  analyzed revision: <verified commit>

Source:
  HttpAdapter.handle(requestName) is modeled as HTTP input

Call chain:
  HttpAdapter.handle
  -> SearchService.searchByName
  -> UserRepository.findByName

Propagation:
  requestName -> supplied -> rawName
  -> rawName.trim() -> normalized -> name
  -> SQL concatenation -> executeQuery

Path conditions:
  no guard observed that prevents data reaching sink
  further application authorization/preconditions: verify separately

Models/assumptions:
  framework source model enabled?
  String.trim() not treated as SQL sanitizer
  method resolution matches runtime?

Classification:
  possible/confirmed/false-positive/needs-investigation

Evidence:
  code, contract, test/witness if available

Fix:
  PreparedStatement value parameterization

Validation:
  regression test + same scanner scope and rule profile
~~~

This is an **illustrative report template**, not a mandatory format for any specific tool. Lines with question marks or `<verified commit>` are **fields to fill with evidence**, not already-verified facts.

### 17.1. What Makes a Good Note?

Another colleague should be able to answer:

- **Which operation contains the issue?**
- **Where does the dangerous data or state come from?**
- **Which method/heap transfers are critical?**
- **What conditions must hold for it to occur?**
- **What evidence shows a real bug vs. merely a risk?**
- **What does the fix prevent and how was it verified?**

If a note only says “scanner reported high”, the person fixing it still cannot understand the causal path.

## 18. IDE, Build, and CI: Why Traces Differ for the Same Code

A finding may appear in the IDE but not in CI or vice versa due to:

| Cause | Consequence |
| --- | --- |
| **Different commit or unsaved file** | Source lines and data flows differ |
| **Different classpath/implementations** | Call graph picks different targets or misses callees |
| **Different source set/module** | A call path falls outside scan scope |
| **Different JDK/compiler/bytecode** | IR and line mapping info differ |
| **Different rule profile** | One engine does not run that check |
| **Different external models** | Source/taint/sanitizer/nullness assumptions differ |
| **Different scan budget** | Bounded exploration stops on different paths |
| **Baseline/suppression/filters** | Finding may be hidden even though the rule still detects it |
| **Incremental or diff-only reporting** | May display only newly introduced findings |
| **Partial/timed-out/skipped job** | “No findings seen” is not a complete scan |

**Reading a trace must be tied to the exact analysis run that produced it.** Do not use source at the latest HEAD to definitively explain an artifact built from an older commit.

### 18.1. When Is a “0 Findings” Conclusion Trustworthy?

Only when you know:

1. The scanner completed in the required state, without skips/timeouts.
2. Relevant modules, source sets, bytecode, and entry points were actually analyzed.
3. The call graph and libraries have models suitable for the rule in question.
4. The rule was enabled, not masked by suppressions/baselines or diff-only filtering.
5. Assumptions about Java semantics and environment match the intended scope.

Even when all conditions hold, the statement should be **“no violations of the checked property were detected within this scope and these assumptions”**; not a claim that the entire application has zero bugs of any kind.

## 19. Practice Exercises with Answers

### Exercise A — Distinguishing Call Chain and Data-Flow Path

~~~java
static void entry(String input) {
    helper();
}

static void helper() {
    sensitiveOperation("fixed");
}
~~~

**Question:** Is there a call chain from `entry` to `sensitiveOperation`? Is there a data path from `input` to the sink's argument in this example?

**Answer:** There is a call chain `entry → helper → sensitiveOperation`. There is no data path from `input` to the sink argument in this snippet because `helper` only passes the constant `"fixed"`. A call graph edge does not prove taint propagation.

### Exercise B — Tracing Across Returns

~~~java
static String identity(String x) {
    return x;
}

static String second(String external) {
    String y = identity(external);
    return y;
}
~~~

**Question:** Name the data-flow steps from `external` to the return of `second`.

**Answer:** `external` (caller parameter) → argument at `identity(external)` → parameter `x` → `return x` → variable `y` receiving the result → `return y`. If `external` is tainted, the return value may still be tainted.

### Exercise C — Is the Guard Enough to Rule Out Null Dereference?

~~~java
static int length(String name) {
    if (name == null) return 0;
    return name.length();
}
~~~

**Answer:** The guard blocks the `name==null` path before the dereference. Under the semantics of this snippet, `name` is non-null on the path to `length()`. If a scanner still reports it, check the trace, CFG, source version, and condition filtering; do not assume the code is buggy.

### Exercise D — Null Guard Is Not a Sanitizer

~~~java
static void query(java.sql.Statement stmt, String name)
        throws java.sql.SQLException {
    if (name == null) return;
    stmt.executeQuery(
            "SELECT id FROM users WHERE name = '" + name + "'");
}
~~~

**Question:** Why is a SQL injection warning still reasonable?

**Answer:** The guard only eliminates `null`. It does not prevent `name` from altering SQL syntax via concatenation. Fix with `PreparedStatement` value parameters; validation/nullness remains a separate task.

### Exercise E — Early Resource Exit Path

~~~java
static void save(java.nio.file.Path path, boolean skip)
        throws java.io.IOException {
    java.io.OutputStream out =
            java.nio.file.Files.newOutputStream(path);
    if (skip) return;
    out.write(42);
    out.close();
}
~~~

**Question:** Which statements could be primary/related locations? Is there another leak path?

**Answer:** `newOutputStream` creates the closing obligation; `return` is an early exit before closing. Additionally, if `write` throws `IOException`, `close` does not run. Use `try-with-resources` to handle exit paths per Java semantics.

### Exercise F — Object Aliasing

~~~java
Holder a = new Holder();
Holder b = a;
a.value = requestValue;
useSensitiveValue(b.value);
~~~

**Question:** Does data flow from `requestValue` to the sink? Why?

**Answer:** Yes, it can flow because `a` and `b` point to the same `Holder`. Writing `a.value` modifies the very field read by `b.value`. A trace may represent this with a `heap write` and `heap read` step.

### Exercise G — Infeasible Path Condition

~~~java
static void branch(int x) {
    if (x > 10) {
        if (x < 0) {
            dangerousOperation();
        }
    }
}
~~~

**Question:** Is a trace reaching `dangerousOperation` feasible?

**Answer:** No, because `x>10 ∧ x<0` is contradictory for Java `int`. A finding relying solely on this path may be a false positive; verify there is no other path or call target the analyzer meant to express.

### Exercise H — Missing SDK Source

A nullness warning has the trace:

~~~text
call PartnerSdk.lookup(id)
  -> return MAYBE_NULL
  -> name.length()
~~~

**Question:** Can we conclude the SDK definitely returns null? What is the verification approach?

**Answer:** Not certain. `MAYBE_NULL` could be a fallback due to a missing model or the actual contract. Check JAR bytecode, API docs, annotations, version, and the “not found” case. If evidence is lacking, classify as **needs investigation** or guard at the caller if appropriate, rather than arbitrarily suppressing.

### Exercise I — Two Reports from IDE and CI

The IDE shows a SQL injection warning, while CI reports 0 findings. CI only scans the `api` module, and the sink code resides in `batch-worker`.

**Question:** Is there a contradiction? What needs to be done?

**Answer:** Not necessarily. CI may **not be scanning the module containing the sink**, so you cannot infer the risk disappeared. Cross-check commit, module/source sets, call graph, rule profile, and analysis logs; then expand scope and re-run.

### Exercise J — Comprehensive Trace-Reading Practice

Given the chain:

~~~text
1. HttpController.requestParameter -> data TAINTED
2. Service.format(value)           -> return still TAINTED
3. Repository.buildSql(result)     -> concatenated SQL
4. executeQuery(sql)               -> sink
Path guard: value != null
External formatter implementation: unavailable
~~~

**Question:** Which statement is most accurate?

A. The guard `value != null` eliminated SQL injection.

B. The formatter can be treated as a sanitizer because of its method name.

C. There is a **potential taint path** to the SQL sink; check the formatter contract, feasibility, and switch SQL to parameterization.

D. The scanner definitely observed an attack.

**Answer:** **C**. A null guard is not a SQL sanitizer, a formatter's name does not prove sanitization, and a static trace is not a log of an attack that occurred.

## 20. Key Takeaways

- **Read a finding across three layers:** **call** chain, **data-flow** path, and **control-flow** conditions. Do not treat a call graph edge as proof that data reached a sink.
- **Primary location** usually indicates the error site or fix site; **related locations** add source, assignment, parameter, return, heap, guard, and other links.
- For interprocedural Java, check **receiver, overload, argument–parameter binding, returns, and side effects**. Aliasing, collections, dynamic dispatch, reflection, and non-JVM code can complicate or break traces.
- **Path feasibility** is a separate question. A trace under over-approximation may include spurious paths; a reproducible witness provides stronger evidence. `UNKNOWN` or missing implementations do not mean a path is infeasible.
- **Sanitizers and guards must match the sink.** A null guard does not make SQL safe; `trim()` is not a SQL sanitizer; `PreparedStatement` parameterizes values in the SQL example.
- For **nullness, resources, and taint**, inspect both normal and exceptional paths, including early returns, `finally`, and ownership.
- When verifying across **IDE, build, and CI**, always cross-check commit, module, source set, bytecode/classpath, rule profile, suppressions, and job status. **0 findings does not prove the entire system is safe.**
- A good triage report requires **path evidence, applicability conditions, unknowns, root-cause remediation, and post-fix verification results**, not just a severity label.
