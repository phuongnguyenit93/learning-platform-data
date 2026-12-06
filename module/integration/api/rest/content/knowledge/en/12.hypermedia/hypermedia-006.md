# State- and Permission-Dependent Links

## 1. Hypermedia Answers the Question: What Can Be Done Next?

In REST APIs, resources have URIs, representations describe state, and HTTP methods express operations. Yet not every caller may perform every operation on the same resource at all times. A **DRAFT** order can be submitted for approval; once **APPROVED**, submitting it again makes no sense. Even in **SUBMITTED**, a manager may approve it while the creator may only view or cancel per policy.

**Hypermedia** enriches data with **navigation links and actionable capabilities** relevant to the current context. This principle is called **HATEOAS — Hypermedia as the Engine of Application State**: the client reads a representation, inspects server-provided links/actions, and chooses the next interaction step.

This lesson belongs to the **Hypermedia** chapter of the **INTEGRATION_API_REST** module. It connects REST design grounded in resources, URIs, HTTP methods, status codes, and data contracts with authentication, authorization, caching, idempotency, OpenAPI, error handling, and testing using Java/Spring or equivalent technologies.

Learning objectives:

1. Distinguish **links**, **actions/affordances**, and **actual execution authorization**.
2. Generate links conditioned on **state, role, owner, tenant**, and business rules.
3. Represent hypermedia with **HAL** and **Siren** without mistaking GET links for write operations.
4. Handle the window between displaying an action and receiving the command: re-checking permissions, ETags, state, and resolving conflicts.
5. Design caching, API contracts, tests, and client UIs suited to hypermedia.

**Key principle:** an advertised action is only a **capability presented by the server at read time**. **Hiding links is not a security mechanism**. Action endpoints must still authenticate, authorize, and verify state at processing time.

## 2. Three Concepts to Keep Separate

| Concept | Question Answered | Example |
|---|---|---|
| **Link** | Which resources can be navigated to, and how do they relate to the current resource? | `self`, `collection`, `items`, `history` |
| **Action / affordance** | What operation exists, using which method, URI, body type, and input fields? | `POST /v1/orders/{id}/approvals` |
| **Authorization** | Is the current principal **truly** permitted to do it? | Manager in same tenant, not the order creator, permitted to approve |

A `self` link identifies the resource's URI. An `approve` action can describe a POST and input form. The UI inspects that action to enable the **Approve** button. The server handling the POST must still verify everything from scratch since clients can bookmark URLs, build URLs themselves, or act on stale representations.

### 2.1. Relation Types Are Not URL Patterns

A link consists of a **target URI** and a **relation type** (`rel`) stating semantics. Common relations such as `self`, `next`, `prev`, and `collection` should be used accurately. For custom business operations, publish extension relations with stable meanings, such as:

~~~text
https://api.example.com/rels/submit-order
https://api.example.com/rels/approve-order
https://api.example.com/rels/cancel-order
~~~

Clients can search by **known relations/actions** instead of assembling `/orders/{id}/approvals` across multiple code paths. Avoid misleading relation names; for instance, `next` does not mean "approve order" merely because that is the next screen.

### 2.2. Hypermedia Differs from a Static Endpoint Catalog

A representation that always emits `submit`, `approve`, `cancel`, and `delete` across every state and user is merely a static path catalog and barely helps clients understand the workflow. Hypermedia's value comes from **links/actions reflecting current capabilities**; public navigation such as help docs can still always be included.

## 3. End-to-End Scenario: Order Requiring Approval

Suppose an internal multi-tenant system stores each order at `/v1/orders/{orderId}` containing:

~~~json
{
  "id": "o-17",
  "tenantId": "tenant-a",
  "createdBy": "user-7",
  "status": "DRAFT",
  "totalAmount": "2400000",
  "currency": "VND",
  "version": 4
}
~~~

This exercise uses four illustrative states—**DRAFT**, **SUBMITTED**, **APPROVED**, and **CANCELLED**—with sample rules. Do not assume every application shares this workflow.

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT: Create order
    DRAFT --> SUBMITTED: Owner submits for approval
    DRAFT --> CANCELLED: Owner cancels
    SUBMITTED --> APPROVED: Manager approves
    SUBMITTED --> CANCELLED: Owner cancels before approval
    APPROVED --> [*]
    CANCELLED --> [*]
~~~

### 3.1. Participating Roles

- **Owner:** order creator; views only permitted orders within the tenant; may submit or cancel depending on state.
- **Manager:** authorized manager within the tenant; approves **SUBMITTED** orders **not created by themselves** per separation-of-duties rules.
- **Auditor:** permitted to view resources and audit history within audit scope; cannot mutate state.
- **Out-of-scope user:** not permitted to view the order; return a neutral 404 to avoid disclosing existence if policy requires.

### 3.2. Server-Emitted Action Matrix

| Status | Principal Permitted to View | `submit` | `cancel` | `approve` |
|---|---|---|---|---|
| **DRAFT** | Owner | Yes | Yes | No |
| **DRAFT** | Manager/Auditor | No | No | No |
| **SUBMITTED** | Owner | No | Yes | No |
| **SUBMITTED** | Manager other than creator | No | No | Yes |
| **SUBMITTED** | Auditor or manager who created the order | No | No | No |
| **APPROVED** | Any authorized viewer | No | No | No |
| **CANCELLED** | Any authorized viewer | No | No | No |
| Any | Unauthorized viewer / different tenant | Do not return representation | No | No |

Authorized viewers may receive `self`, `items`, and `history` subject to separate permissions on each child resource. Omitting an action **does not remove the endpoint**, nor does it prevent direct URI calls; the server must block invalid requests.

### 3.3. Server Decision Flow

~~~mermaid
flowchart TD
    A["GET /v1/orders/{id}"] --> B{"Authenticated?"}
    B -->|No| C["401 + WWW-Authenticate"]
    B -->|Yes| D{"Allowed to view resource?"}
    D -->|No| E["Neutral 404"]
    D -->|Yes| F["Build representation and valid read links"]
    F --> G{"Owner + DRAFT?"}
    G -->|Yes| H["Add submit"]
    G -->|No| I{"Owner + DRAFT/SUBMITTED?"}
    H --> I
    I -->|Yes| J["Add cancel"]
    I -->|No| K{"Manager != creator + SUBMITTED?"}
    J --> K
    K -->|Yes| L["Add approve"]
    K -->|No| M["Return representation"]
    L --> M
~~~

The diagram simplifies conditions for clarity. Real policies may also check action permissions, spending limits, payment status, period close, or business locks. **Visibility scope** must be resolved before generating sensitive links.

## 4. Shared Policy, Checked at Two Distinct Times

A centralized policy service can provide:

~~~text
OrderPolicy.canView(actor, order)
OrderPolicy.canReadItems(actor, order)
OrderPolicy.canSubmit(actor, order)
OrderPolicy.canCancel(actor, order)
OrderPolicy.canApprove(actor, order)
~~~

The **representation assembler** uses them to choose actions; the **command handler** uses the exact same rules to authorize actual mutations. Avoid maintaining one set of `if` conditions for GET link generation and a diverging set in POST handlers.

