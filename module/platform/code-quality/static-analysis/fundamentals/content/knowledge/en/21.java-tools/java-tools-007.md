# CodeQL, Infer, and Examples of Dataflow and Interprocedural Analysis

## Learning Objectives

After this lesson, you can:

- Distinguish **code querying with CodeQL** from **automated static analysis with Infer**, know which classes of questions each tool addresses, and avoid assuming both detect the same defect set by default.
- Distinguish **data flow** (value flow), **taint tracking** (propagation of untrusted data), **source**, **sink**, **sanitizer/barrier**, and **method summary**.
- Read a Java example tracing an HTTP parameter across multiple methods to JDBC; explain why SQL string concatenation differs from **`PreparedStatement` parameter binding**.
- Understand how to build a **CodeQL database**, query interprocedural flow paths, read traces, and identify assumptions required in source/sink queries.
- Understand how **Infer** analyzes Java procedures, infers abstract states across calls, and emits warnings such as null dereferences or resource leaks within enabled checkers.
- Distinguish **call graph**, dynamic dispatch, control paths, heap aliasing, and side effects; explain why each factor can cause false positives or false negatives.
- Design comparisons and regression tests with **true bug cases, safe cases**, complete analysis status, and reproducible reports.
- Identify what to record when integrating tools into IDE, build, and PR/CI: commit, JDK, classpath, rule versions, configs, source/bytecode, and scan scope.

This lesson belongs to the **Java Tools** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module explores static analysis of Java source and bytecode from CFG, dataflow, and abstract interpretation to bug/security detection rules, reading warnings, spotting false positives, and integrating tools into IDE, build, and CI. This lesson focuses on **interpreting the true nature of results** when two tools approach a program through different models.

> **Core message:** CodeQL and Infer are not two different spellings of a single "find all bugs" command. CodeQL excels at **semantic code databases + queries**, including dataflow/taint libraries; Infer excels at **automated, interprocedural program analysis with state abstraction** for supported checkers. Both depend on inputs and analysis scope. **Zero warnings do not by themselves prove a program safe.**

## 1. Two Tools Answer Different Questions

| Aspect | CodeQL for Java | Infer for Java |
|---|---|---|
| Dominant usage | Extract code into a **database**, run queries/rules to find structures and data relationships | **Capture** compilation and analyze procedures with engine checkers |
| Typical strengths | AST, types/expressions, call graphs, dataflow, source-to-sink taint, customizable security queries | Finding selected correctness/resource/nullness issues and interprocedural reasoning via abstract states |
| Flow model | Libraries for **local/global data flow**, **taint tracking**, sources–sinks, and additional steps per config | Reasoning via **procedure summaries**, heap/variable states, and checker-specific property checks |
| Required inputs | Database matching Java source/build, libraries/query packs, and suitable models | Captured compiler invocations, relevant source/bytecode, checker config |
| Typical output | Findings with rule ID, location, source–sink paths if path query | Findings with bug type, location, and trace/procedure info per checker/version |
| Customization | Write queries in **QL**, using CodeQL libraries and packs | Mainly configuring checkers, tools, and models; extensibility depends on Infer and setup |
| Do not assume | Any query proves a real exploit; built-in models cover all libraries | Infer detects SQL injection like every CodeQL query by default; every bug class is supported |

When comparing results, compare **the same property and the same assumptions**. For example, a CodeQL query checking "user-controlled data enters dynamic SQL syntax" **is not equivalent** to an Infer checker checking "possible null dereference".

### Do Not Ask "Which Tool Is More Accurate?" When Properties Differ

- CodeQL can find long taint paths, yet a custom query may miss a source or sink.
- Infer can catch nullness bugs in a small method, yet not be configured to check that taint risk class.
- Both tools warning on the same line does not mean for **the same reason**: one may rely on an interprocedural data path, the other on receiver abstract state.

**First exercise when receiving a finding:** record **rule, target property, entry point, model, and scope** before comparing tools.

## 2. How Does Data Flow Differ from Taint Tracking?

**Data flow** describes how values or value information propagate through assignments, expressions, calls, and return values. A simple flow step:

```java
String original = input;
String copied = original;
use(copied);
```

Here, `copied` holds the exact reference/value assigned from `original`; the analyzer can link nodes in the dataflow graph.

**Taint tracking** describes dependency on untrusted data. Taint usually **propagates across value transformations**:

```java
String userText = request.parameter("q");
String trimmed = userText == null ? "" : userText.trim();
String prefixed = "search:" + trimmed;
use(prefixed);
```

`trim` and string concatenation do not preserve the original string verbatim, yet `prefixed` remains **influenced** by `userText`. They **are not automatically sanitization steps** for every sink.

| Concept | Definition | Example |
|---|---|---|
| **Source** | Where untrusted-class data enters the model | `request.parameter("id")` |
| **Propagation step** | Path transmitting information/taint | Assignments, string concatenation, parameter passing, returns |
| **Sink** | Sensitive operation when receiving improperly handled data | `Statement.executeQuery(sql)` |
| **Sanitizer/barrier** | Blocks or removes risk **appropriate to the property context** | Parameter binding at SQL value positions |
| **Additional model** | Rules for APIs/libraries the analyzer does not understand out of the box | SDKs returning user data or JDBC wrappers |

### Taint Is Not a Single Universal "Bad" Label for Every Context

`String.trim()` does not make SQL injection safe; `HtmlUtils.escapeHtml(...)` (illustrative function name), even if properly escaping HTML, **does not turn a string into a safe file path**. In Java, properties like SQL syntax, command execution, HTML output, and path traversal have **different sinks and appropriate mitigations**.

Do not mark a method as an "all-purpose sanitizer" simply because its name contains `clean`, `escape`, or `validate`.

## 3. Local Flow vs. Interprocedural Flow

Two key concepts:

**Local data flow**: tracks flow within a single function/procedure body. Example:

```java
static String localCopy(String input) {
    String a = input;
    String b = a;
    return b;
}
```

**Global/interprocedural data flow**: tracks flow **across method boundaries**:

```java
static String stepOne(String input) {
    return stepTwo(input);
}

static String stepTwo(String value) {
    return value.trim();
}
```

To infer that `stepOne`'s parameter affects its return value, the analyzer must model:

1. Argument `input` is passed to parameter `value` of `stepTwo`.
2. Calling `value.trim()` produces a result depending on `value`.
3. The return value of `stepTwo` becomes the return value of `stepOne`.

A simple graph:

```text
stepOne(input)
      |
      v
stepTwo(value)
      |
      v
 value.trim()
      |
      v
return in stepTwo
      |
      v
return in stepOne
```

