# Choosing Sample Data Representative of Integration Needs

## Lesson Objectives

In contract testing, a Pact may be syntactically valid and provider verification may PASS, yet the evidence remains weak if **the sample data does not represent what the consumer actually needs**. A fixture containing only short strings, default values, and a single state can miss defects related to currency, dates and times, data relationships, business states, null values, or boundary data.

This lesson belongs to the module **Automating Contract Testing in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract**. The focus is on selecting intentional sample data for integration interactions, keeping the data deterministic and easy to isolate, and avoiding production data or overly simplistic synthetic fixtures in tests.

After this lesson, you will be able to:

- Identify which data truly represents the consumer's integration needs.
- Distinguish between **test fixture**, **provider state**, **Pact example**, and **matching rule**.
- Choose meaningful sample values for data types, business rules, and API boundaries.
- Create a dataset small enough to understand yet diverse enough to detect compatibility defects.
- Use builders/factories in Java to create consistent fixtures for Pact provider tests.
- Isolate data across interactions, test cases, and CI workers.
- Avoid relying on production data, uncontrolled random data, or fixtures that only match mocks.
- Combine contract tests with unit, repository, and integration tests to verify both data shape and semantics.

## 1. Why Does Sample Data Determine Contract Test Quality?

Suppose Checkout calls Pricing to fetch the price of a product. A Pact interaction might describe:

~~~http
GET /api/v1/prices/sku-42 HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND",
  "available": true
}
~~~

If the provider state always seeds a single record with a simple SKU, a positive integer price, and availability set to true, the test may PASS while the provider still has bugs in scenarios the consumer actually encounters:

- Zero price for a free product.
- Large price near numeric type limits.
- SKU with uppercase letters, hyphens, or maximum length.
- Unavailable product.
- Currency other than VND.
- Non-existent product.
- Price with an effective timestamp or promotional campaign.
- Data related to a tenant, region, or catalog.

A good sample dataset does not need to mirror all of production. It needs to represent **the exact conditions and values the consumer depends on at the integration boundary**.

Overly simplistic data creates a false sense of security. Overly complex data makes tests hard to understand, slow, and prone to coupling. The goal is a set of examples that are **intentional, deterministic, minimal, and sufficient to distinguish important cases**.

## 2. Four Related but Distinct Components

| Component | Role | Example |
| --- | --- | --- |
| **Pact example** | Concrete values illustrating the interaction's request/response | SKU sku-42, price 199000, currency VND |
| **Matching rule** | Defines how the verifier accepts actual values | priceMinor must be an integer |
| **Provider state** | Puts the provider into the condition required to handle the request | SKU sku-42 exists and has price 199000 VND |
| **Test fixture** | Data/objects created in tests to set up the state | PriceEntity saved in the test database |

Do not conflate them:

- A Pact example is the data the consumer uses to express expectations.
- A matching rule determines the **strictness** of matching.
- A provider state describes the business precondition before the interaction.
- A fixture is how the state is implemented in the test.

For example, the Pact requires the price to be an integer, the provider state seeds price 199000, and the repository fixture creates the corresponding entity. If the fixture seeds 199000 but the service returns 0, provider verification must detect it according to the chosen matcher/expectation.

### 2.1. Examples and Matchers Serve Different Purposes

A numeric type matcher:

~~~java
new PactDslJsonBody()
    .numberType("priceMinor", 199000);
~~~

has 199000 as an example, but its primary purpose is to require the actual value to belong to the numeric type supported by the matcher. It **does not by itself require** the actual value to equal 199000.

If the consumer depends on the exact price in that test scenario, use the appropriate exact expectation:

~~~java
new PactDslJsonBody()
    .numberValue("priceMinor", 199000);
~~~

Specific matcher/API names depend on the Pact JVM DSL version. Verify the DSL in use and the semantics of its matchers. The key is not to look at an example and infer a constraint that the matcher does not enforce.

## 3. Start from Integration Needs, Not from Existing Fixtures

Before creating data, read the interaction from the consumer's perspective:

1. Which inputs does the consumer send?
2. Which fields does the consumer read in the response?
3. Does the consumer depend on exact values or only types/formats?
4. Are there states that change the HTTP status or response shape?
5. Does the data have associated rules such as currency units, timezone, tenant, or access permissions?
6. Which fields can be absent, null, or carry boundary values?
7. Which cases does the consumer need to handle differently?

