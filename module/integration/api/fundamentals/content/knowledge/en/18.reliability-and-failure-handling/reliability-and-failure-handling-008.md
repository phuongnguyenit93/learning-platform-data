# Distinguishing Valid Fallbacks from Misleading Responses

## 1. The System Still Returns 200 OK, but Is the User Getting the Truth?

A partner application calls `GET /v1/orders/ORD-5831`. Orders API reads the order from the database, yet **Shipping API is unresponsive**, preventing the system from fetching the delivery estimate. Wanting to keep the order-view page working, the development team writes:

```json
{
  "orderId": "ORD-5831",
  "status": "CONFIRMED",
  "estimatedDeliveryAt": "2026-11-29T09:00:00+07:00"
}
```

If this timestamp is **hardcoded as a default when Shipping API fails**, consumers may believe the order is guaranteed to arrive on November 29, 2026. The system looks "healthy" on the outside because HTTP returns `200`, yet it has **created an unverified business assertion**. Customers schedule receipt, partners commit to bad SLAs, and support teams deal with the fallout.

Another option is returning the verified order data while stating explicitly that **the delivery estimate could not be fetched right now**:

```json
{
  "orderId": "ORD-5831",
  "status": "CONFIRMED",
  "shippingEstimate": {
    "availability": "UNAVAILABLE",
    "estimatedDeliveryAt": null,
    "reasonCode": "SHIPPING_PROVIDER_TEMPORARILY_UNAVAILABLE"
  }
}
```

Both responses can accompany `200 OK` if **the contract treats delivery estimate as optional data**. Only the second response gives clients enough information to tell **"unknown"** apart from **"confirmed timestamp."**

**Fallback** is an alternative handling path when the preferred path is unavailable. A **valid fallback** preserves the truths and guarantees promised by the API contract; a **misleading fallback** presents unverified, missing, stale, or guessed data as if it were a normal result.

In the **Reliability and Failure Handling** chapter of the `INTEGRATION_API_FUNDAMENTALS` module, the goal is designing APIs as **communication contracts between systems**: responses must be not only syntactically valid HTTP/JSON, but also honestly convey **outcomes, provenance, timestamps, completeness, access rights, and business usability**. This directly impacts reliability, performance, security, and integration compatibility.

> **Core rule:** *Temporarily missing data* does not mean *empty, 0, false, or normal state*. Whenever the distinction affects business decisions, the API must represent it explicitly or return an error.

## 2. Defining Fallback, Degraded Response, and Types of "Unknown"

### 2.1. Fallback Does Not Necessarily Mean Returning HTTP 200

A fallback is an **alternative processing decision** made when the primary path fails. Examples:

- Use a **timestamped cache** instead of a real-time lookup.
- Omit an **optional** feature, marking it `UNAVAILABLE` while preserving core data.
- Offload a deferrable task to a **durable queue**, returning `202 Accepted` with job status.
- Select a **backup dependency** that truly satisfies the same contract and permissions.
- **Fail fast** with `503` if a truthful result cannot be produced; this can be far more reliable than "fake success."

A *degraded response* provides **less functionality/data than full mode** within published bounds. Fallback is the means of achieving that behavior or another safe alternative; the two terms are related, though not strictly identical.

### 2.2. Five States That Must Never Be Collapsed Together

| State | Meaning | Example | Possible representation |
|---|---|---|---|
| **Known value** | System holds valid info from an authoritative source | Verified `estimatedDeliveryAt` | `availability: AVAILABLE` and timestamp |
| **Genuinely unset** | Verified that the attribute/object has not been assigned | Customer has not picked a delivery date | `availability: NOT_SET` |
| **Unable to retrieve data** | Dependency failed/timed out, real value cannot be determined | Shipping API `503` | `availability: UNAVAILABLE` |
| **Stale data** | Holds a prior observation that may no longer be current | Cached estimate from 08:00 | `availability: STALE`, `asOf` |
| **Operation outcome unknown** | Unknown whether a write command executed | Label-purchase POST timed out | `operationStatus: UNKNOWN` or error/reconciliation per contract |

`NOT_SET`, `STALE`, `UNAVAILABLE`, and `UNKNOWN` **are illustrative API-designed enums**, not standard HTTP keywords. Real contracts may pick different names while keeping meaningful distinctions.

### 2.3. Two Common Ways APIs Mislead Consumers

**Way one — substituting missing info with a normal business value:**

```json
{"availableStock": 0}
```

If Inventory API times out, this response gets read as **genuinely out of stock**, potentially causing orders to be dropped. `0` is accurate only when stock is verified to be zero.

**Way two — hiding errors inside a valid structure:**

```json
{"data": [], "totalCount": 0}
```

If Search API is down, an empty set means **nothing matched**, not **unable to execute search**. When no contract-compliant alternative exists, return an appropriate error rather than turning failure into an empty list.

## 3. Example System and Mandatory vs. Optional Dependencies

Suppose Orders API integrates these components:

```mermaid
flowchart LR
    C["Client / partner"] --> G["API Gateway"]
    G --> O["Orders API"]
    O --> DB[("Orders DB")]
    O --> SH["Shipping API"]
    O --> PY["Payments API"]
    O --> IV["Inventory API"]
    O --> NO["Notification API"]
    O --> CA[("Controlled Cache")]
```

It is the same "Orders API," yet dependency criticality shifts by action:

| Endpoint or operation | Core part | Potentially optional data/dependency | Must never fabricate |
|---|---|---|---|
| `GET /v1/orders/{id}` | Order, read permission, verified order status | Delivery estimate if contract permits | Fake estimate presented as real data |
| `GET /v1/orders/{id}/shipping-estimate` | Delivery estimate is the **primary purpose** | None if contract requires real-time | Returning 200 with default timestamp when Shipping fails |
| `POST /v1/payments` | Real charge outcome or durable intake state | Can be async if durably persisted | Reporting paid when Payments fails |
| `POST /v1/reservations` | Consistent stock reservation decision | Can use operation API | "Reserved" when Inventory did not confirm |
| `POST /v1/orders/{id}/notifications` | Notification intent | Can queue per contract | `202` when job was not persisted |
| `GET /v1/products` | Accessible product list | Can cache within staleness limits | Broken index returning `[]` as if no products exist |

**Optionality is a property of the use case and contract**, not a permanent trait of Shipping API. On an order-view page, an estimate may be supplemental; on a "pre-checkout shipping quote" endpoint, the estimate/fee may determine whether the order can even be accepted.

## 4. Separating "Core Success" from "Full Success"

### 4.1. Ask the Right Question: What Data Can the Consumer Rely On?

Before designing a fallback, evaluate each field:

1. **Authoritative source:** internal DB, payment service, carrier, or a published business formula?
2. **Freshness requirement:** real-time, a few minutes, end-of-day, or snapshot?
3. **Completeness:** without this field, does the response still fulfill the endpoint's purpose?
4. **Impact of inaccuracy:** merely less pretty UI, or altered decisions on charging, reserving, shipping, or granting access?
5. **Access control:** does the substitute belong to the right tenant/principal and current view scope?
6. **How the consumer detects it:** HTTP status, availability field, `asOf`, error code, or operation status?

