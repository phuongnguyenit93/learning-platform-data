# Preventing Access to Others' Resources When Identifiers Are Known

## 1. Knowing a Resource Identifier Does Not Grant Access

A shipping platform lets partners track shipments:

```http
GET /v1/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Partner A is permitted to view shipment `SHP-9027`. Partner B accidentally learns the shipment ID via a forwarded email, an old link, or an integration log. If B swaps the ID in the URL and reads A's shipment data, the system has an **object-level authorization flaw** (*Broken Object Level Authorization – BOLA*), often referred to in many contexts as **IDOR** (*Insecure Direct Object Reference*).

The problem **is not whether `SHP-9027` is easy or hard to guess**. Even if an ID is a long UUID, it can appear in URLs, notifications, logs, events, shared content, or be exposed unintentionally. **Every request accessing an object must be authorized based on the caller's identity, requested action, specific object, and context.**

In the **Authorization, Data Isolation, and Privacy** chapter, this is a foundational rule of treating APIs as inter-system contracts: providers must publish not only methods, URIs, and schemas, but also **who may read/edit/delete which resources**, even when a caller already holds a valid token and knows the exact identifier.

> **Core principle:** *An ID locates the object; the authorization decision determines whether the caller may operate on it.* Neither replaces the other.

### 1.1. Four Questions That Must Be Kept Separate

| Question | Example | If Only This Question Is Checked |
| --- | --- | --- |
| **Who is calling?** | Valid token for `partner-B` | Identifies caller only; says nothing about permission on A's shipment |
| **May they perform this action type?** | Has scope `shipments:read` | Broad scope does not establish ownership of a specific shipment |
| **Which object is requested?** | `shipmentId = SHP-9027` | Syntactically valid, existing ID proves no permission |
| **Do relationships/context allow it?** | Shipment belongs to Tenant A, assigned carrier | This is where object-level authorization is decided |

*Authentication* answers **who**; *authorization* answers **what can be done to what**. Authorization can depend on roles, scopes, relationships, resource state, tenant, time, and business policy. HTTPS protects the transport channel; **it does not decide object permissions**.

## 2. Running Data and Authorization Policy Example

Suppose the Logistics API exposes:

```text
GET    /v1/shipments/{shipmentId}
GET    /v1/shipments
PATCH  /v1/shipments/{shipmentId}
DELETE /v1/shipments/{shipmentId}
GET    /v1/shipments/{shipmentId}/documents/{documentId}
POST   /v1/orders/{orderId}/shipments
```

In this example, the system has two **tenants** (organizational customers), accounts, and carriers. Hypothetical data:

| Resource | Owning Tenant | Assigned Carrier | Status |
| --- | --- | --- | --- |
| `SHP-9027` | `TENANT-A` | `CAR-17` | `IN_TRANSIT` |
| `SHP-9028` | `TENANT-A` | `CAR-18` | `PENDING` |
| `SHP-8120` | `TENANT-B` | `CAR-91` | `DELIVERED` |
| `DOC-77` | Document of `SHP-9027` | Per document policy | Shipping label |

Illustrative principals:

| Principal | Verified Identity | Intended Role / Permissions |
| --- | --- | --- |
| `user-a` | Tenant A user | View A's shipments permitted by policy |
| `carrier-17-app` | Carrier 17 application | View/update only shipments assigned to `CAR-17` per specific permissions |
| `user-b` | Tenant B user | Cannot read/edit A's shipments |
| `support-agent` | Internal support agent | Act only under authorized support workflow with auditing |

Example policy rules:

- Tenant A users may read shipments belonging to Tenant A **if their role and internal policy allow it**; not every Tenant A employee sees every shipment by default.
- Carriers may read only **currently assigned** shipments and update only granted fields/states; read permission does not grant delete permission.
- Tenant B users must not learn information about Tenant A shipments.
- Support agents require specific conditions, operation scopes, expiration, and recorded reasons; there must be no “internal bypass.”

Specific policies are defined by the product. **Tenant, carrier, and per-resource relationships are not standard HTTP syntax**, yet once published as an API contract they must be enforced consistently.

## 3. Where Does BOLA/IDOR Happen in the Request Lifecycle?

### 3.1. Anti-Pattern: Look Up by ID and Assume a Valid Token Is Enough

**Flawed** pseudocode:

```text
function getShipment(request):
    principal = authenticate(request.accessToken)
    if principal is null:
        return 401

    shipment = database.findShipmentById(request.path.shipmentId)
    if shipment is null:
        return 404

    return 200 with shipment
