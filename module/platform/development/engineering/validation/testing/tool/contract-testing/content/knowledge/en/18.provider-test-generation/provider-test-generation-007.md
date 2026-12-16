# Preparing Business Data for Automatically Generated Tests

In Spring Cloud Contract (SCC), a contract file can automatically generate provider tests. However, **generated test code does not automatically create the required business state**. If a contract describes "SKU-42 is on sale, quantity two costs 250,000 VND," the provider must have the product, price table, active status, and related data in place right when the test executes. If data is missing or changes unpredictably, generated tests may fail even when the HTTP controller is right, or pass accidentally thanks to leftover state.

This lesson sits in the **Provider Test Generation** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`: practicing contract testing in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract—from consumer interactions to provider verification, data isolation, version management, and CI/CD. The focus is **designing, creating, isolating, and cleaning up business state for each SCC-generated interaction**, instead of merely writing a Groovy/YAML file and hoping tests run reliably.

After this lesson, you will be able to explain which data belongs in the request and which data must be pre-established in the provider, implement test fixtures in Spring Boot, handle tests with real or simulated databases, manage time and dynamic identifiers, evaluate success/failure scenarios, and tie test data to pipeline evidence.

**Principle:** contract tests must reproduce identical **preconditions** and identical **observable behavior** across runs; never depend on production data, test execution order, or state left over from prior runs.

## 1. What do generated tests check, and what do they not prepare?

An HTTP contract typically describes:

- **Request**: method, path, query, headers, body.
- **Expected response**: status, headers, body, matching rules.
- **Business condition**: the condition causing the provider to return the expected response.

SCC uses contract DSL to produce generated tests and stub mappings. Generated provider tests send requests and assert responses per the contract. They do **not implicitly** know how many rows to insert into the `products` table, where prices come from, which permissions a customer holds, whether a promo code is active, or what date the clock reads.

Diagram:

```mermaid
flowchart LR
    C[Contract source: request + response] --> G[SCC generates provider test]
    F[Fixture / business precondition] --> S[Spring provider test context]
    G --> S
    S --> API[HTTP handler / domain logic]
    API --> DB[(Test database)]
    API --> R[Actual response]
    G --> V[Expected response]
    R --> A{Assert}
    V --> A
    A --> E[Evidence PASS / FAIL]
```

If fixtures are wrong, a FAIL result may stem from test state rather than an incompatible contract change. If fixtures are too "permissive" (mocking the controller outright or returning data directly from request values while skipping business logic), a PASS may fail to reflect the real provider.

### 1.1. Three layers to distinguish

| Layer | Example | Responsibility |
|---|---|---|
| **Contract expectation** | `POST /v1/quotes` returns 201 with numeric `amount` | Defines the communication the consumer needs |
| **Business fixture** | `SKU-42` is active, unit price 125,000 VND | Creates state for the business branch |
| **Verification harness** | Spring context, REST Assured, test database, clock, stubs | Executes the interaction against the implementation and asserts |

Never put internal database fixtures into the contract solely because tests must create fixtures. Consumers need to know external behavior, not whether the provider uses three tables or a cache.

## 2. Running example: creating a price quote

Suppose `pricing-service` exposes:

```http
POST /v1/quotes
Content-Type: application/json

{
  "sku": "SKU-42",
  "quantity": 2
}
```

Expected response when valid:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "quoteId": "Q-CONTRACT-42",
  "amount": 250000,
  "currency": "VND"
}
```

For the provider to return this result, business assumptions include:

1. `SKU-42` exists.
2. The SKU has status `ACTIVE` and is sellable.
3. The current unit price is `125000` VND.
4. `quantity=2` is accepted.
5. No out-of-scope discounts/taxes alter the total.
6. The output has JSON formatting, status, and content type matching the contract.
7. `quoteId` can be fixed in tests if guaranteed by domain/test harness, or checked via matcher if dynamically generated in practice.

A fixture containing `SKU-42` without a price can cause the service to error. A price row of `140000` causes expected `amount=250000` to fail. This is a **dependency on business state**, not purely a matcher issue.

## 3. Design data from scenarios, not table schemas

Start with the list of interactions the consumer actually uses. From each interaction, derive the minimum preconditions required.