If you cannot answer these six questions, "try reading cache on error" is just an **implementation idea**, not a safe fallback.

### 4.2. Decision Matrix

| Situation | Fallback data | Can use fallback? | How to express |
|---|---|---|---|
| View saved order, optional estimate missing | None | **Yes**, if contract allows | `200` and `shippingEstimate.availability=UNAVAILABLE` |
| View order, 2-minute cached estimate, max 5 minutes allowed | Tenant/permission-scoped cache | **Yes**, if conditions met | `200`, `STALE`, `asOf`, sourced value |
| View latest mandatory payment price, cache expired | Stale cache | **No** | `503`/appropriate dependency error |
| Decide inventory to reserve stock | Cached stock count | **Usually no** if cache is not authoritative for reservations | Never report `RESERVED` without confirmation |
| Email after order confirmation, queue healthy | Durably persisted job | **Yes**, per async contract | `202`, job ID, status endpoint |
| Email, queue also fails | No proof job was accepted | **No** | Temporary error; no fake `202` |
| Subscription permission check fails | Stale cached permissions unverified for validity | **No by default** | Deny per security policy |
| Search index unavailable | No sufficiently accurate substitute | **No** | `503`, never return `data: []` |

### 4.3. Decision Flowchart

```mermaid
flowchart TD
    A["Primary path fails/slow"] --> B{"Dependency mandatory for contract?"}
    B -->|"No"| C{"Fallback data or omission documented?"}
    C -->|"Yes"| D{"Source, auth, freshness & semantics valid?"}
    D -->|"Yes"| E["Transparent degraded response"]
    D -->|"No"| F["Return safe error"]
    C -->|"No"| F
    B -->|"Yes"| G{"Equivalent verified alternative path?"}
    G -->|"Yes"| H{"Within deadline and preserves invariants?"}
    H -->|"Yes"| I["Run alternative path, record source/status if needed"]
    H -->|"No"| F
    G -->|"No"| J{"Can durably accept async task?"}
    J -->|"Yes"| K["202 + trackable operation"]
    J -->|"No"| F
```

This diagram is a conceptual discussion tool. Commands that **may already have caused side effects with unknown outcomes** must go through dedicated idempotency/reconciliation logic before trying any alternative path.

## 5. True Degraded Responses: Representing Data State

### 5.1. Complete Response Example

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "ORD-5831",
  "status": "CONFIRMED",
  "totalAmountMinor": 850000,
  "currency": "VND",
  "shippingEstimate": {
    "availability": "AVAILABLE",
    "estimatedDeliveryAt": "2026-11-29T09:00:00+07:00",
    "asOf": "2026-11-27T09:00:00Z",
    "source": "CARRIER_ESTIMATE"
  }
}
```

This is a response for **successfully retrieved data** in the example. The API specifies `totalAmountMinor` as an integer in minor currency units per contract; never substitute an ambiguous-unit amount in a fallback.

### 5.2. Response Example When Optional Data Is Unavailable

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
X-Request-Id: req-7731

{
  "id": "ORD-5831",
  "status": "CONFIRMED",
  "totalAmountMinor": 850000,
  "currency": "VND",
  "shippingEstimate": {
    "availability": "UNAVAILABLE",
    "estimatedDeliveryAt": null,
    "reasonCode": "SHIPPING_PROVIDER_TEMPORARILY_UNAVAILABLE"
  }
}
```

The order and amount are verified core data; they **are unaffected by the Shipping fault**. The estimate field explicitly shows **no reliable data exists right now**. `reasonCode` is an example API machine-readable code, not a mandatory HTTP standard.

The contract must state clearly:

- `200` here means **the order representation was successfully returned**, not guaranteeing every optional dependency is up.
- `availability=UNAVAILABLE` differs from `NOT_SET`, and clients should **not infer a timestamp** from `null`.
- Consumers must check `shippingEstimate.availability` before displaying or acting on the date.
- If a consumer **strictly requires** the delivery date, it must not treat this response as sufficient to finalize a decision.

### 5.3. Separate Endpoints or Query Modes by Completeness Need

Two consumers have different goals:

```http
GET /v1/orders/ORD-5831 HTTP/1.1
Host: orders.example.test
Accept: application/json
```

and:

```http
GET /v1/orders/ORD-5831/shipping-estimate HTTP/1.1
Host: orders.example.test
Accept: application/json
```

On the second endpoint, **shipping estimate is the primary resource/result**. If mandatory data cannot be fetched and no substitute meets freshness rules, returning a temporary error is more honest than `200` with `estimatedDeliveryAt=null`.

Another API might publish `requireFresh=true` or consistency levels, though it must document them clearly and control load. Never assume all `GET`s are allowed to return stale data.

## 6. Cached Fallbacks: Conditions for Old Data to Remain Usable

### 6.1. "Having Cache" Is Not Enough to Use Cache

A cached delivery estimate may still be useful for a reference UI. A stale cached account balance is **insufficient** to approve a withdrawal. Cache suitability depends on:

- **Data age** relative to business thresholds.
- **Provenance** and version/reliability when cached.
- **Semantics:** informational display or binding commitment?
- **Current permissions:** is the caller still authorized to read it?
- **Consistency:** is a multi-field snapshot still mutually consistent?
- **Context:** a cache miss differs from a verified `NOT_FOUND`.

### 6.2. Example Timestamped Cached Fallback