```

Here, `user-b`'s token can read `SHP-9027` because **there is no permission check on the shipment itself**. This fails even if:

- `shipmentId` is a hard-to-guess UUID.
- The client connects over HTTPS.
- The API gateway verified the JWT signature.
- The token has a broad `shipments:read` scope.
- The caller only has `read` rather than `write` access.

A scope saying “the client may use the shipment-reading capability” **does not mean** “the client may read every shipment.”

### 3.2. Conceptually Sound Flow

```mermaid
flowchart TD
    A["Request: GET /shipments/{id}"] --> B{"Caller authenticated?"}
    B -->|No| E1["401 or appropriate auth response"]
    B -->|Yes| C["Trusted principal: id, tenant, role/scope"]
    C --> D["Look up object within permitted scope"]
    D --> E{"Policy allows read on object?"}
    E -->|No| E2["403 or 404 per concealment policy"]
    E -->|Yes| F["Select fields permitted for disclosure"]
    F --> G["200 + appropriate representation and metadata"]
```

Crucially, **policy is enforced server-side**, never relying on hidden UI buttons or frontend route guards. In practice, lookup and permission checks can be combined into a principal-scoped query to avoid loading unauthorized data or forgetting checks.

### 3.3. An Authorization Decision Is Multi-Dimensional

The logic can be expressed as:

\[
\mathrm{Allow}(p,a,r,c)
= \mathrm{Authenticated}(p)
\land \mathrm{PermittedAction}(p,a)
\land \mathrm{AllowedRelationship}(p,r,c)
\land \mathrm{ApplicablePolicy}(r,c)
\]

Where `p` is the authenticated principal, `a` is the action such as read/update/delete, `r` is the specific resource, and `c` is context such as tenant, status, carrier, or support assignment. This formula is a **mental model**, not a literal algorithm to copy verbatim.

**Default deny:** when information is insufficient to prove permission was granted, never default to allowing. A policy query error, missing relationship data, or temporarily unavailable authorization mechanism must never degrade into “allow.”

## 4. Identifiers Are Not Secrets or Entry Tickets

### 4.1. Do Not Substitute ID Unpredictability for Authorization

Compare:

```text
/v1/shipments/9027
/v1/shipments/SHP-9027
/v1/shipments/8f2dd4bd-c707-4028-a5f2-120cc778b173
```

Long/random IDs reduce the odds of someone guessing the next ID, yet **prove zero permission** once an ID is shared. All three URIs must enforce the same policy when representing protected resources.

For opaque IDs, clients **should not parse prefixes or substrings to infer tenant, shard, or permissions**. If an API needs to expose status or resource type, publish dedicated semantic fields under proper permission scopes.

### 4.2. Knowing an ID Is Normal Behavior

IDs appear in responses, links, webhooks, order notifications, controlled logs, and data exports. A partner may retain an old ID after a shipping contract ends. **The system must still deny access if current permissions no longer hold**, never treating “previously knew the ID” as a permanent license.

This is why “hiding IDs in the UI” or “returning hard-to-guess IDs” is not a solution to BOLA/IDOR.

### 4.3. Signed URLs and Capability URLs Are a Special Case

A document download URL carrying a **signature or capability token** may be designed so **access authority resides inside the URL itself**. In that case, **the full URL becomes a time-limited bearer credential**, distinct from a regular identifier URI.

For example:

```text
GET https://files.example.test/download/OBJ-77?signature=<opaque-signed-value>&expires=...
```

If a service intentionally uses signed URLs, restrict object scope, permitted actions, expiration, signature protection, and revocation plans where needed. Never log or share the URL like a harmless public link. **Do not assume every `/documents/{id}` is a signed URL**, and do not use long-lived signed URLs to bypass business API authorization governance.

## 5. Tenant Isolation: Filter by Trusted Scope on Every Access

### 5.1. Mistake: Trusting a Client-Supplied `tenantId`

Risky example:

```http
GET /v1/shipments/SHP-9027?tenantId=TENANT-A HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <user-b-token>
```

If the backend takes `tenantId` from the query string as proof of authority, `user-b` can pick any tenant. **Caller-controlled query parameters, paths, and bodies are never trusted sources for confirming authorized tenants.**

Appropriate policy:

1. Authenticate the token/session or workload identity and extract a trusted principal.
2. Verify the active tenant and the principal's membership/delegation via server-side policy.
3. If the API allows selecting `tenantId` in a request, confirm **the chosen tenant belongs to the set the principal may act in**.
4. Enforce filtering by tenant **and object relationships** on every query.
5. Never expose objects from other tenants in bodies, counts, links, search results, or metadata.

### 5.2. Query-Layer Scoping

A query **missing permission predicates** is risky:

```sql
-- Filters only by ID; lacks tenant/permission conditions.
SELECT id, tenant_id, status, recipient_name
FROM shipments
WHERE id = :shipment_id;
```

In an API where every shipment belongs to a tenant and callers see only their active tenant, **add a trusted predicate**:

```sql
-- Illustrative code, not a universal policy for all roles.
SELECT id, tenant_id, status, recipient_name
FROM shipments
WHERE id = :shipment_id
  AND tenant_id = :authorized_tenant_id;
