# Server-Assigned vs. Client-Supplied Identifiers

## 1. Who gets to name a resource?

In an integrated system, two applications need to talk about **the same resource** even though they have different storage, data keys, and business processes. For example, an order that a partner calls `WEB-2026-1042` may be identified by the order processing system as `ord_01JX... `. When designing URIs, you must decide **who issues the identifier**, **within what scope the identifier is valid**, **whether it can be changed or reused**, and **how clients look up the resource**.

Two common strategies:

1. **Server-assigned identifier**: the server issues an ID and returns it to the client after creating the resource.
2. **Client-supplied identifier**: the caller supplies an ID for the resource following conventions accepted by the API.

Additionally, a design can combine a **server-issued primary ID** with a **partner-sent reference code**. This is a very practical choice when multiple parties maintain their own identification systems.

In the *Resource Modeling and URI Design* topic of `INTEGRATION_API_FUNDAMENTALS`, the goal is to choose an identification approach that helps the API maintain a **stable, secure, reliable, extensible, and compatible contract** as systems evolve.

| Question | Server-assigned ID | Client-supplied ID |
| --- | --- | --- |
| Who chooses the identifier? | Provider generates ID according to its policy. | Consumer supplies ID meeting provider constraints. |
| When does the client know the final URI? | Usually after the server creates and returns the ID/`Location`. | Can know the URI before sending the create operation. |
| Who controls uniqueness? | Provider controls ID algorithm and storage. | Consumer chooses value; provider **must still validate and guarantee non-duplication within the specified scope**. |
| Suitable scenarios | Orders, payments, internal resources with many consumers. | Syncing by shared key, offline resource creation, records carrying partner-domain IDs. |
| Notable risks | Client must store mappings and handle post-create timeouts. | ID collisions, cross-tenant clashes, invalid formats, leaking info via URI. |

**Remember:** "who issues the ID" is different from "who has permission to access the resource". Regardless of whether an ID is easy or hard to guess, the provider must still perform authentication and authorization checks.

## 2. Identifiers in URIs are part of the API contract

For an order resource:

```text
GET https://orders.example.org/v1/orders/ord_81ac3
    └────────────── base URL ──────────┘└─── path ────┘
                                           └ order ID
```

In the endpoint pattern `GET /v1/orders/{orderId}`, `{orderId}` is a **path parameter**. The client replaces the parameter with a valid value; the curly braces are not sent literally.

The contract should publish at least:

- **Uniqueness scope**: is the ID unique system-wide, within a tenant, within a collection, or only under a parent resource?
- **Type and format**: UUID, opaque string, partner code, slug; length, allowed characters, case sensitivity, encoding rules.
- **Stability**: does the ID persist permanently, or change on status transition or rename?
- **Lookup capability**: canonical URI for GET, links in responses, queries by reference code if needed.
- **Collision and concurrency rules**: when two parties pick the same ID, which status does the server return?
- **Lifecycle**: can an ID be reissued after deletion; how are archived or hidden resources handled?

No URI rule forces every API to use UUIDs or have `/orders/{id}`. That is a **resource modeling decision** and an API commitment. Even though a URI looks like a path, `/orders/ord_81ac3` is a resource-based identifier and does not necessarily represent the storage location of a database row.

### 2.1. Distinguishing identifier, business key, and idempotency key

Three values may look similar yet serve different purposes:

| Concept | Example | Meaning |
| --- | --- | --- |
| **Resource identifier** | `ord_81ac3` | Identifies the order for reading/updating/deleting at its published URI. |
| **External/business reference** | `WEB-2026-1042` | Order code in the partner's system or business code needed for reconciliation. |
| **Idempotency key** | `create-order-attempt-73` | Identifies a potentially retried request to avoid executing duplicate side effects per contract. |

A business code can be used as a resource ID if scope and lifecycle fit. However, **do not assume every external reference is the primary identifier**, or that every identifier can substitute for an idempotency key.

## 3. Model A: server assigns ID on resource creation

