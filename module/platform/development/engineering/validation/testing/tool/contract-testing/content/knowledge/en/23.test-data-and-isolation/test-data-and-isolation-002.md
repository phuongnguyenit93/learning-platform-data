# Fixing Example Values for Reproducible and Reviewable Contracts

## 1. Goal and Context

A contract test needs example data to describe the requests, responses, or messages a consumer uses. If every test run generates a random ID, current timestamp, arbitrary amount, or different element order, the pact file can change even when the contract has not changed. Reviewers struggle to distinguish real schema changes from data noise, and provider verification is harder to reproduce when a failure only occurs with one random value.

**Fixing example values** means selecting representative, stable, meaningful values so consumer tests produce the same contract artifact whenever contract requirements are unchanged. This makes it easier to:

- Compare pacts across commits.
- Focus diff reviews on contract changes.
- Reproduce failures with the same inputs.
- Write independent provider states and fixtures.
- Keep production data and personal information out of pacts.

However, fixed example values **do not mean every actual value must equal that example**. In Pact, distinguish between an **example value** (sample data) and a **matching rule** (rules accepting real provider values). For instance, eventId can always be evt-1001 in consumer tests while the matcher only requires the provider to produce a valid string. Conversely, eventType may need to equal OrderPlaced because the consumer dispatches handlers based on that value.

This lesson belongs to the **Test Data and Isolation** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module. The module covers practical contract testing automation in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract, from consumer interactions to provider verification, version management, data isolation, and CI/CD. This lesson focuses on choosing stable example data so contracts are **reproducible, readable, reviewable, and verifiable**.

After this lesson, you will be able to:

1. Distinguish example values, matchers, and fixture data.
2. Choose meaningful, stable example values free of sensitive data.
3. Prevent random IDs, current timestamps, or environment data from polluting pact diffs.
4. Use Pact DSL/JUnit 5 in Java to express sample values and matching rules.
5. Create reproducible, isolated fixtures/provider states across tests.
6. Know when to check equality, type, regex, format, or collection matchers.
7. Design a review process that identifies real contract changes.

## 2. Why Should Example Values Be Stable?

Suppose a consumer test creates this request:

~~~json
{
  "orderId": "order-8f2c91",
  "customerId": "customer-3a81",
  "requestedAt": "2026-12-12T11:25:31.482Z",
  "items": [
    {"sku": "SKU-123", "quantity": 2}
  ]
}
~~~

On the next run, the test generates:

~~~json
{
  "orderId": "order-b7d102",
  "customerId": "customer-c092",
  "requestedAt": "2026-12-12T11:28:09.013Z",
  "items": [
    {"sku": "SKU-123", "quantity": 2}
  ]
}
~~~

If the pact DSL checks equality across all fields, the diff reports changes in orderId, customerId, and requestedAt even though the consumer still sends the same structure. Reviewers must inspect every line to confirm the schema did not change. If the build publishes a new pact after every test run, the Broker may store many different artifacts solely due to random values.

A more stable example:

~~~json
{
  "orderId": "ORD-TEST-1001",
  "customerId": "CUS-TEST-42",
  "requestedAt": "2026-12-12T10:15:30Z",
  "items": [
    {"sku": "SKU-123", "quantity": 2}
  ]
}
~~~

With fixed sample values, the same test and contract definition produce easily comparable artifacts. If the consumer truly requires orderId to follow a specific pattern or timestamp to follow RFC 3339, matchers can describe the format instead of forcing the provider to return the exact sample value.

### Common Sources of Noise

| Data Source | Symptom of Instability | Common Remedy |
| --- | --- | --- |
| Random UUID | Different ID on every run | Use a fixed example ID; matcher checks type/pattern. |
| Current clock | Timestamp changes over time | Use a fixed Clock or sample timestamp. |
| Random number | Fluctuating quantities/values | Use intentional fixtures; match by type and value range if needed. |
| Database-generated ID | ID depends on insert order | Use deterministic fixture IDs or map results. |
| Unordered map | Output diffs shift | Use ordered structures when order matters; do not rely on JSON key order if the contract does not require it. |
| Environment-sourced lists | Elements vary with live data | Build small, stable collection fixtures. |
| Runner locale/timezone | Dates, decimals, or text differ | Lock locale/timezone in tests. |

