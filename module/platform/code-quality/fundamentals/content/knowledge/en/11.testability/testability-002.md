# Separating Domain Logic from I/O and Implementation Mechanisms

A business calculation can be completely correct yet very difficult to test if every invocation must read files, open database connections, send HTTP requests, or boot an entire framework. When test outcomes depend on the network, system clock, existing data, and environment configuration, teams easily confuse **business rule bugs** with **integration errors**.

This lesson belongs to the **Testability** chapter of **CODE_QUALITY_FUNDAMENTALS**. The module's goal is to understand the properties that determine whether source code is **reliable, understandable, and easy to change**. The focus here is identifying the boundaries between **domain logic**, **I/O**, and **implementation mechanisms**, then organizing them to test the right behavior at the right level.

## 1. Three Types of Responsibilities Commonly Mixed Together

Suppose a system needs to price an order and export a report. Inside a single method, a developer might:

1. Read line items from a file or database.
2. Validate inputs and apply discount rules.
3. Calculate shipping fees and total amount.
4. Format report text, write a file, or send over HTTP.
5. Handle connection, path, formatting, or permission errors.

These operations relate to the same **use case**, yet have different reasons to change.

| Responsibility Type | Key Question | Examples | Appropriate Test Evidence |
| --- | --- | --- | --- |
| **Domain logic** | Given valid data, what result does the business rule produce? | Free-shipping threshold, discount conditions, amount invariants | Unit tests with normal, boundary, invalid, and key combinations |
| **I/O (input/output)** | Where does data enter/leave the system and does it follow the contract? | Reading files, calling APIs, querying DBs, publishing events | Integration, contract, connection/format error tests |
| **Implementation mechanism** | How does the system execute and wire parts together? | Web frameworks, ORMs, DI containers, schedulers, serializers | Config checks, wiring, integration and end-to-end tests based on risk |
| **Application orchestration** | Which flow invokes the above responsibilities and handles results/failures? | Load cart → calculate price → save report | Unit tests using boundary fakes and integration tests for real flows |

One operation may combine several techniques; the goal is to place **stable business rules** somewhere that does not need to know much about how data is fetched or returned.

### 1.1. What Belongs to Domain Logic

For example, the rule "VIP customers get 10% off when item subtotal is 500,000 VND or more" is a business policy. The rule remains true whether data comes from HTTP, a spreadsheet, or a database.

The domain layer needs to determine:

- Which inputs are considered valid?
- What are the conditions for applying a policy?
- What are the rounding rules and currency units?
- How are boundary cases handled?
- Which invariants must hold, such as non-negative totals?

These rules can often be expressed as functions taking data and returning results without accessing external systems.

### 1.2. What Belongs to I/O and Implementation Mechanisms

"Reading a UTF-8 file line by line," "calling the customer API for VIP tier," and "persisting an invoice with JPA" are concrete execution mechanisms. They carry their own failure modes: missing files, HTTP timeouts, broken connections, schema drift, rejected transactions.

A technical decision such as choosing PostgreSQL or MongoDB should also not alter the definition of a discount rule when the business requirement stays the same.

## 2. The Problem with Mixing Everything in One Method

Consider an illustrative Java program that reads a file where **each line is an item price in VND** and then writes the total:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

final class MixedPriceReport {
    static void generate(Path input, Path output) throws IOException {
        long subtotal = 0;
        for (String line : Files.readAllLines(input,
                StandardCharsets.UTF_8)) {
            if (!line.isBlank()) {
                subtotal += Long.parseLong(line.trim());
            }
        }

        long shippingFee = subtotal >= 300_000 ? 0 : 30_000;
        long total = subtotal + shippingFee;

        Files.writeString(output, "totalVnd=" + total,
                StandardCharsets.UTF_8);
    }
}
~~~

In this example, to test the exact **300,000 VND** boundary, a test must create an input file, pick paths, call the method, read the output file, and clean up resources. When the test fails, the cause might be a wrong threshold rule, file write permissions, encoding, or a parsing error.

