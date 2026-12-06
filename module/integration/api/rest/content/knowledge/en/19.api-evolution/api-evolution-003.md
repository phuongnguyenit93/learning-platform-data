# Renaming Fields, Changing Types, Tightening Validation, and Removing Fields

> **Chapter:** API Evolution  
> **Module:** `INTEGRATION_API_REST` — REST API design grounded in resources, URIs, HTTP methods, and status codes; practicing data contracts, OpenAPI, authentication, authorization, error handling, and testing with Java/Spring or equivalent technologies.

A production API will change: `customerName` is renamed to `buyerName`, monetary values require higher precision, `quantity` limits must tighten from 100 down to 20, and a field carrying personal data must be retired. Changes that look like a few lines in a DTO can cause old mobile clients to lose data, SDKs to fail JSON parsing, or previously valid requests to suddenly receive `422`.

**API evolution** is changing a contract between parties that release at different times. The goal is not "never make a breaking change," but rather **accurately classifying impact, transitioning in a controlled manner, and having evidence that every critical client is ready**. This lesson examines four operations in depth: renaming, changing types, tightening validation, and removing fields; focusing on HTTP/JSON, OpenAPI 3.1, Java/Spring, security, and testing.

## Learning Objectives

After this lesson, you will be able to:

1. Analyze compatibility across **request and response directions**, understanding why "adding a field is safe" does not always hold.
2. Plan **expand → migrate → contract** when renaming a field actively used by multiple clients.
3. Identify risks when changing JSON types, numeric ranges, currency units, and nullability; choose versioning when required.
4. Assess the impact of tightening `required`, `min/max`, `enum`, patterns, or unknown-field policies.
5. Remove fields via deprecation, telemetry, replacement, communication, and compatibility testing; handle urgent security exceptions.
6. Implement DTOs/validation with Spring Boot and model transition phases in OpenAPI 3.1.
7. Write contract tests, consumer tests, migration checklists, and rollback plans for each change type.

## 1. Two Contract Directions: Request and Response

In the **request direction**, the server reads payloads sent by clients. In the **response direction**, clients read representations returned by the server. Compatibility must be checked in **both**:

| Change | Old request to new server | Old client reading new response |
| --- | --- | --- |
| Add optional input field | Usually fine if server still accepts old payload. | No direct impact. |
| Add output field | No direct impact. | Can break if client rejects unknown properties. |
| Rename `customerName` → `buyerName` | Breaks if old name stops being accepted. | Breaks if old name stops being emitted. |
| Change JSON number → string | Breaks if only new type is accepted. | Breaks when old DTO expects number. |
| Lower maximum from 100 to 20 | Requests 21–100 rejected despite previously being valid. | Does not necessarily break structure, but changes behavior. |
| Remove output field | No impact on input. | Can cause nulls/crashes or wrong business logic. |
| Remove input field | Old client sending the field may be rejected. | No direct impact. |

Evaluate across three layers: **wire compatibility** (URI, HTTP status, media type, JSON shape), **semantic compatibility** (meaning, units, validation), and **operational compatibility** (asynchronous deployments, old SDKs, offline mobile apps, caches/proxies). JSON Schema diffs detect many changes, yet **do not know which fields consumers actually rely on**.

