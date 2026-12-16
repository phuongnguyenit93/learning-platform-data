# Distinguishing Value-Preserving Flow from Transformed Influence Propagation

In Java static security analysis, we often hear the statement: **"Untrusted data flowed from source to sink."** Yet the word *"flowed"* has at least two very different meanings:

- Data may be **copied with its value preserved**: a string received from an HTTP request is assigned to another variable and passed straight into an API.
- Data may **influence a result after a transformation**: a string has whitespace stripped, case changed, is concatenated with another string, hashed, parsed into a number, has its length taken, or is used to choose a branch. The result may no longer contain the input verbatim, yet it still **depends** on it.

Failing to distinguish these two meanings leads to opposite errors. A detector that looks only for **intact strings** can miss SQL injection paths after normalization steps. Conversely, a detector that treats **every input-dependent value** as dangerous at every sink will over-report, such as when input only determines an **integer length** or chooses between **two fixed SQL statements**.

This lesson belongs to the **Untrusted Data** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module, focusing on how static analysis rules for Java source code and bytecode model data flow and information influence. Its scope covers **dataflow**, **taint analysis**, **data transformations**, **control-dependent influence**, **sink context**, **false positives/false negatives**, and reading alerts when integrating tools into the IDE, build, and CI.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **value-preserving copying**, **explicit propagation through transformations**, and **indirect influence through control conditions**.
2. Draw a source → transformation → sink graph and explain how taint labels propagate across each edge.
3. Reason accurately about `strip`, `toLowerCase`, string concatenation, `parseInt`, taking lengths, hashing, encoding/decoding, and comparisons.
4. Understand why **"having an untrusted origin" does not automatically mean "dangerous for every sink,"** just as **"transformed" does not automatically mean "sanitized."**
5. Analyze influence through `if`/`switch` statements and understand why some taint analyzers do not track this kind of influence.
6. Identify the conditions under which a validator, sanitizer, encoder, or parameterized API reduces risk in a **specific context**.
7. Classify influence paths yourself and verify whether a Java alert is well-founded or a false positive.

## 2. From "Data Remains Intact" to "Input Still Influences the Result"

### 2.1. Value-Preserving Flow

Consider:

```java
static void copyAndUse(String input) {
    String a = input;
    String b = a;
    consume(b);
}
```

Here `a` and `b` hold **the same string contents** as `input`; because Java passes and assigns **the value of references**, all three variables also point to the same `String` object if `input` is non-null. This flow does not alter data content.

We denote:

\[
b = input.
\]

If `input` is user-supplied and not yet validated/sanitized, value-preserving copying does not erase its untrusted origin. In taint analysis:

```text
input: UNTRUSTED
    |
    | assignment (value-preserving)
    v
a: UNTRUSTED
    |
    | assignment (value-preserving)
    v
b: UNTRUSTED
```

**Do not equate value with object identity:** `new String(input)` creates another reference (when `input` is non-null) while holding the same character sequence. In terms of **content**, this is a value-preserving copy; in terms of **aliasing**, the two `String` objects may differ. Content-based taint must still follow the copy.

### 2.2. Propagating Influence After Transformation (*Transformed/Derived Flow*)

```java
static void transformAndUse(String input) {
    String normalized = input.strip();
    String lower = normalized.toLowerCase(java.util.Locale.ROOT);
    consume(lower);
}
```

Here `lower` is often **not equal** to `input`. For example, input `"  ALICE  "` produces `"alice"`. Yet the result is still determined by the input:

\[
normalized = \operatorname{strip}(input),\qquad
lower = \operatorname{lowercase}(normalized).
\]

Diagram:

```text
input [UNTRUSTED]
    | strip (transformation)
    v
normalized [input-derived]
    | toLowerCase(Locale.ROOT) (transformation)
    v
lower [input-derived]
```

If a detector tracks only **verbatim string identity**, it can stop at `strip()` and miss the flow into the sink. If it tracks **data dependency relations**, it can preserve the source label across transformations.

**Exception:** the example assumes `input != null`; if null, `input.strip()` throws `NullPointerException` before reaching `consume`. Full path analysis must handle this exceptional path as well.

### 2.3. Influence Through Control Branches (*Implicit/Control Flow*)

```java
static String selectLabel(String input) {
    boolean privilegedName = "admin".equals(input);
    if (privilegedName) {
        return "special";
    }
    return "ordinary";
}
```

The return value is **one of two fixed literals**. Not a single character of `input` is copied into `"special"` or `"ordinary"`, yet `input` decides the **branch** and therefore decides the result. This is **influence through control**.

Three types of flow to distinguish:

| Type | Relationship to input | Example | What the detector must track |
| --- | --- | --- | --- |
| **Value-preserving** | Output content equals input | `copy = input` | Assignments, parameters, and returns |
| **Explicit transformation** | Output is computed from input | `input.strip()`, `input.length()` | Operation summaries, input–output relations |
| **Control influence** | Input decides which branch assigns/returns a value | `if (input.equals("admin")) return "A";` | Path conditions, control dependence/`pc` taint |

**Influence** is a broader concept than **copying content**. Not every taint analyzer tracks all three forms; many security tools intentionally focus on **explicit flow** to avoid the cost and false positives of implicit flows.

