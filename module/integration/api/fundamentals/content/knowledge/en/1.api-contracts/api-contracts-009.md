# The Cost of Ambiguous Contracts and Implicit Assumptions Between Systems

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is viewed as a **communication contract between systems**: one system sends a request, and another receives, processes, and returns results according to understandable, verifiable rules. The chapter **APIs as Communication Contracts Between Systems** begins with an often-underestimated problem: what happens when two sides believe they agree, yet each side actually interprets the interface differently?

For instance, documentation states "`POST /orders` creates an order." The integrating team assumes that if they receive no response, they simply resend the request. The API provider team assumes every valid `POST` request creates a new order. Both interpretations seem reasonable when the contract says nothing about retries, yet the outcome can be **duplicate orders, multiple charges, or manual reconciliation**.

An API with working endpoints, syntactically valid JSON, and valid HTTP status codes **is not yet a clear contract**. The contract must specify data semantics, states, errors, timing, permissions, retries, and how the interface evolves without breaking consumers.

After this lesson, you will be able to:

- Distinguish **ambiguous contracts** from **implicit assumptions** and spot where misunderstandings commonly arise.
- Explain the cost of ambiguity across the full integration lifecycle: build, testing, operations, change, and incident response.
- Trace a causal chain from missing specification to production incidents and pinpoint what needs clarification.
- Write testable contract clauses for data, HTTP, errors, retries, versioning, and security.
- Propose a collaboration workflow between API providers and integrators to reduce expectation drift.

## 1. What Are Ambiguous Contracts and Implicit Assumptions?

An **API contract** is the set of commitments a *provider* publishes and a *consumer* can rely on when integrating. This documentation typically includes:

- Endpoint addresses and HTTP methods.
- Request/response structure, data types, required fields, optional fields, and default values.
- Business semantics of each operation and state.
- Authentication, authorization, security, limits, and operational behavior.
- Error codes, retry conditions, and data consistency guarantees.
- Versioning rules and compatibility guarantees.

**Ambiguity** occurs when a description permits multiple reasonable interpretations. For example, "time values are ISO 8601" without stating whether offsets are required, whether local times are accepted, or whether a field represents a **calendar date** or an **absolute instant**.

An **implicit assumption** is an unstated premise one side brings into an integration without confirmation in the contract. Examples:

- The consumer assumes the API always returns newest-first order; the provider never committed to any sort order.
- The provider assumes clients ignore new JSON fields; an actual client rejects any field outside the old schema.
- The consumer assumes `POST` can be retried safely after a timeout; the provider treats every call as a fresh request.
- The provider assumes HTTP `200` suffices to indicate success; the consumer treats a call as successful only when the body contains `success: true`.

Implicit assumptions are not necessarily one party's fault. They can arise from framework defaults, habits from other APIs, outdated docs, sample code, or verbal chats. **The problem is that each party codes to different rules with no shared baseline to verify against.**

### Three Levels of Clarity

| Level | Example Description | Risk |
| --- | --- | --- |
| **Ambiguous** | "The API returns a list of paid orders." | Unclear what "paid" means, what order items appear in, or how pagination works |
| **Clear but incomplete** | "`GET /orders?status=paid` returns a JSON array, up to 100 items." | Omits default limit, sort order, total count, pagination, and access permissions |
| **Verifiable** | "`status=paid` includes only orders with payment status `PAID`; `limit` defaults to 20, max 100; sorted by `createdAt` descending then `id`; cursor relies on this ordering." | Automated tests can be written and behavior during mutations is defined |

The goal is not documenting every internal detail, but **explicitly committing to the behaviors integrators need to depend on**.

## 2. Why Does the Cost Go Beyond a Single Coding Bug?

A single unclear clause can generate multiple costs at once.

| Phase | Visible Costs | Hidden Costs |
| --- | --- | --- |
| **Design** | Clarification meetings, renaming fields, rewriting JSON samples | Teams make decisions on divergent assumptions, limiting reuse |
| **Development** | Patching client/server, writing custom adapters | Defensive logic, special-case branches, accumulating tech debt |
| **Integration testing** | Debugging test data, rewriting tests, environment reruns | Delayed releases, cross-team blocking |
| **Operations** | Tickets, false alerts, partner support | Eroded trust in the API, frequent manual intervention |
| **Incidents** | Duplicate orders, lost updates, wrong amounts, downtime | Customer impact, reconciliation, audits, and data recovery |
| **Evolution** | Re-integration, SDK patches, rollbacks | Harder version upgrades and compatibility across many consumers |