| Scenario | Request | Provider state before test | Expected response |
|---|---|---|---|
| Valid SKU | `SKU-42`, quantity 2 | Active product, price 125000 VND | 201, amount 250000 |
| Nonexistent SKU | `SKU-404`, quantity 1 | No matching product | 404, `SKU_NOT_FOUND` |
| Discontinued SKU | `SKU-ARCHIVED`, quantity 1 | Product exists but inactive | 409 or agreed code |
| Invalid quantity | `SKU-42`, quantity 0 | Validation handles beforehand or no lookup needed | 400, `INVALID_QUANTITY` |
| Missing authorization | Invalid header/token | Known security policy/test principal | 401 or 403 per contract |
| Expired promo code | `SKU-42` and old coupon | Coupon expiration before test clock | Error/amount per rules |
| Insufficient stock | SKU stock 1, request quantity 2 | Inventory allows only 1 | 409/422 per contract |

Statuses 409/422 in the table are examples: **exact status and error codes must follow the API agreement**, not diverge from the implementation. An invalid request rejected by validation often **needs no** bad record seeded in the database; request body and pre-test state are two distinct concepts.

### 3.1. Seed only the data needed for the behavior

A quoting contract usually does not need the entire production customer/order/payment database. The more arbitrary data you seed, the harder tests become to understand and clean up. Prepare the exact records required and specify clearly:

- Which data must be **present**.
- Which data must be **absent**.
- Which data must be **in a specific state**.
- Which data needs a specific clock, auth principal, or configuration.
- Which data is dynamic output and only needs a matching rule.

## 4. Sample SCC contract for the success state

Groovy DSL example:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Checkout requests a quote for an active SKU"

    request {
        method POST()
        urlPath("/v1/quotes")
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-42",
            quantity: 2
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            quoteId: "Q-CONTRACT-42",
            amount: 250000,
            currency: "VND"
        )
    }
}
```

This contract states the request and expected response. The condition "SKU-42 is on sale at 125000 VND" is expressed through **provider test fixtures**; SCC does not infer it from `description`.

This Groovy snippet illustrates a common DSL pattern; adjust matchers, test mode, and plugin APIs to match the SCC version pinned by your project. If the real response ID is a non-fixed UUID, do not force production logic to return `Q-CONTRACT-42`; use an appropriate response matcher or a controlled ID generator in tests.

### 4.1. Why not write the entire business fixture into the response?

The response contains only information the consumer observes/consumes. If the provider uses internal inventory, tax rules, or customer segments to compute a quote, do not couple consumers to table names, columns, or repository formulas. Contracts check **external behavior**; fixtures guarantee **internal inputs** to reproduce that behavior.

## 5. Where to attach data preparation in generated provider tests

With SCC, generated tests typically extend a **base test class** specified by the provider. This is the right place to configure the test target, fixture setup, and certain test-specific collaborators. Common ways to organize it:

- `@BeforeEach` in the base class runs before JUnit 5 generated tests.
- A Spring bean/test fixture service holds reset/seed logic; the base class calls that bean.
- Spring Test `@Sql` or test configurations when compatible with the generated test lifecycle.
- Database migrations/Testcontainers initialize schemas before fixtures run.
- Dedicated base class mappings for contract groups with differing fixtures.

Example base class for **REST Assured with a real HTTP target**:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("contract-test")
public abstract class ContractBase {

    @LocalServerPort
    protected int port;

    @Autowired
    protected PricingContractFixtures fixtures;

    @BeforeEach
    void prepareContractEnvironment() {
        fixtures.resetBaseline();
        RestAssured.baseURI = "http://localhost";
        RestAssured.port = port;
    }
}
```

This is a skeleton: matching imports, component injection, and SCC `testMode`/generator configuration are needed. In projects using MockMvc, target setup differs; do not configure a REST Assured HTTP target expecting MockMvc-mode generated tests to use it automatically.

REST Assured in the example mutates global static state; **do not run tests using different ports in parallel while sharing static configuration**. Pick dedicated request specifications or limit parallel execution if the test harness is not thread-safe.

### 5.1. The base class must bind to the right generated tests

Ensure SCC plugin configuration points to `ContractBase`, generated tests extend the right class, and the test runner uses the right JUnit version. Never edit generated Java files manually; the next generation pass overwrites them. If there are multiple provider controllers or groups, use the base-class mapping mechanism of your SCC release instead of one base class containing dozens of branches keyed by contract name.

## 6. Using a fixture service to create repeatable state

Suppose the test database has three simple tables:

```text
products(sku PK, status)
prices(sku FK, currency, unit_amount)
quotes(quote_id PK, sku FK, amount, currency)
```

