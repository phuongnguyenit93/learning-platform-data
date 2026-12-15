# Retiring Legacy Schemes When Migrating to HTTP Request HMAC Authentication

## 1. Goal: Stop Accepting Legacy Mechanisms Without Weakening Authentication

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, client and server use a **shared secret** to sign/verify HTTP requests via HMAC. Both sides agree on a **canonical request** containing method, URI, and signed headers or body per contract. The server verifies the signature, checks timestamp/nonce anti-replay, matches key version/rotation, establishes a trusted principal, and only then evaluates **authorization**.

When transitioning from a legacy authentication mechanism to HMAC request signing, the hardest phase is rarely calling `Mac.doFinal()`—it is **completely shutting down the old authentication path**. A gateway or Spring Security filter still accepting static API keys, Basic authentication, custom bearer tokens, or an outdated HMAC version splits the system into two unequal security paths. Attackers will choose the easiest path to bypass.

**Retiring a legacy scheme** is the controlled process of ending the **acceptance, issuance, forwarding, and use** of a deprecated authentication scheme once valid clients have migrated and been verified on the target protocol.

In this lesson, assume a service previously accepted **`X-API-Key` or HTTP Basic** on certain APIs and is migrating to **HMAC request authentication**. The same principles apply when retiring **HMAC-v1** in favor of **HMAC-v2**, while keeping these concepts distinct:

| Change type | Example | Impact |
| --- | --- | --- |
| Retiring an **authentication scheme** | `X-API-Key`/Basic → HMAC signed request | Completely removes the legacy authentication path |
| Retiring a **signing protocol version** | `HMAC-REQ-V1` → `HMAC-REQ-V2` | Changes canonicalization rules and signed fields |
| Retiring an **algorithm** | Old policy HMAC-SHA256 → newly allowed algorithm | Changes cryptographic primitive/allowlist |
| **Key rotation** | Key v3 → key v4 | Changes shared secret/key version |
| Changing **authorization policy** | `orders:read` → `orders:write` | Permissions evaluated after identity is verified |

These five changes relate to one another yet **do not substitute for one another**. Rotating a key does not disable a still-active `BasicAuthenticationFilter`. Disabling Basic does not automatically lock down an old endpoint configured with `permitAll`.

### Learning outcomes

Learners will be able to plan deprecation/cutoff milestones, observe scheme usage, design fallback-free authentication paths, enforce policy in Spring MVC/WebFlux and gateways, revoke old credentials, test canonical request/anti-replay/authorization contracts, build runbooks, and verify the old scheme **cannot return** via caches, routes, or rollbacks.

## 2. Why Continuing to Support a Legacy Scheme Is a Latent Vulnerability

Some APIs historically used static API keys in headers:

```http
POST /api/orders HTTP/1.1
X-API-Key: <legacy-test-value>
Content-Type: application/json

{"sku":"A","quantity":1}
```

Relying solely on a static key does not necessarily bind credentials to **method, path, query, headers, body, or time**. If the key leaks, request forgery risk depends entirely on secondary controls like TLS, replay defenses, and rate limiting.

The target HMAC contract protects those fields:

```http
POST /api/orders HTTP/1.1
Content-Type: application/json
X-HMAC-Protocol: HMAC-REQ-V2
X-Key-Id: client-test-v2
X-Request-Timestamp: 1795834800
X-Request-Nonce: nonce-unique-example
X-HMAC-Signature: <base64-signature-from-test-secret>

{"sku":"A","quantity":1}
```

The signature is an HMAC over a **canonical request computed from actual bytes**, not an arbitrary client-declared string. Timestamp and nonce must be signed and validated by the server against time windows and an atomic anti-replay store.

However, if the server writes:

```java
// WRONG: invalid HMAC gets rescued by the legacy API key.
if (hmacVerifier.verify(request)) {
    return authenticatedHmacClient;
}
if (legacyApiKeyVerifier.verify(request)) {
    return authenticatedLegacyClient;
}
return unauthorized();
```

then requests failing HMAC can still authenticate via the old scheme. That is **fallback authentication**, completely different from controlled key rotation. As a result, HMAC is no longer an enforced control on that endpoint.

### 2.1. Threat model

| Attack path or misconfiguration | Consequence |
| --- | --- |
| Client sends both HMAC and `X-API-Key` | Ambiguous filter ordering/precedence may accept legacy |
| Gateway still retains legacy-auth middleware | Edge authenticates via API key and service trusts identity header |
| Service leaves legacy endpoints outside `/api/**` | Business route bypasses HMAC |
| `401` on HMAC interpreted as signal to retry Basic | Client self-downgrades |
| Legacy credentials cached indefinitely | Revocation/cutoff fails to take effect across all pods |
| HMAC v1/v2 tried sequentially until one matches | Accepts multiple canonical forms outside policy |
| Scheme changes while old admin permissions persist | Authentication changed, yet authorization stays over-broad |
| Deployment rollback re-enables Basic | Old scheme returns without approval |
| Health check skips signing and is abused for business | `permitAll` rule leaks onto protected routes |
| Gateway URI rewrite breaks HMAC | `401` spike pressures teams to re-enable legacy |

**Core invariant:** after cutoff, requests to HMAC-only resources must pass **all** HMAC verification, freshness, atomic nonce checks, and authorization. Legacy credentials **must never** act as a substitute.

## 3. Identifying Exactly Where the "Legacy Scheme" Lives in the System

Before touching code, inventory the **scheme acceptance surface**. Do not simply grep for one `LegacyAuthenticator` class and assume coverage is complete.

### 3.1. Inventory by hop and decision point

| Location | Questions to verify |
| --- | --- |
| Client SDKs, CLIs, batch jobs | Do they still attach `X-API-Key`/Basic? Any hidden retry/fallback? |
| API gateway/ingress | Any API key validation, Basic middleware, route exceptions, or identity injection? |
| Service mesh/proxies | Do mTLS/identity header policies make the backend trust unverified sources? |
| Spring `SecurityFilterChain` | Which endpoints retain `httpBasic`, form login, or custom legacy filters? |
| Servlet container filters | Is a legacy filter registered **outside** the Spring Security chain? |
| WebFlux `WebFilter` | Does a global filter handle legacy before `AuthenticationWebFilter`? |
| Controllers/annotations | Are any endpoints `permitAll` or manually checking legacy headers inside handlers? |
| Batch, async callbacks, webhooks | Do separate schemes exist outside the main routes? |
| Credential database/cache | Do legacy keys remain, in what status, with what TTL/cutoff? |
| API docs, SDKs, support runbooks | Are outdated instructions still being distributed? |
| Deploy/feature flags | Could any config flag re-enable legacy after cutoff? |

