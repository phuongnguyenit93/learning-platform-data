# Classifying a Set of Examples into Syntax Errors, Type Errors, Behavioral Defects, and Convention Violations

## 1. Practice Objectives

During a Java project review, you receive several comments:

```text
';' expected
incompatible types: String cannot be converted to int
Possible NullPointerException
The loop skips the last element
Class name should use UpperCamelCase
The resource is never closed
```

All of them can appear in the software development process, yet **they are not the same kind of problem**. Some errors prevent the source from being parsed, some violate the type system and cause compilation to fail, some only surface at runtime or return wrong results, and some are convention warnings that help keep code readable/maintainable without necessarily making the program incorrect.

If the team misclassifies them, they may fix things in the wrong place: trying to run tests on a file that still has syntax errors, hunting for a runtime bug when the compiler already reported incompatible types, or blocking a release over a naming convention unrelated to behavior. Conversely, treating a behavioral defect as "just style" can let defects slip into production.

The lesson **"Classifying a Set of Examples into Syntax Errors, Type Errors, Behavioral Defects, and Convention Violations"** belongs to the **Comprehensive Practice** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module covers static analysis of Java source code and bytecode, control flow, dataflow, abstract interpretation, bug detection rules and security risks, reading warnings, identifying false positives, and integrating analysis tools into builds, IDEs, and CI. This lesson is a comprehensive practice exercise: learners inspect code/diagnostics, classify them based on evidence, identify the detection stage, and explain the impact level.

After this practice, you will be able to:

1. Distinguish **syntax errors**, **type errors**, **behavioral defects**, and **convention violations** in Java.
2. Distinguish compile-time errors from runtime errors and defects detectable only by review/static analysis.
3. Classify an example by its **primary cause**, while recording secondary attributes when an example has multiple issues.
4. Explain what compilers, type checkers, tests, analyzers, and reviewers can detect.
5. Avoid confusing a warning with a proven defect or a convention violation with a functional bug.
6. Propose the minimal fix that preserves the contract and business requirements.
7. Create positive/negative tests to verify behavioral defects and avoid false positives.
8. Read a set of diagnostics, group findings sharing the same root cause, and prioritize handling.

## 2. Four Categories to Distinguish

| Category | Nature | When typically detected? | Typical consequence |
| --- | --- | --- | --- |
| **Syntax error** | Invalid token/grammar structure according to the Java language grammar | Parser/compiler when parsing source | Cannot construct a valid AST for the code snippet |
| **Type error** | Expression, variable, invocation, or conversion violates type rules/compile-time checks | Compiler, type checker, annotation processor, or specialized checker | Fails to compile or violates a checked type contract |
| **Behavioral defect** | Program runs but violates requirements, throws unexpected exceptions, breaks invariants, or creates risk | Tests, review, static analysis, runtime monitoring, or security analysis | Wrong results, crash, resource leak, vulnerability |
| **Convention violation** | Does not follow agreed naming, formatting, code organization, or style rules | Formatter, linter, IDE inspection, review | Reduces consistency/readability; usually does not change execution results on its own |

### 2.1. Syntax Errors

Java source must follow the grammar. For example:

```java
int count = 3
System.out.println(count);
```

A semicolon is missing after the declaration. The parser may report `';' expected` on the next line. The diagnostic location sometimes sits **after the token that actually caused the error**, because the parser only realizes the structure cannot continue when it reads the subsequent token.

A syntax error does not mean a logic error. When source cannot be parsed, you cannot fully reason about control flow and program behavior from that code snippet.

### 2.2. Type Errors

Source can be grammatically valid yet have wrong types:

```java
int quantity = "five";
```

This is formally valid Java syntax, but a `String` value cannot be directly assigned to an `int` variable. The compiler reports a type error such as `incompatible types`.

### 2.3. Behavioral Defects

Code can compile successfully yet produce wrong results:

```java
for (int i = 0; i <= items.length; i++) {
    process(items[i]);
}
```

The condition `i <= items.length` allows accessing the index equal to `length`, out of bounds for the array. This is a behavioral defect that can lead to `ArrayIndexOutOfBoundsException`.

### 2.4. Convention Violations

```java
public class customer_service {
    private static final int max_retry = 3;
}
```

The class and constant names do not follow common Java naming conventions. The source can still compile and run; this is usually a convention violation, unless the project has a policy or generator depending on that exact name.

## 3. Classify by Cause, Not Just by Message

A diagnostic may use the words "error", "warning", "critical", or "violation". These words **are not enough to determine the category**.

Ask yourself in order:

