# Date/Time Formats and Specially Structured Data

An HTTP response can be completely valid JSON yet still cause severe bugs in a Java/Spring consumer: `createdAt` switches from UTC to a local time without an offset; `eventId` changes from a UUID to an arbitrary string; monetary amount `12.50` becomes `12.5` or `1250`; or the `items` array switches from holding objects to holding strings. Such changes often go undetected when a contract only checks that "a field is string/number/array".

In **Pact matching rules**, you must express precisely which part of a value is a stable commitment and which part may vary per request or per run. This lesson focuses on dates/times, timezones, timestamps, UUIDs, URIs, decimals, encoded strings, nested objects, and arrays. Examples are set in the context of **Order Service (consumer)** calling **Inventory Service (provider)** over HTTP, writing Pact JVM with **JUnit Jupiter**; contract results can be published to Pact Broker, verified on the provider, and used in CI/CD.

Key thread throughout: **matchers verify declared shapes or matching rules, without automatically proving full business semantics**. A regex accepting a date-like string does not prove it is a real calendar date, later than creation time, in the desired timezone, or has the right TTL.

## 1. Why does special data need dedicated matchers?

Consider a response describing a reservation:

```json
{
  "reservationId": "res-701",
  "status": "RESERVED",
  "createdAt": "2026-12-12T10:15:30Z",
  "expiresAt": "2026-12-12T10:30:30Z",
  "eventId": "1d9e8a0a-9b7e-4ae2-8cdf-91e16d37671b",
  "receiptUrl": "https://files.example.test/receipts/res-701",
  "amount": "12.50",
  "currency": "USD",
  "items": [
    {"sku": "SKU-701", "quantity": 2}
  ],
  "source": {
    "system": "INVENTORY",
    "region": "ap-southeast-1"
  }
}
```

These fields can all be "right-typed" in JSON and still break the consumer:

| Field | Overly Loose Matcher | What the Consumer Actually Needs to Know |
|---|---|---|
| `createdAt` | Any string | Date-time with offset/UTC, parseable and representing an instant |
| `expiresAt` | Any string | Parseable; expiry after creation time per published rule |
| `eventId` | Any string | Valid identifier syntax and usable for deduplication |
| `receiptUrl` | Any string | Valid URI/HTTPS; host scope per agreement |
| `amount` | Any string | Exact decimal representation per unit, scale, and rounding rule |
| `items` | Any array | Each element is an object with `sku` and `quantity` of right types; may need minimum count |
| `source` | Any object | Contains fields consumer needs and stable values if specified |
| `status` | Any string | Must equal `RESERVED` in the successful reservation scenario |

What must be done before picking DSL methods is classifying commitments:

1. **Fixed values in the scenario:** `status=RESERVED`, error code `INSUFFICIENT_STOCK`, unit `currency=USD` when state is defined.
2. **Stable type and structure with dynamic values:** reservation ID, trace ID, creation date, URL carrying a new code.
3. **Mandatory syntax or format:** RFC 3339 with offset, UUID, HTTPS URL, decimal via regular expression.
4. **Relationships across multiple values:** `expiresAt > createdAt`, total equals sum of line items, event IDs non-duplicate.
5. **Time- or state-based commitments:** idempotency, TTL after write, exactly-once event processing.

Pact matchers fit the first three groups best. The last two groups generally require application-level tests or supplementary scenario/stateful tests.

## 2. Date/time concepts to distinguish

In Java, `java.time` types carry distinct semantics:

| Concept | JSON Example | Typical Java Type | What Must Be Agreed Upon |
|---|---|---|---|
| Calendar date (date-only) | `"2026-12-12"` | `LocalDate` | Which calendar; carries no time/offset |
| Local time (time-only) | `"14:30:00"` | `LocalTime` | Whether offset or region dependency applies |
| Offset date-time | `"2026-12-12T17:15:30+07:00"` | `OffsetDateTime` | Valid offsets and precision |
| Absolute UTC instant | `"2026-12-12T10:15:30Z"` | `Instant` | Normalized to UTC or accepts equivalent offsets |
| Zoned date-time | `"2026-12-12T17:15:30+07:00[Asia/Ho_Chi_Minh]"` | `ZonedDateTime` | Zone ID and conversion rules |
| Duration | `"PT15M"` | `Duration` | Units, syntax, whether 0/negative accepted |
| Epoch timestamp | `1797070530000` | `Instant.ofEpochMilli(...)` | **Seconds or milliseconds**, values can be large |
| Offset-less date-time | `"2026-12-12T17:15:30"` | `LocalDateTime` | Insufficient alone to identify a global instant |

Do not use `LocalDateTime` to express an absolute instant if the API does not provide a timezone or offset elsewhere. For instance, `2026-12-12T17:15:30` can refer to many different instants depending on timezone.

### 2.1. One instant can have multiple representations

Two values:

```text
2026-12-12T10:15:30Z
2026-12-12T17:15:30+07:00
```

