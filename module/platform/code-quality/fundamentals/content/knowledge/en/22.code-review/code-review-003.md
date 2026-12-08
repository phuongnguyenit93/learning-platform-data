# Reading the Overall Design Before Inspecting Line by Line

## 1. Lesson Objectives

In the **Code Review** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we learn to review a change in order: **understand the purpose and design boundaries first, then inspect line by line to check the implementation**.

The module aims to **understand the attributes that determine whether source code is reliable, understandable, and easy to change**. Code review does not only catch syntax errors or hard-to-read variable names. A change can compile, be perfectly formatted, and pass unit tests yet still place responsibility in the wrong layer, create reversed dependencies, leak data, or unintentionally alter contracts.

After this lesson, you will be able to:

- Explain why a review should start with **goal, scope, and data flow** instead of commenting immediately on the first line of the diff.
- Identify **consumer contracts**, boundaries between modules, and the placement of side effects in the design.
- Spot high-impact risks before diving into variable names, formatting, expressions, and edge-case handling.
- Evaluate a Java 17 pull request for **order total preview**, recognizing mistakes when code accidentally reserves stock or triggers payment.
- Write review comments that are **specific, reasoned, and actionable**, distinguishing blocking issues from optional improvements.
- Use tests and automated tools as evidence without treating green CI as proof that the design is completely sound.

## 2. Why Starting Immediately Line-by-Line Can Miss Big Issues

Imagine a pull request (PR) adding a **“Preview cart total”** feature. The reviewer opens the diff and sees these lines:

```java
long subtotal = unitPrice * quantity;
long shipping = subtotal >= 500_000 ? 0 : 30_000;
long total = subtotal + shipping;
```

They might immediately focus on renaming `subtotal` to `subtotalVnd`, adding `Math.multiplyExact`, or extracting `500_000` into a constant. Those comments may be helpful.

However, if this code sits inside a controller that simultaneously **reserves inventory and sends a payment charge request**, the far more serious issue is that **the preview feature is no longer read-only**. Fixing variable names first can create the illusion that the PR was thoroughly reviewed while the design contract is broken.

Several high-level questions should come first:

1. **Which requirement does the PR solve?** Previewing, finalizing an order, or actual payment?
2. **What inputs/outputs are promised?** Are there rules for currency, missing data, price freshness, or stock status?
3. **Are side effects allowed?** Does it modify inventory, emit events, send emails, create orders, or charge money?
4. **Where should responsibilities reside?** HTTP controller, application service, domain policy, database adapter, or composition root?
5. **Which components will have to change if prices, fees, or infrastructure change?** Is the dependency direction making changes harder or easier?
6. **What evidence is already present?** Behavioral tests, contract tests, integration tests, configuration checks, and edge cases?

**Review sequence is a priority order for thinking, not a rule forcing you to read documents along a single path.** Sometimes an unusual line of code reveals a design problem. When that happens, the reviewer should go back and inspect goals and contracts instead of only suggesting an edit to that line.

## 3. Two Complementary Levels of Inspection

| Review Level | Core Question | Examples of Issues Found |
| --- | --- | --- |
| **Design / change scope** | Does the change match responsibilities, contracts, dependency direction, and side-effect placement? | Preview flow calls payment gateway; domain imports HTTP classes; controller manages transactions. |
| **Implementation / line-by-line** | Does each branch and expression correctly implement the design? | Wrong `>` at boundary; missing `null` check; integer overflow; closing a stream too early. |

The two levels do not replace each other. A sound design can still contain an `off-by-one` bug; conversely, every line can be technically valid yet live inside a component that should not own that behavior.

A helpful framing:

> **Design answers “what should be done, where, and under whose responsibility”; line-by-line review answers “does the specific implementation keep those promises.”**

### Impact-Based Prioritization Rule

When review time is limited, issues such as **wrong transactions, data leakage, breaking public contracts, lost updates, or hard-to-reverse inverted dependencies** usually need to be raised earlier than renaming local variables or sorting imports. That does not mean line-level bugs are unimportant; it just avoids letting small details obscure high-cost discrepancies.

## 4. Preparing Before Opening Detailed Diffs

### 4.1. Confirm Purpose and Scope

Read the PR description, business requirements, relevant design decisions, and tests provided by the author. The reviewer needs to know:

- Which behaviors are **added, preserved, or intentionally changed**?
- Which components or APIs are **allowed** to change?
- Are there legacy data, existing callers, or compatibility constraints that must be maintained?
- What is **out of scope**: e.g., preview must not create orders or charge payment?
- Are migrations, configurations, feature flags, or deployment changes included?

If the description cannot distinguish **previewing** from **placing an order**, the first issue is not necessarily asking the author to add code comments, but **clarifying the PR's contract and scope**.

### 4.2. Reading the Changed File List by Responsibility Group

Before inspecting every hunk, identify meaningful file groups:

| File Group | What to Know at the Design Level |
| --- | --- |
| **API/controller/DTO** | Request/response contracts, authentication, compatibility, and exposed data |
| **Application/use case** | Workflow, orchestration, transactions, and dependency ports |
| **Domain/policy** | Business rules, invariants, data models |
| **Adapter/infrastructure** | Database, HTTP clients, files, messages, infrastructure errors |
| **Build/config/migration** | Libraries, permissions, schema, environment config, and deployability |
| **Test** | Business expectations and verified paths |

A PR adding an endpoint that also modifies schema, changes payment timeouts, and alters event formats may have **bundled multiple kinds of changes**. Understand why they travel together before commenting on implementation.

### 4.3. Sketching a Data-Flow and Dependency-Direction Diagram

A short diagram is enough to spot boundaries:

```mermaid
flowchart LR
    H["HTTP adapter"] --> U["CheckoutPreviewService"]
    U --> C["PriceCatalog: price-reading port"]
    U --> P["ShippingFeePolicy: policy port"]
    D["Database adapter"] --> C
    R["Regional/Standard policy"] --> P
    B["Bootstrap: wiring"] --> H
    B --> D
    B --> R
```

The diagram shows **code-level dependency direction** in an illustrative design. At runtime, the application may invoke the database adapter via `PriceCatalog`, yet application code does not need to know the concrete JDBC class. During review, compare the **intended diagram** against actual imports, constructors, and execution flows in the change.

Not every project needs to split every layer or module like the diagram. If the application is small, a plain service class may fit. What matters is that **responsibility boundaries are clear and side effects are kept out of disallowed places**.

## 5. Running Example: PR Adding Total Preview

### 5.1. Confirmed Hypothetical Contract

An e-commerce application needs a feature to **pre-calculate merchandise subtotal and shipping fee**. Example scope:

1. A cart has at least one line item; each line has a non-blank `sku` and `quantity > 0`.
2. `PriceCatalog` supplies unit prices in **whole VND** and non-negative; unknown SKUs raise errors per the catalog contract.
3. Merchandise subtotal is the sum of `unitPriceVnd × quantity` across all lines.
4. Standard shipping fee: **below 500,000 VND** is **30,000 VND**; **500,000 VND and above** is **0 VND**.
5. Returns `subtotalVnd`, `shippingFeeVnd`, and `totalVnd`.
6. Preview **does not reserve inventory, create orders, charge money, or send notifications**.
7. Invalid inputs are rejected; additions/multiplications overflowing `long` are detected rather than silently wrapping.

This is a **hypothetical learning scenario**, not a real store's policy. The problem does not address VAT, vouchers, price changes between preview and checkout, real inventory, or distributed consistency. A preview is also **not by itself a price-lock guarantee**: if prices must be locked over time, a separate contract and lifecycle must be designed.

### 5.2. A PR with Design Issues Despite a Simple Formula

Suppose the new implementation sits directly in an endpoint controller/service with this logic:

```java
// Illustrates a flawed design, simplified to highlight side effects.
// JdbcPriceCatalog, StockReservation, and PaymentGateway are hypothetical
// dependencies; this is not a standalone compilable snippet.
long previewTotal(String sku, int quantity) {
    long unitPrice = jdbcPriceCatalog.findUnitPriceVnd(sku);
    stockReservation.reserve(sku, quantity);
    long subtotal = unitPrice * quantity;
    long shipping = subtotal >= 500_000 ? 0 : 30_000;
    paymentGateway.charge(subtotal + shipping);
    return subtotal + shipping;
}
```

If reading only line by line:

- Multiplication/addition should use `Math.multiplyExact` and `Math.addExact`.
- `quantity > 0` and non-negative price should be validated.
- Constants can be named and unknown SKUs handled.