1. **Can the parser read the source structure?** If not, consider a syntax error.
2. **Do expressions, assignments, arguments, returns, and generic types satisfy type rules?** If not, consider a type error.
3. **Can the code compile yet violate output, invariants, lifecycle, security, or exception contracts?** If so, consider a behavioral defect.
4. **Is the issue only about naming, formatting, layout, documentation, or style?** If so, consider a convention violation.
5. **Is there sufficient evidence?** If not, mark it as possible/unknown and state the condition that needs verification.

### An Example with Multiple Labels

```java
public class account_service {
    public int balance(String amount) {
        return Integer.parseInt(amount);
    }
}
```

Looking only at the code above:

- `account_service` violates the class naming convention if the policy requires UpperCamelCase.
- `Integer.parseInt(amount)` can throw `NumberFormatException` when the input is not numeric; this is a behavioral risk depending on input/contract.
- The method signature and expression remain valid in syntax and types.

Do not say the entire method "has a syntax error" just because the class name does not follow style. Label **each finding** on its exact expression or symbol.

## 4. Workflow: From Source to Conclusion

Use the six-step workflow:

```text
1. Read context and requirements
          |
          v
2. Check parse / grammar
          |
          v
3. Check types / compile-time contracts
          |
          v
4. Analyze execution paths, data, and side effects
          |
          v
5. Check against conventions / project policy
          |
          v
6. Record label, evidence, fix, and tests
```

**This order helps avoid diagnosing at the wrong layer.** If the source cannot be parsed, fix syntax errors first. Once it parses, resolve type errors to get a compilable program. Only then evaluate behavior across execution paths. Finally, apply conventions according to policy.

One tool may report multiple kinds of issues in a single run, but classification should rely on the nature of each issue rather than the dashboard display order.

## 5. How to Fill Out a Classification Sheet

For each example, record:

```text
ID:
Snippet / location:
Primary category:
Secondary category (if any):
Evidence:
Detection stage:
Impact:
Confidence:
Suggested correction:
Regression test / verification:
```

Example:

```text
ID: BEH-01
Location: items[i]
Primary category: Behavioral defect
Secondary category: None
Evidence: Loop condition permits i == items.length
Detection stage: Static analysis / review / runtime test
Impact: ArrayIndexOutOfBoundsException on final iteration
Confidence: High
Correction: Use i < items.length
Verification: Test empty, one-element and multi-element arrays
```

This is a sheet template proposed by the lesson, not a mandatory analyzer schema.

## 6. Example Set A — Syntax Errors

For each snippet, identify the wrong token/construct and explain why the parser cannot understand it under Java grammar.

### A1. Missing Semicolon

```java
class SyntaxA1 {
    void run() {
        int total = 10
        System.out.println(total);
    }
}
```

**Classification:** Syntax error.

**Evidence:** A local variable declaration must end with `;`. The diagnostic may be displayed on the `System.out.println` line even though the missing token is at the end of the previous line.

**Fix:**

```java
int total = 10;
```

### A2. Unclosed String Literal

```java
class SyntaxA2 {
    String message() {
        return "analysis started;
    }
}
```

**Classification:** Syntax error.

**Evidence:** The string literal opens with `"` but has no closing quote before the end of the line.

**Fix:** Close the literal in the proper position:

```java
return "analysis started";
```

### A3. Malformed Parentheses

```java
class SyntaxA3 {
    void check(boolean enabled) {
        if (enabled {
            System.out.println("enabled");
        }
    }
}
```

**Classification:** Syntax error.

**Evidence:** The `if` condition must close with `)` before the `{` block.

### A4. Invalid Lambda Grammar

```java
import java.util.function.Predicate;

class SyntaxA4 {
    Predicate<String> nonEmpty = value -> {
        return !value.isEmpty()
    };
}
```

**Classification:** Syntax error.

**Evidence:** Missing `;` after the `return` statement inside the lambda block.

### A5. Comma Instead of Semicolon

```java
class SyntaxA5 {
    void run() {
        int first = 1, int second = 2;
    }
}
```

**Classification:** Syntax error.

**Evidence:** Within a single local variable declaration, the type is declared once followed by declarators; do not repeat the `int` keyword after a comma. It can be written as two separate declarations or `int first = 1, second = 2;`.

## 7. Example Set B — Type Errors

The snippets below have valid grammar structure. The issue lies in type relationships, generics, invocation, or compile-time contracts.

### B1. Type Mismatch in Assignment

```java
class TypeB1 {
    void run() {
        int quantity = "12";
    }
}
```

**Classification:** Type error.

**Evidence:** `String` cannot be assigned directly to `int`.

**Fix:** If the data is text that needs parsing:

```java
int quantity = Integer.parseInt("12");
```

Parsing can throw `NumberFormatException` if the input is invalid. Fixing the type error does not automatically resolve all behavioral bugs; you must still determine the input contract.

### B2. Wrong Argument Type

