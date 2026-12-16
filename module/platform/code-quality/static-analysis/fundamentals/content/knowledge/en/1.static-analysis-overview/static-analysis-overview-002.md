# The Role of Static Analysis in Bug Detection, Contract Checking, and Code Quality Maintenance

*Static analysis* inspects source code, syntax trees, or bytecode without running the program on real inputs. In a Java project, it helps teams catch potentially faulty paths early, verify assumptions across code boundaries, and enforce consistent quality rules over many changes.

Its three main roles are closely related but not identical:

1. **Bug detection:** finding code patterns or execution paths likely to cause errors, such as `null` dereferences, unclosed resources, or passing user input into SQL statements.
2. **Contract checking:** verifying API usage against declared or inferred conditions, such as non-`null` parameters, valid value ranges, and resource-closing obligations.
3. **Quality maintenance:** embedding correctness, security, and maintainability rules into IDEs, code reviews, and CI to curb technical debt growth.

> **Scope:** This lesson focuses on the *role* of static analysis in the Java development workflow. Concepts of control flow, data flow, and abstract interpretation are introduced as needed to understand why tools emit warnings; it is not assumed that every tool can prove every program property.

## 1. What Does Static Analysis Observe?

Consider a Java method:

```java
static int countCharacters(String input) {
    if (input == null) {
        System.out.println("No data yet");
    }
    return input.trim().length();
}
```

The code compiles, but when `input == null`, execution still reaches `input.trim()` and throws `NullPointerException`. A tool with *control flow* and null-state analysis can flag the issue without writing a test with `null` input.

To go from code to a warning, an analyzer typically uses one or more forms of information:

| Information | Question the Tool Tries to Answer | Example |
| --- | --- | --- |
| Syntax and structure (AST) | Does the code violate rules or suspicious patterns? | Redundant conditional expression, empty `catch` block. |
| Control flow (CFG) | Which lines can be reached from which branches? | Method call still runs after a branch detecting `null`. |
| Data flow | Where is a value assigned, transformed, and used? | Request data reaching a SQL statement. |
| Types, annotations, and contracts | Does the value satisfy constraints at the use site? | Passing a potentially `null` value to a required non-null parameter. |
| Bytecode and dependencies | What behavior or API calls appear after compilation? | Analyzing `.class` files and library calls. |

**Distinguishing three levels of checking:** the Java compiler rejects many type or syntax errors; additional static checks can uncover dangerous situations the compiler accepts; dynamic tests execute code on concrete cases to verify behavior. All three support each other and do not completely replace one another.

Common Java tools include Checkstyle (code conventions), PMD (rules and maintainability issues), SpotBugs (bug patterns on bytecode), Error Prone (extra checks at compile time), Checker Framework or NullAway (checking certain type/null contracts), and platforms like SonarQube (aggregating issues and quality policies). **Actual detection capabilities depend on version, rule sets, and configuration**; naming a tool does not guarantee that every warning illustrated in this lesson will appear automatically.

## 2. Detecting Bugs Before They Manifest at Runtime

### 2.1. Execution-Path-Dependent Bugs

In the `countCharacters` example, the tool must consider at least two paths:

```text
input == null ?
    Yes -> log -> input.trim() -> error
    No ---------> input.trim() -> safe provided input is non-null
```

There are two fixes depending on the API contract. If `null` is invalid input, reject it explicitly:

```java
static int countCharacters(String input) {
    Objects.requireNonNull(input, "input");
    return input.trim().length();
}
```

If `null` means "no data yet", handle it and **exit that path**:

```java
static int countCharacters(String input) {
    if (input == null) {
        return 0;
    }
    return input.trim().length();
}
```

`Objects.requireNonNull` performs a check at **runtime**; many analyzers also understand that after it succeeds, `input` is no longer null. Choosing the fix must be based on business requirements, not merely to silence a warning.

### 2.2. Resource Lifecycle Bugs

```java
static String readFirstLine(Path path) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);
    return reader.readLine();
}
```