However, the **more critical blocking comment** is: a method named `previewTotal` reserves stock and charges payment. It turns a user's **price check** into a **system-mutating action**. A formatter or a test checking the returned number cannot fix this defect.

Another design concern: directly using `JdbcPriceCatalog` inside the HTTP/application layer brings storage details into business logic, making testing and changing databases harder. If the project already uses port/adapter boundaries, this implementation breaks dependency direction.

**These are two distinct issues:** (1) wrong side-effect scope; (2) unsuitable dependency structure. Reviewers should raise them separately with concrete reasons and consequences rather than lumping them into “unclean code.”

## 6. Revised Design: Each Component Has One Clear Responsibility

A suitable approach for the preview contract keeps three parts:

- **Request/response value types:** express required data and invariants.
- **Price-reading and fee-policy ports:** the application depends on small contracts rather than concrete JDBC or fee tables.
- **CheckoutPreviewService:** computes totals, validates results, and returns the quote; has no stock-reservation or payment ports to misuse by accident.

### 6.1. Input and Output Value Types

```java
// PreviewLine.java (Java 17)
import java.util.Objects;

public record PreviewLine(String sku, int quantity) {
    public PreviewLine {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException(
                    "sku must not be blank; quantity must be positive");
        }
    }
}
```

```java
// PreviewRequest.java
import java.util.List;
import java.util.Objects;

public record PreviewRequest(List<PreviewLine> lines) {
    public PreviewRequest {
        Objects.requireNonNull(lines, "lines");
        lines = List.copyOf(lines);
        if (lines.isEmpty()) {
            throw new IllegalArgumentException(
                    "preview must contain at least one line");
        }
    }
}
```

`List.copyOf` creates a list that cannot be modified through its API and decouples the list structure from any mutable source passed by the caller. Because `PreviewLine` is a record containing only `String` and `int`, lines also have no mutable fields. This provides a **value snapshot within the scope of the example**; do not infer that `List.copyOf` always deep-copies arbitrary element types.

```java
// PreviewQuote.java
public record PreviewQuote(
        long subtotalVnd, long shippingFeeVnd, long totalVnd) {
    public PreviewQuote {
        if (subtotalVnd < 0 || shippingFeeVnd < 0) {
            throw new IllegalArgumentException(
                    "quote amounts must not be negative");
        }
        if (Math.addExact(subtotalVnd, shippingFeeVnd) != totalVnd) {
            throw new IllegalArgumentException(
                    "totalVnd must equal subtotalVnd + shippingFeeVnd");
        }
    }
}
```

A design-level reviewer should ask: why return **three fields** instead of a single number? Because consumers may need to display merchandise subtotal and shipping breakdown clearly; the record protects the contract meaning. If an external API already has a different format, changing the response must consider **caller compatibility** instead of altering it unilaterally.

### 6.2. Data and Policy Ports Named by Capability

```java
// PriceCatalog.java
@FunctionalInterface
public interface PriceCatalog {
    // Existing valid SKU -> non-negative price (whole VND).
    // Non-existent SKU -> IllegalArgumentException per example contract.
    long unitPriceVnd(String sku);
}
```

```java
// ShippingFeePolicy.java
@FunctionalInterface
public interface ShippingFeePolicy {
    // Non-negative fee for a valid subtotal (whole VND).
    long feeVnd(long subtotalVnd);
}
```

```java
// StandardShippingFeePolicy.java
public final class StandardShippingFeePolicy
        implements ShippingFeePolicy {
    private static final long FREE_FROM_VND = 500_000L;
    private static final long STANDARD_FEE_VND = 30_000L;

    @Override
    public long feeVnd(long subtotalVnd) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException(
                    "subtotalVnd must not be negative");
        }
        return subtotalVnd >= FREE_FROM_VND
                ? 0L : STANDARD_FEE_VND;
    }
}
```

These contracts express the exact capabilities the preview flow needs: **reading prices** and **calculating fees**. They **do not contain** `reserve`, `charge`, or `sendEmail`. Restricting dependency APIs clarifies what the feature is permitted to do; however, interface types alone cannot prove that real adapters have zero side effects. Integration testing and I/O boundary review remain necessary.

### 6.3. Service Handling the Calculation

