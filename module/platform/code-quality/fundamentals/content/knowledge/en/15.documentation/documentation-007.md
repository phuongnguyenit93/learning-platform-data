# Diagrams to Aid Reading Structure and Data Flow

A system may have clear class names, short methods, and thorough tests, yet newcomers still struggle to answer: **"When a request arrives, where does the data go, which part decides the rules, and which part actually accesses the database?"** Opening dozens of files to trace every call makes maintenance slow; misunderstanding dependency direction or missing a validation step can even cause bugs.

In the **Documentation** chapter of `CODE_QUALITY_FUNDAMENTALS`, we learn how to use **diagrams** to explain structure and data flow. This lesson supports understanding the properties that make source code **reliable, understandable, and easy to change**: good documentation does not merely list components, it clarifies responsibility boundaries, input data, transformation points, and where side effects occur.

After this lesson, you will be able to pick the right diagram type for the question at hand; read and draw structure, data flow, and sequence diagrams; tie them to a Java example; mark trust boundaries; and keep diagrams from going stale when code changes.

> **Core principle:** A diagram is an intentional, simplified model created to answer a specific question. It **supports reading code and checking hypotheses**, rather than serving as proof that all system behaviors are correct.

## 1. Before Drawing, Identify the Question to Answer

"Architecture diagram" is a very broad term. Without identifying what the reader wants to know, a diagram easily becomes a picture full of boxes and arrows with little practical value.

Common questions:

- **Structure:** What are the main modules or classes? Who depends on whom? Who owns the pricing rules?
- **Data flow:** Where is request data validated and transformed? Where are unit prices fetched from? Where is the result returned?
- **Execution sequence:** When an operation is invoked, which step must happen before another? Are there error branches or asynchronous tasks?
- **State:** Which states does an object pass through? Which calls trigger state transitions?
- **Deployment:** Which processes or machines run each component, and over which protocols do they communicate?

Do not force a single diagram to answer all five questions. It is usually more effective to keep one small overview diagram alongside a few focused diagrams for flows or boundaries needing deeper understanding.

| Diagram Type | Best Suited to Answer | What Not to Infer |
| --- | --- | --- |
| **Structure / component** | Modules, classes, responsibilities, dependencies between components | Runtime order or how many times a method is called |
| **Data flow (DFD)** | Data sources, transformations, storage/consumption points, trust boundaries | That data is always processed sequentially in box layout order |
| **Sequence** | Time-ordered interactions for one scenario, success/error branches | Behavior of un-drawn scenarios |
| **State** | Valid states and permitted transitions | Persistence mechanism or concurrency safety of implementation |
| **Deployment** | Processes, services, network zones, and connections | Algorithm details or data access rules if not explicitly shown |

This lesson focuses on **structure and data flow**, using sequence diagrams as a bridge to explain how a request executes.

## 2. End-to-End Java Scenario: Calculating a Cart Quote

Consider an illustrative store API `POST /quotes`. The client sends a list of product SKUs and quantities; the system fetches **unit prices from a server-managed catalog**, computes merchandise subtotal and shipping fee, and returns a quote.

Business rules used in this lesson:

1. Each line has a non-blank SKU and positive quantity; a request has 1 to 20 lines.
2. Unit prices must come from the trusted `PriceCatalog`, **not from the client**.
3. VIP customers receive free shipping.
4. Regular customers with a merchandise subtotal of **300,000 VND** or more get free shipping; otherwise they pay **30,000 VND**.
5. Non-existent SKU codes return a meaningful error; the lesson does not assume a default price of 0.
6. A quote is only **computed and returned**; the example does not place orders, charge payment, reserve stock, or persist quotes.

Identity note: the `vip` attribute may only be used if **verified server-side** from the customer's account or policy. Clients must not send `"vip": true` themselves and alter the fee without a corresponding authorization check.

For this scenario, we need three distinct answers:

- **Structure:** Which contracts does `QuoteService` depend on?
- **Data flow:** Which steps do SKU, quantity, and unit price pass through?
- **Sequence:** If an SKU does not exist, does the rest of the workflow still execute?

## 3. Structure Diagrams: Identifying Responsibilities and Dependency Direction

First, draw the main components and the contracts they use.

