# Distinguishing Valid Syntax from Behavior Required by Specifications

## Learning Objectives

When evaluating Java code quality, the question "can the program run?" does not equate to "does the program do what the user needs?". A code snippet can be syntactically valid, type-safe, pass compilation checks, and still return wrong results, throw exceptions, or create security vulnerabilities.

After this lesson, you will be able to:

- Distinguish **valid syntax**, **type and static semantic constraints**, **runtime behavior**, and **correctness against requirements specifications**.
- Explain what the Java compiler, static analysis tools, tests, and code reviewers can or cannot conclude.
- Read a Java example containing a business logic bug even though `javac` accepts it; identify input conditions, output conditions, and edge cases.
- Use control flow, data flow, and abstract interpretation to detect risks while understanding why "no warnings" is not yet proof of meeting requirements.
- Turn requirements into verifiable contracts, test cases, and review criteria.

This lesson belongs to the **Types and Semantics** topic of the Java source code and bytecode static analysis module. The focus is on distinguishing **validity according to language rules** from **correctness according to system goals**.

## 1. Four Layers of Questions About a Program

| Layer | Question | Who/what typically checks it? | Example outcome |
| --- | --- | --- | --- |
| **Syntax** | Do tokens, brackets, keywords, and expressions follow Java grammar? | Lexer/parser in `javac`, IDE | Missing `;` or closing parenthesis: compilation error |
| **Static semantics** | Are names, data types, access permissions, definite assignment, and compile-time rules valid? | Type checker and analyses of `javac`, IDE | Cannot assign `String` to `int`: compilation error |
| **Runtime semantics** | Given a specific input/state, what does the program compute, mutate, or throw? | JVM during execution; tests, debugger, system observation | Division by 0 throws `ArithmeticException` |
| **Requirements correctness** | Does actual behavior satisfy what users, API contracts, and business rules require? | Specifications, test oracle, tests, code review; verification tools when properties are sufficiently formalized | A 20% discount must leave 80% of the original price, even for large values |

These layers are related but not interchangeable:

```mermaid
flowchart TD
    A[Java Source Code] --> B{Valid syntax?}
    B -->|No| C[Parse / compilation error]
    B -->|Yes| D{Valid static semantic constraints?}
    D -->|No| E[Type / compile-time error]
    D -->|Yes| F[Program can compile]
    F --> G[Execute with inputs and environment]
    G --> H[Observable behavior]
    I[Specifications and contracts] --> J{Does behavior meet requirements?}
    H --> J
    J -->|No| K[Functional bug or safety/security defect]
    J -->|Yes within tested scope| L[Evidence of specification conformance]
```

**Key point:** type checking is a form of *static analysis*, but it only makes statements about constraints defined by the language. Business rules usually do not appear automatically in Java's type system. Type validity therefore **does not imply** requirements correctness.

### 1.1. Two Errors That Do Not Pass Compilation

Example of **invalid syntax**:

```java
int quantity = 2
System.out.println(quantity);
```

The `;` is missing. The parser cannot accept the statement sequence as a complete Java program.

Example of **structurally valid syntax but invalid type**:

```java
int quantity = "two"; // incompatible types
```

The syntax of a variable declaration with initialization is valid, but the right-hand side has type `String` and cannot be directly converted to `int`. This violates **static semantics** rules and is typically caught by the compiler.

Not everything people commonly call a "compiler error" is a syntax error. Distinguishing parse errors from type errors helps read diagnostics more accurately.

### 1.2. Compiles Cleanly but May Fail at Runtime

```java
static int itemsPerBox(int items, int boxes) {
    return items / boxes;
}
```

This method is valid and compiles. However, `itemsPerBox(10, 0)` throws `ArithmeticException`. Java allows `int` division in source code; the non-zero denominator condition depends on runtime values. Dataflow analysis tools may warn if they infer `boxes` could be 0, but `javac` does not reject the method simply because a parameter *might* be 0.

