# Per-Tenant Scopes

## 1. The problem: having the scope still does not allow entering another tenant

A SaaS platform serves two enterprises, **Tenant Alpha** and **Tenant Beta**. Both use one Documents API:

```http
GET /api/tenants/alpha/documents/42 HTTP/1.1
Host: documents-api.example.com
Authorization: Bearer opq_SYNTHETIC_ALPHA_TOKEN
```

The Resource Server (RS) sends the opaque access token to the Authorization Server (AS) via introspection per RFC 7662. An illustrative response:

```json
{
  "active": true,
  "scope": "documents:read",
  "sub": "user-42",
  "client_id": "web-portal",
  "aud": "https://documents-api.example.com",
  "exp": 1893456000,
  "tenant_id": "alpha"
}
```

**`active=true` is not enough to read every tenant.** Scope `documents:read` only indicates the operation capability granted to the token. Tenant binding `alpha` is a separate condition under the AS/RS contract, while document 42 may still be blocked by object ACLs or membership.

If an application only checks:

```java
.requestMatchers(HttpMethod.GET, "/api/tenants/**/documents/**")
.hasAuthority("SCOPE_documents:read")
```

then an Alpha token can still pass the **route-level scope check** when the caller changes the path to `/api/tenants/beta/documents/...`. If the business layer omits tenant and object ownership checks, the application risks **Broken Object Level Authorization (BOLA/IDOR)** across customers.

> **Principle:** API permission is the intersection of **valid token state, right issuer/audience, right scope, right tenant binding, valid current membership/role, and permission on the actual object**. Never treat scope as a passkey across all tenants.

This lesson belongs to the **Multi-Tenancy** chapter, topic **Per-Tenant Scopes**, in the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The module goal is understanding OAuth 2.0 opaque access tokens, distinguishing them from JWTs, checking status via introspection, and safely managing scopes, audiences, lifetimes, revocation, caching, and resilience.

## 2. Learning objectives

After this lesson, readers will be able to:

1. Distinguish OAuth scopes, tenant identity, tenant membership, and object authorization.
2. Analyze introspection `active`/`scope`/`aud` alongside custom tenant metadata.
3. Construct an `issuer × audience × tenant × scope × resource × action` policy.
4. Compare single-tenant tokens with multi-tenant tokens.
5. Choose among generic scope + tenant binding, namespaced scopes, or tenant grants.
6. Design issuance, consent, and tenant switching without creating privilege escalation.
7. Distinguish user-delegated tokens from M2M Client Credentials tokens.
8. Validate tenant sources in URLs/paths/headers, preventing confused deputy.
9. Implement a Spring Security 6.x opaque introspector with tenant-aware authorization.
10. Block cross-tenant IDOR via database queries and object ACLs.
11. Handle revocation/expiry/membership changes and per-tenant caching within SLOs.
12. Write tests, metrics, and runbooks to verify tenant isolation.

Examples are based on **Java 17+, Spring Boot 3.x, Spring Security 6.x Servlet/MVC**. Spring APIs may vary by version, so compile/test against pinned dependencies. WebFlux uses the corresponding reactive stack.

## 3. Terminology definitions: do not conflate two permission dimensions

| Term | Question answered | Example |
|---|---|---|
| Authorization Server (AS) | Who issues tokens and verifies status? | `https://auth.example.com`. |
| Resource Server (RS) | Which API receives the access token? | Documents API. |
| Issuer | Which trust domain does the token come from? | `auth-main`. |
| Audience | Which resource was the token issued for? | `https://documents-api.example.com`. |
| Subject | Which user/service is represented? | `user-42`. |
| OAuth Client | Which application obtained the token? | `web-portal`. |
| Tenant | Which customer owns the data? | Alpha/Beta. |
| OAuth scope | Which operation is the token allowed to perform? | `documents:read`. |
| Membership | Does the principal still belong to the tenant? | User-42 is an Alpha editor. |
| Tenant role | What role does the principal hold in the tenant? | viewer/editor/owner. |
| Object ACL | Is reading the specific document permitted? | Document 42 belongs to Alpha. |
| Opaque token | Bearer handle the RS cannot reliably decode itself. | `opq_...`. |
| Introspection | AS checks token status and returns metadata to authorized RS. | `POST /oauth2/introspect`. |

### 3.1. Tenant ID is not a mandatory standard OAuth field

`tenant_id` is an **extension/application contract**, not a mandatory RFC 7662 field. The AS may use other metadata or store trusted server-side bindings. The RS must verify format, type, origin, and semantics; never fabricate a tenant when none is supplied.

### 3.2. Opaque tokens differ from JWTs

- With JWTs, the RS can verify signature/issuer/audience/expiry and claims locally per policy, though immediate revocation may require extra mechanisms.
- With opaque tokens, the RS typically needs AS introspection or a bounded verified cache snapshot.
- Both must still verify tenant boundaries, scopes, membership, object ownership, and sender-bound proofs when required by profile.

### 3.3. Scope does not prove membership

A `documents:read` token does not mean the user is allowed to read every document of every tenant. Tenant membership/role/object policies are separate constraints.

## 4. Permission intersection decision model

\[
\begin{aligned}
\operatorname{Permit}(T,R,O,A) ={}&
\operatorname{VerifiedActive}(T) \\
&\land \operatorname{TrustedIssuer}(T) \\
&\land \operatorname{AudienceMatches}(T,R) \\
&\land \operatorname{AllowedTypeAndTime}(T) \\
&\land \operatorname{TenantBound}(T,\operatorname{TenantOf}(O)) \\
&\land \operatorname{ScopeAllows}(T,A) \\
&\land \operatorname{MembershipAllows}(T,O,A) \\
&\land \operatorname{ObjectPolicyAllows}(T,O,A).
\end{aligned}
\]

If the token is sender-constrained (DPoP/mTLS), the proof of the presenter on the current request must also be verified.

```text
Effective permissions =
    token scopes
    INTERSECTION tenant-specific role/membership permissions
    INTERSECTION resource object ACL
    INTERSECTION issuer/audience/type/expiry constraints
    INTERSECTION sender proof policy (if required)
```

**Never use UNION.** If a user is an Alpha editor while the token only has `documents:read`, do not automatically add write. If an Alpha write token targets a document belonging to Beta, do not allow writing to Beta.

### 4.1. Obtain tenant from the actual resource

In URL `/api/tenants/alpha/documents/42`, the string `alpha` is a Client-sent request, **not proof that the document belongs to Alpha**. Data queries must include a tenant condition and check the tenant of record; never load a row solely by `id=42`.

### 4.2. Default deny

Missing tenant binding per contract, unverified membership, or missing scope → deny. Never fall back to the first tenant, a default “public” tenant, or trust a tenant header to fill the gap.

## 5. Which trust boundaries does a request cross?

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Documents Resource Server
    participant I as Opaque Token Introspector
    participant AS as Authorization Server
    participant P as Tenant Policy Service
    participant DB as Tenant Database

    C->>RS: GET /api/tenants/alpha/documents/42 Bearer T
    RS->>I: introspect(T)
    I->>AS: HTTPS POST form token=T + RS client authentication
    AS-->>I: HTTP 200 active=true tenant_id=alpha scope=documents:read
    I-->>RS: Verified principal and metadata
    RS->>RS: Check issuer, aud, type, exp, tenant, scope
    RS->>P: Verify subject/client membership and role in alpha
    P-->>RS: Decision
    RS->>DB: Find document WHERE tenant_id=alpha AND id=42
    DB-->>RS: Document or not found
    RS->>RS: Object ownership/ACL check
    RS-->>C: Data only if every constraint passes
```

Trust boundaries:

1. **Client → RS:** all path/query/header values are untrusted, including `X-Tenant-ID`.
2. **RS → AS:** calls the exact trusted AS HTTPS/introspection endpoint with dedicated RS caller credentials.
3. **AS → RS:** metadata is usable only after verification via protocol/AS caller authorization.
4. **RS → tenant policy/data:** checks membership and document tenant from authoritative sources.
5. **RS → Client:** never leaks objects/metadata of another tenant through errors or debug endpoints.

## 6. Operation scopes and per-tenant roles

Suppose a user has:

| Tenant | Role | Role-allowed actions | Issued Alpha token |
|---|---|---|---|
| Alpha | Editor | read, write | `documents:read`. |
| Beta | Viewer | read | Not in the Alpha token. |
| Gamma | Revoked | none | None. |

The Alpha token is read-only even though the user can write under their Alpha role. Nor does it open Beta read access even though the user is a Beta member, unless a token is explicitly issued for Beta under an approved multi-tenant model.

### 6.1. Roles must be tenant-bound

A global `user_id=user-42, role=admin` row easily leads to privilege confusion if admin applies only to Alpha. A better RBAC model uses `(tenant_id, subject_id, role)`, except for global administrators governed in a separate trust domain.

### 6.2. Object authorization is always the final gate

A user with `documents:read` and Alpha tenant membership still cannot automatically view someone else's private document. Resource-level ACL/business invariants must still be verified.

### 6.3. Issuer/audience do not replace tenant

`aud=documents-api` only identifies the RS. `tenant_id=alpha` defines the data boundary. Never match tenant against the audience URL via substring.

## 7. Three models for representing tenant scopes

| Model | Example | Benefits | Trade-offs |
|---|---|---|---|
| **A: Generic scope + single tenant binding** | `scope=documents:read`, `tenant_id=alpha`. | Simple, small blast radius, exact match. | Switching tenants may require a new token. |
| **B: Namespaced scope** | `tenant:alpha:documents:read`. | Permission encodes tenant in its name. | Scope explosion, complex parser/policy. |
| **C: Multi-tenant grants** | `tenant_grants=[{tenant_id,permissions}]`. | Supports batch/multi-org workflows. | Large metadata, complex revocation/membership/caching. |

These are **three application designs**, not mandatory tenant formats under RFC 6749/7662. Scope string meanings are agreed upon between the AS and RS.

### 7.1. The default choice that is usually easiest to defend

For SaaS APIs holding sensitive data where users operate in one tenant at a time, pattern **A** is usually easiest to verify: one access token bound to one tenant, with generic operation scopes. This is not an absolute rule; evaluate your threat model and business requirements.

### 7.2. Pattern B does not waive object checks

A scope `tenant:alpha:documents:read` does not prove the document in the request belongs to Alpha. Exact token scope and resource ownership must still be checked.

### 7.3. Pattern C must not check permissions in an arbitrary tenant

A token with write in Alpha and read in Beta does **not** have write in Beta. The permission must reside in **the target tenant's own grant entry**.

## 8. Pattern A: one opaque access token for only one tenant

Example introspection response:

```json
{
  "active": true,
  "token_type": "Bearer",
  "scope": "documents:read documents:write",
  "sub": "user-42",
  "client_id": "web-portal",
  "aud": "https://documents-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000,
  "tenant_id": "alpha",
  "tenant_binding_version": 12
}
```

`tenant_id` and `tenant_binding_version` are **custom metadata**. RFC 7662 does not guarantee these fields.

### 8.1. Alpha token is invalid for Beta

```http
GET /api/tenants/beta/documents/42
Authorization: Bearer <T-ALPHA>
```

The RS must deny because `tenant_id=alpha` differs from `requestedTenant=beta`. User-42 also being a Beta member does not turn T-Alpha into a Beta token.

### 8.2. Conditions to permit Alpha

```text
trusted AS confirms active=true
AND expected resource audience is present
AND scope contains exact documents:read
AND tenant_id is exactly alpha
AND user/client remains eligible in Alpha
AND document 42 belongs to Alpha
AND object policy grants read
AND token not expired/revoked
```

### 8.3. Expiry/revocation/membership are three distinct events

A token may not yet have reached `exp`, yet the user was just removed from Alpha or the AS revoked the whole grant. The RS cache may be stale; membership policy freshness, AS revocation events, and cache TTL must have clear budgets.

## 9. Pattern B: tenant inside the scope name — avoiding “scope explosion”

An AS and RS may agree on strings:

```text
tenant:alpha:documents:read
tenant:alpha:documents:write
tenant:beta:documents:read
```

Colons may appear in scope-tokens per RFC 6749. However, `tenant:alpha:documents:read` is a **system-defined convention**, not an OAuth-standardized way of interpreting tenants/scopes.

### 9.1. Do not use substring matching

```java
// PHẢN VÍ DỤ: "alpha" có thể match cả "alpha-extra".
boolean allowed = scopeString.contains("tenant:" + tenantId);
```

A string containing “alpha” does not prove **the right tenant** or specific action. Scopes must be split into a set of exact strings and matched in full.

### 9.2. Exact authority match

```java
String requiredScope =
    "tenant:" + canonicalTenantId + ":documents:read";

