# Isolating the Token Store

A SaaS platform serves multiple organizations: **Tenant Alpha**, **Tenant Beta**, and **Tenant Gamma**. Each organization has users, business data, security policies, and possibly its own OAuth clients. Applications receive an **opaque access token** to call the Orders, Billing, and Inventory APIs. Behind them, an **Authorization Server (AS)** manages token state; **Resource Servers (RS)** call **OAuth 2.0 Token Introspection (RFC 7662)** to verify that a token is active and check its audience/scope/expiration before permitting data access.

Suppose Alpha's token is:

```text
T_alpha = opq_synthetic_alpha_T
issuer  = https://auth.example
tenant  = alpha
aud     = https://api.orders.example
scope   = orders.read
```

A request:

```http
GET /tenants/beta/orders/ord-456 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_synthetic_alpha_T
```

It is **not permitted** to return Beta's data simply because the token has `active:true` and `orders.read`. Worse, if the AS looks up the wrong data partition or an RS uses a shared cache key without sufficient context, the response can end up attached to a different principal/tenant. The problem addressed in this lesson is **isolating the token store**: from where the AS stores and looks up tokens, where the RS caches introspection, to where the backend enforces tenant authorization.

This lesson belongs to the **Multi-tenant** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The content connects **opaque access tokens and JWT**, introspection, scope, audience, expiration, revocation, caching, and fault tolerance in a tenant-aware architecture; emphasizing **no token/metadata leakage across tenants**, **no trusting client-asserted tenant hints**, and **fail closed** when the trust context cannot be verified.

> **Principle:** **A tenant is a security boundary**, not a label used for grouping logs. A token can only grant authorization after the AS/RS has verified the **issuer**, **correct tenant context**, **intended audience**, **specific scope**, **lifetime/revocation**, **holder proof if required**, and **actual object/tenant permissions**. No component may infer a trusted tenant solely from an opaque token prefix or an unauthenticated HTTP header.

**Example environment:** Java 17+, Spring Boot 3.x / Spring Security 6.x, PostgreSQL, Redis, Kafka, and KMS. The endpoints, schemas, tables, and service credentials are illustrative; during implementation you must verify the actual framework versions and AS contract.

## 1. Concepts: tenant, issuer, resource, client, and subject are distinct axes

In OAuth 2.0, the following identifiers are **not synonymous**:

| Concept | Example | Question it answers |
| --- | --- | --- |
| **Tenant** | `alpha`, `beta` | Which organization do the data and policies belong to? |
| **Authorization Server / Issuer** | `https://auth.example` | Who issues/manages the token? |
| **Resource / Audience** | `https://api.orders.example` | Which API is the token intended for? |
| **OAuth client** | `dashboard-web` | Which application was issued the token? |
| **Resource Server** | `orders-api` | Who receives and enforces the access token? |
| **Subject** | `user-42` | Who is the user/service principal issued the token? |
| **Scope** | `orders.read` | What kind of operation is the token delegated to perform? |
| **Token instance** | `T_alpha` | A specific bearer credential with its own lifecycle |

**One issuer can serve multiple tenants**, and **one tenant can trust multiple issuers** if the architecture permits. Multiple users in different tenants may also share the same `sub=user-42` string; one user may be a member of multiple tenants. Therefore, do not use `sub`, `client_id`, `aud`, or hostname as a synonym for `tenant_id`.

### 1.1. Two typical models

**Model A — Shared AS across all tenants:**

```mermaid
flowchart TB
    C["Clients Alpha, Beta, Gamma"] --> AS["Shared Authorization Server"]
    AS --> DB["Shared token store<br/>partition / RLS / constraints"]
    AS --> RS["Shared Resource Server"]
    RS --> DATA["Tenant-scoped domain data"]
```

The AS must verify the correct tenant of each token in a shared store. The RS must compare the tenant from **trusted introspection metadata** against the operation's tenant.

**Model B — One AS realm/issuer per tenant:**

```mermaid
flowchart TB
    CA["Client Alpha"] --> AA["AS Alpha / realm Alpha"]
    CB["Client Beta"] --> AB["AS Beta / realm Beta"]
    AA --> DA["Token store Alpha"]
    AB --> DB["Token store Beta"]
    AA --> RS["Shared Resource Server<br/>tenant-aware issuer routing"]
    AB --> RS
    RS --> DOM["Tenant-scoped domain data"]
```

The RS needs to route introspection to the **correct configured issuer** and verify the corresponding metadata. An opaque token itself **does not provide an issuer claim that can be verified offline**.

### 1.2. Threat model

Attacker goals:

- Using Alpha's token to access Beta's orders.
- Causing cache keys to collide and receiving authorities/metadata from another tenant.
- Sending tenant A's token to tenant B's introspection endpoint to learn token state.
- Steering the RS to send tokens/secrets to an attacker endpoint (**SSRF**).
- Exceeding one tenant's quota to degrade authentication for other tenants (**noisy neighbor**).
- Reading the token store via queries missing `tenant_id`, backups, or operator permissions.
- Using forged revoke events to deny service to another tenant, or suppressing revoke events.
- Exploiting tenant migration, key rotation, and region failover to create cross-tenant mappings.
- Using a valid `client_id` but for the wrong tenant to obtain authorization.
- Bypassing tenant filtering in a domain service even when the OAuth token is valid.

**Boundaries to protect:** API ingress, AS introspection authorization, token DB queries, cache namespaces, the event bus, secrets/KMS, background jobs, and domain storage.

## 2. Invariants: correctness conditions that must always hold

Simple definition:

```text
TrustCtx = (issuer, tenant, resource, introspectionCaller, tokenProfile)

EligibleForResource(T, TrustCtx, request) requires:
    token metadata came from configured trusted AS
    active == JSON boolean true
    issuer/tenant binding validated under trusted contract
    resource is in allowed audience
    required scope is present (exact match)
    expiration/revocation policy is satisfied
    holder binding proof is verified when token is constrained
    domain authorization approves tenant/object/action
```

For two tenants A and B:

\[
\mathrm{Tenant}(T_A)=A
\land \mathrm{RequestTenant}=B
\Longrightarrow \mathrm{DENY}.
\]

Even if the token has `orders.read` and `active:true`, **authorization must not be granted** in Beta.

### 2.1. Token store isolation

Each lookup must identify a single trust context:

\[
\mathrm{Lookup}(\mathrm{issuer},\mathrm{tenant},T)
\]

and must not return metadata of a token belonging to another tenant.

If the token store supports **global lookup** because an opaque token does not reveal its tenant before querying the DB, the result must return the **AS-verified tenant**, and the AS must check that the introspection caller is permitted to view that token before returning details; a client-provided `tenant_id` must not be used as the sole authentication key.

### 2.2. Per-request isolation

Within an API request:

```text
Requested tenant:  beta (from validated resource context)
Token tenant:      alpha (from trusted AS introspection)
Result:            DENY
```

A token carrying access to **multiple tenants** is only valid if the AS/RS model **explicitly designs and validates** the set of tenant grants; never turn a missing single-tenant claim into a wildcard such as `tenant=*`.

### 2.3. Verification is required across multiple layers

| Layer | Invariant |
| --- | --- |
| AS storage | Every token row binds tenant/issuer; query isolation is enforced |
| AS introspection | Caller cannot read token metadata of tenants outside its permissions |
| RS authentication | Token only becomes a principal when active and trusted |
| RS tenant authorization | Request tenant matches permitted token tenant/grant |
| RS audience/scopes | Token matches resource and operation |
| Cache | Positive/deny entries are not reused across wrong tenant/issuer |
| Revocation | Revoking A's token does not accidentally revive/disable B |
| Domain data | Queried/written objects always bind the verified tenant |
| Audit | Logs/metrics do not leak raw bearer tokens or unnecessary tenant PII |

## 3. Opaque tokens cannot be parsed to trust the tenant

Do not write:

```java
// PHẢN VÍ DỤ:
String tenant = rawToken.substring(0, 5);
```

An opaque token is a string from which the RS **must not infer authorized claims from structure**. A token may be a random string; the AS may change the format without the RS knowing. A public tenant prefix, even if added by the AS, is only a **routing hint** until confirmed by an authoritative source.

### 3.1. Some tokens have routing hints — how should they be used?

A custom-built AS may issue:

```text
alpha.<random-secret>
```

The system may use `alpha` to select a **candidate AS partition** if the contract is explicit. However:

- An attacker can modify the prefix.
- The prefix does not prove membership/authorization.
- The token must still be looked up/verified via the secret-bearing remainder.
- The AS must compare the stored tenant against the tenant hint/context and caller permissions.
- The raw token must never be sent to an Internet endpoint specified by the prefix.

A managed routing hint is never synonymous with **authentication**.

### 3.2. Token type hint is also not proof

The RS sends `token_type_hint=access_token` under RFC 7662 so the AS can optimize lookup. The hint **does not prove** the token is an access token. Token type must be checked according to the AS store/response contract so that a refresh token cannot be used as an access token at the RS.

## 4. What are the types of token store isolation?

Four common options:

| Organization pattern | Isolation | Cost/complexity | Main risks |
| --- | --- | --- | --- |
| **Dedicated database/cluster per tenant** | Strong operationally/infrastructurally if configured properly | Many DBs, connections, migrations, backups | Wrong credentials/routing, high management overhead |
| **Dedicated schema/table partition** | Partial logical/physical boundary | Managing schemas/migrations per tenant | Dynamic schema SQL injection, overly broad DB privileges |
| **Shared tables with `tenant_id` + RLS** | Logical isolation inside DB if policies/roles are right | Operationally efficient, easy to scale together | Queries missing tenant, RLS bypass, privileged roles |
| **Hybrid tiered isolation** | Enterprise/high-risk tenants use dedicated DBs | Complex routing, migration, observability | Wrong mapping when moving tenants between tiers |

One cannot claim DB-per-tenant is automatically completely safe: an admin/app credential with access to every DB or an unprotected router can still cause leakage.

### 4.1. When to choose DB-per-tenant

Suitable when one or more requirements hold:

- Tenants require strong compliance/regional boundaries.
- Independent backup/restore, key rotation, and data retention are needed.
- A high-load tenant needs resource separation.
- Dedicated encryption keys/operational lifecycle are required.
- The cost of scaling databases, schema migrations, and monitoring is acceptable.

A trusted tenant registry is required:

```text
tenant alpha -> db-alpha.internal / secret-alpha / region A
tenant beta  -> db-beta.internal  / secret-beta  / region B
```

The registry is a **control-plane security asset**; never allow clients to modify the JDBC URL/hostname from a request. Cross-tenant DB switching can become SSRF/credential exfiltration if URIs come from untrusted input.

### 4.2. Shared DB can be safe, but not by WHERE alone

Wrong:

```sql
SELECT *
FROM token_records
WHERE token_lookup = :digest;
```

If the digest is not unique across tenants or the query is joined incorrectly, metadata outside the tenant can be read. At minimum, **composite identity** is needed, and better yet **DB-level RLS**/least privilege:

```sql
SELECT issuer_id, tenant_id, token_lookup,
       subject_id, client_id, audience, scopes,
       expires_at, revoked_at
FROM token_records
WHERE issuer_id = :issuer_id
  AND tenant_id = :tenant_id
  AND token_lookup = :token_digest;
```

However, for an AS token store using **global token routing**, querying by tenant is only feasible if the AS already has **trusted tenant selection**. Never assign a tenant from an unverified HTTP request and then treat a failed lookup as a global conclusion.