Note: runtime semantics is not only about exceptions. A program can **finish normally and return an incorrect result**. This case is often harder to spot because there is no stack trace.

## 2. Running Example: Calculating a Discounted Price

Suppose a sales service has the following requirement:

> Given a non-negative integer original price `priceCents` and a discount percentage `discountPercent` between 0 and 100, return the remaining amount in cents. The discount amount is calculated using integer floor division of `priceCents × discountPercent / 100`. Out-of-range inputs must be rejected.

This specification provides three key pieces of information:

1. **Precondition**: `priceCents >= 0` and `0 <= discountPercent <= 100`.
2. **Postcondition**: the result equals `priceCents - floor(priceCents × discountPercent / 100)`.
3. **Invalid-input policy**: reject explicitly rather than silently continuing calculation.

### 2.1. A Version That Compiles Successfully Without Guaranteeing Correctness

```java
final class Pricing {
    static int finalPriceCents(int priceCents, int discountPercent) {
        return priceCents - (priceCents * discountPercent / 100);
    }
}
```

All operands are of type `int`; the program is completely valid in syntax and types. For `priceCents = 1_000`, `discountPercent = 20`, the result is `800` as expected.

However, there are at least two issues:

- **No input domain validation:** negative discount percentages, percentages over 100%, or negative prices are still computed.
- **Integer overflow before division:** the multiplication `priceCents * discountPercent` runs in `int` arithmetic. Java performs `int` arithmetic modulo 2³²; this kind of arithmetic overflow **does not automatically throw an exception**. For large prices and valid discount percentages, the intermediate product can overflow and produce an incorrect result.

For example, `priceCents = 2_000_000_000`, `discountPercent = 20`. Mathematically, the discount should be `400_000_000` and the final price `1_600_000_000`. But the mathematical product `40_000_000_000` far exceeds `Integer.MAX_VALUE`; the `int` expression can no longer represent that value accurately.

This is a particularly easy bug to miss: **small inputs yield the right answer, while large inputs yield the wrong answer without necessarily crashing**.

### 2.2. A Version That Complies with the Stated Contract

```java
final class Pricing {
    static int finalPriceCents(int priceCents, int discountPercent) {
        if (priceCents < 0) {
            throw new IllegalArgumentException("priceCents must be >= 0");
        }
        if (discountPercent < 0 || discountPercent > 100) {
            throw new IllegalArgumentException(
                "discountPercent must be between 0 and 100"
            );
        }

        // Cast before multiplying so multiplication is performed in long.
        long discountCents =
                ((long) priceCents * discountPercent) / 100;

        return priceCents - (int) discountCents;
    }
}
```

With the preconditions checked, the product of a non-negative `int` and a percentage of at most 100 does not exceed the `long` range. Because integer division truncates toward zero and the percentage is within 0–100, `0 <= discountCents <= priceCents`; casting `discountCents` back to `int` and the final subtraction are both safe under this contract.

Points to note:

- `(long) priceCents * discountPercent` **differs from** `(long) (priceCents * discountPercent)`. In the second expression, the `int` multiplication can already overflow before the cast happens.
- Choosing to round down is a **business rule explicitly stated in the specification**. If the application requires rounding to the nearest cent, the formula must change.
- If input values can exceed `int` or involve taxes/combined discounts, data types and calculations must be redesigned for actual requirements.

The fix can only be called "correct" **within the scope of this example's specification**. There is no single billing algorithm that is right for every sales system without knowing rounding policies, taxes, currencies, and other constraints.

## 3. Specifications Bridge Code and Expected Behavior

The compiler understands Java grammar and types; it **does not know** whether "20% off" applies before tax or not. To verify requirements, we must translate prose into observable/measurable propositions.

