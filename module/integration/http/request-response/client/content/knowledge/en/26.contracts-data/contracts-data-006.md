# API Versioning, Media Types, and Compatible Schema Evolution

An integration service calls `GET /v1/orders/ORD-42`. The partner announces its API is adding a `discounts` field to JSON and preparing to change `status` from `"PAID"` to `"SETTLED"`. Older clients may still parse the JSON if Jackson ignores unknown properties, yet will they still understand the payment state correctly? A change advertised as "non-breaking" at the syntax level can turn into a business defect if the client coerces a new enum to `null`, ignores discounts, or interprets dates in a different time zone.

This lesson belongs to the **Contracts and Data** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module. The module targets reliable HTTP client design—from URIs, headers, methods, and responses to authentication, timeouts, retries, connection pooling, observability, and testing abnormal network conditions. This lesson focuses on **API versioning, HTTP media type negotiation, and evaluating request/response schema compatibility**, combining hands-on JDK `HttpClient`, Spring `RestClient`/`WebClient`, and Jackson so clients never silently accept data whose meaning has drifted.

> **Client invariant:** An HTTP 2xx proves only that the request succeeded at the HTTP layer. Treat a result as **contract-valid** only after checking media type, schema version, required data, and business invariants. "JSON deserializes cleanly" does not mean "compatible change".

`*.example` hosts, payloads, versions, and limits are illustrative. No universal standard forces every REST API to version via URI path or vendor media type; choices must follow the specific contract with the provider.

## 1. An API Contract Has at Least Four Layers

When an HTTP client integrates with another system, the "contract" is more than DTO field names. It spans four layers:

| Layer | Provider commitment | Violation example |
| --- | --- | --- |
| **HTTP transport/semantics** | Method, URI, status, redirects, timeouts, caching, idempotency | GET changes to POST, 404 turns into 200 |
| **Representation/media type** | `Content-Type`, `Accept`, charset/content coding | Returns HTML error with `200 OK` instead of JSON |
| **Data schema** | Field names, types, required/optional/null, enums, containers, validation | String `orderId` changes to number, `total` field disappears |
| **Business semantics** | Currency, units, time zone, identity, states, completeness, side effects | `amount` switches from cents to VND without renaming |

```mermaid
flowchart TD
    A["Client HTTP request"] --> B["URI + method + version negotiation"]
    B --> C["Response status + Content-Type"]
    C --> D["Parse JSON/XML/bytes per contract version"]
    D --> E["Validate schema: fields/types/limits"]
    E --> F["Validate business invariants"]
    F --> G["Domain result or typed contract error"]
    C -->|Invalid media type| H["Reject / negotiate explicitly"]
    D -->|Decode error| H
    E -->|Schema error| H
    F -->|Unsupported semantics| H
```

Every layer can fail independently: TLS succeeds yet the response carries the wrong media type; JSON parses yet lacks a field; a field has the right type yet holds an enum value unsupported by the client.

### Request contracts and response contracts are asymmetric directions

A client both **produces requests** sent upstream and **consumes responses** from upstream. Compatibility works asymmetrically in the two directions:

- For **responses**, the provider can add an optional field that older clients safely ignore **provided** it does not alter the meaning of existing fields in use.
- For **requests**, the provider can accept extra fields from newer clients, yet cannot abruptly force all older clients to send a newly required field.
- If the provider removes an existing enum value or changes a status's meaning, clients can break even when the JSON shape stays unchanged.
- For callbacks/webhooks, producer/consumer roles invert: your application becomes the data producer for downstream.

**Compatibility is a relationship between a specific producer version and consumer version**, not an intrinsic property of an OpenAPI file alone. You must know what the client actually sends, reads, and relies upon.

## 2. An API Version Is a Behavioral Promise, Not Just a Number

APIs publish versions in several ways:

| Strategy | Example | Advantages | Risks / checks needed |
| --- | --- | --- | --- |
| URI path | `/v1/orders/42` vs. `/v2/orders/42` | Explicit in routes/logs, easy routing | URLs, links, caches, and clients must change |
| Custom header | `X-API-Version: 2026-12-01` | Keeps URIs stable | Proxies/caches must honor header selection |
| Media type parameter | `Accept: application/vnd.acme.order+json;v=2` | Ties version to representation | Negotiation/matching can be intricate |
| Query parameter | `?api-version=2026-12-01` | Easy to test and observe | URLs/caching/signatures/redirects must preserve param |
| Date-based | `Api-Version: 2026-12-01` | Clear supported contract milestone | Date does not indicate small vs. large changes |
| Schema/feature negotiation | `Accept-Profile` or capability headers per contract | Decouples profile from version | No uniform behavior across providers |

Never mix these strategies uncoordinatedly. If an API specifies `/v2`, adding `Accept: ...;v=2` does not make it "more v2"; it can create conflicting demands. Provider documentation must define the **source of truth**, precedence, default version, and response when a client requests an unsupported version.

### Version in URI vs. version of representation

```http
GET /v2/orders/ORD-42 HTTP/1.1
Host: orders.partner.example
Accept: application/json
```

The `/v2` path routes to a new API generation. The response may still use standard `application/json` if the provider does not use vendor media types.

Another API chooses:

```http
GET /orders/ORD-42 HTTP/1.1
Host: orders.partner.example
Accept: application/vnd.partner.order+json;version=2
```

Here, the media type/parameter negotiates the **representation version**. The two designs are not equivalent unless the provider commits to it. A single URI can return two different representations depending on `Accept`; HTTP caches must distinguish them, such as via `Vary: Accept` where appropriate.

### Semantic versioning is not a mandatory standard for HTTP APIs

A provider using `v1/v2` or `2026-12-01` does not automatically promise SemVer compliance. Even if a provider labels releases `1.5.0`, clients must read the formal **compatibility policy**: which fields may be added unannounced, whether enums are extensible, old-version support windows, sunset lifecycles, and behavior upon expiration.

Never assume a "minor" change is safe based solely on version numbers. Prove compatibility with **consumer contracts, tests, and migration plans**.

## 3. `Accept`, `Content-Type`, and Representation Selection

Two headers frequently confused:

- Request `Accept`: client declares which representation types it wants to **receive** (and optionally preferences).
- Request `Content-Type`: content type the **client is sending** in the request body.
- Response `Content-Type`: content type the **server actually returned**.
- `Content-Encoding`: content coding such as gzip, not a media type; it transforms bytes on the wire without changing `application/json` into another data type.
- `Accept-Encoding`: negotiates content coding, separate from `Accept`.

### GET and POST examples

```http
GET /v2/orders/ORD-42 HTTP/1.1
Host: orders.partner.example
Accept: application/vnd.partner.order+json;version=2
Accept-Encoding: gzip
```

```http
HTTP/1.1 200 OK
Content-Type: application/vnd.partner.order+json;version=2
Content-Encoding: gzip
Vary: Accept, Accept-Encoding
ETag: "order-v2-ORD-42-r8"

<gzip bytes carrying v2 JSON representation>
```

For JSON POST:

```http
POST /v2/orders HTTP/1.1
Host: orders.partner.example
Content-Type: application/json
Accept: application/json
Idempotency-Key: 7c849c8f-ea27-41ac-9939-48ef50003e2c

{"customerId":"CUS-1","currency":"VND","amountMinor":129000}
```

The server may accept a JSON request and return `application/json`, yet identical media types **do not prove request and response schemas match**; the operation and version define fields and semantics.

### Media type parameters and the `+json` suffix

Media types consist of type/subtype plus parameters; for example:

```text
application/json
application/problem+json
application/vnd.partner.order+json;version=2
application/vnd.partner.order+json;version=2;charset=utf-8
```

The structured `+json` suffix states that the representation uses JSON syntax per structured syntax suffix rules. Yet that **does not** make every vendor media type automatically valid for every DTO; clients must verify the contracted **subtype and version**.

Never write exact-string comparisons like `contentType.equals("application/json")`, which accidentally reject valid `application/json;charset=UTF-8`. In Spring use `MediaType`; in JDK code parse media types per rules or use a standard parser. **Never** use `startsWith("application/json")` and inadvertently admit `application/json-malicious`.

### `Accept` with quality factors

```http
Accept: application/vnd.partner.order+json;version=2, application/json;q=0.5
```

The `q` value expresses preference among acceptable representations. If your application actually parses only v2, **do not advertise an `application/json` fallback** to the server and silently ingest a v1 response schema. Send multiple alternatives only when your code **truly provides distinct parsers/validators** for each and business logic approves falling back.

### Why verify response `Content-Type`?

Sending `Accept` does not guarantee the server honors it. Proxies/API gateways can return HTML error pages; providers may return legacy XML with HTTP 200; a broken deployment may serve v1 even when the client asked for v2.

**Verify responses in order**:

1. Is the HTTP status among those permitted by the contract?
2. Is response `Content-Type` in the operation's allowlist of media types and versions?
3. Are content coding and charset supported and permitted by policy?
4. Is the body read within size and deadline constraints before parsing?
5. Do that version's schema and business invariants pass?