The code also carries independent risks:

- It does not guard against negative values; bad data can flow straight into the total.
- `+=` and adding the shipping fee can overflow `long` silently.
- Changing the input format requires modifying the method holding pricing rules.
- Adding HTTP or database output tends to duplicate pricing logic elsewhere.
- The code is hard to reuse to price carts in an API without generating files.

This **does not mean every small script needs multiple layers**. For a one-off, low-impact utility, a concise implementation can be appropriate. But when rules are reused, change often, or carry real consequences if wrong, separating boundaries significantly improves verification and maintenance.

## 3. Principle: Pure Business Core, Outer Shell for Side Effects

A common organizational pattern is called **functional core, imperative shell**:

- **Core:** receives already-modeled input data, applies policy, and returns results. Strives to remain *deterministic* with no side effects outside the call scope.
- **Shell:** reads data, calls external systems, reads current time, writes outputs, emits events, manages transactions, and handles integration errors.
- **Application:** coordinates core and shell to complete a use case.

~~~mermaid
flowchart LR
    I[Input: file/API/DB] --> A[Read Adapter]
    A --> U[Orchestration Use Case]
    U --> D[Domain Logic]
    D --> U
    U --> O[Write Adapter]
    O --> E[Output: file/API/DB]
~~~

**Source-code dependency direction** can point from the use case toward contracts and domain logic; outer adapters implement those contracts. **Runtime data flow** still travels from input through the use case to output. These two kinds of arrows should not be conflated.

A calculation is close to a **pure function** when identical inputs produce identical outputs and it mutates no external state. A function may allocate new result objects; that is not an externally observable side effect in this sense. If a function reads `System.currentTimeMillis()`, updates a static variable, or makes network calls, its output no longer depends solely on its parameters.

## 4. Walkthrough Example: Separating a Pricing Quote Policy in Java

Let us choose an illustrative contract:

- Input is a list of item prices, all non-negative integer VND amounts.
- If the customer is **VIP** and subtotal before discount is **500,000 VND** or more, discount **10%** of that subtotal; integer division corresponds to rounding down to VND.
- After discount, if the amount is **300,000 VND** or more, shipping is free; otherwise shipping is **30,000 VND**.
- Total due equals discounted amount plus shipping fee.
- Amounts exceeding the range of `long` must be detected.

This is an **assumed rule for this lesson**, not a universal policy for every system.

### 4.1. Immutable Data Model

The example uses Java 17:

~~~java
import java.util.List;
import java.util.Objects;

record Cart(List<Long> itemPricesVnd) {
    Cart {
        Objects.requireNonNull(itemPricesVnd, "itemPricesVnd");
        itemPricesVnd = List.copyOf(itemPricesVnd);

        for (long price : itemPricesVnd) {
            if (price < 0) {
                throw new IllegalArgumentException(
                        "item price must not be negative");
            }
        }
    }
}

record PriceQuote(long subtotalVnd,
                  long discountVnd,
                  long shippingFeeVnd,
                  long amountDueVnd) {}
~~~

`List.copyOf` protects the list structure inside `Cart` from callers modifying the original list after creation. It is a **shallow copy**; this example uses `Long`, which is immutable. If elements are mutable objects, data ownership must be examined more closely.

In this lesson, an empty list is valid and incurs a 30,000 VND shipping fee. A real project must separately decide whether empty carts are allowed.

### 4.2. Business Rules Unaware of I/O

~~~java
import java.util.Objects;

final class PricingPolicy {
    private static final long VIP_THRESHOLD_VND = 500_000L;
    private static final long FREE_SHIPPING_THRESHOLD_VND = 300_000L;
    private static final long STANDARD_SHIPPING_FEE_VND = 30_000L;

