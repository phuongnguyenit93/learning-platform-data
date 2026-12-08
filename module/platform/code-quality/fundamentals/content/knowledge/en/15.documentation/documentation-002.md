# Explaining Purpose, Scope, and Usage

> **Chapter:** Documentation  
> **Module:** CODE_QUALITY_FUNDAMENTALS — Understanding the properties that determine whether source code is reliable, understandable, and easy to change.

A Java class with a clear name and readable source code tells others **what it is doing**, but does not necessarily tell them **why the component exists, in which situations it should be used, and what lies outside its responsibilities**. Without that information, consumers may call a method syntactically correctly yet semantically wrong: using current shipping fees to recalculate an old invoice, passing pre-discount totals instead of post-discount totals, or treating an exception as a successful outcome.

**Good technical documentation needs to explain three core things: purpose (*why*), scope (*what and boundaries*), and usage (*how*).** Documentation does not replace source code or tests; it supplies the context, guarantees, and guidance that readers cannot easily deduce completely from statements alone. When key information is placed in the right location and updated alongside the software, code becomes **more understandable, reliable, and easier to change**.

After this lesson, you will be able to:

- Write a purpose description grounded in a specific problem and user group, rather than merely repeating the class name.
- Define responsibilities, inputs, outputs, applicability conditions, and **what is not supported**.
- Present usage workflows with verifiable Java examples, accompanied by error conditions and edge cases.
- Choose where to place information: Javadoc, module README/guides, technical decision records, or operational runbooks.
- Evaluate whether documentation helps newcomers use a component **correctly the first time** and helps maintainers make changes on a solid basis.

## 1. Three Questions Documentation Must Answer

Imagine you are tasked with integrating a shipping fee calculation library into the checkout flow. You find:

```java
long calculateFeeVnd(long amountVnd, boolean express);
```

This signature shows the return value is a `long`, but leaves unanswered:

- Is `amountVnd` the subtotal **before** or **after** discounts? Does it include taxes and other fees?
- Is the library meant for **new quotes** or allowed to recalculate finalized orders?
- Which regions are supported? How is the express delivery fee determined?
- How are negative inputs, unknown delivery types, or integer overflows handled?
- Does the function only compute, or does it also persist data or call external services?

Describing purpose, scope, and usage answers three layers of questions:

| Information Layer | Questions Readers Want Answered | What Should Be Documented |
| --- | --- | --- |
| **Purpose** | Why was the component created, and whose problem does it solve? | Context, need, desired outcome, design principles |
| **Scope** | What does the component guarantee, and what does it not guarantee? | Responsibilities, data types, rules, assumptions, limits, dependencies |
| **Usage** | How to use it properly and recognize misuse? | Prerequisites, call examples, results, errors, tests, integration notes |

Documentation that merely says "this is the shipping fee calculation class" **repeats the class name** without explaining its purpose. Documentation containing only a code snippet without stating applicability conditions can produce an example that is **right for sample data yet wrong for real data**.

> **Principle:** Quality documentation helps readers make accurate decisions at the usage boundary, not just find method names.

## 2. Writing Purpose: Explain "Why", Not Just "What"

### 2.1. Purpose Should Connect to a Need and an Outcome

Two ways to describe the same component:

**Unhelpful description:**

> `ShippingFeePolicy` has methods to calculate shipping fees.

**Clearer purpose description:**

> `ShippingFeePolicy` provides a single place to apply shipping fee rules for **new order quotes**. Checkout and preview screens use the same calculation to prevent fee discrepancies. The component only performs the calculation; confirming and persisting the finalized fee belongs to the order creation workflow.

The second description reveals **why it exists** (preventing diverging fee calculations), **who uses it** (checkout and preview screens), **its limit** (new quotes), and **its responsibility boundary** (does not save invoices).

A short sentence template you can use:

```text
[Component name] helps [target users / consuming components]
achieve [goal] in [context]
by providing [core capability], in order to avoid/achieve [meaningful outcome].
```

Example:

> `OrderPermissionChecker` allows the API layer to verify order read permissions before returning data, preventing unauthorized access to orders not owned by the caller.