You can create a fixture bean active only in the `contract-test` profile:

```java
@Component
@Profile("contract-test")
public class PricingContractFixtures {

    private final JdbcTemplate jdbc;

    public PricingContractFixtures(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void resetBaseline() {
        // Delete by reserved test data keys,
        // respecting FK order: child tables before parent tables.
        jdbc.update(
            "DELETE FROM quotes WHERE quote_id = ?",
            "Q-CONTRACT-42"
        );
        jdbc.update(
            "DELETE FROM prices WHERE sku IN (?, ?)",
            "SKU-42", "SKU-ARCHIVED"
        );
        jdbc.update(
            "DELETE FROM products WHERE sku IN (?, ?)",
            "SKU-42", "SKU-ARCHIVED"
        );

        jdbc.update(
            "INSERT INTO products (sku, status) VALUES (?, ?)",
            "SKU-42", "ACTIVE"
        );
        jdbc.update(
            "INSERT INTO prices (sku, currency, unit_amount) " +
                "VALUES (?, ?, ?)",
            "SKU-42", "VND", 125000L
        );
        jdbc.update(
            "INSERT INTO products (sku, status) VALUES (?, ?)",
            "SKU-ARCHIVED", "INACTIVE"
        );
    }
}
```

This code illustrates a hypothetical schema. When applying it, adjust SQL to match real migrations, remaining child tables, unique constraints, and idempotency behavior. Run this bean only against an **isolated test database**; never use this profile to delete production data.

Note three points:

1. **Deterministic**: reseeding produces identical results.
2. **Idempotent**: calling repeatedly does not cause duplicate-record errors.
3. **Committed before request**: `resetBaseline()`'s transaction must complete before the generated test sends its HTTP request, especially with a random-port server on another thread/transaction.

### 6.1. Separating baseline from scenario-specific fixtures

`resetBaseline()` can create common products/prices. Specific scenarios should have helpers:

```java
@Transactional
public void makeProductUnavailable(String sku) {
    jdbc.update(
        "UPDATE products SET status = ? WHERE sku = ?",
        "INACTIVE", sku
    );
}
```

Avoid letting `@BeforeEach` haphazardly create conflicting states (both ACTIVE and INACTIVE). Pick either **small baseline + per-scenario override** or **separate base classes/fixtures per contract group**.

## 7. Attaching contracts to the right scenarios without editing generated source

A project has contracts `valid-sku.groovy` and `archived-sku.groovy`. Ensure:

- `valid-sku` runs when `SKU-42` is ACTIVE.
- `archived-sku` runs when `SKU-ARCHIVED` is INACTIVE.
- `missing-sku` runs when `SKU-404` is absent.
- Every scenario starts from a repeatable state.

Two sensible organization styles:

**Approach A — every test uses a rich enough baseline.** Seed multiple records that **do not conflict**: `SKU-42` ACTIVE, `SKU-ARCHIVED` INACTIVE, `SKU-404` strictly absent. All generated tests can then run independently after `resetBaseline()`.

**Approach B — split base classes by contract group.** Contracts sharing scenarios use matching base classes or fixture mappings, avoiding seeding excessive data for large groups. Use configuration supported by your project's SCC version rather than inferring generated test class names via reflection for fragile conditional logic.

### 7.1. Never depend on generated test execution order

Never assume a quote-creation test runs before a quote-reading test; Maven Surefire/JUnit can reorder them, rerun a single test, or run in parallel. Each test must set up its own preconditions or rely on fixtures with guaranteed isolation.

An anti-pattern:

```text
Test A creates order -> Test B relies on Test A's order
```

Correct pattern:

```text
BeforeEach -> seed required order -> Test B -> cleanup/reset
```

## 8. Creating nonexistent-record cases reliably

For `GET /v1/products/SKU-404` or a quote request for `SKU-404`, a 404 expectation is only valid if that product is truly **absent** from the provider test database.

Control all of these:

- The main entity table.
- Caches or search indexes that might hold stale data.
- Data automatically restored by migrations/seed scripts.
- Downstream stubs returning a product even when the local table is empty.
- Parallel tests recreating the same SKU.

Example precondition assertion:

```java
public void assertSkuAbsent(String sku) {
    Integer count = jdbc.queryForObject(
        "SELECT COUNT(*) FROM products WHERE sku = ?",
        Integer.class,
        sku
    );

    if (count == null || count != 0) {
        throw new IllegalStateException(
            "Expected test SKU absent: " + sku
        );
    }
}
```

