# Designing Multi-API or Multi-Tenant Architectures with Clear Trust Boundaries

> **Module:** `SECURITY_TOKEN_SECURITY_JWT` — **Security - JSON Web Token (JWT)**. **Chapter:** Comprehensive Hands-on Exercises. This exercise applies to JWT authentication and authorization design across multiple APIs, multiple tenants, and multiple services; it is independent of any programming language, platform, or framework.

## 1. Exercise Objectives

You will design a multi-API, multi-tenant system so that every request is accepted strictly within its proper trust boundary. The exercise requires combining JWT issuance, signature verification, issuer selection, audience validation, token profiles, tenant context, service identity, and resource-level authorization.

Upon completion, you must prove that:

- APIs accept only tokens issued by configured issuers.
- Tokens intended for one API cannot be substituted for another API.
- One tenant cannot read or modify another tenant's data merely by changing path, query, header, or request body parameters.
- Scopes/roles inside a token do not automatically grant access to all resources.
- Service-to-service calls have distinct identities and audiences, preventing unintended privilege escalation across services.
- Gateways, caches, JWKS, and key rotations do not weaken verification boundaries.
- Authentication and authorization errors are handled consistently, testably, and observably.

This is a design exercise, not a framework-specific implementation guide. You can implement it on any platform provided you prove the invariants and test results.

## 2. System Context

A SaaS platform serves multiple organizations. Each organization is a tenant isolated in data and access permissions. A user can belong to multiple tenants, but within each request operates strictly in a single authenticated tenant context.

The system has three business APIs:

| API | Proposed Audience | Responsibility |
| --- | --- | --- |
| Orders API | `https://api.example.test/orders` | Orders, carts, and fulfillment status |
| Billing API | `https://api.example.test/billing` | Invoices, payments, and payment methods |
| Admin API | `https://api.example.test/admin` | Tenant administration, memberships, and security settings |

Additional components:

- **Identity Provider (IdP):** authenticates users, manages memberships, and issues access tokens.
- **API Gateway:** routes requests, applies rate limits, and may perform an initial verification layer.
- **Orders, Billing, Admin:** resource servers responsible for protecting their own APIs.
- **Notification Worker:** service identity used to send notifications when orders change.
- **Audit Service:** ingests security and business events stripped of sensitive data.
- **Tenant Data Store:** stores data with explicit tenant ownership.

Two sample tenants:

| Tenant | Display Name | Example Identifier |
| --- | --- | --- |
| Tenant A | Northwind Retail | `tenant-northwind` |
| Tenant B | Fabrikam Services | `tenant-fabrikam` |

Sample users:

- Alice is a member of Tenant A with permission to read and create orders.
- Bob is a member of Tenant B with permission to read orders and view invoices.
- Carol is an administrator of Tenant A with permission to manage memberships in Tenant A.
- Notification Worker is a workload identity, not an interactive user.

Identifiers in this exercise are synthetic data only. Never use production accounts, tokens, keys, or data as fixtures.

## 3. Defining Trust Boundaries

Before designing tokens, distinguish the following boundaries. They are related, but do not substitute for one another.

| Boundary | Question to Answer | Control Examples |
| --- | --- | --- |
| Issuer trust | Who is allowed to issue tokens? | Issuer allowlist, configured JWKS |
| Cryptographic trust | Which keys are allowed to verify signatures? | Key binding, algorithm allowlist, key rotation |
| API/resource boundary | Which API was the token issued for? | Dedicated `aud` for Orders/Billing/Admin |
| Token profile | Which credential type does this JWT represent? | Access token, ID Token, client assertion, DPoP proof |
| Client/actor boundary | Which application or service is calling? | `client_id`, workload identity, actor policy |
| Tenant boundary | Within which tenant does the request operate? | Tenant membership, tenant-bound context |
| Object boundary | Which tenant/principal owns the specific resource? | Ownership checks, tenant predicates |
| Operation boundary | Which actions are allowed? | Scopes, roles, policies, and business rules |

**Issuer does not equal tenant.** One issuer can issue tokens for multiple tenants. Conversely, one tenant may use multiple clients or federated issuers. Never infer tenant solely from hostname, `iss`, `sub`, `client_id`, or a client-sent header.