For an order creation API, the server can own ID issuance and publish the `POST /v1/orders` pattern.

**Resource creation request:**

```http
POST /v1/orders HTTP/1.1
Host: orders.example.org
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "customerId": "cus_27",
  "items": [
    { "sku": "SKU-1042", "quantity": 2 }
  ]
}
```

**Illustrative response on successful creation:**

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_81ac3
Content-Type: application/json

{
  "id": "ord_81ac3",
  "customerId": "cus_27",
  "status": "created",
  "links": {
    "self": "/v1/orders/ord_81ac3"
  }
}
```

Points to recognize:

- The client calls the **collection** `/v1/orders`, without knowing the target ID prior to creation.
- The provider generates ID `ord_81ac3`, binds it to the resource, and publishes it in `Location` or the representation.
- `201 Created` indicates the operation succeeded and created a resource. The `Location` header in this case identifies the created resource; `Location` can be a relative URI.
- The client can take `id` or `links.self` to call `GET /v1/orders/ord_81ac3`.

Whether the response has a body, link structure, `Location` rules, and immediate post-create availability must all be specified by the **API contract**. `201` does not mean every API must return this exact example JSON.

### 3.1. Why should the server assign IDs?

The provider can:

- Proactively prevent collisions within the resource domain it owns.
- Avoid forcing every consumer to know identifier algorithms or internal key rules.
- Change databases and partitioning strategies while keeping resource URIs stable.
- Separate mutable business keys (partner order code, email, phone number) from **long-term technical identifiers**.
- Support multiple partners that might coincidentally share external order numbers.

For example, two partners `partner-a` and `partner-b` both have `externalOrderId = "1001"`. The server still issues two distinct IDs:

```json
[
  {
    "id": "ord_a91",
    "partnerId": "partner-a",
    "externalOrderId": "1001"
  },
  {
    "id": "ord_b52",
    "partnerId": "partner-b",
    "externalOrderId": "1001"
  }
]
```

### 3.2. Limitation: clients must store mappings and handle lost responses

A classic integration bug:

```text
1. Client POST /orders.
2. Server creates order ord_81ac3 and commits successfully.
3. Connection drops before client receives 201 + Location.
4. Client does not know the new ID.
5. Client POSTs again -> may create another order.
```

**Server-generated IDs do not inherently confer idempotency.** One solution is for the API to support `Idempotency-Key` or a business reference with a uniqueness constraint per caller. Retry handling, retention period, key scope, and reconciliation rules must be clearly defined.

## 4. Model B: client supplies the resource ID

When the client has a stable identifier before calling, the API can allow placing the ID in the target URI and using `PUT` to create or replace the representation. This is a common pattern:

```http
PUT /v1/partners/partner-a/orders/WEB-2026-1042 HTTP/1.1
Host: orders.example.org
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "customerReference": "CUS-19",
  "items": [
    { "sku": "SKU-1042", "quantity": 2 }
  ]
}
```

In this **hypothetical** contract, `partner-a` is the scope containing orders managed by partner A; ID `WEB-2026-1042` is chosen by the client. The server verifies that the caller actually has permissions on `partner-a`, validates the ID and payload, and then creates or replaces the state of **the same URI** per published rules.

**If a new resource was successfully created:**

```http
HTTP/1.1 201 Created
Location: /v1/partners/partner-a/orders/WEB-2026-1042
```

**If the resource already existed and was successfully replaced/updated per PUT semantics:**

```http
HTTP/1.1 204 No Content
```

A `200 OK` response with the updated representation can also be appropriate. Per HTTP semantics, PUT applies to **the resource state at the target URI**, and a successful PUT modifying an existing resource should use `200` or `204`; if it successfully creates a new resource, the server uses `201`. PUT does not inherently permit creation: a provider may reject it if resources may only be created through a separate workflow.

### 4.1. The client knows the URL beforehand but does not "absolutely own" the ID

The server still controls the contract:

- **Format**: maximum length, allowed characters, Unicode normalization, encoding rules.
- **Scope**: is the ID unique only within `partner-a`, within a tenant, or across the whole API?
- **Access permissions**: is the caller authorized to create/modify resources at the specified path?
- **Conflicts**: how must colliding IDs across two requests with different payloads be handled?
- **Create vs. update**: create-only on first call, full replacement allowed, or upsert unsupported?
- **Durability**: does the API maintain this identifier after edits/deletions and for how long?

Do not use `PUT /orders/{id}` just because the client knows the ID when the contract requires **workflow-driven state transitions**, such as confirming payment or shipping goods. Dedicated action endpoints or business resources with suitable HTTP methods may be needed.

### 4.2. Why is PUT often convenient for retries?

Under HTTP, `PUT` is **idempotent with respect to intended effect on the target resource**: sending an identical request multiple times has the same intended effect as sending it once. That is helpful when the client is unsure whether the previous attempt succeeded.

However:

- Idempotent **does not mean every response must be identical**: the first call may return `201`, subsequent calls `200` or `204`.
- The server may still write logs, create versions, or audit each request in ways consistent with HTTP semantics.
- If `PUT` triggers **external side effects without duplicate protection** (sending invoices, charging money), the caller must not assume the entire business process is safe to retry merely because the method is PUT.
- If an API uses `PUT` as a command to "increase inventory by 10", that behavior **is no longer truly idempotent**; it needs to be redesigned around updating target state or using a command contract with deduplication.

## 5. Comparing common resource creation patterns

| Pattern | Who chooses resource ID? | Request | Pros | What must be published |
| --- | --- | --- | --- | --- |
| **POST collection** | Server | `POST /orders` | Simple; server manages IDs and lifecycle. | `201`, `Location`, lookup and duplicate-prevention rules. |
| **PUT to specific URI** | Client | `PUT /partners/{partnerId}/orders/{externalId}` | Client knows URI beforehand; convenient for syncing from sources with stable IDs. | Uniqueness scope, permissions, create/update behavior, conflict handling, write conditions. |
| **POST + external reference** | Server chooses primary ID; client sends partner code | `POST /orders` body has `externalOrderId` | Decouples system ID from business code; easy multi-partner reconciliation. | Per-tenant uniqueness, lookup query, mapping, retry/idempotency. |
| **POST + Idempotency-Key** | Server | `POST /orders` with client-generated key | Can prevent duplicate creation within supported time/key scope. | TTL, key collisions, differing payloads, concurrency handling, and retry responses. |

A practical design often uses **POST + server ID + external reference + idempotency key** when the business needs both a provider-owned canonical URI, the partner's order code, and safe retry capability.

**Important rule:** `POST` is not inherently "incapable of idempotency". HTTP does not define POST as an idempotent method, yet an API **can provide application-layer idempotency** under explicit conditions. Conversely, using PUT alone is insufficient to guarantee business side effects outside HTTP are not repeated.

## 6. Hybrid contract: server ID and partner reference code

Suppose an integration platform receives orders from multiple marketplaces. The server keeps a stable ID for API usage:

```text
Canonical resource URI:
  /v1/orders/ord_81ac3

