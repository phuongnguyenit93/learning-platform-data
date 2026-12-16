# Sources, Sensitive Sinks, and Data-Flow Paths

In the **Untrusted Data** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, three core concepts are the **source**, the **sensitive sink** (*sink*), and the **data-flow path**. They help answer: which variables, calls, and objects did data from outside the application pass through before being used in a potentially risky operation?

A value from an HTTP request is not malicious by default; a call to a database is not vulnerable by default. Issues arise when data controllable by an untrusted party influences a **sensitive location with improperly controlled semantics**: such as SQL query text, HTML interpreted by a browser, a file path, a network destination, or an operating system command.

This lesson combines control flow, data flow, abstract interpretation, Java source/bytecode analysis, call graphs, points-to analysis, security risk detection, and alert reading. The focus is on **tracing source-to-sink evidence** and evaluating the boundary between *a path possible under the model*, *a verified bug*, and *a false positive*.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify **sources**, **sinks**, taint-propagating operations (*propagators*), and context-appropriate controls (*sanitizers/validators/barriers*).
2. Distinguish **untrusted data** from **definitely dangerous data**, and **data touching an API** from **data altering sensitive behavior**.
3. Trace data paths through variable assignments, string concatenation, methods, returns, fields, arrays, and shared objects.
4. Interpret **may-taint**, CFG merge points, fixpoints, and why an abstract path may be a false positive.
5. Recognize appropriate controls for SQL, HTML, paths, URLs, and OS processes.
6. Read an alert from source to sink, checking data context, API type, call graph, and execution feasibility.
7. Understand why missing source/sink models, aliases, libraries, or reflection can cause false negatives.
8. Design regression tests and configure Java analysis runs in the IDE, build, and CI.

## 2. Source: Where Does Tracking Start?

A **source** is a point where the analyzer attaches a label to data whose origin or properties must be tracked. In untrusted-data analysis, sources typically sit at a **trust boundary**: data from users, partners, or external environments enters the code under analysis.

| Candidate source | Illustrative API/scenario | Question to verify |
|---|---|---|
| HTTP request | Query parameter, form body, header, cookie | Can the client control the value? |
| Command-line input | `main(String[] args)`, standard input | Who has permission to set the value? |
| External file | `Files.readString(path)` | Is the file controlled by the application or an external party? |
| Environment variable | `System.getenv(...)` | Is the deployment environment a trusted component? |
| Message queue | Consumer receiving payload | Is the producer outside the trust boundary? |
| Database | Record previously entered by a user | Does the value still carry an untrusted origin? |
| RPC/HTTP client | Response from another service | Does the partner guarantee semantics and content? |
| Callback/public API | Parameter passed by a caller | Can the caller lie outside the trust scope? |

Not every value from `System.getenv` or a database needs the same taint label. The **threat model** determines which sources are trusted or untrusted for each property. Conversely, **being stored in a database** does not mean data has been verified safe for every subsequent use.

### 2.1. Sources Are Semantic, Not Variable Names

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;

final class InputExample {
    static String readExternalLine() throws IOException {
        BufferedReader reader =
            new BufferedReader(new InputStreamReader(System.in));
        return reader.readLine();
    }
}
~~~

If the input provider is deemed untrusted, **the return value of `reader.readLine()`** is the source. Variable names like `safe`, `raw`, or `userInput` do not determine taint state on their own; the analyzer needs API, caller, annotation, or configuration knowledge to recognize sources.

**Tainted** usually means "the data may be influenced by a tracked source," **not** that every runtime execution contains an attack payload.

## 3. Sink: What Is a Sensitive Usage Point?

A **sink** is a location where using data can lead to security or integrity consequences if the data is not properly controlled. A sink must be defined by the **exact API, sensitive parameter, and interpretation context**, not merely by method name.

| Risk category | Illustrative sink | Danger when uncontrolled |
|---|---|---|
| SQL injection | SQL text of `Statement.executeQuery(String)` | Input alters query syntax/commands |
| Command injection | Command interpreted by a shell or process API | Input affects unexpected program/arguments |
| Path traversal | Path for `Files.readString`/`Files.write` | Input selects files outside the allowed region |
| HTML injection/XSS | Content placed into an HTML/JS response | Browser interprets content as markup/script |
| SSRF | URL/network target of a server-side HTTP client | Input forces the server to call disallowed targets |
| Unsafe deserialization | Decoding objects from untrusted data | Deserialization API triggers unintended behavior |
| Log/header misuse | Information placed into logs, redirects, or headers | Loss of log integrity, leakage, or misdirected redirects depending on context |

An operation such as `ps.setString(1, userName)` on `PreparedStatement` **differs** from concatenating `userName` into SQL text passed to `Statement.executeQuery(String)`. The data may still be untrusted, but it is bound as a **value**, not interpreted as SQL syntax when properly parameterized.

### 3.1. Why Must APIs Be Resolved Accurately?

~~~java
String sql = buildSql(name);
statement.executeQuery(sql);
~~~

A tool must determine:

