# Provider State Missing, Misnamed, or Preparing Incorrect Data

When verifying a provider with Pact, an interaction typically begins with a business precondition, such as **"SKU-42 is currently on sale"**. This condition is recorded in the pact via the `given` section and prepared by the provider test through a state handler. If the state name does not match, the handler is not discovered, data is not committed, or the fixture sets up the wrong state, provider verification can fail before checking the HTTP behavior it is meant to protect.

Provider state errors are easily mistaken for contract errors. A provider may return 404 because the fixture failed to create the product, even though the controller and contract are completely right. Conversely, a test can PASS thanks to leftover data from a previous run even though the state handler actually failed to do the right work. Therefore, you need to investigate layer by layer: **selected interaction, state name, handler discovery, input data, persistence boundary, and HTTP response**.

This lesson belongs to the **Troubleshooting** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. The module practices contract testing in Java/Spring using Pact, Pact Broker, and Spring Cloud Contract (SCC), from consumer interactions to provider verification, stub generation, data isolation, contract versioning, and CI/CD. The focus here is diagnosing provider states in Pact, while contrasting how data is prepared for SCC generated provider tests.

**Objectives:** understand the provider state lifecycle; handle missing or misnamed states; verify whether handlers are discovered and invoked; confirm fixtures created the exact business state seen by the real provider; handle parameters, transactions, caches, and parallel tests; and accurately separate setup errors from contract mismatches.

## 1. A provider state is a precondition of an interaction

In Pact, a consumer describes an interaction consisting of a request, an expected response, and optionally one or more provider states. A provider state is a declaration of **the condition the provider must satisfy before the interaction is verified**.

Example of checkout calling pricing:

```text
Given: SKU-42 is available
When: POST /v1/quotes with sku=SKU-42 and quantity=2
Then: 201 Created with quoteId, amount and currency
```

The consumer test creates a pact with state name `SKU-42 is available`. When the provider verifier runs this interaction, the test harness must prepare data so pricing actually has `SKU-42` in `ACTIVE` status with the right price.

A provider state is not a production endpoint for the consumer to call; not an assertion that the data certainly exists; not a record automatically created merely because the pact contains `given`; not a mock response replacing the provider implementation; and not a transaction/database fixture managed automatically by Pact.

**Pact only transfers the state requirement from the contract to provider verification.** Provider test code is responsible for creating, verifying, and isolating that state.

## 2. Execution flow from pact to provider response

```mermaid
flowchart TD
    A[Consumer test defines Given state] --> B[Pact file published]
    B --> C[Provider verifier selects interaction]
    C --> D[Resolve provider state name and parameters]
    D --> E{Matching state handler found?}
    E -->|No| X[State setup error]
    E -->|Yes| F[Run fixture/setup handler]
    F --> G{Expected business state exists?}
    G -->|No| Y[Fixture or persistence error]
    G -->|Yes| H[Send actual HTTP request]
    H --> I[Provider implementation]
    I --> J[Capture status, headers and body]
    J --> K[Compare with pact expectations]
```

There are two broad error groups:

1. **State setup failure:** handler not found, misnamed handler, invalid parameters, fixture fails to create the right data, or setup does not complete.
2. **Interaction verification failure:** state was prepared, yet the provider returns status/headers/body that fail to satisfy the pact.

Do not adjust matchers or response expectations before confirming the request was actually sent after a successful state setup.

## 3. State names must match exactly

The state name recorded in the pact and the name passed to the `@State` annotation must match according to the Pact verifier's comparison rules. Practically, treat them as exact strings, sensitive to letter case and whitespace.

Example consumer declaration:

```java
.given("SKU-42 is available")
```

Provider handler:

```java
@State("SKU-42 is available")
void sku42IsAvailable() {
    // Prepare SKU-42 in the test database.
}
```

Common mistakes:

| Name in pact | Handler name | Issue |
|---|---|---|
| `SKU-42 is available` | `SKU-42 is available` | Match |
| `SKU-42 is available` | `sku-42 is available` | Case mismatch |
| `SKU-42 is available` | `SKU-42 available` | Missing word |
| `SKU-42 is available` | `SKU-42 is available ` | Trailing whitespace |
| `SKU-42 is active` | `SKU-42 is available` | Two different state names |

