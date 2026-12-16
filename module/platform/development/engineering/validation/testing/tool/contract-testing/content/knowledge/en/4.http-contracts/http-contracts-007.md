# UUIDs, Dates, Times, Time Zones, and Dynamically Generated Values

In HTTP contracts, certain values change every time a request is processed: newly generated order IDs, record creation timestamps, payment expiration times, correlation IDs for request tracing, or the URI of a newly created resource. If tests compare the entire response against a static JSON literal, these legitimate variations can cause tests to fail even when the consumer works fine. Conversely, relaxing assertions to "any string" allows malformed UUIDs, timestamps lacking time zones, or already-expired deadlines to slip through.

In the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module, this lesson belongs to the **HTTP Contracts** chapter and explains how to design contracts for UUIDs, dates, times, time zones, and dynamic data in Java/Spring. Pact lets consumers describe **types, formats, and behavioral expectations** using matchers and example values; provider verification checks the real application's responses; Pact Broker links results to deployed versions. Spring Cloud Contract provides comparable expressions via contracts and stubs. The central theme is **separating what may vary from the business meaning the consumer must protect**.

## 1. The Problem with Dynamic Values in Contract Testing

Suppose `checkout-service` calls `orders-service` to create an order:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/json

{"sku":"SKU-42","quantity":2}
```

The provider may return:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/550e8400-e29b-41d4-a716-446655440000

{
  "orderId": "550e8400-e29b-41d4-a716-446655440000",
  "status": "PENDING",
  "createdAt": "2026-12-12T10:00:00Z",
  "expiresAt": "2026-12-12T10:15:00Z"
}
```

On the next call, `orderId` and `createdAt` will change, yet the following expectations must still hold:

- The response has HTTP status `201`.
- `orderId` is present, conforms to the agreed UUID format, and is read cleanly by the consumer.
- `status` equals `PENDING` if the order creation flow mandates that state.
- `createdAt` and `expiresAt` represent timestamps parseable under the API convention.
- `expiresAt` occurs **after** `createdAt` and the validity window obeys business rules.
- The `Location` header contains the path to the new resource, if the consumer relies on it.
- If the consumer links `orderId` and `Location`, both must refer to the **same order**.

A matcher checking that "`orderId` is a string" is insufficient to protect UUID formatting. A matcher checking that "`expiresAt` is a timestamp" does not prove it is later than `createdAt`. When designing contracts, distinguish **shape**, **value**, **cross-field relationships**, and **consumer behavior**.

## 2. Classifying Data: What Is Stable, What Is Dynamic?

| Field/behavior | Can vary across calls? | What does the consumer typically need? | Appropriate verification |
|---|---|---|---|
| `status: "PENDING"` | Usually stable per scenario | Exact business status | Exact value match |
| `orderId` | Yes | Valid UUID per convention; usable as ID | UUID/regex matcher and parsing |
| `createdAt` | Yes | Valid timestamp with offset/UTC | Format matcher + parsing |
| `expiresAt` | Yes | Expiration instant and relation to `createdAt` | Matcher + business invariant check |
| `Location` | Possibly | URL/path pointing to created resource | Structural matcher; relational check if needed |
| `X-Request-Id` | Yes | Valid value if used for tracing | Shape matcher or presence check |
| `ETag` | Yes | Token for conditional requests | Protocol-valid value/format; do not lock one sample token |
| `businessDate` | Possibly | Calendar date per domain | `yyyy-MM-dd` format and domain rules |
| `timeZone` | Domain-dependent | Specific Zone ID or supported set | Valid value/domain, never conflate with offset |

**A dynamic value still has a contract.** Being unable to predict the exact next `orderId` does not mean the provider is free to return `"abc"`; varying timestamps do not mean the provider may omit offsets when the consumer needs an unambiguous instant.

## 3. UUIDs: Format, Version, and Uniqueness

A UUID is a 128-bit identifier, commonly transmitted as a hyphenated string. Typical example:

```text
550e8400-e29b-41d4-a716-446655440000
```

Canonical text form normally consists of five hex groups of lengths `8-4-4-4-12` separated by `-`. A UUID does not automatically imply creation order, cryptographic unpredictability, or security. Practical uniqueness depends on generation algorithm and usage; **contract matchers cannot prove global uniqueness**.