represent the **exact same instant**. If the contract only requires a valid timestamp with an offset, forcing strings to end with `Z` is too strict. If the API has published that **every timestamp must be canonical UTC with suffix `Z`**, a matcher ending in `Z` reflects the commitment.

Two different contracts:

- **"Offsets allowed"**: consumer needs to parse both `Z` and `+07:00`.
- **"Canonical UTC only"**: provider always returns `Z`; clients and caches can rely on uniform representation.

Do not pick a policy unilaterally before both sides agree.

### 2.2. ISO 8601, RFC 3339, and Java formatters

"ISO 8601" is a broad family of conventions. In HTTP/JSON APIs, RFC 3339 is often an easier timestamp format to publish because it specifies a concrete profile with date, time, and offset, e.g., `2026-12-12T10:15:30Z`.

Java provides formatters such as `DateTimeFormatter.ISO_LOCAL_DATE`, `ISO_OFFSET_DATE_TIME`, and `ISO_INSTANT`. They have specific acceptance ranges that do not necessarily match a hand-written API regex identically.

Specifically, in date/time patterns:

- `yyyy` represents calendar year; `YYYY` is **week-based year**, which can yield different results near year boundaries.
- `MM` is month, `mm` is minute.
- `dd` is day of month, `DD` is day of year.
- `HH` is hour 0–23, `hh` is hour 1–12 in a 12-hour clock.
- `S` denotes fractional seconds in `DateTimeFormatter`; digit counts must be consistent.
- `X`/`XXX` relate to zone offset formatting; use exact formatter semantics.

Such mix-ups may not make JSON invalid by type, yet they break date/time contracts in production.

## 3. Matching rules in Pact: more than exact values

Pact DSL can describe fields by concrete value, by type, or by pattern. With Pact JVM 4.x, common helpers on `PactDslJsonBody` include:

```java
new PactDslJsonBody()
    .stringValue("status", "RESERVED")
    .stringType("reservationId", "res-701")
    .integerType("quantity", 2)
    .stringMatcher(
        "eventId",
        "^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
            + "[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$",
        "1d9e8a0a-9b7e-4ae2-8cdf-91e16d37671b"
    );
```

Meaning:

- `stringValue` enforces a concrete value, fitting `status` in this interaction.
- `stringType` provides a sample value in the mock response and expects the provider to return a string per the type matcher, without forcing the provider to use `res-701`.
- `integerType` requires integer type for the described field.
- `stringMatcher` applies a regex to a string; the example value argument helps the consumer mock server produce a response with concrete data for client deserialization.

**Sample values and matching rules are two separate things.** The mock server returns a sample sufficient for consumer testing, while provider verification uses the matching rule to evaluate the real provider's response. Inspect the generated Pact JSON to see recorded matching rules; do not infer from field names.

### 3.1. Every regex has limits

A regex such as:

```text
^[0-9]{4}-[0-9]{2}-[0-9]{2}$
```

can match `2026-02-30` even though that is not a valid calendar date. Likewise, a hex-group UUID regex does not automatically validate a specific version/variant or that the ID actually exists.

**Syntax matchers do not replace parsers or business checks.** When correctness requires real valid values, test further at the application/provider layer using appropriate parsers, or use format matchers with matching semantics if your Pact version and dialect properly support the requirement.

### 3.2. Does Pact have dedicated date/time matchers?

Pact JVM and Pact specifications support date, time, and timestamp matcher types. However, **DSL overload names, format pattern syntax, and support levels can vary across versions**, especially between library lines and verifier tools. For a lesson requiring exact clarity, the following examples use `stringMatcher` with explicit regexes to avoid coupling to one specific overload.

When a project uses dedicated date/time/datetime matchers:

1. Pin exact Pact JVM and specification versions supported by the toolchain.
2. Verify the pattern syntax used by that matcher; avoid confusing Java `DateTimeFormatter` with pattern syntax in other tools.
3. Generate Pact JSON and inspect the actual matching rules.
4. Ensure the provider verifier understands the same matching rule type, rather than running consumer mock tests alone.

## 4. Choosing a timestamp policy before writing matchers

Suppose the Inventory API commits to:

> `createdAt` and `expiresAt` are UTC timestamp strings, containing date/time to second precision and suffix `Z`; no fractional seconds.

Under this design, a suitable structural regex is:

```text
^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$
```

Matching examples:

- `2026-12-12T10:15:30Z`
- `2027-01-01T00:00:00Z`

Non-matching examples:

- `2026-12-12 10:15:30` — missing `T` and offset.
- `2026-12-12T17:15:30+07:00` — valid as an offset timestamp yet **violates the `Z`-only policy**.
- `2026-12-12T10:15:30.123Z` — contains milliseconds when the contract allows only seconds.
- `12/12/2026 10:15:30` — uses a different text format.

Remember that this regex still accepts values like `2026-13-40T27:90:99Z` syntactically. Parsing tests and business rules should supplement it.