Suppose for an order-tracking UI, the contract allows cached estimates up to **5 minutes old** and discloses that data may change. When Shipping API times out at 09:03 UTC and the cached entry was verified at 09:00 UTC:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "ORD-5831",
  "status": "CONFIRMED",
  "shippingEstimate": {
    "availability": "STALE",
    "estimatedDeliveryAt": "2026-11-29T09:00:00+07:00",
    "asOf": "2026-11-27T09:00:00Z",
    "source": "LAST_KNOWN_CARRIER_ESTIMATE",
    "freshnessPolicy": "DISPLAY_ONLY_MAX_5_MINUTES"
  }
}
```

`STALE` here means **data from a previous lookup, unconfirmed right now**; a three-minute-old cache entry falling within the usable window **does not turn it into real-time data**. `freshnessPolicy` is an illustrative convention, not a required HTTP field.

The client can display: "Estimated delivery Nov 29 — last updated 09:00 UTC, currently unable to re-verify." Yet it should not auto-commit or transfer funds based on this estimate.

### 6.3. When Cache Expires

If the contract caps age at 5 minutes, a cache entry with `asOf` 45 minutes ago **is no longer eligible** for that fallback. The server can:

- Return core order data only, `shippingEstimate.availability=UNAVAILABLE`.
- Return an error on endpoints requiring a mandatory estimate.
- Expose historical data **via a published historical field/endpoint**, without presenting it as the current estimate.

**Never silently extend TTLs when a dependency is down for hours** if doing so alters the freshness guarantee consumers rely on.

### 6.4. Distinguish Three Timestamps

| Timestamp | Meaning | Can they differ? |
|---|---|---|
| `observedAt` or `asOf` | When the authoritative source confirmed the value | Yes |
| `cachedAt` | When the server wrote that entry into cache | Yes |
| `servedAt` | When the server generated the fallback response | Yes |

If a service received carrier data at 09:00, cached it at 09:01, and served a fallback at 09:03, **never set `asOf=09:03` just because the response was served then**. A fresh timestamp on old data is a subtle way to mislead.

### 6.5. Cache-Control, ETag, and Consistency

HTTP caching and application caching are two separate layers. Responses carrying `Cache-Control: private, no-store` as in these examples intentionally restrict storing final HTTP responses; that does not forbid the server from **maintaining** an internal policy-managed historical store.

If an API actively allows HTTP caching, account for `max-age`, `stale-while-revalidate`/`stale-if-error` where applicable, `Vary`, authorization, and payload sensitivity. HTTP mechanisms serving stale responses **do not replace business freshness metadata** when consumers need to know whether a value is live or historical.

**ETag/`304 Not Modified` does not bypass authorization.** When read access to an order is revoked, the API must never use old caches or validators as license to keep serving data.

## 7. Never Replace UNKNOWN with 0, false, Empty Strings, or Empty Lists

### 7.1. Why Are Default Values Dangerous?

| Unverified real state | Misleading fallback | Wrong conclusion caller may draw |
|---|---|---|
| Unable to fetch inventory | `availableStock: 0` | Actually out of stock, halt sales |
| Unable to reach Payment API | `paid: false` | Customer has not paid, charge again |
| Unable to query shipment list | `shipments: []` | Order has no shipments |
| Unable to fetch shipping fee | `shippingFee: 0` | Free shipping |
| Unable to check permissions | `isAuthorized: true` | Allow unauthorized access |
| Unable to fetch exchange rate | `exchangeRate: 1` | Treat two different currencies as 1:1 |
| Unable to read carrier status | `delivered: false` | Not delivered yet, even if already delivered |
| Unable to reach user profile | `name: ""` | Blank name is valid data rather than an error |

Similarly, `null` **is still insufficient** if the contract uses it for both "unset" and "unable to look up." Separate semantics using machine-readable status fields or return an error.

### 7.2. Designing a Stateful Data Type

A conceptual model:

```text
Known(value, asOf, source)
NotSet(reason)
Stale(lastKnownValue, asOf, freshnessPolicy)
Unavailable(reasonCode)
UnknownOperation(operationId, reconciliationState)
```

Each variant carries its own **distinct meaning**. In JSON, represent this as a discriminated union keyed on `availability`:

```json
{
  "availability": "UNAVAILABLE",
  "reasonCode": "UPSTREAM_TIMEOUT"
}
```

or:

```json
{
  "availability": "AVAILABLE",
  "value": 150,
  "asOf": "2026-11-27T09:00:00Z",
  "source": "INVENTORY_API"
}
```

These two objects are **valid JSON variants of a hypothetical API**; not every field appears in every variant. When `availability=UNAVAILABLE`, never attach `value=0` just to satisfy a poorly designed schema.

### 7.3. Illustrative JSON Schema Enforcing State Variants

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "oneOf": [
    {
      "type": "object",
      "additionalProperties": false,
      "required": ["availability", "value", "asOf", "source"],
      "properties": {
        "availability": {"const": "AVAILABLE"},
        "value": {"type": "integer", "minimum": 0},
        "asOf": {"type": "string", "format": "date-time"},
        "source": {"type": "string", "minLength": 1}
      }
    },
    {
      "type": "object",
      "additionalProperties": false,
      "required": ["availability", "reasonCode"],
      "properties": {
        "availability": {"const": "UNAVAILABLE"},
        "reasonCode": {"type": "string", "minLength": 1}
      }
    },
    {
      "type": "object",
      "additionalProperties": false,
      "required": ["availability", "value", "asOf", "source"],
      "properties": {
        "availability": {"const": "STALE"},
        "value": {"type": "integer", "minimum": 0},
        "asOf": {"type": "string", "format": "date-time"},
        "source": {"type": "string", "minLength": 1}
      }
    }
  ]
}
```

This schema models **a non-negative integer field**, not every estimate type. Shipping contracts would use a timestamp/duration `value` or custom structure. Under JSON Schema Draft 2020-12, `format: date-time` may act merely as an annotation unless format assertion is enabled; enforce date-time validation with properly configured validators.

Schemas can prevent an **`UNAVAILABLE` response from declaring `value`**, yet cannot verify that `AVAILABLE` data genuinely came from an authoritative source or is fresh enough. That requires domain rules and system tests.

## 8. Where Is the Boundary for Fallbacks on Write Operations?

### 8.1. Informational GET Differs from Side-Effecting POST

A `GET` fetching supplemental info can use published caches. A `POST` charging money, reserving stock, or buying a shipping label **mutates external state** and can suffer **committed yet response lost**.

Example:

```mermaid
sequenceDiagram
    participant C as Orders API
    participant P as Payments API
    participant D as Payment DB
    C->>P: POST /payments with intent X
    P->>D: Persist payment PAY-731
    D-->>P: COMMIT succeeded
    P--xC: Response lost, Orders times out
    Note over C,P: Orders does NOT know if funds were captured
```

Here, the fallback **cannot** be:

```json
{"paymentStatus": "FAILED", "paid": false}
```

because the payment API may already have succeeded. That kind of fallback makes users click "Pay again," causing duplicate transactions.

### 8.2. Safer Behavior When Outcomes Are Unclear

Depending on the integration contract:

1. Keep a **stable business intent ID / idempotency key** from the initial request.
2. Query `paymentId` or operation status via the reliable reconciliation mechanism published by the provider.
3. If retries are guaranteed safe, send **the same key and same intent** within retry/deadline limits.
4. If proof is lacking, maintain **UNKNOWN/RECONCILING** state and require reconciliation; never flip arbitrarily to `FAILED` or `SUCCEEDED`.
5. Never create a second payment just to "replace" one whose outcome is unclear.

**Open circuit breakers, timeouts, or `503` do not roll back payments.** They describe what the caller observed, not proof that external systems skipped execution.

### 8.3. Return 202 Only When the Task Is Truly Accepted

If Orders API can **durably persist** a shipment-creation request to a queue/job and provides status lookup, it can use:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/OP-731