**Audience does not equal scope.** Audience identifies the intended recipient; scope describes granted permissions. A token with the Billing audience lacking the right scope is still not permitted to view invoices.

**Scope does not equal object ownership.** The `orders:read` scope may allow reading order-type resources, but the server must still verify that the specific order belongs to the tenant the principal is operating in.

## 4. Designing the Trust Topology

In this exercise, use a single registered issuer:

- Issuer: `https://identity.example.test`
- Metadata/JWKS URI configured outside the token.
- Each API has its own dedicated audience.
- The access token profile is defined consistently.
- Tenant membership is managed at the IdP or an authoritative membership service.

Overview diagram:

~~~mermaid
flowchart TD
    U["User / Client"] --> IDP["Trusted Identity Provider"]
    IDP -->|"Access token: aud Orders"| GW["API Gateway"]
    IDP -->|"Access token: aud Billing"| GW
    IDP -->|"Access token: aud Admin"| GW
    GW --> O["Orders API"]
    GW --> B["Billing API"]
    GW --> A["Admin API"]
    O --> DB["Tenant-aware Data Store"]
    B --> DB
    A --> DB
    O --> N["Notification Worker"]
    O --> AU["Audit Service"]
    B --> AU
    A --> AU
    IDP -. "Trusted metadata / JWKS" .-> O
    IDP -. "Trusted metadata / JWKS" .-> B
    IDP -. "Trusted metadata / JWKS" .-> A
~~~

Each resource server must have an independent trust configuration or a shared trust configuration properly namespaced. The Orders API must never automatically trust an issuer merely because the Gateway accepted the token. If the Gateway is the sole enforcement point, backends must be protected from direct untrusted network calls and must verify the integrity of the identity context forwarded by the Gateway.

### 4.1. When Should Multiple Issuers Be Used?

Multiple issuers may exist because organizations use separate IdPs, run distinct cloud/on-premise environments, or maintain independent legal and operational boundaries.

When supporting multiple issuers:

- each issuer must be explicitly registered and configured;
- each issuer has its own metadata/JWKS source;
- `iss` must match the selected issuer exactly;
- cache keys must be namespaced by issuer;
- identical `kid` values across two issuers must never cause cross-key usage;
- each issuer has controlled profile policies and claim mappings;
- never dynamically discover/fetch metadata from arbitrary `iss` values inside tokens.

One tenant does not necessarily require a dedicated issuer. Create separate issuers only when genuine independent trust, key management, or identity governance is required. Creating a separate issuer per tenant substantially multiplies configurations, keys, rotations, and operational workflows.

## 5. Defining the Access Token Contract

Design a common token profile with audience and authorization claims tailored to each API. If implementing RFC 9068, comply fully with the JWT Access Token profile; if using an internal profile, document every claim and its semantics clearly.

Illustrative header example:

~~~json
{
  "alg": "RS256",
  "kid": "idp-signing-2026-01",
  "typ": "at+jwt"
}
~~~

Illustrative payload for Alice operating in Tenant A:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-alice",
  "aud": "https://api.example.test/orders",
  "client_id": "web-portal",
  "iat": 1900000000,
  "exp": 1900000300,
  "jti": "access-01H-EXAMPLE",
  "scope": "orders:read orders:create",
  "tenant_id": "tenant-northwind",
  "tenant_membership_version": 12
}
~~~

Timestamps and identifiers above illustrate structure only; live test fixtures must use a test clock and test keys.

### 5.1. Standard Claims and Application Claims

| Claim | Type | Rule |
| --- | --- | --- |
| `iss` | Registered claim | Must match trusted issuer |
| `sub` | Registered claim | Subject identifier per issuer semantics |
| `aud` | Registered claim | Intended API/resource only |
| `exp` | Registered claim | Expires per time policy |
| `iat` | Registered claim | Issuance time, used for freshness when needed |
| `nbf` | Optional registered claim | Not valid before this timestamp |
| `jti` | Registered claim | Token identifier, useful for auditing/revocation |
| `client_id` | Profile claim | Client identifier per access token profile |
| `scope` | Authorization claim/profile | Coarse permissions granted within token scope |
| `tenant_id` | Custom claim | Tenant context verified by the issuer |
| `tenant_membership_version` | Custom claim | Membership version to detect changes |