Each item needs an **owner, actual traffic path, deployment version, and evidence**. Never assume a test-environment request represents every region, pod, and edge node.

### 3.2. Pay special attention to dual filter registration

In Spring Servlet, a `OncePerRequestFilter` can be added to `SecurityFilterChain` **and** auto-registered as a global servlet filter by Spring Boot/the container. Removing it from the chain may leave the global filter active. The reverse is equally dangerous: blocking legacy in one chain while a second chain still accepts it.

To know a scheme is truly retired, run **end-to-end HTTP tests across every route and ingress**, not just bean-counting unit tests.

## 4. Define the Target HMAC Contract Before Enforcing Switchover

Migrations often fail when teams shut down the old scheme before freezing and publishing the target signing contract to clients.

### 4.1. Signing contract elements to specify

| Element | Example choice | Must define |
| --- | --- | --- |
| Scheme/protocol ID | `HMAC-REQ-V2` | Encoding and version negotiation |
| HMAC algorithm | `HmacSHA256` / wire `HMAC-SHA256` | Server allowlist; never accept `alg=none` |
| Key ID/version | `partner-a-key-v4` | Selects trusted registry record only; not principal pre-verify |
| Method | Uppercase `POST` | Prevent out-of-contract method overrides |
| Path/query | Public raw URI or explicit normalized target | Percent-encoding, duplicate queries, gateway rewrites |
| Signed headers | `content-type` and fixed header set | Trimming/spaces/casing/duplicates and missing behavior |
| Body digest | SHA-256 of **exact request bytes** | Raw body, `Content-Encoding`, streaming/size limits |
| Timestamp | Unix epoch seconds | Acceptance window, skew/clock source |
| Nonce | Unique per credential scope | Atomic store, TTL, concurrency |
| Signature encoding | Padded standard Base64 | Strict decode, MAC length, byte comparison |
| Error semantics | `401`/`403`/`503` | Never leak key existence or expected signature |

Example line-oriented canonical string, LF (`\n`) delimited:

```text
HMAC-REQ-V2
POST
/api/orders?region=vn
content-type:application/json
<BASE64_SHA256_OF_EXACT_BODY_BYTES>
1795834800
nonce-unique-example
```

This is an **example**; placeholders must be replaced with real digests. Method, URI, header values, body hash, timestamp, and nonce are signed per contract. Never adopt HMAC v2 by making the server "try" multiple path/body variants until a signature matches.

### 4.2. Legacy API keys or passwords are not necessarily good HMAC shared secrets

Do not blindly reuse Basic passwords, API keys previously sent in query strings, or keys of unknown entropy as HMAC shared secrets. Provision a **high-entropy shared secret dedicated per client/credential**, delivered via an authenticated admin channel, with least-privilege scope and full lifecycle/revocation support.

If a system must reuse a secret for exceptional reasons, perform a dedicated crypto/key-management review; migration by default **never upgrades the security of an already-exposed secret** simply by switching to HMAC.

### 4.3. Maintain the boundary between authentication and authorization

After HMAC succeeds, principal/authorities must come from the server-side credential registry. Never treat unverified `X-Key-Id` as a principal and never carry over broad legacy permissions merely to ease migration.

A writer client with a valid HMAC lacking `orders:create` must receive `403`, not `401`, and must never "try the old API key to gain permission."

## 5. Set Explicit Deprecation, Migration, and Cutoff Milestones

A transition plan should publish **dates, scopes, and phase-exit criteria**, rather than keeping a `legacyEnabled` flag indefinitely.

| Phase | Expected client state | Server behavior | Exit gate |
| --- | --- | --- | --- |
| **Inventory** | Still on legacy, unmigrated | Observe only, no surprise breaks | Routes, owners, and traffic mapped |
| **Provision** | Receives test HMAC credentials | Target verifier live on canary/staging | Golden vectors and anti-replay pass |
| **Bounded dual support** | Migrating on schedule | Legacy limited to controlled exceptions | Legacy usage visibly declining |
| **No-new-legacy** | No new legacy clients onboarded | Stop issuing legacy credentials | Approved exception list frozen |
| **Cutoff** | HMAC-only on protected routes | Legacy rejected at edge **and** service | Negative tests pass across all hops |
| **Revoke/cleanup** | Zero fallback | Revoke credentials, remove legacy filters/configs/docs | Zero accepted legacy post-cutoff |
| **Steady state** | HMAC-only | Continuous monitoring and testing | Rollbacks cannot arbitrarily re-enable legacy |

Cutoff times must specify **UTC, API family/region/client cohort**, never vague phrases like "end of month." Multi-region cutovers must define the authoritative policy source and confirm all replicas run the new version.

### 5.1. Cutoff is a security decision, not just code deletion

Some organizations define:
- `legacy_issuance_stop_at` — stop issuing new legacy credentials.
- `legacy_warn_at` — elevate warnings/partner notifications.
- `legacy_accept_until` — final timestamp permitted for legacy usage.
- `legacy_revocation_effective_at` — revocation/cutoff enforcement begins.
- `legacy_code_removal_release` — release removing acceptance code entirely.

These dates may differ, yet must link tightly. Never delay code removal so long that an old rollout can accept legacy credentials past cutoff.

### 5.2. Never rely on near-zero traffic as sole proof

Seeing zero legacy calls for 7 days **does not prove** monthly/quarterly clients have migrated. Infrequent DR jobs, rare webhooks, offline mobile clients, scheduled exports, or unmonitored regions may still rely on it.

Combine **coverage-verified telemetry**, owner inventories, partner confirmations, and **negative tests** proving the server actively rejects the old scheme.

## 6. Legacy Scheme State Machine and Safe Transitions

An explicit state model avoids ad-hoc toggling of feature flags.

```mermaid
flowchart TD
    A["LEGACY_ENABLED\n(inventorying)"] --> B["LEGACY_DEPRECATED\n(warnings + HMAC onboarding)"]
    B --> C["LEGACY_FROZEN\n(no new issuance)"]
    C --> D["LEGACY_CUTOFF\n(rejected at edge/service)"]
    D --> E["LEGACY_REVOKED\n(credentials disabled)"]
    E --> F["LEGACY_REMOVED\n(code/config/docs cleanup)"]
    D -. "Incident requiring action" .-> G["Mitigate via HMAC / gateway / client fix"]
    G --> D
```