For example, Checkout only displays the price and currency. It does not care which table Pricing stores the price in or which cache it uses. The Pact does not need to contain internal database data; the provider state needs to seed enough data for Pricing to produce the appropriate response.

### 3.1. Mapping Needs → Data

| Checkout's Need | Sample Data to Include | Evidence to Gather |
| --- | --- | --- |
| Display the correct SKU | Concrete SKU in valid format | Response preserves the exact identifier |
| Display price | Integer in minor units | Correct type and/or value |
| Display currency | Supported currency code | Exact code or agreed format |
| Hide out-of-stock products | Availability false | Field/status accurately reflects state |
| Handle non-existent SKU | No record present | Appropriate status/error response |
| Display promotional price | Original price, discount, and final price | Clear price semantics and relationships |
| Filter by tenant | Records belonging to specific tenant | No data leakage from other tenants |

This table helps select data based on **consumer behavior** rather than copying the provider's entire database schema.

## 4. Representative Data Is Not Production Data

There are three common data sources:

### 4.1. Synthetic Data Generated by Tests

Example:

~~~text
sku = sku-42
priceMinor = 199000
currency = VND
available = true
~~~

This is usually a good choice for Pact provider states because:

- It can be recreated in any environment.
- It contains no real personal information.
- Expected values are easy to know.
- It is easy to reset after an interaction.
- Edge cases can be crafted intentionally.

### 4.2. De-identified Snapshots

A realistic dataset may be needed to test complex mappings or multi-table relationships. In that case, there must be a de-identification process, access controls, retention limits, and sensitive data reviews.

A de-identified production snapshot may still contain inferable sensitive information, identifying keys, or attribute combinations capable of re-identification. **Do not assume renaming customers provides full anonymization.**

For routine contract tests, large snapshots are usually unnecessary. Prefer small, synthetic fixtures with a clear purpose.

### 4.3. Random Data

Random data can help property-based testing or fuzzing, but it is not a good default for fixed Pact interactions.

If using random data:

- Seed the random generator for reproducibility.
- Log the seed when a test fails.
- Do not let random values enter Pact publication in a way that changes the contract on every build.
- Keep matching rules aligned with acceptable variation.
- Do not use random identifiers that disconnect the provider state from the request.

**Pact requires stable interactions that can be saved, published, and re-verified.** Uncontrolled randomness breaks reproducibility.

## 5. Selecting Values by Data Type and Business Semantics

### 5.1. Identifier Strings

Do not always use abc or 1 for every ID. Choose strings that reflect realistic formats:

~~~text
sku-42
order-2026-0042
tenant-hcm-01
partner_acme_01
~~~

If the system allows uppercase letters, underscores, or Unicode, decide whether the consumer depends on those forms. If only one format is supported, the Pact example and validation should reflect the valid format.

A dataset might include:

| Case | Example | Purpose |
| --- | --- | --- |
| Common ID | sku-42 | Normal flow |
| ID near max length | sku- plus long valid identifier string | Input limits |
| ID with uppercase | SKU-42 | Check case-sensitivity rules if applicable |
| Non-existent ID | sku-missing | Not-found branch |
| Malformed ID | sku 42 | Validation if the API defines a contract for this error |

Do not put all of these into a single interaction. Each interaction should represent a distinct meaningful scenario.

### 5.2. Monetary Amounts and Quantities

Currency requires consistent units. For example, priceMinor is the minor unit according to the API convention:

~~~json
{
  "priceMinor": 199000,
  "currency": "VND"
}
~~~

Do not use 1990.00 when the contract specifies integer minor units. Common mistakes:

- Confusing major units with minor units.
- Using floating-point for money.
- Rounding in one layer but not another.
- Using the same numeric amount across currencies with different decimal places.
- Failing to test zero prices or prices near limits.

In Java, monetary logic should typically use BigDecimal in domain/persistence when decimal precision is needed, then convert to integer minor units using an explicit convention:

~~~java
long toMinorUnits(BigDecimal amount, int scale) {
    return amount.movePointRight(scale).longValueExact();
}
~~~

This snippet is illustrative; scale must follow currency/domain rules and must not assume every currency has the same number of decimal places.

The dataset should reflect the cases the consumer must handle:

- Standard positive price.
- Zero price if permitted by business rules.
- Promotional price equal to original price.
- Promotional price lower than original price.
- Price near the allowed upper limit.
- Invalid values such as negative amounts if the API rejects them.

