# Changing Units, Formats, and Data Meaning While Keeping the Schema Unchanged

An API change can break integrations even though JSON remains valid, field names do not change, and data types stay identical. For example, `price.amount` stays a JSON number yet the provider switches units from **VND (đồng)** to **minor units (xu)**, or `occurredAt` stays an integer yet switches from **Unix seconds** to **Unix milliseconds**. Pact type matchers may still PASS; Jackson still deserializes into `BigDecimal` or `long` normally; yet the consumer miscalculates prices or misinterprets timestamps.

This is the category of **semantic data changes**. They are dangerous because the schema shape stays intact while the meaning the consumer attaches to values changes. Contract testing cannot check only "does the field exist with the right type"; contracts must express the conventions consumers depend on: units, scale, timezones, formats, value ranges, signs, precision, rounding rules, enum codes, and business meanings.

This lesson belongs to the **Contract Evolution** chapter of the Java/Spring contract testing module using Pact, Pact Broker, and Spring Cloud Contract. We analyze common semantic changes, how to detect them with contract examples/matchers and semantic assertions, how to organize Java DTOs/value objects, how to manage migration and versioning, and the limits of schema validation and provider verification.

## 1. Why Do Consumers Break Even When the Schema Is Unchanged?

Suppose a consumer receives:

```json
{
  "amount": 12500,
  "currency": "VND"
}
```

Both API versions share:

- `amount`: JSON number.
- `currency`: string.
- Same object names and JSON structure.
- Same HTTP status and content type.

Yet the meaning can differ:

| Version | `amount` means | Sample value | Actual money amount |
|---|---|---:|---:|
| API V1 | Major units (VND) | 12500 | 12,500 VND |
| API V2 | Minor units | 12500 | 125 VND if 100 minor units = 1 VND |

Consumer V1 still parses the number 12500. No JSON error occurs, no type mismatch occurs, yet display or calculations can be off by 100x.

Another example:

```json
{
  "occurredAt": 1790849730
}
```

If V1 defines epoch seconds while V2 switches to epoch milliseconds, both are integers yet the time value is interpreted differently. Consumers may display dates far in the future or reject them as out-of-range.

**Schemas answer "what shape does the data have?"; contracts must also answer "what does the data mean and how may consumers interpret it?".**

## 2. Semantic Dimensions That Must Be Treated as Part of the Contract

| Data dimension | Example change without changing schema | Risk |
|---|---|---|
| Measurement unit | VND → minor unit; meters → centimeters | Scale mismatch, wrong calculation results |
| Time unit | Seconds → milliseconds | Wrong timestamps, timeouts |
| Timezone | Local time → UTC; dropped offset | Hour shifts, wrong ordering |
| Format | ISO date → locale date string | Parse errors or misinterpretation |
| Enum meaning | `ACTIVE` shifts from "for sale" to "approved" | Wrong business branch |
| Sign and direction | Positive debit → negative debit | Reversed addition/subtraction |
| Percentage/ratio | `0.15` meaning 15% → 0.15% | Wrong prices/taxes/commissions |
| Precision | Monetary rounding 2 decimals → 4 decimals | Wrong totals and reconciliation |
| Calendar timezone | Business date in UTC → store timezone | Wrong end-of-day cutoff |
| Sentinel values | `0` means free → `0` means unknown | Wrong fallback |
| Collection order | Sorted by price → sorted by time | Wrong UI or decisions |
| Identifiers | Case-sensitive SKU → case-insensitive SKU | Duplicate or unfound entities |
| Value range | Always positive integers → negatives allowed | Broken validation and logic |
| Null convention | Null means "unknown" → "not applicable" | Consumer handles fallback wrongly |

These dimensions can appear in HTTP responses, requests, message payloads, metadata, or headers. When consumers depend on them, describe them in contracts and verify them during provider verification.

## 3. Measurement Units: Right Number Type Can Still Have the Wrong Unit

### 3.1. Currency and Minor Units

Financial APIs typically represent money in one of two ways:

**Decimal in major currency units:**

```json
{
  "amount": 12500.50,
  "currency": "VND"
}
```

**Integer in minor units:**

```json
{
  "amountMinor": 1250050,
  "currency": "VND"
}
```