If the contract requires permitting offsets, a pattern with `Z` or `±HH:MM` branches can be used, for example:

```text
^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(Z|[+-][0-9]{2}:[0-9]{2})$
```

This pattern illustrates **syntax**, without guaranteeing dates, hours, or offsets are within valid ranges. With offset timestamps, the consumer should parse with `OffsetDateTime.parse(...)` and verify specific needs. If fractional seconds are present, publish how many digits are allowed (or whether it is flexible) and adjust patterns and tests accordingly.

## 5. Pact JVM: building a response with timestamps and UUIDs

An interaction for `GET /api/reservations/res-701` using Pact JVM with JUnit Jupiter. Example includes necessary imports and places key fields in the response body:

```java
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.Pact;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import au.com.dius.pact.core.model.RequestResponsePact;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(PactConsumerTestExt.class)
class ReservationMetadataPactTest {

    private static final String UTC_SECONDS =
        "^[0-9]{4}-[0-9]{2}-[0-9]{2}T"
            + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z$";

    private static final String UUID_PATTERN =
        "^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
            + "[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$";

    @Pact(consumer = "OrderService", provider = "InventoryService")
    RequestResponsePact readReservation(PactDslWithProvider builder) {
        PactDslJsonBody json = new PactDslJsonBody()
            .stringType("reservationId", "res-701")
            .stringValue("status", "RESERVED")
            .stringMatcher(
                "createdAt", UTC_SECONDS, "2026-12-12T10:15:30Z")
            .stringMatcher(
                "expiresAt", UTC_SECONDS, "2026-12-12T10:30:30Z")
            .stringMatcher(
                "eventId",
                UUID_PATTERN,
                "1d9e8a0a-9b7e-4ae2-8cdf-91e16d37671b");

        return builder
            .given("reservation res-701 exists and is RESERVED")
            .uponReceiving("a request for reservation metadata")
            .path("/api/reservations/res-701")
            .method("GET")
            .headers(Map.of("Accept", "application/json"))
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(json)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "readReservation")
    void consumerCanParseReservationMetadata(MockServer mockServer) {
        ReservationClient client =
            new ReservationClient(mockServer.getUrl());

        ReservationDto response = client.get("res-701");

        assertEquals("RESERVED", response.status());
        assertNotNull(response.eventId());
        assertTrue(response.expiresAt().isAfter(response.createdAt()));
    }
}
```

In this example:

- `ReservationClient` is the consumer's real HTTP adapter; the project must supply it, pointing base URL to `mockServer.getUrl()`.
- `ReservationDto` can use `Instant` for `createdAt`/`expiresAt` and `UUID` for `eventId`; Jackson must be configured to deserialize Java time types if required by the project.
- `given(...)` is the **provider state** used during provider verification; the Pact mock server does not set up database data.
- `stringMatcher` verifies timestamp/UUID shape in the interaction per defined rules, while JUnit assertions check how the consumer parses and uses sample values.

**Critical limitation:** the assertion `expiresAt().isAfter(createdAt())` in the consumer mock test only proves the **adapter can handle the chosen sample**. It **does not prove** every dynamic response from the real provider has `expiresAt > createdAt`. To prove that invariant, write tests calling the real provider and comparing both values under a defined state.

### 5.1. Do not test a different HTTP client from production

A simple adapter using Spring `RestClient`:

```java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;
import java.time.Instant;
import java.util.UUID;

record ReservationDto(
    String reservationId,
    String status,
    Instant createdAt,
    Instant expiresAt,
    UUID eventId
) {}

final class ReservationClient {

    private final RestClient http;

    ReservationClient(String baseUrl) {
        this.http = RestClient.builder()
            .baseUrl(baseUrl)
            .build();
    }

    ReservationDto get(String reservationId) {
        return http.get()
            .uri("/api/reservations/{id}", reservationId)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(ReservationDto.class);
    }
}
```

With `Instant`/`UUID`, confirm Jackson and Java time support modules are configured in the test environment identically to production. Pact returning a valid sample does not guarantee a test-constructed mapper has the same configuration as the live mapper. If tests use `new RestClient.Builder` differently from deployed Spring configuration, inject or reuse the appropriate serializer/HTTP client setup.

## 6. Fractional seconds, precision, and rounding

Timestamps can appear with varying precisions:

```text
2026-12-12T10:15:30Z
2026-12-12T10:15:30.1Z
2026-12-12T10:15:30.123Z
2026-12-12T10:15:30.123456Z
```

All of these can represent timestamps with fractional seconds, yet a consumer using a rigid formatter expecting exactly three millisecond digits may fail on six microsecond digits. Conversely, for an API committed to **exact millisecond precision**, switching to whole seconds or microseconds can be a contract change.

Agree on:

- Are the `T` separator and `Z` suffix mandatory?
- Are offsets supported or canonical UTC only?
- Are fractional seconds permitted? If so, from how many to how many digits?
- Does the provider round or truncate fractional parts?
- Does the consumer compare **instants** or need exact string/offset preservation?
- How are formats versioned when changed?

A regex allowing **zero or 1–9 fractional-second digits**, still with suffix `Z`, can be written:

```text
^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,9})?Z$
```

In a Java string literal, the dot must be escaped as `\\.`; for example:

```java
String utcWithFraction =
    "^[0-9]{4}-[0-9]{2}-[0-9]{2}T"
        + "[0-9]{2}:[0-9]{2}:[0-9]{2}"
        + "(\\.[0-9]{1,9})?Z$";
```

Confirm the regex tool in use understands the same escaping/matching rules. This regex still does not check real calendar validity and does not measure provider timestamp accuracy against system state.

## 7. Timezones, DST, and system-clock drift

Timezone is not just a formatting concern. If an API returns a local date-time without an offset, a moment during a Daylight Saving Time (DST) transition may **not exist** or may occur **twice** in some regions.

For example, in a DST-observing zone, `2026-11-01T01:30:00` can carry two different meanings depending on offset. `2026-11-01T01:30:00-04:00` and `2026-11-01T01:30:00-05:00` are two distinct instants despite sharing the same local time.

Common risks:

1. Provider serializes `LocalDateTime`, while consumer interprets it as UTC.
2. Server runs in a timezone different from the developer's local machine, causing misinterpretation.
3. Using `ZoneId.systemDefault()` in tests makes results depend on the CI runner.
4. Formatting tools use `YYYY` instead of `yyyy`, causing unexpected years on the last few days of the year.
5. Comparing timestamps as local strings rather than converting to `Instant`.
6. Clock skew between services causes "creation time must equal now" assertions to fail.

For an API based on absolute instants, the simplest and most stable approach is publishing UTC `Z` or requiring full offsets, then parsing with `Instant`/`OffsetDateTime`. When an API truly needs **local calendar date/time in a region**, publish the `ZoneId` or DST handling rules.

### 7.1. Isolating the clock on the provider

Provider verification needs to prepare states, yet should not force consumer tests to demand the exact timestamp of test execution time. With Spring, inject `Clock`:

```java
@Service
class ReservationClockService {

    private final Clock clock;

    ReservationClockService(Clock clock) {
        this.clock = clock;
    }

    Instant now() {
        return Instant.now(clock);
    }
}
```

In integration tests, supply a fixed clock:

```java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-12-12T10:15:30Z"),
    ZoneOffset.UTC
);
```

This snippet illustrates a time fixture; the project needs bean/constructor injection configured so the real service uses `fixedClock` during tests. When applied, a reservation with a 15-minute TTL will have `createdAt=2026-12-12T10:15:30Z` and `expiresAt=2026-12-12T10:30:30Z` per the agreed policy.

Do not use `Thread.sleep(...)` to "wait until expiration" when clock and state can be controlled. Real-time tests are both slow and potentially flaky.

## 8. Checking validity and relationships between timestamps

Pact regexes can verify timestamp **shape**, yet these rules are not automatically proved:

- `createdAt` is an existing, parseable date-time.
- `expiresAt` is greater than `createdAt`.
- TTL equals 15 minutes for a specific reservation type.
- Event time is not earlier than transaction commit time, if that is a commitment.
- Timestamps do not drift beyond allowed thresholds per API policy.

In provider integration tests, real outcomes can be verified with Java time:

```java
@Test
void reservationHasExpectedTtl() throws Exception {
    // Fixture guarantees reservation res-701 exists and Clock is fixed.
    MvcResult mvcResult = mvc.perform(
            get("/api/reservations/res-701")
                .accept(MediaType.APPLICATION_JSON))
        .andExpect(status().isOk())
        .andReturn();

    JsonNode json = objectMapper.readTree(
        mvcResult.getResponse().getContentAsString());

    Instant createdAt = Instant.parse(
        json.path("createdAt").asText());
    Instant expiresAt = Instant.parse(
        json.path("expiresAt").asText());

    assertTrue(expiresAt.isAfter(createdAt));
    assertEquals(Duration.ofMinutes(15),
        Duration.between(createdAt, expiresAt));
}
```

Example assumes injected `MockMvc mvc` and `ObjectMapper objectMapper`, plus controlled fixtures and `Clock`. If business rules allow TTL to vary by SKU/order type, tests must apply the published rule rather than freezing 15 minutes across all scenarios.

This test differs from a Pact consumer test: it calls the real provider application and evaluates **the relationship between two fields in the same response**. The Pact verifier must still run separately to ensure the provider response matches the matching rules requested by the consumer.

## 9. UUIDs and structured identifier formats

A UUID-style `eventId` typically has the form:

```text
1d9e8a0a-9b7e-4ae2-8cdf-91e16d37671b
```

In Pact JVM, `stringMatcher` can be used with a hex-group regex:

```java
String uuidPattern =
    "^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
        + "[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$";

PactDslJsonBody json = new PactDslJsonBody()
    .stringMatcher(
        "eventId",
        uuidPattern,
        "1d9e8a0a-9b7e-4ae2-8cdf-91e16d37671b"
    );
```

This regex verifies only standard 8-4-4-4-12 UUID **shape**. It does not verify system-meaningful version/variant bits and does not prove uniqueness over time. If business rules require non-duplicate event IDs, test the database/idempotency store or multi-message processing flows.

In the Java consumer:

```java
UUID id = UUID.fromString(response.eventId());
```

This is a useful parse check, yet do not assume `UUID.fromString` replaces all strict API formatting policies: also verify canonical representation or version requirements if part of the contract.

Do not use a concrete UUID as an expectation for **every** provider response when IDs are generated per creation. The sample value used for Pact mock is not "the ID the provider must issue".

### 9.1. Non-UUID IDs

`reservationId` might be `res-701`, ULID, Snowflake ID, or an opaque string. If the API does not publish a format, the consumer should treat it only as an **opaque identifier** and avoid parsing it as a UUID. A misplaced UUID matcher can block the provider for a reason outside the contract.

If the consumer needs to distinguish prefixes by resource, e.g., `^res-[0-9]+$`, agree on this policy before locking it into Pact. Changing from `res-701` to `reservation-701` can be breaking if the client actually relies on the prefix, yet not necessarily breaking if the client only stores and sends back an opaque ID.

## 10. URIs, URLs, and resource access data

A response might contain:

```json
{
  "receiptUrl": "https://files.example.test/receipts/res-701"
}
```

Three layers of commitment must be separated:

1. **Syntax:** string parses into a `URI`, containing suitable scheme/authority/path.
2. **Communication policy:** does the API allow only `https` or relative URIs; are host/path constrained?
3. **Resource behavior:** is the URL reachable, does it need a token, when does it expire, and does it return the right content type?

A Pact regex fits if a fixed host is a commitment:

```java
new PactDslJsonBody()
    .stringMatcher(
        "receiptUrl",
        "^https://files[.]example[.]test/receipts/[A-Za-z0-9_-]+$",
        "https://files.example.test/receipts/res-701"
    );
```

Yet if the provider uses regional hosts, CDNs, or signed query URLs, a pattern locked to one host may be too strict. In that case, check only scheme/format in Pact, while checking host rules, signatures, expiration, and reachability at an appropriate integration/security layer.

In Java, `URI.create(...)` helps parse syntax. Do not trust a syntactically valid URL as safe for the server to fetch arbitrarily; concerns like SSRF, redirects, host allowlists, and access permissions must be controlled outside Pact matchers.

## 11. Decimals, currencies, and precision-sensitive values

JSON has a single `number` type, not distinguishing `BigDecimal` from `double` in data representation. Java has multiple numeric types with different properties. With money, `double` can introduce inaccuracies during calculations due to binary representation; many APIs choose:

- **Integer minor units:** `amountMinor: 1250` with `currency: "USD"`, meaning 12.50 USD by currency convention.
- **Decimal strings:** `amount: "12.50"` with explicit scale/precision rules.
- **JSON numbers:** `amount: 12.50` while controlling mapper/precision and representation semantics.

If using decimal strings with two decimal digits per contract, declare:

```java
new PactDslJsonBody()
    .stringMatcher(
        "amount",
        "^[0-9]+[.][0-9]{2}$",
        "12.50"
    )
    .stringValue("currency", "USD");
```

This pattern accepts non-negative strings with exactly two digits after the dot. It **does not** check maximum amounts, tax logic, rounding modes, or total-sum relationships. In Java, use `new BigDecimal("12.50")` to avoid losing decimal precision via `double` when policy demands exact scale.

For negative numbers or currencies with different minor units, patterns must reflect the real contract; do not apply `[0-9]{2}` mechanically to every currency. If the consumer only reads a JSON number and does not depend on textual formatting, a numeric type matcher may fit better than forcing raw JSON text to have exactly two digits.

## 12. Encoded data: Base64, hashes, and special strings

Fields like `signature`, `payloadBase64`, `sha256`, or `tokenId` may all be strings yet cannot share interchangeable matchers:

| Field | Typical Syntax Commitment | Supplementary Checks Needed |
|---|---|---|
| `payloadBase64` | Base64 per specified alphabet/variant | Decodable, valid size, valid content if part of contract |
| Hex `sha256` | 64 hex characters | Does hash match the original payload |
| `signature` | Base64/hex/structured signature form | Verify signature with trusted key/mechanism |
| `duration` | String like `PT15M` | Parse `Duration` and check against TTL rule |
| `locale` | Language tag like `vi-VN` | Is it in supported set and does fallback work |
| `version` | Semantic versioning string if used | Version compatibility, prerelease, and comparison rules |