## 3. Formal Statement: What Does "Dependence" Mean?

Suppose a program determines an observable output `y = f(x,z)`, where `x` is the input under consideration and `z` represents all remaining inputs.

We say `y` **can depend on** `x` if there exist two valid values `x_1, x_2` and a fixed context `z` such that:

\[
f(x_1,z)\ne f(x_2,z).
\]

In this model, changing `x` can change `y`. However, this is a **semantic** relation that can be expensive or undecidable in general for arbitrary programs. Analyzers typically use **dependency approximations** via dataflow, taint, symbolic execution, and summaries.

Example:

```java
static int len(String input) {
    return input.length();
}
```

`len("a") = 1` and `len("abcd") = 4`, so the result depends on the input. Yet from length 4 **you cannot recover the full string content**. This illustrates:

> **Having information dependence** does not mean **preserving all bytes/characters**, **being reversible**, or **posing the same risk to every sink**.

### 3.1. When an Expression Depends Syntactically but Not Semantically

```java
static int alwaysZero(int input) {
    return input - input;
}
```

For Java's `int` type, subtracting a value from itself yields 0 under two's-complement integer semantics (including 32-bit modular arithmetic). The result **never changes** when `input` changes, even though the AST reads `input` twice.

A taint detector that only computes `taint(output) = taint(operand1) ∪ taint(operand2)` may mark the return as tainted: that is a **conservative approximation lacking precision**, not proof that the real output depends on input.

```java
static String alwaysFixed(String input) {
    return "constant";
}
```

This case is even clearer: the output is independent of the input because there is neither data flow nor control flow from `input` to the return value, assuming no other side effects.

### 3.2. Two Security Goals Can Require Different Relations

- For **integrity**, which behaviors can external data control? For example, can a request pick access privileges or alter an SQL query?
- For **confidentiality**, can sensitive information influence public outputs? Even a single `true/false` bit can disclose information.

An `UNTRUSTED` label for requests and a `SECRET` label for private information do not represent the same policy. The same `length()` transformation may **not cause SQL injection** when used as digits in a properly constructed query, yet may still **leak the length of secret data** if output publicly.

## 4. Classification Table of Common Java Transformations

The examples below assume non-null input and normal completion unless noted otherwise.

| Expression | Preserves full content? | Result still depends on input? | Notes for taint/security |
| --- | --- | --- | --- |
| `String b = input` | **Yes** | Yes | Direct copy; preserves provenance |
| `new String(input)` | **Yes** in characters, different identity | Yes | Does not lose taint when copying object |
| `input.strip()` | **Not guaranteed** | Yes | Removing whitespace is not an SQL/HTML sanitizer |
| `input.toLowerCase(Locale.ROOT)` | **Not guaranteed** | Yes | Changing case does not prove safety |
| `"prefix:" + input` | **No** (appended) | Yes | Preserves input segment; must track concat |
| `input.replace("a", "b")` | **Not guaranteed** | Yes or possibly no, by domain | Character replacement is not a sink-context check |
| `input.substring(0, n)` | Usually **no** | Yes | Requires valid index path; retains part of content |
| `input.length()` | **No** (returns number) | Yes | Reveals only length; carries no raw SQL syntax |
| `input.isEmpty()` | **No** (returns Boolean) | Yes | Transfers partial info; can decide branches |
| `Integer.parseInt(input)` | **No** (returns `int`) | Yes when parse succeeds | Constrained by numeric grammar; may throw `NumberFormatException` |
| `Integer.toString(input.length())` | **No** | Yes | Result consists only of non-negative decimal digits |
| `URLEncoder.encode(input, UTF_8)` | **Not guaranteed** | Yes | URL encoding is **not** general SQL/HTML escaping |
| `URLDecoder.decode(input, UTF_8)` | **Not guaranteed** | Yes | Decoding can reintroduce special characters |
| `digest(input)`, e.g., SHA-256 | **No** | Usually yes | Does not itself become trusted/authenticated data |
| `"A".equals(input) ? "A" : "B"` | **No** | Yes via branch | Control influence, does not copy input characters |
| `input - input` on `int` | **No** | **No** in result value | Syntactic dataflow may still conservatively taint |

Not every transformation always alters a value: `"abc".strip()` is still `"abc"`. The proper classification is **whether the operation preserves content for all valid inputs**, not whether this particular run changed characters.

At the same time, a transformed result can have a **restricted grammar**. If converting a string to `int` via `Integer.parseInt` succeeds and is used as a numeric parameter in a properly designed SQL statement, the value can no longer carry arbitrary SQL tokens verbatim like an arbitrary string. That differs from claiming the input has become **business-trusted**: numbers like `-1` or `999999` can still violate application constraints.

## 5. End-to-End Example: HTTP Data Changes Form and Enters SQL

The following example uses Java Servlet and JDBC APIs; assume appropriate imports (`jakarta.servlet.http.HttpServletRequest`, `java.sql.*`, and `java.util.Locale`). The `static` methods are placed inside a Java class. Input from `getParameter` is treated as an **untrusted** source because external parties can control its value.