```java
// CheckoutPreviewService.java
import java.util.Objects;

public final class CheckoutPreviewService {
    private final PriceCatalog priceCatalog;
    private final ShippingFeePolicy shippingFeePolicy;

    public CheckoutPreviewService(
            PriceCatalog priceCatalog,
            ShippingFeePolicy shippingFeePolicy) {
        this.priceCatalog = Objects.requireNonNull(
                priceCatalog, "priceCatalog");
        this.shippingFeePolicy = Objects.requireNonNull(
                shippingFeePolicy, "shippingFeePolicy");
    }

    public PreviewQuote preview(PreviewRequest request) {
        Objects.requireNonNull(request, "request");

        long subtotalVnd = 0L;
        for (PreviewLine line : request.lines()) {
            long priceVnd = priceCatalog.unitPriceVnd(line.sku());
            if (priceVnd < 0) {
                throw new IllegalStateException(
                        "PriceCatalog returned a negative price");
            }
            long lineTotalVnd = Math.multiplyExact(
                    priceVnd, (long) line.quantity());
            subtotalVnd = Math.addExact(subtotalVnd, lineTotalVnd);
        }

        long shippingFeeVnd =
                shippingFeePolicy.feeVnd(subtotalVnd);
        if (shippingFeeVnd < 0) {
            throw new IllegalStateException(
                    "ShippingFeePolicy returned a negative fee");
        }

        long totalVnd = Math.addExact(
                subtotalVnd, shippingFeeVnd);
        return new PreviewQuote(
                subtotalVnd, shippingFeeVnd, totalVnd);
    }
}
```

This is a **synchronous computation that does not write external state itself** within the presented code. It needs no knowledge of **JDBC**, payment gateways, or inventory locking. If a catalog reads prices from an external service, error/timeout contracts and data freshness still must be specified at the integration boundary.

The code uses `Math.multiplyExact`/`Math.addExact` because the product represents money as whole `long` VND and must not silently overflow. If business logic uses decimals or multiple currencies, use an appropriate monetary model; do not switch all financial calculations to `double` just to shorten arithmetic.

### 6.4. Wiring Outside the Preview Logic

```java
// ShopApplication.java — illustrates composition root only.
import java.util.Map;
import java.util.List;

public final class ShopApplication {
    public static void main(String[] args) {
        Map<String, Long> prices =
                Map.of("SKU-A", 120_000L, "SKU-B", 60_000L);

        PriceCatalog catalog = sku -> {
            Long price = prices.get(sku);
            if (price == null) {
                throw new IllegalArgumentException(
                        "Unknown SKU: " + sku);
            }
            return price;
        };

        CheckoutPreviewService service =
                new CheckoutPreviewService(
                        catalog, new StandardShippingFeePolicy());
        PreviewQuote quote = service.preview(
                new PreviewRequest(List.of(
                        new PreviewLine("SKU-A", 2),
                        new PreviewLine("SKU-B", 1))));

        System.out.println(quote); // subtotal 300000, fee 30000, total 330000
    }
}
```

The example uses an in-memory catalog for clarity. In a real application, the composition root can inject a database-backed adapter into `PriceCatalog`. Layer separation should **fit the scale and existing architectural decisions**, rather than equating more interfaces with higher quality.

## 7. Reviewing Design by Data Flow and Side Effects

Before walking through every `if` branch, the reviewer can trace a concrete request:

```mermaid
flowchart TD
    A["Receive cart"] --> B{"Valid input?"}
    B -->|No| C["Return data error"]
    B -->|Yes| D["Read unit price by SKU via PriceCatalog"]
    D --> E["Compute line totals, sum subtotal"]
    E --> F["ShippingFeePolicy calculates fee"]
    F --> G["Compute and return PreviewQuote"]
    G --> H["No stock reservation, no payment charge"]
```

Ask design questions at each boundary:

| Boundary | Question Before Line-by-Line Inspection | Risk If Skipped |
| --- | --- | --- |
| Caller → request | Are SKU, quantity, and source data validated? | Negative/empty data, wrong results, or confusing errors |
| Request → application | Is preview semantically read-only with bounded scope? | Unintended side effects |
| Application → catalog | Are price currency units and missing-SKU contracts clear? | Wrong prices, unhandled errors, leaked persistence types |
| Application → policy | Who owns the free-shipping threshold and policy changes? | Fee rules duplicated across multiple places |
| Service → quote | Are overflow, correct sums, and invariants protected? | Wrong money yet valid-looking response returned |
| Application → infrastructure | Does it depend on concrete DB/HTTP classes? | Hard to swap infrastructure, hard to test independently |
| Whole flow → environment | Are logs, metrics, timeouts, or sensitive data handled? | Poor observability on errors or data leakage |