## 3. How Example Values, Matching Rules, and Fixtures Differ

Three concepts are often lumped together:

| Concept | Role | Example |
| --- | --- | --- |
| **Example value** | Sample value written into the pact to illustrate the interaction and supply data to the consumer test. | orderId = ORD-TEST-1001. |
| **Matching rule** | Defines how much the real provider is allowed to differ from the example. | orderId must be a string; eventType must equal OrderPlaced. |
| **Fixture/test data** | Data setting up application state to run consumer/provider tests. | Order in the test database has ID ORD-TEST-1001. |

Examples and fixtures often use the same values for clarity, though they do not always have to match. A provider state can create an order fixture with its own ID, then an event factory produces a message; the matcher allows dynamic IDs. If consumer logic checks a specific ID, the fixture and example should be explicitly linked.

### Example: Same Field, Different Matchers

~~~text
eventType:
  example = OrderPlaced
  matcher = equality
  reason = consumer dispatches by event type

eventId:
  example = evt-1001
  matcher = string type or UUID pattern
  reason = value changes per event

occurredAt:
  example = 2026-12-12T10:15:30Z
  matcher = timestamp format
  reason = actual occurrence time varies
~~~

If every field uses equality, the contract easily becomes overly rigid. If every field uses a type matcher, the contract may become too loose and fail to protect discriminators, enums, or business units.

## 4. Principles for Choosing Sample Values

A good sample value should satisfy these criteria:

1. **Stable:** independent of time, random generators, runner host, or test order.
2. **Meaningful:** reviewers recognize it as an order ID, SKU, currency, or event type.
3. **Representative:** reflects the exact format and data type the consumer uses.
4. **Safe:** never uses real tokens, emails, phone numbers, addresses, or customer data.
5. **Compact:** contains only enough data to describe the interaction; avoid unnecessarily large fixtures.
6. **Consistent:** the same provider state scenario can be recreated with the same values.
7. **Clear distinction between example and constraint:** do not use equality if the consumer does not require a fixed value.

Examples:

| Field | Recommended Sample Value | Why |
| --- | --- | --- |
| orderId | ORD-TEST-1001 | Has a test prefix, easy to spot in logs. |
| sku | SKU-123 | Short, stable value. |
| currency | VND | Concrete domain value if the consumer processes VND. |
| quantity | 2 | Small, readable integer. |
| eventType | OrderPlaced | Meaningful event classification. |
| occurredAt | 2026-12-12T10:15:30Z | Fixed timestamp with explicit UTC. |
| email | buyer@example.test | Reserved domain for examples/tests, not a real email. |

There is no need to use random UUIDs just to make data look like production. The goal is to illustrate the contract and make tests reproducible, not simulate every detail of a live environment.

## 5. Fixed Values Do Not Mean Equality Matchers

This is the most important point of the lesson.

Pact needs examples to build sample requests/responses/messages. Matching rules determine how real provider values are checked. Example:

~~~java
new PactDslJsonBody()
    .stringValue("eventType", "OrderPlaced")
    .stringType("eventId", "evt-1001")
    .integerType("quantity", 2);
~~~

Meaning:

- eventType must equal OrderPlaced.
- eventId must be a string; the sample value evt-1001 gives the consumer test concrete data.
- quantity must be an integer; the provider can return 1, 2, or another quantity depending on the interaction and business logic.

If stringType on eventId is replaced with stringValue, the provider will be forced to return evt-1001. That is only valid if the consumer actually depends on that value, which is rare for per-event generated IDs.

### Choosing Matchers from Business Questions

| Question | Appropriate Matcher |
| --- | --- |
| Which exact event type does the consumer need? | Equality for eventType. |
| Does the consumer only need a string ID? | String type or regex/pattern. |
| Does the consumer require an integer? | Integer type. |
| Does the consumer require a positive number? | Additional matcher/validation expressing the value domain; a plain type matcher is not enough. |
| Does the consumer require a specific timestamp format? | Appropriate regex/format matcher. |
| Does the consumer expect one of several allowed status codes? | Equality per specific interaction or a matcher/contract expressing the value set per toolchain capabilities. |

**Do not use overly broad matchers just to make tests pass easily.** For example, if a consumer only handles OrderPlaced but eventType uses a string matcher, PaymentCancelled could slip through the contract.