A small mismatch can cascade through this chain:

```mermaid
flowchart TD
    A["Rule not stated explicitly"] --> B["Provider and consumer interpret differently"]
    B --> C["Tests rely solely on separate assumptions"]
    C --> D["Real-world scenario hits production"]
    D --> E["Data drift, failed requests, or broken UX"]
    E --> F["Cross-team investigation and hotfixes"]
    F --> G["Add specs, regression tests, and integration fixes"]
```

Costs escalate as the **number of consumers, versions, environments, or intermediary layers** grows. An API with ten integrated apps may require ten client updates for a single semantic choice corrected late. You cannot use consumer count as an exact multiplier for every defect, yet blast radius clearly must be weighed upfront.

### Direct Costs and Opportunity Costs

Consider an **illustrative scenario, not empirical telemetry**:

- Two teams spend an average of 3 hours/person/week investigating how to interpret several API states.
- Each team has 2 engineers regularly involved.
- The issue drags on for 5 weeks before the contract is clarified.

Investigation time alone is:

```text
2 teams × 2 people/team × 3 hours/person/week × 5 weeks = 60 engineering hours
```

Those 60 hours **exclude** rewriting code, updating tests, delaying releases, customer support, and data cleanup. When estimating costs, avoid double-counting the same hours across multiple categories. A practical approach tracks incident hours, integration fix hours, redeployments, records requiring reconciliation, and release delays separately.

## 3. Common Sources of Ambiguity in APIs

Not all ambiguity lives in JSON Schemas. Many of the riskiest discrepancies stem from **semantics** and **operational behavior**.

| Ambiguous Point | Two Plausible Interpretations | Consequence |
| --- | --- | --- |
| `price` field has no unit | 150000 VND or 150000 minor units of another currency | Incorrect monetary amounts |
| `createdAt` lacks timezone | UTC time or server local time | Reports and reconciliations off by days |
| `status=paid` | Payment captured or settlement reconciled | Statistical reports disagree across systems |
| `null` vs. omitted field | Both mean "no change" or `null` means "clear value" | Accidental data deletion during `PATCH` |
| List responses | Default ordering exists or ordering is unguaranteed | Duplicate/skipped items across pages |
| Timeout on `POST` | Not processed or processed with lost response | Duplicate order creation |
| Business errors | HTTP `200` with error flag in body or HTTP `4xx` | Client misclassifies processing outcome |
| `404` on inaccessible resources | Resource does not exist or hidden due to permissions | Client displays misleading messaging |
| New enum values | Consumer has a fallback branch or only accepts a closed list | Client crashes after server extends enum |
| New response fields | Consumer ignores unknown fields or uses strict parsing | Seemingly compatible change causes failures |
| Request limits | Unlimited or rate-limited per tenant/token/IP | Unexpected throttling, retry storms |
| "Success" | Request accepted or transaction completed | Consumer acts before data is ready |

An API can be **accurate to its current code** yet remain a weak contract: behavior lives only in source code, the provider makes no commitment to keep it, and consumers have no way to verify their assumptions.

## 4. Scenario 1: Timeouts and Duplicate Orders

A sales app calls:

```http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "customerId": "c_100",
  "items": [
    { "productId": "p_42", "quantity": 1 }
  ]
}
```

The server writes order `o_701` to the database and prepares to return `201 Created`, but the connection drops before the app receives the response. Seeing a **timeout**, the app automatically resends the exact same body. Because every `POST` creates a new order, the server creates `o_702`.

```mermaid
sequenceDiagram
    participant C as Sales app
    participant S as Orders API
    participant DB as Database
    C->>S: POST /orders (attempt 1)
    S->>DB: Create o_701
    DB-->>S: Success
    Note over S,C: Response lost in transit
    C->>S: POST /orders (retry)
    S->>DB: Create o_702
    S-->>C: 201 Created / o_702
    Note over C,DB: Two orders for one purchase intent
```

The **root cause** is not merely flaky networking. The contract failed to answer:

1. When a client receives no response, may it retry?
2. How does the server tell that two requests represent one **business intent**?
3. If the same request arrives a second time, what result does the server return?
4. What are the retention duration and scope of the deduplication key?