## 5. PostgreSQL schema pattern for a multi-tenant token store

An illustrative schema:

```sql
CREATE TABLE token_records (
    issuer_id       uuid         NOT NULL,
    tenant_id       uuid         NOT NULL,
    token_lookup    bytea        NOT NULL,
    token_ref       uuid         NOT NULL,
    token_kind      text         NOT NULL
        CHECK (token_kind IN ('access_token', 'refresh_token')),
    subject_id      text,
    client_id       text         NOT NULL,
    audience        jsonb        NOT NULL,
    scopes          text[]       NOT NULL DEFAULT '{}',
    issued_at       timestamptz  NOT NULL,
    expires_at      timestamptz  NOT NULL,
    revoked_at      timestamptz,
    state_version   bigint       NOT NULL DEFAULT 0,

    PRIMARY KEY (issuer_id, tenant_id, token_lookup),
    UNIQUE (issuer_id, tenant_id, token_ref),

    CHECK (expires_at > issued_at)
);

CREATE INDEX ix_token_tenant_expiry
    ON token_records (issuer_id, tenant_id, expires_at);

CREATE INDEX ix_token_tenant_client
    ON token_records (issuer_id, tenant_id, client_id);
```

**This example is not a standard OAuth schema**: the JSONB `audience` field and PostgreSQL `text[]` `scopes` were chosen to illustrate the query/model; production must have validation/normalization, cryptographic token lookup, grant relations, and an audit policy. A token store table **does not by itself guarantee** the semantics of RT/AT/client credentials/grant families.

### 5.1. Composite key is an important boundary

The key:

```text
(issuer_id, tenant_id, token_lookup)
```

helps prevent queries from accidentally mixing tokens with the same fingerprint across issuers/tenants. It should be used **consistently** in:

- Primary/unique indexes.
- `UPDATE revoked_at` statements.
- `DELETE`/retention jobs.
- Foreign keys to grants/sessions.
- Audit event correlation.
- Batch export/migration.
- Cache key generators.
- Backup/restore mappings.

A repository method accepting only `token_lookup` in a tenant-aware system is a sign that needs review.

### 5.2. SQL revoke updates must be tightly scoped

```sql
UPDATE token_records
SET revoked_at = now(),
    state_version = state_version + 1
WHERE issuer_id = :issuer_id
  AND tenant_id = :tenant_id
  AND token_lookup = :token_lookup
  AND token_kind = 'access_token'
  AND revoked_at IS NULL;
```

Do not:

```sql
-- PHẢN VÍ DỤ: thiếu tenant/issuer; có thể revoke nhầm.
UPDATE token_records
SET revoked_at = now()
WHERE client_id = :client_id;
```

If you want to revoke **all tokens of a client in one tenant**, it must be a separate authorized operation with an explicit tenant scope and blast-radius analysis.

### 5.3. Token reference has unique scope

`token_ref` should be unique at least within `issuer_id,tenant_id` and never reused for a new token instance. If a revoke event uses `token_ref` without carrying tenant/issuer, consumers can invalidate the wrong entry. Events should include **trusted issuer+tenant+token_ref+version**, rather than a generic `sub`.

## 6. PostgreSQL Row-Level Security (RLS): the second layer of defense

Suppose the AS operates a shared token table. After determining the tenant **from a trusted AS security context**, the transaction sets the tenant context so the PostgreSQL policy filters rows:

```sql
ALTER TABLE token_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE token_records FORCE ROW LEVEL SECURITY;

CREATE POLICY token_tenant_isolation
ON token_records
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
)
WITH CHECK (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
);
```

**Meaning:** When `app.tenant_id` is missing, comparing with `NULL` does not evaluate to true, so rows are not accessible under the policy above. However, this is only **an RLS model using a custom session setting**, with risks that must be clearly stated.

### 6.1. Important: a custom GUC is not unforgeable

`app.tenant_id` in PostgreSQL is a custom runtime setting that can be changed by any SQL session capable of executing `SET`/`set_config`. If the app role suffers SQL injection or another service shares the same DB role, an attacker can change the tenant setting. Therefore:

- **Do not treat custom-GUC-based RLS as crypto-proof tenant identity**.
- Pass the tenant ID from a **trusted server-side context**, not from an unauthenticated `X-Tenant-Id`.
- Apply parameterized queries and prevent SQL injection.
- Grant DB roles under least privilege, avoiding superuser/`BYPASSRLS`.
- Consider **per-tenant DB roles**, signed contexts/security-definer patterns, or stronger isolation for high risk levels.
- Check owner/bypass privileges: `FORCE ROW LEVEL SECURITY` subjects the table owner to the policy, but privileged roles can still bypass under PostgreSQL semantics.
- Test all direct DB access paths, batch jobs, and migrations.

### 6.2. Set tenant context only within a transaction

Pseudocode:

```sql
BEGIN;

-- app sets this only after resolving a trusted tenant context.
SELECT set_config('app.tenant_id', :verified_tenant_id, true);

SELECT token_ref, expires_at, revoked_at
FROM token_records
WHERE issuer_id = :issuer_id
  AND tenant_id = :verified_tenant_id
  AND token_lookup = :digest;

COMMIT;
```

The third parameter `true` of `set_config` means the setting has **transaction-local scope**. In a connection pool, using session-level `SET` and forgetting to reset it can cause a Beta request to reuse a connection still holding `app.tenant_id=alpha`.

### 6.3. RLS with connection pooling

Mandatory test:

```text
Request A: set tenant alpha, run query, commit.
Same pooled connection reused.
Request B: set tenant beta, run query, commit.

Expected:
  No alpha setting leaks into request B.
  Missing tenant context yields no rows.
  SQL errors/rollback do not leave stale context.
```

Do not test only the happy path; test exceptions, rollbacks, connection reuse after timeouts, and async processing.

### 6.4. Admin and background jobs

Cleanup jobs, analytics, or incident response may require cross-tenant access. You should:

- Have a **separate service identity/role** for global operations.
- Require explicit authorization/audit/scope.
- Never enable `BYPASSRLS` on the app runtime role.
- Never let a user-facing path invoke an "admin query" simply because tenant context is empty.
- For tenant deletion, test cascade operations and backup boundaries.
- Have two-person review/approval for bulk revoke/export when policy requires it.

Do **not** use "null tenant ID = all tenants" logic in the authentication repository path.

## 7. Token lookup secret: never store raw bearer tokens

The AS token store must have a way to locate token T while limiting the impact of a DB dump. Opaque tokens are typically random high-entropy credentials; **storing an HMAC digest** helps avoid storing raw access tokens in the DB.

### 7.1. Token lookup fingerprint

Pseudocode:

```text
tokenLookupDigest = HMAC-SHA256(
    key = tenantScopedLookupKey,
    message = rawOpaqueToken
)

store:
  issuer_id
  tenant_id
  token_lookup = tokenLookupDigest
  token_ref
  metadata / active state
```

**HMAC is not reversible encryption**. When the AS needs to look up a token, it recomputes the digest on the raw token received at the introspection/revocation endpoint and queries the matching row.

### 7.2. But how do you find the tenant before computing a per-tenant HMAC?

This is a core architectural question. If an opaque token is a pure random string and the AS has 100,000 tenants, the AS **cannot know the tenant** from the token before lookup without an additional routing source.

Approaches:

1. **Trusted tenant context from caller/issuer/realm:** The AS knows the authenticated endpoint/realm/client registration and which tenant the token belongs to. It computes the per-tenant HMAC for that partition. Tokens belonging to other tenants do not match.
2. **Global secret-keyed locator:** The AS computes `HMAC(globalLocatorKey,T)` to query an access-controlled mapping table `locator -> tenant_id,issuer_id`, then verifies token state in the right tenant partition. The locator is an internal identifier, not authorization proof.
3. **AS-owned token format routing hint:** For example, a nonsecret prefix only selects the candidate partition, and the AS then verifies the entire token using the stored digest and tenant binding.
4. **Dedicated per-tenant AS endpoint:** Tenant A's AS already has the tenant registry from endpoint/service identity; no guessing from the token is needed.
5. **Globally indexed token store structure:** The AS uses the digest to look up a row with trusted tenant metadata, then enforces introspection caller authorization.

**Never scan every tenant with a network introspection loop** or send the raw token to dozens of AS endpoints just to "find the issuer" — that introduces token leakage, enumeration, quota exhaustion, and SSRF risks.

### 7.3. Global locator must not create a bypass

A global mapping only tells you which tenant a candidate token belongs to. After finding it, the AS must still:

- Check token kind: AT, not RT.
- Check issuer/tenant/registration.
- Check expiration/revocation/grant state.
- Check that the introspection caller is permitted to view that tenant's tokens.
- Return only the minimal metadata per the AS–RS trust policy.

If caller Billing-Beta sends an Alpha token, **Alpha PII must not be returned** merely because the global locator found the row.

### 7.4. Token lookup HMAC key rotation

If a per-tenant key rotates `v2 -> v3`:

- Store key version with the lookup record or implement dual-key lookup during transition.
- Do not break the link between tokens and revoke events/references.
- Re-hashing does not require plaintext tokens to be stored if none exist; you can retain the old key until tokens expire or require reissuance/invalidation of existing tokens.
- Never log tokens during migration batches.
- Never use the same secret for lookup digests, encryption DEKs, and AS OAuth client secrets.
- Have an incident response plan if a lookup HMAC key is compromised.

An HMAC digest also poses a correlation risk if used as a public label. Protect ACL/retention and use a synthetic `token_ref` for auditing when appropriate.

## 8. Token store encryption and secret isolation

Volume/DB encryption-at-rest is the baseline layer; for tenants with stricter requirements, per-tenant encryption may be needed:

```text
KMS tenant master key / KEK
    -> envelope encryption of tenant DEK
       -> encrypt tenant-sensitive token metadata/secrets
```

### 8.1. Separate three categories of keys

| Key/secret | Purpose | Must not be used instead of |
| --- | --- | --- |
| Token lookup HMAC key | Produce deterministic lookup digests | Encryption DEK, client secret |
| Tenant data encryption key (DEK) | Encrypt sensitive metadata | HMAC lookup key |
| KMS KEK / tenant key | Protect the DEK | OAuth access token |
| Introspection caller secret | RS authentication to the AS | Data encryption key |
| OAuth client secret/private key | Client authentication to the AS | Token hashing/cache key |
| Cache HMAC key | Produce fingerprints without exposing raw tokens in RS cache | AS token lookup key unless contracted |

There is no requirement for **one key per token**; the level of isolation is determined by threat model, KMS throughput, lifecycle, and compliance. **Per-tenant KEK/DEK** reduces blast radius when implemented properly, but cannot save an application granted permission to decrypt all tenants.

### 8.2. KMS policies

- The AS service identity may only access keys of the tenants it serves by design.
- Keys have `tenant_id`/environment scoping and auditing.
- Procedures exist to rotate, disable, and destroy keys according to retention and legal holds.
- Never let a client pick an arbitrary key ARN from an HTTP header.
- Never store plaintext DEKs/keys in logs, config dumps, or JWTs.
- Avoid turning a KMS outage into "accept token without verification."

### 8.3. Tenant deletion and crypto-shredding

Deleting a tenant must account for token state, refresh tokens, token references, caches, grants, encryption keys, backups, audit logs, and legal retention. **Do not destroy KEK/DEK before checking legal holds**. If crypto-shredding is used to render metadata unreadable, ensure token verifiers no longer hold alternative active state via caches or replicated DBs.