```

Here `authorized_tenant_id` **must come from verified identity/policy**, never directly from user parameters.

Even this query is **insufficient** if permissions within a tenant vary by user or team. For example, a carrier may view only shipments assigned to them:

```sql
-- Example predicate: verified carrier granted read access.
SELECT s.id, s.tenant_id, s.status, s.recipient_name
FROM shipments AS s
WHERE s.id = :shipment_id
  AND s.tenant_id = :authorized_tenant_id
  AND EXISTS (
    SELECT 1
    FROM shipment_assignments AS a
    WHERE a.shipment_id = s.id
      AND a.carrier_id = :verified_carrier_id
      AND a.active = TRUE
  );
```

**Never take `carrier_id` from the request and treat it as a verified identity.** If the principal is a carrier, policy maps it to `verified_carrier_id`. If the principal is a tenant user, a separate permission/membership branch is needed; do not force one SQL pattern onto every role.

### 5.3. Scoping Across API and Data Layers

Complementary controls across layers:

| Layer | Control | Limitation |
| --- | --- | --- |
| API/controller | Enforce identity and action policy | Can be missed if new routes skip middleware |
| Service/domain | Check principal–resource relationships, state | Must stay consistent across multiple paths/operations |
| Repository/ORM | Default query scoping by tenant and permissions | Easily bypassed by raw SQL or admin paths |
| Database Row-Level Security (if available) | Restrict accessible rows per DB context | Requires trusted context setup, roles, and access-path testing |
| API gateway | Route/client authentication and coarse policy | Usually lacks state/relationships for per-object decisions |

**Defense in depth** prevents a single mistake from turning into a mass leak, yet **does not replace clear policy definitions**. If the API and DB enforce conflicting policies or omit tenant context somewhere, bugs still happen.

## 6. Not Just GET: Permissions Must Be Checked per Action

A principal allowed to read a shipment does **not automatically** have permission to edit, cancel, assign a carrier, download documents, or change ownership. Object-level authorization must cover **every HTTP method and action** supported by the API.

| Request | Decision to Evaluate |
| --- | --- |
| `GET /shipments/SHP-9027` | May the caller read this shipment's data? |
| `HEAD /shipments/SHP-9027` | May they receive metadata or existence signals for this shipment? |
| `PATCH /shipments/SHP-9027` | May they update this shipment, the requested fields, and state? |
| `DELETE /shipments/SHP-9027` | May they delete/cancel under business rules right now? |
| `GET /shipments/SHP-9027/documents/DOC-77` | May they read **both the document and the document–shipment link**? |
| `POST /orders/ORD-5831/shipments` | May they create a shipment for **that order** in that tenant/partner scope? |
| `POST /shipments/SHP-9027:assign` | May they assign carriers and choose the target carrier? |
| `GET /shipments?status=IN_TRANSIT` | Are all items in the collection within readable scope? |

### 6.1. Reading Does Not Imply Writing

`carrier-17-app` may be allowed to read `recipientName` and status on `SHP-9027` to deliver it, yet only allowed to update status to `PICKED_UP` or `DELIVERED` along the workflow. It must not change `tenantId`, `declaredValue`, or the recipient via an arbitrary `PATCH`.

**Object-level authorization** governs access to the object. **Property-level authorization** governs which fields on that object the caller may read or edit. Both are needed: permitting a read while leaking unnecessary payment info still violates privacy.

### 6.2. Permissions on Body Fields and Referenced Relationships

Example:

```http
POST /v1/orders/ORD-5831/shipments HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "carrierId": "CAR-17",
  "pickupAddressId": "ADDR-81",
  "packages": [{"weightGrams": 800}]
}
```

The server must check that the caller is permitted to create a shipment for **`ORD-5831`**, is allowed to use carrier `CAR-17` and address `ADDR-81`, and that the relationships are valid. Checking only `orderId` in the path while ignoring IDs in the body is insufficient.

A common flaw is **mass assignment/over-posting**: the server binds every JSON field straight into a data model, letting clients pass `ownerId`, `tenantId`, or `isAdmin` to alter permissions or ownership. Use **writable field allowlists**, enforce field-level checks, and prevent clients from setting server-managed ownership attributes.

### 6.3. An Action Endpoint Can Target Two Objects

For example, `POST /shipments/{id}:transfer` with `targetCarrierId` in the body involves more than the source shipment. Policy must consider the initiator, current shipment, holding carrier, and receiving carrier. Checking only “may the caller edit the shipment” without verifying the **transfer target** can expose data to an unauthorized organization.

## 7. Nested URIs Do Not Replace Parent–Child Relationship Checks

A nested endpoint:

```http
GET /v1/orders/ORD-5831/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
```

carries **two identifiers**. The server must guarantee:

1. The caller is allowed to view order `ORD-5831` under the endpoint's policy.
2. `SHP-9027` actually belongs to or links to order `ORD-5831`.
3. The caller is allowed to read **that specific shipment** and the returned fields.

A buggy implementation might fetch only by `shipmentId`:

```text
shipment = findById(shipmentId) // ignores orderId in URL
return shipment
```

A user can then swap `shipmentId` inside a parent URL they are allowed to read to pull a shipment from another order. **The path looks parent-scoped, yet the backend never enforced the relationship.**

Illustrative policy-scoped query:

```sql
SELECT s.id, s.order_id, s.status
FROM shipments AS s
JOIN orders AS o ON o.id = s.order_id
WHERE s.id = :shipment_id
  AND o.id = :order_id
  AND o.tenant_id = :authorized_tenant_id
  -- Additional user/carrier/object policy predicates required.