**Never draw an automatic arrow from `LEGACY_CUTOFF` back to `LEGACY_ENABLED`.** If legacy was disabled for security risk, rollback requires formal approval and mitigations that do not reopen the flaw—not flipping a feature flag.

### 6.1. Two different transition shapes

During dual support, systems may use separate routes:
- `/legacy/api/**` for older cohorts, controlled and time-capped.
- `/api/**` HMAC-only from day one.

Alternatively, the same route supports both during transition: in that case, **classify into one explicit scheme**, never letting one filter reject and a second filter "rescue" it. Dual paths exist solely for migration, never as the target architecture.

### 6.2. Avoid indeterminate states

Never set `legacyEnabled=false` while a Basic filter remains active in another `SecurityFilterChain`; never leave `legacyEnabled=true` without route/time limits. State must reflect **actual enforcement across edge, app, credential store, and SDKs**, backed by tests.

## 7. Select Exactly One Scheme Per Request

The cardinal rule during migration: **requests must never have competing or auto-fallback authentication paths**.

### 7.1. Post-cutoff decision table

Assuming `/api/orders/**` requires HMAC:

| Input | Expected outcome |
| --- | --- |
| Valid HMAC, fresh timestamp/nonce, active key | Authentication accepted |
| Valid HMAC, insufficient permission | Authentication accepted → authorization `403` |
| Legacy `X-API-Key` only | `401`; no principal created |
| `Authorization: Basic ...` only | `401`; Basic provider not invoked |
| Bad HMAC + valid legacy key | `401`; **no fallback** |
| Missing HMAC, valid legacy key | `401`; **no fallback** |
| Valid HMAC + legacy key | Reject mixed credentials per policy; prevent ambiguity |
| Retired old HMAC protocol version | Reject; never auto-try canonical v1 |
| Revoked key/version | Reject, even with mathematically valid MAC |
| Reused nonce or expired timestamp | Reject; controller not invoked |
| Key/nonce store timeout | Fail closed; appropriate `503`/`5xx` |
| No credentials | `401` per HMAC contract |
| Public health route with exact matcher | HMAC not required per health policy |

**Scheme selection** is parsing/dispatching, not proof of authentication. Seeing `X-HMAC-Signature` only routes into the verifier; it grants zero privileges.

### 7.2. Rules for mixed credentials

During migration, requests carrying both `Authorization: Basic ...` and HMAC headers may stem from an old SDK forgetting to strip old headers. Accepting HMAC while ignoring Basic is only safe if explicitly specified, whereas **the safer, cleaner rule is rejecting ambiguity** on HMAC-only APIs.

Never "read the first scheme" when duplicate `Authorization`, duplicate key IDs, duplicate signature headers, or gateway-folded headers create ambiguity. Normalize/canonicalize per contract and reject oversized inputs before expensive crypto.

## 8. Spring Security Servlet/MVC: Removing Legacy Authentication Paths

In Spring Boot 3 / Spring Security 6, setups typically combine a `SecurityFilterChain` with an HMAC filter before authorization. At cutoff, **HMAC-only routes** must be guarded solely by the HMAC authentication manager; Basic/form/legacy filters must no longer apply in that scope.

### 8.1. Reference HMAC-only chain configuration

```java
@Configuration
@EnableWebSecurity
class HmacOnlySecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain signedApiSecurity(
            HttpSecurity http,
            HmacAuthenticationFilter hmacFilter) throws Exception {

        return http
                .securityMatcher("/api/**")
                // Suitable only for stateless non-cookie HMAC APIs.
                .csrf(csrf -> csrf.disable())
                .httpBasic(basic -> basic.disable())
                .formLogin(form -> form.disable())
                .sessionManagement(s -> s.sessionCreationPolicy(
                        SessionCreationPolicy.STATELESS))
                .authorizeHttpRequests(auth -> auth
                        .anyRequest().authenticated())
                .addFilterBefore(hmacFilter,
                        UsernamePasswordAuthenticationFilter.class)
                .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallbackDeny(
            HttpSecurity http) throws Exception {

        // Default-deny example; public/health chains need dedicated matchers
        // and higher Order priority if public endpoints exist.
        return http
                .authorizeHttpRequests(auth -> auth
                        .anyRequest().denyAll())
                .build();
    }
}
```

`HmacAuthenticationFilter`, imports, and exception handling belong to the application; this illustrates cutoff wiring only. Never blindly copy `csrf.disable()` onto cookie-authenticated routes or routes with CSRF requirements. Inventory every other auth mechanism installed by the app (custom, bearer, mTLS, global filters) rather than assuming `httpBasic().disable()` removes them all.

**Watch out for:**

- `securityMatcher("/api/**")` applies only to that scope; if a new business route sits outside, the fallback chain should **deny** unless explicitly permitted.
- `permitAll` belongs strictly on well-defined public/health endpoints, never broadly on `/api/**` or `/actuator/**`.
- Ensure no higher-precedence chain holds a legacy provider with a broader matcher.
- A `OncePerRequestFilter` declared as a Spring bean can be auto-registered by Boot as a global Servlet filter; prevent duplicate registration or execution outside the security chain.
- Never wrap `chain.doFilter(...)` in a catch block turning downstream `AuthenticationException`s into fake `401`s.

### 8.2. HMAC filter must actively reject legacy

Pre-verification header classifier:

```java
public enum AuthSchemeCandidate {
    HMAC, LEGACY, MISSING, AMBIGUOUS
}

public final class AuthSchemeClassifier {

    public AuthSchemeCandidate classify(HttpServletRequest request) {
        String apiKey = request.getHeader("X-API-Key");
        String authorization = request.getHeader("Authorization");
        String signature = request.getHeader("X-HMAC-Signature");

        boolean hasLegacy = apiKey != null
                || (authorization != null
                    && authorization.regionMatches(
                        true, 0, "Basic ", 0, 6));
        boolean hasHmac = signature != null;

        // Demo: production must detect duplicates,
        // header lengths, malformed syntax, and aliases.
        if (hasLegacy && hasHmac) return AuthSchemeCandidate.AMBIGUOUS;
        if (hasLegacy) return AuthSchemeCandidate.LEGACY;
        if (hasHmac) return AuthSchemeCandidate.HMAC;
        return AuthSchemeCandidate.MISSING;
    }
}
```

