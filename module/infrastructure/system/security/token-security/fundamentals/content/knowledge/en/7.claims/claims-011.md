# Tenant or Organization Claim

In a multi-company SaaS application, one user can belong to **multiple organizations**, and the same API can store data for **thousands of tenants**. In such cases, knowing "who is calling?" is not enough: the API must also know **within which organization's scope** the request is allowed to operate, and **which organization actually owns** the requested resource. Claims such as `tenant_id`, `org_id`, `organization`, or `tid` can help convey this context inside a token, yet **the claim name and its meaning must be defined by a contract between the token issuer and the recipient**.

This topic belongs to the **Claims** chapter of the token security module: from the OAuth 2.0/OIDC trust model to JWT/opaque tokens, issuer–audience–scope validation, storage, revocation, and preventing unauthorized access. Keep one rule in mind from the very start:

> **A tenant/organization claim is only trustworthy after the token has been verified, and does not automatically grant access to all data in that tenant.**

## 1. What Do Tenant and Organization Mean?

Products may use the same words for different concepts:

- **Tenant:** the data and configuration isolation boundary of a customer in a multi-customer system. For example, `tenant-acme` denotes the dataset, configuration keys, and permissions of Acme Corporation.
- **Organization (org):** a business entity that a user can join, be invited to, own, or manage. One organization may correspond to one tenant, multiple organizations may share a tenant, or one organization may have sub-units depending on design.
- **Identity provider (IdP) directory/realm:** an identity management domain at the authentication provider. It does **not necessarily** align one-to-one with an application's business tenant.
- **Workspace/project/team:** a sub-unit of an organization; it may hold its own permissions and resources, yet is not inherently a tenant.
- **Membership:** the relationship between a principal (user or service) and an organization/tenant, usually carrying status, roles, and expiration.

Example:

~~~text
SaaS InvoiceHub
  tenant-acme
    organization: Acme Viet Nam
    project: Finance 2026
    users: user-42 (admin), user-88 (viewer)

  tenant-globex
    organization: Globex Asia
    project: Sales
    users: user-42 (viewer), user-99 (admin)
~~~

The same `user-42` can be an **admin at Acme** while only a **viewer at Globex**. If the system only checks `sub=user-42` and `role=admin` without scoping the role to a tenant, the user can be granted wrong privileges.

### 1.1. Choose the Tenant Model Before Choosing a Claim Name

| Model | Interpretation | Consequence for Tokens |
|---|---|---|
| One organization maps to one tenant | Org is the data boundary | An `org_id` can serve as tenant context if the contract defines it clearly |
| Multiple organizations inside one tenant | Org is merely an internal management unit | `tenant_id` and `org_id` may need to be separated |
| One user belongs to multiple tenants | Membership depends on tenant | Never attach a global `role` and apply it across all tenants |
| Each tenant has its own IdP | Multiple issuers or federation connections exist | Must map issuer/external identity to a trusted internal tenant |
| B2B with parent/child organizations | Hierarchy and cross-unit delegation exist | Require explicit parent/child policies; never infer rights from ID prefixes |

**There is no claim named `tenant_id` or `org_id` mandated by JWT or OIDC Core for every product.** They are usually **custom claims**. Some providers use `tid`, `org_id`, or another name with their own definition; for instance, a provider's `tid` might identify the **token-issuing directory**, distinct from the data-storage tenant in your SaaS.

## 2. Which Question Does a Tenant Claim Answer?

An access token can carry different yet complementary pieces of information:

| Claim | Question Answered | Sufficient to Allow a Request? |
|---|---|---|
| `iss` | Who issued the token? | No; must be a trusted issuer |
| `aud` | Which API/resource is the token intended for? | No; scope, tenant, and resource policy are also needed |
| `sub` | Which principal is represented? | No; a principal can belong to multiple tenants |
| `client_id` or profile client claim | Which application received/requested the token? | No; client identity does not grant tenant privileges |
| `tenant_id` / `org_id` | In which tenant/org context was the token issued? | No; membership and resource permissions must still be checked |
| `scope` / `scp` per profile | Which operation types was the client granted? | No; `invoices.read` does not mean reading all invoices |
| `roles` / permissions | Which roles/permissions exist per issuer definition? | Useful only when knowing **which tenant the role belongs to** |
| `exp`, `nbf`, `iat` | From/until when is the token valid? | No; only part of the credential lifecycle |