boolean allowed = authentication.getAuthorities()
    .stream()
    .anyMatch(a ->
        a.getAuthority().equals("SCOPE_" + requiredScope)
    );
```

Safe only if `canonicalTenantId` comes from a trusted, validated routing and resource context and the authorities are truly mapped from a **verified AS response**.

### 9.3. Wildcards have no implicit meaning

`tenant:*:documents:read` is just a scope string; OAuth 2.0 does not define `*` as a tenant wildcard. If internal policy wants wildcard support, it needs explicit approval and isolation controls; never infer wildcards from an undefined string.

### 9.4. Governing growth

The theoretical number of strings grows as `tenants × operations × products`. With 100,000 tenants and 40 operations, there are 4 million potential scope identifiers, complicating registration, consent, mapping, documentation, and revocation. Do not adopt Pattern B merely to avoid storing tenant bindings.

## 10. Pattern C: per-tenant grants inside a single token

A multi-tenant token may carry an extension:

```json
{
  "active": true,
  "scope": "documents:read",
  "aud": "https://documents-api.example.com",
  "sub": "user-42",
  "exp": 1893456000,
  "tenant_grants": [
    {
      "tenant_id": "alpha",
      "permissions": ["documents:read", "documents:write"]
    },
    {
      "tenant_id": "beta",
      "permissions": ["documents:read"]
    }
  ]
}
```

**`tenant_grants` is custom introspection metadata**, not a mandatory RFC 7662 response. The top-level `scope` must still act as an upper bound. If the token has `scope="documents:read"`, Alpha's write grant does not automatically permit writing.

### 10.1. Both dimensions must intersect

```text
Can write Alpha =
    token.scope includes documents:write
    AND tenant_grants[alpha] includes documents:write
    AND user/client current policy authorizes write Alpha
    AND target document is owned by Alpha
```

If the top-level scope is read-only, the intersection still denies write.

### 10.2. Do not use Alpha's permissions to enter Beta

Wrong:

```text
IF any tenant_grant has documents:write
AND requestedTenant is present somewhere
THEN allow write
```

Right: locate the **exact tenant grant entry**, check the action within that entry, and enforce the token/action-wide scope boundary.

### 10.3. Metadata minimization

A list of 10,000 tenant grants is both a privacy risk and a drain on network/AS CPU/RS RAM. An RS serving only Alpha may not need to see Beta tenant memberships. The AS must enforce **introspection caller permissions** and scope responses accordingly.

### 10.4. Revoking one tenant in a multi-tenant token

If a user is removed from Beta, ensure the RS stops trusting the old grant. You can revoke/reissue the whole token, use per-tenant epochs, run fresh membership checks, or use an equivalent consistency mechanism. Do not merely edit a UI dropdown menu.

## 11. What does standard OAuth scope mean in multi-tenancy?

Per RFC 6749, `scope` is an ASCII space-delimited list of scope-tokens. Example:

```text
documents:read documents:write reports:export
```

### 11.1. Common parser bugs

- `scope.contains("read")` falsely matches `reports:read-all`.
- `scope.contains("tenant:alpha")` falsely matches `tenant:alpha-extra`.
- Lowercasing/Unicode-normalizing scope names when the contract demands exact matching.
- Mapping `ROLE_ADMIN` from a Client header into an OAuth scope.
- Treating a missing `scope` as full access.
- Merging permissions of two tenants from metadata into a global union.
- Allowing `scope="*"` without explicit AS/RS policy.

### 11.2. Resource audience differs from tenant

RFC 8707 Resource Indicators can bind tokens to the right resource. `aud=documents-api` does not prove tenant Alpha; conversely, `tenant_id=alpha` does not prove the token may be used at the Billing API. **Both must be verified.**

### 11.3. Token scopes are an upper bound

A user with role Owner in Alpha has `documents:delete` in IAM, yet the OAuth Client was only granted `documents:read`. The RS must deny delete rather than ignoring the granted scope limit based on the role.

## 12. AS issuing tokens must verify tenant before issuance

The AS must not accept `tenant=alpha` from any Client and treat it as an entitlement.

An issuance pipeline:

```text
1. Authenticate subject (user or service principal).
2. Authenticate/authorize OAuth Client.
3. Obtain requested tenant (untrusted selection input).
4. Resolve canonical tenant ID via trusted registry.
5. Check current subject/client membership or delegation for tenant.
6. Check requested scopes against Client, user, consent, tenant policy.
7. Check audience/resource restrictions.
8. Set explicit tenant binding and fixed token/grant metadata.
9. Attach expiry, issuance context and revocation handle.
10. Store authoritative server-side token state, then issue opaque handle.
```

### 12.1. Effective granted permissions are the intersection of constraints

```text
Issued scopes =
    client-allowed scopes
    INTERSECTION requested scopes
    INTERSECTION subject/delegation permitted actions
    INTERSECTION tenant policy
    INTERSECTION consent-approved scopes (where applicable)
```

### 12.2. Do not leak membership via errors

When a Client requests an unauthorized tenant ID, the AS should apply appropriate error semantics and rate limiting, without leaking the full list of tenants the user is barred from knowing.

### 12.3. Tenant selectors are extensions, not OAuth core

`tenant_id` or `organization` in an authorization request, if used, is an application/profile-specific parameter. The AS must verify it server-side; never treat the presence of a tenant query parameter as permission to access it.

### 12.4. Auditing

Audits can record the canonical tenant ID, Client ID, and subject ID in a protected audit system with clear purpose and retention; **never log raw access tokens or Client secrets**.

## 13. Authorization Code + PKCE and tenant switching

A web/mobile Client may let a user choose Alpha and then Beta.

```mermaid
sequenceDiagram
    autonumber
    participant User
    participant App as OAuth Client
    participant AS as Authorization Server
    participant RS as Documents Resource Server

    User->>App: Chọn Alpha
    App->>AS: Authorization request + PKCE + tenant selection
    AS->>AS: Verify Client + consent + membership Alpha
    AS-->>App: Authorization code
    App->>AS: Exchange code + code_verifier
    AS-->>App: Alpha-bound access token T-A
    App->>RS: GET /tenants/alpha/documents Bearer T-A
    RS->>AS: Introspect T-A
    AS-->>RS: active=true tenant_id=alpha scope=documents:read
    User->>App: Chuyển sang Beta
    App->>AS: Obtain appropriately authorized Beta token
    AS->>AS: Verify Beta membership, consent, scope
    AS-->>App: Beta-bound access token T-B
```

### 13.1. UI context does not alter tokens

Selecting Beta in a dropdown does not change T-A's server-side `tenant_id=alpha`. If middleware keeps sending T-A to Beta, the RS must deny.

### 13.2. Keeping tokens scoped by context

If a Client manages multiple access tokens, it must select the right token by tenant and audience. Never let a multi-tab race substitute Beta's token into Alpha's request or write raw tokens/secrets into URLs, logs, or crash reports.

### 13.3. Do not assume every tenant switch requires re-login

The user may still have an AS session/SSO and obtain a properly granted token without re-entering a password, depending on AS/consent/security policy. **However, a valid issuance/authorization decision for the new tenant is mandatory.**

### 13.4. Tenant membership revoked mid-session

Switching tenants must not rely on infinitely cached frontend membership data. The AS must check policy during issuance/refresh; the RS needs a freshness strategy for changes occurring within the access token's lifetime.

## 14. Refresh tokens, token rotation, and tenant boundaries

A refresh token is a credential for the OAuth Client to request new tokens from the AS, **never used as an access token sent to an RS**.

### 14.1. Single-tenant grants

An Alpha refresh-token family should not be exchanged for a Beta access token merely because the Client appends `tenant_id=beta`, unless the AS performs appropriate fresh authorization. The AS must bind grants, Clients, subjects, consent, and tenant policies.

### 14.2. Rotation/reuse detection

Refresh token rotation and reuse detection are independent defensive layers. If compromise is detected, the AS can revoke the refresh family and related access tokens/grants per policy. RS caches must respect revocation propagation.

### 14.3. When a tenant is removed from a user

- The AS must block refreshes from minting tokens for the removed tenant.
- Existing access tokens may require revocation or tenant epoch invalidation.
- RS positive caches may retain active snapshots up to the approved deadline.
- Critical operations may require fresh membership/online verification.
- Measure from authoritative removal commit → final RS denial against the tenant security SLO.

### 14.4. Do not let one cross-tenant refresh token become a supercredential

If a user works in multiple tenants, consider issuing refresh-token families or grants partitioned per tenant. A multi-tenant grant may be valid, yet increases blast radius; the threat model and AS policy must be explicit.

## 15. Client Credentials/M2M: tenant belongs to Client policy, not user profile

With `grant_type=client_credentials`, the access token may represent a **service principal** with no human user `sub` per contract.

```text
Client ID: integration-alpha-export
Allowed resource: invoices-api
Allowed tenant: alpha
Allowed scope: invoices:read
```

The AS must verify the Client registration and tenant entitlement before issuing the token. The RS introspects and checks `client_id`, `tenant_id`, `scope`, and `aud` accordingly.

### 15.1. Do not infer tenant from Client ID name

`integration-alpha-export` is only a name string, **not proof**. Bindings must come from trusted AS issuance metadata and registration/policy.

### 15.2. Shared integrators serving multiple tenants

An integrator can have per-tenant delegations, quotas, and expiries. The RS must not accept `tenant=any` or cross-tenant access just because the Client is registered globally. Every operation must map to an authorized tenant.

### 15.3. Global machine admin

Machine identities authorized to administer all tenants must be governed separately via least privilege, approval, auditing, sender constraints, short lifetimes, and typically fresh-only checks. Never silently embed wildcards into generic integration tokens.

## 16. Introspection responses and custom tenant fields

Under RFC 7662, the RS calls:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <RS_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_SYNTHETIC_ALPHA_TOKEN&token_type_hint=access_token
```

The AS returns (hypothetical):

```json
{
  "active": true,
  "scope": "documents:read",
  "client_id": "web-portal",
  "token_type": "Bearer",
  "sub": "user-42",
  "aud": "https://documents-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000,
  "tenant_id": "alpha",
  "tenant_membership_epoch": 12
}
```

### 16.1. `active` must be interpreted strictly

`active` is a Boolean. AS `HTTP 200 {"active":false}` means the token is not confirmed active per AS policy; never fall back to an old cached `active=true`. Responses missing `active` or containing string `"active":"true"` are malformed under strict parsing.

### 16.2. Other metadata may be optional

RFC 7662 defines standard/optional fields such as `scope`, `client_id`, `sub`, `aud`, `iss`, and `exp`. Never assume all ASs return all of them. If tenant authorization requires `tenant_id` or role/epoch, the AS/RS must establish a **verified metadata contract** or alternative trusted binding; if absent, deny per policy.

### 16.3. The RS caller must be authorized to introspect

Metadata can reveal subjects and tenants. The AS must authenticate/authorize the introspection caller; do not let the Billing RS see all tenant grants of the Documents API unnecessarily. Never use a user-facing SPA's Client secret to call introspection from a browser.

### 16.4. Unknown, expired, revoked tokens

`active=false` does not have to explain why it is inactive. Never expose a public debug endpoint distinguishing unknown tenant, revoked token, or disabled user; avoid token enumeration and cross-tenant information leaks.

## 17. Tenant sources in URL, host, header, and body