```java
class TypeB2 {
    static int lengthOf(String value) {
        return value.length();
    }

    public static void main(String[] args) {
        int result = lengthOf(42);
    }
}
```

**Classification:** Type error.

**Evidence:** The method accepts `String`, but the caller passes `int`.

### B3. Incompatible Generic Types

```java
import java.util.ArrayList;
import java.util.List;

class TypeB3 {
    void run() {
        List<String> names = new ArrayList<Integer>();
    }
}
```

**Classification:** Type error.

**Evidence:** `List<String>` and `ArrayList<Integer>` are incompatible; generic types are invariant in this case.

### B4. Incompatible Return Type

```java
class TypeB4 {
    int findCount() {
        return "many";
    }
}
```

**Classification:** Type error.

**Evidence:** The method is declared to return `int`, but the returned expression is `String`.

### B5. Calling a Non-Existent Method on the Receiver Type

```java
class TypeB5 {
    void run() {
        String name = "Java";
        name.add("!");
    }
}
```

**Classification:** Type error / compile-time symbol resolution.

**Evidence:** The `String` type has no instance method `add(String)`. The invocation syntax is valid, but no matching method can be resolved.

### B6. Unhandled Checked Exception

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

class TypeB6 {
    String read(Path path) {
        return Files.readString(path);
    }
}
```

**Classification:** Compile-time error on checked exception handling (classified under type errors/static checks in this practice).

**Evidence:** `Files.readString` is declared to throw `IOException`, yet the method neither catches it nor declares `throws IOException`.

**Fix:** Add `throws IOException` or handle the exception according to the contract. Do not catch and swallow the exception just to silence the compiler.

### B7. Incompatible Override

```java
class ParentB7 {
    Number value() {
        return 1;
    }
}