Do not call `tenant_id` a standard JWT claim. It is an application claim; the issuer and resource servers must agree on its data type, authoritative source, semantics, and revocation behavior.

### 5.2. Do Not Stuff All Permissions and Tenant Data into Tokens

Tokens should carry just enough data for resource servers to identify the principal, recipient, tenant context, and necessary permission scope. Do not place full order lists, member profiles, tenant configurations, or personal data in the payload.

If memberships and permissions change frequently, consider version claims or querying a policy/membership service. Token snapshots do not automatically update when a user is removed from a tenant.

### 5.3. One Token per API or One Token for Multiple APIs?

By default, issue tokens with a dedicated audience for each resource server. This bounds blast radius if a token leaks and reduces token substitution risks.

Example:

- Orders token: `aud = https://api.example.test/orders`
- Billing token: `aud = https://api.example.test/billing`
- Admin token: `aud = https://api.example.test/admin`

Do not issue a broad wildcard audience token like `https://api.example.test/*` just to reduce token requests. If multi-audience tokens are needed, explicitly evaluate which resource servers are allowed to accept them and the associated confused-deputy risks.

## 6. Designing Per-API Authorization

Separate authorization into at least three layers:

1. **Token-level:** Does the token match the right issuer, audience, profile, lifetime, and sender constraint?
2. **Operation-level:** Does the principal hold the scope/role or policy for this action?
3. **Object-level:** Does the specific resource belong to the tenant and range the principal is permitted to access?

Policy examples:

| API | Endpoint | Required Scope | Tenant/Object Check |
| --- | --- | --- | --- |
| Orders | `GET /orders` | `orders:read` | Return only orders of the tenant context |
| Orders | `POST /orders` | `orders:create` | Assign tenant from verified context |
| Orders | `GET /orders/{id}` | `orders:read` | Order must belong to the tenant context |
| Billing | `GET /invoices` | `billing:read` | Only invoices of the tenant context |
| Billing | `POST /payments` | `payments:create` | Payment and invoice share tenant; enforce business policy |
| Admin | `GET /tenants/{id}/members` | `members:read` | `{id}` must equal administered tenant |
| Admin | `POST /tenants/{id}/members` | `members:manage` | Check admin role and tenant membership |

An administrative role must never be treated as global unless a dedicated global-admin policy is defined. A `tenant_admin` of Tenant A must never administer Tenant B.

### 6.1. Scope Is Necessary, Not Sufficient

For example, Alice has `orders:read` and a token carrying `tenant_id=tenant-northwind`. Alice calls:

`GET /orders/order-fabrikam-9001`

If that order belongs to Tenant B, the Orders API must deny the request or return a response that does not reveal the order's existence, per anti-enumeration policy. Holding a valid `orders:read` scope never permits crossing the tenant boundary.

### 6.2. Do Not Take Tenant Context Directly from the Request

Clients can send a tenant in the path, query, or header:

- `/tenants/tenant-fabrikam/orders`;
- `?tenant_id=tenant-fabrikam`;
- `X-Tenant-ID: tenant-fabrikam`.

These values are merely client-proposed selectors. The server must compare them against the authenticated tenant context and verify membership/authorization. Never treat them as authoritative.

For resource creation endpoints, the server should assign tenant ownership from the verified context rather than trusting `tenant_id` in the request body.

## 7. Token Issuance Flow for Multi-Tenant Users

Alice belongs to Tenant A and Tenant C. On login, the IdP authenticates Alice and identifies active memberships. Alice picks Tenant A in the UI. That choice initiates a context request, but the IdP must verify Alice is actually a member of Tenant A before issuing the token.

Flow:

1. Client completes authentication flow with the IdP.
2. IdP verifies identity and session.
3. Client requests operating within Tenant A.
4. IdP or membership service verifies membership and tenant status.
5. Policy engine determines role/scope within Tenant A.
6. Authorization server issues an access token with the target API audience, tenant context, and appropriate lifetime.
7. API verifies the token and checks tenant/object policy.
8. When Alice switches to Tenant C, the client obtains a new context/token via the flow; never mutate claims in an existing JWT.

Diagram:

~~~mermaid
sequenceDiagram
    participant U as Alice
    participant C as Client
    participant I as Identity Provider
    participant M as Membership Service
    participant O as Orders API

    U->>C: Select Tenant A
    C->>I: Request access token for Orders + Tenant A
    I->>M: Verify Alice is a member of Tenant A
    M-->>I: Membership active, role, and version
    I-->>C: Access token aud=Orders, tenant_id=A
    C->>O: Request + Bearer token
    O->>O: Verify issuer, signature, audience, time, profile
    O->>O: Check scope and tenant/object ownership
    O-->>C: Return Tenant A data only
~~~

If membership is revoked after token issuance, the system needs a handling policy: short access token TTL, membership version, introspection, denylist, or event invalidation. Never assume snapshot claims update automatically.

## 8. Service-to-Service and Delegated Call Flows

Notification Worker calls Orders API or consumes order events. It needs its own workload identity. Never use Alice's token as the default credential for a background worker.

### 8.1. Workload Identity

Notification Worker's token can have:

- trusted issuer;
- target API audience;
- client identity of Notification Worker;
- narrow scope such as `notifications:send`;
- clearly defined subject/actor semantics;
- short lifetime;
- sender constraint if required by threat model.

The worker is permitted only its granted functions. It must never hold `admin:*` or broad business scopes simply because it runs on internal infrastructure.

### 8.2. Delegation Preserving User Context

If Orders API must call Billing API on behalf of Alice, do not forward the Orders token (with the wrong audience) to Billing. You may use OAuth Token Exchange (RFC 8693) or a specified delegation mechanism:

- subject token represents Alice;
- actor/client is Orders API;
- requested audience is Billing API;
- scope includes only the necessary actions;
- authorization server verifies Orders API is permitted to delegate;
- new token explicitly expresses subject and actor per profile;
- Billing API verifies the token and enforces its own tenant/object policy.

Do not invent `act` or `may_act` claims with arbitrary semantics without defining a profile and trust rules. If not implementing Token Exchange, use a dedicated service credential and explicitly record that the action was performed by the service rather than impersonating the user directly.

### 8.3. Preventing Confused Deputy

A broadly privileged service can be abused as a deputy by public endpoints. To mitigate risk:

- identify actor/service identity;
- bound audience and scope;
- check delegation permission by subject and resource;
- never trust a tenant ID self-declared by a service caller;
- audit actor and subject separately;
- never allow clients to pick arbitrary token-exchange subjects.

## 9. API Gateway and Backend Responsibilities

A Gateway can verify tokens before routing, but must not blur boundaries of responsibility.

A secure model:

- Gateway checks structure, size limits, token presence, rate limits, and may perform initial issuer/audience verification.
- Each backend API verifies tokens or receives identity context via a strongly authenticated internal channel with integrity protection that cannot be spoofed by clients.
- Backend validates audience/profile/tenant matching its own API.
- Gateway strips client-sent identity headers before adding internal headers.
- Backends reject direct requests from untrusted networks if relying on Gateway assertions.
- Network policies or mTLS protect gateway-to-backend traffic if required by architecture.

Do not trust headers such as `X-User-ID`, `X-Tenant-ID`, or `X-Roles` merely because they appear in a request. Clients can inject those headers themselves. When a gateway forwards identity, define an internal contract, authenticate the sender, and ensure clients cannot override it.

### 9.1. Gateway Must Not Turn One Token into a Multi-Audience Credential

If the gateway receives an Orders access token and calls Billing with that same token, Billing must reject it due to audience mismatch. The gateway must obtain a token with the right audience or use proper delegation/service credentials.

### 9.2. Gateway Bypass

If a backend has an exposed public route or reachable internal address, attackers can call it directly to bypass gateway checks. Testing must confirm backends are unreachable outside trusted paths or perform full verification themselves.

## 10. Data Constraints at the Storage Layer

API authorization must be reinforced with tenant-aware data access.

Every tenant-scoped record needs explicit tenant ownership. Example:

| Table/Aggregate | Key Identifier | Tenant Ownership |
| --- | --- | --- |
| Order | `order_id` | `tenant_id` |
| Invoice | `invoice_id` | `tenant_id` |
| Payment | `payment_id` | `tenant_id` and invoice link |
| Membership | `membership_id` | `tenant_id` + `subject_id` |
| Tenant setting | `setting_id` | `tenant_id` |