    PriceQuote quote(Cart cart, boolean isVip) {
        Objects.requireNonNull(cart, "cart");

        long subtotal = 0L;
        for (long price : cart.itemPricesVnd()) {
            subtotal = Math.addExact(subtotal, price);
        }

        long discount = isVip && subtotal >= VIP_THRESHOLD_VND
                ? subtotal / 10
                : 0L;

        long afterDiscount = Math.subtractExact(
                subtotal, discount);

        long shipping = afterDiscount >= FREE_SHIPPING_THRESHOLD_VND
                ? 0L
                : STANDARD_SHIPPING_FEE_VND;

        long due = Math.addExact(afterDiscount, shipping);

        return new PriceQuote(subtotal, discount, shipping, due);
    }
}
~~~

Here, `PricingPolicy` does not know which file data came from, which API provided VIP status, or where the quote will be displayed. Its parameters and types express the domain information it genuinely needs.

This is an example of **separating responsibilities to enable testability**:

- To test discount thresholds, just construct a `Cart` and call `quote`.
- To change the file format, only update the read adapter.
- To store quotes in a database, just swap the write adapter.
- To change discount policy, modify `PricingPolicy` logic and its tests.

**Limitation:** `Math.addExact` can throw `ArithmeticException` on overflow. A real application must decide its error contract and how to report it to callers. For multi-currency domains or fractional units smaller than VND, an appropriate `Money` model, rounding rules, and numeric types are needed; this example serves a single integer VND currency.

## 5. Designing Contracts at I/O Boundaries

The use case still must load data and write outputs, yet it can depend on **required capabilities** rather than a specific technology:

~~~java
import java.io.IOException;

interface CartSource {
    Cart load() throws IOException;
}

interface QuoteWriter {
    void write(PriceQuote quote) throws IOException;
}
~~~

These two interfaces express the two needed tasks: **loading a cart** and **writing a quote**. They do not force the use case to know about `Path`, `HttpClient`, `JdbcTemplate`, JPA, or JSON formats.

It is unnecessary to create interfaces for every class. Interfaces here add value because the use case needs explicit I/O boundaries, there are multiple ways to supply data in tests and real deployments, and reads/writes have independent failure modes.

### 5.1. Use Case Only Orchestrates

~~~java
import java.io.IOException;
import java.util.Objects;

final class GenerateQuoteUseCase {
    private final CartSource source;
    private final PricingPolicy policy;
    private final QuoteWriter writer;

    GenerateQuoteUseCase(CartSource source,
                         PricingPolicy policy,
                         QuoteWriter writer) {
        this.source = Objects.requireNonNull(source, "source");
        this.policy = Objects.requireNonNull(policy, "policy");
        this.writer = Objects.requireNonNull(writer, "writer");
    }

    void run(boolean isVip) throws IOException {
        Cart cart = source.load();
        PriceQuote quote = policy.quote(cart, isVip);
        writer.write(quote);
    }
}
~~~

This orchestration layer contains no discount rules of its own. It only defines the **load → calculate → write** sequence. If loading fails, subsequent steps do not run; if calculation detects invalid data, nothing is written. A write failure cannot turn back time in the function: for flows with side effects, real applications must consider **transactions, retries, and idempotency**.

The `isVip` value in the example is assumed to be **trusted information already authenticated or determined by the calling layer**. In real systems, never accept a client-supplied VIP flag without verifying customer permissions/tier.

### 5.2. File Read Adapter

Suppose the input format is a small UTF-8 file where **each non-empty line contains an integer representing an item price**:

~~~text
120000
250000
130000
~~~

The adapter handles reading, parsing, and mapping to `Cart`:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

final class TextFileCartSource implements CartSource {
    private final Path path;

    TextFileCartSource(Path path) {
        this.path = Objects.requireNonNull(path, "path");
    }

