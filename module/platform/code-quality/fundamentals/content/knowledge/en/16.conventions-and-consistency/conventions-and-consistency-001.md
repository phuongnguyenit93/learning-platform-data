# Formatting, Naming, and Expression Conventions

## Learning Objectives

After this lesson, you can:

1. Explain why **formatting, naming, and expression conventions** make Java code easier to read, test, and change.
2. Distinguish three problem categories: **visual presentation**, **vocabulary and meaning**, and **how reasoning flows are expressed**.
3. Apply common Java naming conventions for packages, classes, interfaces, methods, variables, constants, and tests while respecting the domain language.
4. Improve hard-to-understand expressions using clear names, intentional conditions, methods with consistent responsibilities, and comments explaining why.
5. Choose how to maintain conventions through formatters, linters, IDEs, CI, and code review, while distinguishing justified exceptions from arbitrary inconsistency.

In the **CODE_QUALITY_FUNDAMENTALS** module, we explore the properties that determine whether source code is **reliable, understandable, and changeable**. Conventions are part of quality because code is **read many times rather than written once**: maintainers must understand intent, predict impact, and verify changes.

Conventions help not because everyone likes the same style, but because they reduce the number of things you have to guess. When code uses the same naming and expression patterns for similar tasks, readers devote more attention to **business rules** instead of decoding each author's personal style.

**Guiding principle:** Good conventions make intent clear and can be enforced consistently; conventions that only make code "look alike" while obscuring semantics need to be reconsidered.

## 1. Three Layers of Consistency in Source Code

The three groups of conventions are related but cannot replace one another.

| Group | Question to answer | Examples |
| --- | --- | --- |
| **Formatting** | How is the code presented consistently? | Indentation, braces, line breaks, whitespace, imports |
| **Naming** | How well does a name help the reader understand role and meaning? | **orderId**, **unitPriceVnd**, **calculateSubtotal()** |
| **Expression** | Are ideas expressed in a sequence that is easy to reason about? | Clear conditions, fewer double negatives, separating calculations from I/O |

A snippet processed by a formatter can have perfect whitespace yet remain very hard to understand because variables are named **a**, **x1**, and a method named **process()** does too many things. Conversely, code with clear domain names but arbitrary formatting in every file also makes reviewing and reading diffs harder.

Hypothetical example:

~~~java
// Hard to understand despite valid Java syntax.
double f(double x, int y, boolean z) {
    double a=x*y;
    return z&&a<500000?a+30000:a;
}
~~~

To understand the function, the reader must guess:
- What price is **x**, and in what unit?
- Is **y** a quantity or a rate?
- What decision does **z** represent?
- What does the threshold **500000** mean?
- Is **30000** a fee or a discount?
- Does the condition **a < 500000** behave correctly at the boundary?

Adding whitespace only solves part of it:

~~~java
double f(double x, int y, boolean z) {
    double a = x * y;
    return z && a < 500000 ? a + 30000 : a;
}
~~~

The formatting is easier on the eye, but **the meaning is still hidden**. You still need to clarify the contract and use appropriate names, data types, and expression structures. This is why conventions must work together.

## 2. Formatting Conventions: Reducing Noise When Reading and Reviewing

### 2.1. Common Formatting Decisions

A Java codebase should have clear and stable choices regarding:
- Indentation and line wrapping of code blocks.
- Curly braces for conditional statements, loops, and classes.
- Whitespace around operators and after commas.
- Organizing imports and avoiding unused imports.
- Line width limits and how long expressions wrap.
- Final newline at the end of a file, UTF-8 encoding, and line ending style.
- Formatting multi-parameter method calls, builders, and method chains.
- Placing comments, Javadoc, and annotations.

There is no single brace style or line-width limit that is always best across every project. However, **a stably applied convention** reduces debates and avoids valueless diffs.

### 2.2. Same Flow, Hard to Follow Due to Presentation

Example:

~~~java
// Illustrates a hard-to-read way of writing.
if(quantity>0){if(customer!=null){total=price.multiply(
BigDecimal.valueOf(quantity));}}
~~~

Even while keeping the business logic identical, block formatting makes nested conditions clearly visible:

~~~java
if (quantity > 0) {
    if (customer != null) {
        total = price.multiply(BigDecimal.valueOf(quantity));
    }
}
~~~

But you should not stop at formatting. If invalid input must be rejected, the contract can be expressed more clearly:

~~~java
if (quantity <= 0) {
    throw new IllegalArgumentException("quantity must be positive");
}
Objects.requireNonNull(customer, "customer");

BigDecimal total = price.multiply(BigDecimal.valueOf(quantity));
~~~

The last snippet **differs semantically** from the first two examples: it throws an exception instead of silently skipping the calculation. This is only a valid improvement **if the contract already requires rejecting invalid input**. A formatter must not and cannot decide on its own to change behavior like this.

### 2.3. Automatable Conventions Should Be Delegated to Tools

Common tools in Java projects:

| Tool/mechanism | What is it suitable for? | What can it not replace? |
| --- | --- | --- |
| **EditorConfig** | Certain editor rules such as charset, indent, line ending, final newline | Naming contracts and domain meaning |
| **google-java-format** | Formatting Java according to the tool's uniform style | Business rules, abstraction quality |
| **Spotless** | Integrating format/check steps into the build pipeline | Correctness testing |
| **Checkstyle** | Checking configurable static conventions: naming, imports, braces, certain structural rules | Understanding the full business domain |
| **PMD / static analysis** | Warning about risky or hard-to-maintain code patterns | Judgment on whether every warning is a bug |
| **IDE formatter / inspection** | Helping developers get feedback before committing | CI and consistency across multiple environments |
| **CI** | Checking every change with the same set of tools and configuration | Reviewing behavior, semantics, and trade-offs |

An illustrative **.editorconfig** example:

~~~ini
root = true

[*]
charset = utf-8
end_of_line = lf
insert_final_newline = true
trim_trailing_whitespace = true

[*.java]
indent_style = space
indent_size = 4
~~~

**This is not a mandatory configuration** for every Java project. If a team chooses a formatter with different conventions, EditorConfig, IDE, and CI must **not conflict** with that formatter.