If HTTP 200 arrives with the wrong `Content-Type`, classify it as an **upstream contract violation**; never deserialize blindly into an old DTO and guess.

## 4. `406 Not Acceptable`, `415 Unsupported Media Type`, and Related Errors

HTTP statuses carry distinct meanings:

| Status | Primary meaning | Handling in outbound client |
| --- | --- | --- |
| `200/201` | Operation succeeded; representation per contract | Still validate media type, schema, and business semantics |
| `204 No Content` | Carries no response content | Valid only when the operation permits no body; never deserialize as empty JSON |
| `206 Partial Content` | Range response for part of a representation | Do not confuse with "API v2 returned only partial fields" |
| `400 Bad Request` | Invalid request, possibly malformed JSON/schema | Inspect request builder/contract |
| `406 Not Acceptable` | No negotiated representation matches or server declines | Do not guess fallback media types; report contract mismatch |
| `409 Conflict` | Resource state conflict | Domain resolution/idempotency per contract |
| `412 Precondition Failed` | Conditional header such as `If-Match` failed | Handle version conflict; never resend blindly |
| `415 Unsupported Media Type` | Request content format/coding unsupported | Inspect request `Content-Type`/`Content-Encoding` |
| `422 Unprocessable Content` | Syntax valid, yet semantic instructions cannot be processed | Validation/business error per contract |
| `426 Upgrade Required` | Server requires protocol upgrade | Does not mean upgrading API JSON schema |
| `429 Too Many Requests` | Rate limited | Bounded backoff per `Retry-After` and deadline |
| `500/502/503/504` | Server/gateway failure | Classify transport/service; never switch parsers/versions automatically |

Typically **406 concerns response content negotiation via `Accept`**, whereas **415 concerns the content format the client sent in the request**. APIs may use different statuses for unsupported versions per contract, so classify using both status and typed error codes rather than status alone.

### Does a bodyless request need `Content-Type`?

For a GET without a request body, you generally **do not need** `Content-Type: application/json`. That header describes the request body, not "I want JSON back". Use `Accept` to request JSON responses. Sending unnecessary `Content-Type` headers can trigger unexpected branches in gateways or server policies.

### Problem Details is still content with its own media type

A provider may send:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json
Cache-Control: no-store
```

```json
{
  "type": "https://errors.example/problems/unsupported-version",
  "title": "Unsupported representation version",
  "status": 406,
  "detail": "Accepted versions are v1 and v2.",
  "code": "UNSUPPORTED_MEDIA_VERSION"
}
```

Never try parsing `application/problem+json` into `OrderDto`. RFC 9457 Problem Details permits extension members like `code`, yet `code` is a **provider convention**, not a required standard field. Bound error body reads, never log raw contents, and never leak tokens or cookies.

## 5. Classifying Schema Changes: Additive Is Not Automatically Compatible

A baseline matrix for **JSON responses** emitted by a producer and read by a consumer:

| Provider response change | Compatibility with older consumer | Why |
| --- | --- | --- |
| Add *optional* field without altering existing meanings | **Often compatible** if client ignores unknown fields | Strict parsers may reject the new field |
| Add *required* field in response only | Depends on client; new output still includes old data | Consumer may not care, yet strict deserializers/schemas may fail |
| Remove a field the client requires | **Breaking** | Client loses data or fails validation |
| Change field from required to sometimes absent | **Breaking for clients needing the field** | Missing cannot be assumed valid |
| Change `null` to absent or vice versa | **Contract-dependent, often breaking** | Null/absent/default may carry distinct semantics |
| Change string to number | **Breaking** | `"42"` differs from JSON number `42` |
| Change `integer` to `number`/decimal | **Depends, breaking risk** | Precision, overflow, coercion |
| Add enum value | **Potentially breaking** for closed enums/exhaustive switches | Unknown value triggers exceptions, nulls, or wrong defaults |
| Rename property | **Breaking** unless alias/old field preserved | Deserialization mapping breaks |
| Change `amountMinor` unit from cents to VND | **Semantically breaking** despite identical type | Wrong money amounts |
| Change datetime format/time zone | **Potentially breaking** | Offset loss, parse failures, ambiguity |
| Change array ordering | Contract-dependent | Breaking if ordering carries business meaning |
| Reorder JSON object properties | Usually non-breaking | JSON object member order carries no general semantics |
| Remove an active enum value | Usually breaking for clients sending/expecting it | Business behavior shifts |
| Add pagination / change terminal metadata | Potentially breaking | Clients stop early and miss records |
| Change status mapping (200 ↔ 204 ↔ 404) | Potentially breaking | Clients branch on status |
| Change `Content-Type` to vendor media type | Potentially breaking | Client allowlist/parser rejects it |

These tables **are not a mechanical guarantee**. Compatibility depends on consumer assumptions, validation policies, downstream databases, caching, authorization, and whether clients tolerate the change.

### Matrix for request schemas

For data sent by clients to providers, compatibility runs in reverse:

| Provider changes what requests it accepts | Are older clients impacted? |
| --- | --- |
| Accepts an additional optional request field | Usually no; old clients omit it |
| Abruptly **requires** field `customerRegion` | Breaking for old clients omitting it |
| Allows a new request enum while keeping old enums | Usually safe for old clients |
| Rejects an old request enum | Breaking |
| Tightens length from 1000 chars to 100 | Potentially breaking for valid older requests |
| Relaxes constraints (max length, allowed formats) | Usually forward-compatible, though verify server behavior |
| Changes request media type/charset | Breaking unless clients update |
| Changes idempotency/retry semantics | Potentially severe breaking change despite unchanged JSON shape |

Never say "backward compatible" without specifying: **which client versions** continue sending requests successfully, and **which consumers** continue interpreting responses accurately?

### Wire compatibility is not business compatibility

Suppose a provider changes status:

```json
{"orderId":"ORD-42","status":"PAID"}
```

to:

```json
{"orderId":"ORD-42","status":"SETTLED"}
```

Both are valid JSON strings, yet an older client might compute revenue only when `status.equals("PAID")`. Without updating logic, post-migration revenue drops to 0 despite HTTP 200 and error-free parsing. **Enum changes must be reviewed by use case**, not solely by schema checkers.


## 6. Optional, Required, `null`, and Omitted Fields: Same JSON, Different Meanings

One of the subtlest API client bugs is equating three states:

```json
{"orderId":"ORD-42"}
```

```json
{"orderId":"ORD-42","discount":null}
```

```json
{"orderId":"ORD-42","discount":0}
```

In JSON, these are **three distinct representations**. They might all represent "no discount" in *one* specific contract, yet elsewhere carry three different meanings:

| State | Possible meaning | What clients must not infer |
| --- | --- | --- |
| Field omitted | Unknown, unauthorized to view, unsupported in this version | Never default to 0/false unless business defines it |
| Field is `null` | Unset, not applicable, or cleared depending on operation | Not synonymous with omitted across all APIs |
| Field is `0` | Known value equal to zero | Not synonymous with unknown |
| Field is `[]` | Confirmed empty list | Does not mean source timed out |
| Field is `false` | Explicit boolean conclusion | Not synonymous with omitting the field |

An inventory API shifting from `{"available":false}` to `{"available":null}` may accurately express "inventory unknown", yet an older client using primitive `boolean available` may fail or read the wrong default. That is **breaking for older consumers**, despite valid JSON syntax.

### Create, update, and PATCH requests have different semantics

Never carry response `null`/omitted rules blindly into requests:

- In `POST /orders`, omitting `discount` may mean "use default", while `"discount":null` may be rejected.
- In a full-replacement `PUT`, omission can have different semantics from PATCH.
- In **JSON Merge Patch** (`application/merge-patch+json`), RFC 7396 defines `null` as **removing the member** from the target in most cases; omitted means leaving that member unchanged. JSON Patch (`application/json-patch+json`) uses explicit op/path operations.
- A custom partial update using `application/json` **does not automatically** follow JSON Merge Patch; follow the provider's contract.

Switching from "optional field may be omitted" to "must explicitly send null" therefore breaks older clients.

### Never use primitives when `UNKNOWN` carries business meaning

```java
// Cannot express UNKNOWN when provider may omit or send null.
record StockView(String sku, boolean inStock, int quantity) {}
```

A safer design uses typed domain states and validation:

```java
enum Availability {
    IN_STOCK,
    OUT_OF_STOCK,
    UNKNOWN
}