Example matcher for hex-encoded SHA-256 hash:

```java
new PactDslJsonBody()
    .stringMatcher(
        "sha256",
        "^[0-9a-fA-F]{64}$",
        "0123456789abcdef0123456789abcdef"
            + "0123456789abcdef0123456789abcdef"
    );
```

The matcher proves only that the field looks like a hex-encoded hash; it **does not** verify the hash matches content. For Base64, an alphabet-matching regex is also insufficient to prove valid padding or decoded content. If the consumer depends on decoded content, add unit/integration tests for the decoder and inner content format.

Never use Pact artifacts to hold real API keys, live tokens, or secret production signatures. Use safe dummy data sufficient to prove structure.

## 13. Nested objects and arrays: checking the entire required shape

Special data frequently lives inside objects and arrays rather than flat fields. For example:

```json
{
  "source": {
    "system": "INVENTORY",
    "region": "ap-southeast-1"
  },
  "items": [
    {"sku": "SKU-701", "quantity": 2}
  ]
}
```

Pact JVM DSL supports building object/array structures and using matchers inside them. Illustrative example:

```java
PactDslJsonBody json = new PactDslJsonBody()
    .object("source")
        .stringValue("system", "INVENTORY")
        .stringType("region", "ap-southeast-1")
    .closeObject()
    .minArrayLike("items", 1)
        .stringType("sku", "SKU-701")
        .integerType("quantity", 2)
    .closeObject()
    .closeArray();
```

The goal of `minArrayLike("items", 1)` is to describe an array with a minimum element count per the matcher rule, with a sample element object containing `sku` and `quantity`. Exact builder details and sample element counts can depend on Pact DSL overloads/versions; inspect the matching rules generated in Pact JSON when applying.

Do not treat an array-type matcher as guaranteeing all collection business rules:

- Does the consumer need **exactly one** item or just at least one item?
- Does element order matter?
- May `sku` repeat within the same reservation?
- Must total `quantity` equal the reserved quantity?
- Can the provider add optional fields to each element?
- Is an empty array valid for a specific state?

These questions determine whether to use flexible matchers, exact arrays, or stateful provider tests. If the consumer relies on an exact element count, an "at least one" matcher alone may be too loose.

### 13.1. Maps with dynamic keys and discriminated unions

Some APIs return maps with non-fixed keys:

```json
{
  "attributes": {
    "warehouse:HCM": "available",
    "warehouse:HAN": "reserved"
  }
}
```

If the consumer treats keys as dynamic, do not write contracts requiring two specific warehouse IDs unless they are truly commitments. Yet an "any object" matcher skips checking that values are status strings. Check per-key/value matcher capabilities of your Pact version, or design the response as an array of objects with a clearer schema if the API is under your team's control.

For multi-form payloads, use a discriminator field such as `kind`:

```json
{"kind":"CARD","card":{"last4":"1234"}}
```

and

```json
{"kind":"BANK_TRANSFER","bankTransfer":{"reference":"TR-701"}}
```

Separate Pact interactions per `kind` help the consumer verify the branches it genuinely supports. Do not match `kind` with "any string" if branching logic relies on its value. JSON Schema/OpenAPI can supplement with `oneOf`/discriminator to publish payload variants; Pact tests verify described interactions.

## 14. Absent, null, empty, and default values

In JSON, the following cases have distinct semantics:

```json
{}
```

```json
{"completedAt": null}
```

```json
{"completedAt": ""}
```

```json
{"completedAt": "2026-12-12T10:15:30Z"}
```

If a reservation is not yet completed, the API may specify `completedAt` is **omitted**, or appears as `null`. A standard string matcher requires a string value and therefore will not fit either of the first two states.

Publish and verify:

- Is the field required in every response or only in certain states?
- Does `null` mean "not yet completed", "unknown", or "not applicable"?
- Is an empty string accepted?
- If the field is absent, how does the consumer's Jackson record/DTO handle it?
- If `completedAt` is added to the response, do older consumers ignore the unknown property?

With changing states, write separate Pact interactions: `RESERVED` without `completedAt`, `CONFIRMED` with a valid timestamp. Multi-step state transitions still need provider integration tests.

## 15. How do matching rules, generators, and provider states differ?

These three mechanisms are easy to confuse:

| Mechanism | Primary Effect | What Does It Not Prove? |
|---|---|---|
| **Matcher** | Specifies which actual values match an expectation | Does not create the right business state |
| **Sample value / generator** | Supplies or generates values for mock/request/response per spec and tool capability | Does not prove the real provider has matching semantics |
| **Provider state** | Prepares preconditions for verification, e.g., reservation exists | Does not replace postcondition tests |

In the example:

- `stringMatcher("createdAt", ..., "2026-12-12T10:15:30Z")` provides a **sample value** the mock response can return and a **matcher** for the verifier to evaluate the actual response.
- `given("reservation res-701 exists")` names the **state** provider verification needs to prepare.
- A generator mechanism (if used and supported by the Pact version) can substitute data in the interaction at the appropriate stage; check generated artifacts and verification output rather than assuming generators behave identically across all toolchains.