```java
static void findUser(HttpServletRequest request, Connection connection)
        throws SQLException {
    String raw = request.getParameter("name");         // Source S
    if (raw == null) {
        return;
    }

    String copy = raw;                                 // D1: value-preserving
    String stripped = copy.strip();                    // D2: transformed
    String lower = stripped.toLowerCase(Locale.ROOT);  // D3: transformed

    String sql =
            "SELECT id FROM users WHERE name = '" + lower + "'";

    try (Statement stmt = connection.createStatement();
         ResultSet rows = stmt.executeQuery(sql)) {   // Sink K
        while (rows.next()) {
            System.out.println(rows.getLong("id"));
        }
    }
}
```

### 5.1. Data-Flow Path

```mermaid
flowchart TD
    S["HTTP getParameter(name)<br/>SOURCE: UNTRUSTED"] --> A["raw"]
    A -->|"direct assignment"| B["copy"]
    B -->|"strip(): transformed"| C["stripped"]
    C -->|"toLowerCase(): transformed"| D["lower"]
    D -->|"SQL string concatenation"| E["sql"]
    E -->|"Statement.executeQuery(sql)"| K["SINK: SQL text"]
```

At `D1`, data **preserves content**. At `D2` and `D3`, content may change, yet user-supplied characters can still affect the SQL query. Lowercasing and stripping whitespace **do not create a safety boundary** for manually concatenated SQL strings.

Suppose a taint analyzer has only the propagation rule:

```text
assignment: taint(target) = taint(source)
```

and lacks summaries for `String.strip` or `String.toLowerCase`. If it defaults call return values to **untainted**, the label disappears at `D2`, causing a **false negative**. If it treats these calls as potentially returning input-dependent results, taint can continue to the sink.

### 5.2. An Explicit Propagation Model

Let label `U` denote `UNTRUSTED`:

```text
taint(raw)      = {U}
taint(copy)     = taint(raw)            = {U}
taint(stripped) = taint(copy)           = {U}
taint(lower)    = taint(stripped)       = {U}
taint(sql)      = taint(lower)          = {U}

executeQuery(sql):
    sink expects SQL syntax NOT to be controlled by U
    => Finding candidate
```

**A finding still requires feasibility and context checks.** There might be guarding branches, validators, or APIs ensuring dangerous characters cannot reach the sink. In this code snippet, there is no such evidence. The example illustrates an injection-prone data path, not a conclusion that every input string is exploitable.

### 5.3. Fixing with an Appropriate API Boundary

Keep name normalization if business logic requires it, but **do not concatenate input into SQL structure**:

```java
static void findUserSafely(
        HttpServletRequest request, Connection connection)
        throws SQLException {
    String raw = request.getParameter("name");
    if (raw == null) {
        return;
    }
    String normalized = raw.strip().toLowerCase(Locale.ROOT);
    String sql = "SELECT id FROM users WHERE name = ?";

    try (PreparedStatement stmt = connection.prepareStatement(sql)) {
        stmt.setString(1, normalized);
        try (ResultSet rows = stmt.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong(1));
            }
        }
    }
}
```

`normalized` still **has an untrusted origin**; what changed is how data enters the **SQL sink**. `PreparedStatement` uses placeholders and **value binding** to separate parameter data from SQL structure at that value position.

A good context-aware analyzer can preserve `normalized`'s provenance without emitting an SQL injection alert for **properly bound value paths**. **Do not** infer from this that the entire query or system is safe: table/column identifiers, structural concatenation elsewhere, and authorization are separate issues.

## 6. Data Transformation Is Not Data Sanitization

Three operations are frequently confused:

1. **Transformation:** computes another value from input, e.g., lowercase, trim, hash, encode.
2. **Validation:** checks a property/contract of input; accepts or handles only when valid.
3. **Contextual sanitization/encoding:** turns data into a safe form **for a specific output context**.

**Parameterization** is a different mechanism: it separates **data** from **command structure**, rather than manually building escaped strings through character replacement.

| Operation | Primary effect | Does it automatically guarantee SQL/HTML/shell safety? |
| --- | --- | --- |
| `strip`/`trim` | Removes leading/trailing whitespace | **No** |
| `toLowerCase` | Changes letter case | **No** |
| `Base64` encode | Represents data using another character set | **No**; can also be decoded |
| `SHA-256` hash | Produces a digest from data | **Does not** authenticate origin and does not replace authorization |
| `URLEncoder` | Encodes form/query data components under URL rules | **Not** safe for SQL/HTML in general |
| HTML text escaping | Converts HTML control characters to entities in **HTML text context** | Fits only that matching context; not automatically safe for JS/CSS/URL/attributes |
| `Integer.parseInt` | Accepts only strings parseable as `int` | Constrains value domain, yet still needs business validation |
| JDBC bind parameter | Separates value from SQL syntax | Protects properly bound value positions, does not replace all controls |

### 6.1. Validators Must Check the Right Property

```java
static int parsePositiveCount(String raw) {
    int count = Integer.parseInt(raw);
    if (count <= 0 || count > 100) {
        throw new IllegalArgumentException("count outside 1..100");
    }
    return count;
}
```

Along the normal return path, the result satisfies:

\[
1 \leq result \leq 100.
\]