The **call graph** indicates which methods can call which methods. The **dataflow graph** indicates between which locations values/information can pass. Having a call edge **is not sufficient** to conclude every caller argument reaches every callee parameter or return.

## 4. Multi-Layer Java Example: HTTP Data Flowing to JDBC

We build a **pure Java** example requiring no Spring to understand the flow. Assume data inside `RequestInput` comes from an untrusted external request.

*Illustrative file: `src/main/java/demo/FlowDemo.java`; the Java code below presents classes in package `demo`.*

```java
package demo;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Map;

final class RequestInput {
    private final Map<String, String> values;

    RequestInput(Map<String, String> values) {
        this.values = values;
    }

    String parameter(String name) {
        return values.get(name);
    }
}

final class TextTransform {
    static String normalize(String raw) {
        return raw == null ? "" : raw.trim();
    }
}

final class UserRepository {
    private final Connection connection;

    UserRepository(Connection connection) {
        this.connection = connection;
    }

    void unsafeLookup(String id) throws SQLException {
        String sql =
            "SELECT name FROM users WHERE id = '" + id + "'";
        try (Statement stmt = connection.createStatement();
             ResultSet rows = stmt.executeQuery(sql)) {
            while (rows.next()) {
                System.out.println(rows.getString(1));
            }
        }
    }

    void parameterizedLookup(String id) throws SQLException {
        String sql = "SELECT name FROM users WHERE id = ?";
        try (PreparedStatement stmt = connection.prepareStatement(sql)) {
            stmt.setString(1, id);
            try (ResultSet rows = stmt.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getString(1));
                }
            }
        }
    }
}

final class UserService {
    private final UserRepository repository;

    UserService(UserRepository repository) {
        this.repository = repository;
    }

    void findUnsafe(String requestedId) throws SQLException {
        String normalized = TextTransform.normalize(requestedId);
        repository.unsafeLookup(normalized);
    }

    void findParameterized(String requestedId) throws SQLException {
        String normalized = TextTransform.normalize(requestedId);
        repository.parameterizedLookup(normalized);
    }
}

public final class FlowDemo {
    private FlowDemo() {}

    public static void handleUnsafe(
            RequestInput request, Connection connection)
            throws SQLException {
        String id = request.parameter("id");
        UserService service =
            new UserService(new UserRepository(connection));
        service.findUnsafe(id);
    }

    public static void handleParameterized(
            RequestInput request, Connection connection)
            throws SQLException {
        String id = request.parameter("id");
        UserService service =
            new UserService(new UserRepository(connection));
        service.findParameterized(id);
    }
}
```

This is a training fixture, **not a self-launching HTTP server**: `handleUnsafe` and `handleParameterized` represent controller-layer entry points. No DB connection is created or query executed in this lesson.

### Two Interprocedural Paths

```text
RequestInput.parameter("id")        [source]
             |
             v
     FlowDemo.handleUnsafe
             |
             v
   UserService.findUnsafe
             |
             v
   TextTransform.normalize
             |
             v
  UserRepository.unsafeLookup
             |
             v
     String concatenation
             |
             v
 Statement.executeQuery(sql)         [sink]

Replacing unsafeLookup branch with parameterizedLookup:
    PreparedStatement + setString(1, id)
             |
             v
   value bound separately from SQL syntax
```

The difference lies in **how data influences query syntax**. The input data may remain tainted, yet **proper parameter binding** is the right control for SQL value positions in this example.

**Limitation:** `PreparedStatement` does not automatically guarantee authorization or proper customer/tenant access rights. A finding checking SQL injection and a finding checking object-level authorization address different properties.

## 5. Why Is Interprocedural Analysis Needed to Find the Path?

In `FlowDemo.handleUnsafe`, we only see:

```java
String id = request.parameter("id");
service.findUnsafe(id);
```

There is no `Statement.executeQuery` here. In `UserRepository.unsafeLookup`, we see the sink yet do not know where `id` came from if analyzing only that method body:

```java
String sql = "SELECT name FROM users WHERE id = '" + id + "'";
stmt.executeQuery(sql);
```

The interprocedural path must connect multiple relationships:

\[
Source
\rightarrow ActualArgument
\rightarrow FormalParameter
\rightarrow ReturnValue
\rightarrow Field/Argument
\rightarrow Sink.
\]

For the example:

1. The result of `RequestInput.parameter` is treated as a **taint source**.
2. The value is assigned to `id` and passed into `UserService.findUnsafe`.
3. `TextTransform.normalize` receives `requestedId` and returns a string dependent on input.
4. `repository.unsafeLookup` receives the result via parameter `id`.
5. The `+` operator builds a SQL string containing that data.
6. `Statement.executeQuery(String)` receives the dynamic SQL string.

**Taint tracking** must preserve dependency across `trim()` and string concatenation. A **pure value-preserving dataflow** engine might not treat a transformation's output as the same value; that is why CodeQL distinguishes dataflow from taint tracking options.

### When Is a Connecting Edge Wrong?

If `findUnsafe` ignores `requestedId` and always calls `unsafeLookup("fixed")`, the request source **no longer influences the sink along that path**. The call graph still contains the call edge, yet that taint path must vanish.

From "function A calls function B" you cannot infer "every parameter of A taints all state of B".

## 6. How Does CodeQL Model Java Analysis?

A typical workflow:

```text
Source/build invocation + dependencies
                  |
                  v
          CodeQL extractor
                  |
                  v
         CodeQL database
  (syntactic/semantic entities)
                  |
                  v
          QL query / query suite
                  |
                  v
   DataFlow/TaintTracking libraries
                  |
                  v
     Findings and path information
```

CodeQL provides the **QL** language to ask questions about expressions, methods, types, calls, and flow relationships. Queries can:

- Find **syntactic patterns**, such as `executeQuery` calls taking an argument.
- Find **local flow** relationships between two points in one method.
- Find **global dataflow/taint** crossing multiple methods.
- Check source–sink with specific data types and API models.

**How the query is written determines the warning type.** A query finding all `executeQuery(String)` calls does not automatically distinguish fixed SQL strings from SQL built from untrusted data.

### A Syntactic Query Is Only a First Step

Illustrative QL example:

```ql
import java

from MethodAccess call
where call.getMethod().getName() = "executeQuery"
select call, "Review this SQL query call."
```

This query finds calls named `executeQuery`. It **does not** determine:

- Whether the argument is request-controlled.
- Whether the query uses parameter binding.
- Which `Statement`/`PreparedStatement` is the actual receiver.
- Whether the call path is reachable in the application.