- Does `statement` actually have JDBC type `java.sql.Statement`?
- Which overload and symbol does the call resolve to?
- Does the `sql` argument contain input in the **SQL structural part**?
- Can that statement execute along a path carrying source taint?

A plain text search for `executeQuery` in Java files without type/symbol information is **insufficient** for a reliable rule.

## 4. Propagators, Sanitizers, and Validators Differ

Besides sources and sinks, distinguish:

- **Propagator:** an operation that transfers a property from one value to another. Examples: variable assignment, string concatenation, `trim()`, return, field write and read.
- **Sanitizer/barrier:** a measure ensuring data no longer poses a risk under **a specific sink context**. For example, parameter binding is for **SQL values**, not "cleaning data of all risks."
- **Validator:** checks whether data belongs to an allowed domain. For example, an ID allowing only a specific character set and length; the value of validation depends on where it is used.
- **Sink:** a sensitive usage point where the operation's input data must be evaluated.

~~~java
String normalized = raw.trim();
~~~

`trim()` only removes leading/trailing whitespace; it **does not inherently** prevent SQL injection, XSS, SSRF, or path traversal.

A simple validator:

~~~java
static boolean isAllowedIdentifier(String id) {
    return id != null && id.matches("[A-Za-z0-9_-]{1,32}");
}
~~~

may fit a **business identifier** when that character set matches the input specification; it does not turn arbitrary input into safe data for all sinks. An analyzer must understand which branch succeeded in checking and which data is actually used downstream.

## 5. Data-Flow Paths: Not Just a Call Graph

A **data-flow path** describes how a value or property like taint can spread through a program:

~~~text
Source:
    request parameter
      |
      v
Controller actual argument
      |
      v
Service formal parameter
      |
      v
String transformation
      |
      v
Repository formal parameter
      |
      v
SQL concatenation
      |
      v
Sink: JDBC executeQuery(String)
~~~

Diagram:

~~~mermaid
flowchart TD
    A["SOURCE: HTTP request name"] --> B["Controller.handle(actual)"]
    B --> C["Service.search(formal)"]
    C --> D["trim / transform"]
    D --> E["Repository.find(formal)"]
    E --> F["SQL text concatenation"]
    F --> G["SINK: Statement.executeQuery(sql)"]
~~~

Related graphs:

| Representation | Primary information | Does not tell you on its own |
|---|---|---|
| **CFG** | Which statements/branches can reach which statements | Which concrete values flow through each argument |
| **Call graph** | Which callees a caller can invoke | Whether taint flows from argument to return/field |
| **Data-flow graph** | How assignments/returns/fields/parameters transmit values | Whether all edges lie on a single feasible execution path |
| **Source-to-sink trace** | Chain of data relations from source to sink | If it is a may-flow approximation, whether exploitation is real |

**A call path from Controller to Repository does not prove the request parameter enters that specific SQL parameter.** You must verify the relevant **actual-to-formal, return-to-caller, field store/load** edges or transformations.

## 6. Realistic Example: Controller → Service → Repository

Suppose `userProvidedName` is passed in by a caller from an HTTP request. The following Java code uses standard JDBC without needing a web framework for illustration:

~~~java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

final class UserRepository {
    void searchUnsafe(Connection db, String name)
            throws SQLException {
        String sql =
            "SELECT id FROM users WHERE name = '" + name + "'";

        try (Statement st = db.createStatement();
             ResultSet result = st.executeQuery(sql)) {
            while (result.next()) {
                System.out.println(result.getLong(1));
            }
        }
    }
}

final class UserService {
    private final UserRepository repository = new UserRepository();

    void search(Connection db, String rawName)
            throws SQLException {
        if (rawName == null) {
            return;
        }
        String trimmed = rawName.trim();
        repository.searchUnsafe(db, trimmed);
    }
}

final class UserController {
    private final UserService service = new UserService();

    void handle(Connection db, String userProvidedName)
            throws SQLException {
        // Assume caller obtains string from an external request.
        service.search(db, userProvidedName);
    }
}
~~~

### 6.1. Tracing Each Link

| Step | Information to track |
|---|---|
| `userProvidedName` at caller | Taint source if recognized as untrusted input |
| `service.search(db, userProvidedName)` | Second actual to formal `rawName` |
| `if (rawName == null) return` | Eliminates null path; **does not** remove taint |
| `trimmed = rawName.trim()` | Result is influenced by `rawName` |
| `repository.searchUnsafe(db, trimmed)` | Actual `trimmed` to formal `name` |
| `"...'" + name + "'"` | Input enters SQL structural text |
| `st.executeQuery(sql)` | Sink receives SQL string potentially controlled by input |

**You cannot confirm a source solely from the name `userProvidedName`.** The analyzer must inspect actual callers or framework contracts to know the origin. The example demonstrates a **path if the input data is indeed untrusted**.

### 6.2. Proper Handling via Parameter Binding

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

final class SafeRepository {
    void search(Connection db, String name) throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";

