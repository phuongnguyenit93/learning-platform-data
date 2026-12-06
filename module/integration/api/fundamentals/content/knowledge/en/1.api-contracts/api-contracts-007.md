# Hiding Implementation Details and Reducing Coupling Between Parties

## 1. Why Must an API Establish a Boundary Between Systems?

Suppose a sales system needs to verify sellable stock before accepting an order. The warehouse department stores data in PostgreSQL; the sales department has its own application. An initial shortcut is granting the sales app direct query access to the `warehouse_stock` table:

```sql
SELECT sku, quantity_on_hand - quantity_reserved AS available
FROM warehouse_stock
WHERE sku = 'SKU-1042';
```

The requirement "check sellable stock" is met quickly. However, the sales app now knows the table name, column names, stock formula, database layout, and connection details for the warehouse system. If the warehouse migrates to another management system, splits tables, factors in in-transit stock, or alters reservation rules, the sales app risks breaking alongside it.

In the lesson **APIs as Communication Contracts Between Systems** of module `INTEGRATION_API_FUNDAMENTALS`, a primary purpose of an API is establishing a **stable boundary** between *provider* and *consumer*. The consumer asks about a **published business capability**; the provider decides independently which database, cache, queue, algorithm, or service fulfills it.

A good API **hides changeable implementation details** while **exposing enough behavior and conditions for the consumer** to integrate correctly.

## 2. What Is Information Hiding?

**Hiding implementation details** (information hiding) is a design principle: internal decisions likely to change should sit behind a stable interface rather than forcing other parties to depend on them. It is system-level *encapsulation*.

In the warehouse example, the API might publish:

```http
GET /v1/inventory/SKU-1042/availability HTTP/1.1
Host: inventory.example.org
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "sku": "SKU-1042",
  "availableToSell": 18,
  "unit": "item",
  "asOf": "2026-11-27T08:00:00Z"
}
```

Behind the API, the provider may compute `availableToSell` from multiple sources or a cache. The consumer only needs to understand its **meaning** and **data freshness**. The `asOf` field is an example that publishes the timestamp reflected by the inventory figure; only include this field if the provider can genuinely determine and uphold that meaning. `Cache-Control: no-store` is used here to illustrate disallowing HTTP response caching; it does not guarantee the underlying source data updates instantaneously.

Two connection models:

```mermaid
flowchart TB
    subgraph Direct["Direct coupling to internal details"]
        A["Sales app"] -->|"SQL, schema, DB details"| D[("Warehouse DB")]
    end
    subgraph Contract["Dependence on API contract"]
        B["Sales app"] -->|"GET /inventory/{sku}/availability"| API["Availability check API"]
        API --> S["Warehouse business rules"]
        S --> X[("DB / cache / warehouse system")]
    end
```

In the second model, the sales app knows the contract yet **does not know** which table stores the data or which programming language the provider uses. The provider is free to adjust internal architecture as long as it continues satisfying the committed contract.

### 2.1. What Should Be Hidden

| Internal Detail | Why Consumers Should Not Depend on It |
| --- | --- |
| Table names, columns, foreign keys, SQL queries | Storage structures frequently evolve for optimization or data migration. |
| Language/framework, class names, packages | Consumers should not have to compile or deploy with the provider's tech stack. |
| Microservice topology, internal call chains | Providers can split/merge services and reroute traffic. |
| Calculation algorithms, cache strategies | Can be optimized while preserving outputs and published constraints. |
| Queue topic names, internal jobs, state tables | Consumers should not need to understand internal orchestration and implementation layouts. |
| Internal hostnames, credentials, private operational rules | Tightly couples systems and can introduce security risks. |

**Intentional exceptions:** in an administrative API, infrastructure API, or specialized data service, some technical artifacts are themselves the *business domain* for the consumer. For instance, a schema management API may need to expose table names. The rule is not "ban all technical details," but **publish only what consumers genuinely need and commit to supporting**.

### 2.2. What Must Be Published Explicitly