`reader` needs to be closed whether reading succeeds or throws an exception. A resource-tracking analyzer can warn that an opened resource is not released on every path.

```java
static String readFirstLine(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

`try-with-resources` expresses the closing obligation explicitly and still handles exceptions. The same reasoning applies to streams, connections, statements, and resources with clear ownership; exact rules on who is allowed to close still follow the API contract.

### 2.3. Data-Flow Security Bugs

```java
String email = request.getParameter("email");
String sql = "SELECT id FROM users WHERE email = '" + email + "'";
Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(sql);
```

`email` comes from an untrusted *source*, is concatenated into the query, and reaches an execution *sink*. Data-flow analysis that tracks untrusted data (*taint analysis*) can detect SQL injection risks if it understands the APIs and value propagation involved.

```java
String email = request.getParameter("email");
String sql = "SELECT id FROM users WHERE email = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, email);
    try (ResultSet result = statement.executeQuery()) {
        // Process result rows here.
    }
}
```

Parameterization separates input values from SQL structure. Manually adding quotes, replacing characters, or only validating input with regular expressions is not a general replacement for prepared statements. When dynamically composing **column/table names**, ordinary SQL placeholders do not apply to identifiers: you must select from an allowlist of permitted identifiers.

### 2.4. Commonly Searched Defect Categories

| Issue Category | Typical Examples | Limitations to Remember |
| --- | --- | --- |
| Null and API | Calling a method on a nullable value; calling `Optional.get()` when empty. | Requires information about value state and contracts. |
| Control flow | Unreachable branch, always-true/false condition, missing exit branch. | Precision drops with reflection, dynamic calls, or external system assumptions. |
| Resources | Unclosed stream/connection; closing the wrong owned object. | Tool must know which APIs allocate and who is responsible for closing. |
| Security | SQL injection, untrusted data reaching sensitive sinks. | Not every rule scanner performs taint analysis. |
| Concurrency | Inconsistent lock patterns, dangerous shared mutable state. | Many bugs depend on scheduling and cannot be concluded from syntax patterns alone. |
| Maintainability | Duplicate code, complex conditions, inconsistent naming rules. | These may be long-term risks, not necessarily meaning the program is currently broken. |

## 3. Checking Contracts Between Components

A *software contract* describes the conditions a component requires and what it promises to provide. In Java, contracts can live in types, method signatures, annotations, API documentation, runtime checks, or analyzer configuration rules.

| Contract Element | Meaning | Example in an Ordering App |
| --- | --- | --- |
| *Precondition* | Condition the caller must guarantee before calling. | `price >= 0`, `percent` in range `0..100`. |
| *Postcondition* | Condition that must hold when the method completes normally. | Discounted amount is non-negative and no greater than original price. |
| *Invariant* | Condition that must always hold at specified points. | Remaining inventory quantity is non-negative. |
| Nullability contract | Which values may be null, which results are always non-null. | `customerId` must have a value. |
| Resource contract | Which component creates, owns, transfers, or closes a resource. | The party opening `InputStream` is responsible for closing per API docs. |

For example, a method expressing preconditions and providing a postcondition verifiable by reasoning:

```java
static int discountedPrice(int price, int percent) {
    if (price < 0) {
        throw new IllegalArgumentException("price must be non-negative");
    }
    if (percent < 0 || percent > 100) {
        throw new IllegalArgumentException("percent must be in 0..100");
    }

    int discount = (int) ((long) price * percent / 100);
    return price - discount;
}
```

For valid inputs, `0 <= discount <= price`, so the result lies in `0..price`. Casting `price` to `long` before multiplication prevents overflow in the intermediate `int` expression. The `if` checks here **execute at runtime**; a sufficiently capable tool can infer part of the value range, but typical scanners do not automatically prove the entire postcondition.

### At Which Stage Are Contracts Checked?

- **At compile time:** Java's type system catches errors such as passing a `String` where an `int` is expected; `@Override` also lets the compiler verify that a method actually overrides.
- **During extended static analysis:** specialized tools can use `@NonNull`, `@Nullable`, or equivalent annotations to detect contract-violating assignments or calls. Compatible checking mechanisms must be installed and enabled; adding annotations alone is not enough.
- **At runtime:** `Objects.requireNonNull`, `if (...) throw ...`, or properly activated Bean Validation constraints actually check values at runtime. Annotations like `@NotNull` in Bean Validation do not automatically turn into static proofs.
- **Via tests:** unit tests, integration tests, and property-based tests verify behavior on generated/selected data. Tests remain essential to confirm business specifications and real interactions.

Illustrative example of a nullability contract violation:

```java
// Example assumes the project configured a checker understanding @NonNull/@Nullable.
@NonNull String displayName(@Nullable String rawName) {
    return rawName.trim(); // Possible violation: rawName is allowed to be null.
}
```

A suitable nullability checker may require handling `rawName == null` before calling `trim()`. This differs from the plain Java compiler, which does not interpret all nullability annotations. When a library does not supply accurate contracts, teams need to add stubs, annotations, or appropriate local checks rather than assuming the tool knows all business semantics.

## 4. Maintaining Code Quality During Development

The biggest benefit of static analysis emerges when the same rule set is applied continuously: developers see issues close to when they write code, reviewers focus on design and business logic, and CI blocks new changes that violate agreed policies.

| Integration Point | Value Delivered | Appropriate Practice |
| --- | --- | --- |
| IDE or compiler | Early feedback right where code is edited. | Surface relevant warnings; prioritize fixing root causes. |
| Pull request | Catches issues within an easily reviewable change scope. | Run the same standard configuration, focusing on new issues. |
| CI | Enforces rules consistently across the team. | Fail builds on high-confidence, high-impact bug categories per policy. |
| Long-term tracking | Shows trends in backlog warnings and technical debt. | Assign owners, document exception rationales, reduce backlog on schedule. |

A Java pipeline typically has the following feedback loop:

```mermaid
flowchart LR
    A[Write code in IDE] --> B[Compile and static analysis]
    B --> C[Pull request and code review]
    C --> D[CI: build, test, scan]
    D --> E{Passes quality policy?}
    E -- Yes --> F[Ready to integrate]
    E -- No --> G[Fix or address warning with justification]
    G --> A