;
```

This illustrates **relationship and tenant** enforcement, not a promise that this query alone suffices for every API. For many-to-many relationships, check the actual join/membership table instead of assuming a single foreign key.

## 8. Collections, Search, and Pagination Can Also Leak Data

Protecting `GET /shipments/{id}` alone is not enough. Other tenants' data can surface through:

- `GET /shipments` or collections scoped by customer, carrier, or order.
- `GET /shipments?trackingCode=...`, full-text search, or status filters.
- `totalCount`, facets, statistics, autocomplete, ID lists, and suggested links.
- Pagination cursors, CSV exports, batch APIs, and reporting endpoints.
- Webhook subscriptions or event streams.

### 8.1. Semantically Sound Order of Operations

For a list request:

```http
GET /v1/shipments?status=IN_TRANSIT&limit=20 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <carrier-17-token>
```

Public semantics must match:

```text
AllowedShipments = shipments carrier-17 is permitted to read
Filtered         = AllowedShipments ∩ (status = IN_TRANSIT)
Ordered          = sort(Filtered, published rules)
Page             = paginate(Ordered, limit, cursor)
```

Never fetch 20 shipments across **all tenants first**, strip out unauthorized items, and return system-wide `hasMore`/`totalCount`. That leaks data volume and breaks pagination semantics. Implementations may optimize execution order, provided **observable output** reflects only the authorized dataset.

### 8.2. Cursors Must Bind to the Permission Scope

A cursor is data the client sends back to fetch the next page. If the cursor encodes offsets, internal keys, or filter states, **the client must not be able to tamper with it to switch scopes**. The server must verify the cursor token, query conditions, sort, tenant, and principal/permission context.

If permissions are revoked between pages, the next page must not keep returning previously permitted data merely because the cursor was created earlier. The contract should specify cursor lifetime, invalidation/expiration detection, and snapshot consistency. **A stale snapshot is not a pass to bypass current permissions.**

### 8.3. Do Not Leak Through Counts, Facets, or Errors

If `user-b` has no permission to view `SHP-9027`, then:

```text
GET /v1/shipments?trackingCode=SHP-9027
```

must not return Tenant A's shipment data. Depending on the contract, the result may be an empty collection `200 {"data": []}`; a detail endpoint may return `404` to avoid confirming existence. **Counts, suggestions, facets, and metadata must enforce the same permission scope**, even when the main body filters properly.

## 9. Return `401`, `403`, or `404` When a Caller Knows Someone Else's ID?

HTTP status codes can leak information if used inconsistently. Distinguish:

| Scenario | Potentially Appropriate Response | Interpretation |
| --- | --- | --- |
| Missing or invalid credentials | `401 Unauthorized` with proper challenge | Not validly authenticated |
| Authenticated, lacks permission on the object | `403 Forbidden` | Action denied for this principal |
| Want to conceal whether object exists from this principal | `404 Not Found` | API may **hide** existence of forbidden resources |
| Valid ID syntax, resource does not exist | `404 Not Found` | No representation at this URI |
| Resource once existed, permanently removed, and safe to disclose | `410 Gone` under appropriate conditions | Do not use to disclose history of unauthorized objects |
| Has read permission, lacks delete permission | `403` or `404` per concealment policy | Must check **action**, not just read permission |

**`404` does not prove “the ID has never existed.”** An API may intentionally return the same response for nonexistent resources and forbidden resources to curb existence probing.

### 9.1. Example Concealment Response

```http
GET /v1/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <user-b-token>
```

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/resource-not-found",
  "title": "Resource not found",
  "status": 404,
  "code": "SHIPMENT_NOT_FOUND"
}
```

This is an **illustrative convention** for a resource that must not be disclosed. Never return:

```json
{
  "code": "ACCESS_DENIED",
  "detail": "Shipment SHP-9027 belongs to TENANT-A, while you are TENANT-B"
}
```

because it directly leaks the tenant/object relationship you want to protect. Status, body, headers, and caching must stay consistent so another code path does not confirm existence after the main route returned `404`.

### 9.2. Do Not Expect Perfect Concealment from Status Alone

Two endpoints returning identical `404` codes whose **latency, response size, metadata, or redirect behavior** differ noticeably can still leak resource existence. Test side channels according to risk and keep sensitive details out of responses/logs, while never promising “switching 403 to 404 makes inference impossible.”