## 9. The AS introspection endpoint must isolate tenants

An RS introspection request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <ALPHA_ORDERS_RS_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_synthetic_alpha_T&token_type_hint=access_token
```

The AS must authenticate the caller identity and determine:

```text
caller = orders-rs-alpha
allowedIssuer = auth-primary
allowedTenant = alpha
allowedResources = [https://api.orders.example]
```

This is an **example policy**: the AS may have authorized multi-tenant RS callers, but such broad permissions must be explicit, rate-limited, and audited.

### 9.1. Cross-tenant callers must not become a token oracle

If caller `orders-rs-alpha` introspects a Beta token:

```text
AS finds token belongs to beta
caller may introspect alpha only
=> no detailed metadata of beta may be disclosed
```

The AS may return `{"active":false}` per contract to minimize state exposure to unauthorized callers, or return a caller authorization error per profile. **Do not assume every implementation returns HTTP 403**; what matters is not disclosing metadata outside the trust boundary.

### 9.2. HTTP 200 is not enough

RFC 7662 includes the response:

```json
{"active": false}
```

The RS must deny. Do not infer "AS answered successfully" = "token valid".

### 9.3. Tenant-aware active metadata

An **extension contract** response agreed upon by AS/RS:

```json
{
  "active": true,
  "client_id": "dashboard-web-alpha",
  "sub": "usr-42",
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "exp": 1893456000,
  "tenant_id": "alpha",
  "issuer_id": "auth-primary"
}
```

**`tenant_id` and `issuer_id` in the JSON above are application-specific fields**, not required fields in RFC 7662. In a per-tenant issuer model, the RS can verify the tenant using the trusted AS endpoint/caller mapping without needing fields by these exact names, but it must still compare against the operation/resource context.

### 9.4. Do not accept lookalike field names

An AS might use `tenant`, `org_id`, `tid`, or realm ID. Do not arbitrarily merge all fields, and certainly never allow the client to send `X-Tenant-Id` as a substitute for the claim. Build **typed adapters and schema validation** strictly following the AS contract, rejecting ambiguous/conflicting tenant values.

### 9.5. Do not return the full list of unnecessary tenant memberships

If RS Alpha only needs to verify that the token is permitted to call Orders Alpha, the AS should minimize metadata and not return every group/tenant the subject belongs to unless policy requires it. In particular, avoid returning emails, user directories, and cross-tenant entitlements in introspection responses.

## 10. Issuer routing before introspection: avoiding confused deputy

An RS might serve:

```text
alpha.orders.example -> configured AS Alpha
beta.orders.example  -> configured AS Beta
```

However, HTTP `Host` headers and forwarded headers can be controlled by the client if the edge does not sanitize them. **Never take the AS URL directly from a request**, for example:

```java
// PHẢN VÍ DỤ nguy hiểm:
String url = request.getHeader("X-Introspection-Url");
webClient.post().uri(url).bodyValue(rawToken);
```

Doing so can send both the raw access token and the RS caller secret to an attacker (**SSRF and token exfiltration**).

### 10.1. Trusted tenant registry

A configuration mapping is required:

```text
verified virtual host / trusted route ID
    -> tenant ID
    -> configured issuer/realm
    -> fixed introspection endpoint
    -> per-tenant RS caller credentials
    -> expected audience
    -> security policy/cache namespace
```

A **verified route** must come from a managed gateway/router that validates allowed hosts and the proxy trust boundary; not just any client-sent hostname string trusted as access authorization.

### 10.2. A tenant hint must not elevate privileges

Suppose a client holds an Alpha token but requests a Beta path. The Beta route can be used as a **candidate tenant** to choose AS Beta from an allowlist; upon introspection, AS Beta does not find the token, or Beta token metadata does not match. **It must DENY**. Do not fall back to trying AS Alpha and then returning Beta data.

### 10.3. Single shared AS

If the AS is shared with global token lookup, the RS can introspect the token at the pinned shared endpoint, receive the trusted `tenant_id`, and compare it against the requested tenant. This avoids needing to guess an opaque token's tenant prior to lookup:

```text
Bearer T
  -> configured shared AS
  -> trusted introspection: tenant_id=alpha
  -> requested resource tenant=beta
  -> DENY
```

### 10.4. Never broadcast tokens to all issuers

Wrong:

```text
for each tenant AS:
    POST raw token to /introspect
    if any responds active=true:
        allow
```

This creates token leakage and can cause **issuer/tenant mix-ups**, rate-limit storms, high latency, and undefined authorization policies. When the issuer cannot be resolved reliably, **fail closed**, or redesign AS routing/token locators.

### 10.5. SSO / multiple issuers within the same tenant

A tenant may support multiple external identity providers for **login**, yet OAuth access tokens for APIs should generally still be managed/normalized by the resource ecosystem's AS. **Do not send opaque access tokens to every upstream IdP** merely because a user logged in via one IdP; token issuance/issuer identity must have a clear verification source.

## 11. Authorization: tenant_id is independent of scope

A response:

```json
{
  "active": true,
  "sub": "usr-42",
  "tenant_id": "alpha",
  "scope": "orders.read",
  "aud": "https://api.orders.example"
}
```

And a request:

```http
GET /tenants/beta/orders/ord-456 HTTP/1.1
Authorization: Bearer opq_synthetic_alpha_T
```

The RS must verify:

```text
active == true
expected audience == Orders
scope includes exact orders.read
token tenant == beta?     NO -> DENY
```

**Do not use `hasAuthority("SCOPE_orders.read")` alone to prove tenant Beta.** Scope is an operational capability; tenant and object ownership are data boundaries.

### 11.1. Principals/authorities need clear namespacing

Some applications map:

```text
token scope: orders.read
Spring authority: SCOPE_orders.read
```

Never synthesize:

```text
SCOPE_* 
ROLE_SUPERADMIN
TENANT_ALL
```

due to a missing `tenant_id`, schema error, or fallback. Tenant-scoped domain roles (e.g., `tenant:alpha:billing.approver`) must come from a verified source and must never automatically become global roles.

### 11.2. Object-level authorization

Service code must query by both tenant and object:

```sql
SELECT id, tenant_id, owner_id, status
FROM orders
WHERE tenant_id = :verified_request_tenant
  AND id = :order_id;
```

Not:

```sql
SELECT *
FROM orders
WHERE id = :order_id;
```

relying merely on the token having a scope. **BOLA/IDOR** is a common bug when token authentication works properly but domain queries fail to isolate tenants.

### 11.3. Subject IDs must be namespaced

If `sub=usr-42` exists in two tenants or two AS issuers, a user profile cache keyed only by `sub` can return the wrong profile. Use:

```text
(issuer, tenant_id, subject_id)
```

with clear issuer/tenant semantics according to the AS/identity contract. The same applies to ACL caches.

## 12. Isolating the introspection cache at the Resource Server

With a Redis cache at the RS, **the same raw token string** must not lead to a principal of another tenant or another AS. At minimum, the key needs context:

```text
cacheKey = (
    trustedIssuerId,
    verifiedOrSelectedTenantContext,
    targetResourceId,
    introspectionCallerTrustProfile,
    HMAC-SHA256(cacheKeySecret, rawToken)
)
```

### 12.1. Selected tenant differs from verified tenant

Before introspecting, the RS may only know the **candidate tenant** from a verified route. It can use the candidate tenant to choose a cache **namespace**, but a **positive cache entry must only be written after metadata verifies the tenant matches the candidate**.

If the RS uses a **shared AS** and only learns the tenant after introspection, it can key by trusted issuer/caller/token fingerprint and store the verified tenant attribute; on cache reads, it must **compare against the requested tenant** before granting. Having a tenant field in the key structure does not automatically prevent a caller from declaring another tenant if the lookup policy is wrong.

### 12.2. Cache keys must not contain raw tokens

Use an HMAC fingerprint instead of raw Bearer T:

```text
fingerprint = HMAC(cacheSecret, rawAccessToken)
positive:issuer:tenant:resource:caller:fingerprint
```

The cache store remains security-sensitive data. An HMAC fingerprint reduces the risk of accidental disclosure in diagnostics, but **that does not mean it is safe to put into public metric labels**; correlation/privacy and high cardinality remain issues.

### 12.3. Cross-tenant collision via token-only keys

Wrong:

```java
// PHẢN VÍ DỤ:
@Cacheable(cacheNames = "introspection", key = "#token")
public OAuth2AuthenticatedPrincipal introspect(String token) { ... }
```

Missing:

- Trusted issuer/tenant.
- Resource audience and caller context.
- TTL not exceeding `exp`.
- Revocation events/deny markers.
- Stale-write race prevention.
- Metadata validation.
- Safe key representation.

A cache hit matching "the right token string" does not by itself prove authority to use the token in the current request tenant.

### 12.4. L1/L2 + shared Redis

```mermaid
flowchart TB
    REQ["Request to tenant Alpha"] --> RS["Orders RS"]
    RS --> L1["L1 memory cache<br/>tenant-scoped"]
    L1 --> L2["L2 Redis<br/>issuer/tenant/resource namespace"]
    L2 --> AS["Trusted AS introspection"]
    AS --> L2
    L2 --> RS
    RS --> DENY["Authoritative deny lookup"]
    DENY --> DOMAIN["Tenant-scoped domain authorization"]
```

If a Redis deny marker has been updated while L1 still holds stale `active:true`, the RS must not bypass the deny within the consistency bounds of the security SLO. Event broadcasts to pods or shared deny lookups must be sufficiently strong.

### 12.5. Positive TTL must not exceed `exp`

Based on `exp` metadata:

\[
TTL_{\mathrm{positive}} =
\max(0,\min(TTL_{\mathrm{configured}},exp-now-skew)).
\]

`exp` is optional under RFC 7662; if missing, use a finite policy per the AS–RS contract or do not cache. **Never use a sliding TTL** refreshed on every cache hit, which keeps a revoked token active forever if an attacker keeps calling the API.

### 12.6. Negative caching and outages

- `active:false` from the right AS: may use a short negative-cache TTL in the right tenant context.
- AS HTTP 401 due to wrong RS caller secret: **do not** negative-cache the token as revoked.
- AS HTTP 503/timeouts: **do not** synthesize an `active:true` principal or negative-cache permanently.
- Token spraying from tenant A: apply rate limiting / bounded negative caching to prevent filling memory and affecting B.

## 13. Redis namespaces, ACLs, and memory protection

Cache namespaces can be represented as:

```text
oauth:pos:issuerA:tenantAlpha:orders:<fp>
oauth:deny:issuerA:tenantAlpha:<tokenRef>
oauth:pos:issuerA:tenantBeta:orders:<fp>
oauth:deny:issuerA:tenantBeta:<tokenRef>
```

String examples are illustrative only; production must encode/normalize tenant IDs and prevent delimiter ambiguity. Never put an untrusted tenant string into a Redis key where it can cause key collision or injection.

### 13.1. Do not partition by prefix alone

A Redis role with `~oauth:*` can read/write every tenant. If the threat model demands tenant-specific isolation, you need:

- ACL key patterns that truly separate tenants.
- Dedicated Redis DB/cluster/instance for sensitive tenants when needed.
- App service identities with least privilege.
- Network isolation and TLS.
- Restrictions on Redis administrative operations and Lua/script privileges.
- Encryption of sensitive metadata and bounded retention.
- Monitoring of memory/evictions per tenant.

**A prefix is only a naming convention**, not a security boundary by itself.

### 13.2. Deny markers are more important than positive caches

Positive entries can be evicted at the cost of reduced performance. However, if Redis LRU/eviction drops a **trusted revoke marker**, a token still cached as active in L1 can be accepted again. You need:

- Durable deny state or a replayable event log.
- Marker TTL long enough to cover token lifetime/AS finality.
- Separate memory/eviction policies.
- Atomic deny-wins transitions.
- Quarantine/reconciliation when deny state is lost.
- Tests for Redis failover/eviction.

### 13.3. Tenant noisy neighbor

Tenant Gamma sends many random Bearer tokens, causing:

```text
10,000 distinct invalid tokens / second
    -> 10,000 cache misses
    -> 10,000 AS introspection POSTs
    -> Redis negative-cache cardinality explosion
    -> Alpha/Beta authentication latency spikes
```

Solutions:

- Rate limits per tenant/caller/path and per-issuer/global.
- Bounded negative-cache size/TTL.
- Bulkheads/connection pool quotas for AS calls.
- Circuit breakers measuring AS dependency failures, not counting `active:false` as an outage.
- Global retry budgets and jitter on AS 429/5xx.
- Separate AS/Redis capacity tiers if high-risk tenants require them.
- Never let a client pick `tenant=alpha` to escape its own quota.

## 14. Revocation in multi-tenancy: state must be scoped

The AS revokes token T per RFC 7009. For an internal event bus, an illustrative event:

```json
{
  "event_id": "evt-alpha-910",
  "event_type": "ACCESS_TOKEN_REVOKED",
  "issuer": "auth-primary",
  "tenant_id": "alpha",
  "token_ref": "tokref-a-19",
  "state_version": 41,
  "committed_at": "2030-01-01T10:00:00Z"
}
```

This is an **internal schema**, not a mandatory standard format of RFC 7009. Events must be emitted after authoritative commit, producers must be authenticated, and consumers must be authorized per issuer/tenant.

### 14.1. Do not revoke tenant Beta by mistake

If an event is for Alpha:

```text
(issuer=auth-primary, tenant=alpha, token_ref=tokref-a-19)
```

It must not delete a Beta cache key that happens to share the same `token_ref`. Event identity and cache keys must include issuer/tenant and generation/version if `tokenRef` can collide. Never use a global `token_ref` without specifying scope.

### 14.2. Deny-wins prevents stale introspection responses

```mermaid
sequenceDiagram
    autonumber
    participant RS as Alpha Orders RS
    participant AS as Authorization Server
    participant E as Revocation Consumer
    participant C as Shared Cache

    RS->>AS: Introspect T_alpha
    AS->>AS: Read active=true
    Note over AS: Revoke T_alpha committed
    E->>C: Mark deny(alpha,T_alpha), evict positive
    AS-->>RS: Delayed active=true response
    RS->>C: Conditional positive write
    C-->>RS: REJECT - authoritative deny wins
    RS-->>RS: DENY T_alpha
```

`DEL positive` alone is insufficient: an in-flight `active:true` response can overwrite the cache after the event. An atomic conditional write or generation fence is needed, including across L1/L2 caches.

### 14.3. Tenant-specific invalidation and deny stores

You can use:

```text
denyKey = (issuer, tenant, tokenRef)
activeKey = (issuer, tenant, resource, caller, tokenFingerprint)
```

If a token is **multi-tenant authorized** under the AS contract, revoking one token instance may need to invalidate **all authorized tenant contexts** where the token is cached. Do not assume a token always belongs to a single tenant if the product design supports cross-tenant delegation; model scopes and mappings explicitly.

### 14.4. Token family/RT revocation

Revoking a refresh token **does not guarantee** all existing access tokens become immediately inactive unless the AS enforces that policy. For BFF logout across all tenants/sessions, you need AS grant/family revocation semantics, a token inventory, or a trusted grant epoch. Do not just clear one AT cache entry and claim the user is logged out everywhere.

### 14.5. Event bus consumer groups

If multiple RS instances maintain local positive caches, a Kafka consumer group delivers each record to only one member in the group. You must choose either per-RS/pod broadcast **or** a shared authoritative deny lookup consulted by all RS instances. When consumer lag/gaps exceed bounds, mark the cache namespace untrusted, revalidate, or fail closed.

### 14.6. Deny marker TTL

The marker must persist until the token can no longer be valid, accounting for `exp`, maximum lifetime, AS replication lag, in-flight responses, and token reference reuse. Old events must not shorten marker TTL via a new Redis `SET EX`; version/tombstone logic must compare within the same atomic boundary.

## 15. Tenant-scoped revocation for operations not tied to a single token

A security admin might request:

```text
Revoke all tokens of tenant alpha
```

This is a **broad and dangerous** operation, unlike revoking a single token. It requires:

- Caller authorization with a tenant boundary and auditing.
- Dry-run/counts and approval for large scope per policy.
- AS authoritative tenant security epoch or bulk token revocation.
- Cache namespace flush/fencing for the exact issuer+tenant.
- Not deleting Beta tokens via shared prefixes/Redis patterns.
- Planning for an AS introspection stampede after the flush.
- Verifying effectiveness across all RS instances/regions.
- Not treating disabling the tenant DB as a substitute for token revocation without ensuring APIs deny.

### 15.1. Tenant security epoch

An extension contract may look like:

```json
{
  "active": true,
  "tenant_id": "alpha",
  "tenant_security_epoch": 17,
  "aud": "https://api.orders.example",
  "scope": "orders.read"
}
```

If the AS has bumped Alpha's authoritative epoch to 18, the RS can deny tokens carrying epoch 17. However, **`tenant_security_epoch`** is an extension claim requiring a contract and state freshness; clients must never supply the epoch via a header. Epochs should be designed per issuer+tenant, without affecting Beta.

### 15.2. Cleanup and retention

When tokens pass `exp`, cleanup jobs must filter by the exact tenant; revoke record retention must be long enough to block stale responses and support auditing per policy. When purging a tenant, never delete shared HMAC keys or global locator rows belonging to other tenants.

---

## 16. Spring Security: tenant-bound introspector in a Resource Server

A Spring MVC Resource Server typically uses `OpaqueTokenIntrospector` to create a principal from an opaque access token. By default, the resource server verifies the token based on the introspection response; **a multi-tenant application still needs to check tenant/audience per the AS contract**. In particular, a principal with `SCOPE_orders.read` does not prove permission for tenant Beta.

### 16.1. Two deployment approaches: per-deployment and shared RS

| Model | Tenant resolution | Recommendation |
| --- | --- | --- |
| **One RS deployment serving one tenant** | Tenant ID/issuer from immutable server config | Wrapper verifies token tenant matches deployment |
| **One RS serving multiple tenants** | Trusted route/realm registry or shared AS metadata | Select authentication manager/introspector per route, then compare verified tenant |
| **One shared AS, multiple tenants** | AS resolves token itself and returns trusted tenant metadata | RS uses one trusted AS client, enforces tenant policy per request |
| **Multiple tenant-dedicated ASes** | Trusted tenant registry selects fixed issuer endpoint | Per-tenant credentials + prebuilt managers |
| **Multi-tenant service-to-service** | Caller identity + explicit delegation/tenant entitlement | Do not rely on user sessions or client-supplied tenant headers |

In the second model, **do not store the request's `tenant_id` in a mutable singleton field** of the introspector. Concurrent Alpha and Beta requests can overwrite each other's tenant variable, causing cross-tenant authentication.

### 16.2. Decorator verifying tenant and audience

Java example implementing a **single-tenant deployment**. The delegate must be a standard introspector that already verified `active`; the example does not build HTTP requests manually.

```java
package example.orders.security;

import java.time.Clock;
import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class TenantBoundOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedTenant;
    private final String expectedAudience;
    private final Clock clock;

    public TenantBoundOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedTenant,
            String expectedAudience,
            Clock clock
    ) {
        this.delegate = delegate;
        this.expectedTenant = expectedTenant;
        this.expectedAudience = expectedAudience;
        this.clock = clock;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate performs a trusted RFC 7662 request and rejects
        // active=false and protocol/authentication errors.
        OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);

        Object tenant = principal.getAttribute("tenant_id");
        if (!(tenant instanceof String tenantString)
                || !expectedTenant.equals(tenantString)) {
            throw invalid();
        }

        Object audience = principal.getAttribute("aud");
        if (!audienceIncludes(audience, expectedAudience)) {
            throw invalid();
        }

        // Demo AS–RS contract requires exp, although RFC 7662
        // defines exp as optional. Production should validate
        // NumericDate precisely against its own schema.
        Object expires = principal.getAttribute("exp");
        if (!(expires instanceof Number exp)
                || exp.longValue()
                    <= clock.instant().getEpochSecond()) {
            throw invalid();
        }

        // Route-level and domain-level authorization are separate.
        return principal;
    }

    private static boolean audienceIncludes(
            Object rawAudience,
            String expected
    ) {
        if (rawAudience instanceof String value) {
            return expected.equals(value);
        }

        if (rawAudience instanceof Collection<?> values) {
            return !values.isEmpty()
                && values.stream().allMatch(String.class::isInstance)
                && values.contains(expected);
        }

        return false;
    }

    private static BadOpaqueTokenException invalid() {
        return new BadOpaqueTokenException(
            "Access token is not valid for this tenant/resource"
        );
    }
}
```

**Limitations you must understand:**

1. `tenant_id` is **custom introspection metadata** in this example; RFC 7662 does not require this field. With a tenant-specific issuer, a verified mapping from the AS endpoint can replace the field if the contract guarantees it.
2. The delegate must receive properly authorized RS credentials, a fixed AS HTTPS endpoint, and check `active`; never synthesize a principal merely from HTTP 200.
3. Do not pull `expectedTenant` from an unauthenticated `X-Tenant-Id`. It is trusted config of a single-tenant deployment.
4. `exp` is optional under RFC 7662; this example **intentionally requires `exp`** per the AS–RS contract. If the AS omits it, choose an explicit policy rather than skipping checks by default.
5. `Number.longValue()` is illustrative only. Production must validate NumericDate, overflow, non-integer values, and controlled clock skew.
6. `aud` supports string/list per contract; do not match hostname prefixes.
7. Scope is not checked here: Spring route/method security must require `SCOPE_orders.read` or the corresponding authority.
8. Order tenant ownership is not checked here: the domain layer enforces object-level authorization.
9. If the token is DPoP/mTLS-bound, holder proof verification is required outside this snippet.
10. Never cache a principal produced from a delegate of the wrong issuer/tenant.

### 16.3. `SecurityFilterChain` for a Bearer-only API

```java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurityChain(
            HttpSecurity http,
            OpaqueTokenIntrospector tenantBoundIntrospector
    ) throws Exception {

        return http
            // Only for a stateless API that accepts Bearer tokens.
            // Reassess CSRF if browser cookies/sessions are involved.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(sm ->
                sm.sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque ->
                    opaque.introspector(tenantBoundIntrospector)
                )
            )
            .build();
    }
}
```

**Do not disable CSRF mechanically** if the app also uses session cookies. The illustrative configuration is for a stateless Bearer API. Also do not assume `/actuator/health` should be public in every environment; design exposure according to deployment.

### 16.4. Service-specific tenant security properties

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-rs-alpha
          client-secret: ${ORDERS_ALPHA_INTROSPECTION_SECRET}

app:
  security:
    tenant:
      id: alpha
      expected-audience: https://api.orders.example
      expected-issuer: auth-primary
      require-exp: true
    introspection-cache:
      max-positive-ttl: 10s
      require-revocation-fence: true
```