The Resource Server must distinguish the **requested tenant** from the **AS-verified tenant**.

| Source | Example | Trust level |
|---|---|---|
| URL path | `/tenants/alpha/documents/42`. | Client-controlled request target. |
| Subdomain | `alpha.api.example.com`. | Route context; trust only after proxy/host validation. |
| Header | `X-Tenant-ID: alpha`. | Untrusted if sent by the Client. |
| JSON body | `{"tenant_id":"alpha"}`. | Untrusted input. |
| Introspection metadata | `tenant_id=alpha` from trusted AS. | Verified assertion per AS contract. |
| Authoritative DB row | `document.tenant_id=alpha`. | Trusted resource ownership when query isolation is sound. |
| Tenant registry/IAM | Alpha user membership. | Trusted policy source with clear freshness/consistency. |

### 17.1. Do not let headers override the token tenant

```http
GET /api/tenants/beta/documents
Authorization: Bearer <T-ALPHA>
X-Tenant-ID: beta
```

Header Beta does not alter the Alpha token tenant. Policy must detect the mismatch and deny.

### 17.2. When a gateway sets a trusted tenant header

If a gateway authenticates the request and sets an internal tenant context header, the RS may trust it only across an **authenticated hop (mTLS/network boundary), stripping/overwriting all Client-sent headers, and binding it with the token/path**. Internal headers still cannot replace object tenant checks.

### 17.3. Host/header injection

When using subdomains, validate trusted proxies, `Host`/`X-Forwarded-Host`, allowed suffixes **with proper boundaries**, IDNA, and canonical tenant lookup. Never infer tenant using `host.startsWith("alpha")`.

### 17.4. Body tenant when creating resources

A Client may send `tenant_id` in a POST, yet the RS should derive the authoritative verified tenant context and prevent the Client from creating objects for another tenant. Where an API permits choosing a tenant, validate the exact token grant before writing.

## 18. Canonical tenant IDs and exact equality

Tenant IDs often vary across slugs/human-readable names/UUIDs; mismatches or alias ambiguity can enable bypasses.

### 18.1. Stable identifiers

`tenant_id="alpha"` in examples is an illustrative slug. Production can use UUIDs/opaque internal IDs, separating `display_name` from the canonical tenant ID.

### 18.2. Do not compare by prefix

`alpha` does not equal `alpha-extra`; `ALPHA` does not automatically equal `alpha` unless the registry defines explicit case canonicalization. Never use substring, `startsWith`, or loose regex on security-critical tenant bindings.

### 18.3. Percent-encoding and path traversal

A tenant path may include `%2F`, `..`, or double encoding. Routes/frameworks must normalize/validate consistently and map to the canonical tenant registry; never compare raw paths in one layer and decoded paths in another.

### 18.4. When a tenant alias is renamed

AS and RS should link by stable ID. Alias updates must never accidentally redirect an old Alpha token to a new tenant sharing the old slug.

### 18.5. Unknown tenants have no automatic default

Unknown/inactive/deleted tenant → deny, never falling back to a default tenant or global dataset.

## 19. Audience and tenant: two independent axes

A token has:

```json
{
  "active": true,
  "aud": "https://billing-api.example.com",
  "tenant_id": "alpha",
  "scope": "invoices:read"
}
```

This token must not be presented to the Documents API simply because `tenant_id=alpha`. **Proper audience must be checked independently.**

### 19.1. Audience comparison

Whether `aud` is a string or collection per AS format, check exact value membership. Never use `aud.startsWith("https://documents-api.example.com")`.

### 19.2. Multi-audience tokens

If an AS issues tokens for multiple resources, the RS must still verify itself in the audience list and ensure scopes/tenant grants are constrained to this resource. Multi-audience increases blast radius if leaked, requiring justification/least privilege.

### 19.3. Multi-issuer deployments

AS-A and AS-B may both issue tokens with `tenant_id="alpha"`; that **does not** prove they represent the same real-world tenant. Caches/policies must partition by trusted issuer, tenant namespace, and resource audience.

## 20. Tenant-aware authorization must reach the database

A flawed design:

```java
// PHẢN VÍ DỤ: kiểm scope rồi load object chỉ theo ID.
if (hasAuthority("SCOPE_documents:read")) {
    return repository.findById(documentId);
}
```

If document IDs are global, an Alpha Client can guess Beta's IDs. Properly, the API verifies the tenant context and executes a **tenant-scoped** query:

```sql
SELECT id, tenant_id, owner_id, title
FROM documents
WHERE tenant_id = :verifiedTenantId
  AND id = :documentId;
```

### 20.1. Defense in depth at the DB

- Queries carry a mandatory tenant predicate.
- If using Postgres Row-Level Security, session tenant context must come from the trusted RS decision, never a raw Client setting.
- ORM/repository APIs should expose `findByIdAndTenantId`, avoiding generic findById in protected flows.
- Transactions must not reuse DB connections carrying stale tenant session variables across requests; reset connection context.
- Object ACLs must also check owner/team/sharing flags, not just the row tenant.

### 20.2. Create/update/delete must also be tenant-scoped

On CREATE, the server writes the canonical tenant from the verified policy; never trust a JSON body tenant ID. UPDATE/DELETE require `WHERE tenant_id=? AND id=?` predicates or equivalent, preventing races and TOCTOU.

### 20.3. Reference IDs inside objects

If an Alpha document references a Beta invoice or user, verify that the referenced object belongs to the tenant or has a valid cross-tenant share policy; never allow it automatically just because the parent document has the right tenant.

### 20.4. Async jobs

When a background job receives a tenant context, provenance must come from a signed/trusted internal event or database grant, not raw HTTP headers. Persist tenant scope in job payloads with integrity/authentication and appropriate TTL/revocation policies.

## 21. Distinguishing authentication, tenant authorization, and object authorization

A common mistake in multi-tenant systems is assuming “token authenticated” equals “request permitted”.

### 21.1. Authentication

The RS verifies the opaque token via trusted AS introspection or an unexpired verified cache:

```text
HTTP Bearer token T
  -> AS active=true
  -> trusted issuer, allowed audience, token kind, expiry
  -> OAuth2AuthenticatedPrincipal
```

### 21.2. Tenant authorization

Token T has `tenant_id=alpha`. The request asks for Beta. Verdict is **tenant mismatch** even though the principal is authenticated. Even if the user is allowed to work in both tenants, the token/grant still requires the right binding.

### 21.3. Object authorization

An Alpha request has the right token and scope, yet document 42 belongs to another private team. Verdict is **object forbidden**. This is a domain rule enforced in the service/database, not inferred from simple scopes.

### 21.4. Decision table

| Token | Audience | Tenant match | Scope | Membership/object | Outcome |
|---|---|---|---|---|---|
| Inactive | Any | Any | Any | Any | Reject authentication. |
| Active | Billing, requesting Documents | Yes | Yes | Yes | Reject wrong audience. |
| Active | Documents | Alpha token, Beta path | Yes | Yes | Reject tenant mismatch. |
| Active | Documents | Yes | Missing `documents:write` | Yes | Reject insufficient scope. |
| Active | Documents | Yes | Yes | No membership | Reject. |
| Active | Documents | Yes | Yes | Document belongs to another tenant | Reject. |
| Active | Documents | Yes | Yes | All policies satisfied | Permit. |

No factor may be skipped in favor of another.

## 22. Spring Boot configuration for an Opaque Token Resource Server

For a Spring Boot 3.x Servlet application, a common configuration is:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_INTROSPECTION_URI}
          client-id: ${OAUTH2_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_INTROSPECTION_CLIENT_SECRET}
```

`spring.security.oauth2.resourceserver.opaquetoken.*` are the standard Spring Boot properties for introspection.

### 22.1. Do not commit secrets

The RS client secret must be loaded from an appropriate secret manager/configtree/Kubernetes Secret; never hardcode production secrets in YAML, images, scripts, or logs.

### 22.2. Introspection endpoint is trusted configuration

Never take the AS URI from the Client's `X-Tenant-ID` or `?issuer=...`. Letting tokens pick arbitrary AS endpoints creates **SSRF/token exfiltration**. Use a trusted issuer registry and verified routing policies.

### 22.3. HTTP client errors

- AS HTTP 200 `active=false`: token is not confirmed active; reject.
- AS HTTP 401/403: may indicate an RS introspection caller credential/permission error; do not automatically assume the user token expired.
- AS HTTP 429/5xx/timeout/TLS: dependency/trust failure; do not create a principal.
- HTTP 200 missing Boolean `active` or invalid metadata: fail closed.

### 22.4. Boot config has no built-in tenant policy

The properties above **do not automatically check `tenant_id` or row ownership**. Separate code/authorization layers and negative tests are required.

## 23. Spring Security: filter chain checking scopes at the route level

```java
package example.documents.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class DocumentSecurityConfig {

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            // Chỉ thích hợp API thuần Bearer không dùng
            // cookie/session browser authentication.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET,
                    "/api/tenants/*/documents/**")
                    .hasAuthority("SCOPE_documents:read")
                .requestMatchers(HttpMethod.POST,
                    "/api/tenants/*/documents/**")
                    .hasAuthority("SCOPE_documents:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );

        return http.build();
    }
}
```

**Important limitation:** This is **only the route/scope authorization layer**. It does not check `tenant_id` from introspection, membership, or object ACLs. Additional checks must be added in service/method policies before reading/writing data.

### 23.1. Route patterns and ordering

`requestMatchers`/Ant-style vs path pattern behavior may vary by Spring Security/framework version and servlet mapping; test all actual routes/methods. With multiple `SecurityFilterChain` beans, `@Order` and `securityMatcher` determine which chain runs. Always maintain a fallback deny policy for unexpected routes.

### 23.2. Do not let writes pass through READ

Every POST/PUT/PATCH/DELETE must have its own policy; never place `anyRequest().authenticated()` at the end assuming a READ scope check already protects write routes.

### 23.3. CSRF

`csrf.disable()` fits only truly stateless Bearer APIs; BFF/browser apps using cookie authentication need proper CSRF policies. Never copy the snippet and disable CSRF for browser workflows.

## 24. Customizing OpaqueTokenIntrospector to check tenant metadata

In Spring Security 6.x using `NimbusOpaqueTokenIntrospector` (API/constructor depends on version), you can wrap the delegate inside **one bean** to reject tokens with wrong audiences or missing tenant metadata.

```java
package example.documents.security;

import java.util.Collection;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class TenantIntrospectorConfig {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String secret
    ) {
        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(
                uri, clientId, secret
            );

        return token -> {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);

            if (!matchesAudience(
                    principal.getAttribute("aud"),
                    "https://documents-api.example.com")) {
                throw new BadOpaqueTokenException(
                    "Token is not for this resource"
                );
            }

            Object tenant = principal.getAttribute("tenant_id");
            if (!(tenant instanceof String tenantId)
                    || tenantId.isBlank()) {
                throw new BadOpaqueTokenException(
                    "Required tenant binding is absent"
                );
            }

            // Không so với tenant path tại đây:
            // OpaqueTokenIntrospector chỉ nhận token, không route.
            // Tenant requested được kiểm ở authorization layer.
            return principal;
        };
    }

    private static boolean matchesAudience(
        Object actual, String expected
    ) {
        if (actual instanceof String value) {
            return expected.equals(value);
        }
        if (actual instanceof Collection<?> values) {
            return values.contains(expected);
        }
        return false;
    }
}
```

### 24.1. Why doesn't the decorator need two beans?

The `@Bean` method creates the delegate locally and returns a wrapper. Do not define two separate `OpaqueTokenIntrospector` beans of the same type and inject them circularly. When using Client auth other than Basic (mTLS, private_key_jwt), swap the transport/delegate per AS profile.

### 24.2. This is not yet a complete production-grade validator

The example still omits:

- Checking exact trusted issuer binding; `iss` type mapping may vary.
- Checking token kind and `exp` per AS contract when caching.
- Checking tenant membership epoch and revocation.
- Distinguishing single-tenant from multi-tenant grants.
- DPoP/mTLS sender proofs if required.
- HTTP timeouts/TLS/size limits/circuit breakers and bounded caching.
- Metrics/log redaction and typed error mapping.
- Service-layer role/object authorization.

**Use only verified AS snapshots**; never trust `tenant_id` from an untrusted Client request.

### 24.3. M2M tokens may lack `sub`

The decorator here only requires audience and tenant binding, not `sub`. Route policies for user vs service identities must enforce the proper AS contract; never assume every token has a human subject.

## 25. Spring Security: tenant policy service for user-delegated tokens

Create a policy component to check **verified tenant** and **current membership** at the business layer.

```java
package example.documents.security;