### 5.3. Dates, Times, and Timezones

Dates and times are a common source of defects when test data only uses dates without timezones.

For example, an API returns an ISO-8601 timestamp:

~~~json
{
  "effectiveAt": "2026-12-12T09:30:00+07:00"
}
~~~

Determine what the consumer needs:

- UTC instant or local date-time?
- Must the offset be preserved?
- Is the expiration date inclusive or exclusive?
- Is the exact boundary timestamp still valid?
- Do the server and consumer use different timezones?

Representative data should include at least:

- A normal timestamp.
- A timestamp in a different offset if supported by the API.
- Cases immediately before, exactly at, and immediately after the effective boundary if the consumer branches on time.
- A case where the field is omitted/null if permitted by the contract.

Do not use now() as a fixture if the test depends on the exact value. Current time causes results to vary by date and timezone. Use a fixed clock or fixed timestamp in the provider state.

### 5.4. Booleans and States

A fixture with only available=true cannot test how the consumer handles false. Create meaningful states:

| State | Data | Consumer Expectation |
| --- | --- | --- |
| Available | available=true | Can be added to cart |
| Unavailable | available=false | Display out of stock |
| Suspended | Status SUSPENDED if the API has this enum | Disallow transactions |
| Unknown status | New unrecognized value | Fallback or safe handling |

Do not invent states that do not exist in the domain just to increase coverage. Data must reflect the contract and real business rules.

### 5.5. Null, Omitted, and Empty

These three cases are not synonymous:

~~~json
{}
~~~

~~~json
{ "description": null }
~~~

~~~json
{ "description": "" }
~~~

A consumer may interpret them as:

- Omitted: the provider did not supply the information.
- Null: the information is known to be absent or undetermined, depending on semantics.
- Empty string: the field is present with an empty value.

If the consumer only relies on description when it has content, define the contract for all three states. Do not let a fixture builder default everything to an empty string, as that can produce behavior different from production.

## 6. Relational Data: Modeling Invariants Correctly

Many API responses are not standalone objects. An order has line items, addresses, payments, and shipping. Fixtures must preserve valid relationships.

Example:

~~~json
{
  "orderId": "order-42",
  "currency": "VND",
  "items": [
    {
      "sku": "sku-42",
      "quantity": 2,
      "unitPriceMinor": 199000,
      "lineTotalMinor": 398000
    }
  ],
  "totalMinor": 398000
}
~~~

Invariants:

- quantity must be positive.
- lineTotalMinor = quantity × unitPriceMinor according to rounding rules.
- totalMinor equals the sum of line items plus/minus domain adjustments.
- Line item currencies must match the order currency.
- The SKU must exist in the catalog if the state requires a valid product.

An inconsistent fixture — such as quantity 2, unit price 199000, but line total 1000 — can make the provider state unrealistic. It may be useful for a dedicated validation-error test, but it should not be the default fixture for a success flow.

### 6.1. Relational Data in Provider States

If Pricing reads PriceEntity and CatalogEntity, the provider state needs to create valid relationships:

~~~java
@State("sku-42 has a VND price")
void skuHasPrice() {
    CatalogEntity catalog = catalogRepository.save(
        new CatalogEntity("catalog-main", "VND")
    );

    priceRepository.save(
        new PriceEntity(
            "sku-42",
            catalog,
            new BigDecimal("1990.00"),
            true
        )
    );
}
~~~

This code is illustrative; entities, constructors, and scale depend on the project. What matters is that the state creates enough data for the real processing path to run. Mocking PriceRepository to return an invalid entity may miss constraints or mapping bugs.

### 6.2. Creating Scenario-Based Datasets

Name states after business conditions, not after how data is stored:

Good:

~~~text
"sku-42 has an available VND price"
"order-42 contains two valid items"
"customer has no active subscription"
~~~

Unclear:

~~~text
"insert row 1"
"table price has three records"
"mock repository returns object"
~~~

A provider state describes **the initial precondition of the interaction**. Insert statements, transactions, or mocks are internal test implementation details.

## 7. Choosing a Small Dataset with Meaningful Coverage

Hundreds of fixtures per Pact are unnecessary. Categorize using **equivalence partitions** and boundary conditions.

Example for a price lookup endpoint:

| Data Group | Example | Goal |
| --- | --- | --- |
| Happy path | Existing SKU, positive price, available | Verify primary interaction |
| Valid boundary value | Price 0 if allowed by domain | Protect zero-value handling |
| Valid large value | Price near API limit | Catch overflow/serialization issues |
| Not found | SKU with no record | Status/error behavior |
| Unavailable | Existing SKU but disabled | Distinguish not found from unavailable |
| Invalid input | Invalid SKU format | Validation behavior |
| Optional field | Description omitted/null | Optional semantics |
| Locale/currency | VND or other supported currency | Units and formatting |

Each group only needs enough examples to prove the behavior. Do not multiply every combination of all fields if they do not create new business branches.

### 7.1. Avoiding Combinatorial Explosion

Suppose a response has:

- 3 currencies.
- 4 availability states.
- 5 price boundaries.
- 3 description states.
- 4 customer segments.

The full Cartesian product is 720 cases. Not all of them need separate Pact interactions.

Select based on:

1. Cases where the consumer actually branches.
2. Cases with high risk of breaking integration.
3. Boundary values for types/formats.
4. Field pairs with related invariants.
5. Cases needed to protect compatibility between old and new versions.

Broad combinations can be covered by unit/property-based tests or data-driven tests at the appropriate layer. Pact focuses on **the interactions the consumer needs the provider to satisfy**.

## 8. Matching Rules Must Reflect Data Semantics

Matchers that are too loose can allow invalid data; matchers that are too strict can lock the provider to unimportant fixture values.

| Expectation Type | Example | When Appropriate |
| --- | --- | --- |
| Exact value | currency = VND | Consumer depends on the specific value in the scenario |
| Type matcher | priceMinor is integer | Consumer only needs a numeric type |
| Regex | SKU matches pattern | Consumer accepts a defined set of formats |
| Array matcher | Elements share similar structure | Consumer needs a list with an element schema |
| Date/time matcher | Timestamp matches format | Consumer depends on time format |
| Null/optional rule | Field may be null or absent per contract | Optional semantics have been defined |

Pact DSL example:

~~~java
PactDslJsonBody body = new PactDslJsonBody()
    .stringValue("sku", "sku-42")
    .numberType("priceMinor", 199000)
    .stringValue("currency", "VND")
    .booleanType("available", true);
~~~

If currency is significant because the consumer uses it to format money, an exact value VND makes sense. If the consumer handles multiple currencies and only requires a valid code, a broader matcher may be more suitable, accompanied by additional business/format tests for the supported currency set.

### 8.1. Example of an Insufficiently Strong Matcher

If you use:

~~~java
.numberType("totalMinor", 398000)
~~~

the provider could return 0 and still satisfy the numeric type rule. If the consumer requires the exact total in this scenario, use an exact expectation or a separate business test that verifies the formula.

Conversely, using exact priceMinor=199000 across all consumer Pacts can cause a valid price change to break the contract even though the consumer only needs an integer. Choose strictness based on **what the consumer actually cares about**, not whichever price happens to be in the fixture.

### 8.2. Matchers Do Not Automatically Check Cross-Field Relationships

Matchers for quantity, unitPriceMinor, and lineTotalMinor can check the type or sample value of each field, but they cannot automatically infer:

~~~text
lineTotalMinor == quantity * unitPriceMinor
~~~

This invariant requires a unit/business test or a scenario-specific expectation. Fixture data should remain consistent so the provider state represents business reality, while calculation logic is tested at the appropriate layer.

## 9. Designing Fixture Builders in Java

A good fixture builder allows reusing meaningful defaults while letting each test override only the relevant fields.

Example:

~~~java
public final class PriceFixture {

    private String sku = "sku-42";
    private long priceMinor = 199000L;
    private String currency = "VND";
    private boolean available = true;

    public static PriceFixture standard() {
        return new PriceFixture();
    }

    public PriceFixture withSku(String value) {
        this.sku = value;
        return this;
    }

    public PriceFixture withPrice(long value) {
        this.priceMinor = value;
        return this;
    }

    public PriceFixture withCurrency(String value) {
        this.currency = value;
        return this;
    }

    public PriceFixture unavailable() {
        this.available = false;
        return this;
    }

    public PriceEntity toEntity() {
        return new PriceEntity(
            sku, priceMinor, currency, available
        );
    }
}
~~~

Usage:

~~~java
PriceEntity price = PriceFixture.standard()
    .withSku("sku-42")
    .withPrice(199000L)
    .withCurrency("VND")
    .toEntity();

repository.save(price);
~~~

A fixture builder helps when:

- Default values represent a valid happy path.
- Tests only override fields that need to change.
- Named scenarios such as unavailable, freeProduct, or expiredPrice can be created.
- Fixture structure changes in one place, reducing duplication.
- Tests read like business intent rather than long lists of constructor arguments.

### 9.1. Do Not Turn Builders into a Complex Data Framework

Avoid builders with dozens of unused options, hidden logic that auto-populates multiple tables, or automatic calls to external services. When a fixture is harder to understand than the scenario under test, it has gone too far.

A practical principle:

- Builders construct the required objects or data.
- Provider states orchestrate setup for the interaction.
- Test repositories/databases persist fixtures when needed.
- Cleanup removes only the resources created by setup.
- Test assertions verify observable outcomes.

### 9.2. Scenario Names Should Express Business Meaning

~~~java
@State("sku-42 is available for checkout")
void availableSku() {
    priceFixtureRepository.resetSku("sku-42");
    priceFixtureRepository.save(
        PriceFixture.standard().toEntity()
    );
}

@State("sku-99 exists but is unavailable")
void unavailableSku() {
    priceFixtureRepository.resetSku("sku-99");
    priceFixtureRepository.save(
        PriceFixture.standard()
            .withSku("sku-99")
            .unavailable()
            .toEntity()
    );
}
~~~

State names must match the provider state in the Pact exactly. Repository helpers here are project abstractions, not Pact APIs.

## 10. Determinism and Reproducibility of Fixtures

A contract test should produce repeatable results when run:

- On a developer's machine.
- On another CI worker.
- When retried after an infrastructure failure.
- When the verifier fetches the same Pact on a different day.

Avoid:

- Using the current date/time directly.
- Using unseeded random UUIDs inside exact matchers.
- Relying on auto-increment IDs from a pre-populated database.
- Depending on interaction execution order.
- Reading a production or shared staging record that may be modified.
- Calling an external service to obtain fixture values.
- Choosing data based on the runner's timezone.

### 10.1. Using a Fixed Clock

For example, a domain service can accept a Clock:

~~~java
@Bean
Clock contractTestClock() {
    return Clock.fixed(
        Instant.parse("2026-12-12T02:30:00Z"),
        ZoneOffset.UTC
    );
}
~~~

In the real application, the clock can be configured differently; the test profile uses a fixed clock so provider states evaluate consistently. Do not use wall-clock time for interactions with expiration conditions if deterministic results are required.

### 10.2. Stable Fixture Identifiers Without Contention

SKU sku-42 is readable and works well for a dedicated test database. If multiple CI workers share a database, the same SKU can cause collisions. In that case:

- Use a separate database/schema per job.
- Or namespace IDs by run/worker if both the request and state can share that ID.
- Use transactions/cleanup appropriate for the actual threads and connections.
- Do not change the ID only in the seed while forgetting to update the ID in the Pact request.

For published Pact artifacts, example data in the contract must remain stable. The provider state can map that state to an isolated fixture inside the verifier environment.

## 11. Isolating Data Between Interactions

The provider verifier may execute multiple interactions, sometimes in a different order or in parallel depending on the runner/configuration. One interaction must not depend on data from a previous interaction.

Risk example:

~~~text
Interaction A:
  seed sku-42 available

Interaction B:
  expects sku-42 missing
~~~

If A's cleanup fails, B may receive 200 instead of 404. Conversely, if B deletes shared data while A is running, A may fail intermittently.

Rules:

1. Each provider state must prepare all of its own required data.
2. Setup must be idempotent: running it multiple times leaves the system in the same state.
3. Cleanup must only delete data created by the test.
4. Do not rely on interaction order.
5. Separate databases/schemas or namespaces when running in parallel.
6. Do not assume a rollback on the test thread will roll back the HTTP server thread's transaction.
7. Reset caches, message stubs, and external fakes alongside the database when they affect responses.

### 11.1. Setup Before, Cleanup After

A helper can make the lifecycle explicit:

~~~java
final class ContractPriceFixture {

    private final PriceRepository repository;

    ContractPriceFixture(PriceRepository repository) {
        this.repository = repository;
    }