Furthermore, how nodes are represented in CodeQL libraries and exact method resolution accuracy depend on database/rule pack; treat results as **syntactic illustration samples**, not a complete SQL injection detector.

## 7. Preparing a Java CodeQL Database

An illustrative command form on a system with **CodeQL CLI**, **JDK**, and **Gradle Wrapper** properly configured:

```bash
# At the root of a Java project using Gradle.
# With a CodeQL CLI supporting Java manual build mode:
codeql database create codeql-db \
  --language=java \
  --build-mode=manual \
  --source-root=. \
  --command="./gradlew --no-daemon clean classes"
```

Options depend on **CLI version and extraction mode**. Some versions/workflows use auto-build or buildless modes; **do not assume one command fits every project**. On Windows, line continuation and wrappers may differ. This command is **reference documentation only**, not executed in this lesson.

Once the database exists, an analysis command using a query pack:

```bash
# Requires the corresponding CodeQL query pack to be available and resolved.
codeql database analyze codeql-db codeql/java-queries \
  --format=sarif-latest \
  --output=codeql-results.sarif
```

Pack names, versions, download methods, and suite contents vary by **CodeQL release, environment, and configuration**. Pin a pack version compatible with your database and archive the list of actually executed queries.

### Facts to Archive Alongside the Database

- Git commit / dirty state of source.
- JDK, toolchain, and build invocation.
- Source roots, generated code, and captured artifacts/classpath.
- Versions of CodeQL CLI, extractor, and query packs.
- External libraries/components used for method modeling.
- Exact query set, configs, and source/sink models applied.
- Successful extraction status, skipped modules, and logs.

**Invalid databases or missing classes must not be interpreted as "proven bug-free".**

## 8. Interprocedural CodeQL Query for the JDBC Example

The QL snippet below presents the **structure of a path query** using CodeQL's modular dataflow API: defining sources as `demo.RequestInput.parameter` results and sinks as the first argument of `java.sql.Statement.executeQuery(String)`.

```ql
/**
 * @name Example: request data reaching dynamic SQL
 * @description Teaching query for request-to-JDBC taint flow
 * @kind path-problem
 * @id java/example/request-to-dynamic-sql
 * @problem.severity warning
 * @precision medium
 */
import java
import semmle.code.java.dataflow.DataFlow
import semmle.code.java.dataflow.TaintTracking

module SqlFlowConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(MethodAccess call |
      source.asExpr() = call and
      call.getMethod().getName() = "parameter" and
      call.getMethod().getDeclaringType()
        .hasQualifiedName("demo", "RequestInput")
    )
  }

  predicate isSink(DataFlow::Node sink) {
    exists(MethodAccess call |
      call.getMethod().getName() = "executeQuery" and
      call.getMethod().getDeclaringType()
        .hasQualifiedName("java.sql", "Statement") and
      sink.asExpr() = call.getArgument(0)
    )
  }
}

module SqlTaintFlow = TaintTracking::Global<SqlFlowConfig>;
import SqlTaintFlow::PathGraph

from SqlTaintFlow::PathNode source,
     SqlTaintFlow::PathNode sink
where SqlTaintFlow::flowPath(source, sink)
select sink.getNode(), source, sink,
  "Untrusted request data flows into dynamic SQL."
```

**Limits that must be stated clearly:** This is a **training query bound to the fixture's API and package names**, illustrating how `DataFlow::ConfigSig` and `TaintTracking::Global` are written. It is not a tested production security query, and **was not compiled or run in this lesson**. When practicing, cross-check CodeQL Java library APIs and query metadata against the **CodeQL version in use**, as some APIs, libraries, and query packs change across versions.

### Reading Each Configuration Part

**Source:**

```ql
source.asExpr() = call
```

indicates the source node is the result value of a `MethodAccess` matching `RequestInput.parameter(...)`.

**Sink:**

```ql
sink.asExpr() = call.getArgument(0)
```

indicates we inspect argument expression `0` of `executeQuery(String)`. Calls to `PreparedStatement.executeQuery()` **have no SQL argument** and thus do not match this sink. The query does not treat every JDBC call as dangerous.

**Global taint flow:**

```ql
module SqlTaintFlow = TaintTracking::Global<SqlFlowConfig>;
```

requests checking data dependency from source to sink **across multiple functions**, not solely within one method body.

**Path query:**

```ql
SqlTaintFlow::flowPath(source, sink)
```

enables outputting an explanation path with appropriate source/sink nodes instead of only a boolean yes/no result.

### Why Do Production Queries Need Refinement?

A real-world rule usually needs to:

- Recognize sources from HTTP frameworks, RPC, files, queues, or config parameters per trust boundaries.
- Recognize multiple SQL sinks and related JDBC/ORM wrappers.
- Handle transformations, builder APIs, and library methods.
- Handle **parameter-bound** value positions properly.
- Limit false positives via source/sink conditions and property specifications.
- Verify compatibility with query packs and database extraction.

Matching only method name `parameter` would misidentify unrelated methods sharing that name in other classes as sources; constraining the **qualified type** reduces noise. Yet even exact type constraints do not verify **in reality** whether the object's data is client-controlled; that is an assumption of the fixture.

## 9. CodeQL Local vs. Global: Choosing the Right Analysis Level

A simple problem:

```java
static String withinOneMethod(String raw) {
    String a = raw;
    String b = a;
    return b;
}
```

Many relationships can be solved with **local data flow**, which typically has narrower scope and lower cost.

Yet for the path:

```text
RequestInput.parameter
 -> FlowDemo.handleUnsafe
 -> UserService.findUnsafe
 -> TextTransform.normalize
 -> UserRepository.unsafeLookup
 -> Statement.executeQuery
```

inspecting a single method cannot connect source to sink. **Global/interprocedural flow** with call/callee models is required.

| Question | Suitable Level |
|---|---|
| Is `raw` assigned directly to `tmp` inside this method? | Local data flow |
| Can `tmp` reach the `executeQuery` parameter in the same method? | Local dataflow or local taint depending on transformation |
| Does an HTTP parameter in controller reach JDBC in repository? | Global taint |
| Which runtime interface implementation does a branch depend on? | Call graph and points-to/context modeling |
| Can two variables point to the same heap object? | Alias/heap abstraction |
| Does a call close a resource on exceptional paths? | Control flow, effects, and interprocedural summaries |

**Global** does not mean omnipotent: if library models are missing or the program loads classes via reflection, the tool can still miss real paths.

## 10. Dataflow via Method Summaries

To scale, many analyzers construct or use **method summaries** instead of re-analyzing every method body from scratch at every call site.

Example:

```java
static String keepDependency(String input) {
    return "prefix:" + input.trim();
}
```

A taint summary may express:

```text
input param #0 tainted
       |
       v
return value tainted
```

However, **"return depends on input"** does not mean **"return equals input"**. This is a taint relationship, not value identity.

### Summaries Can Skew Results in Two Directions

- If a tool **lacks a model** for a library that propagates taint from input to output, it can **miss** a source→sink path.
- If a tool assumes **every** output depends on all inputs even when the function returns a constant, it can produce **false positives**.
- If a summary assumes the return is always non-null when runtime can return null, NPE checks can emit **false negatives**.

When results differ between two tool versions, inspect **method summary versions, JDK, and runtime libraries** before concluding code behavior changed.

## 11. How Does Infer Differ from CodeQL in Interprocedural Analysis?

Infer is a static analysis system rooted in **automated program analysis** research. For Java, the tool collects program data via a **capture** step hooked into compilation, then analyzes procedures using supported checkers.

Intuitively:

```text
Java compilation
      |
      v
Infer capture / intermediate representation
      |
      v
Analyze procedures and build summaries
      |
      v
Propagate states/effects across calls
      |
      v
Checker findings and trace/report
```

Several Infer analysis families relate to **abstract interpretation**, reasoning over **heap/ownership/aliasing**, **separation logic/bi-abduction**, or engines like **Pulse** depending on version and checker. Do not assign **one specific algorithm** to **all** checkers and all Infer versions.

### Interprocedural in Infer Does Not Equal a CodeQL Global Taint Query

CodeQL queries first define **sources/sinks and ask whether taint flows**. Infer can track abstract states of callers/callees to detect:

- a reference that **may be null** when dereferenced;
- a resource opened yet having an **unclosed exit path**;
- a dangerous operation on object state;
- other issue types supported by the checker/version.

The similarity is that both **must reason across calls**. The differences are **target properties, IR, algorithms, and checker configuration**.

**Never use Infer staying silent on SQL taint in the fixture to conclude Infer has a false negative**, unless an exact SQL taint checker/rule was enabled and documented as supported.

## 12. Interprocedural Java Example for Infer: Null Dereference

An independent fixture for nullness:

*Illustrative file: `InferNullDemo.java`. The snippet requires no external libraries beyond the JDK.*

```java
public final class InferNullDemo {
    private InferNullDemo() {}

    static String fetchName(boolean missing) {
        return missing ? null : "Ada";
    }

    static int unsafeLength(boolean missing) {
        String name = fetchName(missing);
        return name.length(); // NPE when missing == true.
    }

    static int safeLength(boolean missing) {
        String name = fetchName(missing);
        return name == null ? 0 : name.length();
    }

    static int safeConstant() {
        return fetchName(false).length(); // 3.
    }
}
```

**Real bug path:**

```text
unsafeLength(true)
       |
       v
fetchName(true)
       |
       v
return null
       |
       v
name.length()
       |
       v
NullPointerException
```

Analysis looking only at `name.length()` without inferring `fetchName`'s return lacks evidence. Interprocedural reasoning can summarize:

\[
fetchName(missing=true) \Rightarrow result=null.
\]

Hence:

\[
unsafeLength(true)\Rightarrow NPE.
\]

In `safeLength`, the guard checks null before dereferencing. In `safeConstant`, the caller passes constant `false`, so the method returns a concrete non-null string.

### Will Infer Definitely Report All Three Cases Properly?

**Never claim that without running that exact tool version.** Results depend on checkers, configuration, branch/contract reasoning, summaries/context, and path support. The example supplies **Java semantic ground truth** for comparing observed outputs, not a log of an executed Infer run.

If `safeConstant` is flagged, the tool may have lost precision on **parameter values between caller and callee**. If `unsafeLength` goes unreported, check whether the nullness checker is enabled, code was captured, entry points, and summaries before claiming an engine bug.

## 13. Illustrating Running Infer During Java Compilation

In a supported environment, a typical Infer workflow is **running the build command under Infer's capture**.

Example with `InferNullDemo.java` in the working directory:

```bash
# Illustrative command in an environment with javac and Infer.
infer run -- javac -d . InferNullDemo.java
```

For larger build projects, you may wrap compiler invocations through Maven, Gradle, or scripts:

```bash
# Illustrative invocation structure, use only if real build
# and Infer version in use support capturing this command.
infer run -- ./gradlew --no-daemon clean classes
```

**Important practical notes:**

- Infer must **capture actual compilation activity**, not merely see source files on disk.
- Incremental builds may skip invoking the compiler for up-to-date classes, omitting procedures from analysis.
- Build integration, OS/JDK support, and capture steps vary across Infer releases.
- If a command or checker is unsupported in your environment, never treat an empty report as "bug-free".
- **The commands above were not run in this lesson**; they serve solely as examples for self-practice projects.

A verification check diagram:

```text
Did the build actually recompile Java?
          |
          +-- no --> capture may omit procedures
          |
          +-- yes
                 |
                 v
        Did Infer receive compile info?
                 |
                 v
        Are required checkers enabled?
                 |
                 v
        Is report/trace complete?
```

"Build succeeded" does not automatically prove **Infer analyzed the entire program**.

## 14. Reading an Infer Finding Without Confusing Possibility with Certainty

An illustrative warning:

```text
Kind: NULL_DEREFERENCE
Method: InferNullDemo.unsafeLength
Location: return name.length()
Reason: name may be null after fetchName(...)
```

**This is a lesson-authored sample report**, not output from a real Infer run. Exact issue names and report fields vary by version/checker.

Analysis:

1. **Receiver** is reference `name` in `name.length()`.
2. **Null origin** is the `missing=true` branch inside `fetchName`.
3. **Call path** is `unsafeLength(true) → fetchName(true)`.
4. **Java exception** is `NullPointerException` at the dereference.
5. **Witness** is simply calling `unsafeLength(true)`.

If a report only states "may be null", that is usually a **possibility under the model**, not necessarily a claim that **every call to `unsafeLength` crashes**. `unsafeLength(false)` returns 3.

### How to Verify

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class InferNullDemoTest {
    @Test
    void concreteCounterexampleExists() {
        assertThrows(
            NullPointerException.class,
            () -> InferNullDemo.unsafeLength(true)
        );
    }

    @Test
    void safeVariantsRespectTheirContracts() {
        assertEquals(0, InferNullDemo.safeLength(true));
        assertEquals(3, InferNullDemo.safeLength(false));
        assertEquals(3, InferNullDemo.safeConstant());
    }
}
```

JUnit serves as **runtime evidence** for the example; it **does not test Infer itself**. To test Infer itself, the pipeline must run the tool and assert presence/absence of checker findings on corresponding fixtures.

## 15. Resource Leaks: Another Problem Needing Interprocedural Flow

Suppose a resource-owning method has a contract requiring it **to close the resource on every exit path**:

```java
import java.io.IOException;
import java.io.InputStream;