record StockResult(
        String sku,
        Availability state,
        Integer quantity) {

    StockResult {
        if (sku == null || sku.isBlank() || state == null) {
            throw new IllegalArgumentException("Invalid stock result");
        }
        if (state == Availability.UNKNOWN && quantity != null) {
            throw new IllegalArgumentException(
                    "Unknown stock must not claim a quantity");
        }
    }
}
```

Even nullable `Integer` cannot separate **absent** from **explicit null** when semantics require it; in that case use a presence wrapper, JSON tree, patch-operation record, or presence-aware deserializer.

## 7. Open vs. Closed Enums: Is Adding a Value Breaking?

Enums clearly illustrate the gap between **syntactic tolerance** and **semantic safety**.

Suppose:

```json
{
  "orderId": "ORD-42",
  "paymentStatus": "PAID"
}
```

In v2, the provider adds `"PARTIALLY_REFUNDED"` and `"CHARGEBACK_PENDING"`. A Java client uses:

```java
enum PaymentStatus {
    UNPAID, AUTHORIZED, PAID, REFUNDED
}
```

When deserializing the new string, Jackson throws an exception under default settings. That is **better** than silently treating `CHARGEBACK_PENDING` as `UNPAID` or `PAID` and making a wrong payment decision.

### Two conditional compatibility strategies

**Strategy 1 — Closed enum, fail fast.** Apply when every value must be understood precisely to handle money, access control, transactions, or invariant states. Server-added enum values are **breaking** for such consumers, requiring a new version or coordinated rollout.

**Strategy 2 — Open enum with `UNKNOWN`.** Apply when the consumer can display the raw value or log the new event without triggering dangerous actions:

```java
import com.fasterxml.jackson.annotation.JsonEnumDefaultValue;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

enum PaymentStatus {
    UNPAID,
    AUTHORIZED,
    PAID,
    REFUNDED,

    @JsonEnumDefaultValue
    UNKNOWN
}

ObjectMapper mapper = new ObjectMapper()
        .enable(DeserializationFeature
                .READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE);
```

This maps unrecognized enum values to `UNKNOWN`, yet **gives that value no business semantics**. Never follow it with code like `if (status != PAID) chargeAgain()`: `UNKNOWN` is not proof of payment or non-payment.

When preserving the exact non-enum value:

```json
{
  "paymentStatus": "CHARGEBACK_PENDING",
  "paymentStatusClass": "UNKNOWN_TO_CLIENT"
}
```

The client can retain a length/charset-bounded raw string and emit it in controlled observability, while **never** placing raw upstream strings into metric labels due to high cardinality and sensitive-data risks.

### Adding an enum in requests vs. adding an enum in responses

A provider **accepting** a new enum value in requests rarely breaks older clients that still send old values. Yet a provider **returning** a new value in responses can break older clients. Producer and consumer need an explicit open-vs-closed enum contract per field and data direction.

## 8. OpenAPI, JSON Schema, and Client Strictness

An OpenAPI-specified API documents operations, requests, responses, media types, and schemas, yet the OpenAPI file is only a **specification**: contract testing is required to confirm the server actually emits compliant data and clients handle it properly.

### Request/response schema example for v2

Condensed OpenAPI 3.1 structure example:

```yaml
openapi: 3.1.0
info:
  title: Partner Order API
  version: "2.0.0"
paths:
  /v2/orders/{orderId}:
    get:
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Order details
          content:
            application/vnd.partner.order+json;version=2:
              schema:
                $ref: "#/components/schemas/OrderV2"
        "404":
          description: Not found
components:
  schemas:
    OrderV2:
      type: object
      required: [orderId, paymentStatus, amountMinor, currency]
      properties:
        orderId:
          type: string
          minLength: 1
        paymentStatus:
          type: string
          enum: [UNPAID, AUTHORIZED, PAID, REFUNDED]
        amountMinor:
          type: integer
          minimum: 0
        currency:
          type: string
          pattern: "^[A-Z]{3}$"
        discountMinor:
          type: [integer, "null"]
          minimum: 0
        createdAt:
          type: string
          format: date-time
```

Key details:

- `required` means **the member must be present**; it does not automatically forbid `null` if the schema permits null.
- `discountMinor` is not in `required`, so it may be omitted; when present, the schema allows integer or null.
- With **OpenAPI 3.1**, schemas align with JSON Schema 2020-12 and support `type: [integer, "null"]`. **OpenAPI 3.0** uses `nullable: true`; never copy syntax blindly between versions as if they were identical.
- `format: date-time` documents format expectations, yet how strictly a JSON Schema validator enforces `format` depends on implementation and configuration. Write tests parsing real timestamps.
- If `additionalProperties: false` is set on an object, adding a new response field causes validation against the old schema to **fail**. If you choose an extensible schema, ensure business logic and security boundaries remain tight.

### `additionalProperties` and extensibility

Two extremes:

1. **Strict wire decoder:** rejects every unknown field. Advantage: catches contract drift immediately; downside: additive fields cause runtime failures and force lockstep releases.
2. **Tolerant wire decoder + strict domain validation:** skips unknown fields on extensible responses **while** strictly validating required fields, types, ranges, critical enums, and business invariants.

The second pattern makes real integrations far more resilient, provided "skip unknown fields" is never mistaken for "accept semantic changes silently".

Jackson example:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper tolerantWireMapper = new ObjectMapper()
        .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

// Place the strict boundary in post-parse validation.
// Avoid permissive coercion settings for money, IDs, or booleans.
```

Do not assume `FAIL_ON_UNKNOWN_PROPERTIES=false` implies `"amountMinor":"1000"` will be rejected. Some Jackson setups permit **type coercion**; enforce coercion rules and range checks per schema and test them. For money, prefer integer minor units or `BigDecimal` with explicit currency and scale; never use `double` for financial rounding.

### Schema compatibility must account for security boundaries

A new field like `internalNotes` or `customerEmail` may be purely additive on the wire yet leak PII if a gateway DTO serializer echoes the raw upstream payload to callers. "Tolerant reader" is not a license to forward unknown fields. **Map deliberately** from wire DTO to domain DTO to public response to uphold data minimization and access control.

## 9. Not Every Schema Change Requires a Major Version Bump

Combine **contract tests** with a **migration policy** instead of churning versions on every minor field. A release plan typically classifies changes:

| Change group | Example | Execution approach |
| --- | --- | --- |
| Safe additive | Add `description?` to response; clients skip unknown fields | Can keep version if policy allows |
| Risky additive | Add enum `CHARGEBACK_PENDING`; client uses exhaustive switch | Assess consumer impact; may need opt-in/version |
| Breaking request | Make `customerRegion` mandatory | Release v2 or default with transition/compat adapter |
| Breaking response | Remove/rename `amountMinor` | Migrate consumers first, then sunset v1 |
| Breaking semantics | Keep `amount` yet change currency/unit | Must publish new version/field; never change silently |
| Breaking operation behavior | Old GET returns full list; new GET requires cursor | Requires client migration; not "just a schema tweak" |
| Security hardening | Block previously leaked cross-tenant data | May deploy immediately per incident policy; never preserve insecure behavior |
| Bug fix | Fix non-compliant values | May adjust behavior without bumping version, yet audit client impact |

A new API version does not guarantee safety by itself; if v2 alters field semantics per feature flag without disclosure, clients still break. Within any version, keep an **operation's contract consistent** across all load-balanced server instances, or provide transparent negotiation/feature discovery.

### Document explicit contract deltas

Helpful changelog example:

```text
Order API v1 -> v2:
- Required response field totalCents renamed to amountMinor.
- currency remains ISO 4217 code.
- paymentStatus now includes PARTIALLY_REFUNDED.
- createdAt requires RFC 3339 timestamp including offset.
- v2 response: application/vnd.partner.order+json;version=2.
- v1 request path remains /v1/orders/{id} through announced sunset.
- 404/429 error bodies now use application/problem+json.
Client migration actions:
  1. Add v2 DTO, parser and business validation.
  2. Add UNKNOWN state handling or reject unsafe unknown statuses.
  3. Verify amount and date semantics.
  4. Canary v2; only then remove v1 code after support window.
```

Never write vague changelogs like "minor updates" instead of a **field-level diff** that client owners can test against.

## 10. Compatibility Challenges Beyond JSON Objects

Beyond adding or removing fields, verify how **resources are selected and interpreted**:

| Change surface | Example | Risk |
| --- | --- | --- |
| URI/ID | `/orders/{numericId}` → `/orders/{uuid}` | Parsers, URL encoding, and cache keys |
| Pagination | New `nextCursor`, smaller `pageSize` | Client assumes page 1 is the complete dataset |
| Sorting | From `createdAt DESC` to `ID ASC` | Offset pagination duplicates or skips rows |
| HTTP codes | 200 empty → 404 resource absent | Different null vs. error branching |
| Timestamps | `2026-12-11T09:00:00Z` → local time without offset | Time-zone/reconciliation bugs |
| Amounts | Decimal units, minor units, precision | Wrong transaction amounts |
| Localization | Name/description via `Accept-Language` | Caches need `Vary` and scoping |
| Content coding | `identity` → `gzip` | Check decoded size; do not confuse with media type |
| Error contract | String error → Problem Details | Error mapping and retry policy |
| Authentication | Token scope/audience changes | 401/403; never fall back to another token |
| Idempotency | POST v2 requires key or changes timeout semantics | Risk of duplicate side effects |
| Date/version preconditions | `ETag`/`If-Match` added for updates | 412 is a version conflict, never retry blindly |
| Rate limiting | `429 Retry-After` or per-version quota | Retry amplification/bulkhead saturation |
| Empty/null data | `items=[]` vs. `items=null` | Misjudging result completeness |
| Status transitions | `AUTHORIZED → PAID → REFUNDED` state machine change | Terminal/retry logic breaks |

