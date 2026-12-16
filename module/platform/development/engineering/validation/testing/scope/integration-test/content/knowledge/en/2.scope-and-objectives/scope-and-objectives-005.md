# Prioritizing Boundaries with Data Transformations or High Risk

> **Chapter:** Scope and Objectives  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Focus:** Learn how to design integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies. Practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable test suite in CI.

An ordering system may contain dozens of classes, yet not every link between classes carries the same level of risk. Calling a pure method to format a display name is usually far easier to verify than tracing a monetary amount from a JSON request through DTOs, domain models, JPA, PostgreSQL, Kafka events, and an external payment API. **Whenever data changes format, changes ownership, or crosses another system's contract, its original meaning can drift while every individual component still looks correct in isolation.**

Effective integration testing does not mean "booting the full Spring context for every test." The goal is to **prioritize boundaries where defects carry severe consequences, are hard to detect, or are likely to appear during change**, then pick the smallest test scope that is still real enough to catch those bugs. This lesson presents a practical method: map the data flow, identify transformation points, assess risk, decide which dependencies must be real, design cross-boundary assertions, and bring a stable test suite into CI.

## Learning Objectives

After this lesson, you will be able to:

1. Define an "integration boundary" in terms of **contracts and data ownership**, not merely packages/classes.
2. Spot data transformations that can lose information: JSON ↔ DTO, domain ↔ persistence, monetary amounts, timestamps/time zones, IDs, enums, schemas, and messages.
3. Distinguish business impact risk, likelihood of occurrence, detection difficulty, and blast radius.
4. Build a **boundary catalog** and score priorities transparently in a way that adapts to context.
5. Turn a risk into a **verifiable failure hypothesis** and an observable oracle.
6. Choose the appropriate test level: unit, component, integration with real database/broker, contract test, or end-to-end.
7. Use JUnit 5, Spring TestContext, PostgreSQL Testcontainers, HTTP test clients, and fixtures to verify critical transformations.
8. Design positive/negative/boundary scenarios for money, precision, Unicode, null, versioning, validation, transactions, and events.
9. Distinguish tests that prove a **real transformation path** from tests that merely verify self-configured mocks/stubs.
10. Manage execution cost, data isolation, stability, and feedback when a boundary changes in CI.
11. Build a high-risk test plan with an owner, scope, input data, oracle, and completion criteria.

## 1. What Is an Integration Boundary?

An **integration boundary** is where two components or systems collaborate across a contract that can diverge: data structure, behavior, time, transactions, errors, or security.

In a Spring Boot application, common boundaries include:

| Boundary | Contract to uphold | Typical failure symptoms |
|---|---|---|
| Client → HTTP API | Method/path, JSON schema, status, validation | New JSON field ignored; monetary amount rounded |
| HTTP payload → DTO | Types, nullability, date format, enums | `null` confused with missing field; unknown enum defaults silently |
| DTO → domain | Units, business rules, authorization | Negative prices accepted; client-supplied `tenantId` trusted |
| Domain → repository | Mapping, precision, identity, constraints | `BigDecimal` loses scale; Unicode strings truncated |
| Repository → database | Transactions, isolation, schema, indexes | Unique constraints/foreign keys behave differently from mocks |
| Domain → outbox event | Schema, canonical values, ordering | Event amount differs from committed row |
| Outbox → Kafka consumer | Serialization, headers, retries, idempotency | Consumer reads old version; redelivery creates duplicate transaction |
| Service → HTTP provider | Request mapping, timeouts, error semantics | Provider receives cents instead of major units |
| Auth context → business operation | Principal, tenant ownership, scope | Tenant A's request modifies Tenant B's data |
| Scheduler → data | Cutoff time, lease, deduplication | Deletes still-valid data; runs concurrently across replicas |

**Do not equate "two classes calling each other" with "two boundaries needing an integration test."** If two pure functions are already thoroughly unit-tested and involve no serialization, persistence, or concurrency, a new integration test may add little value. Conversely, a single mapping line `amount.multiply(100)` sitting between two monetary systems is a high-priority target because being off by one unit impacts real transactions.

### Three boundary types to distinguish

1. **Representation boundary:** data changes type/format while preserving the same meaning, e.g., decimal string → `BigDecimal` → `NUMERIC`.
2. **Behavior/ownership boundary:** control passes from API/service to DB, broker, cache, or provider with its own transactions, retries, and failures.
3. **Trust/security boundary:** untrusted input from clients/partners enters a protected domain; tenant, permissions, and validation must not be bypassed.

A single path may carry all three boundary types simultaneously. Intersections of multiple types are prime candidates to prioritize.

## 2. Running Example: Order Creation and Payment

Suppose a system exposes:

```http
POST /api/orders
Authorization: Bearer <token>
Idempotency-Key: order-2026-001
Content-Type: application/json

{
  "customerReference": "ĐƠN-001",
  "currency": "VND",
  "items": [
    {"sku": "SKU-A", "quantity": 2, "unitPrice": "125000.00"}
  ],
  "requestedAt": "2026-12-12T09:00:00+07:00"
}
```

The system resolves the tenant from the principal, validates items, computes total amount, inserts `orders`/`order_items` into PostgreSQL, writes an outbox event in the same transaction, and a worker dispatches a request to the payment provider. Another consumer receives the event to generate an invoice.

### Data path

```mermaid
flowchart LR
    A["Client JSON"] --> B["HTTP/Jackson DTO"]
    B --> C["Validation + Auth"]
    C --> D["Domain calculation"]
    D --> E["JPA/JDBC mapping"]
    E --> F[("PostgreSQL")]
    D --> G["Outbox event"]
    G --> F
    F --> H["Outbox publisher"]
    H --> I[("Kafka")]
    I --> J["Invoice consumer"]
    H --> K["External payment API"]
```

**Priority risks:** the API may parse successfully yet round money; the service may calculate accurately yet the DB stores the wrong scale; the DB commits the order without an outbox event; the event matches schema yet the consumer misinterprets the currency; the HTTP provider times out after charging. Testing `OrderService` with a mocked repository proves none of those cases.

### Scope limitations of the example

This is a hypothetical system for learning how to evaluate scope. It does not claim every system calls the payment provider from an outbox publisher; real architectures may use a dedicated consumer/workflow. What matters is naming **each transition and transaction owner** before choosing integration tests.

## 3. High-Risk Types of Data Transformations

### 3.1. Units and precision

Unit conversions are often riskier than field renames:

| Input | Output | Risk |
|---|---|---|
| `"12.34"` major currency units | `1234` minor units | Wrong multiplier/divisor; currencies have different scales |
| `"0.1"` JSON decimal | Java `double` | Binary floating-point error when summed repeatedly |
| `BigDecimal` | PostgreSQL `NUMERIC(p,s)` | Rounding, overflow, precision loss |
| Kilograms → grams | Integer/decimal | Off-by-1000 factor, overflow |
| Unix epoch seconds → milliseconds | `Instant` | Timestamp off by 1000x |
| Percentage `0.15` ↔ `15` | Tax/discount | Tax calculated in wrong unit |

For money, use `BigDecimal` or integer minor units per the currency contract; **never use `double` as the source of truth for money**. A multi-currency system must define explicit scale/rounding policies instead of blindly multiplying every currency by 100.

### 3.2. Data types and nullability

JSON distinguishes:

- **Missing field:** client omitted it, which may mean "leave unchanged" in PATCH.
- **`null`:** client explicitly sent null, which may mean "clear" or "invalid."
- **Empty string:** `""` is a value, not always equivalent to null.
- **Zero:** a meaningful number, not "not provided."
- **Empty array:** may mean "no items," distinct from a missing field.

Jackson, Bean Validation, default values, and JPA mappings can collapse distinct states into one value. Tests should pick representative inputs for each state according to the **endpoint contract**.

### 3.3. Dates, times, and time zones

`2026-12-12T09:00:00+07:00` and `2026-12-12T02:00:00Z` represent the same `Instant`. Converting to `LocalDateTime` and persisting without a zone can strip the meaning of that point in time. When the intent is an absolute instant, use `Instant`/`OffsetDateTime` and a `TIMESTAMPTZ` column. When the intent is a local "business date," store the explicit business zone/calendar policy.

### 3.4. Unicode, encoding, and normalization

Customer name `"Đặng"`, emoji, combining marks, and non-ASCII characters must survive JSON → Java `String` → DB → event without turning into `?`, getting truncated by byte length, or normalizing unexpectedly. Display length in grapheme clusters differs from UTF-16 `String.length()` or UTF-8 byte count. If a field limit is 100 characters, define **which standard counts characters** before writing tests.

### 3.5. Enums and schema evolution

`OrderStatus.PAID` might serialize as `"PAID"`, `"paid"`, or code `"P"`. Adding `"REFUND_PENDING"` can break older consumers. Testing a producer-consumer pair running the exact same version does not prove compatibility during skewed rollouts.

### 3.6. IDs and identity

`UUID`, auto-increment integers, external references, and idempotency keys carry distinct semantics. A client request ID must not substitute for a domain ID unless the contract allows it. Test uniqueness/lookup behavior and enforce tenant scoping in the DB.

## 4. "High Risk" Must Tie to Concrete Consequences

A boundary does not earn priority merely because its code looks "complex." Describe **what breaks, who is affected, and how the test detects it**.

Useful axes:

| Axis | Practical question | Example |
|---|---|---|
| Business impact | Will a bug cause monetary loss, data corruption, legal, or SLA impact? | Charging 100x the amount |
| Likelihood | Do mappings change often, is code new, are there multiple versions? | Partner changes JSON field |
| Detection difficulty | Will monitoring/validation catch it before it spreads? | DB silently rounds |
| Blast radius | One user or all tenants/batches? | Consumer writes wrong invoices in bulk |
| Recoverability | Can retries fix it or does it need refunds/manual cleanup? | Payment transaction cannot simply be undone |
| Technical boundary | Does it cross real DB/HTTP/broker/transaction/serialization? | Outbox row and event must stay consistent |