In a SaaS model, three separate checks are typically needed together:

1. **Authenticate the credential:** genuine token, right issuer, right API, unexpired, matching purpose.
2. **Determine tenant context:** which tenant did the verified token/trusted policy grant to the principal for this request?
3. **Authorize the resource:** do action, membership, role/permission, and **the resource's owning tenant** match?

Skipping step 3 allows a valid token with `tenant_id=acme` to be abused via `/tenants/globex/invoices/123`. Skipping step 1 allows an attacker to edit JSON to `tenant_id=globex` and be trusted by the system.

## 3. Illustrating the Claim in a JWT Access Token

Suppose the authorization server issues a JWT access token for the invoices API after the user selects the Acme organization:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/invoices",
  "client_id": "invoice-web",
  "tenant_id": "tenant-acme",
  "scope": "invoices.read invoices.write",
  "roles": ["invoice-editor"],
  "iat": 1795410600,
  "nbf": 1795410600,
  "exp": 1795411500
}
~~~

This is **only an illustrative JSON payload**, not a signed JWT. Under a specific JWT access token profile, there may be requirements on the `typ` header like `at+jwt`, mandatory fields, and client representation; both client and API must adhere to the chosen profile.

Interpretation **under this hypothetical contract**:

- `sub=user-42`: principal logged in via issuer `https://auth.example.com`.
- `tenant_id=tenant-acme`: **the tenant represented by the token** for this request.
- `roles=["invoice-editor"]`: meaningful **only within `tenant-acme`**, not a global role.
- `scope`: the client was granted invoice operations; which specific invoices may be edited still requires checking tenant, ownership, resource state, and other rules.
- `aud`: this access token is **not intended** for `https://api.example.com/payroll` unless that API is within the granted audience.

The `tenant_id`, `roles`, and scope representations in this example are **choices of an illustrative system**. Never copy them into a real API without agreeing on names, data types, and semantics with the authorization server.

### 3.1. ID Tokens and Access Tokens Can Carry Different Organizations

An **OIDC ID token** returns information about the **user authentication event to the OIDC client**. Its `aud` targets `client_id`; a custom `org_id` claim in an ID token can serve UI display or session setup if the OP and RP have agreed on its meaning. **An ID token is not a Bearer pass to call resource APIs**.

An **OAuth 2.0 access token** is intended for the **resource server**; the API relies on the verified token and policy to decide which tenant's resources can be accessed. A **refresh token** is used with the authorization server to request new tokens, never directly against an API. An **opaque access token** may not contain client-readable claims at all: the API must obtain trusted metadata via introspection or lookup.

Never equate an organization used for display in an ID token with the tenant authorized by an access token at an API. They may match **if the contract states so**, yet you should never guess.

## 4. Four Ways to Represent Tenant Context and Choosing the Right One

### 4.1. One Active Tenant per Token

~~~json
{
  "sub": "user-42",
  "tenant_id": "tenant-acme",
  "scope": "invoices.read",
  "roles": ["viewer"]
}
~~~

This is straightforward for applications with an **organization switcher**. Each access token has one clear tenant context; when the user switches from Acme to Globex, the client must **obtain a corresponding token** through an AS-approved flow.

Pros: easy for the API to enforce `resource.tenant_id == token.tenant_id`, roles are clearly scoped to the tenant, and tokens stay small. Cons: requires managing context switches, stale tokens, and synchronization across tabs/requests.

### 4.2. List of Tenants/Memberships in the Token

~~~json
{
  "sub": "user-42",
  "tenants": [
    {"id": "tenant-acme", "roles": ["admin"]},
    {"id": "tenant-globex", "roles": ["viewer"]}
  ]
}
~~~

Pros: reduces token exchanges in systems designed for multi-context usage. Risks: large tokens, memberships/roles quickly go stale, authorization must select **the exact tenant entry** for the request; more tenants increase header size limit errors and expose which organizations the user belongs to.

This list **does not mean one request can access all resources simultaneously**. The API must still identify the target tenant, locate the matching entry, and verify scope/permissions for that tenant. Never accept Acme's `roles=admin` to modify Globex data.