**Media type versioning does not replace verifying the full request lifecycle.** A client that upgrades its DTO yet keeps an outdated token scope, retries non-idempotent POSTs, or skips pagination is not "v2-compatible".


## 11. JDK `HttpClient`: Request v2 and Verify Media Type Before Parsing

JDK `HttpClient` handles TCP/TLS, HTTP/1.1/HTTP/2, timeouts, and response body handlers; it **does not know** what a valid Order API v2 response looks like. The client layer must check the selected representation, bound the body, deserialize, and validate the domain model.

Java 17+ with Jackson 2.x example. Define a strict DTO for financial data:

```java
import java.util.Objects;

enum OrderPaymentStatus {
    UNPAID, AUTHORIZED, PAID, REFUNDED
}

// Long wrapper distinguishes missing/null from 0.
// Domain contract v2 does not accept unknown payment enums.
record OrderV2(
        String orderId,
        OrderPaymentStatus paymentStatus,
        Long amountMinor,
        String currency) {

    OrderV2 {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Missing orderId");
        }
        Objects.requireNonNull(paymentStatus, "paymentStatus");
        Objects.requireNonNull(amountMinor, "amountMinor");
        if (amountMinor < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        if (currency == null || !currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency");
        }
    }
}
```

**Note:** Regex `[A-Z]{3}` checks only currency code shape. If business logic requires active ISO 4217 codes, validate against a supported currency registry; not every three-letter string is a valid currency.

### Reader with `Content-Type`/version allowlist

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.Locale;

final class JdkOrderV2Client {
    private static final String TYPE =
            "application/vnd.partner.order+json;version=2";
    private static final int MAX_BYTES = 512 * 1024;

    private final HttpClient http;
    private final ObjectMapper mapper;

    JdkOrderV2Client(HttpClient http) {
        this.http = http;
        this.mapper = new ObjectMapper()
                .disable(DeserializationFeature
                        .FAIL_ON_UNKNOWN_PROPERTIES);
        // Intentionally do NOT enable READ_UNKNOWN_ENUM_VALUES_AS_NULL or
        // map UNKNOWN to a default payment state.
    }

    OrderV2 getOrder(URI approvedUri)
            throws IOException, InterruptedException {
        if (!"https".equalsIgnoreCase(approvedUri.getScheme())
                || !"orders.partner.example".equalsIgnoreCase(
                        approvedUri.getHost())
                || approvedUri.getPort() != -1 && approvedUri.getPort() != 443
                || !approvedUri.getPath().startsWith("/v2/orders/")) {
            throw new IllegalArgumentException("Unapproved API origin");
        }

        HttpRequest request = HttpRequest.newBuilder(approvedUri)
                .GET()
                .header("Accept", TYPE)
                .header("Accept-Encoding", "identity")
                .timeout(Duration.ofSeconds(5))
                .build();

        HttpResponse<InputStream> response = http.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            int status = response.statusCode();
            if (status != 200) {
                // 406/415/401/404/429 and 5xx are classified in
                // separate error mapping, never parsed as OrderV2.
                throw new IOException(
                        "Order v2 API returned HTTP " + status);
            }

            List<String> contentTypes = response.headers()
                    .allValues("Content-Type");
            if (contentTypes.size() != 1
                    || !canonicalV2Type(contentTypes.get(0))) {
                throw new IOException(
                        "Unexpected order v2 media type");
            }

            String contentEncoding = response.headers()
                    .firstValue("Content-Encoding").orElse("identity");
            if (!"identity".equalsIgnoreCase(contentEncoding)) {
                throw new IOException(
                        "Unsupported content encoding for this reader");
            }

            long declaredLength = response.headers()
                    .firstValueAsLong("Content-Length").orElse(-1L);
            if (declaredLength > MAX_BYTES) {
                throw new IOException("Order body announced too large");
            }

            byte[] bytes = readBounded(body, MAX_BYTES);
            try {
                return mapper.readValue(bytes, OrderV2.class);
            } catch (IllegalArgumentException badContract) {
                throw new IOException(
                        "Invalid order v2 business fields", badContract);
            }
        }
    }

    private static boolean canonicalV2Type(String received) {
        // NARROW parser matching the provider's canonical format.
        // Production should use an RFC-compliant MediaType parser instead of
        // string matching if the provider returns equivalent parameter forms.
        String normalized = received.toLowerCase(Locale.ROOT)
                .replaceAll("\\s*;\\s*", ";");
        return normalized.equals(TYPE);
    }

    private static byte[] readBounded(InputStream body, int max)
            throws IOException {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        byte[] buffer = new byte[8192];
        int n;
        while ((n = body.read(buffer)) != -1) {
            if (n > max - output.size()) {
                throw new IOException("Order response body exceeds cap");
            }
            output.write(buffer, 0, n);
        }
        return output.toByteArray();
    }
}
```

And reuse the transport rather than creating one per GET:

```java
HttpClient http = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

var orders = new JdkOrderV2Client(http);

// approved URI is built from configuration; orderId is encoded
// as an appropriate path segment, never concatenated raw user input.
var order = orders.getOrder(
        URI.create("https://orders.partner.example/v2/orders/ORD-42"));
```

### Important limitations of this example

- `canonicalV2Type` is **intentionally strict** against the provider's canonical format. Valid headers with quoted parameters, reordered parameters, or extra `charset` would be rejected; to support equivalent forms, use a **proper media-type parser** inspecting subtype and parameters **independently of order**, like Spring's `MediaType.parseMediaType` in Section 12.
- Only approved host/path/HTTPS is permitted; this illustrative code does not cover DNS rebinding/SSRF, Unicode hostnames, redirect chains, TLS/proxy trust policies, or all percent-encoding edge cases. An egress policy layer remains mandatory.
- `HttpRequest.timeout` with `BodyHandlers.ofInputStream()` **does not guarantee an absolute deadline across all application `read()` calls**. Add read-progress timeouts, cancellation, and overall operation deadlines.
- Byte caps apply to the stream returned by JDK; verify whether your stack performs transparent decompression. For gzip/br, cap decoded bytes separately rather than trusting `Content-Length`.
- Jackson skips unknown fields intentionally, yet **does not** skip required business fields. The `Long` wrapper and constructor enforce missing/null/negative checks; unknown enums still fail.
- A cleanly parsed DTO still requires checking that `orderId` matches the requested ID and belongs to the right account; version validation never replaces authorization or identity checks.
- `IOException` here simplifies fail-closed behavior; in production, throw typed exceptions such as `ContractMismatchException`, `UpstreamTransportException`, `UnsupportedMediaVersionException`, and `DomainValidationException` so retry policies never parse exception messages.

This is not an example of "tolerating every response"—it proves the client **accepts only the exact representation it understands**, never falling back silently to v1 on 406 or unfamiliar 200 schemas.

## 12. Spring `RestClient`: Using `MediaType` for Explicit Version Negotiation

Spring Framework 6.1+ provides `RestClient`, allowing `Accept` configuration and response inspection via `exchange(...)` prior to deserialization. For media-type parameters, use `MediaType.parseMediaType(...)` rather than raw string matching.

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Locale;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

final class SpringOrderV2Client {
    private static final MediaType REQUESTED =
            MediaType.parseMediaType(
                    "application/vnd.partner.order+json;version=2");
    private static final int MAX_BODY_BYTES = 512 * 1024;

    private final RestClient rest;
    private final ObjectMapper mapper;

    SpringOrderV2Client(RestClient rest, ObjectMapper mapper) {
        this.rest = rest;
        this.mapper = mapper;
    }

    OrderV2 getOrder(String approvedOrderId) {
        return rest.get()
                .uri(uriBuilder -> uriBuilder
                        .path("/v2/orders/{id}")
                        .build(approvedOrderId))
                .accept(REQUESTED)
                .exchange((request, response) -> {
                    int status = response.getStatusCode().value();
                    if (status != 200) {
                        throw new IOException(
                                "Unexpected upstream status: " + status);
                    }

                    MediaType received =
                            response.getHeaders().getContentType();
                    if (!isSupportedV2(received)) {
                        throw new IOException(
                                "Upstream returned unsupported media type");
                    }

                    String coding = response.getHeaders()
                            .getFirst("Content-Encoding");
                    if (coding != null
                            && !coding.equalsIgnoreCase("identity")) {
                        throw new IOException(
                                "Unexpected compressed representation");
                    }

                    long length = response.getHeaders().getContentLength();
                    if (length > MAX_BODY_BYTES) {
                        throw new IOException(
                                "Declared response body too large");
                    }

                    byte[] bytes;
                    try (InputStream body = response.getBody()) {
                        bytes = limited(body, MAX_BODY_BYTES);
                    }

                    OrderV2 order = mapper.readValue(bytes, OrderV2.class);
                    if (!approvedOrderId.equals(order.orderId())) {
                        throw new IOException(
                                "Unexpected resource identity in response");
                    }
                    return order;
                });
    }

    private static boolean isSupportedV2(MediaType media) {
        return media != null
                && "application".equalsIgnoreCase(media.getType())
                && "vnd.partner.order+json"
                        .equalsIgnoreCase(media.getSubtype())
                && "2".equals(media.getParameter("version"));
    }

    private static byte[] limited(InputStream input, int cap)
            throws IOException {
        ByteArrayOutputStream output = new ByteArrayOutputStream(8192);
        byte[] buffer = new byte[8192];
        int n;
        while ((n = input.read(buffer)) != -1) {
            if (n > cap - output.size()) {
                throw new IOException("Response body exceeds cap");
            }
            output.write(buffer, 0, n);
        }
        return output.toByteArray();
    }
}
```