Do not use runtime `Instant.now()` as an example value in Pact and expect it to match the provider's clock: contract generation and verification may run hours or days apart. Choose stable samples, use matchers for varying properties, and use provider states/`Clock` for business tests.

## 16. Provider verification and time-dependent test data

Consumer Pact tests run only against Pact's mock server. After publishing the Pact to the Broker, the provider runs provider verification against the real application and compares responses against matchers.

State example for Inventory Service:

```java
@State("reservation res-701 exists and is RESERVED")
void reservationExists() {
    inventoryTestFixture.replaceReservation(
        "res-701",
        "RESERVED",
        Instant.parse("2026-12-12T10:15:30Z"),
        Instant.parse("2026-12-12T10:30:30Z")
    );
}
```

`inventoryTestFixture` is a test utility the project must provide; it is not a built-in Pact API. When running the verifier, ensure:

1. The test database has reservation `res-701` with matching data.
2. Tests can run repeatedly without interference from stale data.
3. States do not depend on interaction execution order.
4. Timestamps do not drift uncontrollably with the system clock.
5. No production system access is required.
6. If tests run in parallel, fixtures do not share mutable resources without isolation.
7. Responses are produced by the real controller/service, not replaced by a provider-side stub returning canned bodies.

If a timestamp matcher checks only format yet the provider returns an expiry before creation time, provider verification can still pass. That is not a Pact bug: the contract does not check that relationship. Add stateful tests checking TTL or state transition rules.

## 17. Changes that can break the consumer despite unchanged JSON type

Some seemingly small changes affect the client:

| Provider Change | Why Can It Break? | Check That Should Exist |
|---|---|---|
| UTC `Z` switches to local date-time without offset | Consumer cannot determine instant | Pact timestamp matcher and parse test |
| Timestamp string switches to epoch milliseconds | `Instant` DTO expecting string may fail deserialization | Contract with specific type/format |
| Fractional seconds change from 3 digits to 9 digits | Rigid parser/formatter may fail | Matcher and parser test for valid precisions |
| `eventId` changes from UUID to opaque string | Client parsing as `UUID` fails | UUID matcher when UUID is a commitment |
| `amount` changes from `"12.50"` to `12.5` | String-to-number change and scale rule | Pact matcher, JSON Schema, and money test |
| `receiptUrl` switches to relative URI | Client expects absolute HTTPS URL | Matching URI matcher/parser |
| `items` changes from array of objects to map | DTO structure changes | Pact DSL nested/array matcher |
| `completedAt` changes from absent to null | Consumer handles null differently from absent field | State-specific Pact interactions |
| Order of `items` changes when business-meaningful | Consumer picks wrong element if order-dependent | Sort/ordering rule test |
| `expiresAt` still valid timestamp yet TTL drops from 15 min to 5 min | Breaks timing flow without schema change | Provider stateful test and semantic review |

Do not conclude "non-breaking" simply because a field remains a string. When changing formats, test the consumer's real parser and review published business rules.

## 18. Using JSON Schema/OpenAPI and Spring Cloud Contract alongside Pact

Pact expresses interactions used by consumers. When broader field descriptions are needed, OpenAPI 3.1/JSON Schema can declare:

```yaml
type: object
required: [reservationId, createdAt, expiresAt]
properties:
  reservationId:
    type: string
  createdAt:
    type: string
    format: date-time
  expiresAt:
    type: string
    format: date-time
  eventId:
    type: string
    format: uuid
  amount:
    type: string
    pattern: '^[0-9]+[.][0-9]{2}$'
```

`format: date-time` and `format: uuid` help readers and some validators understand intent, though check whether your validator enforces `format` as an assertion or treats it only as annotation. JSON Schema does not automatically prove `expiresAt > createdAt` or TTL. Also avoid dropping every JSON Schema 2020-12 keyword into OpenAPI 3.0 assuming tools interpret it like OpenAPI 3.1.

If the team uses Spring Cloud Contract (SCC), a Groovy contract can describe requests and responses with dynamic fields using appropriate matchers:

```groovy
Contract.make {
    description "Read reservation metadata"

    request {
        method GET()
        url "/api/reservations/res-701"
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            reservationId: "res-701",
            status: "RESERVED",
            createdAt: "2026-12-12T10:15:30Z"
        )
    }
}
```

The SCC example above uses literal responses to illustrate the skeleton, **without** dynamic matchers for `createdAt` yet. In real systems, configure SCC matchers per chosen DSL/version if timestamps vary. Do not equate Pact matching syntax with SCC: the two systems use distinct DSLs and test/stub generation mechanisms. SCC Verifier verifies the real provider via generated tests, while Stub Runner serves consumer tests from stub artifacts.

## 19. CI/CD: keeping matchers consistent across versions