The Java method name does not have to resemble the state name. Pact binds by the name inside the annotation, not by whether the method is named `sku42IsAvailable` or `prepareSku42`.

### 3.1. Do not treat the method name as the source of truth

A method named `sku42IsAvailable` annotated with `@State("SKU-42 exists")` handles state `SKU-42 exists`. When the pact requires `SKU-42 is available`, that method is not a matching handler.

When debugging, compare three values directly: the state string in consumer test source; the actual state string in the pact file loaded by the provider verifier; and the string value in the `@State` annotation. Do not look solely at consumer source if the pact was published from an older build.

## 4. The verified pact may not be the one you just edited

A confusing situation: a developer updates `given("SKU-42 is available")`, runs the consumer test locally and sees it looks right; provider CI still reports a missing handler. The cause may be that the provider verifier is downloading older pact content from the Broker or selecting a different branch/version.

Check the consumer application version that published the pact; the pact content/interaction ID the verifier actually downloaded; Broker selectors (deployed, released, branch, tag, or version policy); the provider branch/version being verified; build logs for pacticipants, pact URL/content, and interactions; and whether consumer tests actually ran and published the new pact.

**New source code does not update the Broker automatically.** If the pact was not published, the provider verifier cannot see the new state name change.

### 4.1. Distinguish source errors from selection errors

If the selected pact still contains the old name, the fault likely lies in publication/selectors. If the pact already contains the new name yet the provider test only has a handler for the old name, the fault lies in provider state mapping. The two cases require fixes on opposite sides.

## 5. Handler not discovered

Even when the annotation spells the name correctly, the verifier may fail to find the handler because the method lies outside discovery scope or the test runtime lacks the right extension/configuration.

Points to check:

- Does the test class use the proper Pact provider verification integration?
- Are the Pact JUnit 5 extension and provider test dependencies on the test runtime classpath?
- Does the handler method sit in a class scanned by the verifier?
- Is JUnit actually running the class as a provider verification test?
- Does the annotation import come from the right package/API for the Pact JVM version?
- Is the method in a helper class not registered with the verifier?
- Does a test profile or filter skip the provider test class?

Common structure example with Pact JVM JUnit 5:

```java
@Provider("pricing-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PricingProviderVerificationTest {

    @State("SKU-42 is available")
    void sku42IsAvailable() {
        // Call fixture service to create state.
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This is a skeleton. Broker configuration, selectors, provider version, target, and dependencies must match your project's Pact JVM version. Do not copy annotations from a different version and assume handler discovery works identically.

### 5.1. Handlers in superclasses or helpers

Whether inherited methods or registered helper classes are discovered by the verifier depends on the integration/version and configuration. When a handler is not found, temporarily place the handler directly on the provider verification test class, run only the relevant interaction, and then refactor to helpers step by step using a mechanism supported by your version. Do not assume an ordinary helper method will be treated as a handler just because its name resembles the state.

## 6. Check provider name and pacticipant selection

Provider state handlers belong to the provider verification context. If the test class declares a provider name different from the provider name in the pact, the verifier may skip the pact or run a different set of interactions than you think.

Compare the pact provider name, the value in `@Provider`, the pacticipant name on the Broker, selector/provider configuration, and the environment/branch used when resolving pacts.

For example, the pact records provider `pricing-service` yet the test declares `@Provider("price-service")`. Depending on how pacts are loaded, the verifier may find no matching pact or execute a different interaction set. Do not solve a selection error by renaming state handlers.

## 7. Handler runs yet state parameters are wrong

A provider state can carry parameters. For example, a consumer does not want to hardcode separate state names for every SKU:

```java
.given(
    "a product is available",
    Map.of(
        "sku", "SKU-42",
        "unitPrice", 125000
    )
)
```

The provider handler receives parameters via the mechanism supported by Pact JVM:

```java
@State("a product is available")
void productIsAvailable(Map<String, Object> parameters) {
    String sku = (String) parameters.get("sku");
    Number price = (Number) parameters.get("unitPrice");

    if (sku == null || price == null) {
        throw new IllegalArgumentException(
            "State requires sku and unitPrice"
        );
    }

    fixtures.createActiveProduct(sku, price.longValue());
}
```

Handler signatures and state parameter injection depend on the Pact JVM version. If your version does not support this signature, use the corresponding callback/state-change API provided by the integration. Do not assume method parameters are automatically injected like Spring beans.

### 7.1. JSON types are not necessarily the desired Java types

Parameters in a pact are JSON values. A numeric value might deserialize into `Integer`, `Long`, `Double`, or `BigDecimal` depending on the parser/runtime. Do not cast straight to a single concrete type when data could parse as another `Number` subtype. Validate null, type, and range before converting.

### 7.2. Parameter names must also be consistent

A pact sending key `unitPrice` while the handler reads `unit_price` will receive null. Compare keys across consumer state parameters, pact contents, and handlers. Use a shared constant/schema convention if a state is widely reused; avoid renaming keys on the provider without updating the consumer pact.

## 8. State names and state parameters solve two different problems

The state name describes **the kind of condition**; parameters provide **the specific values** to build that condition.

```text
State name: a product is available
Parameters:
  sku: SKU-42
  unitPrice: 125000