Hiding internals does not mean turning the API into an opaque "black box." The API must clarify:

- **Business behavior:** `availableToSell` represents sellable stock as of what time, after subtracting reservations, and in what unit?
- **Request/response structure:** method, URL/path, query, headers, schema, data types, and nullable values.
- **Outcomes and errors:** what is returned when the SKU does not exist, data is temporarily unavailable, or the caller lacks permission?
- **Consistency and timing:** can data lag; if so, under what conditions is freshness committed?
- **Security and operations:** authentication, authorization, rate limits, timeouts, retries, pagination, and versioning policies where relevant.

**What may change** is how the provider implements it; **what consumers rely on** is the published semantics and behavior.

## 3. What Kinds of Coupling Does "Reducing Coupling" Actually Reduce?

In integration design, *coupling* is the degree to which one system must know about, assume, or change alongside another system. There are multiple dimensions of coupling:

| Coupling Dimension | Symptom in Direct Integration | How an API Improves It |
| --- | --- | --- |
| **Data structure** | Consumer uses provider's table/column names or ORM models. | Publish DTOs/schemas around stable business concepts. |
| **Technology** | Consumer needs internal libraries or the same framework. | Use agreed protocols/formats such as HTTP + JSON. |
| **Deployment** | Changing DB or splitting services breaks the consumer. | Keep the external interface intact; evolve architecture behind the API/gateway. |
| **Semantics** | Consumer has to compute the provider's business rules itself. | Provider exposes business operations and outcomes with clear definitions. |
| **Temporal** | Both systems must be online simultaneously. | Use asynchronous patterns when appropriate; define states and retries. |
| **Operational** | Consumer must know individual internal nodes and recovery steps. | Publish a stable address, error conditions, timeouts, limits, and recovery mechanisms. |

An API **does not eliminate coupling**: consumers still depend on field names, semantics, access permissions, service quality, and operational commitments. The objective is **shifting coupling from volatile internals to a governed contract**.

Coupling is only truly reduced if the provider can change internal decisions while the consumer keeps working correctly. If a response merely mirrors a database row verbatim, you may have swapped SQL for HTTP while **preserving full coupling to the internal schema**.

## 4. Design from Business Needs, Not Database Tables

### 4.1. A Design That Exposes Too Much

Suppose the backend returns a raw database row:

```json
{
  "inv_tbl_pk": 85771,
  "wh_id": 12,
  "qty_phys": 21,
  "qty_alloc": 3,
  "calc_mode": "V2_BATCH",
  "sync_job_id": 3399
}
```

The consumer has to know whether `qty_phys - qty_alloc` equals sellable stock, which `wh_id` values to aggregate, and what `calc_mode` implies. When the provider adds in-transit inventory, cycle counts, or quarantine warehouses, those assumptions break.

### 4.2. A Contract-Oriented Design

A representation tailored to consumer needs might be:

```json
{
  "sku": "SKU-1042",
  "availableToSell": 18,
  "unit": "item",
  "asOf": "2026-11-27T08:00:00Z"
}
```

Hypothetical contract semantics:

| Field | Published Meaning | Example Constraint |
| --- | --- | --- |
| `sku` | Product code used by partner for lookup. | Non-empty string. |
| `availableToSell` | Units currently eligible for order acceptance per warehouse rules. | Non-negative integer; **not** a reservation guarantee. |
| `unit` | Counting unit for the quantity. | `item` in this example. |
| `asOf` | Timestamp of data used to compute the result. | RFC 3339/ISO 8601 timestamp with timezone. |

This example strips technology details while retaining enough information for a sales decision. Notably, **checking availability is not equivalent to reserving stock**: two orders checking concurrently could both see 18 units before either places a hold. If the workflow must prevent overselling, the provider must expose a **concurrency-controlled reserve/order operation**.

### 4.3. Business-Oriented Naming and Preventing Internal Structure Leaks