An overall review does not mean redesigning the entire system yourself. The goal is to **verify the change fits contracts and boundaries already agreed upon by the team**. If a new decision appears (e.g., caching prices during preview), the reviewer should ask for consistency rules and evidence rather than imposing a different architecture without reason.

## 8. Once Design Is Clear, Thoroughly Check Error-Prone Lines

After agreeing that `CheckoutPreviewService` is the right place for the calculation, inspect details:

1. `PreviewLine` rejects blank SKUs and `quantity <= 0`; `PreviewRequest` rejects empty lists and `null` elements.
2. `List.copyOf` protects the request structure from caller list mutation after creation.
3. `PriceCatalog` does not return negative prices; missing-SKU behavior has explicit handling.
4. `Math.multiplyExact` guards price × quantity; `Math.addExact` guards multi-line summation and fee addition.
5. The free-shipping check uses **`>= 500_000`**, not `> 500_000`.
6. `PreviewQuote` prevents creating self-contradictory fields.
7. No `reserve`, `charge`, notification, or order-write calls exist on the preview path.
8. Dependencies are wired at the proper boundary, without instantiating concrete database objects inside the service.

**Do not invert priorities:** adding overflow checks is necessary, but it does not fix a preview that accidentally charges money. The two review levels complement each other and can produce **two different kinds of comments**.

## 9. Java 17/JUnit 5 Testing as Supporting Review Evidence

