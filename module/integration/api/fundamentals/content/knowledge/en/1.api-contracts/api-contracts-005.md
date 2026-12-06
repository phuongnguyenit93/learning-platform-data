# Internal, Partner, and Public APIs

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **internal APIs**, **partner APIs**, and **public APIs** by **target audience and contract publication scope**.
- Identify differences in responsibilities regarding data, security, compatibility, documentation, access limits, and operational support.
- Design a business capability for different API consumer groups without inadvertently leaking data or creating hard-to-upgrade dependencies.
- Choose the right publication scope for an integration need and express the decision through a clear **API contract**.

## 1. One Business Capability Can Have Multiple Caller Groups

Suppose an e-commerce platform manages products, inventory, orders, and customer accounts. Several parties need data from the platform:

- The **inventory service** and **orders service**, developed by the same organization, need to exchange reservation states.
- A **shipping partner** with a signed integration agreement needs to view assigned deliveries and update delivery status.
- **External developers** want to build product lookup apps or sales integrations through an open developer program.

All three needs may use HTTPS, JSON, OAuth, or an API gateway. The main differences are **who is allowed to use the contract**, **which scope of data they may access**, and **what the provider must commit to when changing the API**.

**An API is a communication contract**: it defines valid requests, data and field meanings, access rules, outcomes, errors, limits, and operational expectations. Calling an API "internal," "partner," or "public" primarily classifies the **contract's consumer audience**, not its protocol syntax.

## 2. How Are the Three API Categories Understood?

### 2.1. Internal APIs

**Internal APIs** serve applications, services, or development teams **within one organization's governance boundary**. Examples:

- The orders service calls the inventory service to check or reserve stock.
- The customer support backend calls the profile service to read authorized details.
- Operational tooling queries aggregated data for authorized staff.

Common characteristics:

- API consumers are known development teams and services; internal processes exist to identify the **owner** and reach out during incidents.
- May be deployed on private networks, Kubernetes clusters, or internal platforms, though traffic may also cross the Internet or corporate networks. **Network location does not replace authorization.**
- Two teams can coordinate upgrades faster than when serving thousands of external parties; nevertheless, internal APIs used by multiple teams still need documentation and compatibility planning.
- Constraints such as tenants, end-user permissions, sensitive data, and load limits must still be enforced.

Internal contract example: `POST /internal/inventory/reservations` to reserve stock by order ID; execution permission is granted only to the ordering service, with an authenticated service identity. The word `internal` in the path is merely a naming convention; it **does not create a security boundary on its own**.

### 2.2. Partner APIs

**Partner APIs** are intended for **external organizations that have been selected, registered, or have signed agreements**. They use the API to execute specific integration workflows: shipping, reconciliation, fulfillment, insurance distribution, payments, or data synchronization.

Common characteristics:

- Require **onboarding**: identifying the organization, application/connection, sandbox environment, granted permissions, and support contacts.
- The contract exposes only operations serving the partnership—for example, looking up **orders assigned to that specific partner**, without accessing all internal data.
- May require security and authentication policies proportional to risk: OAuth 2.0, mTLS, message signing, or combinations thereof; no single mechanism fits every problem.
- Exchanged data, discrepancy handling, latency, errors, quotas, and change procedures may be governed in an integration agreement.
- Partner systems typically release on their own schedules, so contract-breaking changes can disrupt business operations.

Example: an API for a shipping carrier only permits status updates on parcels belonging to **that carrier's contract and tenant**. A client-supplied `partnerId` must not be trusted unless verified against the authenticated identity.

### 2.3. Public APIs

A **public API** is an API whose contract or usage program is **published broadly to a developer community**, not restricted to a pre-selected list of partners. Examples: product catalog APIs, mapping APIs, or payment APIs for apps registering via a developer portal.

Common characteristics:

- Accessible documentation, transparent registration/usage flows, code samples, quotas, terms, and change policies.
- API consumers span diverse languages, platforms, and application versions; it is hard to know exactly who depends on which data fields.
- The contract must be treated as a **long-lived product**: high priority on compatibility, versioning, deprecation, consistent errors, metrics, and developer support.
- Typically requires abuse prevention, quota/rate limiting, monitoring, leaked-key handling, and user data protection.

**"Public" does not mean "no login required" or "open access to all data."** An API with public documentation can still require app registration, tokens, user consent, and **per-resource** permission checks. Conversely, a genuinely public data-reading endpoint may allow anonymous requests while still requiring abuse protection.

### 2.4. Quick Comparison

| Criterion | Internal API | Partner API | Public API |
| --- | --- | --- | --- |
| **Primary consumers** | Services, apps, and teams within the organization | Authorized external organizations | Broad developers or apps able to register |
| **Authorization model** | Workload/user identity, IAM, org rules | Per-partner and per-app identity; scopes, assigned resources | App registration, tokens/API keys per model; user- or app-scoped permissions |
| **Exposed data** | Per internal system responsibilities and privileges | Only data agreed upon for the respective partner | Only data and actions permitted for the consumer audience |
| **Docs and onboarding** | Internal catalog, owner, contract, runbooks | Integration guide, sandbox, credential issuance process, support | Developer portal, quickstarts, reference, SDKs if needed, usage policy |
| **Contract changes** | Can coordinate across teams; still maintain compatibility for running consumers | Notice via contacts, transition roadmap, and agreements | High compatibility priority; publish versions, deprecation, and support windows |
| **Quotas and operations** | Inter-service budgets, timeouts, internal SLOs | Per-partner, per-app limits, integration monitoring | Per-app quotas/rates, abuse protection, broad incident notices |
| **Example** | Stock reservation between two services | Shipping partner updating deliveries | Developers browsing catalog via published API |

This table reflects **design tendencies**, not rigid rules. An internal API handling critical transactions may need stricter commitments than a public API; a partner API may share documentation or infrastructure with a public API.

## 3. Easily Confused Classifications

The three groups above answer **who is allowed to use the API as a contract consumer?** They are independent of several other classification axes:

| Other Axis | Possibilities | Why Not Identical to Internal/Partner/Public? |
| --- | --- | --- |
| **Access location** | `localhost`, private network, Internet | An internal API may cross public networks over secure connections; a public API may sit behind private infrastructure behind a gateway. |
| **Communication style** | REST/HTTP, GraphQL, gRPC, SOAP, webhooks | The same protocol can serve any consumer group. |
| **Interaction pattern** | Sync request–response, async jobs, events | Being public does not mean requests must return immediately or use REST. |
| **Authentication model** | API key, OAuth 2.0, mTLS, request signing | Auth choice depends on risk and client type, not just the category label. |
| **Data sensitivity** | Public data, tenant data, personal data | A public API can let an account owner view private info with an appropriate token; an internal API can still hold highly sensitive data. |
| **Deployment topology** | Monolith, microservices, serverless, gateway | Code structure and hosting do not determine the consumer community. |

Two notes:

1. A **local API** (calls within the same process) and an **internal API** (APIs for consumers inside the organization) are different concepts. Two internal microservices can communicate over a network.
2. A **public endpoint** (reachable from the Internet) and a **public API** (a contract open to broad developers) are not synonymous. A partner API may need an Internet-reachable endpoint for partners to connect, while still strictly restricting each partner's identity and permissions.

## 4. One Scenario with Three Contract Surfaces

Suppose a company operates a retail platform. The order management system holds detailed data such as cost price, customer addresses, risk review history, tracking codes, and payment status.

You should not expose the exact same database structure across every API simply because three consumer groups all need to view "orders." Instead, organize into distinct **contract surfaces**:

```mermaid
flowchart TB
    subgraph Clients[Consumer Groups]
      I[Internal applications]
      P[Shipping partner systems]
      D[External developer apps]
    end
    subgraph Edges[Contract Surfaces and Access Control]
      IA[Internal API<br/>IAM / workload identity]
      PA[Partner API<br/>Per-partner identity and scope]
      PUB[Public API<br/>App registration, scopes, quotas]
    end
    subgraph Platform[Business Platform]
      S[Order Service]
      DB[(Business Data Store)]
    end
    I --> IA
    P --> PA
    D --> PUB
    IA --> S
    PA --> S
    PUB --> S
    S --> DB
```

These contract surfaces can be implemented via gateways, backends-for-frontends, adapters, or endpoints on the same service. The diagram illustrates **contract and authorization boundaries**, not a requirement that each box be a separate microservice or network hop.

### 4.1. Internal Surface: Information Sufficient for Business Coordination

For example, the inventory service needs to update stock reservations per order:

```http
POST /internal/v1/inventory/reservations HTTP/1.1
Host: inventory.internal.example.test
Authorization: Bearer <service-access-token>
Content-Type: application/json
Idempotency-Key: reserve-order-7821

{
  "orderId": "ord_7821",
  "items": [{"sku": "P-01", "quantity": 2}]
}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "res_618",
  "orderId": "ord_7821",
  "status": "reserved"
}
```

This contract defines the reservation operation, meaning of `quantity`, `reservationId`, out-of-stock outcomes, reservation duration, contention handling, and retries. Even though the client is inside the same company, the server must still authenticate identity and authorize **which service is allowed to reserve stock**. `Idempotency-Key` in this example is an agreement implemented by both sides; it has no effect unless the backend persists and enforces deduplication.

### 4.2. Partner Surface: Data Scoped to the Partnership Contract

A shipping carrier only needs the list of shipments **assigned to them**, necessary delivery details, and permission to update statuses. Example:

```http
GET /partner/v1/shipments?status=ready&limit=20 HTTP/1.1
Host: partner-api.example.test
Authorization: Bearer <partner-access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {
      "shipmentId": "shp_103",
      "reference": "ord_7821",
      "recipient": {"name": "Nguyen A", "district": "Quan 1"},
      "status": "ready"
    }
  ],
  "nextCursor": null
}
```

The decisive point is that **partner identity comes from authenticated credentials** and the server filters data to the assigned partner. If a query supports `partnerId`, the server must still cross-check it against permissions; never trust `?partnerId=other-company` merely because a client sent it. Do not return cost prices, risk scores, or customer data unnecessary for delivery.

Full street addresses may be required at the delivery stage. In that case, the contract must specify exactly **who may read them**, at which step, for what purpose, retention duration, and protections in transit, in logs, and in partner storage.

### 4.3. Public Surface: Stable, Self-Discoverable, and Clearly Bounded

A catalog API can be opened to many developers:

```http
GET /v1/catalog/products?limit=2 HTTP/1.1
Host: api.example.test
Authorization: Bearer <app-access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60

{
  "items": [
    {"id":"P-01","name":"Binh giu nhiet","price":{"amount":180000,"currency":"VND"}},
    {"id":"P-02","name":"So tay","price":{"amount":35000,"currency":"VND"}}
  ],
  "nextCursor": "cursor_sample_2"
}
```

The example shows the response contains only data permitted for publication. `Cache-Control: public` **is only appropriate when responses contain no personal data, user-scoped permissions, or sensitive information**; if the catalog includes personalized pricing, permission conditions, or tenant data, you must design stricter cache keys and policies, or even `no-store`. Having a `Bearer` token on the request does not automatically make every response private, yet private data must never be marked cacheable as shared/public.

For developers without direct support relationships, documentation must clearly explain that `amount` is an integer in VND, which currency codes `currency` uses, the maximum `limit`, how `nextCursor` works, required scopes, possible errors, and how to handle rate limiting.

## 5. Designing Security Around Audience and Trust Boundaries