Here `isSupportedV2(...)` verifies **type, subtype, and the `version` parameter**, not merely `MediaType.isCompatibleWith`: compatibility checks may evaluate only wildcards/type/subtype and **fail to verify the version parameter**.

### Configure transport once

```java
RestClient rest = RestClient.builder()
        .baseUrl("https://orders.partner.example")
        // .requestFactory(...) attaches transport with TLS, proxy,
        // connection pool, and SLA-aligned connect/read timeouts.
        .build();
```

When using `exchange((request,response) -> ...)`, the callback owns HTTP status and body handling; do not assume `retrieve()`'s default status handlers still apply. On `406` or `415`, classify and optionally read bounded error bodies—**never** parse them into `OrderV2`.

This snippet picks a business-approved order ID. In production, add path-segment/identity validation, auth scopes, and redirect policies, and never let callers supply unallowlisted absolute URLs. **Never** set `Accept: */*` just so upstream "stops returning 406"; that invites schemas the client does not understand.

### Spring HTTP message converters are not contract QA

`RestClient.retrieve().body(OrderV2.class)` selects an `HttpMessageConverter` matching a readable media type. Successfully deserializing `application/*+json` **does not prove the schema version matches**. Explicit `Content-Type;version=2` checks and domain validation remain essential whenever providers version via media types.

If an endpoint uses `application/json` with version solely in `/v2`, do not force a vendor media type: match the exact contract. Never enforce a blanket global rule requiring `vendor v=2` across all partners.

## 13. Spring `WebClient`: Check Status/Type Before Decoding Reactive Bodies

In `WebClient`, `retrieve().bodyToMono(OrderV2.class)` is concise for fixed contracts yet performs no built-in **version-parameter check**. Use `exchangeToMono(...)` to distinguish 200, 406, 415, 401, 404, and 5xx before decoding.

Spring WebFlux 6.x example, reusing `OrderV2` and `ObjectMapper` from earlier:

```java
import java.io.IOException;
import java.time.Duration;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

final class ReactiveOrderV2Client {
    private static final int MAX_BYTES = 512 * 1024;
    private static final MediaType REQUESTED = MediaType.parseMediaType(
            "application/vnd.partner.order+json;version=2");

    private final WebClient client;
    private final ObjectMapper mapper;

    ReactiveOrderV2Client(WebClient client, ObjectMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    Mono<OrderV2> getOrder(String approvedId) {
        return client.get()
                .uri(builder -> builder
                        .path("/v2/orders/{id}")
                        .build(approvedId))
                .accept(REQUESTED)
                .exchangeToMono(response -> {
                    int status = response.statusCode().value();
                    if (status != 200) {
                        // Error bodies must also be bounded if read.
                        return Mono.error(new IOException(
                                "Unexpected HTTP status: " + status));
                    }

                    MediaType media = response.headers()
                            .contentType().orElse(null);
                    if (!supported(media)) {
                        return Mono.error(new IOException(
                                "Unsupported response media/version"));
                    }

                    String coding = response.headers().asHttpHeaders()
                            .getFirst("Content-Encoding");
                    if (coding != null
                            && !coding.equalsIgnoreCase("identity")) {
                        return Mono.error(new IOException(
                                "Unexpected content encoding"));
                    }

                    long declared = response.headers()
                            .contentLength().orElse(-1L);
                    if (declared > MAX_BYTES) {
                        return Mono.error(new IOException(
                                "Declared body exceeds limit"));
                    }

                    return DataBufferUtils.join(
                            response.bodyToFlux(DataBuffer.class),
                            MAX_BYTES)
                            .flatMap(buffer -> {
                                try {
                                    byte[] bytes =
                                            new byte[buffer.readableByteCount()];
                                    buffer.read(bytes);
                                    OrderV2 order =
                                            mapper.readValue(bytes,
                                                    OrderV2.class);
                                    if (!approvedId.equals(order.orderId())) {
                                        return Mono.error(new IOException(
                                                "Wrong resource identity"));
                                    }
                                    return Mono.just(order);
                                } catch (Exception parseOrValidation) {
                                    return Mono.error(new IOException(
                                            "Invalid v2 response",
                                            parseOrValidation));
                                } finally {
                                    DataBufferUtils.release(buffer);
                                }
                            })
                            .switchIfEmpty(Mono.error(new IOException(
                                    "200 response missing required body")))
                            .doOnDiscard(
                                    DataBuffer.class,
                                    DataBufferUtils::release);
                })
                // Bound the entire HTTP + body decode publisher by budget;
                // any retries must sit INSIDE the overall deadline.
                .timeout(Duration.ofSeconds(6));
    }

    private static boolean supported(MediaType media) {
        return media != null
                && media.getType().equalsIgnoreCase("application")
                && media.getSubtype().equalsIgnoreCase(
                        "vnd.partner.order+json")
                && "2".equals(media.getParameter("version"));
    }
}
```

`DataBufferUtils.join(..., MAX_BYTES)` bounds bytes **visible at the `DataBuffer` layer**, not necessarily encoded network bytes if transport auto-decompresses. With `bodyToFlux(DataBuffer.class)`, buffer lifecycles must be managed; `join`'s aggregate buffer is released in `finally` after copying bytes. Test cancellation and pooled-buffer leaks on your exact Spring/Netty version.

**An intentional trade-off in this example:** it runs synchronous `ObjectMapper.readValue` after aggregating the body. For huge JSON or CPU-bound parsing, avoid blocking the Netty event loop; offload to a bounded scheduler or use a streaming parser matched to the workload. On `200` with an empty body, `switchIfEmpty` emits a contract error rather than silently returning `Mono.empty()`.

### `415` can stem from the request, not the response decoder

For POST:

```java
// Example request body uses application/json.
// Version is chosen by endpoint + Accept per provider contract.
webClient.post()
    .uri("/v2/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .accept(MediaType.parseMediaType(
            "application/vnd.partner.order+json;version=2"))
    .bodyValue(createOrderRequest);
```

A `415` response usually means checking **request `Content-Type`/`Content-Encoding`** against the provider contract. Never fix it by removing response `Content-Type` checks or switching `Accept` to `*/*`. If the provider mandates a vendor request media type, set `contentType(...)` per contract.

### When the provider returns `application/problem+json`

On 4xx/5xx paths, the error schema may differ from the success representation. Cap error bodies (e.g. 32 KiB), parse problem responses against an allowlist, classify typed error codes, and redact sensitive details. Never feed validation errors into `retryWhen` like transport timeouts; version/schema mismatches are not fixed by 10 retries.


## 14. Rollout and Deprecation: Moving v1 to v2 Without Breaking Older Clients

Version migrations require a **deployment sequence**, especially when producers and consumers deploy independently or servers span multiple regions/CDNs. Standard practice is **expand → migrate → contract**, rather than turning on v2 and deleting v1 immediately.

```mermaid
sequenceDiagram
    participant P as Provider
    participant G as API Gateway
    participant C as Client
    Note over P,C: Phase 1: expand
    P->>G: Support v1 and v2 concurrently
    C->>G: GET v1 (active)
    G-->>C: 200 application/json; v1
    Note over P,C: Phase 2: migrate
    C->>G: GET v2 + Accept vendor media type v2
    G-->>C: 200 v2 representation
    C->>C: Validate schema + semantics + domain invariants
    Note over P,C: Phase 3: contract
    G->>C: Announce v1 end-of-support date
    C->>G: Send only v2 after canary passes
    P->>G: Retire v1 after support window closes
```

### 14.1. Expand phase

Provider actions:
1. Define v2 explicitly via path, header, or media type—never silently flip defaults.
2. Serve v1 under the old contract and v2 under the new contract; keep negotiation consistent across every region/instance.
3. Publish OpenAPI/JSON Schemas, field-level changelogs, error mappings, deprecated fields, and timelines.
4. Test alongside active v1 consumers, especially fields, enums, amounts, and dates previously treated as fixed.
5. Partition caches by URI, `Accept`/`Vary`, and authorization context so v1 bodies are never served to v2 callers.