Note: a formatter may change line breaks according to its own rules, even if someone prefers wrapping lines differently. Do not manually re-edit code already managed by a formatter back and forth: that causes repeated diffs and wastes review time.

### 2.4. Why Can a Formatting-Only Pull Request Cause Trouble?

A 20-line functional change where a formatter unexpectedly alters 2,000 unrelated lines will:
- Make it hard for reviewers to spot the real behavioral change.
- Increase the risk of merge conflicts with other branches.
- When tracing history, formatting commits can obscure the context of earlier changes.

In legacy codebases, standardizing formatting across the board may be necessary, but **formatting commits or pull requests should be separated** from business-change commits whenever possible; state the scope clearly and verify there are no semantic changes. For new code, auto-formatting from the start avoids accumulating formatting debt.

## 3. Basic Java Naming Conventions

Java has widespread conventions that help readers recognize an identifier's role. A project may adopt stricter standards, but typical cases include:

| Element | Common form | Examples |
| --- | --- | --- |
| Package | Lowercase, usually multiple meaningful segments | **com.example.orders.pricing** |
| Class | **UpperCamelCase** | **OrderCalculator**, **CustomerRepository** |
| Interface | **UpperCamelCase**, name describing contract/capability | **PaymentGateway**, **ClockSource** |
| Record | **UpperCamelCase**, name of a meaningful data type | **OrderLine**, **MoneyAmount** |
| Enum | **UpperCamelCase** | **OrderStatus**, **PaymentResult** |
| Enum constant | **UPPER_SNAKE_CASE** | **PAID**, **PAYMENT_FAILED** |
| Method | **lowerCamelCase** | **calculateSubtotal()**, **findById()** |
| Variable/field/parameter | **lowerCamelCase** | **orderId**, **lineTotal**, **customerTier** |
| True **static final** constant | **UPPER_SNAKE_CASE** per chosen convention | **MAX_ITEMS_PER_ORDER**, **DEFAULT_TIMEOUT** |
| Generic type parameter | Short meaningful name or per project convention | **T**, **E**, **K**, **V**, or more descriptive names |
| Test | Name describing behavior/contract | **rejectsZeroQuantity()** |

A few distinctions to remember:

- **Not every final variable is a constant in the naming sense.** A local variable **final BigDecimal subtotal** still normally uses lowerCamelCase. A **static final** field can also hold a non-immutable object; look at the **semantics of the value and project convention**, not just those two keywords.
- **There is no need to prefix interfaces with I** like **IPaymentGateway**, if the codebase uses **PaymentGateway** and **StripePaymentGateway**. System-wide consistency matters more than enforcing an extra rule without purpose.
- Acronyms such as **URL**, **HTTP**, **ID** can be written under different conventions in Java names (for example **parseUrl** or **parseURL**). Pick the team's rule and avoid changing how a concept is spelled within the same API.
- Package names are part of the API/architecture. Renaming packages can affect imports, serialization configurations, reflection, or library consumers. Do not rename them en masse just to make names "prettier" while ignoring compatibility.

**More important than letter casing** is that the same kind of information is referred to by a stable, meaningful term. **customerId** and **customerCode** may both be written in camelCase, yet they do not necessarily refer to the same thing.

## 4. Naming Must Express Domain Meaning

### 4.1. Choosing Words From the Business Domain

Suppose a sales system has these concepts:
- **subtotal**: total item price before defined adjustments.
- **discountAmount**: discount amount under a policy.
- **shippingFee**: shipping fee.
- **payableAmount**: amount the customer must pay according to the published formula.

Naming everything **amount1**, **amount2**, **total1**, and **finalTotal** forces readers to guess the relationship between values. Precise names make code review and testing easier.

Example:

~~~java
BigDecimal subtotalVnd = new BigDecimal("500000");
BigDecimal discountVnd = new BigDecimal("50000");
BigDecimal shippingFeeVnd = new BigDecimal("30000");

BigDecimal payableVnd = subtotalVnd
        .subtract(discountVnd)
        .add(shippingFeeVnd);
~~~

The example only illustrates naming; the actual formula must follow the product's tax, discount, rounding, and fee policies. **Vnd** in the name clarifies the unit in a system that specifies amounts in VND. If multiple currencies are supported, there should be a **money type carrying the currency code** rather than relying solely on name suffixes.

### 4.2. Names Must Distinguish Different Concepts

Some easily confused pairs:

| Name | What could it mean? | Why distinguish them? |
| --- | --- | --- |
| **customerId** / **customerCode** | Internal identifier / external business code | Not interchangeable in lookups or APIs |
| **createdAt** / **paidAt** | Creation timestamp / payment timestamp | Using the wrong timestamp produces wrong reports |
| **subtotal** / **payableAmount** | Before / after adjustments | Must know whether discounts, taxes, and fees are included |
| **timeoutMillis** / **deadline** | Duration / end point in time | Do not share the name **timeout** for both |
| **sku** / **productId** | Sellable item code / product entity ID | One product can have multiple SKUs |
| **status** / **transition** | Current state / state-change action | Helps verify state transition tables |
| **isEligible** / **isAuthorized** | Meets promotion criteria / has access permission | Business eligibility does not equate to access authorization |

Build a **small domain glossary** for concepts spanning multiple features. You do not need to document every local variable, but you do need to standardize names that serve as contracts between modules.

### 4.3. Avoid Vague Words and "Overloaded Names"

Names such as **data**, **info**, **object**, **process**, **manager**, **util**, **handle**, **tmp** are not always wrong, but they become weak when they obscure responsibilities.

Example:

~~~java
// The reader does not know what operation actually happens.
void process(Order order);

// Names express concrete outcomes or side effects.
BigDecimal calculateSubtotal(Order order);
void reserveInventory(Order order);
void publishOrderConfirmed(Order order);
~~~

The latter three methods do not necessarily have to coexist. They show that **a name should help callers predict what gets done**. If the same method both calculates amounts and publishes events, renaming alone still does not fully solve responsibility separation.

### 4.4. Name Length Depends on Scope

A counter variable in a very small loop can use **i** if it causes no confusion. But a variable **x** passed across multiple methods holding the total amount makes the reader pay a high cognitive cost.

