# API Catalog, Ownership, and Endpoint Lifecycle

## 1. The Problem: APIs Run, Yet Nobody Knows Who Is Responsible

An organization operates Orders, Inventory, Payment, and Customer services. Each team publishes REST endpoints independently, writes a bit of OpenAPI, and sometimes drops a Swagger UI link in a README. Two years later, a partner integration team wants to call `GET /api/v1/orders/{orderId}` and runs into questions nobody can answer with certainty:

- What are the official production and sandbox URLs? Which OpenAPI contract matches what is actually deployed?
- Is this API meant for external partners or strictly internal networks? Who is allowed to call it, and which OAuth scopes and tenants are required?
- If the response changes or the endpoint slows down, **which team** should be contacted and who is on call?
- How long is the endpoint still supported? Is there a `/api/v2/orders/{orderId}` replacement?
- Does returning `200 OK` mean the business task completed? What are the guarantees around `404`/`409`/`429`?
- Before deleting a legacy endpoint, how can we prove no critical consumers remain?

An **API catalog** answers these questions via a structured directory of APIs and endpoints. A catalog is not merely a list of URLs: it maps **contracts, owners, access boundaries, lifecycle states, and operational links** for every API capability.

This lesson belongs to the **Documentation and Developer Experience** chapter of the `INTEGRATION_API_REST` module, where learners have designed REST APIs around resources/URIs, HTTP methods/statuses, pagination, caching, idempotency, OpenAPI, authentication, authorization, and Java/Spring testing. The goal is to turn those designs into **an API product that can be discovered, understood correctly, trusted, and evolved safely**.

### Learning Outcomes

After this lesson, you can:

1. Distinguish **API catalog**, **API registry**, **developer portal**, **OpenAPI contract**, and **runtime discovery**.
2. Design metadata schemas for services/endpoints: identity, ownership, consumers, versions, security, lifecycle, SLOs, documentation, and support.
3. Assign technical, business, security, and operational responsibilities under a verifiable ownership model.
4. Manage endpoint lifecycles from proposal, preview, GA, and deprecation to retirement; oversee sunset/migration and compatibility.
5. Use HTTP `Deprecation`, `Sunset`, and `Link` with accurate semantics; implement Java/Spring examples.
6. Build automated checks from OpenAPI/CI, contract tests, consumer telemetry, and pre-retirement checklists.
7. Design a searchable catalog without accidentally exposing internal endpoints, tokens, or sensitive documents.

## 2. How Does a Catalog Differ from OpenAPI and a Developer Portal?

| Component | Question answered | Output / examples |
|---|---|---|
| **OpenAPI document** | Which operations, parameters, schemas, responses, and security schemes does an API have? | `openapi.yaml` or JSON, client SDKs, mock/contract validation |
| **API registry** | Which contract versions are registered, with what IDs and states? | Spec store with version/commit/digest, policy gates |
| **API catalog** | Where is the API, who owns it, who uses it, how is it supported, is it deprecated? | Directory of services + operations + ownership + lifecycle |
| **Developer portal** | How do developers discover, try, register for, and learn to use the API? | Search pages, quickstarts, auth guides, sandbox, examples, changelog |
| **Service discovery** | Which runtime instances/IPs are currently serving a service? | DNS, Kubernetes Service, service registry |
| **API gateway** | How is live traffic routed, authenticated, rate-limited, and observed? | Gateway routes, auth/rate-limit policies, access logs |

These components may share a single platform, yet **they do not perform the same job**. A valid OpenAPI file does not prove an endpoint is live in production, who is on call, or when support ends. Finding a service via Kubernetes DNS does not mean a consumer is authorized to call its API.

**A catalog is a data product**, not just a wiki. Every key field needs an authoritative source, an owner, an update workflow, and runtime verification. A developer portal is typically the UI exposing that catalog data to each permitted audience.

### 2.1. Three Object Levels That Should Not Be Collapsed

- **API product/domain**: business capability, e.g., "Order Management API", target audience, and support terms.
- **Service/deployment**: deployed application, e.g., `orders-api` in region `ap-southeast`, with health/observability and a team owner.
- **Operation/endpoint**: method + URI template pair such as `GET /api/v1/orders/{orderId}`, with its own `operationId`, scopes, data classification, and lifecycle.

One service can host both a deprecated legacy endpoint and a GA replacement endpoint. Assigning a single `ACTIVE` status to the entire service causes the catalog to misrepresent the legacy endpoint.

### 2.2. The Catalog Is Not the Single Source of Truth for Everything

Authoritative sources should remain clearly separated:

| Data | Appropriate authoritative source | How the catalog uses it |
|---|---|---|
| HTTP paths, methods, schemas, responses, security schemes | OpenAPI in a controlled repository | Imported by commit/digest |
| Team owner and support contacts | Approved team/service ownership registry | Referenced via stable team ID |
| Runtime routes/traffic | API gateway/ingress/telemetry | Cross-checked against deployments and consumer usage |
| SLOs/incidents/runbooks | SRE/service catalog or ops policy | Linked to the matching version/endpoint |
| Lifecycle, sunset plan, and migration | Approved governance decisions | Attached to operation/version, displays timeline |
| Documentation access permissions | IAM and data classification | Filters what each audience may view |

**Avoid unregulated two-way synchronization** where the portal overwrites OpenAPI in Git or the gateway overwrites owners. Give each field a clear authority; the catalog should raise alerts on mismatches rather than silently overwriting data.

## 3. Fields Required in an API Catalog

A good entry gives others enough detail to **find, evaluate, integrate, and support** the API without messaging the authors directly.

| Group | Metadata fields | Why it matters |
|---|---|---|
| Identity | `apiId`, `serviceId`, `operationId`, `method`, `pathTemplate` | Durable IDs; prevents name/route collisions |
| Description | `summary`, business capability, tags, examples | Search by user task, not only hostname |
| Environment | production/sandbox base URLs, region, API version | Prevents calling prod vs. test by mistake |
| Contract | OpenAPI URL, immutable revision/digest, schemas, changelog | Identifies the exact deployed contract |
| Ownership | team ID, technical owner, business owner, support tier, escalation | Clear accountability and change approval |
| Consumer | internal/partner/public audience; supported SDKs/languages | Scopes visibility and lowers friction |
| Security | auth type, OAuth scopes, tenant boundary, data classification | Choose the right token and permissions |
| Behavior | HTTP statuses, pagination, caching, ETag, idempotency, rate limits | Clients handle errors and retries properly |
| Lifecycle | `state`, dates, successor, migration guide, support end | Prevents integrating soon-to-retire endpoints |
| Reliability | SLO, latency expectation, dependency/availability notes | Evaluates fitness for product needs |
| Operations | docs, runbook, support channel, issue link, telemetry dashboard | Investigate and resolve incidents |
| Governance | approvers, last reviewed, exception expiry, compliance flags | Spots stale metadata |

Not every field belongs inside OpenAPI itself. Sensitive fields (on-call personal phone numbers, internal accounts, internal topology, vulnerabilities, granular consumer data) **must never be published externally** just because the catalog also serves partners.

### 3.1. Stable Identity: Path and operationId Are Not Always Enough

Data keys can be `apiId + contractVersion + operationId`. OpenAPI `operationId` must be unique within a document and kept stable while semantics remain unchanged so tooling/SDKs do not break. `method + normalized path template` enables matching against live routes.

Cases to check:

- `GET /api/v1/orders/{id}` and `GET /api/v1/orders/{orderId}` share **the same route structure** despite differing path variable names; do not treat them as two endpoints simply because strings differ.
- `GET /orders/{id}` differs from `DELETE /orders/{id}`; lifecycle and security may differ.
- `GET /api/v1/orders` gaining new filters/pagination is not necessarily a new endpoint, yet its contract/schema changed and needs versioning/diffing.
- Moving an operation to a different service still requires preserving ownership history and migration links so consumers know who is accountable.