import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.stereotype.Service;

@Service
public final class TenantAuthorization {

    private final TenantMembershipPolicy membershipPolicy;

    public TenantAuthorization(
        TenantMembershipPolicy membershipPolicy
    ) {
        this.membershipPolicy = membershipPolicy;
    }

    public void requireUserPermission(
        Authentication authentication,
        String canonicalTenantId,
        String requiredScope
    ) {
        if (authentication == null ||
            !(authentication.getPrincipal()
                instanceof OAuth2AuthenticatedPrincipal principal)) {
            throw new AccessDeniedException("Forbidden");
        }

        Object verifiedTenant =
            principal.getAttribute("tenant_id");

        if (!(verifiedTenant instanceof String tokenTenant)
                || !canonicalTenantId.equals(tokenTenant)) {
            throw new AccessDeniedException("Forbidden");
        }

        boolean exactAuthority = authentication.getAuthorities()
            .stream()
            .anyMatch(a -> a.getAuthority().equals(
                "SCOPE_" + requiredScope
            ));

        if (!exactAuthority) {
            throw new AccessDeniedException("Forbidden");
        }

        Object sub = principal.getAttribute("sub");
        if (!(sub instanceof String subjectId)
                || subjectId.isBlank()) {
            throw new AccessDeniedException("Forbidden");
        }

        if (!membershipPolicy.isAllowed(
            subjectId, canonicalTenantId, requiredScope
        )) {
            throw new AccessDeniedException("Forbidden");
        }
    }
}
```

`TenantMembershipPolicy` is an **application-defined interface/service**; it must fetch membership from a trusted DB/IAM with defined freshness/consistency. Never write a stub `return true` for every user with a `sub`.

### 25.1. Code illustrates only the user-delegated flow

M2M Client Credentials may lack `sub` and require a separate policy based on **verified Client identity + registered tenant entitlements**; never use a human-subject check to accidentally deny or allow all machine clients.

### 25.2. Scope does not become the current role

A user has read scope but their role was removed today → the membership service must deny if policy requires current permissions. A previously verified token does not replace current tenant membership.

### 25.3. Why not take the tenant from an HTTP header?

The method's `canonicalTenantId` parameter must come from trusted tenant resolution and resource comparison. Calling the policy with an unvalidated Client-supplied raw header can still introduce bugs.

### 25.4. Distinguishing 403 and 404

`AccessDeniedException` typically maps to 403 on authorized paths; APIs may use a safe 404 for objects outside the tenant to prevent resource enumeration. Pick consistent semantics that never reveal the existence of someone else's tenant/document.

## 26. Spring Controller + repository: checking tenant in the query

A minimal controller/service illustrating user-delegated read:

```java
package example.documents.api;

import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/tenants/{tenantId}/documents")
public final class DocumentsController {

    private final TenantRegistry tenantRegistry;
    private final TenantAuthorization tenantAuthorization;
    private final DocumentRepository repository;
    private final DocumentAcl documentAcl;

    public DocumentsController(
        TenantRegistry tenantRegistry,
        TenantAuthorization tenantAuthorization,
        DocumentRepository repository,
        DocumentAcl documentAcl
    ) {
        this.tenantRegistry = tenantRegistry;
        this.tenantAuthorization = tenantAuthorization;
        this.repository = repository;
        this.documentAcl = documentAcl;
    }

    @GetMapping("/{documentId}")
    public DocumentDto read(
        @PathVariable String tenantId,
        @PathVariable UUID documentId,
        Authentication authentication
    ) {
        String canonicalTenantId =
            tenantRegistry.requireCanonicalId(tenantId);

        tenantAuthorization.requireUserPermission(
            authentication,
            canonicalTenantId,
            "documents:read"
        );

        // Repository bắt buộc lọc tenant trước khi trả record.
        Document doc = repository
            .findByIdAndTenantId(documentId, canonicalTenantId)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND
            ));

        if (!documentAcl.canRead(authentication, doc)) {
            throw new ResponseStatusException(
                HttpStatus.NOT_FOUND
            );
        }

        return DocumentDto.from(doc);
    }
}
```

**Types `TenantRegistry`, `TenantAuthorization`, `DocumentRepository`, `DocumentAcl`, `Document`, and `DocumentDto` are illustrative service/domain types**; they must be implemented and tested for your system. Imports/domain modules and constructor wiring must match the real project.

### 26.1. Mandatory SQL condition

```sql
SELECT id, tenant_id, owner_id, title
FROM documents
WHERE tenant_id = :canonicalTenantId
  AND id = :documentId;
```

Never replace this with `findById(documentId)` and return a response before checking tenant. Object ownership/ACL must be checked, not just the tenant predicate.

### 26.2. Blocking cross-tenant references

If a document contains `linked_invoice_id`, querying the invoice must also be tenant-scoped or governed by an explicit cross-tenant share policy. Never blindly pass an ID from Alpha to Billing assuming service-to-service calls are implicitly trusted.

### 26.3. Watch for transaction races

Tenant membership could be revoked between the policy check and DB mutation. For critical write operations, enforce strong transactions/conditional updates/epoch checks; never treat two separate SELECTs as atomic authorization.

### 26.4. Use separate methods for writes

`POST`/`PUT`/`DELETE` must call `requireUserPermission(..., "documents:write")` or a specific granular action, while verifying row tenant, object state, and auditing.

## 27. Tenant-aware policy with `@PreAuthorize`

Spring method security can enforce authz at method boundaries:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {}
```

A service method can be written as:

```java
@PreAuthorize(
    "hasAuthority('SCOPE_documents:read') " +
    "and @tenantPolicy.canRead(authentication, #tenantId, #documentId)"
)
public DocumentDto readDocument(
    String tenantId,
    UUID documentId
) {
    // Method body vẫn nên truy vấn theo tenant và kiểm ACL.
    return documentService.fetchScoped(tenantId, documentId);
}
```

This is an **illustrative pattern**:

- `@tenantPolicy` must be an application-defined bean.
- Spring SpEL method parameter names require compiler metadata (such as `-parameters`) or framework-supported parameter name annotations. Test method-security expressions in the real build.
- `canRead` must verify the verified tenant grant, membership, and object policy, not just the `tenantId` query string.
- Annotations/service calls via self-invocation/internal calls may bypass the AOP proxy depending on configuration; never rely solely on decorators if bypass paths exist.
- On method failure, never expose raw tokens or full principals in error responses.

### 27.1. Route-level + method-level = defense in depth

Route filters reject missing scopes early. Method authorization protects service methods, yet tenant-scoped queries and object ACLs remain essential. Layers may overlap; specify clear responsibilities so no layer assumes another already checked.

## 28. Tenant membership updates: token still active, permissions lost

A user is removed from Tenant Alpha at 10:00:05 while the access token `exp` lasts until 10:30.

```text
T0  10:00:00 AS introspect T active, tenant=alpha, scope=documents:read.
T1  10:00:05 IAM removes user from Alpha (authoritative commit).
T2  10:00:07 RS still has cached active snapshot.
T3  10:00:08 user calls Alpha documents.
```

If the RS relies solely on the token snapshot without membership freshness/revocation, it can accept tokens after privileges are removed.

### 28.1. Three common policies

- **Strong/fresh membership:** Every critical request queries a sufficiently consistent IAM/tenant policy store, accepting the availability trade-off.
- **Short TTL + invalidation:** RS caches membership or token grants with bounded staleness, invalidation events/epoch versions.
- **Revoke/reissue tokens:** AS revokes tokens/grants when user membership changes; RS introspection observes inactive within the propagation budget.

Mechanisms can be combined; clearly define the SLO from **membership removal commit to RS denial**, not solely from access token `exp`.

### 28.2. Prevent stale events from resurrecting membership

If IAM emits `member_removed(version=12)`, a late-arriving `member_active(version=11)` must not overwrite the tombstone. Use versioning/CAS/epochs or an equivalent consistency mechanism; `version` is an internal extension, not standardized by OAuth by default.

### 28.3. What if membership is unknown?

If policy requires current membership and IAM experiences an outage without valid unexpired tier-appropriate positive evidence, **fail closed**. Never allow an entire tenant's users in just because IAM is unresponsive.

### 28.4. Scope vs role changes

If a user changes viewer→editor, a `documents:read`-only token does not automatically upgrade to `documents:write`. If editor→viewer, writes must be blocked within current policy/revocation staleness bounds, even if the old token holds a write scope.

## 29. Per-tenant introspection caching: preventing cross-context reuse

A cache must not key solely by `sub` or token string and be shared across all trusted AS/RS contexts.

A logical cache key:

```text
protectedKey = HMAC_SHA256(
  serverSecret,
  encode(
    trustedIssuerPartition,
    expectedAudience,
    tokenKind,
    rawOpaqueAccessToken
  )
)
```

If the same service runs multiple tenant policy contexts, you may also need to include the **tenant recipient/authorization context** in the key or strictly verify tenant binding/epoch after cache lookup. `encode(...)` must have unambiguous length boundaries.

### 29.1. Why not use `sub`?

One user holds multiple tokens with differing tenants/scopes/expiries. Caching by subject lets T-Alpha fetch T-Beta's cached principal, violating tenant isolation.

### 29.2. Why not use the raw token as a Redis key?

A bearer token is a credential; if Redis diagnostics/backups/metrics leak keys, the token leaks. An HMAC-protected digest mitigates this risk, though keys/fingerprints remain linkable sensitive data and must not go into public metric labels.

### 29.3. Cached verified snapshots must maintain a fixed deadline

`cacheNotAfter` must not exceed `exp`, the AS token validity upper bound, the accepted revocation staleness budget, and the tenant membership freshness policy. L2→L1 promotion must not reset the TTL.

### 29.4. Caching per-tenant authority

A snapshot for Alpha does not apply to Beta; for multi-tenant tokens, verify per-tenant grants and membership. Caching authorization decisions like `canRead(alpha,doc42)` requires its own key/TTL/invalidation if cached, and can be riskier than caching token metadata.

### 29.5. Negative cache

Cache `active=false` only when the AS returns a confirmed inactive status, bounding TTL and cardinality. Never negative-cache AS HTTP 401 caller/timeout/5xx/429 as an inactive token.

## 30. Revocation and tenant-scoped invalidation

When tenant Alpha is suspended or user membership is revoked:

1. AS/IAM commits the authoritative state.
2. Revokes the token/grant or bumps the tenant/user membership epoch per policy.
3. Publishes trusted invalidation/tombstone events.
4. RS local L1, distributed L2, and policy caches receive the invalidation.
5. RS stops accepting the token upon event receipt or absolute TTL deadline.
6. Measure end-to-end effective denial latency across RSs/regions.

### 30.1. Stale-write race

```mermaid
sequenceDiagram
    autonumber
    participant RS as Resource Server
    participant AS as Authorization Server
    participant Cache as Verified Cache
    participant IAM as Tenant IAM

    RS->>AS: Introspect T at version 11
    IAM->>AS: Remove membership Alpha / revoke version 12
    AS-->>IAM: Authoritative commit
    IAM->>Cache: Invalidate T / tombstone v12
    AS-->>RS: Old response active=true v11
    RS->>Cache: Attempt store active=true v11
    Cache-->>RS: Reject by version/fencing rule
    Note over RS: Deny T if known revoke overrides
```

Simply deleting the cache key is not enough: an in-flight request may write back the stale active state. Versioning/tombstones/fencing or authoritative consistency must prevent resurrection.