### 3.1. Choosing the right constraint level

- If the consumer merely stores and echoes the ID as an opaque string, the contract only needs to protect whatever format the API promises, without locking content.
- If the consumer parses the ID with `UUID.fromString`, the field must use a representation accepted by that parser.
- If the API commits to **UUID v4**, matchers should constrain the version and variant characters accordingly. If the API allows UUID v7 or multiple versions, do not accidentally lock strictly to v4.
- If the ID must appear in both the body and `Location`, checking individually that both "are UUIDs" does not prove they are equal.

Example regex for canonical UUID v4 text:

```regex
^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-4[0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$
```

This regex checks v4 structure; it does not prove the ID was never generated before, is unpredictable, or exists in the database. If there is no version commitment, prefer general UUID matchers supported by the library or an API-wide pattern rather than assuming every UUID is v4.

### 3.2. Testing parsing on the Java consumer side

Suppose the consumer receives `orderId` as a string and converts it to `UUID`:

```java
UUID orderId = UUID.fromString(response.orderId());
```

If formatting breaks, the consumer may throw `IllegalArgumentException`. In consumer contract tests, call the adapter receiving the real response from the mock server and confirm production code parses it. When **canonical text format** beyond parseability must be protected, check it separately via regex or serialization conventions.

Do not generate a fresh random UUID inside each assertion to compare against the response—the expected value will be unstable. Having a **fixed example UUID in mock responses** is normal; matchers determine whether provider verification accepts other valid UUIDs.

## 4. Dates, Times, and Absolute Instants Are Not the Same Concept

The following strings can all appear in APIs, yet carry different meanings:

| Representation | Suggested data type | Uniquely identifies an instant? |
|---|---|---|
| `2026-12-12` | Calendar date (`LocalDate`) | No |
| `09:30:00` | Time of day (`LocalTime`) | No |
| `2026-12-12T09:30:00` | Local date-time (`LocalDateTime`) | No |
| `2026-12-12T09:30:00+07:00` | Date-time with UTC offset (`OffsetDateTime`) | Yes |
| `2026-12-12T02:30:00Z` | UTC timestamp (`Instant`) | Yes |
| `2026-12-12T09:30:00+07:00[Asia/Ho_Chi_Minh]` | Zoned date-time (`ZonedDateTime`) | Yes, with zone rules |

Two strings:

```text
2026-12-12T09:30:00+07:00
2026-12-12T02:30:00Z
```

represent the **exact same instant**. If the consumer only needs to know when an event occurred, verbatim string comparison is too strict. However, if the consumer displays the user's exact offset or schedules by region, having the provider change offsets or zone IDs can alter behavior.

### 4.1. Which Java type should you choose?

| Need | Typically suitable Java type | Notes |
|---|---|---|
| Record creation time, event logs | `Instant` | Absolute point in time, no display zone |
| API timestamp with `+07:00` or `Z` offset | `OffsetDateTime` | Preserves transmitted offset |
| Appointment scheduling by regional rules | `ZonedDateTime` + `ZoneId` | Accounts for DST and date-dependent zone rules |
| Billing date or birth date | `LocalDate` | Do not implicitly attach UTC |
| Daily opening hours | `LocalTime` with zone convention | Not an absolute timestamp |
| Local date-time without zone | `LocalDateTime` | Cannot convert to `Instant` safely without knowing zone |

In Java/Spring, use `java.time` and configure Jackson to serialize/deserialize in the agreed format instead of calling `toString()` ad hoc in multiple places.

### 4.2. ISO 8601, RFC 3339, and precision

HTTP APIs commonly pick an RFC 3339/ISO 8601 form with an offset for timestamps:

```text
2026-12-12T10:00:00Z
2026-12-12T17:00:00+07:00
2026-12-12T10:00:00.123Z
```

Agree explicitly on:

- Does the field require **UTC `Z`** or allow offsets such as `+07:00`?
- Are fractional seconds optional, and up to how many digits?
- Is omitting seconds, using a space instead of `T`, or using a decimal comma allowed?
- Does the field hold a **timestamp** or only a **date**?
- Can the provider return epoch numbers, or must it be a JSON string?