This is a **well-founded postcondition**, because parsing and checking reject invalid inputs; if `raw` is null or unparseable, an exceptional path is taken before `return`. However, a valid number in `[1,100]` does not prove the user is **authorized** to perform the corresponding action.

A taint analyzer based on **allowed value domains** can use this postcondition to dismiss certain numeric-domain alerts. It must not erase all "input-derived" labels because the value is still determined by the request.

### 6.2. Encoding and Decoding Can Reverse Risk

```java
static String decodedName(String encoded) {
    return java.net.URLDecoder.decode(
            encoded, java.nio.charset.StandardCharsets.UTF_8);
}
```

For example, `"..%2Fsecret"` decodes to `"../secret"` in URL form-encoding context. If the code uses the decoded string to construct a file path without applying proper checks, special path segments can appear **after the transformation**.

**Do not apply a validator to the encoded form and skip checking the form interpreted by the sink.** A flow such as:

```text
HTTP parameter
    -> check encoded representation
    -> URL decode
    -> filesystem path
```

can be dangerous if the checked condition no longer holds after decoding. A safe path requires establishing **the order of canonicalization, validation, and use**, restricting allowed paths, and accounting for properties such as symbolic links. Calling `Path.normalize()` or checking a single string alone does not prove all filesystem access paths safe.

### 6.3. Hashing Data Does Not Automatically Remove All Influence

```java
static byte[] digest(byte[] input) throws Exception {
    return java.security.MessageDigest
            .getInstance("SHA-256")
            .digest(input);
}
```

A digest does not preserve the input bytes; in practice, SHA-256 is designed to be harder to reverse than simple encodings. Yet the output is still **computed from the input** and varies with it. For security problems, distinguish:

- Hashing does not make an external request **trusted with respect to permissions**.
- A digest can suit some integrity checks, but it **does not authenticate the sender** without a trusted key/proof.
- For secret data with a small value space, a public digest can still leak information via guessing; do not assume this is a confidentiality sanitizer.
- Whether a digest can enter a specific sink still depends on **representation** (raw bytes, hex, Base64), protocol, and how the sink handles it.

**Conclusion:** Being transformed or hard to reverse is one property; being trusted or safe in a sink context is another.

## 7. Explicit Influence and Control-Dependent Influence

### 7.1. Explicit Flow After an Operation

```java
static String prefix(String userName) {
    return "user:" + userName;
}
```

`userName`'s content directly participates in string concatenation. The flow source → `concat` → return is **explicit flow**. The string `"user:"` is constant, yet the remainder is still determined by input.

A detector that propagates taint only when `return == parameter` will miss this case. It needs to know that `String.concat`, `StringBuilder.append`, `String.format`, or the corresponding concatenation bytecode (depending on Java version/compilation style) preserves dependency.

### 7.2. Influence Through Control Dependence

```java
static String classify(String input) {
    if (input != null && input.startsWith("vip-")) {
        return "priority";
    }
    return "normal";
}
```

The output always belongs to the literal set `{"priority", "normal"}`, yet the user can influence it by changing `input`. Under a model tracking **implicit flow**, the condition's influence label can spread to results assigned or returned in branches governed by that condition.

```mermaid
flowchart TD
    A["input: UNTRUSTED"] --> B{"input startsWith vip-?"}
    B -->|"true"| C["return priority (literal)"]
    B -->|"false"| D["return normal (literal)"]
    C --> E["Output depends on input via branch choice"]
    D --> E
```

In information-flow models, a tool may use a **program-counter taint** (`pc-taint`) label: when entering a branch governed by labeled data, assignments or decisions controlled by that branch can inherit the label's influence.

**Do not assume every Java taint tool does this.** Many engines track only explicit flow because tracking every control dependence adds extra state and false positives, especially when branches select among constant values safe for a sink.

### 7.3. "Influenced" Does Not Automatically Equal "Injection"

```java
static String queryFor(String input) {
    return "admin".equals(input)
            ? "SELECT id FROM admin_view"
            : "SELECT id FROM public_view";
}
```

The input influences which SQL statement **is chosen**, yet both statements are fixed literals. No user-supplied string is interpolated as SQL tokens in this example; thus an **SQL injection by concatenating input into SQL** alert lacks evidence.

However, using `input` to pick `admin_view` can cause an **authorization bug** if the request chooses access privileges itself. Distinguish:

| Question | What should be checked |
| --- | --- |
| **SQL injection?** | Can input alter **SQL syntax** in an unintended way? |
| **Authorization?** | Is the user permitted to select that data source/`admin_view`? |
| **Information flow?** | Does the output/branch depend on the source data? |

A general analyzer may attach an input-derived label to `queryFor`'s return, yet a **context-aware SQL injection rule** should inspect both **possible values** and origin. For confidentiality, outputting literals conditional on a secret can still leak information if the result is observable.

## 8. Data Dependency, Taint Labels, and Sink Policies Are Not the Same Thing

Taint analysis commonly attaches **source labels** to values and propagates them via rules. A simple model:

```text
taint(CONSTANT)   = ∅
taint(source())   = {UNTRUSTED}
taint(copy(x))    = taint(x)
taint(f(x))       ⊇ taint(x) when f can preserve influence from x
taint(combine(a,b)) ⊇ taint(a) ∪ taint(b) when both can influence result
```

