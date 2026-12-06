# Choosing Stable Identifiers and Avoiding Storage Detail Leakage

> **Chapter:** Resource Modeling and URI Design  
> **Module:** `INTEGRATION_API_FUNDAMENTALS`

## Learning Objectives

An API is a **communication contract between systems**. When an API returns a shipment ID such as `shp_7K3P9F`, other systems may store that ID in orders, reports, transaction logs, webhooks, or reconciliation processes. A published code becomes a **long-term reference point**, even if the provider's database tables or infrastructure change.

Suppose a shipping carrier migrates from a single database to multiple shards. If the external ID directly depends on a row key, table name, or host, the sales system may no longer find stored shipments. If the URI contains an email address or internal region code, the API also inadvertently leaks data and forces consumers to depend on details the provider wants freedom to change.

After this lesson, you will be able to:

1. Distinguish **resource identity**, **public ID**, **internal DB key**, **business code**, **partner code**, and **URI**.
2. Choose stable identifiers based on uniqueness scope, ownership, and resource lifecycle.
3. Weigh opaque IDs, UUIDs, numeric IDs, slugs, business keys, and composite keys against integration needs.
4. Design URIs that do not expose storage details or unnecessary personal information.
5. Handle references during renames, data migrations, tenant transfers, merges, deletions, or API version changes.
6. Write acceptance criteria testing ID durability, authorization, and compatibility.

## 1. Resource identity differs from resource storage location

A shipment may carry the following information:

| Concept | Example | Who uses it? |
| --- | --- | --- |
| **Business identity** | First delivery of order `order-8245` | Business rules |
| **Public resource ID** | `shp_7K3P9F` | Consumers calling APIs and receiving events |
| **DB primary key** | `shipment_row_id = 84513` | DB and internal logic |
| **Storage location** | Table `shipments`, shard 3 | Provider infrastructure |
| **URI** | `/v1/shipments/shp_7K3P9F` | Clients accessing the resource |
| **Representation** | JSON containing `status`, `trackingCode` | Response readers |

A resource remains **the same shipment** when its status changes from `CREATED` to `IN_TRANSIT`, its display name changes, or the record is moved from DB A to DB B. Therefore, the ID chosen for the contract should follow **durable business identity**, rather than the physical address of the record.

Example:

```text
Before migration:
DB A: row_id=84513, public_id=shp_7K3P9F

After migration:
DB B: row_id=301, public_id=shp_7K3P9F

Client still calls:
GET /v1/shipments/shp_7K3P9F
```

The `row_id` key can change without breaking external references, because the provider maintains the mapping to `public_id`.

**Not every system is required to separate the public ID from the DB key.** If a DB key is intentionally published and the provider commits to keeping it stable, that key can be a valid public ID. The point is **not to accidentally turn a mutable storage detail into a long-term promise**.

### 1.1. An ID is not synonymous with a URI or a representation

The ID `shp_7K3P9F` is an identifier within a scope defined by the contract. The URI `/v1/shipments/shp_7K3P9F` is the address used to access the resource in a specific API interface. The returned JSON is a **representation at the time of reading**. A resource can have multiple representations, such as JSON for APIs and PDF for downloadable documents.

The JSON layout can change without changing the ID. Upgrading `/v1` to `/v2` may produce a different URI while still pointing to the same resource. If the old URI is deprecated, a separate compatibility policy is needed; **ID stability does not automatically guarantee that every URI containing the ID lives forever**.

## 2. Distinguishing types of identifiers when designing APIs

| Code type | Function | Example | Should it be treated as a resource ID? |
| --- | --- | --- | --- |
| **Public ID** | Resource identifier published by the API | `shp_7K3P9F` | Yes, once scope and lifecycle are finalized. |
| **DB primary key** | Row key or internal link | `84513` | Only when deliberately placed in the contract and guaranteed stable. |
| **Business key** | Code following business rules | `ORD-2026-00418` | Possibly, if unique, stable, and security-appropriate. |
| **Slug** | Readable name for content URLs | `thiet-ke-api` | Should usually be an alias if the name can change. |
| **External ID** | Code issued by a partner | `carrier-A:10001` | Not automatically an ID within one's own system. |
| **Client reference** | Code used by the caller to link a request to business data | `order-8245-attempt-1` | Can serve as a lookup key per contract, distinct from the provider-issued public ID. |
| **Idempotency key** | Recognizes the same intent across multiple submissions | `ship-order-8245-once` | Usually not: the key has a command-processing scope and retention period. |
| **Request/trace ID** | Traces a call or technical journey | `req-9e82` | No: does not carry resource identity. |
| **Version / ETag** | Identifies a state version or representation | `"shipment-repr-v17"` | No: used for change control, not a resource ID. |