Do not phrase purpose as a promise beyond the component's responsibility. For instance, a class checking permissions against an authenticated identity cannot by itself guarantee that **the entire application is secure** if other endpoints bypass the check.

### 2.2. When Should Rationale for a Solution Be Recorded?

There are decisions not obvious from code, such as:

- Using `long` to represent amounts in VND instead of `double`.
- Avoiding network calls during fee calculation because checkout needs a fast, independently testable calculation path.
- Storing the finalized fee on the order because the current policy may change later.
- Using immutable data so calculations are not affected by global state.

Such rationale should be recorded where maintainers can find it, especially when someone making an edit might accidentally "simplify" away an invariant. However, there is no need to turn every ordinary syntax choice into a long decision document.

## 3. Writing Scope: State Both What Is Supported and What Is Not

A clear scope should describe **responsibilities**, **data boundaries**, **applicability conditions**, and **dependencies**. In particular, an **out of scope** (*non-goals*) section prevents misuse even when an API name looks fitting.

For the hypothetical shipping fee policy:

| Aspect | In Scope | Out of Scope |
| --- | --- | --- |
| **Intended use** | Shipping fee quotes for new orders | Recalculating fees on historical invoices |
| **Delivery modes** | `STANDARD` and `EXPRESS` | Undefined modes such as international shipping |
| **Calculation basis** | Merchandise subtotal **after discount**, in VND | Pre-discount totals or totals already including other fees |
| **Fee rules** | Standard 30,000 VND, free from 500,000 VND; express 50,000 VND | Taxes, handling fees, insurance, and region-specific discounts |
| **Side effects** | None; only produces a result | Saving orders, charging payments, sending notifications |
| **Invalid inputs** | Throws exceptions per contract | Silently coercing bad values to 0 to continue |

The numbers in the table are **illustrative lesson rules only**, not the real policy of any organization.

### 3.1. Scope Must Also Clarify Data and Units

Two variables with the same type `long` can carry completely different meanings:

```java
long subtotalVnd;
long subtotalAfterDiscountVnd;
```

If the API requires the second value yet the caller passes the first, the code still compiles. Documentation must state **data semantics**. Good parameter names help, but sometimes only documentation can fully explain how a value is computed and when it is finalized.

Similarly, for dates/times, specify timezone and effective-date rules; for percentages, distinguish `0.15` from `15`; for identifiers, clarify whether they belong to a user, order, or transaction.

### 3.2. Scope Boundaries Prevent Wrong Dependencies

If a fee calculation function is documented as **stateless / non-mutating**, consumers may call it repeatedly for previews before creating an order. If a developer later adds `orderRepository.save(...)` inside the function, that is no longer a harmless internal change: the side-effect contract has changed.

When writing scope, ask: **what is the caller allowed to assume without opening the internal code?** Those meaningful assumptions must be published and tested accordingly.

## 4. End-to-End Java Example: A Clear Contract for Shipping Policy

We will use a minimal Java version that is sufficient to illustrate Javadoc, usage examples, and boundaries:

```java
// ShippingFeePolicy.java
import java.util.Objects;

/**
 * Calculates shipping fees for new quotes under the illustrative policy.
 *
 * <p>Input is the merchandise subtotal after discounts, in VND. This class
 * performs no I/O and mutates no external state. Finalized fees on historical
 * orders must be read from transaction records.</p>
 */
public final class ShippingFeePolicy {
    private static final long STANDARD_FEE_VND = 30_000L;
    private static final long EXPRESS_FEE_VND = 50_000L;
    private static final long FREE_STANDARD_THRESHOLD_VND = 500_000L;

    public enum DeliveryMode {
        STANDARD,
        EXPRESS
    }

    public static final class ShippingQuote {
        private final long subtotalAfterDiscountVnd;
        private final long shippingFeeVnd;
        private final long totalVnd;

        private ShippingQuote(long subtotalAfterDiscountVnd,
                              long shippingFeeVnd,
                              long totalVnd) {
            this.subtotalAfterDiscountVnd = subtotalAfterDiscountVnd;
            this.shippingFeeVnd = shippingFeeVnd;
            this.totalVnd = totalVnd;
        }

        public long getSubtotalAfterDiscountVnd() {
            return subtotalAfterDiscountVnd;
        }

        public long getShippingFeeVnd() {
            return shippingFeeVnd;
        }

        public long getTotalVnd() {
            return totalVnd;
        }
    }

    /**
     * Produces a quote in VND for a new order.
     *
     * @param subtotalAfterDiscountVnd merchandise subtotal after discounts,
     *                                 non-negative and excluding shipping fee
     * @param mode supported delivery mode; must not be null
     * @return quote containing merchandise subtotal, shipping fee, and total payable
     * @throws IllegalArgumentException if subtotal is negative
     * @throws NullPointerException if mode is null
     * @throws ArithmeticException if adding the fee overflows long
     */
    public ShippingQuote quote(long subtotalAfterDiscountVnd,
                               DeliveryMode mode) {
        if (subtotalAfterDiscountVnd < 0L) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        Objects.requireNonNull(mode, "mode");

        long shippingFeeVnd = calculateShippingFeeVnd(
                subtotalAfterDiscountVnd, mode);
        long totalVnd = Math.addExact(
                subtotalAfterDiscountVnd, shippingFeeVnd);

        return new ShippingQuote(
                subtotalAfterDiscountVnd, shippingFeeVnd, totalVnd);
    }

    private static long calculateShippingFeeVnd(long subtotalVnd,
                                                DeliveryMode mode) {
        if (mode == DeliveryMode.EXPRESS) {
            return EXPRESS_FEE_VND;
        }
        return subtotalVnd >= FREE_STANDARD_THRESHOLD_VND
                ? 0L
                : STANDARD_FEE_VND;
    }
}
```

The code reflects intentional choices:

1. **Names and parameters** clarify that the subtotal is measured **after discounts**.
2. **The `DeliveryMode` type** restricts supported delivery modes in the example.
3. **`ShippingQuote`** returns three fields with clear units so callers do not have to guess whether the fee has already been added to the total.
4. **Exceptions** represent invalid input conditions or integer overflow during addition.
5. **No I/O calls** inside the calculation method; this is part of the contract, not merely a performance choice.
6. **Javadoc documentation** explains the purpose for new quotes and the boundary with historical data.

All parts of the class are shown in one Java example. When placed in a project with packages, declare the package and organize files according to project conventions; this example requires no external libraries beyond the JDK.

## 5. Writing "Usage": Examples Need Enough Context to Get It Right

Useful documentation needs to tell newcomers **where to instantiate objects, which inputs to prepare, how to call the API, and what the result means**. Example:

```java
ShippingFeePolicy policy = new ShippingFeePolicy();

// Order with merchandise worth 600,000 VND and a 100,000 VND discount.
long subtotalAfterDiscountVnd = 600_000L - 100_000L;

ShippingFeePolicy.ShippingQuote quote = policy.quote(
        subtotalAfterDiscountVnd,
        ShippingFeePolicy.DeliveryMode.STANDARD);

System.out.println(quote.getShippingFeeVnd()); // 0
System.out.println(quote.getTotalVnd());       // 500000
```

This example contains the necessary meaningful elements:

- **Where the input comes from:** the 500,000 VND value is the merchandise amount **after discounts**, not the pre-promotion amount.
- **How to call it:** instantiate `ShippingFeePolicy`, pass the amount and delivery mode.
- **Expectation:** right at the threshold, standard shipping fee is `0`, and total payable equals the post-discount merchandise amount.
- **Scope:** this is a quote; the example does not save an order, charge payment, or issue an invoice.

### 5.1. Show Examples Not to Use as Well

A **semantically wrong** example that still compiles:

```java
long subtotalBeforeDiscountVnd = 600_000L;
long discountVnd = 100_000L;

// Wrong: passing pre-discount subtotal to an API expecting post-discount.
ShippingFeePolicy.ShippingQuote quote = policy.quote(
        subtotalBeforeDiscountVnd,
        ShippingFeePolicy.DeliveryMode.STANDARD);
```

At 600,000 VND, the snippet above still yields a fee of `0` like the valid case, making the data-passing bug **hard to spot if you only check the fee**. Yet the total payable is computed as 600,000 VND instead of 500,000 VND.

The **correct** example:

```java
long subtotalAfterDiscountVnd =
        subtotalBeforeDiscountVnd - discountVnd;

ShippingFeePolicy.ShippingQuote quote = policy.quote(
        subtotalAfterDiscountVnd,
        ShippingFeePolicy.DeliveryMode.STANDARD);
```

In a real application, discount calculation must follow its own contract, such as `discountVnd >= 0` and not exceeding the pre-discount subtotal. The example here focuses on the **data boundary of the quoting API**, not building an entire promotion engine.

### 5.2. Scenario Table to Highlight Boundary Cases

| Input | Mode | Shipping Fee | Total VND / Outcome |
| --- | --- | ---: | --- |
| 499,999 VND after discount | `STANDARD` | 30,000 | 529,999 |
| **500,000 VND** after discount | `STANDARD` | **0** | 500,000 |
| 600,000 VND after discount | `EXPRESS` | 50,000 | 650,000 |
| -1 VND after discount | `STANDARD` | — | `IllegalArgumentException` |
| 100,000 VND after discount | `null` | — | `NullPointerException` |
| `Long.MAX_VALUE` VND | `EXPRESS` | — | `ArithmeticException` from total overflow |

Documentation writers do not need to list every possible value; choose cases that explain **important behavior, boundaries, and easily misunderstood errors**. The numbers in the table match the illustrative policy stated earlier.

## 6. Errors and Limits Must Be Documented in Usage

Guides that only describe the happy path leave users unsure what to do when an operation fails. For the quoting example:

| Scenario | API Behavior | Appropriate Caller Reaction |
| --- | --- | --- |
| Negative amount | `IllegalArgumentException` | Review input data; do not silently coerce to 0 |
| Delivery mode is `null` | `NullPointerException` | Fix data or integration bug; do not implicitly pick another mode |
| Total exceeds `Long.MAX_VALUE` when adding fee | `ArithmeticException` | Report quote calculation failure; do not use an overflowed total |
| Valid input | Returns `ShippingQuote` | Use fee and total according to published semantics |

Do not guide callers to do this:

```java
try {
    return policy.quote(amountVnd, mode).getTotalVnd();
} catch (Exception ignored) {
    return 0L; // Never use a valid value to mask a failure.
}
```

If 0 VND means "nothing to pay", that handling turns a failure into a fake success. Documentation must clarify **which errors are input errors**, **which errors callers can handle**, and **what must not be assumed**.

At HTTP or payment boundaries with side effects, also document timeouts, unknown states, retries, and idempotency when applicable. In this example, `ShippingFeePolicy` is a local computation with **no network calls**, so do not invent timeout mechanics in this class's contract.

## 7. Place Documentation Where Readers Can Find It

Not every piece of information should be crammed into one long README, nor should every method carry pages of Javadoc. Choose placement based on **who the reader is and when they need the information**.

| Information Type | Usually Appropriate Location | Purpose |
| --- | --- | --- |
| Module purpose, responsibilities, and scope | README or module overview page | Newcomers learn why the module exists and when to use it |
| Instantiation and usage examples | README / integration guide | Users quickly call the component correctly |
| Parameters, return values, exceptions, and API side effects | Javadoc or API docs near the signature | Callers understand the contract without reading the implementation |
| Rationale for key design decisions, alternatives | ADR (*Architecture Decision Record*) or decision notes | Maintainers know why a solution was chosen and when to revisit it |
| Configuration, deployment, operations, troubleshooting | Runbook / operations guide | Operators respond safely |
| Important rules and boundary cases | Well-named tests and linked specs | Protects behavior when code changes |

Documentation can exist in multiple places at **varying levels of detail**: the README summarizes purpose and links to detailed Javadoc; ADRs preserve decision rationale; tests verify concrete behavior. Avoid copying the same policy into multiple **unmanaged independent** descriptions, because they will drift apart when the policy changes.

### 7.1. Javadoc: Contract Close to the Method

Example of a useful Javadoc:

```java
/**
 * Calculates shipping fee for a new quote.
 *
 * @param subtotalAfterDiscountVnd merchandise subtotal after discounts,
 *                                 excluding fee, in VND, non-negative
 * @param mode supported delivery mode, non-null
 * @return non-negative shipping fee, in VND
 * @throws IllegalArgumentException if amount is negative
 * @throws NullPointerException if mode is null
 */
long calculateFeeVnd(
        long subtotalAfterDiscountVnd,
        DeliveryMode mode);
```

