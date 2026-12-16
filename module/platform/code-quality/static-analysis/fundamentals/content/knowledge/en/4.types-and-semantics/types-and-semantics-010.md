# Why Name-Based or Regular-Expression Checks May Not Be Enough

In Java static analysis, there is a very tempting shortcut because of its simplicity: searching for function names, variable names, or character strings using `grep` or regular expressions (**regex**). For example, finding every line containing `==`, `password`, `executeQuery`, or `close()`, then treating matching lines as issues. This approach helps for quick searches, yet typically **does not provide enough evidence to conclude a program has a bug**.

The reason is that source code has multiple layers of meaning. Plain text shows only written characters; **syntax** shows what structures those characters form; **types and semantics** tell which objects, methods, values, and behaviors expressions refer to; **control and data flow** show what can happen across execution paths.

Within the **Types and Semantics** chapter, this lesson explains why source and bytecode static analyzers must go beyond string matching, while pointing out where regex remains a sensible choice. This builds the foundation for reading Java warnings, recognizing *false positives/false negatives*, and choosing suitable tools for IDEs, builds, and CI.

## 1. Four Levels of Observing a Program

To evaluate a rule, ask: **What is the minimum evidence needed to reach an accurate conclusion?**

| Observation level | What does the tool know? | Example questions answerable | What remains uncertain? |
| --- | --- | --- | --- |
| **Text / names** | Character strings, tokens, or regex patterns | Does the word `password` or `==` appear? | Is it inside a comment, string literal, or expression? |
| **Syntax (AST)** | Statement structure, expressions, operators, and positions | Is there an `==` comparison between two expressions? | What types do the expressions have; does comparison match intent? |
| **Types, identifiers, API contracts** | Referenced symbols, operand types, selected overload | Does `remove(1)` call the index or object overload? | Can values be `null` or mutated along some branch? |
| **Execution-flow semantics** | Feasible branches, assignments, reaching values, interprocedural calls | Can HTTP data reach an SQL command; can a resource remain unclosed? | Does not always fully model reflection, native code, or out-of-process state |

Overview diagram:

```mermaid
flowchart TD
    A["Java code / bytecode"] --> B["Recognize tokens / text patterns"]
    A --> C["Parse syntax / AST"]
    C --> D["Resolve names and types"]
    D --> E["CFG, dataflow, contract models"]
    E --> F["Evaluate bug conditions / warnings"]
    B --> G["Search hits / heuristics"]
```

This diagram illustrates **increasing information requirements**, not a mandatory pipeline for every tool. Naming-convention rules may stop at tokens or AST; rules needing data tracking must go deeper. Heuristic search results remain useful, yet must be clearly distinguished from proven defect evidence.

## 2. Identical Names Do Not Mean Identical Meaning

### 2.1. One Variable Name Can Refer to Different Entities

```java
class Counter {
    private int size = 5;

    void increase(int size) {
        this.size += size;
    }
}
```

Text contains several occurrences of `size`, yet `this.size` is an **object field** while unqualified `size` is `increase`'s **parameter**. After calling `increase(3)`, the field increases from `5` to `8`. A check that only counts or renames every token `size` cannot tell those two occurrences belong to different symbols.

**Name resolution** must inspect **scope**, declarations, member accesses, and sometimes imports. An accurate analyzer must know which declaration each name usage points to.

The same problem appears with method names across classes:

```java
class Cache {
    void clear() {
        // Clear cache data.
    }
}

class Form {
    void clear() {
        // Clear form input data.
    }
}
```

Both share the name `clear`, yet they share neither the same contract nor the same risk. A rule searching for `clear` can gather candidates; to know whether critical data is wiped, the tool must resolve the **receiver object**, **target method**, and **usage context**.

### 2.2. Overloading Can Completely Change Behavior

Java example with `List<Integer>`:

```java
import java.util.ArrayList;
import java.util.List;

class RemoveExample {
    static void demo() {
        List<Integer> values = new ArrayList<>(List.of(10, 20, 30));

        values.remove(1);                  // remove(int index): removes element 20.
        values.remove(Integer.valueOf(1)); // remove(Object): searches for and removes value 1.
    }
}
```

Both calls share the name `remove`, yet the first passes an `int` argument, selecting `remove(int index)`; the second passes an `Integer`, selecting `remove(Object o)`. After the first call, the list is `[10, 30]`; the second does not find `1`, so it removes nothing further.

A regex looking for `remove(` or even `remove(1)` helps locate candidates, yet **cannot replace overload resolution** based on static types, boxing/unboxing, and Java method-selection rules.

### 2.3. A Method Name Resembling a Sensitive API Is Not Enough to Flag a Vulnerability

```java
class ReportPrinter {
    void execute(String reportName) {
        System.out.println("Generating: " + reportName);
    }
}
```

A rule matching `execute` or `exec` could fire a dangerous command-execution alert. Here, `ReportPrinter.execute` merely logs to console; **a name does not create OS command-execution behavior**.

Detecting command execution requires resolving the exact target API, such as `ProcessBuilder.start()` or an equivalent process-spawning API, then inspecting data and argument construction. For virtual method calls, there is also **dynamic dispatch**: declared types and actual runtime objects can alter call targets. Reasoning across class hierarchies and possible call targets is part of semantic static analysis.

## 3. Why Regex Does Not Fully Understand Java Syntax

Regex excels at finding **local, rigidly shaped** text patterns. Java, however, has nested constructs, escape sequences, comments, text blocks, generics, annotations, lambdas, multiline expressions, and equivalent ways to write logic. Regex operating on lines or raw strings easily confuses executable code with descriptive text.

### 3.1. Pattern Matches Inside Comments and String Literals

```java
class Notes {
    // TODO: review Runtime.getRuntime().exec(userInput)
    String guide = "Example: close() should run after read()";

    void close() {
        System.out.println("A harmless application method");
    }
}
```

Searching `exec(` can match an example inside a comment; searching `close()` can match a literal's contents or an application method declaration. Neither proves an OS command actually executed or a Java resource was closed.

A lexer can separate comments/literals from program tokens. A parser goes further to know whether `close()` is a **declaration**, a **call**, or **text inside a literal**.

### 3.2. Nested Structures, Line Breaks, and Alternative Syntax

```java
String result = compute(
    normalize(input),
    fallback("N/A", otherValue)
);
```

A simple regex `compute\([^)]*\)` stops at the first `)` after `input` and fails to capture full arguments. This is a general limitation when trying to match **arbitrarily nested parentheses** with standard regex patterns. Engines with specialized extensions may handle some nesting, yet still provide no types, name scoping, or Java semantics.

Even when matching exact syntactic shapes, equivalent idioms easily evade patterns:

```java
String a = user == null ? "unknown" : user.trim();

String b;
if (user == null) {
    b = "unknown";
} else {
    b = user.trim();
}
```

Both normalize `null` to `"unknown"` in this illustration, yet the ternary expression and `if/else` block look very different textually. An AST/CFG analyzer handles both through equivalent control-flow transformations or rules.

### 3.3. Keyword Matches Are Not Verification

```java
String message = "Your password has been changed";
logger.info(message);
```

Containing the word `password` does not prove a secret is logged: this merely builds a status message. Conversely:

```java
String token = loadAccessToken();
logger.info("value={}", token);
```

If `loadAccessToken()` returns confidential data, logging may leak secrets even though the word `password` never appears. Detecting the second case requires understanding **sensitive data sources**, where data flows, and logging API contracts; relying on variable names alone easily misses it.

> **Important boundary:** These examples do not claim name-based alerts are worthless. They show that names/patterns are usually **signals to inspect**, whereas confirming truth or falsity requires context aligned with the check's goal.

## 4. Types Determine How the Same Operator Is Interpreted