        try (PreparedStatement ps = db.prepareStatement(sql)) {
            ps.setString(1, name);

            try (ResultSet result = ps.executeQuery()) {
                while (result.next()) {
                    System.out.println(result.getLong(1));
                }
            }
        }
    }
}
~~~

With the fixed SQL above, `name` is bound as a **data value** via `setString`. It still has an untrusted source, but it **is not concatenated into SQL syntax**.

Do not conclude "taint disappears from the database"; rather, **the risk of altering SQL syntax at this value position is mitigated by parameterization**. `?` placeholders cannot directly replace table/column names. To select dynamic SQL identifiers, use an **allowlist** choosing among fixed/controlled identifiers.

## 7. Taint Abstract Domain and May-Analysis

An analyzer can use a domain representing possibilities:

| Element | Meaning in the illustrative model |
|---|---|
| `BOTTOM` | No feasible state represented |
| `CLEAN` | Value is definitely clean for the property under analysis |
| `TAINTED` | Value belongs to a branch with tracked taint |
| `MAYBE_TAINTED` | Combines clean and tainted possibilities |

With the possibility ordering:

\[
CLEAN\sqcup TAINTED = MAYBE\_TAINTED
\]

Example:

~~~java
String name;
if (useExternal) {
    name = requestName; // TAINTED
} else {
    name = "fixed";     // CLEAN
}
consume(name);
~~~

After the two branches, when the analyzer does not know `useExternal`, the result can be `MAYBE_TAINTED`. **It must not pick `CLEAN` just because one path is clean.**

Some tools use **a single may-tainted bit** or sets of distinct source labels rather than these exact four elements. What matters is that **taint states and their join order are clearly defined**.

### 7.1. Taint Is Independent of Nullness

~~~java
String normalized = raw == null ? "" : raw;
~~~

After the expression, `normalized` can be guaranteed non-null. Yet if `raw` is untrusted input, the result remains influenced by `raw`:

~~~text
normalized.nullness = NON_NULL
normalized.taint    = MAYBE_TAINTED
~~~

A null guard does not become an SQL injection defense. **Nullness, taint, interval, and resource state** domains can be combined, but they describe different properties.

### 7.2. "Unlabeled" Does Not Necessarily Mean `CLEAN`

A tool might omit a label because it failed to recognize the source, truncated analysis, lacked dependencies, or genuinely proved no flow exists. To interpret a state as reliably `CLEAN`, you must know **the tool's defaults, source coverage, and analysis completion status**.

## 8. Taint Propagation Rules in Java

| Operation | Illustrative propagation | Note |
|---|---|---|
| `x = y` | `taint(y) → taint(x)` | Flow-sensitive assignment can overwrite old state |
| `x = prefix + y` | `y`'s taint affects `x` | Concatenating constants does not clear taint |
| `x = y.trim()` | Return usually depends on `y` | Trim is not an SQL/XSS sanitizer |
| `x = y.substring(...)` | Part of `y`'s data reaches `x` | String operations need modeling |
| `x = f(y)` | Follows `f`'s summary | Missing summary can drop or over-approximate flow |
| `obj.field = y` | Taint from `y` enters heap | Requires points-to/alias |
| `x = obj.field` | Field taint flows to `x` | May require field sensitivity |
| `array[i] = y` | Writes taint to array | Index discrimination limits |
| `x = list.get(i)` | May depend on collection element | Requires collection summary |
| `x = constant` | Carries no explicit taint from `y` if independent | Implicit/control flow is a separate problem |
| `x = sanitizer(y)` | Depends on contract and sink context | Does not block taint unconditionally |

The tool must understand **transformation semantics**. A call named `sanitize` that only runs `trim()` is not valid protection evidence. Conversely, a properly parameterized API can render a path to an **SQL syntax sink** non-dangerous even though the value remains tainted.

## 9. Fixed-Point Label Propagation Algorithm

In a finite data graph, a may-taint solver can use a worklist:

~~~text
Mark taint at recognized sources
Add sources to worklist

while worklist is not empty:
    node = pop an element
    for each data-flow edge node -> next:
        if taint(node) can propagate along edge:
            update taint(next) via join
            if state changed: add next to worklist

At each sink:
    check data property at the sensitive argument
    consider sanitizers/context/path feasibility if available
~~~

In a finite domain with **monotonic** state transitions, solely adding possibilities reaches a fixpoint in finitely many steps. Analyses combining complex states require appropriate convergence strategies.

A fixpoint indicates **constraint propagation has stabilized under the model**; it does **not** guarantee that a reported source-to-sink path is an actual runtime path.

## 10. Runnable Java Demo: Building a Trace