This is an **illustrative conservative model**: `⊇` allows retaining additional info. In practice, each `f` needs a summary; some operations remove dependency (e.g., `x - x`), add heap dependencies, or reveal only partial information. Many engines store multiple labels like `HTTP_INPUT`, `SECRET`, `PATH_SEGMENT` instead of a single bit.

### 8.1. A Small Abstract Domain

With one untrusted source:

```text
CLEAN  ⊑  TAINTED

join(CLEAN, CLEAN)     = CLEAN
join(CLEAN, TAINTED)   = TAINTED
join(TAINTED, TAINTED) = TAINTED
```

`CLEAN` here means **no untrusted source observed in this analysis model**, not a universal claim that "the value is safe for every sink." A sound model must be especially careful with unknown calls: it must not mark a result clean if it could depend on a tainted argument.

At a branch merge point:

```java
String output;
if (flag) {
    output = requestValue; // UNTRUSTED
} else {
    output = "fixed";      // CLEAN
}
consume(output);
```

A path-insensitive analysis usually gives `taint(output) = TAINTED` after `join`. This is conservative: there is a branch where `output` carries source data. If `flag` is known with certainty to be `false`, path-sensitive analysis can prune the tainted path at the point of use.

### 8.2. Provenance Differs from Taintedness

A system can retain **provenance** (origin/dependency lineage) even when a sink-specific policy confirms the usage path is **not dangerous**.

Example:

```text
userInput: HTTP_INPUT
normalized = strip(userInput): HTTP_INPUT
preparedStatement.setString(1, normalized): HTTP_INPUT

SQL-injection policy:
    bound value is separate from SQL syntax -> no injection finding here
```

There is no need to say `normalized` turned into "trusted." More accurately, its **usage** satisfies a specific safety property in the JDBC model.

### 8.3. Source, Propagator, Sanitizer, Validator, and Sink

| Role | Description | Examples |
| --- | --- | --- |
| **Source** | Produces a value with untrusted/sensitive origin | `HttpServletRequest.getParameter`, sensitive env var (for confidentiality rules) |
| **Propagator** | Transfers influence to a new value/object | `concat`, `strip`, `StringBuilder.append` |
| **Transformer** | Changes data representation; may be a propagator | URL decode, uppercase, hash, parse |
| **Validator** | Enforces an acceptance condition | `count > 0 && count <= 100` |
| **Sanitizer/encoder** | Protects in a specific interpretation context | HTML text encoding, context-appropriate escaping |
| **Sink** | Place where data is used in a sensitive manner | SQL execution, shell command, HTML output, file path, secret log |

**Do not lump validators/sanitizers into "a function that makes all taint vanish."** Specify the exact properties guaranteed, failure branches, and corresponding sinks.

## 9. Modeling Transformations in IR, Bytecode, and Interprocedural Analysis

Java static analysis may start from the AST or JVM bytecode and build an IR and CFG. Regardless of representation, **dependency edges** must be tracked:

```java
static String makeLabel(String input) {
    String a = input.strip();
    return "[" + a + "]";
}

static void caller(String untrusted) {
    String result = makeLabel(untrusted);
    consume(result);
}
```

At the caller, a **method summary** can state:

```text
METHOD makeLabel(input):
  on normal return:
      result = "[" + strip(input) + "]"
      result may be derived from input
  exceptional path:
      input == null may cause NullPointerException at strip()
  heap writes:
      no direct writes to caller-visible mutable objects in this method
```

That way, the detector does not need to inline the entire body of `makeLabel` at every call site while still knowing **the return depends on the parameter**. Without a summary, a conservative engine may have to retain the possibility that the return is affected by an untrusted argument; an overly optimistic engine treating the result as clean risks missing issues.

### 9.1. Locations Where Flow Passes Through the Heap

```java
final class RequestData {
    String value;

    RequestData(String value) {
        this.value = value;
    }
}

static String throughObject(String input) {
    RequestData data = new RequestData(input);
    return data.value.strip();
}
```

Provenance follows:

```text
input -> constructor argument
      -> data.value (heap field)
      -> field read
      -> strip result
```

If the detector tracks only locals without modeling **field reads/writes**, it can lose the source. Field-insensitive analysis or merging many objects from the same allocation site can cause **false positives** when taint from one instance bleeds into another.

### 9.2. `StringBuilder`, Collections, Arrays, and Streams

Important paths in Java:

```java
static String build(String input) {
    StringBuilder b = new StringBuilder();
    b.append("prefix:");
    b.append(input);
    return b.toString();
}
```

The `append` call has a **side effect on the builder's state**, while `toString` transfers its content to the resulting string. A summary caring only about **`append`'s return value** without tracking **the receiver's state** can miss the input → builder → return path.

Similarly for `List.add`/`get`, arrays, `Map.put`/`get`, `Stream.map`, lambdas, or callbacks: the analyzer needs sufficient information about **aliases, heap, calls, and origin**.

### 9.3. Limits When Analyzing Bytecode

In bytecode, string concatenation can be represented by different instructions or mechanisms depending on the Java/JDK version. A robust detector must model **operation semantics** rather than relying solely on one source form or one fixed instruction sequence.

Sources of reduced coverage include:

- Libraries lacking code/summaries; `native` code or reflection.
- Incomplete call graphs, framework callbacks, dynamic dispatch.
- Coarsely merged heap/aliases; objects mutable through other references.
- Exceptions terminating paths before the sink that the analyzer omits.
- Loops, recursion, path explosion, timeouts, or depth cutoffs.
- Concurrency invalidating sequential thread/read-write assumptions.

**A `0 findings` conclusion applies only within the rules and paths actually analyzed by the tool.**

## 10. Decision Table: When to Keep the Label, When to Bound Risk?

Suppose the source is `HTTP_INPUT`. Rather than asking "was it transformed?", ask in order:

1. **Can the output depend on the input?** If so, examine propagation.
2. **Is the dependency direct through operations, through the heap, or only through control?** Choose the matching analysis kind.
3. **Which possible values does the transformation produce?** Is there a reliable grammar/bound/format?
4. **In what context does the sink interpret the value?** SQL value, SQL syntax, HTML text, shell syntax, filesystem path, authorization, logging?
5. **Is there a check or API separating data from structure?** Is that condition proven on every path to the sink?
6. **Has the model accounted for encode/decode ordering, exceptions, and aliases?**

| Flow | Input-dependent? | Which alert is well-founded? | Why? |
| --- | --- | --- | --- |
| `raw -> copy -> Statement.executeQuery("..."+copy)` | Yes, content-preserving | SQL injection candidate | Input can enter SQL syntax |
| `raw -> strip -> toLowerCase -> SQL concat` | Yes, transformed | SQL injection candidate | Transforms do not separate data from syntax |
| `raw -> PreparedStatement.setString(1, raw)` with fixed SQL | Yes | Do not conclude SQL injection from this taint alone | Value is properly bound at position |
| `raw -> length -> Integer.toString -> SQL concat` | Yes, length only | Not equivalent to arbitrary string injection | Result consists of non-negative decimal digits; still inspect statement structure and usage |
| `raw -> equals -> choose one of two SQL literals` | Yes, via control | Check authorization if used to pick privileged data | Does not inject arbitrary SQL tokens |
| `raw -> URL decode -> file path` | Yes | Path traversal candidate | Decoding can restore path components |
| `secret -> length -> public response` | Yes | Potential information disclosure | Leaks length property, depending on policy |
| `raw -> Integer.parseInt -> check 1..100 -> int argument` | Yes | Insufficient basis to claim broader business safety | Parser/validator constrains domain, does not verify authorization |

**A source label can persist across many transformations while risk must be assessed per sink.** This is the crucial distinction between **general dependency analysis** and **application-semantic vulnerability detection**.

## 11. False Positives, False Negatives, and Alert Evidence

### 11.1. False Negative: Losing Taint After a Transformation

```java
String raw = request.getParameter("name");
String normalized = raw == null ? "" : raw.strip();
String sql = "SELECT * FROM users WHERE name = '" + normalized + "'";
statement.executeQuery(sql);
```

If a detector propagates labels only across direct assignments and treats `strip()` as producing clean values, it can miss the risk on the `executeQuery` line. The fix belongs in **propagation modeling** or method-body analysis, not marking the input clean.

### 11.2. False Positive: Dependent Yet Containing No Arbitrary Syntax

```java
String raw = request.getParameter("n");
int length = raw == null ? 0 : raw.length();
String sql = "SELECT id FROM metrics WHERE length = " + length;
statement.executeQuery(sql);
```

The input determines `length`, yet `length` is a non-negative `int` in this snippet. Converting an integer to a decimal string does not allow input to inject arbitrary SQL strings like `' OR ...`. A rule reporting injection solely because **taint enters `sql` via string addition** may be a false positive for **this injection property**, assuming the SQL structure and API match what is shown.

Still prefer `PreparedStatement` for consistency and maintainability; and a numeric value can still influence queries in unintended business ways. This is **not** proof the whole system is safe.

### 11.3. Implicit Flow and Assurance Levels

```java
String status = secret.equals(guess) ? "match" : "no-match";
return status;
```

None of `secret`'s content is returned verbatim; however, the output can reveal **one bit of information** about `secret == guess`. If the security requirement is **to leak zero influence of `secret` onto the output**, an explicit-flow-only detector is insufficient.

Still, an implicit flow is not always a vulnerability: many applications **intentionally** return verification status under a controlled protocol. Threat model, rate limits, access conditions, and disclosure policy determine actual risk.

### 11.4. Checklist for Investigating a Finding

| Question | Evidence to look for |
| --- | --- |
| **What is the source?** | Request, file, message, database field, secret? Who controls it? |
| **Preserved or transformed?** | Assignment, `concat`, `strip`, decode, parse, hash, comparison? |
| **Where does the flow go?** | Return, field, array, collection, builder, method summary? |
| **Are there control branches?** | Is the source value used in `if`/`switch` deciding the result? |
| **What is the sink?** | SQL syntax/value, shell, HTML context, file path, log, access control? |
| **Is there a safe contract?** | Bind parameter, domain-valid validator, context-appropriate encoder? |
| **Is there a real path to the sink?** | Path condition, guards, exceptions, false branch, solver SAT/UNSAT/UNKNOWN? |
| **Which version produced the result?** | Rule, tool, library model, classpath, skipped paths? |
| **Appropriate action?** | Fix code, add validation/binding, improve model, verify/narrowly suppress? |