Compare two comparisons using the exact characters `==`:

```java
enum OrderStatus {
    NEW, PAID
}

class ComparisonExample {
    static boolean sameStatus(OrderStatus left, OrderStatus right) {
        return left == right; // Enum comparison: idiomatic and semantically right.
    }

    static boolean sameText(String left, String right) {
        return left == right; // Compares String identity, not content.
    }
}
```

`OrderStatus` is an enum; comparing with `==` properly checks enum constant values. For `String`, if the business goal is **content equality**, `==` can fail when two strings have identical characters in two distinct objects. For example:

```java
String first = new String("PAID");
String second = "PAID";

System.out.println(first == second);      // false
System.out.println(first.equals(second)); // true
```

To handle `null` safely when comparing content against a constant, `"PAID".equals(value)` works. If both variables can be `null` and content equality is needed, `Objects.equals(left, right)` is an option.

A regex rule like "flag every `==`" produces false positives on enums, `int`s, and intentional object-identity checks. A better rule must know **operand types** and sometimes the **business contract**. The same operator carries different meaning depending on data types.

### Generics and What Is Actually Checked

```java
List<String> names = new ArrayList<>();
names.add("Ada");
String firstName = names.get(0);
```

In source code, generic types let the compiler reject `names.add(42)`. In JVM bytecode, much generic info is lowered via **type erasure**, while generic signature metadata may be stored in the class file. Therefore, an analyzer reading only raw bytecode instructions without generic metadata can miss constraints visible in source.

Similarly, **boxing/unboxing**, casts, overloading, inheritance, and interfaces make checking Java solely by written names or operators unreliable. Analyzers must resolve symbols and possible types at each site.

## 5. AST Alone Is Not Enough When Bugs Depend on Control Flow

An AST knows the `if` statement structure and `.length()` call, yet detecting null bugs usually requires path reasoning too.

```java
static int length(String text) {
    if (text == null) {
        System.out.println("missing");
    }
    return text.length();
}
```

Finding `.length()` is insufficient: you must check whether a path preserves `text == null` up to the call. The control-flow graph (**CFG**) shows the `null` branch still falls through to `return`:

```mermaid
flowchart TD
    A["Receive text"] --> B{"text == null?"}
    B -->|True| C["Log message"]
    B -->|False| D["Call text.length()"]
    C --> D
    D --> E["Possible NPE"]
```

It can be fixed if the contract treats `null` as empty data:

```java
static int length(String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
```

### 5.1. Even With a Null Check, Code Can Still Be Unsafe

A case that breaks rules checking only for the **presence** of `if (value != null)`:

```java
static int lengthAfterReload(String value, boolean reload) {
    if (value == null) {
        return 0;
    }

    if (reload) {
        value = null;
    }

    return value.length(); // NPE when reload == true.
}
```

A regex checking for `value == null` before `.length()` might mark it "checked" and miss the bug. Dataflow analysis must track **variable state at every program point**, including reassignments after guards. That is the difference between scanning keyword checklists and understanding which values can reach a use site.

### 5.2. Short-Circuit Branches Change Safety

```java
static boolean hasValue(String value) {
    return value != null && !value.isEmpty();
}
```

In Java, the right-hand side of `&&` runs only when the left-hand side is true. When `value.isEmpty()` runs, `value` is already verified non-null on that path. A regex pattern matching `value.isEmpty()` and reporting an NPE would be a **false positive**. To conclude accurately, the analyzer must preserve short-circuit evaluation semantics and refine nullability along CFG edges.

### 5.3. Exceptional Paths Are Execution Paths Too

```java
static String readFirstLine(Path path) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);
    String line = reader.readLine();
    reader.close();
    return line;
}
```

`close()` appears after opening the resource, yet `readLine()` can throw `IOException`, skipping `close()`. A rule saying "seeing the word `close` means safe" is inadequate. Resource analysis needs API contracts, ownership, and **exception edges**; a generally appropriate fix is:

```java
static String readFirstLine(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

`try-with-resources` guarantees calling `close()` structurally, even when an exception occurs after successful opening. That does not mean closing itself can never throw an exception.

## 6. From Variable Names to Data Flow: SQL Injection Example

In security, two nearly identical code snippets can carry vastly different risks. Regex rules scanning for `SELECT`, `executeQuery`, or `+` cannot distinguish **input values** from **SQL statement structure**.

The example below assumes Jakarta Servlet and the necessary imports from `jakarta.servlet.http` and `java.sql`.

```java
static void findUser(HttpServletRequest request, Connection connection)
        throws SQLException {
    String name = request.getParameter("name");
    String sql = makeQuery(name);

    try (Statement statement = connection.createStatement();
         ResultSet rows = statement.executeQuery(sql)) {
        while (rows.next()) {
            System.out.println(rows.getLong("id"));
        }
    }
}

static String makeQuery(String name) {
    return "SELECT id FROM users WHERE name = '" + name + "'";
}
```

Here, confirming the dangerous path requires understanding:

1. `request.getParameter("name")` is an external data **source**.
2. That value passes through `makeQuery`'s parameter `name`.
3. `makeQuery` concatenates the data into SQL text and returns the string.
4. The final string enters the sensitive **sink** `Statement.executeQuery`.

```mermaid
flowchart LR
    A["HTTP request: source"] --> B["Variable name"]
    B --> C["makeQuery(name)"]
    C --> D["SQL string concatenation"]
    D --> E["Statement.executeQuery: sink"]
