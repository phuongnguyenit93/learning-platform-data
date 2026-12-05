# Dual Issuance

An Authorization Server (AS) currently issuing **JWT access tokens** may need to migrate to **opaque access tokens** so Resource Servers (RS) verify token state via RFC 7662 introspection. During the transition period, some clients/RSs still need JWTs while new systems need opaque tokens. **Dual issuance** is the strategy where an AS can issue both credential formats under a controlled migration policy so systems transition incrementally.

This is a larger change than swapping a token string. JWTs typically allow an RS to verify signatures and claims locally; opaque tokens require calling the AS (or using a still-valid cached introspection result). The two models differ in **trust boundary, revocation, caching, availability, telemetry, introspection authorization, and behavior during AS outages**. If both tokens are issued without strictly binding client, audience, scope, lifetime, and resource, an organization may inadvertently create extra bearer credentials, widen blast radius, or let the wrong token type reach an API.

The lesson **"Dual Issuance"** belongs to the **"Migration"** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The module studies opaque access token mechanisms in OAuth 2.0, distinguishes them from JWTs and explains how RSs verify validity via introspection, while managing scope, audience, expiration, revocation, caching, and resilience. This lesson focuses on **controlled dual issuance**, compatibility architecture during transition, cohort-by-cohort rollout, testing, monitoring, cutover, and rollback.

> **Key principle:** Dual issuance **is not a standard OAuth 2.0 response field for returning two access tokens**. The standard OAuth 2.0 token response has one `access_token` field; response extensions may be defined but require a clear client contract. A safe design must specify which token is for which resource, which client may receive it, which RS accepts it, and how both are revoked. **Never treat JWTs and opaque tokens as two strings that can be swapped arbitrarily.**

**Example scope:** OAuth 2.0, RFC 6749/7662/8707/9068, Java 17, Spring Boot 3.x, and Spring Security 6.5+. Tokens, clients, endpoints, issuers, and data in this lesson are simulated. The name `legacy` denotes old JWT access tokens, and `opaque` denotes new access tokens. Custom/extension APIs in examples are **illustrative application contracts**, not default Spring Security APIs or mandatory RFC requirements.

## 1. What Is Dual Issuance?

**Dual issuance** is the ability of an AS to issue **two different token representations** during a migration period, typically:

- **Legacy JWT access token:** for clients/RSs not yet migrated to introspection or still dependent on JWT claims/signatures.
- **New opaque access token:** for clients/RSs ready to call introspection and enforce the new policy.

Both tokens may represent the **same authorization context** (subject/client/grant/scope/resource) yet must have **separate credential identities, lifetimes, audience bindings, and managed state**.

```mermaid
flowchart TD
    C[OAuth Client / Token Request] --> A[Authorization Server]
    A --> P[Migration Policy]
    P --> L[Legacy JWT Issuer]
    P --> O[Opaque Token Issuer]
    L --> JT[JWT Access Token]
    O --> OT[Opaque Access Token]
    JT --> R1[Legacy Resource Server]
    OT --> R2[Opaque Resource Server]
    R2 --> I[AS Introspection Endpoint]
    I --> S[(AS Token / Grant State)]
```

The AS is **not required** to return both tokens to every client. Policy can:

1. Issue only JWTs to the legacy cohort.
2. Issue only opaque tokens to the migrated cohort.
3. Issue both to certain clients/test cohorts under a custom contract, with separate resources and usage.
4. Issue tokens per request/resource so the client fetches the right token for each API.

### 1.1. Dual issuance vs. dual validation

Two concepts are often confused:

| Concept | AS behavior | RS behavior |
|---|---|---|
| **Dual issuance** | Can issue both JWT and opaque tokens | Does not necessarily accept both |
| **Dual validation** | May issue only one token per policy | RS temporarily accepts old JWT and new opaque |
| **Dual consumption** | Client receives/stores two credentials | Client actually selects the right token per resource |
| **Single-format cutover** | AS issues only the new format | RS has stopped accepting the old format |

An organization may need **dual validation** without dual issuance in the same response. For example, the AS migrates client cohorts to opaque gradually while RSs support legacy JWTs and new opaque tokens during rollout.

### 1.2. Dual issuance does not mean "every request gets two bearer tokens"

If the AS issues both tokens for every request, each authorization grant creates an extra bearer credential that can be stolen/replayed. This increases:

- The number of credentials to store, transmit, redact, and revoke.
- Opportunities for clients to send the wrong token to an API.
- Difficulty synchronizing scope, audience, lifetime, and grant status.
- Introspection/cache and token-store costs.
- The number of incident scenarios to investigate.

Only dual-issue when there is **a specific compatibility requirement**, with an owner, a deadline, and exit criteria.

## 2. Standard OAuth 2.0 Token Response Has Only One `access_token`

RFC 6749 Section 5.1 defines a token response with standard fields such as:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT_REDACTED",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
```

This is **one access token** in the `access_token` field. `token_type`, `expires_in`, and `scope` describe the token response per the contract.

### 2.1. Extension response parameters can be added, but the client must know the contract

OAuth permits extension response parameters under protocol rules. An AS might define a custom response like:

```json
{
  "access_token": "OPAQUE_AT_REDACTED",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "legacy_access_token": "JWT_AT_REDACTED",
  "legacy_token_type": "Bearer",
  "legacy_expires_in": 300
}
```

This is a **custom extension**, not a standard OAuth 2.0 dual-token response. Generic OAuth clients may **ignore unrecognized response fields**. Therefore:

- Clients must be upgraded to understand the custom field and select the right token.
- Token type, expiry, scope, resource/audience, and refresh/revocation semantics must be defined for each token.
- The contract must be versioned and backward-compatibility tested.
- Never place two tokens in the same string or join them with a delimiter.
- Never assume a single `expires_in` applies to both if lifetimes differ.

### 2.2. Response extension pattern with clearer metadata

If the organization genuinely needs a custom response, a split-token structure can be designed:

```json
{
  "access_token": "OPAQUE_AT_REDACTED",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "legacy_token": {
    "access_token": "JWT_AT_REDACTED",
    "token_type": "Bearer",
    "expires_in": 300,
    "resource": "https://legacy.example.test/orders"
  },
  "migration": {
    "contract_version": 1,
    "legacy_usage_until": "2030-03-01T00:00:00Z"
  }
}
```

This is still a **system-defined response schema**. The `migration` metadata does not replace validation at the RS and must not be used by the client as a trusted source to decide authorization locally. The RS must validate tokens per server-side policy.

### 2.3. Wrong approaches

- Returning a JWT in `access_token` and an opaque token in `refresh_token`: wrong semantics, because `refresh_token` is a credential used with the AS token endpoint.
- Returning two tokens with only one `expires_in`, without specifying which token it describes.
- Changing `token_type` to `JWT+Bearer` to imply both: non-standard.
- Stuffing the second token into `scope`, `id_token`, or an unrelated claim.
- Returning both tokens to every client without checking client capability.
- Letting the client pick `audience` or token format from an untrusted header.

## 3. Implementation Patterns for Dual Issuance

There is no single pattern for every system. Choose based on number of clients, resource servers, AS capabilities, and required compatibility.

### 3.1. Pattern A — Issuing tokens per client cohort (recommended default)

```mermaid
flowchart TD
    C1[Legacy Client] --> T1[Token Request]
    C2[Modern Client] --> T2[Token Request]
    T1 --> P[AS Migration Policy]
    T2 --> P
    P -->|Legacy cohort| J[Issue JWT AT]
    P -->|Migrated cohort| O[Issue Opaque AT]
    J --> R1[Legacy RS]
    O --> R2[Opaque RS + Introspection]
```

The AS can still support both formats system-wide, yet **each token request receives only one format** per registration/policy. Advantages:

- Preserves the standard token response.
- Client stores only one AT per resource request.
- Easy to identify cohorts, owners, and rollback.
- Reduces risk of clients sending the wrong token.

This is usually the safest way to start migration if the goal is shifting clients gradually from JWT to opaque.

### 3.2. Pattern B — Issuing tokens per resource/audience

A client may call multiple APIs with distinct resource boundaries:

```text
Client
  -> token request for resource=orders
  -> opaque AT for Orders API

Client
  -> token request for resource=legacy-reporting
  -> JWT AT for Legacy Reporting API
```

RFC 8707 Resource Indicators supports specifying a resource in the token request if the AS implements that extension. The AS can enforce policy to issue the appropriate format **per resource registration**. Each response still returns one access token.

Do not assume every AS supports RFC 8707; verify metadata, endpoint contracts, and registration.

### 3.3. Pattern C — Two tokens in a custom response

```text
One custom token response:
  access_token = opaque
  legacy_access_token = JWT