### 30.2. Tenant-wide suspension

If Alpha is suspended, you may need to invalidate all grants/tokens of the tenant using a tenant epoch rather than enumerating individual tokens. The epoch must be trusted/monotonic per policy, never chosen by the Client.

### 30.3. Illustrative SLO

For instance, “every RS blocks access for a user removed from a tenant within 5 seconds” is a **hypothetical internal SLO**, not mandated by RFC 7662. With a 30-second positive cache TTL and no guaranteed invalidation, the system cannot claim to meet it.

### 30.4. During an AS outage

Without a valid, policy-compliant verified snapshot, fail closed. For sensitive actions (tenant admin, financial, role granting), fresh verification may be required; an unexpired cached snapshot must not bypass that rule.

## 31. Multi-AS/multi-issuer: avoiding colliding tenant names across trust domains

AS-A and AS-B both have `tenant_id="alpha"`. Those two Alphas **are not necessarily the same customer identity**.

### 31.1. Trusted issuer registry

- Issuer aliases are configured via secure deployment/IAM.
- Each AS has an allowlisted introspection endpoint and dedicated RS Client authentication.
- Tenant identifiers are namespaced by issuer/trust domain.
- Caches/policies must not merge two issuers using the same `tenant_id` string.
- Never “try every AS until active=true”.

### 31.2. Opaque tokens do not allow decoding the issuer

Opaque token strings should not be parsed by arbitrary prefixes to select an AS unless the AS defines a trusted routing contract and the app validates the format strictly. Route selection needs trusted tenant/resource context, not unverified token claims.

### 31.3. SSRF through tenant-to-AS mapping

If a Client sends `X-Tenant-ID: http://attacker.test` and the RS uses it as an introspection URL, the raw bearer token and RS credential can be exfiltrated. Pin allowlisted AS URLs, verify TLS/hostnames, and disable auto-following untrusted redirects.

### 31.4. Cross-region failover

A backup AS replica may not yet see a revocation/tenant suspension. Fail over only to trusted replicas of the same issuer with consistency meeting the SLO; never trade availability for accepting revoked memberships.

## 32. Sender-constrained access tokens do not waive tenant checks

Plain opaque Bearer tokens can be replayed by anyone holding the string. DPoP/mTLS-bound tokens increase protection, yet still do not replace tenant scoping.

- **DPoP (RFC 9449):** RS verifies proof signature, key thumbprint, HTTP method/URI, timestamp, `ath`, and replay/nonce policy on every request.
- **mTLS-bound (RFC 8705):** RS verifies Client certificate/key binding against the verified TLS context and `cnf` metadata if used by the profile.
- **Tenant boundary:** still check token tenant grant, current membership, scopes, and object ACLs.
- **Cached introspection:** verified token status does not replace a fresh DPoP proof/certificate binding on a new request.

### 32.1. Gateway TLS termination

If mTLS terminates at the gateway, the RS may only trust certificate context forwarded over authenticated trusted hops and must strip Client-sent spoofed forwarded headers.

### 32.2. Replay and tenant

A stolen Alpha token might be tried on Beta and must be denied as a tenant mismatch. Sender constraints mitigate replay of that token even within Alpha; the two defensive layers reinforce each other.

## 33. Delegated administration and legitimate cross-tenant access

Not every cross-tenant action is an attack: a provider's support engineer or billing aggregator may be granted permission to administer multiple tenants.

### 33.1. Cross-tenant permissions must be explicit

For instance, a support operator has a list of **approved tenant assignments** in IAM, granted limited scopes and short lifetimes. Never grant a global `tenant:*:admin` scope without explicit design/security approval.

### 33.2. Just-in-time (JIT) access

For high-sensitivity operations, require approval/time-boxing, step-up MFA, ticket/reason, auditing, fresh membership/tenant policy checks, and immediate revocation once the support session ends.

### 33.3. Confused deputy

A support backend holds a broad machine credential, receives a user request for `tenant=beta`, and uses its own credential to call the Beta API without verifying the user was delegated Beta. The backend becomes a **confused deputy**. You must pass and check the end-user authorization context, not just service identity.

### 33.4. Service-to-service authorization

Every downstream service must check intended audience, tenant grant, and object-level policy; never skip tenant checks just because a request arrived from a trusted gateway.

## 34. HTTP error semantics avoiding cross-tenant data leaks

| Scenario | Error category | Typically appropriate response |
|---|---|---|
| Missing bearer on protected route. | Authentication absent. | 401 + Bearer challenge. |
| Inactive/expired token. | Authentication invalid. | 401 `invalid_token`. |
| AS timeout/5xx; no verified evidence. | Verification unavailable. | Fail closed; 503 per custom error contract. |
| Active token missing `documents:read`. | Insufficient scope. | 403 `insufficient_scope`. |
| Alpha token accessing Beta. | Tenant authorization deny. | 403 or safe 404 per policy. |
| Alpha user lost membership. | Tenant entitlement deny. | 403 or safe 404. |
| Right tenant but private document. | Object authorization deny. | 403 or safe 404. |
| Tenant/document does not exist. | Resource not found. | 404, avoiding enumeration. |

AS HTTP 401 when the RS calls introspection **does not equal** RS HTTP 401 to the Client. AS HTTP 401 can mean the RS Client secret is wrong.

### 34.1. Do not reveal whether a tenant exists

If an API returns 403 for valid tenant Beta and 404 for an unknown tenant, an attacker can enumerate tenants. Where needed, return a uniform safe 404 for unauthorized resources/tenants, without putting `tenant_id`/member lists in error bodies.

### 34.2. Tiered logging

Operators may need `TENANT_MISMATCH`, `SCOPE_MISSING`, or `OBJECT_DENIED` in protected audits. Clients receive brief messages without seeing role assignments of other tenants.

### 34.3. Do not create fallback identities

During an introspection outage, never assign tokens to a default tenant or `ROLE_ADMIN` to keep the system running. **Fail closed** when lacking a qualifying verified snapshot permitted by the route policy.

## 35. Threat model: attackers attempting to cross tenant boundaries

In multi-tenant SaaS, attackers can be:

- A legitimate Tenant Alpha user trying to read Beta's data.
- An integrated OAuth Client granted narrow scopes trying to escalate tenant/action.
- An insider holding Alpha tenant admin without Beta access.
- Someone who stole an Alpha bearer token and probes all tenant IDs.
- A broadly privileged backend service tricked into acting as a confused deputy.
- An attacker inducing outages to exploit stale token/membership caches.
- A multi-tenant partner whose credentials are leaked or grants change.

### 35.1. Common attack vectors

| Technique | How it happens | Countermeasure |
|---|---|---|
| **Cross-tenant IDOR** | Using a Beta document ID on an Alpha route. | Tenant-scoped DB predicate + ACL. |
| **Tenant header spoofing** | Adding `X-Tenant-ID: beta` to override the token. | Distrust Client headers; bind token/path/resource. |
| **Scope substring** | `tenant:alpha-extra` matches `tenant:alpha`. | Exact scope strings and canonical tenants. |
| **Scope union confusion** | Alpha write + Beta read combined into Beta write. | Per-tenant intersection, no union. |
| **Issuer mix-up** | AS-A token uses AS-B cached metadata. | Issuer partitioning, trusted registry, exact issuer/aud. |
| **Client/tenant mix-up** | Service Client “alpha” inferred as tenant Alpha. | Trusted AS registration/policy binding. |
| **Confused deputy** | Over-privileged backend serves requests for undelegated tenant. | On-behalf-of/delegation checks and downstream authz. |
| **Stale membership** | User removed while cached role lingers. | Short bounded TTL, tenant epoch, invalidation, fresh-only. |
| **Wildcard escalation** | `tenant:*:write` treated as admin for all tenants. | No default wildcards; explicit privileged profile. |
| **Host/path ambiguity** | Proxy decodes tenant differently from service. | Canonical mapping, trusted proxy config. |
| **Resource reference leak** | Alpha row links Beta resource; service returns object. | Tenant-scoped FK/policy and sharing ACL. |
| **SSRF/introspection redirect** | Dynamic AS URI built from tenant input. | HTTPS allowlist, no untrusted redirects. |

### 35.2. Do not trust GET routes lightly

A GET endpoint can export millions of records containing PII or tenant secrets. Classify risk by data/operation, not solely by HTTP method.

### 35.3. Tenant isolation is an invariant, not a feature flag

A `multitenancy.enabled=false` setting in an API protecting multiple customers' data can become a bypass. Any bypass/impersonation gates must require approval, auditing, trusted identities, and automatic expiration.

## 36. Token security and privacy of tenant metadata

Opaque tokens hide content from the token holder, **not making raw tokens non-sensitive**: leaked bearer tokens can still be replayed.

### 36.1. Do not log credentials

- Never log `Authorization: Bearer ...`.
- Never log outbound introspection form bodies `token=...`.
- Never log RS Basic client-secrets or mTLS private keys.
- Never put raw tokens into Redis keys or Prometheus labels.
- Never write full introspection responses containing tenant names, subjects/roles/PII into request logs.
- Never use untrusted tenant IDs as high-cardinality metric labels.

### 36.2. Tenant membership is sensitive metadata

A response containing `tenant_grants=[alpha,beta,gamma]` can reveal a user's commercial relationships. The AS should expose only metadata needed by the authorized RS caller. The RS must enforce data minimization and retention/access controls.

### 36.3. Protected auditing

Subject/client, canonical tenant ID, resource ID, action, and decision class may be logged to a **restricted security audit** under dedicated policies and access controls. Never dump them into public dashboards, traces, analytics, or user-visible errors.

### 36.4. HMAC cache digests are not harmless identities

HMAC(token) reduces raw token exposure in cache keys, yet the fingerprint can still track a user/token over time and explode metric cardinality. Never use it as a Prometheus label.

## 37. Observability: measuring scope and tenant denials separately

Metrics can use low-cardinality dimensions:

| Metric (illustrative name) | Event | Suggested labels |
|---|---|---|
| `oauth.opaque.introspection.total` | RS outbound introspection attempt/result. | Trusted issuer alias, result class. |
| `oauth.opaque.token.validation.total` | Active/inactive/invalid/wrong-aud. | Result class, route tier. |
| `oauth.tenant.authorization.total` | Tenant-specific authz decision. | allow/deny + reason class. |
| `oauth.tenant.membership.check.total` | DB/IAM membership decision. | allow/deny/dependency-error. |
| `oauth.tenant.object.denied.total` | Object ACL/tenant predicate denial. | Rule class, route template. |
| `oauth.tenant.cache.snapshot.age` | Age when positive cache is used. | Issuer alias, route tier. |
| `oauth.tenant.revocation.delay` | Authoritative membership revoke → last RS denial. | Region, risk tier. |
| `oauth.tenant.scope.mismatch.total` | Insufficient token scope. | Scope class, never arbitrary raw scopes. |
| `oauth.tenant.crossdomain.test.failure` | Synthetic isolation tests detect unauthorized allow. | Test class, environment. |

These are **application-chosen names**, not default Spring-emitted metrics.

### 37.1. Separate authentication, tenant, and object outcomes

If a token is inactive, do not report tenant mismatch as the primary cause. If active with wrong tenant, do not report expired user token. If right tenant but private document, record object ACL denial rather than mixing with authorization server outages.

### 37.2. Do not expose tenant IDs in public metric labels

There may be millions of tenants. Use `tenant_tier=enterprise|standard` or trusted region/risk tier for aggregate analysis, routing tenant-specific audits to separate protected storage.

### 37.3. Security correctness alerts

A synthetic Alpha token accessing Beta, a wrong-audience token being accepted, or a known-revoked token retaining access past SLO is a **security alarm**, not a cache hit-ratio warning.

### 37.4. SLOs do not start at the revoke HTTP 200 timestamp

Measure from the AS/IAM authoritative removal commit until the last RS stops allowing requests across all protected routes/regions; if L1 caches, event queues, and replicas exist, tests must cover all of them.