External identity tuple:
  (partnerId=partner-a, externalOrderId=WEB-2026-1042)
```

The partner sends a request:

```http
POST /v1/orders HTTP/1.1
Host: orders.example.org
Authorization: Bearer <access-token>
Idempotency-Key: create-partner-a-web-2026-1042
Content-Type: application/json

{
  "externalOrderId": "WEB-2026-1042",
  "items": [
    { "sku": "SKU-1042", "quantity": 2 }
  ]
}
```

The server **derives partner/tenant from trusted authentication credentials** or binds it to an authorized path, rather than trusting an arbitrary `partnerId` field in the body. Response:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_81ac3
Content-Type: application/json

{
  "id": "ord_81ac3",
  "externalOrderId": "WEB-2026-1042",
  "status": "created",
  "links": {
    "self": "/v1/orders/ord_81ac3"
  }
}
```

If the consumer needs to reconcile by the legacy code, the provider can publish an authorized search endpoint:

```http
GET /v1/orders?externalOrderId=WEB-2026-1042 HTTP/1.1
Host: orders.example.org
Authorization: Bearer <access-token>
```

This is a **contract pattern**, not a guarantee that every API automatically supports this query. It must be specified whether `externalOrderId` is unique within the partner scope, whether the query returns a single object or a collection, and whether `partnerId`/tenant scope is additionally required.

