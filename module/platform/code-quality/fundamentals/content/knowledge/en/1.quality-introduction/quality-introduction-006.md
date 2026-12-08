# Intrinsic Quality and Observable Behavior

A program can run correctly today yet be very difficult to modify tomorrow. Conversely, neatly structured source code can still return wrong results or corrupt data. To evaluate software quality thoroughly, we need to distinguish the **intrinsic quality** (*internal quality*) of how a system is built from the **observable behavior** when the system runs.

In *Code Quality Fundamentals*, this distinction helps answer two different questions:

1. **What does the system do, and what do users or other systems observe?**
2. **How is the system organized, and is understanding, testing, and modifying it easy and safe?**

The two perspectives are closely related, yet cannot substitute for one another.

## 1. Two Core Concepts

### 1.1. What Is Intrinsic (Internal) Quality?

**Intrinsic quality** (*internal quality*) is the quality of software structure and implementation, primarily manifested when developers read, test, maintain, or extend the system. Commonly examined aspects include:

| Aspect | Check Question | Common Signs |
| --- | --- | --- |
| Readability | Can a newcomer understand the purpose of the code? | Meaningful names, easy-to-follow flow, little noise |
| Modularity | Does each component have a reasonably clear responsibility? | Sensible separation between computation, storage, and external communication |
| Cohesion | Do parts within a module serve a single purpose together? | Classes with few unrelated responsibilities |
| Coupling | Does editing one component trigger unexpected changes elsewhere? | Controlled dependencies, clear interfaces |
| Testability | Can key rules be isolated for verification? | Few hidden dependencies on time, network, or global state |
| Changeability | Can requirements be modified while controlling impact? | Centralized rules, low logic duplication, few tangled branches |

These are not numbers that can be summed into an exact score for every project. For example, a short function is not necessarily easier to understand than a long one; extracting more classes may reduce coupling or create needless fragmentation. You must examine whether the structure serves the system's actual needs.

### 1.2. What Is Observable Behavior?

**Observable behavior** is what an actor can perceive when interacting with software across a **defined boundary**. The actor may be a user, an API caller, an integrated system, a test suite, or operations.

Depending on the boundary under consideration, behavior may include:

- Return values, screen content, HTTP status codes, and response payloads.
- Perceivable errors or exceptions, including error types and messages if they belong to the communication contract.
- External effects: database writes, notifications sent, files created, events emitted, calls to other services.
- Order and count of side effects, when that matters to the observer.
- Measurable properties such as latency, resource usage, availability, and security, when tied to system requirements or commitments.

A **behavioral contract** describes the input conditions, outputs, errors, and side effects a component commits to. Not every observable detail is automatically a commitment. For example, internal log format can change freely in an application, yet becomes a critical interface if a monitoring system parses logs based on that format.

### 1.3. Key Differences

| Criterion | Intrinsic Quality | Observable Behavior |
| --- | --- | --- |
| Focus | How it is organized and implemented | Results and side effects during execution |
| Typical evaluators | Developers, maintainers, reviewers | Users, integrated systems, QA, operations |
| Example issues | Duplicated logic, vague naming, cyclic dependencies, hard-to-test functions | Wrong billing, API returning wrong error codes, duplicate order writes |
| How evidence is gathered | Code reading, design review, static analysis, trial edits | Behavioral tests, integration tests, performance measurement, monitoring |
| Expected outcome | Understandable and safe to evolve | Performs right against requirements under defined conditions |

**Key point:** Two versions can produce identical observable results yet differ in intrinsic quality. At the same time, two cleanly written versions can still differ in correctness.

## 2. Java Example: Same Behavior, Different Implementation

Suppose a store has the following shipping fee rule:

- Negative order subtotal is invalid input.
- Orders of **500,000 VND** or more qualify for free shipping.
- Other valid orders incur a **30,000 VND** shipping fee.

The first version implements the rule accurately, yet has meaningless variable names, literal numbers directly in expressions, and an unnecessary nested branch.

**Version A**

~~~java
public final class ShippingFeeCalculator {
    public int calculate(int amount) {
        if (amount >= 0) {
            int result = 30_000;
            if (amount >= 500_000) {
                result = 0;
            }
            return result;
        }
        throw new IllegalArgumentException("Subtotal must be non-negative");
    }
}
~~~

**Version B**

~~~java
public final class ShippingFeeCalculator {
    private static final int FREE_SHIPPING_FROM_VND = 500_000;
    private static final int STANDARD_SHIPPING_FEE_VND = 30_000;

