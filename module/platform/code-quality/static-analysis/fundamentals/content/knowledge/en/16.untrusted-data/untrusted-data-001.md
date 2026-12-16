# Tracking Data Influenced by Untrusted Sources (Taint Analysis)

> **Context:** This lesson belongs to the **Untrusted Data** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module explains the foundations of static analysis for Java source code and bytecode, from CFGs, data flow, and abstract interpretation to bug detection and security risks; it builds skills for reading alerts, identifying false positives, and integrating tools into the IDE, build, and CI. This lesson focuses on **taint analysis**: tracking whether a value or state can be influenced by an **untrusted data source**, and whether that influence can reach a **sensitive usage point (sink)** under the security policy being evaluated.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **source**, **propagation**, **sink**, **trust boundary**, **validation**, **sanitization**, and **safe API**.
2. Track taint labels across assignments, string concatenation, method calls, return values, fields, arrays, collections, and static state.
3. Understand why **tainted does not automatically mean a vulnerability exists**, as well as why an **unlabeled** value is not guaranteed to be safe.
4. Read Java traces from an HTTP request through service/helper layers to JDBC, HTML output, file access, or logging.
5. Distinguish **context-appropriate** protections: `PreparedStatement` for SQL values, allowlists for identifiers, HTML output encoding, and path controls.
6. Identify false positives/false negatives caused by lost path correlation, heap aliasing, library summaries, or source/sink and sanitizer models.
7. Triage SAST/taint alerts in the IDE, build, and CI based on evidence rather than looking only at severity.

## 1. What Question Does Taint Analysis Answer?

A value sent by a client to a Java API may pass through multiple layers:

```text
HTTP request
  -> Controller reads parameter
  -> Service normalizes data
  -> Helper concatenates strings
  -> Field or collection
  -> Repository receives value
  -> API accesses SQL / file / HTML / process
```

If we only look for `request.getParameter(...)` near `executeQuery(...)`, we miss cases where data flows across multiple methods. **Taint analysis** attaches a label to the source and tracks that label through transformations.

Intuition:

> "Which source can influence the value at this location, and is that kind of influence used in a place that requires specific safety conditions?"

For example, a string `"An"` entered via HTTP is still marked **untrusted** by policy because of its origin, even though its content is completely normal. Taint does not by itself assert that the user is attacking.

### 1.1. Trust Boundary

A **trust boundary** marks the point where data crosses from a place with weaker guarantees into a system that wants to enforce a stronger contract.

Sources commonly configured in SAST:

| Source | Why it may be untrusted |
| --- | --- |
| HTTP query, header, body, cookie | Clients can arbitrarily decide what data to send |
| JSON/CSV/XML from partners, webhooks, queues | Data crosses organizational or system boundaries |
| User-uploaded files | Content and metadata are not guaranteed |
| Database fields previously written by users | Already stored does not mean already verified |
| Environment variables or external configuration | May be modified outside the module |
| Unmodeled API, framework, or plugin results | Return constraints are unclear |

**Sources are a threat-model decision.** Not every value from a database or configuration is tainted in every rule. Conversely, a value received through an "internal" source can still carry user-controlled influence if it has not been protected.

### 1.2. Four Components of a Policy

1. **Source:** An API or location that provides data whose origin needs to be tracked.
2. **Propagation:** Rules for propagating influence through assignments, expressions, calls, the heap, and control flow.
3. **Sink:** A sensitive API or operation into which data from that source must not flow in a certain way.
4. **Sanitizer/validator/safe boundary:** A condition or API that makes the data flow suitable for the specific sink and context.

```mermaid
flowchart LR
    A["Source: HTTP name"] --> B["readName()"]
    B --> C["buildQuery()"]
    C --> D["Sink: Statement.executeQuery(sql)"]
    B --> E["PreparedStatement.setString()"]
    E --> F["Parameterized query"]
```

In these two branches, the input data does not change its origin; **how it is used at the sink** differs.

### 1.3. A Source and a Sink in the Same File Are Not Enough

```java
String userInput = request.getParameter("q");
String query = "SELECT id FROM users";
statement.executeQuery(query);
```

Suppose `request.getParameter` is a source and `executeQuery` is an SQL sink. This snippet does not establish a taint path from `userInput` to `query`. The user data **does not participate in constructing the SQL**. A sound checker must examine **actual data flow**.

## 2. Central Example: Data Flowing Through Two Methods to SQL

Consider a Java/JDBC example; `params` represents untrusted request parameters:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Map;

final class UserLookup {
    static String readName(Map<String, String> params) {
        return params.get("name");
    }

    static String buildSql(String name) {
        return "SELECT id FROM users WHERE name = '" + name + "'";
    }

    static void lookupUnsafe(Connection connection,
                             Map<String, String> params)
            throws SQLException {
        String name = readName(params);
        String sql = buildSql(name);

        try (Statement statement = connection.createStatement();
             ResultSet rows = statement.executeQuery(sql)) {
            while (rows.next()) {
                System.out.println(rows.getInt("id"));
            }
        }
    }
}
```

Assumption for the example: `params.get("name")` can contain client-controlled text, and the SQL string is sent directly to the database.

### 2.1. From Source Into a Variable

```text
Source: params["name"]
T(params["name"]) = {HTTP_NAME}
```

`HTTP_NAME` is an illustrative source label; real tools may use taint kinds, IDs, or other representations.

### 2.2. Through the Return of `readName`

```text
params["name"]
  -> Map.get("name")
  -> return from readName
  -> local variable name in lookupUnsafe