This snippet is **incomplete**; detect duplicate headers with `getHeaders(...)`/`getHeaderNames()` and validate syntax/size limits. Bearer tokens, custom legacy headers, or HMAC inside `Authorization` must be handled per your **actual scheme contract**, not limited to the three headers above.

After cutoff, `LEGACY`, `AMBIGUOUS`, and `MISSING` must be rejected on protected routes. `HMAC` proceeds only after the verifier computes the MAC from the request, checks timestamp/nonce and key state, and builds `Authentication`. Never turn `LEGACY` into an authenticated `Authentication` merely because an old API key still sits in the DB.

### 8.3. Map errors at the right layer

- Missing/invalid HMAC or disallowed legacy: `401 Unauthorized` (or `400` for malformed HTTP per contract).
- Valid HMAC lacking `orders:create`: `403 Forbidden`.
- Key store/nonce store unavailable: `503`/appropriate `5xx`; never fall back to Basic/API key and never fail open.
- Request body too large: `413` per API; never use legacy to "rescue" oversized requests.

Use `AuthenticationEntryPoint` for `401`, `AccessDeniedHandler` for `403`, and a separate error path for dependency outages. Public responses must not reveal whether a key ID exists or which algorithms a credential permits.

## 9. Spring WebFlux: Retiring Legacy in the Reactive Security Chain

In WebFlux, protected routes typically use `SecurityWebFilterChain`, `AuthenticationWebFilter`, and `ReactiveAuthenticationManager`. Remove legacy `WebFilter`s, converters, and managers—not just `httpBasic`.

### 9.1. Reference chain

```java
@Bean
@Order(1)
SecurityWebFilterChain hmacOnlyApi(
        ServerHttpSecurity http,
        AuthenticationWebFilter hmacAuthenticationWebFilter) {

    return http
            .securityMatcher(
                    ServerWebExchangeMatchers.pathMatchers("/api/**"))
            .csrf(csrf -> csrf.disable())
            .httpBasic(basic -> basic.disable())
            .formLogin(form -> form.disable())
            .authorizeExchange(exchanges -> exchanges
                    .anyExchange().authenticated())
            .addFilterAt(hmacAuthenticationWebFilter,
                    SecurityWebFiltersOrder.AUTHENTICATION)
            .build();
}
```

This is a **reactive** configuration example. `hmacAuthenticationWebFilter` pairs with an HMAC converter/manager; it must reject `LEGACY`/mixed credentials with `AuthenticationException`, never returning `Mono.empty()` in a way that lets a downstream auth mechanism treat the request as handled or pass through.

Running blocking key/nonce store drivers on Netty event loops degrades throughput and risks timeouts; use reactive drivers with timeouts/concurrency bounds or properly isolate blocking calls. Never call `block()` or manual `subscribe()` to perform HMAC verification.

### 9.2. Replay and body handling in the reactive pipeline

Even with legacy disabled, the HMAC verifier must:

1. Enforce body size limits and decode/parse signed headers per contract.
2. Hash **exact bytes** over `Flux<DataBuffer>` while releasing pooled buffers properly.
3. Build the canonical request from method/URI/headers defined by the trust boundary.
4. Verify the MAC with the exact key version; never accept revoked keys.
5. Validate timestamp/nonce and reserve the nonce **atomically** in the shared store.
6. Emit an `Authentication` carrying principals/authorities from the trusted registry.
7. Replay verified body bytes downstream if needed; never invoke handlers on rejection.

HMAC-only does not permit skipping anti-replay or trusting a bypassable API gateway.

## 10. Gateways/Proxies: Turn Off Legacy at Edge, Yet Never Rely on Edge Alone

A multi-hop system may operate as follows:

```mermaid
sequenceDiagram
    participant C as Client / SDK
    participant G as API Gateway
    participant S as Spring HMAC Service
    participant K as Credential Registry
    participant N as Nonce Store
    C->>G: Signed request (HMAC-v2)
    G->>G: Check ingress policy, no legacy fallback
    G->>S: Forward signed fields per contract
    S->>K: Resolve trusted key/version and policy
    K-->>S: Key record (active / revoked)
    S->>S: Verify exact canonical request
    S->>N: Reserve nonce atomically
    N-->>S: New / duplicate / unavailable
    S-->>G: Authn + authz + business result
    G-->>C: 2xx / 401 / 403 / 5xx
```

Before cutoff, a gateway may have verified legacy `X-API-Key` and injected `X-Authenticated-Client` to the backend. Post-cutoff, remove that logic **and** ensure the backend never trusts Internet-supplied identity headers.

### 10.1. Trust boundary for identity headers

Never write:

```text
if X-Authenticated-Client exists:
    mark request authenticated
```

unless operating a strict **verify-at-edge** architecture with a verified trust contract: the gateway authenticates credentials, network/mTLS enforces source identity, client-sent headers are stripped/overwritten, the service accepts metadata solely from the trusted component, and direct gateway bypasses are blocked.

Under a **verify-at-service** architecture, the service verifies HMAC independently. The gateway forwards requests per contract and can block legacy early as defense in depth.

### 10.2. Canonical URI across rewrites

For example, client signs:

```text
POST /public/v2/orders?region=vn
```

and the gateway rewrites it to:

```text
POST /internal/orders?region=vn
```

If the contract signs the **public URI**, the service needs trusted metadata to reconstruct the public target, or verification must occur at the edge before rewrite. Standard `Forwarded` covers host/proto/for/by and **does not** automatically carry original path/query. Headers such as `X-Original-URI` or `X-Forwarded-Prefix` may be trusted only when sanitized and origin-verified at ingress.

Gateway rewrite bugs are **never a reason to re-enable the legacy scheme**. Fix the contract, test with synthetic vectors, roll back faulty rewrite configs safely, and keep HMAC enforcement active.

### 10.3. Test both edge and service

After cutoff, run at least:
- Legacy request via public gateway → rejected.
- Legacy request directly to service (in permitted test environments) → rejected.
- Valid HMAC signature via gateway → accepted with intact body.
- Valid HMAC signature with tampered path/host/header → rejected per contract.
- Client injecting legacy identity/forwarded headers → zero bypass.