Both models convert cleanly when scale conventions are clear. Yet keeping the name `amount` and number type while silently changing scale escapes schema detection.

Nor should you assume all currencies share the same decimal places. Some currencies lack minor units in common usage, while others have two or three decimal places. Scale rules must bind to currency and business rules rather than hardcoding one divisor everywhere.

**Recommendation:** use unit-explicit field names where possible, such as `amountMinor`; if keeping generic `amount`, explicitly document currency and unit conventions in the API contract/documentation alongside representative test vectors.

### 3.2. Length and Distance

`distance: 1500` could mean 1,500 meters or 1,500 kilometers. A JSON number matcher cannot tell them apart. Renaming to `distanceMeters` or adding `unit` reduces ambiguity:

```json
{
  "distance": {
    "value": 1500,
    "unit": "m"
  }
}
```

If an already-released API cannot change fields, state units explicitly in the contract, add tests for converting to consumer units, and never leave clients to guess.

### 3.3. Temperature, Speed, and Ratios

The same number `25` could be Celsius or Fahrenheit. The same `90` could be km/h or mph. Ratios can be integer percentages (`15`) or decimal ratios (`0.15`). All share the same number type yet mean different things.

Tests should use values that cleanly separate scales—for example, temperatures where the two scales yield starkly different outcomes—avoiding special points like 0 or 100 that expose fewer mismatches.

## 4. Time: Seconds, Milliseconds, Timezones, and Calendar Dates

### 4.1. Epoch Seconds vs. Epoch Milliseconds

Two JSON payloads:

```json
{"occurredAt": 1790849730}
```

```json
{"occurredAt": 1790849730000}
```

Both fields are JSON integers. If consumers convert directly to Java time via the corresponding API, one produces the wrong instant whenever units mismatch.

In Java, express units right at the boundary:

```java
Instant fromEpochSeconds(long value) {
    return Instant.ofEpochSecond(value);
}

Instant fromEpochMillis(long value) {
    return Instant.ofEpochMilli(value);
}
```

Do not write an ambiguous helper named `toInstant(long timestamp)` without a clear unit contract. Where possible, use distinct types/value objects so milliseconds cannot accidentally be passed into a seconds method.

### 4.2. UTC Instants vs. Local Date-Times

`2026-12-12T09:00:00Z` is a UTC instant. `2026-12-12T09:00:00` has no offset or timezone. They are two distinct representations even though both are strings.

Several Java types carry distinct semantics:

| Java type | Appropriate meaning |
|---|---|
| `Instant` | A point on the UTC timeline |
| `OffsetDateTime` | Date and time with a specific offset |
| `ZonedDateTime` | Date and time bound to zone rules |
| `LocalDateTime` | Local date and time, not an unambiguous instant on its own |
| `LocalDate` | Calendar date without time or timezone |

Never parse a local datetime as UTC by attaching `ZoneOffset.UTC` unless the API guarantees UTC. For store schedules, cutoff dates, or business dates, timezone can dictate the final outcome.

### 4.3. Daylight Saving Time and Business Dates

A timestamp with a timezone offset does not necessarily express full **timezone rules**. For instance, `2026-10-25T02:30:00+02:00` and `2026-10-25T02:30:00+01:00` can both occur during a daylight saving transition. If business logic needs local store time, keeping only local time without a zone ID may be insufficient.

Contracts should specify whether the API transmits:

- UTC instant.
- Offset date-time.
- Local date-time plus separate timezone/zone ID.
- Or calendar date in a business timezone.

Consumer tests must verify parsing and conversion, not merely regex matching strings.

## 5. Formats and String Normalization

### 5.1. Same String, Different Format

Example `date`:

```json
{"date": "12/11/2026"}
```

This string can mean November 12 or December 11 depending on locale. An API changing from `yyyy-MM-dd` to `dd/MM/yyyy` still returns a string; Pact `stringType` will not catch the format change.

If the contract requires an ISO date, e.g. `2026-11-12`, explicitly test the format and consumer parser. Avoid locale-ambiguous date strings.

### 5.2. Identifier Normalization

`sku` conventions can change:

- V1: case-sensitive (`abc-1` differs from `ABC-1`).
- V2: normalized to uppercase before lookup.
- V3: leading/trailing whitespace trimmed.