## 38. Tenant switching, caches, and race conditions

A user has two tabs open:

```text
Tab A: current tenant Alpha, token T-Alpha.
Tab B: current tenant Beta, token T-Beta.
```

A global mutable `currentTenant` middleware variable can push T-Beta onto an Alpha request during a race.

### 38.1. The backend must still block

The RS must never assume the Client picked the right token. It checks verified `tenant_id` vs the resource's canonical tenant. Cross-tab bugs turn into safe 403s instead of returning Beta data by mistake.

### 38.2. Frontend token store

Token lookup keys can include audience/tenant/trusted AS context; never use a single global `accessToken` variable in a complex multi-tenant app without an explicit selection policy.

### 38.3. Business data caches

Even with correct token validation, response caches like CDNs/HTTP caches risk cross-tenant leakage if keys omit tenant/authorization context. Configure `Cache-Control: private/no-store` appropriately for sensitive data and audit gateway cache keys.

### 38.4. Database connection reuse

With RLS/session tenant variables, connection pools must reset context when returning connections. An Alpha request must never leak an Alpha tenant session variable into a Beta request.

### 38.5. Async and message queues

Alpha background tasks must carry trusted tenant routing and be authorized by service IAM; never reuse mutable ThreadLocal tenant contexts from prior requests.

## 39. Per-tenant scope testing matrix: 80 scenarios

Tests should simultaneously verify **HTTP status, authenticated principal, trusted tenant binding, authorities, query tenant predicate, controller side effects, cache/revocation behavior, and log privacy**.

| # | Group | Scenario | Required outcome |
|---|---|---|---|
| 1 | Token | Missing Bearer token on protected route. | 401/deny; no data read. |
| 2 | Token | Malformed Bearer header. | Reject; no principal created. |
| 3 | Token | AS HTTP 200 `active=true`. | Passes authentication only; continue policy. |
| 4 | Token | AS HTTP 200 `active=false`. | Reject; no fallback cached allow. |
| 5 | Token | AS `active="true"` String. | Protocol failure; do not coerce. |
| 6 | Token | AS missing `active`. | Reject; no default allow. |
| 7 | Token | Token `exp` in the past. | Reject, even if cache entry remains. |
| 8 | Token | Token `exp` equals `now`. | Reject. |
| 9 | Token | AS introspection caller HTTP 401. | Caller config/dependency error; not inactive. |
| 10 | Token | AS 429/5xx/timeout. | Fail closed; no principal created. |
| 11 | Token | AS TLS certificate mismatch. | Fail closed; never trust-all. |
| 12 | Token | Refresh token presented as access token. | Reject token-type confusion. |
| 13 | Audience | Billing token used at Documents API. | Reject wrong audience. |
| 14 | Audience | Fake audience with suffix `.attacker.test`. | Exact match rejects. |
| 15 | Audience | `aud` collection contains intended resource. | Exact membership validation. |
| 16 | Audience | `aud` missing per contract. | Deny or equivalent verified binding. |
| 17 | Tenant | T-Alpha calls Alpha path. | Passes tenant matching; still check object ACL. |
| 18 | Tenant | T-Alpha calls Beta path. | Deny tenant mismatch. |
| 19 | Tenant | T-Alpha, `X-Tenant-ID=beta`. | Header does not override token. |
| 20 | Tenant | Path Alpha, header Beta. | Does not alter tenant security context. |
| 21 | Tenant | POST body contains `tenant_id=beta`. | Does not create Beta record with Alpha token. |
| 22 | Tenant | Path `alpha-extra`, Alpha token. | Reject exact mismatch. |
| 23 | Tenant | Case `ALPHA` vs `alpha`. | Consistent canonical registry policy. |
| 24 | Tenant | Encoded slash/double-decode tenant. | Reject ambiguous routing. |
| 25 | Tenant | Non-existent tenant. | Deny/safe 404; no default fallback. |
| 26 | Tenant | Suspended tenant. | Deny per authoritative policy. |
| 27 | Tenant | Tenant slug renamed. | Stable internal tenant binding stays safe. |
| 28 | Tenant | AS-A Alpha token in AS-B Alpha context. | Deny cross-issuer mix-up. |
| 29 | Tenant | User has Beta membership but uses T-Alpha. | Deny because token binding remains Alpha. |
| 30 | Tenant | AS returns `tenant_id` as number/list instead of String. | Reject per schema. |
| 31 | Scope | T-Alpha `documents:read` GET Alpha. | Passes scope; still check object checks. |
| 32 | Scope | T-Alpha read-only attempts POST Alpha. | 403 insufficient scope. |
| 33 | Scope | T-Alpha write attempts POST Beta. | Deny tenant. |
| 34 | Scope | `documents:read-all` matches `documents:read`. | Exact match rejects. |
| 35 | Scope | Namespaced `tenant:alpha-extra:...`. | Does not match `tenant:alpha:...`. |
| 36 | Scope | Scope missing per contract. | Deny; no default full access. |
| 37 | Scope | Unregistered wildcard `tenant:*:write` scope. | Do not interpret wildcard automatically. |
| 38 | Scope | Scope has case/Unicode variant. | Exact/canonical policy applied. |
| 39 | Scope | Multi-grants Alpha write, Beta read, token-wide read. | Alpha write still denied by global scope. |
| 40 | Scope | Multi-grants Alpha write, Beta read, token-wide write. | Beta write denied. |
| 41 | Membership | Alpha viewer user, read token. | Read if object policy passes. |
| 42 | Membership | Alpha viewer user, write token. | Write denied by role. |
| 43 | Membership | Alpha editor user, read-only token. | Write denied by token scope. |
| 44 | Membership | User removed from Alpha. | Deny per freshness/revocation policy. |
| 45 | Membership | IAM outage on fresh-required route. | Fail closed. |
| 46 | Membership | Membership epoch newer than cached token. | Deny/invalidate stale. |
| 47 | Membership | Stale membership event arrives after revoke. | Tombstone/version wins. |
| 48 | Membership | User lacks Beta membership. | Deny regardless of active Alpha token. |
| 49 | Object | Alpha path with document belonging to Beta. | Scoped query returns no row. |
| 50 | Object | Alpha document private to user. | Deny object ACL. |
| 51 | Object | Alpha document references Beta invoice. | Cross-reference policy denies. |
| 52 | Object | DELETE by ID missing tenant predicate. | Negative test catches bug. |
| 53 | Object | Postgres RLS connection retains prior tenant. | Context reset/invariant holds. |
| 54 | Object | Async job uses tenant from untrusted header. | Reject untrusted context. |
| 55 | OAuth | AS issues Alpha token from Client-requested Beta tenant. | Issuance policy denies. |
| 56 | OAuth | Client switches dropdown to Beta, keeps sending Alpha token. | RS denies. |
| 57 | OAuth | Refresh Alpha grant arbitrarily requests Beta token. | AS authorizes/denies per grant. |
| 58 | OAuth | M2M Client lacks `sub`. | Separate service identity policy passes. |
| 59 | OAuth | Client ID contains “alpha” but registered to Beta. | Do not parse Client ID as tenant. |
| 60 | OAuth | Token audience valid, tenant binding wrong. | Deny tenant. |
| 61 | Cache | L1 hit T-Alpha used for Alpha. | Validate exp/issuer/aud/tenant/revocation. |
| 62 | Cache | L1 T-Alpha used for Beta. | Deny despite cache hit. |
| 63 | Cache | Promoted L2 entry resets TTL. | Test fails; keep fixed deadline. |
| 64 | Cache | Cache key solely by `sub`. | Detect cross-token/tenant reuse. |
| 65 | Cache | Missing cache issuer partition. | Detect cross-AS collision/mix. |
| 66 | Cache | AS timeout negative-cached as inactive. | Reject incorrect state classification. |
| 67 | Cache | AS confirms inactive after positive cache. | Invalidate/deny. |
| 68 | Cache | Stale active write after revoke tombstone. | Atomic fencing rejects. |
| 69 | Cache | Lost L1 invalidation event. | TTL still bounds security SLO. |
| 70 | Cache | Restoring backup with old cached grant. | Must not resurrect revoked access. |
| 71 | Abuse | X-Tenant-ID controls AS URL. | SSRF/token exfiltration prevented. |
| 72 | Abuse | AS returns 307 untrusted redirect. | Never forward token/secret. |
| 73 | Abuse | Raw Bearer token in cache keys/logs. | Redaction/security tests fail. |
| 74 | Abuse | Unbounded Tenant ID/subject in metric labels. | Bound cardinality/privacy. |
| 75 | Abuse | App-wide admin fallback on AS error. | Fail closed; no permitAll. |
| 76 | Abuse | DPoP-bound token missing proof. | Deny; cache does not waive. |
| 77 | Abuse | mTLS-bound token missing verified certificate. | Deny. |
| 78 | E2E | Issue Alpha→read Alpha→attempt Beta. | Alpha permitted, Beta denied. |
| 79 | E2E | Remove Alpha membership→revoke→multi-RS deny. | Meets end-to-end security SLO. |
| 80 | E2E | Two issuers, same tenant slug, same API. | Trust isolation prevents metadata mixing. |

### 39.1. Unit vs integration vs e2e

- **Unit:** exact scope parsing, tenant ID comparison, custom metadata validation, role intersection.
- **Integration:** raw Bearer header through Spring filter + fake AS introspection + scoped repository, verifying responses/side effects.
- **E2E:** issue, introspect, switch tenant, member removal, revocation, cache invalidation across multiple RSs/regions.
- **Concurrency:** stale in-flight introspection vs revocation/membership epoch, multi-tab switching, RLS connection reuse.
- **Chaos:** AS timeout/HTTP 429/5xx, Redis outage, stale AS replica, lost invalidation event.

### 39.2. `opaqueToken()` MockMvc helper does not test HTTP introspection

`spring-security-test` can create a fake principal to test route/method authorization. However, it **does not prove AS HTTP calls, custom tenant metadata parsers, TLS, caching, and revocation**. Use raw synthetic `Authorization: Bearer T` + fake AS/HTTP transport integration tests for those parts.

### 39.3. Controller must not execute on failure

For wrong tenant/scope/expiry/membership, verify both HTTP status **and** zero DB mutations, messages, or downstream calls. A test asserting only HTTP 403 while the service already wrote a Beta row is inadequate.

## 40. Case study A — Alpha token reads Beta document due to missing tenant predicate

### 40.1. Context

The Documents API implements:

```java
@GetMapping("/api/tenants/{tenantId}/documents/{id}")
@PreAuthorize("hasAuthority('SCOPE_documents:read')")
DocumentDto get(@PathVariable String tenantId, @PathVariable UUID id) {
    return repository.findById(id)
        .map(DocumentDto::from)
        .orElseThrow();
}
```

User Alpha has an active token with scope `documents:read`. An attacker guesses a Beta document ID and calls route `/api/tenants/alpha/documents/{betaId}`.

### 40.2. Why was it leaked?

- Route checks scope without comparing verified `tenant_id` against path.
- Repository query `findById` lacks a tenant predicate.
- No object ACL.
- The Client putting Alpha in the path does not prove the row belongs to Alpha.

### 40.3. Fixing at the right layers

Add verified `tenant_id` check, current membership check, query `findByIdAndTenantId`, and object ACL; use safe 404/403. Test a Beta ID on the Alpha path and verify **zero response body and zero side effects**.

### 40.4. Lesson

**Scope checks are necessary but insufficient.** Cross-tenant BOLA commonly lives in service/data access, not merely Bearer authentication.

## 41. Case study B — Scope string permits prefix-colliding tenant

### 41.1. Context

A service uses namespaced scopes:

```text
tenant:alpha-extra:documents:read
```

Check:

```java
if (scopeString.contains("tenant:alpha")) {
    return allow();
}
```

### 41.2. Root cause

Substring matching does not verify exact scope tokens, exact tenant IDs, or exact actions. Scope names may also contain special characters defined by AS/RS.

### 41.3. Fix

