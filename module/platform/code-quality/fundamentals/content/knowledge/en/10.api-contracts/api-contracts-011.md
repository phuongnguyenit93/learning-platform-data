# Verifying APIs From the Caller's Perspective

An API can run reliably, return HTTP `200 OK`, and have complete documentation, yet the calling application still breaks. The product catalog service renames `amountMinor` to `price`; the caller fails to read the price. The service returns amounts in dong while the caller interprets them as thousands of dong; every request succeeds yet quotes the wrong price. Or the caller treats `503` as product not found, showing users the wrong message even though the outage is only temporary.

These bugs show that **API contracts must be verified from the perspective of the calling code** (*consumer*), not merely from what the provider thinks it is returning. In the **API Contracts** chapter of **CODE_QUALITY_FUNDAMENTALS**, this lesson focuses on how to express and verify these essential expectations. The module's goal is understanding the properties that determine how **reliable, understandable, and easy to change** source code is. When contracts are clear, parties detect breaking changes earlier and know exactly where to fix or coordinate.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **behavior the provider publishes** from **what the consumer actually depends on**.
2. Specify contracts for inputs, outputs, errors, side effects, and operational properties affecting consumers.
3. Design tests for API-calling code, from unit tests with stubs to provider-side contract verification.
4. Explain **consumer-driven contract testing** and the limitations of relying solely on mocks or schema checks.
5. Evaluate which API changes risk breaking consumers, even when changes appear small.
6. Know how to build suitable verification suites in CI and handle discrepancies between contract specs and running systems.

## 1. What Are Consumer, Provider, and Contract?

The **provider** is the component supplying an API; the **consumer** is the component calling and relying on that API's results. Both roles can occur between microservices, between frontend and backend, or between Java modules within the same application.

An **API contract** describes the observable commitments at the boundary between both sides: which requests are valid, which responses will arrive, what values mean, how errors are represented, and what side effects the operation creates.

Example:

```mermaid
flowchart LR
    UI["Order screen"] --> QUOTE["QuoteService (consumer)"]
    QUOTE -->|"GET /v1/products/{sku}/price"| CATALOG["Catalog API (provider)"]
    CATALOG --> DB[("Product data")]
```

`QuoteService` needs unit prices to calculate quotes. It does not need to know which SQL table, cache, or internal formula the provider uses to locate the unit price. Yet it **must know for certain** the price type, currency unit, product code, rules for non-existent products, and cases where the provider is temporarily unavailable.

### Three Layers of Commitment to Separate

| Commitment Layer | Question | Example |
| --- | --- | --- |
| **Syntax and structure** | Are the HTTP method, path, headers, field types, and status codes right? | `GET /v1/products/SKU-42/price` returns JSON with `amountMinor` as an integer. |
| **Business semantics** | What do the values and cases mean? | `amountMinor=129900` with `currency=VND` means 129,900 VND. |
| **Operational behavior** | How can consumers handle errors, timeouts, retries, and version changes? | `404` means missing SKU; `503` means no reliable outcome on this call. |

Checking only that JSON parses successfully is **not enough**: two systems can accept the same number while assuming different measurement units. Conversely, testing total-calculation rules inside `QuoteService` alone does not prove the provider returns the right JSON structure.

## 2. Start From What the Calling Code Actually Needs

Suppose the consumer is calculating a quote for a SKU and quantity. Expectations agreed by both parties in this **illustrative example** are:

- Consumer sends `GET /v1/products/{sku}/price` with header `Accept: application/json`.
- If the SKU exists, provider returns `200` with JSON containing `sku`, `amountMinor`, and `currency`.
- `amountMinor` is a non-negative integer; the example system supports only `VND` and uses dong units. Real integrations must define minor units and currency rules for each currency.
- The `sku` field in the response must match the requested SKU.
- If the SKU does not exist, provider returns `404` with machine-readable error code `PRODUCT_NOT_FOUND`.
- If the provider is temporarily unavailable, the consumer treats the failure as **no quote available**, rather than assuming a unit price of 0.
- Quotes use `totalMinor = amountMinor * quantity`; `quantity > 0` and multiplication must check for overflow.

Successful communication example:

```http
GET /v1/products/SKU-42/price HTTP/1.1
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
```

```json
{
  "sku": "SKU-42",
  "amountMinor": 129900,
  "currency": "VND",
  "priceVersion": "P-17"
}
```

`priceVersion` is an additional field the current consumer **does not need** to compute the total. It might be used for price-locking workflows, yet consumer tests should not be forced to fail merely because the provider added an unrelated field. Error example:

```http
HTTP/1.1 404 Not Found
Content-Type: application/json
```

```json
{
  "code": "PRODUCT_NOT_FOUND",
  "message": "No product for requested SKU"
}
```

**Note:** This is a hypothetical example contract, not a mandatory standard for every catalog API. If a real provider uses `200` with `found=false` or returns a different error object, the consumer must follow the **agreed contract**, not blindly copy this example.

### Scenario Expectation Matrix

| Scenario | What Provider Must Express | How Consumer Must React |
| --- | --- | --- |
| SKU has a valid price. | `200`, matching SKU, non-negative integer price, supported currency. | Compute and return quote, with overflow checks. |
| SKU does not exist. | `404`, code `PRODUCT_NOT_FOUND`. | Report "product not found"; do not treat as price 0. |
| Response lacks `amountMinor`. | Fails success contract. | Detect contract violation, do not use a default price. |
| Negative price or unsupported `currency`. | Fails semantic contract of example. | Reject invalid response, log integration error. |
| Provider `503` or timeout. | No result guaranteed for this call. | Handle unavailable state; may retry when safe and bounded. |
| Provider adds unrelated field. | Still satisfies required fields. | Continue working if parser tolerates extra fields. |

What matters is agreeing on **which behaviors the consumer cares about**, rather than snapshotting an entire response at one point in time and assuming every byte in it is the contract.

## 3. Expressing Assumptions as Verifiable Contracts

A useful specification needs more than field names. Example:

| Component | Illustrative Rule | Why Calling Code Needs It |
| --- | --- | --- |
| Input `sku` | Non-blank product identifier string, matching published SKU format. | Builds valid URL, avoids calling wrong resource. |
| Output `sku` | Matches requested SKU. | Prevents quoting wrong product due to cache/mapping bugs. |
| `amountMinor` | Non-negative integer, in published minor unit. | Prevents negative prices and unit mix-ups. |
| `currency` | Agreed currency code, e.g., `VND`. | Prevents adding or multiplying unsupported currencies. |
| `404` | SKU not found; stable error code `PRODUCT_NOT_FOUND`. | Distinguishes absent data from infrastructure failure. |
| `429` / `503` | Transient error per provider contract. | Decides whether to notify or perform bounded retries. |
| Timeout | Consumer did not receive result in time. | Prevents treating timeout as a business value. |
| Extra JSON fields | Consumer does not enumerate every field exhaustively. | Allows non-breaking provider extensions. |

From this matrix, acceptance scenarios can be written:

```text
Given Catalog API has SKU-42 priced at 129900 VND
When  QuoteService requests price for SKU-42 with quantity 2
Then  QuoteService produces a quote totaling 259800 VND
And   does not alter the received unit price
```

An error scenario:

```text
Given Catalog API returns 404, code PRODUCT_NOT_FOUND for SKU-404
When  QuoteService requests quote for SKU-404
Then  the quote call fails with product-not-found error
And   does not return a quote with unit price 0
```

Specifications can live in OpenAPI, contract documents, test scenarios, or contract-testing tools. Regardless of format, **expectations must carry the exact same meaning** on both caller and provider sides.

## 4. Consumer-Layer Testing: Protecting How Calling Code Uses Results

At the application layer, API-calling mechanics can be separated from calculation logic via a small interface:

```java
import java.util.Objects;

record ProductPrice(String sku, long amountMinor, String currency) {
    public ProductPrice {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        if (amountMinor < 0) {
            throw new IllegalArgumentException("Price must be non-negative");
        }
        if (currency == null || currency.isBlank()) {
            throw new IllegalArgumentException("Currency is required");
        }
    }
}

interface ProductPricePort {
    ProductPrice findPrice(String sku);
}

record Quote(String sku, int quantity, long totalMinor, String currency) {}

final class QuoteService {
    private final ProductPricePort prices;

    QuoteService(ProductPricePort prices) {
        this.prices = Objects.requireNonNull(prices);
    }

    Quote quote(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid quote request");
        }
        ProductPrice price = Objects.requireNonNull(
                prices.findPrice(sku), "Provider returned null price");
        if (!sku.equals(price.sku())) {
            throw new IllegalStateException("SKU mismatch");
        }
        if (!"VND".equals(price.currency())) {
            throw new IllegalStateException("Unsupported currency");
        }
        long total = Math.multiplyExact(price.amountMinor(), quantity);
        return new Quote(sku, quantity, total, price.currency());
    }
}
```

This is Java 17 application code with no HTTP client dependency. It shows **the assumptions the consumer actually uses**: SKU must match, currency must be supported, price must be non-negative, and multiplication must not overflow. The `ProductPricePort` interface is shaped around **consumer needs**; an external HTTP adapter will translate HTTP/JSON into `ProductPrice`, while mapping `404`, timeouts, and other failures per contract.

### Unit Tests With Fakes: Verifying How the Consumer Uses Data

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class QuoteServiceTest {
    @Test
    void computesQuoteFromContractFields() {
        ProductPricePort port = sku ->
                new ProductPrice("SKU-42", 129_900L, "VND");
        Quote result = new QuoteService(port).quote("SKU-42", 2);

        assertEquals(259_800L, result.totalMinor());
        assertEquals("SKU-42", result.sku());
        assertEquals("VND", result.currency());
    }

    @Test
    void rejectsInvalidInputBeforeCallingApi() {
        AtomicInteger calls = new AtomicInteger();
        ProductPricePort port = sku -> {
            calls.incrementAndGet();
            return new ProductPrice(sku, 10L, "VND");
        };

        assertThrows(IllegalArgumentException.class,
                () -> new QuoteService(port).quote("SKU-42", 0));
        assertEquals(0, calls.get());
    }

    @Test
    void rejectsMismatchedProductAndUnsupportedCurrency() {
        ProductPricePort wrongProduct = sku ->
                new ProductPrice("OTHER", 100L, "VND");
        assertThrows(IllegalStateException.class,
                () -> new QuoteService(wrongProduct).quote("SKU-42", 1));

        ProductPricePort wrongCurrency = sku ->
                new ProductPrice(sku, 100L, "USD");
        assertThrows(IllegalStateException.class,
                () -> new QuoteService(wrongCurrency).quote("SKU-42", 1));
    }

    @Test
    void rejectsOverflowInsteadOfReturningIncorrectTotal() {
        ProductPricePort port = sku ->
                new ProductPrice(sku, Long.MAX_VALUE, "VND");
        assertThrows(ArithmeticException.class,
                () -> new QuoteService(port).quote("SKU-42", 2));
    }
}
```

These unit tests are valuable because they prove **calling code uses prices per the assumed contract**. However, a fake written inside the test **does not prove the real provider returns data matching the fake**. If the provider renames `amountMinor` to `amount`, the unit tests above can stay green; the bug only surfaces when the HTTP adapter or integration environment encounters the new response.

This is why **contract verification at the communication boundary** is also required.

## 5. Checking Protocol at the HTTP Boundary

The HTTP adapter is where Java types bind to external formats. At minimum, it is responsible for:

1. Building requests with the right method, path, headers, authentication, and parameter encoding rules.
2. Checking status codes before parsing JSON into a success response.
3. Checking `Content-Type` when the contract requires JSON, and verifying required fields have the right types.
4. Distinguishing error states; never using `null` or price 0 as a catch-all for every error.
5. Mapping received data into domain types with clear invariants, such as `ProductPrice`.
6. Honoring timeouts, retries, and request identifiers per contract when operations have side effects.

### Verifying Real Requests and Responses

A test at the adapter boundary can spin up a local **HTTP stub server** on the test machine. The stub responds per contract; the test calls the Java adapter over real HTTP and inspects **the request the stub received**.

```text
QuoteService
    |
    v
HttpProductPriceAdapter  -- real HTTP request --> Stub HTTP server
    |                                         |
    | <------ scripted HTTP response ---------|
    v