final class ResourceExample {
    static int unsafeRead(InputStream input) throws IOException {
        int first = input.read();
        if (first < 0) {
            return -1; // Skips close if this method is the owner.
        }
        input.close();
        return first;
    }

    static int safeRead(InputStream input) throws IOException {
        try (InputStream owned = input) {
            return owned.read();
        }
    }
}
```

**Crucial condition:** This example is only an ownership bug if `ResourceExample` **is responsible for closing `input`**. If the caller retains ownership and the callee merely borrows to read, you cannot label it a resource leak just because the callee omits `close()`.

In `unsafeRead`, not only does `first < 0` skip `close`. `read()` itself can also throw `IOException` before `close()`. In `safeRead`, Java's `try-with-resources` language mechanism closes the resource upon exiting the block, including exception paths.

This illustrates why static analyzers need:

- CFGs with **normal and exceptional edges**;
- summaries of `read()` and `close()`;
- alias/ownership tracking when streams pass across callees;
- modeling of `try-with-resources` in source or bytecode.

Infer may offer checkers for certain resource types, yet **which resources are modeled** depends on checker, library, and version. Never claim Infer always detects every leak for every `AutoCloseable`.

## 16. CodeQL and Infer Need Call Graphs, Yet Do Not Understand Them Identically

Java has **dynamic dispatch**: the target of an instance call can change with the runtime object.

```java
interface LabelSource {
    String get();
}

final class SafeLabelSource implements LabelSource {
    @Override
    public String get() {
        return "ready";
    }
}

final class NullableLabelSource implements LabelSource {
    @Override
    public String get() {
        return null;
    }
}

final class LabelConsumer {
    static int length(LabelSource source) {
        return source.get().length();
    }
}
```

If a caller passes `new NullableLabelSource()`, a real NPE occurs. If the caller definitely passes `new SafeLabelSource()`, that specific call is null-safe. An analysis using only **static type `LabelSource`** may consider both implementations; a sufficiently context-sensitive analysis can distinguish them.

**Regarding FPs:** including an implementation that cannot be instantiated/called within a verified **closed-world** scope can create spurious paths.

**Regarding FNs:** missing implementations loaded via dependencies, plugins, reflection, or dependency injection can omit real bug paths.

### Specify Which Question You Are Asking

- "Does `LabelConsumer.length` have **any valid input** causing NPE?" Yes, when given an implementation returning null.
- "Does calling with `new SafeLabelSource()` cause NPE on that receiver?" No, per the method body shown.
- "In the running system, which implementation does the framework supply?" Requires injection/runtime info.

The same code with **different input sets and entry points** leads to different conclusions, without tools necessarily contradicting each other.

## 17. Heap, Aliasing, and Field Updates: Flow Is Not Only Through Local Variables

```java
final class Holder {
    String text;

    Holder(String text) {
        this.text = text;
    }
}

final class HeapExample {
    static int aliasBug() {
        Holder first = new Holder("ok");
        Holder second = first;
        second.text = null;
        return first.text.length(); // Real NPE.
    }

    static int distinctObjects() {
        Holder first = new Holder("ok");
        Holder second = new Holder("other");
        second.text = null;
        return first.text.length(); // 2.
    }
}
```

The two cases differ only in how `second` is created:

- `second=first`: **must-alias**; updating `second.text` affects `first.text`.
- `second=new Holder(...)`: two separate `new` allocations; no alias between newly created objects in the example.

An abstract heap node may represent many concrete objects. If a tool merges them too broadly, it may over-report; if it drops real aliases, it may miss bugs. Both CodeQL and Infer must use a **heap/object model suited to the property** to follow such paths, with accuracy varying by rule/engine.

### Do Not Infer from Variable or Class Names

Two variables of the same `Holder` type **do not prove the same object**. Two references with different names **do not prove distinct objects**. Rely on **points-to/may-alias/must-alias** and branch conditions.

## 18. Why Might CodeQL Report Rightly While Infer Stays Silent, or Vice Versa?

| Observation | Likely Explanation | How to Verify |
|---|---|---|
| CodeQL finds SQL taint; Infer reports nothing | The two tools are not running the same rule class; Infer checker does not support/enable this taint | Inspect list of executed checkers/rules |
| Infer reports NPE; CodeQL SQL query stays silent | CodeQL query only searches SQL flows, not NPEs | Run rules/queries for the same property |
| CodeQL misses taint path through SDK | Missing SDK summary/propagation step, missing source/sink | Add models/fixtures for wrappers and pin dependencies |
| Infer misses findings in a new file | Compiler invocation did not capture the file due to incremental build | Clean build; verify capture and scope |
| Both warn on same line with different traces | One relies on caller paths, the other on local state or contracts | Inspect method summaries and evidence paths |
| Finding counts differ on same commit | Rule profiles, severities, baselines, tool versions, and scopes differ | Archive manifests and compare raw findings |
| One tool warns on safe case | Over-approximation lost guard/alias/context; possible FP | Build PC and verifying witness |
| One tool misses real bug case | Incomplete models/libraries or entry points; possible FN **if property is supported** | Check versions, scope, and positive fixtures |

### When Can a False Negative Be Recorded?

Call it a **false negative of rule `R`** only if:

1. The case genuinely violates `R` under the defined scope.
2. Rule/checker `R` is declared **active and supporting** that case.
3. Source/file/callees were captured and fully analyzed.
4. The report lacks the expected finding after checking suppressions/baselines.

If a tool **has no SQL injection rule**, failing to report SQL injection **is not automatically an FN** of that tool. If capture failed, the accurate status is **incomplete**, not TN.

## 19. False Positives: A Path in the Model Is Not Necessarily a Java Path

Example of lost correlation:

```java
final class CorrelationExample {
    static int safe(boolean flag) {
        int x = flag ? 0 : 1;
        int y = flag ? 1 : 0;
        return 10 / (x + y);
    }
}
```

For every `flag` value, `x+y=1`. Yet after joining, a non-relational interval domain may record `x∈[0,1], y∈[0,1]` and deem `x=y=0` possible. It can report division by zero **even though no `flag` input can produce that pair**.

\[
\begin{aligned}
flag=true &\Rightarrow (x,y)=(0,1),\\
flag=false &\Rightarrow (x,y)=(1,0),\\
&\Rightarrow x+y=1.
\end{aligned}
\]

Distinguish:

- **CFG path:** traverses syntactically valid branches.
- **Abstract path:** contains merged abstract state pairs.
- **Concrete witness:** real Java inputs and execution triggering the exact bug.

A "possible division by zero" finding here is a **false-positive candidate** requiring proof via branch correlation. A SAT result inside an interval model may merely be **SAT of the abstraction**, not a runtime witness.

Thus, when reading CodeQL or Infer traces, never assume every node in an explanation path belongs to **one single proven feasible execution** unless the tool commits to that guarantee.

## 20. False Negatives: Java Semantics and Missing Callees

A real bug can be missed if a tool models `int` as unbounded mathematical integers:

```java
final class OverflowExample {
    static int overflowMakesBranchReachable(int x) {
        if (x + 1 < x) {
            int divisor = 0;
            return 10 / divisor;
        }
        return 1;
    }
}
```

In Java `int` arithmetic, for `x=Integer.MAX_VALUE`, `x+1` overflows to `Integer.MIN_VALUE`. The true branch and division by zero **can execute**. In mathematical integers without overflow, `x+1<x` is unsatisfiable.

**Solver models mismatching JVM semantics** can prune real paths falsely.

Another FN occurs when library bodies/summaries are missing:

```java
static int caller(String text) {
    String value = ExternalApi.process(text);
    return value.length();
}
```

`ExternalApi` is an assumed API. If runtime `process` can return null while the summary claims always non-null, the analyzer can miss the NPE. If an overly broad summary claims nullable while the specific dependency always returns non-null in proven scope, it may over-report.

**Zero warnings** only reflect scope, rules, models, and completion conditions; they do not replace verifying all actual JVM paths.

## 21. How Do Configurations and Versions Affect Results?

A comparable analysis run can be modeled as:

\[
F=Analyze(P,A,D,R,C,S,E,B),
\]

where:

- `P`: source snapshot/commit and generated sources;
- `A`: artifact/bytecode actually analyzed;
- `D`: resolved dependencies, classpath, and method summaries;
- `R`: engine, checker, or query/rule pack versions;
- `C`: effective config, source/sink models, exclusions, suppressions;
- `S`: modules, entry points, full/incremental mode, reporting scope;
- `E`: JDK, OS, required build/runtime environment;
- `B`: budget/timeouts, cache, and completion status.

Do not record merely "CodeQL vX" or "Infer vY": the same tool binary may run with **different query packs/rule configs**, or builds may emit different bytecode.

### Reference Manifest for Both Tools

```yaml
# SELF-DEFINED metadata template; not actual tool output.
run:
  id: "EXAMPLE_CI_JOB"
  commit: "EXAMPLE_FULL_GIT_SHA"
  working_tree_clean: true