To see how a solver records witness paths, the following example manually models a data-flow graph and runs BFS from a source. It illustrates only the algorithm—it is **not a Java scanner or SQL verifier**.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Deque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class TaintPathDemo {
    private final Map<String, List<String>> edges = new HashMap<>();
    private final Set<String> tainted = new HashSet<>();
    private final Map<String, String> previous = new HashMap<>();

    void flow(String from, String to) {
        edges.computeIfAbsent(from, key -> new ArrayList<>()).add(to);
    }

    void propagate(String source) {
        Deque<String> worklist = new ArrayDeque<>();
        if (tainted.add(source)) {
            worklist.addLast(source);
        }

        while (!worklist.isEmpty()) {
            String current = worklist.removeFirst();
            for (String next : edges.getOrDefault(
                    current, Collections.emptyList())) {
                if (tainted.add(next)) {
                    previous.put(next, current);
                    worklist.addLast(next);
                }
            }
        }
    }

    boolean isTainted(String node) {
        return tainted.contains(node);
    }

    List<String> traceTo(String target) {
        if (!tainted.contains(target)) {
            return Collections.emptyList();
        }

        List<String> reversed = new ArrayList<>();
        String current = target;
        while (current != null) {
            reversed.add(current);
            current = previous.get(current);
        }
        Collections.reverse(reversed);
        return reversed;
    }

    public static void main(String[] args) {
        TaintPathDemo graph = new TaintPathDemo();

        graph.flow("http.name", "controller.argument");
        graph.flow("controller.argument", "service.trimmed");
        graph.flow("service.trimmed", "repository.name");
        graph.flow("repository.name", "sql.text");
        graph.flow("sql.text", "jdbc.Statement.executeQuery");

        // A branch receives the value to bind as a parameter:
        graph.flow("repository.name", "prepared.boundValue");

        graph.propagate("http.name");

        String sink = "jdbc.Statement.executeQuery";
        System.out.println("Potential raw SQL flow: "
            + graph.isTainted(sink));
        System.out.println("Trace: "
            + String.join(" -> ", graph.traceTo(sink)));
        System.out.println("Bound value remains tainted: "
            + graph.isTainted("prepared.boundValue"));
    }
}
~~~

Run with JDK 11+:

~~~bash
javac TaintPathDemo.java
java TaintPathDemo
~~~

Expected output:

~~~text
Potential raw SQL flow: true
Trace: http.name -> controller.argument -> service.trimmed -> repository.name -> sql.text -> jdbc.Statement.executeQuery
Bound value remains tainted: true
~~~

The program proves that **the declared taint edges form a path in the graph**. It does **not prove** a real application has a vulnerability, because it does not build an AST/bytecode, resolve types/APIs, check CFG feasibility, or verify runtime sources.

Data bound into a prepared statement **remains tainted**; the demo simply does not connect `prepared.boundValue` to `sql.text` for raw SQL. In a real system, the tool must interpret **parameter binding according to JDBC semantics**, not block taint based solely on a node name.

## 11. Interprocedural Analysis: Actual → Formal → Return

~~~java
static String normalize(String input) {
    return input.strip();
}

static void handle(String raw) {
    String normalized = normalize(raw);
    consume(normalized);
}
~~~

Flow path:

~~~text
Caller actual raw
    -> callee formal input
    -> String.strip() result
    -> callee return
    -> caller local normalized
    -> consume(actual)
~~~

An interprocedural analyzer needs to:

1. Map **actual arguments accurately to formal parameters**.
2. Track **return values** back to the right call site.
3. Track **receiver/`this`** if the method depends on field state.
4. Know **heap effects** when the callee mutates an object without returning it.
5. Account for **exception paths**, early returns, and caller continuations.
6. Determine **possible runtime callees** across interfaces/overrides/DI/reflection.

### 11.1. Method Summaries and Context Sensitivity

An illustrative summary:

~~~text
normalize(input):
    return.taint depends on input.taint
    no relevant heap effects

Repository.execute(name):
    name may flow into SQL syntax if concatenated
~~~

Applying `return.taint = input.taint` per call site can distinguish:

~~~java
String a = normalize("constant");
String b = normalize(requestInput);
~~~

If the tool merges all call sites into a single shared return state, it can taint `a` because of `b`, causing a false positive. Conversely, **missing a summary** across a wrapper can sever a real taint path and cause a false negative.

## 12. Heap, Fields, Aliases, and Collections

Not all data flows through local variables. Look at:

~~~java
class RequestBox {
    String name;
}

static void save(RequestBox box, String raw) {
    box.name = raw;
}

static String load(RequestBox box) {
    return box.name;
}

static void process(String requestName) {
    RequestBox first = new RequestBox();
    RequestBox alias = first;

    save(alias, requestName);
    String selected = load(first);
    consume(selected);
}
~~~

Data flows through **the same object**, yet the write uses `alias` and the read uses `first`:

~~~mermaid
flowchart TD
    S["SOURCE: requestName"] --> A["save(alias, requestName)"]
    A --> H["HEAP(O_RequestBox, name)"]
    H --> B["load(first)"]
    B --> C["return selected"]
    C --> K["consume(selected)"]
~~~

With points-to:

\[
PT(first)=PT(alias)=\{O_{RequestBox}\}
\]

If the analyzer does not track aliases and fields, it may miss the taint path. If an **abstract object** represents multiple runtime objects, an **unsound strong update** on a field write can erase taint that still exists on another object.