T(name) = {HTTP_NAME}
```

To connect a source in the callee with a use in the caller, the analyzer needs **interprocedural data flow**.

### 2.3. Through String Concatenation in `buildSql`

```text
SQL prefix (constant): T = {}
name: T = {HTTP_NAME}
SQL suffix (constant): T = {}

sql = prefix + name + suffix
T(sql) = {HTTP_NAME}
```

Concatenating with constants **does not remove** influence from the source. A transformed string may still be partially user-controlled.

### 2.4. Reaching the Sink

```text
statement.executeQuery(sql)
                        ^
                        |
       sql contains data influenced by HTTP_NAME

Policy: dynamic SQL execution from untrusted input
Finding: potential SQL injection
```

A checker may produce a trace:

```text
params["name"] (source)
  -> readName return
  -> lookupUnsafe.name
  -> buildSql argument
  -> string concatenation
  -> buildSql return
  -> lookupUnsafe.sql
  -> Statement.executeQuery(sql) (sink)
```

**Correct conclusion:** The code concatenates untrusted data into executed SQL syntax; this is a risky pattern. **Do not jump to concluding:** "actual exploitation is proven" without examining path conditions, database privileges, controls, and the application model.

## 3. Fixing the SQL Path with a Context-Appropriate Safe API

For **values** in SQL conditions, choose `PreparedStatement` with placeholders and parameter binding:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Map;

final class SafeUserLookup {
    static void lookup(Connection connection,
                       Map<String, String> params)
            throws SQLException {
        String name = params.get("name"); // Still untrusted input
        String sql = "SELECT id FROM users WHERE name = ?";

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, name);
            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getInt("id"));
                }
            }
        }
    }
}
```

In this case, the **SQL structure** is in a trusted constant; the value `name` is bound as data, not interpolated verbatim into the statement syntax.

`name` is still **tainted** because its source has not changed. Its usage at the SQL sink has changed. That value may still require length validation, username policy checks, authorization, or HTML encoding when displayed.

### 3.1. Parameter Binding Does Not Replace Table or Column Names

The `?` placeholder is for **values**, not for directly substituting table names, column names, or entire SQL clauses. If the client can choose a sort column name, map it to **constants in an allowlist**:

```java
static String selectSortColumn(String requested) {
    if ("name".equals(requested)) {
        return "name";
    }
    if ("created".equals(requested)) {
        return "created_at";
    }
    throw new IllegalArgumentException("unsupported sort column");
}
```

Then you can use a column selected from the two constants:

```java
String column = selectSortColumn(requestedSort);
String sql = "SELECT id FROM users ORDER BY " + column;
```

The input does not enter `ORDER BY` verbatim. This conclusion depends on **every return path of `selectSortColumn`** containing only approved constants.

### 3.2. Why Is Manual Escaping Not a General Solution?

A hand-rolled operation such as replacing quotes in a string:

```java
static String homemadeEscape(String value) {
    return value.replace("'", "''");
}
```

should not be promoted as a general SQL sanitizer. Correctness depends on the SQL dialect, escaping mode, data type, and insertion position. **`PreparedStatement` for values** reduces reliance on constructing syntax via string manipulation.

## 4. Representing Taint State in Static Analysis

To model this, let:

\[
T(v) = \text{set of source labels that can influence value } v
\]

Examples:

```text
T("constant")    = {}
T(httpName)       = {HTTP_NAME}
T(filePayload)    = {FILE_CONTENT}
T(httpName + "!") = {HTTP_NAME}
T(httpName + filePayload) = {HTTP_NAME, FILE_CONTENT}
```

This is a **label-set abstract domain**. It can express that multiple sources influence the same value.

### 4.1. Simple Propagation Rules

| Statement/expression | Propagation in the illustrative model |
| --- | --- |
| `x = y` | `T(x) := T(y)` |
| `z = x + y` (string concatenation) | `T(z) := T(x) ∪ T(y)` |
| `z = x.trim()` | Usually preserves `T(x)` |
| `z = x.toLowerCase(...)` | Usually preserves `T(x)` |
| `z = helper(x)` | Follows method summary/body |
| `object.field = x` | Taint propagates to the field location on the heap |
| `array[i] = x` | Taint propagates to array elements that may be written |
| Join of two branches | Union of sources that may arrive from each branch |

For a join:

```text
Branch A: T(result) = {HTTP}
Branch B: T(result) = {}

After join: T(result) = {HTTP}
```

This means **may be influenced by HTTP**, not that both runtime paths use HTTP data.

### 4.2. Bottom, Unlabeled, and Unknown Are Three Distinct Concepts