## 6. Fixing Timestamps: Avoiding System Clock Dependencies

A test calling Instant.now() can generate a different payload on every run. If Pact examples pull directly from the system clock, the pact file changes over time.

### Using Fixed Timestamps

~~~java
private static final Instant ORDERED_AT =
    Instant.parse("2026-12-12T10:15:30Z");
~~~

This value has an explicit UTC offset and does not depend on the runner's timezone. Consumer tests can use it as an example; provider states can use the same fixture when equality is needed.

### Injecting Clock in the Application

If application code generates timestamps:

~~~java
public final class OrderTimestampFactory {
    private final Clock clock;

    public OrderTimestampFactory(Clock clock) {
        this.clock = clock;
    }

    public Instant now() {
        return clock.instant();
    }
}
~~~

In production, inject:

~~~java
Clock.systemUTC()
~~~

In tests:

~~~java
Clock.fixed(
    Instant.parse("2026-12-12T10:15:30Z"),
    ZoneOffset.UTC
)
~~~

This allows testing time-dependent logic with a deterministic instant. Do not alter the OS clock; inject the time dependency into the code under control.

### When Should Timestamps Use Matchers Instead of Equality?

If the consumer only parses a valid instant and does not depend on an exact date/time, use a fixed example with a format matcher. If the consumer computes durations, test that behavior in consumer tests with a fixed clock; the provider contract may only protect format/type. If timestamps carry ordering semantics such as occurredAt must precede processedAt, type matchers are insufficient; test the corresponding logic/domain rule.

## 7. Fixing IDs and Auto-Generated Data

Random UUIDs are useful in production to avoid collisions, but they are rarely needed in contract examples.

Unstable:

~~~java
String orderId = UUID.randomUUID().toString();
~~~

Stable in consumer contract tests:

~~~java
private static final String ORDER_ID = "ORD-TEST-1001";
~~~

If production code always generates UUIDs and provider verification must check the format, you can:

- Use a fixed fixture/provider state that calls the event factory with a fixed ID.
- Use a UUID format matcher to accept different actual values.
- Separate ID generator tests from the contract interaction if the generator is not a consumer dependency.

A UUID regex example should only be used when UUID format is guaranteed:

~~~text
[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}
~~~

Do not lock equality to a UUID just because a fixture happened to generate it. Conversely, if orderId has a business prefix like ORD-, a matcher can protect that pattern when the consumer needs it.

## 8. Fixing Numeric Data and Units

Numeric values must be explicit about:

- integer or decimal?
- major units or minor units for money?
- does quantity allow 0 or negative numbers?
- are scale/rounding part of the contract?

Example:

~~~json
{
  "quantity": 2,
  "unitPrice": 125000,
  "currency": "VND"
}
~~~

If quantity must be a positive integer, example 2 is readable, but an integer matcher does not prove quantity is always greater than 0. If consumer logic relies on positive numbers, behavior tests must check the 0/negative boundary; the contract can describe the value domain using matchers/validation supported by the project.

For money:

~~~json
{
  "amount": {
    "value": 125000,
    "currency": "VND"
  }
}
~~~

Do not use random numbers or decimals with unnecessary trailing digits. Use easily verified representative values and document units clearly. If the contract only promises integer type and currency VND, the example value does not constrain real-world amounts.

## 9. Fixing Collections and Ordering

A response:

~~~json
{
  "items": [
    {"sku": "SKU-123", "quantity": 2},
    {"sku": "SKU-456", "quantity": 1}
  ]
}
~~~

Small sample lists help reviewers see the shape clearly. Avoid generating lists from uncontrolled databases or random shuffles.

However, **fixing example order does not mean the contract always requires that order**. If the consumer relies on order for display or priority processing, ordering may be part of the contract. If the consumer only needs a set of elements, choose a matching strategy appropriate for the Pact Specification and toolchain; do not lock order arbitrarily.

### Maps and Key Ordering

JSON objects should not semantically depend on key order. If a diff changes solely because a serializer orders keys differently, that is usually not a breaking change. Arrays, however, are ordered; if the consumer depends on element order, express that in the contract.

### Intentional Collection Data Examples