### 4.3. Short Token + Server-Side Membership State

The JWT carries only `iss`, `sub`, `aud`, scope, and minimal tenant context; the API or authorization service looks up current membership/roles in a trusted database/cache. Alternatively, the system issues an **opaque access token** and the API introspects to obtain `tenant_id`/permissions.

Pros: smaller token size, and permission changes can take effect near real-time. Trade-offs: requires caching strategy, high availability, tenant partitioning, latency budgets, and a **fail-closed** policy for permission checks when the store fails.

### 4.4. Per-Tenant Issuer / Federation

Some organizations have their own IdP and `iss`. In that case, tokens must also be bound to **which issuer is allowed to represent which tenant**. Never accept a token from a new issuer merely because `tenant_id` in the payload carries a matching company name.

Example of a **trusted governed** configuration table:

| Configured Issuer | External Directory ID | Internal SaaS Tenant |
|---|---|---|
| `https://login.acme.example` | `acme-directory` | `tenant-acme` |
| `https://login.globex.example` | `globex-directory` | `tenant-globex` |

The system can map external claims to an internal `tenant_id` at the AS. **IdP ↔ tenant mapping**, trust add/edit workflows, signing keys, domain ownership, and admin rights must be governed independently; never treat an email domain alone as sufficient proof to join a tenant.

## 5. Flow for Selecting an Organization and Issuing a Context-Scoped Access Token

Suppose `user-42` is a member of Acme and Globex. The user selects **Acme** in the UI:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Client / BFF
    participant AS as Authorization Server
    participant M as Membership store
    participant API as Invoice API
    U->>C: Log in and select tenant-acme
    C->>AS: Request token in tenant-acme context
    AS->>AS: Authenticate client/authorization grant per flow
    AS->>M: Are user/client allowed to operate in tenant-acme?
    M-->>AS: Membership, status, and role in tenant
    AS-->>C: Access token with right audience, tenant, and scope
    C->>API: GET /tenants/tenant-acme/invoices/123 + Bearer token
    API->>API: Verify token, scope, tenant match, resource ownership
    API-->>C: 200 or deny
~~~

The diagram illustrates **the logic of tenant selection and token issuance**, not a mandate for a standard OAuth parameter named `tenant_id`. A provider might support an organization parameter, token exchange, audience/resource parameter, or another extension; **parameter names, data, and issuance mechanics must follow provider documentation and system policy**.

### 5.1. What Must Be Checked at Token Issuance?

The authorization server or authoritative token-issuing component must verify:

1. **Authenticated principal/subject or valid grant**: user logged in via OP, or service authenticated in an app-only grant.
2. **Registered tenant**: tenant ID exists, is active, and is not deleted/suspended.
3. **User–tenant or client–tenant relationship**: active membership, accepted invitation if required, or service authorized by a tenant admin.
4. **Granted permissions**: scope/grant and roles are bounded to the selected tenant; never escalate permissions from self-declared client input.
5. **Audience and token type**: access token is scoped strictly to the right API and resource type.
6. **Lifecycle**: `iat`, `nbf`, `exp`, refresh/revocation mechanisms, and matching membership expiration.

A request containing `tenant_id=tenant-acme` from the UI **only expresses intent to select a tenant**. The AS must verify that intent against an authoritative source instead of blindly copying and signing the value into the access token.

### 5.2. What Must Be Checked at the API?

The API must protect its own resource boundary:

~~~mermaid
flowchart TD
    R["Receive Bearer access token + resource path"] --> V{"Token valid issuer/audience,\nsignature or introspection, unexpired?"}
    V -->|No| E401["Reject 401"]
    V -->|Yes| C{"Valid scope and principal?"}
    C -->|No| E403["Deny access"]
    C -->|Yes| T{"Tenant in token\nmatches target tenant?"}
    T -->|No| E403
    T -->|Yes| O{"Resource belongs to tenant?\nCurrent membership/permissions valid?"}
    O -->|No| E403
    O -->|Yes| OK["Execute action"]
~~~

When an API hides resource existence, `404 Not Found` may be chosen by policy for certain permission errors instead of `403`. What matters is **never returning wrong-tenant data**; exact error codes must match API design.

## 6. How Must a Tenant Claim Be Verified?

### 6.1. Step 1: Verify the Token, Not Just Decode the Payload