class ChildB7 extends ParentB7 {
    @Override
    String value() {
        return "one";
    }
}
```

**Classification:** Type error / override contract.

**Evidence:** Return type `String` is not a compatible subtype of the overridden method's return type `Number`. The `@Override` annotation causes the compiler to verify the override relationship.

## 8. Example Set C — Behavioral Defects

These examples can parse and compile, yet their results or side effects fail to meet requirements. When reading them, state the **triggering condition** instead of simply writing "has a bug".

### C1. Off-by-One in a Loop

```java
static int sum(int[] values) {
    int total = 0;
    for (int i = 0; i <= values.length; i++) {
        total += values[i];
    }
    return total;
}
```

**Classification:** Behavioral defect.

**Evidence:** Valid indices are from `0` to `length - 1`; the condition `<=` allows `i == length`.

**Fix:** Use `i < values.length`.

**Required tests:** Empty array, single-element array, multi-element array. The empty array is an important test because the loop still executes once under the current wrong condition.

### C2. Comparing Strings by Identity

```java
static boolean isAdmin(String role) {
    return role == "ADMIN";
}
```

**Classification:** Behavioral defect.

**Evidence:** `==` compares identity/reference; the business requirement is usually content comparison. The result can depend on string interning and how objects are created.

**Fix:**

```java
return "ADMIN".equals(role);
```

This form also handles `role == null` without throwing an NPE.

### C3. Integer Division Truncating Decimals

```java
static double average(int total, int count) {
    return total / count;
}
```

**Classification:** Behavioral defect if the requirement is an average with fractional precision.

**Evidence:** `total / count` is performed via integer division before converting the result to `double`. For example, `5 / 2` yields `2`, which then becomes `2.0`.

**Fix:**

```java
return (double) total / count;
```

The `count == 0` condition still needs to be handled according to the contract. That is a separate behavioral issue.

### C4. Possible Null Dereference

```java
static int nameLength(java.util.Map<String, String> names, String key) {
    String name = names.get(key);
    return name.trim().length();
}
```

**Classification:** Potential behavioral defect.

**Evidence:** `Map.get` can return `null` when the key has no mapping (and some `Map` implementations allow null mapped values). In that case, `name.trim()` throws `NullPointerException`.

**Fix:** Handle missing/null according to the business contract; do not automatically replace null with an empty string if that hides a missing required datum.

### C5. Unclosed Resource

```java
static int readFirst(java.nio.file.Path path)
        throws java.io.IOException {
    java.io.InputStream input =
        java.nio.file.Files.newInputStream(path);
    return input.read();
}
```

**Classification:** Behavioral / lifecycle defect.

**Evidence:** The stream is opened but has no `close` on the return path. If `read` throws an exception, the exit path also fails to guarantee closing the stream.

**Fix:** Use try-with-resources:

```java
static int readFirstSafely(java.nio.file.Path path)
        throws java.io.IOException {
    try (java.io.InputStream input =
             java.nio.file.Files.newInputStream(path)) {
        return input.read();
    }
}
```

### C6. Assignment Instead of Comparison in Condition

```java
static boolean shouldProcess(boolean enabled) {
    if (enabled = true) {
        return true;
    }
    return false;
}
```

**Classification:** Behavioral defect.

**Evidence:** An assignment inside a condition is valid syntax and valid type because the assignment expression has type `boolean`; it assigns `true` to `enabled`, causing the branch to always be taken. This is not a syntax error.

**Fix:** To check the value, write `if (enabled)` or `if (enabled == true)` (the former is usually clearer).

### C7. Unintended Switch Fall-Through

```java
static String label(int code) {
    switch (code) {
        case 1:
            return "created";
        case 2:
            System.out.println("updated");
        case 3:
            return "deleted";
        default:
            return "unknown";
    }
}
```

**Classification:** Behavioral defect if code `2` is required to return `"updated"`.

**Evidence:** Case `2` has no `return`, `break`, or other termination mechanism, so execution falls through into case `3` and returns `"deleted"`.

**Fix:** Add the proper return or use a switch expression with explicit arms.

### C8. SQL Injection Risk

```java
static java.sql.ResultSet find(
        java.sql.Statement statement, String name)
        throws java.sql.SQLException {
    String sql =
        "SELECT id FROM users WHERE name = '" + name + "'";
    return statement.executeQuery(sql);
}
```

**Classification:** Potential behavioral / security defect.

**Evidence:** The `name` data is concatenated into SQL syntax and passed to an execution sink. If the data comes from an untrusted source, the input can alter the query structure.

**Fix:** Use `PreparedStatement` and bind parameters; also verify authorization and separate business requirements.

### C9. Bypassed Authorization Check

```java
static void deleteAccount(
        boolean authenticated, boolean isOwner, Account account) {
    if (authenticated || isOwner) {
        account.delete();
    }
}
```

**Classification:** Behavioral / security defect if the requirement is that the user must be authenticated **and** be the account owner.

**Evidence:** The `||` operator allows only one condition to be true. The contract requires both, so `&&` is needed.

**Fix:** `if (authenticated && isOwner)`.

This condition only illustrates the logic; a real system must verify that `isOwner` is derived from the authenticated identity and target object, not taken from self-asserted client input.

### C10. Unhandled Arithmetic Boundary

```java
static int next(int value) {
    return value + 1;
}
```

**Classification:** May be a behavioral defect depending on the valid value domain.

**Evidence:** For `Integer.MAX_VALUE`, addition overflows and wraps around to a negative value. If the contract permits any `int` and requires exact increment, the implementation is wrong.

**Handling:** Choose the contract: reject boundary values, use `Math.addExact`, or use a wider representation type. Do not automatically treat every overflow as a defect if the input domain is already bounded.

## 9. Example Set D — Convention Violations

The examples below usually do not change semantics, yet make code harder to read or deviate from repository policy.

### D1. Class Name Not in UpperCamelCase

```java
class order_repository {
}
```

**Classification:** Naming convention violation.

**Fix:** `OrderRepository`.

### D2. Constant Name Violating Convention

```java
class RetryPolicy {
    static final int maxAttempts = 4;
}
```

**Classification:** Convention violation if the project requires constants to use `UPPER_SNAKE_CASE`.

**Fix:** `MAX_ATTEMPTS`.

### D3. Unclear Variable Names

```java
void calculate(List<Order> x) {
    for (Order a : x) {
        System.out.println(a.id());
    }
}
```

**Classification:** Convention / readability violation.

**Evidence:** `x` and `a` do not express their roles in a business method. However, short names can be appropriate for short lambdas or loop indices; apply according to context and style guide.

### D4. Magic Number

```java
if (retryCount > 7) {
    retry();
}
```

**Classification:** Usually a maintainability convention violation.

**Evidence:** The number `7` does not explain its meaning. If it is a business limit, give it a meaningful constant name or configuration parameter.

**Note:** Not every literal is a magic number; `0` and `1` in counting or simple expressions can be clear from context.

### D5. Wildcard Import Violating Style

```java
import java.util.*;
```

**Classification:** Convention violation if the repository requires explicit imports. A wildcard import is still valid Java syntax.

### D6. Inconsistent Formatting

```java
if (ready){run();}else{stop();}
```

**Classification:** Formatting convention violation.

**Fix:** Use the agreed formatter to standardize whitespace, braces, and line breaks.

### D7. Non-Standard Modifier Order

```java
static public final int LIMIT = 10;
```

**Classification:** Convention violation if the style guide requires `public static final`. This modifier order in Java may be accepted by the grammar; a formatter/checkstyle can enforce a stricter policy.

## 10. Tricky Boundaries: One Example Can Belong to Multiple Categories

The four categories are not always completely separate. Choose the **primary category** based on the direct cause of the finding, then record a secondary category when an independent issue exists.

| Example | Primary category | Possible secondary label |
| --- | --- | --- |
| `int count = "3";` | Type error | Not a syntax error |
| `if (enabled = true)` | Behavioral defect if comparison was intended | May be flagged by a style rule |
| `String role = null; role.length();` | Behavioral defect | Nullness rule finding |
| `public class user_service` | Convention | Does not by itself constitute a behavioral defect |
| `List<String> xs = new ArrayList<Integer>();` | Type error | Generic contract |
| `value.trim()` when `value` is unknown | Possible behavioral defect | Confidence/unknown must be clearly noted |
| SQL concatenation from HTTP input | Security/behavioral defect | Taint rule finding |
| Missing `;` and bad class name | Syntax error at statement | Convention on class name |

### A Diagnostic May Detect a Symptom Rather Than the Root Cause

For example, a variable may be nullable because an upstream method violated a contract. The analyzer may emit a warning at the dereference; the root cause may lie in the producer. On the classification sheet:

- Primary finding: behavioral risk at the dereference.
- Related evidence: the producer can return null.
- Suggested fix: clarify the contract and handle at the appropriate boundary.

Do not create an extra "type error" finding just because a value can be null. Java's static type `String` does not by itself express non-nullness; nullness is an additional property modeled by annotations or analyzers.

## 11. What Do Compilers, Static Analyzers, Tests, and Formatters Detect?

| Tool / mechanism | Usually detects well | Should not assume by default |
| --- | --- | --- |
| Java parser/compiler | Syntax, type resolution, checked exceptions, some lint diagnostics | Does not prove business logic is correct |
| Additional type checker | Nullness, generic/ownership/effect contracts depending on checker | Does not catch all runtime errors |
| Static analyzer | Dataflow, null dereference, resource leaks, taint, API misuse, convention rules | A "possible" finding is not always a runtime counterexample |
| Unit/integration tests | Behavior on tested inputs and paths | Passing tests do not prove all paths are safe |
| Formatter | Formatting conventions | Does not fix logic or type errors |
| Linter/style checker | Naming, imports, complexity/style, and some bug patterns | Style violations are not necessarily defects |
| Code review | Contract, intent, context, and maintainability | Quality depends on reviewer knowledge/context |

### One Build Command Can Run Multiple Layers

For example, Maven or Gradle may invoke the compiler, tests, formatter check, and static analyzer. A failed build does not mean all diagnostics are syntax errors. Read the **task/goal and source message** to identify which component failed.

## 12. Precedence Rules When Classifying

When a snippet contains multiple errors, apply these principles:

1. Choose **one primary label per finding**, not necessarily one label for the whole file.
2. If the parser cannot understand the source, record the syntax error first; do not infer downstream errors from an invalid AST.
3. If the source parses but compile-time type checking fails, record a type/compile-time error.
4. If it compiles, analyze behavior against requirements, inputs, paths, and side effects.
5. Record a convention violation only when there is a specific style guide or rule definition.
6. If the contract or required data is missing, use possible/unknown rather than asserting a defect.
7. If multiple independent issues appear together, create separate findings with their own locations and evidence.

### Precedence Example

```java
class user_service {
    int count = "many"
    return count;
}
```

There are at least:

- The class name may violate convention.
- Missing `;` is a syntax error.
- `String` cannot be assigned to `int` is a type error, though the compiler might not continue analyzing every consequence after a parse error.
- `return` at this position is also invalid because it sits directly in the class body; the snippet is also missing a method declaration.

Do not try to count every parser/compiler message as an independent defect if one syntax error causes downstream cascading diagnostics. Fix the root error, recompile, and then classify the remaining errors.

## 13. Main Practice — Classify 20 Cases

For each case:

1. Assign the primary category: `SYNTAX`, `TYPE`, `BEHAVIOR`, or `CONVENTION`.
2. Note any secondary category if present.
3. Point out the problematic location or expression.
4. Explain the evidence, rather than just repeating the warning name.
5. State the appropriate detection stage.
6. Propose a fix and verification method.

Code snippets are evaluated independently; imports/class context are provided per item if needed.

### Group 1 — Structure and Syntax

**P01**

```java
class P01 {
    void run() {
        int retries = 2
    }
}
```

**P02**

```java
class P02 {
    String message() {
        return "ready;
    }
}
```

**P03**

```java
class P03 {
    void run(boolean enabled) {
        if (enabled {
            start();
        }
    }
    void start() {}
}
```

**P04**

```java
import java.util.function.Function;

class P04 {
    Function<String, Integer> parse = text -> {
        return Integer.parseInt(text)
    };
}
```

### Group 2 — Types and Compile-Time Contracts

**P05**

```java
class P05 {
    void run() {
        long total = "900";
    }
}
```

**P06**

```java
class P06 {
    static String normalize(String value) {
        return value.trim();
    }