    @Override
    public Cart load() throws IOException {
        List<Long> prices = new ArrayList<>();
        int lineNumber = 0;

        for (String line : Files.readAllLines(path,
                StandardCharsets.UTF_8)) {
            lineNumber++;
            if (line.isBlank()) {
                continue;
            }
            try {
                prices.add(Long.parseLong(line.trim()));
            } catch (NumberFormatException e) {
                throw new IOException(
                        "Invalid item price at line " + lineNumber, e);
            }
        }
        return new Cart(prices);
    }
}
~~~

The adapter is responsible for **file syntax**: blank lines, digits, and read errors. `Cart` enforces the **domain invariant**: non-negative prices. When a file contains `-1`, `Cart` throws `IllegalArgumentException`; a real application can map that exception to a clear input error code at the proper boundary instead of leaking a stack trace to users.

`Files.readAllLines` is chosen to keep the example simple. For large files, consider streaming, size limits, and memory monitoring; pricing policy should not change simply because file reading changes.

### 5.3. File Write Adapter

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Objects;

final class TextFileQuoteWriter implements QuoteWriter {
    private final Path path;

    TextFileQuoteWriter(Path path) {
        this.path = Objects.requireNonNull(path, "path");
    }

    @Override
    public void write(PriceQuote quote) throws IOException {
        Objects.requireNonNull(quote, "quote");
        String report = "subtotalVnd=" + quote.subtotalVnd()
                + System.lineSeparator()
                + "discountVnd=" + quote.discountVnd()
                + System.lineSeparator()
                + "shippingFeeVnd=" + quote.shippingFeeVnd()
                + System.lineSeparator()
                + "amountDueVnd=" + quote.amountDueVnd()
                + System.lineSeparator();

        Files.writeString(path, report, StandardCharsets.UTF_8);
    }
}
~~~

This code shows a clear boundary, though it **does not yet guarantee atomic writes**. If power fails or writing aborts mid-way, the file may be incomplete. For critical data, the adapter must implement write-to-temp-then-replace, durable persistence, or transactions according to real requirements. `PricingPolicy` itself does not need to know those recovery details.

### 5.4. Assembling Components at Startup

~~~java
import java.nio.file.Path;

final class QuoteBatchMain {
    public static void main(String[] args) throws Exception {
        CartSource source =
                new TextFileCartSource(Path.of("cart.txt"));
        QuoteWriter writer =
                new TextFileQuoteWriter(Path.of("quote.txt"));

        GenerateQuoteUseCase useCase = new GenerateQuoteUseCase(
                source, new PricingPolicy(), writer);

        // VIP value is illustrative only; real systems must resolve it reliably.
        useCase.run(true);
    }
}
~~~

This is a simple **composition root**: where concrete implementations are chosen and wired into a processing flow. Moving from a CLI app to HTTP allows swapping adapters and wiring while keeping the pricing policy intact. A DI framework can assist wiring in large systems, though it is not a prerequisite for good boundaries.

## 6. Testing Domain Logic Without External Environments

The direct advantage of separating the core is that key cases can run **fast, deterministically, and independently of I/O**.

JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;

class PricingPolicyTest {
    private final PricingPolicy policy = new PricingPolicy();

    @Test
    void discountsVipAtExactThreshold() {
        PriceQuote quote = policy.quote(
                new Cart(List.of(500_000L)), true);

        assertEquals(500_000L, quote.subtotalVnd());
        assertEquals(50_000L, quote.discountVnd());
        assertEquals(0L, quote.shippingFeeVnd());
        assertEquals(450_000L, quote.amountDueVnd());
    }

    @Test
    void chargesShippingBelowThresholdAfterDiscount() {
        PriceQuote quote = policy.quote(
                new Cart(List.of(299_999L)), false);

        assertEquals(30_000L, quote.shippingFeeVnd());
        assertEquals(329_999L, quote.amountDueVnd());
    }

    @Test
    void waivesShippingAtBoundary() {
        PriceQuote quote = policy.quote(
                new Cart(List.of(300_000L)), false);

        assertEquals(0L, quote.shippingFeeVnd());
        assertEquals(300_000L, quote.amountDueVnd());
    }