For a JWT access token, the resource server must verify:

- **Signature and allowed algorithms** using trusted issuer keys; never fetch JWKS from untrusted `jku`/`kid` in the token.
- **`iss`** belongs to the configured issuers authorized to serve that API/tenant.
- **`aud`** targets this exact resource server; reject ID tokens whose audience is an OIDC client.
- **`exp`**, `nbf` if present, and other time rules; bound clock skew reasonably.
- **Token type and profile**: e.g., JWT access token per RFC 9068; reject tokens used for the wrong purpose.
- **Scope/permissions and principal type**: app-only tokens and user-delegated tokens may follow different policies.

For **opaque tokens**, the API uses introspection/lookup over a trusted channel to determine `active` status, issuer, audience, scope, principal, and tenant metadata; design caching/revocation so overly stale permission data is not accepted.

**Before a token is verified, every claim — including `tenant_id` — is untrusted input.**

### 6.2. Step 2: Normalize Tenant Identity

Some issuers use `tenant_id`, while others use `org_id`, `tid`, or custom URIs. The API should **normalize** to one internal identifier format:

~~~text
Trusted external issuer + external tenant identity
    -> controlled mapping configuration
    -> internalTenantId = tenant-acme
~~~

Avoid comparing `tenant_name`, email domain, or `display_name` for authorization: these fields can change, collide, or be edited by users. A tenant identifier should be a **stable ID unique within its defined scope**; if the ID is only unique per issuer, combine it with the issuer when mapping.

When using custom claims, specify **namespace, type, length, and schema version**. For example, one provider may use a URI claim name to avoid collisions, while another application uses internal `tenant_id`. Never assume two identically named claims from two issuers carry the same meaning.

### 6.3. Step 3: Compare Permissions Against the Actual Resource

**Do not only compare the tenant in the URL with the token.** Example request:

~~~http
GET /tenants/tenant-acme/invoices/inv-123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <verified-access-token>
~~~

The API must query with a tenant filter or check the record:

~~~sql
-- Parameters :tenant_id and :invoice_id come from verified context
SELECT invoice_id, tenant_id, status, total_amount
FROM invoices
WHERE tenant_id = :tenant_id
  AND invoice_id = :invoice_id;
~~~

If `inv-123` belongs to `tenant-globex`, the query must **return no data**, even if the client put `tenant-acme` in the URL. Running `WHERE invoice_id = :invoice_id` and trusting `tenant_id` from the URL is a classic bug leading to **Broken Object Level Authorization (BOLA/IDOR)**.

If the database supports **row-level security (RLS)**, it can be added as an extra layer of defense, provided the connection/transaction tenant context is set from verified server data and database sessions cannot leak across tenants in a connection pool.

## 7. Java Example: Checking Tenant in a Request

The example below illustrates **authorization logic after middleware has verified the access token**. `VerifiedAccessToken` must never be built from an unverified JSON payload, cookie, or client-supplied `X-Tenant-Id` header.

~~~java
import java.time.Instant;
import java.util.Set;

record VerifiedAccessToken(
    String issuer,
    String subject,
    String tenantId,
    Set<String> scopes,
    Set<String> tenantRoles,
    Instant expiresAt
) {}

record Invoice(
    String id,
    String tenantId,
    String ownerUserId
) {}

interface MembershipStore {
    boolean isActiveMember(String subject, String tenantId);
}

enum AuthorizationDecision {
    ALLOW, UNAUTHORIZED, FORBIDDEN, NOT_FOUND
}

final class InvoicePolicy {
    private static final String READ_SCOPE = "invoices.read";

