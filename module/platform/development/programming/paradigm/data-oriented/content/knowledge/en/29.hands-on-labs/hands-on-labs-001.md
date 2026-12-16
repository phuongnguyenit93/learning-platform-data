# Separating Order Data from Behavior-Bearing Classes

## Lab Objectives and Deliverables

This is a hands-on lab in the **Hands-on Labs** chapter of the **DATA_ORIENTED_PROGRAMMING** module. We transform an order model that simultaneously holds state and executes business logic into data classes with clear contracts, pure processing functions, and a side-effect orchestration layer. The goal is not to forbid object-oriented programming: the goal is to **separate data representation from transformations**, limit hard-to-control mutable state, and lay the groundwork for performance measurement, batch processing, memory layout, and exploring AoS/SoA when data volume is large enough.

After this lab, learners will be able to:

- Analyze a legacy **Order** class that mixes data, pricing, persistence, and payment gateway calls.
- Lock down data invariants and the pricing contract **before refactoring**.
- Design **OrderData**, **OrderLine**, **PricingPolicy**, and **PriceBreakdown** using Java 17 records, input validation steps, and observable outputs.
- Write a **pure pricing function**: given the same order and policy, it returns the same result without calling DB/HTTP or mutating the order.
- Avoid pitfalls with **null, empty orders, zero, monetary amounts, currency units, quantities, and rounding**; use overflow-checked integer arithmetic.
- Place side effects at **CheckoutService/application boundary** with clear error handling, retries, and idempotency.
- Feed data from the legacy model into the new model using an **adapter**, reconcile before/after results, and migrate incrementally without breaking existing clients.
- Design a **batch/SoA** processing variant and determine when layout conversion is worth the cost.
- Verify correctness, immutability, boundary values, concurrency, and before/after measurability.

**Deliverables to submit** when completing the lab independently: data contract, responsibility separation diagram, runnable Java 17 code, input and output checks, reconciliation table against the legacy model, a small rollback-capable rollout plan, and an evidence-backed note on performance.

## 1. Scenario: An Order Class Doing Too Much

Suppose a sales service serves two flows:

1. Users add items, preview the total amount, and confirm payment.
2. Staff generate a daily order total report from millions of transaction lines.

The first version of the project has an **Order** class that acts as a data container, holds pricing rules, and calls external systems.

### 1.1. Pseudocode of the Legacy Class

~~~java
// Illustrative snippet of the legacy design, not a complete compilable file.
public class LegacyOrder {
    private String orderId;
    private String customerId;
    private List<MutableLine> lines = new ArrayList<>();
    private double total;

    private OrderRepository repository;
    private PaymentGateway gateway;

    public void addLine(String sku, double unitPrice, int quantity) {
        lines.add(new MutableLine(sku, unitPrice, quantity));
        total = 0.0; // Invalidate cache via mutable state.
    }

    public double calculateTotal() {
        // May read current discount configuration or mutate state.
        // May use floating-point for money without a rounding contract.
        // May call repository to fetch missing data.
        return total;
    }

    public void checkout() {
        double amount = calculateTotal();
        repository.save(this);
        gateway.charge(customerId, amount);
    }
}
~~~

This snippet is intentionally simplified to expose the issues; it is **not an accurate business baseline** and must not be used for direct timing comparisons against new code.

The responsibilities currently mixed together:

| Group | Responsibility | Consequence When Combined |
|---|---|---|
| Data | Order ID, customer ID, line items | Mutable object has multiple mutation paths |
| Validation | Price, quantity, SKU | May only be checked at a few entry points |
| Pricing | Subtotal, discount, tax, shipping fee | Hard to invoke standalone; may read global config |
| Persistence | Saving order or state | Unit tests must mock the database |
| Payment | Calling out-of-process gateway | Errors/retries and transactions are mixed with calculation |
| Cache | Writing and invalidating the total field | Easily becomes stale data |
| Reporting | Scanning many orders and aggregating | Risks loading an entire unnecessary object graph |

### 1.2. Why Is This a Problem for Data-Oriented Programming?

In **DATA_ORIENTED_PROGRAMMING**, we want to explicitly specify which columns/fields an operation needs, reduce hidden state, and allow different representations based on need.

If every total calculation must:

- Instantiate a full **LegacyOrder**.
- Inject a repository/gateway into the object.
- Read or mutate **total** as a cache.
- Call methods that may have side effects.

then using the data as input for batches, simulations, benchmarks, or a pure worker becomes difficult. A loop processing **10 million order lines** does not need permission to invoke payments.

### 1.3. Do Not Equate OO Structure with Poor Performance

A class holding data and methods is not inherently wrong or slow. For small orders, a behavior-rich model can be very easy to understand. The reason for refactoring in this lab is that **the processing path needs repeated recalculation, independent verification, and has error-prone side effects**.

Any claim of "faster" must still be measured under equivalent conditions. Separating records and functions does not by itself guarantee better CPU, RAM, or throughput.

## 2. Lab Scope and Assumptions

We fix a relatively small pricing contract so it can be verified end-to-end. This is a **hypothetical problem for learning purposes**, not tax, fee, or promotional regulations applicable to any real market.

### 2.1. Single Order Data

~~~text
OrderData
  orderId: String
  customerId: String
  currency: "USD"
  lines: nonempty immutable List<OrderLine>

OrderLine
  sku: String
  unitPriceCents: long
  quantity: int
~~~

In this lab, only **USD with two decimal places** is supported, using **cents** as the integer unit. For example, **12,000 cents = 120 USD**. Do not assume all currencies worldwide have two decimal places; when extending to VND/JPY or other currencies, the smallest unit and rounding policy must be defined per specific currency.

**SKU** is an item identifier in this hypothetical system. Two lines with the same SKU may appear because the lab's domain rules do not require merging lines; if a real project mandates unique SKUs per order, additional constraints and tests are required.

### 2.2. Fixed Pricing Rules

| Rule | Contract |
|---|---|
| Unit price | Positive integer in cents |
| Quantity | Integer greater than 0 |
| Subtotal | Sum of unitPriceCents × quantity across all lines |
| Discount | If subtotal ≥ 10,000 cents, 10% off subtotal |
| Discount rounding | Round half-up to the nearest cent |
| Net | Subtotal − discount |
| Illustrative tax | 8% of net, rounded half-up to the nearest cent |
| Shipping | 1,500 cents if net < 15,000; free if net ≥ 15,000 |
| Total | Net + tax + shipping |
| Empty order | Invalid in this lab |
| Overflow | Reject via checked arithmetic; do not wrap numbers |

**Note:** The 8% tax and 1,500-cent shipping fee are illustrative parameters. Real tax laws may calculate per line, by customer location, product tax code, shipping fees, and various rounding modes. Do not use illustrative code for real invoicing without replacing the contract and verifying local regulations.

### 2.3. Examples with Expected Results

Order A:

~~~text
SKU BOOK: unitPriceCents = 12000, quantity = 1
SKU PEN:  unitPriceCents =  3000, quantity = 2

Subtotal           = 12000 + 3000*2 = 18000
Discount (10%)     = 1800
Net                = 16200
Tax (8%)           = 1296
Shipping           = 0 (net >= 15000)
Total              = 17496 cents = 174.96 USD
~~~

Order B:

~~~text
SKU ERASER: unitPriceCents = 1000, quantity = 2

Subtotal           = 2000
Discount           = 0 (below 10000 threshold)
Net                = 2000
Tax (8%)           = 160
Shipping           = 1500
Total              = 3660 cents = 36.60 USD
~~~

These two examples are **golden cases** to verify the refactor: if the new version produces different results without a change in business requirements, it is not yet considered successful.

## 3. Before and After Architecture Sketch

### 3.1. Before Separation

~~~text
             +-------------------+
UI/API ----> |  Mutable Order    |
             |-------------------|
             | id, customerId    |
             | mutable lines     |
             | cached total      |
             | addLine()         |
             | calculateTotal()  |
             | checkout()        |
             +----+----------+---+
                  |          |
                  v          v
               Database   Payment API
~~~

One object holds too much authority, making it very hard to use inside a side-effect-free kernel. Multiple places can mutate the same line list or cached total.

### 3.2. After Separation

~~~text
            API / Application
                    |
           validate request
                    |
                    v
               OrderData
       immutable value + invariants
                    |
                    | input
                    v
         +----------------------+
         | OrderPricing.quote() |
         | Pure calculation     |
         +-----------+----------+
                     |
                     v
              PriceBreakdown
                immutable
                     |
          +----------+-----------+
          |                      |
          v                      v
     API preview             CheckoutService
                                  |
                          +-------+--------+
                          |                |
                          v                v
                       Order DB       Payment gateway
~~~

**OrderData does not call the DB, does not record payments, and does not own a total cache.** OrderPricing does not read the clock, HTTP, or global config; every policy is passed via parameters.

### 3.3. Separated Contracts

| Component | Input | Output | Has Side Effects? |
|---|---|---|---|
| Request adapter | JSON/legacy DB row | OrderData | No, in pure converter |
| OrderData constructor | Received values | Valid data object | No |
| OrderPricing.quote | OrderData + PricingPolicy | PriceBreakdown | No |
| CheckoutService | Confirmation command and ports | Receipt/result | Yes, must orchestrate |
| Repository adapter | OrderId/snapshot | Storage state | Has I/O |
| Payment gateway adapter | Amount, idempotency key | Payment result | Has I/O |
| Batch builder | N OrderData | Bounded SoA/chunk | Mutates buffer it owns |
| Analytics kernel | Read-only SoA | Aggregate | No, if designed pure |

A good design does not require a large number of classes. What matters is **responsibilities, invariants, and state mutation ownership**.

## 4. Analyzing Data Boundaries Before Coding

### 4.1. Price and Quantity Are Data, Not Payment Methods

A line item:

~~~text
OrderLine(sku="BOOK", unitPriceCents=12000, quantity=1)
~~~

does not need to know whether the customer has sufficient funds, which SDK the payment provider uses, or whether the DB transaction has committed. Those factors do not change the **data value of the line item**.

### 4.2. Do Not Store Total in Two Sources of Truth

If a mutable Order has both:

~~~text
lines = [...]
total = 17496
~~~

then modifying lines while forgetting to recalculate total creates two conflicting truths. This lab uses **PriceBreakdown as a derived result**.

In real commerce systems, the total at checkout time may need to be **frozen in an invoice/receipt with a policy version** for reconciliation. This differs from a mutable cache inside an entity: a confirmed transaction snapshot has a clear origin, currency, version, and lifecycle.

### 4.3. Policy Must Be an Explicit Input

A function:

~~~text
quote(order) -> reads DiscountSettings.global
~~~

is not pure with respect to OrderData because the same order can yield different results when global config changes.

A clearer signature:

~~~text
quote(order, pricingPolicy) -> priceBreakdown
~~~

If effective dates or customer tiers must be considered, add a **policy revision/time context** to the input or select the policy before calling. Do not read the current wall clock inside a hot kernel and assume the result will be reproducible.

### 4.4. Pass Only Truly Needed Data into the Kernel

Core pricing currently only needs:

~~~text
unitPriceCents
quantity
policy
~~~

It does not need:

~~~text
displayName, thumbnailUrl, productDescription,
paymentToken, customerEmail, shippingAddress
~~~

When reading large batches, a **projection** containing only the required columns can be selected. This is an intersection between contract design and locality optimization, though not every order in the API necessarily needs to be converted to SoA.

## 5. Rules for Handling Monetary Amounts and Overflow

### 5.1. Why Not Use `double` for Money?

Binary floating-point numbers cannot accurately represent many decimal fractions. For example, 0.1 and 0.2 do not have finite binary representations. If rounding is not clearly defined, totals/taxes easily diverge when comparing systems.