    void run() {
        String result = normalize(100);
    }
}
```

**P07**

```java
import java.util.ArrayList;
import java.util.List;

class P07 {
    void run() {
        List<Number> values = new ArrayList<Integer>();
    }
}
```

**P08**

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

class P08 {
    byte[] load(Path path) {
        return Files.readAllBytes(path);
    }
}
```

**P09**

```java
class P09 {
    Number id() {
        return 10;
    }
}

class P09Child extends P09 {
    @Override
    String id() {
        return "10";
    }
}
```

### Group 3 — Behavior and Logic

**P10**

```java
static int last(int[] values) {
    return values[values.length];
}
```

**P11**

```java
static boolean matches(String actual) {
    return actual == "SUCCESS";
}
```

**P12**

```java
static double ratio(int numerator, int denominator) {
    return numerator / denominator;
}
```

**P13**

```java
static int length(java.util.Map<String, String> values, String key) {
    return values.get(key).length();
}
```

**P14**

```java
static boolean allowed(boolean signedIn, boolean owner) {
    return signedIn || owner;
}
```

**P15**

```java
static int increment(int value) {
    if (value == Integer.MAX_VALUE) {
        return value + 1;
    }
    return value + 1;
}
```

**P16**

```java
static int total(int[] values) {
    int result = 0;
    for (int i = 0; i <= values.length; i++) {
        result += values[i];
    }
    return result;
}
```

### Group 4 — Conventions and Maintainability

**P17**

```java
class payment_gateway {
    public static final int maxRetries = 3;
}
```

**P18**

```java
import java.util.*;

class P18 {
    List<String> names = new ArrayList<>();
}
```

**P19**

```java
import java.util.List;

class P19 {
    void process(List<String> x) {
        for (String a : x) {
            System.out.println(a);
        }
    }
}
```

**P20**

```java
class P20 {
    void retry() {
        if (attempt > 7) {
            reconnect();
        }
    }

    int attempt;
    void reconnect() {}
}
```

## 14. Worksheet Template for Each Case

Copy the template below into a spreadsheet/issue or write it in your notes:

```text
Case ID:
Snippet / location:
Primary category:
Secondary category:
Evidence:
Detection stage:
Possible runtime/input condition:
Static-analysis rule family:
Suggested fix:
Verification test:
Confidence: HIGH / MEDIUM / LOW
```

### Tips for Distinguishing Confidence

- **HIGH:** direct error, determinable from grammar/type rules or a concrete counterexample.
- **MEDIUM:** clear input/path condition, but requires verifying the contract or environment.
- **LOW/UNKNOWN:** missing call target, model, input contract, or scan scope to conclude.

Confidence is not severity. A high-impact defect that still needs more data can have low confidence.

## 15. Reference Answers for the 20 Cases

The answers below give the primary classification and reasoning. Some cases require the application's contract to decide whether something is actually a defect or just a risk.

| ID | Primary category | Evidence and handling |
| --- | --- | --- |
| P01 | SYNTAX | Missing `;` after the `retries` declaration. |
| P02 | SYNTAX | String literal lacks a closing `"` quote. |
| P03 | SYNTAX | Missing `)` in the `if` condition. |
| P04 | SYNTAX | Missing `;` after `return` inside the lambda block. |
| P05 | TYPE | Cannot assign `String` directly to `long`; parse or fix the type per contract. |
| P06 | TYPE | Method takes `String` but caller passes `int`. |
| P07 | TYPE | Generic invariance: `ArrayList<Integer>` is not a `List<Number>`. |
| P08 | TYPE | `Files.readAllBytes` throws checked `IOException`; must catch or declare `throws`. |
| P09 | TYPE | Override return type is incompatible with `Number`. |
| P10 | BEHAVIOR | `values.length` is not a valid index; if the array is empty, it even accesses index 0. |
| P11 | BEHAVIOR | `==` compares reference identity; use `.equals` for content. |
| P12 | BEHAVIOR | Integer division drops the fractional part; cast and handle zero denominator per contract. |
| P13 | BEHAVIOR | `Map.get` may return null; dereference may throw NPE. |
| P14 | BEHAVIOR | If both conditions are required, `||` is a bypass; needs `&&` and verification of `owner`'s source. |
| P15 | BEHAVIOR | The `MAX_VALUE` branch still adds 1 and overflows; both branches currently return the same expression. |
| P16 | BEHAVIOR | Off-by-one: `<=` allows index equal to `length`; fix to `<`. |
| P17 | CONVENTION | Class should use UpperCamelCase; constants usually use UPPER_SNAKE_CASE. |
| P18 | CONVENTION | Wildcard import may violate a style guide requiring explicit imports. |
| P19 | CONVENTION | Names `x`, `a` are too generic in this context; change to descriptive names. |
| P20 | CONVENTION or BEHAVIOR depending on contract | Unnamed literal `7` is a magic number if policy requires a constant; if 7 is the wrong business threshold, it is a behavioral defect. |

### Explanations for Commonly Confused Cases

**P08:** An uncaught/undeclared checked exception is a compile-time checking error. In this practice, it is grouped under TYPE/compile-time contract to distinguish it from syntax grammar. Some references classify it as a separate compile-time semantic error; if a project rubric has a separate group, add a secondary label instead of forcing it into syntax.

**P11:** Java allows `==` on two `String` references; this is not a type error. It is usually a behavioral defect if content comparison was intended. A static analyzer may emit a rule finding on string comparison.

**P13:** At compile time, `Map.get` returns type `String` per the generic signature. Nullness is not expressed by this basic Java type. A nullness analyzer can report a possible NPE; do not call it a type error merely because the value can be null.

**P14:** The bug cannot be confirmed without knowing the contract. If the requirement is "signed in and owner", `||` is wrong. If the requirement is "signed in or an owner delegated through another mechanism", the result may differ. Always check against requirements.

**P15:** `int` addition overflow is defined behavior in Java; it is not a compiler error. It is only a defect when the contract requires exact incrementing or the input domain must be handled safely.

**P17:** The snippet uses a package-private class so there is no filename constraint. If changed to a public class, the filename must match; a compiler error due to filename mismatch is a separate compile-time issue, not a naming-style finding.

**P20:** This is an intentional example that can carry two labels. If there is only a style policy, `7` is a convention/maintainability issue. If the specification states a maximum of 5 retries, the number 7 is also a behavioral defect. A single finding should not merge two reasons into one vague label.

## 16. Re-verifying with Compiler and Tools

Practice with the independent examples:

1. Create one source file per case, using an appropriate class name.
2. Compile syntax/type cases separately so one error does not mask diagnostics of another case.
3. For behavioral cases, create test inputs that reproduce the error condition.
4. For convention cases, run a formatter/linter configured per the style guide.
5. Record the tool, version, JDK, rule profile, and command run.

Example:

```bash
javac P01.java
```

The command above will fail on source that still has syntax errors. Do not run tests and conclude that tests found no bugs if the class could not compile.

For a Maven/Gradle project, a build command only runs an analyzer if the plugin/task is configured. Check the actual task/goal and report output instead of assuming `test`, `verify`, or `check` always triggers every rule.

### Sample Log to Record

```text
Case:
JDK:
Compiler source/release:
Build tool:
Analyzer/version:
Rule profile:
Command/task:
Exit code:
Diagnostics:
Scan completed:
```

## 17. Practice Distinguishing a Warning from a Verified Defect

An analyzer reports:

```text
Possible null dereference at result.length()
```

This may mean:

- The analyzer found a path that could carry null to the sink.
- The abstract state at the sink is `MAYBE_NULL`.
- Path sensitivity was insufficient to prove the path is feasible.
- The callee's contract was not resolved.
- A false positive may exist.

To promote a possible finding to a verified defect:

1. Identify the source of `result`.
2. Trace assignments, method calls, returns, and heap effects.
3. Check branch/path conditions.
4. Identify a valid input that can reach the faulty path.
5. Write a regression test or independent evidence.
6. Verify the code fix preserves the business contract.

Do not automatically change the label from "possible" to "confirmed" simply because the analyzer emitted a warning.

## 18. Extension Exercise — One File with Multiple Issue Types

Read the following snippet:

```java
import java.util.*;

public class order_service {
    private static final int max = 3;

    int total(List<String> prices) {
        int result = 0
        for (int i = 0; i <= prices.size(); i++) {
            result += Integer.parseInt(prices.get(i));
        }
        return result;
    }
}
```

Analyze:

1. Are there any syntax errors blocking the parser/compiler from continuing?
2. After fixing syntax, are there any type errors?
3. What behavioral defects remain? What input conditions trigger them?
4. What convention violations exist?
5. Which error should be fixed first and why?
6. What tests can check `total` on an empty list, a one-element list, non-numeric values, and valid values?

### Suggested Order

- Add `;` after `int result = 0`.
- Recompile to confirm syntax/types.
- Fix the loop boundary: `i < prices.size()`.
- Determine how non-numeric strings should be handled per contract; `parseInt` can throw `NumberFormatException`.
- Rename the class to `OrderService` and the constant to `MAX`.
- Consider `List<Integer>` if the domain is genuinely integers; change data types only when it fits the API/contract.

A syntax error can mask downstream diagnostics. After fixing it, **re-run the compiler/analyzer**; do not assume you saw all issues on the first pass.

## 19. Extension Exercise — Writing Tests by Category

Choose four examples, one from each category:

| Category | Chosen example | Verification method |
| --- | --- | --- |
| Syntax | A1 or P01 | Compiler parses successfully after fix |
| Type | B3 or P07 | Compiler accepts assignment after fix |
| Behavior | C1/C4 or P10/P13 | Test reproduces defect before fix and passes after fix |
| Convention | D1/D4 or P17/P20 | Linter/formatter clears finding per policy |

### Requirements for Behavioral Tests

Tests should include:

- Happy path.
- Empty/null/boundary inputs if allowed by the contract.
- True/false conditional branches.
- Exception paths.
- Large/small values that can cause overflow or boundary errors.

A single test calling a method once with a favorable input is not enough to conclude a bug is fixed.

## 20. Grading Rubric

| Criterion | Points |
| --- | ---: |
| Correctly classify primary category for 20 cases | 40 |
| State evidence at token/expression and triggering condition | 20 |
| Distinguish compile-time, runtime, and convention | 10 |
| Propose contract-preserving fixes without introducing new defects | 15 |
| Design appropriate verification/tests | 10 |
| Record reasonable secondary labels and uncertainty | 5 |
| **Total** | **100** |

### Evaluation Levels

- **90–100:** Accurate classification, with evidence and tests; handles boundary cases well.
- **75–89:** Understands most error categories; misses some conditions or boundary tests.
- **60–74:** Identifies obvious errors but confuses compile-time with behavior/convention.
- **Below 60:** Needs to review grammar, type checking, runtime semantics, and style policy before evaluating analyzers.

## 21. Common Mistakes During the Exercise

1. Calling every compiler error a syntax error. The compiler also checks types, symbols, and checked exceptions.
2. Calling `String == String` a type error. The comparison is type-valid but may have the wrong intent.
3. Calling a nullable value a default type error. Basic Java reference types do not carry nullness guarantees on their own.
4. Calling a magic number a behavioral bug in every case. A contract is needed to conclude.
5. Calling a convention violation a runtime failure. Naming/style usually does not change behavior.
6. Calling every static analyzer warning a verified defect. Paths and assumptions must be checked.
7. Calling a syntax error on the following line the root cause location. The parser may only detect the error upon encountering the next token.
8. Counting cascading diagnostics as multiple independent bugs. Fix the root syntax/type issue and rerun.
9. Fixing null with an empty string without checking semantics. This can mask missing data or corrupt business logic.
10. Fixing a checked exception with an empty catch. This can turn an observable failure into a swallowed error.
11. Testing only the happy path. Off-by-one, nullness, and overflow usually lie at boundaries.
12. Choosing labels by severity. Severity is not a category.
13. Merging two findings on the same line of code. They may belong to different rules/contracts.
14. Omitting confidence. A possible warning differs from a verified counterexample.
15. Not recording JDK/tool/ruleset. Analysis results can vary across versions.

## 22. End-of-Lesson Self-Check Questions

1. How does a syntax error differ from a type error?
2. Why can a program that parses still fail to compile?
3. Why does the compiler not prove business logic is correct?
4. Which category does an off-by-one error belong to, and what test inputs does it need?
5. Is `==` on `String` a type error? Explain.
6. How should an undeclared/uncaught checked exception be classified under this rubric?
7. When is a nullness finding "possible", and when does it have a verified counterexample?
8. Why can `Map.get` return null even though its return type is `String`?
9. When is a magic number only a convention, and when is it also a behavioral defect?
10. Why is a style violation not automatically a security vulnerability?
11. Why can the first syntax error hide downstream diagnostics?
12. Distinguish primary category and secondary category.
13. When should you record UNKNOWN instead of forcing a finding into FP?
14. What cases does a good regression test for a loop boundary need?
15. Why is an empty catch not a general fix for checked exceptions?
16. Distinguish a resource lifecycle defect from a convention violation.
17. Why can a finding at a sink have its root cause in the producer?
18. What metadata must be saved to reproduce compiler/analyzer results?
19. How do you check conventions against the project's actual policy?
20. Why must you re-run the compiler/analyzer after fixing the first syntax error?

**Key Takeaway:** Classify by **nature and evidence**: syntax errors violate source grammar; type errors violate type rules or compile-time contracts; behavioral defects allow the program to return wrong results, throw exceptions, or violate lifecycle/security; convention violations deviate from the style guide and usually do not alter behavior on their own. One file may contain multiple findings, but each finding needs its own location, evidence, and verification method. **Fix from the parse/type layer to behavior, then standardize conventions; re-verify with the compiler, analyzer, and tests within the proper scope.** Do not equate a warning with a proven defect, nor treat successful compilation as a guarantee that the program is correct.