A Pact pipeline typically follows this flow:

```mermaid
flowchart TD
    A[Consumer writes matchers and example data] --> B[JUnit Jupiter Pact consumer test]
    B --> C[Pact JSON with matching rules]
    C --> D[Publish to Pact Broker by consumer version]
    D --> E[Provider sets up state and runs verification]
    E --> F[Publish result by provider version]
    F --> G[Check can-i-deploy for target environment]
    G --> H[Deploy and monitor live data]
```

How to verify reliability of special-data contracts:

- **At the consumer:** tests invoke the real HTTP client and serializer/deserializer; do not write Pact DSL and ignore the response.
- **At the artifact:** confirm `Pact JSON` contains matching rules as designed, especially regexes, data types, arrays, and required fields.
- **At the provider:** states must be deterministic and isolated; responses are produced by real controllers/services, not replaced by mocks returning canned bodies.
- **At the business layer:** verify valid timestamp parsing, TTL, deduplication, monetary invariants, and multi-field relationships via integration/scenario tests.
- **Before deployment:** use versioned verification evidence; `can-i-deploy` evaluates only published/verified interactions and does not prove unstated commitments.
- **After deployment:** monitor timestamp parse failures, missing timezones, malformed UUIDs, currency issues, and event processing without logging tokens, signatures, or PII.

When upgrading Pact JVM, Pact specification, or the provider verifier, confirm date/time/regex matchers remain consistently supported. Do not run only consumer mock tests and assume a new matcher will definitely work during provider verification.

## 20. Common mistakes when using matchers for special data

**Using `stringType` for all timestamps.** The matcher accepts strings lacking timezones or completely invalid formats. Choose a clear format policy and matching parse tests.

**Using regex to "prove a valid calendar date".** Format regexes do not exclude February 30 or month 13. Use Java time parsers and semantic tests.

**Asserting fixed timestamps from live environments.** When the provider returns `Instant.now()`, exact expectations make tests fail over time. Use examples and matchers; when exactness is needed, fix `Clock` in provider tests.

**Confusing offsets with timezones.** `+07:00` is an offset, not synonymous with the full rule set of `Asia/Ho_Chi_Minh` or another zone across all dates.

**Confusing numeric timestamps with date-time strings.** A `173...` field may represent seconds or milliseconds; same JSON number yet differing by a factor of a thousand in actual instant if units change.

**Forcing every UUID to equal the sample.** Dynamically generated IDs need a format matcher if UUID is a commitment, not the exact literal across all responses.

**Locking URL host when only a valid URI is needed.** CDNs or regional hosts may change validly. Yet if the client depends on host/scheme, protect that commitment.

**Checking decimals as floating point while ignoring units.** Value `12.50` might be USD, cents, or another measurement. Document units and test rounding policies.

**Accepting any object/array.** Overly loose matchers miss renamed fields, wrong element types, and collection shape changes.

**Assuming matchers prove idempotency or side effects.** Pact response matchers do not prove IDs are unique, expirations are right, or stock was deducted accurately. Use appropriate stateful tests.

## 21. Design and testing checklist

- [ ] Identified which fields need exact values, types, regexes, or structural matchers.
- [ ] Timestamps have clear policies on date-only/instant/offset/zone, fractional seconds, and epoch units.
- [ ] Timestamp matchers reflect the exact representations the consumer genuinely accepts.
- [ ] Consumer Java time parsers are tested on supported format samples.
- [ ] Dynamic fields like UUID/URI are not locked to runtime IDs/hosts outside the contract.
- [ ] UUID/URI/hash/Base64 rules are verified at syntax level; supplementary semantics are tested separately.
- [ ] Clarified whether decimals are JSON numbers, decimal strings, or integer minor units, plus rounding rules.
- [ ] Nested objects/arrays have matchers for elements and required counts/members.
- [ ] Null, absent, and empty are defined per state.
- [ ] Contracts contain no live-system timestamps, tokens, signatures, or sensitive personal data.
- [ ] Pact consumer tests run through the consumer's real HTTP adapter with JUnit Jupiter.
- [ ] Provider states are prepared and isolated, with controlled `Clock` if tests depend on time.
- [ ] Multi-field invariants like `expiresAt > createdAt` are tested against the real provider, not just mock examples.
- [ ] Pact JSON, matching rules, and verification results are managed by version.
- [ ] Pipeline separates consumer mock tests, provider verification, and business/stateful tests.
- [ ] Format or unit changes are evaluated as potential breaking changes even when JSON type stays unchanged.

**Conclusion:** For date/time and special data types, a good matcher is not "as broad as possible" but reflects **the exact part of the interface the consumer depends on**. Pact JVM helps verify syntax, types, and structure at request/response boundaries; Java time, data parsers, and provider stateful tests prove constraints a single matcher cannot see. Combining these layers with provider states, Pact Broker, and CI/CD catches format and semantic shifts before they break integration.