For example, a shipment creation command may simultaneously carry:

- `Idempotency-Key: ship-order-8245-once` to prevent duplicate creation on retry.
- `X-Request-Id: req-9e82` to investigate the current HTTP call.
- `clientReference: order-8245-attempt-1` to reconcile with the order.
- `shipmentId: shp_7K3P9F` returned by the provider to access the shipment after creation.

**These four values must not be conflated.** Each has its own lifecycle, scope, and owner.

### 2.1. An identifier definition sheet

For every published identifier field, the contract should answer:

1. Who generates the ID: provider, consumer, or third party?
2. Does the ID represent an **order**, a **delivery**, a **processing request**, an **event**, or an **HTTP transaction**?
3. Is the ID unique globally, within a tenant, within a partner, within a resource type, or within a parent resource?
4. Can it change after being published?
5. When a resource is deleted or merged, how is the old ID handled?
6. Is the consumer allowed to parse the ID structure, or must it treat the ID as an opaque string?
7. Is knowing the ID sufficient for access, or are authentication and authorization also required?

If an ID field lacks clear answers, the risk of two systems interpreting it differently usually outweighs any benefit of a nice-looking naming scheme.

## 3. Properties of a stable identifier

### 3.1. Unique within the committed scope

If `shipmentId` is published as system-wide, two different shipments must not share the same value. If it is only unique within a tenant, lookup must accurately identify the tenant.

Example of tenant scope:

```text
GET /v1/tenants/tnt_A/shipments/shp_102
GET /v1/tenants/tnt_B/shipments/shp_102
```

These two URIs can refer to two different resources **if the contract intentionally allows `shp_102` to overlap across tenants**. Without a clear scope, a webhook containing only `shipmentId` could accidentally update the wrong tenant's record.

### 3.2. Unchanged when normal attributes change

An ID should remain unchanged when modifying name, description, address, status, display label, internal ownership, or storage location, **as long as the business object remains the same resource**. An exception such as issuing new IDs after merging or splitting entities must be a published business decision, not an accidental side effect of a migration.

### 3.3. Not arbitrarily reused

Another system may retain `shp_7K3P9F` in history for years. If shipment A is deleted and that code is reissued to B, old references could expose B's information. A generally sound policy is **never to reissue a public ID to another resource within the committed scope and lifecycle**.

Compliance with privacy deletion policies remains mandatory: minimal non-sensitive traces of issued IDs can be retained or ID generators with suitable properties can be used, rather than retaining entire personal profiles indefinitely.

### 3.4. Not tightly coupled to tables, shards, or data regions

Codes like `db3`, `shard-07`, `server-a`, and table names are infrastructure details, unless they are an intentional part of the resource model. Embedding them in URIs makes moving machines or resharding impact consumers. It is better for the provider to maintain mapping/routing internally.

### 3.5. Easy to transmit and store across systems

IDs travel in URIs, JSON, events, reports, and support tools. Rules are needed for data type, length, character set, case sensitivity, canonical form, and encoding when used in paths. Clients should not be required to slice IDs or interpret sequence numbers inside strings to find other data.

## 4. Comparing ID generation strategies

An **opaque ID** is an ID that consumers are asked to treat purely as an identifying value, without relying on the meaning of internal parts. An opaque ID **is not inherently secret or unguessable**.

| Strategy | Example | Advantages | Considerations |
| --- | --- | --- | --- |
| **Auto-increment integer** | `84513` | Short, convenient for tracking and indexing at a single allocator. | Easy to guess sequence or scale; scope must be managed as the system scales. |
| **Type-prefixed opaque ID** | `shp_7K3P9F` | Easy to distinguish resource types, loosely coupled to internal data. | Requires unique generation, clear format, and preventing consumers from inferring uncommitted details. |
| **UUIDv4** | `7fd28f89-6fb7-4b20-a21d-bcbdadcbfd1c` | Very low collision probability when generated properly; hard to guess with proper randomness. | Long, hard to read; still requires authorization. |
| **UUIDv7** | Time-ordered UUID | Can support certain time-based sorting/insertion patterns. | Can leak timestamp metadata; not proof of global business ordering. |
| **ULID** | 26-character string per ULID spec | Compact as a string and lexicographically time-sortable. | Generation/comparison conventions must align; timestamp component can leak. |
| **Business code** | `ORD-2026-00418` | Convenient for humans and reconciliation. | Rules may change, collide across branches, or leak commercial data. |
| **Slug** | `api-fundamentals` | Readable and suited for content URLs. | Prone to renames, collisions, and language dependence. |
| **Composite key** | `/orders/{orderId}/items/{itemId}` | Expresses child resource scope. | Depends on parent relationship and can be complex when transferring ownership or splitting resources. |