Even with shared rules, there are two independent moments:

1. **GET:** the server evaluates actions from the read state, telling the client what is possible **at that moment**.
2. **POST/PATCH/DELETE:** the server **re-checks** principal, owner/tenant, version, policy, and state inside an appropriate transaction.

A shared policy does not automatically synchronize across two HTTP requests. While the user reads the screen, someone else may approve/cancel the order or an admin may revoke a role. Handle this with ETags and conditional errors rather than attempting to lock the order for the entire time a user views a page.

## 5. HAL Links vs. Siren Actions

Not every media type can express methods and payloads. Pick a format matching your needs:

| Representation | Strengths | Limitations |
|---|---|---|
| **HAL** (`application/hal+json`) | Clean `_links` relations and `_embedded` resources | Standard links convey only relation and `href`; do not natively specify method, body, or preconditions |
| **Siren** (`application/vnd.siren+json`) | Entities, links, and `actions` with `name`, `method`, `href`, `type`, `fields` | Clients must understand Siren; actions never replace authorization |
| **HAL-FORMS** | Combines HAL with form templates describing actions | Requires agreement on the extension and client support |
| **JSON:API links** | Resource and relationship links per JSON:API conventions | Links do not natively describe arbitrary workflow commands |
| **Custom JSON with availableActions** | Compact within a closed ecosystem | Must define methods, relations, bodies, statuses, versions, errors, and compatibility rules yourself |

### 5.1. HAL for Owner Viewing DRAFT

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Cache-Control: no-store
ETag: "order-o-17-v4"

{
  "id": "o-17",
  "status": "DRAFT",
  "_links": {
    "self": {"href": "/v1/orders/o-17"},
    "items": {"href": "/v1/orders/o-17/items"},
    "curies": [{
      "name": "ops",
      "href": "https://api.example.com/rels/{rel}",
      "templated": true
    }],
    "ops:submit-order": {"href": "/v1/orders/o-17/submissions"},
    "ops:cancel-order": {"href": "/v1/orders/o-17/cancellations"}
  }
}
~~~

Here `ops:submit-order` and `ops:cancel-order` are extension relations expanded via CURIE/URI. **HAL itself does not declare that POST must be used.** Clients rely on the relation/profile contract, OpenAPI, or an affordance-capable media type. Never send GET to an approval-creation path simply because an `href` appeared.

### 5.2. Siren Describes Executable Operations

Response to the owner when the order is DRAFT:

~~~http
HTTP/1.1 200 OK
Content-Type: application/vnd.siren+json
Cache-Control: no-store
ETag: "order-o-17-v4"

{
  "class": ["order"],
  "properties": {
    "id": "o-17", "status": "DRAFT", "version": 4
  },
  "links": [
    {"rel": ["self"], "href": "/v1/orders/o-17"},
    {"rel": ["items"], "href": "/v1/orders/o-17/items"}
  ],
  "actions": [
    {
      "name": "submit",
      "title": "Submit for approval",
      "method": "POST",
      "href": "/v1/orders/o-17/submissions",
      "type": "application/json",
      "fields": []
    },
    {
      "name": "cancel",
      "title": "Cancel order",
      "method": "POST",
      "href": "/v1/orders/o-17/cancellations",
      "type": "application/json",
      "fields": [{"name": "reason", "type": "text"}]
    }
  ]
}
~~~

Response when an authorized manager views **SUBMITTED**:

~~~json
{
  "class": ["order"],
  "properties": {"id": "o-17", "status": "SUBMITTED", "version": 5},
  "links": [{"rel": ["self"], "href": "/v1/orders/o-17"}],
  "actions": [{
    "name": "approve",
    "title": "Approve order",
    "method": "POST",
    "href": "/v1/orders/o-17/approvals",
    "type": "application/json",
      "fields": [{
        "name": "expectedOrderVersion",
        "type": "number",
        "value": 5
      }]
  }]
}
~~~

An auditor authorized to read the same resource receives `actions: []`. A user outside the tenant receives 404 rather than a representation confirming the order exists.

The examples use POST to create business resources **submission/cancellation/approval**. If an action requires no body, the contract may allow an empty body; if declaring `type=application/json` with fields, the server must define the exact expected JSON shape. Do not assume every workflow command must use child collection URIs like these.

### 5.3. Choosing a Media Type

If clients only need **navigation** and already know how to invoke endpoints, HAL can suffice. If clients must discover **methods, input fields, and actions** at runtime, Siren or HAL-FORMS is a better fit. A custom `availableActions` JSON field can work in a private ecosystem as long as conventions remain consistent and documented.

Adopting hypermedia does not eliminate OpenAPI or domain documentation. Clients still need to understand relation/action meanings, authentication, inputs, expected outcomes, and errors.

## 6. State Can Change Between Reading and Clicking an Action

Hypermedia reflects a **snapshot of state at GET time**. Example:

~~~mermaid
sequenceDiagram
    participant O as Owner
    participant A as Order API
    participant M as Manager
    O->>A: GET /orders/o-17
    A-->>O: SUBMITTED, cancel action
    M->>A: POST /orders/o-17/approvals
    A-->>M: APPROVED
    Note over O: Screen still shows Cancel button
    O->>A: POST /orders/o-17/cancellations
    A-->>O: 409 Conflict, order already APPROVED
    O->>A: GET /orders/o-17
    A-->>O: APPROVED, cancel omitted
~~~

This is **time-of-check to time-of-use (TOCTOU)**: when viewing the order, `cancel` was allowed, yet before execution the conditions changed. You cannot eliminate this purely by "hiding buttons fast enough," because network requests, user roles, and databases mutate independently.

### 6.1. Proper Handling at the Target Endpoint

A command handler should:

1. Authenticate the caller and derive tenant/role/scope from trusted sources.
2. Load the order within the **authorized visibility scope**; return 404 when concealing existence.
3. Verify **action permissions**, including separation of duties and organizational bounds.
4. Verify **business state** of the order at execution time.
5. Enforce concurrency control via transactions, locking, or compare-and-set on version.
6. Commit the new state and appropriate events/audits, then return the matching HTTP status.

If conditions no longer hold, return a contracted error and let the client **re-GET the representation**. Never execute a command solely because "the link was emitted on the previous GET."

### 6.2. Transaction Boundaries and Concurrent Mutations

Suppose two managers both see `approve` on a SUBMITTED order and POST almost simultaneously. Without safeguards, the application could create **two approval records**, send duplicate notifications, or trigger billing side effects twice.

One safeguard:

~~~text
POST approve(orderId, actor, expectedOrderVersion)
  -> authenticate and resolve tenant
  -> check approval permission and actor != owner
  -> transaction:
       read/lock order within tenant
       verify status = SUBMITTED and version matches
       transition status to APPROVED, increment version
       insert approval record with appropriate unique constraint
       insert audit + outbox events
     commit
  -> 201 Created with approval Location
~~~