The tests below assert expectations based on the **contract**, independent of helper names or whether the service uses streams, loops, or intermediate structures.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class CheckoutPreviewServiceTest {
    private static CheckoutPreviewService service() {
        Map<String, Long> prices = Map.of(
                "SKU-A", 120_000L,
                "SKU-B", 60_000L,
                "EDGE", 499_999L,
                "FREE", 500_000L);
        PriceCatalog catalog = sku -> {
            Long price = prices.get(sku);
            if (price == null) {
                throw new IllegalArgumentException(
                        "Unknown SKU: " + sku);
            }
            return price;
        };
        return new CheckoutPreviewService(
                catalog, new StandardShippingFeePolicy());
    }

    @Test
    void calculatesSubtotalAndShippingSeparately() {
        PreviewQuote quote = service().preview(
                new PreviewRequest(List.of(
                        new PreviewLine("SKU-A", 2),
                        new PreviewLine("SKU-B", 1))));

        assertEquals(
                new PreviewQuote(300_000, 30_000, 330_000),
                quote);
    }

    @Test
    void checksExactFreeShippingBoundary() {
        assertEquals(
                new PreviewQuote(499_999, 30_000, 529_999),
                service().preview(new PreviewRequest(
                        List.of(new PreviewLine("EDGE", 1)))));
        assertEquals(
                new PreviewQuote(500_000, 0, 500_000),
                service().preview(new PreviewRequest(
                        List.of(new PreviewLine("FREE", 1)))));
    }

    @Test
    void rejectsInvalidRequestsAndUnknownSku() {
        assertThrows(IllegalArgumentException.class,
                () -> new PreviewLine(" ", 1));
        assertThrows(IllegalArgumentException.class,
                () -> new PreviewLine("SKU-A", 0));
        assertThrows(IllegalArgumentException.class,
                () -> new PreviewRequest(List.of()));
        assertThrows(IllegalArgumentException.class,
                () -> service().preview(new PreviewRequest(
                        List.of(new PreviewLine("UNKNOWN", 1)))));
    }

    @Test
    void rejectsNegativePriceFromBrokenCatalog() {
        CheckoutPreviewService broken =
                new CheckoutPreviewService(
                        sku -> -1L,
                        new StandardShippingFeePolicy());
        assertThrows(IllegalStateException.class,
                () -> broken.preview(new PreviewRequest(
                        List.of(new PreviewLine("SKU-A", 1)))));
    }

    @Test
    void detectsOverflowInsteadOfReturningWrongMoney() {
        CheckoutPreviewService hugePrice =
                new CheckoutPreviewService(
                        sku -> Long.MAX_VALUE,
                        new StandardShippingFeePolicy());
        assertThrows(ArithmeticException.class,
                () -> hugePrice.preview(new PreviewRequest(
                        List.of(new PreviewLine("SKU-A", 2)))));

        CheckoutPreviewService hugeShipping =
                new CheckoutPreviewService(
                        sku -> Long.MAX_VALUE,
                        subtotal -> 1L);
        assertThrows(ArithmeticException.class,
                () -> hugeShipping.preview(new PreviewRequest(
                        List.of(new PreviewLine("SKU-A", 1)))));
    }
}
```

**What do these tests support?** They check arithmetic, the 500,000 VND boundary, reactions to invalid inputs, negative prices, and overflow. Cases do not need to know private methods or which database is used.

**What do these tests not yet prove?** They do not confirm that the database adapter reads data accurately, that HTTP returns proper status codes, that access control is enforced, or that the runtime environment introduces no side effects. To protect the **read-only preview** requirement, review real call paths and, when a real backend exists, run integration tests verifying **no mutations to inventory/orders/payments**. Green CI is only evidence for the cases actually checked.

### Testing Along the “Critical Path”

Within the same PR, evidence should be layered:

| Level | Example Verification | Limitation |
| --- | --- | --- |
| **Unit test** | Correct amounts, boundary and error handling, correct policy fees | Does not test real adapters or configuration |
| **Architecture/dependency test** | Application does not import `JdbcPriceCatalog` or payment adapters | Does not detect every dynamic relationship or side effect |
| **Integration test** | Endpoint uses real catalog, returns right response; does not mutate stock | Depends on test environment and data scope |
| **Contract test** | JSON, error codes, money types match caller expectations | Does not prove entire business behavior |
| **Operational observation** | Price-lookup errors, latency, and catalog load after deploy | Reflects only scenarios that occurred and were observed |

Not every type of test needs to be added for every small change. Choose evidence based on **the feature's risk and which boundaries were actually edited**.

## 10. How Should Review Comments Present Design Issues?

A good comment usually has four parts:

1. **Observed location or behavior** in the PR.
2. **Agreed contract or principle** that it affects.
3. **Concrete consequence** if left unchanged.
4. **Actionable direction or answerable question** to move toward a solution.

Examples of effective feedback:

| Vague Comment | Actionable Comment |
| --- | --- |
| “This code has bad architecture.” | “`previewTotal` calls `stockReservation.reserve` even though this API is preview-only. If a user refreshes the page multiple times, stock could be reserved unintentionally. Can we remove write operations from the preview flow and keep them in the order-placement use case?” |
| “Don't use JDBC here.” | “`CheckoutPreviewService` imports `JdbcPriceCatalog`, whereas the application needs the price-reading capability. Could we depend on `PriceCatalog` and wire the adapter in the composition root so DB details don't leak into the use case?” |
| “Missing tests.” | “I don't see a case right at the 500,000 VND threshold or negative-price/overflow paths. Can we add contract tests on both sides of the threshold and large-number arithmetic?” |
| “This approach isn't clean.” | “The free-shipping policy is duplicated in both the controller and the service. If the threshold changes, the two places can drift. We should assign a single owner for fee rules and have callers use its result.” |

You do not need exactly four sentences in every review comment. A short comment stating the **exact risk and concrete requirement** is usually better than a long paragraph about general principles disconnected from the code.

### Severity Classification

- **Must resolve before merge:** contract violation, disallowed side effects, data loss, security flaw, or responsibility mismatch with major impact.
- **Should fix in this PR if cost is reasonable:** duplicated logic, ambiguous naming harming comprehension, missing tests on important paths.
- **Optional suggestion:** equivalent alternative naming, style preference not mandated by the project, or optimization ideas lacking evidence.

These levels must be interpreted by real risk and team policy. **Do not use “blocker” for personal preferences.** If a risk could impact customer data or money, describe the specific failure path rather than just slapping on a severe label.

## 11. Common Review Mistakes

**Commenting only on style before understanding the main flow.** Reviewers spend lots of time debating variable names while missing that a read endpoint became a write endpoint.

**Applying one architectural pattern to every scale.** A small pure script may not need multiple interfaces; a real payment flow has more complex boundaries. Weigh responsibilities and change costs rather than applying templates mechanically.

**Equating import count with quality.** A composition root may know many adapters because its job is wiring. What matters is whether imports point in the **right or wrong direction**, not whether fan-out is always bad.

**Trusting green CI as sufficient proof.** Tests might omit side effects, transactions, concurrency, or compatibility. Reviewers must still read contracts and test scope.

**Demanding extra abstractions without stating why.** Creating an interface for every class can bloat code. Ask whether there is a **volatile boundary or dependency** that genuinely needs isolation.

**Giving comments without enough context.** “Fix this” does not help the author understand why; connect the issue to behavior, consumers, or maintainability.

**Confusing design changes with feature changes.** A PR labeled “refactor” that quietly alters the free-shipping threshold is a behavior change. Ask for specifications and tests for the new contract.

**Forcing authors to fix everything unrelated.** When spotting pre-existing technical debt out of scope, assess whether it blocks safe deployment; if not, file a separate task rather than bloating the PR.

**Reviewing by guesswork instead of evidence.** Do not claim a code path fails without tracing it; use questions and state testable hypotheses when context is missing.

## 12. Multi-Pass Review Workflow

A moderately sized PR can be reviewed in four passes. These passes do not require reopening every file; the goal is keeping **attention focused on the right kind of risk**.

### Pass 1 — Understand the Problem and Expected Outcome

Read the PR description, specs, input/output data, and primary call paths. Confirm which parts are **newly added**, which **change behavior**, and which only **restructure**.

**Output of this pass:** able to summarize in one or two sentences, e.g., “PR adds a read-only preview returning three amounts; must not create orders, hold stock, or charge payment.”

### Pass 2 — Inspect Boundaries, Models, and Data Flow

Read the changed file list, new APIs, constructors, dependencies, transactions, and side effects. Sketch a flow diagram when changes span multiple layers; identify the **source of truth** for data and policies.

**Output:** know which responsibilities live in application, domain, adapter, and wiring; spot architectural risks before debating details.

### Pass 3 — Check Implementation and Edge Cases

Read branches, arithmetic, validation, `null` handling, error data, logging, access control, concurrency, and resources against the specific contract. Suggest edits only when they impact correctness, understandability, or maintenance cost.

**Output:** a clear list of defects/items prioritized by severity, with locations and verification methods.

### Pass 4 — Verify Tests and Conclude

Check whether tests reflect **desired behavior** or merely mirror the implementation; review boundary data, error paths, integrations, migrations, configs, and docs. Weigh residual risks and state clear merge conditions.

**Output:** a grounded review decision and actionable comments for the author, not just a list of formatting tweaks.

```mermaid
flowchart TD
    A["Goal and contract"] --> B["Boundaries and data flow"]
    B --> C{"Major design discrepancy?"}
    C -->|Yes| D["State risk and agree on fix direction"]
    D --> B
    C -->|No| E["Check line-by-line and boundary cases"]
    E --> F["Verify tests and integrations"]
    F --> G["Conclude, note unverified areas"]