java:
  compile_jdk: "EXAMPLE_VENDOR_AND_VERSION"
  artifact_digest: "EXAMPLE_SHA256"
  resolved_classpath_digest: "EXAMPLE_SHA256"

codeql:
  database_id: "EXAMPLE_DB"
  cli_version: "EXAMPLE_CODEQL_VERSION"
  query_pack_revision: "EXAMPLE_QUERY_PACK"
  source_sink_config_digest: "EXAMPLE_SHA256"

infer:
  engine_version: "EXAMPLE_INFER_VERSION"
  capture_command: "EXAMPLE_BUILD_COMMAND"
  checker_profile_revision: "EXAMPLE_PROFILE"
  captured_procedure_count: "EXAMPLE_COUNT"

analysis:
  scope: "full-fixture-suite"
  completion: "COMPLETE"
  baseline_digest: "EXAMPLE_SHA256"
  report_digest: "EXAMPLE_SHA256"
```

All `EXAMPLE_*` values are placeholders. Never place secrets, tokens, or customer data inside manifests. **Hashes do not replace retrievability of original artifacts**; reproducing a run requires keeping or retrieving source, JARs, configs, and matching query packs.

## 22. Reading Reports: Distinguishing Findings, Explanation Paths, and Certainty

When receiving a finding from a tool, ask:

1. **What is the rule checking?** NPE, resource leak, SQL taint, or syntactic pattern?
2. **Is the reported location at source or sink?** For taint paths, both ends matter.
3. **Which methods connect across the call graph?** Caller → callee → return/heap side effect.
4. **Are library models present?** JDK, JDBC, SDK, frameworks, JNI/native.
5. **Which branch conditions must hold simultaneously?** Are path conditions contradictory?
6. **Are any objects may-alias or must-alias?** Do heap updates affect reads?
7. **Were exception edges or short-circuiting ignored?**
8. **Is scan status COMPLETE or INCOMPLETE/UNKNOWN?**
9. **Was the warning suppressed or baselined?**
10. **Is there a concrete Java witness yet?** Matching input, JVM, DB/file, and environment.

### Illustrative Triage Report for SQL Flow

```text
Rule: EXAMPLE_DYNAMIC_SQL_TAINT
Source: demo.RequestInput.parameter("id")
Path:
  FlowDemo.handleUnsafe
  -> UserService.findUnsafe
  -> TextTransform.normalize
  -> UserRepository.unsafeLookup
  -> Statement.executeQuery(String)
Evidence in code: input is concatenated into SQL syntax
Deployment impact: not assessed
Classification: source-to-sink path candidate, review semantics
Action: use parameter binding; verify query & test fixture
```

This is an **illustrative report authored by this lesson**, not scan output from CodeQL/Infer. "Deployment impact" requires checking DB permissions, application entry exposure, and separate configs; it cannot be inferred solely from the code snippet.

### Illustrative Triage Report for Infer Nullness

```text
Rule: EXAMPLE_NULL_DEREFERENCE
Location: InferNullDemo.unsafeLength
Path: unsafeLength(true) -> fetchName(true) -> null -> length()
Concrete witness: missing=true
Java outcome: NullPointerException
Classification: confirmed bug for that input
Action: add guard or redefine contract; write regression
```

Once again, this is a **conclusion about the example code from Java semantics**, not proof that Infer emitted that finding in an actual run.

## 23. Regression Testing for Queries and Checkers

A fixture suite should contain **both expected-present and expected-absent cases**:

| Property | Real Bug Case, Expected Finding | Safe Case, Expected No Finding |
|---|---|---|
| SQL taint in JDBC | `FlowDemo.handleUnsafe` | `FlowDemo.handleParameterized` |
| Null dereference | `InferNullDemo.unsafeLength(true)` | `InferNullDemo.safeLength(...)` |
| Explicit constant caller | A caller that can pass null | `InferNullDemo.safeConstant()` |
| Alias/heap | `HeapExample.aliasBug()` | `HeapExample.distinctObjects()` |
| Div-by-zero / `int` overflow | `OverflowExample.overflowMakesBranchReachable(MAX_VALUE)` | `CorrelationExample.safe(...)` |
| Resource ownership | `ResourceExample.unsafeRead` under ownership contract | `ResourceExample.safeRead` |

**Note on tool oracles:** a fixture "having a Java bug" will not necessarily emit a finding if **the corresponding checker does not support it, is disabled, or lacks proper models**. When using fixtures to evaluate a rule, record **checker-enabled conditions** and support goals before counting FNs.

### Test Suites Need to Verify Three Layers

```text
1. Ground truth:
   Java inputs and contracts proving bug presence/absence.