### 6.1. Database rules to prevent duplicates

An illustrative data model constraint:

```sql
CREATE TABLE orders (
  id                VARCHAR(80) PRIMARY KEY,
  partner_id        VARCHAR(80) NOT NULL,
  external_order_id VARCHAR(120) NOT NULL,
  status            VARCHAR(40) NOT NULL,
  UNIQUE (partner_id, external_order_id)
);
```

`PRIMARY KEY(id)` guarantees internal ID uniqueness; `UNIQUE(partner_id, external_order_id)` prevents one partner from creating two orders with the same external code (if that is the business rule). Checks and inserts must be enforced **safely under concurrency** via constraints/transactions, not merely separate `SELECT` then `INSERT` queries.

Not every integration wants external order numbers unique forever: if a partner reuses sequence numbers by date or store, extend the key to the **exact scope** (`partnerId`, `storeId`, `businessDate`...) rather than applying the wrong uniqueness rule.

### 6.2. Primary URI and aliases must be documented

A resource can be reachable through multiple URIs, for example:

```text
/v1/orders/ord_81ac3
/v1/partners/partner-a/orders/WEB-2026-1042
```

If the API supports both, clarify which URI is **canonical**, which is an alias/lookup, and how `Location`, `Content-Location`, or redirects are returned when applicable. Two URIs returning the same representation do not automatically share cache policies, permissions, methods, or versions.

Do not force clients to infer the primary ID from database sequences, timestamps, or by slicing/transforming external reference strings via an unpublished rule.

## 7. Creating exactly one resource under repeated submissions

### 7.1. Idempotency key for POST with server-assigned ID

Retrying due to timeouts is common in distributed systems:

```mermaid
sequenceDiagram
    participant C as Consumer
    participant A as Orders API
    participant DB as Database
    C->>A: POST /orders + Idempotency-Key K
    A->>DB: Transaction creates ord_81ac3 + saves K
    DB-->>A: Commit succeeded
    A--xC: 201 response lost
    C->>A: POST /orders + same K + same payload
    A->>DB: Look up K and saved result
    DB-->>A: ord_81ac3
    A-->>C: Defined response for retry, same resource
```

A good contract defines:

| Attribute | Example rule to publish |
| --- | --- |
| Key scope | Within tenant + endpoint + defined operation. |
| Retention period | E.g., minimum 24 hours, **if** the product commits to that. |
| Same key, same payload | Do not create a new resource; return the appropriate saved/defined result. |
| Same key, different payload | Return a conflict/validation error with a stable contract error code. |
| Two concurrent requests with same key | Use transaction/unique constraint/lock to ensure only one creation effect. |
| Retry after retention expires | May be processed as a new request; client needs long-term reconciliation. |

`Idempotency-Key` **does not take effect simply because the header is sent**. The provider must support it, define rules, and store deduplication state safely. When a request is processed asynchronously, the same key should map to **the same job or operation ID** rather than spawning two tasks.

### 7.2. Create-only PUT with If-None-Match condition

A system allowing the client to set the ID while **refusing to overwrite** an existing resource can use an HTTP precondition:

```http
PUT /v1/partners/partner-a/orders/WEB-2026-1042 HTTP/1.1
Host: orders.example.org
Content-Type: application/json
If-None-Match: *

{"items":[{"sku":"SKU-1042","quantity":2}]}
```

With `If-None-Match: *`, the request is conditional on the current representation state of the **target resource**. If the resource already has a current representation, the precondition fails and the server typically responds:

```http
HTTP/1.1 412 Precondition Failed
```