Use **unique constraints** or idempotency keyed by business identity to protect against retries. If a second request arrives after the order is APPROVED, the server never re-runs the workflow; it either replays the stored result if matching the idempotency key, or reports a conflict for a distinct intent.

## 7. Preconditions: Apply ETags to the Right Resource

**ETag** is an HTTP validator for a representation. On an order GET, the server may return:

~~~http
GET /v1/orders/o-17 HTTP/1.1

HTTP/1.1 200 OK
ETag: "order-o-17-v5"
Content-Type: application/vnd.siren+json
~~~

When updating **the order's own URI**, `If-Match` is the standard choice to prevent lost updates:

~~~http
PATCH /v1/orders/o-17 HTTP/1.1
Authorization: Bearer <access-token>
If-Match: "order-o-17-v5"
Content-Type: application/merge-patch+json

{"description": "Purchase lab equipment"}
~~~

If the validator does not match the current representation, the server returns **412 Precondition Failed**. If the API requires `If-Match` and the client omits it, it can return **428 Precondition Required**. `If-Match` performs **strong validator** comparison; do not use weak ETags expecting this precondition check to match.

### 7.1. Do Not Automatically Reuse a Parent Resource's ETag on a Different URI

For **POST /v1/orders/o-17/approvals**, the target URI is the **approvals collection**, not `/v1/orders/o-17`. Under HTTP semantics, `If-Match` is a precondition on the **request's target resource**. Thus, **do not automatically** take an ETag from GET order, send it as `If-Match` on POST approvals, and assume it protects the order's version under standard HTTP rules.

Two valid designs depending on your contract:

| Design | Stale-State Protection Mechanism | Typical Error Code |
|---|---|---|
| **PATCH directly on /orders/{id}** for allowed edits | `If-Match` against the Order's ETag; validate state and permissions in transaction | **412** on validator mismatch |
| **POST /orders/{id}/approvals** creating an action resource | Request carries `expectedOrderVersion` or an explicitly defined business condition; server CAS-checks Order version | **409** when version/state changed per contract |

Example POST carrying version in body:

~~~http
POST /v1/orders/o-17/approvals HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: approve-o17-req82

{"expectedOrderVersion": 5}

HTTP/1.1 201 Created
Location: /v1/orders/o-17/approvals/ap-82
Content-Type: application/json

{"id":"ap-82","orderId":"o-17","status":"APPROVED"}
~~~

**expectedOrderVersion** and **Idempotency-Key** here are API-specific conventions. Both must be validated and checked/stored within an appropriate transaction. In a Siren action, `expectedOrderVersion` can be modeled as a numeric field or documented in relation/action guidance.

### 7.2. Permission-Dependent Representations Also Need Proper Validators

Suppose two users view the same Order with status=SUBMITTED, yet only the manager sees `approve`. If the ETag is derived solely from the Order's version, it would be **identical** for two representations with different actions. In conditional GETs or caching, this easily causes erroneous hits.

The ETag of a **permission-dependent representation** must reflect the **actual representation** and context where the validator applies. Derive the validator from the order version combined with permission/policy version, or from canonicalized representation bytes where design allows. Never emit the same strong validator for two differing representations in a way that lets caches or `304 Not Modified` serve wrong actions.

## 8. Structuring Workflow Operations in the API

The example actions are modeled as outcome resources:

~~~text
GET  /v1/orders/{orderId}                       # read Order
GET  /v1/orders/{orderId}/items                 # read items
POST /v1/orders/{orderId}/submissions           # submit for approval
POST /v1/orders/{orderId}/approvals             # approve
POST /v1/orders/{orderId}/cancellations         # cancel
GET  /v1/orders/{orderId}/approvals/{approvalId} # read approval record
~~~

POST can create a business record and update the Order's state. However, **not every state transition requires a separate verb-like endpoint**. If an operation simply updates an attribute with clear permissions, PATCH on the Order may fit better. Choose models based on **resource identity, consistency, auditability, and lifecycle** instead of forcing one convention everywhere.

### 8.1. HTTP Contract

| Scenario | Suitable Code | What the Client Must Understand |
|---|---|---|
| GET visible resource | **200 OK** | Body holds current state and available actions |
| Missing/invalid credentials on protected endpoint | **401 Unauthorized** | Accompanied by appropriate `WWW-Authenticate` challenge |
| Not permitted to view or existence must be hidden | **404 Not Found** | Prevents guessing whether IDs exist |
| Allowed to view, forbidden from approving | **403 Forbidden** | Cannot perform action even when URI is known |
| Has permission, but order no longer SUBMITTED | **409 Conflict** | Business state conflict; re-GET to refresh |
| `If-Match` on target resource failed | **412 Precondition Failed** | Representation changed since validator was issued |
| Missing mandatory precondition | **428 Precondition Required** | Supply required precondition per contract |
| Approval record created successfully | **201 Created** | Includes `Location` of new resource |
| Command succeeded with no body needed | **204 No Content** | No response body |
| Task accepted for async processing | **202 Accepted** | Provides operation/status resource to track; does not claim approval finished |

For syntactically valid requests rejected due to **business input rules** (such as an invalid cancellation reason), 400 or 422 can be used per contract. Never return 200 with `{"success":false}` to mask HTTP failures, and avoid defaulting to 404 solely because an action was absent from a GET response.

### 8.2. Idempotency for Side-Effecting Actions

A user may click approve, experience a timeout, and retry. For approval-creation POSTs, keep **Idempotency-Key** constant for the same intent, storing the request fingerprint, principal/scope, execution status, and outcome. Retries with matching key and payload within retention return the saved outcome **without creating a second approval**. Reusing the same key with a different payload must be rejected per contract.

If the action sends emails, records audits, or notifies downstream services, protect **side effects** via transaction/outbox and idempotent consumers. Ensuring Order flips to APPROVED once does not automatically guarantee emails are sent only once.

Never send POST automatically just because a client discovers a new link. Approvals, payments, and deletions must originate from **explicit user intent or authorized workflows**, paired with bounded retries and proper confirmations.

## 9. Security: Conditional Links Do Not Replace Authorization

### 9.1. Do Not Leak Other Tenants' Resources

Never load an Order by ID across the entire database and generate links before checking the principal. A read query can constrain scope directly:

~~~sql
SELECT o.*
FROM orders o
WHERE o.id = :orderId
  AND o.tenant_id = :authenticatedTenantId
  AND (
      o.created_by = :principalId
      OR :hasTenantManagerReadPermission = TRUE
      OR :hasTenantAuditReadPermission = TRUE
  );
~~~

Permission flags in this query must originate from a **trusted policy**, never client-supplied booleans. In larger systems, access rules may live in an access-control service or row-level security, but the result must be identical: **build representations and links strictly from resources the caller is authorized to view**.

### 9.2. Fine-Grained Operation Authorization

The server must evaluate together:

- **Identity:** valid token/session, verified principal and tenant.
- **Resource scope:** Order belongs to the right tenant and parent; knowing an ID grants zero authority.
- **Action permission:** whether a manager has approve rights or read-only rights; when an owner may cancel.
- **Separation of duties:** creators cannot self-approve if policy forbids it.
- **Business invariants:** state permits transition, limits/period-close allow it, required data is complete.
- **Concurrency:** operation does not use stale versions or violate state under races.