```

**Time is a real constraint.** For large PRs, reviewers can prioritize high-risk paths and request splitting changes if they cannot be safely evaluated in one sitting. Having “skimmed every line” does not mean you understood the design.

## 13. Questions Ready to Use When Reviewing Java

### Contracts and Data

- Is this API called by consumers as a **read**, yet performs a **write**?
- Are `VND` units, timezones, rounding rules, and boundary conditions explicitly stated?
- Do return types expose `JpaEntity` classes, infrastructure exceptions, or mutable internal structures?
- Is mutable data shared across layers without clear ownership?

### Responsibilities and Dependencies

- Does a controller hold business policies or complex transaction orchestration?
- Does a domain/application service instantiate concrete adapters instead of using required contracts?
- Is a single rule duplicated in multiple places, or is one component edited for multiple independent reasons?
- Are there new package/module cycles or imports pointing opposite to the agreed architecture?

### Side Effects and Errors

- If a request is retried after a timeout, could it produce **duplicate operations**?
- When an error happens mid-way, has any data already been written, reserved, or charged?
- Are caller-provided resources closed too early or held across synchronous calls?
- Do exceptions, error codes, and logs provide enough context for troubleshooting without exposing sensitive data?

### Evidence and Changeability

- Do tests check **what consumers expect**, or only check that a helper was called?
- Are there cases at boundaries, empty inputs, large numbers, dependency failures, and key branches?
- Have build config, permissions, migrations, or external contracts been considered?
- If a new requirement arrives, does the team edit one responsible place or many callers that know internal structures?

Not every question applies to every PR. Select them according to **change type and risk level**, instead of turning checklists into a formality.

## 14. Exercise: Reviewing a PR Before Looking Line by Line

### Scenario A — “Preview-Only API”

A PR adds `GET /checkout/preview`. The service returns the right amounts in unit tests but calls `inventory.reserve` before returning the result. The author argues this “ensures the customer will be able to buy the item.”

**Question:** What design issue should be raised first? If the product genuinely needs a stock-reservation feature, which contract and business flow must be clarified?

**Hint:** Reserving stock is a side effect incompatible with a confirmed read-only preview API. If reservation is needed, design a **separate use case** with reservation expiration, idempotency, cancellation/release, concurrency, and state management. Do not hide this capability inside a preview endpoint just because total-amount tests are green.

### Scenario B — “Renaming and Extracting Methods”

A PR renames a class, extracts helpers, and moves a few private methods. Public outputs stay identical, but an old test fails because it asserts `calculateShippingFeeVnd` was invoked exactly once.

**Question:** Could this be a test coupled to implementation? What should the reviewer rely on when deciding whether to update the test?

**Hint:** If the call count of a private helper is **not part of the contract**, the test may be overly tied to structure. Protect outputs, boundary cases, errors, and important side effects; do not change assertions just to make the pipeline green without verifying behavior.

### Scenario C — “Optimizing Price Lookups”

A PR adds a cache to the price-reading adapter. Unit tests calculating totals remain green, yet there is no documentation on acceptable price staleness or cache invalidation.

**Question:** Which design-level questions must be resolved before reviewing the loop or map used for caching?

**Hint:** Determine how stale preview prices are allowed to be, the source of truth, behavior on cache miss/corruption, consistency across instances, cache update mechanisms, and metrics proving the need. Choosing `HashMap` vs. `ConcurrentHashMap` in new code does not resolve those questions.

### Scenario D — “Is Fixing One Line Enough?”

A pricing service has `long total = subtotal + fee;`. The reviewer asks to switch to `Math.addExact`, yet the service also ignores errors from the adapter and returns a `0` quote as a valid result.

**Question:** Why is commenting only on `Math.addExact` insufficient? What additional contract needs examining?

**Hint:** Beyond overflow, clarify how **price/fee lookup failures** must be represented. Turning an error into a `0` price can create a false success, causing callers to act incorrectly. Reviewing design first uncovers the **meaning of error paths**, not just the correctness of an addition.

## 15. Short Checklist for an Effective Review Pass

1. **Understand the goal:** can I state clearly what behavior the PR adds/modifies and what is out of scope?
2. **Check the design:** have data flow, per-component responsibilities, and sources of truth been identified?
3. **Protect contracts:** do inputs, outputs, errors, compatibility, and side effects match requirements?
4. **Check dependencies:** do new classes/modules import the wrong layer or depend directly on technology that should be hidden?
5. **Consider failures:** if a step fails, retries, times out, or runs concurrently, does state remain valid?
6. **Read line by line:** have validation, boundaries, arithmetic, conditions, nulls, resource lifecycles, and data safety been checked?
7. **Check tests:** do tests verify key behaviors, boundaries, and error paths? Are integration/contract tests needed?
8. **Distinguish severity:** what must be fixed before merge, what should be improved, and what is optional?
9. **Ground comments:** does each key comment clearly state location, risk, and direction?
10. **Scope conclusions properly:** do I know what has been verified and what still needs verification?

The aim is not to make reviews longer, but to **focus attention on high-impact decisions first**, and then verify the accuracy of each part of the implementation.

## 16. Key Takeaways

**Reading the overall design before inspecting line by line** helps code review catch defects that formatters, linters, or unit tests struggle to see: **misplaced responsibilities, inverted dependencies, unclear contracts, out-of-scope side effects, and reduced changeability**. Start from the PR goal, data flow, boundaries, and what consumers have a right to expect; then inspect individual branches, expressions, and tests. Give feedback grounded in **explainable risks and concrete actions**, not personal taste. When reviewing at these two complementary levels, the team has a real chance to build source code that is **more reliable, understandable, and easier to change**.