**Do not call it a false positive merely because the string was converted into another form.** Conversely, **do not call it a vulnerability merely because an abstract dependency path exists** if input cannot affect dangerous syntax/context at the sink.

## 12. Bringing This Distinction Into the IDE, Build, and CI

In the **IDE**, an alert is valuable when it shows not just `source` and `sink` but also `strip`, `toLowerCase`, `append`, and branches carrying influence onward. Reviewers need to know whether a transformation **preserved taint**, **narrowed the value domain**, or was modeled as a **context-appropriate sanitizer**.

In the **build**, proper source/bytecode, classpath, models, and rules are needed to analyze across helpers and libraries. `mvn verify` and `gradlew check` only trigger configured plugins/tasks; they do not automatically run every taint analysis. When upgrading a detector, check whether **new method summaries** alter source–sink paths.

In **CI**, you should:

1. Track new findings alongside **rule ID, analyzer/model version, and code revision**.
2. Separate **SQL text sinks** from **JDBC bound-value APIs** in policies/models.
3. Maintain regression tests for string/object transformations commonly used in the project.
4. Never disable all propagation to suppress false positives; instead, refine **sink semantics** and **transform summaries**.
5. Clearly report unanalyzed parts, timeouts, and `UNKNOWN`; do not treat them as proofs of safety.
6. Verify both **still-dangerous after transformation** cases and **influenced yet incapable of causing the target injection type** cases.

### 12.1. Small Test Suite to Evaluate an Analyzer

| Test | Flow pattern | Conditional expectation |
| --- | --- | --- |
| Direct | `input -> copy -> SQL concat` | SQL injection rule should detect if input is untrusted |
| Transformed | `input -> strip -> lowercase -> SQL concat` | Must not drop provenance due to transforms |
| Builder | `input -> append -> toString -> SQL concat` | Must track effect on receiver |
| Bound value | `input -> setString` in fixed SQL with `?` | Should not report injection solely because bound value has provenance |
| Numeric | `input.length() -> decimal digits -> SQL concat` | Do not equate with arbitrary SQL strings |
| Implicit | `secret -> condition -> literal output` | Detect when the engine/rule commits to tracking implicit information flow |
| Decode | `input -> URL decode -> file path` | Must inspect the final form interpreted by the sink |
| Heap | `input -> object.field -> get -> sink` | Must not drop flows through fields and aliases |

**Expectations depend on the rule's contract.** A detector claiming only explicit taint analysis may not track the implicit test; record that as a **documented limitation** rather than calling the analyzer wrong against a criterion it never promised.

## 13. Practice Exercises with Answers

### Exercise 1. Value Copy or Transformation?

```java
String a = input;
String b = new String(a);
String c = b.strip();
```

**Question:** Which operations preserve content? At which step can the referenced object differ? Must provenance continue through `strip()`?

**Answer:** `a = input` is an assignment preserving both content and reference; `new String(a)` creates a different `String` object while keeping the same characters, if `a` is non-null. `strip()` can alter content, yet `c` can still depend on the input; under conservative propagation, untrusted origin must be preserved through that step.

### Exercise 2. Transform Then Concatenate SQL

```java
String normalized = requestValue.toLowerCase(Locale.ROOT);
String sql = "SELECT * FROM t WHERE name = '" + normalized + "'";
statement.executeQuery(sql);
```

**Question:** Is `toLowerCase` enough to dismiss the SQL injection alert?

**Answer:** No. Case conversion does not separate data from SQL syntax and is not a sanitizer for this context. `normalized` is still determined by the request and concatenated directly into SQL text. Use `PreparedStatement` with a placeholder at the value position, along with needed business checks.

### Exercise 3. Dependent Without Preserving Content

```java
int count = input.length();
String printed = Integer.toString(count);
```

**Question:** Does `printed` preserve input characters? Does it still depend on input? Can a "tainted" label prove SQL injection in every use of `printed`?

**Answer:** It does not preserve original characters; it only represents **length** in digits. The value still depends on input, yet arbitrary SQL strings cannot be injected from input content through this conversion. An injection rule must inspect actual grammar/sink; a confidentiality rule may still care about length leakage.

### Exercise 4. Control Dependence

```java
static String label(String token) {
    return "vip".equals(token) ? "gold" : "silver";
}
```

**Question:** Are characters of `token` copied into the return? Is the result influenced by `token`? Which flow kind is it?

**Answer:** No copy occurs. The return is one of two literals, yet it is selected by comparing against `token`, giving **implicit/control flow influence**. An explicit-flow-only tool may omit the label; a security detector must decide whether the target is SQL injection, authorization, or information leakage.

### Exercise 5. Numeric Range Validator

```java
static int validated(String input) {
    int value = Integer.parseInt(input);
    if (value < 1 || value > 10) throw new IllegalArgumentException();
    return value;
}
```

**Question:** Along the normal return path, what can be proven? Can it be marked "trusted for all sinks" yet?

**Answer:** `1 <= result <= 10`. This is a checked postcondition; parsing can throw an exception if the string is invalid. The value still originates from input and proves no access rights, so it cannot be converted into a "safe for every sink" label.