- `⊥`: No state can reach the program point under consideration.
- `T(v)=∅`: The state is reachable, but **no source from the tracked source set** influences `v` under the model.
- `Unknown/Top`: The analyzer lacks sufficient information to bound the set of sources/effects.

**Do not equate `T(v)=∅` with "the value is definitely safe for every security sink"**: a source might not be configured yet, and different sinks have different policies.

## 5. Propagation Through Java Expressions and Methods

### 5.1. Strings and Transformation Methods

```java
static String formatDisplayName(String raw) {
    String trimmed = raw.trim();
    return "User: " + trimmed;
}
```

If `raw` is non-null and tainted, `trimmed` and the return value remain influenced by the source. Stripping whitespace does not automatically make a string safe for SQL/HTML/files.

If `raw == null`, `raw.trim()` throws `NullPointerException`. An analyzer must consider **exceptional paths**, rather than assuming the method always returns normally.

### 5.2. `StringBuilder` and Side Effects on Objects

```java
static String buildMessage(String input) {
    StringBuilder builder = new StringBuilder("Hello ");
    builder.append(input);
    return builder.toString();
}
```

`append` updates the builder's state; `toString` produces a result depending on the appended contents. Tools need appropriate summaries or object state analysis, not just direct `String` assignments.

### 5.3. Taint Through `Map` and `List`

```java
static String throughList(String userInput) {
    java.util.List<String> values = new java.util.ArrayList<>();
    values.add(userInput);
    return values.get(0);
}
```

Here the label passes through **collection state**. A checker missing a model for `List.add/get` may lose the propagation path or return unknown, depending on its strategy. A library being part of the JDK does not guarantee that every analyzer models all of its APIs.

### 5.4. Through Arrays and Indices

```java
static String throughArray(String userInput) {
    String[] values = new String[2];
    values[0] = userInput;
    values[1] = "fixed";
    return values[0];
}
```

If `userInput` is tainted:

```text
T(values[0]) = {HTTP}
T(values[1]) = {}
T(return)    = {HTTP}
```

If the return is changed to `values[1]`, the actual code returns `"fixed"`. An **index-insensitive** analyzer that merges all elements into one cell may over-report that the return is still tainted.

### 5.5. Instance Fields and Aliases

```java
final class Profile {
    String label;
}

static void save(Profile target, String userInput) {
    target.label = userInput;
}

static String load(Profile profile) {
    return profile.label;
}

static String roundTrip(String userInput) {
    Profile p = new Profile();
    Profile alias = p;
    save(alias, userInput);
    return load(p);
}
```

`p` and `alias` point to the same object. Even though `save` returns `void`, data flows through the field:

```text
userInput -> save(target, raw)
          -> Heap[Profile-object, label]
          -> load(profile).label
          -> roundTrip return
```

An analysis that does not track **heap effects** or fails to recognize aliases may miss this flow.

### 5.6. Static Fields

```java
final class InputCache {
    static String recent;
}

static void remember(String input) {
    InputCache.recent = input;
}

static String recall() {
    return InputCache.recent;
}
```

Even though the two methods do not pass parameters directly to each other, data flows through **static state**. Precision depends on call ordering, overwrites, threads, and class loaders.

## 6. Interprocedural Analysis and Method Summaries

When data passes through a helper, a checker can analyze the method body or use a **summary**:

```text
readName(params):
  return taint includes taint(params["name"])

buildSql(name):
  return taint includes taint(name)

save(profile, raw):
  heap write profile.label with taint(raw)

Statement.executeQuery(sql):
  SQL_TEXT_EXECUTION_SINK(sql)
```

A good summary must preserve the relationships among arguments, return value, and heap effects **with accurate semantics**.

### 6.1. Overly Coarse Summaries and Lost Correlation

```java
static String select(boolean useUserInput, String input) {
    if (useUserInput) {
        return input;
    }
    return "fixed";
}

static String report(String userInput) {
    return select(false, userInput);
}
```

For an arbitrary caller, `select`'s return **may** be influenced by `input`. But for `report`, the boolean argument is always `false`: the return is always `"fixed"`, independent of `input`.

A coarse summary:

```text
select return may be tainted if input tainted
```

can produce a false positive at a sink reading `report`'s return.

A condition-sensitive summary:

```text
if useUserInput == true:  return derives from input
if useUserInput == false: return constant "fixed"
```

helps eliminate infeasible paths.

### 6.2. Context Sensitivity

If the same helper is called from a site with trusted input and a site with untrusted input, a **context-insensitive analysis** may merge the two callers. **Context-sensitive analysis**, or a sufficiently relational summary, helps prevent taint from one caller from leaking to another.

However, context sensitivity does not automatically model reflection, aliasing, callbacks, or custom sanitizers. Those precision dimensions are separate.

## 7. Data Dependency and Control Dependency

The examples above are primarily **explicit data flow**: data is copied, concatenated, or placed into the returned expression.

**Implicit flow** occurs when a source controls a branch and thereby affects the result, even without copying the source data directly:

```java
static int revealChoice(boolean secret) {
    if (secret) {
        return 1;
    }
    return 0;
}
```

There is no `return secret`, yet the return value completely reveals `secret`.