Manage **aliases/mappings** when renaming `operationId` or splitting services. Never key the catalog on raw URLs containing concrete IDs, which would generate millions of spurious entries.

### 3.2. Example JSON Entry

The data below is an **illustrative internal catalog model**, not a single mandatory standard format:

~~~json
{
  "apiId": "order-management",
  "serviceId": "orders-api",
  "operationId": "getOrderById",
  "method": "GET",
  "pathTemplate": "/api/v1/orders/{orderId}",
  "audience": ["partner", "internal"],
  "environment": {
    "productionBaseUrl": "https://api.example.test",
    "sandboxBaseUrl": "https://sandbox-api.example.test"
  },
  "contract": {
    "format": "openapi",
    "version": "1.5.0",
    "revision": "git:7f2e9a1"
  },
  "security": {
    "scheme": "oauth2-bearer",
    "requiredScopes": ["orders.read"],
    "tenantIsolation": true,
    "dataClassification": "confidential"
  },
  "ownership": {
    "technicalTeam": "commerce-orders",
    "businessTeam": "order-product",
    "supportTier": "critical"
  },
  "lifecycle": {
    "state": "GENERAL_AVAILABILITY",
    "deprecatedAt": null,
    "sunsetAt": null,
    "successorOperationId": null
  },
  "documentation": {
    "quickstart": "/developer/orders/quickstart",
    "runbook": "/internal/runbooks/orders-api"
  },
  "lastReviewedAt": "2026-11-18"
}
~~~

Never put credentials or access tokens into the catalog. `revision` must link back to a real artifact and deployed version; the commit hash above is illustrative. `productionBaseUrl` must respect environment/visibility rules: if an endpoint is internal-only, the public portal must not display it.

### 3.3. Filtering Catalog Views by Audience

A multi-audience catalog can publish **distinct views**:

- **Internal engineering view:** owners, routes, dependencies, dashboards, incidents/runbooks, and SLOs.
- **Partner developer view:** permitted endpoints, sandbox, OAuth scopes, request examples, errors, rate limits, changelog, deprecation dates.
- **Public view:** APIs approved for public release by policy, omitting internal topology or runbooks.

Enforce authorization in the **catalog data API**, not merely by hiding UI buttons. Search results, autocomplete, API exports, and documentation downloads must all enforce the same policy.

## 4. OpenAPI 3.1 Is the Catalog Foundation, Not a Substitute for Ownership

An OpenAPI document must clarify the request/response contract, auth, and statuses. Custom `x-...` extensions can link catalog metadata, though OpenAPI tooling does not automatically interpret or enforce extensions.

Abbreviated example suitable for extension in a project:

~~~yaml
openapi: 3.1.0
info:
  title: Order Management API
  version: 1.5.0
  description: Query and manage tenant-scoped orders
servers:
  - url: https://api.example.test
paths:
  /api/v1/orders/{orderId}:
    get:
      operationId: getOrderById
      summary: Get an order by ID
      tags: [Orders]
      security:
        - bearerAuth: []
      x-catalog:
        apiId: order-management
        ownerTeam: commerce-orders
        lifecycle: GENERAL_AVAILABILITY
        supportTier: critical
      parameters:
        - in: path
          name: orderId
          required: true
          schema:
            type: string
            format: uuid
      responses:
        "200":
          description: Order within authorized scope
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OrderView"
        "401":
          description: Missing or invalid access token
        "403":
          description: Insufficient scope or permission per policy
        "404":
          description: Not found or not disclosed
        "429":
          description: Client rate limit exceeded
        "503":
          description: Service temporarily unavailable
components:
  schemas:
    OrderView:
      type: object
      required: [id, status]
      properties:
        id:
          type: string
          format: uuid
        status:
          type: string
          enum: [NEW, PAID, CANCELLED]
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
~~~

`bearerFormat: JWT` is merely a hint for docs/tooling; **it does not mean the runtime automatically validates tokens**, issuers, audiences, expiries, or scopes. The security scheme above uses HTTP bearer with an empty scope array; to declare standard OAuth scopes in OpenAPI, use `type: oauth2` with real flows/scopes instead of stuffing scopes into an HTTP bearer array and expecting enforcement. The catalog can still track `requiredScopes` as separate extension metadata while Spring Security enforces them at runtime.

**What production contracts must add:** `application/problem+json` error schemas, request IDs, pagination and cursors, caching/ETag/`If-Match`, idempotency keys on POST, CORS if serving browsers, rate-limit contracts, timeouts, and success/error examples. An OpenAPI file that parses cleanly yet omits 401/403/409/429/503 responses fails to deliver a trustworthy integration experience.

### 4.1. Publish Only Extensions Appropriate for the Audience

`x-catalog.ownerTeam` is useful internally but may be inappropriate in a public OpenAPI spec. If one source feeds multiple audiences, the build pipeline must **strip internal metadata** with tests and publish only the approved spec. Never publish internal endpoints, private IPs, personal on-call phone numbers, restricted dashboard URLs, or environment secrets.

## 5. API Ownership: Who Decides, Who Is Accountable?

**Never list only an individual's name** as an endpoint owner. The day that person switches teams, the catalog entry becomes orphaned. Team IDs and support channels support smoother handoffs; individual approvers still appear in change audit trails.

| Role | Primary responsibilities | Typical decisions |
|---|---|---|
| **Technical owner** | Code, OpenAPI, backward compatibility, deployment, migration | How to add fields, design routes/HTTP contracts, implementation |
| **Business/product owner** | Business value, consumer impact, support commitments | Whether to retain an endpoint, deprecation and replacement timelines |
| **Operational owner/on-call** | SLOs, alerts, incidents, capacity, runbooks | Who handles 503s, latency, quotas, or prod outages |
| **Security/data owner** | OAuth scopes, data classification, tenant isolation, exposure | Whether an API can be published to partners, access policy |
| **Consumer owner** | Applications calling the API, migration deadlines, testing | Confirming client/SDK updates, receiving retirement notices |
| **API governance/steward** | Shared standards, catalog completeness, exceptions, approvals | Approving waivers, monitoring deadlines, cross-team risks |

A small team may wear multiple hats; what matters is **no responsibility is left unowned**. At the same time, too many co-owners without a final decision-maker causes gridlock. Designate a clear technical DRI and product approver.

### 5.1. RACI Responsibility Example

RACI = Responsible, Accountable, Consulted, Informed. Sample matrix:

| Activity | API team | Product owner | Security | Consumer teams | SRE |
|---|---|---|---|---|---|
| Author contract and HTTP examples | R/A | C | C | C | I |
| Approve scopes and tenant policy | R | C | A | I | C |
| Verify SLO and runbook | R | C | C | I | A |
| Decide to deprecate | R | A | C | C | C |
| Confirm migration readiness | R | A | C | R | C |
| Disable/retire route | R | A | C | I | R |

This table is an illustrative internal agreement, not a universal RACI mandated for every company. Key principle: **each decision needs one clear Accountable owner**, with an escalation path when consumers lag on migration.

### 5.2. Onboarding Ownership Without "Orphans"

A new endpoint enters `GENERAL_AVAILABILITY` only once it has:

- An active team owner in the org identity directory and a working support channel.
- Business approver, data classification, and appropriate security review.
- Consumer documentation and sandbox/examples if released to partners.
- Runbooks for 5xx, 429, timeouts, auth failures, and incident handling.
- An SLO/support tier matching business criticality.
- Ownership transfer rules during reorgs, requiring confirmation from the receiving team.