**Hiding a link** does not stop someone from calling the endpoint directly. Conversely, **showing a link** does not guarantee the caller still holds permission when the request arrives. Therefore, authorization is mandatory at routes/services; checking during hypermedia generation is solely a UX guide.

### 9.3. A Link's Mere Presence Can Leak Sensitive State

A `refund` action can reveal an order was paid; a `review-fraud` link can disclose fraud investigation status; `users/{id}/suspend` can reveal admin roles. Consequently, **beyond hiding data fields**, links, action titles, relations, form defaults, and target URIs must all respect disclosure policies.

When a caller is unauthorized to know an order exists, return a neutral 404; never return `actions: []` with a real `id`, `Location`, ETag, or links pointing to hidden resources.

### 9.4. Links Are Not Credentials

An ordinary URI does not grant access. Clients must supply credentials properly; enforce CSRF defenses for cookie-based sessions, configure tight CORS origins, and apply rate limits to sensitive commands. If using **signed action URLs** with embedded capability tokens, recognize the risk of leakage via logs, referrers, and history—and enforce strict expirations, scopes, revocation, secret protection, and replay guards. Never place access tokens or sensitive data in `href` purely for frontend convenience.

### 9.5. URIs and Reverse Proxies

Never construct absolute links blindly from untrusted `Host` or `X-Forwarded-Host` headers: attackers can spoof hosts to inject malicious links. Use configured base URLs, trusted proxy headers, and HTTPS—or emit relative links when the contract and clients support them. Clients following cross-domain links need proper trust policies, especially backend clients to prevent SSRF.

## 10. Caching and Permission Changes

Hypermedia depending on state **and principal** is prone to caching bugs: two callers hitting the same URI receive different actions, or a single user loses a role right after a GET.

| Response Type | Caching Approach | Risk If Misconfigured |
|---|---|---|
| Order with owner/role-specific actions | `Cache-Control: no-store` is the conservative default | Shared cache could serve a manager's `approve` to the owner |
| Public resource with generic navigation links | `public` with suitable TTL | Clients follow stale links after state changes |
| Per-user representation, non-sensitive, private cache acceptable | `private` + short max-age + invalidation | Revoked permissions leave old actions visible |
| Conditional GET response | ETag/Last-Modified must reflect representation variant | `304` causes client to reuse outdated permission actions |
| Resource mutated by command | Return updated representation or link to re-GET | UI falls out of sync with committed state |

**Vary: Authorization** does not guarantee every CDN isolates permissions cleanly. For private data, avoid shared caching unless cache keys, invalidation, and isolation are rigorously engineered and tested. `Cache-Control: no-store` instructs caches not to retain responses, yet **does not replace authorization**: clients may still hold previously rendered UI state.

### 10.1. Do We Need Instant Push Updates for New Actions?

Not necessarily. Simple UIs re-GET after a command succeeds; real-time systems can listen for notifications and re-GET representations. **Push events merely signal a need to resync**, never granting perpetual client authorization.

If permissions or state change while a user views a screen, stale actions can remain visible until the next GET. That is expected; clients handle **403/409/412** and refresh the UI upon server rejection.

## 11. Java/Spring: Separating Policy, Assembler, and Command Handler

The implementation examples use **Java 17+, Spring Boot 3, Spring Security, and Spring HATEOAS**. These snippets illustrate responsibility boundaries; a runnable application still needs imports, entities, repositories, DTOs, mappers, JWT config, security filters, transactions, and test fixtures. Never copy an isolated snippet and assume an app is secure.

### 11.1. Data Model and Caller Representation

~~~java
enum OrderStatus {
    DRAFT, SUBMITTED, APPROVED, CANCELLED
}

record Actor(
    String userId,
    String tenantId,
    Set<String> permissions
) {
    boolean can(String permission) {
        return permissions.contains(permission);
    }
}

record OrderView(
    String id,
    OrderStatus status,
    String totalAmount,
    long version
) {}
~~~

`Actor` must be built from an **authenticated identity** and permissions **verified or loaded from an authoritative source**. Never read `tenantId` or permission lists from query parameters or request bodies. If permissions can be revoked immediately, do not trust stale token claims indefinitely; apply appropriate verification, short TTLs, or revocation strategies.

### 11.2. Policy Capturing State and Role Rules

~~~java
@Component
class OrderPolicy {
    boolean canView(Actor actor, OrderEntity order) {
        if (!actor.tenantId().equals(order.getTenantId())) {
            return false;
        }
        return actor.userId().equals(order.getCreatedBy())
            || actor.can("orders.read.all")
            || actor.can("orders.audit");
    }

    boolean canReadItems(Actor actor, OrderEntity order) {
        return canView(actor, order)
            && actor.can("orders.items.read");
    }

    boolean canSubmit(Actor actor, OrderEntity order) {
        return canView(actor, order)
            && actor.userId().equals(order.getCreatedBy())
            && actor.can("orders.submit")
            && order.getStatus() == OrderStatus.DRAFT;
    }

    boolean canCancel(Actor actor, OrderEntity order) {
        return canView(actor, order)
            && actor.userId().equals(order.getCreatedBy())
            && actor.can("orders.cancel")
            && (
                order.getStatus() == OrderStatus.DRAFT
                || order.getStatus() == OrderStatus.SUBMITTED
            );
    }

    boolean canApprove(Actor actor, OrderEntity order) {
        return canView(actor, order)
            && actor.can("orders.approve")
            && !actor.userId().equals(order.getCreatedBy())
            && order.getStatus() == OrderStatus.SUBMITTED;
    }
}
~~~

The example mandates `canView` before adding any action to avoid leaking cross-tenant resources. Real systems may add department or amount limits; keep those rules in the policy and re-verify them inside execution transactions.

### 11.3. Assembler Producing Conditional HAL Links

~~~java
@Component
class OrderRepresentationAssembler {
    private final OrderPolicy policy;

    OrderRepresentationAssembler(OrderPolicy policy) {
        this.policy = policy;
    }

    EntityModel<OrderView> toModel(
            OrderEntity order, Actor actor, OrderView view) {
        String base = "/v1/orders/" + order.getId();

        EntityModel<OrderView> model = EntityModel.of(view);
        model.add(Link.of(base).withSelfRel());

        if (policy.canReadItems(actor, order)) {
            model.add(Link.of(base + "/items").withRel("items"));
        }
        if (policy.canSubmit(actor, order)) {
            model.add(Link.of(base + "/submissions")
                .withRel("https://api.example.com/rels/submit-order"));
        }
        if (policy.canCancel(actor, order)) {
            model.add(Link.of(base + "/cancellations")
                .withRel("https://api.example.com/rels/cancel-order"));
        }
        if (policy.canApprove(actor, order)) {
            model.add(Link.of(base + "/approvals")
                .withRel("https://api.example.com/rels/approve-order"));
        }
        return model;
    }
}
~~~