A WAF rule blocking legacy at the edge does not prove the service-side guard exists.

## 11. Client Migration Process: Dropping Legacy Credentials Without Breaking Business

A client SDK normally needs more than simply adding a signature header:

1. Provision a new shared secret via a trusted channel; record key ID/version and permission scope.
2. Build canonical bytes in the signer per the published contract.
3. Sign **exact method, URI, selected headers, body bytes**, timestamp, and nonce.
4. Omit `X-API-Key`/Basic once the target API enforces HMAC-only.
5. Use a fresh nonce per request; write-request retries require separate idempotency keys.
6. Separate `401` (HMAC/freshness) from `403` (permissions); never retry using the legacy scheme.
7. Support key rotation and exact UTC cutoffs; never try all keys/versions "to see which matches."
8. Update health checks, metrics, and SDK documentation.

### 11.1. Never sign a request and then re-serialize the body

In JSON, two strings can carry identical semantics with different bytes:

```json
{"sku":"A","quantity":2}
```

and

```json
{ "quantity": 2, "sku": "A" }
```

When HMAC protects raw body bytes, the signer must hash the exact `byte[]` sent on the wire. Never serialize a JSON object once to sign and let the HTTP library serialize it differently later. This bug often surfaces only when legacy is turned off, because legacy auth previously let requests pass despite broken HMACs.

### 11.2. Retries must be safe

When a response is lost, the client may not know whether the server processed the first request. Re-signing with a fresh nonce bypasses replay protection without preventing two identical transactions; the API needs an independent business idempotency key/policy.

Replaying the exact same old request triggers `replay_detected` from the nonce store even if the first attempt succeeded. The SDK must understand the contract rather than assuming the server broke and falling back to an old API key.

### 11.3. Infrequently calling legacy clients

Clients sending quarterly webhooks or monthly batch jobs may be invisible in a week of metrics. Inventories need owners/contacts, usage schedules, and migration confirmations. Run **signed canaries** or test-only endpoints from each SDK to prove compatibility without mutating production business data.

## 12. Managing Key Rotation and Revoking Legacy Credentials

Retiring a legacy scheme must tie directly to **credential lifecycle**.

| Credential type | Post-cutoff state |
| --- | --- |
| Legacy static API key | Revoked/disabled in credential store; referenced by no verifier |
| HTTP Basic username/password for API | Auth path disabled; credentials revoked per policy |
| New HMAC shared secret | Active per key version and policy |
| Previous HMAC key in overlap | Accepted only until **key rotation** cutoff, never indefinitely |
| Revoked HMAC key | Rejected even with a valid signature |
| Legacy credentials in client logs/configs | Scrubbed/rotated per data-protection policy; never considered safe merely because scheme stopped |
| Cached key metadata at gateways/replicas | Invalidated/fenced by policy revision; zero legacy accepted |

### 12.1. Never reuse legacy credentials under the guise of HMAC

Renaming `X-API-Key` to `X-Key-Id` while accepting the same static string lacking proper secret entropy and canonical MAC computation is not a real HMAC migration. Never create a fake "compatibility" bridge treating a legacy token as an expected HMAC.

### 12.2. Revocation is not just deleting a row

Some systems retain historical records for audits. Revocation can set status `REVOKED` with `effective_at`, policy revision, blocked key reference, and cache invalidation. Prevent old backups from resurrecting revoked legacy tokens/keys.

For HMAC clients actively rotating keys, remember **scheme cutoff** and **key-overlap cutoff** are separate milestones; extending one does not automatically extend the other.

## 13. Preventing Downgrade and Scheme Confusion Across Coexisting Schemes

An organization may still use Bearer for browser APIs, mTLS for admin APIs, and HMAC for machine-to-machine traffic. The goal is not necessarily removing every mechanism globally, but ensuring **each route enforces its exact scheme contract**.

### 13.1. Explicit route/scheme policy

| Endpoint | Allowed post-migration | Disallowed |
| --- | --- | --- |
| `POST /api/orders` | HMAC-REQ-V2 | Legacy API key, Basic |
| `GET /api/orders/{id}` | HMAC-REQ-V2 | Legacy API key, Basic |
| `GET /actuator/health/liveness` | Internal probe per security policy | Does not require business HMAC |
| `GET /actuator/health/readiness` | Internal probe per security policy | Does not require business HMAC |
| `POST /admin/rotate-key` | Dedicated strong admin auth + network policy | Do not substitute API client HMAC for admin |
| `GET /public/info` | Public if contract permits | Never create principals from client-supplied key IDs |

This table is illustrative. For admin endpoints, pick schemes per your threat model rather than assuming mTLS or HMAC automatically fits every route.

### 13.2. HMAC authentication and authorization must share a trusted source

The server must never map unverified `X-Key-Id` directly to permissions. Once legacy is disabled, authority/tenant mapping must derive solely from the **verified credential record**. A valid HMAC lacking `orders:create` still returns `403`.

### 13.3. Never treat `401` as a downgrade signal

SDKs must never interpret `401` as "server doesn't support HMAC yet, try Basic." An auth failure can stem from signature mismatch, expired timestamp, nonce replay, revoked key, or proxy rewrite.

If capability discovery is needed, fetch it over an authenticated channel constrained by a **pinned minimum acceptable policy**; never learn allowed schemes from untrusted HTTP error responses.

## 14. Metrics and Audit: Observing Legacy Usage Without Leaking Credentials

During dual support, you must track which clients still depend on the old scheme. Yet **never use raw API keys, Basic tokens, HMAC signatures, or client-supplied key IDs as metric labels**.

### 14.1. Event schema separating pre-auth from post-auth

Example event for a valid HMAC request:

```json
{
  "event": "authentication.accepted",
  "request_id": "req-example-901",
  "route": "orders_create",
  "verified_scheme": "hmac_v2",
  "verified_key_tag": "keytag:83ab21",
  "auth_outcome": "accepted"
}
```

`verified_key_tag` is an illustrative pseudonym derived from the **verified stored key ID**, using a dedicated logging secret if needed; it is never a raw shared secret or HMAC signature. Never populate this tag from an unverified `X-Key-Id`.

Example event when a legacy request is blocked post-cutoff:

```json
{
  "event": "authentication.rejected",
  "request_id": "req-example-902",
  "route": "orders_create",
  "scheme_candidate": "legacy_api_key",
  "reason": "scheme_disabled",
  "http_status": 401
}
```