If it does not exist yet and the server permits creation, `201 Created` is appropriate. This mechanism achieves **create-only** intent; it **differs from** unconditional PUT upsert. Upon seeing `412` after a timed-out retry, the client should query the resource or use an original request identifier to verify whether the existing resource was indeed created by the first attempt. `412` **does not by itself prove** that this specific request created the resource.

### 7.3. Error and retry decision table

| Situation | Illustrative response/API outcome | Consumer action |
| --- | --- | --- |
| POST succeeds with response | `201 Created` + `Location` | Save ID and use returned URI. |
| POST times out, no response | Network error, **no status** | Retry **only using committed deduplication mechanism** or look up/reconcile. |
| PUT creates new resource successfully | `201 Created` | Save URI and business state. |
| PUT replaces successfully | `200 OK` or `204 No Content` | Use response or GET if fresh representation is needed. |
| PUT with `If-None-Match: *` but resource exists | `412 Precondition Failed` | Inspect existing resource; do not overwrite. |
| Duplicate ID with mismatched payload or business conflict | Usually `409 Conflict` per contract | Clarify ownership, reference code, and conflict rules. |
| Malformed ID or invalid payload | `400`/`422` depending on API semantics | Fix data; do not endlessly retry the exact request. |
| Insufficient permission for resource ID | `403` or `404` per non-disclosure policy | Check permissions, tenant, and credentials. |

Do not treat this table as an immutable status standard for every API. **HTTP status reflects the protocol-level outcome**, while business code collisions, pending states, and recovery paths must be thoroughly described by the API contract.

## 8. Uniqueness, identifier scope, and consistency

An ID only has meaning when knowing **which set it is unique within**.

| Scope | Example | What commonly happens |
| --- | --- | --- |
| System-wide | `ord_81ac3` | Can use a primary URI without adding a tenant code, yet still must authorize. |
| Per-tenant | `(tenant-a, order-1001)` | `order-1001` can exist in another tenant; composite key needed. |
| Per parent resource | `/projects/P-1/tasks/42` | `42` is only unique within project `P-1`. |
| Per partner and date | `(partner-a, 2026-11-27, 1001)` | Omitting the date can misclassify orders created on other days as duplicates. |

**Duplicate identifiers** do not merely cause create errors; they also cause cross-party data access, broken links, and miscreated records. Therefore uniqueness must be enforced at the storage/transaction layer or a suitably guaranteed ID issuance service, even when multiple requests arrive simultaneously.

### 8.1. An ID is not a default sequence indicator

Common ID forms:

| Type | Strengths | Trade-offs |
| --- | --- | --- |
| Sequential number `1042` | Short, easy to index and read. | Predictable, can leak scale/relative order; hard to coordinate across multiple self-issuing nodes. |
| Random UUID | Can be issued distributedly; very low collision probability when using standard and proper randomness. | Long; implies no business ordering; still must handle collisions via data constraints. |
| Time-ordered UUID (e.g., UUIDv7) | Can be convenient for sorting and locality when properly implemented. | Can leak timing info; must not replace authorization or guarantee strict global order across nodes. |
| ULID | String with time and randomness components, convenient lexicographic sorting per spec. | Does not automatically guarantee global order or absolute uniqueness if issuance is poor. |
| Natural/business key | Easy business reconciliation such as flight code or SKU. | Business rules can change, may collide by scope, or contain sensitive data. |

**"Hard to guess" is not a security model.** A UUID-style ID can reduce sequential scanning, yet **object-level authorization** must still be enforced on every resource. Do not use IDs in URIs as passwords or bearer tokens. IDs containing email, phone number, personal ID number, or confidential data can also leak in browser history, access logs, monitoring, and shared links.

### 8.2. Casing, encoding, and stability

In URIs, paths are not case-insensitive by default. Thus `Order-A` and `order-a` can be two distinct IDs unless the contract defines normalization. For IDs containing special characters, clients must properly encode for **a single path segment**:

```javascript
const rawId = "STORE A/ORDER #42";
const encoded = encodeURIComponent(rawId);
console.log(encoded);
// STORE%20A%2FORDER%20%2342
```

Do not concatenate codes with `/`, `?`, `#` directly into a path: they can alter URI structure. Even though `%2F` represents an encoded slash, gateways/servers may have policies blocking or decoding slashes in their own ways. Choose a safe ID alphabet and test gateway-to-backend behavior, avoiding double decoding/encoding.

**Do not use URI IDs that vary with display names** if the system must preserve long-lived links. For instance, if a product name changes from `coffee-250g` to `coffee-premium-250g`, maintain an immutable ID or provide explicit redirects from the old slug.

## 9. Identifier lifecycle: updates, deletions, and reuse

A resource may change state, be soft-deleted, or be purged from storage. Yet **the ID may still appear in invoices, logs, events, webhooks, caches, bookmarks, and partner systems**.

Policies must therefore be chosen:

1. **Immutable resource ID:** do not change the primary ID when editing attributes or transitioning state.
2. **No arbitrary reuse:** reissuing an old ID to another resource can make old links point to wrong new data and break reconciliation.
3. **Clear delete semantics:** return `404 Not Found`, or `410 Gone` if known to have previously existed and intending to signal permanent removal, per API policy.
4. **Preserve external code mappings:** during migrations, keep `(partnerId, externalOrderId) -> serverId` mappings and conflict resolution rules.
5. **Separate idempotency retention:** idempotency key retention may be shorter than resource ID lifecycles; once a key expires, rely on long-term business uniqueness/reconciliation if required by the business.

A client should not infer that `404` always means "the ID never existed": the resource may have been deleted, the caller may lack read permission, or the endpoint/version may no longer be supported. Some APIs deliberately return `404` instead of `403` to avoid disclosing resource existence.

## 10. Modeling the contract with OpenAPI

Two sample operations in OpenAPI 3.1, condensed to focus on ID strategies:

```yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.0.0
servers:
  - url: https://orders.example.org/v1
paths:
  /orders:
    post:
      summary: Create order with server-assigned ID
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [items]
              properties:
                externalOrderId:
                  type: string
                  maxLength: 120
                items:
                  type: array
                  minItems: 1
                  items:
                    type: object
                    required: [sku, quantity]
                    properties:
                      sku:
                        type: string
                      quantity:
                        type: integer
                        minimum: 1
      responses:
        "201":
          description: Created new order
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                required: [id]
                properties:
                  id:
                    type: string
        "409":
          description: External order code conflict per policy
  /partners/{partnerId}/orders/{externalOrderId}:
    put:
      summary: Create or replace order at caller-supplied ID
      parameters:
        - name: partnerId
          in: path
          required: true
          schema:
            type: string
        - name: externalOrderId
          in: path
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [items]
              properties:
                items:
                  type: array
                  items:
                    type: object
                    required: [sku, quantity]
                    properties:
                      sku:
                        type: string
                      quantity:
                        type: integer
                        minimum: 1
      responses:
        "201":
          description: Created new resource at target URI
        "200":
          description: Replaced resource and returned representation
        "204":
          description: Replaced resource, no content returned
        "412":
          description: Request precondition not met
```

This is an **illustrative contract**, omitting security schemes, business validation, `Idempotency-Key` behavior, `If-Match`/`If-None-Match` policies, and full error structures. Production APIs must supplement these details in documentation and tests.

### 10.1. What should contract tests verify?