    @Test
    void rejectsNegativePrice() {
        assertThrows(IllegalArgumentException.class,
                () -> new Cart(List.of(-1L)));
    }

    @Test
    void rejectsOverflowWhenSummingPrices() {
        assertThrows(ArithmeticException.class,
                () -> policy.quote(new Cart(
                        List.of(Long.MAX_VALUE, 1L)), false));
    }
}
~~~

These tests deliberately exercise **exact thresholds, just below threshold, invalid data, and numeric overflow**. They do not depend on file permissions, network ports, or test execution order.

A small number of tests does not mean every condition has been verified. If the real policy adds statuses, currencies, promotions, or refunds, tests must be added for the corresponding invariants and business decisions.

### 6.1. Testing the Use Case with Boundary Fakes

We want to confirm the orchestration flow loads the cart, calculates the price, and sends the result to be written. Source and writer can be replaced with in-memory objects:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.util.List;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

class GenerateQuoteUseCaseTest {
    @Test
    void calculatesAndSendsQuoteToOutput() throws Exception {
        CartSource source =
                () -> new Cart(List.of(500_000L));

        AtomicReference<PriceQuote> written =
                new AtomicReference<>();
        QuoteWriter writer = written::set;

        GenerateQuoteUseCase useCase = new GenerateQuoteUseCase(
                source, new PricingPolicy(), writer);

        useCase.run(true);

        assertNotNull(written.get());
        assertEquals(450_000L, written.get().amountDueVnd());
    }
}
~~~

Here, `CartSource` and `QuoteWriter` each have a single abstract method so lambdas work. `AtomicReference` serves as a container for the test to observe the result on the same thread; there is no concurrency requirement in this test.

The test creates no files. It verifies **collaboration between components**, yet does not prove that `TextFileCartSource` parses properly or `TextFileQuoteWriter` writes valid UTF-8. Adapters still require separate integration tests.

### 6.2. Testing When I/O Fails

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;

class GenerateQuoteFailureTest {
    @Test
    void doesNotWriteWhenSourceFails() {
        CartSource source = () -> {
            throw new IOException("Input unavailable");
        };

        AtomicBoolean writeCalled = new AtomicBoolean(false);
        QuoteWriter writer = quote -> writeCalled.set(true);

        GenerateQuoteUseCase useCase = new GenerateQuoteUseCase(
                source, new PricingPolicy(), writer);

        assertThrows(IOException.class, () -> useCase.run(false));
        assertFalse(writeCalled.get());
    }
}
~~~

This test focuses on **orchestration when a dependency fails**. It does not simulate connection details, yet protects a clear behavior: if input fails, no quote is written.

You can add a **write failure** case to confirm errors are propagated appropriately. For use cases with real side effects such as charging money or altering inventory, tests must clearly verify post-failure state, transactions, and reconciliation mechanisms.

## 7. Testing Adapters and External Contracts

Do not conclude "I/O is separated, so we do not need to test I/O." Separation helps **choose the right kind of test**:

| Component | What to Verify | Appropriate Test |
| --- | --- | --- |
| `PricingPolicy` | Conditions, bounds, invariants, rounding | Pure unit test |
| `GenerateQuoteUseCase` | Step ordering and execution conditions | Unit test with fakes/stubs |
| `TextFileCartSource` | Encoding, blank lines, invalid data, read errors | Integration test with temporary files |
| `TextFileQuoteWriter` | Output format, permissions, write errors, overwrite behavior | Integration test with temporary files |
| HTTP or database adapter | Schema contracts, timeouts, transactions, error mapping | Contract/integration test with suitable system or environment |
| Real execution flow | Wiring, configuration, security, full-system interaction | Selected end-to-end tests based on risk |