### Exercise 6. Decoding After Checking

```java
String checked = encoded;
if (checked.contains("/")) throw new IllegalArgumentException();
String decoded = URLDecoder.decode(checked, StandardCharsets.UTF_8);
Path target = base.resolve(decoded);
```

**Question:** Does checking for no `"/"` before decoding prove the final path contains no separator?

**Answer:** No. The encoded string can contain `%2F`, which URL decoding turns into `/`. Establish the canonical form after transformation, check the target against allowed boundaries, consider symlinks/canonicalization, and do not assume pre-decode guards remain valid post-decode.

### Exercise 7. Taint Through a Mutable Receiver

```java
StringBuilder builder = new StringBuilder();
builder.append(userInput);
String result = builder.toString();
```

**Question:** If the analyzer only tracks `append`'s return without tracking heap/receiver, what can happen?

**Answer:** It may lose the link between `userInput` and `builder`'s internal state, treating `result` as clean; that risks a **false negative** when `result` reaches a sink. Summaries/heap effects are needed for `append` and `toString`.

### Exercise 8. Classifying Two Security Goals

```java
boolean correct = secret.equals(candidate);
return correct ? "yes" : "no";
```

**Question:** Why can the return be relevant to confidentiality even though it does not contain `secret`?

**Answer:** It reveals one bit of the relation "whether `candidate` equals `secret`." That is control/Boolean influence, not string copying. Risk depends on threat model, rate-limiting controls, access controls, and verification contracts. Do not equate every Boolean return with a vulnerability.

### Exercise 9. Verifying a False Positive

A scanner flags taint on `sql` below:

```java
String sql = "SELECT id FROM t WHERE label = ?";
try (PreparedStatement ps = conn.prepareStatement(sql)) {
    ps.setString(1, untrusted);
    ps.executeQuery();
}
```

**Question:** If the finding says "user input is concatenated into SQL syntax," is that explanation correct?

**Answer:** No. Input is passed as a **bound value** of `PreparedStatement`, while the SQL string is a fixed literal with a placeholder. An injection finding claiming "concatenated into SQL text" lacks evidence; inspect the sink model. Of course, external values can still cause business logic issues or unauthorized data access if authorization is missing.

### Exercise 10. Same Dependency, Different Sinks

A value `length = secret.length()` is:

1. Used as a numeric parameter in an SQL query via `PreparedStatement.setInt`.
2. Written to a public response for an unprivileged user.

**Question:** Do both have the same security meaning?

**Answer:** No. Case 1 typically does not allow value-syntax SQL injection when properly bound, though it can affect query logic. Case 2 can leak **secret length** depending on security policy and access controls. A single "tainted" label system is insufficient to conclude both sinks carry the same risk.

## 14. Pitfalls to Avoid

| Misconception | Correct understanding |
| --- | --- |
| "The variable ran `strip()` so it no longer has user data." | The string can still depend on the source; strip is not an SQL sanitizer. |
| "Whenever output differs from input, taint is gone." | Taint can propagate across transforms, heaps, and calls. |
| "A request-dependent value always causes injection." | Must check whether it can alter syntax/sink context. |
| "Using a hash proves the input is trusted." | Hashing does not authenticate origin/authorization; info influence may remain. |
| "If it only returns true/false, nothing leaks." | Even one bit can disclose information, depending on threat model. |
| "Taint analyzers necessarily track every `if` branch." | Many tools track only explicit flow; read rule scope. |
| "An HTML sanitizer is also safe for SQL." | Sanitizers/encoders must match context and sink policy. |
| "No warnings means every transformation is safe." | Must verify models, sources/sinks, coverage, timeouts, and unknown states. |

## 15. Summary

1. **Value-preserving flow** preserves input content, such as assignments and unmodified parameter passing.
2. **Transformed flow** does not necessarily preserve characters/objects, yet results can still depend on input; e.g., `strip`, lowercase, concatenation, length, parse, hash, encode/decode.
3. **Control-dependent influence** occurs when a source decides a branch or which literal value is chosen; not every taint engine tracks this form.
4. **Dependency/provenance** and **sink exploitability** are separate questions. An HTTP-input-dependent value can be safe as a JDBC bound value without becoming "trusted for all contexts."
5. **Validation**, **contextual encoding/sanitization**, and **parameterization** serve distinct functions; never treat every transformation as a sanitizer.
6. For accurate detection, analyzers must model **transformations, calls, heaps, aliases, control paths, exceptions, and API semantics**.
7. **False negatives** often stem from dropping taint at unknown transformations/calls; **false positives** can stem from lumping all forms of influence into one risk category.
8. When reading alerts, construct **source → transformation/control edges → sink → sink policy**, then decide whether to fix code, refine models, or suppress.

**Conclusion:** Untrusted-data analysis does not merely ask "is the original string intact?"—it asks **"what can the input source influence, by what mechanism, and is that influence dangerous in the usage context?"** Distinguishing value-preserving flow, transformed influence propagation, and control-dependent influence is foundational to understanding Java taint analysis, recognizing trustworthy alerts, and avoiding both missed bugs and spurious warnings when integrating static analysis into the IDE, build, and CI.