ProductPrice / mapped error
```

Meaningful assertions:

| Check Item | Example Expectation |
| --- | --- |
| Method and path | `GET /v1/products/SKU-42/price`. |
| Headers | `Accept: application/json`; auth headers when needed. |
| Success response | `200` with `sku`, integer `amountMinor`, `currency`. |
| JSON with extended fields | Adding `priceVersion` does not break consumer if contract allows it. |
| Missing required field | Adapter reports contract error, does not use price 0. |
| Mistyped field | `amountMinor: "129900"` must be handled per agreed schema; no out-of-contract coercion. |
| Semantically invalid field | `amountMinor: -1` rejected even though integer type is right. |
| Not-found error | `404` with error code mapped to missing-SKU error. |
| Transient error | `503` or timeout never mapped to `ProductPrice`. |

For JSON REST APIs, tools like WireMock or a simple HTTP stub can be used. What matters is not the tool's name, but that **the actual request-sending and response-parsing code was tested**, rather than calling a Java fake that bypasses HTTP.

### Be Careful With Default Values During Parsing

Suppose the DTO code uses a primitive type:

```java
record PriceResponse(String sku, long amountMinor, String currency) {}
```

If the JSON mapping library in use turns an **omitted field** into the `0` default of `long`, a response missing `amountMinor` can be misinterpreted as a free product. Actual parsing behavior depends on the library and configuration; never assume every mapper behaves identically.

Test with missing fields, `null`, wrong types, and out-of-range numbers. You can inspect JSON tree structure to verify presence/types before converting to the domain model, or configure the deserializer to reject invalid data. Only after full parsing and validation should `ProductPrice` be constructed.

Similarly, when handling JSON with extra fields, consciously decide whether the adapter permits them. Consumer contracts should be strict only on what is truly needed, yet never lax on fields governing money, identity, or access control.

## 6. Consumer-Driven Contract Testing: Who Verifies What?

**Consumer-driven contract testing** is an approach where one or more consumers describe the interactions they rely on. Those interactions are used to verify whether the provider still upholds those commitments.

An overview workflow:

```mermaid
flowchart TD
    A["Consumer defines real needs"] --> B["Write contract scenarios for request/response"]
    B --> C["Run consumer tests against contract stubs"]
    C --> D["Share/publish versioned contract"]
    D --> E["Provider verifies contract against provider code"]
    E --> F{"All interactions still satisfied?"}
    F -->|Yes| G["Allow deployment per release process"]
    F -->|No| H["Fix provider or coordinate contract migration"]
```

Tools like Pact can support this model, yet the workflow does not strictly depend on one tool. What matters is that **the exact same set of expectations** is consumed in consumer tests and verified on the provider, avoiding two sides writing separate specs and assuming they match.

### An Illustrative Interaction Contract

The description below is a **conceptual example**, not Pact or OpenAPI configuration syntax:

```yaml
interaction: consumer requests price for an existing SKU
providerState: SKU-42 exists and has price 129900 VND
request:
  method: GET
  path: /v1/products/SKU-42/price
  headers:
    Accept: application/json
response:
  status: 200
  headers:
    Content-Type: application/json
  body:
    sku: SKU-42
    amountMinor: 129900
    currency: VND
matchers:
  sku: equals "SKU-42"
  amountMinor: non-negative integer
  currency: equals "VND"