```

Use only when there is a **strong compatibility reason**, both client and server are upgraded, and the extension schema is versioned. Must define:

- Which token is primary/canonical.
- Which resource/audience each token binds to.
- Which token goes to which endpoint.
- Whether scopes are identical or narrower.
- Whether expiration/refresh/revocation are independent.
- If one token succeeds and the other fails, how the response/transaction behaves.
- How old clients that ignore the extension still use the standard token.

Main risks: clients may send JWTs to opaque-only RSs or vice versa, and two credentials with overlapping permissions widen the attack surface.

### 3.4. Pattern D — Two independent token requests

The client calls the token endpoint twice with **explicit resource/client/policy**, receiving one AT per response. This is not an atomic dual-issuance operation. There can be:

- Two different lifetimes.
- Two different scopes.
- Two grant/consent checks.
- One request succeeding while the other fails.
- Two different refresh/re-authorization flows.

The client must handle partial success and never use one resource's token for another resource.

### 3.5. Choosing a pattern

| Criterion | Cohort | Resource-specific | Custom dual response | Two token requests |
|---|---|---|---|---|
| Keeps standard token response | **Yes** | **Yes** | No, requires extension | **Yes** |
| Two ATs in one response | No | No | Yes | No |
| Legacy client compatibility | Good if policy keeps old format | Good per resource | Only if extension ignored & main token compatible | Usually good |
| Token/resource isolation | By cohort | **Clearest** | Must be explicitly defined | Clear if requests separated |
| Partial success | N/A within one response | Per request | Must define transaction semantics | Yes |
| Complexity | Low–medium | Medium | High | Medium |

**Recommendation:** Prefer cohort or resource-specific issuance. Choose custom dual responses only if the client contract truly requires both tokens in a single exchange.

## 4. Authorization Context of Both Tokens Must Be Explicitly Compared

If the AS issues both JWT and opaque tokens from the same grant, do not assume they are equivalent just because they share `sub`. Compare:

| Attribute | Legacy JWT | New opaque AT | Migration requirement |
|---|---|---|---|
| Issuer | `iss` legacy issuer | AS issuer/introspection context | Same trust domain or explicit mapping |
| Subject | `sub` | `sub` from introspection | Stable mapping, not string ID match alone |
| Client | `client_id`/claim | `client_id` metadata | Same client registration or mapping |
| Audience | `aud` | `aud` from introspection | No broader than needed resource |
| Scope | `scope`/authorities | `scope` metadata | No broader than legacy policy |
| Expiration | `exp` | `exp` or AS token state | Lifetime per separate policy |
| Revocation | JWT often hard to revoke immediately if stateless | AS state/introspection | Do not assume identical behavior |
| Token ID | `jti` if present | Internal opaque identifier | Do not use as public metric label |
| Sender binding | `cnf`/profile if present | `cnf`/introspection metadata if present | Preserve PoP controls |

### 4.1. Least privilege when issuing two formats

A safe rule is that **the opaque token must never have broader scope/audience than the legacy JWT just for migration convenience**. If narrowing permissions, clarify behavior with clients and test endpoints.

Example:

```json
{
  "legacy_jwt": {
    "aud": "https://api.example.test/orders",
    "scope": "orders:read orders:write",
    "expires_in": 900
  },
  "new_opaque": {
    "aud": "https://api.example.test/orders",
    "scope": "orders:read",
    "expires_in": 600
  }
}
```

This is a valid policy if the business accepts that new clients only have read access. However, do not silently issue an opaque token missing scopes and blame introspection; the migration contract must communicate permission changes.

### 4.2. Do not equate subjects solely by `sub`

Two issuers may use the same `sub=123` for two different principals. If legacy and new issuers differ, mapping needs a namespace:

```text
principal_key = issuer_alias + subject_namespace + subject_id
```

Do not merge accounts or tenants just because two tokens have the same subject string. If the AS keeps the same issuer while changing format, verify that `sub` semantics remain stable.

## 5. Issuance Data Model: Shared Grant, Separate Token Records

The AS should manage **authorization grants** and **access-token representations** in a way that does not conflate identity/state.

```mermaid
erDiagram
    AUTHORIZATION_GRANT ||--o{ ACCESS_TOKEN_RECORD : issues
    OAUTH_CLIENT ||--o{ AUTHORIZATION_GRANT : owns
    RESOURCE ||--o{ ACCESS_TOKEN_RECORD : targets
    AUTHORIZATION_GRANT {
      string grant_id
      string client_id
      string subject_ref
      string state
      datetime created_at
      datetime revoked_at
    }
    ACCESS_TOKEN_RECORD {
      string token_record_id
      string grant_id
      string format
      string resource_id
      string scope_set
      datetime issued_at
      datetime expires_at
      string state
    }
```

This is an **illustrative logical model**, not a standard OAuth schema. One grant can issue multiple ATs per resource, but each AT must have:

- Its own token record/identifier.
- Format (`jwt` or `opaque`) and issuance policy version.
- Approved audience/resource and scopes.
- Issued-at/expiry, active/revoked state.
- Sender binding if present.
- Link to grant/session to apply revocation policy.

### 5.1. Do not use the same token identifier for both representations

A JWT may have `jti`; an opaque token may be looked up by HMAC digest/record ID. Do not reuse the same `jti` or raw token value for both formats. If internal correlation is needed, the AS can attach a **grant ID or issuance operation ID** in a separate event store, without putting it into bearer responses or arbitrary metric labels.

### 5.2. Grant and token states must be defined

Example:

```text
Grant G1:
  state = ACTIVE

Token J1:
  format = JWT
  state = ACTIVE
  expires_at = T+15m

Token O1:
  format = OPAQUE
  state = ACTIVE
  expires_at = T+10m
```

If grant G1 is revoked, the AS must specify the effect on J1/O1 and the refresh token family. O1 can be rejected promptly by the RS via introspection; J1 **does not automatically become invalid at an RS verifying signatures offline**, unless the RS also has a revocation mechanism, introspection, or denylist. Therefore migration must never claim both tokens have identical revocation latency when validation paths differ.

### 5.3. Transactional issuance and partial failure

If a custom dual response requires creating both J1 and O1:

1. AS authenticates/validates client/grant/consent once per policy.
2. AS computes scope/resource/lifetime separately for each representation.
3. AS creates records/claims inside a transaction or with an issuance operation state that can be reconciled.
4. Return the response only when all required tokens are created and state is consistent.
5. If one token succeeds and the other fails, AS must revoke the created token or return a predefined partial-result contract.

**Never return HTTP 200 with half a response while the client thinks both tokens were issued.** If the system lacks cross-token-store/issuer transactions, use operation state/idempotency to clean up orphan tokens.

## 6. Format Selection Policy: Server-Side, Explicit, and Auditable

The AS should not let clients send `format=jwt`/`format=opaque` and receive it arbitrarily. Client requests may be an input, but **authority to select the format must reside in AS-side policy**.

A policy record might contain:

```yaml
client_id: orders-web-v2
resource: https://api.example.test/orders
allowed_formats:
  - opaque
default_format: opaque
legacy_format_allowed: false
policy_version: 12
rollout_cohort: opaque_wave_3
expires_at: 2030-03-01T00:00:00Z
```

This is an example configuration, not standard OAuth fields. The AS must check client registration, grant type, resource, consent, environment, and rollout policy before issuing.

### 6.1. Decision precedence

```text
trusted AS policy
  -> client registration capabilities
  -> requested resource (if supported/authorized)
  -> grant/scope/consent decision
  -> issuance format and lifetime
```

**Do not** use:

- `X-Token-Format: jwt` sent by a public client as the final decision.
- Arbitrary URLs/issuers in headers to select the token issuer.
- Client-supplied `aud` to expand resources.
- Uncontrolled query parameter `legacy=true`.
- User-agent/browser version as sufficient proof to receive legacy tokens.

### 6.2. Feature flags must be scoped

Flag `opaque_issuance_enabled` needs:

- Owner and expiry date.
- Scope by client/resource/environment/cohort.
- Defined default deny/legacy behavior.
- Audit on changes.
- Bounded kill switch that does not let every client enable JWT itself.
- Telemetry showing which clients still require the legacy format.

Flags are not authorization controls replacing client registration. When the flag service fails, policy needs an **approved fallback**, never defaulting to issuing broader tokens.

## 7. Resource Server During Dual-Format Period

An RS can be in one of three states:

1. **JWT-only legacy:** verifies JWTs by issuer, signature, algorithm, audience, expiry, and claims.
2. **Opaque-only migrated:** calls introspection, verifies `active`, audience, scope, expiry, tenant, and sender binding.
3. **Dual-validation bridge:** accepts old JWTs and new opaque tokens for a limited period.

### 7.1. Do not use "try JWT, on error introspect" as default policy

An anti-pattern:

```text
receive Bearer token
  try JWT decode/verify
  if any exception:
      send token to introspection endpoint
```

This creates an **ambiguous fallback**:

- Malformed/invalid-signature JWTs may be forwarded to the AS as opaque tokens, causing request amplification.
- Tokens with wrong issuer/audience may be handled by another validator unintentionally.
- JWT configuration errors (JWKS outage, key rotation) get mistaken for opaque tokens.
- Attackers can probe for parser/fallback differences.
- Metrics and incident diagnosis struggle to separate token format from validation failures.

**Separate authentication strategies by trusted route/resource/client policy.** If an RS must support both, use an explicit resolver/provider and validate each format strictly. Format detection is only a routing hint; **it is not proof of token validity**.

### 7.2. Validation matrix

| Token | JWT-only RS | Opaque-only RS | Dual-validation RS |
|---|---|---|---|
| Valid JWT, right aud | Accept | Reject | Accept via JWT validator |
| JWT invalid signature | Reject | Reject | Reject; no fallback to rescue |
| JWT wrong issuer/aud | Reject | Reject | Reject |
| Opaque active, right aud | Reject | Accept | Accept via introspection |
| Opaque inactive | Reject | Reject | Reject |
| Opaque introspection timeout | N/A | Fail closed | Fail closed for opaque path |
| Expired JWT | Reject | Reject | Reject |
| Opaque active missing scope | Reject/403 per JWT policy | Reject/403 | Reject/403 |
| Unrecognized token format | Reject | Reject | Reject |

**Never accept a token just because another validator threw an exception.** Dual-validation means supporting two explicitly configured validation paths, not "accept if any component throws."

### 7.3. A dual-validation RS needs two trust configurations

JWT validator:

- Trusted issuer(s), public keys/JWKS URI, allowed algorithms.
- Audience/resource allowlist.
- `exp`, `nbf`, `iat`/clock skew per policy.
- Scope/authority mapping.
- Revocation mechanism if required.

Opaque introspector:

- Fixed trusted introspection endpoint.
- RS client authentication credentials.
- Strict `active` parsing.
- Audience/scope/expiry/tenant mapping.
- Timeout/retry/cache/fail-closed behavior.

Both paths need **separate metrics and alerts** to see whether traffic still uses the legacy or new path.

## 8. Spring Security: Organizing Two Validation Paths Under Control

With Spring Security, an application can have multiple `SecurityFilterChain`s with `securityMatcher`/`@Order` to apply security policy per route/resource. Each chain can configure JWT or opaque-token Resource Server accordingly.

### 8.1. Example separating routes by resource

```java
package com.example.api.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class MigrationSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain legacyReports(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/api/legacy-reports/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/legacy-reports/**")
                    .hasAuthority("SCOPE_reports:read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(resource -> resource
                .jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain orders(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/api/orders/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(resource -> resource
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(99)
    SecurityFilterChain denyUnmatched(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().denyAll())
            .build();
    }
}
```

This is an **illustrative example**. JWT decoder and opaque introspector configurations must be supplied via properties/beans appropriate to the environment. If there are browser/session endpoints or actuators, separate chains with appropriate policies are required. **Default deny** ensures routes not matching a chain are not accidentally left open.

### 8.2. If the same endpoint must accept both formats

Do this only when migration requires it. An authentication manager resolver can select a validator based on **trusted request context** (route, issuer registration, client/resource mapping) and then invoke the right provider. Avoid trusting token prefixes or client-set headers.

Pseudo-flow:

```text
request -> trusted resource route
        -> configured allowed token profiles
        -> strict format routing
        -> JWT validator OR opaque introspector
        -> common authorization policy
```

If format shape is used for routing (JWT has dots), still:

- Reject malformed JWTs on the JWT path; never forward to the AS.
- Bound opaque token length/charset per AS contract.
- Prevent attacker-crafted tokens from triggering multiple remote introspection attempts.
- Use rate limits/timeouts and a fixed AS endpoint.
- Test token parser ambiguity and error translation.

### 8.3. Do not use `permitAll()` to resolve rollout issues

When an RS does not yet accept opaque tokens, fix the chain/issuer/introspector policy—never allow anonymous requests to avoid 401 errors. **Migration compatibility must never lower authentication requirements.**

## 9. Token Issuance: Two Representations Need Equivalent Policy but Independent State

When dual-issuing the same authorization context, the AS should compute the **authorization decision once** while creating **separate token representations**.

```text
Input:
  authenticated client
  authorized grant
  subject and tenant context
  requested resource
  approved scopes

Decision:
  validate grant/consent/client policy
  compute effective audience/scope/lifetime

Issue:
  legacy JWT AT (only if allowed)
  opaque AT (only if allowed)

Record:
  format, resource, scope, issuedAt, exp, grant reference, state
```

### 9.1. Do not mechanically copy all JWT claims into the opaque response

The opaque introspection response only needs metadata required by the RS per contract. Do not return all internal claims, refresh metadata, personal data, or policy reasons if the RS does not need them. Data minimization reduces exposure.

### 9.2. The two lifetimes can differ

Example:

| Token | TTL | Reason |
|---|---:|---|
| Legacy JWT | 5 minutes | Reduce lifetime of stateless tokens during migration |
| Opaque AT | 10 minutes | AS has revocation state and controlled cache policy |

Or opaque TTL may be shorter if the business requires it. **Opaque does not have to live longer/shorter than JWT**; choose based on threat model, AS capacity, cache TTL, refresh flow, and UX.

### 9.3. Clock skew and `exp`

A JWT RS checks `exp` per the validator's clock/clock skew. An opaque RS may receive `exp` in the introspection response or rely on the AS `active` decision. If both formats need matching expiry semantics, align:

- NTP clocks between AS/RS.
- Precision/units (epoch seconds vs milliseconds).
- Allowed skew.
- Positive cache TTL never exceeding `exp`.
- Tests at `exp - ε`, `exp`, `exp + ε`.

Do not compare timestamp strings or milliseconds with epoch seconds without normalizing.

## 10. Refresh Tokens in Dual Issuance

**A refresh token is not a third access-token representation** and should not be used to hold a second JWT/opaque token. The RT is used by the AS to issue new ATs per grant/session policy.

### 10.1. Can one RT request multiple formats?

Yes if AS policy allows it, but it requires **explicit client/resource/format authorization**. Example:

```text
RT family R1
  refresh request for orders resource + migrated client policy
  -> opaque AT O2

RT family R1
  refresh request for legacy-reporting resource + legacy policy
  -> JWT AT J2
```

This is an illustrative logical flow; the AS must verify RT/client binding, rotation, reuse detection, scope/resource restrictions, and grant state.

### 10.2. Do not issue two independent RTs just to "accompany two ATs"

Two refresh tokens add lifecycle/revocation/reuse-detection complexity. If a client uses one RT family for a grant, keep RT semantics clear and let the AS decide format per refresh request. Issue multiple RTs only when there is a specific, reviewed multi-client/session design.

### 10.3. Refresh token rotation/reuse detection

During migration:

- Old RTs may be used by old client versions.
- New RTs may mint opaque ATs in the new cohort.
- Reuse detection can revoke the entire token family/grant.
- Two clients mistakenly sharing an RT can trigger false-positive revocations.
- Format rollback must never restore an RT that was already rotated/revoked.

Test concurrent refresh requests, replay/reuse, partial responses, and grant revocation across both token formats.

## 11. Revocation: The Hardest Part When JWT and Opaque Coexist

Opaque ATs can generally be invalidated at the AS and seen by the RS via introspection **after the cache/invalidation window closes**. Offline-validated JWT access tokens can continue being accepted until `exp`, unless the RS uses an additional revocation/denylist/introspection mechanism.

### 11.1. Revocation matrix

| Event | Opaque AT | Offline legacy JWT AT |
|---|---|---|
| AT revoked at AS | Introspection can return `active:false` | Does not automatically alter signature/claims |
| Grant revoked | AS can mark all related opaque ATs inactive | JWT RS needs a mechanism to learn about it |
| Client secret rotated | Does not revoke ATs; affects caller/client auth only | Does not revoke JWTs |
| Signing key retired | Does not affect opaque token lookup | JWT verification may fail if RS stops trusting key |
| `exp` reached | Rejected by AS/RS | Rejected by RS per clock policy |
| AS outage | RS has no fresh verdict on cache miss | Offline JWT may still verify |

### 11.2. Do not create false equivalence around logout

If logout/grant revocation must block immediately:

- Opaque path: verify introspection/cache invalidation SLA.
- JWT path: use a token denylist/revocation event/introspection or very short lifetime per risk.
- If legacy JWT has no revocation mechanism, **explicitly state the remaining validity window until exp**.
- When an incident demands it, force migration cutover/revoke legacy clients earlier.

### 11.3. Synchronizing grant state

The AS must ensure both token representations link to the same grant/session lifecycle if those are the desired semantics. If the opaque token store knows a grant is revoked while the JWT issuer issued stateless tokens with no grant linkage at the RS, **one side can be revoked while the other remains accepted**.

## 12. Caching and Availability During Dual Validation

Dual validation creates two kinds of caches:

| Cache | Key/state | Risk |
|---|---|---|
| JWT JWKS cache | Issuer + key set + `kid` | Key rotation/unknown `kid` refresh storm |
| Opaque introspection cache | Issuer/caller/resource + token fingerprint | Stale `active:true`, negative cache lag |
| Client token cache | Client + resource + scope + format | Sending wrong format/audience or expired token |
| AS issuance policy cache | Client/resource/cohort policy version | Client keeps receiving legacy format after cutoff |

### 12.1. Opaque positive cache

Cache `active:true` only for an appropriate TTL, **never exceeding `exp`** if the AS returns that field. If the AS revokes a token while the cache remains positive, the RS can continue accepting it until cache expiry unless reliable invalidation exists.

### 12.2. JWT JWKS cache

When JWT signing keys rotate, the RS needs to refresh trusted JWKS per policy. Do not fetch arbitrary `jku`/`x5u` from token headers without an allowlist; avoid SSRF and key substitution. Unknown `kid` can cause a refresh storm if an attacker sends floods of forged JWTs.

### 12.3. Do not use cache to hide migration bugs

If an RS accepts legacy JWTs due to stale config after a cohort switched to opaque, cache/JWKS hit dashboards can make migration traffic look normal. Monitor **format acceptance counts** and client cohorts separately; set a cutoff and test old-token rejection.

## 13. Migration Roadmap: Migrate Cohort by Cohort, Never All at Once

A roadmap typically has six phases:

```mermaid
flowchart TD
    A[Inventory and baseline] --> B[AS dual-format capability]
    B --> C[RS opaque path and tests]
    C --> D[Canary cohort]
    D --> E[Progressive rollout]
    E --> F[Legacy issuance freeze]
    F --> G[Legacy token drain]
    G --> H[Disable JWT validation and retire keys]
```

### 13.1. Phase 0 — Inventory and baseline

Collect:

- Client registrations, grant types, and token endpoint consumers.
- JWT issuers, signing keys/JWKS caches, audience/scope mappings.
- Resource Servers, gateways, batch jobs, and third-party integrations.
- Token TTLs, refresh behavior, revocation expectations.
- Traffic by client/resource/issuer and authentication errors.
- Clients parsing JWT claims directly (not just sending bearer).
- Downstream services receiving JWTs via internal headers.

**Do not look only at gateway access logs**; there may be cron jobs, message consumers, or old mobile app versions.

### 13.2. Phase 1 — Prepare the AS

1. Create the opaque issuance path and token store/introspection policy.
2. Define client/resource/cohort policies.
3. Ensure the AS authenticates RS introspection callers separately.
4. Standardize audience, scope, subject, and tenant mappings.
5. Test token state, expiration, revocation, and grant linkage.
6. If custom dual responses are needed, version the contract and client capability.
7. Keep legacy issuance stable until the opaque path is verified.

### 13.3. Phase 2 — Prepare the RS

- Configure fixed introspection endpoint, caller credentials, TLS.
- Enforce audience/scope/tenant/object authorization.
- Configure timeout/retry/cache/fail-closed.
- Instrument introspection latency, active/inactive/errors, and cache metrics.
- Test AS outages, caller HTTP 401/403/429/5xx, malformed responses.
- Never use `permitAll()` or mock principals to skip authentication.

### 13.4. Phase 3 — Canary cohort

Choose **one low-risk client/resource**, with an owner, test plan, and rollback path:

```text
cohort = orders-web-internal
resource = https://api.example.test/orders
issuance_format = opaque
rollout_percent = 1 (illustrative)
legacy_issuance = disabled for this cohort
```

Rollout percentages are illustrative; cohorts can be selected by client ID/registration. **Do not use random request-level percentages** if clients cache ATs: the same client could repeatedly receive different formats and struggle to manage token lifecycles.

### 13.5. Phase 4 — Progressive rollout

Expand by groups:

1. Internal/test clients.
2. Selected production service-to-service clients.
3. Web/mobile cohorts updated with secure storage and token handling.
4. Partner clients with a clear contract/support window.
5. Final clients with legacy dependencies.

After each wave, check error rates, introspection capacity, audience/scope denials, latency, revocation behavior, and token leakage signals.

### 13.6. Phase 5 — Freeze and drain legacy

- Stop issuing JWTs for migrated cohorts.
- Set a final legacy issuance deadline.
- Wait for already-issued legacy JWTs to finish TTL (or revoke via supported mechanism).
- Verify zero valid JWT traffic remains.
- Turn off JWT validation for eligible resources/cohorts.
- Only afterward retire signing key/issuer configs per key lifecycle.

**Do not delete JWKS/verification keys as soon as issuance stops** if valid JWTs are still accepted by RSs or used downstream. Retire based on `exp`, revocation, caches, and rollout realities.

## 14. Cohort Selection and Safe Feature Flags

A client cohort should be identified by **stable server-side identity**, not unauthenticated client hints/headers.

### 14.1. Cohort attributes

| Attribute | Example | Trusted source |
|---|---|---|
| OAuth client registration | `orders-web-v2` | AS client registry |
| Resource/API | Orders API | AS resource policy/RS config |
| Environment | production | Deployment/config policy |
| Client capability | opaque-introspection-v1 | Registration/contract |
| Migration wave | wave-3 | Approved rollout config |
| Allowed format | opaque | AS policy |
| Cutoff time | fixed UTC timestamp | Change record |

### 14.2. Do not segment cohorts by easily spoofed info

Avoid using:

- `User-Agent` as client identity.
- Self-declared `X-Client-Version` as entitlement to receive legacy tokens.
- `X-Tenant-ID` to pick AS/token format.
- IP address alone as client identity.
- Arbitrary query parameter `?use_opaque=true`.

Such information can aid telemetry after normalization, but **never replaces client authentication/registration**.

### 14.3. Flag evaluation must be deterministic

For the same client/resource/policy version, token requests in a cohort should produce consistent results. If rolling out by percentage, use stable bucketing based on authenticated registration identity, not random per request. Record policy version/decision reason in audit logs (never log tokens).

### 14.4. Kill switch must not re-enable legacy for everyone

During an opaque AS outage, do not automatically switch all clients back to JWT issuance unless:

- The legacy JWT path remains protected and supported.
- The cohort is allowlisted.
- Scope/audience/expiry/revocation requirements are still satisfied.
- The security owner approves the risk, with an expiry on the rollback flag.

**Do not turn an availability incident into a permanent downgrade.**

## 15. Client Migration: Token Cache Must Be Keyed by Resource and Format

A client may receive both AT types during dual issuance. The cache should not store just a single `accessToken` field app-wide when multiple resources exist.

### 15.1. Token cache model

```text
TokenCacheKey:
  issuer
  client registration
  resource/audience
  normalized scope set
  token profile (legacy-jwt | opaque)

TokenCacheEntry:
  access token (secret)
  token type
  expires-at
  granted scopes
  resource
  issuance policy version
  sender-binding key reference (if any)
```

Do not store raw ATs in logs, analytics, or crash reports. Mobile/web clients must use platform-appropriate secure storage; browser applications must consider XSS threat models and cannot hold confidential client secrets.

### 15.2. Clients must send the right token to the right API

Example:

```text
GET /api/orders
Authorization: Bearer <OPAQUE_AT_FOR_ORDERS>

GET /api/legacy-reports
Authorization: Bearer <JWT_AT_FOR_REPORTS>
```

Never send both tokens in two Authorization headers, nor send a second token via a custom header as a "fallback." Never forward an AT to a downstream service if audience does not permit it.

### 15.3. Refresh and token replacement

- When an opaque AT expires, the client calls the refresh flow per policy and stores the new token atomically.
- If the refresh response returns only an opaque token, discard the legacy AT per lifecycle/TTL policy.
- If a custom dual-token response is used, the client must track two separate expirations without overwriting the wrong cache entry.
- When refresh fails, do not keep sending the old token indefinitely.
- When RT rotation occurs, serialize concurrent refresh calls to avoid reuse detection.

### 15.4. Client rollback

Rolling back a client binary does not necessarily roll back AS policy. If an old client version does not understand opaque tokens, the AS needs a time-bound cohort compatibility policy, or to preserve a compatible API client contract. **Never issue legacy JWTs to any request just because a client reports a parse error.**

## 16. RS Migration: Common Authorization Policy After Two Authentication Paths

During dual validation, each validator builds Authentication in its own way:

- JWT path typically maps claims from the verified JWT.
- Opaque path maps attributes from the introspection principal.

If business policy relies on `SCOPE_orders:read`, `tenant_id`, `sub`, or roles, **standardize the mapping** so authorization does not inadvertently change when switching formats.

### 16.1. Authority mapping parity

| Input | JWT path | Opaque path | Common authority |
|---|---|---|---|
| Scope `orders:read` | JWT scope claim | Introspection `scope` | `SCOPE_orders:read` |
| Scope `orders:write` | JWT scope claim | Introspection `scope` | `SCOPE_orders:write` |
| Client ID | Verified claim | AS metadata | Trusted client attribute |
| Tenant | Verified claim/policy | AS metadata | Server-validated tenant context |
| Subject | Verified `sub` | Introspection principal name/attribute | Stable principal namespace |

Do not map `ROLE_ADMIN` from unvalidated client-controlled custom claims. Scope strings must be normalized/parsed strictly per the AS contract.

### 16.2. Attribute name/type parity

A JWT may have:

```json
{
  "sub": "customer-123",
  "tenant_id": "tenant-blue",
  "scope": "orders:read"
}
```

An opaque introspection response may return:

```json
{
  "active": true,
  "sub": "customer-123",
  "tenant_id": "tenant-blue",
  "scope": "orders:read",
  "aud": ["https://api.example.test/orders"]
}
```

The RS must verify **data types**: `aud` may be a string or array depending on AS contract/profile; `scope` may be a string; `exp` epoch seconds. Do not apply generic `toString()` to every claim and grant permissions when types are wrong.

### 16.3. Tenant and object-level authorization must not be dropped

Two tokens having the same `tenant_id` does not mean the user is authorized for every object in that tenant. After authentication, the RS must still enforce owner/ACL/relationship checks. Migration tests must check object-level policies on both JWT and opaque paths.

## 17. Security Controls: Preventing Downgrade and Token Confusion

Dual issuance increases the number of token formats and paths. Guard against:

1. **Downgrade:** client forces the AS to issue a legacy JWT even though registration moved to opaque.
2. **Confused audience:** Payments JWT/opaque token used at Orders.
3. **Cross-format fallback:** invalid-signature JWT sent to introspection to try its luck.
4. **Token substitution:** extension response altered by client/proxy or token fields mapped wrongly.
5. **Replay:** both tokens are stealable bearer credentials.
6. **Scope drift:** one format gets broader permissions than the other outside policy.
7. **Issuer confusion:** matching `sub` across different issuers/namespaces.
8. **Revocation gap:** opaque revoked while offline JWT stays accepted.
9. **Cache confusion:** cache key missing issuer/resource/format context.
10. **Telemetry leak:** raw tokens in format migration logs.

### 17.1. AS must enforce format entitlement

A client must not receive `legacy` if policy has frozen legacy issuance. A custom request field `token_format=jwt` may be ignored or rejected per contract, but **must never override the allowlist**.

### 17.2. RS does not infer privileges from token format

JWT is not implicitly "more trusted" than opaque; opaque is not implicitly "safer" than JWT. Both need proper issuer, audience, expiry, scope, and policy validation. **Token format only determines how to verify**, not what permissions are granted.

### 17.3. Both tokens must be treated as secrets

- Redact both JWTs and opaque tokens from logs/traces.
- Never put raw JWT claims or opaque token fingerprints into metric labels.
- Maintain TLS and secure storage.
- Sender-constrained tokens require proof validation on every request.
- Minimize copying tokens across services/queues.

## 18. Dual Issuance and Downstream Propagation

An API gateway/RS may receive a token from a client and call a downstream service. When switching formats:

```text
Client -> Orders API -> Inventory API
```

**Do not forward the raw AT to Inventory** if the token lacks an appropriate audience. Options include:

- Using token exchange (if supported by AS and permitted by policy).
- Requesting a separate AT for the Inventory resource.
- Using service identity/client credentials for workload-to-workload calls per the designed model.

### 18.1. Do not turn an opaque token into a homemade internal JWT

An RS should not decode/derive claims from an opaque token and sign an "internal" JWT with a shared key lacking a trust model. If an internal token is needed, define a separate issuer, audience, signing keys, lifetime, revocation, and authorization policy.

### 18.2. Gateway dual validation

If a gateway validates legacy JWTs and new opaque tokens, it needs:

- Fixed AS introspection endpoint/caller credentials.
- JWT issuer/JWKS trust config.
- Per-route audience/scope.
- Header sanitation: strip client-supplied identity headers before setting trusted metadata.
- Never let a legacy route become a bypass to an opaque-only backend.
- Log format outcomes using enums containing no tokens.

### 18.3. Gateway does not replace RS authorization

The backend must still protect direct/internal access or enforce gateway trust using mTLS/workload identity and authorization policies. Never trust an `X-Authenticated-User` header if any client can send it directly.

## 19. Telemetry: Measuring Issuance, Acceptance, and Migration Progress Separately

During dual issuance, a generic access-token-issued metric does not show which format traffic is using. Separate at least three groups:

1. **AS issuance:** count of JWT/opaque tokens issued by policy/cohort/resource.
2. **RS acceptance:** count of requests authenticated via JWT path or opaque path.
3. **Migration completion:** count of client registrations/cohorts that no longer need the legacy format.

### 19.1. Suggested metrics

| Metric | Type | Event boundary |
|---|---|---|
| oauth_access_tokens_issued_total | Counter | AS completes issuing AT |
| oauth_token_issuance_failures_total | Counter | AS issuance operation fails by error class |
| oauth_rs_authentication_total | Counter | RS completes authentication by format/result |
| oauth_jwt_validation_errors_total | Counter | JWT validator rejects by bounded reason |
| oauth_opaque_introspection_verdicts_total | Counter | RS receives HTTP 200 with valid boolean active |
| oauth_opaque_introspection_errors_total | Counter | AS caller/transport/protocol errors |
| oauth_legacy_token_acceptance_total | Counter | RS accepts legacy JWT |
| oauth_legacy_token_rejection_total | Counter | RS rejects legacy JWT |
| oauth_migration_policy_decisions_total | Counter | AS chooses format/cohort decision |
| oauth_token_validation_duration_seconds | Histogram | Duration by validation path |

Metric names are **suggestions**, not built into Spring Security. Place one instrumentation point per event to avoid double counting.

### 19.2. Low-cardinality labels

Example:

```text
oauth_access_tokens_issued_total{
  resource_server="orders-api",
  token_format="opaque",
  cohort="opaque-wave-3",
  environment="prod"
}
```

Never attach raw tokens, sub, email, arbitrary tenant IDs, session IDs, JWT jti, token hashes, or refresh tokens to labels. client_alias should only be used if the list is allowlisted with a clear cardinality budget.

### 19.3. Do not infer migration completion from issuance counts

The AS stopping JWT issuance today does not mean all JWTs have disappeared. Clients may hold tokens until expiration; RS caches, batch jobs, and downstream queues may still use old tokens. Mark a cohort complete only when:

- Legacy issuance is frozen.
- Legacy token TTL/drain window has elapsed or tokens are revoked per policy.
- RS no longer accepts the legacy format for that cohort.
- Client/resource owners confirm no dependencies remain.
- Metrics/logs/audits show zero legacy traffic over a sufficiently long window.

### 19.4. Dashboards must separate three tracks

```text
AS:
  issued{format="jwt"}
  issued{format="opaque"}
  issuance_failures

RS:
  accepted{format="jwt"}
  accepted{format="opaque"}
  rejected{format="jwt"}
  rejected{format="opaque"}

Migration:
  active legacy cohorts
  frozen legacy cohorts
  completed cohorts
```

If opaque issuance rises without opaque acceptance rising, check client storage, route mapping, AS response contract, and RS introspection errors. If JWT acceptance persists after cutoff, investigate token drain/cache/downstream propagation before retiring keys.

### 19.5. PromQL: RS acceptance rate by format

```promql
sum by (resource_server, token_format) (
  rate(oauth_rs_authentication_total{result="accepted"}[5m])
)
```

This is **accepted authentications per second**, not unique tokens or migrated clients. If each API request authenticates once, it approximates request traffic; if caching/single-flight/middleware alters the boundary, adjust the metric contract.

### 19.6. Alerting on legacy usage after cutoff

```promql
sum by (resource_server, cohort) (
  rate(oauth_legacy_token_acceptance_total[10m])
) > 0
```

This alert is meaningful only once the cohort has officially frozen/cut off and the cohort label comes from trusted policy. During normal drain, legacy acceptance can remain valid until TTL ends. Do not alert system-wide merely because JWT traffic exists.

## 20. Migration SLO and Go/No-Go Criteria

Do not use a single "opaque token issuance percentage" as the sole criterion. Go/no-go must include:

| Dimension | Go condition |
|---|---|
| **Security parity** | Scope/audience/tenant/object tests pass on both paths |
| **Authentication correctness** | Inactive/invalid tokens reject, AS outage fails closed |
| **Availability** | Introspection latency/error rate within budget |
| **Revocation** | Opaque revoke-to-denial meets SLO; legacy JWT gap accepted/documented |
| **Client compatibility** | Client cache/refresh/response parsing tested |
| **Observability** | Format counters and error classes have trustworthy data |
| **Operations** | On-call/runbooks/secret rotation/AS capacity ready |
| **Rollback** | Return path exists without violating security policy |

### 20.1. Illustrative canary criteria

```text
Canary duration: 30 minutes (illustrative)
Minimum sample: 1,000 authenticated requests
Opaque introspection availability: >= 99.9%
P99 introspection latency: within agreed service budget
Unexpected 401/403 increase: below approved threshold
No cross-audience acceptance
No fail-open during AS fault injection
No raw token in telemetry
```

Numbers are illustrative and must be tuned to real baselines and SLOs. **A low-traffic canary does not sufficiently prove availability**; synthetic probes and fault tests supply complementary evidence.

### 20.2. No-go conditions

Do not expand the cohort when:

- RS does not yet enforce audience/scope properly with opaque introspection.
- AS returns active:true while token metadata mapping is unclear.
- Introspection secret rotation has not been verified.
- Cache positive TTL exceeds token expiration.
- JWT and opaque tokens yield unintended permission differences.
- Clients can freely downgrade to JWT.
- An RS route cannot determine which validator is running.
- There is no rollback/revoke plan for custom dual-response partial failures.

## 21. Testing Dual Issuance from AS to Client

Testing goes beyond checking that the token response JSON has two fields. You must prove **authorization context, lifecycle, and RS behavior** are right.

### 21.1. AS issuance tests

| Case | Input/policy | Expected |
|---|---|---|
| Legacy cohort | JWT allowed, opaque disabled | Only JWT issued |
| Migrated cohort | Opaque allowed, JWT disabled | Only opaque issued |
| Dual-response cohort | Both allowed, custom contract | Both created per dedicated schema |
| Unentitled client | Requests legacy JWT | Reject/ignore per contract; no bypass |
| Unauthorized resource | Client requests another resource | Do not issue token for that resource |
| Scope beyond grant | Requests orders:admin | Do not escalate permissions |
| Partial issuance failure | JWT succeeds, opaque fails | Revoke/compensate or clear partial contract |
| Idempotent retry | Replay same issuance operation | Do not create orphan/duplicate credentials outside policy |
| Grant revoked | Request issue/refresh | Reject |
| RT reuse | Reuse detected | Revoke family per policy |

### 21.2. Token response compatibility tests

- Legacy client receives standard response without custom fields breaking its parser.
- Generic OAuth client ignores extension fields per contract.
- Migrated client parses the right opaque token field.
- Custom client parses both tokens, expirations, resources, and separate scopes.
- Refresh token is never mistaken for a second access token.
- Response includes Cache-Control: no-store per token endpoint contract.
- Responses/logging/proxies do not store raw tokens.
- Partial responses do not trick clients into treating unissued tokens as usable.

### 21.3. RS validation tests

- Valid JWT enters only the configured JWT validator.
- Invalid JWT signature/issuer/audience is rejected without introspection fallback.
- Opaque token calls the right AS introspection endpoint.
- active:false is rejected.
- AS HTTP 401/403/429/5xx/timeout creates no principal.
- Opaque active:true with wrong audience is rejected.
- Opaque active:true missing scope returns 403.
- Wrong tenant/object ownership is rejected.
- Payments token is rejected at Orders.
- Unknown token format is rejected.
- Dual-validation path has default deny for unmatched routes.

### 21.4. Revocation and expiry tests

- Revoking grant affects opaque and JWT per documented semantics.
- Offline JWT acceptance window does not exceed published lifetime/revocation contract.
- Opaque positive cache does not exceed expiration.
- Revocation invalidation/cache TTL meets SLA.
- Refresh token rotation does not reissue legacy JWTs after cutoff.
- Expired old JWTs are rejected.
- Still-live old JWTs after issuance freeze are handled per drain policy.

## 22. Integration Testing with Spring Security and AS Stub

A realistic RS test must send a **real Bearer header through the filter chain** so introspection HTTP happens. MockMvc.with(opaqueToken()) injects a fake Authentication and does not prove AS dual issuance/validation.

### 22.1. Pseudocode integration fixtures

```text
AS stub:
  POST /oauth2/introspect
  RS caller credential = test-only orders-rs
  AT_OPAQUE_ACTIVE -> 200 {"active":true, "aud": ".../orders",
                           "scope":"orders:read"}
  AT_OPAQUE_INACTIVE -> 200 {"active":false}
  AT_JWT_STRING -> 200 {"active":false}

JWT test issuer:
  JWT_VALID_ORDERS -> signature valid, aud Orders, scope read
  JWT_INVALID_SIGNATURE -> reject
  JWT_WRONG_AUDIENCE -> reject
```

Names above are **test aliases**, not raw production tokens. JWT fixtures can be generated with a dedicated test signing key; never commit production private keys.

### 22.2. Testing no cross-fallback

```text
Given:
  request to JWT-only route
  Authorization = Bearer malformed.jwt.value

When:
  JWT decoder rejects signature/format

Then:
  request denied
  AS introspection stub receives no request
```

Reverse case:

```text
Given:
  request to opaque-only route
  Authorization = Bearer AT_OPAQUE_INACTIVE

Then:
  AS introspection is called once
  response active=false
  no authenticated principal
  controller is not invoked
```

### 22.3. Testing filter-chain selection

| Request | Route | Token | Expected chain |
|---|---|---|---|
| GET | /api/legacy-reports/1 | Valid JWT | JWT chain |
| GET | /api/orders/1 | Active opaque | Opaque chain |
| GET | /api/orders/1 | Valid JWT | Reject |
| GET | /api/legacy-reports/1 | Active opaque | Reject |
| GET | /api/unmapped/1 | Any token | Deny fallback |

If two chains overlap matchers, ordering can send requests into an unintended chain. Tests must assert that the **right introspector/decoder was called**, not just HTTP status.

### 22.4. CSRF and stateless Bearer APIs

POST/PUT/DELETE can return 403 due to CSRF before scope checks if the app uses cookies/sessions. For stateless Bearer-only APIs, configure CSRF per threat model and test separately; do not confuse a CSRF failure with a token format migration failure. Never disable CSRF app-wide just to make migration tests pass.

## 23. Load, Performance, and Capacity Planning

JWT validation typically uses mostly CPU/signature caching and JWKS. Opaque validation adds network dependency, AS capacity, and token store lookups. A dual period can **increase total cost** if both tokens are issued and clients keep hitting two resource/token paths.

### 23.1. Estimating introspection QPS

Example:

```text
Private API requests:             20,000 req/s
Requests requiring authentication: 100%
Positive cache hit ratio:            90%
Negative cache hit ratio:             2%
Single-flight savings:                3%

Fresh introspection calls are approximately
  20,000 × (1 - 0.90 - 0.02 - 0.03)
  = 1,000 calls/s
```

This is a simple illustrative calculation. In practice, cache hit ratios and single-flight overlaps may not add linearly; load test against real request distributions, token cardinality, and bursts.

### 23.2. AS capacity

Evaluate:

- HTTP connection pool/concurrency limits.
- DB/Redis token lookup QPS and indexes.
- HMAC/KMS operation rate if the token store uses a key service.
- AS replication/consistency and failover.
- Retry budgets/backoff/circuit breakers.
- Rate limits per trusted RS caller.
- Introspection p95/p99 and timeout budgets.
- Cache memory/cardinality and eviction.

### 23.3. Do not cache active too long to reduce QPS

Extending positive cache reduces AS load but widens the revocation window. Choose TTL by **revocation SLO and expiration**, not QPS targets alone. If the AS lacks capacity, scale/index/tune connection pools/async architecture or cut unnecessary API authentication calls by design; never trade away revocation without risk approval.

### 23.4. Comparing the dual period with steady state

During the dual period:

- AS may both sign JWTs and store opaque tokens.
- Clients may hold two token caches.
- RS has two validation stacks.
- Metrics/logging must separate formats.
- Support teams must handle two error patterns.

Do not let temporary migration architecture become a permanent state without an owner and budget.

## 24. Cutover Checklist: Disabling Legacy Issuance and Validation

Before turning off JWT:

1. All in-scope clients are migrated/retired.
2. Legacy issuance is frozen at the AS.
3. The longest lifetime of the last legacy JWT has passed, or a verified revocation plan was executed.
4. No batch/queue/downstream dependencies still use old JWTs.
5. RS no longer accepts JWTs on migrated routes.
6. JWKS cache/unknown-kid behavior is handled.
7. Client refresh flows request only the new format.
8. Metrics show zero legacy acceptance over a sufficient window.
9. Incident/support owners confirm no remaining partner/client dependencies.
10. AS/RS configs, runbooks, and docs are updated.

### 24.1. Signing key retirement

Do not remove public verification keys from JWKS immediately after stopping JWT issuance if valid tokens remain. Determine:

- Timestamp of the last legacy JWT issued.
- Max JWT TTL + clock skew.
- Cache TTL/refresh behavior across all RSs.
- Revocation/denylist semantics.
- Downstream/partner token retention.

Then retire the private signing key and public JWK per key management policy. Keep audit metadata; do not keep private keys active solely for convenient rollback.

### 24.2. Disabling the legacy validator

After cutoff:

- Legacy JWTs arriving at an opaque-only endpoint must be rejected.
- RS must not fall back to JWT if introspection fails.
- Gateway must not rewrite token formats automatically.
- Legacy acceptance alerts must show no valid traffic.
- Fallback config chains remain default deny.

### 24.3. Controlled removal of old code

After migration completes, remove:

- Legacy issuer/decoder if no consumers remain.
- Expired feature flags.
- Custom dual-response extensions if no clients remain.
- Unnecessary legacy metric labels/series after retention windows.
- Unused JWKS endpoints/keys per lifecycle.
- Compatibility adapters and fallback paths.

Retain **audit trails, migration decision records, and runbooks** per retention policy; do not delete evidence needed for compliance/security.

## 25. Rollback: Bounded Return to the Old Format with Expiry

Rollback in a dual-issuance migration **does not mean letting every client get JWTs again**. A rollback plan must specify:

- Specific affected cohort/resource.
- Rollback reason and evidence.
- Whether the legacy JWT path is still protected by AS/RS.
- Whether JWT signing keys and issuer trust remain active/valid.
- Whether token lifetime/revocation risk is accepted.
- Who approves and when the rollback flag automatically expires.
- Conditions for returning to the opaque path.

### 25.1. Rollback matrix

| Incident | Potentially appropriate action | What NOT to do |
|---|---|---|
| High opaque introspection latency | Pause rollout, scale AS, tune timeout/cache per SLO | Fail-open or cache active indefinitely |
| RS scope mapping bug | Pause cohort, fix mapper, retest | Relax all scopes to avoid 403 |
| Client fails to parse custom response | Move cohort to compatible response contract if safe | Issue two tokens to every client |
| AS opaque token store outage | Fail closed, restore AS dependency | Treat all opaque tokens as active |
| JWT signing key compromise | Revoke/retire key and affected tokens per incident | Re-enable legacy JWT using compromised key |
| Opaque client secret rotation failure | Fix caller credential per runbook | Allow anonymous access or skip introspection |
| Wrong audience accepted | Stop traffic/cutoff, fix validation | Widen audience to "fix" it |

### 25.2. Rollback flags with TTL

A migration rollback flag should include:

```yaml
client_cohort: orders-web-internal
resource: https://api.example.test/orders
allowed_format: jwt
reason: opaque_introspection_dependency_incident
approved_by: security-change-owner
created_at: 2030-02-01T10:00:00Z
expires_at: 2030-02-01T12:00:00Z
```

This is an illustrative record. Never store bearer tokens or client secrets in flags. Flags must be checked server-side by the AS; upon expiry, policy automatically reverts to the defined default.

### 25.3. Rollback must not restore narrowed permissions

If the new opaque token was issued with narrower scopes per policy, do not issue an old JWT with broader scopes just to make the client work again without an authorization review. **Format rollback is not scope escalation.**

### 25.4. Rollback after legacy has been retired

If JWT signing keys or client cohorts were formally retired, rolling back may require a fresh migration: key registration, RS trust update, client release, and audit. Never reactivate a compromised private key or a decommissioned token issuer.

## 26. Runbook: Opaque Issuance or Introspection Failure During Rollout

### 26.1. Isolate whether the bug is in AS issuance or RS validation

| Symptom | Layer to inspect |
|---|---|
| Token endpoint not issuing opaque AT | AS issuance policy/token store |
| Token response missing extension field | Response contract/client version |
| Client gets opaque AT but API returns 401 | RS introspection/caller auth/token active |
| AS HTTP 401 at introspection | RS caller credentials/client registration |
| AS HTTP 200 active:false | AT inactive/unknown/not visible per AS policy |
| AS HTTP 200 active:true but RS 403 | Audience/scope/tenant/local policy |
| JWT still accepted after cutoff | RS route/config/cache/downstream |
| Client sends JWT to opaque-only route | Client token cache/resource mapping |

### 26.2. Investigation steps

1. Identify cohort, resource, AS/RS region, and start time.
2. Check token format via **trusted AS/RS metrics**, never log tokens.
3. Check AS issuance policy version and client registration capabilities.
4. Check which RS filter chain/decoder/introspector is actually invoked.
5. Separate AS HTTP statuses from active:false.
6. Check audience/scope mapping and token expiry.
7. Check introspection cache/TTL/invalidation.
8. Check which resource/format the client token cache is selecting.
9. Check whether deploys/secret rotations/JWKS updates coincided.
10. Reproduce with synthetic tokens/AS stubs; never use production user tokens as fixtures.

### 26.3. Decisions

- **Pause** if root cause is unclear or signs of cross-audience/fail-open appear.
- **Roll back narrow cohort** if the legacy path remains safe and approved.
- **Emergency cutoff** if legacy keys/tokens are compromised or token confusion is exploited.
- **Never** turn on legacy issuance system-wide just because one RS fails.

### 26.4. Post-remediation

Rerun the positive/negative matrix, check metrics and synthetic revocations, and confirm no token path bypasses remain. Record the rolled-back cohort/policy version and ending deadline.

## 27. Runbook: Legacy JWT Acceptance Persists After Cutoff

This signals an incomplete migration or a route/validator outside inventory.

### 27.1. Possible sources

- An RS pod has not received the new config.
- A SecurityFilterChain matcher is wrong or chain order is incorrect.
- Gateway/edge route points to the wrong service.
- A downstream service verifies JWTs independently.
- Clients or batch jobs hold old tokens in caches/queues.
- JWT validation cache/JWKS config is still enabled.
- Another issuer alias/legacy registration was not frozen.
- Tokens minted by a different AS using the same format.

### 27.2. How to check

1. Compare acceptance metrics by resource server/region/cohort.
2. Verify token issuer aliases and deployment versions from trusted telemetry.
3. Inspect filter chain selection and fallback chains.
4. Audit service-to-service traffic and asynchronous consumers.
5. Check AS issuance logs after cutoff without recording tokens.
6. Use expired/retired-issuer test JWTs to verify rejection.
7. Confirm every replica loaded the new policy.

### 27.3. Do not retire signing keys early to force the system

If valid JWT traffic with remaining TTL exists, deleting keys immediately can cause downtime and mask an inventory gap. Identify owners/consumers first, then drain/revoke per policy. If compromised, execute emergency key revocation per incident severity.

## 28. Threat Model for the Dual-Issuance Phase

Migration opens additional attack surfaces:

| Threat | Impact | Control |
|---|---|---|
| Downgrade request | Forces issuing legacy JWT | AS entitlement/allowlist |
| Token confusion | Sends wrong format/resource | Route policy and strict validators |
| JWT signature bypass | Accepts unverified JWT | Strict signature/issuer/algorithm |
| Introspection abuse | Uses RS caller to enumerate | Caller authorization, rate limits, response privacy |
| Replay of either token | Credential theft | Short TTL, secure storage, PoP binding if applicable |
| Revocation gap | Legacy JWT stays valid | Short lifetime/denylist/introspection |
| Audience confusion | Cross-API access | Audience allowlist for both formats |
| Scope drift | One format has broader permissions | Policy parity tests |
| Refresh race/reuse | Unintended family revocation | Serialize refreshes and rotation handling |
| Custom response tampering | Client uses wrong token field | TLS, schema version, token/resource binding |
| Cache key collision | Reuses verdict across contexts | Key by issuer/caller/resource/policy |
| Issuer confusion | Merges distinct principals | Issuer namespace and trusted mapping |
| Logging leakage | Bearer credentials exposed | Redaction on headers/bodies/traces |
| AS outage | Cannot verify new opaque tokens | Fail closed, HA, bounded cache |
| Legacy key compromise | Forged JWTs signed | Key revocation, affected token response |

### 28.1. Token response data is confidential

If a custom response returns two ATs, the response body contains **two bearer secrets**. Audit:

- API gateway body logging.
- HTTP client debug logs.
- Mobile crash reports.
- Browser network HAR exports.
- Reverse proxy caching.
- Support tickets/screenshots.
- Analytics instrumentation.

Do not assume Cache-Control: no-store automatically protects all downstream logs or client storage.

### 28.2. DPoP/mTLS must retain sender binding

If one format has sender-constrained tokens while the other is plain bearer, migration must not accidentally downgrade sender protection. If the AS binds only one token in a custom dual response, state clearly which token is bound and how the RS verifies it. Tokens bound to an old key/certificate are not valid with a new key.

## 29. Privacy and Telemetry During Migration

JWTs have claims visible after base64url decoding; opaque tokens do not. Yet **both are sensitive**:

- JWT claims can expose subject, tenant, email, roles, or internal identifiers.
- Opaque tokens are replayable bearer credentials.
- Introspection responses carry identifying and authorization metadata.
- Custom dual responses multiply credentials in logs/caches.

### 29.1. Allowed log fields

Example event:

```json
{
  "event": "oauth_token_validation",
  "request_id": "req-test-44",
  "resource_server": "orders-api",
  "token_format": "opaque",
  "issuer_alias": "primary-as",
  "cohort": "opaque-wave-3",
  "outcome": "accepted",
  "reason_code": "none"
}
```

Never log raw ATs, RTs, Authorization headers, full JWT payloads, private keys, client secrets, full introspection responses, or arbitrary user/tenant IDs.

### 29.2. Do not use token format to hide sensitive info

Opaque tokens hide claims from clients, yet AS/RS still process subject/tenant metadata. Apply data minimization, RBAC, retention, and audits just as with JWT claims. Do not expose internal migration cohort/policy details to public clients unnecessarily.

### 29.3. Bounded metric labels

Use enums format jwt|opaque, result accepted|rejected|error, resource server alias, and cohort allowlist. Never put token fingerprints, subjects, emails, arbitrary tenant IDs, or request IDs into Prometheus labels.

## 30. Common Misconceptions About Dual Issuance

**"A standard OAuth 2.0 token response has two access_token fields."** False. Standard responses have one access_token; two tokens require custom extensions or separate request/resource flows.

**"Dual issuance and dual validation are the same."** False. The AS issuing both does not mean every RS must accept both.

**"You can put the JWT in the refresh_token field for compatibility."** False. Refresh tokens have distinct semantics.

**"Old clients will automatically understand a custom legacy_access_token field."** False. Generic clients normally ignore unrecognized extensions.

**"Two tokens from the same grant definitely share scope/audience/exp."** False. Each representation must be computed and verified separately.

**"Same sub means same user."** Not if issuers/namespaces differ.

**"An active opaque token means the API is allowed."** False. The RS still checks audience/scope/tenant/object policies.

**"Valid JWT signature means the token has not been revoked."** False. An offline RS may not know the grant was revoked.

**"When the JWT validator fails, just try introspection."** Dangerous. Can mask signature/issuer errors or cause remote request amplification.

**"When introspection fails, just try JWT."** Dangerous. This is an unpolicied downgrade/fallback.

**"One opaque token can be sent to every RS because the same AS issued it."** False. Audience/resource and caller policies still restrict it.

**"Dual issuance makes revocation easy for both tokens."** False. Offline JWTs may remain accepted until exp.

**"Turning off JWT issuance means you can delete the signing key immediately."** False. All still-valid JWTs must drain/expire/be revoked first.

**"Opaque is always safer than JWT."** False. Security depends on validation, storage, scope, audience, revocation, key handling, and threat model.

**"Dual issuance does not expand attack surface because it just adds one response field."** False. It adds a bearer credential and lifecycle/telemetry paths.

**"If the AS returns both tokens, the client can choose whichever is convenient."** False. Resource/format binding must be enforced.

**"Rollback always re-enables JWT for all clients."** False. Only allowlisted cohorts, with an expiry and risk approval.

**"AS HTTP 401 means the user's access token expired."** Not by default; it may be RS caller credentials.

**"Once a custom response has token_type Bearer once, it describes both tokens."** Not if token profiles/metadata differ; contracts must describe each separately.

**"Opaque tokens don't need redaction because they can't be decoded."** False. They are still bearer secrets.

## 31. Production Checklist for Dual Issuance

1. Clearly define the migration goal and why dual issuance is needed.
2. Distinguish dual issuance, dual validation, and dual consumption.
3. Prefer issuance by client cohort or resource-specific requests.
4. If returning two ATs in one response, define a versioned custom schema and clear client contract.
5. Never use the refresh_token field as a second access token.
6. Verify how old clients handle response extensions per RFC/client library behavior.
7. Give each token its own resource/audience/scope/expiry.
8. AS selects format via trusted server-side policy.
9. Never let clients/headers override legacy entitlement.
10. Give each token representation its own record/identifier.
11. Document grant revocation semantics for both JWT and opaque.
12. Know the offline JWT revocation gap and maximum lifetime.
13. Token responses must not be cached by proxies/intermediary clients.
14. Token issuance partial failures have compensation/idempotency.
15. Refresh token rotation/reuse detection is tested.
16. Client token cache keys by issuer/client/resource/scope/format.
17. Clients store bearer credentials securely and never log them.
18. RS routes have explicit validators.
19. JWT validator enforces issuer/signature/algorithm/audience/expiry.
20. Opaque introspector enforces AS caller auth, active, audience/scope/expiry.
21. No fallback to JWT when opaque introspection fails or vice versa.
22. Default deny for routes matching no filter chain.
23. Scope/authority mapping parity is tested.
24. Subject mapping namespaces by issuer when needed.
25. Tenant/object-level authorization remains intact.
26. DPoP/mTLS sender binding is not downgraded.
27. Opaque cache positive TTL never exceeds expiration.
28. JWKS cache/key rotation is managed independently.
29. Introspection timeouts/retries/rate limits have budgets.
30. AS capacity is load-tested before expanding cohorts.
31. Metrics separate issuance, JWT acceptance, opaque verdicts, and local denials.
32. Labels are bounded, no raw tokens/PII.
33. AS HTTP 401/403/429/5xx are separated from active:false.
34. Canary cohort has an owner, sample size, and duration.
35. Feature flags are deterministic and have expiry.
36. Rollback applies only to approved cohorts.
37. Never re-enable compromised legacy JWT keys.
38. Synthetic expiry/revocation probes exist.
39. Legacy issuance cutoff has a deadline.
40. Legacy token drain accounts for max TTL, clock skew, and caches.
41. Never retire signing keys before old tokens expire/revoke.
42. RS no longer accepts legacy after cutoff.
43. Gateways/downstream services are inventoried.
44. AS/RS multi-region policy and issuer mappings are consistent.
45. Client support/partner communications are complete.
46. Runbooks exist for AS outage, response mismatch, cross-format confusion.
47. Tests verify malformed JWTs are not sent to introspection.
48. Tests verify opaque tokens do not enter JWT-only routes.
49. Tests verify tokens from other resources are rejected.
50. Tests verify active:false creates no principal or protected side effects.
51. Tests verify wrong audience/scope/tenant on both paths.
52. Tests verify custom response partial failure.
53. Tests verify cache/retry/single-flight accounting.
54. Tests verify telemetry leaks no raw JWT/opaque tokens.
55. Dashboards show legacy issuance/acceptance and opaque acceptance.
56. Alerts detect legacy usage after cutoff.
57. AS/RS security configurations are versioned/audited.
58. Feature flags and compatibility adapters have owners/retirement dates.
59. Rollback does not restore revoked grants/RTs or compromised keys.
60. Migration completion is confirmed by metrics, owners, and tests—not issuance counts alone.

## 32. Conclusion

**Dual issuance** is a migration strategy enabling an AS to support both legacy JWT access tokens and new opaque access tokens for a bounded period. It lets clients/RSs transition incrementally, while introducing extra bearer credentials, token lifecycles, validation paths, cache behaviors, and differing revocation semantics. A standard OAuth 2.0 token response has only one access_token field; returning both in one response is a **custom extension** that must be versioned, understood by clients, and backward-compatibility tested. In many systems, issuing tokens by client cohort or per resource/audience in separate requests is simpler and safer.

Good design starts with **AS-side policy**, separate grant/token records, clear audience/scope/lifetime, and RS validation by trusted route/resource. Never try the other validator when one token validation fails; never let legacy JWTs bypass cutoff; never let opaque tokens enter wrong-audience APIs; never skip introspection during AS outages. Understand that opaque revocation via introspection and offline JWT validation have **different revocation latencies**, so logout/grant revocation cannot be described identically without extra mechanisms.

Migration is complete only when **legacy issuance is frozen, old tokens have drained/revoked, client/RS dependencies are gone, legacy acceptance stops, signing keys are retired per lifecycle, and rollback flags have expired**. Combining canaries, per-format metrics, fault tests, synthetic revocation, and runbooks keeps dual issuance a controlled transition rather than two token systems coexisting forever.

## 33. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): token endpoint, Section 5.1 on access token responses, extension response parameters, and client behavior.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bearer token presentation, invalid_token, insufficient_scope, and security considerations.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token/grant revocation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): active, RS caller authorization, token metadata, and caching.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): resource-specific token requests and audience restriction.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html): JWT access token claims/validation profile.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): OAuth security best practices, token replay, and downgrade risks.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained proof and token binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS and certificate-bound token validation.
- [Spring Security 6.5 — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/jwt.html): JWT decoder, issuer/JWK validation, and configuration.
- [Spring Security 6.5 — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html): introspection, OpaqueTokenIntrospector, and opaque principal mapping.
- [Spring Security 6.5 — Multiple HttpSecurity Instances](https://docs.spring.io/spring-security/reference/6.5/servlet/configuration/java.html): multiple SecurityFilterChain instances, ordering, and matchers.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): metric names, units, and bounded labels.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/functions/): selectors, rates, and time windows.
- [OWASP — OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth implementation and token security recommendations.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): protecting bearer tokens and client credentials.