    void reset(String sku) {
        repository.deleteBySku(sku);
    }

    void seedAvailableVndPrice(String sku, long priceMinor) {
        reset(sku);
        repository.save(
            new PriceEntity(sku, priceMinor, "VND", true)
        );
    }

    void cleanup(String sku) {
        reset(sku);
    }
}
~~~

Provider state:

~~~java
@State("sku-42 has an available VND price")
void seedPrice() {
    fixture.seedAvailableVndPrice("sku-42", 199000L);
}
~~~

Cleanup should be invoked through the lifecycle supported by the test framework, even when verification fails. If cleanup can fail, log enough detail to detect leaked fixtures; do not swallow errors and continue running subsequent states on indeterminate data.

## 12. Test Data and Privacy

Contract tests are often executed in many places: developer laptops, CI runners, verifier environments, and sometimes partner systems. Sample data must be safe to publish or retain long-term alongside Pacts.

Do not use:

- Real customer emails, phone numbers, or addresses.
- Access tokens, session cookies, or API keys.
- Real card numbers or payment details.
- Home addresses or personally identifiable identifiers.
- Data that can reconstruct an identity when combined with public sources.
- Verbatim production log contents copied into Pact examples.

Use structurally valid synthetic data:

~~~json
{
  "customerId": "customer-test-42",
  "email": "checkout-test@example.invalid",
  "displayName": "Test Customer",
  "orderId": "order-test-2026-0042"
}
~~~

The .invalid domain is reserved to be non-resolvable; do not use this email to send real messages. If tests require formatted addresses or phone numbers, choose values reserved for testing according to organizational conventions.

**Pacts may be published to a Broker and stored as long-lived artifacts.** Therefore, treat every example in a contract as data that could propagate outside the test runner.

## 13. When to Use Synthetic Fixtures, Snapshots, or Mocks?

| Data Generation Approach | Suitable When | Limitations |
| --- | --- | --- |
| Small synthetic fixture | Provider state, happy path, boundary, and error scenarios | Invariants must be maintained manually |
| De-identified snapshot | Complex mapping or realistic structures | Heavy; requires privacy review and lifecycle management |
| Mock/stub dependency | Isolating downstream dependencies outside the contract boundary | Does not verify real adapters if mocked too deeply |
| Testcontainers database | Repositories, SQL, migrations, and transactions | Slower than in-memory tests |
| Property-based data | Finding defects across wide input combinations | Needs seeds/shrinking and should not make Pact artifacts unstable |
| Static Pact example | Contract must be stable and easy to review | One example does not represent the entire domain |

A balanced approach:

- Pact consumer tests use small, stable examples and matchers reflecting consumer needs.
- Provider verification uses synthetic fixtures to establish conditions for the real implementation.
- Repository/integration tests use production-compatible databases when persistence carries risk.
- Unit/property-based tests verify broad value ranges and invariants.
- Adapter tests use WireMock/MockWebServer for HTTP dependencies when needed.

## 14. Combining Pact with Spring Cloud Contract

Both Pact and Spring Cloud Contract can participate in contract testing workflows in Java/Spring systems, though their workflows and contract descriptions differ.

- With **Pact**, the consumer typically generates the Pact from interactions the client needs; provider verification uses provider states to set up data.
- With **Spring Cloud Contract**, the contract DSL can describe request/response or message interactions and generate tests/stubs according to project configuration.
- In both tools, sample data must reflect meaningful scenarios and be reliably reproducible.
- Generated stubs do not replace provider integration tests when the goal is to verify real databases, mappings, or business logic.

A Spring Cloud Contract contract may contain a fixed response sample:

~~~groovy
response {
    status OK()
    headers {
        contentType(applicationJson())
    }
    body(
        sku: "sku-42",
        priceMinor: 199000,
        currency: "VND"
    )
}
~~~

This is a simplified DSL example; exact syntax depends on the version and contract type. The value 199000 must be interpreted in the defined currency unit. If a stub only returns this data, the consumer can test parsing, while the provider still needs tests proving its logic builds the response from real data.

Do not reuse an existing fixture merely because it is convenient if it does not represent consumer needs. Sharing fixture helpers across multiple test suites is only useful when it clarifies invariants without introducing unnecessary coupling.

## 15. Complete Example: Selecting Fixtures for Three Interactions

Checkout requires three behaviors:

1. Read the price of an available product.
2. Read a non-existent SKU.
3. Read a product that exists but is unavailable.