## 2. Practical Scenario: Orders API

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":42,"customerName":"Lan","totalMinor":259000,"quantity":5,"status":"PAID"}
```

The team wants to rename `customerName` → `buyerName`; add a money representation safe for large numbers; tighten `quantity` from 1–100 to 1–20; and eventually remove the old field. Furthermore, the buyer's name must only be returned to callers with sufficient permissions.

**Do not ship all changes in a single step.** For each change, know which clients are impacted, the transition path, adoption signals, error contract, and rollback. Keep emergency security cases separate: never continue leaking PII to unauthorized callers in the name of "backward compatibility."

## 3. Renaming a Field: Do Not Replace Immediately

An approach that causes a breaking change:

```json
{"buyerName":"Lan"}
```

If an old client only reads `customerName`, it may receive null, crash, or display blank text. If the new server stops accepting `customerName` in requests, un-updated mobile versions will be rejected.

### 3.1 Expand → Migrate → Contract

```mermaid
flowchart LR
    A["Phase 1<br/>Old-only"] --> B["Expand<br/>Accept old/new;<br/>return old/new when safe"]
    B --> C["Migrate<br/>Clients prefer new;<br/>measure old usage"]
    C --> D{"Ready to<br/>retire old?"}
    D -- "No" --> C
    D -- "Yes" --> E["Contract<br/>Remove old after notice,<br/>testing, and version policy"]
```

| Phase | Server accepts request | Server returns response | Client |
| --- | --- | --- | --- |
| Before change | `customerName` | `customerName` | Knows only old name. |
| **Expand** | `customerName` **or** `buyerName`. | Both fields with identical value **if dual-write response is permitted**. | Old clients keep working; new clients start reading `buyerName`. |
| **Migrate** | Continues accepting both names; logs telemetry on old name. | Preserves old client compatibility, or selects representation by published version. | Updates SDK/app, releases, verifies adoption. |
| **Contract** | Only `buyerName` under new version. | Drops `customerName` per schedule/policy. | Clients migrated and tested successfully. |

Transition response example:

```json
{
  "id": 42,
  "customerName": "Lan",
  "buyerName": "Lan",
  "status": "PAID"
}
```

**Both fields must be sourced from one authoritative data source**, never allowing one field to be updated while the other goes stale. In systems with strict clients rejecting unknown fields, even **adding** `buyerName` can break compatibility. In that case, choose a **versioned representation** or media type negotiation instead of assuming dual-write is safe.

### 3.2 What If a Client Sends Both Names?

Transition request:

```json
{"customerName":"Lan","buyerName":"Mai"}
```

Never silently pick whichever field appears last, because JSON property order must not dictate business outcomes. Define one explicit policy:

- Allow sending **only one of the two names**; sending both returns `400 Bad Request` with `AMBIGUOUS_FIELD_ALIAS`.
- Or allow both **only if values match after normalization**; reject mismatches. Specify which normalization applies (trim/case/Unicode) to avoid misinterpreting personal names.

For the illustrative API, we choose the first policy: **exactly one**. It is simple to describe with JSON Schema `oneOf`, easy to test, and avoids ambiguity. If both are absent, the request lacks input and must return a validation error per contract.

### 3.3 Error Codes and Telemetry

When payloads are malformed, use `400` for structural ambiguity or `422` for content validation consistently; do not use `409` merely because two JSON field names conflict—`409` is typically reserved for conflicts with **resource state**.

Track `old_name_requests_total` by route/client version (never put personal names into metric labels). To know which clients still **read** the old field from responses, server telemetry alone is insufficient: combine consumer contract tests, SDK/app version inventories, and coordination with client owners.

## 4. Changing Field Type: Riskier Than Renaming

JSON distinguishes **number** and **string**. Changing:

```json
{"totalMinor":259000}
```

to:

```json
{"totalMinor":"259000"}
```

is a wire-type change even though the numerical meaning stays identical. A Java SDK generated from OpenAPI may use `Integer`/`Long`, a TypeScript client may expect `number`, and database mappings might reject `string`.

### 4.1 Type Changes Requiring Individual Evaluation

| Change | Risk |
| --- | --- |
| `integer → string` | Breaks JSON type; clients fail to parse or compute wrongly. |
| `integer → number` with decimals | Old clients truncate fractional parts when casting to integer, or validation blocks it. |
| `int32 → int64` in OpenAPI | Still a JSON number, yet new values can overflow client numeric types; **do not assume safe**. |
| `number` to decimal string money | Increases precision, but changes contract and arithmetic logic. |
| `string → enum` or narrowing enum | Old values may become invalid; generated enum SDKs can break. |
| `string → object` | Major structural change; old clients need migration. |
| Nullable `string` → non-nullable | Old clients sending/receiving null may become incompatible. |

**Large integers:** JSON numbers do not inherently carry `int32/int64` bounds. Many JavaScript runtimes represent numbers as IEEE-754 binary64; integers exceeding **2^53 − 1** lose guaranteed precision. If large values are required, choose clear formats and units, test cross-language behavior, and do not simply swap Java `int` for `long` and declare compatibility.

### 4.2 Add a New Field with Clearer Semantics

A safer path for the money example:

```json
{
  "totalMinor": 259000,
  "totalMinorText": "259000",
  "currency": "VND"
}
```

- `totalMinor` preserves the old contract **only within the safe representation range of old clients**.
- `totalMinorText` is documented as an integer string in minor units; new clients parse it using an appropriate big-integer type.
- `currency` explicitly names currency and unit, avoiding implicit meaning shifts.
- When new data **cannot** be accurately expressed via the old field, never emit truncated, rounded, or overflowed values. A **versioned endpoint/representation** may be needed rather than forcing dual-fields for every case.

Monetary examples must also account for **minor units and rounding**, never assuming `259000` means the same thing across all currencies. If choosing decimal strings like `"2590.00"`, define scale, negative signs, rounding rules, and locale independence from display commas.

### 4.3 Should `oneOf` Number or String Be Used on the Same Field?

```yaml
totalMinor:
  oneOf:
    - type: integer
    - type: string
      pattern: '^[0-9]+$'