All remain JSON strings. Yet consumers may cache keys, compare strings, or echo SKUs under old semantics. Contracts must define canonical forms and test casing, whitespace, and Unicode normalization cases when relevant to business rules.

### 5.3. Unicode and Encoding

Two strings can look identical visually yet contain different code points. For instance, accented characters can be precomposed or base character + combining mark. If identifiers or matching keys depend on byte/string equality, changing normalization breaks integration even though JSON renders similarly.

You do not need complex Unicode regexes for every text field in Pact. Specifically for fields used as keys, lookup identifiers, or signatures, specify normalization/encoding rules and provide real test vectors.

## 6. Enum Meanings and Business States

A `status` field stays a string, yet its value's meaning can shift. For example:

| Value | Old semantics | New semantics |
|---|---|---|
| `ACTIVE` | Product available for sale | Product passed review, not necessarily for sale |
| `PENDING` | Awaiting payment | Awaiting identity verification |
| `CANCELLED` | Cancelled by customer | Also includes automatic expiration |
| `COMPLETED` | Shipped | Record closed, not necessarily shipped |

A consumer may treat `ACTIVE` as the condition to enable the buy button. If the provider reuses the enum while changing semantics, Pact equality against `ACTIVE` still PASSES. This is why contracts must document **value semantics**, not just list valid strings.

If a new state truly means something else, add a new enum value or clearly named field; never repurpose an old value for a new meaning. Consumers must handle unknown enums with explicit policies: fail fast, safe fallback, or ignore per domain rules.

## 7. Signs, Directions, and Calculation Conventions

In a ledger, `amount` can represent:

- Positive numbers for both debits and credits, with `direction` indicating sign.
- Negative for debits, positive for credits.
- Unsigned magnitudes paired with transaction types.

Switching from the first convention to the second without changing the schema can cause consumers to add/subtract backward. A number matcher cannot detect it.

For example, a contract separating the fields:

```json
{
  "amount": 12500,
  "direction": "DEBIT",
  "currency": "VND"
}
```

If a new convention uses negative numbers for debits, document it clearly and test paired vectors:

| Transaction | Convention A | Convention B |
|---|---:|---:|
| Debit 12,500 VND | `amount=12500, direction=DEBIT` | `amount=-12500` |
| Credit 12,500 VND | `amount=12500, direction=CREDIT` | `amount=12500` |

Do not test only a single positive transaction; test both debits and credits to catch sign flips. For balances, test aggregate formulas and invariants such as `openingBalance + credits - debits = closingBalance` under the chosen convention.

## 8. Precision, Rounding, and Overflow

The schema may keep number/decimal while the provider changes:

- Scale from 2 decimal places to 4 decimal places.
- Rounding from half-up to half-even.
- Computing tax before discount instead of after discount.
- Switching Java `BigDecimal` to `double`.
- Allowing values exceeding the integer range used by consumers.

Consumers still deserialize numbers, yet business results diverge.

### 8.1. BigDecimal vs. Floating Point

For money, Java should generally use `BigDecimal` rather than `double` to avoid binary representation errors. Agree on:

- Maximum precision.
- Scale.
- Rounding mode.
- When rounding applies (per line item, subtotal, or final total).
- Currency-specific fraction digits.
- How decimals serialize to JSON.

### 8.2. Boundary Test Vectors

A test using only `10.00` does not verify rounding. Choose values where different rounding rules yield different outcomes—such as tie cases, negative numbers if allowed, very large numbers, and high-precision decimals.

| Check type | Purpose |
|---|---|
| Typical values | Verify baseline flow |
| Scale boundary values | Detect rounding/truncation |
| Tie values | Distinguish rounding modes |
| Negative values | Verify sign conventions |
| Large values | Detect overflow or precision loss |
| Different currencies | Expose hardcoded fraction-digit assumptions |

Never put entire financial algorithms inside Pact matchers. Contracts guard boundary representation and meaning; unit/property-based tests guard internal computations.

## 9. Sentinel Values, Null, and Missing

A numeric field can overload `0` with multiple meanings:

- Actual numeric value zero.
- No data.
- Not yet calculated.
- Not applicable.
- Infinite or unlimited (if domain defines it).