One design can use an **Idempotency-Key** when the API supports it:

```http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Content-Type: application/json
Idempotency-Key: 6e9a2c0b-5e90-4c9b-9712-f7e15e1f65c3

{
  "customerId": "c_100",
  "items": [
    { "productId": "p_42", "quantity": 1 }
  ]
}
```

The contract must specify:

- Within what scope a key ties to one order-creation intent: tenant, account, or system-wide.
- Whether the same key with **meaningfully identical content** returns the stored result or a prior-processing status.
- Under what rule the same key with a different payload is rejected, e.g., a conflict error.
- How long keys are stored, cleanup mechanics, and behavior after expiration.
- How concurrent requests bearing the same key are safely resolved.
- Which errors consumers should retry, with what backoff/jitter and attempt limits.

**Adding an `Idempotency-Key` header alone does not guarantee idempotent processing.** The server must consistently persist and match keys against results. If the business flow charges money, sends emails, or emits events, side effects during replays must also be clarified.

Here, an explicit clause cuts the cost of **duplicate orders, refunds, reconciliation, and cross-system investigations**. It also teaches consumers to treat timeouts as an unknown outcome rather than assuming failure.

## 5. Scenario 2: Missing, Empty, and Null During Updates

Suppose a customer profile API supports:

```http
PATCH /v1/customers/c_100 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Content-Type: application/merge-patch+json

{
  "displayName": "Lan",
  "phoneNumber": null
}
```

If the contract does not explain how `null` is handled, a consumer might assume "leave phone number unchanged," whereas a server following **JSON Merge Patch** interprets `null` as **delete the property**. Another system using a custom JSON object might treat `null` as setting an empty value. Either customers lose phone numbers or data drifts across systems.

Distinguish clearly:

| Input | JSON Merge Patch | Custom Update Contract |
| --- | --- | --- |
| `phoneNumber` omitted | Leave unchanged | Must be stated explicitly |
| `"phoneNumber": null` | Delete property per Merge Patch semantics | May delete, assign null, or reject per schema |
| `"phoneNumber": ""` | Set empty string if valid for target data | May accept or reject |
| `"phoneNumber": "0901234567"` | Replace with new value | Replace after validation |

If using JSON Patch (`application/json-patch+json`), the body becomes an array of operations such as `add`, `remove`, `replace`, etc. You cannot merely state "supports PATCH with JSON" and assume everyone interprets it identically.

Beyond body semantics, an update contract must specify **writable fields**, permission checks, atomicity, and concurrency conflicts. A syntactically valid request trying to edit a read-only field like `createdAt` must still be rejected per published rules.

## 6. Scenario 3: "Returns a List" Without Ordering Rules

A consumer calls:

```http
GET /v1/orders?limit=20&offset=0 HTTP/1.1
Accept: application/json
```

The documentation says only "returns up to 20 orders." The consumer assumes the server sorts by `createdAt` descending. Instead, the server queries the database **without an `ORDER BY`**. As data grows or query plans shift, ordering changes; page two may duplicate or miss records compared to page one.

Even when the server sorts by `createdAt`, multiple records sharing a timestamp still require a deterministic **tie-breaker**, such as `id`. With offset pagination, dataset mutations while paging still shift positions; cursor pagination along a stable sort order is often preferable.

A clear clause might state:

> `GET /v1/orders` returns items sorted by `createdAt DESC, id DESC`. Defaults to `limit=20`, max 100. When using `nextCursor`, clients must keep filters and sort order unchanged. Cursors remain valid only for the published window.

Ordering, cursor constraints, and data semantics during pagination are **contract behavior**, not inferable from JSON response structure alone.

## 7. Data Ambiguity: Valid Syntax, Wrong Meaning

A schema can state `price` is a number, `createdAt` is a string, and `status` is an enum, while still leaving critical questions unanswered.

### 7.1. Units, Precision, and Rounding

```json
{
  "amount": 150000,
  "currency": "VND"
}
```

Is `amount` whole VND, a percentage, tax-inclusive, or tax-exclusive? If discounts apply, is it pre- or post-discount? Some financial integrations use the currency's **minor unit**, which varies by currency. Never rely on the field name `amount` to guess.

The contract should specify unit, precision, negative signs, rounding rules, tax/fee calculations, and data types to avoid floating-point errors. For data requiring exactness, integers in a defined unit or appropriate decimals are often better than direct floating-point arithmetic.