```

A contract accepting **both numbers and strings** can be helpful for transitional requests, but complicates SDKs, requires normalization rules, and can mask client bugs. For **responses**, the server must choose one consistent type per representation or version; alternating unpredictably between number and string breaks old clients. Prefer a **new field**, explicit versioning, or clearly negotiated schema contracts.

## 5. Tightening Validation: A Behavioral Change That Can Break

Suppose previously:

```yaml
quantity:
  type: integer
  minimum: 1
  maximum: 100
```

After the change:

```yaml
quantity:
  type: integer
  minimum: 1
  maximum: 20
```

The request `{"quantity":50}`, previously valid, is now rejected. Tightening bounds may be necessary for business safety, yet it remains a **breaking change for clients sending 21–100**.

### Common Forms of Tightening

| Change | Affected party | How to verify |
| --- | --- | --- |
| Optional → required in request. | Old clients omitting the field. | Search real payloads missing the field; test old SDKs. |
| Min raised / max lowered. | Clients sending previously valid values. | Analyze input distributions, especially p99/extremes. |
| Stricter pattern. | Names, phone numbers, SKUs with legacy formats. | Compare against valid datasets from prior versions. |
| Enum drops a value. | Requests or responses in legacy states. | Consumer tests and historical persisted records. |
| `null` disallowed. | Old clients sending null to clear/indicate unknown. | Test absent vs. null; especially JSON Merge Patch. |
| `additionalProperties: true → false`. | Clients sending extensions or unknown fields. | Inspect live payloads; define allowlists and exceptions. |
| Error case switches from `400` to `422`. | Clients branching on status/code. | Test the error contract, not only the happy path. |

Do not update OpenAPI `maximum: 20` and forget Bean Validation `@Max(100)`. Conversely, do not change `@Max(20)` without updating the SDK/spec: **runtime and contract must stay synchronized**.

### Validation Tightening Roadmap

1. **Measure first:** count requests using values soon to be forbidden; avoid logging raw payloads containing PII.
2. **Announce early:** update docs and client-side validation, add UX warnings where suitable.
3. **Migrate clients:** update UIs/SDKs and test against real data.
4. **Activate server policy:** roll out by version or monitored phases; critical security issues require immediate tightening with notice.
5. **Monitor errors:** track `VALIDATION_FAILED` by constraint, `4xx` rates, and business goals.
6. **Rollback or remediate:** keep ability to restore the previous policy (if safe), fix backlogged data, and preserve correctness.

**Relaxing validation** on requests is generally easier to keep compatible than tightening, but can introduce new values into responses that old clients fail to understand. For instance, if the server accepts a new status `PENDING_REVIEW` and starts returning it to mobile SDKs with closed enums, that remains a breaking risk.

## 6. Removing Fields: Deprecation Is Not Immediate Deletion

Once `buyerName` exists, the team wants to stop emitting `customerName`. Marking `deprecated: true` in OpenAPI **is only a documentation signal**; it does not automatically update client code or make the server reject the old field.

Example:

```yaml
CustomerOrder:
  type: object
  properties:
    customerName:
      type: string
      deprecated: true
      description: Use buyerName instead; removal follows published policy.
    buyerName:
      type: string