For example, UUIDv4 has 122 random bits when generated to spec. It reduces guessability but **does not replace per-resource access control checks**. Time-containing IDs can help performance, but the degree of creation-time exposure should be evaluated.

### 4.1. Why should emails and phone numbers generally not be public IDs?

```text
GET /v1/users/nguyen.van.a@example.test
GET /v1/users/+84901234567
```

Emails and phone numbers can change, be recycled, or constitute personal information. URLs also appear in logs, browsing history, monitoring tools, and shared links. A more stable choice:

```text
GET /v1/users/usr_9M6H2Q
```

The system can still support **searching by email via an authorized API**, without email having to become the immutable identity.

### 4.2. Business keys can still be used if conditions fit

A tightly governed document code that is unique, guaranteed by policy never to change, and causes no data leakage can be a reasonable public ID. Verify those conditions rather than assuming every business key is good or every semantic code is bad.

When unsure, separate the ID from the business code:

```json
{
  "shipmentId": "shp_7K3P9F",
  "carrierTrackingCode": "TRK-2026-001582",
  "status": "IN_TRANSIT"
}
```

`shipmentId` is the resource identifier in the API being designed; `carrierTrackingCode` belongs to the carrier's code system and policies.

## 5. URIs describe resources, not storage structure

URIs should reflect **the resources the provider intends to publish**, such as `/shipments`, `/courses`, `/certificates`, rather than SQL tables, disks, or current servers.

| Need | Illustrative URI | Internal-dependent design to avoid |
| --- | --- | --- |
| Look up a shipment | `GET /v1/shipments/shp_7K3P9F` | `GET /db3/shipment_records/84513` |
| List shipments of an order | `GET /v1/orders/ord_9J4A/shipments` | `GET /tables/order_shipments?fk=84513` |
| Look up a course | `GET /v1/courses/crs_4Z8B1N` | `GET /catalog_table/course_row/37` |
| Read an issued certificate | `GET /v1/certificates/cert_7X3B` | `GET /files/certificates/2026/27.pdf` |
| Track certificate issuance job | `GET /v1/certificate-requests/cerq_5R1T` | `GET /worker-node-2/job-table/91` |

Nouns like `shipments` and `certificates` are part of the **intentional public resource model**. What needs to be hidden are **incidental implementation details**, not the semantics of the resources themselves.

### 5.1. Direct URIs vs. nested URIs

```text
GET /v1/orders/ord_9J4A/shipments
GET /v1/shipments/shp_7K3P9F
```

The first path can list shipments related to an order. The latter accesses a shipment by its own ID. If shipments are independently referenced by other systems, a direct URI usually reduces coupling to the order relationship.

Nesting under a parent resource can be appropriate when the child resource only makes sense within the parent, such as `/orders/{orderId}/items/{lineId}`. However, consider whether the parent relationship can change. If moving tenants, moving orders, or splitting resources would alter the URI, a canonical policy and old-reference handling are required.

### 5.2. Do not use file locations as resource identity

A certificate may be stored in object storage A today and B tomorrow. The API can publish:

```text
GET /v1/certificates/cert_7X3B
GET /v1/certificates/cert_7X3B/document
```

A signed PDF download URL may expire and change on each download. It is a **temporary document access URL**, not a long-term certificate ID. Store the certificate ID in business records and request a fresh download URL when needed.

### 5.3. URI version differs from resource version

`/v1/shipments/shp_7K3P9F` and `/v2/shipments/shp_7K3P9F` can represent the same shipment under two API contracts. Do not conclude `shp_7K3P9F` must change alongside `v1/v2`. Conversely, preserving the ID does not mean the `v1` endpoint is maintained indefinitely; version lifecycles must be clearly published.

## 6. ID formatting rules in URIs and JSON

When defining `shipmentId` as a string, decide:

- Supported character set and length; can it contain hyphens, underscores, or Unicode?
- Are `shp_a1` and `shp_A1` the same ID? Does the contract have a canonical form?
- Is stripping leading zeros, casting to numbers, or auto-normalizing strings allowed?
- When used in a path, which characters must be percent-encoded?
- If new IDs have a different format/length, can older clients still accept them?

Clients should **store IDs exactly as issued by the provider**, treat them as strings, and only interpret officially published structure. Do not increment IDs to find the next object or infer shards from prefixes.

JavaScript example encoding **a single path segment**:

```js
const shipmentId = "shp_7K3P9F";
const url = "/v1/shipments/" + encodeURIComponent(shipmentId);
```