```mermaid
flowchart LR
    API["QuoteController<br/>HTTP boundary"] --> APP["QuoteService<br/>orchestrates quote calculation"]
    APP --> POLICY["ShippingFeePolicy<br/>fee rules"]
    APP --> PORT["PriceCatalog<br/>unit price lookup contract"]
    JDBC["JdbcPriceCatalog<br/>data adapter"] -.->|"implements"| PORT
    JDBC --> DB[("Database<br/>price table")]
```

### 3.1. Reading Arrow Meanings Accurately

In this **structure** diagram:

- The arrow from `QuoteController` to `QuoteService` means the controller **uses** the service's API.
- The arrow from `QuoteService` to `PriceCatalog` represents a **dependency on the pricing lookup contract**, not a direct dependency on JDBC.
- The dashed arrow from `JdbcPriceCatalog` to `PriceCatalog` denotes a **contract implementation** relationship.
- The arrow from the adapter to the database denotes that the adapter works with a data source outside application memory.

A structural arrow **does not mean** `QuoteController` runs before every method of `QuoteService` in all circumstances, nor that a component is called only once. It expresses **dependency relationships and responsibilities**, not a detailed execution schedule.

If a diagram uses arrows in another sense, include a **legend**. An arrow `A --> B` is sometimes used to mean "A calls B" and sometimes "data flows from A to B". Never mix those two interpretations in the same diagram without explaining them.

### 3.2. What the Diagram Reveals About Structural Strengths and Review Points

Looking at the diagram, a maintainer can predict:

- Changing the free-shipping threshold should center on `ShippingFeePolicy`.
- Switching from JDBC to another pricing source may require changing only the adapter and wiring config, if the `PriceCatalog` contract still fits.
- The controller should handle HTTP input/output, without writing SQL queries or holding fee formulas.
- Fee rules and price lookup can be tested independently of the HTTP transport layer.

However, **looking at a drawing alone does not prove** actual code obeys those boundaries. If the controller still imports `JdbcPriceCatalog` directly and opens connections itself, the diagram depicts an **intended design** rather than **current reality**. Documentation must clearly state whether a diagram shows current state, a proposed design, or an in-progress transition.

### 3.3. When Do You Need a Class Diagram Instead of a Component Diagram?

A component diagram suffices when you need to know **who owns which capability**. When you must understand data types, interfaces, and Java implementation relationships, use a simplified class diagram:

```mermaid
classDiagram
    class QuoteService
    class ShippingFeePolicy
    class PriceCatalog {
        <<interface>>
        +unitPriceVnd(sku) OptionalLong
    }
    class JdbcPriceCatalog
    QuoteService --> PriceCatalog : uses
    QuoteService --> ShippingFeePolicy : uses
    JdbcPriceCatalog ..|> PriceCatalog : implements
```

This diagram highlights how `QuoteService` depends on the `PriceCatalog` **abstraction**, while `JdbcPriceCatalog` supplies one implementation. There is no need to list every field/private method across all four classes if they do not help answer the current question.

**Selection rule:** If the goal is onboarding or architecture review, draw responsibilities and contracts. If the goal is reading a complex API, add data types and class relationships to the needed degree. The more detail a diagram carries, the higher its maintenance cost.

## 4. Data Flow Diagrams: Sources, Transformations, Outputs, and Checks

A **Data Flow Diagram (DFD)** answers: where is data created, which processing steps does it pass through, is it transformed, and where is it finally stored or sent?

For the quoting API:

```mermaid
flowchart LR
    subgraph EXTERNAL["Client zone — untrusted input data"]
        CLIENT["Client<br/>SKU and quantity"]
    end
    subgraph SERVER["Server processing zone"]
        VALIDATE["Validate QuoteRequest<br/>structure, quantity"]
        QUOTE["QuoteService<br/>compute subtotal"]
        POLICY["ShippingFeePolicy<br/>compute shipping fee"]
        RESPONSE["Build QuoteResponse"]
        CONTEXT["CustomerContext<br/>server-verified"]
    end
    subgraph DATA["Server-managed pricing source"]
        CAT["PriceCatalog"]
        DB[("Database price table")]
    end
    CLIENT -->|"request"| VALIDATE
    VALIDATE -->|"valid line items"| QUOTE
    QUOTE -->|"SKU"| CAT
    CAT -->|"query"| DB
    DB -->|"unit price"| CAT
    CAT -->|"unit price by SKU"| QUOTE
    CONTEXT -->|"VIP benefit"| POLICY
    QUOTE -->|"subtotal"| POLICY
    QUOTE -->|"priced lines, subtotal"| RESPONSE
    POLICY -->|"shipping fee"| RESPONSE
    RESPONSE -->|"quote JSON"| CLIENT
```