```

### Conditions to Meet Before Removal

- A **replacement field** exists, or a clear explanation of why the data is no longer provided.
- Published **support window, end-of-support date**, or new version, complete with contact channels and migration guides.
- Inventory of key consumers: web, legacy mobile, partners, batch jobs, offline apps, and released SDKs.
- Consumer contract tests or equivalent evidence showing clients no longer depend on the field.
- Checked code generators, database/analytics mappings, caches, webhook payloads, and related event schemas.
- Practical rollback/hotfix plan in case an unknown dependency surfaces after removal.
- Defined retention/logging rules: dropping a field from JSON does not mean deleting it from databases, logs, or archives.

### Security May Force Rapid Removal

If `customerName` or a new field contains personal data that a client is not authorized to receive, **do not prolong exposure merely for compatibility**. When security or legal mandates apply, prioritize removing unauthorized data from responses, update the threat model, and notify consumers of the breaking change through incident procedures.

A **sensitive** field differs from a **deprecated** field: even while still supported on an old version, access permissions must be enforced on every request. Do not apply broad dual-write responses across all clients when a field is meant only for specific roles.

## 7. When Is a New API Version Needed?

Expand/dual-field works **only when** clients are verified to accept the new representation. Split into a new version when a field's type or semantics change, strict parsers reject new fields, unit conversions are needed, or old and new business rules must coexist concurrently.

| Approach | Example | Trade-offs |
| --- | --- | --- |
| URL version | `/api/v1/orders` and `/api/v2/orders` | Clear separation, increases routes and maintenance cost. |
| Content negotiation | `Accept: application/vnd.example.order.v2+json` | Preserves URI; requires `Vary: Accept`, ETag, and proper caching. |
| Same endpoint during transition | Accepts old/new, conditional dual response. | Fewer URLs, higher complexity and risk to strict clients. |

No single HTTP rule mandates one versioning style. Define **until what date v1 is supported**, how clients select versions, whether identical requests yield consistent representations, and verify authorization across all versions. For private data, caches must never serve another user's or version's response.

## 8. OpenAPI 3.1: Describing a Rename Transition

Example endpoint `PUT /api/orders/{orderId}/buyer` replaces the buyer's name. During expand, the server accepts **exactly one** of the two properties. The transition response returns both names when the caller is authorized to view them.

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.4.0
servers:
  - url: https://api.example.test/api
security:
  - bearerAuth: []
paths:
  /orders/{orderId}/buyer:
    put:
      operationId: replaceOrderBuyer
      parameters:
        - name: orderId
          in: path
          required: true
          schema: { type: integer, format: int64 }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/BuyerNameRequest'
      responses:
        '200':
          description: Current buyer representation
          content:
            application/json:
              schema: { $ref: '#/components/schemas/BuyerNameView' }
        '400': { description: Malformed or ambiguous buyer field }
        '401': { description: Authentication required }
        '403': { description: Forbidden }
        '404': { description: Order not found or not disclosed }
        '409': { description: Business state conflict }
        '415': { description: Unsupported request media type }
        '422': { description: Invalid value }
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    BuyerNameRequest:
      type: object
      additionalProperties: false
      properties:
        customerName:
          type: string
          minLength: 1
          maxLength: 200
          deprecated: true
        buyerName:
          type: string
          minLength: 1
          maxLength: 200
      oneOf:
        - required: [customerName]
        - required: [buyerName]
    BuyerNameView:
      type: object
      required: [customerName, buyerName]
      properties:
        customerName:
          type: string
          deprecated: true
        buyerName: { type: string }
```