### 7.2. Calendar Dates vs. Absolute Instants

```json
{
  "deliveryDate": "2026-12-05",
  "createdAt": "2026-12-05T08:30:00Z"
}
```

`deliveryDate` represents a **calendar date**; it should not be converted into a UTC timestamp and shifted by timezone offsets, which can flip the day. `createdAt` represents an **instant**, requiring offset/timezone rules (such as RFC 3339) and rules for handling missing offsets.

If one system aggregates reports in UTC and another in business local time, daily order totals can differ without either system throwing a syntax error. The contract must clarify how reporting dates are determined.

### 7.3. Status Values and Lifecycle

For instance, `status: "paid"` does not tell you:

- Was payment authorized, captured, or settled/reconciled?
- Does a partial refund keep `paid` or transition to `partially_refunded`?
- Can statuses move backward?
- Might new values be added in the future?

Enum definitions require **business meaning**, state transition rules, and a strategy for handling future values. For strict consumers, adding a new enum value in responses can be a breaking change; evaluate real clients rather than assuming "additive changes are always safe."

## 8. HTTP Ambiguity: Success, Errors, and Retries

HTTP status codes are part of the contract. Returning `200 OK` for every outcome forces clients to guess meaning from the body, causing HTTP libraries, gateways, and monitoring tools to misclassify results.

Example table for an order-creation API:

| Scenario | Possible Conventional Response | How Consumers Should Interpret |
| --- | --- | --- |
| New resource created successfully | `201 Created`, with `Location` if resource has a URI | Resource created and retrievable per contract |
| Request accepted for async processing | `202 Accepted` with status-tracking mechanism | Does not mean processing has finished |
| Wrong body types or constraint violations | `400` or `422` per published policy | Fix input; do not retry verbatim |
| Unauthenticated | `401 Unauthorized` | Re-authenticate via supported mechanism |
| Unauthorized | `403 Forbidden` | Do not retry infinitely |
| State conflict | `409 Conflict` | Review state; may require a business decision |
| Failed `If-Match` | `412 Precondition Failed` | Refetch resource version before updating |
| Rate limited | `429 Too Many Requests` | Honor `Retry-After` if present, throttle and back off |
| Temporary downstream outage | Appropriate `5xx` | Retry only if operation has retry-safe semantics |

These codes illustrate HTTP-aligned design; final choices must fit endpoint semantics and be published. `429` may carry `Retry-After`; the presence of that header must be interpreted per HTTP rules.

Mandatory questions to eliminate implicit assumptions:

1. Does a timeout mean "request definitely did not run" or "outcome unknown"? From the consumer side, treat it as **unknown**.
2. Does `202` mean "accepted for processing" or "completed"? Under HTTP, `202 Accepted` **does not commit that processing completed**.
3. Is `GET` *safe*? Could it ever mutate business state? The contract must honor HTTP semantics.
4. Does `POST` support deduplication? If so, via what mechanism and under what conditions?
5. Does the server commit to latency targets, request size caps, rate limits, and retry policies?

**Do not equate network errors with business failures.** A connection drop can happen after the server finishes the operation. Consequently, clients need status lookup or suitable idempotency rather than inferring the request failed.

## 9. What Must a Clear Contract Record?

An easy-to-integrate contract should be documented around **what clients must know to act correctly**:

| Commitment Area | Questions to Answer |
| --- | --- |
| **Resources & operations** | What are the methods, paths, resource identities, and business effects? |
| **Requests** | Which fields in path/query/header/body; types, requiredness, defaults, examples? |
| **Data** | Units, precision, timezones, missing/null, enums, read-only fields? |
| **Responses** | HTTP codes, headers, shape, list sorting, pagination, statuses? |
| **Errors** | Trigger conditions, stable error codes, error field paths, consumer actions? |
| **Security** | Auth mechanism, scopes, per-resource permissions, sensitive data? |
| **Reliability** | Timeouts, retries, idempotency, consistency, concurrent updates? |
| **Performance** | Request caps, rate limits, page sizes, SLOs if committed? |
| **Evolution** | Field add/remove rules, enums, versioning, deprecation, and transition windows? |

**Key point:** you do not need to document database schemas, internal algorithms, or every implementation detail. You must document **observable behavior and guarantees other systems depend on**.