**Comparison example:** a wrong currency-amount mapping bug can be severe even if likelihood is uncertain; a UI label formatting bug carries less risk and can be covered by unit/UI tests. Do not assign the same priority just because both involve "transforming data."

## 5. Explainable Ranking Without Treating Scores as Absolute Truth

A pragmatic heuristic rates each factor 1–5:

- `I` = impact (consequence if wrong).
- `L` = likelihood (chance of defect from churn/newness).
- `D` = detection difficulty (hard to catch before production).
- `X` = exposure/blast radius (transactions/tenants affected).

You can compute:

```text
PriorityScore = I × L × D × X
Range: 1 .. 625 (each variable from 1 to 5)
```

Or use Critical/High/Medium/Low tiers. **The formula simply structures consistent discussion**, rather than acting as a statistically exact industry standard. Do not multiply numbers and treat two different risks as equal; for instance, a cross-tenant security bug may mandate testing even if historical data shows low likelihood.

### Suggested rubric

| Score | Impact | Likelihood | Detection difficulty | Exposure |
|---|---|---|---|---|
| 1 | Minor display defect | Long-stable, rarely changed | Caught by early validation | Rare edge case |
| 2 | Inconvenient, easy recovery | Limited changes | Clear logs/alerts | Small group |
| 3 | Key functionality broken | Mapping actively changing | Needs reconciliation | One subsystem |
| 4 | Data loss / high cost | Multiple versions/dependencies | Visible only in production flows | Multiple tenants |
| 5 | Severe data leak / financial / legal | Many drift-prone spots, newly rolled out | Silent, no early recovery | Entire system |

Score using evidence: past incidents, recent schema churn, external dependency exposure, observability, and recovery cost. Where data is lacking, mark "assumption to verify" rather than inventing false precision.

### Candidate catalog example

| Boundary | I | L | D | X | Suggested score | Priority |
|---|---|---|---|---|---|---|
| HTTP amount → BigDecimal → NUMERIC | 5 | 4 | 4 | 5 | 400 | Critical |
| Principal tenant → order ownership | 5 | 3 | 5 | 5 | 375 | Critical |
| DB order + outbox atomic commit | 5 | 3 | 4 | 5 | 300 | Critical |
| Partner status enum → domain status | 4 | 4 | 4 | 3 | 192 | High |
| Timestamp UTC → business date | 4 | 3 | 4 | 3 | 144 | High |
| Customer reference Unicode → DB/event | 3 | 3 | 3 | 3 | 81 | Medium |
| UI display label normalization | 1 | 2 | 1 | 2 | 4 | Low |

These are **illustrative numbers to teach how to discuss trade-offs**, not survey results or a universal ranking. Rank only after the team aligns on a rubric and uses real system facts.

### Mandatory overrides

Certain risks should be set to at least High/Critical regardless of total score: cross-tenant authorization, secret/PII exposure, payments, idempotency on external mutations, lossy migrations, retention-based deletion, and transaction integrity. Record the override reason in the test plan.

## 6. Six-Step Process for Choosing Which Boundaries to Test First

### Step 1 — Start from business behavior to the data path

Pick a critical behavior, e.g., "create an order with the exact amount and only once." Trace the data path from request to the final state observed by users/consumers. Label every **serialize/deserialize, validate, map, persist, publish, call external** step.

Do not start by counting service classes and writing one integration test per service; one high-value test may traverse several classes simply to prove one contract.

### Step 2 — Identify the source of truth for each value

| Field | Valid source | Rule |
|---|---|---|
| `tenantId` | Principal/auth context | Never trust `tenantId` in the JSON body |
| `amount` | Server-side price calculation or verified pricing contract | Never trust a client-calculated total |
| `currency` | Product/catalog policy | Validate supported ISO code/scale |
| `orderId` | Server | Unique key |
| `idempotencyKey` | Client key bound to tenant + request fingerprint | Do not treat two different payloads as the same operation |
| `createdAt` | Server/database time authority | Avoid taking arbitrary timestamps from clients |
| `externalChargeId` | Payment provider | Map explicitly, store for reconciliation |

If you do not know who the authority is, tests easily assert the wrong thing: e.g., comparing DB total to a client-sent total when the server is supposed to recalculate it.

### Step 3 — State a failure hypothesis

Template:

```text
If [transformation point] processes [boundary/invalid/new-version input]
then [specific defect] may occur,
causing [business consequence],
and will be detected by [observable oracle].
```

Example: "If Jackson parses `unitPrice` via `double` before converting to `BigDecimal`, the total may lose precision; the test sends a fractional decimal string, queries PostgreSQL `NUMERIC`, and checks exact equality using `compareTo`."

### Step 4 — Choose minimal real dependencies

Testing amount persistence requires real Jackson/validation/mapper/repository/DB. It **does not necessarily require real Kafka and a payment provider**. Testing outbox atomicity requires a real transaction manager and PostgreSQL, while disabling the publisher. Testing consumer schemas requires real serializers/deserializers and a broker/consumer or contract test, without necessarily booting the order API.

### Step 5 — Place the oracle on the far side of the boundary

To prove API → DB, **asserting HTTP 201 alone is not enough**. Read the committed DB state or use an independent read-back API. To prove DB → event, compare the committed row against the serialized/consumed payload. To prove authorization, assert another tenant's DB state is untouched—HTTP 403 alone can miss side effects.

### Step 6 — Weigh cost and optimize the suite

Add a test to CI when its bug-prevention value outweighs maintenance, runtime, and flakiness costs. Push low-risk conversion logic into unit/contract tests, keeping a lean set of cross-boundary integration tests on critical business invariants. Re-evaluate when code, schemas, providers, or incidents change.

## 7. Selecting Test Level by Question to Prove

| Question | Unit | Slice/component | Real integration | Contract/E2E |
|---|---|---|---|---|
| Is the Decimal tax calculation right? | **Best** | Unnecessary | Only if persistence is involved | Unnecessary |
| Does Jackson parse money strings accurately? | Serialization test | `@JsonTest` fits well | HTTP integration when validation/controller also matter | API contract if consumers exist |
| Does the controller handle validation/statuses properly? | Mocked controller | `@WebMvcTest` + `MockMvc` | `@SpringBootTest` for real wiring | Black-box HTTP when a gateway sits in front |
| Does JPA mapping keep precision and unique constraints? | Mocks insufficient | `@DataJpaTest` + real DB | PostgreSQL Testcontainers | No need for full E2E |
| Do domain row and outbox commit atomically? | Mocks insufficient | Transaction test | **Real PostgreSQL** | E2E is not first choice |
| Does the Kafka consumer understand old event versions? | Pure mapper | Serialization test | Real broker/listener | Consumer-driven contract |
| Does the partner HTTP request match schema/timeout? | Request builder test | Stub HTTP adapter | Real client + HTTP stub/network | Provider contract/sandbox as needed |
| End-to-end order from client to invoice? | Insufficient | Insufficient | Each boundary first | A few E2E smoke tests |

**Mocks are isolation tools, not proof across the mocked boundary.** `Mockito.verify(paymentClient).charge(...)` proves the service invoked an interface with expected arguments, yet does not prove real JSON/headers serialize properly, TLS/timeouts are configured, or the provider accepts the payload.

### "Real" relative to which boundary?

A test using `MockMvc` invoking controller + Spring Security + service + repository + PostgreSQL Testcontainers is an **in-process** integration test (the HTTP request is simulated at the Servlet layer with no real TCP socket). It can prove JSON binding, security filters, transactions, and DB if the corresponding beans run for real. However, it does not prove reverse proxies, TCP disconnects, or network timeouts. When a real HTTP socket path is needed, use `@SpringBootTest(webEnvironment = RANDOM_PORT)` and a real client.

A Spring Boot test booting **H2** can prove some wiring, yet does not prove PostgreSQL-specific JSONB, constraints, precision, SQL dialect, or transaction semantics. Choose PostgreSQL Testcontainers if database behavior is a source of risk.

## 8. Turning Risk into a Verifiable Test Specification

Proposed "test card" for a priority boundary:

```text
Boundary ID: BND-MONEY-01
Business invariant:
  Order total and persisted amount match canonical server calculation.
Input / edge:
  Two lines with decimal unit prices and quantities.
Failure hypothesis:
  JSON deserialization / currency conversion / JDBC mapping loses precision.
Real components:
  HTTP JSON binding, validation, service, JDBC, PostgreSQL Testcontainers.
Replaced dependencies:
  Payment provider (not exercised); Kafka publisher disabled.
Stimulus:
  POST /api/orders with currency and decimal inputs.
Oracle:
  HTTP contract + committed orders.total_amount and items in PostgreSQL.
Negative:
  Unsupported currency/invalid precision gives 4xx and no DB row.
Isolation:
  Tenant ID and request/idempotency key unique per test.
CI owner:
  Order platform team.
Residual risk:
  External payment minor-unit mapping and broker consumers tested separately.
```

This is a far more useful test spec than "write integration tests for OrderService," because reviewers immediately see **which bugs will be caught** and **which bugs remain uncovered**.

### Invariants and oracles must be independent

If a test calculates expected total by calling **the exact production `calculateTotal()` function** and asserting the API returns that value, a bug in that function makes both actual and expected wrong together. For small, critical scenarios, use independently calculated expected numbers, e.g., `2 × 125000.00 + 1 × 59999.50 = 309999.50`. For currencies that disallow fractional minor units, specify rounding and test against that policy.