| Collection | Example | Goal |
| --- | --- | --- |
| items | Two distinct SKUs | Show that each element has sku and quantity. |
| errors | One validation error | Clarify code/message/path structure. |
| tags | Two deterministic tags | Verify string elements. |
| reservations | One reservation | Keep examples small and easy to review. |

## 10. Example Data Must Be Environment-Independent

Do not use data that depends on:

- A developer's personal database.
- A live external API.
- Real accounts or tokens.
- Machine locale/timezone.
- Current date.
- Verbatim copied production data.

For example, a Pact request should not use a customerId queried from production. Instead, use CUS-TEST-42 and have the provider state create the corresponding fixture in the test database.

### Use Reserved Domains and Test Names

~~~text
buyer@example.test
ORD-TEST-1001
CUS-TEST-42
SKU-123
~~~

These values signal to reviewers that the data is for testing. Do not use personal emails, real phone numbers, home addresses, bearer tokens, API keys, or customer-identifying data in pact artifacts. Pact Broker may be shared across teams and store artifacts long-term; sensitive data inside contract files is difficult to contain.

## 11. Using Fixture Builders to Avoid Scattered Data

In Java, examples can be centralized in a fixture:

~~~java
public final class ContractExamples {
    private ContractExamples() {}

    public static final String ORDER_ID = "ORD-TEST-1001";
    public static final String CUSTOMER_ID = "CUS-TEST-42";
    public static final String SKU = "SKU-123";
    public static final Instant ORDERED_AT =
        Instant.parse("2026-12-12T10:15:30Z");

    public static OrderPlacedEvent orderPlaced() {
        return new OrderPlacedEvent(
            "evt-1001",
            "OrderPlaced",
            1,
            ORDER_ID,
            CUSTOMER_ID,
            125000L,
            "VND",
            ORDERED_AT
        );
    }
}
~~~

Benefits:

- Example values live in one clearly named place.
- Tests do not repeat arbitrary literals.
- Intentional example changes produce obvious diffs.
- Provider states and consumer tests can share the same fixture when appropriate.

Do not turn fixtures into a giant library holding all system data. Each fixture should have a clear, small scope and no test-order dependencies. If two consumers have different contracts, do not force them onto a shared DTO fixture just to save a few lines of code.

## 12. Pact Consumer DSL with Stable Examples

Pact JVM example for an HTTP response:

~~~java
import au.com.dius.pact.consumer.Pact;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.core.model.RequestResponsePact;
import java.util.Map;

@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact stockPact(PactDslWithProvider builder) {
    return builder
        .given("SKU-123 is in stock")
        .uponReceiving("Check inventory quantity")
        .path("/api/stocks/SKU-123")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-123")
            .integerType("available", 7)
            .stringType("warehouseId", "WH-TEST-01"))
        .toPact();
}
~~~

Sample values:

- sku is fixed to SKU-123 because the path and interaction describe a specific item.
- available uses an integer matcher with example 7, because the consumer needs a quantity while the actual value may vary.
- warehouseId uses a string matcher because the consumer needs a string type without depending on the example ID.

If the consumer branches on a specific warehouseId, the matcher must be adjusted to check equality or the appropriate set of values. Do not use stringType just to make pacts fail less often.

### Examples in Requests

~~~java
.body(new PactDslJsonBody()
    .stringValue("sku", "SKU-123")
    .integerValue("quantity", 2)
    .stringValue("requestedBy", "checkout-service"))
~~~

Here quantity = 2 is a fixed input so the consumer test exercises real code. If consumer logic has branches for quantity 0 or negative numbers, those belong in separate behavior tests; do not cram every boundary into one contract interaction.

## 13. Provider States Using Fixed, Reproducible Data

Pact provider verification must prepare state so the provider returns the expected interaction. Example:

~~~java
@State("SKU-123 is in stock")
void skuHasStock() {
    stockFixture.replaceStock(
        "SKU-123",
        "WH-TEST-01",
        7
    );
}
~~~

Fixtures need these properties:

1. **Deterministic:** the same state name produces the same input data.
2. **Isolated:** does not depend on whether earlier tests ran.
3. **Idempotent:** repeated runs do not create duplicate records that skew results.
4. **Bounded:** creates only the data required for the interaction.
5. **Safe:** never touches production data or shared external accounts.

If a provider state only inserts rows without clearing old data, a second run may see two rows for the same SKU. Query results may vary depending on database ordering. A stable fixture must **reset or upsert by a deterministic key** and guarantee the same final state.

