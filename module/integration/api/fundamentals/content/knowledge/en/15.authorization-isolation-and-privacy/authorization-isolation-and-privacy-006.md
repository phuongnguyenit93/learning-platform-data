# Distinguishing Application Permissions from Delegated User Permissions

## 1. An Application Calls an API: On Whose Behalf Is It Acting?

An enterprise runs an order management system, a portal for customer support agents, and a synchronization job with a shipping carrier. Both systems call `Orders API`, yet the intent and identity behind their requests differ:

- **A nightly sync job** automatically fetches orders eligible to send to the shipping carrier; no user is logged in when it runs.
- **A customer support agent** is signed into the portal and clicks to view details of a customer order.
- **A web application** calls a backend, which in turn calls another service to look up information needed for the agent's task.

If the API checks only that “the request carries a valid access token from a registered application,” the sync job may receive permission to view personal data beyond its needs, and the support app might read data on behalf of an agent who lacks permission for it.

The core issue is **distinguishing application permissions (application-only access) from delegated permissions when acting on behalf of a user (delegated access)**. Both patterns can use OAuth 2.0, yet **the subject of authority, grant mechanism, and resource-access conditions differ**.

This lesson belongs to the **Authorization, Data Isolation, and Privacy** chapter of the `INTEGRATION_API_FUNDAMENTALS` module. The module builds APIs as inter-system communication contracts covering request–response, HTTP, data, error codes, versioning, compatibility, security, reliability, and performance. Here, the contract must answer precisely: **who is calling, on behalf of whom, what may they do, on whose data, and where is proof of authority checked?**

After this lesson, you will be able to:

1. Distinguish workload/application identity, end-user identity, the acting party (*actor*), and the target resource.
2. Choose conceptually between **client credentials** and **authorization code with PKCE** OAuth flows.
3. Understand application tokens, delegated tokens, audience, scopes/roles/claims, and why you cannot infer semantics from claim names alone.
4. Design **on-behalf-of / token exchange** across APIs without forwarding tokens to the wrong audience.
5. Enforce authorization by **user, application, tenant, resource, and operation**, even when a token is valid.
6. Test `401`/`403`/`404` behavior, write audit logs, and protect personal data in integrations.

## 2. Separating Identity, Authentication, Delegation, and Authorization

Terms often confused with one another:

| Concept | Question Answered | Example |
|---|---|---|
| **Application/client identity** | Which application or workload is calling? | `shipping-sync` or `customer-support-web`. |
| **End-user identity** | Which end user is requesting the task? | Agent `user_17`. |
| **Authentication** | What proof confirms identity? | Verified token, authenticated session, mTLS client certificate. |
| **Delegation** | On whose behalf may the app act, and within what scope? | `customer-support-web` reading orders on behalf of `user_17`. |
| **Authorization** | Is this specific request permitted? | `user_17` may read `order_204` in their tenant. |
| **Consent/approval** | Who approved the application accessing the requested scope? | User or administrator approving the integration per policy. |
| **Resource ownership/isolation** | Which organization, customer, or entity owns the data? | `order_204` belongs to `tenant_9` and is assigned to support team A. |

A validly signed token does not answer all of these questions. A valid mTLS certificate authenticates a workload at the connection boundary, yet **does not prove who the end user is** or which tenant's invoices that workload may edit. A delegated user access token can identify the user and delegation scope, yet **does not prove the user has permission on every object with a valid ID**.

Key contract principle: **authenticating an identity is an input to the authorization decision, not the authorization decision itself**.

## 3. Application-Only Access: The Application Acts on Its Own

An application may run on a schedule, process queues, or exchange data with partners with **no user present**. For example, `shipping-sync` fetches ready-to-ship parcels every night and sends them to the carrier.

In this model:

- The caller authenticates as an **OAuth client / workload / service principal**.
- The system grants the **application** permission for a set of operations, e.g., `shipments.read.export` within approved tenants and partners.
- Never attach a real user or a “default user” to the request just to pass authorization checks.
- The server must enforce tenant, resource, business-state, and integration-scope policies **even when the request carries a valid application token**.

A request after token issuance might look like:

```http
GET /v1/tenants/tenant_9/shipments?status=READY&limit=50 HTTP/1.1
Host: api.example.test
Authorization: Bearer <application_access_token>
Accept: application/json
```

**An application must not pick tenants arbitrarily by editing the URL.** The API must verify the client is granted access to `tenant_9`; queries return only shipments the application is contracted to pass to the carrier.

### When Is It Appropriate?

- Automated synchronization between two systems.
- Background processing and scheduled tasks commissioned by an organization.
- Collecting separately authorized technical or operational statistics.
- Connecting a partner to a **defined subset of resources**, not all data.

### When Is It Inappropriate?

When an employee is acting and the outcome must depend directly on that employee's individual permissions, a broad application token must never serve as a shortcut replacing user checks. If a backend uses application-only credentials while serving a frontend, the backend must still **authenticate the user itself and enforce full per-user authorization**, or adopt a secure, auditable delegation mechanism. An application token never automatically carries user permissions.

## 4. Delegated Access: The Application Acts on Behalf of a User

Employee `user_17` signs into the support portal. The app wants to call `Orders API` to view orders the employee is allowed to handle. The app must not become a “superuser over all orders”; it may perform only actions **within the delegated scope and API policy**.

Example:

```http
GET /v1/orders/order_204 HTTP/1.1
Host: api.example.test
Authorization: Bearer <delegated_access_token>
Accept: application/json
```

To authorize this, the API must check at minimum:

1. The token was issued by a trusted issuer, targets `Orders API`, and is still valid.
2. The token/auth context accurately reflects **user `user_17`** and an identified client under system rules.
3. The delegated permission may be used for reading orders, not confused with permissions granted to background apps.
4. The user still has permission to read **`order_204`** based on relationships, roles, tenant, support team, and status.
5. The request is not attempting to read or probe another tenant's data.

**Delegation does not grant a user extra permissions.** A user authorized to read only Team A's orders cannot read Team B's orders merely because the app was granted `orders.read`.

### 4.1. Consent Does Not Open Every Resource

A user or administrator may approve an app's access to a category of data. That approval **must not exceed the user's actual permissions or resource policies**. For instance, `orders.read` expresses capability to request reading orders, while whether `order_204` can be read depends on permissions on that order itself.

### 4.2. No Consent Prompt on Every Request Does Not Mean No Delegation

A system may record prior consent, allow admin-granted org policies, or rely on an active login session. Do not assume only requests showing a consent dialog are delegated; classification depends on **grants, tokens, and identity system policies**.

## 5. Comparing Both Models Across the Same API

| Criterion | Application-Only | Delegated / On-Behalf-Of User |
|---|---|---|
| **Who is the acting subject?** | Application/workload acting under its own granted permissions | Application acting on behalf of an authenticated, delegating user |
| **Is a user interacting at call time?** | Not required | Usually a user is the source of delegation, though tasks may continue within grant/policy limits |
| **Typical permission basis** | App role, application scope, or partner policy | Delegated scope/grant + user permissions and resource policies |
| **Common OAuth flow** | Client credentials with confidential client | Authorization code with PKCE; backends may use token exchange/OBO |
| **Typical appropriate data** | Integration-approved resources in specific tenants | Resources the user is permitted to view/edit |
| **Can it call `/me`?** | Usually no end-user “me”; must define explicitly | Yes, if API resolves `me` from user subject |
| **Typical risks** | Overly broad app permissions; one leaked secret exposes wide data | Confused deputy, wrong-audience forwarding, user privilege escalation |
| **Required audit fields** | App identity, tenant, operation, resource, job/intent ID | App/actor identity, user subject, tenant, operation, resource |
| **Revocation/limits** | Remove grant/role/integration permission, rotate secret/cert | Revoke consent, scope, or user permissions; expire token/session per policy |

This table describes **common design patterns**, not mandatory claim names across all identity providers. Some platforms call app permissions *app roles*, others use *scopes* or custom policies. **Claim names alone do not determine permission type without an issuer/resource-server contract.**

## 6. OAuth 2.0 and OpenID Connect: Who Issues What?

To avoid design confusion, separate the roles:

- **Resource owner:** the party controlling resource access in the system model, usually the user in delegated flows.
- **Client:** the application requesting tokens to call APIs.
- **Authorization server (AS):** authenticates, decides token issuance per grant/policy, and issues tokens.
- **Resource server (RS):** the API validating tokens and enforcing authorization on requests.
- **Identity Provider / OIDC:** mechanism authenticating user identity and issuing ID tokens under OpenID Connect when deployed.

**OAuth 2.0 is primarily an authorization framework and does not turn every access token into proof of user login.** OpenID Connect adds a user-identity layer for clients, including ID tokens under OIDC rules.

### Access Tokens Differ from ID Tokens

| Artifact | Purpose | Must Not Be Mistaken For |
|---|---|---|
| **Access token** | Sent by client to intended API/resource server to request access | Proof of user login valid for any arbitrary API |
| **ID token (OIDC)** | Authentication event and user identity info for an OIDC client by audience/issuer | API authorization token; never use directly as a Bearer access token |
| **Refresh token** | Used at the authorization server to obtain new access tokens per grant/policy | Token sent directly to resource APIs |
| **Client credential** | Secret or key/certificate for the client to authenticate to the AS | Unconditional permission to access data |

If a backend API accepts an **ID token issued for a web client** as an access token merely because its signature verifies, it risks accepting the wrong audience and lacking authorization basis.

## 7. Client Credentials: Example Flow Without a User

In OAuth 2.0, `client_credentials` fits a **confidential client** capable of authenticating itself to request permissions for itself under AS policy. There is no end-user login or consent step on requests in this flow.

```mermaid
sequenceDiagram
    participant A as shipping-sync
    participant AS as Authorization Server
    participant API as Shipping API
    A->>AS: Token request grant_type=client_credentials
    AS->>AS: Authenticate client and check app grant
    AS-->>A: Access token for Shipping API
    A->>API: GET shipments + Bearer access token
    API->>API: Verify token + app identity + tenant/resource policy
    API-->>A: 200 authorized subset or policy error
```

An **illustrative** token request using client authentication configured with the AS:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client_authentication_value>

grant_type=client_credentials&scope=shipments.read.export
```

In practice, client authentication may use `private_key_jwt`, mTLS, or another suitable method; Basic examples discourage putting client secrets in docs, scripts, or logs. Which `scope` parameter values the AS accepts depends on policy.

An illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<opaque_access_token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "shipments.read.export"
}
```

The token value is illustrative only. Never assume every client credentials token has a user `sub`, or that every application token carries a `roles` claim. **Resource servers must know the issuer's token profile** to determine app identity, grant type, or permission type reliably.

### 7.1. Application Tokens Have No Real User

If an endpoint is defined as:

```text
GET /v1/me/orders
```

and `me` means “the current end user,” an application token lacks a user identity to resolve `me` validly. Reject with an appropriate error or build a dedicated endpoint for application operations:

```text
GET /v1/tenants/tenant_9/shipments
```

Even with a tenant-specific URI, the server **must check the application's permissions on that tenant**, never trusting that the client is authorized merely because it knows or guessed `tenant_9`.