When ownership changes, update the catalog, routing/escalation, codeowners/repository, dashboards, and support contacts **as an audited workflow**, not merely editing one text field and calling it done.

## 6. Endpoint Lifecycle: From Proposal to Retirement

### 6.1. States That Should Not Be Merged

| State | Meaning | Contract with consumers |
|---|---|---|
| `DRAFT` | Under design, no availability commitment | Contract may change; never advertise for production |
| `BETA` / `PREVIEW` | Selected consumers may try it | Support boundaries and breaking-change policy must be stated |
| `GENERAL_AVAILABILITY` (GA) | Officially supported | Has owner, compatibility policy, runbook/SLO |
| `DEPRECATED` | Still operational, **discouraged for new integrations**; replacement planned | Existing consumers get migration window; deadlines announced |
| `RETIRED` | No longer provided under contract; route removed/closed | Archive docs and appropriate tombstone; no uptime promise |

**Sunset date** is a **scheduled timestamp when availability ends**, not necessarily a separate state. An operation can be `DEPRECATED` with a future `sunsetAt`. Once past that milestone and safety criteria are met, the operation transitions to `RETIRED`. Separate `state` from `deprecatedAt`/`sunsetAt` so one field does not overload multiple concepts.

~~~mermaid
flowchart LR
    D[DRAFT] --> B[BETA / PREVIEW]
    B --> G[GENERAL AVAILABILITY]
    G --> P[DEPRECATED]
    P --> R[RETIRED]
    B -->|Not launched| R
    P -->|Approved extension| P
    P -->|Cancel sunset after review| G
~~~

This diagram models the **contract** lifecycle, not runtime health. A GA endpoint might suffer a 503 outage today; never flip its lifecycle to RETIRED because of an incident. Conversely, a deprecated endpoint still requires SLOs, security patches, and bug fixes throughout its committed support window.

### 6.2. Transition Gates

| State transition | Minimum criteria |
|---|---|
| DRAFT → BETA | Contract testable, auth/sandbox and usage limits clear, owner confirmed |
| BETA → GA | OpenAPI, security, runbook, SLO, load/contract test reviews, support docs, and migration policy |
| GA → DEPRECATED | Successor/migration guide if applicable; impact assessment; owner + product approval; notice sent |
| DEPRECATED → RETIRED | Approved schedule reached, remaining consumers/traffic checked, rollback/remediation plan, support/archive, final sign-off |
| Any state → owner change | Receiving team confirms, escalation unbroken, audit updated |

This table does not dictate a fixed number of days for every retirement. Notice periods must reflect contracts, criticality, legal obligations, data retention, and breaking-change severity. Ninety days may suffice for a low-risk internal API yet fail for partners with multi-month release cycles.

### 6.3. Transitions Need Data and Audit History

Metadata to store:

~~~yaml
apiId: order-management
operationId: getOrderById
contractVersion: "1.5.0"
lifecycle:
  state: DEPRECATED
  deprecatedAt: "2027-01-01T00:00:00Z"
  sunsetAt: "2027-06-30T23:59:59Z"
  successorOperationId: getOrderByIdV2
  migrationGuide: "/developer/orders/migrate-v1-to-v2"
  decisionId: "api-change-042"
  approvedByTeam: order-product
  lastReviewedAt: "2026-11-18T00:00:00Z"
~~~

This is **illustrative metadata** and does not require editing files outside this lesson. Catalog state must match live behavior at the API gateway/responses and release notes. Sample dates do not represent real commitments of any specific service.

## 7. Signaling Deprecation and Sunset Over HTTP

Tagging `deprecated` in a portal is necessary yet **not sufficient**: many consumers inspect system responses and logs rather than checking the portal daily. HTTP provides machine-readable signals so clients, gateways, and observability tools can detect upcoming changes:

- **`Deprecation`:** header indicating when the resource or context was/will be deprecated. Per RFC 9745, its value is a **Structured Field Date** formatted as `@<unix-seconds>`.
- **`Sunset`:** header per RFC 8594 announcing when the resource is expected to become unavailable; its value is an **HTTP-date**, not Unix seconds.
- **`Link`:** may point to deprecation/migration policy docs, e.g., link relation `deprecation`.

### 7.1. GET Responses Still Succeed During the Transition Window

Example where v1 remains active, scheduled for deprecation on 2027-01-01 and sunset on 2027-06-30:

~~~http
GET /api/v1/orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Host: api.example.test
Authorization: Bearer example-access-token
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Deprecation: @1798761600
Sunset: Wed, 30 Jun 2027 23:59:59 GMT
Link: <https://docs.example.test/developer/orders/migrate-v2>; rel="deprecation"; type="text/html"

{
  "id": "11111111-1111-4111-8111-111111111111",
  "status": "PAID"
}
~~~

`@1798761600` represents **2027-01-01T00:00:00Z** in Unix seconds. `Wed, 30 Jun 2027 23:59:59 GMT` is the HTTP-date for the sample sunset milestone. An endpoint **does not stop working merely because it emits a `Deprecation` header**: before retirement, the API must continue honoring its published contract and security guarantees.

Distinguish:

| Signal | Question answered | Does NOT mean |
|---|---|---|
| OpenAPI `deprecated: true` | Should new integrations avoid this operation? | Runtime automatically shuts off endpoint |
| `Deprecation` | Since when (or starting when) is the API deprecated? | Hard guarantee of shutdown timestamp |
| `Sunset` | When is the endpoint expected to become unavailable? | All consumers have finished migrating |
| `Link` migration | Which API to move to and how? | Paths can be swapped blindly without client changes |

Never repurpose `Retry-After` to announce an endpoint's upcoming retirement: that header suggests when to retry within protocol flows, not lifecycle schedules. Never assume every HTTP client, gateway, or OpenAPI UI inspects deprecation headers; proactive outreach remains essential.

### 7.2. Retirement Time and Choosing 404 vs. 410

After removing a v1 endpoint, the system may:

- Return **`410 Gone`** when the resource/endpoint was permanently removed and you want to disclose that fact publicly, paired with a link to the migration guide.
- Return **`404 Not Found`** if you do not want to disclose prior existence, matching security policy or routing infrastructure.
- Maintain a time-bounded compatibility gateway layer returning a clear error message before removing the route.

**Never auto-redirect all legacy requests to v2.** For instance, `POST` has side effects, different schemas, or different authorization; automatic HTTP redirects can cause clients to misbehave. If intentionally using redirects, understand 307/308 semantics, permissions, idempotency, and client support. Document and test `404`/`410` retirement behavior from the consumer perspective.

### 7.3. Cache Headers, CORS, and Timing

If an API caches responses, `Deprecation`/`Sunset` headers may be cached along with them. When timelines change, ensure freshness/invalidation policies prevent edges from serving stale deadlines after an extension is approved. If headers vary by version/tenant/audience, cache keys and `Vary` policies must reflect those dimensions; never assume `Vary: Origin` solves every caching concern.

For cross-origin browser apps, JavaScript **cannot automatically read all response headers**. If a frontend dashboard needs to render sunset notices, configure:

~~~http
Access-Control-Expose-Headers: Deprecation, Sunset, Link
~~~

Configure this only when genuinely needed, restrict allowed CORS origins, and verify `Link` does not leak internal documentation URLs. Browsers need proper CORS/credentials policies, yet CORS **never replaces access control** for APIs or portals.

### 7.4. Data Sources Must Agree

`deprecatedAt`/`sunsetAt` milestones in the catalog must drive or be verified against the middleware/gateway emitting headers, docs, and release notes. If a team updates a date in the portal without updating runtime config, consumers receive contradictory deadlines. Automate tests that read lifecycle config from the contract source and assert response headers in staging.