Example:

~~~java
for (int index = 0; index < lines.size(); index++) {
    OrderLine line = lines.get(index);
    // ...
}
~~~

**index** clarifies the role better than **i** when there are multiple indices or nested loops. If it is just a simple linear loop, **i** may still fit the team convention. There is no need to mechanically create long names.

Ask: **Can a reader understand the name's role without tracing backward through pages of code?**

## 5. Boolean Names and Conditions: Avoiding Double Negatives

A boolean should express a predicate that reads like a sentence:

~~~java
boolean paymentConfirmed;
boolean hasPermission;
boolean isEligibleForFreeShipping;
boolean shouldRetry;
~~~

Naming conventions do not necessarily force every boolean variable to have an **is** prefix. For JavaBeans fields or serialization frameworks, property names and getters have their own conventions that must stay stable. What matters is that expressions are readable and do not invert meaning.

Compare:

~~~java
// Can force the reader to reason through two negations.
if (!userNotBlocked && !orderNotReady) {
    submit(order);
}
~~~

With variables expressing the same contract, a more readable form:

~~~java
if (userActive && orderReady) {
    submit(order);
}
~~~

**Note:** The two expressions are only equivalent if **userNotBlocked** truly means the exact negation of **userActive**, and **orderNotReady** the exact negation of **orderReady**. In domains with multiple states, "not blocked" is not necessarily "active". When renaming, you must confirm the contract instead of merely simplifying negation operators.

### Guard Clauses to Reduce Nesting

A method that rejects data early can avoid pulling the entire main flow into many nested `if` layers:

~~~java
void approve(Order order, User actor) {
    Objects.requireNonNull(order, "order");
    Objects.requireNonNull(actor, "actor");

    if (!actor.canApprove(order)) {
        throw new SecurityException("not allowed to approve");
    }
    if (!order.isAwaitingApproval()) {
        throw new IllegalStateException("invalid order state");
    }

    order.approve();
}
~~~

The snippet illustrates the semantics: **check preconditions -> perform main action**. Calling **canApprove** or **approve** here assumes the relevant contracts are properly defined and enforced. In real applications, permissions and state transitions must also be protected at the transaction layer if concurrent updates occur.

Guard clauses are not a mandatory rule in every method. For algorithms with balanced branches or clear pattern matching, a **switch** or state table may express the logic better.

## 6. Method Names Must Match Side Effects and Contracts

A name like **calculateTotal()** usually suggests a calculation. If this method also writes to the database, calls a payment gateway, and sends an email, callers may not anticipate those side effects.

Examine the alignment between name and contract:

| Name | Common expectation | What to avoid |
| --- | --- | --- |
| **calculateSubtotal()** | Computes a value from inputs | Silently persisting data or publishing events |
| **findById()** | Queries by ID, may find nothing | Creating a new object when missing without stating so |
| **save()** | Requests saving data per repository contract | Saving and also sending an undisclosed email |
| **reserveInventory()** | Performs inventory reservation | Only checking stock while calling it "reserve" |
| **validateOrder()** | Checks validity conditions | Mutating data or placing the order without stating so |
| **publishOrderCreated()** | Emits notification/event | Modifying order state in ways not specified by the contract |

Do not infer from a name that every **get...** method must be pure or resource-free, because in real APIs a getter may lazy-load. But if the cost, I/O, or side effects are significant, the API should make that clear through **naming, documentation, or usage boundaries**.

### Distinguishing Queries from Commands

A useful distinction is:
- **Query:** retrieves data/results; callers typically expect it not to alter business state.
- **Command:** requests producing side effects or changing state.

Not every system needs CQRS or two separate class hierarchies. The sufficient principle here is that **callers know when an action has side effects**, avoiding a data-reading name that silently mutates data.

## 7. Expressing Expressions: Highlighting Rules Instead of Syntax

### 7.1. Overly Terse Expressions Can Lose Meaning

Example:

~~~java
return a >= 500000 && !b ? 0 : 30000;
~~~

This expression may be accurate for a very specific contract, but the names and numbers do not explain why. If the business rule specifies free shipping for orders from 500,000 VND that are not cancelled, you can write:

~~~java
private static final BigDecimal FREE_SHIPPING_THRESHOLD_VND =
        new BigDecimal("500000");
private static final BigDecimal STANDARD_SHIPPING_FEE_VND =
        new BigDecimal("30000");

BigDecimal shippingFee(BigDecimal subtotalVnd, boolean cancelled) {
    Objects.requireNonNull(subtotalVnd, "subtotalVnd");
    if (subtotalVnd.signum() < 0) {
        throw new IllegalArgumentException("negative subtotal");
    }
    if (cancelled) {
        return BigDecimal.ZERO; // Illustrative business assumption.
    }

    boolean qualifiesForFreeShipping =
            subtotalVnd.compareTo(FREE_SHIPPING_THRESHOLD_VND) >= 0;
    return qualifiesForFreeShipping
            ? BigDecimal.ZERO
            : STANDARD_SHIPPING_FEE_VND;
}
~~~

**Contract note:** Having cancelled orders incur a fee of 0 is an **illustrative rule of this example**, and should not be assumed for every system. The takeaway is that the name **qualifiesForFreeShipping** and the two constants express the threshold and outcome.

At the same time, using **BigDecimal** for money avoids many issues from representing decimals with **double**, yet it does not by itself define units, currency, or rounding policies. Those requirements must be explicitly modeled in the appropriate place.

### 7.2. Naming Compound Conditions

For conditions with multiple business reasons:

~~~java
if (status == Status.PAID
        && !fraudHold
        && addressVerified
        && total.compareTo(limit) <= 0) {
    releaseForShipping();
}
~~~

When reading, the maintainer must hold several conditions in mind. You can name the conclusions:

~~~java
boolean paymentReady = status == Status.PAID && !fraudHold;
boolean deliveryReady = addressVerified;
boolean withinShippingLimit = total.compareTo(limit) <= 0;

if (paymentReady && deliveryReady && withinShippingLimit) {
    releaseForShipping();
}
~~~