If the provider switches from `"2026-12-12T10:00:00Z"` to number `1797069600000`, that changes **data type** and **unit convention**. An epoch expressed in seconds differs from milliseconds by a factor of 1,000; a matcher checking only JSON number will not protect that convention.

Regex can verify timestamp **appearance**, yet cannot confirm every calendar date is valid: a string like `2026-02-30` still matches simple regexes. When the consumer requires semantically valid timestamps, use `OffsetDateTime.parse`, `Instant.parse`, or an appropriate `DateTimeFormatter`.

## 5. An Offset Is Not a Regional Time Zone

An offset `+07:00` is a fixed difference from UTC at one moment. A Zone ID like `Asia/Ho_Chi_Minh` or `America/New_York` expresses a **regional set of time rules**, which may include offset shifts across dates.

```json
{
  "meetingAt": "2026-12-12T09:00:00+07:00",
  "timeZone": "Asia/Ho_Chi_Minh"
}
```

If an application only references an event that already happened, `meetingAt` with an offset suffices to determine the instant. If the system schedules "09:00 every Monday New York time," a fixed offset is **not enough** to compute future occurrences because daylight saving time may shift. In that case, agree on IANA zone IDs and calendar rules.

### 5.1. DST creates ambiguous and non-existent local times

In regions observing daylight saving time, two anomalies occur:

- **Gap:** certain local times never exist when clocks spring forward.
- **Overlap:** certain local times happen twice when clocks fall back.

For example, in `America/New_York` during fall-back to standard time, `01:30` occurs twice with two different offsets. Sending only `2026-11-01T01:30:00` without offset/zone can be insufficient to pinpoint a single event.

If an API accepts scheduled times as `LocalDateTime + ZoneId`, the provider needs policies for gaps/overlaps: reject, require explicit offset, or pick an offset per documented policy. Contract tests should protect whichever policy the consumer actually relies on, especially for cross-zone scheduling.

### 5.2. Proper conversion in Java

```java
OffsetDateTime local =
    OffsetDateTime.parse("2026-12-12T17:00:00+07:00");

Instant instant = local.toInstant();

assertEquals(
    Instant.parse("2026-12-12T10:00:00Z"),
    instant
);

ZoneId userZone = ZoneId.of("Asia/Ho_Chi_Minh");
ZonedDateTime displayed = instant.atZone(userZone);

assertEquals(17, displayed.getHour());
```

From an `Instant`, you can render in many regions without altering the actual moment. If the consumer needs to **preserve the original offset for display**, store `OffsetDateTime` or a separate offset field rather than converting solely to `Instant` and discarding the original offset.

## 6. Principles for Designing Matchers on Dynamic Data

Do not apply the same matcher to every field. Use the minimal constraint that still protects behavior.

| Consumer dependency | Matcher/assertion to consider | Why |
|---|---|---|
| ID must be UUID v4 | UUID v4 regex or matching UUID matcher | Catches structural and version errors |
| Needs only non-empty opaque string | String matcher with length constraint | Avoids imposing formats absent from the API |
| Timestamp with offset | Offset-timestamp regex/format matcher + parsing | Protects form and parseability |
| Timestamp must be UTC `Z` | Matcher requiring `Z` | Protects canonical API convention |
| `expiresAt` after `createdAt` | Business assertion using `Instant` | Two independent regexes do not check ordering |
| `status` must equal `PENDING` | Exact match | Business state |
| `Location` points to same ID as body | Relational assertion or supplemental provider test | Two independent matchers do not prove equality |
| Date must not be in the past | Assertion with controlled `Clock` | Comparison requires a deterministic "now" |
| HTTP `Date` header per HTTP-date | HTTP-date parser/format | Never blindly apply ISO timestamp regex to HTTP headers |

An example value in a pact helps the mock server synthesize responses for the consumer, while the **matching rule** determines which real provider responses are accepted. For example, `createdAt: "2026-12-12T10:00:00Z"` can be fixed sample data; the provider is free to return other timestamps if the contract checks only format.