### When a status code is not enough

HTTP 400 may still leave behind a row if the service persists before validating. HTTP 201 may return the right total while storing the wrong precision in the DB. HTTP 202 may exist before any event is produced. **The oracle must sit behind the risky boundary**, not merely on the request side.

## 9. Matrix of "Input → Transformation → Final State"

For API → DB → event paths, build a table before writing code:

| ID | Input | Bug to catch | Key oracle |
|---|---|---|---|
| `MONEY-01` | Valid decimal string price | Decimal parsed through `double` | Amount persisted accurately |
| `MONEY-02` | Policy rounding edge | Rounding differs from server | DB and event carry identical amount |
| `MONEY-03` | Currency with different scale | Hardcoded `×100` | External minor units accurate |
| `MONEY-04` | Large integer near limit | Overflow when multiplying by quantity | Safely rejected, no row written |
| `JSON-01` | Missing required field | Wrong default | 4xx, DB unchanged |
| `JSON-02` | Explicit `null` | Null loses "leave unchanged" meaning | PATCH semantics honored |
| `JSON-03` | Unknown enum | Mapper silently defaults | Error/compatibility policy followed |
| `DATA-01` | Accented Unicode / emoji | Encoding/truncation loss | Clean DB/event round-trip |
| `TIME-01` | `+07:00` offset | Wrong UTC conversion | Correct `Instant` persisted |
| `TIME-02` | Midnight/DST boundary | Wrong business date | Date respects `ZoneId` |
| `AUTH-01` | Tenant A accesses order B | Lookups omit auth ownership | 403/404; B unchanged |
| `TX-01` | Failure writing outbox | Order commits without event | Both roll back |
| `TX-02` | Outbox succeeds | Event payload inconsistent | Row + outbox share invariant |
| `MSG-01` | Consumer reads newer schema | Unknown field/version | Consumer policy honored |
| `RETRY-01` | Provider commits, response lost | Retry causes duplicate charge | Idempotency/reconciliation works |
| `RETENTION-01` | Record right on cutoff | Off-by-one `<`/`<=` | DB cleanup boundary accurate |

This matrix is **not** a checklist of tests that must all run on every PR; it is a risk map. Select a minimal subset covering Critical/High rows per prioritization decisions.

## 10. Engineering Choices: Placing Tests at the Right Layer

### Principle: "each test has one primary boundary focus"

An integration test may pass through several layers, yet should have one **primary objective**: checking amount persistence, outbox atomicity, security scoping, or consumer schema. That makes failures easy to diagnose.

Cramming everything into one E2E test means a failure could stem from Kafka lag, database migrations, provider timeouts, or Jackson mapping, making root cause hard to isolate.

### Layers of evidence

```mermaid
flowchart TD
    A["Pure conversion unit tests"] --> B["Serialization / validation tests"]
    B --> C["PostgreSQL / HTTP adapter integration"]
    C --> D["Kafka / outbox / transaction integration"]
    D --> E["A small number of end-to-end smoke tests"]
```

The diagram illustrates **expanding dependency scope**, not a requirement that every problem pass through all five layers. Sometimes one real PostgreSQL test delivers far more value than many UI E2E tests.

### When is a stub acceptable?

A stateful HTTP stub that records requests is great for testing **real HTTP client serialization, headers, retries, and error handling**. However, a stub cannot replace the real provider to prove the current provider supports a field or idempotency contract. Add provider sandbox/consumer-driven contracts when contract drift risk is high.

## 11. Sample Code: Domain Invariant Before Integration Verification

Suppose the system accepts prices as decimal strings, allows only non-negative prices, positive quantities, currency VND, and defines storage at scale 2 for this example. Because real-world VND payments typically use integers, this is a **precision teaching model**; when integrating with a provider, apply an explicit currency-specific minor-units policy rather than inferring scale from the API representation.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;

public record LineRequest(
    String sku,
    int quantity,
    String unitPrice
) {}

public record CreateOrderRequest(
    String customerReference,
    String currency,
    List<LineRequest> items
) {}

public final class OrderAmountPolicy {
    private OrderAmountPolicy() {}

    public static BigDecimal total(CreateOrderRequest request) {
        if (!"VND".equals(request.currency())) {
            throw new IllegalArgumentException("Unsupported currency");
        }
        if (request.items() == null || request.items().isEmpty()) {
            throw new IllegalArgumentException("At least one item");
        }

        BigDecimal sum = BigDecimal.ZERO;
        for (LineRequest line : request.items()) {
            if (line.quantity() <= 0) {
                throw new IllegalArgumentException(
                    "quantity must be positive");
            }
            BigDecimal unitPrice = new BigDecimal(line.unitPrice());
            if (unitPrice.signum() < 0) {
                throw new IllegalArgumentException(
                    "unit price must be nonnegative");
            }
            // Reject significant fractional digits beyond scale 2.
            unitPrice = unitPrice.setScale(
                2, RoundingMode.UNNECESSARY);
            sum = sum.add(unitPrice.multiply(
                BigDecimal.valueOf(line.quantity())));
        }
        return sum.setScale(2, RoundingMode.UNNECESSARY);
    }
}
```

**Why unit test here?** `BigDecimal` logic is completely pure, so unit tests can quickly hammer large values, scale, rounding, and overflow. Yet this unit test **does not prove** Jackson maps `unitPrice` accurately, JDBC stores `NUMERIC(18,2)` cleanly, or event payloads match—those are top-priority boundaries for integration tests.

The `public record` and `public class` declarations sit in one code block for readability; in real Java projects, put each public top-level type in its own `.java` file matching its name. Also add checks for `null` requests, required fields, and formatting at the HTTP validation layer; the policy example only illustrates the core amount rule.

### Watch out for validation exceptions

`new BigDecimal("abc")` throws `NumberFormatException`; `setScale(..., UNNECESSARY)` can throw `ArithmeticException`. The controller must map these client errors consistently to 4xx responses without leaking stack traces or returning 500. Test real controller validation/error handling too. An alternative is a typed `BigDecimal` DTO with Bean Validation, though Jackson parsing and scale policy still need testing.

## 12. Database Schema: Preserving Invariants After Transformation

Rather than letting integration tests guess the schema, define a minimal model with domain-reflecting constraints:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    customer_reference TEXT NOT NULL,
    currency VARCHAR(3) NOT NULL,
    total_amount NUMERIC(18,2) NOT NULL
        CHECK (total_amount >= 0),
    requested_at TIMESTAMPTZ(6) NOT NULL,
    created_at TIMESTAMPTZ(6) NOT NULL,
    UNIQUE (tenant_id, customer_reference)
);

CREATE TABLE order_lines (
    order_id UUID NOT NULL REFERENCES orders(id),
    line_no INTEGER NOT NULL,
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(18,2) NOT NULL
        CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL REFERENCES orders(id),
    event_type TEXT NOT NULL,
    schema_version INTEGER NOT NULL,
    payload JSONB NOT NULL,
    published_at TIMESTAMPTZ(6)
);
```

**Meaning of these constraints:**

- `NUMERIC(18,2)` has finite precision/scale. PostgreSQL can round on assignment to the column; tests must inspect what was actually persisted, not just the Java `BigDecimal` prior to insert.
- `UNIQUE (tenant_id, customer_reference)` blocks duplicate references within the same tenant while allowing the same reference across different tenants. This is not necessarily a full idempotency strategy; request fingerprinting and retry semantics require dedicated design.
- `FK` ensures order lines and outbox events reference an existing order.
- `JSONB` enables querying event payloads; valid JSONB alone does not guarantee consumer schema compatibility.
- `TIMESTAMPTZ` preserves the absolute instant, not the original time zone name.

**Important:** the schema above is example data, not a recommendation for tests to alter schemas arbitrarily on every run. In real projects, migrations (Flyway/Liquibase) must create a schema consistent with production; Testcontainers only supplies PostgreSQL and its lifecycle. Using H2 instead of PostgreSQL can alter precision/JSONB/constraint behavior.

## 13. Application Service: Single Transaction for Order and Outbox