Also, `404` responses can be cached under HTTP semantics in some contexts. For sensitive resources and permission-dependent responses, `Cache-Control: no-store` as shown helps avoid unintended storage or reuse.

### 9.3. Bad Authentication Is Not an Arbitrary `404`

If a token is missing or invalid on an authenticated API, `401` with an appropriate `WWW-Authenticate` header is usually the right signal. Concealing an object when an **authenticated** caller lacks permission is a separate decision. Do not turn every failure into `404` if that breaks the auth contract and prevents consumers from knowing when to refresh credentials.

## 10. Prevent Leaks in Responses, Fields, and Links

### 10.1. Return Only Fields Necessary for the Authorized Subject

Even when `carrier-17-app` may read `SHP-9027`, it does not need **billing addresses, card details, internal support notes, or recipient history**. Contracts should tailor representations to each role/context and exclude sensitive fields.

Example minimal response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "SHP-9027",
  "status": "IN_TRANSIT",
  "carrierId": "CAR-17",
  "deliveryCity": "Ho Chi Minh City"
}
```

**Never send full database objects and rely on the UI to hide fields.** The server must filter data prior to serialization, including nested objects, expanded relationships, debug fields, and secondary endpoints.

### 10.2. `ETag` and `304` Still Require Authorization

A client may send:

```http
GET /v1/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <carrier-17-token>
If-None-Match: "shipment-rev-4"
```

If the carrier was unassigned after obtaining that ETag, the server **must not return `304 Not Modified` as if access still stood**, letting the client keep using cached sensitive data. Conditional requests and cache validators apply **after checking current access permissions**, and ETags should reflect the representation the caller is allowed to see.

A resource may have distinct representations per permission level; using a single global ETag without considering representation and cache context can cause leaks or update errors.

### 10.3. Documents, Images, and Download URLs

An endpoint `GET /shipments/SHP-9027/documents/DOC-77` must verify:

- Document `DOC-77` is genuinely attached to `SHP-9027`.
- The caller has permission to read both the shipment and **the document type**.
- Data or signed URLs are not exposed in public caches or out-of-policy logs.
- When permissions are revoked, no new signed URLs are issued; for already-issued valid URLs, assess TTL risk and invalidation capabilities.

**A document is an authorized resource**, not a file path anyone can download once they know the filename.

## 11. Updates, Deletes, and Permission Changes Must Be Safe Under Concurrency

### 11.1. Check-Then-Write Can Introduce Races

Suppose:

1. `carrier-17-app` is allowed to update `SHP-9027` while assigned.
2. The API checks permissions and sees `CAR-17` is assigned.
3. Another transaction reassigns the shipment to `CAR-18`.
4. The first request proceeds to write delivery status.

Without write-time guards, the service can let the old carrier update the shipment after losing permission.

For mutable invariants, use transactions, write-time conditional checks, or an appropriate consistency model. Conceptual SQL:

```sql
-- Example only for an authenticated carrier caller;
-- also check action policy and valid state transitions.
UPDATE shipments
SET status = :new_status
WHERE id = :shipment_id
  AND tenant_id = :authorized_tenant_id
  AND assigned_carrier_id = :verified_carrier_id
  AND status = :expected_status;
```

The application must verify **affected row count**, distinguish missing/unauthorized/conflict per policy, and prevent assignment changes from slipping past concurrency controls. This query alone is **not** sufficient if permissions also depend on memberships, other relation tables, or assignments in another service.

### 11.2. `If-Match` Protects Versions, Not Authorization

A client reads an ETag and sends:

```http
PATCH /v1/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
If-Match: "shipment-rev-4"
Content-Type: application/merge-patch+json

{"status": "DELIVERED"}
```

`If-Match` prevents overwriting a stale version, usually returning `412 Precondition Failed` on mismatch. Yet **having an ETag proves no current permission**, and a caller knowing another shipment's ETag still cannot edit it. Always check action, resource, and version together.

### 11.3. Never Use Retries or Idempotency Keys to Bypass New Permissions

A prior `POST` succeeded, but the response was lost. When the client retries with the same `Idempotency-Key`, the server reconciles intent/result per contract—**never treating the key as a credential replacing authorization**. Keys can be scoped by principal, tenant, and operation so another caller reusing the same key cannot retrieve recorded results.

If permission has since been revoked, whether to replay the prior response or withhold sensitive details must be carefully defined: never let an idempotency store become a backdoor around authorization.

## 12. Service-to-Service Delegation and the “Confused Deputy” Risk

A typical architecture includes:

```mermaid
flowchart LR
    U["Client / Partner"] --> G["API Gateway"]
    G --> S["Shipments Service"]
    S --> D["Documents Service"]
    S --> O["Orders Service"]
    G -. "Authenticated principal" .-> S
    S -. "Verified permission context" .-> D