## 8. Authorization Code + PKCE: Example Delegated User Flow

For applications needing permissions under a user's identity, **authorization code with PKCE** is a common choice. The user is sent to the authorization server to authenticate and complete the appropriate authorization flow. The client receives an authorization code and exchanges it for an access token for the resource server.

```mermaid
sequenceDiagram
    participant U as User
    participant C as Support App
    participant AS as Authorization Server
    participant API as Orders API
    U->>C: Choose to view order
    C->>AS: Authorization request + PKCE challenge
    AS->>U: Authenticate and process consent/policy
    AS-->>C: Authorization code to registered redirect URI
    C->>AS: Exchange code + PKCE verifier (+ client auth if required)
    AS-->>C: Access token for Orders API
    C->>API: GET /orders/order_204 + access token
    API->>API: Verify token, app context, user, scope, object/tenant policy
    API-->>C: Return order if allowed; otherwise deny
```

**PKCE** binds code redemption to the client that initiated the flow, reducing risks from intercepted codes. PKCE **does not decide which orders a user may read**; that remains the API's authorization job.

In the API request:

```http
GET /v1/orders/order_204 HTTP/1.1
Host: api.example.test
Authorization: Bearer <delegated_access_token>
Accept: application/json
```

The API must not rely on a `userId` in a client-sent URL; it must bind the verified user subject from the token or session to resource policies.

### 8.1. Public Clients, Confidential Clients, and Backends

An SPA or native app cannot protect a client secret like a backend. Never embed a **hardcoded client secret in frontend/mobile code** to pretend to be a confidential client. With a backend-for-frontend, the backend can manage sessions/cookies, tokens, and callbacks securely; never assume all OAuth tokens belong in browser storage.

The contract across AS, client, and API must cover redirect URIs, PKCE, state/CSRF protection, token audience, and token protection suited to the client type.

## 9. Claims, Scopes, Roles, and Audience: Read Tokens per Contract

Some systems issue **JWT access tokens**, though not every OAuth access token is a JWT; **opaque tokens** with introspection or designated infrastructure verification may be used instead.

A **simulated JWT payload for explaining fields** (not a real token, unsigned):

```json
{
  "iss": "https://auth.example.test",
  "aud": "https://api.example.test/orders",
  "sub": "user_17",
  "client_id": "customer-support-web",
  "scope": "orders.read",
  "exp": 1795770000,
  "iat": 1795769100,
  "tenant_id": "tenant_9"
}
```

This is an **illustrative profile agreed upon by issuer and resource server**. Do not assume every provider includes `client_id` or `tenant_id` with these exact names, or that `sub` always denotes a user in application-only tokens. Claims such as `scp`, `roles`, `azp`, and `act` vary by product/profile and require checking specific issuer documentation and verification policies.

| Field | What to Verify | Common Pitfall |
|---|---|---|
| `iss` | Issuer in trusted set | Accepting tokens from any tenant/issuer. |
| `aud` | Token targets the receiving API | Accepting API A's token at API B. |
| `exp`/`nbf` | Valid time window | Decoding payload without verifying timestamps. |
| `sub` | Subject per token/issuer profile | Assuming it is always a human user across grants. |
| `client_id` or equivalent client identity | Identified application per issuer rules | Treating client ID as a secret or access grant. |
| `scope`/`roles` | Granted permissions per API/issuer semantics | Inferring app-only vs. delegated solely from claim name. |
| Tenant claim or tenant context | Organizational scope from trusted source | Trusting client-supplied path/query tenant. |
| `act`/actor metadata if supported | Party acting on behalf of subject in token exchange | Treating any token with an actor as free to impersonate users. |

### 9.1. Token Verification Must Match the Profile

A resource server receiving JWTs must verify **signature, allowed algorithms, issuer, audience, expiration, keys, token type, and applicable constraints**—preventing algorithm confusion, token substitution, and trusting unverified claims. For opaque tokens, use the designated introspection/authorization mechanism rather than trying to decode them as JWTs.

**An access token issued for Orders API is not automatically valid for Inventory API** just because both share an identity provider. Never ignore `aud` for “easier integration.”

### 9.2. Scope Is Usually One Condition, Not Complete Authority

For example, `orders.read` may mean the client can request reading orders, **not that it can read every order**. Final decisions still depend on organization, user roles, relationships to the order, and per-resource policies.

### 9.3. App Roles and Delegated Scopes Must Be Separated by Policy

Two illustrative permissions:

```text
Delegated scope: orders.read.own
Application role: orders.sync.export
```

The API must reject application-only tokens on user-bound `orders.read.own` endpoints, and reject under-privileged user tokens on application-integration endpoints. Both permission classes must be **distinguished via trusted tokens/grants and policies**, not just because the permission strings look different.

## 10. Effective Permission Is the Product of Many Conditions, Not One Claim

A useful mental model:

```text
ALLOW(request)
  = valid identity/token
  AND right permission type (app-only or delegated)
  AND permission to execute operation
  AND client/workload permitted
  AND subject/tenant permitted
  AND specific resource permitted
  AND current business conditions and policies satisfied
```

This is a **conceptual model**, not a mandatory OAuth algorithm. Organizations may use RBAC, ABAC, ReBAC, or policy engines per architecture, provided every relevant condition is evaluated.

Example of an agent assigned to support group `team_A`:

```text
Valid delegated token, scope orders.read
User belongs to team_A
order_204 belongs to team_B
→ DENY, even though scope orders.read is present
```

An app `shipping-sync`:

```text
Valid application-only token, role shipments.export
Application only connected to tenant_9
Request targets tenant_10
→ DENY, even though role shipments.export is present
```