A short JDBC implementation illustrating the transformation path:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {
    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;
    private final Clock clock;

    public OrderApplicationService(
            JdbcTemplate jdbc, ObjectMapper mapper, Clock clock) {
        this.jdbc = jdbc;
        this.mapper = mapper;
        this.clock = clock;
    }

    @Transactional
    public UUID create(
            String tenantId,
            CreateOrderRequest request) {
        UUID id = UUID.randomUUID();
        Instant createdAt = clock.instant();
        BigDecimal total = OrderAmountPolicy.total(request);

        jdbc.update("""
            INSERT INTO orders
              (id, tenant_id, customer_reference, currency,
               total_amount, requested_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            id, tenantId, request.customerReference(),
            request.currency(), total,
            OffsetDateTime.ofInstant(createdAt, ZoneOffset.UTC),
            OffsetDateTime.ofInstant(createdAt, ZoneOffset.UTC));

        int position = 0;
        for (LineRequest line : request.items()) {
            jdbc.update("""
                INSERT INTO order_lines
                  (order_id, line_no, sku, quantity, unit_price)
                VALUES (?, ?, ?, ?, ?)
                """,
                id, position++, line.sku(), line.quantity(),
                new BigDecimal(line.unitPrice()));
        }

        Map<String, Object> event = new LinkedHashMap<>();
        event.put("orderId", id.toString());
        event.put("tenantId", tenantId);
        event.put("currency", request.currency());
        event.put("amount", total.toPlainString());

        try {
            jdbc.update("""
                INSERT INTO outbox_events
                  (event_id, aggregate_id, event_type,
                   schema_version, payload)
                VALUES (?, ?, ?, ?, CAST(? AS jsonb))
                """,
                UUID.randomUUID(), id, "OrderCreated", 1,
                mapper.writeValueAsString(event));
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException(
                "Cannot serialize OrderCreated", ex);
        }
        return id;
    }
}
```

**Intentional limitations of this example:**

- `requested_at` uses server time here to illustrate persistence. If the contract requires accepting client `requestedAt`, parse it into `Instant`, validate clock skew/trust, and test offset mapping separately. Never blindly trust client-supplied timestamps.
- Unit prices are parsed again on insert, though `total` already validated the lines. In production, convert the request into a **validated canonical domain object once** to avoid divergent parsing/mapping between total and line items.
- Catalog pricing, inventory checks, idempotency, and permissions are omitted. Those parts receive separate tests according to risk.
- `@Transactional` only works when invoked through a **Spring-managed proxy** (or compatible transaction management). Self-invocation inside the class may bypass transaction advice.
- The outbox publisher runs post-commit in a separate pipeline; do not call network providers inside the DB transaction just to "ensure atomicity," because database transactions do not automatically span HTTP/Kafka.

### What does this transaction guarantee?

If the outbox `INSERT` fails and the exception is not swallowed, a standard JDBC transaction rolls back order, lines, and outbox—**provided** all use the same transaction manager/DataSource. Once data commits, the publisher can run later. "DB and outbox in the same transaction" does not guarantee the Kafka consumer processes once; idempotency, retries, and consumer processing tests are still required.

### Mapping a controller for an HTTP entry point

```java
import java.net.URI;
import java.security.Principal;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final OrderApplicationService service;

    public OrderController(OrderApplicationService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<Map<String, String>> create(
            @RequestBody CreateOrderRequest request,
            Principal principal) {
        // In a real app, resolve tenant from a trusted security
        // context rather than treating username directly as tenant ID.
        String tenantId = principal.getName();
        UUID id = service.create(tenantId, request);
        return ResponseEntity
            .created(URI.create("/api/orders/" + id))
            .body(Map.of("orderId", id.toString()));
    }
}
```

**The controller example illustrates an entry point only**, not a production security implementation: a principal name is not automatically a tenant ID. If a user belongs to multiple tenants, resolve tenant membership/claims/authorization per your security model and test against cross-tenant access.

## 14. JUnit + Spring TestContext + PostgreSQL Testcontainers

This is the core scenario for **JSON → DTO → service → JDBC → DB + outbox**. Use `MockMvc` to execute requests inside the Spring MVC context and PostgreSQL Testcontainers as the real database.

### Deterministic time configuration

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
class DeterministicTimeConfig {
    @Bean
    @Primary
    Clock testClock() {
        return Clock.fixed(
            Instant.parse("2026-12-12T02:00:00Z"),
            ZoneOffset.UTC);
    }
}
```

A fixed time fixture makes asserting `created_at` reliable and avoids calling `Instant.now()` in both production and expected values, which couples tests to machine speed. Use an explicit clock whenever business timestamps are part of the risk.

### Test case verifying committed monetary amounts

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
@Import(DeterministicTimeConfig.class)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderConversionPostgresIT {
    @Container
    static final PostgreSQLContainer<?> pg =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("order_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry props) {
        props.add("spring.datasource.url", pg::getJdbcUrl);
        props.add("spring.datasource.username", pg::getUsername);
        props.add("spring.datasource.password", pg::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;

    @Test
    void jsonMoneyMustSurviveIntoCommittedDbAndOutbox()
            throws Exception {
        String ref = "ORDER-TEST-" + UUID.randomUUID();
        String body = """
            {
              "customerReference": "%s",
              "currency": "VND",
              "items": [
                {"sku":"SKU-A","quantity":2,"unitPrice":"125000.00"},
                {"sku":"SKU-B","quantity":1,"unitPrice":"59999.50"}
              ]
            }
            """.formatted(ref);

        String response = mvc.perform(post("/api/orders")
                .with(user("tenant-a"))
                .with(csrf())
                .contentType("application/json")
                .content(body))
            .andExpect(status().isCreated())
            .andReturn().getResponse().getContentAsString();

        UUID orderId = UUID.fromString(
            mapper.readTree(response).get("orderId").asText());

        BigDecimal total = jdbc.queryForObject("""
            SELECT total_amount FROM orders
             WHERE id = ? AND tenant_id = ?
            """, BigDecimal.class, orderId, "tenant-a");
        assertThat(total.compareTo(
            new BigDecimal("309999.50"))).isZero();

        BigDecimal sumOfPersistedLines = jdbc.queryForObject("""
            SELECT SUM(quantity * unit_price) FROM order_lines
             WHERE order_id = ?
            """, BigDecimal.class, orderId);
        assertThat(sumOfPersistedLines.compareTo(total)).isZero();

        OffsetDateTime createdAt = jdbc.queryForObject("""
            SELECT created_at FROM orders WHERE id = ?
            """, OffsetDateTime.class, orderId);
        assertThat(createdAt.toInstant()).isEqualTo(
            Instant.parse("2026-12-12T02:00:00Z"));

        String rawPayload = jdbc.queryForObject("""
            SELECT payload::text FROM outbox_events
             WHERE aggregate_id = ? AND event_type = ?
            """, String.class, orderId, "OrderCreated");
        JsonNode event = mapper.readTree(rawPayload);
        assertThat(event.get("amount").asText())
            .isEqualTo("309999.50");
        assertThat(event.get("currency").asText())
            .isEqualTo("VND");
        assertThat(event.get("tenantId").asText())
            .isEqualTo("tenant-a");
    }
}
```

### Requirements to run the example

This is a **teaching code skeleton, not compiled/run in a repository**. To actually run it, you need:

1. Java 17+, JUnit Jupiter, Spring Boot Web/Security/Test, Spring Security Test, Spring JDBC/transaction, Jackson, PostgreSQL JDBC, Testcontainers PostgreSQL/JUnit, and AssertJ.
2. Application configuration with component scan for controller/service, a `Clock` bean, transaction manager, datasource, and the SQL migrations from Section 12.
3. A test security policy accepting `spring-security-test` mock users and appropriate CSRF. If the security filter chain requires JWT/resource-server validation, supply real token fixtures/test-auth config; using `user("tenant-a")` alone does not prove real JWT verification.
4. The publisher/outbox worker disabled or isolated during the mapping test so it does not consume/delete the event before assertions run. If schema migrations only run under another profile, Testcontainers will not create tables automatically.
5. Distinct `customerReference`/idempotency keys per test when running in parallel (e.g., UUID-suffixed), and cleanup by order ID/tenant once related workers have stopped.

### Why are these assertions valuable?

`assert status 201` checks the entry point, yet is not enough. `SELECT total_amount` verifies **real JDBC mapping + PostgreSQL numeric persistence**, while the JSONB outbox verifies **the same canonical value** was written in the transaction. It catches bugs that tests verifying only calls to a mocked repository never see.

### What does it not prove?

- Does not traverse a real TCP socket/proxy because it uses `MockMvc`.
- Does not prove the Kafka broker received the event or consumers process it properly.
- Does not prove the payment provider receives accurate minor units.
- Does not test complex tenant authorization or idempotency retries.
- Does not test rollback when outbox insert fails.

**Naming the exact scope** keeps this test valuable without overstating its coverage.

## 15. Testing Invalid Data: Do Not Assert Only 4xx

A request containing price `"10.999"` has more than two fractional digits under our illustrative policy. Even though the client sees HTTP 400, the test must also prove **no order/outbox row was committed**.

### Controller error mapping

If the business policy throws `IllegalArgumentException`/`ArithmeticException`, turning them into 4xx responses requires an explicit error-mapping contract. Minimal example:

```java
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class InvalidOrderAdvice {
    @ExceptionHandler({
        IllegalArgumentException.class,
        ArithmeticException.class
    })
    ResponseEntity<Map<String, String>> invalidInput(Exception ex) {
        return ResponseEntity.status(HttpStatus.BAD_REQUEST)
            .body(Map.of("code", "INVALID_ORDER"));
    }
}
```

This only **illustrates error mapping for the lesson**. In production, define typed domain validation exceptions rather than catching every `ArithmeticException` across the application: an internal arithmetic bug could throw that too and should not be masked as a "client error."

### Negative path with a database oracle

```java
@Test
void invalidAmountDoesNotPersistOrderOrOutbox()
        throws Exception {
    String ref = "BAD-AMOUNT-" + UUID.randomUUID();
    String body = """
        {
          "customerReference": "%s",
          "currency": "VND",
          "items": [
            {"sku":"SKU-X","quantity":1,"unitPrice":"10.999"}
          ]
        }
        """.formatted(ref);

    mvc.perform(post("/api/orders")
            .with(user("tenant-a"))
            .with(csrf())
            .contentType("application/json")
            .content(body))
        .andExpect(status().isBadRequest());

    Integer count = jdbc.queryForObject("""
        SELECT count(*) FROM orders
         WHERE tenant_id = ? AND customer_reference = ?
        """, Integer.class, "tenant-a", ref);
    assertThat(count).isZero();
}
```

In this example, the total is validated **before** inserting. Pairing negative tests with happy paths catches regressions where refactoring moves validation after DB writes or an error handler accidentally returns success.

### Priority groups of negative/boundary cases

- Empty/`null` `items`, zero/negative quantity.
- Unparseable `unitPrice`, negative, excess precision, or exponent disallowed by policy.
- Unsupported or missing `currency`.
- Overly long `customerReference`, special/Unicode characters.
- Wrong JSON types (array instead of string, number instead of object).
- Payloads with unsupported fields when Jackson is configured to ignore unknown fields: the team must decide whether to reject or tolerate.
- Duplicate business reference within the same tenant.

You do not need to turn every input into a full-context integration test. Use parameterized unit/validation tests for broad value combinations; keep representative integration tests at risky DB/serialization seams.

## 16. Transaction Rollback Is a Separate Boundary

Happy-path tests prove rows and outbox entries are written, yet do not prove "if outbox write fails, the order rolls back." That is an **atomicity risk**, distinct from decimal-mapping risk.

### Fault injection via a PostgreSQL trigger in a dedicated test schema

To force the outbox insert to fail **after order/lines have been inserted**, you can use a trigger existing solely in PostgreSQL Testcontainers for the fault scenario:

```sql
CREATE FUNCTION it_reject_outbox()
RETURNS TRIGGER
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Injected outbox write failure';
END;
$$;

CREATE TRIGGER it_reject_outbox_insert
BEFORE INSERT ON outbox_events
FOR EACH ROW
EXECUTE FUNCTION it_reject_outbox();
```

Execute an order-creation request with a unique reference and let the exception propagate out of the `@Transactional` service. Then, in a fresh JDBC transaction, check:

```sql
SELECT count(*) FROM orders
 WHERE tenant_id = 'tenant-a'
   AND customer_reference = 'INJECTED-FAILURE-UNIQUE';
-- Expected: 0

SELECT count(*) FROM outbox_events
 WHERE event_type = 'OrderCreated'
   AND payload->>'customerReference' = 'INJECTED-FAILURE-UNIQUE';
-- Use this event check only if the payload schema contains this field.
```

In the sample service in Section 13, the payload **does not contain** `customerReference`; therefore, the outbox oracle must rely on the `aggregate_id` captured in a test hook or check new outbox row counts within the test scope, **rather than copying a query on a nonexistent field**. Checking that no order row exists by reference still suffices to prove rollback of the order insert when the trigger fails the transaction.

**Implementation note:** Create the trigger only in a **dedicated test class/schema** not running concurrently with other tests. Drop the trigger/function in `finally` or destroy the container after the scenario. Altering the schema to inject a fault **does not prove production migrations are valid**; it proves application rollback when the DB raises an error at the outbox boundary.

### Failure sequence

```mermaid
sequenceDiagram
    participant C as JUnit/MockMvc
    participant S as Spring Service TX
    participant D as PostgreSQL
    C->>S: POST create order
    S->>D: INSERT orders
    S->>D: INSERT order_lines
    S->>D: INSERT outbox_events
    D-->>S: Trigger raises SQL exception
    S->>D: ROLLBACK transaction
    S-->>C: Error propagated/mapped
    C->>D: SELECT orders by test ref
    D-->>C: 0 committed rows
```

Here, **committed DB state** is the oracle, not merely an exception or HTTP 500. If the service catches the outbox error and still returns success, the order may commit while the event is lost: the test will catch that.

### Two transaction conditions to verify

1. `@Transactional` must apply through a Spring proxy on the right transaction manager, and all JDBC writes must participate in the same connection/transaction.
2. Spring rolls back by default on `RuntimeException`/`Error`; checked exceptions can have different rollback rules. Never swallow an exception and expect automatic rollback. Check `rollbackFor` policy or explicit rollback-only marking.

## 17. JSON Enums and Schema Evolution: Prioritize Compatibility

Once a domain enum is exposed over HTTP/Kafka, its serialized value becomes a public contract:

```json
{
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "orderId": "00000000-0000-0000-0000-000000000123",
  "status": "AWAITING_PAYMENT",
  "currency": "VND",
  "amount": "309999.50"
}
```

Questions worth testing:

- Can consumer v1 read v2 when an optional field is added?
- Does a producer changing `"AWAITING_PAYMENT"` to `"PENDING"` break old consumers?
- Upon receiving an unknown enum, should the consumer reject/retry/dead-letter or map to `UNKNOWN`?
- Does changing `amount` from a JSON string to a JSON number preserve precision and contract?
- Are **missing** fields distinguished from explicit nulls in PATCH/events?

### A single test is not enough

If producer v2 and consumer v2 share the same DTO/shared library, testing a single-version round-trip can create **false compatibility**: both sides break in lockstep in the new version. Keep **consumer contract fixtures** from older versions; run the active version's serializer/parser against those fixtures. With Kafka, pair this with schema registry compatibility checks or consumer-driven contracts if your stack uses them.

### When to use a real broker?

Pure serializer tests do not need Kafka. However, when bugs involve headers, content-type, partition keys, consumer retries, acks, rebalances, or exactly-once-like processing, you need real Kafka/Testcontainers with real listener/container infrastructure. Even when a broker test passes, external consumers running another version still need contract/rollout compatibility evidence.

## 18. Time and Unicode: Successful Conversion Does Not Guarantee Preserved Meaning

### Offset time mapping

```java
import java.time.Instant;
import java.time.OffsetDateTime;

OffsetDateTime requested =
    OffsetDateTime.parse("2026-12-12T09:00:00+07:00");
Instant canonical = requested.toInstant();

assert canonical.equals(
    Instant.parse("2026-12-12T02:00:00Z"));
```

If an HTTP DTO accepts `OffsetDateTime` and the service stores `TIMESTAMPTZ`, an integration test should send an input string with an offset and query PostgreSQL from a separate connection to assert the instant. **Do not compare the client's `requestedAt` field against the server's `createdAt`** when the two fields have different meanings.

### Unicode round-trip

A focal test:

```text
Input customerReference: "ĐẶT-HÀNG-🌿-001"
HTTP JSON encoding: UTF-8
Java representation: String
PostgreSQL column: TEXT
Outbox JSONB field: customerReference
Expected:
  All components preserve the agreed Unicode value.
```

If the application intentionally normalizes NFC or trims whitespace, the oracle must check the **canonical value** per contract rather than demanding raw code-unit identity. Without a normalization policy, silent transformations can corrupt references/idempotency keys. Also remember `String.length()` counts UTF-16 code units, not user-perceived characters.

### Bad data and hard-to-observe bugs

Some errors like unencodable characters, schema length overflows, or invalid timestamps throw exceptions before reaching the DB; others like losing a fractional digit of precision can **silently succeed**. Prefer negative tests for failures that should fail loudly and **round-trip tests** for defects that fail silently.

## 19. Tenant/Authorization: Trust Boundaries Must Be Tested by Consequences

Suppose a client sends `tenantId` in JSON or the URL. If the service trusts that value and ignores the principal, a valid user in tenant A can read/modify tenant B's order.

Focal test:

```text
Given:
  Tenant A owns user alice.
  Tenant B owns order O_B.
When:
  alice requests GET /api/orders/O_B or POST mutation to O_B.
Then:
  API denies/hides resource per contract (403/404).
  DB row O_B remains unchanged.
  No outbox side-effect for O_B is written.
  No external call is dispatched for O_B.
```

Verifying only that `SecurityContextHolder.getContext()` holds a principal is insufficient. You must test the path authorization → repository query/update where **the tenant condition is actually applied**.

### Anti-IDOR queries

```sql
SELECT id, total_amount, status
  FROM orders
 WHERE id = :order_id
   AND tenant_id = :principal_tenant_id;
```

When performing updates:

```sql
UPDATE orders
   SET status = :next_status
 WHERE id = :order_id
   AND tenant_id = :principal_tenant_id
   AND status = :expected_status;
```

Tests verify affected row counts and post-call DB state. In systems with multiple users within a tenant, also test user/role/resource-level permissions; tenant filtering is only one layer of defense.

**Priority level:** Cross-tenant authorization should generally be treated as a mandatory risk even if a scoring model rates likelihood low, because exposing or mutating another tenant's data carries severe consequences.

## 20. Payment Provider: Differences Between Internal Decimals and External Minor Units

The conversion boundary to a payment provider is prone to critical bugs: internal APIs use decimal major units while providers expect integer minor units. A blanket "multiply by 100" policy is **incorrect for all currencies**.

Example of a general converter illustrating why currency scale matters:

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.util.Currency;

public final class MinorUnitConverter {
    private MinorUnitConverter() {}

    public static BigInteger toMinorUnits(
            String currencyCode, BigDecimal amount) {
        Currency currency = Currency.getInstance(currencyCode);
        int scale = currency.getDefaultFractionDigits();
        if (scale < 0 || amount.signum() < 0) {
            throw new IllegalArgumentException(
                "Currency or amount not supported");
        }
        return amount.movePointRight(scale).toBigIntegerExact();
    }
}
```

### Meaningful assertions

```java
assertThat(MinorUnitConverter.toMinorUnits(
    "USD", new BigDecimal("12.34")))
    .isEqualTo(new BigInteger("1234"));

assertThat(MinorUnitConverter.toMinorUnits(
    "JPY", new BigDecimal("1234")))
    .isEqualTo(new BigInteger("1234"));

assertThatThrownBy(() -> MinorUnitConverter.toMinorUnits(
    "VND", new BigDecimal("309999.50")))
    .isInstanceOf(ArithmeticException.class);
```

Java's `Currency.getDefaultFractionDigits()` relies on the runtime's ISO currency metadata, yet **providers may use their own conventions** or define custom amount units. Therefore, provider tests must take scale from **the active version of the provider's contract**, rather than assuming the Java runtime and provider share rules. For VND, fractional internal amounts require an approved business rounding/validation policy before settlement; never silently truncate.

### Two distinct risks

1. **Transformation correctness:** does the adapter send amounts in the right unit/currency/headers? Test the real HTTP client against an HTTP stub/stateful fake and inspect the raw outbound request.
2. **Provider side effect/outcome:** the provider processed a POST yet the response timed out; does a retry create a duplicate charge? You need an idempotency key, provider lookup/reconciliation, and tests against a stateful provider stub/sandbox where possible.

Testing the pure converter alone does not prove outbound HTTP sends valid JSON. Testing HTTP 200 from a stub alone does not prove the live provider handles the currency the same way as the stub.

## 21. HTTP Contract Tests: Watch Both Request Bytes and Error Semantics

A boundary to an external service spans:

| Aspect | What tests must verify |
|---|---|
| URL/method | `POST /captures`, accurate versioned path/query |
| Request serialization | JSON field names, decimal/int units, Unicode, date format |
| Headers | Auth, idempotency, correlation ID, content type |
| Status mapping | 2xx, 400/422, 401/403, 409, 429, 5xx |
| Timeouts | Connection/read/overall timeouts, pool acquisition |
| Retries | Retry only when safe or backed by an idempotency contract |
| Response deserialization | Nullable fields, unknown enums, provider ID |
| Side effects | Payment may already have committed even if client lost the response |

### A stateful stub is far more valuable than a stub that always returns 200

```text
Given:
  Provider state has no charge for key K.
When:
  App sends POST capture with Idempotency-Key K.
  Provider records the charge, then intentionally drops response.
Then:
  Client sees timeout/network error.
  App marks outcome UNKNOWN/PENDING_RECONCILIATION.
  Retry/lookup with the same K does not create a second charge.
  Final business state is derived from provider lookup/reconciliation,
  not from assumption that timeout means no charge.
```

A test fake using WireMock or the JDK HTTP server can simulate "the provider recorded the effect in its fake store and then dropped the response." That proves **how the app uses idempotency and handles uncertain outcomes**, not that the real provider guarantees exactly-once execution. If a provider sandbox supports it, add a separate contract smoke/test.

### HTTP boundaries must stay separate from retry policy

If an HTTP adapter automatically retries every `IOException` on a POST lacking an idempotency key, a single network glitch can trigger two charges. During review, treat this as a high-priority risk even if it is only a few lines of code. Classify retries by method/operation semantics, not by exception class alone.

## 22. Outbox/Kafka: Data Must Remain Consistent Even Under Redelivery

After the order row and outbox event commit together, the publisher can send the event to Kafka. A consumer may reprocess the event due to retries, rebalances, or crashes. Asserting "the topic has one record" is not enough for double-processing risk.

### Two layers of assertions

- **Producer side:** after commit, the outbox row has the aggregate ID and tenant/currency/amount matching the canonical model; on pre-commit failure, both order and outbox roll back.
- **Consumer side:** upon receiving the same event ID twice, the business effect occurs once via idempotency/inbox/unique constraint; new fields/unknown schemas are handled per contract.

### Consumer deduplication model

```sql
CREATE TABLE consumed_events (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ(6) NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

One pattern writes `consumed_events` and the business effect in **the same database transaction**; duplicate event IDs trigger a conflict or are detected prior to the side effect. Implementation requires real atomicity, isolation, and conflict handling. A `HashSet<UUID>` inside one JVM is insufficient across multiple consumer instances/restarts.

### Test priority split

| Test | Real dependencies required | Goal |
|---|---|---|
| Outbox persistence IT | PostgreSQL + transaction manager | Event row commits with order |
| Event serialization contract | Serializer/schema artifacts | Version compatibility |
| Kafka listener IT | Broker/Testcontainers + consumer container | Deserialization, headers, ack/retry |
| Consumer dedup IT | PostgreSQL + listener | Duplicate delivery causes no duplicate effect |
| E2E smoke | API → broker → consumer | One end-to-end happy flow |

Do not turn every outbox test into an E2E Kafka test; that increases cost and flakiness without proportionally improving diagnostics.

## 23. Migration/Schema Drift: The Boundary Between Two Deployed Versions

Schema changes are among the highest-risk boundaries yet rarely appear on service diagrams:

```text
Application v1  ↔  Database schema v2  ↔  Application v2
Producer event v2  →  Consumer event v1
```

During rolling deployments, producers/consumers or applications/schemas may run **different versions** temporarily. Tests executed solely with the latest version on both sides do not prove safe rollout.

### Testing strategy for schema changes

1. **Expand:** add nullable columns or defaults/backfills compatible with the older app.
2. **Migrate:** backfill data, using controlled dual reads/writes when necessary.
3. **Contract:** drop old fields/columns only after old readers/writers have stopped.

Integration tests should check:

- Migrations apply on PostgreSQL containing representative pre-migration data.
- The active app version reads/writes cleanly post-migration.
- Legacy/null/backfilled values map accurately without silently turning into zero.
- New constraints/indexes do not break existing data.
- New event payloads are still handled cleanly by supported consumer versions.

**Do not hand-edit production schemas inside JUnit to simulate migrations.** Run real migration artifacts on a test database seeded with old-version data. When you cannot run app v1/v2 together in the same PR, at least use contract fixtures and a dedicated CI migration check.

## 24. Under CI Time Budgets: Prioritize by Value Over Test Count

A suite of 300 full-context integration tests is not inherently better than 30 well-scoped boundary tests. Runtime and cost dictate whether developers run tests regularly or disable them when flaky.

### Heuristic: "remaining risk per test minute"

After locking in mandatory Critical tests, compare candidate tests by:

```text
ExpectedValue ~ risk reduced × evidence strength × change relevance
Efficiency ~ ExpectedValue / (runtime + maintenance + flakiness cost)
```

This is a qualitative formula; do not pretend to have exact probabilities without incident data. For example, an 8-second PostgreSQL outbox rollback test can be far more valuable than a 3-minute E2E UI payment test because it directly proves the atomicity invariant and fails diagnosably.

### One way to tier the suite

| CI tier | Characteristics | Examples |
|---|---|---|
| Fast pull request | Unit, serialization, schema contracts, a few stable Critical ITs | Money precision, tenant policy, PostgreSQL outbox |
| Merge/main | Broader integration with DB/Kafka/HTTP stubs | Consumer dedup, retry/error mapping |
| Nightly/release | Multi-version, load, provider sandbox, multi-process | Clock skew, provider contracts, migration rollout |
| Pre-production smoke | A few full E2E checks | Order creation → invoice/payment status |

Whenever a Critical risk runs only nightly, document why it cannot run on PRs and note the pre-merge detection gap. If CI cost grows too large, split tests smaller or fix fixtures/lifecycles rather than silently dropping vital tests.

### Avoid coverage theater

Increasing test method counts, code coverage percentages, or `@SpringBootTest` counts does not guarantee risk reduction. A test that mocks every repository, broker, and HTTP client may achieve high line coverage while **verifying zero critical integration contracts**.

**More useful metrics:** number of Critical boundaries backed by real tests, number of failure modes with observable oracles, CI stability, regression detection time, and maintenance cost.

## 25. Isolating Data So High-Risk Tests Stay Stable

When PostgreSQL, Kafka, or HTTP stubs are shared across tests, flaky errors can obscure real mapping defects. Tests must own the resources they allocate and clean them up in order.

### Ownership-based fixture design

| Resource | Isolation method | When to clean up |
|---|---|---|
| Order/tenant DB rows | UUID/test tenant or dedicated schema | After related workers reach terminal state |
| Outbox rows | Per-test event/aggregate ID | After publisher is no longer processing |
| Kafka records | Unique keys/group/topic as appropriate | After consumer assertions/cleanup |
| HTTP stubs | Dedicated stub server/expectations per test/class | After requests have finished |
| External provider fake | State store keyed by idempotency key | After scenario |
| Clock/scheduler | Dedicated fixed/mutable clock | Reset before test; stop scheduler after |
| Testcontainers | Lifecycle aligned with test context | Never reuse a datasource pointing to a stopped container |

### Spring TestContext transaction nuance

`@Transactional` on a JUnit method starts a test-managed transaction on the test thread. With `@SpringBootTest(RANDOM_PORT)`, the HTTP server executes on a different thread/transaction: rolling back on the JUnit thread **does not erase** writes committed by the HTTP request. Use distinct tenant/order IDs and ownership-based cleanup. Even with `MockMvc`, never treat test transaction rollback as proof that the service's real commit behavior was verified.

### Avoid two Testcontainers pitfalls

1. **Spring context cache + container lifecycle:** a cached context holding a `DataSource` pointing to a stopped container causes confusing connection errors in subsequent tests. Use an aligned lifecycle, `@DirtiesContext` when needed, or keep shared containers alive via explicit lifecycle management.
2. **Hard-coded ports:** Testcontainers exposes dynamic host ports; use `@DynamicPropertySource`/`@ServiceConnection` when supported rather than hard-coding `localhost:5432`.

### Never rely on sleep as the sole condition

If a test waits for a Kafka consumer or outbox publisher, use Awaitility/polling with a finite timeout keyed by event ID; never do `Thread.sleep(500)` and assume the message was processed. For transaction-fault tests, place a latch/test hook right before commit to trigger deterministic failure.

## 26. Reviewable Risk Register and Prioritization Decisions

After risk assessment, a test plan table should capture:

| Field | Expected content |
|---|---|
| `Boundary ID` | Stable identifier for the boundary |
| `Business behavior` | Affected capability/behavior |
| `Data transition` | Input → output/contract |
| `Failure mode` | Concrete bug that can occur |
| `Impact + likelihood` | Rating and supporting evidence |
| `Priority` | Critical/High/Medium/Low + override |
| `Existing evidence` | Existing unit/contract/IT/E2E tests |
| `Residual gap` | Risks not yet proven by any test |
| `Proposed test` | Stimulus, oracle, and dependencies |
| `Owner` | Responsible team |
| `Execution tier` | PR/main/nightly/release |
| `Review trigger` | Migration, provider version, incident, business rule change |

### Decision example

```text
Boundary: ORDER-AMOUNT-DB
Priority: CRITICAL
Reason:
  Money decimal is transformed by Jackson, domain policy and JDBC NUMERIC.
Failure:
  Precision lost or wrong rounding; silent wrong persisted total.
Existing:
  Unit tests for amount calculation.
Missing:
  Real PostgreSQL mapping and outbox amount consistency.
Decision:
  Add a Spring Boot + PostgreSQL Testcontainers IT in PR suite.
Evidence:
  Unique request; committed orders.total_amount and outbox payload read back.
Owner:
  Orders team
Residual:
  External payment minor-unit mapping remains separate HIGH test.
```

This documentation avoids abstract debates over "what percentage of integration tests is enough." The team can review with one concrete question: **when this boundary breaks, which test actually fails and what is the failure evidence?**

## 27. Priority Test Scenarios by Transformation Type

This is a scenario bank to select from, **not** a mandate to implement the entire list in one PR.

| ID | Boundary | Stimulus | Oracle |
|---|---|---|---|
| `BND-01` | JSON → DTO | Decimal string with boundary scale | Parsed accurately, not via `double` |
| `BND-02` | DTO → domain | Negative/0 quantity | Rejected, no DB write |
| `BND-03` | Domain → DB | Valid `NUMERIC(18,2)` | Round-trips exact value |
| `BND-04` | Domain → DB | Value exceeding precision | Error/rollback per policy |
| `BND-05` | Domain → DB | Unsupported currency | Not persisted, no event |
| `BND-06` | Currency → provider | USD major → minor units | Accurate raw outbound amount |
| `BND-07` | Currency → provider | VND with disallowed fraction | Not silently truncated |
| `BND-08` | HTTP body → DTO | Missing required field | 4xx, DB unchanged |
| `BND-09` | HTTP PATCH | Missing vs null vs empty string | Correct partial-update contract |
| `BND-10` | JSON → enum | Unknown status / newer version | Reject/fallback per contract |
| `BND-11` | Unicode → DB | Vietnamese diacritics, emoji | Clean canonical string round-trip |
| `BND-12` | Offset timestamp → DB | `+07:00` and UTC equivalent | Stores identical `Instant` |
| `BND-13` | UTC → business date | Across midnight in target zone | Correct business date |
| `BND-14` | Client → tenant | Fake tenant ID in payload | Principal authority wins |
| `BND-15` | Auth → repository | Tenant A reads order B | Denied, no data leaked |
| `BND-16` | Auth → mutation | Tenant A modifies order B | B's DB/outbox unchanged |
| `BND-17` | Service → DB TX | Order insert + outbox success | Commit together, consistent data |
| `BND-18` | Service → DB TX | Injected outbox SQL failure | Order and event roll back |
| `BND-19` | DB → event | Canonical decimal → JSONB | Event amount matches |
| `BND-20` | DB → broker | Publisher crashes after send | Safe redelivery |
| `BND-21` | Broker → consumer | Duplicate event ID | No duplicate business effect |
| `BND-22` | Event schema | Producer v2 → consumer v1 | Version compatibility contract |
| `BND-23` | External HTTP | Provider 422 | No blind retry |
| `BND-24` | External HTTP | Provider 429/5xx | Backoff/timeout per policy |
| `BND-25` | External mutation | Provider commits, response lost | Idempotency/reconciliation |
| `BND-26` | DB → retention | Exact date/time cutoff | Deletes only truly expired rows |
| `BND-27` | API → DB idempotency | Retry same key/payload | Single logical order |
| `BND-28` | API → DB idempotency | Same key, different payload | Conflict per contract |
| `BND-29` | Schema version → DB | Migration over legacy data | Backfill/constraints accurate |
| `BND-30` | Deployment version | App v1 + schema v2 | Backward compatibility |
| `BND-31` | DB concurrency | Two orders with same unique ref | One wins, loser mapped properly |
| `BND-32` | Test environment | Parallel tests sharing PostgreSQL | No cross-test overwriting/deleting |

### Choosing a smart subset

For a change affecting only amount mapping, prioritize `BND-01/03/04/06/19` plus a few Critical regressions. For an outbox migration, prioritize `BND-17/18/19/29/30`. For auth changes, prioritize `BND-14/15/16`. Every team still maintains Critical smoke coverage in CI according to system capacity.

## 28. When a Boundary Needs Multiple Tests Due to Multi-Dimensional Risk

A single end-to-end test rarely suffices for all risks on the same boundary. For instance, order amount crosses three independent dimensions:

1. **Value correctness:** is `BigDecimal` calculated/serialized/persisted accurately?
2. **Transaction correctness:** if the outbox write fails, does the DB roll back?
3. **Security correctness:** can another tenant wrongly create/read/update data?

One happy-path POST 201 test answers very little. Build a **test coverage map by failure modes**, not only by endpoint. One endpoint can warrant 3–5 priority assertions across different test levels.

### Mutation thinking

Imagine a developer accidentally edits:

- `setScale(2, UNNECESSARY)` to `setScale(0, HALF_UP)`.
- SQL `expires_at > now` to `expires_at >= now`.
- Drops `tenant_id = ?` from a query.
- Writes the outbox in a separate `REQUIRES_NEW` transaction.
- Changes event amount from a decimal string to a floating-point JSON number.

**Which test is guaranteed to fail?** If you cannot answer, the test may merely pass through code without truly verifying the invariant. You do not need a mutation-testing tool to apply this mindset in code review.

### Do not put detailed tests at the wrong layer

If a `setScale` regression can be caught by a unit test, there is no need to boot a PostgreSQL container for every rounding edge case. Keep a focused set of integration tests proving conversion/persistence preserves canonical values. That keeps the suite fast while placing evidence at the exact right boundary.

## 29. Reprioritizing on Changes and Incident History

The boundary catalog is not static. A change request can suddenly elevate a risk priority:

| Event | What to re-verify |
|---|---|
| JSON field name/type change | DTO mapping, contract fixtures, consumers |
| `NUMERIC` scale/precision change | DB migration, round-trip, and money policy |
| New currency added | Minor units, rounding, provider contract |
| New enum status added | Serialization / unknown status handling |
| JWT/tenant claims change | Principal mapping, authz, and DB scoping |
| Transaction propagation change | Order + outbox atomicity, rollback |
| Retry/timeout change | Provider idempotency, duplicate side effects |
| Kafka schema/version change | Producer/consumer contracts, replay |
| DB version upgrade | SQL dialect, JSONB, isolation, constraints |
| Prod incident | Add regression test at the boundary that caused the incident |

### Pragmatic review rule

Every PR touching a Critical boundary should answer:

- "Which contract changed?"
- "What data could lose meaning?"
- "Which real verification protects the invariant?"
- "If missing, who owns it and when will it be added?"

After an incident, do not add a sprawling E2E test simply because the failure crossed multiple services. Find **the smallest transformation point that reproduces the failure** and put that test into a CI tier with fast feedback.

## 30. Practice Exercises with Guided Answers

**Shared context:** an order-creation API, PostgreSQL storing orders/outbox, Kafka emitting `OrderCreated`, and a payment adapter calling an external provider. Each exercise asks learners to specify **chosen boundary, failure hypothesis, required real dependencies, stimulus, and oracle**. Do not grade by Spring annotation counts or number of classes executed.

### Exercise 1 — Mapping the transformations of a request

Given payload:

```json
{
  "customerReference": "ĐẶT-HÀNG-🌿-001",
  "currency": "USD",
  "items": [
    {"sku":"A","quantity":3,"unitPrice":"19.99"}
  ],
  "requestedAt":"2026-12-12T09:00:00+07:00"
}
```

Task: trace JSON → Jackson DTO → validation → domain → PostgreSQL → outbox → Kafka → payment provider. Mark at least six points where data changes type, format, or authority. Record one failure mode per point.

**Guided answer:** decimal string price → `BigDecimal`; quantity number → `int`; offset timestamp → `Instant`; tenant from security context; `BigDecimal` → `NUMERIC`; domain → JSONB outbox; outbox → Kafka bytes; major → minor currency units. Do not lump distinct conversions under one generic word "mapping."

### Exercise 2 — Ranking three risks with the rubric

Three candidates:

1. Changing a UI label from "Paid" to "Thanh toán."
2. Changing the money serializer from JSON string to JSON number.
3. Dropping the tenant filter from a repository query while optimizing performance.

Assign I/L/D/X 1–5 and rank them. State what evidence to gather to reduce uncertainty.

**Guided answer:** (2) and (3) typically rank higher than (1); (3) may trigger a Critical override due to IDOR. Selected scores must be justified by impact, detectability, and blast radius—there is no single universal score set across every company.

### Exercise 3 — Selecting the minimal yet sufficiently real test level

Review the requirements:

| Requirement | Suggested test level |
|---|---|
| `BigDecimal` rounding function is accurate | Unit/parameterized |
| Jackson parses `unitPrice` with custom converter | Serialization slice |
| PostgreSQL preserves scale/constraints accurately | PostgreSQL Testcontainers |
| Outbox commits together when insert fails | Real Spring transaction + PostgreSQL |
| Kafka consumer reads legacy version | Schema contract + Kafka/listener integration |
| Provider accepts current request | Provider sandbox/contract |

**Guided answer:** do not use `MockMvc` to prove Kafka acks; do not use a Mockito repository to prove PostgreSQL constraints. Keep real dependencies at **the risky boundary**.

### Exercise 4 — Asserting monetary calculations properly

Given two lines: `2 × 125000.00` and `1 × 59999.50`. Valid request over HTTP. Write:

- Independently computed expected total.
- SQL reading `orders.total_amount` by order ID + tenant.
- JSONB query reading `outbox_events.payload`.
- Assertions that DB row and event agree.
- An invalid precision case returning 4xx without persisting.

**Guided answer:** expected `309999.50`. Use `BigDecimal.compareTo` to verify numeric equality when scale is not an invariant; if the schema mandates a specific scale, assert scale separately. Do not compute expected by calling production `OrderAmountPolicy.total` inside this integration test.

### Exercise 5 — Spotting currency-scale risks

The app supports USD, JPY, and VND. The adapter does:

```java
long minor = total.multiply(new BigDecimal("100"))
    .longValue();
```

Identify at least three potential bugs and design tests.

**Guided answer:** factor 100 is wrong for JPY/VND under standard minor units; `longValue()` can silently truncate/overflow; rounding policy is undefined. Use a currency/provider scale contract, `toBigIntegerExact` or checked conversion, test exact outbound HTTP JSON, and add negative cases.

### Exercise 6 — Null vs. missing boundary

PATCH `/api/orders/{id}` lets users edit notes:

```json
{}
```

and:

```json
{"note": null}
```

Task: define how the two payloads differ, pick a DTO/mapper able to preserve missing state, and check the DB row after PATCH.

**Guided answer:** assuming the contract is "missing = leave unchanged; null = clear," a plain Java DTO with a nullable field cannot distinguish them. Use `JsonNullable`, JSON Patch, explicit presence tracking, or an equivalent representation, then test both mapping and DB result.

### Exercise 7 — Fault injection and atomic rollback

Suppose order insert succeeds, yet a test PostgreSQL trigger causes the outbox insert to fail.

Requirements:

1. Test calls service through Spring proxy.
2. DB exception propagates.
3. Query committed DB state from another transaction.
4. Neither the order row nor `order_lines` for the request remains.
5. No outbox event exists.

**Guided answer:** all inserts must share the same DB transaction. If the outbox uses `REQUIRES_NEW` or a different datasource, rollback may diverge. Do not assert only an exception and stop.

### Exercise 8 — Tenant trust boundary

A user belonging to tenant A sends a POST to create an order, deliberately injecting `tenantId=B` in the body. Afterward, user A calls GET on order B with a known UUID.

**Guided answer:** tenant must come from a verified and authorized auth context; payload B must not override it. GET/mutations must enforce tenant filtering and object-level authorization; assert B's DB rows are unchanged and no stray outbox event exists.

### Exercise 9 — Event schema changes across rolling deployment

Producer v2 changes `amount` from string `"309999.50"` to number `309999.50`. Consumer v1 parses `BigDecimal` from a string and may throw.

Task: write contract tests on v1 and v2 fixtures and outline a rollout strategy.

**Guided answer:** treat this as a breaking change unless the consumer contract supports both; you can keep the old field / add a new versioned field; test the old consumer against the new payload before rollout. Same-version round-trips are insufficient.

### Exercise 10 — External provider committed yet response lost

The payment provider records the charge successfully, and the TCP response drops. The app sees `ReadTimeoutException`.

**Guided answer:** the outcome is unknown from the client perspective; never auto-retry a mutation without an idempotency guarantee. Design an idempotency key, provider status lookup, reconciliation, and test a stateful stub across two attempts with the same key.

### Exercise 11 — Choosing three tests on a tight CI budget

The team has only a small time budget left for the PR suite. Candidates:

| Test | Relative cost | Risk caught |
|---|---|---|
| Pure price policy unit | Very low | Rounding |
| PostgreSQL amount+outbox IT | Medium | Mapping/transactions |
| Full UI→Kafka→payment sandbox E2E | High | Cross-system smoke |
| Tenant authorization IT | Medium | IDOR/cross-tenant |
| Unicode display snapshot | Low | Cosmetic/UI |

Choose three priority tests and explain why. State which test runs on main/nightly instead of PR.

**Guided answer:** In a payments context, teams typically prioritize price unit + PostgreSQL amount/outbox IT + tenant authorization IT on PRs; sandbox E2E runs on main/nightly/release depending on SLA. However, if the current change is in the payment adapter and a new provider contract, reprioritize to add contract integration earlier.

### Exercise 12 — Well-scoped boundary test report

Complete:

```text
Requirement: BND-MONEY-03
Test: OrderConversionPostgresIT.jsonMoneyMustSurviveIntoCommittedDbAndOutbox
Real:
  Spring MVC/Jackson (via MockMvc), service, transaction manager,
  JDBC, PostgreSQL Testcontainers, JSONB outbox
Test-only:
  Fixed Clock, isolated order reference, simulated principal
Stimulus:
  Create order with two decimal string prices
Oracle:
  Committed orders.total_amount == 309999.50
  Outbox JSON amount == "309999.50"
Excluded:
  TCP socket, real JWT verification, Kafka broker delivery,
  payment provider currency mapping, retry
Residual risk:
  Consumer version compatibility, remote idempotency,
  production security configuration, concurrency
```

**Passing criterion:** reviewers immediately see which test produces evidence at the DB/outbox and which parts must be verified elsewhere. Never treat a mock principal as proof of real JWT authentication.

## 31. Priority Boundary Sign-Off Checklist

### Defining scope

- [ ] Selected a critical **business behavior**, not just a class name.
- [ ] Mapped data across API, service, DB, broker, and relevant external dependencies.
- [ ] Marked every point changing type, format, unit, zone, schema, or authority.
- [ ] Distinguished data representation, behavior/transaction, and trust boundaries.
- [ ] Identified the source of truth for tenant, amount, currency, ID, and timestamp.
- [ ] Every priority boundary has a concrete failure hypothesis.
- [ ] Priorities have rationale and evidence, not merely raw scores.
- [ ] Security/money/data risks carry Critical overrides where warranted.
- [ ] Documented existing evidence and residual gaps.
- [ ] Kept real dependencies **at the boundary needing proof**.
- [ ] Never used mocks as proof for the mocked repository/HTTP/broker.

### Data transformations

- [ ] JSON numeric vs. decimal string has an explicit contract.
- [ ] `double` is never used as the source of truth for money.
- [ ] Currency scale/rounding never defaults blindly to `×100` for every currency.
- [ ] Overflow, precision, and invalid scale have negative tests.
- [ ] Null, missing, empty string, and zero are distinguished when the contract requires it.
- [ ] Unknown enums / newer versions have a consumer policy.
- [ ] Unicode/UTF-8 round-trips according to canonicalization policy.
- [ ] Offset timestamps convert accurately to `Instant`.
- [ ] Business dates apply an intentional `ZoneId`.
- [ ] Domain/external/idempotency IDs are never conflated.
- [ ] DB `NUMERIC` precision/scale/constraints match the domain.
- [ ] Event payloads preserve canonical amount/currency/tenant.

### Transactions and failures

- [ ] Outbox and business rows are written in the same transaction when the invariant demands it.
- [ ] Rollback is tested when DB outbox insert fails, not just the happy path.
- [ ] Committed DB state is verified after tests, not just HTTP status.
- [ ] Exceptions are not swallowed causing erroneous transaction commits.
- [ ] Test methods do not use `@Transactional` to mask a commit boundary that must be proven.
- [ ] Idempotency handles same key/same payload and conflicting payloads.
- [ ] External mutation timeouts are never assumed to mean zero side effect.
- [ ] Consumer redelivery is handled idempotently per business invariant.

### Security, compatibility, and CI

- [ ] Tenant comes from verified principal/claims, never trusted from request body.
- [ ] Cross-tenant reads/writes are blocked and DB/outbox stay untouched.
- [ ] Schema/version fixtures include older consumers during rolling upgrades.
- [ ] PostgreSQL/Testcontainers reproduces the SQL behavior needing verification.
- [ ] Schema migrations run like production inside integration tests.
- [ ] Test fixtures generate isolated IDs; never delete another suite's data.
- [ ] Testcontainers/container lifecycles align with Spring TestContext caching.
- [ ] Background workers are isolated or awaited until terminal state before teardown.
- [ ] Async polls use finite deadlines rather than relying solely on sleeps.
- [ ] CI reports confirm tests actually executed, not skipped / 0 tests.
- [ ] Critical tests run in the CI tier matching regression risk.
- [ ] Test naming states the proven scope clearly.
- [ ] Test reports list real/replaced components and residual risk.
- [ ] Risk register is reviewed after migrations, incidents, or provider changes.

## 32. Summary

**Prioritizing boundaries with data transformations or high risk** is how you spend an integration testing budget to protect what matters most: **the business meaning of data is not distorted across a contract**, and **side effects remain consistent when transactions, networks, or dependency versions shift**.

The practical workflow consists of: (1) starting from a business invariant; (2) mapping the data path and marking transformation points; (3) assessing impact, likelihood, detectability, and blast radius; (4) choosing the smallest test level with real dependencies at the exact boundary; (5) designing boundary stimuli and post-boundary state oracles; (6) isolating fixtures, placing Critical tests in CI, and documenting residual risk.

With Spring Boot, JUnit, Spring TestContext, and PostgreSQL Testcontainers, one test can prove JSON decimals are parsed/validated, calculated, and persisted accurately while the outbox event reflects that exact committed state. Another test uses PostgreSQL fault injection to verify rollback. Kafka, HTTP provider, tenant security, and version compatibility boundaries each get dedicated tests rather than being hidden behind one sprawling E2E test or a mock.

**Self-assessment question:** If you had budget for only one new integration test, would you pick the place with the most classes or the place where a money/tenant/transaction mapping bug causes the worst damage? A strong answer always includes a **failure hypothesis, real dependency, and an oracle capable of proving deviation**, rather than merely saying "the test runs through Spring context so it's integrated."