Similarly, `null` may mean unknown, disallowed, or nonexistent. A missing field may signify an old provider or unsupported attribute.

For example:

```json
{"discount": 0}
```

and

```json
{"discount": null}
```

should not be treated as equivalent if consumers must decide whether to show "free" or "not available yet." Contracts must specify nullability and sentinel semantics, and consumer tests must assert correct behavior for each state.

A clearer design can use an explicit status:

```json
{
  "discount": {
    "value": 0,
    "availability": "KNOWN"
  }
}
```

or omit the field when inapplicable, if that is the published semantics. Never silently convert null to 0 just to simplify serializers.

## 10. Why Can Pact Type Matchers Miss Semantic Breaking Changes?

Pact consumer-driven contracts contain **example values** alongside **matching rules**. Matchers permit dynamic data yet do not automatically guard all semantics.

| Matcher/expectation | Can catch | Does not automatically prove |
|---|---|---|
| `integerType` | Value is an integer | Seconds vs. milliseconds |
| `decimalType` | Value is an appropriate decimal/number | Currency scale or rounding policy |
| `stringType` | Value is a string | ISO date vs. locale date; enum semantics |
| Regex | String matches pattern | String represents a meaningful date/unit |
| Exact value | Sample value matches | Other values sharing the same semantics |
| Array/object shape | Data structure | Domain meaning of individual elements |

Matcher example:

```java
new PactDslJsonBody()
    .integerType("occurredAt", 1790849730L);
```

If the provider switches to milliseconds, an integer matcher still accepts it. To detect it, apply one or more measures:

1. **Explicit unit-aware field names**: `occurredAtEpochSeconds` or objects with `unit`.
2. **Range constraints**: matchers/assertions for plausible timestamp ranges in test scenarios.
3. **Semantic adapter tests**: consumer converts values into `Instant` per the committed unit.
4. **Contract documentation/schema annotations**: specify unit, timezone, currency, and meaning.
5. **Provider verification with test vectors**: confirm provider generates values using the same convention.
6. **Consumer/provider compatibility tests**: test version pairs and real migrations.

Do not try to replace clear semantic definitions with overly brittle regexes or matchers. Matchers help only when the constraint expresses what the consumer genuinely requires.

## 11. Designing Contracts to Expose Semantics

A strong contract can combine three layers:

### 11.1. Structural Layer

Example JSON:

```json
{
  "amountMinor": 1250050,
  "currency": "VND",
  "occurredAt": "2026-12-12T09:00:00Z",
  "status": "CONFIRMED"
}
```

Field names reduce ambiguity: `amountMinor`, ISO UTC timestamp, explicit enum. This layer is easy to check with Pact/schemas.

### 11.2. Semantic Convention Layer

Contract/API documentation should define:

| Field | Convention |
|---|---|
| `amountMinor` | Integer minor units by currency; VND in this domain follows published scale rules |
| `currency` | ISO 4217 currency code |
| `occurredAt` | ISO 8601/RFC 3339 timestamp with offset; API normalizes to UTC with `Z` |
| `status` | Business enum; `CONFIRMED` means payment is confirmed and order is eligible for next processing |

Place these definitions where both consumers and providers consult them (API contract docs, schema descriptions, contract repositories, or versioned artifacts). Do not leave them only in one team's code comments.

### 11.3. Behavioral Layer

Consumer/provider tests use test vectors to prove mapping and logic:

- Parse `amountMinor` into the right `BigDecimal`/currency.
- Parse timestamps into the right `Instant`.
- Trigger workflows only for semantically valid states.
- Handle unknown enums per policy.
- Never conflate missing, null, and sentinel values.

These three layers reinforce one another: **schemas shape the data, semantics define interpretation, and tests verify code follows the convention**.

## 12. Java/Spring: Using Value Objects Instead of Primitive Obsession

A DTO like:

```java
record PaymentDto(
    long amount,
    String currency,
    long occurredAt,
    String status
) {}
```

does not reveal whether `amount` is major or minor units, `occurredAt` is seconds or milliseconds, or what semantics `status` carries. All are primitives, easy to pass incorrectly.

Clearer types can be defined:

```java
record MoneyMinor(long amountMinor, Currency currency) {}

record PaymentTime(Instant occurredAt) {}

enum PaymentStatus {
    PENDING,
    CONFIRMED,
    REJECTED
}

record PaymentEvent(
    MoneyMinor amount,
    PaymentTime occurredAt,
    PaymentStatus status
) {}
```

The JSON adapter translates wire representations into domain types. For example:

```java
final class PaymentMapper {
    PaymentEvent toDomain(PaymentJson json) {
        Currency currency = Currency.getInstance(json.currency());

        return new PaymentEvent(
            new MoneyMinor(json.amountMinor(), currency),
            new PaymentTime(Instant.parse(json.occurredAt())),
            PaymentStatus.valueOf(json.status())
        );
    }
}
```

This example assumes `PaymentJson` matches the payload and inputs are validated. In production, handle unsupported currencies/enums, malformed timestamps, and data errors per explicit policy; never let `valueOf` or parser exceptions leak as confusing 500 errors if the API expects structured validation responses.

### 12.1. Unit-Aware Types Do Not Replace Contracts

Value objects prevent internal mix-ups, yet if the provider changes semantics while keeping JSON as a number, consumers cannot tell from wire payloads alone. Thus, versioned contract documentation and provider/consumer tests remain essential. The type system is **an internal application guardrail**, whereas the contract is the agreement across service boundaries.

### 12.2. Avoid Ambiguous Type Names

`Timestamp`, `Amount`, or `Quantity` can still be unclear. Prefer names tied to semantics:

- `EpochSeconds`, `EpochMillis`, or `UtcInstant`.
- `MoneyMinor`, `MoneyDecimal`.
- `DistanceMeters`, `TemperatureCelsius`.
- `PercentagePoints` or `Ratio`.
- `LocalBusinessDate` when dates tie to a business timezone.

If using a units-of-measurement library, specify the exact wire serialization format. Never serialize complex internal objects and expect consumers to infer units from implementation details.

## 13. Consumer Contracts and Provider Verification for Semantic Rules

Pact protects interaction structures and examples/matchers. For semantic rules, teams must add **consumer assertions** and **provider state/test vectors**.

### 13.1. Consumer Pact Test