## 8. Compatibility and Versioning: When Is a New Endpoint Needed?

Not every change is breaking, and slapping `/v2` on a URL does not absolve migration duties. Evaluate **impact on real consumers**, including SDKs, validation, security, and semantics.

| Change | Possibly compatible? | Conditions / pitfalls |
|---|---|---|
| Add a brand-new endpoint | Usually yes | Does not alter existing routes or old endpoint auth policies |
| Add an optional query parameter | Usually yes | Default behavior unchanged; proxies/SDKs unaffected |
| Add an optional response field | Usually yes | Strict schema clients/deserializers may reject unknown fields |
| Add a response enum value | **Potentially breaking** | Consumers with exhaustive switches or closed enum generators |
| Change `orderId` type from string to integer | Breaking | Impacts SDKs, URLs, parsers, DB/business semantics |
| Change HTTP 200 to 202 for same scenario | Potentially breaking | Completion contract shifts from synchronous to async |
| Replace `404` with `200` empty object | Potentially breaking | Clients branch control flow on status codes |
| Add a required scope or tighten permissions | Breaking for old callers | Security necessity still requires migration |
| Reduce default page size or change sort | Potentially breaking | Paging/sorting clients rely on previous defaults |
| Silently shorten idempotency key/TTL | Potentially breaking and dangerous | Can create duplicate side effects |
| Change `POST` to `PUT` | Breaking | HTTP semantics, SDKs, idempotency, and CORS all change |
| Fix data leak or authorization bypass | Urgent behavior change | Never delay a security patch to preserve buggy behavior |

**Rule of thumb:** evaluate at the level of contracts and consumer expectations, not schema diffs alone. Diff tools catch altered paths/fields, yet cannot prove a changed pagination default or business rule is safe.

### 8.1. Versioning Strategies

- **Path versioning**: `/api/v1/orders`, `/api/v2/orders` are explicit and allow parallel operation, at the cost of duplicating docs and routing.
- **Header/media type versioning**: e.g., `Accept: application/vnd.example.orders.v2+json`, keeps URIs stable but demands clear tooling/doc negotiation support.
- **Compatible evolution**: preserve the current contract whenever possible; create a major version only when real differences warrant a clear v1/v2 support plan.

OpenAPI's `info.version` tracks **the documentation/contract version**, which does not automatically equal the URI version. Catalogs should track both contract revision and API version so editing a description in OpenAPI is not mistaken for a runtime breaking change.

### 8.2. Fixing Security Bugs Does Not Mean "Preserving Backward Compatibility at Any Cost"

If an endpoint previously allowed a user to read another tenant's data, patching that BOLA/IDOR flaw may cause clients exploiting the buggy behavior to receive 403/404. That is a **security fix**, never a reason to preserve unauthorized access. Still issue release notes, update incident/runbooks, and assist legitimate consumers, but never stall resource protection out of fear of breaking-change metrics.

### 8.3. Contract Diffs Must Consider Full HTTP Behavior

When reviewing changes, compare:

1. Path/method/operationId, request/response media types, and schemas.
2. Required headers such as `If-Match`, `Idempotency-Key`, `Retry-After`.
3. HTTP statuses and Problem Details `type`/`code`.
4. Security schemes, OAuth scopes, token audience, and tenant/owner authorization.
5. Pagination/cursors, sorting/filtering, caching/ETags, and timeout semantics.
6. Rate limits/quotas, SLOs, and client retryability.
7. Compatibility of generated SDKs and representative consumers.

Diffing OpenAPI alone misses business semantic changes; add contract tests, consumer-driven tests, or manual reviews for properties machines cannot verify.

## 9. Migration and Retirement: Require Evidence, Not Just Calendar Dates

Retiring a v1 endpoint spans multiple stages with explicit **go/no-go gates**.

~~~mermaid
flowchart TD
    A[Propose deprecating v1] --> B[Impact assessment: consumers, traffic, contracts]
    B --> C[Prepare v2 + migration guide + SDK]
    C --> D[Owner, product, security, operations approvals]
    D --> E[Announce: catalog, portal, headers, changelog]
    E --> F[Notify consumers + deadlines]
    F --> G[Monitor adoption, canary, support]
    G --> H{Ready to retire?}
    H -->|No| I[Extend/resolve blockers with recorded decision]
    I --> G
    H -->|Yes| J[Disable/remove route with rollout and rollback]
    J --> K[Monitor errors, archive catalog, close migration]
~~~

### 9.1. Before Deprecation: Inventory Consumers

You cannot safely delete an API without knowing who calls it. Aggregate:

- **API gateway access logs** by operation/route template, verified API key/client ID/tenant, and timestamp.
- **Distributed traces** across internal service-to-service callers.
- **Registered apps/SDKs** in the portal and consumer owner contacts.
- **Batch job/mobile release schedules** with long intervals; one quiet week does not prove zero consumers.
- **Event/async integrations** if endpoints are triggered by queue/callback workers.

Handle consumer identity data under strict access control and retention rules. Never put raw API keys or user IDs into metric labels; a consumer registry can store reference IDs or hashed/tokenized identifiers with controlled access. Observing "0 calls in 7 days" **does not prove** consumers left if month-end jobs, disaster recovery flows, or other regions exist.

### 9.2. Migration Guides Must Reach Down to HTTP and SDKs

A good guide does not stop at "use v2"; it includes:

- Old and new URLs/methods, rationale for change, request/response mapping tables, and error code differences.
- Before/after examples in HTTP and Java/Spring clients or common SDKs.
- Changed OAuth scopes/audiences and permission request procedures.
- How to migrate cursor pagination, ETags, caching policies, idempotency keys, and safe retries.
- Sandbox test scenarios and a rollout checklist allowing v1 fallback during the support window.
- Deprecation start date, planned sunset date, support contacts, and extension rules.
- Limits of automated migration, especially for payment `POST`s and personal data.

Examples (illustrative formatting only; real v2 requires a published schema):

~~~http
GET /api/v1/orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Host: api.example.test
Authorization: Bearer example-access-token
~~~

~~~http
GET /api/v2/orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Host: api.example.test
Authorization: Bearer example-access-token
Accept: application/json
~~~

If v2 renames `status` to `state`, the migration guide must specify exact enum mappings, nullability, error codes, and SDK types; **never ask consumers to guess**. Include sample requests for 401/403, 404/410, 429, and 503 so integrators understand runtime behavior.

### 9.3. Exit Criteria and When to Postpone

| Criterion | Evidence |
|---|---|
| API v2 live and properly authorized | Contract/integration/security tests, canary |
| Critical consumers migrated | Owner confirmation + traffic/telemetry |
| No hidden batch/mobile consumers | Observation over sufficient cycle + multi-region telemetry |
| Runbook for 404/410 or post-sunset errors | Support scripts, alerts, rollback |
| Accurate deprecation notices | Catalog/portal/HTTP headers/changelog aligned |
| No remaining legal, SLA, or data risks | Product/security/compliance sign-off |
| Shutdown and monitoring plan | Phased rollout, guardrails, and evaluation window |

If critical consumers have not migrated, owners must decide to **extend**, deploy a time-bounded compatibility adapter, or assist migration directly—never silently push the sunset date in a single file without notice. Extensions require an approver and a new review date so deprecated endpoints do not turn into indefinite support by default.

## 10. Implementing Lifecycle Signaling in Java/Spring Boot

Example using Java 17+, Spring Boot 3.x, and Spring MVC. A `OncePerRequestFilter` attaches deprecation headers for a specific v1 route without altering authentication/authorization logic or status codes.