URL encoding does not replace authentication, authorization, or canonical rules on the server. If IDs contain reserved characters, client and server must handle percent-encoding consistently, avoiding double decoding and path ambiguity.

### 6.1. Type-prefixed IDs vs. host-location IDs

A `shp_` prefix is useful for recognizing the resource type. However, an ID like `shard3-eu-server2-84513` can lock the provider into keeping old topology in the contract. If internal routing is truly needed, consider maintaining a server-side resolver/map while publishing a more independent ID.

## 7. Data example: separating public IDs from storage keys

Suppose the provider maintains two values:

- `row_id` used as the internal key and relationships in the current database.
- `public_id` sent in APIs, webhooks, and support documentation.

Illustrative schema:

```sql
-- Conceptual example; types/syntax may vary by DBMS.
CREATE TABLE shipments (
    row_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id VARCHAR(64) NOT NULL UNIQUE,
    order_public_id VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    created_at TIMESTAMP NOT NULL
);
```

Upon receiving `GET /v1/shipments/shp_7K3P9F`, the provider authenticates the caller, obtains a trusted tenant context, looks up the resource by `public_id` within the appropriate scope, and authorizes access. Finally, it returns a representation containing `shipmentId` as the public ID, not `row_id`.

**The SQL example omits tenant for readability.** If IDs are only unique within a tenant, choose a constraint like `UNIQUE(tenant_id, public_id)` and ensure every query uses the proper tenant context. Even if public IDs are global, tenant authorization must still be checked on read.

### 7.1. Migrating DBs without changing public IDs

Before migration:

| Old DB `row_id` | `public_id` | `status` |
| --- | --- | --- |
| `84513` | `shp_7K3P9F` | `IN_TRANSIT` |
| `84514` | `shp_9Q2M4B` | `PENDING` |

After migration:

| New DB `row_id` | `public_id` | `status` |
| --- | --- | --- |
| `301` | `shp_7K3P9F` | `IN_TRANSIT` |
| `302` | `shp_9Q2M4B` | `PENDING` |

Old URIs must still resolve to the right shipments per contract. This requires a migration process that preserves mappings and verifies uniqueness constraints, permissions, states, and external system references. **Merely copying data without testing lookups by published ID is insufficient**.

### 7.2. Changing ID generation for new resources

If version 1 generated `shp_...` and later you want UUIDv7 for new shipments, the provider should not silently re-identify existing shipments. Whether older consumers accept the new format depends on the contract: if you promised IDs are always 10 characters long or match a specific regex, changing the format can break compatibility.

Publish IDs as **opaque strings** with only genuinely necessary constraints, prepare consumer tests, and plan version bumps when needed.

## 8. Request–response journey: creating a resource and returning an ID

Assume the carrier processes shipment creation **synchronously** and issues a public ID:

```http
POST /v1/shipments HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: shipment-order-8245-attempt-1

{
  "clientReference": "order-8245-attempt-1",
  "orderId": "ord_9J4A",
  "package": {
    "weightGrams": 850
  }
}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/shipments/shp_7K3P9F

{
  "shipmentId": "shp_7K3P9F",
  "clientReference": "order-8245-attempt-1",
  "orderId": "ord_9J4A",
  "status": "CREATED"
}
```

Three pieces of information must be kept separate:

- **`shipmentId`**: public ID for the created shipment.
- **`clientReference`**: code linked to consumer intent; uniqueness scope agreed upon by both sides.
- **`Idempotency-Key`**: key preventing duplicate creation across retries, with retention period and differing-payload handling published by the provider.

`Location` indicates the URI of the created resource. If the work was only accepted for later processing, the provider can use `202 Accepted` with a request ID for tracking; do not report `201 Created` if the business meaning of "successfully created" has not yet been achieved per contract.

Subsequent query:

```http
GET /v1/shipments/shp_7K3P9F HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

JSON can update the status **without changing the ID**:

```json
{
  "shipmentId": "shp_7K3P9F",
  "orderId": "ord_9J4A",
  "status": "IN_TRANSIT"
}
```

A `ShipmentStatusChanged` webhook should reference the same `shipmentId` so consumers correlate the event to the right shipment. `eventId` is used to detect duplicate messages, and `sourceVersion` is used to check ordering when supported by the source; those two codes do not replace the resource ID either.

### 8.1. Sequence of identifier layers

```mermaid
sequenceDiagram
    autonumber
    participant C as Order Service
    participant A as Shipping API
    participant D as Internal DB
    C->>A: POST /v1/shipments + Idempotency-Key K
    A->>A: Check permissions and intent K
    A->>D: Save internal row_id and public_id=shp_7K3P9F
    D-->>A: Write succeeded
    A-->>C: 201 Created + Location + shipmentId
    C->>C: Store shipmentId for delivery
    C->>A: GET /v1/shipments/shp_7K3P9F
    A->>D: Look up public ID within permission scope
    D-->>A: Current data
    A-->>C: 200 OK with same shipmentId
    Note over A,D: DB and row_id can change later
    Note over C,A: Public ID is stable by contract