| Concept | Question to answer | Example with `finalPriceCents` |
| --- | --- | --- |
| **Precondition** | Which inputs are accepted? | Non-negative price, percentage in [0, 100] |
| **Postcondition** | If execution succeeds, what must the result satisfy? | Final price = original price − rounded-down discount |
| **Invariant** | What must always hold true at defined points? | On valid return paths, `0 <= result <= priceCents` |
| **Error behavior** | What do invalid inputs lead to? | Throw `IllegalArgumentException` |
| **Units and value range** | What unit are values measured in, and how large can they be? | Cents, type `int`, integer percentage |
| **Rounding rule** | How are fractional parts handled? | Integer floor division (for non-negative numbers) |

An **ambiguous** specification can make two different implementations both appear plausible. For example, "round the discount" could mean round down, round to nearest, or round according to currency rules. Reviewers and testers must confirm the policy before declaring the program correct.

### 3.1. "Correct per Specification" vs. "Correct on All Inputs"

A method might only be required to handle inputs satisfying its preconditions. In that case, distinguish:

- **Behavior on valid inputs:** must satisfy the published postconditions.
- **Behavior on invalid inputs:** must follow the error contract, or is unspecified if the API explicitly states so.

In this example, we **deliberately** chose a contract that rejects invalid inputs. That is a testable design decision. Do not implicitly assume every Java API must throw the exact same exception type.

### 3.2. One Correct Calculation Does Not Mean the Whole System Is Correct

A single calculation can be accurate while the system still fails because of:

- Calling the method at the wrong time or twice.
- Inconsistent currency or unit conversions.
- Incorrect access-control checks; users see unauthorized data.
- Unsynchronized transactions causing lost updates.
- Skipping business conditions in another component.

Thus, correctness also has a **scope**: an expression, a method, a class, a business flow, or the entire system.

## 4. What Does Static Analysis Help Detect?

Static analysis reads source code or bytecode without executing every concrete input. Java tools can combine abstract syntax trees (AST), control-flow graphs (CFG), dataflow analysis, and abstract interpretation to find risks beyond `javac`'s type checker.

### 4.1. Control-Flow Analysis: Which Paths Can Reach an Error?

Given the discount-checking code:

```java
if (discountPercent < 0 || discountPercent > 100) {
    throw new IllegalArgumentException();
}
long discount = ((long) priceCents * discountPercent) / 100;
```

The CFG has two main branches: out-of-range inputs go to `throw`, while inputs passing the guard reach the calculation. On the normal path after the guard, we can infer `0 <= discountPercent <= 100`.

If the guard were only `discountPercent < 0`, percentages greater than 100 would still have a path to the calculation. A tool can prove a **value-range** property if its model is accurate enough; however, it only knows "at most 100%" is required when that constraint is encoded in code, annotations, or analysis specifications.

### 4.2. Dataflow Analysis: Where Do Values and State Come From?

Suppose we have:

```java
int percentage = request.discountPercent();
int result = Pricing.finalPriceCents(price, percentage);
```

A tool must track `percentage` from the request source across the call to know whether a validation check has occurred. Security rules can track **untrusted** data from HTTP parameters to sensitive sinks such as SQL queries or system commands.

However, data coming from a request does **not automatically** make every computation wrong. The analyzer must know the specific property to prove. For price calculation, we care about **percentage range, overflow, and rounding rules**. For SQL, we care about whether untrusted data can alter the **SQL statement structure**.

### 4.3. Abstract Interpretation: Checking Many Values at Once

Instead of testing every `int` value, an analyzer can represent a set of values with an interval:

| Analysis point | Abstract interval for `discountPercent` | Notes |
| --- | --- | --- |
| Method entry | [−2³¹, 2³¹−1] | Nothing known beyond type `int` |
| After passing validation guard | [0, 100] | No negative or >100 percentages remain on the normal path |
| At `long` multiplication | Product within `long` range under price precondition | Can rule out `long` overflow if `priceCents >= 0` is also tracked |
| At result | [0, `priceCents`] | Requires reasoning about relationships among price, rate, discount, and result |