Every read/update/delete query must bind the tenant. Logical example:

~~~sql
SELECT order_id, status, total
FROM orders
WHERE order_id = :requested_order_id
  AND tenant_id = :authenticated_tenant_id;
~~~

This SQL is illustrative. `:authenticated_tenant_id` must come from the verified context, never directly from query parameters or request bodies.

When updating, check the tenant atomically in the same operation to avoid TOCTOU:

~~~sql
UPDATE orders
SET status = :new_status
WHERE order_id = :requested_order_id
  AND tenant_id = :authenticated_tenant_id;
~~~

Check the affected row count. If no matching record was updated, do not execute downstream side effects such as processing payments or emitting notifications.

Row-level security, isolated schemas/databases, or tenant-specific encryption keys may be added depending on isolation requirements. Regardless of the mechanism, the API must still authenticate the principal and check permissions before accessing data.

## 11. Per-API JWT Verification Flow

Each API enforces a concrete validation policy:

1. Limit token size and parse format per profile.
2. Select issuer from allowlist or registered configuration.
3. Retrieve keys from trusted JWKS/metadata for that issuer.
4. Select key by `kid` within the right issuer namespace.
5. Verify `alg` is on the allowlist and key type matches.
6. Verify signature or decrypt per profile.
7. Validate `iss` exactly.
8. Validate `aud` contains the current API's audience.
9. Validate `exp`, `nbf`, `iat`, and clock skew.
10. Validate `typ` and token profile.
11. Validate required claims such as `sub`, `client_id`, `tenant_id`, and scope.
12. Check revocation/membership version/sender constraints if required by policy.
13. Construct an immutable authenticated context for the request.
14. Enforce operation-level and object-level authorization.

Never use claims before signature and issuer trust are verified. If reading an unverified `iss` to pick a candidate issuer, use it only to look up a static allowlist; never fetch metadata from arbitrary URLs.

### 11.1. Different Token Profiles Must Use Separate Validators

| Token | Where Used | Why They Are Not Interchangeable |
| --- | --- | --- |
| Access Token | Audience-matching resource server | Grants permission to call APIs within scope/resource |
| ID Token | OIDC client | Proves authentication outcome to a client |
| Client Assertion | Authorization Server/token endpoint | Authenticates a client per profile |
| DPoP Proof | Accompanying DPoP-bound token requests | Proves possession and request binding |
| Service Token | Target API/service | Represents workload/client identity |

A JWT with a valid signature may have the wrong token type. Each endpoint must know which token type it expects and reject other token profiles.

## 12. Sample Authorization Decision Table

Use decision tables to eliminate implicit policies and turn rules directly into tests.

| Principal | API | Audience | Tenant Context | Scope/Role | Resource Tenant | Outcome |
| --- | --- | --- | --- | --- | --- | --- |
| Alice | Orders | Orders | Northwind | `orders:read` | Northwind | Allow |
| Alice | Orders | Orders | Northwind | `orders:read` | Fabrikam | Deny |
| Alice | Billing | Orders | Northwind | `billing:read` | Northwind | Deny: audience |
| Bob | Billing | Billing | Fabrikam | `billing:read` | Fabrikam | Allow |
| Carol | Admin | Admin | Northwind | `members:manage`, `tenant_admin` | Northwind | Allow per policy |
| Carol | Admin | Admin | Northwind | `members:manage`, `tenant_admin` | Fabrikam | Deny |
| Notification Worker | Orders | Orders | Northwind | `orders:read` | Northwind | Per workload policy |
| Notification Worker | Admin | Admin | Northwind | No admin scope | Northwind | Deny |

Authorization decisions must depend on all conditions combined. Never infer `Allow` from the scope column alone.

## 13. Exercise Datasets and Fixtures

Create minimum fixtures:

### 13.1. Issuer and Key Set

- Issuer A: `https://identity.example.test`.
- Key set contains two test public keys during rotation.
- Each key has a distinct `kid` and a private key used solely in the test signer.
- A simulated untrusted issuer to test rejection.
- Never reuse the same `kid` without issuer namespacing.