An SQL injection checker might track only explicit data flows; an **information-flow confidentiality** analysis may also need to track **control dependencies**.

Do not assume from the phrase "taint analysis" that a tool supports all implicit flows, exception-based flows, or side channels.

### 7.1. Integrity Differs from Confidentiality

| Policy | Source | Sink | Concern |
| --- | --- | --- | --- |
| **Integrity/untrusted input** | HTTP request, client data | SQL execution, file, process, template context | External data can alter sensitive operations |
| **Confidentiality/sensitive data** | Tokens, secrets, personal data | Logs, telemetry, or unauthorized output channels | Secrets may be disclosed |

A value can be trusted with respect to **integrity** while still being a secret; or it can be client-controlled without containing any secret. Sources and sinks must be declared according to the right policy.

## 8. Validation, Sanitization, Output Encoding, and Safe APIs

These concepts **do not replace one another**.

### 8.1. Validation Checks the Allowed Domain

```java
static String requireSimpleName(String value) {
    if (value == null || !value.matches("[A-Za-z0-9_]{1,32}")) {
        throw new IllegalArgumentException("invalid name");
    }
    return value;
}
```

Validation constrains a value's structure, but it does not prove that the user has **authorization** for the named object, or that the value is suitable for **every sink**.

If used to select an SQL column name, an allowlist mapping to fixed column names is usually stronger and easier to verify than a regex that allows arbitrary identifiers.

### 8.2. Output Encoding Must Be Context-Appropriate

HTML text nodes, HTML attributes, JavaScript strings, CSS, and URLs each have their own rules.

Illustrative example using **OWASP Java Encoder** (a library external to the JDK):

```java
import org.owasp.encoder.Encode;

static String safeParagraph(String userText) {
    return "<p>" + Encode.forHtmlContent(userText) + "</p>";
}
```

In this example, `userText` sits between `<p>` tags as **HTML text content**. An appropriate encoder must be used if the value is placed in an attribute; do not automatically carry over the safety conclusion to `<script>`, CSS, or URLs.

### 8.3. Context-Appropriate Sanitization

If an application allows users to input **rich-formatted HTML** with a permitted set of tags, an HTML sanitizer designed with a tag/attribute allowlist and a compliant parser may be needed. Calling `replace("<", "")` is not equivalent to guaranteeing HTML semantic safety.

### 8.4. Safe APIs Separate Syntax and Data

- SQL: Bind parameters for values using `PreparedStatement`.
- Process: Prefer avoiding a shell and control the executable, flags, and arguments; passing an argument list does not automatically eliminate **argument injection** into the target program.
- File: Restrict filenames and access regions; lexical path normalization alone is not enough to prevent symlinks/races.
- Logging: Under a secrecy policy, redact/remove sensitive data or restrict logged fields.

**There is no universal sanitizer** for all sinks.

## 9. HTML Output Example: Watch Out for XSS and Context

Consider an illustrative servlet snippet (depends on `jakarta.servlet`):

```java
static void renderUnsafe(
        jakarta.servlet.http.HttpServletRequest request,
        jakarta.servlet.http.HttpServletResponse response)
        throws java.io.IOException {
    String q = request.getParameter("q");
    response.setContentType("text/html;charset=UTF-8");
    response.getWriter().write("<p>" + q + "</p>");
}
```

If `q` is client-controlled, concatenation puts unencoded content into the HTML response. Depending on context, this poses an XSS risk.

A version suitable for **HTML text content**:

```java
static void renderSafe(
        jakarta.servlet.http.HttpServletRequest request,
        jakarta.servlet.http.HttpServletResponse response)
        throws java.io.IOException {
    String q = request.getParameter("q");
    response.setContentType("text/html;charset=UTF-8");
    response.getWriter().write(
        "<p>" + org.owasp.encoder.Encode.forHtmlContent(q) + "</p>"
    );
}
```

This requires the OWASP Java Encoder dependency. `q` is still untrusted data, but it has been properly encoded for an **HTML text content** position. Do not assume the same encoding output is safe when inserted into JavaScript, CSS, URLs, or other HTML structures.

## 10. File Path Example: `normalize()` Is Not Enough to Guarantee Safety

```java
static byte[] unsafeRead(java.nio.file.Path root, String requested)
        throws java.io.IOException {
    java.nio.file.Path file = root.resolve(requested);
    return java.nio.file.Files.readAllBytes(file);
}
```

If `requested` is supplied by the client, the source can influence the **path** at the `Files.readAllBytes` sink. A preliminary restriction step:

```java
static byte[] checkedRead(java.nio.file.Path root, String requested)
        throws java.io.IOException {
    java.nio.file.Path base = root.toRealPath();
    java.nio.file.Path candidate = base.resolve(requested).normalize();

    if (!candidate.startsWith(base)) {
        throw new SecurityException("path outside allowed directory");
    }
    return java.nio.file.Files.readAllBytes(candidate);
}
```

This checks the path **after lexical normalization**, but it is **not a complete defense** when symlinks or filesystem changes occur between the check and opening the file. The right solution depends on the threat model: whitelisting filenames, checking ownership/permissions, constraining real path access, and using safe file-opening mechanisms when attackers can create or swap symlinks.