### 10.1. Filter Emitting Headers for Scheduled-Replacement Endpoints

~~~java
import java.io.IOException;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public class DeprecatedOrderEndpointHeadersFilter
        extends OncePerRequestFilter {

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain
    ) throws ServletException, IOException {

        // Example assumes app runs at context root; strip contextPath if set.
        String path = request.getRequestURI()
            .substring(request.getContextPath().length());

        boolean deprecatedOperation =
            "GET".equals(request.getMethod())
                && path.matches("^/api/v1/orders/[^/]+$");

        if (deprecatedOperation) {
            // Structured Field Date, 2027-01-01T00:00:00Z.
            response.setHeader("Deprecation", "@1798761600");
            // HTTP-date, planned support end date.
            response.setHeader(
                "Sunset", "Wed, 30 Jun 2027 23:59:59 GMT");
            response.addHeader(
                "Link",
                "<https://docs.example.test/developer/orders/migrate-v2>"
                    + "; rel=\"deprecation\"; type=\"text/html\"");
        }

        chain.doFilter(request, response);
    }
}
~~~

This example targets **one specific route**: only `GET /api/v1/orders/{id}` receives the headers. In real applications, **drive lifecycle config from the approved catalog source** instead of hardcoding dates across files. Simple regex matching does not automatically handle all route mappings, suffixes, servlet contexts, or API gateway path rewriting; test end-to-end from edge to app. Filters may sit before or after `SecurityFilterChain` depending on configuration, so verify headers on desired response statuses rather than assuming they appear automatically on gateway/security-generated 401/403s.

**Never remove the endpoint immediately upon adding the filter**, as headers are warnings only. The legacy endpoint must keep enforcing scopes, JWT issuer/audience checks, owner/tenant authorization, response statuses, and caching per its supported contract. Never let the filter rewrite routes or forward `Authorization` headers to a v2 host.

### 10.2. Integrating OpenAPI with `deprecated: true`

In Spring MVC you can use springdoc-openapi (if the project uses a compatible dependency/version) to reflect operation status:

~~~java
import io.swagger.v3.oas.annotations.Operation;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderQueryController {
    @Operation(
        operationId = "getOrderById",
        summary = "Read order via API v1",
        deprecated = true,
        description = "Migrate to API v2 before the sunset date."
    )
    @GetMapping("/api/v1/orders/{orderId}")
    ResponseEntity<OrderView> getLegacy(
            @PathVariable String orderId) {
        // Illustrates controller placement. Real service must check
        // access token, scope, tenant, and order permissions.
        throw new UnsupportedOperationException(
            "Demo only: implement your authorized query service");
    }
}
~~~

**This is a skeleton showing annotation placement, not a complete working endpoint.** When implementing, replace the demo exception with an authorized service and proper HTTP error handling. `@Operation(deprecated = true)` generates OpenAPI metadata when the library is configured; it **does not automatically add** `Deprecation`/`Sunset` headers to runtime responses or disable the endpoint.

If not using springdoc, set `deprecated: true` directly in the OpenAPI source. Avoid conflicting sources of truth: pipelines must verify status parity across annotations, contracts, and the catalog rather than letting two teams update independently.

### 10.3. Spring Security and Access Controls Must Never Weakly Regress

A deprecated endpoint must remain protected per contract:

~~~java
@Bean
SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
    return http
        .sessionManagement(s ->
            s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(
                HttpMethod.GET, "/api/v1/orders/**", "/api/v2/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth ->
            oauth.jwt(Customizer.withDefaults()))
        .build();
}
~~~

Full imports and configuration depend on the application. This sample shows only the scope gate; real systems must verify tokens, issuers, audiences, expiries, and **object/tenant permissions**, which `SCOPE_orders.read` alone cannot replace. If the API accepts only stateless Bearer headers, configure CSRF per threat model; if using browser cookie sessions, design dedicated CSRF and CORS policies. Lifecycle notices never relax security.

### 10.4. Handling Retired Routes

Once retirement is approved, remove the route cleanly or configure the gateway intentionally. If the contract chooses a 410 tombstone:

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class RetiredOrderRoute {
    @GetMapping("/api/v1/orders/{orderId}")
    ResponseEntity<ProblemDetail> gone() {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.GONE,
            "This endpoint is retired; use API v2.");
        problem.setProperty("code", "ENDPOINT_RETIRED");

        return ResponseEntity.status(HttpStatus.GONE)
            .header(
                "Link",
                "<https://docs.example.test/developer/orders/migrate-v2>"
                    + "; rel=\"deprecation\"; type=\"text/html\"")
            .cacheControl(CacheControl.noStore())
            .body(problem);
    }
}
~~~

**Never register simultaneously** this retired controller and the active v1 controller on the same mapping, as that causes a route conflict. They belong to **two different phases**. Likewise, never let a tombstone accidentally bypass authentication; choose 410 vs. 404 per each audience's exposure policy.

## 11. Catalog as Code and CI Quality Controls

Catalog metadata should live under version control or be updated via audited workflows. When developers add an endpoint or change a contract, the pipeline must update documentation alongside code changes rather than waiting until quarter-end.

~~~mermaid
flowchart TD
    A[Pull request: code + OpenAPI + metadata] --> B[Parse & lint OpenAPI]
    B --> C[Check unique operationId, path/method, schema]
    C --> D[Verify owner and lifecycle metadata]
    D --> E[Contract diff + breaking-change review]
    E --> F[Security/tenant authorization review]
    F --> G[Consumer impact / migration gate]
    G --> H[Build, tests, deploy]
    H --> I[Publish catalog entry + version + docs]
    I --> J[Compare gateway traffic/routes with catalog]
~~~

### 11.1. Machine-Checkable Invariants

A catalog validator can reject a PR if:

- An operation lacks an `operationId`/description or collides on `method + normalized path`.
- Owner team does not exist, lacks an escalation channel, or lacks a business approver for GA.
- A path is advertised publicly while its security classification is internal-only.
- A GA operation lacks common error responses, auth requirements, examples, or runbook links per support tier.
- OpenAPI introduces a breaking change without a version/exception/migration decision.
- `state=DEPRECATED` without `deprecatedAt`, an approver, and a migration guide.
- `sunsetAt <= deprecatedAt` without a valid exception/approval.
- Transitioning `state=RETIRED` or deleting a route while consumer impact checks and approvals are incomplete.
- The gateway serves a production route missing from the catalog, or a GA entry lacks a deployed route.
- Public catalog exports contain internal-only endpoints, personal on-call contacts, or secrets.

Keep gates strict on **real risks**, not blocking tiny edits over purely optional metadata. Provide an exception workflow with owner, rationale, expiration date, and audit trail.

### 11.2. API Diffs Are More Than Comparing YAML Lines

Compare normalized OpenAPI specs (resolving refs, normalizing path templates/ordering) rather than line diffs. Tools can detect:

- Removed operations or changed methods/paths.
- Request fields changing from optional to required.
- Removed/retyped response fields, altered enums, changed media types.
- Changed security schemes/scopes; changed response statuses.

Changes to pagination defaults, idempotency semantics, cache invalidation, or authorization policies can still break clients without showing up in schema diffs; require **business tests and reviews**. A breaking-change warning must not block urgent security fixes: exception/approval workflows must handle emergencies.

### 11.3. Post-Deployment Drift Detection

Even a perfect spec in Git does not guarantee runtime matches. After deployment:

1. Compare live gateway/app routes against the catalog per environment.
2. Run HTTP smoke tests against the live version and verify returned schemas/codes.
3. Test lifecycle headers, OAuth/security, 401/403/404/429/503, and rate-limit behavior.
4. Record deployment revision, contract digest, and verification timestamp.
5. On mismatch, file an incident/ticket to the owner; never auto-overwrite the contract from unapproved runtime behavior.