In this abbreviated signature example, `DeliveryMode` is assumed to be declared in an appropriate scope. If a library exposes complex return types, Javadoc should also explain immutability, data ownership, side effects, or errors from external dependencies.

Javadoc should state **what the caller needs to rely on**, not narrate each line of the algorithm. For instance, "adds the fee and returns" fails to mention integer overflow; whereas documenting `ArithmeticException` can be very important for consumers.

### 7.2. README: Entry Point for Newcomers

A good README generally answers: what the module does, environment prerequisites, how to run the shortest example, major limits, and where to view the detailed contract.

A **template** layout example, not real installation commands for an existing library:

```markdown
# Shipping Fee Policy

## Purpose
Consistently calculates shipping fees for new order quotes.

## Scope
- Supports STANDARD and EXPRESS.
- Input is merchandise subtotal after discounts, in VND.
- Does not save orders, collect payment, or recalculate historical invoices.

## Getting Started
Instantiate ShippingFeePolicy and call quote(amountVnd, mode).
See the Java example in the "Usage" section.

## Error Handling
Negative value: IllegalArgumentException.
null mode: NullPointerException.
Overflow: ArithmeticException.

## References
See ShippingFeePolicy Javadoc and the fee rule test suite.
```

A README can link to project-appropriate detailed pages. Do not include **unverified** environment URLs, build commands, or configuration details just to make the documentation look complete.

### 7.3. ADR: Preserving Rationale Hard to Infer From Code

If the team chooses to calculate fees with pure local logic instead of calling a remote service, a short ADR can record:

```text
Decision: Quote component calculates fees locally from provided policy.
Rationale: Reduce network dependency when showing quotes; easy boundary testing.
Consequences: Must version-control the policy across multi-service releases.
Does not apply to: Finalized fees stored in historical invoices.
Revisit conditions: Policy becomes dependent on real-time data.
```

This is an example of **a hypothetical decision**, not an existing decision in the project. Recording both *consequences* and *revisit conditions* helps maintainers understand the trade-offs rather than treating the design as eternal truth.

## 8. Documentation Must Answer Each Reader Group

The same component is used by multiple roles:

| Reader | What Do They Need Most? | What Should Documentation Help Them Do? |
| --- | --- | --- |
| Integrating developer | Input conditions, return types, errors, call examples | Call it correctly without reading internal code |
| Reviewer | Business goal, assumptions, limits, and side effects | Verify implementation against the contract |
| Maintainer | Design rationale, rule ownership, impact of changes | Edit in the right place without breaking callers |
| Tester | Success cases, boundary conditions, exceptions | Write expectations independent of the algorithm |
| Operator | Configuration, error signals, how to gauge impact | Detect and handle incidents within supported scope |

You do not need a separate long document for each role if the information is clearly organized. However, if the README only lists run commands and Javadoc only echoes method names, every reader group still has to guess critical information.

### 8.1. Testing Documentation From an Unfamiliar Reader's Perspective

A very practical test: hand the documentation to a colleague **who was not involved in writing the component**, and ask them to use it for one valid scenario and one unsupported scenario. Observe whether they have to ask the author about **units, boundary conditions, error types, or side effects**.

If they do, that signals a need to improve the documentation or the API itself. Do not write overly long documentation merely to compensate for vague method names and data models.

## 9. Linking Documentation to Tests and Real Behavior