Precondition assertions catch setup errors immediately, rather than letting generated tests fail mysteriously with unexpected 201/500.

### 8.1. Avoid "random SKU guaranteed not to exist" when unnecessary

A random UUID has negligible collision probability yet makes logs/fixtures harder to reproduce. In an isolated test DB, using a fixed `SKU-404` and explicitly deleting/asserting absence is usually easier to debug. For parallel workers, use separate namespaces per worker/build instead of sharing the same SKU.

## 9. Preparing invalid data: distinguishing requests from state

Two situations often get conflated:

**Invalid request:** `quantity=0`, missing `sku`, malformed JSON, wrong types. This is data sent over HTTP; provider validation must return 400 or the specified response. Often no special entity needs to be seeded.

**Disallowed business state:** product exists but is INACTIVE; coupon expired; insufficient quota; order already paid. The request may be completely valid JSON, yet the provider returns 409/422 per business rules.

Example contract for quantity zero:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Reject a quote with invalid quantity"

    request {
        method POST()
        urlPath("/v1/quotes")
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-42",
            quantity: 0
        )
    }

    response {
        status BAD_REQUEST()
        headers {
            contentType(applicationJson())
        }
        body(
            code: "INVALID_QUANTITY"
        )
    }
}
```

If the implementation hits the database before validation, fixture data can still influence behavior. Tests should surface wrong evaluation order if that is part of agreed business rules.

### 9.1. When error statuses must be contracted

Never specify "any 4xx" if consumers branch on 400, 404, or 409. Contracts should describe status, error code, and the fields consumers actually read; avoid locking internal error details like stack traces or generated request IDs unused by consumers.

## 10. Fixture transactions and HTTP request transactions

This is a very common failure in `@SpringBootTest(RANDOM_PORT)`:

- The JUnit test runs on one thread/transaction.
- The provider HTTP request is processed on a different web server thread.
- Seed data in the test was inserted yet **not committed**.
- The HTTP handler cannot see the record due to transaction isolation.
- The generated test unexpectedly receives 404.

Therefore, never assume `@Transactional` on a test class makes all fixture data visible to the server and rolls back cleanly afterward. In particular, the test thread's transaction differs from the transaction handling HTTP.

### 10.1. Safer patterns

- Fixture service is a Spring bean invoked through a transactional proxy.
- `resetBaseline()` finishes and **commits before** sending the HTTP request.
- Data resides in a dedicated test DB.
- Cleanup uses explicit controlled truncate/delete or schema/container recreation.
- Each test or test class uses a separate namespace when running in parallel.

If using MockMvc in the same test context, transaction semantics may differ, though you still must verify against your actual test mode rather than blindly applying random-port HTTP rules.

### 10.2. Do not rely on rollback as the sole cleanup mechanism

If a request creates a quote in a separate transaction, rolling back the test thread's transaction is not guaranteed to delete the quote written by the provider. Design cleanup by test keys or reset schema/container. Otherwise, the next run may hit a unique constraint on `Q-CONTRACT-42`.

## 11. Choosing an in-memory database or Testcontainers

| Option | Strengths | Limitations | Best suited for |
|---|---|---|---|
| In-memory DB like H2 | Fast, simple setup | SQL dialect, constraints, isolation, and extensions can differ from production | Small fixtures, simple logic |
| Testcontainers with real engine | Close to production database behavior | Slower startup, requires container runtime | Queries/constraints/transactions matter |
| Shared integration database | Can resemble real infra | State contamination, races, hard to isolate | Restricted use; needs strict namespacing |
| Mock repository | Very fast, easy to control | Does not verify JPA/SQL/migrations | Clear controller/service boundary contracts |

If provider behavior relies on unique constraints, JSON columns, enum types, SQL functions, or PostgreSQL-specific isolation levels, Testcontainers with PostgreSQL usually yields more useful evidence than H2.

Do not attach Testcontainers to every unit test unnecessarily; create the context/database specifically for the provider contract suite. No single option fits all projects.

### 11.1. Schemas must be created like production

If using Flyway or Liquibase, apply migrations in the test context. Avoid a "trimmed-down" SQL schema that diverges so far from production that generated tests pass only due to missing constraints or defaults. Fixtures must sit on the actual schema the provider runs on.

## 12. Controlling the clock to test promotions, expirations, and SLAs

For example, coupon `SAVE10` is valid from 08:00 to 18:00 UTC. If tests use real `Instant.now()`, results can flip after expiration, across CI agent timezones, or across midnight.

Inject `java.time.Clock` into domain services instead of calling system time directly:

```java
@Service
public class PromotionService {
    private final Clock clock;