| Case | Expectation |
| --- | --- |
| First-time POST order creation | Returns `201`, non-empty server ID, valid `Location`, subsequent GET by ID works. |
| Two POSTs with same external ref from **two different tenants** | No collision if scope is unique per tenant; authorization remains intact. |
| Two concurrent requests with same external ref within **one tenant** | Only one record satisfies unique policy; the other request gets a clear outcome. |
| Client resends request with same idempotency key | Does not create a second resource within committed scope/window. |
| PUT to non-existent URI, creation allowed | `201`, resource queryable under caller's ID. |
| Repeated PUT with same representation | Does not duplicate intended side effects; server handles idempotently. |
| PUT with `If-None-Match: *` on existing resource | `412`, no overwrite. |
| Client guesses another tenant's ID | Cannot access/modify unauthorized data, even with a valid ID. |
| ID contains special characters | Encoded/decoded per contract or rejected with a clear reason. |
| Resource deleted then looked up again | Responds per `404`/`410` policy; old ID is not accidentally assigned to another resource. |

Do not check only JSON responses; verify storage constraints and behavior **under concurrency**, because duplication bugs rarely surface in single-request runs.

## 11. Context-driven design: three typical scenarios

### 11.1. Multi-partner order ingestion platform

**Consider:** server assigns the primary ID for each order, keeps `externalOrderId` and `partnerId` as reconciliation keys, and accepts `Idempotency-Key` on POST if retries are supported. Reason: multiple partners can use overlapping codes; the provider needs a stable URI, clear authorization, and internal data migration capability.

**Checkpoints:** uniqueness on `(partnerId, externalOrderId)`, view/edit permissions, how to find orders when creation responses are lost, status synchronization, and external code lifecycles.

### 11.2. Offline app syncing records with server

An on-device app creates data while offline. If both client and server agree on an ID format like UUID and allocation scope, the client can generate IDs upfront and use `PUT /v1/notes/{noteId}` to sync. However, **conflict handling when multiple devices edit the same resource** must be designed, such as `ETag` + `If-Match`, along with data ownership. Client-generated IDs do not automatically resolve content conflicts.

### 11.3. Resource with a mutable business code

A product has SKU `P-OLD` and is later changed to `P-NEW`. If the primary URI uses the SKU, old links can break and all consumers must follow SKU-change rules. The provider can keep an immutable ID `/v1/products/prod_a12`, store SKU as a mutable attribute, and offer SKU-based lookup per contract.

**Trade-off:** adds a mapping/lookup step but reduces coupling to volatile business codes. If the SKU is strictly immutable system-wide and used by all consumers, using SKU as the identifier can also be reasonable.

## 12. Common mistakes that break integrations

| Mistake | Risk | Fix |
| --- | --- | --- |
| Using `email` or phone number as primary resource ID | Mutable, sensitive, logged in URLs. | Use opaque IDs; store email/phone as protected attributes. |
| Assuming sequential numeric IDs act as authorization | Predictable IDs and object-level authorization skipped. | Check permissions on **each resource** by caller/tenant. |
| Retrying POST after timeout with identical payload | May create two orders if idempotency is unsupported. | Idempotency key/unique business key/result lookup per contract. |
| Enforcing externalOrderId uniqueness globally | Wrongly blocks two different partners. | Define uniqueness scope and composite keys. |
| Client sends arbitrary ID and server trusts it blindly | Can escape URI namespace, exceed length, or spoof tenant. | Validate ID, verify scope, bound length/charset, encode properly. |
| Placing IDs containing `/` directly into URLs | Path splits into multiple segments. | Encode segment properly, or specify a safe alphabet. |
| PUT "increase quantity by 5" | Repeated submissions create cumulative side effects. | PUT represents target state or a dedicated deduplicated command. |
| Changing resource ID when display name changes | Old links, webhooks, caches, and reconciliations break. | Separate identity from display name; keep aliases/migrations when needed. |
| Returning `409` on duplicate ID without lookup support | Consumer cannot tell if this was an earlier succeeded retry or a real collision. | Publish safe conflict details and lookup/reconciliation mechanisms. |

## 13. Checklist before deciding who assigns IDs