Drift can result from canary rollouts, reverse proxy rewrites, manual hotfixes, or stale docs. Pipelines must distinguish **scheduled** temporary mismatches during rollout from persistent abnormal drift.

## 12. Developer Experience: From Search to First Request

A catalog rich in metadata but poor in UX still leads developers to the wrong API. A good path:

1. **Search by task:** "Retrieve customer order", not just searching by `GET`.
2. **Evaluate quickly:** description, audience, lifecycle, version, support tier, owner team, sandbox, and quotas.
3. **Read the contract:** request/response, required scopes, examples, pagination, and error codes.
4. **Acquire proper credentials:** OAuth 2.0/OIDC instructions per supported grant (e.g., Authorization Code + PKCE for browser apps), API audience, and scopes.
5. **Run a safe quickstart:** sandbox, synthetic/test data, never hardcode production secrets.
6. **Handle errors/retries:** 400/401/403/404/409/412/429/503, `Retry-After`, idempotency, and deadlines.
7. **Track changes:** subscribe per API/operation/version, release notes, deprecation timelines, and migration guides.
8. **Give feedback:** open tickets/issues referencing `operationId`, contract revision, and request ID.

### 12.1. HTTP Quickstart Example for an Authenticated GET

~~~http
GET /api/v2/orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Host: sandbox-api.example.test
Authorization: Bearer <test-access-token>
Accept: application/json
X-Request-Id: demo-request-001
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "11111111-1111-4111-8111-111111111111",
  "status": "PAID"
}
~~~

Clients should handle non-200 responses, `application/problem+json` bodies, and supporting headers as appropriate. Quickstarts must stress **these are sandbox tokens**, discouraging pasting production tokens into third-party sites. If docs offer an interactive "Try it" console, safeguard tokens, CORS, callback/redirect URIs, and execution environments properly.

### 12.2. The Catalog Must Document Side Effects

For `POST /orders`, docs must explain `Idempotency-Key` and `201`/`202` outcomes rather than giving a JSON sample alone. An order creation request can have an unknown outcome after timeout, so never advise "resend with a new key" on 503. For `PATCH`, docs need ETags/`If-Match` and 412/409 semantics. For paginated endpoints, docs need page size, cursors, sort stability, stale cursor handling, and tenant security requirements.

**Good developer experience means helping consumers build safe clients**, not merely making docs look pretty.

## 13. Observing Catalog Usage and Quality

### 13.1. Two Distinct Metric Categories

An API catalog has two kinds of "health" to monitor:

| Perspective | Metrics / signals | Questions |
|---|---|---|
| **Metadata completeness** | % of GA operations with owner, security policy, OpenAPI, changelog, support info | Is the endpoint supportable? |
| **Metadata freshness** | Age since last review, runtime/catalog drift, stale contacts | Does the catalog still match reality? |
| **Lifecycle health** | Count of deprecated operations, deprecation age, days-to-sunset | Are deadlines about to slip? |
| **Consumer impact** | Legacy calls per operation, active client cohorts, tenant tiers | Who still depends on the old endpoint? |
| **Migration progress** | v1/v2 call ratio, consumer migration confirmations | Is migration advancing? |
| **API reliability** | 5xx/timeouts/p95/p99, 429, authorization failures | Do supported endpoints meet SLOs? |
| **Developer experience** | Search success, docs click-through, sandbox onboarding rate, support tickets | Is the API easy to find and integrate? |
| **Contract quality** | Breaking-change violations, docs/spec drift, failed contract tests | Is the process catching regressions? |

**Catalog quality** metrics do not replace HTTP SLIs/SLOs. An operation with complete ownership and OpenAPI can still return 503 constantly. A 404 from a consumer mistyping a URI is expected HTTP behavior, whereas a flood of 404s after an unannounced retirement is an **integration experience incident**.

### 13.2. Analyzing Remaining Legacy Consumers

Sample migration dashboard:

~~~text
Operation: getOrderById v1
Lifecycle: DEPRECATED
Sunset: 2027-06-30T23:59:59Z

7-day request volume (legacy):
  internal services:   24,000
  partner clients:      6,800
  unknown clients:        120

Important consumers not confirmed migrated:
  order-report-worker (monthly scheduled job)
  partner-fulfillment-adapter (SDK release pending)

Decision:
  NOT READY to retire
  owner follow-up + planned re-evaluation
~~~

Numbers above are illustrative. A real dashboard must distinguish **requests**, **distinct logical consumers**, and **registered client applications**. Never count every JWT rotation or pod as a separate consumer; never deem an app inactive from short-term quiet periods.

A registered consumer with zero traffic might be a failover job or emergency flow. A client sending traffic might be a bot or unknown integration. Hence **analytics support decisions rather than replacing direct confirmation from critical consumer owners**.

### 13.3. Metric Labels and Privacy

Prometheus labels should use bounded values such as `apiId`, `operationId`, lifecycle state, environment, route template, support tier, status, and error class. Never use raw `userId`, email, access token, API key, order ID, or arbitrary query strings as labels.

Granular details on "which consumer is still calling" can live in an access-controlled registry/log system with retention limits, keyed by **verified client application ID**, never displayed publicly. Audit deprecation events with approver, source revision, and timestamp so nobody quietly pushes sunset dates after a meeting.

### 13.4. Actionable Alerts

- `sunsetAt` is 30 days away yet key consumers have not confirmed migration → **ticket to owner + product**, do not auto-disable.
- Gateway has a route missing from the catalog → **drift/security review**.
- `RETIRED` endpoint still receives significant traffic → verify compatibility/tombstone, contact consumers, measure user impact.
- Deployed OpenAPI differs from published digest → build/release integrity alert.
- GA metadata lacks a valid owner → block risky changes or coordinate handover.
- Spike in 401/403 on v2 after migration → check scopes/JWKS/audience; never relax authorization to "make migration green".
- Spike in 5xx or 429 on v2 during traffic shift → pause/rollback rollout per SLO.

Do not page on-call every time a deprecated API sees 1 stray request; calibrate by **severity, deadline, business impact, and runbook**.

## 14. Testing Java/Spring, OpenAPI, and Lifecycle Governance

### 14.1. Testing Deprecation Headers with JUnit 5

You can test the filter from section 10 without a live server or database:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockFilterChain;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

class DeprecatedOrderEndpointHeadersFilterTest {
    private final DeprecatedOrderEndpointHeadersFilter filter =
        new DeprecatedOrderEndpointHeadersFilter();

    @Test
    void legacyGetHasDeprecationAndSunset() throws Exception {
        var request = new MockHttpServletRequest(
            "GET", "/api/v1/orders/order-101");
        var response = new MockHttpServletResponse();

        filter.doFilter(
            request, response, new MockFilterChain());

        assertEquals(
            "@1798761600", response.getHeader("Deprecation"));
        assertEquals(
            "Wed, 30 Jun 2027 23:59:59 GMT",
            response.getHeader("Sunset"));
        assertTrue(response.getHeader("Link")
            .contains("rel=\"deprecation\""));
    }

    @Test
    void currentVersionDoesNotReceiveLegacyHeader() throws Exception {
        var request = new MockHttpServletRequest(
            "GET", "/api/v2/orders/order-101");
        var response = new MockHttpServletResponse();

        filter.doFilter(
            request, response, new MockFilterChain());

        assertNull(response.getHeader("Deprecation"));
        assertNull(response.getHeader("Sunset"));
    }