Adapter test example using JUnit 5 and `@TempDir`:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class TextFileCartSourceTest {
    @TempDir
    Path tempDir;

    @Test
    void readsPricesFromLines() throws Exception {
        Path input = tempDir.resolve("cart.txt");
        Files.writeString(input, "120000" + System.lineSeparator()
                + "250000" + System.lineSeparator(),
                StandardCharsets.UTF_8);

        Cart cart = new TextFileCartSource(input).load();

        assertEquals(List.of(120_000L, 250_000L),
                cart.itemPricesVnd());
    }
}
~~~

The test above uses **real I/O confined to a temporary directory**. This is intentional: it tests the file-reading adapter while keeping pricing policy tests free of files.

If integration involves a database, do not just mock the repository and claim queries are correct. Queries, mappings, locks, transactions, and migrations must be verified in an appropriate environment. Conversely, spinning up a full database for every monetary addition is unnecessary cost.

## 8. Clocks, Random Numbers, and IDs Are Also Dependency Boundaries

Files and HTTP are not the only things that make tests non-deterministic. A domain function calling `Instant.now()`, `UUID.randomUUID()`, or the default random generator directly will yield changing results even for identical business data.

For example, a promotion rule valid **before** an end timestamp can keep the check pure:

~~~java
import java.time.Instant;
import java.util.Objects;

final class PromotionPolicy {
    boolean activeAt(Instant now, Instant expiresAt) {
        Objects.requireNonNull(now, "now");
        Objects.requireNonNull(expiresAt, "expiresAt");
        return now.isBefore(expiresAt);
    }
}
~~~

The orchestration layer decides **where time comes from**, such as a `Clock` passed at startup:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

final class CheckPromotionUseCase {
    private final Clock clock;
    private final PromotionPolicy policy;

    CheckPromotionUseCase(Clock clock, PromotionPolicy policy) {
        this.clock = Objects.requireNonNull(clock, "clock");
        this.policy = Objects.requireNonNull(policy, "policy");
    }

    boolean isActive(Instant expiresAt) {
        return policy.activeAt(clock.instant(), expiresAt);
    }
}
~~~

Tests can use `Clock.fixed(...)` to avoid relying on real time. Likewise, when code must generate IDs or pick random data, consider providing the ID/random source at an appropriate boundary, especially for retry handling and reproducible testing.

**Note:** Never use a predictable random source or fake ID in production for security purposes just for testing convenience. Real sources must satisfy security requirements; test sources belong only in test environments.

## 9. Domain Boundaries Differ from Transaction Boundaries

Making `PricingPolicy` pure does not mean the entire order-placement workflow can run without transactions. A real use case might:

1. Read the cart and current policy.
2. Calculate prices.
3. Check and reserve inventory.
4. Persist the order.
5. Publish events or coordinate payment.

Steps 3–5 have side effects and can fail partially. If reserving inventory and saving the order must remain consistent, the application service or infrastructure component must define **transaction boundaries, update order, idempotency, and recovery**.

~~~mermaid
flowchart TD
    A[Receive request] --> B[Read data and validate inputs]
    B --> C[Compute domain policy]
    C --> D{Valid outcome?}
    D -- No --> E[Return business error]
    D -- Yes --> F[Execute side effects via I/O contracts]
    F --> G{Side effects succeeded?}
    G -- Yes --> H[Return confirmed result]
    G -- No --> I[Classify error, recover, or reconcile]
~~~

This diagram only shows **responsibility boundaries**. One cannot infer that every system can roll back across a database, message queue, and payment API simply because a shared orchestration layer exists.

A correct pricing calculation does not replace guarantees around **shared state, transactions, concurrency, and data freshness**. Separating the core makes rules easy to verify; integration still must be engineered for the required reliability.

## 10. Impact on Source Code Quality