### 4.1. Reading the Diagram by Tracing Data Fields

To read effectively, trace specific fields:

**`sku`:** Client sends product code → validated by request contract → service queries `PriceCatalog` with SKU → catalog returns unit price or reports product missing.

**`quantity`:** Client sends quantity → validated as a positive integer within request limits → service multiplies by the server-fetched unit price to compute line total.

**`vip`:** Does not come from client JSON; comes from server-verified `CustomerContext` → fee policy uses it to decide free shipping.

**`totalVnd`:** Computed on the server from `subtotalVnd` plus `shippingFeeVnd` → returned in quote; no persistence or payment occurs in this lesson.

A DFD is valuable because it separates **caller-controlled data** from **authoritative system-provided data**. This keeps reviewers from accidentally treating a client-submitted price as a billable price.

### 4.2. A Data Flow Diagram Is Not a Control Flow Diagram

Drawing `QUOTE --> POLICY` labeled `subtotal` expresses a **data value being used**. It does not prove the two processes run on separate threads or processes. Similarly, an arrow from the database back to the catalog does not mean the database actively invokes the catalog; it simply represents **data being returned**.

If the question is "During one request, when does the service call the repository and which step runs next?", use a **sequence diagram** rather than trying to infer order from DFD box positions.

### 4.3. Marking Trust Boundaries and Sensitive Data

For diagrams involving customer data, indicate or annotate:

- **External entry points:** HTTP bodies, file uploads, events, webhooks.
- Processing zones with **verified identity** or contract-validated data.
- **Authoritative** data sources for a decision: price tables, payment status, access permissions.
- Where data leaves the system: responses, logs, message queues, emails, partner services.
- Which boundaries sensitive data crosses and whether logging or forwarding it is allowed.

In the example, `vip` affects fees, so you cannot just write "VIP flag" while ignoring its origin. In a real project, if quotes are account-specific, authentication and authorization checks may be required before returning certain data. **Diagrams do not replace implementing and testing these conditions.**

## 5. Sequence Diagrams: Turning Data Flow Into an Execution Story

A **sequence diagram** represents calls over time for **a single scenario**. Use it when you need to understand ordering, result-waiting points, loops, and error branches.

```mermaid
sequenceDiagram
    actor Client
    participant API as QuoteController
    participant S as QuoteService
    participant C as PriceCatalog
    participant P as ShippingFeePolicy

    Client->>API: POST /quotes (lines)
    API->>API: Validate request, get CustomerContext
    alt Invalid request
        API-->>Client: 400 INVALID_REQUEST
    else Valid request
        API->>S: createQuote(request, customerContext)
        alt Missing SKU encountered during price lookup
            S->>C: unitPriceVnd(missing sku)
            C-->>S: OptionalLong.empty()
            S-->>API: UnknownSkuException (halt calculation)
            API-->>Client: 422 UNKNOWN_SKU (example)
        else All SKUs have prices
            loop Each QuoteLine
                S->>C: unitPriceVnd(sku)
                C-->>S: OptionalLong with unit price
            end
            S->>P: calculate(subtotal, isVip)
            P-->>S: shippingFeeVnd
            S-->>API: QuoteResponse
            API-->>Client: 200 Quote JSON
        end
    end
```

In this diagram, **solid arrows** typically represent calls or requests, and **dashed arrows** represent responses. `alt` blocks show mutually exclusive outcomes; `loop` shows looking up unit prices for multiple lines in the success branch. The error branch abstracts away earlier lookups (if any) to emphasize that processing **stops immediately upon encountering a non-existent SKU**. HTTP status `422` is **an illustrative choice** for a business-invalid SKU, not a mandatory standard across all systems.

An important detail: if an SKU does not exist, `QuoteService` **does not compute a fee and return a successful quote**. Error flows must be depicted so readers do not imagine a default price. Likewise, the diagram does not yet specify how the API responds on catalog timeouts or arithmetic overflow; those are **unspecified parts of the drawing**, not an implicit promise that such errors never happen.