### 5.1. Authentication, Authorization, and Data Scoping Are Three Separate Questions

- **Authentication:** who is calling? E.g., workload `order-service`, shipping partner app `partner-a`, or a developer app.
- **Authorization:** is that identity allowed to perform this action on this resource?
- **Data scoping:** do the returned results include only records/fields the identity is authorized to see?

For example, partner A's token being allowed to call `GET /partner/v1/shipments/shp_103` does not mean they may read `shp_104` belonging to partner B. The backend must verify permission on the **specific object**; checking a valid token at the gateway alone is not enough. This unauthorized resource-access risk is commonly known as **Broken Object Level Authorization (BOLA)**.

### 5.2. Common Controls by Group

| Need | Internal | Partner | Public |
| --- | --- | --- | --- |
| Caller identification | Workload identity, short-lived tokens, mTLS where suitable | Dedicated credentials per partner/app, OAuth 2.0 or mTLS per contract | OAuth 2.0 for authorized access; API keys can suit app identification/quotas for low-sensitivity features |
| Action permissions | Service scopes, resource RBAC/ABAC | Scopes and tenant/partner isolation; permission to update assigned objects | Scopes, consent, resource owner/tenant checks |
| Transport protection | TLS/mTLS or equivalent per architecture | TLS, certificate controls, webhook signatures when used | TLS, secure tokens/secrets, CORS policy when serving browsers |
| Abuse prevention | Network policies, quotas, timeouts, concurrency limits | Per-partner rate limits and auditing | Rate limits/quotas, bot/abuse mitigation, leaked-credential response |
| Data governance | Data classification, least privilege, no secrets in logs | Data minimization, usage and retention agreements | Publish only authorized data, protect user data and revocation rights |

An **API key** on its own mainly identifies an application or enforces quotas, and does not inherently replace user- or object-level authorization. **CORS** is a browser mechanism, not an API authentication layer. **IP allowlists** can serve as defense in depth, but should not be the sole basis for trusting a partner.

### 5.3. Principle of Least Data

A response should serve the consumer's exact needs:

- Internal APIs return only fields needed for the authorized business flow.
- Partner APIs provide only records/details tied to that partner and partnership purpose.
- Public APIs return only data the user or app has been granted access to view.

Avoid "returning the raw database model and hiding fields in the UI." External clients still receive the entire payload. If three views of data are needed, design separate DTOs/schemas or mapping layers covered by authorization and contract tests.

## 6. Contracts and Change Lifecycles by Consumer Community

### 6.1. Internal APIs: Development Speed Paired with Dependency Management

Inside an organization, service owners can identify consumers via a service catalog, telemetry, or direct communication. That helps coordinate changes, yet does not guarantee every app deploys simultaneously.

When retiring a `reservationId` field, the API owner must find active consumers, announce the change, update tests, and monitor old-version traffic. A widely used internal API carries the same risk of breaking contracts as an external API.

### 6.2. Partner APIs: Turning Technical Changes into Controlled Integration Changes

Partners may lack permission or engineering capacity to upgrade within the same week. A sound contract should describe:

1. Credential issuance, sandbox environment, and test data.
2. Endpoints, schemas, field semantics, errors, and request/response samples.
3. Quotas, timeouts, idempotency, retry policy, and state reconciliation.
4. Incident communication channels, API change handling, transition periods, and deprecation dates.
5. Data security rules, per-partner permissions, auditing, and access revocation procedures.

Support policies or SLAs are **published agreements**, not something automatically implied simply by calling an API "partner."

### 6.3. Public APIs: Compatibility Design Is Part of the Product

With many consumers unknown directly, providers must exercise extra care:

- **Adding optional fields** is generally less disruptive than removing fields or changing types, though you should still check whether consumers use overly strict parsers.
- **Never alter semantics silently**: changing `amount` from VND to thousands of VND while keeping the field name and numeric type breaks the contract.
- Error codes and retryability are crucial behavioral parts. Avoid collapsing a specific business error into a vague `500`.
- URI versioning like `/v1`, media types, or other versioning strategies can be used; **version numbers do not substitute for maintaining compatibility**.
- When breaking changes are unavoidable, publish migration guides, old/new field mappings, deprecation schedules, and end-of-service dates.

OpenAPI can describe HTTP endpoints, schemas, authentication, and responses; gRPC/Protobuf uses its own service and message definition mechanism. Specifications must be paired with **business semantics** and examples because declaring `type: integer` alone does not state currency, units, range, or rounding rules.

### 6.4. Reliability and Provider Responsibilities

Questions that must be answered by contract or operations:

| Topic | What Must Be Defined |
| --- | --- |
| **Timeouts/deadlines** | Expected response time; how long should clients wait before aborting? |
| **Retries** | Which errors are retryable? Are `Retry-After` or idempotency keys supported? |
| **Ambiguous outcomes** | What should a client do if order creation succeeded on the server but the response was lost? |
| **Rate limits/quotas** | Which identity limits apply to, how they are calculated, HTTP `429`, how to request quota increases? |
| **Error codes** | Consistent error structure, stable business codes, actionable messages? |
| **Observability** | Request IDs, traces, metrics, incident notification channels, and access audits? |
| **Versioning** | Which versions remain supported, change notices, and upgrade deadlines? |

These questions arise across **all three API categories**. What differs is how the API owner coordinates with consumers, the degree of self-service, and the scope of commitments.

## 7. Choosing the API Category When Designing an Integration

Instead of slapping a label on after writing code, identify consumers and the contract from the outset. A decision process:

1. **List consumers**: which teams or organizations need to call? How many are there, and who governs them?
2. **Define purpose and data rights**: what actions do consumers need, on whose data? Who is authorized to act on behalf of end users?
3. **Select publication scope**: organization-only, selected partners, or a broad developer program?
4. **Design the contract**: requests, responses, schemas, errors, authentication, scopes, tenant isolation, idempotency, and traffic limits.
5. **Design the lifecycle**: onboarding, docs, sandbox, contract tests, versioning, support, and deprecation.
6. **Verify safety and operations**: per-object authorization, rate limits, monitoring, logs, deadlines, and dependency failure plans.

### 7.1. Selection Matrix

| Scenario | Typically Reasonable Choice | Rationale |
| --- | --- | --- |
| Inventory service uses data managed by the orders service inside the same company | **Internal API** | Consumer belongs to the same organization, yet still needs a contract and workload identity. |
| 12 shipping carriers integrate to receive assigned orders under contract | **Partner API** | Needs dedicated onboarding, per-partner permissions, minimal data, and change support. |
| Many developers self-register to read product catalogs | **Public API** | Needs self-serve documentation, stable contract, and abuse protection. |
| An internal tool needs to look up products from an externally open catalog service | **Can use the public API**, or a separate internal contract if needs differ | Classified by contract and usage rights; does not force every system to have a separate endpoint. |
| A partner calls an endpoint over the Internet via HTTPS | **Still a partner API** if usage rights are granted only to specific partners | Public network access does not turn an API into a public API. |
| An API with public docs only exposes the account owner's data upon login | **Authenticated and authorized public API** | Publicly open integration program, not public exposure of private data. |

### 7.2. Should One Endpoint Serve All Three Groups?

You can share **core business logic** and even some endpoints if contracts, data, policies, and change cadences genuinely align. Yet a single "one-size-fits-all" API easily introduces complicated conditions:

- Partners and public developers accidentally receive internal fields.
- Authorization rules for each group get tangled and hard to verify.
- Rapid internal changes break external applications.
- Shared quotas let one group starve resources from another.
- Error messages inadvertently leak technical details or sensitive data.

The usual solution is **reusing backend logic behind distinct contracts**, using gateways, facades, or adapters when benefits outweigh operational overhead. Three separate microservices are not mandatory; what must be separated cleanly are **access rights, published data, and compatibility responsibilities**.