```

A good state name can be reused across many products. Avoid creating near-duplicate names such as `SKU-42 available`, `SKU-43 available`, `SKU-44 available` when the only difference is identifying data. Parameters keep handler logic unified and extensible.

Conversely, do not lump distinct business conditions under an overly generic state name. `a product exists` fails to indicate whether the product is `ACTIVE`, `INACTIVE`, out of stock, or owned by a specific tenant. A state needs enough meaning for readers to understand the precondition the interaction depends on.

## 9. Handler runs yet sets up the wrong business state

A state handler can execute successfully yet still leave the fixture short of what the interaction requires. For example, the state asks for "SKU-42 is available", yet the fixture inserts only the product without a price list. The controller checks both product and active price, so the response is still 404 or 409.

Analyze preconditions by domain:

| Condition in state | Data to prepare | Post-setup check |
|---|---|---|
| SKU exists and is ACTIVE | Product record, status ACTIVE | Query product by SKU |
| Current price exists | Price list, currency, effective dates | Query price at test clock |
| In stock | Inventory/stock record | Sufficient available quantity |
| Valid coupon | Coupon, expiry, usage limit | Check timestamp and usage count |
| Authorized user | User/role/tenant or test principal | Valid security context |
| Order paid | Order and payment status | Domain state is PAID |

Do not write a "create product" fixture and assume all related business entities are automatically ready. Map out the actual dependency graph read by the endpoint.

### 9.1. Assert preconditions right after setup

After seeding, query the repository or fixture service to confirm:

```java
@State("SKU-42 is available")
void sku42IsAvailable() {
    fixtures.resetPricingScenario();
    fixtures.createActiveProduct("SKU-42", 125000, "VND");

    assertThat(productRepository.findBySku("SKU-42"))
        .get()
        .extracting(Product::getStatus)
        .isEqualTo(ProductStatus.ACTIVE);

    assertThat(priceRepository.findCurrentPrice("SKU-42", "VND"))
        .isPresent();
}
```

The example uses AssertJ `Optional` assertions; adapt to your repository API. If the fixture assertion fails, the HTTP interaction need not run yet. This cleanly separates setup defects from response defects.

## 10. Data is seeded yet HTTP requests cannot see it

A common defect with `@SpringBootTest(webEnvironment = RANDOM_PORT)`:

- The Pact state handler runs in the test process thread.
- The handler writes data inside a transaction.
- The HTTP request is processed on an embedded server thread.
- The transaction has not committed yet, or another connection cannot see it.
- The provider returns 404 even though the handler just created the record.

Do not assume a JUnit test thread's transaction automatically spans the HTTP server thread.

### 10.1. Commit setup before verification

Use a Spring-managed fixture service whose transaction completes before the handler returns:

```java
@Component
@Profile("contract-test")
class PricingStateFixtures {

    private final ProductRepository products;
    private final PriceRepository prices;

    PricingStateFixtures(
        ProductRepository products,
        PriceRepository prices
    ) {
        this.products = products;
        this.prices = prices;
    }