Here, `oneOf` with two `required` branches makes requests sending **both** or **neither** invalid. If client/tool generators handle `oneOf` poorly, test toolchain compatibility or choose explicit versioned contracts; never skip server-side checks just because the schema describes the rule.

**Security note:** the response should return both names only to callers authorized to read them. `BuyerNameView` is a controlled projection, **not a directly serialized database entity**.

## 9. Java/Spring: Aliases and Ambiguity Checks

Jackson supports reading an old field name via `@JsonAlias`:

```java
import com.fasterxml.jackson.annotation.JsonAlias;
import jakarta.validation.constraints.NotBlank;

record BuyerRenameRequest(
    @JsonAlias("customerName") @NotBlank String buyerName
) {}
```

`@JsonAlias` applies to **deserialization**; it does not automatically emit both names in responses. If JSON sends both `customerName` and `buyerName`, property order can affect the final value. For a `oneOf` contract (exactly one name), check **key presence**, even when one key holds JSON `null`.

The following illustrative controller explicitly reads `JsonNode` to enforce that rule:

```java
import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.http.*;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

record BuyerNameView(String buyerName, String customerName) {}

interface BuyerService {
    // Check order permissions and state, writing within a transaction.
    String replaceAuthorized(long orderId, String username, String newName);
}

@RestController
@RequestMapping("/api/orders")
class BuyerController {
    private final BuyerService service;
    BuyerController(BuyerService service) { this.service = service; }

    @PutMapping(path="/{orderId}/buyer",
                consumes=MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<BuyerNameView> replace(
            @PathVariable long orderId,
            Authentication auth,
            @RequestBody JsonNode body) {
        if (body == null || !body.isObject()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        }
        boolean oldKey = body.has("customerName");
        boolean newKey = body.has("buyerName");
        if (oldKey == newKey || body.size() != 1) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Exactly one known field required");
        }
        JsonNode value = body.get(newKey ? "buyerName" : "customerName");
        if (!value.isTextual() || value.asText().isBlank()
                || value.asText().length() > 200) {
            throw new ResponseStatusException(
                HttpStatus.UNPROCESSABLE_ENTITY, "Invalid buyer name");
        }
        String stored = service.replaceAuthorized(
            orderId, auth.getName(), value.asText());
        return ResponseEntity.ok(new BuyerNameView(stored, stored));
    }
}
```

This is a Spring Boot 3 skeleton: it requires Spring Security configuration, non-null authentication, an error handler, and a service implementation. Checking `body.size()!=1` also rejects **unknown fields** per schema; to catch **duplicate JSON keys with the same name**, enable strict duplicate detection on the parser. The service must verify owner/tenant and never bind input directly onto a JPA entity.

Dual-response is used **only when** old consumers can read the new field. Production APIs can replace `JsonNode` with a DTO + custom validator/deserializer combined with `@Valid`, `@NotBlank`, and `@Size`; both old and new paths must enforce identical rules. Numeric type changes should use separate DTOs/versions mapping into internal `BigInteger`/`BigDecimal`, verifying overflow, units, and rounding.

## 10. Security and Correctness During Evolution

An extended backward-compatibility period can inadvertently widen the attack surface:

- **Mass assignment:** if clients are permitted to send new fields like `role`, `price`, or `ownerId`, do not copy JSON directly onto entities. Use DTO allowlists and per-action authorization.
- **Alias validation bypass:** old and new fields must undergo **identical validation, permissions, and auditing**—no lenient "legacy path."
- **Dual responses and PII:** emitting two names does not mean returning them to every role; expose fields strictly within authorized scopes.
- **Unknown fields:** `additionalProperties: false` tightens contracts but can break old clients; test and publish a clear enforcement date. Never silently ignore unknown fields carrying sensitive security meaning that clients assume were processed.
- **Statuses and error messages:** when tightening validation, keep `application/problem+json` formatting and stable `code`s; never echo buyer data, tokens, or raw requests in `detail`/logs.
- **Caching:** changing response fields may require ETag/cache invalidation; representations varying by media type or role require proper cache scoping and `Vary` headers.
- **Stored data:** old clients may submit legacy-typed records from offline queues. Migrations must account for parsing and backfilling old data, not just live web requests.

Renaming a field is **not** license to silently change values or units. A payload that is "still valid JSON" while miscalculating monetary totals is a worse contract bug than a clear parser error.

## 11. Compatibility Testing Against Real Clients

Test **schema diffs**, **HTTP runtime**, and **consumer contracts**:

| Test | Case | Expectation |
| --- | --- | --- |
| T01/T02 | PUT only `customerName` / only `buyerName`. | Same valid outcome, permissions, and validation. |
| T03 | Send both keys, including one `null` value. | `400`, no write; independent of JSON property order. |
| T04 | No key, blank/null, or unknown field. | 4xx per contract; zero side effects. |
| T05 | Old SDK reads dual response. | Does not crash on unknown `buyerName`; otherwise version is needed. |
| T06 | JSON number/string, 32/64-bit bounds, `2^53−1`. | No overflow, precision loss, or unit shift. |
| T07 | `quantity=20`, `quantity=21`. | Clear validation boundary; 4xx + stable `code`. |
| T08 | Old client misses newly-required field / receives new enum. | Works within support window or splits version. |
| T09 | Client still depends on field slated for removal. | Consumer contract test blocks premature removal. |
| T10 | Another user updates via old alias; sends `role:"ADMIN"`. | No privilege escalation/mass assignment, no PII leak. |
| T11 | v1/v2 clients and cache. | Representation/ETag matches version and permissions. |
| T12 | Offline mobile sends legacy payload. | Support policy enforced consistently. |

MockMvc test for the ambiguity branch:

```java
@Test
void rejectsOldAndNewNamesTogether() throws Exception {
    mvc.perform(put("/api/orders/42/buyer")
            .with(user("order-owner"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"customerName":"Lan","buyerName":"Mai"}
                """))
        .andExpect(status().isBadRequest());
    verifyNoInteractions(buyerService);
}
```

This test skeleton needs Spring Security Test, Mockito, and controller fixtures; it does not prove the database remains unchanged. Add **integration tests** with a DB, multiple principals, and old SDK versions. CI pipeline: **validate OpenAPI 3.1 → semantic diff on field/type/required/min/max → old/new consumer tests → HTTP tests → security & concurrency → canary telemetry**. Static diffs cannot prove a consumer stopped reading a field.

## 12. Rollout, Removal Gates, and Rollback

| Stage | Activities | Gate criteria to advance |
| --- | --- | --- |
| **Inventory** | List web, mobile/offline, partner, SDK, batch clients, and stored data using the old field. | Owner and risk level assigned per consumer. |
| **Expand** | Accept old/new; dual response if safe or versioned contract; identical authz/validation. | Both old and new contract tests PASS. |
| **Announce** | Update OpenAPI, deprecation notices, migration guide, and retirement schedule. | Consumers have sufficient lead time. |
| **Migrate** | Release updated clients, measure requests using old field, run SDK tests. | Key clients migrated; never infer client-side response field reads from server metrics alone. |
| **Gate + contract** | Hit adoption target over a representative window, API owner signs off, then remove. | Canaries, 4xx/business success, and support show no unexpected breakage. |
| **Clean up** | Remove old aliases/DTOs, data mappings, docs, and runbooks. | No unauthorized legacy write paths remain. |