A system may also require the object to be in `READY` status before exporting to a carrier. **Authorization and business conditions may both need checking.**

## 11. On-Behalf-Of Across Multiple Services: Do Not Forward Tokens Blindly

A request may flow through:

```text
User → Support Web → Support Backend → Orders API → Billing API
```

Support Backend receives an access token meant for itself, yet needs to call Orders API while preserving `user_17`'s context. Simply forwarding the old token to Orders can violate **audience**, mismatch permission scopes, or hand an overly broad credential to another service.

A standardized option is **OAuth 2.0 Token Exchange (RFC 8693)**, or an equivalent **on-behalf-of (OBO)** pattern supported by the identity platform:

1. Backend verifies the request and user context from a trusted source.
2. Backend authenticates its own **workload** with the authorization server per policy.
3. Backend requests a new token **targeted to Orders API**, carrying required delegated subject/actor info and no broader permissions than permitted.
4. Authorization server checks grant, client, subject, audience, and policy.
5. Orders API verifies the new token and enforces per-resource permissions.
6. If Orders must call Billing, a corresponding token/delegation step for the **Billing audience** is needed rather than reusing the Orders token.

### Conceptual Sequence

```mermaid
sequenceDiagram
    participant U as user_17
    participant B as Support Backend
    participant AS as Authorization Server
    participant O as Orders API
    U->>B: Request to view order_204 via valid session/token
    B->>B: Authenticate user and client context
    B->>AS: Token exchange/OBO, subject token + client authentication
    AS->>AS: Check grant, actor, audience, policy
    AS-->>B: New token for Orders API
    B->>O: GET /orders/order_204 + new token
    O->>O: Verify token + user/app/tenant/object policy
    O-->>B: 200 if allowed; else 403/404 per policy
    B-->>U: Return only data permitted for display
```

**Not every OAuth provider supports RFC 8693 or uses the exact term “on-behalf-of.”** Read and document your provider's contract. Token exchange does not create new permissions; it must stay bounded by specific grants, issuers, and target audiences.

### 11.1. Subject and Actor Are Two Distinct Roles

In delegation models, **subject** can be the represented user; **actor** is the calling application or service. Systems supporting token exchange may use claims such as `act` under an appropriate profile to represent this role.

Illustrative example:

```json
{
  "iss": "https://auth.example.test",
  "aud": "https://api.example.test/orders",
  "sub": "user_17",
  "scope": "orders.read",
  "act": {
    "sub": "support-backend"
  },
  "tenant_id": "tenant_9"
}
```

This is **neither a signed token nor a mandatory schema for every AS**. Whether `act` exists, what each field means, and how Orders verifies it must follow the accepted token profile. **Never accept self-declared actors in JSON bodies or HTTP headers as proof of delegation.**

### 11.2. Distinguish Delegation from Impersonation

**Delegation** allows an application to perform granted actions **on behalf of** a user within defined boundaries. **Impersonation** usually describes a system acting as if it were the user directly, risking hiding the real actor if left uncontrolled.

When designing, record **both the user and the acting application**, along with business purpose and permissions used. Never let admins or support “pick any `userId`” in a header to assume user privileges without controlled authorization and auditing.

## 12. Confused Deputy: Over-Privileged Applications Being Misused

A **confused deputy** occurs when a privileged component is induced by another party into misusing its authority. This risk is acute when a backend uses an application-only token allowed to read all orders to serve every user request.

Flawed example:

```text
user_17 calls GET /support/orders/order_999
Support Backend skips checking user_17's permission on order_999
Support Backend uses an app token with orders.read.all
Orders API returns order_999
Support Backend sends data to user_17
```

Technically, every hop held a valid token. Yet **the overall authorization decision failed**.

Solutions:

- Avoid using an app-wide token simply to substitute for user permissions when a task requires user context.
- If broad backend credentials are unavoidable, the backend must enforce **full, auditable object-level authorization**, never trusting UI/URLs alone.
- Prefer tokens scoped to the exact API, audience, permissions, and user/actor context whenever feasible.
- Separate application-only endpoints from delegated endpoints when permissions differ fundamentally.
- Restrict returned data, scope queries by tenant, and omit fields unnecessary for the task.
- Audit both user and actor so you know which app exercised which permissions.

**No “successful authentication at one hop” ever replaces final resource-level authorization.**

## 13. Tenant Isolation and Object-Level Authorization

Two tenants, `tenant_9` and `tenant_10`, may share an API and identity provider. A valid token for a user in `tenant_9` does not authorize access to `tenant_10` data.

Example:

```http
GET /v1/tenants/tenant_10/orders/order_999 HTTP/1.1
Host: api.example.test
Authorization: Bearer <valid_token_for_tenant_9>
```

The API must verify:

1. Is the token/grant valid for the API and operation type?
2. Is the caller permitted to access `tenant_10` per trusted source?
3. Does `order_999` actually belong to the permitted tenant scope?
4. Does the user/application have permission on **that specific object**?
5. Are owner/team/role relationships still active?

### Common Mistake: Verify Token Then Query by ID Alone

```text
SELECT * FROM orders WHERE id = :orderId
```

If the application layer checks only the access token without constraining tenant and object permissions, this is **Broken Object Level Authorization (BOLA)**. Unpredictable IDs only hinder random guessing; **they are not access authorization**.

Better practice is binding queries/decisions directly to the verified scope:

```sql
-- Pseudocode: illustrates mindset, not a complete permission policy
SELECT id, status, customer_id
FROM orders
WHERE id = :orderId
  AND tenant_id = :authorizedTenant;
```