This lab uses **long cents** for USD so addition, quantity multiplication, and equality checks have clearer meaning. Percentage calculations still require a **rounding policy**.

### 5.2. Half-Up on Non-Negative Money

With non-negative amountCents and integer percent from 0 to 100:

\[
\operatorname{roundHalfUpPercent}(a,p)
=\left\lfloor\frac{a\times p + 50}{100}\right\rfloor.
\]

For example, 10% of 10,005 cents = 1,000.5 cents, which rounds to 1,001 cents.

Multiplication and addition must be overflow-checked before division:

~~~java
static long percentHalfUp(long cents, int percent) {
    if (cents < 0 || percent < 0 || percent > 100) {
        throw new IllegalArgumentException("Invalid value range");
    }
    long product = Math.multiplyExact(cents, (long) percent);
    return Math.addExact(product, 50L) / 100L;
}
~~~

This rule applies to **non-negative monetary amounts and integer percentages** in this lab. For potentially negative amounts, multiple tax tiers, other currencies, or calculations whose intermediate values exceed `long`, a more appropriate rule and numeric type—such as `BigDecimal` or larger-scale integers with overflow checks—is needed.

### 5.3. Checked Multiplication and Addition

~~~java
long lineTotal = Math.multiplyExact(unitPriceCents, (long) quantity);
subtotal = Math.addExact(subtotal, lineTotal);
~~~

If the result exceeds **long** range, `Math.multiplyExact`/`Math.addExact` throws **ArithmeticException**. This is better than getting unexpected negative numbers from wrap-around.

In a real system, overflow can be caught at the adapter/application boundary to return an appropriate business or data-quality error code. Never silently convert an overflowed negative number to 0.

### 5.4. Monetary Units in APIs

Avoid having an API return a **total** field without currency/scale. For example:

~~~json
{
  "currency": "USD",
  "totalCents": 17496
}
~~~

clearly explains what **17496** means. When multiple currencies exist, the model should include a currency field or a sufficiently constrained `Money` type so USD and VND are never accidentally added together.

## 6. Designing Immutable Data with Java 17 Records

Java 17 has **record**, which declares value structures and generates constructor/accessors/equals/hashCode/toString. However, records are **not automatically deep-immutable**: if a record holds a mutable `List` and retains a direct reference, internal state can still change.

### 6.1. Invariants of OrderLine

- SKU must not be null or blank.
- unitPriceCents must be positive.
- quantity must be positive.

### 6.2. Invariants of OrderData

- orderId and customerId must not be null/blank.
- Currency is **USD** within the scope of this example.
- lines must be non-null and non-empty.
- lines is **defensively copied**, not retaining the caller's mutable List.
- No null elements.

### 6.3. Invariants of PricingPolicy

- Subtotal threshold for discount is non-negative.
- Discount/tax percent is from 0 to 100.
- Shipping fee and free-shipping threshold are non-negative.
- Policy is an immutable value and does not read external settings on its own.

### 6.4. Why Records Do Not Replace Domain Validation

If you only write:

~~~java
record OrderLine(String sku, long unitPriceCents, int quantity) {}
~~~

Java still allows:

~~~text
OrderLine(null, -100, 0)
~~~

To make the data contract explicit, validation is needed in the constructor or factory. When multiple ingestion paths exist (JSON/DB/CSV), all should go through the same contract rather than validating only at the controller.

## 7. Main Lab: Complete Java 17 Program

Save the entire following example into a file named **OrderSeparationLab.java** in a separate practice directory managed by the learner. The code uses standard Java 17 APIs and does not require ORM, Spring, Maven, or a real backend.