## 7. Consumer Tests with Pact JVM: Dynamic UUIDs and Timestamps

The example below illustrates consumer `checkout-service` calling `orders-service` to create an order. The API returns a UUID v4 and timestamps with UTC offsets. Real projects need imports, Pact JVM/JUnit 5 dependencies, and Spring configuration; the DSL may provide dedicated UUID/date-time matchers depending on version, while this example uses `stringMatcher` to keep rules explicit.

### 7.1. Defining matchers and the interaction

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "orders-service")
class CreateOrderPactTest {

    private static final String UUID_V4 =
        "^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-4[0-9a-fA-F]{3}-"
        + "[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$";

    private static final String OFFSET_TIMESTAMP =
        "^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}"
        + "(?:\\.\\d{1,9})?(?:Z|[+-]\\d{2}:\\d{2})$";

    @Pact(consumer = "checkout-service")
    RequestResponsePact createsPendingOrder(
            PactDslWithProvider pact) {
        return pact
            .given("SKU-42 is orderable")
            .uponReceiving("checkout creates an order")
            .path("/v1/orders")
            .method("POST")
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("sku", "SKU-42")
                .integerType("quantity", 2))
            .willRespondWith()
            .status(201)
            .headers(Map.of(
                "Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringMatcher(
                    "orderId",
                    UUID_V4,
                    "550e8400-e29b-41d4-a716-446655440000")
                .stringMatcher(
                    "createdAt",
                    OFFSET_TIMESTAMP,
                    "2026-12-12T10:00:00Z")
                .stringMatcher(
                    "expiresAt",
                    OFFSET_TIMESTAMP,
                    "2026-12-12T10:15:00Z")
                .stringValue("status", "PENDING"))
            .toPact();
    }
}
```

Meaning of each choice:

- `orderId` is checked for UUID v4 shape; **not locked to one ID**.
- `createdAt` and `expiresAt` can vary; matchers require strings shaped like offset timestamps. This regex **does not validate calendar existence**.
- `status` is locked to `PENDING` because that state is what the consumer expects.
- Sample values for UUID and timestamps keep consumer tests stable against the Pact mock server.
- Provider state `SKU-42 is orderable` is a data precondition prepared by provider verification; state is not a production endpoint.

The regexes include `^` and `$` to enforce full-string matching even if a default engine performs substring search. If your Pact JVM version offers dedicated `uuid` or timestamp matchers, you may prefer them, provided you verify whether they enforce UUID version, offsets, and desired precision.

### 7.2. Calling the consumer's real HTTP adapter

For Pact tests to reflect actual behavior, the consumer must invoke the exact adapter used in production:

```java
record CreateOrderRequest(String sku, int quantity) {}

record CreatedOrder(
    UUID orderId,
    OffsetDateTime createdAt,
    OffsetDateTime expiresAt,
    String status
) {}

final class OrdersClient {
    private final RestClient http;

    OrdersClient(String baseUrl) {
        http = RestClient.builder()
            .baseUrl(baseUrl)
            .build();
    }

    CreatedOrder create(String sku, int quantity) {
        return http.post()
            .uri("/v1/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .body(new CreateOrderRequest(sku, quantity))
            .retrieve()
            .body(CreatedOrder.class);
    }
}
```

Example consumer test placed inside `CreateOrderPactTest` above:

```java
@Test
@PactTestFor(pactMethod = "createsPendingOrder")
void canParseCreatedOrder(MockServer server) {
    OrdersClient client = new OrdersClient(server.getUrl());

    CreatedOrder result = client.create("SKU-42", 2);

    assertNotNull(result);
    assertNotNull(result.orderId());
    assertNotNull(result.createdAt());
    assertNotNull(result.expiresAt());
    assertEquals("PENDING", result.status());

    assertTrue(result.expiresAt().toInstant()
        .isAfter(result.createdAt().toInstant()));
}
```

The test uses `UUID` and `OffsetDateTime` in the DTO so the application's Jackson configuration parses JSON, rather than relying on `String.contains`. In Spring Boot, ensure Jackson's `java.time` support is configured. The Pact mock server returns **fixed examples**, keeping the test independent of current wall-clock time. The `expiresAt > createdAt` relationship is checked on the example response; to protect that relationship on the **real provider**, write an appropriate provider test because two independent regex matchers do not enforce cross-field ordering.

If the consumer must assert that orders expire after exactly 15 minutes, it can check:

```java
Duration ttl = Duration.between(
    result.createdAt().toInstant(),
    result.expiresAt().toInstant()
);

assertEquals(Duration.ofMinutes(15), ttl);
```

Lock TTL to exactly 15 minutes only if that is a true API commitment. If the provider permits TTL within a range, assert against the agreed range.

## 8. Provider Verification: UUIDs Remain Dynamic, Test Data Remains Controlled

On the Spring Boot provider side, verification sends pact requests to the real application. The provider can generate a fresh UUID on every call; regex accepts any valid UUID v4. There is no need to force the provider to return a hard-coded ID just to pass tests.

Illustrative JUnit 5/Pact provider skeleton:

```java
@Provider("orders-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrdersProviderPactTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void target(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 is orderable")
    void skuIsOrderable() {
        // Seed SKU-42 in test DB or stub dependencies
        // appropriate to the provider application.
    }