Good documentation must **match the released code**, not merely express a wishful idea. For example, if Javadoc states free shipping starts at 500,000 VND, the test suite must protect that boundary.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void standardFeeAppliesJustBelowThreshold() {
        ShippingFeePolicy.ShippingQuote quote = policy.quote(
                499_999L, ShippingFeePolicy.DeliveryMode.STANDARD);

        assertEquals(30_000L, quote.getShippingFeeVnd());
        assertEquals(529_999L, quote.getTotalVnd());
    }

    @Test
    void standardShippingIsFreeExactlyAtThreshold() {
        ShippingFeePolicy.ShippingQuote quote = policy.quote(
                500_000L, ShippingFeePolicy.DeliveryMode.STANDARD);

        assertEquals(0L, quote.getShippingFeeVnd());
        assertEquals(500_000L, quote.getTotalVnd());
    }

    @Test
    void expressShippingIsNotMadeFreeByThreshold() {
        ShippingFeePolicy.ShippingQuote quote = policy.quote(
                600_000L, ShippingFeePolicy.DeliveryMode.EXPRESS);

        assertEquals(50_000L, quote.getShippingFeeVnd());
    }

    @Test
    void invalidSubtotalIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.quote(
                        -1L, ShippingFeePolicy.DeliveryMode.STANDARD));
    }
}
```

These tests illustrate how to **turn descriptions into executable evidence**. However, a passing test suite does not automatically guarantee complete documentation: "out of scope" sections and design decision rationale often require review by someone who understands the business domain.

### 9.1. Avoid Using the Implementation as the Test's Own Expectation

Do not write:

```java
long expected = policy.quote(500_000L,
        ShippingFeePolicy.DeliveryMode.STANDARD).getShippingFeeVnd();
long actual = policy.quote(500_000L,
        ShippingFeePolicy.DeliveryMode.STANDARD).getShippingFeeVnd();
assertEquals(expected, actual);
```

This example only compares the function against itself. Even if both calls use the wrong threshold, the test still passes. Test expectations must come from **an independent business rule**, such as "fee is 0 at the exact threshold".

### 9.2. Documentation Is Not the Sole Spec If Multiple Sources Exist

For frequently changing rules, a centrally managed specification or policy may be needed. README/Javadoc should describe meaning and point to the authoritative source, while tests guard the behavior of the version in use.

If documentation and software contradict each other, do not assume **code is always right** or **documentation is always right**. Cross-check against actual requirements and business decisions, then update all responsible places.

## 10. Risks When Documentation Is Missing or Wrong

| Deficiency | Possible Consequence | How to Improve |
| --- | --- | --- |
| Only echoes class name, no purpose | Users pick the wrong component | State the solved problem and target audience |
| Scope undefined | Callers use the API for unsupported tasks | Explicitly state *in scope* and *out of scope* |
| Units or input conditions omitted | Same data type passed with wrong meaning | Use clear names, document units, and give valid/invalid examples |
| Side effects unmentioned | Callers retry or call repeatedly unsafely | Publish state mutations and repeatability semantics |
| Error cases omitted | Default values mask failures | Describe errors, exceptions, and handling guidance |
| Usage examples unrunnable or stale | Newcomers waste time and may copy buggy code | Review examples alongside code changes; test examples when suitable |
| Policy copied in multiple places | README, wiki, and Javadoc drift apart | Establish an authoritative source and link to it |
| Secrets included in guides | Leaks keys, tokens, internal details | Use safe sample values and proper secrets management |

Wrong documentation can be **more dangerous than missing documentation**, because it creates a false sense of certainty. Therefore, documentation quality includes **accuracy, applicability scope, and maintainability**.

## 11. Maintaining Documentation When Code and Contracts Change

Documentation is not a step done only at the end of a project. When changing a feature, review questions should include:

1. **Did the purpose change?** For example, shifting from standard shipping quotes to supporting international regions.
2. **Did the scope change?** Adding delivery modes, calculating taxes, or calling another system?
3. **Did inputs/outputs change meaning?** Changing from post-discount to pre-discount, or adding currency types?
4. **Did errors change?** Switching from returning empty to throwing exceptions, adding timeouts or unknown states?
5. **Are examples still accurate?** Do boundary values, printed outputs, and initialization paths match the new version?
6. **Are existing consumers affected?** Do multi-module APIs or multiple client versions need a migration guide?
7. **Which places must be updated together?** Javadoc, README, integration guides, design decisions, and related tests.

A pragmatic update workflow:

```mermaid
flowchart TD
    A["Requirement or API change"] --> B["Identify affected contracts"]
    B --> C["Update code and related tests"]
    C --> D["Update purpose, scope, examples, errors"]
    D --> E["Review docs alongside code changes"]
    E --> F["Release matching documentation version"]