### 5.1. When Asynchronous Processing Is Involved

For another workflow, such as "save order then emit confirmation event", a sequence diagram must distinguish whether a step is **synchronous** or **asynchronous message dispatch**. Writing "emit event" does not mean the consumer has finished processing.

```mermaid
sequenceDiagram
    participant O as OrderService
    participant DB as OrderRepository
    participant OUT as Outbox
    participant PUB as EventPublisher
    participant N as NotificationConsumer

    O->>DB: save(order)
    DB-->>O: save result
    Note over O,OUT: Assumes outbox write shares the order transaction
    O->>OUT: record(OrderCreated)
    OUT-->>O: recorded successfully
    O-->>O: complete unit of work
    PUB->>OUT: read unpublished events
    OUT-->>PUB: OrderCreated
    PUB-->>N: publish event (asynchronous)
    Note over N: Consumer may process late or retry
```

The second diagram only **illustrates the outbox concept**, not a complete production workflow: to guarantee atomicity between saving the order and writing the outbox, both operations must actually share **a single transaction supporting that guarantee**. A drawing does not create transactions or deduplicate messages by itself. When reviewing a real solution, describe commit points, retries, and idempotency through matching contracts and implementations.

## 6. Cross-Checking Diagrams Against Real Java Code

To prevent diagrams from being mere wishes, express the key responsibilities faithfully in code. Below is an illustrative Java 17 implementation of the quote logic; classes and `record` types can reside in the same package and be split into files appropriately in a real project.

### 6.1. Data Types and Input Rules

```java
import java.util.List;
import java.util.Objects;

record QuoteLine(String sku, int quantity) {
    QuoteLine {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid quote line");
        }
    }
}

record QuoteRequest(List<QuoteLine> lines) {
    QuoteRequest {
        Objects.requireNonNull(lines, "lines");
        if (lines.isEmpty() || lines.size() > 20) {
            throw new IllegalArgumentException("Quote must have 1..20 lines");
        }
        lines = List.copyOf(lines);
    }
}

record CustomerContext(String customerId, boolean vip) {
    CustomerContext {
        Objects.requireNonNull(customerId, "customerId");
        if (customerId.isBlank()) {
            throw new IllegalArgumentException("Customer ID is required");
        }
    }
}
```

`QuoteRequest` is built from request data and enforces 1 to 20 lines. `List.copyOf` produces an unmodifiable list so the calculation never sees callers mutating list structure mid-flight. `QuoteLine` holds a `String` and primitive, so there is no mutable nested state needing extra copying.

`CustomerContext` has a distinct name to separate it from client data. **Safety lies in how it is constructed:** in a real application, the controller must obtain `customerId` and `vip` from a server-verified source. Defining a `record` does not by itself authenticate identity.

### 6.2. Price Lookup Contract and Fee Calculation Class

```java
import java.util.OptionalLong;

interface PriceCatalog {
    OptionalLong unitPriceVnd(String sku);
}

final class ShippingFeePolicy {
    private static final long FREE_THRESHOLD_VND = 300_000L;
    private static final long STANDARD_FEE_VND = 30_000L;

    long calculate(long subtotalVnd, boolean isVip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        return (isVip || subtotalVnd >= FREE_THRESHOLD_VND)
                ? 0L : STANDARD_FEE_VND;
    }
}

final class UnknownSkuException extends RuntimeException {
    UnknownSkuException(String sku) {
        super("Unknown SKU: " + sku);
    }
}
```

`PriceCatalog` is a contract; adapters can exist for JDBC, REST, or test fakes. `QuoteService` code does not need to import SQL libraries to read unit prices. A real catalog also needs conventions for infrastructure errors, timeouts, currency units, and valid price data.

### 6.3. Service Implementing the Exact Data Flow

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.OptionalLong;

record PricedLine(
        String sku,
        int quantity,
        long unitPriceVnd,
        long lineTotalVnd) {}

record QuoteResponse(
        List<PricedLine> lines,
        long subtotalVnd,
        long shippingFeeVnd,
        long totalVnd) {
    QuoteResponse {
        lines = List.copyOf(lines);
    }
}

final class QuoteService {
    private final PriceCatalog catalog;
    private final ShippingFeePolicy shipping;