| Quality Dimension | Benefit of Right Boundaries | Risk of Wrong Boundaries |
| --- | --- | --- |
| **Testability** | Fast rule verification with minimal environment dependencies | Too many fakes make tests verify calls instead of behavior |
| **Correctness** | Focused testing on boundary cases and invariants | Overlooking I/O contracts, transactions, or data freshness |
| **Readability** | Clear where policies live and where reading/writing lives | Scattering one rule across too many hard-to-navigate layers |
| **Modifiability** | Swapping data sources, formats, or frameworks barely touches policies | Overly generic interfaces create complex dependencies and configuration |
| **Reliability** | Isolates integration failures and clarifies failure paths | Errors swallowed or fallbacks violating business rules |
| **Performance** | Can measure and optimize I/O separately from calculation | Copying large payloads or adding unnecessary layers |

More interfaces or more classes do not mean higher quality. A practical criterion is: **does changing one thing force edits to unrelated parts?** And when a test fails, can we pinpoint which responsibility layer needs investigation?

## 11. When to Separate and How Far?

### Prefer Separating When

- Business rules have important edge cases, are reused, or change frequently.
- I/O is slow, hard to set up, or unstable, causing frequent environment-related test failures.
- Multiple adapters—API, batch, internal tools—share one policy.
- You need to swap databases, frameworks, or providers without rewriting rules.
- Existing code hides many implicit dependencies such as system time, global state, and inline connections.
- Data errors carry high impact, requiring a fast and thorough suite of business tests.

### Keep It Simple When

- A script has small scope, short lifespan, handles dummy data, and lacks complex business rules.
- Adding an interface only introduces a meaningless pass-through layer without improving testability or modifiability.
- Code only maps input formats without holding domain policy; well-named functions may suffice.

Even when choosing fewer layers, keep **important rules as independently callable functions** when doing so helps verify behavior. Avoid building a generic adapter framework upfront for every hypothetical I/O need.

## 12. Common Mistakes

**"Using dependency injection means domain logic is already separated."** DI supplies dependencies and swaps implementations, yet `PricingPolicy` is still tied to HTTP if it makes HTTP calls or knows network library DTO types.

**"With mocks, every test is a good unit test."** Mocks provide isolation, yet tests heavily tied to call order or internal details break easily on refactors. Assert outcomes and invariants first, and assert interactions when the interaction itself is a contract to protect.

**"Domain logic must never throw any exceptions."** Domain errors or `IllegalArgumentException` can be thrown when invariants are violated. The goal is predictable, environment-independent behavior, not banning error reporting.

**"Separating I/O means putting all operations in a `Utils` class."** Generic class names do not establish clear boundaries. Read/write contracts should express **usage semantics** and responsibility limits.

**"Thorough core tests mean no integration tests are needed."** False. File parsing, database queries, JSON mapping, authentication, transactions, timeouts, and configuration can still fail.

**"Domain logic must know HTTP exceptions to handle them well."** HTTP 404, 429, or 503 belong at the integration boundary. Adapters or orchestration layers should map them to outcomes/errors understood by business rules. Never turn a "connection failed" error into "product not found" without an explicit contract.

**"Pure function means no objects or collections are allowed."** Incorrect. A function may create and return new objects. What to avoid is mutating externally observable state or relying on hidden inputs.

**"Separating repository interfaces always makes the app faster."** This is primarily a decision about dependencies, testability, and changeability. Actual performance impact must be measured rather than inferred from layer count.

**"Passing the entire `ApplicationContext` into the domain is convenient."** That hides dependencies and hinders testing. Pass only the data or contracts the behavior genuinely needs.

## 13. Process for Refactoring a Method Mixing Logic and I/O

**Step 1 — Identify the business contract.** Express the rule in terms of inputs, outputs, edge cases, and invariants. If current behavior has a bug, distinguish fixing the bug from restructuring.

**Step 2 — Protect important behavior.** Write regression tests or record stakeholder-confirmed input/output examples. Determine what must stay unchanged and what must be fixed because it violates requirements.