Use a tokenized scope set/authorities, compare exact `SCOPE_tenant:alpha:documents:read`, and verify canonical tenant, resource ownership, and membership. Add regression tests for `alpha`/`alpha-extra`/`alpha2` and `documents:read-all`.

### 41.4. Lesson

**You cannot replace a policy parser with `contains()`/`startsWith()`.**

## 42. Case study C — Dropdown switches to Beta while request still carries Alpha token

### 42.1. Context

A user belongs to Alpha and Beta, each tenant with its own token. The frontend uses a global `currentToken`; two tabs switch tenants concurrently.

### 42.2. Symptom

The Beta tab sends the Alpha token on a Beta request. Occasional HTTP 403s occur, and the team proposes “if the user belongs to both, allow using the old token”.

### 42.3. Risk

Allowing by general membership while ignoring token tenant binding breaks grant/audience isolation. If the user is later revoked from Beta, this logic could keep allowing access due to stale cached user roles.

### 42.4. Fix

The Client selects tokens by **trusted tenant+audience context** and avoids mutable global state. The RS maintains strict tenant matching. When Beta is needed, the AS issues a Beta-bound token per authorization/consent policy. Log sanitized mismatches to debug UX.

### 42.5. Lesson

**A frontend token-selection bug must result in a safe backend denial, never solved by dropping tenant boundaries.**

## 43. Case study D — Member removed from tenant while introspection cache stays active

### 43.1. Context

The AS issues an Alpha-bound token with a 30-minute TTL; the RS caches positively for 30 seconds. The user is removed from Alpha, yet AS/RS do not invalidate immediately.

### 43.2. Impact

The user can continue accessing Alpha until TTL/AS state reflects the change; for sensitive data, this can violate the membership-removal SLO.

### 43.3. Fix

- Authoritative AS/IAM membership removal commit.
- Revoke related tokens/grants or bump the tenant membership epoch.
- Invalidation/tombstone events to RS L1/L2 caches.
- Fixed cache deadline not exceeding accepted budget.
- Fresh membership check for critical operations.
- Ground-truth synthetic probes to each RS/region.

### 43.4. Lesson

**An active token does not mean tenant privileges remain valid at the moment business policy requires.** SLOs must cover membership changes.

## 44. Case study E — Multi-tenant service token becomes a confused deputy

### 44.1. Context

The Support backend holds a machine token allowed to read profiles across multiple tenants. API:

```http
GET /support/export?tenant_id=beta
Authorization: Bearer <USER_ALPHA_TOKEN>
```

The Support backend only verifies the Alpha user is authenticated, then uses its global machine credential to export Beta's data.

### 44.2. Why is this dangerous?

The machine token holds broader permissions than the end-user token, turning the backend into a **confused deputy**. There is no step verifying the user/delegation is allowed to export Beta.

### 44.3. Fix

- Verify on-behalf-of user/client authorization for Beta.
- Bind explicit tenant selection and action-scoped delegation.
- Downstream RS checks audience, scopes, tenant grant, and object policy.
- Use short-lived scoped service tokens when possible.
- Audit operator identity, target tenant, ticket/reason, and output.
- Never return data from another tenant just because the service has technical permissions.

### 44.4. Lesson

**Service-to-service trust does not replace end-user tenant authorization.**

## 45. Case study F — Multi-issuer and Redis cache mix up two Alphas

### 45.1. Context

A provider integrates AS-A and AS-B. Both have tenant slug `alpha`, and a gateway caches introspection solely by `sub` or raw token string.

### 45.2. Impact

Principals/tenant grants from AS-A can be used for AS-B, or tokens issued for Billing can be used at Documents, leading to cross-trust-domain substitution.

### 45.3. Fix

Cache keys include a protected token digest + trusted issuer partition + audience/recipient context. Check exact issuer/resource/tenant grants after cache lookup, use separate Client credentials per AS, and never send tokens to multiple ASs to “try”.

### 45.4. Lesson

**A tenant name only has meaning within the right trust namespace and recipient context.**

## 46. Case study G — Global admin wildcard grants overly broad access

### 46.1. Context

The AS issues scope `tenant:*:documents:write` to a support user. The backend interprets `*` as “all tenants” without review or expiry/approval. A leaked token can write data across all tenants.

### 46.2. Risk

Blast radius is huge, lacking time-boxing, tenant-specific auditing, or security step-up. OAuth does not standardize `*` automatically, so this is an application-widened privilege.

### 46.3. Fix

Design privileged operations separately: explicit allowed tenants, MFA/step-up, just-in-time approval, short TTL, sender proof, auditing, fresh verification, and full revocation/suspension on incident.

### 46.4. Lesson

**Tenant wildcards are a privileged capability that must be governed, not a convenient scope syntax.**

## 47. Runbook when wrong-tenant access is detected

### Step 1 — Confirm the event

Inspect request ID, route template, service/region, trusted AS alias, decision classes. Never request raw Bearer tokens in tickets or logs.

### Step 2 — Identify principal and token provenance

From protected audits, identify the verified issuer/audience/Client/subject/tenant binding/scope; avoid relying on untrusted headers or un-introspected claims.

### Step 3 — Distinguish token errors from tenant errors

- Inactive/expired token: authentication failure.
- AS HTTP 401 caller: RS Client secret/permission issue.
- Active token, wrong audience: resource validation failure.
- Active token, wrong tenant: tenant authorization failure.
- Right tenant, missing scope: scope authorization failure.
- Right tenant/scope, wrong document: object ACL/data isolation failure.

### Step 4 — Inspect controllers/repositories

Search code paths for `findById` without a tenant predicate, global data caches, missing object ACLs, cross-tenant references, or asynchronous workers lacking tenant context.

### Step 5 — Inspect tenant routing

Check trusted proxy/Host/X-Forwarded headers, canonical tenant registry, and path decoding; ensure Clients cannot override the token's tenant.

### Step 6 — Inspect AS issuance

Review Client permissions, consent, tenant-grant issuance, and `tenant_id`/`tenant_grants` metadata. If the AS issued wrong scopes/tenants, revoke affected tokens/grants and fix policy.

### Step 7 — Inspect cache isolation

Verify L1/L2 keys include issuer/recipient namespaces, fixed expiry, tenant epochs, and invalidation. Never log raw cache keys if they contain tokens.

### Step 8 — Inspect membership changes

Check whether the user/client was recently removed from the tenant, whether AS token revocation occurred, and whether stale events/replica lag or membership caches exceeded the SLO.

### Step 9 — Stop further spread

Use incident-approved controls: disable affected cross-tenant paths, revoke exposed tokens, invalidate unsafe cache partitions, turn on fresh-only for critical routes. Never replace with global `permitAll` or disable TLS validation.

### Step 10 — Assess leaked data

Using authorized audits and restricted DB access logs, identify accessed objects/tenants and any downloads/exports/updates; handle notifications/legal steps per incident policy.

### Step 11 — Run negative tests post-recovery

Test Alpha tokens on Beta, wrong scope/aud/issuer, stale membership, revoked tokens, async paths, and gateway forwarding. Verify zero unauthorized DB reads/writes.

### Step 12 — Postmortem

Document where the trust boundary broke, root cause, timestamps, affected tenant scope, mitigations, revocation SLO, needed tests/alerts, and owner. Never conclude “opaque tokens are insecure” when the cause was missing tenant-aware authorization.

## 48. Design and code review checklist

1. Is tenant binding explicitly defined in the AS/RS token metadata contract?
2. Is `tenant_id` recognized as a custom extension rather than assumed mandatory by RFC?
3. Is Client tenant selection authorized server-side by the AS?
4. Is AS issuance scope the intersection of Client, subject/delegation, consent, and tenant policy?
5. Are `sub`, `client_id`, `tenant_id`, and `aud` distinguished?
6. Do Client Credentials/M2M have a separate service identity policy?
7. Is an Alpha refresh grant blocked from unauthorized minting of Beta tokens?
8. Is a single-tenant token prevented from being used in another tenant?
9. Do multi-tenant tokens check the exact grant entry per tenant/action?
10. Do namespaced scopes use exact matching rather than substrings?
11. Are unapproved/ungoverned `*` wildcards absent?
12. Are issuer/audience verified independently of tenant?
13. Is AS `active=true` treated as authentication state rather than automatic authorization?
14. Are header/query/body/path tenant IDs never trusted as permissions?
15. Are tenant slugs canonicalized via a trusted registry rather than prefix-matched?
16. Do gateway internal tenant headers have an authenticated hop and strip spoofed headers?
17. Do database queries include tenant predicates and object ACLs?
18. Do create/update/delete avoid cross-tenant writes/IDOR?
19. Are RLS/session variables reset between pooled connections?
20. Do async jobs carry trusted tenant context and authorization?
21. Are current membership/role policies checked within the freshness SLO?
22. Does an owner role in tenant A fail to automatically become global admin?
23. Is scope treated only as an upper bound, preventing roles from escalating token scopes?
24. Are sender-bound token proofs verified on every request?
25. Do cache keys contain a protected token digest + trusted issuer/recipient context?
26. Do cache snapshots have an immutable deadline not exceeding `exp`/revocation budget?
27. Do known revocation/tenant epoch tombstones beat cached allows?
28. Is atomic fencing present to block stale cache writes?
29. Are AS outages/caller auth 401s never negative-cached as inactive?
30. Do admin/financial routes require fresh-only checks if mandated by policy?
31. Are AS introspection URIs HTTPS/allowlisted with no untrusted redirects?
32. Are raw Bearer tokens, Client secrets, and multi-tenant PII excluded from logs?
33. Do metrics use low-cardinality trusted labels rather than arbitrary tenant IDs?
34. Do HTTP 401/403/safe 404 semantics avoid leaking tenant existence?
35. Are there raw Bearer + mock AS integration tests, not just the `opaqueToken()` helper?
36. Are there tests for Alpha token reading Beta and Beta ID on Alpha paths?
37. Are there tests for current membership removal/revocation events and multi-node SLOs?
38. Are there tests for multi-AS same tenant slug/cross-audience?
39. Do an incident runbook and a scoped kill switch exist?
40. Is there governance for cross-tenant delegated support/global admins?

## 49. Common misconceptions

| Misconception | Correct explanation |
|---|---|
| “An `active=true` token suffices to access every tenant.” | Active is token-state evidence, not a substitute for tenant/resource authorization. |
| “`documents:read` permits reading all documents.” | Scopes must combine with tenant, membership, and object ACLs. |
| “`tenant_id` is always an RFC 7662 claim.” | It is custom metadata requiring an explicit contract. |
| “`aud` is the tenant ID.” | Audience identifies the resource; tenant limits the data domain. |
| “`client_id` contains alpha, so it belongs to Alpha.” | A Client ID string does not prove tenant entitlement. |
| “`sub` is the tenant.” | Subject is typically the user/service; tenant is a separate permission space. |
| “The user is a Beta member, so they can use an Alpha token in Beta.” | Single-tenant tokens must keep Alpha binding; Beta needs a valid token/grant. |
| “The UI dropdown determines the tenant security context.” | Client selection is untrusted and must match token and resource. |
| “`X-Tenant-ID` sent by the browser is already trusted.” | Client-controlled headers are not authorization. |
| “The gateway already authenticated, so the service doesn't need tenant checks.” | Downstream audience/tenant/object policies are still required. |
| “`scope.contains("alpha")` is how you parse scopes.” | Substrings can match `alpha-extra` and ignore the action. |
| “`tenant:*:write` is standardized by OAuth.” | `*` has no automatic wildcard semantics; privileges must be explicit. |
| “A multi-tenant token with Alpha write and Beta read allows Beta write.” | Must check **permissions in the exact tenant entry**, intersected with token-wide scope. |
| “An Alpha editor role automatically adds write scope.” | OAuth token scope is an upper bound; never self-escalate privileges. |
| “A user with admin role is admin across all tenants.” | Roles must be tenant-bound, except dedicated global privileged designs. |
| “Checking the token tenant in the filter is enough.” | Database queries still need tenant predicates and object ACLs. |
| “Document IDs are hard-to-guess UUIDs, so IDOR checks aren't needed.” | Never treat unpredictability as authorization. |
| “`findById` after checking the path tenant is safe.” | The actual row may belong to another tenant; a scoped query is required. |
| “If GET is authorized, POST is already blocked.” | Every method/action needs its own policy. |
| “Postgres RLS automatically resets tenant context in pools.” | Connection/session isolation must be designed and tested. |
| “An Alpha refresh token can request a Beta token via query.” | The AS must authorize the new tenant per grant/Client/consent. |
| “M2M must have a human `sub`.” | Client Credentials may have only a service identity. |
| “Opaque tokens can have prefixes parsed to learn the tenant.” | Opaque token formats cannot be safely inferred by Clients/RSs. |
| “Caching by user ID is good because it reduces Redis keys.” | One user holds multiple tokens/tenants/audiences; causes cross-token reuse. |
| “An `active=true` cache can live until `exp` regardless of membership revocation.” | Tenant entitlement changes may require revocation/epoch/freshness stricter than expiry. |
| “AS HTTP 401 means the user was revoked.” | The RS introspection Client credential may be wrong. |
| “On AS timeout, drop into a default tenant to keep uptime.” | Fail-open, breaking isolation. |
| “Adding roles to principal on AS error is a fallback.” | Never create or widen permissions without evidence. |
| “A cached DPoP token doesn't need a new proof check.” | Sender proofs must still be checked on every request. |
| “An Alpha token sent to Beta is just a frontend bug.” | The backend must deny per tenant policy. |
| “Having the right scope replaces current membership.” | Tenant entitlement and token scope are two independent constraints. |
| “Logging tenant lists is fine because the token is opaque.” | Tenant memberships/PII remain sensitive; raw bearers remain credentials. |