```

The provider must set up suitable **provider state** so the interaction can run repeatably, e.g., test data for `SKU-42` isolated from production items. If test data depends on schedules or unexpected database mutations, tests become flaky and cease to be clear evidence of the contract.

### What Do Contract Tests Verify and Not Verify?

| Test Type | Strongest Verification | Not Guaranteed |
| --- | --- | --- |
| **Consumer unit test** with Java fake | Consumer computes and reacts rightly to assumed data/errors. | Whether the real provider actually sends that response. |
| **HTTP adapter test** with stub | Requests encode properly, responses/errors parse and map properly. | Whether the real provider satisfies that interaction. |
| **Provider contract verification** | Provider satisfies published interactions in the verification environment. | Full business flows, full load, all production data. |
| **Integration test** with real provider or DB | Integration between components in a defined environment. | All operational failures or configurations outside the test environment. |
| **End-to-end test** | One full user journey spanning multiple components. | All input combinations or all contract changes. |

A green test only holds meaning within the **verified contract scope, provider state, and environment**. Contract tests do not replace security testing, performance testing, concurrency rules, or deep internal business correctness inside the provider.

## 7. Implicit Assumptions That Often Break Consumers

### 7.1. Field Names, Types, and Requiredness

Renaming `amountMinor` to `amount` is an obvious breaking change. Yet turning an integer into a string or changing `null` to an omitted field can also break deserializers and processing branches.

Distinguish clearly:

| JSON State | Possible Interpretation | What Must Be Decided |
| --- | --- | --- |
| Field `discount` omitted | Information not supplied. | Is omission allowed? |
| `"discount": null` | Field present, value unknown. | Does it differ from "omitted"? |
| `"discount": 0` | Value present, equals 0. | Does it mean no discount or not yet calculated? |
| `"discount": "0"` | Value is a string. | Does schema permit it or must it be rejected? |

Do not check only that a sample response has a field without defining *required*, *nullable*, and special values. A consumer might not need `discount`, yet if it does, it must be documented precisely.

### 7.2. Units and Numeric Bounds

Numbers in JSON do not carry built-in units. `amount=125` can mean 125 dong, 125 cents, or 1.25 currency units. Calling code needs to know:

- Representation unit and rounding rules.
- Can prices be 0 or negative?
- Numeric types and value bounds.
- Which numeric fields must be processed with `long`, `BigDecimal`, or monetary value types.

In Java, `Math.multiplyExact` catches `long` overflow when computing totals. In JavaScript environments, overly large JSON integers can exceed `Number` precision; consumers in different languages may need specific serialization rules.

### 7.3. Dates, Times, and Time Zones

An API returning `"2026-11-16T09:30:00Z"` differs in meaning from `"2026-11-16 09:30:00"` lacking time zone info. If consumers need absolute instants, ISO 8601 with offset can be used and mapped to `Instant`. Tests should include non-zero offsets and timezone boundary dates, not only one UTC sample.

### 7.4. Empty Lists, Pagination, and Sorting

`[]` can be a valid result; `null` is not necessarily equivalent. If a consumer calls paginated APIs, align on cursors, termination conditions, stable sort orders, and behavior when data changes between two calls. If the app relies on ordering the API did not promise, changing an SQL query on the provider can break the system even without changing the JSON schema.

### 7.5. Error Codes and Retryability

If previously `404` meant "product not found" yet the provider switches to `200` with `price=null`, the consumer must rewrite its logic. If the provider uses `429` for rate limiting, callers need to know whether retrying is allowed, whether `Retry-After` is present, and what overall request deadline applies.

**A timeout does not prove the provider did not process the request.** For read-only GETs, retrying is usually simpler. For POSTs creating orders, payments, or reservations, calling code needs an **idempotency key** contract or reconciliation mechanism to avoid multiplying side effects when responses are lost.

## 8. Backward Compatibility From the Consumer's Perspective

A change is called *backward compatible* if currently supported consumers continue using the API rightly under the old contract. In practice, compatibility depends on what they actually rely on.

| Change at Provider | Usually Compatible When? | Risk to Consumers |
| --- | --- | --- |
| Adding optional response field. | Consumers ignore unneeded fields and parsers allow it. | Parsers reject unknown fields or assume fixed structure. |
| Adding enum value. | Contract allows new values and consumers have handling branches. | `switch`/mapping does not recognize the new status. |
| Renaming required field. | A transition period supports both old and new names. | Consumers reading old name find it missing. |
| Changing number type to string. | Consumers are updated or contract supports both. | Parsing fails or comparison/arithmetic breaks. |
| Changing field meaning while keeping name/type. | Rarely safe if consumers rely on old meaning. | Easily causes silent data corruption. |
| Adding required field to request. | Compatible default exists or old version supported. | Old clients omit field and get rejected. |
| Replacing `404` with `200` and null. | Only when consumers already support both. | Error-handling branches flip meaning. |
| Removing old endpoint. | All supported consumers have migrated. | Requests fail immediately. |

**Adding fields or enum values is not always safe.** For example, parsers configured to forbid unknown fields, or `switch` statements lacking a default branch for new enums, can break. When assessing compatibility, know which consumer versions are running in production, not solely what the provider author wishes.

### Expand-and-Contract Strategy

A change can roll out across phases (*expand–migrate–contract*):

1. **Expand:** provider supports both old and new structures, e.g., returning both `amountMinor` and the new field during transition.
2. **Migrate:** consumers are updated and verified with contract tests; the system observes active versions in use.
3. **Contract:** remove old compatibility only after confirming consumers in the supported scope no longer depend on it.

When large semantic changes are needed, a new API version may fit better. Yet version numbers in URLs do not solve problems if documentation, verification, and migration plans lack alignment.

## 9. Avoiding Two Ineffective Contract Testing Styles

### Matching Current Output Too Tightly

Suppose a test compares the entire JSON as a string:

```java
assertEquals(
        "{\"sku\":\"SKU-42\",\"amountMinor\":129900,\"currency\":\"VND\"}",
        responseBody);