    @Transactional
    public void resetAndCreateAvailableSku() {
        prices.deleteBySku("SKU-42");
        products.deleteBySku("SKU-42");

        Product product = new Product(
            "SKU-42",
            ProductStatus.ACTIVE
        );
        products.save(product);

        prices.save(new Price(
            "SKU-42",
            "VND",
            125000L
        ));
        products.flush();
        prices.flush();
    }
}
```

The method is invoked through a Spring bean proxy; when the method returns normally, the transaction commits before the state handler ends. Repository and entity APIs are illustrative. If the handler and server share the same database yet the transaction remains uncommitted, the provider may not see the fixture.

### 10.2. Verify the right database and schema

Safely log the connection URL/database/schema in tests. A handler could seed H2 while the Spring application connects to a PostgreSQL Testcontainer, or seed schema `contract_test` while the provider's datasource reads a different schema.

Check the active Spring profile, injected `DataSource` bean, JDBC URL/database/schema, transaction manager, tenant/schema routing, Flyway/Liquibase migration targets, and any read replicas/caches used by the application. Never print credentials in logs.

## 11. State lost due to caches or read models

Some providers read from caches, Elasticsearch/OpenSearch, Redis, or read replicas instead of the database just seeded. Database queries show the record, yet the HTTP handler still returns 404.

Inspect the endpoint's actual read path:

1. Which source of truth does the handler write to?
2. Which repository/cache/read model does the endpoint query?
3. Are cache keys invalidated?
4. Have projections/event consumers finished processing?
5. Does the test need to await asynchronous indexing?
6. Does the read replica have replication lag?

For contract verification, prefer fixtures that can be prepared synchronously at the boundary under test. If asynchronous projections must run, wait using a condition/polling mechanism with an explicit timeout; never rely on fixed sleeps as a guarantee.

### 11.1. Do not inadvertently mock dependencies governing state

If a test mocks a repository to return an empty list, seeding the database has no effect. Inspect Spring bean overrides, `@MockBean`/`@MockitoBean`, test profiles, and the dependency injection graph to see whether the provider uses the real implementation or a mock.

## 12. Stale data and incomplete cleanup

A test can PASS on a developer's machine because a prior run left `SKU-42` behind. When CI runs against a clean database, the test FAILS because the handler did not seed enough data.

Or conversely: the handler seeds `SKU-42` without deleting old quotes, causing unique constraint violations. Incorrect cleanup order can leave child records behind or delete another scenario's data.

Strategy:

- Reset only the namespace owned by the interaction.
- Delete child tables before parent tables respecting foreign keys.
- Re-seed every required record.
- Assert absent/present/status after setup.
- Never depend on a previously executed test.
- Never truncate a database shared with other tests.
- Use a dedicated schema/database per provider suite if possible.

### 12.1. Idempotent setup

A state handler should be repeatable. Calling it twice must not create duplicate records, increment counters unexpectedly, or alter state.

You can use delete-and-insert in an isolated test DB, upsert by test key, or recreate the schema/container. Choose an approach matching transaction and foreign-key behavior. Avoid catching and ignoring duplicate errors, as that hides fixture drift.

## 13. Test ordering and parallel execution

The provider verifier can run multiple interactions in a suite. The test runner may also parallelize test classes or CI workers. If handlers share `SKU-42` and reset shared tables, one test can wipe out another test's data.

Symptoms: running an interaction individually PASSES; running the full suite intermittently PASSES or FAILS; logs show another interaction's state setup interleaved; duplicate keys or missing rows occur randomly.

Solutions:

1. Use dedicated identifiers/namespaces per interaction or worker.
2. Isolate databases/schemas/containers per test worker.
3. Avoid static mutable fixtures.
4. Restrict parallel execution if fixtures are not yet thread-safe.
5. Clean up only records belonging to the current scenario.
6. Do not share queue/cache keys between interactions if side effects occur.

Never enable parallelism just for speed while state handlers still share mutable data. Prove isolation first.

## 14. State handler not called because the interaction was not selected

A handler may be right while the verifier simply did not run the corresponding interaction. Causes: Pact selectors omit the consumer version/branch containing the new interaction; provider verification runs only a specific pacticipant/tag; WIP/pending configuration changes how interactions are processed; wrong provider name or Broker URL; pact not published; or the interaction is filtered/ignored in test configuration.

Do not conclude the handler was not discovered unless logs confirm the verifier selected the interaction carrying that state.

Read provider verification output for consumer/provider pacticipants, pact content or URL, interaction descriptions, state names passed to setup, state setup results, and the count of interactions actually verified. If the interaction is absent from output, investigate selection before touching the handler.

## 15. Multiple provider states in one interaction

An interaction may require multiple preconditions, such as:

```text
Given: SKU-42 is available
And: customer has an active account
And: market VND pricing is configured
```

Each state must be prepared accurately and independently in the way supported by the provider verifier/framework. If state handlers modify the same table or create customers, make sure they do not delete each other's data.

Consider a meaningful composite state like `checkout can create a quote for SKU-42` when preconditions are only meaningful together. Avoid bundling overly broad states where handlers perform many hidden steps and obscure which part broke.

### 15.1. Avoid order-dependent states

Do not design handler B assuming handler A already ran if state setup ordering is not guaranteed by the contract/framework. Each handler should prepare its own slice of state, or call an idempotent fixture orchestrator to establish the full preconditions.

## 16. Dynamic states and identifiers passed via parameters

For multiple SKUs or accounts, use parameters instead of hardcoding separate states:

```java
@State("an active product exists")
void activeProductExists(Map<String, Object> params) {
    String sku = String.valueOf(params.get("sku"));
    String currency = String.valueOf(params.get("currency"));
    Number amount = (Number) params.get("unitAmount");

    fixtures.createActiveProduct(
        sku,
        amount.longValue(),
        currency
    );
}
```

Validate inputs before writing: verify required keys exist; verify values have valid types/ranges; verify SKUs fall inside the test namespace; verify currencies are valid; verify parameters are not null/empty. Never concatenate parameters directly into SQL strings. Use parameterized queries or repository APIs.

## 17. Error-case states must also be explicit

Error scenarios require distinct states:

| Interaction | Provider state | Required data |
|---|---|---|
| SKU does not exist | `SKU-404 does not exist` | No product record, and absent from cache |
| SKU discontinued | `SKU-ARCHIVED is inactive` | Product exists, status INACTIVE |
| Expired price | `SKU-42 has no current price` | Product active, no price effective at test clock |
| Quota exceeded | `account has reached its limit` | Account and usage counter at threshold |
| Unauthorized tenant | `SKU belongs to another tenant` | Product belongs to tenant B, principal is tenant A |

Do not use one generic "invalid data" state for everything. The provider may return 404, 409, 422, or 403 depending on the scenario. Contracts must protect the exact responses consumers rely on.

### 17.1. A missing record differs from an invalid-status record

If an endpoint returns 404 when an SKU does not exist yet 409 when the SKU is `INACTIVE`, fixtures must distinguish those two states. Deleting the record to simulate `INACTIVE` tests the wrong scenario; keeping the record while changing its status is right.

## 18. Clocks, timezones, and time-bounded data

State handlers may create coupons, subscriptions, or price lists with effective date ranges. If production code calls real `Instant.now()`, results can vary by run date or CI timezone.

Inject `Clock` and use a fixed instant in provider tests. Then create records with matching `effectiveFrom`/`effectiveTo`:

```java
@Bean
@Primary
Clock providerContractClock() {
    return Clock.fixed(
        Instant.parse("2026-01-15T10:00:00Z"),
        ZoneOffset.UTC
    );
}
```

This clock configuration only works if domain services actually use that `Clock` bean. If a library or static utility still calls the system clock, tests remain uncontrolled. Inspect every place computing expiration or effective dates.

## 19. Provider state in Pact vs. setup in Spring Cloud Contract

Both Pact and SCC require provider tests to have appropriate state, yet their mechanisms differ.

| Aspect | Pact | Spring Cloud Contract |
|---|---|---|
| Precondition declaration | Consumer interaction has `given` | Provider test setup/base class and appropriate contract DSL hooks |
| Setup invocation | Provider verifier invokes discovered state handlers | Generated test runs inside provider test context |
| Data preparation code | Handlers like `@State` call fixture service | Base class, `@BeforeEach`, `@Sql`, fixture service, or contract input hooks |
| Name mapping | State name in pact matches annotation | Contract/test group must bind to appropriate fixture/setup |
| Meaning | Precondition before Pact interaction | Condition so generated provider test produces expected behavior |

SCC does not automatically call Pact `@State` methods merely because the same provider test class carries the annotation. You can share **fixture services** across both frameworks, yet each test engine must invoke them through its own mechanism.

### 19.1. SCC setup example

Generated provider tests usually extend a base class configured for the provider. Illustrative example:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
public abstract class ContractBase {

    @Autowired
    PricingStateFixtures fixtures;

    @BeforeEach
    void prepareScenario() {
        fixtures.resetBaseline();
    }
}
```