The name `availableToSell` means more to consumers than `qty_phys_minus_alloc_v2`. Yet good naming alone is not enough: the contract must still define which orders count as "reserved," whether negative numbers are allowed, how stale data is handled, and whether responses vary by user permissions.

Do not return ORM entity classes directly out of convenience. Entities acquire internal attributes, rename columns, or contain sensitive fields. Maintain a **contract model (public DTO/schema)** and a mapping layer from internal models.

## 5. Provider–Consumer Boundary: Who Is Responsible for What?

```mermaid
sequenceDiagram
    participant C as Sales app
    participant A as Inventory API
    participant B as Warehouse logic
    participant D as Storage system
    C->>A: GET /v1/inventory/SKU-1042/availability
    A->>B: Look up sellability
    B->>D: Read data per current implementation
    D-->>B: Internal data
    B-->>A: Business outcome
    A-->>C: 200 + Contract JSON
```

| Provider Responsibilities | Consumer Responsibilities |
| --- | --- |
| Publish and maintain API semantics. | Call the agreed endpoint, method, and format. |
| Protect data and enforce access control. | Store, use, and protect its own credentials. |
| Map from internal models to public schemas. | Parse responses per schema; do not rely on undocumented fields. |
| Document errors, timeouts, limits, and consistency. | Handle errors, retries, and timeouts per the contract. |
| Manage compatible changes, versions, and migration notices. | Run integration tests when upgrading versions or switching environments. |

For instance, the provider can migrate from one database to two microservices while keeping `GET /v1/inventory/{sku}/availability` and the meaning of `availableToSell` intact. The consumer does not need to update just because the warehouse changed technology; however, the provider must continue meeting committed latency, error behavior, and data freshness.

## 6. What Does a Sufficiently Clear HTTP Contract Look Like?

This is a **hypothetical design example**, not a mandatory standard for every inventory service.

**Endpoint**

```text
GET https://inventory.example.org/v1/inventory/{sku}/availability
Authorization: Bearer <access-token>
Accept: application/json
```

**Preconditions:** caller has permission to read inventory; `sku` has valid format. **Postconditions:** request does not modify stock. Response returns sellable quantity at time `asOf` and does not hold stock for the caller.

**Success**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-1042",
  "availableToSell": 18,
  "unit": "item",
  "asOf": "2026-11-27T08:00:00Z"
}
```

**SKU Not Found**

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://inventory.example.org/problems/sku-not-found",
  "title": "SKU not found",
  "status": 404,
  "code": "SKU_NOT_FOUND"
}
```

The error format illustrates extending **Problem Details** (RFC 9457) with a stable `code`; `type` illustrates an error-documentation URI, not necessarily a live required destination. In a real product, publish real `type` and `code` values.

| Scenario | Possible HTTP Status | What Should the Consumer Do? |
| --- | --- | --- |
| Data retrieved successfully | `200 OK` | Read body, check `asOf` as needed. |
| SKU does not exist | `404 Not Found` | Display or handle business error; do not retry repeatedly. |
| Missing or invalid credentials | `401 Unauthorized` | Check authentication / token issuance mechanism. |
| Authenticated but insufficient permission | `403 Forbidden` | Do not automatically retry with the same credentials. |
| Rate limit exceeded | `429 Too Many Requests` | Honor `Retry-After` if present; slow down call rate. |
| Server or temporary dependency error | `503 Service Unavailable` | Bounded retry with backoff/jitter when appropriate. |

Not every error has to match this table; what matters is that the contract states clearly **which errors are recoverable** and **how they should be handled**. For create/state-changing requests, retries also depend on idempotency: resending a `POST` to create an order can create duplicate data if the API lacks a committed deduplication mechanism.

### 6.1. What Must Not Be Hidden: Consistency and Timing

An inventory lookup endpoint might serve cached data with acceptable lag. If consumers use it to decide whether to accept orders, the contract must state clearly whether this is an **advisory figure** or carries a specific freshness guarantee. Never advertise "real-time" if the implementation only syncs every few minutes.

If an operation is asynchronous, statuses can be published as follows:

```http
POST /v1/reservations HTTP/1.1
Host: inventory.example.org
Content-Type: application/json
Idempotency-Key: reservation-request-7198

{"sku": "SKU-1042", "quantity": 2}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/reservations/REQ-7198
```

`202 Accepted` informs the caller that the server accepted the request for processing, **not** that it has completed. The consumer needs a status endpoint/field to observe the final outcome, timeout rules, and duplicate-prevention semantics. The `Idempotency-Key` header is a convention adopted by many APIs, **not a mandatory requirement of every HTTP API**; rely on it only when the contract explicitly publishes handling rules and key retention duration.

## 7. Changing Implementation Without Breaking Consumers

A practical benefit of a contract is evolving internals incrementally:

**Before change**

```text
Inventory API -> warehouse application -> PostgreSQL
```

**After change**

```text
Inventory API -> stock calculation service -> cache / event stream / new database engine
```

The consumer still calls `GET /v1/inventory/{sku}/availability` with the same schema and meaning. To truly preserve compatibility, the provider must verify more than URL reachability:

| Contract Aspect | What Must Be Preserved or Change-Managed |
| --- | --- |
| Request | Method, path, query, required headers, data types, defaults. |
| Response | Field names, types, meanings, nullability, units of measure, and error structure. |
| Semantics | Results follow the same calculation rules and committed bounds. |
| HTTP statuses | Published conditions returning `200`, `404`, `409`, `429`, `503`. |
| Timing rules | Timeouts, data lag, sync/async behavior, retries. |
| Security | Authentication scheme and permission scopes published to consumers. |
| Limits | Rate limits, page sizes, pagination rules, and sort order. |

An internal change can introduce a **behavioral breaking change** even when the URL and JSON stay identical. Example: `availableToSell` previously included regional warehouses, and later only counts the central warehouse without notice. Clients still parse the JSON yet make wrong business decisions.

### 7.1. Which Changes Are Usually Safer?

- Refactoring internal algorithms while keeping output meaning and timing commitments intact.
- Adding an **optional** response field in a client ecosystem instructed to ignore unknown fields. Strict clients may still break, so verify real consumer capabilities.
- Adding new endpoints without altering existing ones.
- Optimizing caches, databases, partitioning, or internal services without violating published constraints.

Changes requiring careful scrutiny: deleting/renaming fields; changing numbers to strings; switching units from `item` to `box`; making a required field `null`; adding required parameters; changing error codes or retry semantics; converting a synchronous operation to asynchronous so clients must poll.

A new version (`/v2`, media type, or header per organizational strategy) is an option when breaking changes are necessary; **putting `v2` in the path does not automatically ensure compatibility quality**. Transition periods, mapping documentation, and testing with real consumers are required.

## 8. Translation Layers Isolate Domain Models

For providers, an **application service/adapter/DTO mapping** layer keeps the API stable as internals evolve:

```mermaid
flowchart LR
    C["Consumer"] --> H["HTTP Controller / API Layer"]
    H --> M["DTO + Validation + Mapping"]
    M --> S["Business Service"]
    S --> R["Repository / External Adapter"]
    R --> DB[("Internal Storage / Service")]
```

Illustrative pseudocode:

```typescript
type AvailabilityResponse = {
  sku: string;
  availableToSell: number;
  unit: "item";
  asOf: string;
};

async function getAvailability(sku: string): Promise<AvailabilityResponse> {
  const result = await inventoryDomain.calculateSellableQuantity(sku);

  return {
    sku: result.publicSku,
    availableToSell: result.sellableUnits,
    unit: "item",
    asOf: result.observedAt.toISOString(),
  };
}
```

This pseudocode highlights the **mapping boundary**; a production endpoint obviously needs more than those few lines. Real systems must validate path parameters, enforce authorization, handle errors, configure timeouts, and emit metrics.

On the consumer side, an **adapter or anti-corruption layer** can translate partner responses into internal models. When a partner alters a schema or the organization switches vendors, edits stay isolated to the integration layer rather than spreading across the entire sales system.