    QuoteService(PriceCatalog catalog, ShippingFeePolicy shipping) {
        this.catalog = Objects.requireNonNull(catalog);
        this.shipping = Objects.requireNonNull(shipping);
    }

    QuoteResponse createQuote(
            QuoteRequest request, CustomerContext customer) {
        Objects.requireNonNull(request, "request");
        Objects.requireNonNull(customer, "customer");

        List<PricedLine> priced = new ArrayList<>();
        long subtotal = 0L;

        for (QuoteLine line : request.lines()) {
            OptionalLong found = catalog.unitPriceVnd(line.sku());
            if (found.isEmpty()) {
                throw new UnknownSkuException(line.sku());
            }

            long unitPrice = found.getAsLong();
            if (unitPrice < 0) {
                throw new IllegalStateException("Negative catalog price");
            }

            long lineTotal = Math.multiplyExact(
                    unitPrice, (long) line.quantity());
            subtotal = Math.addExact(subtotal, lineTotal);

            priced.add(new PricedLine(
                    line.sku(), line.quantity(), unitPrice, lineTotal));
        }

        long fee = shipping.calculate(subtotal, customer.vip());
        long total = Math.addExact(subtotal, fee);

        return new QuoteResponse(priced, subtotal, fee, total);
    }
}
```

Comparing code with diagrams:

- The loop in `QuoteService` matches `loop Each QuoteLine` in the sequence diagram.
- `catalog.unitPriceVnd(line.sku())` reflects the direction **SKU data enters catalog, price returns to service**.
- `shipping.calculate(subtotal, customer.vip())` receives the computed subtotal and server-side customer tier.
- `QuoteResponse` is a **server-computed** output, containing no client-supplied price.
- `Math.multiplyExact` and `Math.addExact` detect integer overflow; the sequence diagram has not drawn this error path. It must be handled at the API boundary per the real contract.

The example only fulfills the stated rules, **not a production checkout solution**. Quotes can expire when prices or inventory change. If multiple SKUs are read at different instants, the quote might not represent an atomic price snapshot. When business rules require consistency, add price-list versions, transactions/snapshots, or re-validation when placing an order. Diagrams should note these assumptions if they affect design decisions.

### 6.4. Tests: Diagrams Are Hypotheses, Tests Are Evidence

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import java.util.Map;
import java.util.OptionalLong;
import org.junit.jupiter.api.Test;

class QuoteServiceTest {
    private final Map<String, Long> prices = Map.of(
            "SKU-A", 100_000L,
            "SKU-B", 75_000L);

    private final PriceCatalog fakeCatalog = sku -> {
        Long value = prices.get(sku);
        return value == null
                ? OptionalLong.empty()
                : OptionalLong.of(value);
    };

    private final QuoteService service = new QuoteService(
            fakeCatalog, new ShippingFeePolicy());

    @Test
    void calculatesSubtotalShippingAndTotal() {
        QuoteRequest request = new QuoteRequest(List.of(
                new QuoteLine("SKU-A", 2),
                new QuoteLine("SKU-B", 1)));

        QuoteResponse quote = service.createQuote(
                request, new CustomerContext("C-1", false));

        assertEquals(275_000L, quote.subtotalVnd());
        assertEquals(30_000L, quote.shippingFeeVnd());
        assertEquals(305_000L, quote.totalVnd());
        assertEquals(2, quote.lines().size());
    }

    @Test
    void vipAndThresholdHaveFreeShipping() {
        QuoteRequest request = new QuoteRequest(List.of(
                new QuoteLine("SKU-A", 3)));

        QuoteResponse regular = service.createQuote(
                request, new CustomerContext("C-2", false));
        QuoteResponse vip = service.createQuote(
                request, new CustomerContext("C-3", true));

        assertEquals(0L, regular.shippingFeeVnd());
        assertEquals(0L, vip.shippingFeeVnd());
        assertEquals(300_000L, vip.totalVnd());
    }

    @Test
    void unknownSkuDoesNotProduceQuote() {
        QuoteRequest request = new QuoteRequest(List.of(
                new QuoteLine("UNKNOWN", 1)));

        assertThrows(UnknownSkuException.class, () ->
                service.createQuote(
                        request, new CustomerContext("C-4", false)));
    }
}
```