If permissions also depend on support teams, owners, or sensitivity levels, check those relationships too. **Never trust client-supplied `authorizedTenant`**; derive it from verified token/context and authoritative policy.

### 13.1. Collections Must Also Be Isolated Before Pagination

A list query must not fetch 20 records system-wide and filter down to 3 permitted items. Tenant/permission predicates must run **before sorting, paginating, counting, and responding**; otherwise metadata or ordering can leak cross-tenant info.

### 13.2. Every Access Path Needs Authorization

Not just `GET /orders/{id}`, but also:

- `GET /orders?customerId=...` or search by email.
- `GET /orders/{id}/attachments/{attachmentId}` and file downloads.
- `PATCH /orders/{id}`, `POST /orders/{id}/cancel`.
- Export endpoints, webhook subscriptions, batch queries, and operation statuses.
- Caches/CDNs, signed download URLs, and read models/indexes.
- Child resources referenced from an order.

Permission on a parent resource does not imply permission on every linked resource unless allowed by contract.

## 14. `/me` Endpoints Only Make Sense with a Delegated User

An API might expose:

```text
GET /v1/me/profile
GET /v1/me/orders
```

With delegated tokens, `me` resolves server-side from the **verified user subject**, not from a client-passed `userId`. With application-only tokens, where no user exists, such endpoints must define clear behavior (typically denying or unsupported).

A separate integration endpoint might be:

```text
GET /v1/tenants/{tenantId}/orders
```

Yet an application-only token still does not automatically read arbitrary tenants. Authorization must verify **the application's grant** and tenant association scope.

**Never silently fall back to the “first user,” an admin account, or a fake service-account user** to turn an application-only call into a delegated one. That corrupts audit trails and risks privilege escalation.

## 15. Function-Level vs. Object-Level Permissions

Two common API security flaws:

- **Broken Function Level Authorization (BFLA):** caller lacks permission for an operation such as `POST /v1/admin/refunds`, yet the API only checks login status.
- **Broken Object Level Authorization (BOLA):** caller may use `GET /v1/orders/{id}` yet is forbidden from reading **a specific `orderId`**.

Examples:

| Request | What Must Be Checked |
|---|---|
| `GET /v1/orders/order_204` | Permission to read orders and permission on `order_204`. |
| `POST /v1/orders/order_204/refund-requests` | Permission to request refunds by role, state, and specific order. |
| `PATCH /v1/customers/c_17` | Permission to update customer `c_17` and **permitted editable fields**. |
| `GET /v1/reports/export` | Permission to run exports and permission over the **entire exported dataset**. |
| `GET /v1/admin/audit` | Admin/auditor permissions, not merely a valid app token. |

Never permit POST/PATCH solely on `scope=write`: always check resource, field, context, and business constraints.

### Sensitive Data Requires Field-Level Authorization

A user allowed to see order status may lack permission to see delivery addresses or full payment details. API **projections/filters** must also be controlled; hiding a field in the UI does not stop another client from requesting `fields=paymentDetails`.

## 16. Consent, Admin Approval, and Least Privilege

Consent/approval is part of granting client permissions, yet it does not guarantee every future operation is lawful, appropriate, or still permitted.

A sound authorization-granting flow should:

- Clearly explain **which application** asks for access, **what type of permission**, and **which data sources**.
- Distinguish **application-wide permissions** from **delegated user permissions** in UIs, docs, and audits.
- Avoid requesting overly broad permissions like “read all data across all tenants” just to power one order-viewing screen.
- Define who may approve: end user, tenant admin, or system governor.
- Allow narrowing or revoking grants when integrations no longer need them.
- Monitor which apps still hold broad permissions and plan reductions.

A user consenting for an app to read their own orders **does not** grant the app access to every customer in the tenant; and an admin granting an app access **does not** mean the app should display all of that data to every end user.

### 16.1. Minimal, Task-Oriented Scopes

Instead of a blanket `all.write` permission across integrations, split into:

```text
orders.read.assigned
orders.export.for-shipping
orders.refund.request
orders.refund.approve
```

These are **illustrative permission names**, not a standard OAuth catalog. Permissions should map to meaningful tasks and be evaluated alongside roles, tenants, and resources.

### 16.2. Permissions Can Change After Token Issuance

Users may change teams, get locked, lose permissions, or revoke consent; apps may also lose integration grants. **An unexpired access token does not guarantee past policies still hold.**

Systems must weigh token lifetimes, revalidation for sensitive actions, introspection/revocation, policy cache TTLs, revocation events, and behavior during identity-provider outages. Appropriate check depth depends on risk and operational constraints.

## 17. User-Initiated Background Jobs: Which Permissions Apply Later?

A user clicks “Export customer report” and the API returns `202 Accepted`. A worker runs minutes later after the user closed the browser.

Two very different designs:

**A. Long-lived delegated task:** Continuation relies on a grant/context permitted to persist by policy. Workers must handle expiration, revocation, refresh paths/retention, and data permissions at execution time as committed—never simply storing raw access tokens forever in a queue.

**B. Task approved as an application job:** After verifying the user may initiate the export, the system creates an **operation resource** capturing purpose, data scope, tenant, initiating subject, and policy. The worker executes under an app identity using **the job's granted scope**, without broadening the dataset.

Neither option fits every case universally. For sensitive reports, clarify: **are permissions checked at initiation, when reading data, when downloading the file, or at all of those points?** If the user loses access mid-process, must the job abort or restrict output?

Example operation resource:

```json
{
  "operationId": "op_901",
  "initiatedByUserId": "user_17",
  "executedByApplication": "report-worker",
  "tenantId": "tenant_9",
  "purpose": "CUSTOMER_SUPPORT_EXPORT",
  "requestedScope": {
    "teamId": "team_A",
    "createdBefore": "2026-12-01T00:00:00Z"
  },
  "status": "PENDING"
}
```

Fields are **illustrative**. Clients must never set `executedByApplication` or `tenantId` as authority proof; the server establishes them from trusted context and records access-control decisions.

## 18. Authorization in Caches, Exports, and Data Sharing

A delegated token can cause `GET /v1/orders` to return different datasets per user/tenant. If a shared cache uses a key that ignores permissions, User A's data can be served to User B.

Requirements:

1. Enforce authorization **before generating responses** and before calculating `totalCount`/pagination.
2. Publish appropriate `Cache-Control`, such as `private` or `no-store` for sensitive data.
3. Manage cache keys/`Vary` and responses carrying `Authorization` per RFC 9111; never assume every CDN respects policy if misconfigured.
4. Avoid putting tokens or PII in URLs and logs.
5. For exports, **authorize both job-status and download endpoints**, not only export creation.
6. Treat timed signed URLs as leakable capabilities; enforce TTL, method, resource, and policy conditions.
7. When user/app permissions are revoked, specify how active links, caches, and download permissions are invalidated.

An application-only integration permitted to export shipments does not gain access to every source customer record or every order attachment. **Data minimization** protects data and saves bandwidth.

## 19. Privacy: Valid Read Access Still Needs Purpose Limitation

A service may hold valid permission to process orders, yet **copying data to another system** must still align with purpose and data policies.

Questions to ask:

- Which fields does the recipient genuinely need to complete the task?
- Can `shippingAddress` be sent without unnecessary email/phone numbers?
- How long may data be retained, who may read it, and via what process is it deleted?
- When a user revokes access or a company ends an integration, is there a mechanism to stop syncing and handle copied data?
- Must we audit which user/app viewed or exported data?
- When logging, must personal data be encrypted, masked, or stripped?
- If data spans multiple tenants or jurisdictions, what are the exact residency and storage policies?

These are design questions, not legal advice for regional privacy regulations. **Having a valid token is not a license to use data for any purpose.**

### Shipping Partner Example

A shipping partner may need `recipientName`, address, delivery contact info, parcel ID, and status. It usually **does not need** internal customer support notes, fraud-prevention data, or payment history. Design a partner-specific representation around minimal requirements rather than sending raw internal order JSON.

## 20. HTTP Error Contract: Authentication Differs from Authorization

### 20.1. Distinguishing `401` and `403`

- **`401 Unauthorized`** applies when the request lacks valid authentication credentials for the resource. Despite its name, it relates to an **authentication challenge**, and the response should include an appropriate `WWW-Authenticate` header.
- **`403 Forbidden`** means the server understands the request yet refuses to fulfill it—for instance, an authenticated caller lacks permission for the operation/resource.
- **`404 Not Found`** may be used by policy to **avoid disclosing the existence** of a forbidden resource, provided behavior is consistent and does not leak data through other responses.

Rejection due to an invalid access token (Bearer example):

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
```

Authenticated request lacking permission to read an order:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/insufficient-access",
  "title": "Access denied",
  "status": 403,
  "detail": "The caller is not permitted to access this resource."
}
```

`application/problem+json` per RFC 9457 provides structured error descriptions. **Never return overly specific reasons like “order belongs to secret tenant X”** to callers unauthorized to know.

### 20.2. Not Every OAuth Error Produces an HTTP Response from the API

If two services use mTLS and the TLS handshake fails due to a bad or expired certificate, the request may **never reach the HTTP layer** to return `401` or `403`. A gateway may return another upstream error depending on topology. Distinguish transport/connection failures, token errors, authorization errors, and business errors.

### 20.3. When Permissions Can Change

A client receiving `403` should not retry thousands of times merely because its token has not expired. Check whether the user lacks a role, the app lacks a grant, the object is out of scope, or policy changed. For `401` caused by an expired token, the client may request a fresh token via the supported flow, yet **never** treat token refresh as a way around `403`.

## 21. Decision Model for a Request

```mermaid
flowchart TD
    A[API receives request] --> B{Channel and token valid for API?}
    B -- No --> C[Block: TLS error or 401 per layer]
    B -- Yes --> D[Classify credential and trusted principal]
    D --> E{Application-only or delegated?}
    E -- Application-only --> F[Check app role/grant and app policy]
    E -- Delegated --> G[Check client, user subject, and delegated permission]
    F --> H[Check tenant/resource/operation]
    G --> H
    H --> I{Object, field, state, and purpose valid?}
    I -- No --> J[403/404 or appropriate business error]
    I -- Yes --> K[Apply data minimization and execute]
    K --> L[Audit actor, subject, tenant, resource, result]
    L --> M[Return response per HTTP contract]
```

This diagram does not replace a policy engine or a specific IAM product. Its purpose is helping implementers **avoid skipping a boundary** when tokens cross multiple services.

## 22. Auditing: Who Acted, on Whose Behalf, and What Happened?

Useful logs for sensitive operations distinguish:

| Audit Field | Role |
|---|---|
| `requestId` / trace ID | Links hops for investigation. |
| `applicationId` / verified actor | Service or client directly executing the call. |
| `userSubject` if delegated | Represented user. |
| `grantType` / permission kind | Application-only vs. delegated from a trusted source. |
| `tenantId` | Authorized organizational scope. |
| `resourceType`/`resourceId` | Object read or modified. |
| `action`/`method` | Business or HTTP operation. |
| `authorizationDecision` | Allow/deny and relevant policy/version if appropriate. |
| `eventTime` and `result` | Timestamp and resolved outcome. |