Here, `scheme_candidate` is an **input syntax classification**, not an authenticated identity. Never log raw `X-API-Key`, `Authorization`, key strings, or bodies.

### 14.2. Distinguish attempted, accepted, and rejected

| Suggested metric | Meaning | Appropriate labels |
| --- | --- | --- |
| `auth_scheme_attempts_total` | Requests declaring/matching a candidate scheme | `scheme_candidate` enum, route class |
| `auth_scheme_accepted_total` | Requests **authenticated** via scheme | `verified_scheme` enum |
| `auth_scheme_rejected_total` | Blocked requests, including disabled scheme | allowlisted `reason`, route class |
| `hmac_authentication_outcomes_total` | Accepted/rejected/unavailable | Outcome, bounded reason |
| `hmac_nonce_reserve_total` | New/replay/unavailable | Result enum |
| `http.server.requests` | End-to-end status and latency | Method, route template, status |
| `legacy_policy_epoch_lag` | Instances lagging behind cutoff revision | Region/service group |
| `gateway_auth_scheme_blocks_total` | Edge rejections of legacy | Route/group enum |

These are **custom meters** (aside from framework-provided HTTP metrics depending on config). Do not assume these names exist automatically in Micrometer.

To identify active legacy clients pre-cutoff so you can contact owners, query **access-controlled audits** keyed by verified credentials and internal mappings rather than turning raw client IDs into unbounded time-series labels.

### 14.3. PromQL for monitoring cutoff

Once exported as counters:

```promql
sum by (verified_scheme) (
  rate(auth_scheme_accepted_total[15m])
)
```

Suggested post-cutoff alert:

```promql
sum(
  increase(auth_scheme_accepted_total{
    verified_scheme="legacy_api_key"
  }[15m])
) > 0
```

**Do not** rely solely on this query to prove legacy is gone: if metrics/scrapes drop or a route lacks instrumentation, zero means nothing. Combine negative synthetic tests, audit logs, policy distribution checks, and telemetry completeness monitoring.

### 14.4. Latency and failure root causes

Post-cutoff, `401`s may rise from unmigrated clients—**as intended by policy**—not a broken HMAC verifier. Conversely, a `signature_mismatch` spike after a proxy deploy indicates canonicalization drift. Separate `scheme_disabled`, `invalid_signature`, `replay_detected`, `timestamp_out_of_window`, `key_store_unavailable`, and `insufficient_authority` instead of lumping them as "auth failed."

Never log expected HMACs, shared secrets, full canonical requests, or raw URIs/queries containing sensitive data for debugging.

## 15. Cutover Orchestration: Communication, Readiness, and Traffic Control

A cutover playbook requires **named owners and step-by-step evidence**, not a single deploy command.

### 15.1. Before cutoff

1. Freeze target contract and golden vectors verified against an independent reference implementation.
2. Provision new HMAC credentials; test across every SDK/partner/route.
3. Enable target verifier and metrics on canary/test regions.
4. Verify key lookup, atomic nonces, timestamp skew, body replay, and gateway rewrites.
5. Inventory all legacy routes/partners, business criticality, and rare-invocation schedules.
6. Publish UTC cutoff, send SLA-aligned notices/SDK releases, and document **client** rollback steps that avoid legacy.
7. Block new legacy provisioning and freeze the exception list.
8. Run negative tests with legacy-only and mixed credentials.
9. Configure alerts for accepted legacy **post-cutoff**, policy epoch audits, and access logs.
10. Verify nonce/key-store outage plans with zero legacy fallback.

### 15.2. During cutoff

1. Log change/approval ID, UTC timestamp, and active deployment/revision.
2. Enforce legacy blocking at gateway (if present) **and** service, rolling out in an order that avoids bypass windows.
3. Disable legacy acceptance across all in-scope protected routes/cohorts.
4. Revoke legacy credentials and invalidate related caches/connections/sessions.
5. Sync policy revision across all regions/pods; withhold traffic from lagging instances.
6. Run signed synthetic checks through the gateway alongside negative legacy probes.
7. Monitor `401`/`403`/`5xx` and business success independently.
8. If an HMAC client breaks, fix signer/gateway/key provisioning; never reflexively re-enable legacy.

### 15.3. After cutoff

1. Monitor over a window covering rare API call schedules, not just peak traffic.
2. Verify zero **accepted** legacy across all backends/regions with confirmed telemetry coverage.
3. Delete legacy middleware, authentication providers, filter registrations, fallback code, and old configs.
4. Retire legacy secrets/key IDs and remove documentation encouraging self-downgrade.
5. Run DR/rollback drills: deploying an old image must not reopen a scheme banned by central policy.
6. Update incident runbooks, alerting, audit retention, and the migration postmortem.

### 15.4. Shed traffic rather than shedding security

Unmigrated clients can be handled via advance notices, routing to a **time-bounded, explicitly approved pre-cutoff migration path**, engineering support, SDK changes, or pausing affected operations. Never carve out a permanent exception on HMAC-only routes.

## 16. Rollback and Emergency Access: Never Resurrect Legacy After Cutoff

Availability matters, yet a rollback that revives a decommissioned legacy scheme reopens the exact security exposure you set out to eliminate.

### 16.1. Rollbacks that are generally safer

- Rolling back **gateway rewrite config** to a revision preserving canonical requests accurately while still blocking legacy.
- Rolling back a **client signer SDK** to a known-good HMAC version without using old API keys.
- Rolling back a faulty nonce/key-store **policy/config** using trusted revisions.
- Pausing rollout and shifting traffic to regions running compliant HMAC verifiers meeting cutoff policy.
- Fixing timestamp skew or key provisioning through audited workflows.

### 16.2. Dangerous rollbacks

```text
Production HMAC-v2 hits 401s after deploy.
Operator sets legacyEnabled=true to cut errors.
Gateway and service accept old API keys again.
Clients/attackers gain a bypass around HMAC-v2.
```

"It used to work" never justifies this rollback. If the organization permits emergency exceptions, require **formal approval, narrow scope, automatic expiration, network isolation, auditing, threat assessment, and a retirement plan**. Where legacy was retired due to compromise or severe weakness, **no acceptable rollback to legacy exists**.

### 16.3. Cutoff policy must survive DR

`legacy_disabled_since`/`minimum_scheme_version` must come from a trusted authority and never revert via old backups. Restoring pre-cutoff metadata alongside deploying older code must never silently restore acceptance of old API keys.