The JUnit 5 tests use a **fake catalog** to verify calculations, boundary values, and the missing-SKU branch. They do not prove the JDBC adapter queries the right schema, that the controller extracts VIP status from a trusted source, or that actual JSON matches the HTTP contract. Those boundaries need matching integration/contract tests.

When diagrams and code contradict each other, investigate: **does the code violate the design, or is the diagram outdated?** Never automatically treat a drawing as truth; nor blindly update a drawing to legitimize an unintended dependency that slipped in.

## 7. Which Quality Attributes Do Diagrams Help Expose?

Diagrams are useful when supporting concrete technical decisions. Here are key connections in `CODE_QUALITY_FUNDAMENTALS`:

| Quality Attribute | Signals Visible Through Diagrams | Review Question |
| --- | --- | --- |
| **Readability** | Clear responsibilities and inputs/outputs per component | Can a newcomer trace a request without opening every file? |
| **Maintainability** | Each change has a clear primary owner | Does changing a fee rule force edits to the controller and storage adapter? |
| **Coupling** | Business module depends on interfaces vs. tech details | If JDBC is replaced, must business logic change? |
| **Cohesion** | Each component groups tasks sharing one purpose | Is the pricing class also sending emails or building SQL? |
| **Reliability** | Error branches, side-effect points, missing-data handling | How does the system respond when an SKU does not exist? |
| **Security** | Client/server boundaries, authoritative data sources | Can VIP status or unit prices be forged by the client? |
| **Testability** | Clear contract boundaries, adapters swappable with fakes | Can fee rules be tested without starting a database? |
| **Performance** | Repeated calls or I/O on the critical path | Is there one DB query per line item? Any N+1 risk? |
| **Operational observability** | Wait points, error origins, external system boundaries | Where are catalog failures detected and traced? |

For example, the sequence diagram shows `PriceCatalog.unitPriceVnd` is called **once per line item**. If each call hits the database, 100 line items could trigger 100 queries. That is a **hypothesis to test**, not a quantitative performance conclusion. If optimization is needed, consider batching via `findPrices(Set<String> skus)`, caching with a clear contract, or an appropriate query. Measure latency, I/O counts, and real behavior before deciding.

Also remember: diagrams cannot measure memory allocation, p95 latency, or contention levels. Evaluating those traits requires **metrics, tracing, profiling, and load tests** alongside diagrams.

## 8. Distinguishing Three Commonly Confused Arrow Types

In large documentation, an unlabeled arrow can mislead worse than having no diagram at all.

### 8.1. Source-Code Dependency Arrows

`A --> B` in a structure diagram: *A needs to know B's contract/types to compile or wire together*. It does not mean there is a direct runtime request between two processes.

For instance, `QuoteService --> PriceCatalog` says nothing about whether the JDBC adapter runs in the same JVM; it only shows the service depends on the contract.

### 8.2. Data Flow Arrows

`A -->|"subtotal"| B` in a DFD: *the subtotal value is passed to or becomes an input of B*. There does not necessarily exist a Java method named `sendSubtotal` or an HTTP request.

Labels should state meaningful data types or transformations, instead of "sends info".

### 8.3. Sequential Interaction Arrows

`A->>B: method(args)` in a sequence diagram: *A interacts with B at that point in time*. Return `B-->>A` represents a value or result coming back. For asynchronous handling, explicitly note queueing/acknowledgment and when work completes; do not reuse the same notation and leave readers guessing.

**A tiny legend helps more than dozens of detailed boxes:** "Solid arrow = synchronous call", "Dashed arrow = return", "Labeled arrow = data transferred", "Shaded box/border = trust boundary". In Mermaid, styles and meanings should be explained beside the diagram, especially when combining notations.

## 9. Creating Diagrams That Are "Just Enough": Scope, Abstraction, and Naming

A useful diagram usually clarifies:

1. **Purpose:** "Shows data path for quote calculation" is better than "System overview".
2. **Scope:** Only a `POST /quotes` request, or checkout, payment, and notifications too?
3. **Abstraction level:** Modules, classes, endpoints, database tables, or processes? Avoid mixing levels randomly.
4. **Naming:** Use understandable domain names; add real Java names if they help look up code.
5. **Notation:** Explain arrows, error branches, stores, boundaries.
6. **Assumptions:** Identity comes from server; price table is authoritative; quotes do not reserve stock.
7. **End point:** Readers know to whom results are returned or where they are stored.

