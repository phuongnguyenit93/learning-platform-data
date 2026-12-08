# Preserving Compatibility and Evolving Contracts Over Time

> **Chapter:** API Contracts  
> **Module:** Code Quality Fundamentals (`CODE_QUALITY_FUNDAMENTALS`) — understanding the properties that determine whether source code is reliable, understandable, and easy to change.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how an **API contract** encompasses data structures, behavioral semantics, errors, access permissions, and guarantees callers rely on.
2. Distinguish compatibility from the **provider-upgrade direction** versus the **consumer-upgrade direction**, rather than looking solely at field renames.
3. Evaluate common changes: adding or removing fields, changing types, extending enums, changing defaults, tightening validation, and altering result semantics.
4. Build a contract evolution plan across **expand → migrate consumers → contract**, supporting multiple application versions running simultaneously.
5. Know when a new API version, deprecation documentation, contract tests, and usage monitoring are needed.
6. Apply these decisions to a Java API example returning order details without unintentionally breaking older clients.

## 1. An API Contract Is a Promise Between Independently Deployed Components

Suppose a mobile app calls:

~~~http
GET /orders/OD-123 HTTP/1.1
Accept: application/json
Authorization: Bearer <access-token>
~~~

and receives:

~~~json
{
  "orderId": "OD-123",
  "totalVnd": 250000,
  "status": "PAID"
}
~~~

If a backend developer decides to rename `totalVnd` to `amountDueVnd` because the new name is clearer, backend code readability may improve. Yet mobile apps released earlier still read `totalVnd` and may receive `null` or fail when the old field disappears. **A good internal code change is not necessarily a compatible change at the API boundary.**

An **API contract** is the set of commitments a provider makes and consumers can rely on when exchanging data. It is broader than a list of URLs or an OpenAPI file.

| Contract Component | Example Questions to Align On |
| --- | --- |
| Endpoints and operations | What does `GET /orders/{id}` return? Does `POST` create duplicates on retry? |
| Inputs | Which parameters are required, what formats are valid, what are the limits? |
| Outputs | Which fields are always present, which may be omitted or `null`? |
| Types and units | Is `totalVnd` whole dong or minor units; is `createdAt` UTC or local time? |
| Business semantics | Is total before or after discount? Does `PAID` mean funds received or merely request sent? |
| Errors and statuses | Is not found 404; is invalid input 400/422 per which contract? |
| Authentication and authorization | Who may view/modify which resources? |
| Pagination, sorting, and limits | How stable are result pages, is there a cursor, what is the size limit? |
| Retryability | Is retrying after a timeout safe? Is there an idempotency key? |
| Lifecycle | Which versions remain supported, and when are old fields or endpoints removed? |

Contracts can be recorded in OpenAPI, documentation, examples, event schemas, generated client code, and tests. **No single artifact by itself proves the system adheres to the contract**: documentation must be verified against actual requests and responses.

### Why Is This a Source Code Quality Issue?

In `CODE_QUALITY_FUNDAMENTALS`, the goal is to understand the properties that make code **reliable, understandable, and easy to change**. Clear contracts keep callers from guessing field meanings; compatible contracts enable implementation changes and independent deployments with lower outage risk; contract tests catch regressions before release.

In systems with multiple clients, the cost of change does not live solely in the backend repository. It includes un-updated mobile apps, partner systems, batch jobs, reports, and clients with different release lifecycles.

## 2. "Compatibility" Always Requires Specifying Which Version Talks to Which

Let **P1** be the old provider, **P2** the new provider; **C1** the old consumer, **C2** the new consumer. There are at least four combinations:

| Provider | Consumer | What to Verify |
| --- | --- | --- |
| P1 | C1 | Current system operates per the published contract |
| **P2** | **C1** | Do old clients keep working after the backend upgrades? |
| **P1** | **C2** | Can new clients tolerate a not-yet-upgraded backend during rollout? |
| P2 | C2 | New behavior works as intended |

In asynchronous communication, *backward compatibility* and *forward compatibility* are sometimes used with differing schema writer/reader conventions. To avoid ambiguity during reviews, state explicitly: **"new provider serving old consumer"** or **"new consumer reading data from old provider."**

Examples:

- **Backend returns an extra field:** C1 may keep working if it ignores unknown fields. Yet clients configured to reject unknown fields can fail.
- **Backend stops returning an old field:** C1 using that field may fail immediately.
- **New client starts sending a new field:** P1 can handle it only if the old contract permits and properly ignores/understands it.
- **New client requires a new field in response:** P1 may not provide it, breaking C2 while both versions coexist.

Compatibility also depends on **actual data**. A schema might allow a new value, yet a client might contain a `switch` handling only three known statuses. Hence, "schema is still valid" does not ensure "user behavior is still right."

### Who Is Responsible for What?

- **Provider:** uphold published commitments, identify changes, communicate lifecycle timelines, test supported client combinations.
- **Consumer:** rely only on explicitly defined commitments, handle optional fields and unknown values with safe policies.
- **Platform/API owners:** support documentation and testing workflows, track versions, negotiate transition timelines when third parties are involved.

"Consumers must be flexible" is no excuse for a provider to arbitrarily alter data meanings. Conversely, a client making assumptions never stated in the contract can break even when the provider followed the specification; inspect real existing clients.

## 3. Categorizing Changes That Can Affect Compatibility

No table holds universally for every API, yet these cases are a solid starting point:

| Change at Provider | Initial Assessment | Conditions and Risks |
| --- | --- | --- |
| Adding an **optional field** to JSON response | Usually compatible | Old clients must not reject unknown fields or assume an exact fixed field set |
| Adding a **required field** to request | Usually breaking | Old clients cannot send it; requires default or new version |
| Adding an optional request field with sensible default | Usually compatible | When absent, old behavior must hold; old validator/new client need two-way checks |
| Removing or renaming an old response field | Usually breaking | Consumers reading the old field lose data |
| Changing type `number` → `string` or changing date format | High breaking risk | Parsers, generated clients, or calculation logic may fail |
| Changing a field from always present to nullable | Usually breaking | Consumers may not handle `null` |
| Adding a new value to a response enum | High breaking risk | Exhaustive `switch`, validators, or UI may reject it |
| Tightening character limits or request formats | Usually breaking | Previously valid requests are now rejected |
| Widening accepted requests | Potentially compatible | Must check side effects and data guarantees |
| Changing HTTP status or error codes | Potentially breaking | Clients commonly branch on status/error codes |
| Changing default ordering of a list | Can break semantics | Consumers may rely on old order for pagination/display |
| Changing a field's meaning while keeping name/type | Severely breaking risk | Schema checks still pass, yet business decisions go wrong |
| Adding authorization rules or requiring new scopes | Potentially breaking | Clients with old permissions fail; requires deliberate migration |

Remember that **risk is evaluated from the behavior of supported consumers**, not solely from textual diffs in docs. Adding an attribute can sometimes be safe; adding an enum value to payment-deciding data can be far riskier than changing a rarely used path.

## 4. Structural Compatibility Is Not Enough: Business Meaning Must Stay Stable

Suppose the old response had:

~~~json
{ "totalVnd": 240000 }
~~~

In the initial contract, `totalVnd` was **the final amount payable, after promotions**. A new version returns the exact same numeric type yet changes the meaning to **subtotal before promotions**:

~~~json
{ "totalVnd": 300000 }
~~~

The schema did not change, JSON is still valid, and the old app does not crash. Yet if the client uses that field to display "Amount Due," buyers see the wrong price. This is a **semantic breaking change**, which can be worse than a visible parse error.

Meaning changes to watch out for:

- **Currency:** whole VND or minor units? Does it include taxes, fees, discounts, and refunds?
- **Time:** is `createdAt` a UTC instant, local time with offset, or a timezone-less string?
- **Status:** does `PAID` mean payment confirmed or request merely submitted? Can states transition backward?
- **Identifiers:** is `orderId` case-sensitive? Can it be reused or mutated?
- **Counts:** does `count` count total records or elements on the current page?
- **Lists:** default ordering, whether deleted records are included, whether uniqueness is guaranteed?
- **Absent values:** does `null` mean unknown, not provided, or not applicable?

If meaning must change, it is usually better to create a **new field or version with clear name, unit, and description**, then plan migration. Do not silently keep the old name and hope consumers "understand from context."

### Principles for Designing Clear Data Types

A reliable contract must state at least:

1. Types and value ranges: non-negative numbers, max lengths, valid code sets.
2. Units and precision: `amountDueVnd` is whole integer VND; timestamps in ISO 8601 with offset or UTC.
3. Optional states: how omitted field, `null`, empty string, and `0` differ.
4. State transition conditions: when `PENDING` moves to `PAID`, and whether it can be reversed.
5. Error responses and retry behavior.
6. Security rules: which fields may be exposed to which actors.

Systems with Java `long` on the server and JavaScript `Number` on the client must watch out for integers exceeding the client's safe precision range. Choose JSON formats according to real value ranges; if using numeric strings to prevent precision loss, **specify it in the contract**, and avoid switching implicitly once data grows larger.

## 5. Extending Requests and Responses: Required, Optional, Missing, and Null

A useful rule: **the new provider should continue accepting old requests** across still-supported versions. For instance, adding `promotionCode` to `POST /orders`:

**Old request:**

~~~json
{
  "customerId": "C-12",
  "items": [{"sku": "P-01", "quantity": 2}]
}
~~~

**New request:**

~~~json
{
  "customerId": "C-12",
  "items": [{"sku": "P-01", "quantity": 2}],
  "promotionCode": "SAVE50"
}
~~~

If `promotionCode` is optional and **absence means no promotion applied**, the new provider can process old requests just as before. Conversely, if the provider requires every request to include `promotionCode`, old clients will be rejected.

Do not automatically equate:

| Data Client Sends | Possible Meaning |
| --- | --- |
| No `promotionCode` key | No code supplied; use stated default policy |
| `"promotionCode": null` | Intentionally sent null; acceptance or rejection must be defined |
| `"promotionCode": ""` | Empty string, may be invalid or treated as unused |
| `"promotionCode": "SAVE50"` | Code provided; validate validity and usage rights |

With `PATCH`, an **omitted** field can mean "keep unchanged," whereas **sending null** can mean "clear." A DTO deserializing both to `null` loses that distinction unless field presence is preserved. Exact interpretation also depends on PATCH flavor and media type, e.g., JSON Merge Patch differs from JSON Patch.

### How Should Consumers Handle Unknown Fields?

In **responses**, ignoring a new unneeded field can keep old clients running. Yet fields governing permissions, money, or critical states must not default to "success" when data is not understood.

In **requests**, accepting every unknown field can mask typos (`amountVdn` instead of `amountVnd`) or create discrepancies between validation and processing. A strict request policy can be chosen, provided the provider does not abruptly alter published behavior.

Flexibility needs a **safety boundary**: ignoring unfamiliar auxiliary data differs from ignoring mandatory conditions that decide payment.

## 6. Errors, HTTP Codes, and Retry Behavior Are Also Contracts

Two responses with status 200 can differ entirely in meaning. Two errors in the same 4xx/5xx class do not necessarily trigger identical client handling either.

For example, an API publishes that a missing order returns:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json
~~~

~~~json
{
  "code": "ORDER_NOT_FOUND",
  "message": "Order not found",
  "requestId": "req-abc"
}
~~~

If a new version returns 200 with `{"order":null}`, old clients checking 404 to show an empty page may mistake it for success. If the backend renames error code `ORDER_NOT_FOUND` to `MISSING_ORDER`, consumers branching on error code also need updating.

Parts that should be documented stably:

- HTTP status groups, structured error codes, and how input errors, authorization failures, not-found, and transient failures are separated.
- Which fields are always present in errors; whether `message` is only human-readable or a stable machine-parsed value.
- When retries are permitted and how long to wait; whether `Retry-After` or equivalent is used.
- For write operations, whether **idempotency keys** are supported, how long keys persist, and what happens when reusing a key with a different payload.
- When a client times out or loses connection, how to look up the real state of the submitted operation.

**Client-side timeouts do not prove the server did not process the request.** If a `POST` command already created an order or triggered a payment, unguided retries can double side effects. Retry/idempotency capability is central to contract correctness, not merely an internal ops detail.

## 7. Evolving Enums, Lists, and Time Types

### 7.1. New Enum Values Can Break Old Consumers

Initially, an API only returned `PENDING`, `PAID`, `CANCELLED`. A new version adds `REFUND_PENDING`. Old clients with exhaustive `switch` logic lacking unknown-value handling may fail parsing or make wrong decisions.

Java example for **display**:

~~~java
static String statusLabel(String status) {
    return switch (status) {
        case "PENDING" -> "Pending";
        case "PAID" -> "Paid";
        case "CANCELLED" -> "Cancelled";
        default -> "Unsupported status";
    };
}
~~~