This is a common lifecycle pattern, not the only syntax. The SCC contract DSL also provides input/trigger mechanisms to activate producer behavior in certain contract types. Check your version's plugin and test mode. Never hand-edit generated test sources because subsequent generation overwrites them.

## 20. Diagnosing by symptom

| Symptom | Root-cause category | First check |
|---|---|---|
| No state handler found for name X | State name/discovery | Compare pact string against `@State` |
| State handler absent from logs | Interaction selection or discovery | Check pact URL/selectors/test extension |
| Handler runs yet misses parameters | State parameter mapping | Check keys and JSON value types |
| Handler PASSES, provider returns 404 | Fixture/persistence/cache | Query data via the exact datasource/provider path |
| Handler seeds record yet HTTP cannot see it | Uncommitted transaction or wrong datasource | Check transaction, DB/schema, and profile |
| Test PASSES alone, FAILS in suite | Shared state/parallelism/order | Isolate identifiers and cleanup |
| Local PASSES, CI FAILS | Non-deterministic fixture or different env | Compare profile, migrations, clock, DB |
| SKU in DB yet provider returns 404 | Cache/read model/tenant filter | Trace actual read path |
| New state name missing from provider logs | Stale pact or wrong selector | Confirm pact content being verified |
| Error response differs from expected | Wrong state or provider behavior mismatch | Assert fixture before HTTP, then capture response |