    @TestTemplate
    @ExtendWith(
        PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Broker configuration, dependencies, imports, and data setup are omitted. Provider state must prepare its own data without depending on prior interactions. Orders created during verification should be cleaned up or stored in an isolated test database; external services should be replaced with controlled test dependencies when needed.

### 8.1. Fixing the clock when business logic depends on "now"

Production code should accept a `Clock` via dependency injection:

```java
final class OrderService {
    private final Clock clock;

    OrderService(Clock clock) {
        this.clock = clock;
    }

    OrderTimes newOrderTimes() {
        Instant created = Instant.now(clock);
        return new OrderTimes(
            created,
            created.plus(Duration.ofMinutes(15))
        );
    }
}

record OrderTimes(Instant createdAt, Instant expiresAt) {}
```

In a **separate test** for temporal logic, supply a fixed clock:

```java
Clock fixed = Clock.fixed(
    Instant.parse("2026-12-12T10:00:00Z"),
    ZoneOffset.UTC
);

OrderService service = new OrderService(fixed);
OrderTimes times = service.newOrderTimes();

assertEquals(
    Instant.parse("2026-12-12T10:15:00Z"),
    times.expiresAt()
);
```

Using `Clock.fixed` tests TTL without `Thread.sleep()` or comparing against the system clock at two nearby moments. To verify the full HTTP route deterministically, inject a test clock in the provider verification profile. You do not need to fix the clock if timestamp matchers allow dynamic timestamps and the contract requires no exact value; fixing the clock should serve only business rules you need to prove.

### 8.2. Testing cross-field relationships

Pact provider verification confirms **each individual field** matches its format. It does not inherently prove:

- `orderId` in the body equals the ID in `Location`.
- `expiresAt` is later than `createdAt`.
- Expiration duration is exactly 15 minutes.
- Timestamps fall within a valid window around creation time.
- The ID actually links to a persisted record in the provider.

Protect these invariants with provider integration tests (and corresponding consumer tests if the consumer depends on them). Conceptual example:

```java
JsonNode payload = objectMapper.readTree(responseBody);

UUID id = UUID.fromString(
    payload.get("orderId").asText()
);
Instant created = OffsetDateTime.parse(
    payload.get("createdAt").asText()
).toInstant();
Instant expires = OffsetDateTime.parse(
    payload.get("expiresAt").asText()
).toInstant();

assertEquals(
    Duration.ofMinutes(15),
    Duration.between(created, expires)
);
assertEquals(
    "/v1/orders/" + id,
    locationHeader
);
```

Here `responseBody` and `locationHeader` come from the **same HTTP response** in a provider test; sending the request, reading headers, and fixtures are omitted. If the contract promises `Location` as an absolute URI, parse the URI and compare the path rather than assuming a relative-path string as in the example.

## 9. Spring Cloud Contract: Matchers and Example Values

Spring Cloud Contract can express the same distinction by separating **values used when generating stubs** from **rules used when verifying the provider**. Illustrative Groovy DSL example:

```groovy
Contract.make {
    description 'Create order with dynamic identifiers and timestamps'

    request {
        method 'POST'
        url '/v1/orders'
        headers {
            contentType(applicationJson())
        }
        body([
            sku: 'SKU-42',
            quantity: 2
        ])
    }

    response {
        status 201
        headers {
            contentType(applicationJson())
        }
        body([
            orderId: $(consumer(regex(
                '[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-4[0-9a-fA-F]{3}-' +
                '[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}'
            )), producer('550e8400-e29b-41d4-a716-446655440000')),
            createdAt: $(consumer(regex(
                '\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}Z'
            )), producer('2026-12-12T10:00:00Z')),
            status: 'PENDING'
        ])
    }
}
```

In a Spring Cloud Contract **response**, the `consumer(...)` side specifies the matcher used in generated provider tests, while `producer(...)` supplies the example value for stubs; exact generation behavior and syntax depend on your Spring Cloud Contract version. Here, `createdAt` is intentionally constrained to UTC `Z` without fractional seconds to illustrate a strict rule; if the API allows offsets or fractional seconds, widen the matcher accordingly.

As with Pact, a temporal regex does not replace calendar validity or cross-timestamp relationship checks. Stubs with example timestamps keep consumer tests stable, while provider verification tests the real provider. With Spring Cloud Contract, the workflow typically generates provider tests and stub artifacts; with Pact, consumers generate pacts and providers verify them, commonly shared via Pact Broker.

## 10. Dates/Times in Requests Also Need Contracts

Not all timestamps are returned by the provider. Consumers can also send:

- `startAt` and `endAt` in scheduling requests.
- `If-Modified-Since` or `If-Unmodified-Since` in HTTP headers.
- `clientTime` for latency or sync tracking.
- `date=2026-12-12` as a query parameter for daily reports.

Example:

```http
GET /v1/reports?date=2026-12-12&timeZone=Asia%2FHo_Chi_Minh
```

`date` represents a **calendar date**, not an instant. `timeZone` specifies the region so the provider determines day boundaries. If the consumer converts `date` into midnight UTC and discards the zone, reports can shift across days or hours.

For a request body:

```json
{
  "appointmentAt": "2026-12-12T09:00:00+07:00",
  "timeZone": "Asia/Ho_Chi_Minh"
}
```

Contracts should protect both offset and zone ID if both carry API meaning. Never replace `+07:00` with `Z` without converting the **wall-clock hour** accordingly: `09:00+07:00` and `09:00Z` are different instants.

### 10.1. HTTP Date headers do not use arbitrary ISO timestamps

The HTTP `Date` header follows HTTP-date formatting, typically:

```http
Date: Sat, 12 Dec 2026 10:00:00 GMT
```

This is not the JSON timestamp `2026-12-12T10:00:00Z`. Headers with dedicated rules such as `If-Modified-Since` or `Last-Modified` must also use HTTP-date format. Do not apply an RFC 3339 matcher everywhere the word "date" appears; choose parsers and matchers per **protocol context**.

## 11. Variability from Precision, Normalization, and Clock Skew

### 11.1. Seconds, milliseconds, or nanoseconds precision

Two timestamps can represent the same instant with different precisions:

```text
2026-12-12T10:00:00Z
2026-12-12T10:00:00.000Z
2026-12-12T10:00:00.000000000Z
```

If the consumer parses to `Instant`, they may be equivalent. If the consumer uses string equality, request signing, or verbatim storage, they differ. Publish serialization rules: are fractional seconds allowed, up to how many digits, and is a canonical representation required?

In databases, timestamps may be rounded or truncated. If the provider persists to a database and reads back, sub-millisecond or nanosecond precision may be lost. Clarify when **same instant within tolerance** suffices versus when exact verbatim precision is mandatory.

### 11.2. Clock skew and flaky tests

Two services do not necessarily share identical wall-clock synchronization. Assertions like this are easily flaky:

```java
assertEquals(Instant.now(), receivedCreatedAt);
```

Time elapses between response creation and assertion evaluation, so even synchronized clocks will not match exactly. When business logic requires "created near now," capture timestamps **before and after** the request or use a controlled clock, then assert within an allowed window.

Conceptual example:

```java
Instant before = clock.instant();
CreatedOrder order = client.create("SKU-42", 2);
Instant after = clock.instant();

Instant createdAt = order.createdAt().toInstant();

assertFalse(createdAt.isBefore(before.minusSeconds(2)));
assertFalse(createdAt.isAfter(after.plusSeconds(2)));
```

A ±2 second window is only an **example**, not a universal standard. Tolerance should reflect clock, network, and business limits; avoid introducing arbitrary tolerances into contracts if the consumer requires tighter precision.

### 11.3. Environment default time zones

Avoid calling `LocalDateTime.now()` or `ZoneId.systemDefault()` unintentionally in contract-critical logic. Tests running on a UTC+7 laptop and a UTC CI runner can produce different strings if code implicitly depends on the machine's zone.

Inject `Clock`, represent instants in UTC or with explicit offsets, and convert to business time zones only at display or calendar-calculation boundaries. For tests handling zoned dates, set zones explicitly rather than relying on OS settings.

## 12. Other Dynamic Values: Location, ETag, and Correlation IDs

UUIDs and timestamps are common, yet the same principles apply to other dynamic values.

### Location header

```http
Location: /v1/orders/550e8400-e29b-41d4-a716-446655440000
```

If the consumer uses this header to fetch the newly created resource, protect the path structure and ID relationship if committed by the API. If the consumer ignores the header, do not arbitrarily constrain dynamic test host/port values.

### ETag

```http
ETag: "rev-42"
```

An ETag is normally an **opaque validator**; consumers store and resend it in `If-Match` or `If-None-Match`. Do not assume ETag content is a revision number or UUID unless the application protocol explicitly commits to that. Do not confuse strong ETags with weak ETags prefixed by `W/`; they follow different HTTP comparison rules.

### Request ID, correlation ID

```http
X-Request-Id: 4c79e443-bde8-48f7-bde0-d32d5d2ff657
```

If the consumer only forwards correlation IDs, require presence, suitable type/format, and preservation when forwarded. If format is uncommitted by the API, locking to UUID v4 can be overly strict. If IDs are used for tracing without impacting consumer API behavior, consider testing them separately at the observability layer.

**Never put secret tokens, sensitive IDs, or real production timestamps into pacts/stubs.** Use synthetic, validly formatted sample data; manage Broker settings and credentials in the CI environment.

## 13. Scenario Matrix: Which Changes Can Break Integrations?

| Change | Potentially breaking because | Test needed |
|---|---|---|
| UUID v4 → string `"order-123"` | Consumer parses UUID | UUID matcher + consumer deserialization |
| UUID v4 → UUID v7 | May be safe if API allows any UUID, breaks v4-locked contracts | Agree explicitly on supported versions |
| `createdAt` with `Z` → local datetime lacking offset | Consumer needs unambiguous instant | Offset-timestamp matcher + parser |
| `2026-12-12T10:00:00Z` → `2026-12-12T17:00:00+07:00` | Same instant; breaks if API promised UTC string | Convention-appropriate matcher and instant comparison |
| `expiresAt` before `createdAt` | Invalid expiration window | Provider temporal invariant test |
| Epoch seconds → milliseconds | Unit change; numbers off by 1,000x | Contract specifying type/unit + range test |
| `Location` has different ID than body | Consumer queries wrong resource | Body/header relational test |
| Adding milliseconds to timestamp | String equality fails; parsers may accept | Matcher/formatter aligned with needs |
| Appointment keeps offset only, drops zone ID | Recurring schedules across DST fail | Zone ID contract and scheduling test |
| Using CI machine time instead of configured zone | Environment-dependent tests | Explicit `Clock` and `ZoneId` |

Do not treat every representation change as breaking. The criterion is **whether consumer code and API commitments remain satisfied**. Conversely, overly permissive matchers can report green even when the provider violates key conventions.

## 14. Workflow for Bringing Dynamic Matchers into Pact Broker and CI/CD

In systems with independently deploying teams, organize as follows:

1. **Consumer** traces where IDs, timestamps, and dynamic headers are used; decides which fields need only format and which carry business relationships.
2. **Consumer tests** use the Pact mock server with stable example values and invoke the production adapter to test parsing, mapping, and behavior.
3. **Publish pacts** with a consumer version traceable to the build/commit; avoid hand-editing generated pact files.
4. **Provider verification** runs against the real Spring app, preparing provider states and isolated data; checks matchers on generated UUIDs/timestamps.
5. **Provider integration tests** add invariants hard to express per field, such as TTL or `Location` ID matching body ID.
6. **Publish verification** tied to the exact provider version to Pact Broker.
7. **Before deployment**, check compatibility against running versions (e.g., `can-i-deploy` when using Pact Broker with fully managed environment records).
8. **Record deployments** so the Broker has environment version data for subsequent decisions.

If using Spring Cloud Contract, generate provider tests and stubs with matching rules and example values. Regardless of tooling, **production dynamic data** and **fixed examples for stubs/mocks** must be managed separately.

## 15. Practice Exercise: Designing a Payment Contract

Suppose `payment-service` returns:

```json
{
  "paymentId": "2c1d3eb4-0fe9-4a24-915c-fc24575412a0",
  "state": "AUTHORIZED",
  "authorizedAt": "2026-12-12T17:03:15+07:00",
  "expiresAt": "2026-12-12T10:18:15Z",
  "merchantTimeZone": "Asia/Ho_Chi_Minh",
  "traceId": "8f88f38c8bf2469ea5e0e7f93a748cad"
}
```

The consumer uses `paymentId` to call the confirmation API, uses `state` to unlock the next step, and uses `expiresAt` to block expired payments. It ignores `traceId`, yet passes `merchantTimeZone` to the transaction history UI.

Answer on your own:

1. Which matcher should be chosen for `paymentId`? Does UUID v4 need to be locked?
2. Should `state` use only a string type matcher?
3. `authorizedAt` and `expiresAt` use two different offsets; are they valid and what is their chronological order?
4. If the provider replaces `expiresAt` with epoch milliseconds, which matcher detects it?
5. Does the consumer need `merchantTimeZone` preserved as a zone ID or only an offset?
6. Should `traceId` be constrained to UUID v4 if the consumer ignores it and the API does not promise that format?
7. Which test proves `expiresAt > authorizedAt`?

**Hints:** `paymentId` needs the format promised by the API and must parse cleanly in the client. `state` should use exact value `AUTHORIZED` if that is the business branch being protected. `authorizedAt` equals `2026-12-12T10:03:15Z`, so `expiresAt` in the example is 15 minutes later. `merchantTimeZone` is a zone ID that must be preserved if the UI uses regional rules. Chronological relationships should be checked on parsed `Instant` values, ideally in a provider integration test. Do not impose a UUID convention on `traceId` if the API makes no such commitment.

## 16. Checklist Before Finalizing Contracts

- [ ] Distinguished dynamic fields from fields whose business values must match exactly.
- [ ] Identified allowed UUID versions, canonical representation, and how the consumer parses them.
- [ ] Agreed on `LocalDate`, `Instant`, `OffsetDateTime`, or `ZonedDateTime` per semantics.
- [ ] Specified time zone policy: UTC, allowed offsets, or explicit Zone ID.
- [ ] Clarified fractional seconds, epoch units, precision, and normalization.
- [ ] Selected matchers reflecting what the consumer actually uses; avoided blanket string matchers everywhere.
- [ ] Verified timestamps are parseable rather than relying solely on regex when calendar validity matters.
- [ ] Identified cross-field invariants such as TTL or ID in `Location`.
- [ ] Used stable sample values for mocks/stubs while allowing the provider to generate other valid values.
- [ ] Invoked the production client in consumer contract tests.
- [ ] Verified the real provider with isolated data, avoiding system clock or default time zone assumptions.
- [ ] Used a controlled `Clock` for "now"-dependent logic; avoided sleeps in tests.
- [ ] Tied contracts and verification results to appropriate versions in CI/CD.

A good contract does not try to guess the provider's next UUID or timestamp. It specifies **the data shape, temporal semantics, and business relationships the consumer actually depends on**, then verifies them at the right test layer. That way, Pact or Spring Cloud Contract accepts legitimate variation while still catching changes that can break integrations.