### Example: From Ambiguous Statement to Verifiable Clause

Ambiguous statement:

> "Submit orders via `POST /v1/orders`. The system returns the created order. On error, retry."

Better statement, using **illustrative** choices:

| Aspect | Clearly Written Commitment |
| --- | --- |
| Method, endpoint | `POST /v1/orders`, `Content-Type: application/json` |
| Input | `customerId` is a string; `items` is a non-empty array; each `quantity` is an integer from 1 to 100 |
| Server-managed fields | `id`, `createdAt`, and `totalAmount` are read-only, rejected if written by client |
| Success | `201 Created`, body includes `id`; `Location: /v1/orders/{id}` |
| Auth | Valid Bearer token with permission to create orders for `customerId` |
| Duplicate requests | Supports `Idempotency-Key`; same key and same content within published scope and window do not create a second order |
| Key mismatch | Returns published conflict error code |
| Error states | Distinct statuses/responses for syntax, schema, auth, conflict, and transient errors |
| Retries | Consumer retries timeouts with backoff, preserving the same key while business intent is unchanged |

To be testable, each clause must translate into a test case. For example: send two `POST`s with the same key and same body; verify only one order is created. Send the same key with a different body; verify conflict behavior. Send `quantity: "2"`; verify schema rejection if the contract requires a JSON integer.

## 10. Turning Contracts into Executable Verification Criteria

Even a long document remains ambiguous if you cannot determine "pass or fail" for a concrete request. Turn commitments into **examples, schemas, and tests**.

### 10.1. Using OpenAPI to Lock Down Formal Structure

OpenAPI can describe methods, endpoints, parameters, request/response schemas, and status codes. A condensed example:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Create an order
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [customerId, items]
              additionalProperties: false
              properties:
                customerId:
                  type: string
                  minLength: 1
                items:
                  type: array
                  minItems: 1
                  items:
                    type: object
                    required: [productId, quantity]
                    additionalProperties: false
                    properties:
                      productId:
                        type: string
                        minLength: 1
                      quantity:
                        type: integer
                        minimum: 1
                        maximum: 100
      responses:
        "201":
          description: Order created
          content:
            application/json:
              schema:
                type: object
                required: [id]
                properties:
                  id:
                    type: string
        "400":
          description: Bad request
        "401":
          description: Authentication required
        "403":
          description: Access denied
        "409":
          description: Business conflict
        "422":
          description: Input rejected by validation
```

This snippet intentionally describes **only part of the contract**: it omits `Authorization`, `Idempotency-Key`, access rules, total-amount semantics, timeouts, and retry policies. This illustrates that **valid schemas do not automatically answer all business and operational questions**; remaining commitments need supplementary documentation and testing.

### 10.2. Using Consistent Error Response Examples

You can adopt **Problem Details for HTTP APIs**, with media type `application/problem+json`:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-order",
  "title": "Order validation failed",
  "status": 422,
  "detail": "One or more order fields are invalid.",
  "errors": [
    {
      "in": "body",
      "field": "items[0].quantity",
      "code": "out_of_range",
      "message": "Quantity must be from 1 to 100."
    }
  ]
}
```

In this example, `errors` is an **API-defined extension field**, not a required field of Problem Details. Consumers must rely on **stable error codes** rather than parsing `message` text that may change or be localized.

### 10.3. Categorizing Tests by Commitment Type

| Test Type | What It Verifies | Example |
| --- | --- | --- |
| **Schema/contract test** | Types, required fields, HTTP codes, response samples | `quantity` is an integer; rejects string `"2"` |
| **Consumer-driven contract test** | Provider still meets agreed consumer expectations | Response carries `id` and `createdAt` in published format |
| **Integration test** | Outcomes across real HTTP, gateway, auth, and persistence | Create order successfully and fetch it back |
| **Business test** | Business invariants and state transitions | Cannot update a delivered order |
| **Failure/retry test** | Behavior under timeouts, retries, conflicts | Resending same Idempotency-Key does not create a second record |
| **Compatibility test** | Older consumers handle new changes per commitment | Adding an optional field does not break compliant clients |

**Contract tests do not replace all integration tests.** A mock returning schema-valid responses cannot expose race conditions, unstable pagination, broken authorization, or network retry bugs. Test the exact guarantees the contract claims.

## 11. Implicit Assumptions in Versioning and Compatibility