Spring HATEOAS provides `EntityModel` and `Link` to express resources and link relations. The snippet emits relative links to avoid host coupling; **extension relation URIs must have semantic documentation**. This builds **HAL links**, not method/field-rich Siren actions. If using Siren, build a Siren assembler/serializer or matching affordance support and test output media types.

### 11.4. Controller Serving Only Authorized Resources

~~~java
@RestController
@RequestMapping("/v1/orders")
class OrderQueryController {
    private final OrderReadService orders;
    private final OrderRepresentationAssembler assembler;
    private final ActorFactory actors;

    OrderQueryController(
            OrderReadService orders,
            OrderRepresentationAssembler assembler,
            ActorFactory actors) {
        this.orders = orders;
        this.assembler = assembler;
        this.actors = actors;
    }

    @GetMapping(
        path = "/{id}",
        produces = "application/hal+json"
    )
    ResponseEntity<EntityModel<OrderView>> get(
            @PathVariable String id,
            @AuthenticationPrincipal Jwt jwt) {

        Actor actor = actors.fromVerifiedJwt(jwt);
        OrderEntity order = orders.findVisibleOrder(actor, id);
        OrderView view = orders.toView(order);

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(assembler.toModel(order, actor, view));
    }
}
~~~

`findVisibleOrder` must check tenant/owner and read policies, returning a neutral 404 when the ID does not exist or is hidden per contract. This example **does not compute an ETag solely from the Order's version**, because actions depend on principal and permissions. When adding conditional GET support, compute validators reflecting the permission variant as noted in Section 7.

### 11.5. Command Handler Does Not Trust Advertised Actions

~~~java
record ApproveOrderRequest(long expectedOrderVersion) {}

@RestController
@RequestMapping("/v1/orders/{orderId}/approvals")
class OrderApprovalController {
    private final OrderCommandService commands;
    private final ActorFactory actors;

    OrderApprovalController(
            OrderCommandService commands,
            ActorFactory actors) {
        this.commands = commands;
        this.actors = actors;
    }

    @PostMapping
    ResponseEntity<ApprovalView> approve(
            @PathVariable String orderId,
            @Valid @RequestBody ApproveOrderRequest request,
            @RequestHeader("Idempotency-Key") String key,
            @AuthenticationPrincipal Jwt jwt) {

        Actor actor = actors.fromVerifiedJwt(jwt);
        ApprovalView result = commands.approve(
            actor, orderId, request.expectedOrderVersion(), key
        );
        URI location = URI.create(
            "/v1/orders/" + orderId + "/approvals/" + result.id()
        );
        return ResponseEntity.created(location)
            .cacheControl(CacheControl.noStore())
            .body(result);
    }
}
~~~

The controller **must never** accept a client-sent `canApprove=true` flag to bypass policy. The service guards against replays and races:

~~~text
approve(actor, orderId, expectedVersion, idempotencyKey):
    validateAuthenticatedPrincipal(actor)
    validateIdempotencyKeyScopeAndPayload(...)
    transaction:
        order = readOrderWithinTenantForUpdate(orderId, actor.tenantId)
        if order absent or not visible: 404
        if not policy.canApprove(actor, order): 403 or 409
            # 403 if lacking permission; 409 if authorized but wrong state
        if order.version != expectedVersion: 409 STALE_ORDER
        createApprovalRecordOnce(...)
        updateOrderStatus(APPROVED) and incrementVersion(...)
        insertAuditAndOutboxRecords(...)
        storeIdempotentOutcome(...)
    return persistedApproval
~~~

Real implementations should distinguish **permission failures** from **state errors** before choosing 403 vs. 409; the pseudocode shows check placement rather than collapsing both into one error. **Idempotency records** must be coordinated transactionally so identical keys never create two approvals; never store outcomes solely in in-memory caches. Long-running commands or external calls may need an operation resource and `202 Accepted` instead of holding HTTP connections open.

### 11.6. Mapping Exceptions to Problem Details

~~~java
@RestControllerAdvice
class OrderProblemHandler {
    @ExceptionHandler(OrderStateConflictException.class)
    ResponseEntity<ProblemDetail> stateConflict() {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT,
            "Order state has changed; please reload the order."
        );
        p.setType(URI.create(
            "https://api.example.com/problems/order-state-conflict"
        ));
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .cacheControl(CacheControl.noStore())
            .body(p);
    }
}
~~~

In production applications, add handlers for missing preconditions, validation, idempotency errors, and hidden resources. Security layers handle 401/403 appropriately without exposing internal owner, tenant, or role details in public error bodies. The `application/problem+json` contract per **RFC 9457** lets clients branch on `type`/`status` rather than parsing localized strings.

## 12. Hypermedia Client: Looking Up Actions Instead of Guessing Paths

A client can follow this sequence:

~~~mermaid
flowchart LR
    A["GET Order"] --> B["Read status and actions"]
    B --> C{"approve action present?"}
    C -->|Yes| D["Show Approve button"]
    C -->|No| E["Hide/disable approve feature"]
    D --> F["User confirms"]
    F --> G["POST to href, body, auth"]
    G --> H{"Succeeded?"}
    H -->|Yes| I["Re-GET Order"]
    H -->|403/409/412| J["Show change and re-GET"]
~~~

Clients **should not** hardcode "managers always have an approve button" or build `/orders/{id}/approvals` from the ID when the action is absent. At the same time, clients must understand action meanings to render sensible UI: relations decouple URLs, yet **do not replace domain knowledge**.

### 12.1. Siren Client Pseudocode

~~~javascript
async function renderOrder(orderUrl) {
  const response = await apiGet(orderUrl);
  const entity = await response.json();

  const approve = (entity.actions ?? [])
    .find(action => action.name === "approve");

  approveButton.hidden = !approve;
  if (approve) {
    approveButton.onclick = async () => {
      const expectedOrderVersion = entity.properties.version;
      const result = await apiPost(approve.href, {
        expectedOrderVersion
      }, { idempotencyKey: getOrCreateKeyForThisIntent() });

      if (result.status === 409 || result.status === 403) {
        showMessage("Order or permissions have changed.");
      } else if (!result.ok) {
        showMessage("Unable to complete request.");
      }
      await renderOrder(orderUrl);
    };
  }
}
~~~

This is **frontend pseudocode**, omitting auth, cookie CSRF defenses, timeouts, network handling, and real state management. `getOrCreateKeyForThisIntent()` must return the **same key when retrying one intent** while generating a fresh key for a new intent; avoid generating a new key on every timeout click and duplicating side effects.

### 12.2. What If the Client Encounters an Unknown New Action?

Clients should safely ignore **unknown relations/actions** rather than guessing methods or executing them automatically. For known actions that are absent, UIs can hide the button or show a generic notice; absence **must not be assumed to mean missing role**, as it may stem from business state, tenant rules, limits, or other policies.

If the product needs to explain **why an operation is unavailable**, provide a properly **authorized capability/eligibility endpoint** or safe reason codes. Never stuff sensitive details into every response solely to enrich disabled-button tooltips.

### 12.3. Designing Clients Across Devices and Versions