This breakdown is only helpful if **paymentReady** truly represents the complete business condition allowing payment readiness. If it is only one part among several other rules, an overly strong name will mislead. **Good names must be semantically accurate, not merely pleasant to read.**

### 7.3. Controlling Operator Precedence

In Java, **&&** has higher precedence than **||**. An expression like:

~~~java
boolean eligible = premium || reachedThreshold && !cancelled;
~~~

means:

~~~java
boolean eligible =
        premium || (reachedThreshold && !cancelled);
~~~

If the contract specifies that **cancelled orders never receive the benefit**, you must write:

~~~java
boolean eligible =
        !cancelled && (premium || reachedThreshold);
~~~

Do not change parentheses merely because it "reads nicer": here that is a **behavioral change**. Before editing, verify the business rule with a condition table and tests. Explicit parentheses reduce the need for readers to memorize operator precedence, though they do not by themselves prove the expression is correct.

### 7.4. Choosing Between if, switch, Conditional Expressions, or Rule Tables

| Situation | Usually readable expression |
| --- | --- |
| A short choice between two values | The **?:** operator if the expression remains clear |
| Multiple independent or prioritized conditions | **if/else** or named guard clauses |
| Multiple branches over a closed enum | **switch** with each case clear |
| Multiple condition dimensions and multiple outcomes | **Decision table** to clarify business logic before implementation |
| States and valid transitions | **State machine** or corresponding domain model |
| Multiple policies with independent reasons to change | **Policy/strategy** with clear contracts when genuinely needed |

No single control structure fits everywhere. Do not convert **if** to **switch** just to lower a complexity metric; look at which approach makes contracts and edge cases easier to verify.

### 7.5. Streams or Loops?

Using Streams for linear data transformations can be clear:

~~~java
BigDecimal subtotal = lines.stream()
        .map(OrderLine::total)
        .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

A loop can also be very easy to understand:

~~~java
BigDecimal subtotal = BigDecimal.ZERO;
for (OrderLine line : lines) {
    subtotal = subtotal.add(line.total());
}
~~~

Neither should be treated as an absolute indicator of quality. With large datasets, performance requirements, per-element error handling, or side-effecting transformations, the choice may differ. What matters is **a readable sequence and results matching the contract**; if optimizing performance, measure on representative data.

## 8. Complete Java 17 Example: Names and Structure Clarify the Contract

Consider a simple order total calculation feature. Confirmed assumptions:

1. Each order line has a non-blank SKU, non-negative VND unit price, and positive quantity.
2. An order has at least one line.
3. **subtotalVnd** equals the sum of **unitPriceVnd × quantity** across all lines.
4. If subtotal is from 500,000 VND, shipping fee is 0; below that, the fee is 30,000 VND.
5. **payableVnd = subtotalVnd + shippingFeeVnd**.
6. The example excludes taxes, discounts, payment transactions, and multi-currency representation.

These assumptions help explain why the classes and methods have these names; they are not universal policies for every system.

### 8.1. Data Model With Meaningful Names

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

record OrderLine(
        String sku,
        BigDecimal unitPriceVnd,
        int quantity) {

    OrderLine {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(unitPriceVnd, "unitPriceVnd");
        if (sku.isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        if (unitPriceVnd.signum() < 0) {
            throw new IllegalArgumentException(
                    "unitPriceVnd must be non-negative");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "quantity must be positive");
        }
    }

    BigDecimal lineTotalVnd() {
        return unitPriceVnd.multiply(
                BigDecimal.valueOf(quantity));
    }
}

record OrderSummary(
        BigDecimal subtotalVnd,
        BigDecimal shippingFeeVnd,
        BigDecimal payableVnd) {

    OrderSummary {
        Objects.requireNonNull(subtotalVnd, "subtotalVnd");
        Objects.requireNonNull(shippingFeeVnd, "shippingFeeVnd");
        Objects.requireNonNull(payableVnd, "payableVnd");
        if (subtotalVnd.signum() < 0
                || shippingFeeVnd.signum() < 0
                || payableVnd.signum() < 0) {
            throw new IllegalArgumentException(
                    "order summary cannot contain negative amounts");
        }
    }
}
~~~

**OrderLine** expresses an order line instead of passing multiple parameters of the same type across methods. The names **unitPriceVnd**, **quantity**, and **lineTotalVnd** help readers recognize the unit and calculation right where they are used.

**OrderSummary** names each component of the result. Do not return **List<BigDecimal>** with indices 0, 1, 2 and force callers to guess the order. Records also produce convenient data structures for verifying results in tests.

**Limitations of the example:** The OrderLine constructor does not yet enforce decimal precision rules or maximum amount caps. For VND or other currencies, contracts for the smallest unit and rounding should be added if reality requires them. The snippet focuses on illustrating naming and expression conventions, not a complete money library.

### 8.2. Calculation Component With Responsibility-Based Method Names

~~~java
final class OrderTotalCalculator {
    private static final BigDecimal FREE_SHIPPING_THRESHOLD_VND =
            new BigDecimal("500000");
    private static final BigDecimal STANDARD_SHIPPING_FEE_VND =
            new BigDecimal("30000");

    private OrderTotalCalculator() {
    }

    static OrderSummary summarize(List<OrderLine> lines) {
        Objects.requireNonNull(lines, "lines");
        if (lines.isEmpty()) {
            throw new IllegalArgumentException(
                    "order must have at least one line");
        }

        BigDecimal subtotalVnd = calculateSubtotalVnd(lines);
        BigDecimal shippingFeeVnd =
                calculateShippingFeeVnd(subtotalVnd);
        BigDecimal payableVnd =
                subtotalVnd.add(shippingFeeVnd);

        return new OrderSummary(
                subtotalVnd, shippingFeeVnd, payableVnd);
    }

    private static BigDecimal calculateSubtotalVnd(
            List<OrderLine> lines) {
        BigDecimal subtotalVnd = BigDecimal.ZERO;
        for (OrderLine line : lines) {
            Objects.requireNonNull(line, "line");
            subtotalVnd = subtotalVnd.add(line.lineTotalVnd());
        }
        return subtotalVnd;
    }