An analyzer that only sees `normalize()` should not automatically treat all path sinks as sanitized.

## 11. Heap Aliasing, Path Sensitivity, and Weak Updates

Consider:

```java
final class Record {
    String value;
}

static String select(boolean firstChosen, String userInput) {
    Record first = new Record();
    Record second = new Record();

    first.value = "fixed";
    second.value = "fixed";

    Record selected = firstChosen ? first : second;
    selected.value = userInput;

    return first.value;
}
```

If `userInput` is tainted, there are two execution paths:

| `firstChosen` | Value of `first.value` | Return tainted? |
| --- | --- | --- |
| `true` | `userInput` | Yes |
| `false` | `"fixed"` | No |

An analysis that merges paths after `selected` may know:

```text
PointsTo(selected) = {first, second}
T(userInput) = {HTTP}
```

Because the write may affect either object, a conservative **weak update** may mark the `value` field of both as **possibly tainted**.

If a caller knows `firstChosen=false` but the checker has lost the condition, an alert on the return may be a false positive. An **abstract data path** does not always correspond to an actual runtime path.

Conversely, performing a strong update on both objects when only one object is written can overwrite existing information on a real object, losing true taint paths and causing false negatives.

## 12. Why Does a Source-to-Sink Trace Not Necessarily Prove a Vulnerability?

A trace provides a **hypothesis to verify**. We must ask:

- Is the source actually controlled by an actor in the threat model?
- Can the branch conditions along the trace be true simultaneously?
- Are the target methods inferred from dynamic dispatch actually called?
- Do heap fields/arrays alias as the model suggests?
- Does the sink treat the data as **syntax/directives** or only as data?
- Is there an appropriate safe API, validation, encoding, or sanitizer before the sink?
- How do DB/process privileges, authorization, and business controls alter the impact?

### 12.1. Real Flow, Wrong Policy

```java
static void showName(String userInput) {
    System.out.println("Name: " + userInput);
}
```

Untrusted data really reaches output. But if the rule looks for **SQL injection**, `System.out.println` is not an SQL execution sink. Another rule might check log forging, sensitive data, or logging resources. **Sinks must match the policy.**

### 12.2. Infeasible Paths

```java
static String chooseSql(boolean useInput, String userInput) {
    if (useInput) {
        return "SELECT id FROM users WHERE name = '" + userInput + "'";
    }
    return "SELECT id FROM users WHERE active = TRUE";
}

static String reportQuery(String userInput) {
    return chooseSql(false, userInput);
}
```

`chooseSql` has a path returning input-influenced SQL for some callers, but in `reportQuery` the first argument is always `false`. The return at this call site is **not** influenced by `userInput`. If a checker merges multiple callers and reports a flow from `reportQuery` to an SQL sink, check this condition before classifying it.

## 13. False Positives: Common Causes

| Cause | Symptom | How to check |
| --- | --- | --- |
| Branch merging | Trace requires two conditions that cannot be simultaneously true | Reconstruct path condition |
| Caller merging | Helper is called from both safe and unsafe sites | Check call-site arguments, summary |
| Heap/array merging | Taint leaks from another field/index | Analyze points-to, object identity, and indices |
| Missing safe API recognition | A `PreparedStatement` wrapper is flagged like SQL concatenation | Inspect implementation and JDBC model |
| Overly broad source | Constants or internally generated values are treated as user-controlled | Verify trust boundary |
| Overly broad sink | API does not interpret input under a dangerous policy | Read API contract |
| Ignored guard | An excluding check exists before the sink, but the trace omits it | Cross-check CFG, exceptions |
| Merged static state | Different initialization phases are conflated | Check lifecycle and call order |

**Failing to reproduce after a few tests is not enough to label a finding a false positive.** Evidence is required that the policy-violating path is infeasible or the sink is not dangerous in context.

## 14. False Negatives: When Tools Miss Real Data Paths

A scanner can miss issues when:

1. A source is unconfigured, e.g., queue data is assumed internal when it can actually be influenced by external actors.
2. The sink is an undeclared wrapper or custom API.
3. Models are missing for `Map`, `List`, `StringBuilder`, or custom sanitizers.
4. Aliasing or heap write effects are lost before return/throw.
5. The call graph fails to resolve reflection, callbacks, or dynamic dispatch.
6. A sanitizer is modeled too optimistically, e.g., treating `trim()` as clean for all HTML contexts.
7. Analysis times out, exceeds call-depth/path budgets, or excludes parts of the code.
8. A rule is disabled, an issue is suppressed, or the classpath is incomplete.

**Reporting zero issues does not mean the absence of source→sink paths is proven.** Check rule scope, behavior on unknown calls, and analysis completion status.

## 15. Reading a Taint Report in the IDE and CI

Illustrative report:

```text
Rule: POSSIBLE_SQL_INJECTION
Severity: High
Confidence: Medium

Source:
  params["name"] from incoming HTTP request

Propagation:
  readName(params) return
  -> lookupUnsafe.name
  -> buildSql(name)
  -> string concatenation
  -> buildSql return

Sink:
  Statement.executeQuery(sql)

Conclusion:
  Untrusted input may affect executable SQL text
```