Client actions:
1. Pin versions explicitly; never rely on a provider's "latest" default.
2. Add **separate** DTOs/decoders/validators for v2 rather than mutating v1 DTOs in ways that alter existing clients.
3. Map both DTOs into a **consistent domain model**, defining `UNKNOWN`/unsupported status behavior.
4. Separate retry/error mappings for the new version if 4xx/5xx contracts differ.
5. Gate with feature flags or config per provider/account/region; never auto-switch randomly across attempts.

### 14.2. Migrate phase

For read-only APIs, canary-test v2 traffic:
- Run real GET v2 on an approved subset of requests and compare results **after domain normalization** against v1, bounding data volume and cost.
- Never compare raw JSON strings directly (field ordering and optional fields legitimately differ).
- When versions intentionally shift semantics (e.g. amount units change), apply **explicit normalization** before comparing.
- Document acceptable diffs, such as a new `description`, versus unacceptable diffs like mismatched `orderId`, `currency`, or payment status.
- Watch rates of `406/415/422`, parse failures, unknown enums, latency, cache misses, retries, and business mismatches.

For **write operations**, never mirror order/payment creation POSTs to both v1 and v2 just to compare: two requests can trigger **two side effects**. If the provider supports dry-run/sandbox modes or idempotency keys scoped properly to logical operations, verify exact contract behavior; never assume sending the same `Idempotency-Key` to **two different API versions** deduplicates across versions.

### 14.3. Contract phase

Retire v1 only after:

- Evidence confirms consumers have migrated or deprecation is formally accepted.
- Shared caches, CDNs, and API gateways no longer serve stale cross-version responses.
- Batch jobs and slow-updating mobile clients are inventoried and covered by timelines.
- Migration/rollback windows and capability fallbacks are clearly handled.
- v2 error rates, data reconciliation, and latency meet acceptance criteria.
- A rollback plan exists if v2 deployment fails without corrupting written data/operations.

**Do not roll back at all costs:** if v2 created resources with schemas/states unreadable or unwritable by v1, rolling back servers or clients to v1 can be unsafe. Declare one-way migrations explicitly and design compatibility adapters or temporary write freezes.

### `Deprecation` and `Sunset` headers

Providers can announce deprecation/sunset via docs, response headers, and developer portals. Illustrative example:

```http
HTTP/1.1 200 OK
Deprecation: @1800000000
Sunset: Wed, 01 Dec 2027 00:00:00 GMT
Link: <https://docs.partner.example/migrate-v2>; rel="deprecation"
```

Timestamps/links here are illustrative and must follow the provider's published standard. `Deprecation` signals that an API is marked against continued use; `Sunset` indicates when it may stop operating per policy. **Do not automatically treat `Sunset` as an exact hard cut-off if provider docs differ or headers are missing**; verify against formal contracts and schedules.

Applications can track **approved API version in use** in logs and metrics to nudge teams toward migration, but should never switch request versions automatically upon seeing a `Deprecation` header.

## 15. Negotiation Failures, Fallbacks, and Retries: Avoid Silent Downgrades

When a client requests v2 and the server returns 406, two options arise: fail closed or explicit fallback. For critical data, **failing closed by default** is safer.

### Why not fall back to v1 automatically after `406`?

- v1 may lack fields v2 needs to verify business state.
- v1 may return different currency units, date formats, or enums.
- v1 may carry weaker security scopes or be deprecated due to risk.
- Caches/proxies may hold v1 representations when requests asked for v2.
- An automatic GET v1 retry can trick callers into believing they read v2 if metadata is not updated.
- For POST/PUT, retrying on another version after a transport failure can cause **duplicate side effects** or `UNKNOWN` business outcomes.

### Decision table

| Failure | Retry same version? | Switch to another version? |
| --- | --- | --- |
| `406 Unsupported Accept/version` | No, unless config/capability is fixed | Only with an explicit, compatible fallback policy |
| `415 Request Content-Type unsupported` | No blind retries; fix request serializer | Never switch APIs automatically |
| `200 Content-Type v1 when client asked for v2` | No; protocol violation | Reject/quarantine; never deserialize wrong version |
| `200 JSON v2 missing required field` | No default retries on bad data | Reject; investigate deployment |
| `200 new enum unknown to client` | Never map blindly to another enum | Use `UNKNOWN` only when business-safe |
| `429/503/504` | Bounded retries within deadline/`Retry-After` | Keep same version, identity, and request body |
| Network reset after GET | Retry if idempotent within budget | Keep operation's version |
| Lost response after order POST | Operation outcome may be `UNKNOWN` | Use idempotency/lookup; never blindly POST v1/v2 |
| `401/403` after migration | Check token audience/scope; no retry storm | Never downgrade auth policy |
| `412` after `If-Match` | Resolve version conflict | Never drop preconditions to "push it through" |

### When fallback is genuinely permitted

If a read-only viewer accepts both v1 and v2, define:

```text
Operation getPublicCatalog:
  preferred: v2
  fallback: v1 ONLY if provider returns 406 version unsupported
  authentication scope: same approved public catalog
  data mapping: v1 and v2 -> CatalogPublicView
  required fields: id, name, displayPriceCurrency
  unsupported fields: never fabricate availability/status
  retry/fallback budget: one fallback max within original deadline
  response metadata: actualSourceVersion = "v1"
  cache key: includes actual version and representation type
```

Still, never fall back when v2 fails with 401/403, invalid TLS certificates, wrong-account responses, corrupted schemas, or unlisted errors. **Fallbacks need explicit contracts and independent tests**, not catch-all `onErrorResume(e -> callV1())`.

### Error classes to distinguish in code

Standardize an error taxonomy:

```text
UPSTREAM_MEDIA_TYPE_MISMATCH      (non-retryable)
UPSTREAM_UNSUPPORTED_API_VERSION  (non-retryable until config/capability changes)
UPSTREAM_SCHEMA_MISMATCH          (non-retryable)
UPSTREAM_UNKNOWN_BUSINESS_ENUM    (business policy decision)
UPSTREAM_SEMANTIC_INVARIANT_FAIL  (non-retryable/security or data)
UPSTREAM_AUTHENTICATION_FAILED    (credential flow separate)
UPSTREAM_AUTHORIZATION_DENIED     (fail closed)
UPSTREAM_RATE_LIMITED            (bounded retry)
UPSTREAM_TEMPORARY_UNAVAILABLE   (bounded retry)
UPSTREAM_NETWORK_UNKNOWN_OUTCOME (idempotency/reconciliation)
```

Never catch `JsonProcessingException` and return a default DTO with `amountMinor=0`, `status=PAID`, or `items=[]`. Parse failures must represent **absence of trustworthy data**.

### Caching and version pinning across retries

- `ETag`/`Last-Modified` are **validators of a selected representation**, not replacements for request API versions.
- When a provider sends `Vary: Accept`, caches must honor it; application-private caches should also key by actual version and account.
- A cached v1 body must never satisfy a v2 request merely because the URI or opaque ETag matches.
- Changing `Accept`/version mid-operation during retries can produce **cross-version mixed pages**; never mark a collection `COMPLETE` unless all pages share the same schema, version, and snapshot policy.
- When versioning by path, never rewrite the path during retries; when versioning by media type, keep the approved `Accept` header intact.

## 16. Automated Contract Testing: Go Beyond HTTP 200

Compatibility testing spans multiple layers:

1. **Schema diff/static checks:** compare before/after OpenAPI specs, catching breaking candidates in request/response fields, enums, statuses, media types, and constraints.
2. **Provider contract tests:** verify the real server emits expected statuses, `Content-Type`, data constraints, version selection, and error shapes.
3. **Consumer-driven contract tests:** encode the requests/expectations consumers truly depend on; catch breaks even when OpenAPI diffs look "additive".
4. **HTTP integration tests:** use MockWebServer or local test servers to verify wire headers, redirects, errors, and malformed JSON.
5. **Domain equivalence tests:** two versions with differing shapes must map to identical domain results when declared equivalent.
6. **Negative/fault tests:** missing fields, `null`, unknown enums, wrong media types, oversized bodies, timeouts, 406/415, mixed page versions.
7. **Canary/synthetic tests:** verify provider regions, CDNs, auth scopes, and non-mocked behavior.

### JUnit Jupiter + MockWebServer: verifying `Accept` and `Content-Type`