Use security policy revisions/epochs verifiable against an isolated authority; backup integrity checksums **alone do not** stop policy rollback. When current cutoff state cannot be proven, protected APIs should fail closed by policy rather than guessing.

## 17. Contract Tests: Proving the Old Scheme Is Retired

A migration passes only with **positive and negative controls** at the proper trust boundaries.

| Test case | Input | Post-cutoff expectation |
| --- | --- | --- |
| Legacy-only API key | Valid `X-API-Key` from old test registry | `401`, handler never runs |
| Legacy-only Basic | Previously valid test Basic credentials | `401`, handler never runs |
| Mixed schemes | Bad HMAC + valid old API key | `401`, no fallback |
| Other mixed schemes | Valid HMAC + Basic | Rejected per mixed-credential policy |
| Missing credential | No HMAC | `401` |
| Valid HMAC | Valid method/path/header/body, fresh nonce | Authentication accepted |
| Altered method | Sign `POST`, send `PUT` without re-signing | Rejected if method is signed |
| Altered path/query | Sign A, send B, fresh nonce | Signature mismatch; zero side effects |
| Altered body | Sign JSON A, send raw JSON B | Signature mismatch |
| Wrong algorithm/protocol | Retired legacy canonical format | Rejected; never tries alternate versions |
| Expired/future timestamp | Valid HMAC failing freshness | Rejected |
| Replay | Same signed request sent twice | Second attempt rejected |
| Concurrent replay | Same nonce across two replicas | At most one request accepted |
| Current/previous HMAC key | Per rotation policy | Accepted only within allowed overlap |
| Revoked HMAC key | MAC validly computed with old secret | Rejected |
| Authenticated lacking authority | Valid HMAC, missing `orders:create` | `403` |
| Key/nonce store outage | Safe decision impossible | `5xx`/`503`, fail closed |
| Health/public route | Explicit matcher | Neither wrongly blocked nor an API bypass |
| Direct service path | Bypassing gateway in allowed test env | Legacy rejected |
| Spoofed gateway forwarded | Client sends identity/original URI | No principal created; wrong target rejected |
| Old image rollback | Cutoff policy active | Legacy remains blocked or node receives no traffic |
| Old backup restore | Pre-cutoff metadata | Legacy credentials not resurrected |

**Never accept "test passed because it returned 404/403"** when proving old-scheme rejection at the authentication stage. Negative tests must target valid routes and verify security-outcome instrumentation.

## 18. JUnit/MockMvc and WebTestClient Examples for Cutoff

### 18.1. Servlet test with real security chain

```java
@SpringBootTest
@AutoConfigureMockMvc
class LegacySchemeCutoffMvcIT {

    @Autowired MockMvc mvc;

    @Test
    void oldApiKeyIsRejectedOnProtectedEndpoint() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .header("X-API-Key", "TEST-LEGACY-KEY")
                .content("{\"sku\":\"A\",\"quantity\":1}"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void basicAuthenticationMustNotBeAccepted() throws Exception {
        mvc.perform(post("/api/orders")
                .header("Authorization", "Basic "
                        + Base64.getEncoder().encodeToString(
                            "test-user:test-password".getBytes(
                                StandardCharsets.UTF_8)))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"A\",\"quantity\":1}"))
                .andExpect(status().isUnauthorized());
    }
}
```

Imports and key/nonce store fixtures are project-provided. Tests must enable filters (no `addFilters=false`), use **test legacy credentials that were genuinely valid before cutoff** to prove the server truly stopped accepting them, and attach service spies/Mockito to assert `create(...)` is never called.

If the Basic test uses credentials that did not exist even before migration, `401` fails to prove the scheme was removed. A **pre-cutoff positive control** or registry fixture confirming the legacy implementation previously accepted those credentials makes the test meaningful.

### 18.2. Anti-HMAC→legacy fallback test

Example structure:

```java
@Test
void invalidHmacPlusValidLegacyMustStillBeRejected() {
    // Build request with invalid X-HMAC-Signature,
    // while also supplying a previously accepted test X-API-Key.
    // Post-cutoff:
    // 1. HTTP returns 401 (or 400 per mixed-header contract).
    // 2. Legacy authenticator is never invoked.
    // 3. Controller/service produces zero side effects.
}
```

In real code, assert `verifyNoInteractions(legacyAuthenticator)` until the bean/provider is deleted, or assert zero legacy-acceptance audits—never build the entire test around mocked `Authenticated` principals.

### 18.3. WebFlux test

```java
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class LegacySchemeCutoffWebFluxIT {

    @Autowired WebTestClient client;

    @Test
    void legacyHeaderCannotAuthenticate() {
        client.post()
                .uri("/api/orders")
                .header("X-API-Key", "TEST-LEGACY-KEY")
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue("{\"sku\":\"A\",\"quantity\":1}")
                .exchange()
                .expectStatus().isUnauthorized();
    }
}
```

Also test positive HMAC (independent client signer with raw body + fresh nonce), `403` for valid HMAC lacking permissions, `503` on nonce store outage, and multi-replica replay races. `WebTestClient` alone does not guarantee gateway compatibility; add real edge tests.

### 18.4. Look beyond HTTP status codes

To prove retirement thoroughly:
- Verify **which filter/manager made the decision** via a test-only audit sink.
- Verify zero controller/service invocations.
- Verify the legacy provider is neither called nor registered.
- Verify zero accepted legacy events at both gateway and service.
- Run tests across rolling mixed-version deployments and controlled rollbacks.

## 19. Post-Cutoff Incident Response

Detecting **accepted** legacy requests after cutoff is potentially a **security incident**, not merely a telemetry glitch.

### 19.1. Incident triage table

| Signal | Initial hypothesis | Action |
| --- | --- | --- |
| Legacy attempts continue, all `401` | Unmigrated client or probing | Assist partner, rate-limit, monitor |
| Accepted legacy in one region | Replica/policy lag or gateway route exception | Isolate region/route, inspect config |
| Accepted legacy after deploy rollback | Old image re-enabled filter | Halt rollout, apply cutoff policy fence |
| Internet-supplied legacy identity header trusted by service | Broken gateway sanitization/trust boundary | Urgently eliminate bypass, assess impact |
| Request accepted with revoked key | Cache/invalidation/restore failure | Investigate credential compromise/policy rollback |
| Widespread HMAC `401`s after gateway change | URI/header/body canonicalization mismatch | Run vector tests, roll back proxy config safely |
| Nonce store unavailable while API returns `2xx` | Anti-replay bypassed | Prioritize as security incident, fail closed |
| HMAC accepted yet `403`s spike | Authority/tenant policy changed | Investigate authorization; never enable Basic |