### 15.1. Sample Data

| Scenario | SKU | Price | Currency | Available | Result |
| --- | --- | ---: | --- | --- | --- |
| Available price | sku-42 | 199000 | VND | true | 200 + PriceResponse |
| Missing SKU | sku-missing | — | — | — | 404 + error body |
| Unavailable product | sku-99 | 199000 | VND | false | 200 or specified status |

Do not assume unavailable must return 404. If the API distinguishes "product exists but out of stock" from "does not exist," the contract must preserve those semantics.

### 15.2. Provider State

~~~java
@State("sku-42 has an available VND price")
void availablePrice() {
    fixture.seedAvailableVndPrice("sku-42", 199000L);
}

@State("sku-missing does not exist")
void missingSku() {
    fixture.reset("sku-missing");
}

@State("sku-99 exists but is unavailable")
void unavailablePrice() {
    fixture.seedUnavailableVndPrice("sku-99", 199000L);
}
~~~

seedUnavailableVndPrice is a project-defined helper. Each state has a descriptive condition name and independently puts the data into the required state.

### 15.3. Consumer Pact Interactions

Conceptual example:

~~~java
@Pact(consumer = "checkout", provider = "pricing")
RequestResponsePact availablePrice(PactDslWithProvider builder) {
    return builder
        .given("sku-42 has an available VND price")
        .uponReceiving("checkout reads an available price")
        .path("/api/v1/prices/sku-42")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "sku-42")
            .numberValue("priceMinor", 199000)
            .stringValue("currency", "VND")
            .booleanValue("available", true))
        .toPact();
}
~~~

The remaining interactions describe the corresponding requests and responses/errors per the API. Each scenario should only be added to the Pact when the consumer depends on that behavior or needs compatibility protection.

### 15.4. Why Not Combine Everything into One Pact Body?

A body can contain multiple examples across different states, but a Pact interaction represents a single concrete situation. Splitting interactions helps:

- Keep provider states easy to understand.
- Pinpoint which scenario failed when verification errors occur.
- Match each scenario with the right matchers.
- Avoid creating responses that simultaneously contain data and represent not-found.
- Run and isolate fixtures independently.

## 16. Diagnosing Unrepresentative Fixtures or Unstable Verification

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Pact PASSes but fails with real data | Fixture only contains a simple happy path | Add meaningful scenarios and integration tests |
| Provider verification alternates PASS and FAIL | Shared data or random/time dependency | Deterministic fixtures, reset/seed, and fixed clock |
| Test fails due to unique constraint | Fixture IDs collide across CI workers | Separate database/schema or namespace |
| Response price is wrong yet Pact PASSes | Matcher only checks type | Exact expectation when consumer depends on price; add business tests |
| Production responses have null but fixture is always non-null | Missing optional/null scenario | Add cases following API semantics |
| Provider state cannot find record | Setup uncommitted or wrong transaction | Check transaction/thread and persistence |
| State A affects State B | Missing cleanup or order dependency | Idempotent setup, cleanup by fixture ownership |
| Snapshots make Pact hard to review | Data too large with unrelated fields | Shrink fixtures to consumer needs |
| Test exposes personal data | Production payloads copied into examples | Replace with synthetic data and audit artifacts |
| Consumer strict on new fields | Unknown-field policy untested | Test real parser/client against extended responses |
| New enum value causes failure | Fixture only uses common enum values | Add unknown/fallback scenario if consumer needs it |
| Timestamp shifts by timezone | Using system clock/local timezone | Fixed clock, ISO-8601 with explicit offset |

## 17. Workflow for Choosing Sample Data for a New Interaction

Apply this short workflow when designing a Pact:

1. **Write consumer behavior:** specify what request the consumer sends and which fields it reads.
2. **Identify scenarios:** happy path, not found, unavailable, optional fields, or boundaries the consumer must distinguish.
3. **Choose representative values:** realistic ID format, numbers in correct units, fixed timestamps, valid enums.
4. **List invariants:** relationships among quantity/price/total, currency, tenant, status, or time.
5. **Select matchers:** exact when the consumer depends on the value; type/regex when accepting a range of values.
6. **Design provider states:** describe business conditions without tying state names to database details.
7. **Create deterministic fixtures:** seed exact data, idempotently, with cleanup.
8. **Run consumer tests:** ensure Pacts are generated from client behavior with stable examples.
9. **Run provider verification:** call the real provider implementation across the boundary without mocking the response-building logic itself.
10. **Add complementary tests:** unit/business, repository, schema, serialization, or adapter tests where data touches risks outside Pact.
11. **Check privacy:** keep production data and secrets out of Pacts.
12. **Review readability:** reviewers must understand what the fixture represents and why matchers have their chosen strictness.