As an API evolves, providers often assume a "minor change" will not affect consumers. Yet compatibility depends on **how real clients actually read and use the data**.

| Change | Typical Risk | What to Weigh |
| --- | --- | --- |
| Add optional field to response | Strict-parser clients reject unknown fields | Contract on extensible fields and client tests |
| Add response enum value | Clients lack a branch for the new value | Unknown-enum fallback, evolution policy |
| Remove or rename field | Clients lose required data | Migration, versioning, and support window |
| Change `number` to `string` | Breaks deserialization and math | Typically a contract-breaking change |
| Change default `limit` | System load and returned record count change | Performance and compatibility risks |
| Change `null` to omitted field | Clients handle updates or UI differently | Published missing/null rules |
| Change meaning of `status=paid` | Same type/schema yet wrong business reports | Treat as a severe semantic change |
| Change timeout or rate limit | Clients retry wrongly or get throttled | Publish limits and transition guidance |

**Syntactic compatibility does not guarantee semantic compatibility.** A field remaining a `string` while shifting from "payment succeeded" to "payment initiated" can be more dangerous than renaming a field, because systems keep running and quietly produce wrong reports.

Change management should include:

1. **Inventory of active consumers** and which parts of the contract they rely on.
2. **Change notices**: what changes, effective date, and affected behavior.
3. **Compatibility testing** with realistic data and edge cases, not just happy paths.
4. **Transition strategy**: adding new endpoints/versions, parallel support, deprecation warnings, end-of-support milestones.
5. **Post-deployment observability** to spot unupgraded consumers.

Path versions like `/v1` or media types help, yet **versioning alone does not resolve ambiguity**. Within the same version, semantics and change policies must still be documented.

## 12. Security and Access Control Are Also Contracts

Ambiguity around permissions causes consequences worse than data bugs:

- An endpoint exposes `/v1/customers/{id}`, yet docs fail to state callers may only view customers within their tenant.
- The provider trusts a client-sent `X-User-Id` header, while the consumer assumes token checks already run at the gateway.
- The API returns sensitive data in validation errors, and the consumer logs those errors to third-party logs.
- Access tokens are passed in query strings due to old sample code, exposing URLs in logs and history.

The contract must state the **authentication scheme**, authorization scopes, per-resource permission rules, sensitive-data policies, logging practices, and appropriate error codes. It need not expose internal defenses; it must clarify what consumers supply and **what they may rely on**.

Unauthorized access differs from an invalid ID. However, under some security policies, providers intentionally return `404` to hide resource existence. That must be an intentional, consistent decision documented well enough for consumers to handle.

## 13. Collaborating to Eliminate Assumptions Before Incidents Happen

A practical workflow between provider and consumer follows these steps:

1. **List behaviors consumers depend on**: critical fields, money/order mutations, retries and pagination, missing-data cases.
2. **Write down open questions explicitly**: e.g., "does `status=paid` include partial refunds?" instead of "confirm status."
3. **Separate commitments from implementation details**: providers commit only to sustainable behavior; consumers do not rely on accidental DB ordering.
4. **Lock decisions in shared artifacts**: versioned OpenAPI/schemas, error tables, state rules, and request/response samples.
5. **Translate decisions into tests**: valid inputs, invalid inputs, duplicate requests, timeouts, insufficient permissions, concurrent updates.
6. **Review changes before rollout**: check consumer compatibility and provide migration guides for breaking changes.
7. **Observe production and refine contracts**: scrubbed logs, metrics by error code, consumer feedback, and incident records.

A contract review should conclude with **specific testable decisions**. For example: "for any order creation request with the same key and same payload within a tenant during the key retention window, the server returns the stored outcome and does not create a second order." That gives both teams a shared criterion for coding and testing.

### Questions to Ask Early

- What does the API do when a field is omitted, `null`, or empty?
- Are units, timezones, precision, enums, and state transitions clear?
- Can clients resend after a timeout? How are duplicates prevented?
- Are ordering, limits, and pagination rules committed?
- Which errors require fixing the request, re-authenticating, or retrying?
- Which behaviors may change without bumping the version?
- Are there examples or tests sufficient to prove both sides share the same understanding?

## 14. Prioritizing Risk and Measuring the Impact of Contract Clarity

Not every clause warrants equal investment. Prioritize areas with **high impact, high frequency, or high likelihood of differing interpretation**.