    public PromotionService(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return !Instant.now(clock).isBefore(expiresAt);
    }
}
```

In Spring test configuration:

```java
@TestConfiguration
public class ContractClockConfiguration {

    @Bean
    @Primary
    Clock contractClock() {
        return Clock.fixed(
            Instant.parse("2026-01-15T10:00:00Z"),
            ZoneOffset.UTC
        );
    }
}
```

Import test configuration as appropriate for your context (such as `@Import(ContractClockConfiguration.class)` on the base class). If the application has multiple clock beans, make qualifiers/primary clear.

### 12.1. When multiple points in time are needed

You can split fixtures/test contexts:

- Active coupon at 10:00.
- Expired coupon at 20:00.
- Not-yet-valid quote at 07:00.

Each scenario must have a deterministic clock; never let one test mutate a global static clock and affect another. If using a mutable clock, reset it in `@BeforeEach` and isolate during parallel runs.

## 13. UUIDs, sequences, and varying values

Providers may generate `quoteId`, `createdAt`, or trace IDs dynamically. You do not always need to force the provider to return a fixed string. Two strategies:

1. **Stable generator in tests** if the contract truly requires a specific value and the generator is cleanly injectable.
2. **Matcher/regex/type assertions** if the consumer only depends on format, not an exact value.

Conceptual example for a response field in SCC Groovy DSL:

```groovy
body(
    quoteId: $(consumer(regex('Q-[A-Z0-9-]+')),
               producer('Q-CONTRACT-42')),
    amount: 250000,
    currency: "VND"
)
```

This snippet illustrates matching DSL; verify consumer/producer-side value semantics and exact syntax against your SCC version. **Do not force dynamic values into exact assertions** when doing so turns contracts into implementation-detail checks, yet do not use overly broad regexes that hide formats consumers require.

### 13.1. Random values must be reproducible on failure

If a business rule requires random data, log the seed or keep generators deterministic in tests. When CI fails, developers must know which record/request led to the failure. "Re-run turned green by itself" is a signal to investigate fixture determinism.

## 14. Reference data: currency, tax, product catalog, and feature flags

Quoting often depends on more than products and prices:

- Currency scale and rounding mode.
- Market-specific tax/VAT rules.
- Customer tier.
- Date-effective price lists.
- Promotion eligibility.
- Stock availability or warehouse.
- Feature flags selecting the quoting algorithm.

If a contract expects `amount=250000`, fixtures must pin the parameters that actually produce that number. A test-only `application-contract-test.yml` or test properties can hold feature flags/defaults, while business data should be seeded or mocked at the right boundary.

### 14.1. Avoid hidden defaults

For example, the provider picks a default currency from the test runner's locale. Local developer gets VND, CI agent gets USD. Contracts fail non-deterministically. Explicitly supply currency/market in requests or test profiles. Never rely on default timezone, locale, random ports, or host environment when they affect expected responses.

## 15. Mock external dependencies, never mock what you are verifying

The pricing provider may call `inventory-service` to check SKU stock. In pricing contract tests, WireMock/fake inventory can be used:

- Return `available=true` for SKU-42.
- Return `available=false` for SKU-ARCHIVED.
- Document clearly that the fake response is a test dependency, not a provider response.
- Run the mock server on a dedicated test port/URL.

Yet replacing the entire `QuoteController` with a mock returning hardcoded JSON leaves generated provider tests verifying a mock rather than the implementation the contract aims to guard.

### 15.1. Draw boundaries cleanly

| Boundary | Use real implementation? | Notes |
|---|---|---|
| Pricing HTTP controller/serialization | Usually keep real | This is the provider contract boundary |
| Pricing domain service | Depends on scope; prefer real if behavior shapes response | Over-mocking can hide wrong rules |
| External inventory API | Can stub | Inventory's contract is guarded by its own tests |
| External payment gateway | Should fake when out of scope | Avoids side effects |
| Pricing test database | Dedicated test DB or Testcontainers | Requires seed/cleanup |

The integration depth of provider verification must be stated clearly in reports; do not label every setup end-to-end.

## 16. Security, identity, and multi-tenancy are business state

A contract for tenant A may require:

- A token/test principal authorized to read quotes.
- Products belonging to tenant A.
- Header `X-Tenant-Id: tenant-a`.
- Inability to read tenant B's products.
- Specific scopes/roles.

If tests strip security filters in the test profile, generated tests can still check response shape yet provide zero assurance on auth behavior. If consumers rely on 401/403 or tenant isolation, add interactions/tests guarding that behavior.

Never use production tokens or real user data in fixtures. Choose synthetic, least-privilege test identities with controllable expiry/clocks, and store secrets in test environments/CI secret stores when needed.

### 16.1. Negative tenant fixtures

Create the same SKU isolated per tenant, or create a SKU existing only in tenant B and query it with tenant A's token. Expectations may be 404 (hiding existence) or 403 (denying access) per the API contract. Data must distinguish isolation bugs from a 404 caused by a genuinely absent SKU.

## 17. Test isolation and parallel execution

Generated tests may run in varying orders or concurrently in Maven/Gradle. Frequent collision points:

- Same `SKU-42` has its status updated by another test.
- Same `Q-CONTRACT-42` hits a unique constraint from a prior test's leftover row.
- One `@BeforeEach` deletes data needed by another running test.
- Global REST Assured port gets overwritten.
- Fixed time or feature flags get mutated inside a shared Spring context.
- Shared Kafka/RabbitMQ queues still hold messages from another test.

Isolation strategies:

1. Dedicated test DB/container per build or module.
2. Separate fixture namespaces per test worker if parallel.
3. Avoid static mutable state.
4. Idempotent cleanup deleting only keys owned by the test.
5. Disable parallelism on suites lacking isolation support without disabling other suites.
6. Never read/write production databases.

**Important:** `resetBaseline()` in the example uses fixed keys. It fits when generated tests run **sequentially** or have dedicated database isolation. If multiple tests share one DB concurrently, design separate namespaces/transaction boundaries.

## 18. Isolation for message contracts and asynchronous systems

SCC can also generate tests/stubs for message interactions given appropriate modules/versions and configuration. When a provider emits an event after processing a quote, fixtures may need:

- Enough product/price data for the service to emit the event.
- Empty outbox state before the test.
- A fake messaging target or test message collector.
- Deterministic/matcher clock and event IDs.
- Correlation ID to identify the right test's message.
- Bounded timeout/polling instead of guessing with `Thread.sleep`.

A message contract test usually checks the **payload/headers** emitted by the producer for given inputs/state. It does not automatically prove Kafka topic ACLs, partition ordering, RabbitMQ routing, or production DLQs. Dedicated transport integration tests are needed for those properties.

### 18.1. Clean outboxes and avoid message contamination

If test A emits an event and test B reads test A's event, response assertions can falsely pass. Use isolated test queues/topics, unique correlation IDs, outbox cleanup/isolation, or properly configured test binders.

## 19. How do fixture data approaches differ between Pact and SCC?

Pact provider verification typically declares provider states such as:

```java
@State("SKU-42 is available")
void skuAvailable() {
    fixtures.resetBaseline();
}
```

Consumer Pact interactions have `given("SKU-42 is available")`; the Pact verifier calls the state handler on the provider before verification.

SCC-generated provider tests do not natively understand Pact's `given`/`@State`. With SCC, setup usually resides in the provider test base class, test fixtures, `@Sql`, or framework-configured logic. The same repository can share a `PricingContractFixtures` service to reuse **data seeding**, while each framework still needs its own invocation hook.

**Do not confuse:** Pact provider states describe provider preconditions before verification; they are not production domain endpoints and must never let consumers manipulate the database directly.

## 20. Data in contracts, data in fixtures, and data in stubs

| Data category | Example | Appropriate location |
|---|---|---|
| Request fields sent by consumer | `sku=SKU-42, quantity=2` | SCC contract source |
| Expected status/response shape | 201, numeric `amount` | SCC contract source |
| Provider internal price row | `SKU-42 => 125000 VND` | Test DB fixture |
| Product status | ACTIVE/INACTIVE | Fixture / repository setup |
| Clock/security principal | Fixed clock, tenant A | Test configuration/fixture |
| HTTP stub response | JSON per contract | Generated stub artifact |
| Consumer production adapter | `PricingClient` | Consumer app test |
| Provider implementation | Controller/service/repository | Provider app test |

Do not copy entire database fixtures into stub response JSON; stubs rarely need to know about business DBs. Conversely, generated provider tests running against a real DB need matching fixtures so the implementation's response aligns with the contract.

## 21. Pre-test fixture quality checklist

A solid fixture satisfies:

- **Minimal:** only data needed for the scenario.
- **Explicit:** clear names, amounts, statuses, tenants, currencies, and timestamps.
- **Deterministic:** same inputs/state yield the same expected response.
- **Isolated:** needs no state from other tests or production databases.
- **Idempotent:** re-invoking setup does not trigger unique constraint errors.
- **Visible:** failures reveal which records were seeded.
- **Safe:** never deletes records outside the test namespace.
- **Representative:** sufficient to exercise rules at the boundary being guarded.
- **Versioned:** fixtures live alongside source/test revisions and match schema migrations.
- **Fast enough:** does not pull all production data per interaction.

Overly huge fixtures obscure root causes. Overly thin fixtures force excessive collaborator mocking and erode test value.

## 22. Integrating data preparation into Maven/Gradle CI

A typical provider contract CI sequence:

```mermaid
flowchart TD
  A[Checkout provider commit] --> B[Build test schema / migrations]
  B --> C[Start isolated test dependencies]
  C --> D[Generate SCC provider tests]
  D --> E[Run base-class fixture setup]
  E --> F[Execute generated tests against provider]
  F --> G{Test result}
  G -->|Fail| X[Hold and inspect fixtures vs mismatch]
  G -->|Pass| H[Store reports + artifact identity]
  H --> I[Package/publish verified stubs]
  I --> J[Consumer Stub Runner tests]