This is not a required format of any specific product.

### Triage Workflow

1. **Read the rule:** what asset and sink is it protecting?
2. **Check the source:** is it within the threat model and controllable input?
3. **Follow each propagation step:** does it match Java semantics, aliasing, and library models?
4. **Check branches/exceptions:** does the flow bypass guards or infeasible throw paths?
5. **Confirm the sink:** does the code use the string as syntax, filename, URL, output, or ordinary data?
6. **Verify existing controls:** `PreparedStatement`, allowlist, context-appropriate encoder, authorization checks.
7. **Assess impact:** access privileges, data, user scope, and business consequences.
8. **Classify:** true positive, potential, false positive, modeling gap, or accepted risk.
9. **Fix in the right place:** prefer safe APIs and design, not just silencing the alert.
10. **Re-run:** run tests and static analysis on the same version; save review notes/evidence.

### 15.1. Suppression Does Not Replace a Runtime Fix

If `query` is still constructed by concatenating strings from the request, a suppression annotation does not make the SQL safer. Only suppress when there is **concrete evidence**, narrow scope, and a review policy.

### 15.2. Passing CI Is Not an Absolute Security Certificate

Suppose:

```text
Static analysis: PASSED
New High findings: 0
Existing baseline findings: 20
External calls not modeled: 9
```

You can conclude that **the quality gate was satisfied** under the current scope/configuration, not that every Java source/sink is protected. Baselines, missing models, and unknown paths must be tracked separately.

## 16. Which Analysis Foundations Does Taint Rely On?

| Foundation | Role in taint analysis |
| --- | --- |
| CFG | Determines source–sink paths and branches |
| Data-flow | Propagates labels through statements and joins |
| Abstract interpretation | Represents sets of influencing sources, computes fixpoints |
| Interprocedural analysis | Tracks arguments, returns, callbacks, and call graph |
| Heap/aliasing | Tracks fields, arrays, collections, and statics |
| Context sensitivity | Distinguishes callers and arguments |
| Path sensitivity | Eliminates infeasible or guarded paths |
| Symbolic execution | Solves path constraints, finds witnesses |
| Library summaries | Models source/sink/sanitizer/propagation of APIs |
| Soundness/limits | Scope and confidence of conclusions |

### 16.1. Loops and Fixpoints

```java
static String joinNames(java.util.List<String> names) {
    String result = "";
    for (String name : names) {
        result += name;
    }
    return result;
}
```

If the list can contain untrusted names, the label of `result` can transition from `∅` to `{USER_NAME}` and then stabilize. The analyzer does not need to execute for every runtime list length; it can propagate abstract state across back edges until reaching a fixpoint.

## 17. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Untrusted means malicious." | It only means unverified with respect to origin/contract. |
| "Tainted means definitely exploitable." | There must be a sink, a feasible path, and dangerous conditions. |
| "Trimmed/lowercased means clean." | Usually still influenced by the source. |
| "Passed through a sanitizer means safe everywhere." | Protection depends on context and policy. |
| "`PreparedStatement` removes the taint source." | Input is still untrusted, but bound as a value rather than SQL syntax. |
| "HTML text escaping is enough for JavaScript." | Different contexts have different rules. |
| "`normalize()` blocks all file traversal." | Does not handle symlinks, races, permissions, and path scope. |
| "No warnings means no vulnerabilities." | Sources/sinks/models may be missing or analysis incomplete. |
| "Taint only flows through `String`." | Taint also flows via objects, fields, arrays, collections, statics, numbers, and control dependence depending on rules. |
| "Annotations make runtime code safer." | Annotations may only alter analyzer assumptions. |


## 18. Practice Exercises

### Exercise 1 — Labeling Source, Propagation, Sink

```java
static String fromRequest(java.util.Map<String, String> params) {
    return params.get("query");
}

static String makeSql(java.util.Map<String, String> params) {
    return "SELECT id FROM users WHERE name = '"
            + fromRequest(params) + "'";
}
```

Suppose `params` is HTTP data and the return of `makeSql` is passed to `Statement.executeQuery`. Label the steps source → return → concatenation → sink.

### Exercise 2 — Does a Transformed String Remain Tainted?

```java
static String format(String raw) {
    String trimmed = raw.trim();
    String lower = trimmed.toLowerCase(java.util.Locale.ROOT);
    return "name=" + lower;
}
```

Suppose `raw` is non-null and labeled `{HTTP}`. Write the label sets for `trimmed`, `lower`, and the return value. Why should `toLowerCase` not be called a general sanitizer?

### Exercise 3 — `PreparedStatement` Still Receives Untrusted Input

```java
static void query(java.sql.Connection connection, String name)
        throws java.sql.SQLException {
    try (java.sql.PreparedStatement statement =
                 connection.prepareStatement(
                     "SELECT id FROM users WHERE name = ?")) {
        statement.setString(1, name);
        try (java.sql.ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getInt("id"));
            }
        }
    }
}
```

If `name` comes from an HTTP request, does the source label disappear? Why is this usage different from `Statement.executeQuery` with an SQL string concatenated directly from `name`?