    private static BigDecimal calculateShippingFeeVnd(
            BigDecimal subtotalVnd) {
        boolean qualifiesForFreeShipping =
                subtotalVnd.compareTo(FREE_SHIPPING_THRESHOLD_VND) >= 0;

        return qualifiesForFreeShipping
                ? BigDecimal.ZERO
                : STANDARD_SHIPPING_FEE_VND;
    }
}
~~~

Naming decisions reveal the structure:
- **summarize(...)** returns a summary containing multiple values, with no I/O.
- **calculateSubtotalVnd(...)** handles only summing line totals.
- **calculateShippingFeeVnd(...)** expresses a specific fee rule.
- **FREE_SHIPPING_THRESHOLD_VND** replaces a hidden number in the condition.
- **qualifiesForFreeShipping** expresses the business conclusion rather than holding a raw comparison expression.
- **payableVnd** distinguishes the payable result from **subtotalVnd**.

Extracting private methods is not done to satisfy a line-count threshold. They each have **a named responsibility** and let the main method be read like a business sequence.

If the fee policy later grows into multiple real variants, passing a **ShippingFeePolicy** via composition can be considered. There is **no need yet** to create an interface/factory when there is only one fixed rule in the example.

### 8.3. Unit Tests Describe the Contract, Not Line Order

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderTotalCalculatorTest {

    @Test
    void chargesShippingBelowFreeThreshold() {
        var lines = List.of(new OrderLine(
                "SKU-01", new BigDecimal("100000"), 2));

        OrderSummary result = OrderTotalCalculator.summarize(lines);

        assertEquals(
                new BigDecimal("200000"), result.subtotalVnd());
        assertEquals(
                new BigDecimal("30000"), result.shippingFeeVnd());
        assertEquals(
                new BigDecimal("230000"), result.payableVnd());
    }

    @Test
    void shippingIsFreeAtExactThreshold() {
        var lines = List.of(new OrderLine(
                "SKU-01", new BigDecimal("250000"), 2));

        OrderSummary result = OrderTotalCalculator.summarize(lines);

        assertEquals(
                new BigDecimal("500000"), result.subtotalVnd());
        assertEquals(BigDecimal.ZERO, result.shippingFeeVnd());
        assertEquals(
                new BigDecimal("500000"), result.payableVnd());
    }

    @Test
    void rejectsZeroQuantity() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new OrderLine(
                        "SKU-01", new BigDecimal("100000"), 0));
    }

    @Test
    void rejectsEmptyOrder() {
        assertThrows(
                IllegalArgumentException.class,
                () -> OrderTotalCalculator.summarize(List.of()));
    }
}
~~~

Test names express **what must hold true**. The tests remain valid if **calculateSubtotalVnd(...)** internally switches from a loop to a Stream, provided results and contracts remain unchanged.

Distinguish meaningful test names from a single naming pattern. Projects may use **should...When...**, **givenWhenThen**, or descriptive behavior names in lowerCamelCase. Pick a style the team reads comfortably instead of forcing every test to contain an exact keyword.

## 9. How Organizing Names and Expressions Affects Changeability

Conventions are not only about reading code today; they also affect future changes.

Suppose the free-shipping policy raises the threshold from 500,000 to 700,000 VND. In the example above, a maintainer knows the value lives in **FREE_SHIPPING_THRESHOLD_VND** and checks the related tests. If the amount appears scattered as the literal **500000** in controllers, reporting jobs, and UI, one has to hunt down every duplicate.

**Yet not every repeated number is the same concept.** A shipping fee threshold and a discount threshold might coincidentally both be 500,000 VND today yet change independently. Do not merge them into **GLOBAL_THRESHOLD** just to avoid repeating digits.

### Naming by "Reason to Change"

A good name tells you **who owns the rule** and **what changes when the business changes**:
- **FREE_SHIPPING_THRESHOLD_VND** belongs to shipping policy.
- **MAX_ITEMS_PER_ORDER** belongs to order limits.
- **PAYMENT_REQUEST_TIMEOUT_MILLIS** belongs to the payment gateway call budget.
- **ORDER_ID** is an order identifier, not a customer code.
- **refundAmount** differs from **discountAmount** even though both are BigDecimal.

Modeling the right boundaries matters more than creating constants for every literal number. **0** and **1** in simple counting can be self-explanatory, whereas a **30,000 VND fee** needs a name because it is a policy that can change.

## 10. Comments and Javadoc: Explaining "Why", Not Copying "What"

Comments preserve **context, rationale, invariants, or limitations** that readers cannot easily deduce from code. They should not merely paraphrase syntax.

Example of a low-value comment:

~~~java
// Add shipping fee to subtotal.
payableVnd = subtotalVnd.add(shippingFeeVnd);
~~~

The reader already sees the addition. A comment should explain a non-obvious reason:

~~~java
// Confirmed orders use the shipping fee locked at confirmation time;
// do not recalculate from the current tariff when merely displaying an old invoice.
BigDecimal shippingFeeVnd = order.confirmedShippingFeeVnd();
~~~

The second comment expresses **a business invariant and a historical data storage decision**. It prevents someone from accidentally "optimizing" by recalculating with the current fee schedule.

### Information Worth Recording

- Non-obvious rules confirmed by the business.
- Why a processing order or check step must be preserved.
- Compatibility considerations with legacy APIs or data.
- Source of a time-sensitive value, with a stable documentation reference if available.
- Why a more complex structure than usual was chosen, especially after performance measurement.
- Meaning of calculations involving hard-to-read algorithms or distributions.
- Limitations or preconditions required by a public method.

### When Is Javadoc Needed?

Javadoc is especially useful for **public APIs**, libraries used by multiple modules, contracts unclear from the signature alone, and error conditions or side effects.

~~~java
/**
 * Calculates the line total from unit price and quantity.
 *
 * <p>Unit price is in VND and quantity must be positive;
 * the calculation neither reads nor writes external data.
 *
 * @return the line total, non-negative
 */
BigDecimal lineTotalVnd() {
    return unitPriceVnd.multiply(BigDecimal.valueOf(quantity));
}
~~~

In this example, the Javadoc may be slightly verbose for a small package-private method, but it illustrates **the contract that should be described**: unit, preconditions, result, and side effects. It is not necessary to write Javadoc for every getter or obvious line of code.