{
  "operationId": "OP-731",
  "status": "PENDING",
  "statusUrl": "/v1/operations/OP-731"
}
```

`202 Accepted` states the request **was accepted for processing**, without claiming it succeeded. `Location`/`statusUrl` here are API conventions, not mandatory fields for every `202`.

If the job **was not successfully persisted** or vanishes on server restart, returning `202` just to look "available" is wrong. An API returning success while losing the job in a queue breaks the contract.

## 9. Choosing HTTP Statuses When Full Results Cannot Be Provided

### 9.1. One Status Does Not Tell Every Detail

| Situation | Suitable response option per example contract | What must be understood |
|---|---|---|
| Core data retrieved; secondary data has clear status | `200 OK` | Representation allowed to degrade |
| Cached data within threshold with source/`asOf` | `200 OK` with `STALE` | Data not re-verified right now |
| Cannot satisfy endpoint requiring mandatory data | `503 Service Unavailable` | Temporarily unable to provide accurate result |
| Gateway/proxy missed upstream deadline | `504 Gateway Timeout` | Never infer upstream caused no side effects |
| Gateway/proxy received invalid upstream response | `502 Bad Gateway` | Gateway-role error, not business 400 |
| Caller exceeded quota/rate limit | `429 Too Many Requests` | Throttled per caller policy |
| Request persisted for later processing | `202 Accepted` | Not yet finished; has tracking contract |
| Resource absent after a **successful authorized** query | `404` or `200 data: []` per detail/collection | Never equate with "dependency failed" |
| Authenticated yet lacking object permission | `403` or masked `404` | Never fall back to skipping authorization |
| Dependency succeeded yet resource state conflicts | `409 Conflict` may fit | Not an infra error; do not blindly retry |

When an endpoint cannot fulfill its **core purpose**, returning `503` is more honest than a fake `200`. Yet **there is no universal rule** saying "dependency failure must return 503": failure of optional data can be expressed inside `200` if the contract clearly says so.

### 9.2. Why Not Use 206 to Report "Missing a Few Fields"?

`206 Partial Content` belongs to HTTP **range requests** (returning a requested byte or unit range of a representation), not missing fields caused by dependency failures. Likewise, `207 Multi-Status` is defined in WebDAV; do not repurpose it for "partial JSON success" unless intentionally building a specialized contract with clear semantics.

**Business payload completeness** should be expressed via **intentional schemas and metadata**, not by picking an HTTP status just because its name contains "partial."

### 9.3. Standardized Error Example

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 10
X-Request-Id: req-7731

{
  "type": "https://api.example.test/problems/temporary-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "REQUIRED_DEPENDENCY_UNAVAILABLE",
  "detail": "Temporarily unable to provide the requested result.",
  "requestId": "req-7731"
}
```

`code`/`requestId` are illustrative API extensions. `Retry-After: 10` hints at waiting 10 seconds; **it does not guarantee** retries then will succeed nor confirm a previous write never ran.

Never put internal hostnames, stack traces, secrets, or unauthorized object IDs into error responses to aid debugging.

### 9.4. Do Not Return `200` Just to Make SLOs Look Good

Suppose a search API keeps returning `200` with `data: []` whenever the search backend breaks. Dashboards counting HTTP 5xx look "green," yet consumers think the catalog is empty. This is **false success**: system charts look better while **business decision quality worsens**.

Reliability metrics must separate **successful full**, **successful degraded**, **fallback rejected**, **required dependency unavailable**, and **operation unknown**; never lump all 2xxs into one "success" bucket.

## 10. How Do API Consumers Use Fallbacks Correctly?

### 10.1. Clients Must Not Ignore Data Availability States

Client-side pseudocode:

```text
order = GET /v1/orders/ORD-5831

displayOrderCore(order)

switch order.shippingEstimate.availability:
    case "AVAILABLE":
        showEstimate(order.shippingEstimate.estimatedDeliveryAt)
    case "STALE":
        showEstimateWithLastUpdatedNotice(
            order.shippingEstimate.estimatedDeliveryAt,
            order.shippingEstimate.asOf
        )
        disableActionsRequiringLiveEstimate()
    case "UNAVAILABLE":
        showTemporaryUnavailableNotice()
        disableActionsRequiringLiveEstimate()
    case "NOT_SET":
        showNoEstimateAssignedNotice()

if actionRequiresConfirmedShippingEstimate:
    requireFreshConfirmedValueOrStop()
```

This is pseudocode. Consumers must define **which actions** only need reference info, which require verified data, and handle unfamiliar new enum values fail-safely.

### 10.2. Why Use Machine-Readable State Names?

A client should never parse:

```json
{"message": "Shipping system is slow, please retry"}
```

searching for the word "slow" to decide whether checkout proceeds. Prose gets translated, reworded, or stuffed with support hints. Instead, use stable codes:

```json
{
  "availability": "UNAVAILABLE",
  "reasonCode": "SHIPPING_PROVIDER_TEMPORARILY_UNAVAILABLE"
}
```

Responses can carry `message` for UI display, while **code and availability form the logic contract**, alongside HTTP status.

### 10.3. Do Not Blindly "Try Another API" Without Knowing Permissions and Data Match

When the primary API fails, clients must not unilaterally call another endpoint or vendor and treat responses as equivalent merely because JSON schemas match. A backup source might have:

- Different authorization rules or disallowed data exposure.
- Different price units, timezones, geographic scopes, or rounding rules.
- Asynchronous states or weaker consistency guarantees.
- Mismatched resource IDs.
- Different retry and idempotency semantics.

Backup paths must be **published and proven semantically equivalent by the provider**, not just JSON-format compatible.

## 11. Fallbacks Must Never Cross Authorization and Privacy Boundaries

### 11.1. Cache from When Access Existed Is Not a Permanent License

Suppose carrier `CAR-17` was once assigned shipment `SHP-9027` and authorized to view the delivery address. Later, the order is reassigned to another carrier. When Orders API cannot reach the authorization service, old cache entries still contain that shipment's address.

**Invalid fallback:**

```text
if authorizationServiceUnavailable:
    return cachedShipmentById(shipmentId)
```

This rule ignores that access was revoked. Worse, a cache keyed only by `shipmentId` can serve tenant A's data to tenant B if cached entries are shared across scopes.

**Separate two verification layers:**

1. **Data retrieval:** what value does the cache hold, from where, and when was it updated?
2. **Disclosure permission:** is the current principal authorized to view that resource and those fields?

Fresh data **must still not be returned** if authorization fails. A properly signed token **is not enough** to grant access to every order/shipment when policy depends on current assignment or tenant.

### 11.2. Controlled Policy Caching Cases

Some systems publish **short-TTL authorization decisions, invalidation, or bounded security envelopes**; not every authorization outage forces shutting down all functions. Yet to do this safely, prove:

- Cached decisions bind `principal + resource + action + tenant`, not just broad roles.
- Policies have expiration/revocation mechanisms and acceptable risk windows.
- Membership/assignment changes propagate per commitment.
- Sensitive actions never rely on overly stale decisions.
- No bypass exists when the policy cache misses or errors.

Without proof of authorization, **never fall back to allow-all**. Return a safe contracted error, allow only features not needing that permission, or use a separately vetted path.

### 11.3. Degraded Responses Must Still Protect Every Field