This fallback may be acceptable for **display labels**, yet for deciding whether to allow a refund, an unknown status must be handled safely or surfaced as an explicit error. Never treat an unknown value as `PAID` just to avoid an error.

Enums may need to be modeled as **open sets** on the client when the contract promises new statuses over time, or placed under a new version when a new status alters the business workflow.

### 7.2. Pagination and Sorting Are Relied-Upon Behaviors

Switching from offset pagination to cursor pagination or changing default sorting can make clients duplicate or miss orders if they rely on prior behavior. Contracts should state:

- Which keys define a stable sort order (e.g., `createdAt DESC, orderId DESC`).
- Meaning of `page`, `size`, `cursor`, and total element count.
- Whether records can appear/disappear between two page fetches, and what consistency model applies.
- How the last page and `size` limits are represented.

Silently raising default page size from 20 to 100 items can increase load times and processing costs for old clients.

### 7.3. Timestamps and Numeric Values Need Fixed Conventions

A timestamp string `2026-11-16T09:00:00` lacking an offset can be interpreted by clients in local machine time. For **absolute instants**, standardize on representations with offset/UTC. For **appointments in local wall time**, both date-time and region name (`ZoneId`) may be needed because fixed offsets do not reflect full calendar rules.

When changing numeric units from dong to thousands of dong, or changing money-rounding rules, never keep the same field name and type. Valid types with wrong units remain serious bugs.

## 8. API Versioning: A Tool, Not an Automatic Fix

Different versioning strategies can be chosen:

| Strategy | Example | Advantages | Costs and Limitations |
| --- | --- | --- | --- |
| Path | `/v1/orders`, `/v2/orders` | Visible, easy to route and document | Easy to duplicate endpoints, requires parallel operation |
| Header/media type | `Accept: application/vnd.example.v2+json` | Keeps resource URIs stable | Clients and gateway/cache tools must configure properly |
| Explicit date or contract version | Specific version header or metadata | Clear point-in-time/contract selected | Needs consistent support rules and behavior mapping |
| In-place evolution with additive changes | Keep `/orders`, add optional fields | Low client burden if genuinely compatible | Unsuitable for silently changing meanings or removing active fields |

**No single choice is always optimal.** What matters is which versions are supported, how clients select a version, and how each version is tested to ensure it still honors what it promised.

Some teams use `1.2`-style version numbers, yet should not assume package Semantic Versioning maps directly to every HTTP API change. Version-bump rules and compatibility promises must be published clearly by the team.

### When Is a New Version Needed?

Consider a new version when old and new behaviors cannot cleanly coexist in one contract, for example:

- Changing a field from post-discount amount to pre-discount amount.
- Changing data formats that old parsers cannot understand.
- Changing authorization conditions or business flows such that old clients can no longer operate under the old contract.
- Removing essential fields/endpoints or substantially altering the state model.

Creating `v2` solves nothing if old clients still rely on `v1` and `v1` is shut off immediately. Versioning must come with **transition windows, operational support, and clear communication**.

## 9. Running Example: Renaming `totalVnd` to `amountDueVnd`

Suppose the legacy API returns `totalVnd` meaning **final payable amount in whole VND**. The new name `amountDueVnd` conveys intent better. The goal is for new clients to use the clearer name while old clients still read data during transition.

### 9.1. Phase A — Expand Provider

Keep the old field and **add** the new field, both carrying the exact same value at the same time:

~~~json
{
  "orderId": "OD-123",
  "totalVnd": 250000,
  "amountDueVnd": 250000,
  "status": "PAID"
}
~~~

If old clients ignore new properties, they keep reading `totalVnd` as before. New clients read `amountDueVnd`. **The two names must never be computed from two different policies**, as that could cause discrepancies after promotion changes.

Java 17 example:

~~~java
record OrderSnapshot(String orderId, long amountDueVnd, String status) {}

record OrderResponse(
        String orderId,
        long totalVnd,     // Legacy name, kept during transition.
        long amountDueVnd, // Recommended name.
        String status
) {}

final class OrderResponseMapper {
    private OrderResponseMapper() {}

    static OrderResponse toResponse(OrderSnapshot order) {
        long amount = order.amountDueVnd();
        return new OrderResponse(
                order.orderId(), amount, amount, order.status());
    }
}
~~~