Rollback must be designed **before dropping schemas/data**. Once a database drops a column or new data exceeds old type bounds, an app rollback cannot restore compatibility via a feature flag. Run database migrations in **expand then contract** order, maintain a sufficiently long compatibility window, and prioritize security/compliance when handling sensitive fields.

## 13. Exercise: Evolving a Shipping Profile API

`POST /api/shipments` and `GET /api/shipments/{id}` currently use:

```json
{
  "recipientPhone": "0900000000",
  "weight": 2500,
  "service": "STANDARD",
  "instructions": null
}
```

The team proposes:

- `recipientPhone` → `contactPhone`.
- `weight` integer grams → `weightGramsText` as an integer string to support large values and cross-language consistency.
- Maximum weight tightened from **30,000 grams** down to **20,000 grams** for new creations.
- Disallow `service=LEGACY` on new shipments, while historical shipments may still carry that value.
- Remove `recipientPhone` from responses after a migration period; phone data must only be returned to authorized callers.

### Tasks

1. Build a request/response compatibility table for all five changes.
2. Design at least two rollout phases; specify which fields use dual-read/dual-write and which require a versioned representation.
3. Write OpenAPI 3.1 for old/new request names using `oneOf` and deprecation flags; specify `weightGramsText`.
4. Write a Spring DTO or deserializer handling old/new names, blocking both together, and enforcing update permissions.
5. Define `400/422` statuses for validation, `401/403/404` for authorization, and `409` for business conflicts if applicable.
6. Write at least six tests covering: old name, new name, both fields, weights 20,000/20,001, a large number beyond JS safe integer, a strict client reading a response with new fields, and cross-user access.
7. Plan adoption tracking, offline mobile handling, and rollback if schemas already changed.

### Suggested Answers

- New names can use dual-read/dual-response **if** old clients tolerate unknown fields; otherwise, version separately.
- Changing integer grams to text changes the JSON type; use a new field instead of mutating the same field, and never emit precision-lost numbers in the old field for large values.
- Tightening the old request maximum is breaking for shipments weighing 20,001–30,000 grams, even with valid JSON.
- Disallowing an enum value on **new creation requests** does not justify deleting it from **historical data responses**; plan migration or consumer handling.
- Phone numbers are sensitive data: access control outweighs dual-write.
- Tests must prove zero unintended side effects on rejected requests and that old clients do not crash.

## 14. Pre-Contract-Change Checklist

- [ ] Analyzed **request consumers** and **response consumers** separately.
- [ ] Distinguished JSON type compatibility, unit/semantic compatibility, and business behavior.
- [ ] Renames use dual-read/dual-write or versioned contracts, with rules when both old and new appear.
- [ ] Type changes avoid overflow, precision loss, or implicit coercion; cross-language tested.
- [ ] New validation includes impact measurement, advance notice, runtime enforcement, and an error contract.
- [ ] Deprecated fields have a consumer migration path and offline-client plan before removal.
- [ ] Security and PII controls apply to both old and new fields; no mass assignment.
- [ ] OpenAPI, Jackson/Bean Validation, response DTOs, and SDKs match.
- [ ] Old/new consumer tests, contract diffs, real HTTP checks, and DB migrations exist.
- [ ] Removal gates, rollout observability, and feasible rollback exist.

**Conclusion:** Renaming, changing types, tightening validation, and removing fields can each break an API in distinct ways. Do not judge compatibility solely by whether JSON still parses. Protect **wire format, data semantics, access control, and independent client deployment**; transition in phases, version when necessary, and remove old paths only with both testing and operational evidence.