An **illustrative** record (not a mandatory schema):

```json
{
  "requestId": "req_501",
  "applicationId": "customer-support-web",
  "userSubject": "user_17",
  "permissionKind": "DELEGATED",
  "tenantId": "tenant_9",
  "action": "orders.read",
  "resourceId": "order_204",
  "authorizationDecision": "ALLOW",
  "policyVersion": "policy-v12"
}
```

**Never write raw bearer tokens, refresh tokens, client secrets, private-key certificates, or full personal payloads** to audit logs. Audit trustworthiness also depends on tamper resistance, viewing permissions, retention, and proper retrieval workflows.

For an application-only request without a user, record `userSubject: null` or omit the field per schema—**never invent a fake `userId`**. With OBO, recording both **actor** and **subject** helps catch services misusing permissions.

## 23. Compatibility When Changing Permission Types

Security changes can **break contracts** even when URIs, JSON schemas, and HTTP methods stay identical.

Examples:

- An endpoint previously accepted application-only tokens and now requires delegated tokens: legacy background jobs break.
- Scope `orders.read` previously covered all teams and now covers only assigned orders: clients see fewer items or `403`.
- An API changes token audience or issuer: old tokens are rejected.
- User subjects migrate from internal IDs to an external namespace: user mappings must be preserved.
- Tenant was previously taken from the path and now comes from grants with cross-checking: clients passing the wrong tenant fail.
- A new application role is required for exports: approvals/grants must be updated in a planned rollout.

**Never solve compatibility problems by temporarily disabling permission checks.** Instead, publish migrations, new permissions, transition windows, warnings, and test both old-client/new-server and new-client/old-server combinations.

When preserving compatibility, allow legacy behavior only under a clear, scoped, time-boxed policy—avoid “granting every scope to every app” just to reduce support tickets.

## 24. Authorization Contract Test Matrix

Do not test only “valid token returns 200”; test **right token type, right subject, tenant, operation, and returned data**.

| Scenario | Expected Outcome |
|---|---|
| Application-only token with valid grant for `tenant_9` | Accesses only granted resources in `tenant_9`. |
| Application-only token calls delegated-only `/me` endpoint | Rejected per contract; no fallback default user assigned. |
| Delegated `user_17` token reads assigned order | Succeeds if scopes, app, and object policy align. |
| Delegated `user_17` token reads `user_18`'s unauthorized order | `403`/`404` per policy, zero leaked data. |
| Delegated token with read scope calls POST edit | Denied for missing operation permission. |
| App token with export role attempts PATCH on sensitive fields | Denied per operation/field policy. |
| Valid signature, wrong `aud` | Rejected; never accepts another API's token. |
| Wrong issuer, expired, not-yet-valid, or tampered token | Authentication rejected. |
| ID token sent instead of access token | Rejected per token profile; login proof is not API authorization. |
| Token has scope, path tenant differs from grant | Denied; editing URI cannot expand scope. |
| App has broad grant, user lacks object permission | Delegated request denied; never falls back to app token to bypass. |
| Backend forwards API A token to API B | B rejects wrong audience; use OBO/token exchange per contract. |
| Self-declared `X-User-Id` or `X-Actor` headers | Cannot override verified user/actor. |
| User loses permission after token issuance | Follows published revalidation/revocation policy. |
| Token lacks delegated grant even though user is admin | Does not bypass grant requirement if API requires both. |
| Multi-tenant collection list | Returns items and counts strictly within scope before pagination. |
| Fields/projection containing secret info | Unauthorized fields never returned. |
| Batch/export covering multiple resources | Enforces permissions across entire set and reports per contract. |
| GET operation status or download another user's export | Never leaks status, URL, or unauthorized data. |
| Same URI called with app token vs. user token | Dataset and decision match each permission model. |
| `401` without valid credentials | Includes proper challenge; not confused with `403`. |
| `403` with valid token lacking permission | No tight-loop retries or leaked secret object existence. |
| OBO audit | Captures verified user subject and actor without logging raw tokens. |

### Testing in a Test Environment

Use two credential sets **issued by the test environment**:

```bash
# Request by background integration application
curl -i --max-time 10 \
  -H 'Authorization: Bearer <test_app_access_token>' \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/tenants/tenant_9/shipments?limit=10'

# Delegated request for a test user
curl -i --max-time 10 \
  -H 'Authorization: Bearer <test_delegated_access_token>' \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/me/orders?limit=10'
```

`example.test` is an illustrative domain. Never place production tokens in docs, shell history, or shared screens. Test assertions must verify **returned IDs/tenants and fields**, not only status `200`.

Especially, swap the tokens: send the app token to `/me` and the delegated token to an application-only endpoint, confirming **there is no silent privilege escalation or context switching**.

## 25. Scenario Exercise: Support Portal and Shipping Sync Service

An enterprise has three components:

- `Support Portal`: employees sign in and look up their team's orders.
- `Shipping Sync`: background job sending parcel info to a partner every 5 minutes.
- `Orders API`: authoritative source for orders and customer data.

Intended policy:

- Employee `user_17` belongs to `tenant_9`, team `team_A`, and may read only orders assigned to that team.
- `Shipping Sync` holds app grant `shipments.export` for `tenant_9`, receiving only info required for delivery.
- The shipping partner must not see payment totals, support notes, or refund history.
- Another backend uses a very broad application-only token to call Orders on users' behalf without checking the user's permission on the specific order.
- An app forwards Support Backend's token to Orders API even though its audience is Support Backend.
- When a user triggers an export and logs out, the worker runs 10 minutes later.
- A team proposes passing `userId`/`actor` via client-supplied `X-User-Id` and `X-Actor` headers.