Hypermedia lets servers update target URLs or introduce new operations without forcing clients to rebuild paths. Still, compatibility depends on:

- Do relation/action names keep the same semantics when URLs change?
- Do clients support the new form's media type and schema?
- When an action is removed, do clients handle its absence without crashing?
- Are final states and post-command refresh paths clearly defined?
- Do older clients safely ignore unsupported new actions?

**Never change the semantics of a published relation.** When a command's meaning or payload changes incompatibly, introduce a new version/profile/rel or a planned migration.

## 13. OpenAPI Contracts and Relation Documentation

Hypermedia returns capabilities **at runtime**, while OpenAPI documents **URIs, methods, schemas, responses, and errors** up front. Clients inspect Siren to discover active actions; once recognizing `approve`, they rely on the contract for payload and outcomes. Both complement each other.

| Topic | What Must Be Documented |
|---|---|
| Media types | `application/vnd.siren+json` vs. `application/hal+json`; content negotiation |
| Relations/actions | Meanings of `self`, `items`, `submit`, `cancel`, `approve` |
| Presence conditions | State, role, owner, tenant, and business prerequisites |
| Execution | HTTP method, target URI, content type, fields, and preconditions |
| Idempotency | `Idempotency-Key`, scope, retention, and duplicate-retry behavior |
| Outcomes/errors | 200/201/202/204, 401/403/404/409/412/428, `Location` |
| Caching | `Cache-Control`, scope, ETag behavior for permissioned variants |
| Compatibility | Relation/profile versions, safe ignoring of new actions by older clients |

OpenAPI `links` can describe **design-time links between operations**; they do not replace actions dynamically computed from state and principal in runtime responses.

### 13.1. Simplified OpenAPI 3.1 Example

~~~yaml
openapi: 3.1.0
info:
  title: Orders Hypermedia API
  version: 1.0.0
paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      summary: Read order and caller-appropriate actions
      description: >
        Siren response advertises only actions valid at GET time.
        Every command re-verifies permissions and state.
      security:
        - bearerAuth: []
      parameters:
        - $ref: "#/components/parameters/orderId"
      responses:
        "200":
          description: Order permitted for viewing
          content:
            application/vnd.siren+json:
              schema:
                $ref: "#/components/schemas/OrderSiren"
        "401":
          description: Missing or invalid authentication
          headers:
            WWW-Authenticate:
              schema:
                type: string
        "404":
          description: Order absent or not disclosed
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
  /v1/orders/{orderId}/approvals:
    post:
      operationId: approveOrder
      summary: Create order approval decision
      description: >
        Authorized manager other than creator can approve a SUBMITTED
        order; requires version and idempotency key.
      security:
        - bearerAuth: []
      parameters:
        - $ref: "#/components/parameters/orderId"
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [expectedOrderVersion]
              properties:
                expectedOrderVersion:
                  type: integer
                  format: int64
                  minimum: 0
      responses:
        "201":
          description: Approval created and order updated
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Approval"
        "401":
          description: Invalid credentials
        "403":
          description: Forbidden from approving
        "404":
          description: Order absent or not disclosed
        "409":
          description: Invalid state, stale version, or idempotency conflict
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
components:
  parameters:
    orderId:
      name: orderId
      in: path
      required: true
      schema:
        type: string
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    OrderSiren:
      type: object
      required: [class, properties, links]
      properties:
        class:
          type: array
          items:
            type: string
        properties:
          type: object
          properties:
            id:
              type: string
            status:
              type: string
              enum: [DRAFT, SUBMITTED, APPROVED, CANCELLED]
            version:
              type: integer
        links:
          type: array
          items:
            type: object
            required: [rel, href]
            properties:
              rel:
                type: array
                items:
                  type: string
              href:
                type: string
                format: uri-reference
        actions:
          type: array
          items:
            type: object
            required: [name, method, href]
            properties:
              name:
                type: string
                enum: [submit, cancel, approve]
              method:
                type: string
                enum: [POST]
              href:
                type: string
                format: uri-reference
              fields:
                type: array
                items:
                  type: object
    Approval:
      type: object
      required: [id, orderId, status]
      properties:
        id:
          type: string
        orderId:
          type: string
        status:
          type: string
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
~~~

This example depicts the **Siren variant**. If using HAL, change the media type and schemas accordingly. Production specs must add full `submit`/`cancel` details, Siren field schemas per profile, body limits, error codes, security, and contract tests. OpenAPI cannot infer the caller's runtime role to strip actions dynamically.

### 13.2. Relation/Action Documentation for Clients to Know Methods

~~~text
Relation: https://api.example.com/rels/approve-order
Meaning: Approve an Order in SUBMITTED state.
Method: POST
Target: URI provided by the response.
Content-Type: application/json
Payload: expectedOrderVersion from the viewed Order.
Header: Idempotency-Key
Outcomes: 201, 401, 403, 404, 409
On success: Re-GET Order to read updated actions.
~~~

This documentation is vital for HAL because HAL links omit methods and fields. For Siren, it supplements business semantics, validation, and errors. **Keep relation semantics unchanged** when moving URLs; major semantic shifts require a new relation/profile or planned client migration.

## 14. Hypermedia for Collections and Pagination

Collections can return `self`, `next`, `prev`, and links to individual items:

~~~json
{
  "class": ["orders", "collection"],
  "entities": [
    {"rel": ["item"], "href": "/v1/orders/o-17"},
    {"rel": ["item"], "href": "/v1/orders/o-18"}
  ],
  "links": [
    {
      "rel": ["self"],
      "href": "/v1/orders?status=SUBMITTED&limit=2"
    },
    {
      "rel": ["next"],
      "href": "/v1/orders?status=SUBMITTED&limit=2&cursor=opaque"
    }
  ]
}
~~~

Clients should follow `next` issued by the server rather than constructing offsets or cursors. The server still validates cursors against **filter, sort, tenant, principal/scope, and expiration**. A cursor issued in a prior response does not guarantee the caller retains access on the subsequent request.

Never emit `approve` on every order in a collection simply because the caller holds the MANAGER role. Each order has a **distinct creator and state**; compute policies per entity before embedding valid actions. For large collections, evaluating per-item permissions can cause **N+1 queries**; consider batched policy checks, database projections, and reasonable page limits.

If a collection embeds Orders or child properties (`entities` or `_embedded`), those fields and actions must also respect permissions. Permission to list orders **does not imply** permission to read sensitive pricing, approval logs, or approve every order.

### 14.1. Changes Across Pages

Stable cursors advance reliably along sort keys, **without freezing permissions or state**. A user might see an `approve` link on an earlier page while the order has been APPROVED by the time they page forward. Never cache an action list and reuse it indefinitely across a workflow.

## 15. Testing Permission- and State-Dependent Links

An API can return **200** with valid JSON and still be wrong if `approve` appears for the owner or disappears for an authorized manager. Test both **representations** and **blocking direct calls to endpoints**. Testing solely that "the Approve button is hidden" is insecure.

### 15.1. Principal × State Test Matrix