### 13.2. Users and Memberships

| Subject | Tenant | Membership | Role |
| --- | --- | --- | --- |
| `user-alice` | `tenant-northwind` | Active | `order_reader`, `order_creator` |
| `user-alice` | `tenant-fabrikam` | None | None |
| `user-bob` | `tenant-fabrikam` | Active | `order_reader`, `billing_reader` |
| `user-carol` | `tenant-northwind` | Active | `tenant_admin` |
| `user-carol` | `tenant-fabrikam` | None | None |

### 13.3. Resource Fixtures

| Resource ID | Type | Tenant |
| --- | --- | --- |
| `order-nw-001` | Order | `tenant-northwind` |
| `order-fk-001` | Order | `tenant-fabrikam` |
| `invoice-nw-001` | Invoice | `tenant-northwind` |
| `invoice-fk-001` | Invoice | `tenant-fabrikam` |

### 13.4. Token Fixtures to Create

Create at least these fixtures:

- Alice + Orders audience + Northwind tenant + `orders:read`;
- Alice + Billing audience + Northwind tenant + `billing:read` if policy permits;
- Bob + Billing audience + Fabrikam tenant + `billing:read`;
- Carol + Admin audience + Northwind tenant + `members:manage`;
- Notification Worker + Orders audience + workload scope;
- wrong-issuer token;
- wrong-audience token;
- token with a tenant claim whose membership is no longer active;
- wrong-profile token;
- token signed with a key not belonging to the issuer;
- expired token and revoked token.

Each fixture needs metadata detailing profile, issuer, audience, subject/client, tenant, scope, `kid`, algorithm, validity window, and expected result. Never include private keys or raw production credentials in fixtures.

## 14. Hands-On Tasks

### Task 1 — Diagram Trust Boundaries

Draw a diagram containing IdP, Gateway, the three APIs, worker, and data store. Mark on the diagram:

- where tokens are issued;
- where keys are trusted and cached;
- where tokens are verified;
- where tenant context is established;
- where authorization occurs;
- where data is isolated;
- service-to-service call paths.

**Deliverable:** diagram plus a paragraph explaining why each trust boundary exists.

### Task 2 — Write the Token Contract

Define the token profile and claims table:

- standard claims;
- custom claims;
- data types;
- authoritative source;
- audience;
- TTL;
- issuer;
- algorithm/key type;
- revocation rules;
- permitted receiving endpoints.

**Deliverable:** synthetic JSON fixture and contract table. Include only non-sensitive data in examples.

### Task 3 — Define Per-API Validation Policies

Create three separate policies:

- Orders accepts only access tokens with the Orders audience;
- Billing accepts only access tokens with the Billing audience;
- Admin accepts only access tokens with the Admin audience.

Each policy specifies issuer allowlist, algorithm, key source, profile, required claims, clock skew, and scope. Verify that sending a token to an API with a mismatched audience is rejected.

**Deliverable:** policy table and audience-isolation test results.

### Task 4 — Enforce Tenant Isolation

For Alice in Northwind:

- reading Northwind orders succeeds;
- reading Fabrikam orders is denied;
- changing tenant path parameter to Fabrikam is still denied;
- tampering `X-Tenant-ID` to Fabrikam is still denied;
- submitting `tenant_id=tenant-fabrikam` in the creation request body does not alter tenant ownership;
- database queries always filter by authenticated tenant context.

**Deliverable:** object-level policy, tenant-aware queries, and redacted test logs.

### Task 5 — Implement Delegated Service Calls

Orders needs to call Billing to retrieve an order's payment status. Design one of two approaches:

- token exchange/delegation with subject Alice, actor Orders API, audience Billing, and minimal scope;
- service credential for Orders API, where Billing verifies workload identity and policy allowing the service action.

Clarify whether the approach preserves user context. Billing must verify the token itself and check the invoice's tenant.

**Deliverable:** sequence diagram, token contract for delegated calls, and confused-deputy tests.

### Task 6 — Test Gateway and Backends

Attempt sending requests directly to backends, bypassing the Gateway. Try injecting `X-User-ID`, `X-Tenant-ID`, `X-Roles` headers from the client. Prove backends do not trust client-controlled headers.