### 12.1. Strong vs Weak Update

~~~text
Weak update (when an abstract object represents multiple locations):
    HEAP_after(O, field)
      = HEAP_before(O, field) union taint(value)
~~~

Use a **strong update** replacing the old value only when there is sufficient proof that the write location is a singleton under the model. With allocation-site abstraction, a `new` site inside a loop can represent many objects and therefore requires caution.

### 12.2. Arrays and Collections

~~~java
String[] values = new String[2];
values[0] = requestValue;
String selected = values[index];
~~~

If `index` is unknown, the tool can treat `selected` as carrying taint from element 0. If the array model **does not distinguish indices**, a read of `values[1]` can also receive spurious taint.

`List.add/get`, `Map.put/get`, stream operations, and builders require **library summaries** or analysis of their bodies/bytecode. A method named `get` does not automatically specify taint propagation; receiver, key/index, and stored contents must be known.

## 13. Data-Flow Paths Can Be Infeasible on the CFG

An example of lost condition correlation:

~~~java
static void route(String untrusted, boolean trustedMode) {
    String sql;
    if (trustedMode) {
        sql = "SELECT id FROM users";
    } else {
        sql = "SELECT id FROM users WHERE name = '" + untrusted + "'";
    }

    if (trustedMode) {
        executeRawSql(sql);
    }
}
~~~

In reality:

- When `trustedMode == true`, the sink executes with a constant string.
- When `trustedMode == false`, the string can be influenced by `untrusted`, but the sink **does not run**.

A **path-insensitive** analysis may:

1. Join `sql`'s state to `MAYBE_TAINTED` after the `if`.
2. Forget the correlation between `trustedMode` and the string assignment source.
3. See the sink in a reachable branch.
4. Report a source-to-sink path even though **no single execution path satisfies both conditions**.

This is a **false positive due to an infeasible control path**, not a sign that the tool miscomputed the join in its coarse abstract domain.

### 13.1. Two Independent Questions Must Be Checked

- **Data-flow:** can input reach the sink argument?
- **Feasibility:** is there an actual control path allowing those propagation steps to occur together?

A strong checker may use path sensitivity, SMT, or refinement to rule out spurious paths. A more conservative system may intentionally report a **potential flow**. During triage, know how far the tool verified feasibility.

### 13.2. Early Returns and Exceptional Flow

~~~java
static void process(String raw) {
    if (raw == null) {
        return;
    }

    String normalized = raw.trim();
    send(normalized);
}
~~~

The guard eliminates the null branch before `send`, yet **does not clear taint** on the remaining branch.

If a callee throws an exception before the sink, the normal continuation may not execute. If a `catch` block passes data to another sink, the tool must examine those exceptional edges. Not all returns/throws can be wired identically.

## 14. Explicit Flow and Implicit Flow

**Explicit flow** transfers data directly:

~~~java
String result = userInput;
~~~

**Implicit flow** occurs when data decides a branch and thereby decides the result:

~~~java
boolean confidentialFlag = secret;
String output;

if (confidentialFlag) {
    output = "YES";
} else {
    output = "NO";
}
~~~

`output` leaks partial information about `secret` even without directly copying `secret`'s value. This is an important aspect of **information-flow confidentiality**.

Many injection-finding taint analyzers prioritize **explicit data flow**; do not assume they track all forms of control dependence. Conversely, for secret leakage problems, ignoring implicit flows can yield incomplete conclusions.

**Not every variable controlling whether a sink executes becomes dangerous SQL-constructing data.** You must specify precisely which property and propagation rules are being checked.

## 15. Context-Appropriate Sanitizers: No Single Universal Filter Exists

### 15.1. SQL Values: Parameterization

In JDBC, parameter binding via `PreparedStatement` separates **values** from **SQL syntax**. It is not proof that the input string no longer comes from a user. Concatenating strings before `prepareStatement` can still pose risks; dynamic table/column names require a structural **allowlist**.

### 15.2. HTML Output

~~~java
String html = "<p>" + userInput + "</p>";
~~~

If this content becomes an HTML response, the risk depends on **insertion position**: text node, attribute, JavaScript string, URL, or CSS. Encoding valid for **HTML text** is not necessarily valid for JavaScript or URLs.

Prefer a **context-aware autoescaping** template engine or safe DOM APIs; do not use a homemade replace function everywhere.

### 15.3. File Paths

~~~java
Path target = root.resolve(userPath);
Files.readString(target);
~~~

If `userPath` is externally controlled, the application must restrict accessible resources. Checking `toAbsolutePath().normalize()` and `startsWith(root)` on `Path` can help detect **lexical traversal**, but it **does not automatically solve symlinks, race conditions, canonicalization, and permissions**.

For severe risks, design policies for relative paths, allowed roots, symlink behavior, and **time-of-check/time-of-use** protection according to the OS/API involved. Do not treat `normalize()` alone as a complete sanitizer.

### 15.4. Process Execution