Example consumer reading money in minor units:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "payments-api")
class PaymentConsumerPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact payment(PactDslWithProvider pact) {
        return pact
            .given("payment pay-42 is confirmed")
            .uponReceiving("checkout reads payment amount")
                .method("GET")
                .path("/payments/pay-42")
            .willRespondWith()
                .status(200)
                .headers("Content-Type", "application/json")
                .body(new PactDslJsonBody()
                    .integerType("amountMinor", 1250050)
                    .stringValue("currency", "VND")
                    .stringType("occurredAt", "2026-12-12T09:00:00Z")
                    .stringValue("status", "CONFIRMED"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "payment")
    void mapsWireValuesToDomain(MockServer mockServer) {
        PaymentClient client = new PaymentClient(mockServer.getUrl());

        PaymentEvent event = client.getPayment("pay-42");

        assertEquals(new BigDecimal("12500.50"),
            event.amount().toMajorUnits());
        assertEquals(Instant.parse("2026-12-12T09:00:00Z"),
            event.occurredAt().value());
        assertEquals(PaymentStatus.CONFIRMED, event.status());
    }
}
```

This is an illustrative skeleton; DTOs, client, domain types, and conversion methods must be defined in your project. The Pact test proves the client can use the described interaction and map data per convention. However, if matchers are purely integer/string, they do not automatically catch a provider changing scale; **test assertions on concrete examples** catch some mismatches, while contract semantics still need publication and verification on the provider side.

### 13.2. Provider States and Test Vectors

Provider verification should seed meaningful states:

- A payment with value 12,500.50 VND.
- A payment with value 0 if allowed by the domain.
- A payment in another currency with different fraction digits, if supported.
- A timestamp near a UTC/local day boundary.
- An unknown/unsupported status if the API defines fallbacks.

If you seed only round numbers like 100 and random timestamps lacking timezone edges, tests may fail to distinguish wrong conventions. **Choosing data that exposes differences** is a key technique in semantic contract testing.

## 14. Spring Cloud Contract: Describing and Testing Semantic Behavior

Spring Cloud Contract can describe requests/responses, matchers, and generate provider tests/stubs. A contract DSL can lock types/formats/values, yet complex business semantics still require logic tests in base test classes or provider tests.

Illustrative Groovy contract example:

```groovy
Contract.make {
    description "returns payment amount in documented minor units"

    request {
        method GET()
        urlPath("/payments/pay-42")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            amountMinor: 1250050,
            currency: "VND",
            occurredAt: "2026-12-12T09:00:00Z",
            status: "CONFIRMED"
        )
    }
}
```

This contract shows example values without automatically proving the provider always uses minor units for every currency. Supplement with:

- Test vectors in the provider service/domain layer.
- Validation/mapper tests for unit conversions.
- Base class fixtures containing boundary values.
- Documentation/schema descriptions stating units/timezones.
- Consumer tests verifying wire-to-domain mapping.

If your DSL/tool version supports regex/type matchers, use them for varying data; do not confuse format matchers with business semantics. Stubs generated from contracts help consumers run tests, yet a stub returning the right example does not prove the provider implementation computed it properly.

## 15. Versioning When Semantics Change

Semantic changes are usually **breaking** even when the schema stays unchanged. If consumer V1 interprets `amount` as VND and provider V2 emits minor units, consumer V1 parses it cleanly yet calculates wrong amounts. Three common strategies apply:

### 15.1. Add a New Field and Keep the Old Field

```json
{
  "amount": 12500.50,
  "amountMinor": 1250050,
  "currency": "VND"
}
```

The provider preserves `amount` with old semantics and adds `amountMinor`. New consumers migrate to the new field; old consumers keep working. Once all necessary consumers migrate, the provider can schedule removing the old field in a separate API/version transition.

### 15.2. Version the Endpoint or Message Type

For example:

```text
GET /v1/payments/pay-42  -> amount in major units
GET /v2/payments/pay-42  -> amountMinor in minor units
```

Or use a new event type/schema version:

```json
{
  "eventType": "payment.confirmed.v2",
  "schemaVersion": "2",
  "amountMinor": 1250050,
  "currency": "VND"
}
```

Explicit versioning lets consumers choose their parser and roll out independently. Silently changing semantics inside the same field/version leaves old consumers unable to tell V1 and V2 payloads apart.

### 15.3. Time-Boxed Transition and Adoption Observation

A roadmap:

1. Publish the new semantics and new field/version.
2. Provider emits both old and new representations or supports two API versions.
3. Consumers publish Pacts for the new version.
4. Provider verification proves compatibility with both old and new consumers.
5. Consumers migrate, deploy, and record actual versions.
6. Monitor usage/telemetry to confirm old consumers stopped using the legacy form.
7. Only after zero consumers need the old representation, remove it per release policy.

Never delete the old field just because one consumer merged. Broker deployment records help track recorded versions, provided all real consumers are managed in the system.

## 16. Semantic Changes and Pact Broker

Pact Broker stores Pact contents/versions and provider verification results. However, the Broker cannot tell whether `12500` is major units or minor units, or whether `1790849730` is seconds. If Pact contents look identical in types/examples and matching rules, the Broker cannot detect semantic changes in provider code automatically.

Therefore:

- Use **immutable consumer versions** whenever consumer tests/expectations change.
- Use **immutable provider versions** whenever implementation changes.
- Publish verification results for the exact contract/provider version pair.
- Never reuse the same application version for code with different semantics.
- Use Pact Broker to manage **interaction compatibility**, paired with semantic test vectors to verify meaning.
- Run `can-i-deploy` before release once sufficient Pact/verification/deployment records exist.

A provider candidate can PASS Pact structural matchers yet still harbor a semantic bug if the contract fails to capture the convention. That is a gap in **contract content and test design**, not something the Broker can infer.

## 17. Distinguishing Schema Evolution from Semantic Evolution

| Aspect | Schema evolution | Semantic evolution |
|---|---|---|
| Field names | Added/removed/renamed | Unchanged |
| JSON types | String → number | Unchanged |
| Object/array shape | Object → array | Unchanged |
| Example values | May change | May remain type-valid |
| Units | May not be visible in schema | Changed while field stays a number |
| Timezones | May not be visible in string type | UTC ↔ local time |
| Enums | May keep the same strings | Values unchanged yet meaning shifts |
| Type matchers | Typically fail visibly | May still PASS |
| Consumer impact | Parse/deserialization fails or logic breaks | Logic breaks without any parse error |
| Defenses | Schema/Pact matchers | Semantic documentation, test vectors, value objects, versioning |

Both change types can occur simultaneously. Schema compatibility does not guarantee semantic compatibility; nor does semantic compatibility follow from passing schema validation.

## 18. Test Strategy: Verifying Both Representation and Meaning

An effective test suite divides responsibilities:

| Test layer | What to verify | Example |
|---|---|---|
| Serialization tests | Provider emits proper representation | `BigDecimal` to decimal/minor integer per convention |
| Contract tests | Consumer/provider align on request/response shapes and matchers | Pact/SCC interaction |
| Semantic unit tests | Conversions/interpretations are right | Seconds → `Instant`, minor → major amount |
| Boundary tests | Edge values and rounding | Tie rounding, midnight, negative amounts |
| Integration tests | Mappers, Spring controllers, serializers work together | HTTP response from Spring Boot |
| Compatibility tests | Old/new consumer versions run against provider candidate | Pact verification matrix |
| Migration tests | Moving V1 to V2 preserves data/meaning | Dual-read/dual-write or event replay |

### 18.1. Using Property-Based Tests for Transformations

For unit conversions, test invariants instead of just single examples:

- Converting major → minor → major preserves value within precision policy.
- Parsing/formatting timestamps preserves the exact instant.
- Identifier normalization is idempotent: `normalize(normalize(x)) = normalize(x)`.
- Debit/credit sums preserve ledger invariants.
- Rounding policy yields deterministic results at boundaries.

Property-based tests complement Pact; they do not replace inter-service contracts. Even if provider and consumer share a conversion library, independent contracts remain necessary so both sides do not drift incompatibly together while internal tests stay green.

### 18.2. Contract Examples Should Distinguish Semantics

Poor example:

```json
{"amount": 0}
```

If units switch from major to minor, `0` remains `0`. This example hides scale mismatches.

Better example:

```json
{"amountMinor": 1250050, "currency": "VND"}
```

or if keeping the old field, pick values where interpretations differ meaningfully and assert conversions explicitly. Test vectors should cover zero, normal values, boundaries, negative values if valid, different currencies/zones, and rounding cases.

## 19. Troubleshooting Runbook: Contract Passes Yet Business Data Is Wrong

Scenario: consumer throws no deserialization errors; Pact provider verification PASSES; yet invoices display amounts off by 100x.

Investigate in order:

1. **Select the exact version pair:** which consumer build, which provider build, which environment?
2. **Inspect actual wire payloads:** what JSON values is the provider emitting?
3. **Check published semantics:** is `amount` major units or minor units? Which currency?
4. **Inspect matchers:** type-only matcher or equality/format/range?
5. **Inspect mapping:** did DTOs change field/unit conversions?
6. **Inspect consumer domain:** what scale factor is consumer code dividing/multiplying by?
7. **Compare test vectors:** does `12,500.50 VND` produce the right output?
8. **Inspect version history:** did a provider/consumer release alter semantics without changing field/API version?
9. **Choose remediation:** restore old semantics, add new field/version, or coordinate consumer migration.
10. **Re-verify active consumer versions** before deploying the provider.

| Symptom | Likely cause | Evidence to gather |
|---|---|---|
| JSON number still parses | Unit changed | Contract semantics, sample values |
| Valid timestamp shifted by years | Seconds/milliseconds mismatch | Raw wire value and parser method |
| Status string still in enum | Meaning changed | Domain definitions/state transitions |
| Negative value became positive | Sign convention changed | Debit/credit test vectors |
| Date shifted by one day | Timezone/calendar semantics | Offset, zone ID, business date policy |
| Pact PASSES yet UI is wrong | Matcher only guards shape | Consumer mapping/semantic assertions |
| Stub test PASSES yet real provider is wrong | Stub is contract example data, not implementation | Provider verification + real test vectors |

Never solve the bug by deleting Pact or loosening matchers. Fix where semantics drifted outside agreement or update contracts/versioning with an explicit migration.

## 20. Exercise: Classifying Changes as Breaking or Non-Breaking

### Case A — Currency Unit Changes

V1: `amount` is VND. V2: `amount` is minor units, same JSON number.

**Conclusion:** semantic breaking change. Old consumers still parse yet miscalculate/misdisplay. Add a new field or version the API/message, keeping old semantics during migration.

### Case B — Timestamp Switches from Seconds to Milliseconds

V1 and V2 are both integers. Consumer calls `Instant.ofEpochSecond` while provider sends milliseconds.

**Conclusion:** semantic breaking change. Rename field with explicit unit or switch to ISO timestamp with offset; add boundary tests to detect it.

### Case C — Adding a New Enum Value While Preserving Old Meanings

Provider adds `REFUNDED`; old values remain unchanged.

**Conclusion:** can be an additive schema/semantic change, yet strict consumer enum deserialization may fail. Check unknown-value policies and Pact interactions for key consumer branches.

### Case D — Changing Meaning of `ACTIVE` Without Changing Value

Previously `ACTIVE` meant "for sale"; now it means "approved."

**Conclusion:** semantic breaking change even though the string is identical. Do not reuse an existing value for a different concept; add a new state/field and migrate consumers.

### Case E — ISO Timestamp Remains UTC, Only Fractional Precision Changes

From `2026-12-12T09:00:00Z` to `2026-12-12T09:00:00.123Z`.

**Conclusion:** compatible if consumer parsers and contracts permit fractional seconds. If consumer regexes or parsers lock exact format forbidding subseconds, format errors occur. Test both semantics and parser behavior.

### Case F — Measurement Unit Changes Despite Unit Suffix on Field Name

`distanceMeters` remains a number yet provider begins sending kilometers.

**Conclusion:** clear breaking change violating both the published name and semantics. A bare Pact type matcher may still PASS; add vector/range tests and restore the proper unit.

## 21. Checklist for Controlling Semantic Data Changes

- [ ] Identified what consumers actually do with the field, not just what type they deserialize into.
- [ ] Every measurement field specifies its unit clearly in its name or contract documentation.
- [ ] Monetary fields specify currency code, scale/minor-unit conventions, and rounding policies.
- [ ] Timestamps specify unit or explicit ISO format/offset/timezone.
- [ ] Local dates/times specify business timezone when domain logic is region-dependent.
- [ ] Percentages clearly distinguish ratios from percentage points.
- [ ] Enums have business definitions; old values are never reused for new meanings.
- [ ] Sign conventions, debit/credit, and negatives are tested in both directions.
- [ ] Precision, scale, rounding modes, and overflow policies are defined.
- [ ] Distinct semantics for missing, null, zero, and sentinels are documented.
- [ ] Identifiers specify casing, whitespace, and normalization conventions where needed.
- [ ] Pact matchers do not rely solely on type for semantically critical fields.
- [ ] Contract examples include test vectors that expose unit/format differences.
- [ ] Consumer tests verify wire-to-domain mapping.
- [ ] Provider verification checks fixtures with representative and boundary values.
- [ ] Spring Cloud Contract DSL and base tests reflect the same conventions.
- [ ] Stub artifacts are not treated as proof that the provider implementation calculates correctly.
- [ ] Semantic breaking changes have field/API/event versions or migration strategies.
- [ ] Provider candidate is verified against active consumer versions.
- [ ] Pact Broker application versions/deployment records are accurate before release gates.
- [ ] `can-i-deploy` runs against the target environment once sufficient evidence exists.
- [ ] Unit/property-based tests cover conversions, rounding, and timezones.
- [ ] Schema validation PASS is never used as sole proof of semantic compatibility.

## Conclusion

Changing units, formats, and data meanings can break consumers even when schemas, field names, and JSON types remain untouched. A number can switch from major to minor units; an integer can switch from seconds to milliseconds; a string enum can take on another business meaning; a timestamp string can lose its timezone; and positive/negative numbers can invert accounting signs.

Pact and Spring Cloud Contract provide the foundation to guard interactions, examples, matching rules, and provider behavior. Yet to catch semantic drift, teams need **clearly published data conventions, meaningful field names/value objects, test vectors distinguishing interpretations, consumer/provider semantic assertions, and versioned migrations**. When schema validation, contract verification, and business tests all protect one unified convention, Java/Spring services can evolve data safely without silently corrupting active consumers.