Even when a caller may read an order, they may **lack permission** to view phone numbers, full addresses, internal cost prices, or carrier history. If a fallback returns a cached object "richer" than normal responses, the system inadvertently escalates privileges.

```text
Wrong:
  GET from primary service -> project public fields by role
  Service fails -> return cachedDatabaseRow() // all fields, unprojected

Conceptually right:
  Verify current permissions per trusted policy
  Select data entry meeting freshness/provenance rules
  Apply field-level projection for current principal
  Return representation + clear degraded status
```

A fallback path must uphold **the same data-protection duties** as the primary path, never acting as an "emergency mode" that skips security checks.

### 11.4. Do Not Let Fallback Metadata Leak Forbidden Resources

A response might withhold shipment details yet accidentally leak existence via:

- `totalCount` or facets computed across tenants.
- `reasonCode` like "shipment exists but belongs to TENANT-A."
- `asOf` or `source` containing unauthorized account/partner names.
- ETags or document download paths of restricted resources.
- Logs, traces, or cache errors visible to consumers.

When masking `403`/`404`, fallback data must remain consistent with that masking policy. **Never let caches or error bodies become side channels confirming existence** of forbidden resources.

## 12. Is a Fallback from Another Source Truly Equivalent?

### 12.1. Two Sources Returning Numbers Do Not Mean the Same Thing

An integration team might consider:

```text
Real-time Shipping API fails
  -> predict with internal model
  -> read last month's shipping average
  -> use another carrier's delivery schedule
```

All can produce a valid timestamp, yet **none shares the same meaning** as an ETA confirmed by the assigned carrier. Without disclosing source and reliability, consumers mistake an **estimate** for a **commitment**.

| Value | Source | Allowed use | Must not claim |
|---|---|---|---|
| Carrier-confirmed ETA | Active Shipping API | Display and carrier-permitted uses | Never assume guaranteed on-time delivery |
| 3-minute cached ETA | Prior carrier lookup | Informational display per freshness contract | Never call real-time |
| Internally predicted ETA | Statistical model | Labeled prediction hint | Never call carrier-confirmed ETA |
| ETA from another carrier | Different service/route | Use only with explicit mapping/approval | Never substitute for an assigned shipment |
| Default timestamp | Hardcoded or zero value | Usually **unsuitable** as ETA | Never present as real data |

### 12.2. Attributes That Must Match Before Switching Sources

**Schema equivalence** is only the starting line. Check:

1. **Field definitions:** gross vs. net price, ETA vs. SLA deadline?
2. **Units and timezones:** VND vs. USD, seconds vs. milliseconds, UTC vs. local time?
3. **Entity scope:** same `orderId`/`shipmentId`, same tenant, and carrier assignment version?
4. **Authority:** is the backup allowed to attest to that kind of data?
5. **Freshness/consistency:** observation lag, update versions, read-after-write?
6. **Permissions:** is data cleared for sharing between the two systems?
7. **Error representation:** could the secondary encode "unknown" as `0`/`false`?
8. **Cost impacts:** does switching providers incur charges or unintended side effects?

If any critical condition fails, tag the data with a **distinct source and confidence label** or reject it as a fallback.

### 12.3. Data-Sync Fallbacks Differ from UI Fallbacks

A dashboard can show "reference price updated 2 minutes ago." Yet a synchronization job needing **zero missed records** cannot read stale data and conclude "nothing changed."

Example list export API:

```json
{
  "data": [],
  "nextCursor": null,
  "hasMore": false
}
```

If the server returns this merely because Search API failed, a sync consumer may **mark sync complete**, skipping all unloaded records. Proper handling requires a temporary error, incomplete-query status, or an alternative source with equal completeness guarantees.

**Data good enough for UI display is not automatically good enough for automated decisions or sync.**

## 13. Consistency Levels and Source Timing Affect Fallbacks

### 13.1. Read-After-Write and Replica Lag

Suppose an order was just updated to `CANCELLED` in the primary database. For a few seconds, a read replica or cache still shows `CONFIRMED`. If the primary read fails and the API falls back to the replica, a user sees stale state.

This can be acceptable on a read-only screen if the contract **declares eventual consistency and freshness**, yet disastrous if used to **authorize shipping, capture funds, or grant access**.

An API must define:

- Which actions require **read-your-writes** or latest state.
- Which fields may be served from replicas/caches.
- Whether reliable `version`, `updatedAt`, or `asOf` values can be attached.
- When required freshness is unmet, whether the server rejects rather than silently downgrading.
- Whether an **authoritative** lookup path exists for business decisions.

### 13.2. Do Not Mix Multiple Snapshots into a Fake Consistent State

Suppose Orders API fetches:

```text
Order DB (v12): status=CANCELLED
Shipping cache (v8): shipmentStatus=IN_TRANSIT
Payment cache (v9): paymentStatus=PENDING
```

Data from different points in time can be **mutually inconsistent**. If the API merges them and reports an aggregate `READY_FOR_DISPATCH`, it violates business invariants.

For multi-part responses:

- Separate **source values** from **aggregate decisions**.
- Compute aggregate decisions only when versions/conditions suffice.
- Otherwise, use `UNKNOWN`/`UNAVAILABLE` or return an appropriate error.
- If per-part freshness metadata exists, never stamp a single new `asOf` hiding differing ages across parts.

### 13.3. Circuit Breakers Do Not Authorize Using Old Data

A circuit breaker tripping `Open` stops sending new calls to a failing dependency, yet **does not make the business decision** about which cache is safe to serve.

```mermaid
flowchart LR
    A["Request needs secondary data"] --> B{"Circuit breaker allows primary call?"}
    B -->|"Yes"| C["Call primary with deadline"]
    C -->|"Success"| D["Return verified data"]
    C -->|"Error/timeout"| E["Evaluate fallback policy"]
    B -->|"No"| E
    E --> F{"Alternative meets auth, freshness & semantics?"}
    F -->|"Yes"| G["Return alternative, mark clear status"]
    F -->|"No"| H["Mark UNAVAILABLE or return error"]
```

Breakers **do not verify** freshness, permissions, completeness, or write outcomes. Neither do bulkheads or concurrency limits replace those duties.

## 14. Designing Fallbacks So Incidents Do Not Become Overloads

### 14.1. Fallbacks Also Consume Resources

An easy-to-make mistake:

```text
Primary Search API overloaded
  -> fall back to SQL LIKE across entire database
  -> every request runs a full table scan
  -> Orders DB overloads too
```

The fallback appears to avoid search errors, yet **spreads the outage to a vital system**. Backup paths must be evaluated for their own **cost, timeouts, concurrency, and resource scope**.

### 14.2. Useful Controls

| Control | Why needed in fallbacks |
|---|---|
| **Overall deadline** | Backup path must not consume time beyond remaining budget after primary timeout |
| **Concurrency limit** | Prevent every request from running expensive alternative logic together |
| **Bulkhead** | Preserve capacity for essential operations when fallbacks are busy |
| **Dedicated circuit breaker** | If backup source also fails, stop futile calls |
| **Rate limit/quota** | Keep one consumer from exhausting bounded backup resources |
| **Meaningful cache TTL** | Never extend staleness beyond business-approved limits |
| **Retry budget** | Prevent requests failing primary from infinitely bouncing between retry and fallback |
| **Load shedding** | Reject a controlled fraction of requests instead of letting all time out |