### Exercise 4 — Fields and Aliases

```java
final class DataBox {
    String content;
}

static String pass(String userInput) {
    DataBox first = new DataBox();
    DataBox alias = first;

    alias.content = userInput;
    return first.content;
}
```

Where does the taint label reside on the heap after the assignment? If the analysis does not know `first` and `alias` point to the same object, what error can occur?

### Exercise 5 — Index-Sensitive Arrays

```java
static String readFixed(String userInput) {
    String[] values = new String[2];
    values[0] = userInput;
    values[1] = "fixed";
    return values[1];
}
```

Under Java semantics, is the return influenced by `userInput`? How might a model that merges all elements into one abstract location draw the wrong conclusion?

### Exercise 6 — Lost Path Condition

```java
static String select(boolean takeInput, String input) {
    if (takeInput) {
        return input;
    }
    return "fixed";
}

static String report(String userInput) {
    return select(false, userInput);
}
```

An alert says the return of `report` may be tainted. Explain which path was erroneously merged and what evidence can dismiss the alert.

### Exercise 7 — HTML Text and JavaScript Context

A value was processed by an encoder for `<p>` text content. Afterward, the developer places the same encoded string directly inside `<script>` content. Can the string be assumed safe? Explain what information about the sink is missing.

### Exercise 8 — SQL Identifiers and Allowlists

The client is allowed to choose `"name"` or `"created"` for sorting. Explain why mapping the two choices to constants `"name"` and `"created_at"` differs from concatenating the raw input into `ORDER BY`. Why does `?` in `PreparedStatement` not serve as a substitute for a column name?

### Exercise 9 — Incomplete Path Checks

```java
static byte[] load(java.nio.file.Path base, String requested)
        throws java.io.IOException {
    java.nio.file.Path path = base.resolve(requested).normalize();
    return java.nio.file.Files.readAllBytes(path);
}
```

Identify the source and sink. Name at least two things `normalize()` does not guarantee by itself.

### Exercise 10 — Implicit Data Flow

```java
static int reveal(boolean secret) {
    return secret ? 1 : 0;
}
```

Is `secret`'s value directly copied into the return? Does the result reveal information about `secret`? How might a taint rule that tracks only explicit flows miss this case?

### Exercise 11 — Missing Library Model

A custom function `protectHtml` is declared as a sanitizer in the analyzer configuration, yet its implementation only calls `String.trim()`. Afterward, the return value is concatenated directly into an HTML response. Why can a "no issues" result be a false negative? What needs to be fixed?

### Exercise 12 — False Positive or Unverified?

A scanner reports taint reaching an SQL sink. The team runs 30 tests that all pass and observes no broken queries. Is that enough to conclude false positive? Name a stronger piece of evidence to look for.

### Exercise 13 — Taint Through Static State

```java
final class PendingRequest {
    static String value;
}

static void write(String requestValue) {
    PendingRequest.value = requestValue;
}

static String read() {
    return PendingRequest.value;
}
```

Trace the path from input `requestValue` to the return of `read`. If the program handles multiple concurrent requests, what additional factors must be considered when evaluating the real path?

### Exercise 14 — A Report Showing Unknown

A trace is built from an HTTP body through a service, `List.add`, `List.get`, a `buildSql` helper, and `executeQuery`. The analyzer lacks a complete summary for `List.get` and reports `UNKNOWN`. Is it acceptable to conclude safety? Name three next steps.

### Exercise 15 — Protecting Secrets Differs from Protecting Integrity

An application reads an API token from a secret manager, then writes the token directly to a log. The checker only enables HTTP request sources and SQL injection sinks. Must it necessarily detect this issue? Which policy is more appropriate?

### Exercise 16 — True Positive, Potential Issue, and Accepted Risk

A trace goes from client input through a helper into a dynamic SQL execution API. Analysis shows the path is feasible, the database has privileges to read sensitive data, and there is no `PreparedStatement` or appropriate validation. Distinguish three situations: a confirmed buggy path; insufficient evidence; and an organization that knows the risk and accepts it under conditions.

## 19. Answer Hints and Reasoning