This is **data-mapping code**, not an HTTP controller or authentication mechanism. Output depends on the serializer; test the framework's actual JSON output to ensure both field names emit according to contract.

### 9.2. Phase B — Migrate Consumers

1. Publish the new field in docs, request/response examples, and corresponding SDKs.
2. Mark `totalVnd` as **deprecated** (still functional, scheduled for sunset).
3. Upgrade known consumers to read `amountDueVnd`; while P1/P2 backends coexist, new clients may need controlled compatibility fallbacks.
4. For mobile clients or third-party integrations, account for versions unable to upgrade immediately; measure real usage in compliance with data regulations.
5. Monitor parse errors, request counts by version, abnormal response rates, and consumer feedback.

**Deprecated does not mean removed.** Document sunset dates/deadlines, communication channels, migration alternatives, and appropriate support policies.

### 9.3. Phase C — Contract When Safe

Remove `totalVnd` only after the support scope has updated and affected consumers have migrated or have a path on a legacy version. If that cannot be guaranteed, you may need to keep both fields longer or maintain two parallel contracts/versions.

~~~mermaid
flowchart LR
    A["P1: totalVnd only"] --> B["P2: totalVnd + amountDueVnd"]
    B --> C["New clients switch to amountDueVnd"]
    C --> D{"Consumers still using old name?"}
    D -->|"Yes"| E["Keep old field/version"]
    E --> C
    D -->|"No, support window ended"| F["New contract removes totalVnd"]
~~~

This is **expand → migrate → contract** evolution. Similar principles apply to parameter names, enums, endpoints, and events, though exact rollout order depends on data direction. For **new requests with required fields**, providers typically must accept old requests for a period before all consumers send the new field.

## 10. Describing Contracts With OpenAPI and Meaningful Examples

An abbreviated OpenAPI 3.1 snippet for the expansion phase might look like:

~~~yaml
openapi: 3.1.0
info:
  title: Order API
  version: 1.1.0
paths:
  /orders/{orderId}:
    get:
      summary: View order
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Returns order details
          content:
            application/json:
              schema:
                type: object
                required: [orderId, totalVnd, amountDueVnd, status]
                properties:
                  orderId:
                    type: string
                  totalVnd:
                    type: integer
                    format: int64
                    deprecated: true
                    description: |
                      Final payable amount (whole VND).
                      Legacy field, scheduled for deprecation per roadmap.
                  amountDueVnd:
                    type: integer
                    format: int64
                    description: Final payable amount (whole VND).
                  status:
                    type: string
                    description: Order status under this contract version.
        "404":
          description: Order not found
~~~

This example only illustrates success and one error. Real contracts must specify authentication/authorization, error schemas, statuses, data formats, edge-case examples, and necessary limits. `info.version` is the version of the **API documentation**; it does not make runtime choose `v1` or `v2` automatically.

Keeping `totalVnd` in `required` during the expansion phase means the provider still commits to always returning that field for old consumers. Removing it from `required` or deleting it altogether must be treated as a change requiring compatibility evaluation.

A good specification source needs an **owner, changelog, and verification process** against the running system. Thorough documentation that fails to reflect deployed code is more dangerous than explicitly marking unfinished parts "not yet supported."

## 11. Multi-Level Contract Testing

Looking at an OpenAPI diff alone cannot tell you whether every consumer will keep working. Combine:

1. **Schema validation:** do actual requests/responses match published fields, types, nullability, and constraints?
2. **Provider contract tests:** does the new server still satisfy critical scenarios old consumers rely on?
3. **Consumer contract tests:** can new clients read server versions still supported during rollout?
4. **Consumer-driven contracts (when appropriate):** consumers describe interactions they truly use, and providers verify those interactions before release.
5. **Integration/end-to-end tests:** are errors, permissions, real data, retries, and side effects right?
6. **Scenario-based compatibility testing:** run required P1/C1, P2/C1, P1/C2, and P2/C2 combinations, not only the latest versions.

JUnit 5 example testing the **mapping code** from section 9:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class OrderResponseMapperTest {
    @Test
    void preservesLegacyFieldWhileAddingNewField() {
        OrderSnapshot order =
                new OrderSnapshot("OD-123", 250_000L, "PAID");

        OrderResponse response = OrderResponseMapper.toResponse(order);

        assertEquals("OD-123", response.orderId());
        assertEquals(250_000L, response.totalVnd());
        assertEquals(250_000L, response.amountDueVnd());
        assertEquals(response.totalVnd(), response.amountDueVnd());
    }
}
~~~