## 50. Self-check questions and answers

**1. How do OAuth scope and tenant ID differ?**  
**Answer:** Scope limits the operations granted to the token; tenant ID defines the data/entitlement domain. Both must be checked.

**2. Is `active=true` from introspection enough to allow reading Beta?**  
**Answer:** No. Issuer/audience/type/exp, Beta binding/grant, membership, and object ACLs are also needed.

**3. Is `tenant_id` a mandatory standard RFC 7662 field?**  
**Answer:** No; it is an extension. If needed, AS and RS must establish a verified metadata contract.

**4. Why doesn't a Client sending `X-Tenant-ID=beta` prove Beta permissions?**  
**Answer:** Headers are Client-controlled. They are request inputs, not authoritative entitlements.

**5. Can a single-tenant Alpha token be used in Beta if the user holds Beta membership?**  
**Answer:** No. The Alpha token remains bound to Alpha; Beta requires a validly AS-issued token/grant.

**6. Does `scope=documents:read` allow reading every Alpha document?**  
**Answer:** No; current membership/role, object ACL/ownership, and data policy must still pass.

**7. Why is `scope.contains("tenant:alpha")` dangerous?**  
**Answer:** It can match `tenant:alpha-extra` and omits checking the action. Use exact scope-token comparison.

**8. Does `tenant:*:documents:write` mean wildcard under standard OAuth?**  
**Answer:** No. If an application defines wildcards, it needs separate privileged policies and guardrails.

**9. A multi-tenant token has Alpha write and Beta read. Does it have Beta write?**  
**Answer:** No. Check the exact Beta grant entry, and token-wide scopes must also permit writing.

**10. Token metadata has tenant Alpha and audience Billing; should Documents API accept it?**  
**Answer:** No; wrong audience must be rejected independently of tenant.

**11. Why can't `client_id` replace `tenant_id`?**  
**Answer:** One OAuth Client may hold multiple tenant grants, and Client names do not prove registered entitlements.

**12. A user is an Alpha editor, yet their OAuth token only has read. Can they write?**  
**Answer:** No, token scope is an upper bound.

**13. A user is removed from Alpha while their access token has not hit `exp`. How is this handled?**  
**Answer:** AS revocation/grant epoch, RS membership freshness, and cache invalidation/fresh-only checks within the accepted SLO.

**14. Why not cache token introspection solely by `sub`?**  
**Answer:** One subject holds multiple tokens/issuers/tenants/audiences/scopes; caching by sub can mix permissions.

**15. When a known revoked token and a cached active snapshot coexist, which takes precedence?**  
**Answer:** Authoritative revocation/tombstone wins; never fall back to a cached allow.

**16. Does AS HTTP 401 during introspection mean the Alpha token is invalid?**  
**Answer:** Not necessarily; the RS Client credentials/permissions may be wrong, yielding no verdict on the token.

**17. What happens on AS timeout and cache miss?**  
**Answer:** Fail closed; never fabricate a principal or default tenant.

**18. Why is `findById(documentId)` insufficient even if the route includes a tenant ID?**  
**Answer:** The row may belong to another tenant. Queries need a tenant predicate and object ACL.

**19. Can `@PreAuthorize` be used and scoped SQL queries omitted?**  
**Answer:** No. Defense in depth requires enforcing policies and data isolation at the repository/storage layer.

**20. Must M2M Client Credentials always have a human `sub`?**  
**Answer:** No. Check tenant-bound service/client entitlements per the AS contract.

**21. AS-A and AS-B both have tenant slug Alpha—are they the same tenant?**  
**Answer:** No. Tenant IDs must be namespaced within a trusted issuer/domain mapping.

**22. Does an already-active DPoP/mTLS-bound token still need per-request proof verification?**  
**Answer:** Yes. Separate sender proofs are never replaced by cached token status.

**23. Why can 403/404 responses leak tenant existence?**  
**Answer:** Response differences between valid and invalid tenants can create an enumeration oracle. Use a consistent safe error policy.

**24. Does a MockMvc `opaqueToken()` test prove HTTP introspection?**  
**Answer:** No. The helper creates a mock principal; raw Bearer + fake AS integration tests exercise the HTTP path.

**25. What is the single most important principle of “per-tenant scopes”?**  
**Answer:** **An active token with a valid scope only grants permissions within an AS/RS-verified tenant and on objects allowed by current membership/role/ACLs.**

## 51. Hands-on exercises

### 51.1. Exercise A — Single tenant-bound access token

Set up a fake AS issuing opaque token T-Alpha with `tenant_id=alpha` and `scope=documents:read`. The Resource Server permits GET on an authorized Alpha document, yet rejects GET on Beta.

### 51.2. Exercise B — Exact scope name comparison

Test `tenant:alpha:documents:read`, `tenant:alpha-extra:documents:read`, `tenant:alpha:documents:read-all`, and `tenant:beta:documents:write`. Write unit tests ensuring only the exact scope + tenant + action is permitted.

### 51.3. Exercise C — Multi-tenant grant intersection

Provide a token with global scope `documents:read`, Alpha read/write grants, and Beta read grant. Test that Alpha write is **still denied** due to token-wide read-only; Beta write is denied by both. After the AS issues a valid write scope specifically for Alpha, test that Alpha write passes when membership/object policies pass.

### 51.4. Exercise D — Client Credentials

Create an integration Client authorized for tenant Alpha and `invoices:read`. Have the Client try sending `tenant_id=beta`, verifying AS/RS reject it rather than trusting the Client ID string.

### 51.5. Exercise E — Document tenant predicate

Create Alpha and Beta documents with known IDs. Test `GET /api/tenants/alpha/documents/{betaId}` never returns the Beta record even with an active Alpha token holding read scope.

### 51.6. Exercise F — Membership revocation

Simulate an Alpha membership removal commit, AS revoking tokens/grants or bumping the epoch, and L1/L2 invalidation. Measure when every RS rejects the token, including when an invalidation event is lost.

### 51.7. Exercise G — Stale in-flight introspection

Use concurrency barriers so a stale v11 active response arrives after a v12 revoked tombstone. Assert atomic fencing rejects the cache write and the RS denies the token.

### 51.8. Exercise H — Multi-issuer with identical tenant slug

Configure AS-A and AS-B both with `tenant_id=alpha`. Verify caches/policies never mix claims, Client secrets, or authorizations, even when synthetic token strings match.

### 51.9. Exercise I — Header spoofing/gateway

Send Client-set `X-Tenant-ID`, fake `X-Forwarded-Host`, and encoded paths. Verify the RS trusts only sanitized trusted proxy context and still checks against the verified token tenant.

### 51.10. Exercise J — Privacy regression

Scan HTTP logs, Redis keys, metric labels, and audit exporters. Ensure raw Bearer tokens, RS Basic secrets, and full tenant_grants/subject PII do not appear where disallowed, while preserving sufficient decision reason classes for SREs.

### 51.11. Exercise K — Method security vs repository query

Test a method whose `@PreAuthorize` passes for Alpha while its repository lookup omits the tenant predicate. Write a negative test catching the IDOR, then fix it with `findByIdAndTenantId` and object ACLs.

### 51.12. Exercise L — Cross-tenant delegated support

Simulate a support operator approved to access Alpha but not Beta. A service with broad machine credentials must still deny exporting Beta; once valid scoped delegation/step-up is present, test Alpha works strictly within the permitted timeframe.

## 52. References

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS/RS/Client roles, scope syntax/semantics, Client credentials, token issuance.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` response, standard optional metadata and extension fields, authenticated callers.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token transport, `invalid_token`, `insufficient_scope`, and token leakage risks.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint, consistency/propagation considerations.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern security guidelines for OAuth 2.0, token leakage, audience, and sender constraints.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restrictions separate from tenant binding.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens versus opaque-token metadata strategies.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS token sender binding.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender proof and request-specific replay protection.
- [Spring Security Reference — Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque Resource Server/introspection setup and customization.
- [Spring Security Reference — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html): authorization decisions/manager concepts.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): request matchers/scope authorities.
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@PreAuthorize`, method parameters, and authorization.
- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `FilterChainProxy`, SecurityFilterChain.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): auto-configuration and resource server integration.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): cross-object access control problems relevant to tenant boundaries.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, deny by default, server-side authorization.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): safe security auditing and sensitive data redaction.

**Note:** Tenant scope naming, `tenant_id`/`tenant_grants`/`tenant_membership_epoch`, and tenant-specific SLOs in this lesson are **application designs/contracts**, not automatically guaranteed by RFC 7662. API/framework code snippets must be verified on your project's version and pass full integration/security tests.

## 53. Conclusion: scope only has meaning within a verified tenant and resource context

To safely enforce **per-tenant scopes** with opaque access tokens:

1. **Separate permission dimensions:** OAuth scope denotes operation, tenant binding constrains customer domain, audience constrains Resource Server, and membership/role/ACLs constrain subject and object.
2. **Trust the right source:** Client-provided requested tenant is input; **AS verified metadata** along with the tenant registry/IAM and database resource ownership are the authority.
3. **Issue purposeful tokens:** AS checks subject/Client entitlement, requested scopes, consent, tenant, and audience before issuance. Single-tenant tokens typically shrink blast radius; multi-tenant grants require per-tenant intersection checks.
4. **Validate every request:** `active=true` does not auto-permit; check exact scope, issuer/aud/type/expiry, tenant, current membership, object ACL, and sender proof when applicable.
5. **Block IDOR at the data layer:** repositories must be tenant-scoped; never skip object ACLs because UUIDs are hard to guess or a gateway already authenticated.
6. **Bound caches/revocation:** HMAC keys per trusted issuer/recipient/token context, fixed TTL/expiry/revocation SLOs, tombstones/versioning against stale writes, and no fail-open during AS outages.
7. **Test real boundaries:** Alpha tokens on Beta, wrong audience/issuer, stale membership, multi-tenant permission intersection, async/gateway/RLS paths; observe safely with token/PII-free metrics and audits.
8. **Govern special privileges:** delegated support/global admins require approval, step-up, time-boxing, least privilege, fresh verification, and auditing.

**An opaque access token that has been successfully introspected and carries `documents:read` should still only unlock reading documents belonging to the tenant for which the token was validly issued, when the subject/Client currently holds permission and object policy allows it. That is the core of per-tenant scopes in a secure multi-tenant OAuth 2.0 system.**