Not every tool can deduce the final relationship; simple interval analysis often loses relational information between variables. Tools with richer abstract domains or explicit contracts can do better, at higher analysis cost.

### 4.4. Bug-Finding Tools vs. Property-Proving Tools

- **Bug-pattern analysis:** flags potentially overflowing integer multiplication, `null` dereference, or suspicious API usage. A warning is a starting point for investigation.
- **Property checking:** attempts to prove properties such as "no overflow within valid input domains" or "every path to division has a non-zero denominator." Results must state their scope and assumptions.
- **Compiler analysis:** uses dataflow for language checks, constant propagation, or optimization. The compiler does not automatically know your business's discount formula.

Never conclude a program is correct just because there are no warnings. Static analysis can produce **false positives** when warning about an infeasible path and **false negatives** when missing bugs due to rule limits, library models, or analysis depth.

## 5. Examples Where "Valid" and "Correct" Are Easily Confused

### 5.1. Comparing `String` with `==`

```java
static boolean hasAdminRole(String role) {
    return role == "ADMIN";
}
```

Both syntax and types are valid. However, `==` compares **references**, not contents. If the requirement is to check whether the string has content `ADMIN`, a more appropriate way is:

```java
return "ADMIN".equals(role);
```

Sometimes `==` returns `true` due to string interning; tests using only literals can mask the bug. Conversely, if the requirement truly is object identity comparison, `==` may be the right choice. Business intent determines how to judge it.

### 5.2. Using Integer Division When a Decimal Result Is Wanted

```java
static double completionRate(int completed, int total) {
    return completed / total;
}
```

The division occurs between two `int` values **before** the result is converted to `double`. For 1/2, the result is `0.0`, not `0.5`. If a real-valued ratio is required and `total > 0`:

```java
static double completionRate(int completed, int total) {
    if (total <= 0) {
        throw new IllegalArgumentException("total must be positive");
    }
    return (double) completed / total;
}
```

Adding the `total > 0` check establishes the contract; casting before division fixes the arithmetic semantics bug. If the business domain also requires `0 <= completed <= total`, that should be checked as well.

### 5.3. Confusing Conditional Operators

```java
static boolean eligible(int age, boolean hasConsent) {
    return age >= 18 || hasConsent;
}
```

This is a well-typed boolean expression with deterministic behavior. But if the business rule is "at least 18 years old **and** has consent," the operator must be `&&`. The compiler does not know whether "and" or "or" is intended because both are valid in Java.

### 5.4. Counting Lines Right, Wrong on Security

```java
String sql = "SELECT id FROM accounts WHERE owner = '" + owner + "'";
```

The code can compile and return the right result for normal inputs, but concatenating untrusted values into SQL can open up SQL injection. With JDBC, parameterize the query:

```java
String sql = "SELECT id FROM accounts WHERE owner = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, owner);
    try (ResultSet rs = ps.executeQuery()) {
        // Process results...
    }
}
```

The `String` type does not itself mean "safe for SQL concatenation." Taint analysis can warn about a path from an untrusted data source to an SQL sink, yet you still need to understand the API and context before concluding.

## 6. Testing Turns Specifications into Behavioral Evidence

A test suite does not invent the "right answer." It requires a **test oracle**: an expected value or condition derived from the specification.