### 14.3. Avoid Circular Fallbacks

A flawed configuration:

```text
Service A fails -> calls Service B
Service B fails -> calls Service A
```

When two systems treat each other as backups, they create call loops that take down both. Manage **dependency graphs, fallback depth, and stop rules**, never bouncing requests around simply to "boost success rate."

### 14.4. Fallbacks Must Not Exceed the Parent Request's Deadline

Suppose the client sets a 2-second deadline. Primary times out after 1.8 seconds, leaving 0.2 seconds. The fallback needs at least 1 second to read from another source. **Starting a fallback with insufficient time left** only adds load while failing to reach the client on time.

A better option is returning an **early, clear temporary error**, or returning partial verified data if the contract allows and serialization/egress still fit before deadline.

## 15. Server Pseudocode: Verifying Preconditions Before Falling Back

Consider `GET /v1/orders/{id}`, where Shipping ETA is optional and order core from Orders DB is mandatory. The illustrative API caps display estimate caching at **5 minutes** and forbids cached values for payment/reservation decisions.

```text
function getOrder(orderId, principal, deadline):
    authenticate(principal)
    order = readOrderInAuthorizedScope(orderId, principal)
    if order not accessible:
        return authorizedNotFoundOrForbidden()

    core = projectAllowedOrderFields(order, principal)
    estimate = null

    if remainingTime(deadline) >= MIN_SHIPPING_LOOKUP_BUDGET:
        result = tryShippingLookup(
            order.shipmentId,
            timeout = remainingDependencyBudget(deadline),
            withCircuitBreaker = true,
            withConcurrencyLimit = true
        )
        if result.success and result.matchesShipmentAndTenant:
            estimate = Available(
                value = result.estimatedDeliveryAt,
                asOf = result.authoritativeObservationTime,
                source = "CARRIER_ESTIMATE"
            )

    if estimate is null:
        cached = readCachedEstimate(order.shipmentId)
        if cached exists
           and cached.isAuthentic
           and cached.matchesCurrentShipmentAndTenant
           and cached.age <= DISPLAY_ONLY_MAX_AGE
           and currentAuthorizationAllows(principal, order, "read-estimate"):
            estimate = Stale(
                lastKnownValue = cached.estimatedDeliveryAt,
                asOf = cached.authoritativeObservationTime,
                source = "LAST_KNOWN_CARRIER_ESTIMATE"
            )
        else:
            estimate = Unavailable("SHIPPING_PROVIDER_TEMPORARILY_UNAVAILABLE")

    return 200 with:
        core
        shippingEstimate = projectAllowedEstimate(estimate, principal)
```

This is **responsibility pseudocode**, not a complete implementation. Each step must ensure:

- **Never return order core** if authorized retrieval fails; missing core is not a degraded success.
- Cached data matches the exact shipment/tenant and passes current authorization checks.
- If Shipping API returns data for a different shipment/tenant, never accept it as success.
- If `asOf` comes from an external source, verify and normalize timezones.
- Timeouts, circuit breakers, and concurrency limits honor the total deadline.
- Not every request needs an `estimatedDeliveryAt`; cancelled orders may omit estimates by policy.
- Responses must **follow the contract schema**, never returning arbitrary shapes forcing clients to guess.

### 15.1. Pseudocode for Endpoints Requiring Fresh Data

```text
function getRequiredFreshShippingEstimate(orderId, principal, deadline):
    authenticateAndAuthorize(principal, orderId, "read-shipping-estimate")
    result = tryShippingLookupWithBudget(orderId, deadline)

    if result.success and result.meetsFreshnessContract:
        return 200 with verifiedEstimate(result)

    if result.isDefinitiveBusinessNotFound:
        return businessNotFoundAccordingToContract()

    return 503 REQUIRED_DEPENDENCY_UNAVAILABLE
```

There is no branch for "return expired cache just to populate the field." **The same dependency may permit fallback on endpoint A yet forbid it on endpoint B** due to differing purposes.

## 16. Monitoring: Separate Full, Degraded, and Failed Outcomes

If every `200` response counts as a complete success, the system can run in fallback mode all day unnoticed.

### 16.1. Metrics to Track

| Signal | Meaning |
|---|---|
| `response_mode = FULL / DEGRADED / ERROR` | Separate full service from intentional degradation |
| Rate of `availability = UNAVAILABLE / STALE` per field | Identify which secondary features lack data |
| `fallback_used` by dependency and source type | See reliance on caches, secondaries, or queues |
| Distribution of `now - asOf` | Measure true age of served data |
| Fallbacks rejected due to auth/freshness | Confirm safety policies are active |
| `503` count when required dependencies fail | Measure core contract breaches |
| `UNKNOWN/RECONCILING` operation count | Track unclear writes |
| Retry rate, backlog, backup path concurrency | Catch fallbacks amplifying incidents |
| Rate of consumers using `STALE` data in forbidden actions | Detect business-level violations |
| Return-to-primary rate after recovery | Ensure fallback does not become permanent mode |

**Never optimize HTTP availability solely by returning 200 in every case.** Measure **answer quality and business task completion accuracy** too. An API holding 99.99% `2xx` while 50% of delivery estimates read `UNAVAILABLE` causes major impact despite a "green" dashboard.

### 16.2. Keep Sensitive Data Out of Metadata and Logs

Logs should include request IDs, fallback types, dependencies, error codes, and normalized data-age buckets, while omitting:

- Access tokens, API keys, signed URLs.
- Full delivery addresses, phone numbers, or payment payloads.
- Unnecessary private cache contents.
- Stack traces, internal hostnames, or secrets in public responses.

`source` and `reasonCode` should be **stable public values revealing neither internal topology nor other tenants**. Monitoring systems also need proper access control and retention.

### 16.3. Re-Evaluate After Dependency Recovery

Once Shipping API recovers:

1. Verify breakers/timeouts return to normal.
2. Confirm `STALE`/`UNAVAILABLE` response rates drop back to baseline.
3. Verify fresh data carries valid versions and `asOf` timestamps.
4. End any emergency cache-TTL extensions previously approved.
5. Reconcile unclear operations; never leave `UNKNOWN` states forgotten.
6. Check whether consumers fed degraded data into unsuitable decisions.

Recovery is not just "the endpoint returns 200 again"; it is **restoring data completeness and trustworthiness**.

## 17. Testing Matrix for Valid vs. Misleading Fallbacks

Testing must verify more than **JSON schema validity**. Simulate source outages, cache ages, permission revocations, lost responses, and side effects, checking **whether consumers receive the right meaning**.