    static AuthorizationDecision canRead(
        VerifiedAccessToken token,
        String tenantFromPath,
        Invoice invoice,
        MembershipStore membershipStore,
        Instant now
    ) {
        // Only accept tokens from middleware that validated signature/introspection,
        // issuer, audience, token type, and expiration.
        if (token == null || !token.expiresAt().isAfter(now)) {
            return AuthorizationDecision.UNAUTHORIZED;
        }

        // Fail closed when tenant context is missing or mismatched.
        if (token.tenantId() == null ||
            !token.tenantId().equals(tenantFromPath)) {
            return AuthorizationDecision.FORBIDDEN;
        }

        if (!token.scopes().contains(READ_SCOPE)) {
            return AuthorizationDecision.FORBIDDEN;
        }

        // Never read records from another tenant, even if ID is guessed.
        if (invoice == null || !invoice.tenantId().equals(token.tenantId())) {
            return AuthorizationDecision.NOT_FOUND;
        }

        // Membership may change after the token was issued.
        if (!membershipStore.isActiveMember(
            token.subject(), token.tenantId())) {
            return AuthorizationDecision.FORBIDDEN;
        }

        // Role is meaningful within the active tenant; permission to read
        // across the whole tenant differs from reading one's own invoices.
        boolean readAll = token.tenantRoles().contains("invoice-reader-all");
        boolean ownInvoice = invoice.ownerUserId().equals(token.subject());
        return (readAll || ownInvoice)
            ? AuthorizationDecision.ALLOW
            : AuthorizationDecision.FORBIDDEN;
    }
}
~~~

Notes:

- This is a **simplified policy model for a user-delegated access token**. For app-only tokens (`client_credentials`), `sub` may be a service principal; apply service-specific policy rather than forcing it into a user model.
- The `invoice-reader-all` privilege must be issued by a **trusted issuer/authority source** within the tenant scope; the string in this example is not a standard OAuth role.
- Production applications must verify the token before creating `VerifiedAccessToken`, handle nulls/data validation, tenant-scoped queries, invoice state, tenant suspension, delegated admin rights, and transaction boundaries.
- For highly sensitive data, revoked memberships/roles need a **live lookup mechanism** or very short-lived access tokens paired with policy-driven revocation.

**Mistake to avoid:** treating a client-supplied tenant as default authority:

~~~java
// WRONG: tenantId in body/header is not authorization evidence.
String tenantId = request.getHeader("X-Tenant-Id");
return invoiceRepository.findById(invoiceId); // Missing tenant filter!
~~~

Clients can still send a tenant to **select context or route**, yet the API must cross-check against verified credentials and trusted membership sources.

## 8. Safely Switching Tenants When a User Belongs to Multiple Organizations

Suppose `user-42` is viewing Acme and selects Globex:

1. **UI updates selection**, e.g., from `tenant-acme` to `tenant-globex`; this action does not prove the user is allowed into Globex.
2. **Client requests a new token/context** via an AS-supported flow; the AS verifies the user has membership and permissions in Globex.
3. **Client receives a Globex-appropriate token**, stores it, and sends it to APIs with the right audience; avoid mixing tokens across parallel tabs/requests.
4. **API verifies Globex in the token**, Globex scopes/permissions, and the data's owning tenant.
5. **UI clears tenant-scoped caches** to prevent displaying Acme data on a Globex view.

Example:

~~~text
Before switch:
  token-A: sub=user-42, tenant_id=tenant-acme, roles=[admin]

After switch:
  token-B: sub=user-42, tenant_id=tenant-globex, roles=[viewer]

Invalid:
  using token-A to call /tenants/tenant-globex/...
  and expecting the backend to retain Acme's admin role.
~~~

### 8.1. Two Browser Tabs and In-Flight Requests

One tab might stay on Acme while another selects Globex. If the app uses a global `currentTenant` variable without binding tokens/cookies/sessions to verified tenants, **race conditions** or cross-data contamination easily occur. Solutions depend on architecture:

- With **single-tenant tokens**, every request must carry the exact token for its tenant; the client never treats UI selection as proof.
- With **BFF/sessions**, the server ties tenant context to verified sessions or requests so switching in one tab does not silently alter another tab's privileges.
- With **data caches**, cache keys should include the verified tenant ID, principal, and scope metadata; clear or isolate caches on tenant switch.

### 8.2. Tenant Selection Differs from Tenant Authorization

A `POST /active-organization` endpoint may change UI selection, yet it **must only update an authorized session** after checking membership. If the backend mints a new JWT, the AS must never sign a raw `org_id` from the request without looking up permissions.

If a user was just removed from Globex, an old token may still persist until `exp`. High-risk operations should enforce live membership/revocation checks; never treat a signed token as **immutable** proof of membership.

## 9. App-Only Tokens and Delegated User Tokens

OAuth 2.0 can issue tokens in a **user** context or an **application/service** context. Tenant claims must be interpreted according to principal type.