- **Exercise 1:** `params.get("query")` is the source, `fromRequest`'s return carries taint, `makeSql` concatenates data into an SQL query, and `Statement.executeQuery` is the SQL sink. Check the call site actually using the return.
- **Exercise 2:** `T(trimmed)=T(lower)=T(return)={HTTP}` under standard propagation models. Stripping whitespace and lowercasing do not guarantee syntactic safety for every sink.
- **Exercise 3:** `name` still comes from an untrusted source. `PreparedStatement` binds it as **data** instead of splicing it verbatim into **SQL syntax**. Authorization and business validation must still be considered.
- **Exercise 4:** `Heap[DataBox-object, content]` carries `userInput`'s source label. `first` and `alias` are must-aliases; lacking alias tracking can break propagation and cause false negatives.
- **Exercise 5:** No. The return is always `"fixed"`. An array-insensitive model can propagate `values[0]`'s label to `values[1]` and over-report.
- **Exercise 6:** `takeInput=false` at `report`'s call site, so the branch returning `input` cannot execute. If the alert relies solely on that path, it is a false positive for the code under analysis.
- **Exercise 7:** No. Encoding for HTML text nodes is not automatically safe for JavaScript; one must consider JS context, value serialization mechanisms, and script-construction APIs. Prefer avoiding turning input into executable code.
- **Exercise 8:** The allowlist function only yields one of two predefined constants; input cannot choose arbitrary SQL syntax. The `?` placeholder is for values, not identifiers.
- **Exercise 9:** `requested` is the source; `Files.readAllBytes` is the sink. `normalize()` does not itself check containment/permissions within `base`, nor eliminate symlinks and race conditions.
- **Exercise 10:** There is no direct copy, but the return reveals `secret` through control dependence. An explicit-flow-only rule may fail to mark the result as sensitive.
- **Exercise 11:** Declaring it as a sanitizer leads the checker to believe the input was handled safely, whereas `trim` does not encode HTML. Fix the implementation with context-appropriate protection and align the library model/annotation with actual behavior.
- **Exercise 12:** Not enough. Finite tests do not prove all paths infeasible. Cross-check the trace against guards, source, and sink, and verify either that no policy-violating path exists or that a semantically sound safe API is used.
- **Exercise 13:** `requestValue → write parameter → PendingRequest.value → read return`. One must account for call ordering, overwrites, concurrency, data races, thread lifecycle, and runtime class identity.
- **Exercise 14:** No. `UNKNOWN` means inconclusive. Inspect the collection summary, try reproducing/checking the flow with tests, add a model or expand analysis scope, and re-run.
- **Exercise 15:** Not necessarily. A **confidentiality** policy with a secret source and logging sink is needed, rather than only an HTTP-to-SQL integrity policy.
- **Exercise 16:** If there is a witness and policy-violating behavior, there is basis to classify it as a true positive; if the path lacks sufficient evidence, mark it potential/inconclusive; accepted risk is a governance decision made after understanding the risk, not a way to rebrand a bug as a false positive.

## 20. Checklist for Applying to Java Projects

When selecting or configuring a taint analyzer, verify:

- [ ] Do the sources match the application's real trust boundaries?
- [ ] Do the sinks include all sensitive APIs and custom wrappers?
- [ ] Are all input types (HTTP, webhook, queue, file, database) handled according to their origin?
- [ ] Do library summaries reflect the `String`, collections, JDBC, servlet, template engine, and framework APIs in use?
- [ ] Does the analysis track arguments, returns, fields, statics, arrays, and aliases?
- [ ] Are sanitizers declared **with the right context**, and do implementations truly satisfy the contract?
- [ ] Do alerts have clear source-to-sink paths, with branch/caller conditions to check?
- [ ] Are unknown, timeout, unresolved calls, and excluded code handled in reports?
- [ ] Are new issues, baseline issues, suppressed issues, and accepted risks distinguished?
- [ ] Are bugs fixed with appropriate safe APIs/design and covered by regression tests?
- [ ] Does CI status reflect actual scanner results rather than just a green quality gate?
- [ ] Do reviewers know how to distinguish "untrusted source", "flow to sink", "possible violation", and "proven violation"?

## 21. Knowledge Summary

- **Taint analysis** tracks data influence from a **source**, through propagation/transformations, to a **sink** under a specific security policy.
- **Untrusted does not mean malicious; tainted does not mean exploitable.** Path conditions, sink semantics, trust boundaries, and protections must be checked.
- Taint can flow through **strings, collections, fields, arrays, static state, aliases, arguments, and returns**; interprocedural/heap analysis is critical to avoid missing longer paths.
- **There is no universal sanitizer for every sink.** SQL values should use parameter binding; SQL identifiers need allowlists; HTML text, attributes, JavaScript, file paths, and processes have distinct requirements.
- **False positives** often arise from merged paths/callers/heaps or missing models for safe APIs. **False negatives** can stem from missing sources, sinks, propagation, call-graph edges, or misplaced trust in sanitizers.
- Untrusted-data analysis relies on **CFG, data-flow, abstract interpretation, alias analysis, summaries, and path/context sensitivity**; higher precision comes with cost trade-offs.
- When reading SAST alerts in the IDE/build/CI, inspect **source → propagation → sink → conditions → protections → evidence**, rather than deciding solely by severity.
- **Passing CI** does not prove an application is free of security risks: check scope, versions, rules, classpath, timeouts, baseline, and unknown results.

**Glossary:** source, sink, taint propagation, trust boundary, data dependency, implicit flow, sanitization, validation, contextual output encoding, prepared statement, source-to-sink trace, method summary, interprocedural analysis, heap aliasing, field sensitivity, path sensitivity, context sensitivity, false positive, false negative, modeling gap, unknown.

**Further reading:** Static analysis data-flow and abstract interpretation concepts; OWASP guidance on context-aware injection/XSS prevention; JDBC, Servlet, and OWASP Java Encoder API contracts for the specific versions in use. Rule names, label models, traces, and results in this lesson are **teaching examples** and do not claim that any specific SAST product supports all flows by default or guarantees zero vulnerabilities.