| Code | Condition | Expected |
|---|---|---|
| F01 | Orders DB and Shipping API both healthy | `200`, accurate core data, estimate `AVAILABLE` |
| F02 | Shipping fails, estimate is optional | `200`, accurate core, `availability=UNAVAILABLE` |
| F03 | Shipping fails, 3-min cache within 5-min cap | `200`, `STALE`, cached value and real `asOf` |
| F04 | Shipping fails, 45-min cache past cap | Do not serve cache as a valid estimate |
| F05 | Shipping fails, cache belongs to another shipment | Never serve cross-shipment data |
| F06 | Shipping fails, cache belongs to another tenant | No leak; check authorization before using cache |
| F07 | Principal's permission just revoked | Never use old cache to bypass authorization |
| F08 | Orders DB fails, no core data | Never return `200` "order confirmed" with fabricated data |
| F09 | Real-time Shipping endpoint lacks compliant fallback | `503`/appropriate temporary error |
| F10 | Shipping API confirms "no ETA assigned" | `NOT_SET`, never merged with `UNAVAILABLE` error |
| F11 | Inventory API times out | Never return `availableStock=0` as known inventory |
| F12 | Payment API times out | Never return `paid=false` as unpaid |
| F13 | Search API fails | Never return `data=[]`/`totalCount=0` as successful search |
| F14 | Query succeeds with genuinely zero matches | Return normal empty list per contract |
| F15 | Cached estimate has old `asOf` yet response built now | Preserve true `asOf`, never "refresh" timestamp falsely |
| F16 | Cached data mismatches current order/carrier version | Do not use if consistency policy unmet |
| F17 | Fallback is a predictive model | Labeled `PREDICTED`/source per contract; never claim carrier-confirmed |
| F18 | Secondary API uses different unit or timezone | Convert accurately or reject; never present wrong values |
| F19 | Fallback returns object with more fields than primary | Field-level projection still enforces permissions |
| F20 | Response includes `Cache-Control`/ETag | Never let private cache be shared outside authorized scope |
| F21 | Authorization dependency fails | Never switch to allow-all |
| F22 | Payment POST commits, response lost | Outcome stays unknown until reconciled; no second charge |
| F23 | Retry payment with valid idempotency key | No duplicate created within provider commitment |
| F24 | Server returns `202` for async work | Durable job/operation exists, status queryable |
| F25 | Queue fails before persisting job | Never return fake `202` |
| F26 | Service returns `503` and `Retry-After` | Client runs bounded retries, never assumes POST uncommitted |
| F27 | Search falls back to full SQL scan under load | Concurrency/budgets protect Orders DB and deadlines |
| F28 | Primary recovers, many clients retry together | No uncontrolled retry storm |
| F29 | API returns `200` with `STALE` | Metrics log degraded success, not counted as full |
| F30 | `UNAVAILABLE` yet consumer uses `null` as delivery date | Contract/client tests prevent invalid action |
| F31 | Core record cancelled yet Shipping cache shows old ETA | Never infer "order still shipping" from conflicting snapshots |
| F32 | Circuit breaker open | Apply fallback only after business preconditions pass |
| F33 | Fallback source also times out | No circular calls, respects deadline, returns valid error |
| F34 | Hiding errors with `206 Partial Content` for incomplete JSON | Never abuse 206 outside HTTP Range semantics |
| F35 | New schema version adds availability enum value | Client does not treat unfamiliar value as AVAILABLE |

### 17.1. Business-Level Testing: Check More Than Status

For a degraded response, verify:

1. **Is order core real and authorized?**
2. **Is the missing field unset or irretrievable?**
3. **Do `asOf` and source reflect the actual data served?**
4. **Are use-case time/TTL limits honored?**
5. **Did any write operation charge money, reserve stock, or send email inaccurately described by the response?**
6. **Does fallback leak data or overload another dependency?**
7. **Do clients read availability/HTTP status to act properly?**

Testing only "when Shipping fails, status is still `200`" **is insufficient**, since a server could return `200` with a fabricated ETA. Testing only `503` is also insufficient without checking whether the server **executed a write before failing**.

### 17.2. Gherkin Scenarios

```gherkin
Feature: Fallback preserves Orders API semantics

  Scenario: Secondary data missing while order core remains reliable
    Given order ORD-5831 exists and caller has read permission
    And Shipping API times out
    And no cache entry meets the freshness policy
    When caller sends GET /v1/orders/ORD-5831
    Then API returns 200 with verified order core data
    And shippingEstimate.availability equals UNAVAILABLE
    And no fake default delivery timestamp is present

  Scenario: Use cached estimate with valid provenance and age
    Given cache for this exact shipment was carrier-verified at 09:00 UTC
    And the contract allows display caching up to 5 minutes
    And Shipping API fails at 09:03 UTC
    When an authorized caller retrieves the order
    Then API may return the estimate with availability equal to STALE
    And asOf remains 09:00 UTC
    And the consumer does not use that value for real-time-required actions

  Scenario: Never disclose another tenant's data during fallback
    Given tenant A has a private shipment cache
    And tenant B lacks permission to read A's shipment
    And the primary source service is unavailable
    When tenant B calls for tenant A's shipment
    Then API does not return tenant A's cached data
    And does not use cache to bypass permission checks

  Scenario: Unclear payment outcome is never faked as failed
    Given Payments API may have committed transaction PAY-731
    And the transaction response was lost before reaching Orders API
    When Orders API handles the timeout and applies fallback policy
    Then API never asserts paid equals false with certainty
    And never initiates a second payment solely due to request timeout
    And maintains a reconciliation state per the integration contract

  Scenario: Unpersisted work must not be reported as accepted
    Given the job queue is unavailable
    When caller requests asynchronous task processing
    Then API does not return 202 for an unpersisted job
    And returns a contracted error so the caller can decide next steps
```

## 18. Common Design Mistakes and Fixes

| Misleading design | Why wrong | Acceptable design |
|---|---|---|
| Shipping error → default ETA "tomorrow" | Claims false precision for missing data | `UNAVAILABLE` or separately labeled prediction |
| Inventory error → stock `0` | Confuses "unknown" with "out of stock" | Error for stock-requiring ops, or unknown availability |
| Payment error → `paid=false` | Funds may already be captured | Unknown state, idempotency, and reconciliation |
| Search error → `data=[]` | Consumer thinks query matched nothing | Proper error, no fake empty list |
| Old cache → `asOf=now()` | Fakes freshness | Preserve actual observation timestamp |
| Skip authorization when auth dependency fails | Unauthorized data leak | Deny access without sufficient proof |
| Always serve cache when present regardless of use case | Old data may break business actions | Freshness policy by data type and operation |
| Use secondary with matching schema yet different meaning | Mixes confirmed ETA with predicted ETA | Record source, verify semantic equivalence |
| Fallback GET via unbounded full DB scan | Takes down still-healthy DB | Limits, circuit breaker, concurrency, and deadlines |
| `202` without persisting job | Task vanishes while consumer believes accepted | Return 202 only when durably stored with status |
| Return `206` for JSON missing fields | Misuses HTTP range response semantics | Use availability/degradation contract or error |
| Mix full and degraded `200` into one SLO | Hides real data-loss rate | Segment metrics by completeness |
| Client auto-retries POST with new key | Risk of duplicate side effects | Preserve intent and reconcile |
| Per-tenant fallback yet cache keyed only by ID | Data leaks across tenants | Current auth, scoped cache, and field projection |
| Return old data whenever breaker is Open | Breaker does not approve auth/freshness | Evaluate fallback policy independently |