### Do Not Use Current Timestamps in Provider States

If the provider generates occurredAt from the system clock, provider verification may vary across runs. Inject Clock or use a fixed-time fixture when the interaction requires equality. If the contract only needs a properly formatted timestamp, use a format matcher and test consumer parsing independently.

## 14. Isolating Fixed IDs Across Tests

Fixed values improve reproducibility, but they can cause collisions when multiple tests write to a database or run in parallel.

For example, two tests both insert:

~~~text
orderId = ORD-TEST-1001
~~~

If they share a database with a unique constraint, the second test may fail. Several options exist:

- Give each test its own transaction or database schema.
- Use a dedicated Testcontainers database per job or suite.
- Namespace by test run while keeping examples inside the pact fixed.
- Reset fixtures before each state handler.
- Use a composite key combining the test scenario and fixed ID.

**Do not put random run IDs into pact examples just to avoid database collisions.** You can separate IDs used in the artifact from runtime fixture IDs. If the provider state returns generated IDs, matching rules allow differing values; if the consumer requires a specific ID, use an isolated test environment to preserve equality.

## 15. Example Data in Asynchronous Message Pacts

For an OrderPlaced message:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "orderId": "ORD-TEST-1001",
  "customerId": "CUS-TEST-42",
  "totalAmount": 125000,
  "currency": "VND",
  "occurredAt": "2026-12-12T10:15:30Z"
}
~~~

Stable examples make message pacts easy to review. Rules may differ per field:

| Field | Example | Matcher / Semantics |
| --- | --- | --- |
| eventType | OrderPlaced | Equality because handlers dispatch by event type. |
| schemaVersion | 1 | Equality if the consumer only understands v1. |
| eventId | evt-1001 | String or UUID matcher depending on format promised by producer. |
| orderId | ORD-TEST-1001 | Pattern if consumer needs ID structure, string if any string suffices. |
| totalAmount | 125000 | Integer; unit semantics must be consistent. |
| currency | VND | Equality if the consumer only processes VND. |
| occurredAt | Fixed timestamp | Format matcher if actual time varies. |

Pact consumer tests should take the sample message and pass the payload bytes through the real handler/decoder. Do not construct DTOs directly in tests and skip JSON deserialization; doing so misses field name or type bugs.

## 16. Reviewing Pact Diffs: Distinguishing Contract Changes from Data Noise

A pull request may alter a pact diff. Reviewers must classify changes:

### Changes That May Indicate a Contract Change

- Adding/removing a JSON path.
- Changing string to integer or object.
- Changing an equality matcher on eventType.
- Changing status code, header, or path.
- Changing metadata used by the consumer.
- Changing provider state or interaction description to a new meaning.

### Changes That May Just Be Example Data

- orderId changes from ORD-TEST-1001 to ORD-TEST-1002 while the matcher remains string.
- Timestamp changes because the test used the current clock.
- Example amount changes while the matcher still only requires an integer.
- Example list order shuffles when the consumer does not depend on order.

Do not automatically ignore every example diff. Sample values carry meaning when matchers use equality, enums, discriminators, or business constants. Read **matching rules alongside example values**, not just the body alone.

### Review Rules

1. Any diff changing a JSON path, type, metadata, or matcher must have a clear reason.
2. Any diff changing only examples should be questioned as to whether the change was needed or caused by dynamic data.
3. Fixed examples must be readable and contain no sensitive data.
4. Matchers must fit consumer behavior—neither too strict nor too loose.
5. Consumer version and pact artifact must be tied to the exact commit.

The goal is for reviewers to be able to explain **what contract requirement each diff line changes or why an example needed updating**.

## 17. Snapshots and Serialization: Avoiding Format Diffs

Pact artifacts are JSON. Serializers can differ in:

- Property ordering.
- Integer vs. decimal formatting.
- Representation of null and omitted fields.
- Timestamp and timezone formatting.
- Character escaping.
- Handling of maps and collections.

Keep serializer configuration consistent between tests and production. If the contract only cares about JSON content, do not rely on object key order. However, **JSON types and values still matter**: 7, 7.0, and "7" are not the same representation.