**Questions:**

1. Should `Shipping Sync` use application-only or delegated access? Why?
2. Which model should `Support Portal` use to preserve per-employee permissions?
3. Why is app grant `shipments.export` insufficient to export shipments for `tenant_10`?
4. Why can a request with scope `orders.read` still be denied when reading a Team B order?
5. How must a token with audience Support Backend be handled before calling Orders API?
6. What is the confused deputy risk in the backend using an app-wide token, and what steps are missing?
7. Which fields can go to the shipping partner? Which should be stripped for data minimization?
8. Under which models can the export continue after the user logs out, and when should permissions be checked?
9. Can client-sent `X-User-Id` prove the user? What design is needed instead?
10. Propose a contract test suite covering application, user, tenant, object, field, audience, and audit.

### Solution Hints

- **(1)** `Shipping Sync` fits application-only because it runs automatically with no user present; the grant must constrain tenant, shipment types, and shared fields.
- **(2)** `Support Portal` should use delegated access or a backend enforcing full user permissions, never treating an app-wide token as proof every employee can see all orders.
- **(3)** Roles/scopes do not establish tenants; the server verifies app-to-tenant grants and target resources.
- **(4)** Scope expresses capability to request reads, while object permissions and team assignments can still deny access.
- **(5)** Never forward a wrong-`aud` token; use OBO/token exchange or issue an Orders-targeted token per issuer policy.
- **(6)** The backend's broad privileges get abused to fetch someone else's order. Authenticate the user, enforce object/tenant authorization, and consider audience-scoped delegated tokens.
- **(7)** Send only delivery-relevant fields such as recipient address, parcel ID, and delivery status; strip payment history, unnecessary internal notes, and fraud data.
- **(8)** Either maintain a policy-permitted delegated grant or create an approved job executed under the job's own scoped permissions; define revocation, revalidation timing, and download permissions.
- **(9)** No. Self-declared headers cannot replace verified user/actor proof; trust identity metadata only when set by a verified component inside the trust boundary.
- **(10)** Test valid/invalid app and delegated tokens, wrong tenants, wrong audiences, out-of-scope object reads, forbidden fields, unauthorized exports, mid-job revocation, and subject–actor auditing.

**Extension exercise:** Draw a permission matrix with rows `Support Portal (delegated user_17)`, `Shipping Sync (application-only)`, and `Report Worker (job context)`; and columns `GET /me/orders`, `GET /tenant_9/shipments`, `GET /tenant_10/shipments`, `POST /orders/{id}/refund`, and `GET /reports/{id}/download`. Explain every ALLOW/DENY decision using subject, actor, scope, tenant, object, and business purpose.

## 26. Pre-Deployment Checklist for APIs with Both Permission Types

- [ ] Clearly distinguish **application-only** vs. **delegated** on every endpoint and task.
- [ ] Authenticated identities exist for clients/workloads and for user subjects under delegation.
- [ ] Resource servers verify issuer, audience, token type/profile, expiry, and permissions against trusted configuration.
- [ ] **ID tokens** are never accepted as API access tokens.
- [ ] Permission type is never inferred solely from `roles` or `scope` names without an issuer profile.
- [ ] Grants follow least privilege, separating app permissions from delegated permissions.
- [ ] Authorization covers **tenant, object, function, field, and business state**.
- [ ] App tokens are never implicitly treated as user tokens or allowed to invoke `/me` as a fake user.
- [ ] OBO/token exchange mints a new token with the right audience; old tokens are never forwarded blindly.
- [ ] Client-supplied `X-User-Id`, `X-Actor`, or proxy metadata are never trusted.
- [ ] Protections prevent confused deputy flaws and stop app-wide privileges from bypassing user checks.
- [ ] Consent/admin approval, revocation, and token lifetimes have clear handling paths.
- [ ] Background job permissions are defined at creation, execution, and result download per policy.
- [ ] Collections, pagination, exports, signed URLs, and CDNs/caches never leak data across tenants/users.
- [ ] Responses include only fields needed for the authorized purpose.
- [ ] Audit logs record subject, actor, app identity, tenant, resource, and outcome without leaking raw tokens.
- [ ] `401`/`403`/`404` are clearly separated, with no bypasses added for compatibility.
- [ ] Contract tests cover wrong-audience tokens, cross-tenant access, BOLA/BFLA, delegated/app-only, and permission revocation.

## 27. Summary

**Application permissions and delegated user permissions are two distinct authorization models.** Application-only access lets a workload perform tasks under permissions granted to **the application itself**, suited for sync and background tasks. Delegated access lets a client act **on behalf of a user**, valid only when both the grant and the user's actual tenant, object, and operation permissions hold.

OAuth provides grants, tokens, scopes, and token exchange/OBO mechanisms to carry context, yet **no access token replaces data-level authorization decisions**. When designing an API contract, define clearly *which app is calling, which user (if any) is represented, which API the token targets, what kind of permission applies, who owns the resource, and what purpose governs the data*. Proper authorization also requires data minimization, auditing, revocation handling, and multi-hop testing—never turning application privileges into a shortcut to read someone else's data.

**References:** [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749) (grants, client credentials, authorization code); [RFC 7636 — PKCE](https://www.rfc-editor.org/rfc/rfc7636); [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693) (subject/actor and token exchange); [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707) (target API resources); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750) (`WWW-Authenticate` and Bearer errors); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068) (JWT access token profile); [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700); [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html) (ID tokens); [OWASP API Security Top 10](https://owasp.org/API-Security/) (BOLA/BFLA); [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457).