Do not concatenate input into a **shell command string**. An API taking a separated argument list can reduce shell interpretation risk, yet input can still select the **executable, file path, options**, or dangerous parameters for the invoked program. Control allowed values according to the use case.

### 15.5. URL/SSRF

If a server uses an externally supplied URL to send an HTTP request, you need policies for scheme, host, port, network, and redirect/DNS handling. A target cannot be proved valid merely because the string contains an expected domain name. SQL parameter binding **has no protective effect against SSRF**.

| Sink context | Primary protection approach |
|---|---|
| Values in SQL | Prepared statement + bind parameters |
| SQL structure/column names | Allowlist of permitted identifiers |
| HTML text/attribute/JS | Context-specific output encoding/safe APIs |
| File path | Allowed-root policy, authorization, symlink/race handling |
| Command/program | Avoid shell interpolation, allowlist program/options |
| HTTP destination | Scheme/host/network policy, DNS/redirect validation |
| Object deserialization | Restrict types/formats, manage trust boundaries and libraries |

## 16. Data Paths Across Multiple Processing Sessions

Suppose a user saves a comment into the database:

~~~text
Request A -> database write

Later:
database read -> HTML report -> browser
~~~

The later database read may occur in **another request** or another process. An analyzer tracking data-flow only within a single request may not connect the two segments. Nevertheless, the data in that column **can still be user-generated content**, requiring treatment as an untrusted source for HTML output.

This is an example of a **stored/second-order vulnerability**. Rules may need to mark **storage reads** as sources according to data policy, or model cross-session persistence. That does not mean **all data from a database** is a source for every risk type; tagging must depend on origin and threat model.

## 17. Turning an Abstract Alert Into Evidence

An illustrative alert:

~~~text
RULE: POSSIBLE_SQL_INJECTION
Location: UserRepository.searchUnsafe

Source:
    HttpRequest.getParameter("name")
Propagation:
    Controller.handle(name)
    -> UserService.search(rawName)
    -> rawName.trim()
    -> UserRepository.searchUnsafe(name)
    -> SQL string concatenation
Sink:
    java.sql.Statement.executeQuery(java.lang.String)
Conclusion:
    Possible untrusted data flow; no concrete witness confirmed
~~~

Review steps:

1. **Source:** is it the right HTTP API and user-controllable input?
2. **Actual/formal mapping:** which argument is passed to which parameter?
3. **Method return/field:** does data truly flow through that transformation/heap write?
4. **Type/symbol resolution:** are the call target, overload, and receiver accurate?
5. **Control flow:** can the conditions hold simultaneously on one execution path?
6. **Sink context:** is the string concatenated into SQL, or bound into a placeholder?
7. **Sanitizer/validator:** which protective step was actually applied, and is it context-appropriate?
8. **Evidence level:** potential path, or has a concrete execution path/value been confirmed?
9. **Action:** fix code, refine model, or document false-positive rationale.

A long trace alert does not prove exploitation by itself; it requires **compatibility of every edge and condition**.

## 18. Where Do False Positives Commonly Come From?

| Cause | Symptom |
|---|---|
| Lost CFG correlation | Tainted branch and sink branch cannot happen together |
| Context-insensitivity | Taint from another call site pollutes a constant return |
| Heap abstraction merging objects | Data from object A spuriously appears on object B |
| Field-insensitivity | Taint on `obj.name` leaks to `obj.id` |
| Overly broad sink model | Even bound parameters are treated as raw SQL syntax |
| Overly broad source model | Trusted config constants are marked as request input |
| Missing sanitizer model | Correct HTML encoding/SQL parameterization is unrecognized |
| Missing library summary | Tool allows any return to be tainted despite fixed implementation |
| Faulty type resolution | Same-named APIs are treated as the same sink |

To classify as a **false positive**, evidence is needed: the control path is infeasible, the source is outside the trust boundary, the data is already handled appropriately for the sink context, or the tool miswired methods/fields/receivers.

**Failing to find an exploit payload in a few tests does not prove a warning is a false positive.**

## 19. Where Do False Negatives Commonly Come From?

| Gap | Consequence |
|---|---|
| Unrecognized HTTP/framework source | Taint is never created initially |
| Unrecognized wrapper sink | Sensitive strings pass through custom APIs ignored by the rule |
| Missing summaries for string/library methods | Taint flow is broken incorrectly |
| Missing points-to/aliasing | Field write via `a` and read via `b` are not linked |
| Missing edges for dynamic dispatch/reflection/native | Call graph misses actual callees |
| Unsound strong update | Old taint is erased while still present on another object |
| Overly optimistic sanitizer model | `trim()` or replace is treated as safe for all sinks |
| Unrecorded analysis truncation/disabling | Timeouts, depth caps, or module exclusions are hidden |
| Not tracking implicit flow when required by property | Misses leaks via control dependence |

**False negatives** cause tools to miss real risks. Adding more sources/sinks can improve coverage but may also raise false positives. Design rules and analyze results by risk category rather than optimizing a single finding count.