```

In a Maven project, `mvn -B verify` can run checks **if plugins or analysis steps are configured in the lifecycle**; running that command alone does not automatically activate SpotBugs, PMD, or contract checkers. Gradle projects are similar: the `check` task only includes tools configured to depend on it. Analyses requiring a separate server may be another CI step.

Quality policies should prioritize **new high-impact bugs** and rules the team understands. Making every metric or warning blocking from day one can drive teams to disable the tool; conversely, ignoring all warnings defeats the purpose of analysis. You can start with a *baseline* of legacy code and require changed code not to introduce severe bugs.

Metrics should be interpreted with context: new bug count, warning resolution time, confirmed false positives, analyzed code coverage, and concentration of critical issues. **Low warning counts do not mean the code is completely safe or correct.**

## 5. Reading and Handling Warnings Properly

A helpful warning typically indicates: the violated rule, code location, impact level, evidence or data path leading to the issue, and suggested fix. If a tool provides a `source -> propagation -> sink` path, inspect the **entire chain**, not just the last line.

Workflow for handling a warning:

1. **Identify the fault condition.** Which input, control branch, or state turns the warning into a real bug?
2. **Check against the contract.** Does the API allow `null`? Who closes the resource? Where is the value sanitized or constrained?
3. **Fix the root cause and verify.** Adjust control flow, types, guards, or API; add tests for the bug case when appropriate; re-run analysis.
4. **Record controlled exceptions if needed.** If the tool lacks information but the code is safe under a verifiable guarantee, document the reason and restrict suppression/baseline scope to that specific warning.

### False Positives and False Negatives

A **false positive** is a warning for an issue that does not actually exist under guaranteed runtime conditions. For example: a framework guarantees a parameter always has a value before entering a handler, yet the tool does not recognize dependency injection and flags a null dereference. Verify this guarantee via framework documentation/configuration or tests before suppressing. A better option, when feasible, is supplying contracts the tool understands.

A **false negative** is a bug that exists but is not warned about. For example: data flow passing through reflection, native code, runtime operations, or libraries the analyzer does not model. There are also tools that only scan syntax patterns and miss complex data-propagation paths.

Static analysis always balances **coverage**, **precision**, **analysis cost**, and **feedback time**. Therefore:

- Warnings should be investigated, not automatically assumed to be guaranteed bugs.
- Zero warnings is not proof that the code is proven correct.
- Blocking CI should rely on trustworthy rules and an agreed exception process.
- Do not disable an entire rule because of one false positive; prefer scoping exceptions and preserving the rationale.

## 6. Practical Scenario: Checking Both Bugs and Contracts

Consider an API returning a label by key:

```java
static String labelOf(Map<String, String> labels, String key) {
    String value = labels.get(key);
    if (value.isEmpty()) {
        return "N/A";
    }
    return value.trim();
}
```

This method makes implicit assumptions: `labels` must be non-null; `key` is valid; `labels.get(key)` always returns non-null. However, per the `Map.get` contract, the result **can be null** when the key is not found (and can also be null for maps allowing null values). Hence, `value.isEmpty()` has a path causing `NullPointerException`. A suitable nullability or data-flow analyzer can flag this.

Suppose the business requirement is "map and key must be non-null; missing keys or empty/blank labels return `N/A`." It can be rewritten as:

```java
static String labelOf(Map<String, String> labels, String key) {
    Objects.requireNonNull(labels, "labels");
    Objects.requireNonNull(key, "key");

    String value = labels.get(key);
    if (value == null || value.isBlank()) {
        return "N/A";
    }
    return value.trim();
}
```

Here, `value == null` comes before `value.isBlank()`, so the short-circuit `||` operator ensures the right-hand side runs only when `value` is non-null. The method's contract is also clearer: callers must pass non-null `labels` and `key`, while the method handles missing keys. Note that `String.isBlank()` requires Java 11 or later.

**Self-check comprehension:**

1. If `labels` lacks a key but stores no null values, is the original code safe? **No**: `Map.get` still returns null for a missing key.
2. If `if (value == null || value.isBlank())` is replaced with `if (value.isBlank() || value == null)`, what happens? **Possible NPE** because the left side is evaluated first.
3. If the checker reports no warning on the original code, can we conclude the code is safe? **No**: it still depends on `Map.get` modeling and analysis configuration.
4. Does adding `Objects.requireNonNull(key)` replace the business decision for a missing key? **No**: those are two different cases; a `null` key is invalid input, whereas a non-existent key is a case to handle per specification.

## 7. Principles for Applying Static Analysis in Java Projects

When rolling out static analysis for a development team, check each aspect in turn:

- **Clear goals:** do you want to detect bugs, check nullability/ownership, track security, or standardize code conventions? Each goal may require different analyzers.
- **Trustworthy contracts:** explicitly state behavior for null inputs, missing data, exceptions, and resource-closing responsibilities; standardize annotations and rules across modules.
- **Consistent configuration:** IDEs, builds, and CI use rules, severities, and scan scopes managed via repository configuration when appropriate.
- **Actionable feedback:** important warnings need enough context to fix; review workflows have mechanisms to confirm false positives and justified exceptions.
- **Multi-layered verification:** combine compilation, static analysis, tests, reviews, and specialized security checks. In particular, complex business properties usually cannot be inferred from code by ordinary scanners.

**Key takeaway:** static analysis turns part of our knowledge about bugs and contracts into early, repeatable, automated feedback. Its practical value lies in the team understanding what assumptions each warning relies on, fixing root causes, and using quality rules as a continuous part of software development.