```

The resource ID helps **look up the right resource**; the idempotency key helps **avoid executing duplicate-intent commands**; the request/trace ID helps **investigate a single call**. Each must have a clear scope.

## 9. Avoiding disclosure of storage details and sensitive data

| Detail placed in URI or ID | Risk |
| --- | --- |
| Table name, column, shard code, server | Clients depend on internal architecture; migrations are harder. |
| Predictable sequential keys | Can facilitate enumeration; can reveal record growth rates. |
| Email, phone number, personal information | Can appear in logs, history, shared links, and monitoring tools. |
| Customer or contract name | Can leak commercial relationships and become wrong on rename. |
| Timestamp or region encoded in ID | Can expose creation time or location of the resource. |
| Actual storage path | Clients depend on storage layout and URLs may expire. |
| Increment-by-one rule to find next ID | Consumers construct out-of-contract URLs, causing enumeration and coupling risks. |

### 9.1. Hard-to-guess IDs do not replace authorization

An unguessable UUID can still leak via logs, emails, or links. If merely knowing an ID allows reading someone else's shipment, the API suffers from *broken object-level authorization*.

For every sensitive request:

1. Authenticate the identity or delegated authority.
2. Determine the tenant/scope from a trusted source, not solely from strings in the URL.
3. Check **permissions against the specific resource being requested**.
4. Restrict returned data fields according to permissions.
5. Return consistent errors, avoiding unnecessarily disclosing resources belonging to other tenants.

Knowing `shipmentId` **is not a credential**. If a product needs a link where "anyone with the URL has access", that is a dedicated capability token/link design with requirements for unpredictability, expiration, revocation, and monitoring; it should not be equated with ordinary resource IDs.

### 9.2. Choosing 403 or 404?

An API may return `403 Forbidden` when the caller is authenticated but unauthorized, or `404 Not Found` to avoid disclosing the existence of out-of-scope resources. The choice depends on security policy and the contract. What matters is not letting error differences or response timings create unintended information-probing channels.

## 10. IDs in multi-tenant and multi-partner systems

A single delivery may involve several codes:

| Issuing system | Code type | Example |
| --- | --- | --- |
| Sales platform | `orderId` | `ord_9J4A` |
| Dispatch service | `shipmentAttemptId` | `sat_1X7C` |
| Carrier API | `shipmentId` | `shp_7K3P9F` |
| Last-mile carrier | `trackingCode` | `TRK-2026-001582` |
| Tracing tool | `requestId` | `req-9e82` |

Do not force these codes to be equal for convenience. Each party owns its own **identifier namespace**.

### 10.1. Partner codes can collide

Two carriers both issue code `10001`:

```text
(provider="carrier-A", externalId="10001")
(provider="carrier-B", externalId="10001")
```

These are two distinct mapping keys. If a carrier has multiple sub-accounts or tenants, the account context may also be needed. An event containing only `externalId: "10001"` without the source could cause the system to update the wrong record.

### 10.2. Choosing global vs. per-tenant?

| Option | Benefits | Caveats |
| --- | --- | --- |
| **System-wide unique ID** | Convenient to reference in webhooks, logs, and across services. | Must still enforce authorization per tenant and resource. |
| **Per-tenant unique ID** | Supports existing local business codes. | Every lookup and event requires a trusted tenant context. |
| **URI containing tenant + global ID** | Shows management scope and routing capability. | URI may change if the resource transfers tenants; canonical and alias policies needed. |

If a resource transfers tenants, determine whether it remains **the same resource changing owners**, or is truly a new resource. This decision affects IDs, access permissions, history, and audit; do not let URI style decide on behalf of the business domain.

## 11. Renames, slugs, moves, and resource merges

### 11.1. Slugs can act as aliases

A course named "API Fundamentals" has slug `api-can-ban`. When renamed to "Integration API Design", the slug may become `thiet-ke-api-tich-hop`. If the API uses an independent ID:

```text
GET /v1/courses/crs_4Z8B1N
```

then renaming does not break references in other systems. Public content pages can support:

```text
/courses/api-can-ban                 (old alias)
/courses/thiet-ke-api-tich-hop      (new alias)
/v1/courses/crs_4Z8B1N              (ID-based API URI)
```

When aliases exist, clearly specify the **canonical URI**, slug-change policy, name collisions, alias lifecycle, and redirects. Over HTTP, `301 Moved Permanently` can suit a permanently moved GET URL; `308 Permanent Redirect` preserves method/body. Do not automatically apply redirects to write operations without reviewing clients, retry safety, and the contract.

### 11.2. Changing URI versions while keeping the ID

A provider may migrate `/v1/parcels/{id}` to `/v2/shipments/{id}`. If it is the same resource, a new ID is not necessarily required. However, the `v1` API has its own support lifecycle: old endpoints may be maintained during a transition period, mappings or appropriate redirects published, and then retired per announced policy.

**Stable IDs and stable URIs are two different commitments.** State each commitment explicitly rather than implicitly promising all endpoint versions will exist forever.

### 11.3. Merging two records

If two resources are found to be duplicates and merged, the business must decide:

- Which ID continues as the primary identifier?
- Does the old ID become an alias, a merged tombstone, or stop being accessible?
- Do consumers storing the old ID have a path to find the new result?
- Can the merge relationship be disclosed or is it restricted by privacy?
- How will historical events and reports referencing the old ID be interpreted?

Do not silently replace IDs if other systems store references. If aliases are used, prevent loops, mis-mappings, and privilege escalation when accessing post-merge.

## 12. Resource deletion and ID lifecycle policies

| Situation | Possible response/behavior to consider | Notes |
| --- | --- | --- |
| No resource in permitted scope | `404 Not Found` | Can be used to hide existence of unauthorized resources. |
| Resource permanently deleted and provider wants to announce it | `410 Gone` | Only when known and intentionally disclosing deleted status. |
| Resource no longer active but history retained | Representation containing `CANCELLED` or `ARCHIVED` | Do not confuse business cancellation with record deletion. |
| Resource URI changed | Alias, compatibility endpoint, or redirect | Consider method, cache, and transition lifecycle. |
| Data must be deleted for privacy policy | Delete data per obligation and avoid reissuing IDs appropriately | Do not retain PII indefinitely just to keep aliases. |

Returning `410` is not mandatory in every case. `404` may be sensible for security or minimizing trace retention. However, **never reassign shipment A's ID to shipment B** within the committed scope; historical references to A could accidentally access B's data.

## 13. Changing infrastructure while preserving performance and contracts

Separating public IDs from DB keys provides flexibility, but requires managing indexes, uniqueness, lookups, and migrations.

```mermaid
flowchart TD
    A[Client calls URI with public ID] --> B[API]
    B --> C[Authenticate and determine tenant context]
    C --> D[Look up public ID in appropriate scope]
    D --> E{Resource exists and authorized?}
    E -- No --> F[Respond 403/404 per policy]
    E -- Yes --> G[Read internal state]
    G --> H[Return representation with stable public ID]