## 19. Exercise: Choosing Fallbacks for Four Features During Peak Hours

Suppose on **2026-11-27**, a sales platform observes:

- **Shipping API:** intermittent `503`; latest cached estimate has `asOf` 4 minutes ago.
- **Inventory API:** timing out; latest cached stock shows `availableStock=12` from 20 minutes ago.
- **Payments API:** `POST /payments` may have been processed; gateway returns `504`.
- **Notification queue:** cannot enqueue jobs, while sending email is a secondary step after order creation.

Hypothetical contract:

| Feature | Guarantee to uphold |
|---|---|
| Order view | Order core must be accurate; display estimate may cache up to 5 minutes if labeled |
| Reserve stock | Requires reliable stock decision at write time; never use 20-minute-old cache |
| Payment | Never double-charge; outcome after timeout may be unknown |
| Send email | Handled asynchronously, yet job must be durably persisted before reporting accepted |

**Analysis prompts:**

1. For `GET /orders/{id}`, can the 4-minute-old cached estimate be used? Which fields must the response carry?
2. If the client uses that estimate to **promise 24-hour delivery**, is the fallback still valid? Why?
3. If the cached estimate was recorded for a shipment before its carrier changed, what relation must be checked?
4. When Inventory API times out, why is `availableStock=12` from 20 minutes ago insufficient to reserve stock?
5. If developers return `availableStock=0` to be "safer," what might consumers misinterpret?
6. Gateway returns `504` on payment POST. Does the client know the transaction was not recorded?
7. If Payments API lacks idempotency, can the client auto-retry the same body endlessly? What reconciliation is needed?
8. Notification queue cannot accept jobs; may Orders API return `202` "email is being sent"?
9. If email is optional for order creation, how should the contract separate **order created** from **notification not yet sent**?
10. Why is `200 {"data": []}` wrong when the order list fails, yet valid when the query succeeds with genuinely zero orders?
11. When using a secondary provider to forecast shipping fees, which currency, source, and permission checks are needed?
12. If ops only watches `2xx` rates, what metrics are needed to spot continuous fallback mode?
13. If cached data belongs to tenant A while caller is tenant B, why does a fresh `asOf` not make it eligible?
14. Total deadline is 2 seconds. After primary times out at 1.9 seconds, should a 1-second fallback run? What options are more honest?

### 19.1. Suggested Answers

**Q1–3:** A 4-minute cache fits **informational display** if the contract permits up to 5 minutes, data matches shipment/tenant, and caller remains authorized. Include `availability=STALE`, real `asOf`, and source. If the consumer turns it into a **commitment**, accuracy requirements changed; use a contract-verified authoritative source or reject/wait properly.

**Q4–5:** Stock may have changed. Returning 12 as live or substituting 0 both emit **unverified numbers**, causing bad reservations or needless rejections. Never base reservations on unguaranteed cache.

**Q6–7:** `504` is only a gateway timeout; the payment transaction **may have committed**. Keep the same intent, idempotency key if contracted, look up outcomes from a trusted source, and reconcile when unclear; never open a new transaction.

**Q8–9:** Never return `202` if the job was not persisted. An order-creation response can confirm **order created**, alongside a distinct email status `UNAVAILABLE/PENDING` if contract and reality allow; never pretend the email was queued or sent.

**Q10–14:** Empty is accurate only when the result set is known empty; secondaries must match semantics and permissions; metrics must split full/degraded/stale; fresh cache from the wrong tenant is **invalid**. Near deadline expiry, do not launch a fallback that cannot finish on time.

## 20. Testable Fallback Design Checklist

1. **Define endpoint purpose:** informational lookup, mandatory query, state update, or side-effecting write.
2. **Separate core from optional data:** which missing fields still fulfill the contract vs. require failing.
3. **Never fake success:** do not turn unknown into `0`, `false`, `[]`, empty strings, or unverified default timestamps.
4. **Distinguish NOT_SET/UNAVAILABLE/STALE/AVAILABLE:** use machine-readable schemas and codes whenever differences affect decisions.
5. **Identify authoritative sources:** verify which fallbacks match semantics, units, and usage rights.
6. **Clear freshness policy:** `asOf`, max age, versions, and permitted cache purposes.
7. **Never swap timestamps:** response serve time is not data observation time.
8. **Never bypass permissions:** tenant, principal, action, field projection, cache scope, and current authorization must all be verified.
9. **Never mask business failures with 2xx:** when mandatory data is missing, return safe errors or contracted operation statuses.
10. **Pick proper HTTP statuses:** `200` for valid degraded representations, `202` when durably accepted, `503` when temporarily unservable; never misuse `206` for missing fields.
11. **Keep writes safe:** timeouts/`5xx` do not prove rollback; apply idempotency, operation IDs, reconciliation, and retry budgets.
12. **Bound fallback costs:** deadlines, concurrency, queues, rate limits, circuit breakers, and avoid circular calls.
13. **Scope fallbacks by use case:** data adequate for UI display may be inadequate for payments, reservations, or full data sync.
14. **Measure degraded success separately:** never treat every HTTP `200` as full business quality.
15. **Preserve API compatibility:** availability enums/fields, response schemas, cache limits, and status rules are versioned contract parts.
16. **Fault-injection test:** slow/down dependencies, stale caches, lost responses, failed queue writes, and divergent secondary sources.
17. **Postcondition tests:** no fabricated data, no cross-tenant leaks, no double charges, no false job acceptance.
18. **Document for consumers:** docs/SDKs must distinguish full success, degraded, stale, unavailable, and unknown operations.

## 21. Summary

A **valid fallback** is not merely a trick to keep an API "returning something" when a dependency fails. It is a **contract-sanctioned alternative** that preserves truth about data, permission scope, freshness, provenance, and side effects. A `200` response can be valid when **optional information** is missing if it explicitly flags `UNAVAILABLE` or `STALE`; yet that same response misleads if consumers need confirmed data for payments, stock holds, or synchronization.

Conversely, **honestly returning `503`** is far more trustworthy than filling in `0`, `false`, `[]`, default timestamps, or expired cache. For writes, on timeouts or gateway errors, keep outcomes **unknown** and support idempotency/reconciliation rather than asserting success or failure without proof.

Good design starts with the question **"What is the client allowed to conclude from this response?"** When every fallback has clear scope, freshness conditions, permission checks, error models, and tests, integrated systems can degrade cleanly during outages **without distorting business meaning, leaking data, or driving decisions off fabricated information**.