2. Analyzer output:
   Rule R emits/omits finding at exact method, anchor, path.

3. Pipeline validity:
   Tool ran, files captured, report complete.
```

With only "expected absent" cases, **disabling rules** can falsely PASS every test. Positive controls are essential to confirm the tool **still catches real bugs**.

### JUnit Does Not Test CodeQL/Infer by Itself

For instance, `assertThrows(NullPointerException.class, ...)` confirms the JVM throws NPE. It does not check whether Infer emitted a finding. Similarly, testing a SQL query against a database test does not verify CodeQL queries have accurate source/sink models.

CI should separate:

- **Runtime tests**: verify real Java/JDBC behavior in test environments.
- **Analyzer regression tests**: run CodeQL/Infer and compare reports against oracles.
- **Integration checks**: verify capture, scope, rule packs, and complete analysis status.

## 24. Integrating into Build and CI: Practical Workflow

A workflow can be organized as:

```text
       Checkout exact commit
               |
               v
     Resolve JDK & dependencies
               |
               v
       Clean/controlled build
               |
       +-------+--------+
       |                |
       v                v
 CodeQL database     Infer capture
       |                |
       v                v
 CodeQL queries      Infer checkers
       |                |
       +-------+--------+
               |
               v
       Check completeness
               |
               v
    Parse reports + rule IDs
               |
               v
  Compare positive/negative fixtures
               |
               v
  Gate + store manifest & reports