```

The gateway can validate tokens, yet downstream services still need to know **whom the request serves and what is permitted**. If `Shipments Service` uses its own admin credentials to fetch **any** `DOC-77` from `Documents Service` using a client-supplied ID, it becomes a *confused deputy*: a privileged service tricked into acting for an unprivileged caller.

Mitigations:

- **Propagate verified identity context** over trusted channels; never accept client-forged headers like `X-User-Id`/`X-Tenant-Id`.
- **Enforce authorization in the resource-owning service**, or via a consistent policy decision/authorization service applied on every access path.
- Scope service credentials to least privilege; never use broad internal tokens to skip end-user checks.
- When delegating across services, use token exchange/delegation or signed assertions suited to the architecture, verifying audience/scope and expiration.
- Log **both original caller and intermediary service** for audit, rather than attributing every action to a generic service account.

**Headers are trustworthy only because of boundary controls and source verification**, not because their name starts with `X-Verified-`. If the backend is directly reachable from the Internet, those headers can be spoofed.

## 13. Valid Cases: Cross-Tenant Sharing, Handoffs, and Support

Data isolation **does not forbid all cross-tenant interaction**. A logistics platform may share a shipment with a carrier, recipient, insurance partner, or support team. In those cases, model **explicitly authorized relationships**.

| Case | Example Valid Policy | Conditions to Protect |
| --- | --- | --- |
| Assigned carrier | `CAR-17` reads status/delivery address as needed | Active assignment, restricted fields and actions |
| Recipient tracking | Dedicated link/token with limited read access | Hide internal docs, TTL/revocation as needed |
| Carrier handoff | Authorized dispatcher switches `CAR-17` to `CAR-18` | Revoke old access, grant new access, handle races |
| Support agent | Access with reason, scope, and expiration | Audit, approval, and risk-based monitoring |
| Multi-tenant reporting | Authorized reporting service on qualifying data | No row-level or re-identifiable leaks beyond purpose |

In particular, an API may let a principal belong to **multiple tenants**; relying on a single fixed `tenantId` claim in a token may be insufficient. Determine the **selected active tenant and per-tenant permissions** from a trusted source. Conversely, a token issued for Tenant A never automatically grants access to Tenant B just because the client sends `tenantId=B`.

**Permissions have a lifecycle.** Removed memberships, reassigned orders, expired partner contracts, and suspended users must all affect access decisions consistently per the published model.

## 14. Testing Against BOLA/IDOR with a Principal–Resource–Action Matrix

### 14.1. Do Not Test Only One Valid User

A test `GET /shipments/SHP-9027 -> 200` with Tenant A's token proves only the **happy path**. Run **negative authorization** tests across other users/partners and every operation type.

| Test ID | Principal | Resource / Action | Expected Outcome |
| --- | --- | --- | --- |
| A01 | Authorized `user-a` | Read `SHP-9027` | `200` and permitted fields only |
| A02 | `user-b` (Tenant B) | Read `SHP-9027` | `403`/`404` per policy; no data leaked |
| A03 | `carrier-17-app` | Read assigned `SHP-9027` | Succeeds within read scope |
| A04 | `carrier-17-app` | Read `SHP-9028` assigned to another carrier | Denied, even in same tenant |
| A05 | `carrier-17-app` | `PATCH` disallowed field | Denied; data unchanged |
| A06 | Read-only `user-a` | `DELETE /shipments/SHP-9027` | Denied; state unchanged |
| A07 | No token | Read protected shipment | `401` / proper challenge |
| A08 | Valid token, missing scope | Read/update forbidden action | Denied per policy |
| A09 | `user-b` | `GET /shipments?trackingCode=SHP-9027` | No unauthorized data; counts/facets leak nothing |
| A10 | `user-b` | `HEAD /shipments/SHP-9027` | No leaked existence metadata |
| A11 | `user-b` | `GET /orders/ORD-5831/shipments/SHP-9027` | No privilege bypass even knowing both IDs |
| A12 | Caller owning another order | Pass A's `orderId` or `pickupAddressId` in body | Reject unauthorized reference |
| A13 | Valid caller | Pass another `tenantId` in query/body | Never switches authority based on input |
| A14 | Valid caller | Pass `ownerId`/`isAdmin` in PATCH | Blocks editing forbidden ownership fields |
| A15 | Former carrier after unassignment | Read/update via saved ID | Denied under current permissions |
| A16 | Newly assigned carrier | Read/update within granted scope | Succeeds under new policy |
| A17 | Caller got ETag before revocation | GET with `If-None-Match` | Must not return `304` bypassing checks |
| A18 | Caller got cursor before revocation | Next page | Never returns newly unauthorized items |
| A19 | `user-b` | Reuse `user-a`'s idempotency key | Never receives A's result or secrets |
| A20 | Caller without document access | Download `DOC-77` via route/download | Denied or no URL issued |
| A21 | Read-only caller lacking subscribe right | Subscribe webhook to another's shipment | Denied; no sensitive events sent |
| A22 | Support agent without valid assignment | Cross-tenant access | Denied; no “internal shortcut” |
| A23 | Intermediary service with broad token | Read doc by ID caller lacks access to | Service credentials never bypass caller checks |
| A24 | Caller writing as access is revoked | PATCH racing with transfer | Never writes after policy ceases to hold |

**Verification goes beyond status codes:** also verify no sensitive data appears in bodies, headers, error details, shared logs, counts, caches, or webhooks, and that no unauthorized updates/deletes occurred.

### 14.2. Automated Scenario Examples

```gherkin
Feature: Isolate shipment access by tenant and carrier

  Scenario: Tenant B user knows Tenant A shipment ID
    Given shipment SHP-9027 belongs to TENANT-A
    And user-b is authenticated in TENANT-B
    When user-b calls GET /v1/shipments/SHP-9027
    Then the API returns 404 per the example concealment policy
    And the response contains neither Tenant A's name nor shipment data

  Scenario: Carrier knows ID but is not assigned
    Given shipment SHP-9028 is assigned to CAR-18
    And carrier-17-app is authenticated successfully
    When carrier-17-app calls PATCH /v1/shipments/SHP-9028
    Then the API rejects the update
    And shipment SHP-9028 data and status remain unchanged

  Scenario: Carrier assignment is revoked
    Given CAR-17 was permitted to read SHP-9027
    And the API reassigns SHP-9027 to CAR-18
    When carrier-17-app calls GET /v1/shipments/SHP-9027 again
    Then the API denies access per current permissions
    And does not return 304 just because the client holds an old ETag