**Warning:** An incorrect or outdated comment is more dangerous than no comment at all. When changing a rule, update the tests, code, and related comments/Javadoc together.

### A TODO Is Not a Change Plan

A TODO like **// TODO fix later** says nothing about the problem or priority. If you need to record technical debt, state clearly:
- Current limitation.
- Risk if left unaddressed.
- Condition or work required to fix it.
- Tracking ticket or owner when team process requires it.

Do not use comments to excuse hard-to-understand code without first trying to improve names or structure.

## 11. Word Consistency in Errors, Logs, and APIs

Expression conventions also appear outside Java identifiers:

- **Error codes:** the same state should have a stable code name, for example **ORDER_NOT_FOUND**.
- **Error messages:** understandable to the recipient, without unexpectedly mixing languages or concepts.
- **API fields:** the same meaning must use the same name and unit, especially at public boundaries.
- **Logs:** include correlation identifiers and consistent action names, avoiding logging secrets or unnecessary payloads.
- **Domain events:** names express what has happened, unambiguous with commands requesting execution.

Hypothetical example:

~~~json
{
  "code": "INVALID_QUANTITY",
  "field": "quantity",
  "message": "Quantity must be greater than 0",
  "requestId": "req-93a"
}
~~~

The format above is **one design choice**, not a mandatory standard for every API. What matters is **defining and keeping the contract**: one place should not return an error JSON with a code while another returns HTTP 200 and the string `"FAILED"` for the same failure type without a compatibility reason.

### Consistency of Data Names and Units

**duration** is a weak name if it does not state whether it is milliseconds, seconds, or a typed **Duration**. In Java, prefer **java.time.Duration**, or name it **timeoutMillis** if forced to use an integer.

Similarly, **createdAt** should be clear on whether it is a point on the timeline or a local clock time. When data carries temporal meaning, use **Instant**, **LocalDate**, and **ZoneId** instead of merely swapping name suffixes without a contract.

Clear names reduce confusion, yet **data types and validation** must still guard invariants. A variable named **amountVnd** holding USD is still a bug.

## 12. Conventions and Compatibility: Do Not Rename Blindly

Renaming can be trivial in a private method, but it is a significant change for:
- Public Java methods or classes used by other modules.
- JSON properties read by clients.
- Database column names, message broker keys, or event schemas.
- Environment configuration keys.
- Method names invoked via reflection or framework conventions.
- Log contents or metrics that dashboards/alerts depend on.

A **customerCode** field in API v1 should probably not be renamed to **customerId** merely because the second name sounds nicer, if clients already rely on the old field or the two concepts have not been proven equivalent.

When standardization is needed, you can use **adapters**, field mappings, time-bounded aliases, versioning, or a migration plan. The deciding factor is correctness and compatibility, not style.

### Distinguishing New Conventions From Legacy Heritage

In a long-lived codebase, there may exist:
- Packages using legacy names for compatibility.
- Auto-generated classes whose naming rules come from external schemas.
- Partner APIs using abbreviations inconsistent with Java style.
- Code sections with proven performance or compatibility exceptions.

The right approach is to **make exception boundaries explicit**. You do not have to fix every name immediately, nor should you copy legacy exceptions as the default convention for new code.

## 13. When Should Naming Rules Not Be Applied Rigidly?

### 13.1. Mathematical Formulas

In a short, well-explained algorithm, symbols like **i**, **j**, **x**, **y**, or **n** can communicate well if they match the mathematical definition. Turning every symbol into a long name can make the formula hard to cross-check against documentation.

However, once those variables leave the narrow scope and become domain concepts, use more descriptive names.

### 13.2. Code Following External Contracts

If an external library or API uses **snake_case** fields, you may need to keep those names in the DTO/serialization layer to honor the contract. In the internal domain model, Java can still use lowerCamelCase and map at the boundary.

Do not force wire-level field names to change just to make Java code "look standard", because compatibility outweighs naming aesthetics.

### 13.3. Auto-Generated Code

Generated code usually needs to be **regenerated from a schema or template**. Hand-editing names and formatting inside generated files can be overwritten on the next generation. If there is a convention issue, fix the source definition or generator configuration where permitted.

### 13.4. High-Performance Code

A code section measured to be a bottleneck may use a different structure than the rest, such as an optimized loop instead of a Stream pipeline. That does not mean skipping names, comments, tests, or basic conventions. **Exceptions should be explained with measurement data, clear boundaries, and contract-preserving tests.**

### 13.5. Do Not "Name Everything"

Too many classes, wrappers, and interfaces with long names can make finding the actual behavior harder. If a short expression is already clear, extracting it into a method named **doThing()** does not improve quality.

The question is **whether a new name reveals additional meaning and reduces assumptions**, not the sheer number of names created.

## 14. Tools and Processes to Keep Conventions Consistent

A convention that exists only in documentation and is not practiced regularly will quickly be forgotten. An effective process combines **alignment**, **automation**, and **reasoned review**.

~~~mermaid
flowchart LR
    A[Align on conventions and examples] --> B[IDE / EditorConfig]
    B --> C[Local formatter and lint]
    C --> D[Pull request]
    D --> E[CI runs format and static analysis]
    E --> F[Semantic code review]
    F --> G[Merge]
    F --> H[Refine conventions when evidence warrants]
    H --> A
~~~

### Step 1 — Define Scope and Purpose

A brief document should answer:
- Do conventions apply to production Java, tests, generated code, or all of them?
- Which formatter is the source of truth for formatting?
- Which naming rules are checked automatically?
- Which domain terms need standardization?
- How are exceptions proposed and approved?

There is no need to turn the document into a hundred-page rulebook. A few explained good/bad examples are usually more useful than abstract mandates.

### Step 2 — Choose One Primary Formatter

A project may use **google-java-format via Spotless**, or a unified formatter configuration from the IDE/build tool. Avoid letting multiple tools format the same code with conflicting rules.

**Key rule:** Check results on developer machines and CI must align. If CI constantly flags formatting errors produced by the IDE itself, the problem lies in pipeline configuration, not individual carelessness.

### Step 3 — Check Static Rules

Checkstyle or static analysis tools can catch certain naming, import, or brace mistakes. Only enable rules the team can explain the purpose of and maintain consistently.