    @Test
    void differentMethodDoesNotReceiveLegacyHeader() throws Exception {
        var request = new MockHttpServletRequest(
            "POST", "/api/v1/orders/order-101");
        var response = new MockHttpServletResponse();

        filter.doFilter(
            request, response, new MockFilterChain());

        assertNull(response.getHeader("Deprecation"));
    }
}
~~~

This is a **minimal filter unit/integration test**; it does not prove the gateway forwards headers or that the OpenAPI document sets `deprecated: true`. Add `MockMvc`/live HTTP tests against the real application with routes, security, and JSON contracts, plus end-to-end tests through reverse proxies/CDNs when used in production.

### 14.2. Testing Authenticated HTTP Contracts, Not Just Headers

A matrix to include:

| Request/scenario | Expectation | Additional observation |
|---|---|---|
| `GET /api/v1/orders/{id}` with valid JWT and owner/tenant rights | 200, right payload, Deprecation/Sunset/Link | Headers match at app and gateway |
| Same GET on v2 | 200, no v1 deprecation headers | v2 contract valid |
| Missing token | 401 | No order leaked; security filter active |
| Valid token missing scope | 403 | Denied read; no need to disclose deprecation status |
| Cross-tenant token guessing ID | 403/404 per policy | No BOLA, no ID/data leaked |
| `GET` v1 after retirement under tombstone contract | 410, Problem Details + migration link | Old controller no longer mapped |
| Legacy side-effecting POST when retired | Contract error, no blind redirect | No duplicate order/payment |
| CORS request from allowed origin | Proper ACAO and expose headers | No internal link leaked |
| Browser preflight with bad origin/header | Rejected per CORS policy | Never open wildcard as a quick fix |
| Cached gateway | Consistent sunset dates with invalidation | No stale metadata served |
| Canary v2 rollout | Error/latency within guardrails | Rollback plan ready |

**Important:** `spring-security-test`'s `jwt()` mocks a principal to test authorization and **does not verify real JWT signatures, issuers, or audiences**. For auth integration tests, use a real `JwtDecoder` with test keys/JWKS or a contract-accurate fake introspection server. Lifecycle metadata never weakens auth or tenant isolation requirements.

### 14.3. Validating OpenAPI and Catalog Contents

In CI, parse OpenAPI directly instead of grepping raw YAML text. Key assertions:

1. Unique `operationId`, valid path/method, schemas include examples and required error responses.
2. `getOrderById` in v1 carries `deprecated: true` once lifecycle is deprecated.
3. Catalog entry points to valid `apiId/serviceId/operationId` and contract revision.
4. `ownerTeam` resolves to an active team with a support channel and approvers.
5. `sunsetAt` is after or equal to `deprecatedAt` per policy; valid UTC timestamps.
6. Successor v2 operation actually exists in the supported spec/runtime, with a valid migration link.
7. Contract diff flags breaking removals or changes to v1/v2 without an approved decision.
8. Public exports exclude internal-only security classifications, admin URLs, secrets, or personal phone numbers.
9. Migration docs include 401/403/404/429/503 examples, idempotency, and pagination handling where relevant.
10. Reconciliation job detects deployed routes missing from the catalog, and GA catalog entries missing deployed routes after rollout cutoff.

Here, **removing an endpoint must be a governed change**, not merely deleting `@GetMapping` and merging a green PR because unit tests still pass. Consumer evidence and retirement approvals are required alongside source tests.

### 14.4. Commonly Overlooked Documentation Drift Matrix

| Discrepancy | How to detect | Impact |
|---|---|---|
| OpenAPI says `GET` while app uses `POST` | HTTP contract/drift test | SDKs/clients send wrong method |
| Catalog lists disbanded owner team | Ownership registry validation | Nobody picks up incidents |
| Portal sunset date differs from header | Contract+lifecycle consistency check | Consumers get conflicting deadlines |
| Gateway blocks request before reaching app | Edge smoke test | App tests pass while customers see errors |
| Spec lists scope `orders.read` while backend requires another | Authorization integration test | Widespread 403s |
| Retired endpoint still called by scheduler | Periodic consumer telemetry | Batch job silently breaks |
| V2 changes enum untested by v1/v2 SDKs | Consumer contract test | Client deserialization crashes |
| User loses permissions yet Swagger works with admin token | Test with least-privileged principal | Docs set false expectations |
| CORS/ETag/429 omitted from docs | Contract and error example review | Client caching/retries break |
| Operation marked `DEPRECATED` by bad rollback | Lifecycle audit & release gates | Consumers unnecessarily halt integration |

## 15. An Operational API Change Workflow

Suppose the Orders team decides to replace `GET /api/v1/orders/{id}` with v2 due to a new schema and authorization model. Recommended workflow:

  - **Design** — Document rationale, target consumers, v2 schema, statuses/errors, security, and proposed dates
  - **Impact assessment** — Pull consumer registry + gateway usage, identify special SDKs/batches/mobile apps and support tiers
  - **Approval** — Technical owner, product owner, security, and operations record decision and exceptions
  - **Parallel implementation** — V1 continues honoring contract; v2 is tested for security, load, caching, idempotency, and tenants
  - **Publish** — Update OpenAPI, catalog, quickstart, migration guide, changelog, and deprecation/sunset headers
  - **Monitor** — Report adoption per app/operation, send deadline reminders, handle SDK bugs and on-call
  - **Go/no-go** — Verify migration confirmations, traffic anomalies, SLOs, and risks prior to sunset
  - **Retirement** — Roll out route removal/closure with guardrails; monitor 404/410 and rollback/remediate on unexpected impact
  - **Post-review** — Archive spec, migration decision, migrated consumer count, and ownership of active versions

This is an example workflow; organizations do not need to replicate the exact sequence of meetings. The value lies in **authoritative data and evidence** to protect consumers: teams can automate most gates via catalog as code, CI/CD, and API gateway telemetry.

### 15.1. Retirement Is Not "Deleting Documentation"

Once an endpoint is retired, do not erase all trace of it. The catalog can retain **tombstone metadata**:

~~~json
{
  "apiId": "order-management",
  "operationId": "getOrderById",
  "version": "v1",
  "state": "RETIRED",
  "retiredAt": "2027-07-01T00:00:00Z",
  "successorOperationId": "getOrderByIdV2",
  "migrationGuide": "/developer/orders/migrate-v1-to-v2",
  "decisionId": "api-change-042",
  "archivedContractRevision": "git:7f2e9a1"
}
~~~

Developers can still learn why the old URL stopped working, operators know which consumers to investigate, and auditors have the commitment history. Naturally, catalog data must follow retention/privacy policies rather than retaining sensitive consumer history forever.

## 16. Practice Exercises

### Exercise 1 — Build a Catalog for Five Operations

An Orders API has:

- `GET /api/v1/orders/{id}` — read order, scope `orders.read`.
- `POST /api/v1/orders` — create order, requires `Idempotency-Key`.
- `PATCH /api/v1/orders/{id}` — update, requires `If-Match`.
- `GET /api/v2/orders/{id}` — new endpoint, scope `orders.read`.
- `GET /internal/orders/metrics` — operations-only endpoint.

Task: build an operation-level catalog table with owner team, audience, state, version, auth, data classification, and doc links. Decide which operations appear on the partner portal and why.

**Passing criteria:** never expose the internal entry to partners; each operation has its own owner and lifecycle; never merge all operations into one service-wide state.

### Exercise 2 — Distinguish OpenAPI, Registry, and Portal

A team claims "we already have an API catalog" because the repo contains `openapi.yml`. List what can come from the spec, what requires an ownership registry, what comes from the gateway/telemetry, and what developer portal experience must be added.

**Passing criteria:** clearly state that the contract alone does not prove production status, owners/on-call, consumer usage, or sunset dates.

### Exercise 3 — Deprecation and HTTP Headers