    public int calculate(int subtotalVnd) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Subtotal must be non-negative");
        }

        return subtotalVnd >= FREE_SHIPPING_FROM_VND
                ? 0
                : STANDARD_SHIPPING_FEE_VND;
    }
}
~~~

In Version B:

1. *subtotalVnd* shows that the input represents a monetary amount and currency unit.
2. Constants express the business meaning of the free-shipping threshold and standard fee.
3. Invalid input validation is handled up front, making the main path less nested.
4. Fee selection becomes a single expression, easy to cross-check against the rule.

This is an **intrinsic quality improvement** within the scope of the example: the code is easier to read and easier to locate where rules are edited. Do not infer that every use of a ternary operator or every extracted constant makes code better; the value lies in clarity within context.

Both versions share the same behavior under the stated contract:

| Input (*subtotalVnd*) | Version A Output | Version B Output |
| ---: | ---: | ---: |
| -1 | Throws *IllegalArgumentException* | Throws *IllegalArgumentException* |
| 0 | 30,000 VND | 30,000 VND |
| 499,999 | 30,000 VND | 30,000 VND |
| 500,000 | 0 VND | 0 VND |
| 500,001 | 0 VND | 0 VND |

The exception message is also preserved across both versions. Whether preserving the exact message is necessary depends on the real contract; here it ensures a full comparison.

### A Tiny Change Can Break Behavior

Suppose in Version B a developer accidentally changes the condition:

~~~java
return subtotalVnd > FREE_SHIPPING_FROM_VND
        ? 0
        : STANDARD_SHIPPING_FEE_VND;
~~~

The code remains short and readable, yet an order of **exactly 500,000 VND** gets charged a fee. Changing a single symbol from *greater than or equal to* to *greater than* introduced a *behavioral regression*.

Therefore, **clean code does not prove code is right**. The goal when improving structure is to raise intrinsic quality **while preserving the behavioral contract** within the change scope.

## 3. Pinpointing Exactly What Must Be Preserved

Saying "does not change behavior" only makes sense when you know **who observes**, **through which interface**, and **what has been committed to**.

For example, when refactoring an order-creation service, comparing only returned HTTP codes is not enough. You must also identify:

| Aspect | Specific Questions |
| --- | --- |
| Response values | Do total amount, order ID, and status follow the same rules? |
| Data validation | Are missing, malformed, or duplicate inputs still handled properly? |
| Persistent effects | Is the order saved once with accurate data? |
| Impact on other systems | Are order events or emails sent under the right conditions? |
| Error handling | When saving fails, does the system avoid leaving partial data behind? |
| Non-functional conditions | Do latency, access control, and consistency still meet requirements? |

Some details should not be frozen arbitrarily: variable names, how functions are split, or the order of purely intermediate computations are usually implementation details. By contrast, event emission order can be observable behavior if consumers rely on that ordering.

Equivalence can be stated pragmatically:

> Given identical inputs and environmental conditions within the committed scope, two versions are considered behaviorally equivalent when key observations at the chosen boundary satisfy the same contract.

This does not require both versions to have the same line count, algorithm, or internal data representation. Nor does it mean any runtime or side-effect difference can be ignored.

## 4. Behavioral Testing and Intrinsic Quality Review Complement Each Other

### 4.1. Tests Verify Observable Examples

For the shipping fee problem, JUnit 5 can test typical cases and boundary values:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator =
            new ShippingFeeCalculator();

    @ParameterizedTest
    @CsvSource({
        "0, 30000",
        "499999, 30000",
        "500000, 0",
        "500001, 0"
    })
    void calculatesFeeAccordingToThreshold(
            int subtotalVnd,
            int expectedFeeVnd
    ) {
        assertEquals(expectedFeeVnd, calculator.calculate(subtotalVnd));
    }

    @Test
    void rejectsNegativeSubtotal() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> calculator.calculate(-1)
        );
        assertEquals("Subtotal must be non-negative", error.getMessage());
    }
}
~~~

These tests provide repeatable evidence that key behaviors remain intact. The 500,000 VND boundary value is especially useful because it catches swapping the comparison operator. Still, **testing alone cannot prove two programs equivalent for every input and environment**; confidence depends on test case quality and contract understanding.

For systems with databases or integrations, unit tests are not enough to check all side effects. Combine appropriate test levels: component tests, API contract tests, integration tests, and end-to-end business flows.

### 4.2. Evaluating Intrinsic Quality Requires Different Evidence