## 20. Reading Tool Output at Java Source and Bytecode Levels

From **Java source code**, an analyzer can obtain:

- ASTs for string concatenation, method invocations, assignments, and conditions;
- Symbols/types and overload resolution;
- Line/column positions for displaying traces in the IDE.

From **JVM bytecode**, an analyzer must handle:

- Operand stack and local variable slots;
- Field reads/writes, jump branches, and exception handlers;
- `invokevirtual`, `invokeinterface`, `invokestatic`, `invokespecial`, or `invokedynamic` calls;
- String concatenation/transformations represented differently by compilers.

A call graph missing targets due to reflection/DI/lambdas or a missing classpath can cause **data paths to be lost**. Conversely, when a tool does not know the runtime receiver and includes too many call targets, traces can blow up and produce false positives.

Therefore, reading alerts requires knowing the **JDK version, dependencies, library models, classpath, and artifact scope** being analyzed.

## 21. Integrating Into IDE, Build, and CI

A practical workflow:

1. **Select security properties:** SQL injection, XSS, path traversal, SSRF, or confidentiality; each has its own sources/sinks/sanitizers.
2. **Define trust boundaries:** which APIs and data are externally controlled?
3. **Create positive/negative samples:** real source-to-sink, safe parameter binding, field aliases, and infeasible control-flow paths.
4. **Verify tool support level:** interprocedural, dynamic dispatch, library summaries, heap/field sensitivity, and path feasibility.
5. **Align JDK/build:** accurate bytecode, classpath, dependencies, generated code, and framework models.
6. **IDE:** prioritize fast feedback with clear assumptions; do not treat zero findings in the edited file as a proof of safety.
7. **Build:** run rules on stable artifacts, recording traces, duration, and completion status.
8. **CI:** distinguish new/existing/suppressed findings, timeouts, excluded modules, and "unknown."
9. **Triage:** verify source→data path→sink context, then fix at the right layer of responsibility.
10. **Regression:** re-run both dangerous and safe cases after updating sanitizer/source/sink models.

Tools such as Checkstyle, PMD, Error Prone, SpotBugs, and Java security engines have **different rule scopes and analysis depths**. Do not assume every tool supports interprocedural taint tracking or counterexample verification. When using a specific version, check official documentation and actual run outputs.

### 21.1. Responsible Finding Report Template

~~~text
Property: User input must not control SQL query syntax
Status: POTENTIAL_FLOW
Source: configured HTTP input API
Propagation: controller argument -> service return/field -> SQL text
Sink: Statement.executeQuery(String), SQL argument
Sanitizer recognized: none on raw SQL path
Path feasibility: not fully verified
Scope: selected Java modules and configured dependencies
Analysis completeness: actual status recorded
Triage: needs review
~~~

Do not write "PROVEN UNSAFE" from an abstract path alone; likewise, do not write "PROVEN SAFE" just because CI returns 0 warnings after baselines/exclusions.

## 22. Triage Checklist for Source-to-Sink Findings

| Step | What to check | Evidence to keep |
|---|---|---|
| 1 | Source and trust boundary | API, parameter, caller, reason it is untrusted |
| 2 | Taint property | SQL syntax, HTML, path, URL, or secret data |
| 3 | Propagation | Assignment, argument/return, field/heap, call chain |
| 4 | Feasibility | Guards, early returns, exceptions, call/return context |
| 5 | Sink | Symbol, overload, argument, and interpretation context |
| 6 | Barrier | Context-appropriate API/encoding/validation |
| 7 | Limitations | Missing libraries, reflection, timeout, scope |
| 8 | Decision | Confirmed bug, evidenced false positive, or undetermined |
| 9 | Regression | Reproducing test case and regression rule |

Do not just write `"false positive"` without stating the cause. When in doubt, classify as **needs review** rather than disabling rules wholesale.

## 23. Practice Exercises

### Exercise 1 — Source or Not?

~~~java
String a = request.getParameter("name");
String b = "internal";
String c = Files.readString(path);
~~~

In a model with untrusted HTTP clients and files potentially created by users, which variables are candidate sources? Can we conclude `c` is always untrusted from the API alone?

### Exercise 2 — Tracing Across Calls

~~~java
static String trim(String value) {
    return value.strip();
}

static void search(Statement st, String value) throws SQLException {
    st.executeQuery("SELECT id FROM users WHERE name = '" + value + "'");
}

String external = getExternalName();
search(st, trim(external));
~~~

Write out the actual→formal, return→caller, and sink edges. Why is `strip()` not evidence of SQL protection?

### Exercise 3 — Parameter Binding

~~~java
PreparedStatement ps =
    db.prepareStatement("SELECT id FROM users WHERE name = ?");
ps.setString(1, userInput);
ps.executeQuery();
~~~

Does `userInput` remain tainted? Why should this call not be treated identically to `Statement.executeQuery(String)` with concatenated SQL?

### Exercise 4 — Heap/Alias

~~~java
class Holder { String data; }
Holder a = new Holder();
Holder b = a;
b.data = requestValue;
String x = a.data;
send(x);
~~~