| Priority | Examples | Rationale |
| --- | --- | --- |
| **Very high** | Payments, order creation, inventory updates, deletions, authorization | Discrepancies can cause financial loss, data loss, or data leaks |
| **High** | Retries, timeouts, concurrent updates, async states | Causes hard-to-reproduce and hard-to-recover bugs |
| **Medium** | Pagination, date formats, units, defaults | Silent data errors and failures at scale |
| **Contextual** | JSON key ordering, error message whitespace formatting | Usually irrelevant if clients follow the contract, though vital for specific consumers |

To measure improvement, track:

- Time from initial integration call to stable consumer operation.
- Number of unresolved questions remaining during contract reviews.
- Integration bugs caused by differing interpretations.
- Cross-team incidents, engineering hours spent, and recovery time.
- Rate of contract tests run pre-release and compatibility issues caught early.
- Manual reconciliations or data fixes triggered by retries.

Interpret metrics in context of scale and traffic. Never claim "better contracts" solely because ticket counts dropped when traffic or consumer count also fell.

**Clarifying contracts has a cost too**: discussions, writing schemas, testing, and maintaining documentation. Yet for critical behaviors, that cost is far more predictable and controllable than letting every consumer guess and fixing data corruption in production.

## 15. Scenario Exercises

### Scenario A: Two Systems Count Orders Differently

The API publishes:

```http
GET /v1/orders?status=paid HTTP/1.1
Accept: application/json
```

The reporting team counts captured-payment orders; the finance team counts only settled/reconciled orders. Both say "paid." At month-end, the two reports disagree.

**Question:** Is the issue in data types, HTTP syntax, or business semantics? What must the contract add?

**Hint:** This is primarily **semantic ambiguity**. Define `paid` precisely, distinguish capture/settlement/refund states, transition rules, and cutoff timestamps. Where needed, separate payment status and settlement status into distinct fields with tests for each.

### Scenario B: Update Deletes Data

A client sends:

```http
PATCH /v1/customers/c_100 HTTP/1.1
Content-Type: application/merge-patch+json

{
  "phoneNumber": null
}
```

The client intends "leave phone number unchanged," yet the server deletes it.

**Question:** What assumptions are the two sides making? What needs fixing?

**Hint:** Under Merge Patch, `null` means delete; the client is assuming a different contract. Clarify the media type, missing/null rules, writable fields, and add compatibility tests. A client wanting no change must **omit the field from the patch** rather than sending `null`.

### Scenario C: Retrying After Connection Drop

Order creation succeeds on the server, the client times out, and it resends `POST`. Two orders appear.

**Question:** Is changing the client alone to "never retry" sufficient?

**Hint:** Not necessarily. Removing retries may prevent clients from confirming outcomes during network glitches. Align on unknown-outcome handling, idempotency or business-intent identifiers, status lookup, retry limits, and conditions; also ensure server-side concurrency safety.

### Scenario D: Adding a Seemingly Harmless Enum Value

The provider adds `"partially_refunded"` to `paymentStatus`. An older consumer coded "only accept paid/unpaid" starts failing on the new value.

**Question:** Why can adding one value still break an integration?

**Hint:** Because the consumer treats the enum as a closed set. Publish an evolution policy, how consumers should handle unknown values, a release plan, and compatibility tests.

## 16. Key Takeaways

**The greatest cost of ambiguous API contracts lies in each system filling the gaps with its own assumptions.** Those assumptions can survive for a long time because happy paths still work; bugs surface only on dropped connections, boundary data, new enum values, high load, or concurrent updates.

A solid contract answers **what to send, what it means, when it succeeds, when it fails, what to do next, and what may change**. Capturing those answers in specifications, examples, and tests turns "guessing each other's intent" into verifiable guarantees, cutting integration costs and safeguarding reliability, security, performance, and compatibility across systems.

### Standards and References

- **RFC 9110 — HTTP Semantics:** method semantics, headers, status codes, preconditions, and HTTP behavior.
- **RFC 9457 — Problem Details for HTTP APIs:** structured error responses for programmatic client handling.
- **RFC 7396 — JSON Merge Patch:** partial-update semantics and `null` handling.
- **RFC 6902 — JSON Patch:** list-based patch operations.
- **OpenAPI Specification 3.1:** structured description of HTTP API interfaces, parameters, and schemas.