All-green tests do not directly answer questions like:

- Is the shipping fee rule duplicated in multiple places?
- Does one small change force edits across dozens of classes?
- Do method names mislead readers about the business domain?
- Can the rule be tested without booting the entire infrastructure?

To assess those issues, you need code reading, design reviews, and observing how changes propagate. Static analysis tools can help spot duplicated code, complexity, or suspicious dependencies, yet warning counts are **signals to inspect**, not absolute verdicts on design quality.

A strong test suite can coexist with a hard-to-maintain design; a clean structure can also coexist with untested business bugs.

## 5. Refactoring, Bug Fixing, and Feature Changes

These three types of work have distinct goals:

| Activity | What Should Change | What Must Be Controlled |
| --- | --- | --- |
| **Refactoring** | Internal structure: names, functions, modules, dependencies | Preserve behavior covered by the current contract |
| **Bug fix** | Current behavior that violates requirements | Change only wrong outcomes and avoid regressions on right ones |
| **Feature development** | Add or adjust behavior per new requirements | Maintain compatibility in areas not intentionally altered |

Examples:

- Renaming *amount* to *subtotalVnd* and moving the free-shipping threshold into a constant is refactoring.
- Fixing a faulty *greater than* condition to *greater than or equal to* per existing rules is a bug fix.
- Changing the free-shipping threshold from 500,000 to 600,000 VND for a new policy is a feature change.

In practice, one branch of work may contain all three changes. When it does, clarify goals and provide test evidence suited to each part, avoiding calling every edit a "refactor" to skip behavioral checks.

## 6. Common Misunderstandings

**"Running correctly is good enough."** A program can return right outputs while containing duplicated logic, tangled dependencies, and hidden rules. These issues raise the cost and risk of future changes even before users see a bug.

**"Clean code is definitely right."** Sensible naming and separation aid reasoning, yet do not guarantee business rules, access checks, or math are accurate. The 500,000 VND threshold bug above illustrates this.

**"Behavior is just the return value."** An API can return the right response while writing data twice or sending two emails. Those side effects are also observable behavior at integration boundaries.

**"All implementation details are unobservable."** If reordering steps slows a transaction past its SLA, or altering log lines breaks an alerting system relying on them, the effect extends beyond purely internal structure.

**"More classes and design patterns mean higher intrinsic quality."** Misplaced abstraction makes code harder to search and modify. Choose separation based on responsibilities, expected volatility, and testing needs.

## 7. Practical Workflow When Improving Code

When improving the intrinsic quality of a working component:

1. **State the current contract clearly:** valid inputs, outputs, errors, side effects, and significant constraints.
2. **Identify risk points:** boundary values, empty data, integration errors, concurrency cases, or irreversible effects.
3. **Create behavioral evidence:** add or review tests reflecting requirements. Record non-functional metrics if the work risks affecting them.
4. **Make a purposeful structural improvement:** rename, reduce duplication, separate responsibilities, or simplify control flow to address a specific internal issue.
5. **Re-verify:** run relevant tests, review external differences, and inspect static analysis results. When needed, re-measure performance and run integration checks.
6. **Judge outcomes by real changeability:** does the new code make rules easier to find, explain, edit, and test?

Do not treat line-count reduction, test coverage percentage, or static warning counts as the sole goal. They help when supporting a judgment grounded in contracts and specific context.

## 8. Practice Scenario

An account registration system always returns HTTP 201 after creating a user. The team replaces one long method with several small, clearly named methods. API tests still confirm status 201 and the same JSON structure. After deployment, every registration sends two welcome emails.

**Try answering:**

1. Where might intrinsic quality have improved?
2. What observable behavior changed?
3. Why did checking only HTTP 201 and JSON content miss the bug?
4. What evidence should be added before the next edit?

**Comparison hints:** Splitting methods may improve readability and separation of responsibilities, though actual design review is needed to confirm. Sending two emails instead of one is a behavioral change at the mail-service boundary. Tests observing only the API response missed side effects. Add integration tests or tests with a fake email gateway to verify send count, send conditions, and error handling.

## 9. Key Takeaways

- **Intrinsic quality** answers whether the system is easy to understand, test, and modify safely.
- **Observable behavior** answers what the system actually returns and what side effects it produces within the contract.
- **Good refactoring** improves internal organization while preserving behavioral commitments; **good testing** catches drift, yet does not replace reviewing intrinsic quality.
- **Software quality requires both perspectives:** meeting current requirements and retaining the ability to meet future ones.