### Example of an Overcrowded Diagram

One graphic containing every controller, 50 DTOs, every entity field, every `if` branch, 20 SQL tables, and UI journeys causes readers to lose sight of the goal. When the critical flow can no longer be discerned, **split diagrams by question**, do not merely shrink the font size.

### Abstraction Level Should Match the Audience

- **Onboarding newcomers:** main components, request paths, where logic lives.
- **Change reviewers:** before/after of affected boundaries, which data is passed.
- **Security teams:** input sources, principals, trust boundaries, sensitive sinks.
- **Operations teams:** services, queues, databases, timeouts, retries, measurement points.
- **API designers:** input/output contracts, error branches, states, and compatibility.

If multiple audiences must view the same page, keep one shared overview diagram that links to specialized diagrams.

## 10. Keeping Diagrams in Sync With Source Code

Outdated diagrams are harmful because they create **a wrong model that looks trustworthy**. Editors may rely on stale arrows and miss a new dependency, a relocated validation step, or a changed error branch.

### 10.1. Keep Diagrams Where They Are Easy to Review

When practical, store diagrams as text (e.g. Mermaid) near the module or business-flow docs they describe. Benefits:

- Diffs are visible when pull requests alter architecture.
- Reviewers see newly added or removed component names/arrows.
- Symbols are searchable and linkable to tests or docs.
- Conventions are easier to keep consistent than when everyone edits binary images differently.

Image diagrams remain useful for custom layouts, provided **editable source files** are stored and maintained. Never check in only exported images and lose the source.

### 10.2. Documentation Should Record Status and Scope

A diagram header can include:

```text
Title: Quote creation data flow
Scope: POST /quotes
Status: Current state (excludes checkout and payment)
Assumptions: VIP verified by server; prices supplied by PriceCatalog
Verification points: QuoteServiceTest; PriceCatalog integration test;
                     JSON response contract test
```

The test names in this example are **suggested link targets**, not a claim that a project already has all those tests. When adding to a repository, fill in actual paths/tests and versions.

### 10.3. When Editing Code, Ask "Which Diagram Must Change?"

A short pull request checklist:

- Added/removed modules or changed dependency direction? → Update **structure diagram**.
- Changed data source or how a field is computed? → Update **data flow diagram**.
- Changed call order or moved a step to a queue? → Update **sequence diagram**.
- Changed valid states or transition rules? → Update **state diagram**.
- Moved authentication, changed permissions, or started sending new data externally? → Review **trust boundaries**.
- Diagram no longer reflects reality, yet cannot be fixed in the same change? → Explicitly mark what is stale and who/what will update it; never leave old drawings appearing as unwarned current docs.

Do not edit diagrams for every local variable rename. The goal is preserving **the decisions the diagram promises to describe**, not creating a graphical mirror of every line of code.

## 11. Misconceptions to Avoid

| Misconception | More Accurate Understanding |
| --- | --- |
| "Lots of boxes and arrows equals complete docs." | Each diagram should answer one question with clear scope. |
| "Structure diagrams also show execution order." | Code dependencies do not express execution order; use a sequence diagram when needed. |
| "A data arrow means a network call." | Data can pass via parameters, return values, memory, or I/O; specify mechanism when important. |
| "Drawing a security boundary means data is protected." | Drawings state assumptions; inspect auth/permission code and tests. |
| "We have a diagram so we don't need to read code." | Diagrams are summaries; code and tests are evidence of implemented behavior. |
| "No need to draw error branches because happy path suffices." | If errors affect design decisions, show them or state the omitted scope. |
| "Diagrams must include every class and method." | Include only details that answer the comprehension goal. |
| "Code changed, but the diagram still works as an illustration." | Explicitly label it as illustration or proposed design; never label stale drawings as current state. |
| "Putting a DFD in docs fixes N+1 queries." | It exposes risks; measurements and design/code changes are needed to improve. |
| "Every requirement needs its own diagram." | Use diagrams when they clearly lower comprehension, review, or maintenance cost. |

## 12. Seven-Step Process to Build Diagrams From an Existing Feature