```

Exact steps depend on SCC Maven/Gradle plugin version and project lifecycle bindings. Never assume generated tests exist just because the plugin is in dependencies; verify tests are generated, compiled, and executed.

### 22.1. Minimum metadata to retain

```text
Provider: pricing-service
Provider build: P-204
Git commit: <immutable sha>
SCC contract revision: <same or referenced commit>
Test mode: HTTP random port
Fixture profile: contract-test
Database: isolated test database, migrations applied
Generated contract test count: <non-zero>
Verification result: PASS/FAIL
Stub artifact: pricing-service:<version>:stubs
```

This evidence helps distinguish provider failures due to fixtures, skipped generated tests, or actual behavior changes. If the project also uses Pact Broker, provider verification results must be attached to the exact provider application version and Pact content; do not treat SCC `BUILD SUCCESS` as having automatically published verification to the Broker.

### 22.2. Do not put fixture setup into production migrations

Migrations creating schemas/reference data allowed in production must stay separate from contract test fixtures. Never add `SKU-42` or test customer tokens to production database migrations just so generated tests have data; use test profiles/fixture lifecycles.

## 23. Common errors and diagnostics

| Symptom | Likely cause | Resolution |
|---|---|---|
| Passes locally, 404 in CI | Fixtures didn't run or transaction uncommitted | Verify setup lifecycle, test DB/profile, commit boundaries |
| Flaky PASS/FAIL | Leftover state, parallelism, real clock | Isolate data, reset, fixed clock |
| 500 instead of 400 | Invalid request hits DB lookup before validation | Check validation flow, error mapping |
| 409 from duplicate quote ID | Cleanup didn't delete previous HTTP request record | Reset quote table/keys or control generator |
| 200 yet wrong amount | Unpinned price list/tax/discount | Seed reference data and business flags |
| Mock test passes, provider integration fails | Mocks hide controller/domain logic | Pick the right test boundary |
| Fixture hits unique constraint | Non-idempotent setup | Controlled delete/upsert in test DB |
| Request cannot see record | Test transaction uncommitted across HTTP thread | Seed via transactional fixture bean committed before request |
| Fails after midnight | Coupon/quote expiry uses wall clock | Inject fixed Clock |
| Zero generated tests yet green build | Wrong SCC plugin/test discovery/wiring | Check output/test reports/counts |
| Security behavior unverified | Test profile bypasses filters | Add security contract/integration tests |
| Consumer stub passes, provider fails | Stub matches contract, yet implementation or fixture broke | Analyze suites separately; do not publish bad release stub |

**Important:** A failure may stem from fixture/test infrastructure rather than contract incompatibility. Record the true reason accurately; equally, never convert that result to PASS without valid verification.

## 24. Exercise: preparing six quoting scenarios

Suppose the pricing API has these rules:

- ACTIVE product and valid price: 201.
- Nonexistent SKU: 404 `SKU_NOT_FOUND`.
- Discontinued product: 409 `SKU_INACTIVE`.
- Quantity outside `1..100`: 400 `INVALID_QUANTITY`.
- Expired coupon: 422 `COUPON_EXPIRED`.
- Tenant unauthorized to view another tenant's SKU: 404 or 403 per agreed contract.

### 24.1. Requirements

1. Design the corresponding Groovy/YAML contract files.
2. Write a matrix of request, business precondition, and expected response.
3. Design a baseline fixture with active, archived, and absent SKUs.
4. Seed products, prices, and coupons in an isolated test database.
5. Use a fixed `Clock` so expired coupons stay deterministic.
6. Create test principal/tenant identities matching security policy.
7. Confirm generated tests run independently regardless of order.
8. Test rerunning a single scenario after another scenario.
9. Gate CI on test reports/counts.
10. Cross-reference with Pact provider states if the team also uses Pact.

### 24.2. Data design guide

| Contract | Fixture | Request | Key assertion |
|---|---|---|---|
| `create-quote` | SKU-42 ACTIVE, price 125000 VND | sku SKU-42, quantity 2 | 201, amount 250000, currency VND |
| `sku-not-found` | SKU-404 absent | sku SKU-404, quantity 1 | 404, SKU_NOT_FOUND |
| `sku-inactive` | SKU-ARCHIVED INACTIVE | sku SKU-ARCHIVED, quantity 1 | 409, SKU_INACTIVE |
| `invalid-quantity` | May need no product; depends on validation order | sku SKU-42, quantity 0 | 400, INVALID_QUANTITY |
| `coupon-expired` | Coupon expiry before fixed clock | sku SKU-42, coupon SAVE10 | 422, COUPON_EXPIRED |
| `cross-tenant` | SKU owned by tenant-B, principal tenant-A | SKU of tenant-B | Agreed 404/403, no data leak |

### 24.3. Thought-check for stability

With an isolated test DB, idempotent fixtures, and a fixed clock, two runs of generated tests must start with identical business state. If results still diverge, investigate connection pools, transactions, async effects, feature flags, and shared static state.

Do not "fix" flakiness by bumping retry counts and calling it green; retries mask state pollution and destroy verification value.

## 25. Checklist before marking provider contract verification PASS

- [ ] Contract sources describe the exact requests/responses consumers need.
- [ ] Supported scenarios cover present, absent, and invalid data.
- [ ] Invalid requests are distinguished from invalid business states.
- [ ] Fixtures seed minimal data with explicit names, prices, tenants, and timestamps.
- [ ] Fixtures operate strictly on isolated test environments/databases.
- [ ] Setup is idempotent and cleanup respects foreign-key relationships.
- [ ] Generated tests never require another test to run beforehand.
- [ ] SQL/migrations reflect the provider schema under verification.
- [ ] With RANDOM_PORT, fixture transactions commit before HTTP requests.
- [ ] Do not assume test-thread rollback cleans up separate provider transactions.
- [ ] Parallel tests never share static ports/global state or colliding keys.
- [ ] Clock/locale/timezone/UUIDs are controlled or matched appropriately.
- [ ] Reference data and price/tax/discount rules are pinned.
- [ ] External dependencies are stubbed at the right boundary without mocking away provider behavior.
- [ ] Security principals and tenant isolation are verified when consumers rely on them.
- [ ] Message contracts are not confused with transport integration tests.
- [ ] SCC base class/test mode are properly configured without editing generated source.
- [ ] Generated tests actually execute, with test counts and reports.
- [ ] Fixture failures are distinguished from contract mismatches; neither is falsely marked PASS.
- [ ] Stub artifacts are released only per policy after valid verification.
- [ ] Provider/stub/contract revisions are versioned and traceable in CI.
- [ ] If Pact is used concurrently, state handlers and SCC fixture setups invoke the same logic via separate hooks.

**Conclusion:** SCC can generate provider test code automatically, yet cannot automatically create **accurate business preconditions**. Test designers must translate requirements like "SKU exists, on sale, fixed price, valid coupon, authorized tenant" into deterministic, isolated, resettable fixtures. Combining clear contracts with proper test-lifecycle data setup, transaction boundaries, fixed clocks, reference data, and CI reporting turns generated provider tests into reliable evidence that the provider truly fulfills agreed interactions—rather than reflecting an accidental database state.