```

For APIs used by many teams, readers need to know **which version** the documentation belongs to. An example valid for API v2 may be wrong for a v1 client; mark compatibility conditions and provide migration guides when breaking contract changes occur.

### 11.1. Do Not Turn Documentation Into a Burden of Repetition

If the same policy threshold is copied into too many places, every change risks missing a copy. Choose a clear **rule owner** and use documentation elsewhere to explain meaning, scope, or link to that source. Documentation does not need to contain every algorithmic detail already clear in code.

It is better to have **a short, accurate, easy-to-find guide** than a hundred-line wiki that no longer matches the running software.

## 12. Checklist for Writing and Reviewing "Purpose – Scope – Usage" Docs

| Question | Sign of Passing |
| --- | --- |
| Does the reader understand why the component exists? | States the problem, users, and desired value |
| Can the primary responsibility be stated in one sentence? | Purpose and boundaries are sufficiently concrete |
| Are supported and unsupported capabilities listed? | Leaves no scope guesswork for users |
| Do inputs have clear types, units, and preconditions? | Prevents mixing pre/post-discount amounts or `null` values |
| Do results and side effects have a clear contract? | Clear on what the method returns and mutates |
| Can examples be verified against the current API? | Includes initialization, method call, sample data, and expectations |
| Are key error cases explained? | Clear when to stop, fix data, or handle exceptions |
| Is rationale for non-obvious decisions findable? | Has notes/ADRs as needed, not reliant on author memory |
| Is it linked to tests and source rules? | Boundary cases protected; no duplicate independent rule copies |
| Are docs free of sensitive info or wrong environment details? | Uses safe placeholders; operational info is verified |
| Is there an owner and an update process? | Docs reviewed alongside code and version-managed |
| Can a newcomer use it properly without asking the author? | Guide suffices to self-integrate and recognize limits |

Not every document needs to be as long as this lesson. For a simple internal method, a good name and a few lines of Javadoc may be enough. For an API used across multiple modules or teams, explicitly documenting scope and usage is usually worth the investment.

## 13. Practice Exercise

A Java class used to look up available product stock has the API:

```java
int getAvailableQuantity(String productId);
```

The author only wrote the comment:

```java
// Get stock quantity.
```

Suppose the designer provides the rules **for this exercise scenario**:

- The API returns the quantity **after subtracting stock reserved for other orders**.
- Used only for **displaying an estimate** on the product page; does not guarantee purchase rights at checkout time.
- `productId` must be non-null, non-blank, and exist in the catalog system.
- Product not found is a different scenario from inventory service unavailability.
- If inventory cannot be queried, the API must **fail explicitly**, not return `0` as if out of stock.
- The API does not perform a stock reservation itself.

Complete the following tasks:

1. Rewrite the **purpose** in one or two sentences, stating who uses it and the display goal.
2. Create an **in scope / out of scope** table, specifically distinguishing **displaying an estimated quantity** from **confirming stock reservation at checkout**.
3. Propose a clearer API contract for missing products and unavailable inventory. You may choose an appropriate result type or exception types, provided you state their meaning.
4. Write Javadoc for the new method: inputs, return value, invalid conditions, exceptions, side effects.
5. Draft a short guide with a successful call example and error handling that does not turn connection errors into a quantity of `0`.
6. List at least four tests: in stock, legitimately out of stock, invalid/non-existent product ID, and inventory source failure.
7. Explain why changing from "currently available quantity" to "maximum quantity that can be pre-ordered" is a **semantic change**, even if the API still returns `int`.
8. Identify appropriate places to put the module purpose, Javadoc, and the rationale for not reserving stock immediately during the display step.

**Hint:** documentation must help integrators understand **when they can trust the quantity value**, when they must report an error, and when they need a different API to guarantee a transaction. Method name and signature are only part of that information.

## Takeaways

Quality technical documentation does not just describe "what the code does", but explains **why it exists, its scope of responsibility, and how to use it properly**. Tie purpose to real problems, state boundaries and unsupported cases, provide examples with clear inputs/outcomes, and publish important errors and side effects. Place information where users can easily find it, keep it consistent with tests, and update it with code versions. When others can use and change a component without guessing the author's intent, documentation makes a genuine contribution to software quality.