| Case | Context | Expected GET | Expected Command Call |
|---|---|---|---|
| H01 | Owner, DRAFT order | Has `submit` and `cancel`, no `approve` | Valid submit succeeds; approve rejected |
| H02 | Manager, DRAFT order | No `approve` | POST approve rejected due to invalid state |
| H03 | Owner, SUBMITTED order | Has `cancel`, no `approve` | POST approve blocked |
| H04 | Manager != creator, SUBMITTED | Has `approve` | POST approve with valid version succeeds per contract |
| H05 | Manager who is also creator, SUBMITTED | No `approve` | POST approve blocked by separation of duties |
| H06 | Auditor, SUBMITTED | Only permitted read links | POST approve returns 403/404 per visibility policy |
| H07 | Manager, APPROVED | No `approve` | POST approve with new key does not create second approval |
| H08 | Owner, CANCELLED | No state-transition actions | POST submit/cancel rejected |
| H09 | User from another tenant knowing orderId | Neutral 404, no representation | Command does not leak order existence |
| H10 | Unauthenticated user | 401 and `WWW-Authenticate` | Command requires auth |
| H11 | User can read order, lacks items permission | No `items` link | GET items still enforces permissions |
| H12 | Role revoked after GET | Fresh GET omits action | POST using old href rejected |
| H13 | Order transitions after GET | Screen link may be stale | POST returns 409 or precondition error |
| H14 | Retry same Idempotency-Key after timeout | Response per replay contract | Single approval and business side effect |
| H15 | Same key with different request body | No additional processing | Documented idempotency conflict error |
| H16 | Conditional GET across permission contexts | Does not mistakenly reuse another principal's actions | Validator/cache isolation intact |
| H17 | Siren response | `method`, `href`, `fields` match emitted actions | Client sends proper payload and content type |
| H18 | HAL response | Valid rels/hrefs per HAL | Client checks relation docs to know POST |

**H04 and H05 are critical:** the "manager" role alone cannot determine action visibility; **order creator** matters too. **H12 and H13** verify the gap between read and write, the primary risk in dynamic hypermedia.

### 15.2. MockMvc Example for Siren Actions

Suppose the system implements Siren responses and fixtures include two accounts in tenant-a, with a SUBMITTED order created by user-7. Imports and seeding helpers are omitted:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderHypermediaContractTest {
    @Autowired MockMvc mvc;

    String submittedOrderId; // fixture owned by user-7

    @Test
    void managerGetsApproveAction() throws Exception {
        mvc.perform(
                get("/v1/orders/{id}", submittedOrderId)
                    .accept("application/vnd.siren+json")
                    .with(jwt().jwt(j -> j
                        .subject("manager-2")
                        .claim("tenant_id", "tenant-a")
                    ))
            )
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.actions[*].name",
                hasItem("approve")));
    }

    @Test
    void ownerDoesNotGetApproveAction() throws Exception {
        mvc.perform(
                get("/v1/orders/{id}", submittedOrderId)
                    .accept("application/vnd.siren+json")
                    .with(jwt().jwt(j -> j
                        .subject("user-7")
                        .claim("tenant_id", "tenant-a")
                    ))
            )
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.actions[*].name",
                not(hasItem("approve"))));
    }

    @Test
    void foreignTenantCannotDiscoverOrder() throws Exception {
        mvc.perform(
                get("/v1/orders/{id}", submittedOrderId)
                    .with(jwt().jwt(j -> j
                        .subject("outsider")
                        .claim("tenant_id", "tenant-b")
                    ))
            )
            .andExpect(status().isNotFound());
    }
}
~~~

**This code only illustrates testing**, requiring fixture/authority setup matching manager/owner/auditor policies. Spring Security Test's `jwt()` constructs mock principals without **verifying real token signatures**. Include security integration tests with missing tokens, wrong issuer/audience, expired, revoked, or claim-deficient tokens where enforced.

If your endpoint emits HAL like the Spring HATEOAS example in Section 11, **do not run Siren assertions and blame the library**. They are distinct formats; write contract tests matching the published media type. HAL tests inspect `_links` with corresponding relation URIs.

### 15.3. Testing Direct Endpoint Calls and Contention

1. GET while manager is allowed to approve; record version 5 and `approve` action.
2. Transition the order to APPROVED via another command or revoke the manager role.
3. Send POST to the **saved href** with `expectedOrderVersion=5` and a new idempotency key.
4. Assert **409** for state/version conflict, or **403** when permission was revoked, with **zero** new side effects.
5. Re-GET Order; verify actions reflect the new scope.

Next, test two concurrent approve requests with distinct idempotency keys against a real database using a barrier/concurrency harness to trigger races. Exactly **one** valid transition must commit, with matching approval records and consistent outbox/audit rows. Sequential tests alone rarely catch race bugs.

### 15.4. Testing Caching and Malicious Links

- Have manager and owner GET the **same URI**; verify caches do not leak action-bearing representations.
- Revoke permissions while a client holds a stale ETag/cache; verify validators, `304`, and invalidation.
- Verify `href` links never take hosts from untrusted headers and never contain access tokens or sensitive data.
- Verify callers cannot exploit query params, forged JWT claims, or another user's links to cross tenants.
- For backend link-following clients, verify domain/HTTPS allowlists and defenses against accessing private internal addresses.

## 16. Practice Exercises and Reference Approaches

### Exercise A — Design Order Action Controls

**Prompt:** `GET /v1/orders/{id}` has states DRAFT, SUBMITTED, APPROVED, CANCELLED and three actors—Owner, Manager, Auditor—in the same tenant. Owner can submit DRAFT and cancel DRAFT/SUBMITTED. Manager can approve SUBMITTED unless created by themselves. Auditor is read-only.

**Tasks:** draw the state diagram, build the action matrix, choose a media type, specify POST approval, and handle two managers approving concurrently.

**Reference approach:** use the state diagram in Section 3 and the action matrix in Section 3.2. When clients need runtime method/form discovery, choose Siren; owner DRAFT responses include `submit` and `cancel`; non-creator manager SUBMITTED responses include `approve`. POST approval requires an idempotency key and `expectedOrderVersion`, with the server re-verifying permissions/state in a transaction. The race winner creates the approval and transitions the Order to APPROVED; the loser receives a replay if sharing intent/key or a conflict if distinct.

### Exercise B — Spot Permission Leakage Through Links

**Prompt:** a client outside tenant-a GETs an out-of-scope resource and receives:

~~~json
{
  "id": "o-17",
  "status": "SUBMITTED",
  "actions": [],
  "links": [
    {"rel": ["self"], "href": "/v1/orders/o-17"}
  ]
}
~~~

**Question:** is this safe because there are no state-changing actions?

**Answer:** no. The response still confirms the order's ID and status. When policy requires hiding existence, return a **neutral 404**, omitting `self`, ETag, links, or metadata revealing the order. Blocking POST is a **separate** security control that must still be enforced at the endpoint.

### Exercise C — Stale Action After Permission Change

**Prompt:** a manager GETs a SUBMITTED order and sees `approve`. An administrator revokes the role. Thirty seconds later, the manager clicks approve using the old href.