Do not turn every warning into a blocking error if there are too many false positives and no mechanism to handle exceptions. Prioritize warnings with real risks to bugs, security, or reading overhead.

### Step 4 — Let Code Review Focus on Semantics

Once a formatter checks whitespace, reviewers do not need to repeat indentation debates. Reviews should ask:
- Does the method name match its side effects?
- Does the vocabulary fit the business domain?
- Are two different names referring to the same concept, or vice versa?
- Are any units, states, or boundary conditions implicit?
- Does the expression convey the right business priority order?
- Does a comment record a necessary reason, and is it still accurate?
- Does the change break external API contracts?

### Step 5 — Update Conventions Based on Evidence

If a rule makes code hard to read in a specific group of algorithms or conflicts with a framework, evaluate and adjust it within an appropriate scope. Avoid everyone creating unexplained personal exceptions; also avoid keeping unreasonable rules merely because they have existed for a long time.

## 15. Giving Actionable Code Review Feedback

Unhelpful comment:

> "This name is ugly, write cleaner code."

Better comment:

> "The variable **total** currently holds the amount before shipping fee, while the response also has a **total** field after shipping fee. Can we rename the internal variable to **subtotalVnd** and name the return value clearly to avoid misuse during invoice calculation?"

The better comment works because it identifies **the meaning**, **the misuse risk**, and **a concrete suggestion**.

Some other examples:

| Vague feedback | Grounded feedback |
| --- | --- |
| "This function is too long." | "The function checks permissions, calculates pricing, and writes to DB; it's hard to test the calculation independently. Can we separate the pure calculation from I/O?" |
| "Don't use magic numbers." | "500000 is the fee threshold and can change by policy. Naming it **FREE_SHIPPING_THRESHOLD_VND** clarifies where to update it." |
| "Must use Stream." | "The current loop shows each step very clearly. If proposing a Stream improves readability, let's compare expressions; if the goal is performance, we need measurements." |
| "Too many comments." | "This comment just repeats the addition. We can remove it and keep the comment on why the fee is locked at confirmation, since that rule is hard to deduce." |
| "Change all URL to Url." | "Public names currently use **URL** and clients may depend on them; let's define the convention for new code and evaluate compatibility before changing legacy APIs." |
| "Non-standard bool name." | "**notEligible** combined with negation is hard to read. Can we use **eligible** if the two concepts are truly logical opposites and we have boundary tests?" |

Review language should avoid turning personal preferences into mandatory demands without shared conventions or technical reasons. The goal is to improve the product and help the author understand **why** a change helps.

## 16. Common Pitfalls to Recognize

| Sign | Potential issue | Action to consider |
| --- | --- | --- |
| **x**, **a1**, **tmp2** appear across multiple methods | Hard to tell which data is being processed | Name by role, unit, or state |
| **total** is pre-tax in one place, post-tax in another | Same name, different meaning | Distinguish **subtotal**, **tax**, **payableAmount** |
| Method named **get...** writes to database | Unpredictable side effects | Separate responsibilities or state contract clearly |
| Literal **500000** scattered in many places | Possible rule duplication, hard to change | Define a constant/policy with an owner |
| Every **500000** merged into one constant | Independent policies coupled together | Separate by reason to change, not coincident value |
| Conditions with multiple double negatives | Easy to confuse logic | Define positive predicates accurately, add tests |
| Very long expression with many operators | Hard to read precedence and boundaries | Name conclusions, use parentheses/decision tables |
| Formatter reverts formatting generated by IDE | Tool conflict | Pick a source of truth, align configurations |
| Comments explaining obvious syntax | Adds noise and goes stale easily | Remove or switch to recording rationale/invariants |
| Public field/API renamed just for style consistency | Can break compatibility | Assess dependencies and migration path |
| Tests named **test1**, **test2** | Unclear what behavior is protected | Name by scenario and expectation |
| Only counting name length or line count | Judging form over meaning | Combine contract, clarity, and scope of change |

Not every sign is guaranteed to be a defect. A **tmp** variable across a few algorithmic lines may be acceptable; a long but linear function may be clearer than many meaningless sub-functions. Investigate using **context** rather than applying an absolute formula.

## 17. Practice Scenario: Fixing Names and Expressions in a Promotion Service

A pull request adds a free-shipping check. Currently there is this hypothetical snippet:

~~~java
boolean a(boolean x, boolean y, BigDecimal z) {
    return x || y && z.compareTo(new BigDecimal("500000")) >= 0;
}
~~~

The author explains:
- **x**: customer is PREMIUM.
- **y**: order is still active.
- **z**: subtotal VND.
- Business rule: **cancelled orders never get free shipping**; if the order is active, PREMIUM gets free shipping, and regular customers get free shipping when subtotal is from 500,000 VND.

### Questions

1. Does the current expression satisfy the rule "cancelled orders never get free shipping"?
2. How would you name the method, parameters, and constants?
3. Should a parenthesized boolean expression or guard clauses be used?
4. Which test cases are needed around the threshold and by order status?
5. If the rule already exists elsewhere, how should duplication be handled?
6. Should we immediately create a policy framework with multiple interfaces and factories?

### Analysis Hints

The expression above is equivalent to:

~~~java
return premium || (orderActive && reachedThreshold);
~~~

A PREMIUM customer still gets free shipping even when the order is no longer active; this is a bug if the contract forbids it. The expression matching the rule is:

~~~java
boolean qualifiesForFreeShipping =
        orderActive && (premium || reachedThreshold);
~~~

Example of clear naming:

~~~java
private static final BigDecimal FREE_SHIPPING_THRESHOLD_VND =
        new BigDecimal("500000");

boolean qualifiesForFreeShipping(
        boolean orderActive,
        boolean premiumCustomer,
        BigDecimal subtotalVnd) {

    Objects.requireNonNull(subtotalVnd, "subtotalVnd");
    if (subtotalVnd.signum() < 0) {
        throw new IllegalArgumentException("negative subtotal");
    }

    boolean reachedThreshold =
            subtotalVnd.compareTo(FREE_SHIPPING_THRESHOLD_VND) >= 0;

    return orderActive && (premiumCustomer || reachedThreshold);
}
~~~