1. Is this resource owned by **one provider** or do multiple parties need to name it?
2. Does the consumer need to **know the URI before going online** or before creating the resource?
3. Is the ID **unique system-wide** or only under a tenant/parent/date/time window?
4. Is there a **business reference** needed for reconciliation besides the primary ID?
5. After a timeout or lost response, how does the client **find the exact resource** without creating duplicates?
6. For PUT, is the behavior **create-only**, **replace**, or **upsert**? Are preconditions supported?
7. Does the ID contain **PII or guessable info**? Does authorization check at the resource level?
8. Are **case sensitivity, Unicode/percent-encoding, length limits**, and malformed ID handling defined?
9. Does the identifier **remain stable** across renames, partitioning, databases, versions, and soft deletes?
10. Have **uniqueness and concurrency** been verified with constraints/transactions alongside the error contract?

No single strategy is optimal for every API. Decisions must rely on **data ownership, integration flows, transaction risks, network-failure recovery, and scaling needs**.

## 14. Practice exercises

**Exercise 1 — Choosing a primary ID.** Three partners submit orders with code `1001`. If the API uses `GET /v1/orders/1001` without tenant scoping, what problems arise? Propose a URI design and data model.

**Exercise 2 — Lost order creation response.** A client sends `POST /v1/orders`, the server creates `ord_501`, but the network drops before the response. The client wants to retry. What should the contract support to avoid inadvertently creating `ord_502`?

**Exercise 3 — PUT and create-only.** A client wants to create `/v1/partners/P-7/orders/E-91` only if it does not exist yet, and strictly avoid overwriting an old order. Which HTTP precondition is needed? If the resource already exists, what status is appropriate?

**Exercise 4 — Is the ID secure enough?** An API uses hard-to-guess UUIDs in `/v1/customers/{id}` but omits tenant checks on GET. Is the API well-secured merely because IDs are hard to guess?

**Exercise 5 — Versioned updates.** A client wants to replace an existing order at `/v1/orders/ord_501` without overwriting someone else's update. How should `ETag`, `If-Match`, and the response behave if the version mismatches?

**Exercise 6 — Business keys and IDs.** A retailer changes SKU codes after updating its classification rules. Should SKU remain the primary ID for all product resources? When does separating IDs help?

<details>
<summary>Answer hints</summary>

1. Code `1001` collides across partners, causing ambiguity, data leaks, or mis-writes. Use a dedicated server ID `/v1/orders/ord_...` with `UNIQUE(partner_id, external_order_id)`, or a clearly scoped URI `/v1/partners/{partnerId}/orders/{externalId}` with permission checks.
2. Support server-enforced `Idempotency-Key` with defined scope, TTL, and handling for matching/mismatched payloads; or unique business keys with lookup/reconciliation endpoints. Never treat a timeout as proof the server did not create the resource.
3. Use `If-None-Match: *` with PUT under a create-allowing contract. If the resource already has a representation, `412 Precondition Failed` applies; inspect the existing resource when unsure on retry.
4. No. Authentication and **object-level authorization** by caller/tenant are required regardless of ID unpredictability.
5. Server returns `ETag` on GET; client sends `If-Match` with a strong validator on PUT/PATCH. On mismatch, `412 Precondition Failed` is appropriate; the client fetches fresh data and resolves the conflict.
6. If SKUs can change while links must stay durable, separate an immutable opaque ID from the SKU attribute. If SKU is stable, unique within scope, and long-term committed across parties, using SKU as the path ID can also be reasonable.

</details>

## 15. References and key takeaways

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `POST`, `PUT`, idempotency, `201`, `409`, `412`, conditional requests, and `Location`.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI paths, percent-encoding, URI references, and normalization.
- [RFC 9562 — Universally Unique IDentifiers (UUIDs)](https://www.rfc-editor.org/rfc/rfc9562): UUID variants, including UUIDv7.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): error response structure extensible with business error codes.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): describing path parameters, request bodies, status codes, and schemas in API contracts.

**Key takeaway:** server-assigned IDs give the provider control over the primary URI; client-supplied IDs let callers identify resources prior to submission. **Both must solve uniqueness, permission scoping, ID stability, and duplicate-submission risks.** In multi-system integration, combining server IDs, external references, and well-published idempotency mechanisms usually keeps parties more decoupled while enabling accurate reconciliation.