For the fixed `Pricing.finalPriceCents` method, a JUnit 5 test suite might include:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class PricingTest {
    @Test
    void appliesTwentyPercentDiscount() {
        assertEquals(800, Pricing.finalPriceCents(1_000, 20));
    }

    @Test
    void worksForLargeValidPrice() {
        assertEquals(
            1_600_000_000,
            Pricing.finalPriceCents(2_000_000_000, 20)
        );
    }

    @Test
    void handlesBoundaryPercentages() {
        assertEquals(999, Pricing.finalPriceCents(999, 0));
        assertEquals(0, Pricing.finalPriceCents(999, 100));
    }

    @Test
    void followsRoundingPolicy() {
        // floor(101 * 1 / 100) = 1 cent discount.
        assertEquals(100, Pricing.finalPriceCents(101, 1));
    }

    @Test
    void rejectsInvalidPercentage() {
        assertThrows(IllegalArgumentException.class,
            () -> Pricing.finalPriceCents(1_000, -1));
        assertThrows(IllegalArgumentException.class,
            () -> Pricing.finalPriceCents(1_000, 101));
    }

    @Test
    void rejectsNegativePrice() {
        assertThrows(IllegalArgumentException.class,
            () -> Pricing.finalPriceCents(-1, 10));
    }
}
```

These tests provide evidence **for the executed inputs**; they are not an automatic proof for all `int` values. To improve bug-finding capability, add boundary tests, large inputs, property-based testing, or property modeling.

For example, for all `priceCents >= 0` and `0 <= discountPercent <= 100`, we expect:

```text
0 <= finalPriceCents(priceCents, discountPercent) <= priceCents
finalPriceCents(priceCents, 0) == priceCents
finalPriceCents(priceCents, 100) == 0
```

Those are **testable properties**. However, these invariants are **not sufficient** to confirm the exact discount formula: an implementation that always returns 0 for every percentage still satisfies the range condition while being wrong in many scenarios. You must test the **formula or an independent oracle**, not just a few easy-to-satisfy invariants.

## 7. Four Sources of Evidence Should Complement Each Other

| Source | What can it guarantee/suggest? | What does it not guarantee on its own? |
| --- | --- | --- |
| **Java compiler** | Code satisfies Java's syntax, type, and compile-time constraints | Correct business results; no `int` overflow; absence of all runtime errors |
| **Static analysis tools** (PMD, SpotBugs, SonarJava, specialized checkers…) | Detects bug patterns, reasons about dataflow/paths, and verifies certain properties | No bugs outside rule scope; every warning is guaranteed to occur; all requirements are met |
| **Testing** (JUnit, integration, end-to-end…) | Actual behavior matches the oracle in executed scenarios | Correctness across all inputs, all paths, and all environments |
| **Code review + specification** | Whether the change's intent aligns with requirements, architecture, security, and context | That reviewers will spot every recurring bug pattern or rare branch |

Distinguish statuses when triaging warnings:

- **True positive:** an actual issue exists under the checked rule/property.
- **False positive:** the tool reports an issue, but the cited path or state is infeasible under valid conditions.
- **False negative:** an actual issue exists, but the tool fails to detect it.
- **Insufficient information:** cannot yet confirm the warning; need to check preconditions, annotations, data paths, or runtime environment.

A warning can be a false positive under an old model yet become a real bug when API call conditions change. When suppressing, document the justification and limit the scope. "Tests are green" is not enough to mark a warning as false.

## 8. Workflow for Applying This in a Java Project

### Step 1 — Clarify Requirements Before Writing or Modifying Code

Write down: valid inputs, expected outputs, edge cases, error policy, and environment assumptions. For sensitive values such as money and time, specify **units** and **rounding rules**.

### Step 2 — Let the Compiler Catch Language-Level Errors

Let the IDE or `javac` check syntax, types, definite assignment, name references, and access permissions. Do not try to write unit tests to prove that ill-typed Java code is rejected; the compiler already handles that.

### Step 3 — Add Static Analysis for Risks Beyond Type Checking

Select appropriate rules: nullness, arithmetic bugs, resource handling, security dataflow, API misuse. Source-code analysis can run before compilation depending on the tool; bytecode readers require generated `.class` files. Tie reports to rule IDs, locations, and path-explanation details where available.

### Step 4 — Build Tests from Specifications, Especially Edge Cases

Test normal inputs, extreme values, invalid inputs, conditional branches, and system interactions. For price calculation, a small case like 1,000 cents does not substitute for 2 billion cents; for SQL queries, normal data does not substitute for trust-boundary tests.

### Step 5 — Integrate Build/CI and Review

With Maven, a common command is:

```bash
mvn -B clean verify
```

This command runs the lifecycle phases and the plugins configured/bound to them. It **does not automatically enable every static analysis tool**. Goals, quality thresholds, and failure conditions must be configured in `pom.xml` or the Gradle equivalent. On pull requests, reviewers examine the diff, new warnings, test results, and business rationale.

### Step 6 — Verify Results After Fixing

A change should only be considered resolved when:

1. The **requirement** and root cause are clearly understood.
2. The fix addresses the root cause, rather than merely silencing a warning.
3. Regression tests or evidence appropriate to the defect type exist.
4. Re-running analysis shows no remaining related finding, or exceptions have documented justification.
5. Reviewers confirm expected behavior and significant side effects.

## 9. Self-Check Exercises

### Exercise 1 — Distinguish Syntax, Type, and Behavioral Errors

Consider three snippets:

```java
// A
int count = 3