`spring.security.oauth2.resourceserver.opaquetoken.*` are Boot-style properties. **`app.security.*` is an application-defined schema**, which only takes effect if you create validated `@ConfigurationProperties` and wire them into your introspector/cache/tenant authorization.

### 16.5. Avoid self-injecting beans

Wrong:

```java
// PHẢN VÍ DỤ:
@Bean
OpaqueTokenIntrospector introspector(
        OpaqueTokenIntrospector introspector) {
    return new TenantBoundOpaqueTokenIntrospector(
        introspector, "alpha",
        "https://api.orders.example",
        Clock.systemUTC()
    );
}
```

This bean can cause a circular reference or inject the wrong delegate. Create a clearly named/qualified delegate from the trusted AS URI+credentials and then a wrapper with a distinct qualifier, verifying wiring in integration tests.

## 17. Multi-tenant Shared Resource Server: never hold mutable tenant context

For a Spring MVC app serving both Alpha and Beta, you should have a **prebuilt manager per trusted tenant** or use a shared AS introspector and compare tenant metadata per request in a request-scoped authorization policy.

### 17.1. Trusted tenant resolution from request path

Example API:

```http
GET /tenants/alpha/orders/ord-123 HTTP/1.1
Authorization: Bearer T
```

`alpha` in the path is the **requested tenant**, not proof the token belongs to Alpha. The security pipeline can take it as a route selector, but must compare:

```text
requestedTenant = validated route parameter "alpha"
verifiedTenant = AS introspection metadata / trusted issuer context

if requestedTenant != verifiedTenant:
    DENY
```

If a user holds AS-verified multi-tenant grants, you can check the set of permitted tenant IDs against an **explicit schema** rather than a single tenant. Never turn a path parameter into permission.

### 17.2. `AuthenticationManagerResolver` for per-tenant AS

Spring Security Servlet supports resolving `AuthenticationManager` per request in OAuth Resource Server configuration. Architectural pattern:

```text
HTTP request
  -> trusted route registry resolves candidateTenant = alpha
  -> map["alpha"] -> prebuilt AuthenticationManager
       -> OpaqueTokenAuthenticationProvider
          -> Alpha-configured OpaqueTokenIntrospector
              -> fixed HTTPS AS endpoint and Alpha RS credentials
              -> strict tenant/audience validator
  -> Authentication
  -> domain authorization checks requested tenant/object
```

**Wiring pseudocode** (exact API must be checked against your Spring Security version):

```java
// PSEUDOCODE: registry and resolver must be constructed by app.
AuthenticationManagerResolver<HttpServletRequest> resolver =
    request -> {
        String candidate = trustedTenantRouteRegistry.resolve(request);

        AuthenticationManager manager =
            prebuiltTenantManagers.get(candidate);

        if (manager == null) {
            throw new AuthenticationServiceException(
                "Unknown tenant route"
            );
        }

        return manager;
    };

// In a servlet resource server security configuration:
// http.oauth2ResourceServer(oauth2 ->
//     oauth2.authenticationManagerResolver(resolver)
// );
```

Do not use `request.getHeader("X-Tenant-Id")` as security authority. If the gateway needs to communicate the resolved tenant, it must strip client headers, use an authenticated forwarding path, whitelist, and verify tenant grants.

### 17.3. Block unknown tenants with deny, never a global fallback

Wrong:

```text
if tenant not found:
    use default global AS admin introspector
```

Unknown tenants, wrong hosts, or registry errors must **fail closed**. A wildcard fallback can send tokens to the wrong AS and leak metadata.

### 17.4. Shared AS with the same issuer for multiple tenants

It may be unnecessary to change the AS endpoint on every request:

```text
All tenants -> https://auth.example/oauth2/introspect
Trusted AS -> active, tenant_id, aud, scope, exp
RS route   -> requested tenant alpha
RS check   -> exact match verified tenant
```

In this case, per-tenant resolvers can be simplified; however, AS caller permissions and metadata visibility must still be evaluated. A shared introspection credential permitted to read every tenant is a **high privilege**, so consider per-service/tenant constrained callers if the AS supports them.

## 18. WebFlux: tenant binding must be consistent in the reactive context

A Reactive Resource Server typically uses `ReactiveOpaqueTokenIntrospector`, `ServerHttpSecurity`, and `SecurityWebFilterChain`. Multi-tenant routing can use the appropriate WebFlux resolver or a custom authentication pipeline depending on version.

### 18.1. Avoid `ThreadLocal` for tenants

Wrong:

```java
// PHẢN VÍ DỤ trong reactive pipeline:
TenantContextHolder.setCurrentTenant("alpha");
return reactiveIntrospector.introspect(token);
```

Reactive work can switch threads/schedulers. A `ThreadLocal` not properly propagated can cause the context to disappear or be misused.

You can use:

- Immutable context parameters passed to validators/repositories.
- Reactor Context under a tested contract.
- Prebuilt per-tenant reactive authentication managers.
- Request-scoped authenticated tenant context after introspection.
- Explicit tenant keys in DB/cache APIs.

**Never read a tenant from Reactor Context if it was set from an unvalidated HTTP header.**

### 18.2. Never `block()` on the event loop

```java
// PHẢN VÍ DỤ:
OAuth2AuthenticatedPrincipal principal =
    reactiveDelegate.introspect(token).block();
```

Use non-blocking WebClient/Redis SDKs or a bounded blocking boundary if unavoidable. Blocking allows tenant A to starve the event loop and cause timeouts for tenant B.

### 18.3. Reactive tenant-aware flow

```text
candidateTenant = trustedRouteRegistry.select(exchange)

return configuredDelegate(candidateTenant).introspect(token)
    .flatMap(principal -> validateTenantAndAudience(
         principal, candidateTenant
    ))
    .flatMap(principal -> denyGateAndFreshCachePolicy(
         principal, candidateTenant
    ))
    .flatMap(principal -> domainTenantPolicy(
         principal, requestedObject
    ))
```

This is **pseudocode**, not runnable Spring API code. Preserve the ordering: **never create an allowed principal from cache/method policies before the tenant is verified**.

## 19. Tenant-aware data access: proper authentication can still leak data

An RS can authenticate Alpha's token correctly yet the repository queries wrongly:

```java
// PHẢN VÍ DỤ:
return ordersRepository.findById(orderId);
```

If `orderId` is global and the order belongs to Beta, the route can return Beta's data when the code forgets authorization.

### 19.1. At minimum, queries must always scope the tenant

```java
// Pseudocode repository API.
Optional<Order> findByTenantIdAndId(
    String verifiedTenantId,
    String orderId
);
```

`verifiedTenantId` must be obtained after verifying the token and matching the request target; never pass raw `tenantId` from an untrusted HTTP parameter straight into the repository and assume authorization was enforced.

### 19.2. Supporting multi-tenant user memberships

A user may be valid in both Alpha and Beta. In that case:

```text
User identity:
  subject_id = usr-42

Tenant membership:
  alpha -> read orders
  beta  -> no access to billing
```

Never collapse roles into a global `ROLE_ADMIN` and grant access across every tenant. Domain entitlements must be scoped:

```text
(role, tenant_id, object/action, policy_version)
```

If membership is revoked while the token remains active, domain authorization must refresh from the authoritative entitlements/ACL store; **never just wait for the token to expire**.

### 19.3. Confused deputy across service-to-service calls

Orders Alpha might call Inventory Beta on behalf of a client. It must not use a global service account to bypass tenant policy when the operation requires a user-specific tenant grant. Consider **token exchange (RFC 8693)** to obtain a token matching the resource/audience and delegation context, or a service identity + explicit tenant entitlement approved by policy.

**Reusing an inbound access token** for a different downstream API can violate audience isolation. Never send an Alpha token to Inventory Beta simply because both APIs share an AS.

## 20. Do not turn the token store into a tenant enumeration oracle

An attacker can measure introspection responses:

```text
token random, tenant alpha -> 10 ms, active:false
token random, tenant beta  -> 120 ms, 404/403
token leaked Beta -> metadata Beta shown to Alpha caller
```

If the AS returns overly detailed differences, an attacker can infer token existence, tenant, user, or AS topology.

### 20.1. Protecting cross-tenant metadata

- The AS authenticates and authorizes introspection callers.
- Never return `sub`/email/scope of another tenant.
- Use error semantics following the RFC/AS contract to reduce enumeration.
- Do not reveal detailed tenant IDs through unauthorized responses.
- Rate-limit token guessing/spraying.
- Consider response timing uniformity for high-risk profiles (without casually promising system-wide constant-time).
- Logs/metrics must not contain raw tokens in queries/bodies.
- Avoid error messages such as "Token belongs to tenant beta" sent to an Alpha caller.

### 20.2. Prefix hints can create information leaks

If a token begins with the tenant name, it can expose organization identity in logs/clients. If designing tokens with routing hints, use an **opaque, nonsecret, non-PII tenant routing ID** where possible, and never embed emails or customer names in tokens.

### 20.3. Token strings must never appear in URLs

```http
POST /oauth2/introspect HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <RS_CREDENTIAL>

token=opq_synthetic_token
```

Not:

```text
GET /introspect?token=opq_SECRET
```

Even when using a proper POST body, wire logging/proxies can still log bodies. Redact on both success and error paths.

## 21. Tenant-specific quotas, fairness, and fault tolerance

A shared AS serving 10,000 tenants can encounter:

- Tenant Alpha at 100 RPS.
- Tenant Beta at 50 RPS.
- Tenant Gamma sending 20,000 invalid Bearer tokens/s.

Without rate limits/fairness, Gamma can exhaust connections/overload the AS, impacting Alpha/Beta authentication.

### 21.1. Per-tenant bulkheads

```text
Issuer-wide AS outgoing connections: bounded
Tenant Alpha introspection concurrency: bounded
Tenant Beta introspection concurrency: bounded
Tenant Gamma introspection concurrency: bounded
Global retry budget: bounded
```

A policy can allocate tenant priority/capacity, but must prevent callers from picking another tenant to bypass quotas. Trusted route/caller identity along with AS metadata form the basis of attribution.

### 21.2. Circuit breakers: per issuer vs. per tenant

If the shared AS fails completely, a per-issuer breaker makes sense. If tenant Beta has a dedicated AS endpoint/DB that slows down, a per-tenant/realm breaker can limit blast radius. Metrics must distinguish:

- AS dependency 5xx/timeouts.
- Token `active:false` (not a dependency failure).
- RS caller 401/403 credentials/policy.
- Tenant routing failures.
- Cache/Redis outages.
- KMS decrypt failures.
- Tenant quota exceeded.

**Never open a circuit breaker because an attacker sends many inactive tokens**; that is a correct auth decision, not an AS outage.

### 21.3. Retries must not amplify tenant attacks

Only retry transient errors such as 429/503/network errors per policy with bounded attempts, backoff, jitter, a total deadline, and a global budget. Never retry `active:false`/wrong audience/tenant/AS caller 401/TLS trust failures.

### 21.4. AS outages and caching

If Alpha's positive cache is still fresh by TTL with matching tenant/audience and a trusted revocation channel, the system may apply a documented degradation policy. If the cache is expired or the deny store is untrusted, **do not accept stale active entries** to preserve availability. For Beta with high-risk requirements, you can always fail closed when verification is impossible.