V1 is deprecated starting 2027-01-01T00:00:00Z and sunsets at 2027-06-30T23:59:59Z. Write a `200 OK` response for v1 including `Deprecation`, `Sunset`, and `Link` to the migration guide; write a Spring MockMvc or filter test verifying the headers. Explain why OpenAPI `deprecated: true` does not stop the endpoint automatically.

**Passing criteria:** distinguish Structured Field Date Unix timestamps from HTTP-date, and never use `Retry-After` as a sunset schedule.

### Exercise 4 — Breaking-Change Analysis

Evaluate these changes: adding an optional request parameter; deleting a response field; adding an enum value; switching synchronous 200 to asynchronous 202; tightening scopes; changing cursor pagination; fixing a cross-tenant data leak.

Task: classify as **usually compatible / potentially breaking / breaking / mandatory security fix**, and propose contract tests and migration communication.

**Passing criteria:** never assume every "add field" is automatically safe; never leave a BOLA flaw unpatched just to avoid a breaking change.

### Exercise 5 — Decision to Postpone Sunset

A 7-day dashboard shows v1 traffic dropped 99%, yet a nightly job still calls v1 and its owner hasn't confirmed migration. An older mobile SDK has a multi-month upgrade cycle.

Write a **go/no-go memo** for the API owner: missing metrics, consumers to contact, extension or time-bounded adapter options, 404/410 risks, and rollback/monitoring.

**Passing criteria:** never treat low traffic as proof of zero remaining consumers; include an owner/decision record and new review deadline.

### Exercise 6 — Catalog Security and HTTP Runtime

The public portal exports raw OpenAPI containing `/internal/metrics`, SRE on-call phone numbers, and internal service routes. Business endpoints enforce scopes, yet the service fails to check tenant/owner.

Task: design filtered catalog views, search/export permissions, endpoint authorization tests, JWT audience checks, and anti-BOLA tests. Explain why CORS does not replace authorization.

**Passing criteria:** no sensitive metadata leaks via search/export; never confuse discoverability with API access permission.

### Exercise 7 — API Catalog CI Gate

Propose a CI workflow for a pull request deleting `GET /api/v1/orders/{id}`, covering OpenAPI lint, contract diff, owner metadata, lifecycle state, proof of consumer migration, security review, 410/404 tests, and release notes.

**Passing criteria:** PR is blocked if approvals are missing or critical consumers remain; includes a time-bounded audited exception path.

### Exercise 8 — Java/Spring Runtime and Security Testing

Use the filter from section 10 for lifecycle headers, controllers for v1/v2, Resource Server access-token validation, and tenant-checking services. Write tests for: authorized v1 GET owner, valid v2 GET, wrong-audience token, missing scope, cross-tenant, and retired 410 route. Verify the filter omits headers on other methods/routes.

**Passing criteria:** verify headers **and** JSON/security rather than source-text checks; distinguish `jwt()` mock auth tests from real decoder/JWKS tests.

## 17. Common Pitfalls and Remedies

| Anti-pattern | Consequence | Remedy |
|---|---|---|
| Catalog is only a list of base URLs | Unknown methods/schemas/owners/versions | Attach OpenAPI revisions and operation-level metadata |
| Using raw path text as sole identity | Collisions on path templates/renamed vars, lost history | Stable IDs + normalized routes |
| Assigning a single employee who later leaves as owner | Nobody handles incidents | Team owner, escalation, and handover gates |
| Single lifecycle state for the entire service | Old and new endpoints conflated | Per-operation/version lifecycle |
| Deleting immediately upon marking deprecated | Consumers break without migration window | Run in parallel per policy and send notices |
| Updating portal without runtime headers | Clients miss lifecycle signals | Sync catalog/OpenAPI/gateway and test |
| Setting `Sunset` with no migration guide | Consumers do not know where to move | Link successor, examples, SDK changes |
| Defaulting to redirecting v1 POST to v2 | Duplicate effects, schema/auth mismatches | Design active migration and idempotency |
| Deleting after 1 week of zero traffic | Periodic jobs/mobile/offline consumers break | Sufficient observation window + owner confirmation |
| Equating OpenAPI version with URI major | Causes versioning and SDK drift | Manage contract revision and API version separately |
| Exposing internal endpoints in public catalog | Leaks topology and sensitive data | RBAC, data classification, filtered exports |
| Dropping security on retired endpoints | May disclose legacy resource existence | Deliberate 404/410 policy |
| Failing to archive old specs | Cannot verify historical commitments | Retain revisions and decision records per retention policy |
| Not testing deprecation headers through gateway | Runtime diverges from docs | Edge smoke/contract tests |
| Watching only 5xx during retirement | Misses floods of 404/410 from failed migrations | Consumer telemetry + SLI/business impact |

## 18. Publication Checklist and References

### API Catalog Checklist

- Does each operation have stable `apiId`, `serviceId`, `operationId`, method/path template, and contract revision?
- Are business capability, audience, production/sandbox URLs, and quickstart guides documented?
- Does OpenAPI specify request/response schemas, statuses, pagination, caching, idempotency, and error contracts?
- Are technical owner, business approver, operational escalation, support tier, and last review date recorded?
- Are auth type, scopes, audience, tenant/owner policy, and classification documented and enforced?
- Is lifecycle tracked at the **operation level**, with deprecation/sunset dates and successor where applicable?
- Does the portal filter metadata by audience so public search/export/catalog views never leak internal details?
- Is runtime/OpenAPI/catalog/gateway drift checked per environment and deployment revision?
- Are users protected during deprecation, with **explicit approval** required prior to retirement?
- Has legacy traffic been observed long enough, key consumers contacted, and a migration guide published?
- Do `Deprecation`/`Sunset`/`Link` headers follow exact formats, pass tests, and stay consistent behind caches/CDNs?
- Are runbooks, SLOs, alerts, and rollback/canary plans ready for lifecycle changes?
- Are archived contracts, decision IDs, and ownership history retained per retention policies?

### Reference Specifications

- **OpenAPI Specification 3.1:** contracts, `operationId`, security schemes, and `deprecated` — https://spec.openapis.org/oas/v3.1.0
- **RFC 9110 — HTTP Semantics:** HTTP methods, 404, 410, 401/403, 409, 429/5xx — https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9745 — Deprecation HTTP Response Header Field:** `Deprecation` as Structured Field Date — https://www.rfc-editor.org/rfc/rfc9745
- **RFC 8594 — The Sunset HTTP Header Field:** `Sunset` as HTTP-date — https://www.rfc-editor.org/rfc/rfc8594
- **RFC 8288 — Web Linking:** `Link` header and relations — https://www.rfc-editor.org/rfc/rfc8288
- **RFC 9457 — Problem Details for HTTP APIs:** structured error format — https://www.rfc-editor.org/rfc/rfc9457
- **Spring Framework — REST controllers and HTTP handling:** https://docs.spring.io/spring-framework/reference/web/webmvc.html
- **Spring Security — OAuth2 Resource Server:** https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html
- **Spring Security — Testing:** https://docs.spring.io/spring-security/reference/servlet/test/index.html
- **Swagger/OpenAPI documentation (tooling reference):** https://swagger.io/specification/

**Core takeaway:** An API catalog is a **searchable commitment about which APIs exist, who is accountable for them, and how they will evolve**. OpenAPI states what an endpoint accepts and returns; ownership states who protects and fixes it; lifecycle states with `Deprecation`/`Sunset` tell consumers what to prepare for; telemetry and testing prove endpoints can evolve or retire without breaking valid integrations. A strong catalog is operated as a product with authoritative sources, approval workflows, access controls, CI checks, and migration evidence—never merely a list of URLs.