Do not change expected responses until confirming the fixture is right. Do not tweak fixtures if the verifier never invoked the handler. Ordered classification prevents turning a setup error into an unnecessary contract change.

## 21. Step-by-step investigation workflow

When provider verification fails due to provider state, proceed in order:

1. **Confirm the interaction:** inspect provider verification output to identify consumer, provider, description, and exact pact content being executed.
2. **Read the state name:** copy the exact state string and parameters from the pact content.
3. **Locate the handler:** confirm `@State` is on a class/method discovered by the Pact integration.
4. **Exact string comparison:** check case, whitespace, punctuation, and parameter names.
5. **Confirm invocation:** add safe logging or a counter in the handler to verify it executed.
6. **Assert the fixture:** query records and verify status/price/tenant/expiry immediately after setup.
7. **Verify persistence:** ensure transactions commit before HTTP requests and target the right datasource/schema.
8. **Inspect the read path:** do caches, replicas, mock beans, or external dependencies cause the provider to see different data?
9. **Capture the HTTP exchange:** only once state setup PASSES, compare actual request and actual response against the pact.
10. **Re-run the interaction alone, then the full suite:** confirm tests do not depend on execution order or leftover state.
11. **Publish evidence under the right version:** if using a Broker, ensure verification results attach to the exact provider version.

Each step should yield an observable conclusion. Avoid adding multiple logs and patched assumptions at once so you always know which change resolved the issue.

## 22. Provider verification test example with a fixture service

The skeleton below illustrates separating state handlers from data seeding logic:

```java
@Provider("pricing-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PricingProviderVerificationTest {

    @Autowired
    PricingStateFixtures fixtures;

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 is available")
    void sku42IsAvailable() {
        fixtures.resetPricingScenario();
        fixtures.createActiveProduct("SKU-42", 125000, "VND");
        fixtures.assertProductAvailable("SKU-42", "VND");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This is a Pact JVM JUnit 5 skeleton; configure Broker URL, authentication, selectors, provider version, and dependencies per your release. State handlers should call a Spring-managed fixture service so transactions and datasources are explicit. Never seed directly via static initializers or test class constructors where lifecycle and dependency injection timing may be wrong.

### 22.1. Fixture services should have clear responsibilities

Separate operations: `resetPricingScenario` cleans the data namespace owned by the suite; `createActiveProduct` creates product and price; `assertProductAvailable` confirms the provider can read the state; `createInactiveProduct` creates an existing yet discontinued record; `assertProductAbsent` confirms no record/cached entry exists for negative states.

These method names are domain examples, not SCC/Pact APIs. Organizing by domain keeps state handlers short, readable, and reusable.

## 23. How provider state can produce false PASSES

Warning signs:

- Handler does not run yet stale data remains.
- Test uses a mock repository returning canned responses.
- Fixture creates a product yet the endpoint reads stale cache.
- Test fails to validate the actual SKU/tenant in the request.
- Every interaction shares one broad fixture regardless of differing states.
- Test runs only one interaction, skipping negative states.
- CI filter accidentally excludes Pact provider tests.
- Build stays green under pending/WIP policy while actual verification FAILS.

A PASS verification result is trustworthy only when state setup actually ran, requests reached the provider implementation under test, and responses were compared against the exact pact content.

### 23.1. Logs help, yet do not replace assertions

Logging "seeded SKU-42" does not prove the record committed or that the endpoint can read it. Add fixture assertions and preserve test reports; avoid logging sensitive payloads or tokens. If using metrics/counters to verify handler execution, reset counters per interaction/test context.

## 24. Exercise: investigating state "customer has an active subscription"

The pact for `billing-service` contains interaction:

```text
Given: customer has an active subscription
When: GET /v1/subscriptions/sub-42
Then: 200 with status ACTIVE and renewalDate
```

Provider verification fails with 404 in CI while passing locally.

### 24.1. Hypotheses

1. Provider state handler is named `customer has active subscription`, missing the word `an`.
2. CI downloads older pact content with a different state name.
3. Handler creates the subscription yet forgets the customer record.
4. Handler seeds H2 while the provider reads a PostgreSQL container.
5. Transaction has not committed before the random-port HTTP request.
6. Renewal date uses the system clock and the subscription expired.
7. Read model has not updated or cache still returns a miss.
8. Test suite runs in parallel and another interaction deletes `sub-42`.
9. Consumer selector in CI picks a different branch/version.
10. Provider test profile inadvertently uses a mock repository.

### 24.2. Verification plan

| Step | Evidence to collect | Conclusion it enables |
|---|---|---|
| Read actual pact verified | State name and parameters | Whether it matches the new contract |
| Check handler discovery | Logs/invocation markers | Whether the handler was called |
| Assert fixture | Customer/subscription records | Whether business state is valid |
| Check datasource | DB/schema/profile | Whether provider reads the same data |
| Check transaction | Commit before request | Whether HTTP thread sees the record |
| Check clock/cache | Effective dates and read path | Whether state is valid at verification time |
| Run isolated and full suite | Repeatable results | Whether race/order dependencies exist |

Do not change expected status 200 to 404 just to make the pipeline green. First establish which state setup matches business semantics and the published consumer contract.

## 25. Checklist before concluding provider state is fixed

- [ ] Read the exact pact content/interaction selected by the provider verifier.
- [ ] State name in the pact matches the `@State` annotation verbatim.
- [ ] Provider name and pacticipant selection match.
- [ ] Handler lies within discovery scope of the Pact JVM version in use.
- [ ] Provider verification extension/test template actually executes.
- [ ] Parameters in the pact have the keys and JSON types expected by the handler.
- [ ] Handler validates null, type, and range before creating fixtures.
- [ ] Fixture establishes full business preconditions, not merely a superficial record.
- [ ] State setup is idempotent and independent of interaction order.
- [ ] Transactions commit before HTTP requests are sent.
- [ ] Provider and fixtures share the exact same datasource, database, and schema.
- [ ] Caches/read models/replicas are handled along the real read path.
- [ ] Clocks, timezones, and effective dates are pinned when relevant.
- [ ] Parallel tests do not delete or overwrite each other's state.
- [ ] Negative states distinguish absent, inactive, expired, and unauthorized.
- [ ] Implementations needing provider verification protection are not mocked out.
- [ ] Pact `@State` is not confused with SCC generated-test setup.
- [ ] SCC generated provider tests have their own appropriate base fixtures/setup.
- [ ] Fixture assertions run after setup and HTTP assertions run after the request.
- [ ] Verification results publish under the exact provider application version.
- [ ] PASS does not result from skipped interactions or pending policies masking errors.
- [ ] Logs/reports expose no secrets or personal data.
- [ ] Both isolated runs and full-suite runs yield consistent outcomes.

**Conclusion:** provider state errors usually stem from a gap between the condition described by the consumer and the data actually prepared by provider tests. Confirm the selected pact, match state names and parameters, ensure handler discovery, and verify fixtures along the exact datasource/read path used by HTTP requests. Transactions must commit, caches and clocks must be controlled, and data must be isolated from other interactions. When state setup is proven independently before comparing responses, teams can cleanly separate fixture bugs from contract mismatches and rely on provider verification as trustworthy CI/CD evidence.