```

### Operational Rules

1. **Pin tools and query/rule packs** to compatible versions.
2. **Pin JDK/build tools/dependencies** and record artifact hashes where needed.
3. **Capture real compiler invocations** for build-dependent tools.
4. Keep **detection scope** distinct from **reporting/changed-code gates**.
5. Archive **raw findings** prior to suppressions/baselines where policy allows.
6. Never treat **exit code 0** as proof every module was analyzed.
7. Never collapse **timeout/skip/UNKNOWN** into "0 bugs".
8. Govern suppressions with owner, reason, scope, and expiration if needed.
9. Test both **FP and FN regressions** when upgrading engines/rule models.
10. Never store credentials/secrets in logs, query files, or public reports.

### Distinguishing IDE from CI

IDEs may show quick hints or run a local rule subset. CI may have full builds/bytecode and broader interprocedural scans. The IDE not showing a CI warning **does not make the CI warning wrong**, and vice versa. Compare source snapshots, scope, tool configs, and evidence paths.

## 25. Investigation Workflow When Two Tools Disagree

### Step 1: Lock Down One Specific Property

For example, **SQL input reaching `Statement.executeQuery(String)`**. Do not compare CodeQL's total SQL findings against Infer's total nullness findings.

### Step 2: Establish Java Ground Truth

For `unsafeLookup`: source reaches dynamic SQL. For `parameterizedLookup`: separate bound value. For `unsafeLength(true)`: real NPE.

### Step 3: Check Whether Engine and Rules Support the Property

If the checker is off or the query does not exist, the status is **not checked**, not "tool proved safe".

### Step 4: Inspect Extraction / Capture

Did the CodeQL database receive the right Java sources and build? Did Infer capture the right compiler calls and files?

### Step 5: Inspect Models and Paths

Do CodeQL sources/sinks match exact APIs? Does Infer have callee summaries, aliases, and exception edges?

### Step 6: Check Feasibility Conditions

Are there contradictory CFG paths, correlation-losing branch merges, Java integer overflows, or inaccurate dynamic dispatch?

### Step 7: Build Minimal Witness / Fixture

Isolate buggy and safe cases differing only in one crucial condition to pinpoint where modeling fails.

### Step 8: Re-Run with Same Manifest

Preserve commit, JDK, query pack/checkers, classpath, config, scope, and analysis mode. Compare findings at exact rules/locations, not counts alone.

### Step 9: Record Verdict

**Confirmed bug**, **possible finding**, **verified false positive**, **known unsupported/incomplete**, or **needs investigation**. Every label requires evidence.

### Step 10: Guard Against Regressions

If a code bug is found: fix and test behavior. If an analyzer weakness is found: add two-way fixtures and improve queries/models in the corresponding tool.

## 26. Self-Check Exercises

In each exercise, identify **the checked property**, **suitable tool/method**, and **required evidence**. When asked "will CodeQL/Infer report?", distinguish rule expectations from unexecuted tool realities.

### Exercise A — Syntax Is Not a Taint Path

A CodeQL query finds every `MethodAccess` named `executeQuery`. Is that enough to prove HTTP data reaches a SQL sink? Why?

### Exercise B — Across Multiple Methods

The path `parameter → service → normalize → repository → executeQuery` spans four classes. Why is searching for the string `request.parameter` inside `UserRepository` insufficient?

### Exercise C — Data Flow or Taint?

`String b = "X:" + requestValue.trim();`. `b` differs from the original string yet can be influenced by the request. Which flow model fits when searching for injection?

### Exercise D — PreparedStatement

How do `Statement.executeQuery("...'" + input + "'")` and `PreparedStatement` with `?` + `setString` differ? Which is the positive fixture for a SQL syntax injection rule?

### Exercise E — Missing Source Model

A CodeQL query is configured to treat only `RequestInput.parameter` as a source; the real app uses `HttpServletRequest.getParameter` with no other models. What path can it miss?

### Exercise F — Wrong Sink Overload

A query treats only the first argument of `Statement.executeQuery(String)` as a sink. Should it flag an argumentless `PreparedStatement.executeQuery()` call under that exact rule?

### Exercise G — Interprocedural Infer

`fetchName(true)` returns null; `unsafeLength(true)` calls `name.length()`. Is the bug path confined to one method or does understanding it require multiple methods?

### Exercise H — Checker Not Enabled

An Infer run does not enable the nullness checker; the report shows zero findings in `unsafeLength`. Can this be called a false negative of the running checker?

### Exercise I — Incremental Build

Infer wraps `gradlew classes`, yet Gradle reports all classes up-to-date and skips running `javac`. What risk arises for capture?

### Exercise J — Aliasing

`b=a; b.text=null; a.text.length()` causes what bug? If a tool treats `a` and `b` as two independent objects, what kind of error results?

### Exercise K — Two Distinct Objects

`a=new Holder("ok"); b=new Holder("other"); b.text=null; a.text.length()`. An analyzer reporting an NPE by merging objects commits what kind of error?

### Exercise L — Overflow Semantics

`if (x+1<x) return 10/0;`. In Java `int`, does any input make the branch true? Why does an unbounded integer model risk getting this wrong?

### Exercise M — Dynamic Dispatch

Callers only know the interface type `LabelSource`. Why can a call graph that fails to distinguish runtime implementations over-report or miss bugs?

### Exercise N — Resource Leaks and Ownership

A helper receives an `InputStream` and does not close it. From the helper body alone, can you conclude a resource leak? What spec is needed?

### Exercise O — Positive/Negative Fixtures

A suite contains only `safeLength` and `parameterizedLookup`, both expecting zero findings. If rules get disabled, what happens?

### Exercise P — Tools Report Different Counts

CodeQL emits 5 SQL taint alerts; Infer emits 2 NPE alerts. Is comparing those two counts to conclude CodeQL is "more sensitive" reasonable?

### Exercise Q — SAT vs. Witness

A warned path from state-merging abstraction is satisfiable in the model, yet no real Java input satisfies it. Can it be called a confirmed bug?

### Exercise R — Incomplete CI

A CodeQL job lacks dependencies; an Infer job failed to capture new classes. Both reports are empty. How should the quality gate handle this?

### Exercise S — Query Pack Version

Source and JDK stay identical yet a CodeQL query pack adds new source models; taint findings increase. Must we conclude code just introduced new bugs?

### Exercise T — Reproducing an Alert

A developer wants to investigate a finding. List at least six items to archive so someone else can re-run and compare results.

### Answers with Explanations

| Exercise | Answer |
|---|---|
| **A** | **No.** API name only shows a call; source, propagation across methods, and sink semantics must be verified. |
| **B** | Taint can travel via parameters, returns, and interprocedural calls. Not having the source in the sink's file still leaves a data path from the controller. |
| **C** | **Taint tracking**: `trim` and concatenation preserve input dependency even though the value no longer equals the original source. |
| **D** | Concatenating `input` into SQL syntax is **positive**; proper parameter binding with `PreparedStatement` is **negative** for this SQL syntax rule. |
| **E** | It can miss real HTTP sources when source models only match demo classes; add/verify appropriate framework models. |
| **F** | **No**, it does not match a SQL argument of that overload. That does not prove the whole program safe, only the exact rule boundary. |
| **G** | Requires interprocedural reasoning from `fetchName`'s return to the receiver in `unsafeLength`; `missing=true` is the witness. |
| **H** | **No**: when a checker did not run, there is no result to label an FN of the executed checker. Status is unsupported/not evaluated. |
| **I** | Having no new compile invocation can leave capture missing procedures; verify capture, clean rebuild, and scope before concluding. |
| **J** | Real `NullPointerException`; dropping aliases can cause a **false negative** for an enabled nullness rule. |
| **K** | Two distinct objects; reporting an NPE from heap merging is a **false positive** on reachability along that path. |
| **L** | `Integer.MAX_VALUE` overflows `x+1` to `Integer.MIN_VALUE`. Non-overflowing models can prune the branch wrongly, causing FN. |
| **M** | Merging infeasible implementations causes FP; omitting real runtime implementations causes FN. Requires scope/open-world models and points-to. |
| **N** | **No.** You must know whether callee or caller owns `close()` responsibility, including exceptional paths and aliases. |
| **O** | Negative tests can **falsely PASS** when all rules are off. Positive expected-present fixtures and scan-completeness checks are required. |
| **P** | **No.** Different properties mean finding counts cannot directly compare sensitivity. Compare only same rule/ground truth/scope. |
| **Q** | **No.** It may be a **spurious abstract path**; check feasibility against true Java semantics and entry points. |
| **R** | **INCOMPLETE/FAIL/ESCALATE**—do not treat 0 findings as bug-free; fix dependencies/capture and re-scan. |
| **S** | **No.** Expanded queries/models discover existing issues in unchanged code. Record rule pack revisions and diff raw paths. |
| **T** | Commit/dirty state; JDK; build invocation; source/bytecode/artifacts; classpath/dependencies; CodeQL/Infer version; query/checker profile; source/sink models; scope; logs/completion; report. |

## 27. End-of-Lesson Checklist

Before using CodeQL and Infer to evaluate a Java system:

1. **Identify bug classes**: NPE, resource leak, SQL taint, dead code, race, or syntactic patterns?
2. **Know what tools support**: which CodeQL query packs and Infer checkers actually ran?
3. **Define sources/sinks accurately** for taint, not matching merely on a generic method name.
4. **Trace dataflow across functions**: actual/formal parameters, returns, heap fields, and library summaries.
5. **Separate data from SQL syntax** via parameter binding where needed; still verify access control separately.
6. **Respect true Java runtime semantics**: `int` overflow, null, exceptions, short-circuiting, and dynamic dispatch.
7. **Check alias/heap**: sharing an abstract node does not prove sharing the same runtime object.
8. **Read paths accurately**: is an exported trace a concrete witness or merely a possible/abstract path?
9. **Verify CodeQL databases** extracted the right source/build/JDK/dependencies.
10. **Verify Infer capture** captured compiled procedures without incremental skips.
11. **Distinguish absence from incomplete**: unexecuted tools or missing files do not prove safety.
12. **Keep fixture pairs**: unsafe expected-present and safe expected-absent per rule.
13. **Use JUnit to verify Java behavior** and an analyzer harness to verify warnings; neither replaces the other.
14. **Archive reproducible manifests**: commit, tools, packs/checkers, scope, configs, dependencies, reports, and logs.
15. **Review rule/baseline changes** before using results as quality gates.

**Takeaway:** CodeQL excels at **asking structured queries over Java code and tracing source-to-sink across methods**, while Infer excels at **interprocedural program-state reasoning to uncover bugs within supported checkers**. Both can use approximations and method summaries; reading results accurately requires verifying **properties, sources and sinks, call paths, heap aliasing, Java semantics, dependencies, and execution conditions**. In IDEs, builds, and CI, do not just count warnings: keep **solid evidence for real defects, counter-evidence for safe paths, and reproducible version records**.