### 19.2. Response sequence

1. Identify cutoff scope, UTC window, route, and policy revision.
2. Gather access-controlled security events, access logs, audits, and deployment metadata.
3. Verify whether the event is truly `accepted legacy` vs unauthenticated `scheme_candidate=legacy`.
4. Isolate the accepting point: gateway, service filter, legacy provider, direct service access, or stale cache.
5. Block legacy immediately per current policy; if unenforceable, fail closed on protected traffic.
6. Audit accepted requests and business side effects; check tenant/resource/authorization boundaries.
7. Revoke remaining valid legacy tokens/keys, preserve evidence, and assess credential exposure.
8. Patch root cause and add regression tests across the exact failing hop.
9. Report certainty levels and log gaps clearly; never include secrets or raw signatures in tickets.

**Never attribute an attack to a partner solely from `X-Key-Id`**. Pre-HMAC verification, that field is client-asserted.

## 20. Practice Exercise: Retiring API Key/Basic in Favor of HMAC-Only

Assume a system exposing `POST /api/orders` and `GET /api/orders/{id}`. Previously clients sent `X-API-Key` or Basic. The target is `HMAC-REQ-V2` signing method, public URI/path/query, `Content-Type`, SHA-256 of exact JSON body, timestamp, and nonce; the server uses a credential registry, key rotation, atomic Redis nonce store, and Spring Security authorities `orders:create` or `orders:read`. The API sits behind a path-rewriting gateway.

### 20.1. Steps

1. **Inventory:** catalog clients/SDKs/jobs/routes/gateway policies accepting legacy, naming owners and infrequent schedules.
2. **Target contract:** publish canonical representation, signed header set, HMAC algorithm, signature encoding, timestamp window, nonce scope, key ID/version, and `401`/`403`/`5xx` error semantics.
3. **Provisioning:** generate dedicated high-entropy, least-privilege test/prod HMAC credentials; never reuse non-compliant static API keys.
4. **Client fixture:** build an independent signer and golden vectors for empty bodies, Unicode JSON, path/query encoding, and gateway rewrites.
5. **Migration state:** enforce deprecated → frozen → cutoff phases with UTC deadlines, cohorts, and owners.
6. **Spring Security MVC/WebFlux:** configure HMAC-only matchers, remove legacy providers/filters from protected routes, and default-deny unclassified routes.
7. **Gateway:** block legacy, sanitize identity/forwarded headers, preserve signed request targets or verify at edge per trust contract.
8. **Dual-period observability:** separate attempted legacy from **verified accepted legacy**, never using raw key IDs/secrets as metric labels.
9. **Cutoff:** apply the security policy revision, disable legacy credentials, invalidate caches, and verify every region/replica.
10. **Negative tests:** legacy-only, Basic-only, bad HMAC + valid legacy, mixed headers, path/body tampering, retired protocol, revoked key.
11. **Positive controls:** valid signed HMAC + fresh nonce → authentication accepted; missing authority → `403`.
12. **Anti-replay:** replay same nonce, run two-node concurrent replay, simulate nonce store outage with no fail-open.
13. **Gateway E2E:** sign public URI across rewrite, test spoofed forwarded headers and direct-to-service bypasses.
14. **Rollback drill:** roll back gateway/client for a compatibility bug while keeping legacy-rejection policy intact; restore an old backup and verify no token resurrection.
15. **Cleanup:** remove legacy code/dependencies/filters/configs/docs and audit all security chains and SDK fallbacks.
16. **Post-cutoff review:** monitor accepted legacy across an adequate schedule window and write runbooks for late clients.

### 20.2. Self-check questions

- Why does disabling `httpBasic()` in one `SecurityFilterChain` not prove Basic is retired system-wide?
- If an HMAC signature fails while a legacy API key is valid, should the controller ever be allowed to execute?
- Why can rising `401` legacy requests after cutoff be a **sign that policy is working properly**?
- After 14 days with zero legacy traffic, what is still missing before declaring all clients migrated?
- Why does HMAC request signing need exact body bytes and a URI canonical contract instead of parsed JSON?
- How could a revoked legacy token "come back to life" via replica caches or old backups?
- Why can a nonce store outage never be "worked around" by skipping anti-replay or trying Basic?
- When HTTP `403` spikes, should the team inspect authority/tenant policy or auto-retry the old scheme?
- How do you roll back a broken proxy config while keeping legacy-banning rules enforced?
- When a client sends both Basic and HMAC, how should the request be parsed/handled to prevent scheme confusion?

### 20.3. Completion criteria

A migration truly **retires the legacy scheme** when learners prove:

- Every protected route has a **transparent allowlist of permitted authentication schemes**, with no out-of-policy fallback.
- Previously valid legacy API keys/Basic credentials can no longer create principals at **either gateway or service** post-cutoff.
- Valid HMAC requests still undergo timestamp, atomic nonce, key rotation/state, and authorization checks; missing permissions still yield `403`.
- Mixed credentials, duplicate headers, and HMAC failures create no downgrade path to legacy.
- The signing contract stays consistent across clients, gateways, Servlet, and WebFlux, including canonical URI, signed headers, and exact body bytes.
- Legacy credentials and code are revoked/removed; backups, rollbacks, stale caches, and replicas cannot resurrect them.
- Accepted/rejected counts by scheme come from trusted telemetry while logs/metrics leak no shared secrets, signatures, or raw key IDs.
- Negative E2E tests cover gateway and direct service paths alongside canary HMAC positive controls.
- Unmigrated clients, nonce store outages, gateway mismatches, and rollout rollbacks all have **fail-closed runbooks**.

**Conclusion:** Retiring a legacy scheme is not just renaming a header or deleting a filter. It means **narrowing the set of requests the system is permitted to accept**, spanning clients and gateways through Spring Security, credential registries, key lifecycles, anti-replay, and authorization. A successful migration eliminates legacy authentication paths entirely, preserves HMAC guarantees over the canonical request, verifies enforcement post-cutoff, and never silently downgrades under operational failures.