## 8. Common Misconceptions

| Claim | Accurate Understanding |
| --- | --- |
| "Internal APIs sit behind a VPN so they do not need auth." | Private networks reduce external reachability, yet compromised accounts, misconfigured services, and unauthorized lateral access still happen. |
| "A partner API running over the Internet is a public API." | Partners are granted access by list/agreement; endpoint placement does not change the consumer audience. |
| "Public API means no token needed." | Public APIs can require app registration, tokens, scopes, consent, and resource limits. |
| "An API key alone provides complete authorization." | API keys identify applications; tenant, user, and per-resource permissions must still be checked separately. |
| "Internal APIs can change anytime." | Independently deployed services may depend on old schemas; changes need consumer inventory, tests, and coordination. |
| "Reusing the database model as the response saves the most effort." | Internal models often hold fields unsuitable for publication and couple the API to storage layouts, increasing leak and breakage risks. |
| "Writing OpenAPI is enough for a contract." | Schemas are the technical frame; field semantics, permissions, errors, timeouts, retries, and change processes must still be explained. |

## 9. Practice Exercise: Designing Three Surfaces for a Ticketing Platform

A ticketing platform has three needs:

- The internal payments service needs to confirm payment and update reservation status.
- Contracted ticket agencies need to create bookings for their customers, check status, and process refunds per commercial terms.
- Any developer can register to search events and view publicly available ticket counts.

**Prompt:** Identify the API category, minimum data permissions, and one key risk for each need. Then explain how to prevent one agency from querying another agency's booking by changing `bookingId`.

**Suggested Answer:**

| Consumer | API Scope | Minimum Permissions | Risk to Control |
| --- | --- | --- | --- |
| Internal payments service | Internal API | Confirm payment / look up authorized bookings, with workload identity | Duplicate payment processing on timeouts, overly broad service privileges |
| Ticket agency | Partner API | Create/look up bookings belonging to that agency, refund within granted permissions | Cross-tenant access, customer data leaks, duplicate bookings on retry |
| Event-search developer | Public API | Read publishable event details and ticket availability | Quotas, scraping/abuse, stale availability or misconfigured cache |

To prevent agency A from viewing agency B's order, the server authenticates agency A's identity, derives the tenant and permissions from trusted tokens/credentials, and **verifies ownership of `bookingId` when reading data**. Tenant filters can be applied in queries alongside authorization checks in the business layer. Never accept a client-supplied `agencyId` as proof of access. For unauthorized resources, return an appropriate error without disclosing another party's data.

## 10. Pre-Publish API Checklist

- Are **who the consumers are**, who owns the API, and the permitted scope clearly stated?
- Does the contract describe **requests, responses, semantics, schemas, and errors** understandably?
- Are **identity, action permissions, and per-resource authorization** enforced, including across tenants?
- Have **unnecessary or sensitive fields** been actively stripped from responses and logs?
- Are **timeouts, retries, idempotency, quotas, and network-failure behavior** defined?
- Have **documentation, onboarding, sandbox, support, and notification channels** been tailored to the consumer group?
- Are **versioning, contract testing, and deprecation notice** practices in place?
- Are **error rates, latency, per-consumer usage, and anomalous access** monitored?

## Summary

**Internal APIs** target consumers inside the same organization; **partner APIs** serve selected and authorized external organizations; **public APIs** publish contracts to a broader developer community. This classification is based on **contract consumer audience**, not HTTP/REST, network addresses, or whether an endpoint requires a token.

When designing APIs as cross-system communication contracts, determine publication scope from **integration needs, data ownership, and trust boundaries**. From there, establish documentation depth, authentication and authorization mechanisms, error behavior, traffic limits, compatibility guarantees, and operational plans. All three API categories can reuse the same business logic, yet must always enforce the exact permissions and data commitments promised to each audience.