**Deliverable:** network trust assumptions, header sanitization rules, and bypass test results.

### Task 7 — Handle Membership Changes and Key Rotation

Revoke Alice's membership in Northwind and rotate signing keys:

- determine how long old tokens remain acceptable;
- define how membership version or revocation state is updated;
- publish the new key before using it;
- maintain a bounded overlap;
- remove the old key per policy;
- invalidate caches across all nodes/regions;
- measure time from revoke/rotation until requests are rejected.

**Deliverable:** state transitions, TTL/revocation policy, and multi-node tests.

## 15. Mandatory Test Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| T01 | Alice calls Orders with valid issuer/audience/tenant/scope token | Allow |
| T02 | Alice uses Orders token to call Billing | Deny: audience mismatch |
| T03 | Token signed by untrusted issuer | Deny |
| T04 | Validly signed token with wrong `typ` | Deny |
| T05 | Alice reads Northwind order | Allow |
| T06 | Alice reads Fabrikam order | Deny or 404 per anti-enumeration policy |
| T07 | Alice tampers `X-Tenant-ID` to Fabrikam | Deny |
| T08 | Alice sends `tenant_id=tenant-fabrikam` in order creation body | Server assigns tenant from context or denies |
| T09 | Carol administers Northwind members | Allow |
| T10 | Carol uses Northwind `tenant_admin` role to administer Fabrikam | Deny |
| T11 | Notification Worker calls Admin endpoint | Deny |
| T12 | Client sends forged `X-User-ID` | Ignored or request rejected |
| T13 | Backend called directly bypassing Gateway | Cannot bypass trust boundary |
| T14 | Same `kid` appears in two issuers | Key lookup does not cross issuers |
| T15 | Token carries multi-API audience outside policy | Deny |
| T16 | Membership revoked after token issuance | Deny within committed SLA |
| T17 | Token signed with old key during valid overlap | Handled per rotation policy |
| T18 | Token signed with compromised/revoked key | Deny after invalidation deadline |
| T19 | Orders cache entry reused at Billing | No cross-audience/profile cache hit |
| T20 | Orders service delegates overly broad permissions | Deny per scope/actor policy |
| T21 | Token expired or before `nbf` | Deny |
| T22 | Valid request missing scope | 403 |
| T23 | Missing token or invalid signature | 401 |
| T24 | Two concurrent requests update tenant-scoped resource | No race crossing tenant boundary |

For each test, record fixture ID, endpoint, principal, audience, tenant context, expected result, actual result, reason code, and request ID. Never record raw JWTs, private keys, cookies, or secrets in test reports.

## 16. Distinguishing 401 and 403

A useful convention:

- **401 Unauthorized:** no valid credential, missing token, invalid signature, wrong issuer/audience/profile, or expired token.
- **403 Forbidden:** valid token, but principal lacks the scope/role or is not permitted to perform the action on the resource.
- **404 Not Found:** may be used instead of 403 when policy requires hiding the existence of another tenant's resources.

Never use status codes to leak whether a tenant or object exists. Response bodies should carry stable error codes without exposing claims or sensitive internal details.

## 17. Caching, Revocation, and Consistency in Multi-API Systems

If three APIs share a verification cache, the cache key must contain at least issuer, token profile, expected audience, policy/configuration version, and token fingerprint. Never use an Orders cache entry to admit a request at Billing.

If authorization decisions are cached, keys must reflect tenant, subject, action, resource, and policy version. When memberships or roles change, caches must be invalidated or expire within the SLA.

For multi-region setups:

- define the revocation store's consistency model;
- broadcast invalidation events to all APIs;
- include version/sequence numbers to protect against out-of-order events;
- provide TTL fallbacks if events are lost;
- measure end-to-end revocation latency;
- never treat a revocation service timeout as "not revoked".

If no online revocation mechanism exists, explicitly disclose that tokens may remain accepted until expiration. Never claim instant logout/revocation if the architecture does not guarantee it.

## 18. Observability and Auditing Without Leaking Tokens

Each API should record safe events:

- request ID;
- service/API alias;
- issuer alias;
- token profile;
- client alias;
- pseudonymized subject reference when needed;
- tenant reference per policy;
- audience;
- authorization decision;
- reason code;
- policy version;
- processing duration and region.