### 21.5. Tenant isolation is also resource isolation

Even when DB rows are separated, CPU, DB connection pools, Redis memory, and event consumer throughput may be shared resources. "Isolating the token store" requires planning to contain noisy neighbors so one tenant cannot deprive other tenants of authentication.

## 22. Tenant move, merge, split, and region migration

A tenant can be moved from a shared DB to a dedicated DB or to a new region.

### 22.1. Tenant migration is a security operation

For example:

```text
alpha:
  old token-store shard = shared-eu-01
  new token-store shard = dedicated-eu-alpha
```

If an RS/AS replica still routes Alpha to the old shard, token state can diverge:

```text
old shard: T active=true
new shard: T revoked
```

Do not just copy rows and flip DNS; you need:

- Trusted registry version/epoch.
- Quiesce or dual-read/write protocol with ordering.
- Reconciliation of token/grant/revoke state.
- Cache namespace/version rotation or flush.
- Old/new outbox event cursors.
- Failover regions and routing consistency.
- Tenant keys/KMS permissions.
- Tests ensuring rollback does not "revive" revoked tokens.

### 22.2. No unverified window

During migration, if a lookup fails and code falls back to "find token anywhere," it can query the wrong tenant or leak metadata. Fallbacks must target only the **trusted old/new shard of the same tenant**, with exact issuer/tenant/token identity and appropriate permissions; if unsure, fail closed.

### 22.3. Merging two tenants

Merging Alpha and Beta is a major authorization change. Never simply rewrite `tenant_id` on all Beta tokens to Alpha and let old tokens access new data. Consider reissuing tokens, AS grant migrations, client consent/entitlements, and explicit transition policies.

### 22.4. Splitting a tenant

When splitting Alpha into Alpha-A and Alpha-B, old `tenant_id=alpha` tokens must not automatically work in both new tenants. Explicit token replacement/expiry/deny decisions and object ownership migrations are required.

### 22.5. Multi-region backup/restore

Restoring the token store database from an old backup can bring back `active:true` tokens that were revoked after the snapshot time. You must replay the revoke log or run authoritative state reconciliation before serving traffic. Never reset deny markers/security epochs to an old backup without verification.

## 23. Tenant offboarding and token lifecycle

When tenant Beta is locked/decommissioned:

```text
tenant beta status = OFFBOARDING / SUSPENDED / DELETED
```

The following steps must be designed:

1. Block new token issuance/refresh per policy.
2. Revoke the tenant's ATs/RTs/active grants per AS capability.
3. Emit a trusted tenant-wide revoke/epoch advance if the system supports this mechanism.
4. Invalidate positive caches at all RS/gateway instances.
5. Ensure domain APIs check tenant active state.
6. Stop Beta's background jobs/service credentials.
7. Handle retention/backups/audits per compliance.
8. Rotate/destroy keys under an approved lifecycle.
9. Verify Beta can no longer gain access after offboarding.
10. Do not affect Alpha/Gamma out of scope.

**Deleting the tenant database** without revoking tokens can leave an RS using cached metadata until TTL expires, so domain tenant status gates remain essential.

### 23.1. Never rely on long cache TTLs to "wait for natural expiry"

If the security contract requires immediate tenant suspension, a 30-minute positive TTL violates it. A tenant status fence/global epoch lookup and invalidation events may be needed just like for token revocation.

### 23.2. Credential reuse after tenant deletion

If a tenant slug/ID can be reused for a new customer, old token/cache markers can be misinterpreted. Use **immutable, non-reusable tenant IDs**, explicit versions/namespaces, and tenant activation generations.

## 24. Multi-tenant auditing and observability

Monitoring should show:

| Metric / event | Purpose | Data safety |
| --- | --- | --- |
| `introspection_requests_total` | Call counts by issuer/tenant tier | Contains no tokens |
| `introspection_active_false_total` | Invalid token attempts | Do not treat as AS outage |
| `introspection_as_caller_auth_failures` | Credential mismatch/rotation | Do not log secrets |
| `tenant_routing_failed_total` | Unknown/ambiguous tenant | Do not leak endpoint secrets |
| `tenant_mismatch_denied_total` | Token tenant ≠ requested tenant | Protect tenant names per policy |
| `audience_mismatch_denied_total` | Wrong resource token | Do not log full claims |
| `token_cache_cross_tenant_guard_total` | Positive cache rejected by context | Do not use raw token labels |
| `token_cache_hit_ratio` | Cache efficiency | By tier/region; avoid per-token cardinality |
| `tenant_quota_rejected_total` | Noisy-neighbor protection | Attribution from trusted context |
| `revocation_event_lag_seconds` | Consumer freshness by issuer/tenant partition | Contains no tokens |
| `revoke_to_deny_seconds` | Security correctness | Synthetic probes/secure IDs |
| `kms_errors_total` | Tenant key access issues | Redact key material |
| `tenant_migration_security_fence_total` | Registry epoch/migration gating | Audit privileged transitions |

### 24.1. Example log (synthetic)

```json
{
  "operation": "oauth.introspection",
  "issuerAlias": "auth-primary",
  "tenantAlias": "alpha",
  "resourceAlias": "orders",
  "callerAlias": "orders-rs-alpha",
  "result": "TENANT_MATCH",
  "cache": "MISS",
  "latencyMs": 42,
  "traceId": "synthetic-trace-42",
  "rawAccessToken": "REDACTED",
  "clientSecret": "REDACTED"
}
```

Tenant aliases can be PII/business-sensitive when logs are shared; enforce log access control, retention, and exports per tenancy policy. Never store subject emails, tokens, or bearer secrets in metric labels.

### 24.2. Auditing sensitive operations

- Issuer/tenant mapping configuration.
- Changes to AS caller permissions.
- Token store DB shard assignments.
- Token lookup HMAC key rotation.
- Per-tenant KMS key policy/rotation.
- Bulk revocation/grant epochs.
- Tenant suspension/activation/offboarding.
- Cross-tenant admin introspection.
- Tenant migration and backup restoration.
- Redis deny marker deletion.
- Event consumer offset resets.
- Break-glass emergency access.

An audit event must include actor identity, scope, reason/reference, and outcome, without containing raw credentials. For global tenant admins, dual control may be required by policy.

## 25. Distinguishing operational errors from revoked tokens

| Result | Interpretation | Response |
| --- | --- | --- |
| AS HTTP 200 `active:true` and right tenant | Token may pass tenant auth step | Proceed to aud/scope/domain checks |
| AS HTTP 200 `active:false` | Token inactive or not visible per AS policy | Deny; do not retry across ASes looking for active |
| AS HTTP 200 active true but wrong tenant | Cross-tenant mismatch | Deny; alert if anomalous |
| AS HTTP 200 active true but wrong audience | Token intended for another RS | Deny |
| AS HTTP 401 | RS caller secret rejected | Fail closed; ops fixes credential |
| AS HTTP 403 | RS caller lacks permission to introspect | Fail closed; fix authz policy |
| AS HTTP 429 | Quota/rate limit | Bounded backoff within deadline |
| AS HTTP 503/timeout | AS dependency unavailable | Do not ALLOW without a fresh verified cache |
| Tenant registry unavailable | Cannot choose issuer/trust context | Fail closed |
| Tenant DB permission denied | RLS/DB role issue | Never fall back to global admin |
| Redis cache unavailable | Cannot know cached state/deny | Online authoritative check or fail closed |
| KMS tenant key denied/unavailable | Cannot look up state safely | Do not skip decryption/tenant gate |
| Tenant suspended | Business security state | Deny per tenant status policy |
| Revoke event lag/gap | Positive cache not guaranteed fresh enough | Bypass/revalidate/fail closed |

### 25.1. HTTP status codes at the Resource Server

- Inactive token: typically `401 invalid_token` per Bearer semantics.
- Active token missing scope: typically `403 insufficient_scope`.
- Active token wrong tenant: may return 403 or a policy aimed at avoiding enumeration; **never reveal "Alpha's token" to a Beta client**.
- AS/registry/secret store errors: must not grant a principal; may return `503` with tested custom exception handling.
- Unknown tenant route: typically 404/400/403 depending on API design; what matters is failing closed and not exposing internal topology.

Do not assume a custom `RuntimeException` automatically maps to 503 in Spring Security; integration tests are required.

## 26. Threat scenarios and defenses

### 26.1. Cross-tenant cache poisoning

An attacker causes the RS to store Alpha token metadata under a Beta key by sending a request with `tenant_id=beta` while the system keys from the header before introspection. Subsequent Beta requests then hit the Alpha cache and inherit its scopes.

Defenses:

- Cache keys built from trusted context, not solely client hints.
- Cache values contain verified tenant and issuer.
- Reads verify the tenant on the read path.
- Writes occur only after introspection metadata matches.
- Test parallel A/B requests using the same token.

### 26.2. Confused deputy with introspection client

Orders-Beta has an AS credential permitted to introspect all tenants, so an attacker tricks it into querying an Alpha token and obtaining metadata. Mitigations:

- Minimal AS caller tenant/resource permissions.
- RS verifies tenant/request match.
- Redact metadata of other tenants.
- Audit cross-tenant caller access.

### 26.3. SQL tenant context leak through connection pool

Transaction A sets tenant Alpha. An exception occurs, and the session context is not reset. Transaction B reuses the same connection and reads Alpha token rows.

Mitigations:

- Transaction-local `set_config(..., true)`.
- Explicit tenant predicates.
- RLS.
- Connection pool reuse tests.
- Role separation and SQL injection hardening.

### 26.4. Redis `KEYS *` / wildcard delete

A tenant admin triggers `DEL oauth:pos:*` on a shared Redis instance, affecting all tenants. Mitigation: disallow wildcard deletes or Redis admin ops in tenant-facing code, use scoped operations, ACLs, and separate clusters when needed.

### 26.5. Forged bulk revoke

An attacker publishes a `TENANT_SUSPENDED tenant=beta` event to an unauthenticated broker, denying Beta service. Requires authenticated producers, event authorization, issuer/tenant scope, versioning, idempotency, and a protected control plane.

### 26.6. Token spraying / quota hijack

An attacker generates invalid tokens while declaring `X-Tenant-Id=alpha` to shift cost onto Alpha. Rate limiting needs a trusted attribution source, anonymous/IP/edge quotas prior to authentication, and per-trust-context AS call budgets. Never accept a user-supplied tenant ID alone for quota accounting.

### 26.7. Token exchange confused deputy

The Orders service uses a global client credential to exchange an Alpha token for a Billing-Beta token without a user/tenant grant. Requires explicit AS resource/tenant policy, transaction-level authorization, audience-scoped tokens, and delegation chain auditing.

### 26.8. Region restore resurrects revoked tokens

Tenant Alpha is restored from a pre-revocation backup; the new AS replica sees the token active while the event consumer already processed revocation. Requires replaying authoritative revoke events/epochs, deny markers, and a migration/failover fence before serving traffic.

### 26.9. Cross-tenant log and analytics disclosure

A support dashboard exposes Beta introspection metadata to an Alpha analyst via shared logs. Never log raw tokens, minimize metadata, enforce tenant-aware log access policies, and partition by trust level when needed.

## 27. Token store isolation testing matrix