### 7.1. Full Source Code

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class OrderSeparationLab {
    private OrderSeparationLab() {}

    public record OrderLine(
        String sku,
        long unitPriceCents,
        int quantity
    ) {
        public OrderLine {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank()) {
                throw new IllegalArgumentException("sku must not be blank");
            }
            if (unitPriceCents <= 0) {
                throw new IllegalArgumentException(
                    "unitPriceCents must be positive"
                );
            }
            if (quantity <= 0) {
                throw new IllegalArgumentException(
                    "quantity must be positive"
                );
            }
        }
    }

    public record OrderData(
        String orderId,
        String customerId,
        String currency,
        List<OrderLine> lines
    ) {
        public OrderData {
            requireNonBlank(orderId, "orderId");
            requireNonBlank(customerId, "customerId");
            if (!"USD".equals(currency)) {
                throw new IllegalArgumentException(
                    "This example only supports currency USD"
                );
            }
            Objects.requireNonNull(lines, "lines");
            lines = List.copyOf(lines); // Copy and reject null elements.
            if (lines.isEmpty()) {
                throw new IllegalArgumentException(
                    "Order must have at least one line"
                );
            }
        }
    }

    public record PricingPolicy(
        String currency,
        long discountThresholdCents,
        int discountPercent,
        int taxPercent,
        long shippingFeeCents,
        long freeShippingAtCents
    ) {
        public PricingPolicy {
            if (!"USD".equals(currency)) {
                throw new IllegalArgumentException(
                    "This example only supports currency USD"
                );
            }
            if (discountThresholdCents < 0) {
                throw new IllegalArgumentException(
                    "discountThresholdCents must be non-negative"
                );
            }
            if (discountPercent < 0 || discountPercent > 100) {
                throw new IllegalArgumentException(
                    "discountPercent out of [0, 100]"
                );
            }
            if (taxPercent < 0 || taxPercent > 100) {
                throw new IllegalArgumentException(
                    "taxPercent out of [0, 100]"
                );
            }
            if (shippingFeeCents < 0 || freeShippingAtCents < 0) {
                throw new IllegalArgumentException(
                    "Shipping fee/threshold must not be negative"
                );
            }
        }
    }

    public record PriceBreakdown(
        long subtotalCents,
        long discountCents,
        long netCents,
        long taxCents,
        long shippingCents,
        long totalCents
    ) {
        public PriceBreakdown {
            if (subtotalCents < 0 || discountCents < 0 ||
                netCents < 0 || taxCents < 0 ||
                shippingCents < 0 || totalCents < 0) {
                throw new IllegalArgumentException(
                    "Price components must not be negative"
                );
            }
            if (discountCents > subtotalCents ||
                Math.subtractExact(subtotalCents, discountCents)
                    != netCents) {
                throw new IllegalArgumentException(
                    "Subtotal/discount/net mismatch"
                );
            }
            long expectedTotal = Math.addExact(
                Math.addExact(netCents, taxCents),
                shippingCents
            );
            if (expectedTotal != totalCents) {
                throw new IllegalArgumentException(
                    "Net/tax/shipping/total mismatch"
                );
            }
        }
    }

    private static void requireNonBlank(String s, String field) {
        if (s == null || s.isBlank()) {
            throw new IllegalArgumentException(field + " is blank");
        }
    }

    public static final class OrderPricing {
        private OrderPricing() {}

        private static long percentageHalfUp(
            long nonnegativeCents,
            int percentage
        ) {
            if (nonnegativeCents < 0 ||
                percentage < 0 || percentage > 100) {
                throw new IllegalArgumentException(
                    "Invalid percentage arguments"
                );
            }
            long scaled = Math.multiplyExact(
                nonnegativeCents, (long) percentage
            );
            return Math.addExact(scaled, 50L) / 100L;
        }

        // PURE: same order and policy -> same breakdown or same error.
        public static PriceBreakdown quote(
            OrderData order,
            PricingPolicy policy
        ) {
            Objects.requireNonNull(order, "order");
            Objects.requireNonNull(policy, "policy");
            if (!order.currency().equals(policy.currency())) {
                throw new IllegalArgumentException(
                    "Currency mismatch between order and policy"
                );
            }

            long subtotal = 0L;
            for (OrderLine line : order.lines()) {
                long lineTotal = Math.multiplyExact(
                    line.unitPriceCents(), (long) line.quantity()
                );
                subtotal = Math.addExact(subtotal, lineTotal);
            }

            long discount = subtotal >= policy.discountThresholdCents()
                ? percentageHalfUp(subtotal, policy.discountPercent())
                : 0L;

            long net = Math.subtractExact(subtotal, discount);
            long tax = percentageHalfUp(net, policy.taxPercent());
            long shipping = net >= policy.freeShippingAtCents()
                ? 0L
                : policy.shippingFeeCents();
            long total = Math.addExact(
                Math.addExact(net, tax),
                shipping
            );

            return new PriceBreakdown(
                subtotal, discount, net, tax, shipping, total
            );
        }
    }

    private static void require(
        boolean condition,
        String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void expectInvalid(Runnable action) {
        try {
            action.run();
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new AssertionError("Should have rejected invalid input");
    }

    private static void expectOverflow(Runnable action) {
        try {
            action.run();
        } catch (ArithmeticException expected) {
            return;
        }
        throw new AssertionError("Should have detected overflow");
    }

    public static void main(String[] args) {
        PricingPolicy policy = new PricingPolicy(
            "USD",
            10_000L, // 10% discount when subtotal >= 100 USD.
            10,
            8,       // Illustrative tax: 8% of net.
            1_500L,  // Shipping: 15 USD.
            15_000L  // Free shipping if net >= 150 USD.
        );

        OrderData orderA = new OrderData(
            "O-001", "C-001", "USD",
            List.of(
                new OrderLine("BOOK", 12_000L, 1),
                new OrderLine("PEN", 3_000L, 2)
            )
        );
        PriceBreakdown a = OrderPricing.quote(orderA, policy);

        require(a.subtotalCents() == 18_000L, "Wrong Subtotal A");
        require(a.discountCents() == 1_800L, "Wrong Discount A");
        require(a.netCents() == 16_200L, "Wrong Net A");
        require(a.taxCents() == 1_296L, "Wrong Tax A");
        require(a.shippingCents() == 0L, "Wrong Shipping A");
        require(a.totalCents() == 17_496L, "Wrong Total A");

        OrderData orderB = new OrderData(
            "O-002", "C-002", "USD",
            List.of(new OrderLine("ERASER", 1_000L, 2))
        );
        PriceBreakdown b = OrderPricing.quote(orderB, policy);
        require(b.subtotalCents() == 2_000L, "Wrong Subtotal B");
        require(b.discountCents() == 0L, "Wrong Discount B");
        require(b.taxCents() == 160L, "Wrong Tax B");
        require(b.shippingCents() == 1_500L, "Wrong Shipping B");
        require(b.totalCents() == 3_660L, "Wrong Total B");

        // Round-half-up when 10% of 10005 cents equals 1000.5 cents.
        OrderData roundingCase = new OrderData(
            "O-003", "C-003", "USD",
            List.of(new OrderLine("BOOKLET", 10_005L, 1))
        );
        PriceBreakdown c = OrderPricing.quote(roundingCase, policy);
        require(c.discountCents() == 1_001L, "Wrong Rounding");
        require(c.netCents() == 9_004L, "Wrong Net rounding");
        require(c.taxCents() == 720L, "Wrong Tax rounding");
        require(c.shippingCents() == 1_500L, "Wrong Shipping");
        require(c.totalCents() == 11_224L, "Wrong Total rounding");

        // Pure operation: does not mutate order or policy.
        require(
            OrderPricing.quote(orderA, policy).equals(a),
            "Same input must yield same result"
        );

        // Defensive copy: does not retain caller's mutable List.
        ArrayList<OrderLine> callerLines = new ArrayList<>();
        callerLines.add(new OrderLine("EXTRA", 500L, 1));
        OrderData detached = new OrderData(
            "O-004", "C-004", "USD", callerLines
        );
        callerLines.clear();
        require(detached.lines().size() == 1, "External alias mutated order");
        try {
            detached.lines().clear();
            throw new AssertionError("List must be unmodifiable");
        } catch (UnsupportedOperationException expected) {
            // Protected via List.copyOf.
        }

        expectInvalid(() -> new OrderLine("", 100L, 1));
        expectInvalid(() -> new OrderLine("SKU", -1L, 1));
        expectInvalid(() -> new OrderLine("SKU", 100L, 0));
        expectInvalid(() -> new OrderData(
            "O-005", "C-005", "USD", List.of()
        ));
        expectInvalid(() -> new PricingPolicy(
            "USD", 10_000L, 101, 8, 1_500L, 15_000L
        ));

        OrderData veryLarge = new OrderData(
            "O-006", "C-006", "USD",
            List.of(new OrderLine("BIG", Long.MAX_VALUE, 2))
        );
        expectOverflow(() -> OrderPricing.quote(veryLarge, policy));

        System.out.println("Order A = " + a);
        System.out.println("Order B = " + b);
        System.out.println("Rounding case = " + c);
        System.out.println("All order separation checks passed");
    }
}
~~~

### 7.2. How to Run

In the directory containing the file:

~~~text
javac OrderSeparationLab.java
java OrderSeparationLab
~~~

When JDK 17 runs properly, the program must print the breakdowns of the three cases and the final line:

~~~text
All order separation checks passed
~~~

This is an instruction for learners to run independently on a Java 17 environment; **authoring this lesson does not include executing or certifying the build**. To integrate into a real project, corresponding compilation tests and test suites are required.

### 7.3. What Has Been Separated?

**OrderLine/OrderData:** holds data and validates invariants; unaware of final prices and makes no external service calls.

**PricingPolicy:** business configuration data passed in explicitly, not a mutable global singleton.

**OrderPricing.quote:** deterministic transformation on valid input data; does not touch database, payment, or console.

**PriceBreakdown:** derived result that self-validates arithmetic relationships among subtotal/discount/net/tax/shipping/total.

**main:** harness demonstrating checks; not the place for production service pricing logic.

### 7.4. Why Does PriceBreakdown Still Have Validation?

A caller might construct **PriceBreakdown** directly without going through **OrderPricing**. If PriceBreakdown is a public value, constructor validation minimally preserves the arithmetic relationships:

\[
net=subtotal-discount
\]

\[
total=net+tax+shipping.
\]

It does **not** prove that tax and discount match a policy; that belongs to pricing computation or checks that have full inputs. For real invoices, currency and policy/tax revision should also be attached to the confirmed snapshot.

### 7.5. Why Doesn't OrderData Deep-Copy Everything?

**OrderLine** is a record containing String, long, and int. String cannot be mutated via standard APIs and primitives do not alias mutable objects, so `List.copyOf` makes the line collection sufficiently safe for the sample contract.

If a line item contained **List\<MutableOption\>**, `List.copyOf` at the outer level alone would **not deep-copy the options**. When extending the data model, ownership of each layer must be established.

### 7.6. Do Not Use Purity as an Excuse to Skip Checks

A pure function can still compute wrong results if quantity is negative, currency mismatches, or overflow occurs. Isolating side effects does not replace validation; purity makes **testing input and output conditions** easier.

## 8. Hands-On Experiment: Change Inputs and Predict Outputs

Before editing code, calculate the expected results by hand:

| Scenario | Subtotal | Discount | Net | Tax | Shipping | Total |
|---|---:|---:|---:|---:|---:|---:|
| One line 1,000 × 2 | 2,000 | 0 | 2,000 | 160 | 1,500 | 3,660 |
| One line 10,000 × 1 | 10,000 | 1,000 | 9,000 | 720 | 1,500 | 11,220 |
| One line 15,000 × 1 | 15,000 | 1,500 | 13,500 | 1,080 | 1,500 | 16,080 |
| Two lines 12,000 + 3,000 × 2 | 18,000 | 1,800 | 16,200 | 1,296 | 0 | 17,496 |
| One line 10,005 × 1 | 10,005 | 1,001 | 9,004 | 720 | 1,500 | 11,224 |
| One line 20,000 × 1 | 20,000 | 2,000 | 18,000 | 1,440 | 0 | 19,440 |

All numbers in the table are **cents under the example policy**, not dollars.

### 8.1. Discount Boundary

At subtotal **9,999**, no discount is applied; at subtotal **10,000**, a 10% discount applies. A wrong comparison condition **>** instead of **>=** will break this exact boundary.

### 8.2. Free Shipping Boundary

The rule is based on **net after discount**, not on subtotal. With subtotal 15,000 and discount 1,500, net is 13,500 so **shipping still applies**. This is an important case to catch reordered calculation steps.

### 8.3. Rounding Before or After Aggregation

This lab's policy rounds **after computing the order subtotal**. If discount/tax were rounded per line first and then summed, the result could differ by a few cents. Both approaches can appear in real systems, but the choice must follow the contract rather than being swapped silently during refactoring.

### 8.4. Zero Price and Free Gifts

In this lab **unitPriceCents > 0**, so free items are invalid. If a system supports zero-priced gifts, update the contract and tests explicitly rather than working around it by setting price to 1 cent and inventing an arbitrary discount.

### 8.5. Maximum Quantity Rules

The example only blocks `quantity <= 0`, not absurd quantities like 2,147,483,647. Production may need **maximum line quantity/order amount** per business rules to prevent abuse and bound memory/CPU. Checked arithmetic only prevents overflow; it does not prove an order is commercially reasonable.

## 9. Separating Processing from Where Data Is Stored

In real projects, data may come from:

- An HTTP JSON request.
- A SQL row and detail rows from an OrderLines table.
- An event sent from another system.
- A CSV/Parquet file for analytics.
- A LegacyOrder class provided by a previous version.

These sources should not force **OrderPricing** to import a REST framework, Hibernate/JPA entities, or a JSON serializer.

### 9.1. Recommended Data Flow

~~~text
External source
      |
      v
Source adapter:
  parse, validate schema/version,
  map unit and null
      |
      v
OrderData (canonical)
      |
      v
OrderPricing.quote()
      |
      v
PriceBreakdown
      |
      v
Output adapter:
  HTTP response / stored invoice / report
~~~

**Adapters** handle representation conversions. **Pricing** handles business logic determinable from inputs. **Application service** handles I/O, authorization, transactions, and side effects.

### 9.2. ORM Entities Are Not Arbitrary DTOs

In JPA/Hibernate, an entity can have lifecycle state, lazy loading, dirty checking, and managed relationships. If the core directly accepts an entity:

~~~text
quote(ManagedOrderEntity entity)
~~~

then reading **entity.getLines()** may trigger unintended queries, or collections may mutate within a transaction.

An adapter can project entities into typed data with an independent lifecycle:

~~~text
OrderEntity + LineEntity
       |
       v
OrderData(List<OrderLine>)
       |
       v
OrderPricing.quote
~~~

Avoid loading an entire object graph just to compute a total. For large sets, consider a query projection fetching only `orderId`, `sku`, `quantity`, and the locked-in price.

### 9.3. Historical Price Is Not Today's Catalog Price

If LegacyOrder only stores SKU and quantity without storing `unitPrice` at order confirmation time, an adapter cannot arbitrarily pull **today's catalog price** and claim the results are equivalent.

This is a missing-information problem:

~~~text
Legacy: SKU A, quantity 2
Current catalog: 40 USD
Historical order price: 35 USD (not stored)
~~~

A valid conversion requires a time-stamped/versioned price source, or must flag records that cannot be accurately reconstructed. Never fabricate historical prices just to make migration pass.

## 10. Writing an Adapter for Legacy Order Data

For example, the legacy system stores prices as **USD decimal strings**, whereas the new core takes **integer cents**.

~~~text
LegacyLineRow:
  sku = "BOOK"
  priceUsd = "120.00"
  quantity = 1

OrderLine:
  sku = "BOOK"
  unitPriceCents = 12000
  quantity = 1
~~~

### 10.1. An Illustrative Java 17 Adapter

The following snippet can be saved to **LegacyOrderAdapter.java** and used alongside **OrderSeparationLab.java** from section 7 in the same directory. It runs once both files are compiled. This example maps a hypothetical schema only and does not read a real database.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class LegacyOrderAdapter {
    private LegacyOrderAdapter() {}

    public record LegacyLineRow(
        String sku,
        String priceUsd,
        int quantity
    ) {}

    public record LegacyOrderRow(
        String orderNumber,
        String customerRef,
        List<LegacyLineRow> rows
    ) {}

    private static long parseUsdCents(String raw) {
        Objects.requireNonNull(raw, "priceUsd");
        // Accept only numbers with at most 2 decimal places
        // without rounding.
        BigDecimal decimal = new BigDecimal(raw);
        BigDecimal cents = decimal
            .setScale(2, RoundingMode.UNNECESSARY)
            .movePointRight(2);
        return cents.longValueExact();
    }

    public static OrderSeparationLab.OrderData decode(
        LegacyOrderRow source
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(source.rows(), "rows");

        ArrayList<OrderSeparationLab.OrderLine> lines =
            new ArrayList<>(source.rows().size());

        for (LegacyLineRow row : source.rows()) {
            Objects.requireNonNull(row, "legacy row");
            long priceCents = parseUsdCents(row.priceUsd());
            lines.add(new OrderSeparationLab.OrderLine(
                row.sku(), priceCents, row.quantity()
            ));
        }

        return new OrderSeparationLab.OrderData(
            source.orderNumber(),
            source.customerRef(),
            "USD",
            lines
        );
    }

    public static void main(String[] args) {
        LegacyOrderRow legacy = new LegacyOrderRow(
            "O-001", "C-001",
            List.of(
                new LegacyLineRow("BOOK", "120.00", 1),
                new LegacyLineRow("PEN", "30.00", 2)
            )
        );

        OrderSeparationLab.OrderData order = decode(legacy);
        OrderSeparationLab.PricingPolicy policy =
            new OrderSeparationLab.PricingPolicy(
                "USD", 10_000L, 10, 8, 1_500L, 15_000L
            );

        long result = OrderSeparationLab.OrderPricing
            .quote(order, policy)
            .totalCents();

        if (result != 17_496L) {
            throw new AssertionError("Wrong legacy conversion");
        }
        System.out.println("Legacy conversion verified");
    }
}
~~~

In a practice directory containing both files:

~~~text
javac OrderSeparationLab.java LegacyOrderAdapter.java
java LegacyOrderAdapter
~~~

Expected logical output:

~~~text
Legacy conversion verified
~~~

### 10.2. Parsing Policy Must Be Confirmed

`BigDecimal` avoids binary rounding errors when converting decimal strings to cents. However, the adapter above **accepts certain representations that a real source might disallow**, such as a plus sign or scientific notation, depending on `BigDecimal`'s parser behavior.

If the legacy schema only allows a strict **digits.decimals** form, validate syntax before calling `BigDecimal`. Additionally:

- Limit input string length.
- Check decimal places according to source rules.
- Distinguish missing/null from zero.
- Do not auto-trim or swap decimal separators without a contract.
- Use the currency field from the source if the real schema supports multiple currencies.

A converter must reflect the **real data contract**, not just run on a clean fixture.

### 10.3. The Adapter Handles Legacy Data Errors

When legacy prices are:

~~~text
"120.00"  -> 12000 cents
"120.001" -> cannot be represented exactly in cents, reject
"abc"     -> not a number, reject
null      -> missing price, reject per lab rules
"-2.00"   -> negative amount, rejected by OrderLine
~~~

Do not call:

~~~java
double parsed = Double.parseDouble(raw);
long cents = (long) (parsed * 100);
~~~

and treat it as a lossless conversion. Truncation, overflow, and precision require explicit policies.

### 10.4. Parsers and Business Logic Should Not Overlap

If the adapter both parses money and decides discounts:

~~~text
decodeLegacy() -> auto-apply 10% off -> create OrderData with altered price
~~~

then `OrderPricing` could apply the discount a **second time**. Let the adapter preserve historical values per the source definition, while pricing policy determines the rules. If legacy already recorded discounts on past transactions, there should be a separate **historical price snapshot**, rather than re-quoting it like a new order preview.

### 10.5. Compatibility with Legacy System Results

Suppose the legacy system rounded using **double** and produced different amounts than the new contract:

- First, document the **legacy behavior** accurately, including known bugs.
- Classify differences as **intentional bug fixes** or **regressions**.
- Do not silently overwrite finalized historical invoice data with new numbers.
- When transitioning between API versions, use the corresponding adapter/policy revision.

**Business equivalence** must be defined, not always assumed to be byte-for-byte identity.

## 11. The Application Layer Handles Checkout, Not OrderData

With the new design, **OrderData** has no method to call a payment gateway. Yet users still need to check out. Side effects must have an explicit owner:

~~~text
CheckoutCommand
    |
    v
Application / CheckoutService
    |
    +--> authorize customer
    +--> load immutable order snapshot and revision
    +--> select pinned pricing policy
    +--> OrderPricing.quote()  [pure]
    +--> create persisted payment intent
    +--> charge gateway with idempotency key
    +--> reconcile gateway result
    +--> persist confirmed/failed state
    +--> publish events via outbox if needed
~~~

### 11.1. Do Not Call Payment Inside Quote

The **/orders/O-001/preview** API may be called dozens of times as a user edits their cart. Each preview may only **compute and return prices**, with no authority to execute payments.

Conversely, **/checkout** is a command with side effects and requires idempotency, authorization, invoice state, and retry handling.

### 11.2. An Interface Describing the Boundary

~~~java
// Interfaces sketching the design, not a standalone runnable file.
interface OrderStore {
    VersionedOrder load(String orderId);
    void savePaymentIntent(
        String orderId, long expectedRevision,
        String paymentIntentId, long quotedCents
    );
    void markPaid(String paymentIntentId, String providerReceiptId);
}

interface PaymentPort {
    PaymentResult charge(
        String paymentIntentId,
        String customerId,
        long amountCents,
        String currency
    );
}
~~~

**VersionedOrder** and **PaymentResult** are domain types to be defined separately in a real project. They are shown as interface sketches to emphasize boundaries, not to promise that a transactional system can be safely deployed with only these few methods.

### 11.3. Why Are Payment States Needed?

A minimal model:

~~~text
DRAFT
   |
   v
PENDING_PAYMENT
   |           |
   v           v
 PAID        FAILED
~~~

On timeouts or delayed callbacks, the state may enter **UNKNOWN/RECONCILING** instead of being assumed FAILED. The gateway may have already charged the customer even though the client never received the response.

Never retry a charge with a **new idempotency key** solely because of a network timeout; query/retry according to the provider's contract to avoid double charging.

### 11.4. Do Not Assume a DB Transaction Wraps the Gateway

~~~text
Database commit -> HTTP payment -> Database commit
~~~

involves multiple operations outside a single local transaction. A DB transaction cannot automatically roll back a payment that already succeeded at an external provider.

Therefore checkout must have:

- A **stable paymentIntentId/idempotency key**.
- Order and price quote versions/revisions.
- A state machine and reconciliation mechanism.
- Clear distinction between request retries and new payment commands.
- Compensation/refund mechanisms when required by business rules.
- An audit trail of state transitions.

The goal of separating data from processing is **not to hide side effects**, but to place them where they can be controlled.

### 11.5. Do Not Re-Price a Paid Invoice with Current Policy

A policy might change from a 10% discount to 5% next month. A finalized receipt must retain **the amounts and policy revision from transaction time**, rather than re-running OrderPricing with new config and altering history.

A sound design distinguishes:

~~~text
OrderData / draft snapshot
PricingPolicy / revision
PriceBreakdown / price quote
ConfirmedInvoice / immutable payment snapshot
~~~

These data structures have different lifecycles and purposes; do not create a single mutable **total** field shared by all of them.

### 11.6. Authorization Is Still Required at the Application Boundary

OrderData is a pure value, but that does not permit any user to read another customer's order. CheckoutService must verify **caller, tenant, order ownership**, and transaction preconditions before reading/writing.

A pure pricing kernel should not carry session-based authorization logic, yet the adapter/application layer must not omit it.

## 12. Separating Data from Behavior Does Not Mean Removing All Methods from Records

In this lab, records mainly hold data and constructor validation. However:

- A simple **display()** method or accessor derived from fields can be reasonable if it does not blur boundaries.
- A **Money value object** with checked add/subtract methods can also be easy to understand.
- Pure domain behavior can be written as methods on immutable objects if contracts remain clear.

The core principle is:

~~~text
Data representation can be understood and verified independently
Processing has explicit inputs and outputs
Side effects have explicit boundaries and state transitions
~~~

There is no need to turn an entire program into thousands of static functions. **Data-Oriented Programming is a design choice centered around data and transformations**, not a syntax ban on OO constructs.

## 13. Immutability, Ownership, and Concurrency

### 13.1. OrderData Is a Value Snapshot

With Java records + immutable elements + `List.copyOf`:

~~~text
OrderData snapshot R
  lines[0] = immutable OrderLine
  lines[1] = immutable OrderLine
~~~

Multiple readers can read **the same snapshot** without synchronization to guard against List mutation (because there is no valid mutation path in this data model).

This does not make external things like databases, payment results, or sessions thread-safe. It only limits the scope of shared data objects.

### 13.2. To Modify a Cart, Create a New Value

~~~java
// Illustrative snippet assuming OrderData old and OrderLine extra are in scope.
ArrayList<OrderSeparationLab.OrderLine> changed =
    new ArrayList<>(old.lines());
changed.add(extra);
OrderSeparationLab.OrderData updated =
    new OrderSeparationLab.OrderData(
        old.orderId(), old.customerId(), old.currency(), changed
    );
~~~

This is **copy-on-update** at the list level for a small snapshot, not a mandatory way to update millions of lines with optimal performance.

### 13.3. Avoiding Lost Updates

Two requests read order revision 10 concurrently and produce different revision 11 candidates:

~~~text
Request A: add BOOK
Request B: add PEN
~~~

If both overwrite the old version without checking revision, one change can be lost.

Solutions include **optimistic concurrency** with expected revision/CAS, locks/transactions, or ordered command reducers. In-memory immutability does not solve lost updates in the database.

### 13.4. Immutability and Copy Cost

An order with a few lines is well-suited for small snapshots. A batch of millions of lines should not be copied in full whenever one record changes; alternatives include:

- Bounded chunks.
- Appropriate persistent collections.
- Partition-level copy-on-write.
- Mutable buffers with a single owner during the build phase, then publishing a read-only snapshot.

The choice depends on update frequency, reader count, memory budget, and maintainability.

### 13.5. A Read-Only View Is Not Automatically a Snapshot

If a worker receives a view that disallows calling **set**, yet the backing array is still being updated by a producer, the data can change while the worker is reading.

**Ownership/lifetime** matters more than an API name like **unmodifiable**. With asynchronous workers, do not return a buffer to a pool before consumers finish.

## 14. Test Suite After Separating Data

A successful refactor must preserve committed behavior. Compiling cleanly is not enough to prove it. Divide tests into four layers.

### 14.1. Constructor Invariant Checks

| Object | Input | Expected Result |
|---|---|---|
| OrderLine | SKU null/blank | Reject |
| OrderLine | unitPriceCents = 0 | Reject per lab rules |
| OrderLine | negative unitPriceCents | Reject |
| OrderLine | quantity = 0/negative | Reject |
| OrderData | orderId or customerId blank | Reject |
| OrderData | currency other than USD | Reject per example scope |
| OrderData | lines null | Reject |
| OrderData | lines empty | Reject |
| OrderData | List containing null | Reject |
| OrderData | Caller mutates List after creation | Object unchanged |
| PricingPolicy | discount/tax outside [0,100] | Reject |
| PricingPolicy | negative shipping/threshold | Reject |
| PriceBreakdown | net != subtotal − discount | Reject |
| PriceBreakdown | total != net + tax + shipping | Reject |

**Note:** Exception-type assertions must align with the contract. In the example, some places throw **IllegalArgumentException** while others throw **NullPointerException** from `Objects.requireNonNull` or `List.copyOf`. Production may map these to stable public error codes at the API boundary.

### 14.2. Golden Pricing Checks

Create fixtures for:

- Subtotal below the 10,000 threshold.
- Subtotal exactly 10,000.
- Subtotal just above 10,000.
- Net just below 15,000.
- Net exactly 15,000.
- Discount producing a half-cent result.
- Tax producing a half-cent result.
- Large prices without overflow.
- Prices/quantities causing overflow.
- Single line and multiple lines.

For each fixture, explicitly record:

~~~text
orderId
lines
policy revision
expected subtotal
expected discount
expected net
expected tax
expected shipping
expected total
~~~

Do not alter expected totals simply because a new version of the code prints different numbers; first analyze whether the contract changed.

### 14.3. Purity and Non-Mutation Checks

Given the same **OrderData** and the same **PricingPolicy**:

\[
quote(order,policy)=quote(order,policy)
\]

by value semantics. Repeated calls must not alter line ordering, quantities, or prices in the input.

However, **equal outputs across a few calls are not a formal proof of a pure function**. Also verify:

- No imports of repository/gateway/clock in `OrderPricing`.
- No mutable singletons or static counters.
- No global cache writes that alter results.
- No log/metrics side effects inside the hot kernel if the contract defines it as pure.

### 14.4. Adapter Checks

| Legacy Input | Result |
|---|---|
| "120.00" | 12,000 cents |
| "30.00" | 3,000 cents |
| "0.00" | Rejected by OrderLine per lab rules |
| "-1.50" | Rejected |
| "12.345" | Not exact in cents, rejected |
| "abc" | Unparseable, rejected |
| null | Rejected per contract |
| "999999999999999999999" | May exceed long cents, rejected |

These are specific to the **hypothetical legacy schema**. If a real source uses commas as decimal separators or includes currency codes, explicit policies must be added.

### 14.5. Application Behavior Checks

Verify that:

- Preview never calls `PaymentPort`.
- Checkout with an already-processed idempotency key does not charge a second time.
- Requests for another user's order are rejected at the boundary.
- Price quote is tied to the exact order revision/policy revision.
- Gateway timeout is not assumed to be definitely FAILED.
- Retrying after a crash can reconcile instead of creating a new payment intent.
- An already PAID order is never silently re-priced using the current discount.

These belong to **application/integration** tests; do not pack all of them into `OrderPricing` unit tests.

## 15. Property-Based Testing and Arithmetic Relations

Golden cases are useful, yet they can still miss large input spaces. With a generator of valid orders, check these properties:

### 15.1. Non-Negativity and Sum Relations

For every valid order and valid policy:

\[
subtotal\ge0,\quad discount\ge0,\quad
0\le discount\le subtotal.
\]

\[
net=subtotal-discount.
\]

\[
total=net+tax+shipping.
\]

Cases where arithmetic exceeds `long` must be rejected per contract, not treated as valid outputs.

### 15.2. Line Order Does Not Affect Results in This Lab

Without order-dependent discounts or per-line coupons, permuting **OrderLine** elements does not change total amounts.

~~~text
quote([BOOK, PEN], policy)
        ==
quote([PEN, BOOK], policy)
~~~

This is a **metamorphic property** testable across many permutations. It does not hold for all commerce systems; for example, a discount on the first item can depend on order, in which case that must be declared explicitly.

### 15.3. Splitting One Line into Two

If a SKU has quantity 5, it can be split into two lines at the same price with quantities 2 and 3. Under the current contract where discount/tax apply at the order subtotal level, the total remains unchanged.

~~~text
[SKU, 200 cents, qty 5]
               ≡
[SKU, 200 cents, qty 2],
[SKU, 200 cents, qty 3]
~~~

This property **does not apply** if a later model introduces per-line promotions, per-line packaging fees, SKU quantity caps, or per-line rounding.

### 15.4. Does Increasing Quantity Never Decrease Total?

Do not assume this as an invariant for all discount schemes. A free-shipping threshold or promotional rule can cause total to **drop locally** after adding a cheap item.

For instance, under this lab's own policy:

~~~text
Before: net = 14,999, shipping = 1,500.
After:  net = 15,000, shipping = 0.
~~~

Adding 1 cent of net can reduce the total by roughly 1,499 cents even for a valid order. That is why one should not write a property "adding items always increases total" when pricing policies have thresholds.

### 15.5. Preserving Monetary Values During Serialization

A JSON codec might turn:

~~~text
totalCents = 17496
~~~

into a floating-point number and round depending on another platform. APIs should define explicit formats for integer minor units and currency; if systems use JavaScript, watch out for `Number`'s safe integer limit when amounts exceed the safe range.

For large values, integer strings or decimal strings per contract can be used. Never claim JavaScript `Number` holds every `long` exactly.

## 16. From One Order to Many Orders: Batch Processing

A **view single cart** request can use `List<OrderLine>` very nicely. However, a job aggregating millions of orders has different needs.

### 16.1. Object-Based Traversal Path

~~~text
for each OrderData:
    for each OrderLine:
        accumulate price * quantity
~~~

If an ORM instantiates `OrderEntity` and `LineEntity` for every row, the working set may be larger than necessary when a job only needs subtotals. A SQL projection or JDBC batch can avoid loading unused fields.

### 16.2. Simple Columnar Representation

Once order lines are normalized, a batch can store:

~~~text
orderIds[]         [O1, O2, O3]
offsets[]          [0, 2, 3, 6]
unitPriceCents[]   [a, b, c, d, e, f]
quantities[]       [1, 2, 1, 3, 1, 4]
~~~

The `offsets` array has **length order count + 1**:

~~~text
O1 = lines indices [0, 2)
O2 = lines indices [2, 3)
O3 = lines indices [3, 6)
~~~

Each order occupies one contiguous slice in the line arrays. Accessing data by columns can reduce indirection compared to millions of object references when the workload fits.

### 16.3. Critical Invariants

- `offsets[0] = 0`.
- `offsets[i] <= offsets[i+1]`.
- `offsets[last] = lineCount`.
- Line column arrays all have length `lineCount`.
- `orderIds` has length equal to the number of offset intervals minus 1.
- Elements at index `j` of **unitPriceCents[]** and **quantities[]** belong to **the same order line**.
- Batches must not have another worker concurrently mutating data if the kernel is read-only.
- Currency/policy are tracked per order or guaranteed uniform for the batch.

If you sort a price array without sorting the quantity array by the exact same permutation, line totals become wrong.

### 16.4. Layout Conversion Cost Must Not Disappear from Reports

~~~text
Object source -> convert to SoA -> compute subtotal
~~~

Compared to:

~~~text
Object source -> compute subtotal directly
~~~

**T_compute(SoA)** may be lower, yet total **T_convert + T_compute(SoA)** may be higher when processed only once. If the same batch is scanned multiple times for analytics, conversion cost can be amortized.

Do not conclude SoA is faster from a microbenchmark that measures only the kernel after arrays have already been built.

### 16.5. Do Not Treat All Order Data as Primitives

Order ID, SKU, item descriptions, and multi-dimensional attributes may still need objects/strings or dictionary encoding. SoA does not mean turning everything into **int[]**.

Layout choice depends on:

- Which columns are read together.
- Data sizes and distributions.
- How joins by Order ID/SKU work.
- Insert/delete/update frequency.
- Snapshot and mutation requirements.
- Profiler and benchmark results on representative workloads.

## 17. Java 17 Example: Packing Order Lines into Columnar Arrays

The following snippet describes a **read-only projection** to compute batch subtotals. It does not replace `OrderData` or `PriceBreakdown` and cannot reconstruct full `OrderData` because **it does not store SKU or customerId**. This lossy nature must be documented rather than called a round-trip conversion.

### 17.1. Sample Code

Place this class in **OrderTotalsBatch.java** in the same directory as the section 7 example.

~~~java
import java.util.List;
import java.util.Objects;

public final class OrderTotalsBatch {
    private final String[] orderIds;
    private final int[] offsets;
    private final long[] unitPrices;
    private final int[] quantities;

    private OrderTotalsBatch(
        String[] orderIds,
        int[] offsets,
        long[] unitPrices,
        int[] quantities
    ) {
        this.orderIds = orderIds;
        this.offsets = offsets;
        this.unitPrices = unitPrices;
        this.quantities = quantities;
    }

    public static OrderTotalsBatch from(
        List<OrderSeparationLab.OrderData> orders
    ) {
        Objects.requireNonNull(orders, "orders");
        String[] ids = new String[orders.size()];
        int[] offsets = new int[
            Math.addExact(orders.size(), 1)
        ];

        int totalLines = 0;
        for (int i = 0; i < orders.size(); i++) {
            OrderSeparationLab.OrderData order =
                Objects.requireNonNull(orders.get(i), "order");
            ids[i] = order.orderId();
            offsets[i] = totalLines;
            totalLines = Math.addExact(
                totalLines, order.lines().size()
            );
        }
        offsets[orders.size()] = totalLines;

        long[] prices = new long[totalLines];
        int[] qty = new int[totalLines];
        int cursor = 0;
        for (OrderSeparationLab.OrderData order : orders) {
            for (OrderSeparationLab.OrderLine line : order.lines()) {
                prices[cursor] = line.unitPriceCents();
                qty[cursor] = line.quantity();
                cursor++;
            }
        }
        return new OrderTotalsBatch(ids, offsets, prices, qty);
    }

    public long[] subtotals() {
        long[] output = new long[orderIds.length];
        for (int i = 0; i < orderIds.length; i++) {
            long subtotal = 0L;
            for (int j = offsets[i]; j < offsets[i + 1]; j++) {
                long lineTotal = Math.multiplyExact(
                    unitPrices[j], (long) quantities[j]
                );
                subtotal = Math.addExact(subtotal, lineTotal);
            }
            output[i] = subtotal;
        }
        return output;
    }

    public String orderId(int index) {
        return orderIds[index];
    }

    public int orderCount() {
        return orderIds.length;
    }

    public static void main(String[] args) {
        OrderSeparationLab.OrderData first =
            new OrderSeparationLab.OrderData(
                "O-001", "C-001", "USD",
                List.of(
                    new OrderSeparationLab.OrderLine(
                        "BOOK", 12_000L, 1
                    ),
                    new OrderSeparationLab.OrderLine(
                        "PEN", 3_000L, 2
                    )
                )
            );
        OrderSeparationLab.OrderData second =
            new OrderSeparationLab.OrderData(
                "O-002", "C-002", "USD",
                List.of(
                    new OrderSeparationLab.OrderLine(
                        "ERASER", 1_000L, 2
                    )
                )
            );

        OrderTotalsBatch batch = from(List.of(first, second));
        long[] amounts = batch.subtotals();
        if (batch.orderCount() != 2 ||
            !"O-001".equals(batch.orderId(0)) ||
            !"O-002".equals(batch.orderId(1)) ||
            amounts[0] != 18_000L ||
            amounts[1] != 2_000L) {
            throw new AssertionError("Row alignment or subtotal error");
        }
        System.out.println("Batch subtotals verified");
    }
}
~~~

Run alongside section 7 code:

~~~text
javac OrderSeparationLab.java OrderTotalsBatch.java
java OrderTotalsBatch
~~~

Expected logical output:

~~~text
Batch subtotals verified
~~~

### 17.2. Why Separate Subtotal Calculation from Full Quote?

The batch example intentionally computes only **subtotal**, not discount/tax/shipping. It illustrates:

- Minimal data projection.
- Preserving order and row mapping via offsets.
- Processing many orders without allocating new Line objects in the hot loop.
- Not forcing every transformation to retain enough data to encode backward.

To compute a full quote, **policy and currency** per order must be carried or resolved, using the exact same formula/contract as `OrderPricing`. Never create a different tax formula solely to vectorize.

### 17.3. Bounded Batches Instead of Collecting All N

The example allocates arrays for the entire input List to keep the small sample easy to follow. In large jobs, prefer:

~~~text
Reader -> chunk B orders -> build columnar batch
       -> compute -> sink -> release/lease complete
       -> next chunk
~~~

Bound by **order count, line count, and bytes**, not just B orders: a single order can have hundreds of thousands of lines in bad data or edge cases.

### 17.4. What the Example Does Not Yet Handle

- Does not guarantee RAM bounds for lists of millions of orders.
- No streaming JDBC/file adapter.
- Does not handle multiple currencies and historical quotes.
- No buffer pool lifecycle or multi-thread synchronization.
- Does not handle dynamic updates/deletes.
- Does not prove the layout is faster than object code.

These are extension points for the lab; the code describes a **clear, testable processing unit**, not a complete production pipeline.

### 17.5. Check Integer Constraints and Array Capacity

The snippet uses **Math.addExact** when incrementing `offsets` and `totalLines` to detect integer overflow, yet memory allocation can still fail if the machine lacks heap space. In real deployments, enforce data limits before allocating large arrays rather than relying on `OutOfMemoryError` as a business validation mechanism.

Additionally, the input `OrderData` list still carries object overhead. For a truly bounded pipeline, load from the source in chunks with upper bounds on both line count and bytes.

## 18. ECS, SIMD, and Bounded Relevance

### 18.1. ECS Resembles Selecting Only Needed Data

In ECS, a system accesses only the components it needs. In the order domain, the pricing kernel only needs **unitPriceCents** and **quantity**, not payment tokens, addresses, or product images.

A comparison:

~~~text
Order processing:
  lineItem.price[] + lineItem.quantity[]
              |
              v
       subtotal kernel

ECS movement:
  position[] + velocity[]
              |
              v
       movement kernel
~~~

The shared idea is **processing-driven data access**. However, an order system does not need to be designed as an ECS; ECS is especially suited for dynamic entity/component sets and frequently iterating systems.

### 18.2. SIMD Does Not Apply Automatically to Every Pricing Rule

A loop multiplying **unitPrices[j] * quantities[j]** across columns may be a candidate for certain vectorization techniques, but:

- `long` integers and checked arithmetic must preserve overflow semantics.
- Orders have uneven offsets.
- Discounts/shipping have threshold branches.
- Whether the CPU/JVM/JDK supports suitable vector operations varies.
- Memory bandwidth may be the true bottleneck.

Never replace **Math.multiplyExact** with wrap-around multiplication solely because a vector instruction is faster if the contract requires overflow detection.

### 18.3. When Correctness Matters More Than Vectorization

In monetary calculations, percentages, rounding, and overflow can complicate vectorized kernels. A clear, correct, measured, and fast-enough `for` loop is often worth keeping over a hard-to-audit SIMD path.

Explore SIMD only when profiling proves a hot numeric kernel is worth optimizing and results can be verified across the full real input domain.

## 19. Reconciling Before and After Refactoring Behavior

A team should not replace `LegacyOrder` with `OrderData` just because the new code "looks cleaner." Compare the **observable contracts**:

| Aspect | LegacyOrder | New Design | Acceptance Criterion |
|---|---|---|---|
| Price & quantity | Mutable fields | Immutable OrderLine | No data loss/alteration |
| Subtotal calculation | Method on entity | Pure OrderPricing | Same result per locked contract |
| Discount | May read global config | PricingPolicy input | Same policy revision |
| Tax | May use double | Half-up cents | Differences must be approved if any |
| Shipping | Nested method in checkout | Quoted on net | Verify thresholds |
| Persisting Order | Entity calls repository | Application/Store adapter | Correct transaction/revision |
| Charging | Entity calls gateway | PaymentPort/CheckoutService | No duplicate charges |
| Preview | May have side effects | Pure quote | Executes no payment |
| Historical data | Legacy entity/DB schema V1 | Legacy adapter | Preserves exact semantics |
| Multi-order reporting | Full object graph | Projection/SoA per workload | Same results and tenant scope |

### 19.1. Freeze Requirements Before Comparing

A legacy application may have buggy behavior. For example:

~~~text
Legacy uses double
Legacy applies shipping before discount
Legacy calculates tax on subtotal instead of net
~~~

If the new contract intentionally fixes a bug, do not force identical outputs by reproducing old bugs. Classify differences as:

- **Equivalent behavior:** must remain unchanged.
- **Approved behavior change:** backed by business requirement, tests, and rollout.
- **Unintended mismatch:** must find root cause.

Never conclude "a few cents difference is negligible" in monetary systems. A few cents across millions of transactions can become a financial, legal, or reconciliation issue.

### 19.2. Shadow Quotes Must Not Alter Checkout

During migration, you can run:

~~~text
Checkout preview request
     |
     +--> Legacy pricing -> primary response
     |
     +--> New pure quote -> comparison only
                             |
                             v
                         metrics/log
~~~

Compare with the same input and policy revision. If the legacy method has side effects, **do not invoke it a second time just to shadow**, as it might charge, write DB, or mutate state. Instead, use a normalized read-only snapshot and a safe standalone legacy calculation, or run comparisons on test data.

### 19.3. Component-Level Reconciliation

Do not compare only **totalCents**:

~~~text
subtotal
discount
net
tax
shipping
total
currency
policy revision
order revision
~~~

Two formulas wrong in two different places can accidentally produce the same total. Field-by-field comparison helps pinpoint causes and preserves auditability.

### 19.4. A Discrepancy Log Table

| Order | Field | Legacy | New | Classification |
|---|---|---:|---:|---|
| O-001 | total | 17,496 | 17,496 | Match |
| O-002 | shipping | 1,500 | 1,500 | Match |
| O-003 | discount | 1,000 | 1,001 | Check legacy rounding |
| O-004 | quantity | 2 | 3 | Inconsistent input/revision |

Values in this table are **hypothetical scenarios**, not logs from a real system.

### 19.5. Explaining Mismatches by Revision

If legacy quote reads the order at revision 6 and new quote reads it at revision 7, differing totals may simply mean the user added items between reads.

To compare converters/pricing, **the same snapshot** must be used, or version skew explicitly noted. Do not alter formulas because input data differed.

## 20. Properly Scoped Performance Diagnostics

Separating data and behavior can make benchmarking easier, but measurements must answer real questions.

### 20.1. Three Measurement Levels

| Measurement | Boundary | Question |
|---|---|---|
| Kernel-only | OrderData in RAM → PriceBreakdown | How much does pure quoting cost? |
| Conversion + kernel | Legacy rows → OrderData → quote | Does conversion cost outweigh benefits? |
| End-to-end | DB/API input → validate → quote → output | How do user latency/throughput change? |

Do not use kernel-only timing to claim reduced latency for a checkout flow that includes network payment calls.

### 20.2. JMH for Pure Pricing

When Java microbenchmarking is needed, use **JMH** with:

- **@Setup(Level.Trial)** building identical representative inputs.
- **@Benchmark** calling `OrderPricing.quote` and consuming the result.
- **@Warmup** sufficient to reduce JVM/JIT startup effects.
- **@Measurement** with multiple timed iterations.
- **@Fork** running multiple independent JVMs when reliable conclusions are needed.
- **@Param** for lines/order count and price distributions.

**ns/op** for quoting a full order is not automatically ns/line. To normalize, track line count per invocation and keep workload meaning intact.

### 20.3. DCE and Overly Simple Data

~~~java
// Do not measure with an empty wrapper:
long start = System.nanoTime();
OrderPricing.quote(order, policy);
long elapsed = System.nanoTime() - start;
~~~

A single measurement is affected by JIT, scheduler, and startup; if the result is unused, the compiler may optimize it away in ways that do not reflect real execution. Use a proper harness and ensure results are observed.

### 20.4. Looking at Allocation and GC

An `OrderData` created in setup is not counted in allocated bytes/op of a benchmark calling only `quote`. If the goal is comparing **creating mutable orders vs creating records** or **JDBC decode vs SoA build**, measure that creation step separately.

Observe:

~~~text
CPU time
Wall time
Allocated bytes/op
GC count and pauses
Live heap after GC
Peak RSS / native memory
Rows/s, lines/s
~~~

Reducing allocation does not necessarily improve p95 latency when the bottleneck is the DB or payment provider.

### 20.5. Estimating Gains with Amdahl's Law

Suppose pure pricing accounts for 10% of wall time in a sequential pipeline. If optimizing the kernel makes it 2× faster:

\[
S=\frac{1}{(1-0.10)+0.10/2}
 = \frac{1}{0.95}\approx 1.053.
\]

Under this simple model, the whole system improves by only about **5.3%**, not 100%. If loading/checkout is network-bound, the gain may be even smaller.

**CPU sample percentages in a profiler do not automatically equal wall-time percentages in this formula.** Choose the right denominator.

### 20.6. Measuring SoA Fairly

Comparing:

~~~text
JMH A: prepared List<OrderLine> -> subtotal
JMH B: prepared SoA -> subtotal
~~~

reveals part of the hot-kernel difference.

Measuring:

~~~text
System A: load source -> List<OrderLine> -> subtotal
System B: load source -> convert SoA -> subtotal
~~~

answers the full-path cost when inputs and outputs are equivalent.

### 20.7. Do Not Assume SoA Is Always Faster

With a few lines per order, `List<OrderLine>` can be fast enough and easier to maintain. SoA adds code for offsets/indices/leases and risks alignment bugs. Change layout only when measurements on representative workloads show sufficient benefit.

### 20.8. Benchmark Report Template

~~~text
Hypothesis:
  Processing subtotals via SoA chunks is faster than the object path
  when chunks have >= N lines.

Environment:
  CPU, OS, JDK/JVM version, flags, GC, heap size

Workload:
  order count, lines/order distribution, currency, policy,
  total bytes, cold/warm state

Method:
  baseline / variants
  warmup / iterations / JVM forks / threads

Results:
  ns/op (define operation)
  rows/s, total wall time
  B/op, GC, peak memory
  checksum/total correctness

Decision:
  keep or drop the optimization and why
~~~

Do not fill in hypothetical numbers as if JMH had been executed on a real machine.

## 21. Step-by-Step Refactoring Roadmap to Reduce Risk

### Step 1 — Lock Down Inputs/Outputs and Baseline Tests

Record representative orders, expected breakdowns, invalid cases, discount/tax history, and payment rules. If legacy behavior differs from the desired contract, record business decisions first.

### Step 2 — Create OrderLine, OrderData, and Invariants

Do not delete `LegacyOrder` immediately. Adapters build new snapshots, tested independently.

### Step 3 — Extract Pricing into a Pure Computation

Move the formula into **OrderPricing.quote(order, policy)**. Make no repository/gateway calls inside.

### Step 4 — Write Tests for Pure Pricing

Test golden cases, boundaries, rounding, overflow, defensive copy, and purity. Keep all side effects out of these tests.

### Step 5 — Write the Legacy Adapter

Convert types, units, IDs, and currencies accurately. Quarantine/log cases that cannot be cleanly converted for repair; never silently alter data.

### Step 6 — Shadow Compare on Non-Side-Effecting Data

Compare old/new pricing on the same snapshot and policy revision. Classify mismatches from rounding, schema, legacy data, source version, or code bugs.

### Step 7 — Migrate the Read/Preview Path

Route a small cohort to the new pure quote. Monitor latency, correctness, error rate, and fallback; keep a rollback path while data remains compatible.

### Step 8 — Separate Checkout Orchestration

Keep a single source of truth for order/payment state. Use idempotency keys, transaction boundaries, reconciliation, and gateway failure handling.

### Step 9 — Migrate Writers or Persisted Snapshots

Only when consumers support compatibility. If V1/V2 run in parallel, define dual-write/outbox and precision-preservation guarantees.

### Step 10 — Optimize Large Read Jobs if Needed

Experiment with projections, bounded batch/SoA, and end-to-end benchmarks. Do not push every API to low-level layouts if the workload does not need it.

### Step 11 — Reconcile Migrated Data

Reconcile IDs, line counts, monetary amounts, currency, policy version, revision, nulls/missing fields, and paid records. If backfilling, advance checkpoints only after durable commits; retries must be idempotent.

### Step 12 — Remove Legacy Code Only with Sufficient Evidence

Remove `LegacyOrder` or legacy pricing paths only when no clients, jobs, backups, or consumers still require them per contract. Do not delete a historical decoder used for audit/restore.

## 22. Common Post-Refactor Design Mistakes

### 22.1. Moving All Behavior into a Giant Utils Class

~~~text
OrderUtils.calculate()
OrderUtils.pay()
OrderUtils.save()
OrderUtils.sendEmail()
~~~

Simply turning a "God Object" into a "God Utility" does not clarify boundaries. Separate pure calculation, data validation, repository, and external I/O by responsibility.

### 22.2. Returning the Same Mutable List to Multiple Consumers

If the new `OrderData` merely keeps a reference to an old `List`, workers may observe mutating data. Use defensive copies or ownership protocols; pay attention to shallow vs deep copying.

### 22.3. Rounding Differently from the Legacy Version Without Notice

Currency refactoring may fix an old bug, yet requires a business decision and migration policy. Never retroactively alter finalized invoices.

### 22.4. Using Ambiguous Monetary Units

A field **amount=1250** does not state whether it is cents, dollars, VND, or milli-units. Use unit-explicit names and currency; multiple currencies require an appropriate `Money` abstraction or schema.

### 22.5. Hiding Side Effects Inside the Pricing Function

~~~text
quote(order) -> log -> call promotions API -> modify cart
~~~

Then `quote` is no longer pure and can return different results for the same input. Select/snapshot the policy beforehand or make dependencies and side effects explicit.

### 22.6. Re-Pricing Paid Orders

If policy changes, a historical invoice should not change with it. Keep an immutable receipt/confirmed pricing snapshot.

### 22.7. Speeding Up by Dropping Validation

A branchless kernel that allows negative quantities or overflow does not share the same contract as the baseline. If optimizing parsing/validation, continue verifying invalid inputs properly.

### 22.8. Using Float to Solve Long Overflow

Float/double can hold larger magnitude ranges but lose integer precision. Never fix overflow by silently switching money to `double`; choose business limits or a numeric type capable of exact representation.

### 22.9. Mixing Multiple Currencies

Summing 100 USD + 100 VND cannot equal 200 of one unit. If FX conversion is involved, require an explicit rate, timestamp, rounding policy, rate source, and snapshot.

### 22.10. Shadow Checkout Triggering Side Effects Twice

Running payment on both versions to "compare" can double-charge customers. Shadow only pure computation/read-only paths; payments require test environments or purpose-built idempotency contracts.

### 22.11. Multiple Workers Mutating the Same Array

Sending an SoA batch to a worker while the builder keeps writing causes a data race. Transfer ownership or create a snapshot before publishing.

### 22.12. Benchmarking Only the Fastest Loop

A fast SoA kernel may not pay off if every request spends excessive time converting. Measure kernel, conversion, and full pipeline with matching outputs.

### 22.13. Silently Skipping Input Errors

During backfill, calling **continue** on a malformed order line can cause missing items and lower totals. Use approved quarantine/rejection/partial-success policies and report error rates.

### 22.14. Assuming Self-Validating PriceBreakdown Is Sufficient

`PriceBreakdown` can be arithmetically consistent while violating discount, VAT, or shipping policies. Test policy formulas, versions, and domain rules, not just arithmetic invariants.

### 22.15. Forcing Every Method in OrderPricing to Be Static at All Costs

Purity is defined by inputs, outputs, and side effects. Pure functions can be organized in interfaces/classes with explicitly passed immutable dependencies. `static` does not prove purity, and an instance method does not prove impurity.

## 23. Pre-Submission Lab Checklist

1. Did you map the responsibilities of the legacy `Order`?
2. Did you identify which behaviors must remain unchanged?
3. Does `OrderLine` validate SKU, price, and quantity?
4. Does `OrderData` enforce currency and defensive copying?
5. Are line elements truly immutable?
6. Is policy passed via parameters with a revision where needed?
7. Does `quote` avoid DB/network/clock calls?
8. Is the order subtotal → discount → net → tax/shipping → total exact?
9. Are integer cents used without mixing USD and cents?
10. Is half-up rounding tested at half-cent boundaries?
11. Do `Math.addExact`/`multiplyExact` handle overflow?
12. Did you test exactly 10,000 and 15,000 cents per contract?
13. Did you test rejected inputs?
14. Did you keep zero distinct from missing per the real contract?
15. Does the legacy adapter use historical price sources or today's catalog price?
16. Could the converter misrepresent currency or lose precision?
17. Can `PriceBreakdown` be checked against independent expected fields?
18. Does preview strictly avoid invoking payment?
19. Does checkout have a stable idempotency key and order revision?
20. Are gateway timeouts distinguished from definitive charge failures?
21. Is the confirmed price quote/invoice saved with the policy version?
22. Is authorization/tenant checking enforced at the application boundary?
23. Does shadow comparison read the same snapshot/revision?
24. Can migration truly roll back given already-written data?
25. Are batch offsets and column alignment verified?
26. Does bounded processing cap both row count and bytes?
27. Is there an ownership protocol before reusing buffers?
28. Do benchmarks keep the same data and outputs?
29. Is conversion cost separated from the hot kernel while still measuring end-to-end?
30. Are results reported with units, environment, and variance?
31. Does documentation state that the example simplifies tax, shipping, and currency?
32. Are maintainability trade-offs recorded, not just measured speed?

## 24. Guided Exercises

### Exercise 1. Identify Responsibilities to Separate

An Order class contains:

~~~text
customerId
List<LineItem>
calculateSubtotal()
applyCoupon()
saveToDatabase()
payWithCard()
sendConfirmationEmail()
~~~

**Task:** Classify into data, pure processing, and application side effects.

**Hint:** `customerId` and `lines` are data; `subtotal`/`coupon` can be pure functions if policy is passed explicitly; `save`/`payment`/`email` belong to application/ports. Do not call `coupon` pure if it calls an external promotion service.

### Exercise 2. Why Is cachedTotal Dangerous?

The legacy Order stores `lines` and `cachedTotal`, but one branch of `addLine` forgets to invalidate `cachedTotal`.

**Task:** Point out the broken invariant and the fix.

**Hint:** Total no longer equals the value computed from `lines + policy`. Either recompute via a pure quote or manage a confirmed price snapshot/version instead of an unguarded mutable cache.

### Exercise 3. Choose Module Boundaries

Controller receives JSON, Repository returns JPA entities, PaymentGateway uses its own SDK.

**Task:** Which layer's types should pure pricing accept?

**Answer:** Domain data with explicit contracts such as `OrderData` + `PricingPolicy`, not `HttpServletRequest`, managed entities, or SDK payment objects.

### Exercise 4. Compute Subtotal

An order has:

~~~text
SKU A: 1250 cents × 3
SKU B: 2999 cents × 2
~~~

**Task:** Calculate subtotal.

**Answer:** 1,250 × 3 + 2,999 × 2 = 3,750 + 5,998 = **9,748 cents**.

### Exercise 5. Discount Threshold

Order subtotal is 9,999 cents; policy requires subtotal ≥ 10,000 for 10% off.

**Task:** What is the discount?

**Answer:** **0 cents**. The condition is `>=`, do not alter the threshold to `>`.

### Exercise 6. Exact Discount Boundary

Subtotal = 10,000 cents.

**Task:** What are discount, net, 8% tax, shipping, and total per lab rules?

**Answer:** Discount 1,000; net 9,000; tax 720; shipping 1,500; total **11,220 cents**.

### Exercise 7. Free Shipping Boundary

Subtotal = 15,000 cents. 10% discount gives net = 13,500 cents.

**Task:** What is shipping?

**Answer:** **1,500 cents**, because the threshold is checked on net, not subtotal.

### Exercise 8. Compute Order A

~~~text
BOOK: 12000 × 1
PEN:  3000 × 2
~~~

**Task:** Compute breakdown.

**Answer:** Subtotal 18,000; discount 1,800; net 16,200; tax 1,296; shipping 0; total **17,496 cents**.

### Exercise 9. Half-Up Rounding

Subtotal = 10,005 cents and discount = 10%.

**Task:** How many cents is the rounded discount?

**Answer:** 1,001 cents, because 10% of 10,005 is 1,000.5 cents, which rounds half-up to 1,001.

### Exercise 10. Multiplication Overflow

An OrderLine has price **Long.MAX_VALUE** cents, quantity = 2.

**Task:** Why not use regular `long` multiplication?

**Hint:** The result exceeds `long` range, risking wrap-around. **Math.multiplyExact** throws a clear error instead of producing a wrong result.

### Exercise 11. Empty Orders

Business wants to let users keep an empty cart before adding items.

**Task:** Should all validation in `OrderData` be removed?

**Hint:** No. You can separate **CartDraft** for the empty state and **PricedOrder** for orders with lines, or intentionally change `OrderData`'s contract with new tests. Distinguish viewing a cart from an order eligible for checkout.

### Exercise 12. Identical SKUs

Two lines share the same SKU but have different unit prices because they were bought in different pricing tiers/batches.

**Task:** Can the two lines be merged by SKU without changing the total?

**Hint:** No, if unit prices differ or per-line discounts/taxes exist. Preserve unit price and pricing-relevant attributes; do not use SKU alone as a grouping key.

### Exercise 13. Defensive Copy

The caller passes a mutable `ArrayList` into `OrderData` and then calls `clear()` on that `ArrayList`.

**Task:** Does the new `OrderData` change as well?

**Answer:** No, per the lab contract. The constructor uses **List.copyOf**, and elements are also immutable, so the snapshot does not depend on the caller's List.

### Exercise 14. Shallow vs. Deep Immutability

A line is modified into a record:

~~~java
record OrderLineWithOptions(
    String sku,
    List<MutableOption> options
) {}
~~~

**Task:** Does the record automatically guarantee `options` is deep-immutable?

**Answer:** No. Ownership/copying of the List and each `MutableOption` must be handled; a record only makes reference fields `final`.

### Exercise 15. Pure Functions and Policy

`quote` reads a global **currentTaxRate** singleton, and tax changes after the first call.

**Task:** Can the same `OrderData` be guaranteed to always return the same result?

**Answer:** No. Pass tax/policy revision as an input so the calculation is deterministic and reproducible.

### Exercise 16. Tax Calculation Order

The team wants to change 8% tax from **net after discount** to **subtotal before discount** to simplify code.

**Task:** Is this a refactor or a business change?

**Answer:** It is a business/tax-base change. It requires approval, tests, and affects amounts; it must not be done inside a behavior-equivalent refactor.

### Exercise 17. Legacy Decimal Parser

Legacy inputs:

~~~text
"19.95"
"19.999"
~~~

**Task:** Which price can be converted exactly to cents?

**Answer:** `"19.95"` → 1,995 cents. `"19.999"` cannot be represented exactly in cents and is rejected by the non-rounding adapter.

### Exercise 18. Current Catalog Price

A three-year-old order only stored SKU and quantity. Today's catalog price differs from the purchase-time price.

**Task:** Can the converter use today's catalog as the historical `unitPrice`?

**Answer:** No, if the goal is reconstructing historical amounts. A historical/versioned price source is required, or the record must be flagged as missing data for reconciliation.

### Exercise 19. Multi-Currency Data

Order A: 100 USD; Order B: 100 JPY.

**Task:** Can they be summed as total = 200?

**Answer:** Not under a single currency unit. A money/currency contract is needed and, if converting, an exchange rate/timestamp/version with explicit rounding.

### Exercise 20. Lost Precision on JSON Round-Trip

An API uses `long` cents, but a client uses floating-point `Number` for all values.

**Task:** What is the risk when `long` exceeds `Number`'s safe precision range?

**Hint:** Integers may be rounded on the client. Use a wire-safe contract such as numbers within the supported range or decimal/integer strings for large values.

### Exercise 21. Preview and Payment

A user opens the cart screen and refreshes preview three times.

**Task:** Should the gateway be charged three times?

**Answer:** No. Preview is pure quote/read; payment is a separate command with idempotency.

### Exercise 22. Uncertain Timeout Outcome

The gateway returns no response, yet may have already collected payment.

**Task:** Should you immediately create a new payment intent and charge again?

**Hint:** No. Persist a stable key, query provider status/reconcile, and retry per the idempotency contract to avoid double-charging.

### Exercise 23. Policy Change After Checkout

Yesterday's tax policy was 8%; today it is 10%. An order paid yesterday is displayed again.

**Task:** Should it be re-quoted at 10% or read from the confirmed invoice snapshot?

**Answer:** Read the confirmed transaction snapshot with its policy/tax revision; do not re-price history under the new policy.

### Exercise 24. Two Concurrent Update Requests

Two clients both read revision 4; one adds BOOK, one adds PEN.

**Task:** How do you prevent losing one update?

**Hint:** Expected revision/optimistic concurrency or ordered transaction/command processing. Immutable `OrderData` alone does not prevent lost updates in the DB.

### Exercise 25. Row Alignment in SoA

Given:

~~~text
prices[]     [200, 800]
quantities[] [2,  3]
~~~

A worker sorts `prices[]` to `[800, 200]` without changing `quantities[]`.

**Task:** Why is this wrong?

**Answer:** Prices and quantities no longer belong to the same line item. If sorting is required, apply the same permutation consistently or sort logical rows.

### Exercise 26. Interpreting Offsets

~~~text
offsets[] = [0, 2, 5, 5, 8]
~~~

**Task:** How many groups are there and how many lines in each?

**Answer:** Four groups, with sizes **2, 3, 0, 3**. Under the current `OrderData` contract, an empty group is invalid; an analytics representation may allow it, provided the reason and invariants are explicitly stated.

### Exercise 27. Why Small Batches Aren't Always Bad

A job only has 40 OrderLines, yet the team wants to build SoA, pools, SIMD, and a complex scheduler.

**Task:** Is it mandatory?

**Hint:** No. If the object path is fast enough, easy to understand, and meets SLAs, keep it. Optimize based on workload and evidence.

### Exercise 28. Benchmark Boundaries

JMH compares subtotal on a prepared `List` vs. subtotal on prepared SoA, and SoA is faster.

**Task:** Does this prove reading from JDBC and building SoA is faster end-to-end?

**Answer:** Not yet. Layout conversion, data reading, allocation, and sinks must be measured if those steps actually occur.

### Exercise 29. Benchmark Units

JMH reports 800 ns/op for a method processing **100 lines** per call.

**Task:** Is 800 ns per line or per batch?

**Answer:** Per method operation, that is the estimate for one invocation processing 100 lines. The derived figure is 8 ns/line by simple division, not a standalone single-line measurement.

### Exercise 30. Designing Shadow Comparison

A team wants to keep legacy pricing for two weeks while running the new quote for comparison.

**Task:** What conditions make the comparison valid?

**Hint:** Same immutable order snapshot, currency, policy revision, and rounding criteria; compare field by field, classify intentional changes; shadow execution must produce no payment side effects.

### Exercise 31. Malformed Data Migration

A backfill encounters a legacy line priced `"abc"` and silently skips it.

**Task:** What is the risk?

**Answer:** The new order misses a line, making subtotal/tax/total wrong while the job may report success. Reject/quarantine with ID, error code, retry policy, and reconciliation.

### Exercise 32. Redesigning a Real Scenario

An enterprise has orders with customer-tier discounts, per-SKU tax, address-based shipping, multiple currencies, and refunds.

**Task:** No full code required. Sketch the boundaries:

~~~text
Request/Storage adapters
      |
      v
Order snapshot + policy context + version
      |
      v
Pure calculation and eligibility
      |
      v
Priced snapshot
      |
      v
Application:
  authorization, inventory reservation,
  payment, persistence, reconciliation
~~~

**Hint:** Separate data required to compute tax/discounts from side effects; define error handling, idempotency, currencies, snapshots, and contract tests.

## 25. Capstone Lab: Migrating a Live Order System

### 25.1. Problem Statement

A commerce platform has:

~~~text
LegacyOrder
  orderId
  customerId
  mutable line items
  cachedTotal
  calculateTotal()
  save()
  charge()

Daily job:
  reads 2,000,000 orders
  aggregates revenue by day

Runtime:
  Java 17
  SQL database
  out-of-process payment gateway
  legacy client APIs still need support
~~~

Quantities are **lab assumptions**, not details of a real product.

**Task:** Split the legacy class into a validated data model, pure calculation, adapters, and orchestration; prototype a new read path; prove data, results, currency, and transactions remain correct; then evaluate whether SoA is worthwhile for the daily job.

### 25.2. Phase A — Investigate the Legacy Model

Build a table:

| Legacy Member | Data | Pure Operation | Side Effect | Risk |
|---|---|---|---|---|
| orderId | Yes | No | No | ID scope/tenant |
| lines | Yes | No | No | Mutable aliasing |
| cachedTotal | Derived | No | Mutating state | Stale cache |
| calculateTotal | No | Possibly | If reading I/O/global config | Nondeterminism |
| save | No | No | Yes | Transaction |
| charge | No | No | Yes | Duplicate payment |

Expand the table with actual fields and methods from the hypothetical system. Identify which clients still rely on `LegacyOrder` and which cases cannot be converted accurately.

### 25.3. Phase B — Lock Down Contract and Fixtures

Select currency, units, rounding, discount, tax, shipping, line validation, null behavior, and policy version. Use the contract from section 2 or write a clearly documented new policy.

Prepare at minimum:

- 10 valid orders of varying sizes.
- 5 orders at discount and shipping boundaries.
- 5 invalid inputs (quantity 0, negative price, null, malformed decimal, overflow).
- 2 payment retry scenarios.
- 1 concurrent order edit scenario.
- 1 historical data scenario missing purchase-time price.

### 25.4. Phase C — Implement the Pure Core

Write the types:

~~~text
OrderLine
OrderData
PricingPolicy
PriceBreakdown
OrderPricing.quote()
~~~

Requirements:

1. No JDBC/ORM/web SDK/payment SDK imports in pure pricing.
2. Validation and checked money arithmetic included.
3. Defensive copying/ownership rules enforced.
4. Correctness tests passing for all fixtures.
5. Clear documentation of out-of-scope features.

### 25.5. Phase D — Create Legacy Adapter and Reconcile

Suppose legacy stores `unitPrice` as a USD string. Write a decoder with an explicit policy. Return errors when exact conversion is impossible without silently altering the source.

Reconcile:

~~~text
Legacy order snapshot
    |
    +-- old pricing (read-only/test environment)
    |
    +-- adapter -> OrderData -> new pricing
                                |
                                v
                           compare breakdown
~~~

Compare at the same order/policy revision, classify mismatches, and record business decisions whenever rules must change.

### 25.6. Phase E — Separate Checkout and Verify Side Effects

Sketch or write a `CheckoutService` skeleton:

- Verify caller has permission to purchase the order.
- Load confirmed order revision.
- Select policy revision.
- Compute pure quote.
- Persist payment intent with idempotency key.
- Call payment provider with retry contract.
- Reconcile on network timeout.
- Save confirmed receipt and publish events via outbox if needed.

Design a test **invoking the same checkout command twice** and verify no two business charges occur for the same intent. If the gateway lacks idempotency support, document the risks, reconciliation mechanism, and operational policy instead of promising exactly-once.

### 25.7. Phase F — Batch Analytics Experiment

First run a logical baseline:

~~~text
List<OrderData> -> for each order -> subtotal
~~~

Then build:

~~~text
source chunks -> OrderTotalsBatch
              -> columnar subtotal
              -> aggregate output
~~~

Verify:

- No missing/duplicate `orderId`.
- Offsets correct even when chunks have uneven line counts.
- Correct subtotal for all orders.
- Correct currency/tenant scoping.
- Overflow reports errors per contract.
- In-memory data is bounded.
- Buffers are not reused before workers complete.

### 25.8. Phase G — Measure and Decide

Run benchmarks in your practice environment and record:

| Criterion | Legacy Baseline | Pure Object Path | SoA Path |
|---|---|---|---|
| Data correctness | Self-verified value | Self-verified value | Self-verified value |
| Total orders and lines | ... | ... | ... |
| Kernel time | ... | ... | ... |
| Conversion time | ... | ... | ... |
| End-to-end wall time | ... | ... | ... |
| Allocation/GC | ... | ... | ... |
| Peak memory | ... | ... | ... |
| Code complexity/maintenance | Notes | Notes | Notes |

Do not fill in fabricated benchmark numbers. If SoA has a faster kernel yet is slower end-to-end due to conversion, the conclusion must state exactly that.

### 25.9. Phase H — Rollout Roadmap

Outline a minimal rollout:

~~~text
Old reader + writer
    |
    v
Add adapter + pure quote
    |
    v
Shadow pricing comparison
    |
    v
Canary preview path
    |
    v
Checkout orchestration cutover
    |
    v
Reconcile historical/confirmed invoices
    |
    v
Retire legacy calculation when safe
~~~

For each step, specify stop conditions, metrics to watch, owner, and rollback procedure. Once data is modified into a form only V2 can read, rolling back to V1 binaries may no longer be feasible.

### 25.10. Deliverables

1. A one-page before/after design and monetary contract description.
2. Java 17 file containing **OrderData, OrderLine, PricingPolicy, PriceBreakdown, OrderPricing**.
3. Test cases for all pricing boundaries, invalid inputs, overflow, and immutability.
4. A legacy adapter and old/new comparison table.
5. `CheckoutService` diagram covering transactions/retries/idempotency.
6. A batch/SoA example or batch design with row-alignment assertions.
7. Experimental report with method, actual numbers, limitations, and conditional decision.
8. A rollout/rollback runbook with legacy retirement criteria.

### 25.11. Self-Assessment Rubric

| Criterion | Weight | Passing Standard |
|---|---:|---|
| **Business correctness** | 30% | Golden cases, rounding, currency, and overflow accurate |
| **Responsibility separation** | 20% | Clear boundaries among data, pure logic, and side effects |
| **Testing** | 15% | Constructors, properties, adapters, and payment boundaries |
| **Migration safety** | 15% | Shadow compare, reconciliation, rollback/idempotency included |
| **DOP/batch** | 10% | Layout, ownership, and working set explained accurately |
| **Performance measurement** | 10% | Same workload, full scope/units, no speculation |
| **Total** | **100%** | Optimization recognized only when outputs stay correct |

This rubric is for self-study. A good benchmark result cannot compensate for double-charging or miscalculating tax.

## 26. Post-Lab Extensions

Once the basic version is complete, pick **one** direction to practice deeply instead of expanding everything at once.

### 26.1. Multiple Currencies

Replace the fixed USD currency with a **Money** type carrying currency + minor units/scale. Never assume every currency has two decimal places; try VND or JPY with proper contracts.

### 26.2. Per-Line Pricing

Add per-SKU tax classes, scoped coupons, and per-line rounding. Verify that new calculations do not unintentionally alter legacy order results.

### 26.3. Refunds and Partial Payments

Build an immutable transaction/receipt snapshot along with a refund state machine. Do not use new catalog prices to calculate refund amounts for historical orders.

### 26.4. Event-Driven Pipeline

Add domain events, outbox, idempotent projections, and revision ordering. Verify consumers receiving duplicate/out-of-order events do not overwrite newer state.

### 26.5. Chunked Streaming

Implement a bounded reader from file/JDBC, load prices/quantities into SoA, compute subtotals, and stream output with checkpoints after durable sink commits.

### 26.6. Profiling and SIMD

Identify hot numeric kernels with CPU/allocation profiles and measure via JMH across sizes. Try SIMD only when justified and able to preserve exact overflow/rounding semantics.

### 26.7. Schema Evolution

Migrate legacy String prices to integer minor units, add `policyRevision`/`currency`, retain compatible decoders, and decommission only after backfill/consumer inventory finishes.

### 26.8. Deriving Multiple Aggregates from the Same Data

From the same `OrderLine` items, compute line count, subtotal, total quantity, and top SKUs by quantity. Evaluate whether passes can be reduced while preserving correctness and whether grouping by SKU is needed.

## Summary

**Separating order data from behavior-bearing classes** is a hands-on lab about **responsibility boundaries and data contracts**. Instead of letting a mutable `Order` hold line items, compute prices, persist to the database, and charge payments, we separate **OrderData/OrderLine** into invariant-checked data, **PricingPolicy** into an explicit input, **OrderPricing.quote** into a pure transformation, and **PriceBreakdown** into a verifiable result. DB calls, payments, email, authorization, and retries belong at the application boundary, where side effects are controlled.

A valid refactor must preserve **IDs, currency, prices, quantities, policy application order, rounding, overflow handling, snapshots, and transaction outcomes**. Java 17 records help create value objects, yet still require validation and defensive copying; `List.copyOf` does not automatically create deep immutability for arbitrary objects. Integer cent representation fits the hypothetical USD scope of this lab and does not replace a verified `Money`/tax library for all systems.

In **DATA_ORIENTED_PROGRAMMING**, isolating the core lets the same data serve a preview API, a `CheckoutService`, and an analytics pipeline without dragging along the entire object graph or side-effect permissions. For large workloads, normalized data can be moved into **bounded batches, SoA, or numeric kernels** to improve locality; however, row alignment, ownership, and correctness must be preserved, and both conversion and end-to-end costs must be measured. **Prioritize explainable and verifiable results; retain memory layout or vectorization optimizations only when representative measurements prove real benefit.**