```

**Test fixtures must be tightly controlled:** which tokens belong to which tenants, which shipments belong to which carriers, who can read/edit, transfer states, and document permissions. Uncontrolled fixtures cause false passes or flaky tests as assignments change.

### 14.3. Test Every Access Path, Not Only the Main Endpoint

For the same shipment, check:

```text
GET /v1/shipments/{id}
HEAD /v1/shipments/{id}
GET /v1/shipments?trackingCode={id}
GET /v1/orders/{orderId}/shipments
GET /v1/shipments/{id}/documents
POST /v1/shipments/{id}:assign
PATCH /v1/shipments/{id}
DELETE /v1/shipments/{id}
```

Also test search, exports/reports, batches, webhooks, file storage, and directly reachable internal routes. One well-protected route **does not prove other routes are safe**.

## 15. Common Design Flaws and Fixes

| Problematic Design | Why It Fails | Protection |
| --- | --- | --- |
| Relying on unpredictable UUIDs | IDs leak elsewhere | Check permission on every object |
| Validating JWT only, skipping resource check | Valid token does not authorize every ID | Scope + tenant + relationship + action policy |
| Trusting `tenantId`/`ownerId` in body | Caller chooses their own scope | Derive identity from trusted source; verify relationships |
| Controller calls `findById(id)` and returns directly | Missing scoping or policy | Principal-scoped queries/policies |
| Frontend-only authorization | APIs can be called directly | Mandatory server-side enforcement |
| Checking GET but omitting PATCH/DELETE | Knowing an ID enables unauthorized edits | Per-action checks on every request |
| Nested route uses only child ID | Ignores parent–child link | Check both IDs and actual relationship |
| Granting access just for sharing a tenant | Roles/assignments may restrict within tenant | Check membership and specific permissions |
| Filtering results after pagination | Counts, page totals, hasMore leak data | Scope result set prior to pagination semantically |
| Sending all fields and hiding in UI | Data already reached the caller | Server-side projection/field-level authorization |
| Returning `404` with differing bodies for forbidden resources | Reveals existence | Consistent concealment error design |
| Using ETag/cursor/idempotency key as an entry pass | Metadata is not authorization | Re-verify current permissions before use |
| Long-lived signed download URLs with no revocation | Links can be forwarded | Scope, TTL, URL protection, and revocation rules |
| Checking permission once before write | Permissions can change mid-flight | Protect invariants at write time |
| Trusting client-sent identity headers | Easily forged | Verify/overwrite at trust boundary |

## 16. Compatibility and Operations When Tightening Authorization

Proper authorization is a security requirement, yet policy changes still affect API consumers:

- A client used to reading all tenant shipments that is now restricted to assigned ones may see more `403`/`404` responses.
- New tokens need narrower scopes; legacy apps must request proper permissions instead of holding overly broad keys.
- Export or report endpoints may return fewer records once properly scoped.
- Old cursors/caches may stop working across tenant or permission changes.
- Cross-tenant staff/support rules may require new approval and audit flows.

**Never delay fixing a critical vulnerability just to preserve unauthorized access**, yet manage the rollout like a contract change: notify affected consumers without leaking data, supply clear error codes and valid upgrade paths, run regression tests, and monitor post-release metrics.

### 16.1. Observing Deviations Without Leaking Data

Useful signals:

| Signal | Purpose |
| --- | --- |
| Denied request count per endpoint and action | Spot abused paths or misconfigured permissions |
| `403`/`404` counts by principal class | Separate integration issues from out-of-scope probing |
| Membership/assignment change counts | Correlate permission grants/revocations |
| Exported volume per tenant within allowed scope | Catch oversized exports |
| Cross-tenant support actions | Verify reasons, approvals, durations, and audits |
| Cache hits, cursor failures, stale permissions | Spot state/caching bypasses |

Logs should capture request/correlation ID, verified principal, action, allow/deny decision, and policy code at safe detail levels. **Never log raw tokens, unnecessary sensitive data, or build dashboards exposing other tenants' objects.** Observability data itself needs access controls and retention limits.

## 17. Case Study: One ID Appearing in Multiple Places

A two-company order platform uses:

```text
TENANT-A:
  Order ORD-5831
  Shipment SHP-9027
  Document DOC-77