The name **orderActive** here is only accurate if the business confirmed it is equivalent to "order is valid and not cancelled" under the promotion policy. If there are other states such as **PAID**, **REFUNDED**, **EXPIRED** with distinct rules, use a more specific business condition instead of a single boolean that can hide multiple states.

Tests should cover: **cancelled PREMIUM**, **active PREMIUM below threshold**, **regular customer below threshold**, **at threshold**, **above threshold**, and **negative subtotal**. Even a clean expression can still be wrong without boundary tests.

If a similar policy is used across channels, identify **who owns the rule** and avoid duplicating knowledge. However, do not build a large abstract framework before there are multiple policies with genuine reasons to vary.

## 18. Self-Practice Exercises

### Exercise 1 — Improve Names While Preserving the Contract

Given the code:

~~~java
BigDecimal x = getA(order);
BigDecimal y = getB(order);
BigDecimal z = x.add(y);
send(z);
~~~

Assume **getA** returns the pre-tax amount, **getB** returns the tax, and **send** submits the payable amount to the payment gateway.

Rename the variables and methods so a new reader can understand the meaning. Distinguish the **calculation** part from the **payment submission** part, and explain why renaming **does not by itself guarantee the formula is right**.

*Hint:* Use **subtotal**, **taxAmount**, **payableAmount**, **calculate...**, **submitPayment...** when matching the contract. Verify currency units and any missing fees before concluding.

### Exercise 2 — Choose Formatting Conventions

Two team members use different formatters. One uses 4 spaces, the other uses 2 spaces; every pull request shows hundreds of lines changing only indentation.

Propose a process to align configurations in the editor, build, and CI, while handling legacy files without obscuring functional changes.

*Hint:* Choose one source of truth, test on representative files, update guides/CI, and separate large formatting passes from business changes.

### Exercise 3 — Distinguish Different Names With the Same Meaning

In the application, **clientId**, **userId**, and **customerId** are currently used for the same data across three layers. However, the operations team says "client" sometimes also names an integrating application.

What should you ask before renaming? Propose a glossary and boundary mapping locations to reduce confusion.

*Hint:* Never assume three names are always equivalent. Confirm which entity the ID belongs to, who generates it, and which source is authoritative; consider compatibility when renaming public fields.

### Exercise 4 — Boolean Conditions and States

Given the code:

~~~java
boolean canShip =
        !orderNotPaid && (!addressMissing || express);
~~~

Describe the condition in words, then ask whether **express** is truly allowed to bypass the address requirement. Write a better-named and better-expressed version **after confirming the business rule**, along with two tests that catch operator-precedence mistakes.

*Hint:* You cannot infer rules solely from a desire to "prettify" names. An express case missing an address is an important edge case.

### Exercise 5 — Comments About Why

A piece of code uses **Instant** to compute the transaction timestamp, and the author added the comment "get current time", without stating why a time zone is chosen. The reporting team needs to aggregate by the customer's local day.

Rewrite the names/types and comment so as to distinguish an **absolute instant in time** from a **business day**, and propose a test for cases near midnight in the target time zone.

*Hint:* **Instant** does not determine a regional calendar date on its own; **ZoneId** and a rule defining the reporting day are required.

### Exercise 6 — Review a PR With Mixed Change Types

A PR renames **total** to **payableVnd**, adds a check for negative quantities, auto-formats an entire package, and renames the public JSON field **total** to **payableVnd**.

Categorize:
- What relates only to formatting?
- What changes behavior?
- What risks breaking an external contract?
- How should commits or tests be split?

*Hint:* Renaming an internal variable differs from renaming a JSON field; adding validation is a behavioral change; broad formatting should be separated for easier review.

## 19. Knowledge Self-Check

**Question 1.** If all code goes through a formatter, can we conclude the system is semantically consistent and easy to maintain?

*Answer:* No. A formatter mainly standardizes visual presentation. Domain vocabulary, contracts, responsibilities, boundary conditions, and side effects still require design, tests, and review.

**Question 2.** Why can **subtotalVnd** be more useful than **total**?

*Answer:* It expresses the kind of total and its unit, reducing the risk of confusing it with post-fee or post-tax totals. Still, the name must match the actual data and calculation policy.

**Question 3.** Must a **final** field always use **UPPER_SNAKE_CASE**?

*Answer:* No. Constants typically follow UPPER_SNAKE_CASE, but final local variables or fields holding mutable references do not automatically carry constant semantics. Look at the value kind and project standard.

**Question 4.** Should we always convert **if** into a ternary expression to reduce line count?

*Answer:* No. A shorter expression is only better when it makes intent clearer. With multiple conditions, branches, or side effects, if/switch and decision tables can be easier to understand.

**Question 5.** Why is the comment "add fee to total" usually less useful than a comment about why the fee is locked at confirmation time?

*Answer:* The addition is already visible in code; the reason for selecting the historical value is a business rule hard to deduce and needs protection during future edits.

**Question 6.** Should we rename every public API field to a new camelCase style just because the team agreed on a standard?

*Answer:* Do not rename blindly. Check clients, serialization, versioning, and compatibility plans; internal code and public boundaries have different constraints.

**Question 7.** Can a boolean named **notInactive** be immediately renamed to **active**?

*Answer:* Only when the two names are exact equivalents under the state model. "Not inactive" might encompass other states, so the contract must be checked.

**Question 8.** A code snippet is 10% faster in a microbenchmark, but the API's p99 latency does not change. Should we keep the harder-to-read version?

*Answer:* Not without stronger justification. Consider the bottleneck of the overall flow and the maintenance trade-off; improving one calculation does not necessarily impact user-level latency.

## Key Takeaways

**Formatting, naming, and expression conventions** help developers read code through predictable patterns. Formatting reduces noise; naming communicates roles, units, and domain terms; expression clarifies conditions, sequencing, and side effects. In Java, use familiar naming conventions, consistent format/lint tools, and behavior-protecting tests, while choosing names and structure based on **real contracts** rather than slogans. Good conventions are automated for mechanical aspects, explained in code review for semantic aspects, and adjusted deliberately when context changes.