This test **does not replace** HTTP/serialization tests. For a real API, call the endpoint, decode JSON, and verify both fields, status codes, error responses, and access permissions. Also test old consumers against responses containing the new field, because strict parsers can reject unknown data.

### Required Test Scenarios for the `totalVnd` Change

| Case | Expected Result |
| --- | --- |
| C1 reads P2 | Old client still reads `totalVnd` |
| C2 reads P2 | New client reads `amountDueVnd` |
| C2 reads P1 during cross-support phase | Client handles missing new field via clear fallback policy |
| Order with promotion | Both fields express the **final amount** per legacy contract |
| Zero and valid large values | Not converted to null, losing precision, or changing units |
| Actual JSON response | Field names and types preserved, independent of unexpected serializer config |
| Unauthorized fields/data | Does not accidentally leak sensitive data via response expansion |
| 404, 401/403, timeout errors | Clients still distinguish lookup results and errors properly |
| Retried write request | Does not duplicate transactions if retry/idempotency contract requires |

Tests in this table must be chosen based on the **real contract**. Do not write a test checking an internal detail consumers cannot observe and treat it as proof of API compatibility.

## 12. Safe Deployment When Provider and Consumer Do Not Upgrade Together

A change can be code-correct yet still fail due to rollout order. For example, multiple P1/P2 backend instances serve traffic concurrently; client C2 releases before all instances support the new field. C2 reading only `amountDueVnd` fails on P1.

### A Typically Sound Rollout Sequence for Adding a Response Field

1. **Prepare contract:** confirm meaning, access permissions, data limits, supported consumers.
2. **Expand provider:** release P2 with both old and new fields.
3. **Verify during rollout:** monitor errors, latency, old-client compatibility; ensure remaining cluster instances can serve clients being released.
4. **Release new consumer:** use new field, handle fallback within supported version range if needed.
5. **Observe and announce deprecation:** confirm target consumers migrated, avoiding conclusions from incomplete telemetry.
6. **Remove old field per support roadmap:** deploy on appropriate contract/version, with rollback plans if unidentified consumers appear.

For **adding request fields**, **changing endpoints**, or **changing event formats**, rollout order can differ. Determine upfront which version **reads** and **writes** which data at each stage.

### Monitoring and Rollback Readiness

Useful indicators:

- 4xx/5xx rates by endpoint, version, and permitted client group.
- Deserialization/validation errors and newly emerging error codes post-deploy.
- Request share using old fields/endpoints if measurable without collecting excessive sensitive data.
- Missing data or wrong units, indeterminate states, rising retries/duplicates.
- Output discrepancies between old and new versions on comparable cases.

**Code rollback does not always roll back data.** If the new version already wrote values or statuses the old version cannot understand, rolling back to P1 can fail. With concurrent database or event schema changes, test **old code reading data produced by new code** before considering rollback safe.

## 13. Event Contracts and Durably Stored Data

Beyond HTTP APIs, contracts also live in message queues, event streams, and data persisted across releases. A new producer can emit events while old consumers are still reading. A consumer may replay **historical events** months later, even after current HTTP providers have changed.

Legacy event example:

~~~json
{
  "eventType": "OrderPaid",
  "orderId": "OD-123",
  "totalVnd": 250000
}
~~~

A producer wanting to add `amountDueVnd` can emit both fields during transition, yet must examine:

- **Schemas of durably persisted events:** how long will older records continue to be read?
- **Schema registry/serialization rules:** JSON, Avro, Protobuf, etc. differ in ignoring unknown fields, defaults, and compatible field numbers.
- **Immutable meaning of events:** `OrderPaid` represents what already occurred; never retroactively change its meaning merely because current rules changed.
- **New consumers handling old events:** fallbacks, transforms, or versioned deserializers when needed.
- **Duplicates and ordering:** data changes do not remove requirements for idempotency, partitioning/ordering, and replay handling.

Do not assume "adding an optional field is always safe" applies identically to every encoding format and every schema registry. Check the **concrete compatibility mode of the format and platform in use**.