Never log raw JWTs, refresh tokens, cookies, private keys, or full claims. Never use tokens or `jti` as high-cardinality metric labels.

Audits should distinguish subject and actor in delegated calls. For instance, Alice is the subject while Orders API is the actor. That enables investigating service-initiated actions on behalf of users without identity ambiguity.

## 19. Acceptance Criteria

The exercise passes only with evidence for each item:

| Criterion | Evidence |
| --- | --- |
| Explicit issuer trust | Configured list of issuers and JWKS sources |
| API isolation | Audience matrix and cross-API token tests |
| Tenant isolation | Cross-tenant read/write tests and tenant-aware queries |
| Object authorization | IDOR and ownership tests |
| Client/service identity | Token contract and service-to-service tests |
| Delegation | Sequence diagram and actor/subject policy |
| Gateway/backend boundary | Bypass tests and header sanitization |
| Key lifecycle | Rotation/revocation tests |
| Membership lifecycle | Membership revocation tests and SLAs |
| Cache correctness | Cache namespacing and invalidation tests |
| Error handling | 401/403/404 rules |
| Privacy/observability | Log schema and proof of zero raw credentials |

Do not submit diagrams or prose alone. Repeatable executable tests or a test harness, synthetic fixtures, and clear results are required. Any policy exception must be documented as a design decision with an accountable owner.

## 20. Self-Assessment Questions

1. Why might a token with the right `iss` still be untrustworthy?
2. Why must a token with the Orders `aud` not be accepted at Billing?
3. What does `tenant_id` in a JWT prove, and what does it not prove?
4. Why is `orders:read` insufficient to read every order?
5. If Alice belongs to two tenants, who verifies tenant context during token issuance?
6. When membership is revoked, how are snapshot tokens handled?
7. Why do service-to-service calls need actor identities?
8. When should token exchange be used instead of service credentials?
9. Why can't the Gateway trust client-sent `X-Tenant-ID`?
10. If a backend can be called directly, how does the trust boundary change?
11. Which components must a cache key contain to avoid cross-API reuse?
12. When a key is compromised, which caches must invalidation reach?
13. Why must identical `kid` values across two issuers never share a key entry?
14. When the revocation service times out, why must you never assume a token is still active?
15. How do you measure latency from membership revocation until the last accepted request?

## 21. Advanced Extensions

After completing the baseline, choose one or more scenarios:

- **Multi-issuer federation:** add a second IdP, dedicated issuer and claim mappings, and test `kid` collisions and issuer confusion.
- **Stronger tenant isolation:** separate databases/schemas or encryption keys per tenant; evaluate operations and recovery.
- **Sender-constrained tokens:** add DPoP or mTLS-bound access tokens; test key binding and replay.
- **Token exchange:** add multi-hop delegated calls, bounding actor chains and scope attenuation.
- **Nested JWT/JWE:** nest encryption and signatures per profile; verify each layer and distinguish confidentiality from issuer authentication.
- **Regional failover:** simulate a broken revocation event link between two regions and measure stale acceptance.
- **Tenant migration:** move data between tenants while ensuring old tokens and caches retain no permissions on the source tenant.
- **Break-glass administration:** design a global administrator with dedicated issuer/role/policy, heightened auditing, and short lifetimes.

Each extension must include its corresponding threat model, policy, and tests. Never broaden privileges simply by adding a wider role or audience.

## 22. References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and registered claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): issuer, audience, algorithms, and token profile separation.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access token profile.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth 2.0 security practices.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegation and token exchange.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): querying token status.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained access tokens.
- [OWASP API Security Top 10](https://owasp.org/www-project-api-security/): especially Broken Object Level Authorization, Broken Authentication, and Broken Function Level Authorization.
- [OWASP Multi-Tenant Application Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html): tenant isolation principles in multi-tenant applications.

**Takeaway:** Secure multi-API or multi-tenant design requires simultaneously binding issuer, audience, token profile, client/actor, tenant context, and object ownership. A JWT provides issuer-signed evidence; resource servers must still verify trust, scope tokens to the right API, and enforce authorization at both action and resource levels. All service-to-service, gateway, caching, and revocation flows must preserve those boundaries.