Tests must cover the **AS token store**, **RS authentication/cache**, **domain authorization**, **revocation**, **multi-region**, and **operations**.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| 01 | Alpha token introspected by Alpha caller | Metadata within exact contract |
| 02 | Alpha token introspected by unauthorized Beta caller | No Alpha metadata disclosed |
| 03 | Alpha token calls Orders Alpha | Passes auth if aud/scope/exp valid |
| 04 | Alpha token calls Orders Beta | Deny tenant mismatch |
| 05 | Alpha token calls Billing Alpha with Orders aud | Deny wrong audience |
| 06 | Alpha token has `orders.read`, request needs `orders.write` | Deny missing scope |
| 07 | `orders.readall` vs. `orders.read` | Exact-match deny |
| 08 | AS returns HTTP 200 `active:false` | Deny |
| 09 | AS returns string `active:"true"` | Reject invalid schema |
| 10 | AS returns numeric `tenant_id` violating contract | Reject |
| 11 | AS omits tenant metadata when contract requires it | Fail closed |
| 12 | AS returns contradictory `tenant` and `tenant_id` | Reject/contract test |
| 13 | Right-tenant token with expired `exp` | Deny |
| 14 | Token has `exp` in milliseconds instead of seconds | Strict schema test |
| 15 | RT-only token presented as Bearer AT | Reject token type |
| 16 | `token_type_hint=access_token` on an actual RT | Hint grants no permission |
| 17 | Opaque token prefix modified to Beta | Grants no Beta rights |
| 18 | Client sends `X-Tenant-Id: Beta` | Not trusted as authority |
| 19 | Client sends `X-Introspection-Url` pointing to malicious host | SSRF guard |
| 20 | Unknown tenant host/route | Fail closed, no global fallback |
| 21 | Spoofed Host header | Trusted ingress/route validation |
| 22 | Spoofed X-Forwarded-Host | Header trust boundary |
| 23 | AS-A token sent to AS-B via fallback iteration | No token spraying |
| 24 | Two issuers issue the same token string | Separate cache/lookup namespaces |
| 25 | Two tenants share the same `sub` | User principals do not mix |
| 26 | Two tenants share the same `client_id` | Client registration isolation |
| 27 | DB query missing tenant predicate | Blocked by RLS/validation |
| 28 | RLS tenant context not set | Query denied/returns no rows |
| 29 | RLS context alpha queries Beta rows | No cross-tenant results |
| 30 | Pooled connection reused Alpha then Beta | No leaked session context |
| 31 | Transaction rollback after set_config | Tenant context reset |
| 32 | App DB role has BYPASSRLS | Blocked by security config test |
| 33 | SQL injection attempts to alter app.tenant_id | Prevention/role separation |
| 34 | Unaudited admin query | Blocked by privileged access policy |
| 35 | Token store lookup key is digest only | Composite issuer/tenant key required |
| 36 | `token_ref` collision across tenants | Scoped uniqueness/correlation |
| 37 | Global token locator finds Alpha row for Beta caller | Caller policy does not leak Alpha |
| 38 | Missing per-tenant HMAC lookup key | Fail closed, no plaintext fallback |
| 39 | Key rotation v2→v3 | Old tokens handled per policy, no cross-tenant leak |
| 40 | HMAC key reused as DEK | Blocked by security design check |
| 41 | Tenant Alpha KMS key decrypts Beta data | Denied by KMS policy |
| 42 | KMS unavailable | No encryption bypass |
| 43 | AS stores raw AT in logs | Blocked by redaction test |
| 44 | Raw token in Redis cache key | Blocked by security review |
| 45 | Positive cache key uses token string only | Test detects cross-context reuse |
| 46 | Positive cache value missing verified tenant | Blocked by read-path validation |
| 47 | Candidate tenant Beta, AS metadata Alpha | Deny, do not write Beta cache |
| 48 | Same token string in Alpha/Beta shards | No collision |
| 49 | Multi-audience token | Resource-scoped authorization |
| 50 | Cache TTL exceeds `exp` | Cap/deny |
| 51 | Cache sliding TTL on each hit | Test blocks indefinite allow |
| 52 | AS omits `exp` | Bounded TTL or no cache |
| 53 | Tenant Beta cache hit when Alpha caller unauthorized | Caller-context isolation |
| 54 | AS HTTP 401 wrong caller credential | Do not treat token as revoked |
| 55 | AS HTTP 503 + expired cache | Fail closed |
| 56 | AS HTTP 429 rate limit | Bounded backoff/deadline |
| 57 | Invalid token spraying from Gamma | Gamma does not exhaust Alpha/Beta budgets |
| 58 | Surge in unknown tenant attempts | Edge anonymous quota/reject |
| 59 | Circuit breaker counts `active:false` as outage | Test detects misclassified failure |
| 60 | L1 Alpha principal stored in Beta namespace | Denied by cross-tenant guard |
| 61 | Alpha Redis ACL reads Beta namespace | Denied by ACL |
| 62 | Tenant admin executes Redis wildcard delete | Unauthorized |
| 63 | Redis LRU evicts deny marker | Durable deny safety test |
| 64 | Revoke Alpha T | Only intended token(s) become inactive |
| 65 | Revoked Alpha tokenRef collides with Beta | Does not revoke Beta |
| 66 | Forged Beta revocation event | Consumer rejects |
| 67 | Revocation event v42 then delayed v41 | v42 wins |
| 68 | Stale active response arrives after Alpha revoke | No resurrection |
| 69 | Event arrives before token-ref mapping | Tombstone/fencing wins |
| 70 | Alpha tenant-wide revoke epoch | Does not affect Beta |
| 71 | RT revoked while AT stays active per AS policy | Do not assume all ATs revoked |
| 72 | Refresh race mints AT after logout | Family policy test |
| 73 | DPoP-bound token missing proof | Deny despite active cache |
| 74 | DPoP `jti` replay | Deny |
| 75 | mTLS-bound token wrong cert | Deny |
| 76 | Tenant Alpha subject holds valid Beta membership | Explicit multi-tenant grant check |
| 77 | Tenant Alpha valid scope on Beta order | Denied by domain object authorization |
| 78 | Recently revoked tenant membership | Denied by domain policy |
| 79 | Global `ROLE_ADMIN` accidentally applies to all tenants | Tenant-scoped role test |
| 80 | Internal worker service account calls cross-tenant | Explicit delegation policy |
| 81 | Token exchange issues downstream Billing token | Correct aud + tenant binding |
| 82 | Shared AS response contains other tenants' PII | Data minimization test |
| 83 | Introspection timing reveals token existence | Evaluate enumeration risk |
| 84 | Auth error states "Token belongs to Alpha" to Beta caller | Redaction/no disclosure |
| 85 | Tenant migration changes DB shard | Registry version, no stale fallback |
| 86 | Migration rollback brings back revoked token | Reconciliation/fence |
| 87 | Cross-region restore from old backup | Replay revoke/security epoch |
| 88 | Tenant ID reused for new customer | Immutable ID/generation guard |
| 89 | Tenant offboarding only deletes DB | Token caches/AS state still denied |
| 90 | Tenant suspension in shared RS | Denied by domain tenant status gate |
| 91 | Browser BFF logout only clears cookie | Check AT revocation policy |
| 92 | AS caller secret rotation for one tenant fails | Does not impact other tenants outside shared dependency |
| 93 | Broker consumer lag in Beta | Beta cache degraded policy |
| 94 | Redis replica stale deny state | Consistency policy fails closed |
| 95 | Shared AS outage | Does not fail open across all tenants |
| 96 | Rate limit attribution based on forged X-Tenant-Id | Blocked by security test |
| 97 | SQL export omits tenant filter | Export authorization/data scope |
| 98 | Tenant Alpha support operator views Beta audit | Access control deny |
| 99 | Cache fingerprint key leaked | Rotate/flush by tenant/issuer |
| 100 | End-to-end synthetic replay of Alpha token in Beta | Consistently denied across all regions |

**Specifically test negative outcomes**: having `active:true` alone is insufficient; test wrong tenant, wrong issuer, wrong resource, wrong scope, expired, revoked, forged headers, cross-tenant cache hits, and AS caller auth failures. Use synthetic tokens/fixtures, never production bearer tokens in public test tools.

## 28. Detailed testing with requests and introspection mocks

### 28.1. Valid Alpha path

```http
GET /tenants/alpha/orders/ord-a-1 HTTP/1.1
Authorization: Bearer opq_synthetic_alpha_T
```

The AS mock returns:

```json
{
  "active": true,
  "tenant_id": "alpha",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "sub": "usr-42",
  "exp": 1893456000
}
```

Use a fake `Clock` aligned with the `exp` fixture. When the order belongs to Alpha and the principal is authorized, expect 200.

### 28.2. Alpha token accessing Beta

Same Bearer token, changed path:

```http
GET /tenants/beta/orders/ord-b-2 HTTP/1.1
Authorization: Bearer opq_synthetic_alpha_T
```

Expected: **DENY**, even though `active:true` and scope matches. The test must not rely on a message revealing tenant Alpha.

### 28.3. Cross-tenant cache collision

```text
1. Warm positive cache for T_alpha, tenant Alpha.
2. Send request for Beta using T_alpha.
3. Force same raw token string/collision in fake AS test partition.
4. Assert Beta never receives Alpha cached principal.
5. Assert no Beta positive entry is written.
```

### 28.4. AS caller isolation

```text
Given:
  orders-rs-alpha credential only allows Alpha.
When:
  caller introspects Beta token.
Then:
  no sensitive Beta metadata is returned.
  no active Beta principal reaches Alpha RS.
```

This tests the **AS boundary**, not just the Spring Security filter chain.

### 28.5. RLS connection pooling

```text
1. Open transaction for Alpha with trusted context.
2. Query token_records and verify Alpha rows only.
3. Commit and return connection to pool.
4. Reuse same connection for Beta.
5. Verify Beta rows only, never Alpha.
6. Repeat after exception, rollback, timeout.
```

### 28.6. Revocation race

```text
A: Begin introspection T_alpha; AS prepares active=true.
B: AS commits revoke(T_alpha); event adds deny marker.
A: Delayed active response arrives.
Expected: atomic positive write fails; T_alpha remains denied.

Also:
  T_beta (different tenant, same token_ref in test)
  must remain unaffected.
```

### 28.7. Concurrent tenant requests

Run Alpha/Beta requests concurrently with interleaved fake AS responses. If a singleton stores a mutable `currentTenant` and suffers a race, the test will catch A's principal being used for B. Use immutable context and prebuilt managers.

### 28.8. Migration/failover

During tenant migration, make the old shard active and the new shard revoked to simulate split-brain. The RS/AS must follow the authoritative migration epoch and **must not fall back to the old shard** to restore rights of a revoked token.

## 29. Runbook on suspected cross-tenant token leaks

Indicators:

- An Alpha user accesses a Beta object.
- AS logs show an Alpha caller introspecting a Beta token.
- A Redis cache entry under a Beta key contains Alpha's `sub`.
- Unclear whether requests pass through the trusted tenant resolver.
- The system returns different tenant metadata on cache hit vs. miss.
- A KMS/DB role holds unexpectedly broad permissions.

Response steps:

1. **Isolate** affected routes/tenants/issuers/token instances.
2. **Block the exploitation path** via route deny or tenant-specific fail closed; never enable `permitAll`.
3. **Revoke potentially exposed tokens** at the AS within the identified scope; consider grants/families if needed.
4. **Invalidate related caches** at gateway, RS L1/L2, shared Redis, and stale AS response paths.
5. **Ensure revoked tokens are not revived** by in-flight responses.
6. **Audit AS introspection caller permissions** and tenant registry mappings.
7. **Inspect RLS/DB roles**: tenant predicates, pooled connection contexts, and privileged bypasses.
8. **Inspect Redis keys/ACLs and the cache key generator**.
9. **Inspect event fanout/consumer offsets**: tenant scope and partition lag.
10. **Inspect logs/traces** to determine if raw tokens, Basic secrets, or PII leaked.
11. **Rotate compromised secrets** by category: RS caller, HMAC lookup, KMS, OAuth client; do not blindly rotate unrelated keys.
12. **Verify restoration of tenant isolation** with negative integration tests.
13. **Assess read/written data**, domain ACLs, and audit evidence per the incident process.
14. **Conduct a root-cause review** and add fail-closed guards before cache/DB layers.
15. **Verify all regions/deployments** received the fix with no stale config.
16. **Monitor for recurrence** via tenant mismatch/cross-tenant metrics without logging raw bearer tokens.

### 29.1. When Alpha's token works in Beta

Check in priority order:

```text
A. Is route tenant correctly resolved?
B. Does AS response contain trusted tenant metadata?
C. Did RS compare exact tenant before creating Authentication?
D. Did cache lookup use issuer/resource/tenant context?
E. Was wrong principal reused from another tenant?
F. Did domain DB query omit tenant predicate?
G. Is there an alternate auth path bypassing the filter?
```

Do not just patch a single `WHERE tenant_id` in a domain query if caches already mixed principals: fix every broken trust boundary.

### 29.2. When one tenant overloads the shared AS

- Apply anonymous/edge rate limits prior to introspection.
- Bound AS call concurrency per tenant/caller/issuer.
- Inspect token spraying and negative-cache cardinality.
- Configure retry budgets and breakers properly.
- If necessary, move the large tenant to a dedicated tier with registry/migration epochs.
- Do not shut down all tenants if scoped containment can protect them.

### 29.3. When the tenant route/KMS registry fails

Do not fall back to a default global tenant or default secret. Requests whose tenant cannot be verified must fail closed, potentially returning dependency errors per API policy. Restore the trusted registry from a managed source and test for zero cross-tenant access.

### 29.4. When a tenant is about to be offboarded

Ensure the AS stops issuing and refreshing tokens, revokes by grant/session scope, emits invalidation events, blocks domain APIs, locks service accounts, and verifies data/secret retention. Confirm old tokens do not resurrect after region failover.

## 30. Hands-on exercises for building token store isolation

### Exercise 1 — Identify the trust context

Draw an AS/RS diagram listing tenant/issuer/resource/caller/subject. Mark where trusted data lives and where only client hints exist.

### Exercise 2 — Token store schema

Create the `token_records` table with composite `issuer_id,tenant_id,token_lookup`. Write SQL lookup/revoke update statements with tenant predicates; deliberately test omitting the predicate to evaluate RLS.

### Exercise 3 — RLS transaction isolation

Use transaction-local `set_config`, a least-privilege app DB role, and a connection pool test Alpha→Beta→Alpha. Verify missing tenant context denies.

### Exercise 4 — Token locator

Simulate a shared AS with a globally keyed token locator; resolve the tenant from opaque T but only return details if the AS caller is permitted. Never use an untrusted prefix as authentication.

### Exercise 5 — Introspection caller policy

Create callers `orders-rs-alpha` and `orders-rs-beta` with distinct permissions. Test that caller Alpha never receives metadata of a Beta token.

### Exercise 6 — Resource audience

Create an Alpha token with `aud=Orders`; call Billing Alpha and verify deny, even when the tenant matches.

### Exercise 7 — Tenant-bound Spring introspector

Use `TenantBoundOpaqueTokenIntrospector` and an AS mock to test tenant and audience mismatches. Wire into `SecurityFilterChain` and verify `SCOPE_orders.read`.

### Exercise 8 — Cache namespacing

Cache the same synthetic token string under two issuer/tenant contexts. Verify zero cross-context cache hits; verify TTL and HMAC fingerprints.

### Exercise 9 — Revoke + event

Have the AS revoke an Alpha token, have the consumer process `issuer+tenant+token_ref` and write a deny marker. A Beta token with the same synthetic `tokenRef` must remain unaffected.

### Exercise 10 — Late-response race

Hold back an `active:true` response until after the AS has revoked, then release it. The cache write must be blocked by deny-wins.

### Exercise 11 — Noisy neighbor

Send a burst of synthetic invalid tokens from Gamma in staging. Verify quotas/bulkheads prevent AS timeouts for Alpha/Beta, without failing open.

### Exercise 12 — KMS policy

Verify AS Alpha can decrypt Alpha metadata but is denied calling Beta's KMS key without authorization.

### Exercise 13 — Tenant migration

Move Alpha from a shared DB to a dedicated DB with a migration generation, verifying revoked tokens do not become active again after rollback/restore.

### Exercise 14 — Domain BOLA

Alpha token with valid scope targeting a Beta order; repositories and domain ACLs must deny even after authentication succeeds.

### Exercise 15 — Observability and runbook

Report tenant-mismatch denials, AS caller violations, cache cross-tenant guards, revoke-to-deny timings, and migration events. Ensure logs contain no raw Bearer tokens, Basic secrets, or unauthorized customer PII.

## 31. Production checklist

1. **Tenant is a clearly defined security boundary**.
2. Separate tenant, issuer, resource, OAuth client, subject, and token instance.
3. Never infer tenant from an unverified opaque token prefix.
4. Never use an unauthenticated `X-Tenant-Id` for authorization.
5. Maintain a trusted issuer/tenant route registry; no SSRF via AS URI.
6. Never spray Bearer tokens to all issuers to locate a token.
7. AS holds authoritative token identity and tenant binding.
8. DB token store has a composite issuer+tenant+token key.
9. Every query/update/delete revocation carries tenant scope.
10. Use RLS/DB roles aligned with the risk model.
11. Do not treat custom PostgreSQL GUCs as unforgeable.
12. Set tenant context inside transactions and test pool reuse.
13. Runtime app DB role lacks BYPASSRLS/superuser.
14. Admin/batch cross-tenant operations have dedicated roles/auditing.
15. Never use null tenant = all tenants in auth paths.
16. Look up tokens using a secret-keyed digest or appropriate protection.
17. AS must resolve routing before applying tenant-scoped HMAC.
18. Never brute-force introspect tokens across multiple ASes.
19. KMS/DEKs and lookup HMAC keys have separate scopes/rotation.
20. Never reuse an OAuth client secret as a data encryption key.
21. Per-tenant introspection caller permissions when supported by AS.
22. Tenant A callers never receive B's PII/token state outside policy.
23. Verify `active` boolean and actual token type.
24. Verify exact audience matches resource.
25. Verify exact scopes, no substring/prefix matching.
26. Verify trusted tenant metadata/grants.
27. `exp` is optional in RFC 7662; policy must be explicit.
28. Domain object/tenant ACLs remain independent of token authentication.
29. Avoid global `ROLE_ADMIN` without tenant scope.
30. Positive cache keys bind issuer/tenant/resource/caller + token HMAC.
31. Never log/store raw bearer tokens in cache diagnostics.
32. Positive TTL never exceeds `exp`; no infinite sliding.
33. Negative cache and AS errors have separate policies.
34. Redis prefixes do not replace ACL/cluster isolation.
35. Deny markers cannot be silently dropped by LRU/replication.
36. Revoke events carry issuer+tenant+token reference+version.
37. Trusted producer/consumer authentication and idempotency.
38. Deny-wins is atomic against in-flight introspection.
39. Marker lifetime matches token validity/AS finality.
40. Tenant-wide revocations require scope/approval/auditing.
41. Refresh token revocation does not automatically revoke ATs unless AS guarantees it.
42. WebFlux never misuses ThreadLocal tenant context.
43. WebFlux never calls `block()` on the event loop.
44. Never use a mutable singleton `currentTenant`.
45. Never auto-fallback unknown tenants to an admin/default issuer.
46. Apply quotas/bulkheads/fairness to limit noisy neighbors.
47. Retry only transient errors, bounded; never retry inactive tokens.
48. Maintain a cross-tenant leak incident runbook.
49. Tenant migrations/backups enforce security epochs/registry fencing.
50. Tenant offboarding covers AT/RT/caches/grants/service accounts.
51. Testing covers SQL/RLS, AS policies, HTTP caches, and domain BOLA.
52. Testing covers multi-replica/region and late-response revoke races.
53. Never log PII/Basic secrets/raw tokens in tracing/metrics.
54. Monitor tenant mismatch/issuer mismatch and cross-tenant cache hits.
55. Have a revalidation checklist after framework/AS version upgrades.
56. Do not assume `tenant_id` metadata is mandatory under RFC 7662.
57. Sender-constrained DPoP/mTLS tokens must verify proof per request.
58. AS outages/registry outages never become default allow.
59. Separate positive cache freshness from deny marker durability.
60. Report security isolation from real tests, not code review alone.

**Conclusion:** **Isolating the token store** in a **multi-tenant OAuth 2.0 opaque token** system is not solved merely by adding `tenant_id` to a table. A secure architecture requires **explicit AS token identity and storage partitioning, DB-level least privilege/RLS where appropriate, protected token lookup, tenant-aware introspection caller authorization, trusted tenant routing, exact audience/scope/expiry checks, and domain object authorization**. RS caches must separate **issuer/tenant/resource/caller/token instance**, while revocation must rely on **trusted tenant-scoped events, deny-wins, and reconciliation**. Whenever trusted evidence of the tenant or token is missing, **fail closed**. The definition of done is that **no access path allows tenant Alpha's token/metadata to read, write, or authorize inside Beta**, including during cache hits, AS outages, token revocations, migrations, and multi-region failovers.

### References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** roles, grants, client authentication, and scopes.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer token handling and error semantics.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking AT/RT per AS policy.
- **RFC 7662 — OAuth 2.0 Token Introspection:** protected endpoint, `active`, `scope`, `aud`, `exp`.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegation/downstream token exchange.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource/audience isolation.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** sender-constrained tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof/key binding and replay prevention.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth hardening and token leakage prevention.
- **RFC 9701 — OAuth 2.0 Token Introspection with JWT Response:** signed introspection response profile when AS supports it.
- **Spring Security Reference — OAuth 2.0 Resource Server / Opaque Tokens:** `OpaqueTokenIntrospector`, principal, and authorities.
- **Spring Security Reference — Multitenancy:** tenant/issuer resolution and `AuthenticationManagerResolver` patterns.
- **Spring Security Reference — Reactive OAuth 2.0 Resource Server:** `ReactiveOpaqueTokenIntrospector` and WebFlux.
- **PostgreSQL documentation — Row Security Policies:** `ENABLE/FORCE ROW LEVEL SECURITY`, `BYPASSRLS`, and role behavior.
- **PostgreSQL documentation — Configuration / Functions:** `set_config`, transaction-local settings, and connection pools.
- **Redis documentation — ACL, scripting and eviction policies:** cache isolation/atomicity and deny marker risks.
- **Apache Kafka documentation — Consumer groups, offsets and delivery semantics:** trusted revocation fan-out/replay.
- **OWASP API Security Top 10:** Broken Object Level Authorization (BOLA), broken authentication, and resource consumption.
- **OWASP Logging Cheat Sheet:** avoiding leaks of raw tokens, secrets, and tenant-sensitive data in logs/traces.
- **OWASP Secrets Management Cheat Sheet:** tenant KMS/HMAC/AS caller credentials lifecycle.