TENANT-B:
  User user-b with valid token
```

Exposed API:

```text
GET   /v1/orders/{orderId}
GET   /v1/orders/{orderId}/shipments/{shipmentId}
GET   /v1/shipments/{shipmentId}/documents/{documentId}
PATCH /v1/shipments/{shipmentId}
GET   /v1/shipments?orderId={orderId}
```

`user-b` learns all three IDs after being mistakenly CC'd on an email from a Tenant A employee.

**Questions:**

1. Why is B's `shipments:read` token not enough to read `SHP-9027`?
2. If `user-b` sends `?tenantId=TENANT-A` or `ownerId=TENANT-A`, how must the server respond?
3. On nested URI `/orders/ORD-5831/shipments/SHP-9027`, what relationships must the server check?
4. Can `GET /shipments?orderId=ORD-5831` return `totalCount=1` even if it omits item details?
5. If B learns an `ETag` or cursor from A, can they retrieve cached content or the next page?
6. If A shares a time-limited signed URL for a document, how does that differ from knowing `documentId`? What risks need managing?
7. If an assigned carrier has access revoked mid-`PATCH`, what prevents the unauthorized update?
8. If a support agent genuinely needs to view A's shipment, how should valid access be modeled without an unconditional shortcut?

**Analysis hints:** IDs are locators, not permissions; scopes govern action classes rather than replacing object authorization; tenants and relationships must come from verified identity/policy; filters, cursors, counts, ETags, and files must all obey the same boundary; signed URLs acting as standalone credentials require TTL, scope, and revocation; updates must guard assignment state at write time; support access needs explicit scope, expiration, and audit.

## 18. Checklist Before Publishing APIs with Resource Identifiers

1. **Principals clearly defined:** users, apps, carriers, service accounts, and how credentials map to trusted identities.
2. **Actions clearly defined:** read, list, create, update, delete, transfer, download, subscribe, and export do not share permissions by default.
3. **Object relationships clearly defined:** tenant, owner, membership, assignment, state, and valid sharing policies.
4. **Every ID checked:** in paths, queries, bodies, links, nested routes, batches, webhooks, and file access.
5. **Caller-declared scopes never trusted:** client-supplied tenant/owner/role do not grant access; verified against server identity/policy.
6. **Queries scoped consistently:** single lookup, collection, search, count, facets, cursor, and reports.
7. **Proper field-level authorization:** do not read/write attributes beyond need; prevent mass assignment of ownership fields.
8. **Proper cache/metadata boundaries:** ETags, `304`, shared caches, signed URLs, cursors, and idempotency keys never bypass permissions.
9. **Proper inter-service authorization:** gateway forwards only verified context; downstream rejects forged headers and never uses service privileges to act outside caller authority.
10. **Permission changes handled:** revocation, transfer, membership expiration, and write-time race conditions.
11. **Intentional denial responses:** `401`/`403`/`404` clear, consistent, and never disclosing concealed objects.
12. **Negative contract tests in place:** multiple principals, tenants, actions, IDs, and states; verify zero unauthorized data or side effects.
13. **Observability, audit, and compatibility plans:** never log secrets, govern monitoring data, and assess policy-tightening impact.

## 19. Summary

**Preventing access to others' resources when identifiers are known** is an **object-level authorization** problem, not a problem of making IDs hard to guess. A valid token, a general scope, a tidy nested URL, or a secure HTTPS channel are all **insufficient** to authorize access to a specific order, shipment, or document.

APIs must enforce **deny-by-default**, verify principal and action, bind resources to real tenants and relationships, filter returned data and fields, and protect secondary paths such as collections, cursors, caches, files, webhooks, and downstream services. Permissions must be re-evaluated as state changes, especially at write time. When these commitments are reflected in error contracts and negative tests, systems can integrate via stable IDs and URIs while isolating data and protecting privacy properly.