For BigDecimal, define scale/rounding if the consumer depends on it. For example, 12.50 and 12.5 have the same numeric value but different representations; if scale is part of the contract, specify it explicitly. Otherwise, avoid equality on decimal strings that accidentally locks unnecessary formatting.

## 18. Fixed Examples and Property-Based/Randomized Testing Complement Each Other

Contract tests need stable, reviewable artifacts; randomized/property-based tests are useful for uncovering edge cases. These goals are not mutually exclusive.

| Test Type | Data | Goal |
| --- | --- | --- |
| Consumer Pact test | Fixed examples | Generate reproducible pacts describing consumer dependencies. |
| Provider Pact verification | Deterministic state/fixtures | Verify the provider satisfies the pact. |
| Property-based test | Many generator-produced values | Find logic bugs across wide input domains. |
| Fuzz test | Unusual data | Find parser/validation robustness issues. |
| Integration test | Real fixture/broker in test env | Verify transport and integration. |

Do not turn Pact files into random datasets. When a property-based test uncovers a bug, save the seed and minimal input to reproduce it in logic tests; only add it to a pact if that input represents an interaction requirement the consumer must protect.

## 19. Creating Example Data with Controlled Builders

A test data builder can construct default objects with stable values:

~~~java
public final class OrderPlacedExamples {
    private OrderPlacedExamples() {}

    public static OrderPlacedEvent defaultEvent() {
        return new OrderPlacedEvent(
            "evt-1001",
            "OrderPlaced",
            1,
            "ORD-TEST-1001",
            "CUS-TEST-42",
            125000L,
            "VND",
            Instant.parse("2026-12-12T10:15:30Z")
        );
    }

    public static OrderPlacedEvent withAmount(long amount) {
        return new OrderPlacedEvent(
            "evt-1001",
            "OrderPlaced",
            1,
            "ORD-TEST-1001",
            "CUS-TEST-42",
            amount,
            "VND",
            Instant.parse("2026-12-12T10:15:30Z")
        );
    }
}
~~~

Builders should not generate random defaults. A withAmount method lets a test change a single property while keeping the remaining fields stable, clarifying the interaction's intent.

If two different business states must be tested, create two clearly named fixtures:

~~~java
OrderPlacedEvent normalOrder = OrderPlacedExamples.defaultEvent();
OrderPlacedEvent highValueOrder =
    OrderPlacedExamples.withAmount(5_000_000L);
~~~

Two fixtures can serve two separate logic tests. You do not necessarily need two pact interactions if the consumer contract is identical; only add a contract interaction when the consumer has a distinct interaction requirement to protect.

## 20. Controlling Clock, Locale, and Timezone in Java/Spring

Time and decimal data can vary by environment:

- LocalDateTime.now() uses the system clock and carries no timezone.
- ZonedDateTime.now() depends on the default timezone if unspecified.
- NumberFormat may use commas or periods depending on locale.
- Dates may serialize differently if mapper configuration is inconsistent.

Recommendations:

1. Use **Instant** or timezone-aware types for integration timestamps.
2. Inject **Clock** instead of calling the system clock directly in testable logic.
3. Use UTC for event timestamps if the contract specifies UTC.
4. Lock locale when formatting contract-covered content.
5. Use production-equivalent ObjectMapper/configuration.

Clock example:

~~~java
@Test
void eventTimeIsDeterministic() {
    Clock clock = Clock.fixed(
        Instant.parse("2026-12-12T10:15:30Z"),
        ZoneOffset.UTC
    );

    OrderTimestampFactory factory =
        new OrderTimestampFactory(clock);

    assertEquals(
        Instant.parse("2026-12-12T10:15:30Z"),
        factory.now()
    );
}
~~~

This is a logic test for the clock; Pact examples should still be declared explicitly rather than pulled from test execution time.

## 21. Fixing Data Without Hiding Dynamic Behavior

Some fields are inherently dynamic:

- Provider-generated IDs.
- Timestamps occurring at processing time.
- Changing inventory counts.
- Process statuses.
- Input-dependent error lists.

Do not force production code to return a fixed value just to make a pact pass. Instead:

- Fix test **inputs/fixtures**.
- Use matchers for **dynamic outputs** by type/format/semantics.
- If an output requires equality, fix the clock or ID generator via dependency injection in tests.
- Test business rules tied to dynamic values separately.