## 9. Contracts Must Be Documented and Verified

**Documentation** clarifies how the API is expected to behave; **contract tests** verify the provider still upholds the commitments consumers rely on.

A condensed OpenAPI 3.1 snippet:

```yaml
openapi: 3.1.0
info:
  title: Inventory Availability API
  version: 1.0.0
servers:
  - url: https://inventory.example.org/v1
paths:
  /inventory/{sku}/availability:
    get:
      summary: Look up sellable quantity
      parameters:
        - name: sku
          in: path
          required: true
          schema:
            type: string
            minLength: 1
      responses:
        "200":
          description: Sellable quantity as of the observed timestamp
          content:
            application/json:
              schema:
                type: object
                required: [sku, availableToSell, unit, asOf]
                properties:
                  sku:
                    type: string
                  availableToSell:
                    type: integer
                    minimum: 0
                  unit:
                    type: string
                    const: item
                  asOf:
                    type: string
                    format: date-time
        "404":
          description: SKU does not exist
        "503":
          description: Service temporarily unavailable
```

The snippet describes **only part of the contract**. Production readiness still requires security schemes, error examples, status definitions, rate limits, and non-functional rules via docs or suitable extensions. Not every commitment—such as "inventory lag is at most 30 seconds"—can be inferred from JSON Schema alone.

### 9.1. Types of Tests That Actually Verify the Boundary

1. **Schema/contract tests:** requests and responses match types, required fields, status codes; e.g., `availableToSell` is non-negative and `asOf` is valid.
2. **Behavior/semantic tests:** returned values match committed business rules, even after changing storage backends.
3. **Consumer-driven contract tests:** capture the exact interactions consumers rely on and verify the provider still satisfies them. Avoid using consumer tests to freeze internal implementation details.
4. **Integration tests:** exercise authentication, networking, gateways, timeouts, mapping, data, and errors beyond mocks.
5. **Backward compatibility checks:** before release, verify whether schema and behavioral changes impact running client versions.

Mocks only simulate client expectations. Passing tests against "clean" mocks does not prove the real provider returns matching responses and error handling; verify contracts against the real provider or a production-like environment.

## 10. When Is Abstraction Insufficient and What Trade-offs Must Be Weighed?

An API boundary adds real value alongside **real costs**: network calls increase latency, connections can fail, versioning/documentation/monitoring require upkeep, and new bottlenecks can appear.

| Decision | Benefit | Cost/Risk to Manage |
| --- | --- | --- |
| Use an API instead of cross-system DB access | Isolates schemas, enforces permissions and contracts. | HTTP latency, retries, monitoring, API operations. |
| Use separate DTOs instead of internal entities | Prevents model leaks and unintended schema drift. | Requires mapping and maintaining both models. |
| Use a gateway/stable base URL | Hides internal service address changes. | Route and policy configs must be accurate; avoid bottlenecks. |
| Make long operations asynchronous | Avoids holding open connections; improves coordination. | Consumers must handle statuses, final outcomes, retries, and idempotency. |
| Allow flexible queries/filters | Fewer endpoints covering more use cases. | Arbitrary queries can overload backends; require bounds and pagination. |

Do not build overly generic APIs like `POST /execute` with arbitrary payloads just to "hide everything." Consumers struggle to discover real capabilities, handle errors, and manage authorization. Unless an intentional architectural choice dictates otherwise, publish **clear business capabilities** with stable contracts.

Nor does a boundary hide the realities of **distributed systems**. If the network slows down or the provider goes down, consumers need timeouts, fallbacks, or graceful degradation. An API cannot promise "always available" merely by adding an adapter layer.

## 11. Checklist for Designing a Loosely Coupled API Boundary

When evaluating an integration API, ask:

1. Which **business outcome** does the consumer need? Which fields are truly required to decide?
2. Which response fields or parameters reflect **table names, class names, job states, or internal infrastructure** that consumers should not depend on?
3. Are **semantics, units, ranges, defaults, and freshness** documented for data fields?
4. If the database changes, services split, or algorithms change, would consumers need code changes? If so, where is coupling leaking?
5. Are **error codes, retries, idempotency, timeouts, authentication, and rate limits** published for relevant cases?
6. Do **schemas and contract tests** catch incompatible changes before release?
7. Is there a plan for **versioning, deprecation, and migration** when compatibility cannot be kept?
8. Do latency, availability, caching, and data sync costs align with integration requirements?

These are design questions, not mandates that every API carry every field or technical feature. Contract detail should match business risk and integration needs.

## 12. Scenario Exercises

### Exercise 1: Separating Contract from Implementation

An API returns:

```json
{
  "cust_master_pk": 726,
  "crm_tbl_status": "A",
  "last_sync_job": 99112
}
```

The marketing app must interpret `crm_tbl_status = A` as "eligible for promotions." Identify at least three coupling points and propose a business-oriented representation.

### Exercise 2: Refactoring Without Changing Consumers

The provider migrates inventory from PostgreSQL to a dedicated service. Existing consumers call `GET /v1/inventory/{sku}/availability`. What checks must be performed before confirming the migration is compatible?

### Exercise 3: What Details Must Be Published?

The `POST /v1/payments` API accepts payment requests. The provider switches from synchronous processing to a queue and returns `202 Accepted` instead of `200 OK`. Can this be called an internal change that does not affect consumers? Why or why not?

### Exercise 4: Choosing the Level of Abstraction

In a monolith, two modules owned by the same team share a function to calculate taxes. Should every call be forced into an HTTP API solely to reduce coupling? List factors to weigh.

<details>
<summary>Suggested Answers</summary>

1. The consumer is coupled to column name `cust_master_pk`, internal status code `A`, and the sync job ID. You could propose a response like `{"customerId":"C-726","eligibleForPromotion":true,"asOf":"2026-11-27T08:00:00Z"}`, after explicitly defining promotion eligibility criteria, access rights, and data timestamp.
2. Verify method/path, schema and data types, stock calculation rules, units, SKU-not-found cases, permissions, errors/timeouts, data freshness, realistic load, and consumer-driven contract tests.
3. No. Consumers now have to change how they wait for results, handle statuses, retry, and handle idempotency; that is a public behavioral change and potentially a breaking change. Plan a version/transition or keep the old mechanism for existing consumers.
4. Not necessarily. A module boundary via internal interfaces/functions and encapsulated models may suffice. Weigh independent deployment, team ownership, security, change frequency, network overhead, and scaling needs before introducing HTTP.

</details>

## 13. Connecting to Other API Design Goals

Decoupling cannot be judged merely by "turning a SQL query into a URL." Evaluate whether the contract boundary achieves four things well:

- **Business accuracy:** the provider publishes clear capabilities and data semantics.
- **Security:** controlled access, no leaked secrets or sensitive schemas, proper authentication and authorization.
- **Reliability and efficiency:** timeouts, retries, data lag, load, and caching strategies chosen intentionally.
- **Evolvability:** implementation changes, technology upgrades, versioning, and consumer compatibility.

This forms the foundation for designing APIs as **communication contracts between systems**, rather than just remote data access.

### References

- [David Parnas, *On the Criteria To Be Used in Decomposing Systems into Modules* (1972)](https://dl.acm.org/doi/10.1145/361598.361623): principles of modular decomposition and hiding changeable design decisions.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, status codes, and resource semantics.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured error representations for HTTP APIs.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): public descriptions of paths, parameters, requests, and responses.
- [Martin Fowler — Consumer-Driven Contracts](https://martinfowler.com/articles/consumerDrivenContracts.html): verifying integration expectations between consumers and providers.

**Key question to remember:** If tomorrow the provider replaces its database, framework, or service boundaries, will consumers still use the API accurately under what was committed? If not, find out **which implementation detail leaked across the contract boundary**.