This continues using `SpringOrderV2Client`, `OrderV2`, and `ObjectMapper` from above. HTTP localhost is used **only** inside tests; production clients and egress policies must enforce HTTPS to approved origins.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class MediaVersionContractTest {

    private SpringOrderV2Client clientFor(MockWebServer server) {
        ObjectMapper mapper = new ObjectMapper()
                .disable(DeserializationFeature
                        .FAIL_ON_UNKNOWN_PROPERTIES);
        RestClient rest = RestClient.builder()
                .baseUrl(server.url("/").toString())
                .build();
        return new SpringOrderV2Client(rest, mapper);
    }

    @Test
    void acceptsApprovedV2AndIgnoresSafeAdditionalField()
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type",
                            "application/vnd.partner.order+json;version=2")
                    .setBody("""
                            {
                              "orderId":"ORD-42",
                              "paymentStatus":"PAID",
                              "amountMinor":129000,
                              "currency":"VND",
                              "newOptionalDescription":"sale"
                            }
                            """));
            server.start();

            OrderV2 result = clientFor(server).getOrder("ORD-42");
            assertEquals("ORD-42", result.orderId());
            assertEquals(OrderPaymentStatus.PAID, result.paymentStatus());
            assertEquals(129000L, result.amountMinor().longValue());

            var request = server.takeRequest();
            assertEquals(
                    "application/vnd.partner.order+json;version=2",
                    request.getHeader("Accept"));
        }
    }

    @Test
    void rejectsContentTypeFromOldVersionDespiteHttp200()
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type",
                            "application/vnd.partner.order+json;version=1")
                    .setBody("""
                            {"orderId":"ORD-42","paymentStatus":"PAID",
                             "amountMinor":129000,"currency":"VND"}
                            """));
            server.start();

            assertThrows(RuntimeException.class,
                    () -> clientFor(server).getOrder("ORD-42"));
        }
    }

    @Test
    void rejectsMissingMandatoryAmountInsteadOfDefaultingToZero()
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type",
                            "application/vnd.partner.order+json;version=2")
                    .setBody("""
                            {"orderId":"ORD-42","paymentStatus":"PAID",
                             "currency":"VND"}
                            """));
            server.start();

            assertThrows(RuntimeException.class,
                    () -> clientFor(server).getOrder("ORD-42"));
        }
    }
}
```

Here, tests expect contract failures to be converted into unchecked exceptions by the Spring adapter; once your project defines dedicated `ContractMismatchException` types, assert **the exact type and error code** instead of `RuntimeException.class`. The goal is proving 200 with the wrong version or missing amount never returns a valid `OrderV2`.

This suite does not yet cover quoted or reordered media-type parameters; add cases matching **negotiation rules supported by the provider**. Never hardcode "only one canonical spelling" if the contract accepts quoted values, charsets, and equivalent parameters.

### Testing unknown enums in responses

```java
@Test
void doesNotMisclassifyUnknownPaymentStatus()
        throws Exception {
    try (MockWebServer server = new MockWebServer()) {
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type",
                        "application/vnd.partner.order+json;version=2")
                .setBody("""
                        {"orderId":"ORD-42",
                         "paymentStatus":"CHARGEBACK_PENDING",
                         "amountMinor":129000,"currency":"VND"}
                        """));
        server.start();

        // Financial domain uses closed enums: never accept
        // UNKNOWN and treat it as PAID or UNPAID.
        assertThrows(RuntimeException.class,
                () -> clientFor(server).getOrder("ORD-42"));
    }
}
```

This is a **test method added to `MediaVersionContractTest`**, not a standalone file; it reuses `clientFor`. If a system adopts open enums, tests must assert mapping to `UNKNOWN` followed by **failing closed on risky business decisions**.

### Recommended contract test matrix

| Upstream variant | What the client must prove |
| --- | --- |
| Standard v2, all required fields | Parse + business validation PASS |
| v2 adds semantics-neutral optional field | Tolerant reader PASSES (if policy allows) |
| v2 omits `amountMinor` | Rejects; never defaults to 0 |
| v2 `amountMinor=null` | Rejects if required non-null |
| v2 `amountMinor="129000"` | Rejection/coercion policy verified |
| v2 `amountMinor=1.5` | Rejects if integer minor units |
| v2 `amountMinor` overflows `long` | Rejects overflow |
| v2 unsupported currency | Rejects or emits typed unsupported-currency error |
| v2 unknown `paymentStatus` | Rejects or explicit `UNKNOWN`; never maps arbitrarily |
| v2 date missing time zone/offset | Rejects if contract requires offset |
| v2 `Content-Type` with version 1 | Rejects despite HTTP 200 |
| v2 missing or duplicate `Content-Type` | Rejects per strict provider policy |
| v2 `application/problem+json` on 406/415 | Bounded error parse into separate type |
| HTML response with HTTP 200 | Rejects; never parses as JSON |
| Request with proper v2 `Accept` | Server selects v2 and returns matching `Vary` |
| Wrong request `Content-Type` on POST | 415 classified properly; no auto-retry |
| Client sends unsupported version | 406 or provider-defined typed error |
| `Vary: Accept` caching v1 and v2 | Never cross-serves representations |
| Batch pages mixing v1/v2 | Rejects; never marks `COMPLETE` |
| New required v2 request field | Existing v1 calls still work during support window |
| Timeout after POST with idempotency key | Outcome reconciled; never blindly posts both versions |
| Different v2 credential scope/audience | 401/403 never downgrades |
| Mixed server regions, one not yet on v2 | Canary catches negotiation mismatch |
| `429`/503 on same version | Bounded retries preserving identity + budget |

### Test migration semantics, not only DTOs

For money and timestamps, use **golden test fixtures**:

```text
v1 response: amountCents = 12345, currency = USD
v2 response: amountMinor = 12345, currency = USD
Expected normalized domain value: USD 123.45

v1 response: createdAt = "2026-12-11T09:00:00Z"
v2 response: createdAt = "2026-12-11T16:00:00+07:00"
Expected normalized Instant: same instant
```

For VND, `amountMinor` must follow ISO 4217 exponents or the explicit contract; never assume every currency has two decimal places. For timestamps, two strings can denote the same instant despite differing offset representations; parsers must preserve temporal meaning.

**Schema diffs do not replace domain tests**: two versions can both pass JSON Schema while business mappings for reporting or fulfillment diverge.

### Fault injection and resource safety

When a 200 body exceeds limits, contains a gzip bomb, carries malformed JSON, or hits a socket reset:
- Never cache invalid DTOs or tag the response as v2.
- Close/cancel the HTTP body and release Netty pooled buffers and connection slots.
- Never retry schema or negotiation errors like timeouts.
- After an error, run a valid request through the same client to confirm transport recovery.
- Upon receiving unexpected `206` for a non-Range GET or contradictory headers, handle as a protocol error per policy.


## 17. Practical Scenario: Order API Migrates v1 to v2 Across Multiple Regions

A `Checkout Gateway` has called Order API for years. The provider prepares to replace `amountCents` with `amountMinor`, expand the payment enum, and introduce representation version 2.

```text
v1:
  GET https://orders.partner.example/v1/orders/{orderId}
  Accept: application/json
  {"orderId":"ORD-42","amountCents":12345,"currency":"USD",
   "paymentStatus":"PAID","createdAt":"2026-12-11T09:00:00Z"}

v2:
  GET https://orders.partner.example/v2/orders/{orderId}
  Accept: application/vnd.partner.order+json;version=2
  {"orderId":"ORD-42","amountMinor":12345,"currency":"USD",
   "paymentStatus":"SETTLED",
   "createdAt":"2026-12-11T16:00:00+07:00",
   "discountMinor":null}
```

The provider team says the change "only standardizes field names". Yet during canary rollout, issues appear:

- Region A returns v2 with matching `Content-Type` and payload.
- Region B still runs the v1 serializer while a proxy attaches `Content-Type: application/vnd.partner.order+json;version=2`.
- A CDN omits `Accept` from its selection/cache key on a shared version-negotiated endpoint.
- Legacy batch jobs still hit `/v1`, while the public gateway moved to v2.
- Revenue reporting counts only `paymentStatus == PAID`, causing v2 revenue reports to drop toward 0 when the provider emits `SETTLED`.
- Someone proposes "fixing" it by setting `FAIL_ON_UNKNOWN_PROPERTIES=false` and `READ_UNKNOWN_ENUM_VALUES_AS_NULL=true` on all object mappers.

### 17.1. Contract-layered diagnosis

| Symptom | Failing layer | Safe decision |
| --- | --- | --- |
| `Content-Type v2` with `amountCents` body | Media metadata vs. schema mismatch | Reject; fix region/proxy |
| v2 emits unknown `SETTLED` enum | Business semantics | Never guess PAID/UNPAID; align state machine |
| v2 `Accept` yet CDN serves v1 | HTTP negotiation / cache `Vary` | Partition variants, invalidate cache, test CDN |
| v1 batch jobs still active | Consumer inventory | Do not drop v1 yet; migrate batch separately |
| Revenue report drops | Domain normalization | Run golden equivalence; clarify what `SETTLED` means |
| `amountMinor` absent | Required schema | Reject; never default to 0 |
| POST v2 times out | Unknown operation outcome | Idempotency/reconciliation; never blindly re-POST v1 |
| 406 in one region | Inconsistent rollout/capability | Fail closed or roll back canary; no random fallback |

### 17.2. Decouple wire DTOs from domain models

Never let provider-versioned DTOs enter payment business logic directly:

```java
import java.time.Instant;

record Money(String currency, long minorUnits) {}

enum SettlementClass {
    NOT_SETTLED, SETTLED, UNKNOWN
}

record DomainOrder(
        String orderId,
        Money total,
        SettlementClass settlement,
        Instant createdAt,
        String sourceApiVersion) {}
```

Diagram:

```text
OrderV1 wire DTO ----> validate v1 ----> normalize
                                               |
                                               v
                                         DomainOrder
                                               ^
                                               |