| Context | Principal and Privileges | Required Tenant Checks |
|---|---|---|
| **User-delegated** via authorization code | User `sub`, client, scope, role/membership | User has active membership; API validates user permissions on tenant resources |
| **Client Credentials** | Service client `client_id`/service principal, app-only scopes | Which tenants an admin authorized the service to access; never assume access to all tenants |
| **Token exchange / on-behalf-of** per profile | Delegated permissions with actor and user context per design | Do not expand tenant/scope beyond the approved grant; enforce delegation constraints |
| **Platform-wide admin** | Privileged principal with dedicated policy | Never turn a tenant's `roles=["admin"]` into a platform admin |

For example, a `backup-service` application is authorized by Acme to read invoices. Its token may be issued with `tenant_id=tenant-acme`, `scope=invoices.export`, and an app principal. The API **does not require a user `sub=user-42`**, yet must still verify client, grant, tenant, and resource. `backup-service`'s token must never be accepted to export Globex.

**Never infer a token represents a human user simply because a `sub` claim exists.** In some profiles/grants, `sub` can be a client/service principal. The API must rely on token type, grant/profile, and issuer contract rather than heuristics on the `sub` string.

## 10. Vulnerabilities Related to Tenant Claims

### 10.1. Editing Tenant in an Unverified JWT

An attacker decodes a JWT, changes `tenant_id` from `tenant-acme` to `tenant-globex`, and re-encodes it. If the API only decodes payloads, requests can cross tenant boundaries.

**Prevention:** verify signature, algorithms, issuer, audience, expiration, and token type before trusting any claim. Signed JWTs **do not encrypt** data; readability does not mean valid editability.

### 10.2. Trusting `X-Tenant-Id` or URLs

A client sends `X-Tenant-Id: tenant-globex` alongside a token carrying `tenant_id=tenant-acme`. The API uses the header as a database filter without comparing against the token.

**Prevention:** any client-supplied tenant context is only the **intended access target**; authority must come from the verified token and membership source. Queries must be tenant-scoped.

### 10.3. Global Roles Applied Across Tenants

A user is `admin` in Acme and `viewer` in Globex. A token carries `roles=["admin"]` without specifying which tenant the role belongs to; the Globex API trusts the role and allows deleting invoices.

**Prevention:** roles/permissions must be tenant-scoped or reside inside a single-tenant token. Distinguish platform roles from tenant roles.

### 10.4. Trusting an IdP Tenant as a SaaS Data Tenant

An issuer provides `tid=directory-x`. The API uses this value directly as an internal `tenant_id` without checking a mapping, even when one directory spans multiple workspaces or one SaaS tenant allows multiple IdPs.

**Prevention:** explicitly declare mappings between issuer/external org and business tenant. Internal tenants must resolve from a system-governed trusted source.

### 10.5. Guessing Resource IDs Across Tenants (BOLA)

An Acme token is valid. A user calls `GET /invoices/inv-globex-123`; the API checks only `scope=invoices.read` and queries by `invoice_id`.

**Prevention:** enforce ownership/tenant checks directly in queries and policies. Using hard-to-guess UUID identifiers **does not replace** permission checks.

### 10.6. Caches and Search Indexes Missing Tenant Keys

A cache key is simply `invoice:123`, or a search query lacks a tenant filter. Two customers with colliding resource IDs or shared cache entries can receive each other's data.

**Prevention:** partition caches/indexes, include verified tenant context in keys, and test cache hits, batch endpoints, exports, reports, and background jobs.

### 10.7. Tenant Membership Changes While Token Remains Valid

A user is removed from Acme at 10:00 while their JWT has `exp=11:00`. If the API checks only signatures and stale claims, the user can continue reading data.

**Prevention:** keep token lifetimes short, check current membership for sensitive actions, or use token versions/revocation or opaque introspection per policy. Logging out or revoking a refresh token **does not automatically invalidate offline JWT access tokens**.

### 10.8. Stuffing All Memberships into Tokens and Leaking Info

A token carries a list of every organization a user belongs to, including sensitive customer names. Signed JWTs are typically readable; large tokens also cause `Authorization` header size errors.

**Prevention:** issue minimal context/claims, consider one tenant per token or server-side lookups. Never pack private data into a JWT assuming signatures provide encryption.