// B
int count = "3";

// C
int count = 3;
int average = 10 / (count - 3);
```

**Question:** which snippet has a syntax error, which has a type error, and which risks a runtime error?

**Suggested answer:** A is missing `;`, so it is a syntax error. B has a type error (`String` → `int`). C is valid in syntax/types, but the division has a 0 denominator at runtime, causing `ArithmeticException`.

### Exercise 2 — Passing Tests Does Not Guarantee Meeting Requirements

A discount function passed `finalPriceCents(1_000, 20) == 800`, but has not been tested with large prices, negative rates, or 100%.

**Question:** can we conclude the function meets the specification? What additional evidence is needed?

**Suggested answer:** cannot conclude yet. Need boundary tests, invalid input tests, confirmation of the rounding policy, and overflow analysis; property-based testing with an independent oracle can also be added.

### Exercise 3 — Which Properties Can a Tool Prove?

```java
static int half(int value) {
    if (value < 0) {
        throw new IllegalArgumentException();
    }
    return value / 2;
}
```

**Question:** what property can a static analyzer infer on the return path? Can it assert this is the business-correct formula?

**Suggested answer:** upon reaching the division, `value >= 0`; the constant denominator 2 is non-zero, so there is no risk of division by 0. However, if the actual requirement is rounding up instead of down, the current integer division may be wrong. An analyzer can only assert what has a corresponding model or specification.

### Exercise 4 — Warnings and Contracts

A tool warns about a `null` dereference in a method. The development team says "the method only ever receives non-`null` objects," yet the API contract has no annotations and performs no input checks at the boundary.

**Question:** is this definitely a false positive? What are the possible resolutions?

**Suggested answer:** not yet. Must prove the precondition is upheld at all relevant call sites, add appropriate annotations/contracts if the ecosystem supports them, or add checks at the API boundary. Only suppress with solid evidence and clear documentation of the reason.

## 10. Takeaways

- **Valid syntax** means code follows Java grammar; **valid types** means code satisfies the corresponding compile-time rules.
- **Runtime behavior** answers what the program actually does; **requirements correctness** answers whether that is what the system needs.
- A program that **compiles** can still miscalculate due to overflow, rounding, wrong operators, `==` on strings, missing guards, or security flaws.
- Business correctness cannot be judged without **specifications for inputs, outputs, boundary conditions, and error behavior**.
- **Static analysis** helps find issues the compiler is not required to reject; **testing** confirms executed behaviors; **review** ties technical evidence to business intent.
- Meaningful conclusions must state the **property, scope, and assumptions**. "No warnings" or "green tests" is not a certificate that the system meets every requirement.

Effective practice moves from **specification → valid code → risk analysis → behavioral testing → contextual review → CI re-verification**. This workflow separates code that is merely *accepted by the language* from code that *actually performs the job it was assigned*.