Example of a provider generating a UUID eventId:

~~~text
Consumer example: evt-1001
Provider actual:  1e83f8c0-7e2a-4c2d-9c42-4f6d2e6c9d11
Matcher: UUID/string pattern
~~~

If the consumer only stores the ID without needing a specific value, different values remain compatible. If the consumer requires the ID to remain consistent across a correlation workflow, contract/behavior tests must describe that relationship rather than relying solely on a UUID matcher.

## 22. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Alternative |
| --- | --- | --- |
| Using Instant.now() as Pact example | Pact diffs change over time | Fixed timestamp / Clock.fixed. |
| UUID.randomUUID() in contract builder | Different artifact on every run | Fixed example ID, format matcher. |
| Copying JSON from production | Leaks PII/secrets, hard-to-read examples | Synthetic, minimal fixtures. |
| Using equality on every field | Overly rigid contract; provider fails on dynamic data | Choose matchers per consumer dependency. |
| Using type matchers on every field | Overly loose contract; misses discriminators | Equality for key classifying values. |
| Shared, order-dependent fixtures | Flaky tests under parallel runs | Reset/upsert, isolated database. |
| Randomly shuffled collections | Noisy diffs and hard-to-reproduce bugs | Deterministic collection fixtures. |
| Relying on default timezone | Different results between local and CI | Explicit UTC and Clock/ZoneId. |
| Overly complex example values | Hard to review, unclear which fields matter | Small, meaningful examples. |
| Hard-coding production outputs to pass tests | Masks real dynamic behavior | Fix test dependencies/fixtures, do not alter production semantics. |

## 23. Pact Artifact Review Workflow

When a pull request modifies a pact:

### Step 1: Inspect Interaction Changes

- Are there new requests/responses/messages?
- Did paths, methods, statuses, headers, or metadata change?
- Did provider state conditions change?

### Step 2: Inspect Example Values

- Are values stable and meaningful?
- Are there current timestamps, random IDs, or production data?
- Do examples represent the right types and formats?

### Step 3: Inspect Matching Rules

- Which fields need equality?
- Which fields only need types?
- Are any regex/format matchers too broad or too narrow?
- Do collections require ordering?

### Step 4: Assess Consumer Impact

- Which fields does consumer code actually use?
- Which consumer version publishes the pact?
- Does provider CI select the consumer versions that must be supported?

### Step 5: Verify Reproducibility

- Does rerunning consumer tests produce zero unintended pact diffs?
- Do provider states create identical data?
- Can tests run independently and in parallel?

The goal is for reviewers to be able to explain **what contract requirement each diff line changes or why an example needed updating**.

## 24. Integrating with Pact Broker and CI/CD

~~~mermaid
flowchart TD
    A["Consumer tests use fixed examples"] --> B["Generate pact with explicit matchers"]
    B --> C["Publish pact with consumer version"]
    C --> D["Provider CI downloads pacts to verify"]
    D --> E["Provider states use reproducible fixtures"]
    E --> F["Verifier checks real provider"]
    F --> G["Publish verification result with provider version"]
    G --> H["can-i-deploy per environment"]
    H --> I["Deploy when evidence is sufficient"]
~~~

### Consumer CI

1. Use stable fixtures/examples.
2. Run consumer tests with the real client/handler.
3. Generate pact artifacts from current tests.
4. Publish pacts tagged with commit/build version and branch.
5. Review pact diffs as part of API changes.

### Provider CI

1. Select pacts for the consumer versions that need support.
2. Prepare isolated, deterministic provider states.
3. Run the verifier against the real provider implementation.
4. Use matching rules to permit valid dynamic values.
5. Publish verification results tagged with provider version.
6. Run can-i-deploy before deploying to the target environment.

**A stable pact does not replace stable provider states.** If examples are fixed but state handlers pull from a shared database, provider verification can still flake. Both sides must use reproducible data.

## 25. Practical Exercise

Consumer fulfillment-service needs OrderPlaced:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "OrderPlaced",
  "orderId": "ORD-TEST-1001",
  "occurredAt": "2026-12-12T10:15:30Z",
  "totalAmount": 125000,
  "currency": "VND"
}
~~~

### Task A — Classify Examples and Matchers

Choose suitable matchers:

| Field | Example | Hint |
| --- | --- | --- |
| eventId | evt-1001 | String/UUID pattern depending on guaranteed format. |
| eventType | OrderPlaced | Equality. |
| orderId | ORD-TEST-1001 | String or ORD- pattern. |
| occurredAt | Fixed timestamp | Format matcher if time is dynamic. |
| totalAmount | 125000 | Integer; verify unit/semantics separately. |
| currency | VND | Equality if the consumer only supports VND. |

### Task B — Find the Cause of a Pact Diff

Build 1 generated requestedAt from the current clock; Build 2 generated a different timestamp. The schema and matchers did not change. Explain why this is noise and how to fix it with a fixed Clock or example literal.

### Task C — Isolate Provider State

A provider state creates SKU-123 with quantity 7. On the second run, the database reports a duplicate key error. Propose upserting/resetting the fixture or using a separate database/schema; do not turn the SKU example into a random value per run if the contract does not require it.

### Task D — Dynamic Values

The provider generates a random UUID eventId. The consumer only stores eventId for tracing and does not compare specific values. Explain why a fixed example remains appropriate when the matcher checks UUID format instead of equality.

### Self-Check Questions

1. Does a fixed example value force the provider to return exact equality?
2. Why does eventType usually need equality while eventId can use a type/format matcher?
3. Why does using the current timestamp in a pact builder make diffs hard to review?
4. What issue can fixed fixture IDs cause when tests run in parallel on the same database?
5. Why can a stable pact still be accompanied by unstable provider verification?

**Answers:** (1) No; matching rules define the accepted range. (2) Event type can determine the handler, whereas IDs typically vary per event. (3) The artifact changes with the clock even when the contract has not changed. (4) Unique-key collisions or shared-state interference. (5) Provider states/fixtures may depend on shared databases, time, or environment data.

## 26. Pre-Publish Pact Checklist

- [ ] Example values are stable across runs of the same contract.
- [ ] No unintended random IDs or system clocks are used as examples.
- [ ] Timestamps have explicit timezones and defined formats.
- [ ] Numbers have clear types, scale, units, and semantics.
- [ ] Collection fixtures are small, with deterministic order when meaningful.
- [ ] No production data, PII, tokens, or secrets are used.
- [ ] Examples are readable and meaningfully named.
- [ ] Matching rules distinguish equality, type, pattern, and format as needed.
- [ ] Important discriminator/status fields do not use overly loose matchers.
- [ ] Dynamic IDs/timestamps are not unnecessarily locked to equality.
- [ ] Consumer tests use real clients/handlers/decoders at the protected boundary.
- [ ] Provider states create reproducible, idempotent fixtures.
- [ ] Tests do not depend on execution order or shared databases.
- [ ] Clock/locale/timezone/serializer are controlled.
- [ ] Pact diffs are reviewed together with matching rules.
- [ ] Pact artifacts are tagged with the exact consumer version and branch.
- [ ] Provider verification uses a traceable provider version.
- [ ] Verification results are published to the Broker.
- [ ] can-i-deploy uses the right versions/environments before deployment.

## 27. Summary

**Fixed example values make pact artifacts reproducible and reviewable, while matching rules determine what values the provider is allowed to return.** Examples should be small, meaningful, safe, and environment-independent. Matchers must reflect what the consumer truly depends on: equality for key discriminators or constants, type/format for dynamic data, and additional rules when business constraints apply.

Stable data lifecycle:

~~~text
Fixed consumer examples
    -> Pact DSL + matching rules
    -> Stable consumer tests and pact artifacts
    -> Publish under consumer version
    -> Reproducible provider states/fixtures
    -> Provider verification
    -> Publish result under provider version
    -> can-i-deploy and rollout
~~~

Three principles to remember:

1. **Do not confuse examples with equality.** Sample values can stay fixed in the pact while the real provider is allowed to produce different values per the matcher.
2. **Do not let environment data dictate artifacts.** Randomness, clocks, locales, databases, and production data undermine reproducibility and reviewability.
3. **Do not fix only consumer examples.** Provider states and fixtures must also be isolated, deterministic, and repeatable.

When applied consistently in Java/Spring with Pact, Pact Broker, or Spring Cloud Contract, teams can review contract changes clearly, reproduce failures reliably, and reduce CI failures caused by unintended shifts in example data.