## 11. Tenant Claim Lifecycle, Revocation, and Operations

Tenant context can become inaccurate when:

- A user is removed from an organization, suspended, or downgraded from `admin` to `viewer`.
- An organization is disabled, changes ownership, merges, or splits into another tenant.
- An application/service loses its `client_credentials` authorization for a customer.
- Policies change, scopes narrow, or an object is transferred to another tenant.
- An IdP or signing key changes, or external org ↔ internal tenant mappings are updated.

Design two layers of checks:

1. **Checks at issuance:** AS verifies membership, scope, audience, and tenant when minting tokens, bounding claims and lifetimes.
2. **Checks at usage:** API verifies token and access rights **at request time** per risk requirements, including the resource's tenant and live permission data when needed.

With offline-verified self-contained JWTs, embedded permissions can remain stale until `exp` unless supplemental controls are implemented. With opaque tokens, introspection/lookup generally favors near-real-time revocation, yet **introspection caching** can also delay permission changes. Never claim instant revocation if caching exists in practice.

### 11.1. Refresh Tokens and Switching Tenants

A refresh token may represent a broader grant or a single tenant, depending on the AS. **Do not assume** a refresh token tied to Acme can mint a Globex access token; this must be governed by grant, consent, and membership. When switching tenants, the user may need a new authorization flow, provider-specific organization selection, or a formal token exchange mechanism.

When minting a new access token, the AS must verify current permission state; **refreshing does not create new tenant privileges** merely because the client requested a desired `tenant_id`.

### 11.2. Logging and Error Observability

In audit logs, record the **verified internal tenant ID**, issuer, normalized principal/service ID, route, action, policy decision, correlation ID, and timestamp. Avoid logging full JWTs, refresh tokens, client secrets, or unnecessary sensitive organization lists.

Distinguish errors cleanly:

| Scenario | Typical HTTP Handling |
|---|---|
| Missing token, invalid signature, expired, wrong `iss`/`aud` | `401 Unauthorized` per Bearer specification |
| Valid token lacking required scope or membership | `403 Forbidden`; `insufficient_scope` for scope errors per RFC 6750 |
| Resource belongs to another tenant or does not exist | `404 Not Found` to avoid disclosing existence, or `403` per policy |
| Tenant is disabled | Deny per application policy; log audit event for investigation |
| No trusted tenant info when endpoint requires it | Fail closed: never default to a broad-privilege tenant |

## 12. Testing Against Cross-Tenant Access

A test suite must cover **happy paths** and numerous failure paths:

| Scenario | Expected Outcome |
|---|---|
| Acme user with `invoices.read` accesses an authorized Acme invoice | Succeeds |
| Acme user uses an Acme token against a Globex URL | Denied |
| Acme URL, yet `invoice_id` actually belongs to Globex | Does not return the Globex record |
| Token from wrong issuer claiming `tenant_id=tenant-acme` | Rejected before checking resources |
| Token with valid signature but wrong API audience | Rejected |
| OIDC ID token containing `org_id` sent instead of an access token | Rejected |
| User who is Acme admin and Globex viewer attempts to edit a Globex invoice | Denied |
| `X-Tenant-Id` header differs from tenant in token | Denied or requires selecting valid context |
| Client spoofs `tenant_id` when requesting a token | AS rejects if no membership/grant exists |
| User removed from tenant after token issuance | Denied per policy revocation/membership requirements |
| Cache hit from another tenant's request | Zero data leakage |
| User switches tenants across multiple browser tabs | Old tenant's roles/tokens/caches never leak into new tenant |
| App-only service authorized for Acme attempts to access Globex | Denied |
| Same tenant ID across two different issuers | Mapped per exact issuer, no tenant confusion |
| Token carries list of memberships while request targets one tenant | Picks matching membership only, never merges all roles |
| Permission check required while membership store fails | Never auto-allows access |

Beyond single-record read APIs, test **batch endpoints, exports, search, reports, background tasks, WebSockets/subscriptions, file downloads, audit logs, and storage URLs**. Paths bypassing the main controller frequently miss tenant filters.

## 13. Analysis Scenarios

### Scenario A: User Belonging to Two Companies