~~~mermaid
flowchart TD
    A["Consumer need"] --> B["Scenario and invariants"]
    B --> C["Representative example values"]
    C --> D["Pact matching rules"]
    C --> E["Provider state + fixture"]
    E --> F["Run real provider verification"]
    D --> F
    F --> G{"Evidence sufficient?"}
    G -- "No" --> H["Add targeted scenario or complementary test"]
    H --> B
    G -- "Yes" --> I["Publish Pact / verification with immutable versions"]
~~~

## 18. Pre-Merge Fixture Review Checklist

### Data Semantics

- [ ] Every sample value has a reason tied to a consumer need.
- [ ] IDs and formats resemble real API conventions.
- [ ] Monetary amounts, units, and currencies are consistent.
- [ ] Timestamps have explicit timezone/offset and do not rely on the current clock.
- [ ] Null, omitted, empty, and default are distinguished.
- [ ] Enums/statuses represent all branches the consumer handles.
- [ ] Relationships across entities and derived fields preserve invariants.
- [ ] Error/boundary cases are included where the consumer distinguishes them.

### Fixture Quality

- [ ] Data is small, readable, and free of unnecessary extra fields.
- [ ] Fixtures have scenario names expressed in business language.
- [ ] Setup is deterministic and idempotent.
- [ ] Cleanup removes only data created by the test.
- [ ] No dependence on interaction order.
- [ ] No collisions across CI workers or parallel tests.
- [ ] No personal data, tokens, or unprocessed production snapshots.

### Pact and Provider Verification

- [ ] Examples are not confused with matchers.
- [ ] Matchers reflect what the consumer truly depends on.
- [ ] Provider states establish conditions rather than stubbing full responses.
- [ ] Provider implementation executes across the boundary under verification.
- [ ] Consumer Pact and provider verification are tagged with immutable versions.
- [ ] Business invariants beyond matchers have complementary tests.

## 19. Practical Exercise

You need to create a Pact for Checkout calling Pricing:

~~~text
GET /api/v1/prices/{sku}

Success response:
  sku
  priceMinor
  currency
  available
~~~

### Part A — Design Representative Data

1. Choose one happy-path SKU, one non-existent SKU, and one existing but unavailable SKU.
2. Provide price and currency using the agreed units.
3. Add a zero-price case if permitted by the domain and a large-price case near limits.
4. Define null/omitted behavior for an optional field if the consumer depends on it.
5. Write invariants for price, quantity, currency, and availability.

### Part B — Pact and Provider State

6. Write the happy-path interaction with appropriate matcher strictness.
7. Write separate not-found and unavailable interactions if the consumer handles them differently.
8. Name provider states after scenarios rather than table names.
9. Use a Java fixture builder to create data and perform idempotent cleanup.
10. Run provider verification against a test database or appropriate dependency boundary.
11. Intentionally alter a response value or delete a fixture to observe matcher detection.

### Part C — Stability and Safety

12. Run tests twice and reverse interaction order; results must remain identical.
13. Run two workers in parallel or simulate separate databases; no fixture collisions may occur.
14. Change the system clock while keeping the test clock fixed; time-based responses must remain deterministic.
15. Verify Pact examples contain no personal data, tokens, or production data.
16. Document which tests prove the contract, which prove business invariants, and which prove persistence.

**Completion criteria:** sample data clearly represents consumer needs, matchers are intentional, provider states are reproducible, interactions are independent, and no sensitive data enters the Pact.

## Summary

**Good sample data starts from the consumer's integration needs.** Choose meaningful values for IDs, money, dates/times, states, nullability, and data relationships; define sufficiently strict matchers; and use provider states to establish business conditions with small, synthetic, deterministic fixtures. Pact examples, matchers, provider states, and fixtures play distinct roles, so coordinate them rather than letting a single mock response represent every layer. Combining provider verification with unit, repository, serialization, and integration tests catches both contract defects and data bugs that a simple happy-path interaction would miss.