**Question:** what status should be returned and how should the client respond?

**Answer:** the endpoint re-checks permissions and rejects with **403** if the caller may still know the Order exists, or **404** if policy hides the Order. The client shows an appropriate message and re-GETs the representation in the new scope rather than retrying POST. Also audit caching/token TTLs because revoked permissions can persist in sessions or stale tokens without timely revocation mechanisms.

### Exercise D — ETag Across Two Different URIs

**Prompt:** a client GETs `/v1/orders/o-17`, gets `ETag: "v8"`, and sends POST `/v1/orders/o-17/approvals` with `If-Match: "v8"`.

**Question:** is this guaranteed to validate the order's version per standard HTTP?

**Answer:** no. `If-Match` applies to the **target resource of the POST request**, whereas the ETag came from GETting the **Order URI**. Either use PATCH on the Order URI with `If-Match`, or keep POST approvals with `expectedOrderVersion` in the body/documented custom condition and run transactional CAS on the server. When the body version is stale, the sample API returns **409 Conflict**.

### Exercise E — Adding a New Action Without Breaking Older Clients

**Prompt:** product wants a new `request-changes` action on SUBMITTED orders for authorized managers. Legacy mobile clients do not know this action.

**Reference approach:** define a dedicated relation/action with clear semantics, method, inputs, transitions, and errors; emit it per policy. Legacy clients ignore unknown actions while newer clients render the button when present. Never hijack `approve` semantics to mean "request changes"; if the existing contract lacks forward-compatibility rules for new actions, plan versioning/profiles and rollout explicitly.

## 17. Common Anti-Patterns

| Anti-Pattern | Risk | Fix |
|---|---|---|
| Returning all actions for all roles and statuses | Clients cannot tell which operations are actually valid | Generate actions from policy based on state and principal |
| Hiding UI buttons and skipping backend checks | Direct API calls bypass authorization | Enforce authentication, authorization, and state in command handlers |
| Treating emitted links as permanent grants | Permissions or order state change after GET | Reauthorize and check version/state at execution time |
| Checking role without checking owner/tenant | Managers self-approve or cross tenant boundaries | Verify role, owner, tenant, scope, and separation of duties |
| Returning `actions: []` with out-of-tenant data | Leaks IDs and resource state | Neutral 404 when unauthorized to view |
| Treating HAL `href` as implicitly meaning POST | Clients send wrong GETs or guess payloads | Relation docs/profiles or Siren/HAL-FORMS |
| Using Order ETag as `If-Match` on approvals URI without a contract | Misapplies precondition to wrong target resource | PATCH Order URI or expectedOrderVersion/CAS on command |
| Publicly caching private Siren/HAL responses | Manager actions leaked to other users | no-store, isolated cache keys, and variant-aware validators |
| Generating action URIs from untrusted Host headers | Links point to attacker-controlled domains | Trusted proxies, configured base URL, or relative links |
| Hardcoding URLs in clients instead of reading rel/action | Clients break on URI refactors | Use contracted relations/actions and ignore unknown ones safely |
| Auto-POSTing every newly appearing action | Unintended user side effects | Execute only upon explicit authorization or user confirmation |
| Retrying POST without idempotency | Duplicate approvals/emails/events | Idempotency keys, DB constraints, outbox, and side-effect guards |
| Testing only GET action presence/absence | Misses target endpoint authorization bugs | Test direct POSTs, revoked roles, stale states, and races |
| Mixing HAL and Siren in one payload unannounced | Clients fail to parse representations | Enforce Content-Type/Accept contracts and matching serializers/tests |
| Undocumented custom rels and versions | Clients misunderstand actions or struggle to upgrade | Relation URIs/profiles, OpenAPI, and compatibility plans |
| Querying per-item permissions in a loop | N+1 queries, slow collection loads | Batch policy checks, projections, and pagination |

## 18. Design Checklist and References

### Pre-Release Checklist

- [ ] Resources have clear URIs, state representations, and defined actions/rels.
- [ ] A **state × role × owner × tenant** matrix exists for every operation.
- [ ] Navigation links, action affordances, and **execution authorization** are kept distinct.
- [ ] Server generates actions only after verifying caller **is authorized to view the resource**.
- [ ] GET and command handlers share policy rules, with **re-checks on write**.
- [ ] Endpoints guard against TOCTOU with transactions, state checks, and concurrency control.
- [ ] ETag/`If-Match` applies to the **matching target URI**; subresource commands enforce parent versioning explicitly where needed.
- [ ] Side-effecting POSTs use idempotency keys, replay protection, and uncertain-outcome recovery.
- [ ] HAL links are not mistaken for method/field actions; media types are declared accurately.
- [ ] Every custom relation/action has a stable name/meaning, docs, and compatibility plan.
- [ ] No IDs, states, links, relations, ETags, or metadata leak from out-of-tenant/ACL resources.
- [ ] 401/403/404/409/412/428/201/202/204 align with HTTP semantics and business contracts.
- [ ] Permission-dependent representations handle caching/ETags properly; no cross-caller shared caches.
- [ ] URIs, Host, forwarded headers, credentials, and signed URLs follow explicit trust models.
- [ ] Clients safely ignore unknown actions, tolerate vanished actions, and re-GET after commands.
- [ ] When collections embed per-item actions, policies and N+1 performance are verified.
- [ ] OpenAPI documents methods/payloads/errors; hypermedia responses surface runtime affordances.
- [ ] Test matrix covers state/role combinations, direct POSTs, cross-tenant, stale links, idempotency, concurrency, caching, and content types.
- [ ] Observability records requestId, action type, state transitions, auth-denied rates, and conflict rates without logging tokens or PII.
- [ ] Runbooks exist for permission-mismatched actions, stale cache versions, or elevated POST conflict rates.

### Further Reading

- **RFC 8288 — Web Linking:** relation types and link semantics. [RFC 8288](https://www.rfc-editor.org/rfc/rfc8288)
- **RFC 9110 — HTTP Semantics:** GET/POST/PATCH HTTP preconditions, ETags, status codes, and caching. [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110)
- **RFC 9457 — Problem Details for HTTP APIs:** machine-readable error responses. [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457)
- **RFC 6906 — The 'profile' Link Relation Type:** supplementary representation semantics. [RFC 6906](https://www.rfc-editor.org/rfc/rfc6906)
- **OpenAPI 3.1:** endpoints, schemas, security, and responses. [OpenAPI 3.1](https://spec.openapis.org/oas/v3.1.0)
- **Spring HATEOAS:** `EntityModel`, `Link`, and hypermedia support; match API usage to your deployed library version.
- **HAL, Siren, and HAL-FORMS:** pick and test media types, relations, and actions/templates matching client/server reality.

**Key takeaway:** hypermedia shines when servers emit **next steps tailored to the resource and caller**, while execution authorization is always re-enforced at the endpoint. Sound designs combine semantic relations/actions, state machines, tenant/owner authorization, concurrency, idempotency, caching, and tests simulating role or state changes between HTTP requests.