**Step 3 — Locate side effects.** Mark file reads/writes, HTTP, DB, wall-clock time, static variables, logging, event emission, and out-of-process operations.

**Step 4 — Extract pure calculations.** Move conditions and calculations into functions accepting all required data; do not let them read external data or fetch global configuration.

**Step 5 — Place contracts at meaningful boundaries.** Where needed, define read/write capabilities in the language of the use case; move DTO/SQL/file conversions into adapters.

**Step 6 — Let the use case orchestrate.** The use case defines step ordering, error policy, and transaction scope; do not duplicate business formulas here.

**Step 7 — Test by layer.** Unit test the domain, test the use case with fakes, integration test each adapter, and keep a few essential end-to-end flows.

**Step 8 — Check changeability and cost.** Hypothesize "if data source changes," "if discount rate changes," "if API times out" to verify edits land in expected places; remove redundant classes or contracts.

## 14. Analysis Exercises

### Scenario A — Reading Current Time Directly Inside a Policy

An `isPromotionValid()` function calls `LocalDateTime.now()` and decides whether a promotion is still active. Tests occasionally fail near midnight.

**Question:** What is the hidden input? Where should it be separated?

**Hint:** Current time is input data. Pass `Instant` or `LocalDate` in the specified time zone into the rule; the orchestration layer obtains time through `Clock`. Tests use a fixed instant to check the exact expiration date boundary.

### Scenario B — Repository Mocked, Query Broken

Unit tests for a refund policy use a fake repository and all pass. The real implementation misses transactions because its query filters on the wrong status.

**Question:** What additional evidence is needed?

**Hint:** Domain unit tests do not verify SQL and mappings. You need repository integration tests with representative data and appropriate query contracts; keep unit tests for the refund policy itself.

### Scenario C — Payment Rules Inside an HTTP Controller

A controller receives JSON, checks payment thresholds, calculates fees, updates the DB, and returns JSON. Later the system needs a batch job running the same rule.

**Question:** Which parts should be reused, and which differ between the two channels?

**Hint:** Extract the fee-calculation policy into the core and orchestrate updates through a use case; the HTTP controller and batch adapter handle their respective input/output mechanisms. Transactions and deduplication at side-effect execution points must be verified separately.

### Scenario D — Many Interfaces Without Better Testability

A team has `CalculatePriceService`, `CalculatePriceServiceImpl`, `PriceCalculatorManager`, and `PriceCalculatorFacade`, yet all merely forward the same parameters to one short method.

**Question:** Is it necessary to keep every layer?

**Hint:** Check which layer genuinely establishes a boundary between rules and I/O, and which has a clear responsibility or independent reason to change. Pass-through layers that do not improve contracts can be simplified.

## 15. Testability Review Checklist

- **Rules:** Can business logic be called directly with sample data without booting a database or web framework?
- **Hidden inputs:** Do time, environment variables, global config, random numbers, or static state affect results?
- **Invariants:** Do domain boundaries validate inputs and edge cases?
- **I/O:** Are reading/writing locations, parsing, timeouts, errors, and integration contracts defined?
- **Dependency direction:** Is domain logic tied to adapter-specific data types or frameworks?
- **Tests:** Is each responsibility verified at the right level with appropriate evidence?
- **Errors and transactions:** When reading, calculating, or writing fails, what state do data and outputs end up in?
- **Cost:** Do new boundaries enable genuinely independent edits, or merely increase class counts?
- **Handoff:** Can the next maintainer tell where business rules live and where implementation mechanisms live?

Separating domain logic from I/O and implementation mechanisms makes **testing faster, error isolation clearer, and technology swaps less disruptive to rules**. Separation only adds value when boundaries reflect real responsibilities: the core protects business conditions, adapters handle external systems, and use cases orchestrate behavior. That is the foundation for code in **CODE_QUALITY_FUNDAMENTALS** to remain **reliable, understandable, and easy to change** through integration and growth.