Which locations does the data pass through? What result can lack of points-to analysis lead to?

### Exercise 5 — Infeasible Path

~~~java
String sql;
if (flag) sql = "SELECT 1";
else sql = "SELECT " + input;

if (flag) executeRawSql(sql);
~~~

Why might a path-insensitive analyzer misreport? Which CFG property needs to be preserved?

### Exercise 6 — Context-Specific Sanitizers

Why can `input.trim()` not simultaneously protect against SQL injection, XSS, path traversal, and SSRF? State an appropriate measure for **two** of those sink contexts.

### Exercise 7 — Database Storing User Content

User comments are stored in a database and later output into an HTML page. Why might the database read need to be treated as a new source when analyzing a separate request?

### Exercise 8 — Same Method, Different Call Sites

~~~java
String one = identity("fixed");
String two = identity(requestInput);
~~~

How can a shared return summary that does not distinguish inputs cause a false positive at `one`? What summary is more accurate?

### Exercise 9 — Implicit Flow

~~~java
String outcome = secret ? "YES" : "NO";
sendToLog(outcome);
~~~

Does `outcome` depend on `secret`, even without copying the boolean value directly? Which kind of flow does an explicit-only analyzer omit?

### Exercise 10 — Evidence Level

One tool reports **possible taint flow** without verifying feasibility. Another reports **0 findings** while unaware of an HTTP source API in a new framework. Which case suffices to claim safety is proven?

### Exercise 11 — Choosing Protection Mechanisms

Match the scenario to the protection: (a) SQL value; (b) SQL column name; (c) HTML text; (d) reading a file in an allowed directory; (e) URL for a server-side outbound request.

### Exercise 12 — Rule Test Suite

Design at least four test cases for an SQL injection taint rule: one raw SQL path, one bind parameter path, one path through a field alias, and one source-to-sink path that exists only in the abstract CFG and is infeasible.

### Answer Hints

1. `a` is a source if clients control the request; `c` is a candidate source **if** the file is controlled by an untrusted party; `b` is a constant. The file-reading API does not define the trust model by itself.
2. `external → formal value of trim → strip return → formal value of search → SQL concatenation → Statement.executeQuery(String)`. `strip` only changes whitespace.
3. `userInput` still has an untrusted source, but it is **bound as a value** in SQL with a placeholder rather than directly influencing SQL syntax.
4. `requestValue → b.data → HEAP(O_Holder,data) → a.data → x → send`. Not knowing `a` and `b` alias can cause the tool to miss the flow.
5. When `flag` is true, the sink runs with a constant string; when false, input affects `sql` but the sink does not run. Correlation between branches must be preserved.
6. `trim` does not validate data meaning at the sink. For example, SQL uses parameter binding; HTML text uses contextual output encoding; paths use allowed-root/symlink policies; SSRF uses URL/network allowlist policies.
7. Because the database holds **user-generated content**, reading it back in another session still carries an untrusted origin for HTML output. You need a source model on storage reads or cross-session analysis.
8. If `identity`'s returns are merged, taint from `requestInput` can falsely bleed into `one`. Applying `return.taint = argument.taint` per call site separates them.
9. Yes. `outcome` depends on the **control condition** `secret`; that is an implicit flow, not an explicit assignment from `secret` to output.
10. **Neither case.** The first is a potential flow; the second is simply no findings under an incomplete source model.
11. (a) `PreparedStatement` binding; (b) identifier allowlist; (c) HTML text encoding/autoescaping; (d) allowed-root, authorization, symlink/race controls; (e) scheme/host/network policy with redirect/DNS handling.
12. Expected: raw source→concatenation→sink **warning**; source→bound parameter **no raw SQL injection warning**; taint through aliased field→raw SQL **warning**; contradictory condition path **no warning if proven infeasible**, or if the tool lacks path sensitivity, document the limitation clearly.

## 24. Summary

- **Sources** indicate where data with an origin or property to track enters; they do not mean the data is definitely malicious.
- **Sinks** must be defined by **API, parameter, and how data is interpreted**. Data entering a database via binding differs from data altering SQL syntax.
- **Data-flow paths** can traverse variable assignments, returns, interprocedural calls, fields, aliases, arrays, and collections; a call graph alone is insufficient.
- **May-taint** describes the possibility that untrusted data reaches a sink, not that it always happens or constitutes a verified exploit.
- **Sanitizers and validators** depend on context. SQL parameterization, HTML encoding, path/URL controls, and allowlists do not replace one another.
- **CFG feasibility** and context/heap sensitivity determine whether spurious paths produce false positives.
- **Missing source/sink models, library summaries, aliases, and dynamic dispatch** can cause false negatives.
- In the **IDE, build, and CI**, record scan scope, API models, completion status, and evidence trails, and never equate "0 findings" with "proven safe."

The core question when reading a finding is: **"Which data started at which trust boundary, which propagation steps could it pass through, and which exact sensitive parameter can it influence under the sink's semantics?"**