```

This test can fail just because the provider reorders fields, adds whitespace, or adds `priceVersion`, even though the consumer still reads it properly with unchanged behavior. Contract tests should parse JSON and compare **required fields** by type and semantics, unless exact byte ordering/serialization is itself part of the contract (e.g., digital signatures).

### Matching Too Loosely and Skipping Constraints

Conversely:

```java
assertEquals(200, statusCode);
```

This test does not verify that a price exists, is non-negative, matches the SKU, or uses the right unit. The provider could return `{"price": "free"}` and the test would still pass. Choose a matcher set **strict enough for behavior the consumer depends on** and **open enough not to block harmless additions**.

A good contract test can pin `sku == "SKU-42"` per provider state, verify `amountMinor` is a valid integer and `currency == "VND"`, while ignoring new fields the consumer does not read.

## 10. Integrating Contracts Into the Development Workflow

Contracts are most valuable when verified before two systems deploy incompatibly.

```text
Consumer needs change
         |
         v
Update contract + consumer-side tests
         |
         v
Run consumer tests with stubs
         |
         v
Provider verifies contract on candidate build
         |
         v
Check currently deployed / upcoming versions
         |
         v
Allow release per CI/CD policy
```

A workflow should answer:

- **Who owns the contract?** Consumers define needs; providers confirm deliverable behavior; both align on changes.
- **Verified on which build?** Providers must verify against the code/build slated for release, using the contract version relied upon by relevant consumers.
- **Verified in which state?** Sample data/provider state must be explicit and repeatable.
- **When tests fail?** Pinpoint which interaction and which request/response failed, and whether active consumers break.
- **Who are supported consumers?** With multiple consumers/versions, verify the version matrix, not only the newest consumer.
- **How are environment drifts detected?** Combine integration tests, parse/mapping error tracking, correlation-ID logs, and post-deploy error rate monitoring.

### Suggested Verification Matrix

| Verification | Typically Run By | When? |
| --- | --- | --- |
| Unit test `QuoteService` logic | Consumer | Every application code change. |
| HTTP adapter test with stub | Consumer | When changing requests, parsers, error handling, or SDKs. |
| Consumer contract test | Consumer | When specifying interactions the provider must uphold. |
| Verify provider against published contract | Provider | Before releasing provider or when contract changes. |
| Critical integration/E2E | One or both sides | For key flows and pre-release per test strategy. |
| Monitor integration errors in production | Both sides | Continuously post-deploy, within sensible observability budgets. |

Do not run every test type across every environment combination if cost outweighs benefit. Prioritize boundaries with a history of compatibility bugs, many consumers, critical data, or major side effects.

## 11. Common Mistakes

**"Provider already has unit tests, so the client contract must be right."** Internal unit tests can verify algorithms without checking JSON field names, HTTP statuses, or what the serializer actually emits.

**"Consumer tests with green mocks mean integration is fine."** Mocks authored by the consumer reflect only consumer assumptions. Provider contract verification or integration tests are needed to prove assumptions match reality.

**"Same data type means same semantics."** Both sides using `long` where one means dong and the other means thousands of dong still yields wrong results. Contracts must document units and rules.

**"Just snapshot the whole response."** Overly rigid snapshots fail on harmless field additions or reordering, driving teams to bypass tests. Assert on the behaviors consumers truly rely on.

**"All additive changes are compatible."** New enums, new required fields, or new status codes can still break existing consumers.

**"Having OpenAPI means the contract is verified."** OpenAPI describes expectations, yet does not verify the running provider conforms; verify schemas, key semantics, and error-code behaviors with real tests.

**"HTTP 200 means business success."** A 200 response missing price, having wrong currency, or lacking required data still cannot be used safely.

**"Provider errors can be replaced with default values."** A price of 0 is a meaningful business value; using it to hide timeouts or parse failures produces silent, hard-to-detect bad quotes.

## 12. Practical Workflow When Integrating a New API

1. **List what the consumer will use.** Field names, types, units, error statuses, pagination, timing, and side effects.
2. **Write contracts from real scenarios.** Include success, not found, invalid data, transient errors, and boundary values.
3. **Separate HTTP-calling code from business logic.** Use suitable adapters/ports so business logic does not parse JSON or branch on status codes everywhere.
4. **Write unit tests for how the consumer uses data.** Test calculations, errors, and not calling the provider on invalid inputs.
5. **Verify real requests/responses at the adapter.** Cover methods/paths/headers, parsing and error mapping, missing fields, wrong types, and extra fields.
6. **Share the contract for provider verification.** Each interaction must have defined provider state and matchers reflecting real expectations.
7. **Evaluate compatibility before deploying.** Consider old consumers, semantic changes, and how long legacy contracts must remain.
8. **Combine tests with operational monitoring.** Track integration errors, bad data, and deployed version statuses.

## 13. Self-Check Questions

**Question 1.** `QuoteServiceTest` uses a fake returning `ProductPrice("SKU-42", 129900, "VND")` and passes. Does that prove the real Catalog API returns `amountMinor`?

*Hint:* No. Unit tests only prove the consumer handles assumed data rightly. Adapter tests and provider verification or integration tests are needed to know the provider adheres to the JSON contract.

**Question 2.** The provider adds a `priceVersion` field to success responses. Should the consumer's contract test fail?

*Hint:* If the consumer does not rely on that field and the contract permits extension, tests should not fail solely because of the new field. However, verify whether the actual parser accepts unknown fields.

**Question 3.** A response has `amountMinor: -50` and HTTP 200. Why can a quote not be generated?

*Hint:* The value satisfies the numeric type yet violates the example contract's invariant. Checking status code alone is insufficient; semantic validation is required.

**Question 4.** The provider changes `404 PRODUCT_NOT_FOUND` to `200` with `{"sku":"SKU-42","amountMinor":null}`. Is this a harmless change?

*Hint:* Not by default. Old consumers may distinguish errors by status and use non-nullable `long`. Check supported consumers and plan a migration.

**Question 5.** A contract test compares a literal JSON string and fails when the provider adds whitespace. Does that indicate a broken API?

*Hint:* No, unless payload bytes are part of the contract. Check structure and fields the consumer actually needs under JSON semantics.

**Question 6.** After a timeout on an order-creation API, can you freely resend POST?

*Hint:* No. A timeout does not prove the prior request was not processed. Consumers need an idempotency key contract or status lookup to avoid creating duplicate orders.

## Key Takeaways

- **A consumer-side API contract** is the set of guarantees calling code genuinely needs the provider to uphold, spanning structure, semantics, errors, and critical operational constraints.
- **Unit tests with fakes** verify consumer logic; **adapter tests** verify HTTP encoding/decoding; **provider verification** checks whether the provider satisfies interactions; **integration/E2E** verify broader scopes.
- **Contract tests must be strict enough** to catch changes that can break consumers, and **open enough** to tolerate non-impacting additions.
- **Backward compatibility depends on running consumers**, not just inspecting new schemas. Changes preserving types while altering units or meanings can still cause major bugs.
- **Contracts must be continuously verified**, with reproducible provider states, version management, and post-deploy integration monitoring signals.

**Question to ask before modifying an API:** "Which calling code relies on this behavior, what will it receive after the change, and which tests prove it still works rightly?"