1. **Pick a concrete journey.** E.g. one successful `POST /quotes` request and one missing-SKU case.
2. **Identify entry and exit points.** What is in the request? What is in the response? Is any data forbidden from client control?
3. **Locate primary responsibilities.** Who validates, who prices, who supplies unit prices, who computes fees?
4. **Draw structure first.** Include only necessary components and meaningful arrow labels.
5. **Trace every important value.** `sku`, `quantity`, `unitPriceVnd`, `subtotalVnd`, `vip`, and `totalVnd`.
6. **Add sequence and error branches.** Which steps must finish before others? Are there network calls, timeouts, or side effects?
7. **Cross-check with code and tests.** Does every drawn path exist in implementation? Which assumptions remain unverified? State scope and update alongside changes.

You do not need all three diagram types for every feature. If the question is simply "who owns the shipping policy?", a simple structure diagram may suffice. If investigating "clients receive quotes with stale prices", data flow and price-table sources matter far more than a detailed class diagram.

## 13. Self-Check Exercises

**Question 1.** You need to know which modules depend directly on `JdbcPriceCatalog`. Which diagram should you start with?

*Hint:* A structure or dependency diagram. Clarify that arrow direction denotes **source-code dependency**, then cross-check imports and where implementations are instantiated/injected in code.

**Question 2.** Users are allowed to send `"unitPriceVnd"` in JSON, and the backend uses that field directly to compute totals. Which diagram spots the issue quickly?

*Hint:* A DFD labeling data sources; it reveals price data flowing from the untrusted client zone straight into calculations. Identify the authoritative server price source and check the boundary.

**Question 3.** `QuoteService` calls `PriceCatalog` per SKU. Looking only at the sequence diagram, can you conclude how many milliseconds slower the system is?

*Hint:* No. The diagram suggests call counts and a repeated I/O risk, but metrics/tracing or representative benchmarks are needed to measure performance.

**Question 4.** A diagram has an arrow from `QuoteService` to `PriceCatalog`. Does that prove the controller calls `QuoteService` before initializing the catalog?

*Hint:* No. Structural arrows do not describe object instantiation order or runtime flow. If that is the question, use a sequence/initialization diagram or inspect the composition root.

**Question 5.** An API pushes an event onto a queue, then immediately returns `200`. Can you draw an "email sent" step before the `200` response?

*Hint:* Only if the contract genuinely guarantees the email was sent before responding. If the queue only acknowledges receipt of the message, distinguish **accepted/enqueued** from **consumer processed**.

**Question 6.** A class diagram omits the missing-SKU error branch. Is the diagram necessarily wrong?

*Hint:* No. Class diagrams primarily show structure. Error branches can belong in sequence diagrams or API contracts. What matters is **stating diagram scope clearly**, without misleading readers into thinking every behavior is covered.

**Question 7.** After refactoring, `QuoteService` no longer calls JDBC and instead uses an external pricing API. Which diagrams should be reviewed?

*Hint:* Structure/dependency diagram changes the adapter and dependencies; DFD changes the price source; sequence diagram may need HTTP calls, timeouts, and failure branches. Verify against current code/tests.

**Question 8.** A team saves only PNG diagrams and loses the editable sources. What is the maintenance drawback?

*Hint:* Hard to review diffs, edit, regenerate, or search structure. When appropriate, store Mermaid sources or editable formats in the repository.

**Question 9.** A diagram shows `CustomerContext.vip` provided by the server. Does that prove clients cannot spoof VIP status?

*Hint:* No. Cross-check code constructing the context from security/pricing policies and test requests attempting to forge privileges. Drawings represent **design intent**, not security enforcement.

**Question 10.** When is a new diagram unnecessary?

*Hint:* When the question is already clearly answered by names, APIs, existing documentation, or a short snippet; adding a diagram only creates another artifact to keep updated without improving comprehension or decisions.

## Takeaways

**Structure diagrams** show components and dependency directions; **data flow diagrams** show sources, transformations, and consumption points; **sequence diagrams** show time-ordered interactions of a scenario. Each type has a specific purpose, so clearly state arrow meanings, boundaries, and unmodeled scope.

A good diagram helps readers locate where rules live, spot data crossing trust boundaries, and assess change impact. Yet it remains useful long-term only when **it matches real code, has tests or observations verifying key assumptions, and is updated alongside changes**. Using diagrams this way helps keep source code **reliable, understandable, and maintainable**.