```

In real implementations, lookup and authorization checks can be combined in a single tenant-scoped query to prevent misreads and save cost. Do not look up an ID system-wide and return sensitive details before checking permissions.

### 13.1. Index performance

Short numeric IDs, random UUIDs, and time-ordered IDs have different storage/index characteristics depending on the DB. One should not choose purely on assertions like "UUIDs are always slow" or "sequential IDs are always best". Measure under actual load, indexes, row counts, and access patterns. A compact DB key can be used internally with a separate public ID externally.

Place a **uniqueness constraint at the authoritative write store** for IDs in the finalized scope and handle collisions if they arise, rather than merely trusting that an ID generation algorithm will never collide.

### 13.2. ID migration checklist

1. Inventory IDs issued via HTTP, webhooks, exports, and partner systems.
2. Preserve or accurately map public IDs, tenants, relationships, and states.
3. Verify zero lost records and zero duplicate IDs post-migration.
4. Test that old URIs still return the right resource **and enforce the right access permissions**.
5. Test reconciliation against historical events or IDs previously stored by consumers.
6. Monitor abnormal spikes in `404`s, lookup errors, latency, and mapping failures after cutover.

Consumers should not have to know which database management system or storage region the provider migrated to.

## 14. Compatibility when ID formats or URIs change

| Change | Risk | Management approach |
| --- | --- | --- |
| `shipmentId` from JSON number to string | Strongly typed clients may fail parsing. | Publish string type where possible; migrate/version if numeric was already released. |
| Adding a prefix or increasing ID length | Clients validating old regexes will reject it. | Commit only minimal necessary format constraints and test consumers before changing. |
| Changing uppercase/lowercase rules | Clients auto-lowercasing may query wrong records. | Publish canonical form and maintain consistent behavior. |
| Replacing slug with ID in URI | Old bookmarks and integrations break. | Aliases or redirects/compatibility endpoints for an agreed window. |
| Changing IDs during DB migration | External systems lose links. | Preserve public IDs or provide verified forwarding mappings. |
| Global ID switched to per-tenant ID | A single ID value no longer self-identifies the resource. | Update scope contract, permissions, and migration. |
| Reusing IDs after deletion | Old references may open new resources. | Do not reissue within committed scope and lifecycle. |
| Changing carrier-specific codes | Consumers confuse tracking codes with resource IDs. | Keep separate public IDs and source/scope-qualified mappings. |

A change in **ID semantics** can break compatibility even if the URL does not change. Describe IDs as opaque strings where appropriate, reserving the right to change generation algorithms without forcing consumers to interpret internal characters.

## 15. Decision matrix when choosing identifiers

| Question | Choice direction | Needs verification |
| --- | --- | --- |
| Will other systems store long-term references? | Stable public ID, storage-independent. | Lifecycle and lookup ability post-migration. |
| Is there an immutable, unique, non-sensitive business key? | Can be used as ID or secondary lookup field. | Issuance, edit, cancellation, and scoping rules. |
| Can name or slug change? | Independent ID, slug as alias. | Canonical URI and legacy paths. |
| Is data multi-tenant? | Decide global vs. per-tenant ID. | Uniqueness scope and authorization. |
| Do multiple partners issue codes? | Separate public ID and source-qualified external ID mapping. | No cross-partner/account confusion. |
| Possibility of splitting DBs or sharding? | Do not encode storage location into ID. | Lookups/indexes and migration. |
| Are hard-to-guess IDs needed? | Consider opaque IDs with suitable entropy. | Still authenticate, authorize, and rate-limit. |
| Will there be deletes, merges, ownership transfers? | Define aliases/tombstones and reference lifecycles. | No ID reuse corrupting history. |
| Need storage optimization? | Benchmark realistically and use separate internal keys if justified. | Do not trade away long-term contract for local optimization. |

## 16. Acceptance criteria for testing stability and access control

### AC-01 — Renaming does not change identity

```gherkin
Given a course has courseId crs_4Z8B1N
When an administrator changes the course name and slug
Then GET /v1/courses/crs_4Z8B1N still points to the same old resource
And courseId in the response is still crs_4Z8B1N
And old aliases/slugs are handled according to published policy
```

### AC-02 — DB migration still resolves by old ID

```gherkin
Given the consumer has stored shipmentId shp_7K3P9F
When the provider migrates the record to a DB with a different internal row_id
Then GET /v1/shipments/shp_7K3P9F still returns the right shipment per contract
And the response does not expose the new row_id or shard code
And authorization for the resource remains in effect
```

### AC-03 — Knowing an ID does not grant read permission

```gherkin
Given tenant A owns shipment shp_7K3P9F
And consumer tenant B knows that ID value
When consumer B calls GET /v1/shipments/shp_7K3P9F
Then the API applies its deny or hide-resource policy
And does not disclose tenant A's shipment information
```

### AC-04 — Colliding external IDs across partners

```gherkin
Given carrier A has externalId 10001
And carrier B has externalId 10001
When the system receives data from each carrier
Then each code is mapped by its exact source and account scope
And does not mistakenly update the other carrier's shipment
```

### AC-05 — Retry does not change the ID of a created resource

```gherkin
Given the provider created a shipment and issued shipmentId shp_7K3P9F
And the response containing the ID was lost on the network
When the consumer resends the same intent with Idempotency-Key per contract
Then the provider does not create an extra shipment for the same delivery
And the consumer receives or can look up the issued shipmentId
```

### AC-06 — No ID reissuance after deletion

```gherkin
Given public ID shp_7K3P9F previously belonged to shipment A
And shipment A was deleted per retention policy
When the provider creates a different shipment B
Then the provider does not reissue shp_7K3P9F to shipment B
And accesses to the old ID follow lifecycle and authorization policy
```

## 17. Practice exercise: designing IDs for courses and certificates

**Context:** An e-learning platform integrates with an HR system and a certificate issuance service. Initially, course data resides in a table with an auto-increment key. Course names can change; learners can retake courses to earn new certificates under rules; data is expected to be partitioned by organization.

**Tasks:**

1. Identify resources needing public IDs: course, completion, certificate request, issued certificate.
2. Distinguish public IDs from DB keys, external HR IDs, idempotency keys, and request IDs.
3. Propose lookup URIs for the resources and explain when nested URIs should be used.
4. Choose an ID generation mechanism, specifying uniqueness scope, canonical form, non-reissuance policy, and permission checks.
5. Describe consequences when renaming a course, migrating DBs, transferring a learner between two organizations, or revoking a certificate.
6. Write three test cases: rename, DB row ID change, wrong-tenant access.
7. Point out personal data or storage locations to avoid in URIs.

**A reference solution:**

| Resource / purpose | Illustrative ID | Rule |
| --- | --- | --- |
| Course | `crs_4Z8B1N` | Unchanged when editing name or migrating DB. |
| Completion | `cmp_1V6D` | Distinguishes an earlier completion from a valid retake. |
| Certificate request | `cerq_5R1T` | Tracks an asynchronous processing run. |
| Certificate | `cert_7X3B` | Preserved when status changes from `ISSUED` to `REVOKED`. |
| External HR ID | `HR-COURSE-1001` | Stored with source and scope, not conflated with course ID. |
| Idempotency key | `issue-cmp_1V6D` | Kept stable across retries of the same intent. |
| HTTP request ID | `req-a8d2` | Changes per call to aid tracing. |

URIs could be:

```text
GET /v1/courses/crs_4Z8B1N
GET /v1/completions/cmp_1V6D
GET /v1/certificate-requests/cerq_5R1T
GET /v1/certificates/cert_7X3B
GET /v1/certificates/cert_7X3B/document
```

These names illustrate a testable design. **Questions to confirm with the business:** can a single completion yield at most one certificate or can a replacement be reissued? Does transferring organizations change access scope? When two courses are merged, which ID is canonical? Those decisions define resource identity and the contract, not DB column names.

## 18. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Accidentally exposing table names or `row_id` in URIs | DB migration breaks the API. | Choose public IDs intentionally or guarantee stable mappings. |
| Using email/phone as primary ID | Leaks PII, breaks links when contact info changes. | Use stable IDs and authorized search endpoints when needed. |
| Using mutable slugs as immutable keys | Old links break on rename. | Treat slugs as aliases or provide explicit redirects. |
| Using auto-increment integers without authorization | Makes unauthorized resource enumeration easy. | Enforce object-level authorization and access limits. |
| Using UUIDs and treating them as secrets | Still leaks when IDs are shared; skips authorization. | Distinguish IDs from auth tokens/access permissions. |
| Using partner ID as sole ID | Switching carriers or hitting duplicate codes breaks mapping. | Map by provider and scope; issue own public IDs. |
| Using request ID as resource ID | Retries generate new request IDs, hard to reconcile. | Separate business IDs, idempotency, and trace IDs. |
| Clients parsing opaque ID prefixes | New formats break clients. | Store/look up IDs per contract without relying on hidden structure. |
| Reusing deleted IDs | Historical references point to wrong new resources. | Non-reuse policy within committed scope. |
| Changing all public IDs during migration | External systems lose links. | Preserve IDs and test lookups post-migration. |
| Treating temporary download URLs as file identity | Expiring URLs or storage moves break links. | Dedicated resource ID; generate download URLs on demand. |
| Putting tenant in path and skipping permission checks | Easy to tamper with URL to probe other tenants' resources. | Backend authorization by identity and object. |

## 19. Pre-publication URI and ID checklist

- [ ] Business resources and the identity-owning system are identified.
- [ ] Public ID, DB PK, business key, external ID, request ID, idempotency key, and version are distinguished.
- [ ] ID issuer, uniqueness scope, and collision-prevention mechanism are known.
- [ ] ID does not change when editing attributes or migrating data, if it remains the same resource.
- [ ] Policy exists against reusing IDs and for handling deleted/merged resources.
- [ ] URIs publish resource semantics without inadvertently exposing table names, shards, file paths, or topology.
- [ ] PII or commercially sensitive info is avoided in paths unless truly necessary.
- [ ] Contract specifies data type, needed length/charset, canonical form, case sensitivity, and percent-encoding.
- [ ] Rules exist for aliases/slugs, canonical URIs, and redirects on rename.
- [ ] Global vs. per-tenant ID scope is clear; every request checks resource permissions.
- [ ] External IDs are mapped with source and scope.
- [ ] Resource-creation APIs return meaningful IDs/URIs, even when work is asynchronous.
- [ ] Versioning/compatibility policy is finalized before changing ID formats.
- [ ] Stability after migration, authorization, and retries is tested.
- [ ] Consumers are instructed to treat IDs as opaque per contract and not infer internal structure.

**Remember:** a public identifier should say **"which resource is this"** rather than **"where it currently sits in the database"**. By deliberately defining uniqueness scope, ownership, lifecycle, format, and URIs, we preserve the ability to evolve internal architecture while protecting the request–response contract, data, errors, versions, security, reliability, performance, and integration compatibility.