## 14. Process for Reviewing a Contract Change

When a pull request modifies an API, follow this sequence:

1. **Identify committed behavior:** versions, endpoints, requests/responses, errors, permissions, field semantics.
2. **List potentially affected consumers:** web, mobile, SDKs, partners, cron/batch, event processors; inferring solely from the backend repo is usually insufficient.
3. **Classify the change:** addition, removal, type change, meaning change, validation change, or runtime behavior change.
4. **Draw the compatibility matrix:** must P2/C1 and P1/C2 run simultaneously? Which combinations are supported?
5. **Propose a rollout path:** keep legacy field, add defaults, parallel deployment, new version, or other options.
6. **Identify data and operational concerns:** event history, new data, caches, API gateways, rollback readiness.
7. **Write meaningful tests:** schema, contract, real behavior, and error/boundary cases.
8. **Update documentation and notices:** replacement fields, deprecation status, support deadlines, and migration guides.
9. **Monitor post-deployment:** spot unknown consumers, parse errors, wrong outcomes, and abnormal retry behavior.

### Short Checklist

- [ ] I know which providers and consumers are supported.
- [ ] I confirmed whether the change preserves **data meaning**, units, nullability, and error behavior.
- [ ] I checked impact on strict clients regarding new fields/enums.
- [ ] I know which old requests remain accepted and old responses returned under which contract.
- [ ] I did not use "adding a field" to bypass access control or leak data.
- [ ] I considered status codes, error codes, pagination, retries, and idempotency if affected.
- [ ] I have a deployment strategy for when multiple versions operate concurrently.
- [ ] I have tests at the real JSON/HTTP or serialization boundary, not only internal unit tests.
- [ ] I have deprecation documentation and support options for unmigrated consumers.
- [ ] I assessed rollback readiness for both code and data.

## 15. Misconceptions to Avoid

**"As long as OpenAPI diff reports no breaking change, it is safe."** Structural diffs miss changes in meaning, defaults, permissions, and runtime behavior.

**"Adding a field to a response never impacts anything."** Strict consumers or old schema validators may reject unknown fields.

**"Not renaming a field means no breaking change."** Changing units, ordering, rounding rules, or meaning is a contract change even when name and type stay unchanged.

**"Creating `/v2` solves compatibility."** You still need to run and support `/v1` for committed consumers, with a migration roadmap.

**"Deprecated means it can be deleted immediately."** Deprecated is a signal about the future; removal requires a clear process and support window.

**"New clients always deploy after the new server."** With multi-instance clusters, CDNs, offline apps, and old mobile versions, order cannot be fully controlled.

**"Only test the latest version."** Many bugs appear only in combinations of new provider with old client or vice versa.

**"Consumers ignoring unknown fields is always safe."** For information deciding permissions or transactions, unknown values must be handled cautiously, potentially rejecting rather than guessing.

**"Rolling back the backend puts everything back in the old state."** Data or events written by the new version may be incompatible with the old application.

## 16. Self-Check Questions

1. The backend renames response `totalVnd` to `amountDueVnd` and removes the old field immediately. Why is this a contract-breaking risk?
2. Is adding an optional response field safe for every consumer? Give a scenario where an old client can still fail.
3. Distinguish a new provider serving an old client from a new client calling an old provider. What must be tested in each direction?
4. An `amount` field remains an integer yet switches from VND to thousands of VND. Why is schema validation insufficient to catch the bug?
5. Why can adding `REFUND_PENDING` to an enum affect old applications? How should unknown-value handling differ between UI display and refund decisions?
6. In a partial-update API, what can omitting a field vs. sending `null` mean? How must they be represented on the server?
7. When a client times out after a payment `POST`, why should it not immediately retry without knowing the idempotency policy?
8. Describe the three phases to rename an API field while keeping old mobile clients supported.
9. Why does rolling back a provider after writing events with a new schema require considering consumers replaying historical events?
10. Write a short test table for changing from `/v1/orders` to `/v2/orders` with an added required field and changed error codes.

## Key Takeaways

**API contracts are externally observable commitments relied upon by multiple software versions.** Preserving compatibility requires examining both structure **and** data meaning, both requests **and** responses, and both success **and** failure behaviors. When changes are necessary, identify affected consumers, expand contracts deliberately, migrate on a roadmap, test supported version combinations, and remove legacy support only when support conditions permit.