```

An **interprocedural taint analysis** tool can detect this if given appropriate API models and dataflow tracking. A regex matching `name` or `executeQuery` cannot link the intermediate steps. Nor can you assume an arbitrary function named `sanitizeName` eliminates every risk; effectiveness depends on **what the function actually does, the sink type, and data context**.

For SQL filter values, the standard solution is parameterization:

```java
static void findUser(HttpServletRequest request, Connection connection)
        throws SQLException {
    String name = request.getParameter("name");
    String sql = "SELECT id FROM users WHERE name = ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, name);
        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

`PreparedStatement` separates **parameter values** from SQL structure. For dynamic table or column names, standard `?` placeholders cannot replace SQL identifiers; pick identifiers from an allowlist instead. To judge accurately, tools must distinguish `Statement.executeQuery(String)` from parameterized `PreparedStatement` usage rather than flagging every `executeQuery` occurrence.

A purely syntax-shaped scanner can still flag suspicious string concatenation, which is helpful as a **preliminary signal**. Yet reliable alerts tracing HTTP data to SQL normally require call resolution and multi-step value tracking.

## 7. API Names and Annotations Are Contracts, Not Absolute Proof

Type and contract information capture facts invisible from variable names. For example:

```java
static String valueOf(Map<String, String> values, String key) {
    return values.get(key);
}

static int readLength(Map<String, String> values, String key) {
    return valueOf(values, key).length();
}
```

By `Map.get`'s contract, the result can be `null` if the key is absent (or if the map permits null values). The NPE warning in `readLength` stems from the **API return contract** and **value propagation through `valueOf`**, even though neither method contains `nullable`, `unsafe`, or `null` in its name.

If a project uses a nullability-aware checker, it can interpret type signatures like `@Nullable String` or `@NonNull String` according to that checker's conventions. Yet writing `@NonNull` in code **does not automatically prove** every path obeys the contract; you need the matching checker and sound models.

With reflection or dynamic libraries, name/method resolution grows even harder:

```java
Method method = target.getClass().getMethod(methodName);
method.invoke(target);
```

`methodName` may be constructed at runtime. A static analyzer unsure of its value cannot pinpoint which method runs. Overly narrow analysis **misses bugs**; overly conservative analysis covering many possible targets **increases false warnings**.

In bytecode, dynamic dispatch, `invokedynamic`, generic type erasure, metadata, and dynamically loaded classes also cap how much semantics an analyzer can know. Moving from regex to AST/types/CFG boosts confidence, yet **does not turn static analysis into a perfect proof for every program**.

## 8. False Positives and False Negatives from Missing Semantics

| Naive rule | False positive example | False negative example | Missing information needed |
| --- | --- | --- | --- |
| "Any `==` is wrong" | Comparing two enum values or `int`s | Wrong `String` comparison hidden inside a helper | Operand types, comparison intent |
| "Contains `password` means secret leak" | Logging status message `"password updated"` | Logging secret token named `value` | Secret source, data flow, logging sink |
| "Has `close()` means resource closed" | Application class `close()` unrelated to resources | Exiting via exception before closing | Resource type, ownership, exception paths |
| "Null check before call means safe" | Misreading cases where variable is reassigned | Missing null passed via another helper/field | CFG, value state, aliases, API contracts |
| "Every `executeQuery` is injection" | Constant queries or parameterized `PreparedStatement` | Malicious SQL built across multiple methods | API resolution, source/sink, interprocedural dataflow |

**False positive:** the tool warns about a bug that cannot occur under conditions the program actually guarantees. **False negative:** a real bug exists that the tool fails to detect. Semantics-blind analysis produces both. Above all, **no warnings does not mean a program is proven safe**.

When reviewing a warning, proceed in order:

1. **Read what the rule assumes.** Does it match names/tokens, AST patterns, specific APIs, or data flow?
2. **Confirm symbols and types.** Which overload does the method name resolve to? Are operands primitives, enums, `String`, or other objects?
3. **Inspect execution paths.** Do short-circuit branches, reassignments, exceptions, or heap state alter the conclusion?
4. **Verify contracts and data sources.** Do input constraints, sensitive data, and target APIs match the tool's model?
5. **Fix real risks**, then re-run tests and analysis. If genuinely a false positive, document concrete evidence before applying narrowly scoped suppression.

## 9. When Is Regex Still the Right Tool?

You do not need a parser or dataflow engine for everything. Regex or name searches are often **the right tool for text-oriented goals**:

- Finding occurrences of a deprecated API name to prepare a migration, followed by manual review.
- Checking simple naming patterns in known-context text, such as file naming conventions or a stable config format.
- Quickly scanning for `TODO`, `FIXME`, error codes, or markers needing investigation.
- Generating a candidate list for a subsequent AST/type analysis pass.

Regex is poorly suited when the task requires **verifying Java behavior**: which overload arguments select, on which path a value can be null, whether untrusted data reaches a sink, or whether an exception path leaks a resource.

A practical strategy is **coarse filter then deep check**: text search narrows candidates, while syntactic and semantic analysis decides whether to warn. This works only if the coarse filter **never discards** code patterns the rule must catch. For example, filtering strictly on variable name `password` will always miss a secret named `token`, no matter how sophisticated the downstream analyzer is.

### Choosing Java Tools by Need

| Need | Information typically required | Suitable tool direction |
| --- | --- | --- |
| Formatting, certain naming conventions | Tokens, AST, or file structure | Regex/search, Checkstyle, and syntactic rules |
| Expression- and type-based bug patterns | AST + types + symbols | Compiler checks, PMD, Error Prone, or specialized rules per version/config |
| Path-dependent bugs across assignments/branches | CFG + dataflow, abstract state | Analyzers with dataflow engines, bytecode analysis, or matching checkers |
| Nullability, ownership, and API contracts | Types, annotations, calls, library models | Checker Framework, NullAway, or contract-checking tools |
| Interprocedural security risks | Sources, propagation, sinks, call graph, API models | Tools with interprocedural taint analysis configured for your stack |

Tool names are **examples of approaches**, not a guarantee every version supports every capability listed in that row. For any specific rule, check documentation, required inputs (source/bytecode/classpath), framework models, and integration support.

In **IDEs**, AST/type rules give fast feedback; broader analyses may run on demand. In **builds/CI**, running `mvn verify` or `gradlew check` triggers only the plugins/tasks wired into the pipeline. A good quality policy separates reliable high-severity findings from review-only heuristics, avoiding merge blockers backed solely by brittle regex matches.

## 10. Exercises on Identifying Missing Semantics

### Exercise 1: Same Characters, Different Types

```java
static boolean equal(int x, int y) {
    return x == y;
}

static boolean equal(String x, String y) {
    return x == y;
}
```

**Question:** Should both be changed because both use `==`?

**Answer:** No. Comparing `int` with `==` compares values. Comparing two `String`s with `==` checks reference identity; if content comparison is required, use `Objects.equals(x, y)` or `x.equals(y)` when `x` is guaranteed non-null. Both types and business intent are needed.

### Exercise 2: Is the Name `remove` Enough?

```java
List<Integer> ids = new ArrayList<>(List.of(4, 8, 12));
ids.remove(1);
```

**Question:** Does this remove the integer value `1`, the element at index `1`, or nothing? Can regex distinguish overloads?

**Answer:** It selects `remove(int)`, removing the element at index `1`, which is `8`. Determining this reliably requires receiver and argument types, not just the text `remove(1)`.

### Exercise 3: Is a Null Check Enough?

```java
static int measure(String value, boolean reset) {
    if (value == null) {
        return -1;
    }
    if (reset) {
        value = null;
    }
    return value.length();
}
```

**Question:** What case does a rule miss if it sees `if (value == null)` and assumes `.length()` is safe?

**Answer:** When `reset == true`, the variable is reassigned to null after the initial check, and the last line throws an NPE. Detecting this requires tracking data flow, assignments, and CFG branches.

### Exercise 4: Name-Only SQL Warning

```java
String sql = "SELECT id FROM users WHERE id = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, id);
    try (ResultSet rs = ps.executeQuery()) {
        // Read results.
    }
}
```

**Question:** If a rule sees `executeQuery` and concludes SQL injection, what should you check before accepting the warning?

**Answer:** Identify which overload/API is called, whether SQL structure is fixed, whether external data is bound as parameters or concatenated into SQL, and whether a source → sink path exists. The example uses `PreparedStatement` with a placeholder to bind the value, so **there is no SQL injection evidence solely from the name `executeQuery`**.

### Exercise 5: Identify Minimum Analysis Level

Classify these requirements: (a) find `TODO`s; (b) find incorrect `String` content comparisons; (c) find stream leaks if `read()` throws; (d) find user data concatenated into SQL across three methods.

**Answer:** (a) text or token search suffices to build a list; (b) needs at least AST and types, plus verifying intent; (c) needs a CFG with exception edges and a resource model; (d) needs interprocedural dataflow analysis with API source/sink models.

## 11. Takeaways

1. **Names and regex match text patterns only.** They do not distinguish comments, literals, overloads, receivers, or runtime behavior.
2. **AST provides structure; types and symbols provide semantic identity.** The same `==` or `remove` can be right or wrong depending on types.
3. **CFGs and dataflow provide path-specific evidence.** A single null check or `close()` somewhere does not guarantee safety on every path.
4. **Interprocedural analysis needs API contracts and models.** Data can flow across several methods before hitting a security sink; variable names cannot substitute for value-flow paths.
5. **The deeper the semantics, the more cost and limits matter.** Reflection, external libraries, and hard-to-model paths can still cause false positives or false negatives.
6. **Regex remains valuable for searching and candidate filtering.** State clearly whether a hit is merely an investigation signal or evidenced bug proof.

**Conclusion:** Trustworthy static analysis does not stop at "does this text appear in code?"—it answers "**which operation executes, on values of what type, along which paths, and under which API contracts?**". Understanding that difference helps choose appropriate rules, read warnings with calibrated confidence, and deploy Java checks in IDEs, builds, and CI without turning every string match into an assumed defect.