OrderV2 wire DTO ----> validate v2 ----> normalize
                                               |
                                               v
                               Approved business decisions
```

The provider must confirm whether **v1 `PAID` is equivalent to v2 `SETTLED`** for that specific settlement use case. `SETTLED` may denote a different clearing point than `PAID`; two names do not automatically share business semantics.

### 17.3. Verified remediation plan

1. Confirm the source of truth for versioning (path, `Accept` media parameter) and error responses.
2. Keep `OrderV1` separate; add `OrderV2` with required/null/enum/amount/time-zone validation.
3. Define business-owner-approved domain mappings for both versions, including `UNKNOWN` where valid.
4. Test negotiation across **all regions and CDNs**, not only localhost.
5. Reject HTTP 200 responses combining v2 metadata with v1 schemas; never let v1 decoders silently fall back.
6. Run read-only GET v2 canaries and compare normalized outputs with v1 for identical order IDs/snapshots.
7. Test `Vary: Accept` caching and authorization scopes; never mix data across principals.
8. Migrate public APIs, background workers, nightly jobs, and long-lived clients independently.
9. Never mirror side-effecting POSTs across v1 and v2; use sandboxes/dry-runs or contracted idempotency.
10. Retire v1 only after the support/rollback window closes and all relevant consumers have migrated.

**Key takeaway:** the same additive change can be compatible for a client displaying only IDs yet breaking for a settlement client using closed enums, strict precision, and business state machines. Compatibility is a relation between a provider contract **and actual consumers**, never a generic v2 badge.

## 18. Questions, Checklist, and References

### 18.1. Self-check questions

1. Which layers exist in an API contract beyond JSON schema?
2. Are `/v2/orders` and a media type with `version=2` automatically interchangeable?
3. How do `Accept` and `Content-Type` differ across GET and POST requests?
4. Why does `Accept-Encoding: gzip` not determine API schema version?
5. How do HTTP 406 and 415 differ?
6. When HTTP 200 returns HTML while the client requested JSON v2, should the client attempt parsing it?
7. Does the `+json` suffix prove a payload matches `OrderV2`?
8. Is adding an optional response field always compatible?
9. Why can adding enum `CHARGEBACK_PENDING` break a payment client?
10. When a parser maps a new enum to `UNKNOWN`, may it treat it as `PAID`?
11. Do omitted fields, explicit null, zero, and false always carry identical semantics?
12. How does JSON Merge Patch normally interpret `null`?
13. Why can primitive `long amountMinor` mask a missing field?
14. When renaming `amountCents` to `amountMinor`, what must be checked to ensure equivalence?
15. Is reordering object properties usually breaking? When is array order breaking?
16. In JSON Schema, does `required` mean a field cannot be `null`?
17. Do OpenAPI 3.0 and 3.1 use identical nullable syntax?
18. Does `FAIL_ON_UNKNOWN_PROPERTIES=false` automatically disable dangerous type coercions?
19. Should you send `Accept: */*` merely to silence 406 errors?
20. When retrying a paged GET after 503, should you switch version or filter?
21. If a POST creating an order loses its response on v2 timeout, may you resend on v1?
22. Is an `ETag` an API version? Which version/identity dimensions belong in cache keys?
23. Why is shadow GET usually safer than mirror POST when testing migrations?
24. When Region A runs v2 while Region B does not, can the rollout be considered complete?
25. Does an OpenAPI diff passing prove business clients still interpret money and statuses right?
26. If a decoder skips unknown fields and a gateway forwards raw JSON, what is the risk?
27. Should `Deprecation`/`Sunset` headers trigger automatic upgrades or downgrades?
28. Is a 200 body missing required fields an error to retry 10 times?
29. Why must domain invariants be validated after JSON deserialization?
30. Do request compatibility and response compatibility follow the same direction?

**Suggested answers:** (1) HTTP transport, negotiation, schema, business semantics. (2) No; depends on provider contract. (3) `Accept` selects response; `Content-Type` describes request or response body. (4) It is content coding. (5) 406 is response negotiation; 415 is request content media/coding. (6) No, reject. (7) No, it indicates JSON syntax only. (8) No; strict consumers, semantics, or security may break. (9) Exhaustive enums/switches do not recognize the value. (10) No. (11) No. (12) Usually removes the member per RFC 7396. (13) It can default to 0. (14) Currency minor units, mappings, and golden tests. (15) Object order usually not; array order can carry business meaning. (16) No, presence and nullability are distinct. (17) No; 3.0 uses `nullable`, 3.1 uses JSON Schema type unions. (18) No. (19) No, risks silent downgrades. (20) No, keep the same logical operation. (21) No, use idempotency/reconciliation. (22) No; URI, Accept/Vary, identity, representation. (23) POST has side effects. (24) Not yet. (25) No, consumer/domain tests are required. (26) Leaking new sensitive fields/PII. (27) No, follow a migration plan. (28) No, it is a contract violation. (29) Valid JSON syntax does not prove valid business semantics. (30) No, producer/consumer directions are asymmetric.

### 18.2. Implementation checklist

- [ ] Specify whether version is chosen by URI, media type parameter, query, or header; avoid conflicting mixes.
- [ ] Pin approved API versions; never rely casually on latest/default.
- [ ] Distinguish request `Accept`, request/response `Content-Type`, and `Accept-Encoding`.
- [ ] Send fallback media types only when verified decoders and business mappings exist.
- [ ] Verify response status, media type, version parameter, and content coding before parsing.
- [ ] Classify 406/415/412/422/401/403/429/5xx by semantics; never retry schema mismatches.
- [ ] Maintain compatibility tables for both requests and responses, covering fields, types, enums, and semantics.
- [ ] Distinguish missing/null/zero/empty array; never substitute default values for unknown business data.
- [ ] Validate JSON numeric precision, currency minor units, time zones, IDs, and pagination semantics.
- [ ] Choose open vs. closed enums by risk; never turn unknown enums into success states.
- [ ] Configure and test JSON Schema validators and Jackson coercions against exact library versions.
- [ ] Separate wire DTOs from domain DTOs; prevent leaking unknown upstream fields to callers.
- [ ] Bound decoded body bytes, JSON nesting, CPU, read times, and overall timeouts.
- [ ] Reuse HTTP clients/pools while enforcing TLS/redirects/SSRF/authorization per partner.
- [ ] Partition cache keys by URI, `Accept`/`Vary`, API version, identity, and authorization context.
- [ ] Keep version, filters, and snapshots consistent across retries and pagination.
- [ ] Never fall back automatically to v1 on 406, and never retry POST across versions when outcome is unknown.
- [ ] Roll out expand–migrate–contract; inventory all regions, batch jobs, and long-lived clients.
- [ ] Track migration warnings and `Deprecation`/`Sunset` timelines without auto-switching from headers.
- [ ] Run OpenAPI schema diffs, provider tests, consumer-driven contracts, and golden domain equivalence checks.
- [ ] Test wrong media types, unknown enums, missing/null, type coercions, invalid dates, 406/415, and region drift.
- [ ] Monitor negotiated versions, error classes, parse failures, latency, data discrepancies, and CDN caching.
- [ ] Retire v1 only after the support window and with verified consumer migration/safe rollback.

### 18.3. References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — HTTP content negotiation, `Accept`, `Content-Type`, 406/415, and method/status semantics.
- [RFC 6838 — Media Type Specifications and Registration Procedures](https://www.rfc-editor.org/rfc/rfc6838) — media types, parameters, and vendor subtypes.
- [RFC 6839 — Media Type Structured Syntax Suffixes](https://www.rfc-editor.org/rfc/rfc6839) — `+json` and structured suffixes.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — typed errors with `application/problem+json`.
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396) — semantics of null/omitted members in merge patches.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902) — patch operations with op/path.
- [RFC 3339 — Internet Timestamps](https://www.rfc-editor.org/rfc/rfc3339) — dates, times, and offsets.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — `Vary`, validators, and cached representations.
- [RFC 8594 — Sunset HTTP Header Field](https://www.rfc-editor.org/rfc/rfc8594) — when an API may stop operating.
- [RFC 9745 — The Deprecation HTTP Response Header Field](https://www.rfc-editor.org/rfc/rfc9745) — deprecation signaling for resources/APIs.
- [OpenAPI Specification 3.1.0](https://spec.openapis.org/oas/v3.1.0.html) — schemas, request/response media types, and API operations.
- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12) — `required`/`type`/`enum`/`additionalProperties` semantics.
- [Oracle Java — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — JDK HTTP requests, TLS, and connection management.
- [Oracle Java — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — reading response bodies with streaming.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient and HTTP message converters.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — `ClientResponse` handling and codecs.
- [Spring Framework — Data Buffers and Codecs](https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html) — size caps, pooled buffers, and release.
- [Jackson Databind — Deserialization Features](https://github.com/FasterXML/jackson-databind/wiki/Deserialization-Features) — unknown properties and enum mapping.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/#mockwebserver) — testing HTTP negotiation, bodies, and fault injection.