`user-42` is `admin` at Acme and `viewer` at Globex. After switching the UI to Globex, the client still sends the old access token with `tenant_id=tenant-acme`.

**Analysis:** UI changes do not alter token permissions. The Globex API must reject; the client needs a fresh AS-verified token/context, and effective privileges are only `viewer` in Globex.

### Scenario B: IdP Returns Directory `tid`

A user logs in through a partner's IdP. The ID token has `tid=directory-123`; the application uses `directory-123` directly as a data tenant and creates an admin account.

**Analysis:** conflates **IdP directory** with **SaaS tenant**. A provider's `tid` must be interpreted via the issuer's documentation and internal mapping; granting admin privileges requires separate provisioning/approval controls.

### Scenario C: Backup Service Using Client Credentials

`backup-service` requests a `client_credentials` access token and is granted `scope=invoices.export` and `tenant_id=tenant-acme`. The service changes the URL to Globex.

**Analysis:** the API must verify tenant context, client/principal, scope, and resource. App-only tokens do not grant cross-tenant rights and do not imply any human user consented.

### Scenario D: JWT Has Organization Name, Yet Data Was Transferred

An invoice previously belonged to Acme and was later moved via a business workflow to Globex. An old JWT still carries `tenant_id=tenant-acme`.

**Analysis:** access decisions must rely on the **current owning tenant** in governed data, not stale metadata in URLs or cached objects. Tenant transfers are sensitive operations requiring explicit policy, auditing, and consistent controls.

### Scenario E: Optimizing Token Size by Removing Tenant Claims

The team removes `tenant_id` to shorten JWTs, while the API defaults every request to `tenant-default` and admin endpoints trust the `X-Tenant-Id` header.

**Analysis:** this is a **loss of authorization context** flaw. You can use opaque tokens or look up memberships outside the token to reduce size, yet the API must obtain tenant context from a verified source, never from self-declared client data.

## 14. Tenant/Organization Claim Design Checklist

1. **Define business semantics:** how do tenant, organization, workspace, IdP directory, and membership relate?
2. **Standardize the claim:** name, data type, namespace, issuer, version, and semantics of `tenant_id`/`org_id`; do not assume it is a standard OIDC claim.
3. **Identify principal type:** user-delegated, client credentials, or delegation; within what scope do roles/scopes apply?
4. **Configure issuer trust:** verify signature/introspection, `iss`, `aud`, token type, and lifetime; manage per-tenant IdP mappings.
5. **Verify at issuance:** valid membership or app grant; active tenant; tenant privileges never escalated from client input.
6. **Bound each access token:** appropriate audience, scope, lifetime, and tenant context; avoid embedding every membership unless genuinely needed.
7. **Verify at the API:** token tenant matches target tenant; actual resource owner, tenant role, membership, tenant status, and business policy all pass.
8. **Isolate data:** tenant-scoped queries/RLS, cache keys, search indexes, batches, exports, background jobs, and storage.
9. **Manage tenant switching:** obtain the right token/context; never carry old tenant roles, caches, or tokens into a new tenant request.
10. **Handle revocation:** user removed from org, role changed, service grant revoked, tenant locked; evaluate unexpired JWT risks.
11. **Protect credentials:** HTTPS, no token logging, XSS/CSRF protections matching storage mechanism, replay limits, and avoiding oversized tokens.
12. **Test negative paths:** different tenant, different object ID, cross-tenant roles, wrong issuer/audience, forged headers, missing claims, cache leaks, and concurrency.

## 15. References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): standard claims `iss`, `sub`, `aud`, `exp`, and private claim usage.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens, profiles, and resource server validation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection for opaque access tokens and authoritative metadata.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting bearer tokens, `invalid_token`, and `insufficient_scope` errors.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, subject, issuer, audience, user authentication, and UserInfo.
- [OWASP API Security Top 10 — API1:2023 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): object-ID authorization flaws in APIs.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token protection requirements and OAuth 2.0 security practices.

**Key takeaway:** `tenant_id` or `org_id` in a token is **tenant/organization context defined by a trusted issuer**, not a blank check for all privileges in the organization. A resource server must verify the token, distinguish user and client identities, reconcile **tenant in token – tenant in request – resource owning tenant**, and then check scope, role/membership, and business policy. This verification chain is what creates a real security boundary for multi-tenant applications.
