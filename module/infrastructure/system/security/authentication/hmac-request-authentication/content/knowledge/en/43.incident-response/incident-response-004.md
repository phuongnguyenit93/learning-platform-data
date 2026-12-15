# Signature bypass: detecting and responding to HMAC verification bypass incidents

## 1. Context and objectives

In the **Incident response** chapter, the **Signature bypass** lesson examines how to detect, contain, investigate, remediate, and prevent cases where an HTTP request **reaches a protected resource without passing mandatory HMAC signature verification**. This is a severe security incident: the system may be returning `2xx` and executing business logic for requests with no signature, an invalid signature, or no verification by a trusted component.

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, where client and server use a **shared secret** and a **canonical request** containing method, URI, headers, and/or body per signing contract. Proper authentication requires MAC verification, freshness via timestamp, anti-replay via nonce, key lifecycle management, proper propagation through gateways/proxies, and **separating authentication from authorization**.

When a signature bypass occurs, responders do not merely "fix the filter so 401 comes back". They must answer: since when could requests bypass the verifier, which routes and tenants were exposed, did any unauthorized transactions occur, what controls can keep the service safe immediately, how evidence is preserved, and how to prove post-remediation that no bypass paths remain.

**Lesson objectives:**

- Define bypass and distinguish it from signature mismatch, replay, key compromise, authorization bugs, and availability failures.
- Establish **security invariants**: only requests with valid MAC, valid key, and valid timestamp/nonce yield a principal; business permissions are checked afterward.
- Identify common bypass paths in Spring Security MVC/WebFlux, gateways, reverse proxies, route matchers, fail-open configurations, identity forwarding, and algorithm-switching logic.
- Design detection signals using audit events, metrics, traces, and business reconciliation **without logging shared secrets or raw signatures/bodies/canonical requests**.
- Execute the incident response lifecycle from triage, containment, evidence preservation, and scoping to eradication, recovery, and postmortem.
- Write regression tests proving unauthenticated requests cannot reach handlers/side effects through any deployed HTTP path.
- Make proportional credential rotation/revocation decisions without assuming every bypass means the shared secret was leaked.

**Note:** HTTP status examples, containment workflows, and source snippets are illustrative contracts for learning and defensive engineering; real incidents must follow your organization's incident procedures, legal policies, and operational boundaries.

## 2. What is a signature bypass, and what is it not?

A **signature bypass** exists when a request subject to mandatory HMAC authentication **is treated as authenticated** without valid proof that the entire mandatory verification process completed at a trusted point. A bypass can live in the server, gateway, business entry point, middleware, error handler, or trust boundary between two services.

### Distinguishing scenarios

| Phenomenon | What happens | Is it a signature bypass? |
| --- | --- | --- |
| Invalid HMAC tag, verifier rejects with 401 | No authenticated principal; handler does not run | **No**: the control is working. |
| Request has no signature yet protected API returns 201 and creates order | Handler executes without proving MAC | **Yes**, investigate the bypass path. |
| Valid tag but expired timestamp is still accepted | Freshness check skipped or broken | **Bypass of an HMAC verification condition**, specifically freshness; investigate as an incident. |
| Valid tag but replayed nonce still runs handler | Anti-replay skipped/fail-open | **Anti-replay bypass**, distinct from MAC mismatch. |
| Revoked key still accepted due to stale cache | Key lifecycle policy bypassed | **Credential policy bypass**, potentially equally severe. |
| Valid request signed by attacker using leaked shared secret | Server verified MAC properly but credential was stolen | **Credential compromise**, not necessarily a technical bypass; handle incident and rotation. |
| Valid HMAC, principal lacks `orders:write` yet still creates order | Authorization skipped | **Authorization bypass**, not identical to signature bypass. |
| Endpoint returns 403 after valid MAC due to missing permission | Authentication passed; authorization denied | **No**: correct behavior. |
| Gateway authenticates before rewrite and backend trusts mTLS-protected assertion | Backend does not recompute MAC but has trusted auth proof | **Not necessarily a bypass** if architecture/trust boundary is properly proven. |
| Gateway passes client-sent `X-Authenticated-Client` without verifying | Backend trusts unauthenticated identity | **Yes**: bypass via forged identity assertion. |
| Replay store times out, API fails closed with 503 | Business logic halted when anti-replay cannot be assured | **No**: defensive control working. |
| Public health-check exempt from HMAC by policy | Route is genuinely public and holds no sensitive data/privileges | **No**, if exemption is approved and cannot extend to protected routes. |

A `2xx` response does not by itself prove bypass because public endpoints exist and a gateway may have verified. Conversely, a `401` response **does not** prove all routes are protected if an alias path, another HTTP method, or direct backend access can still reach the handler.

### Invariants to uphold

For every request to a protected business endpoint:

1. There is exactly one **authoritative authentication decision** (or a verified identity assertion from an authorized verifier).
2. Credentials are looked up within the right client/tenant/key ID scope; the key is neither revoked nor expired and the suite is allowed.
3. Canonical bytes accurately reflect method, URI, signed headers/body per contract; MAC is compared against a strictly decoded tag.
4. Timestamp is signed and within window; signed nonce has never been used in the relevant namespace.
5. Nonce is reserved **atomically** in a shared store; store failure leads to **fail closed** when anti-replay is mandatory.
6. Only after these checks is an authenticated principal created; never promote `X-Client-Id` into identity.
7. Authorization enforces server-side authorities/scopes after authentication and before any side effects.
8. Any route outside approved public policy cannot be bypassed via alternate paths, URL rewrites, proxy headers, filter registration, or protocol/algorithm fallback.

Invariants must be expressed as **tests** and **telemetry**, not just promises in documentation.

## 3. Threat model and data flow

```mermaid
flowchart TD
    C["HTTP client / caller"] --> G["TLS gateway, WAF, route rewrite"]
    G --> S["Spring Security filter / WebFilter"]
    S --> P{"Protected route?"}
    P -->|Yes| K["Scoped key lookup + key state"]
    K --> M["Canonicalize + HMAC compare"]
    M --> T["Timestamp/freshness check"]
    T --> N["Atomic nonce replay guard"]
    N --> A["Authenticated principal"]
    A --> Z["Authorization"]
    Z --> H["Business handler/side effect"]
    P -->|Public allowlist| U["Approved public handler"]

    G -. "Trust-boundary risk: forwarded identity" .-> A
    P -. "Route-matcher risk: wrong public mapping" .-> H
    N -. "Fail-open risk on store timeout" .-> H
```

Dotted lines are **points requiring control**, not permitted flows. If the gateway is the authoritative verifier, the key/HMAC/nonce block may reside at the gateway; the backend must authenticate the gateway and assertion before trusting identity. If multiple verification points exist, clarify which makes the final decision and how to prevent only one node from deploying a new policy.

### Common bypass sources

| Category | Failure mode | Signal to investigate |
| --- | --- | --- |
| Route matcher | Public pattern covers protected route, or new route sits outside HMAC chain | New/alias endpoint succeeds without auth events. |
| Security chain order | Custom filter does not run, runs out of order, or another chain matches request | Security debug shows chain lacks verifier; handler runs without verified principal. |
| Exception/failure handler | Error turned into success/fallback principal | Key/replay store errors coincide with unusual 2xx spike. |
| Feature flag/test bypass | "Skip HMAC" flag left enabled, wrong development config used | Requests accepted when feature/config changes. |
| Gateway assertion | Backend trusts `X-Authenticated-Client`, `X-User`, or client-sent forwarded headers | Bypass occurs only when calling backend directly/via another hop. |
| Canonicalization/parser mismatch | Gateway and backend interpret method, path/query/headers differently | Request signed under one meaning while handler executes another. |
| Key selection / algorithm agility | Verifier tries all keys/suites, falls back, or skips revoked check | Request assigned wrong-scope identity, legacy suite accepted out of policy. |
| Replay guard | Local nonce store, check-then-set, fail-open timeout, short TTL | Same signed request causes multiple side effects. |
| Body verification | Handler receives different bytes than signed, wrong cache/decorator | MAC checked on payload A while handler consumes payload B. |
| Reactive execution | Improper flow subscription, reactive context lost, handler runs before verify finishes | Intermittent bypass under concurrency/cancellation/retries. |
| Observability | Misconfigured or disabled logs/metrics hide bypass | Many business successes without corresponding auth evidence. |

Do not treat a single indicator as conclusive proof; for example, more handler successes than verifier successes could result from **gateway verification before backend**, aggregation windows, retries, or dropped metrics. Cross-check architecture and authoritative data sources.

## 4. Signals triggering the incident response process

The following signals warrant rapid verification and triage within system scope:

- A request **with no signature / invalid signature** reaches a protected handler and causes a side effect during an authorized probe.
- Business audits succeed without authentication decision trails, when architecture requires per-request decisions.
- Any request using a `REVOKED` key is accepted beyond the published revocation staleness bound.
- The same signed nonce triggers multiple side-effect operations despite being within the anti-replay window.
- After a gateway/Spring Security rollout, `accepted` requests spike abnormally while `hmac.signature.verifications` drops, or 401s drop disproportionately while traffic/routes are unchanged.
- A protected route returns `2xx` when hitting the backend directly while blocked through the gateway.
- Replay store or credential store errors rise without a corresponding fail-closed drop in successful requests.
- Successful responses from a service show identity taken directly from self-declared `X-Client-Id`/headers rather than a verified principal.
- An API path uses `permitAll`, a misconfigured security matcher, or is bypassed by overly broad maintenance/health-check routes.

### First triage question

**Is there evidence a request requiring HMAC was actually accepted without proper verification?** If not yet confirmed, classify as *suspected bypass* and protect the path while investigating. If unsigned requests already executed side effects, activate response as a critical authentication incident.

A triage workflow should record:

1. Endpoint and HTTP method, gateway/ingress, backend service, deployment version.
2. Detection time and earliest possible affected time window.
3. Outcome evidence: HTTP status, business transaction ID, verification state, authentication/authorization decisions.
4. Source reliability: trusted proxy logs, internal telemetry, or external caller report.
5. Route/tenant/principal/key state scope, including direct-backend paths and alternate aliases.
6. Is there evidence of credential leak or solely bypass logic? Both paths relate but require different measures.
7. Can the incident be contained immediately by pausing the endpoint, updating gateway policy, or safely rolling back?

Do not wait for a complete request list before blocking a **proven bypass path**. Likewise, do not remediate by disabling logging/audits, as that destroys evidence during a critical window.

## 5. Roles, severity, and coordination principles

Incident response requires clear ownership:

| Role | Responsibility |
| --- | --- |
| Incident commander | Prioritization, containment scope, and recovery pacing; maintains decision log. |
| Security/on-call | Verifies bypass signals, safely collects evidence, evaluates abuse and key compromise. |
| API/backend owner | Inspects `SecurityFilterChain`, authentication providers, handler side effects, routes/policies. |
| Gateway/platform owner | Inspects TLS, WAF/ingress, route rewrites, trusted forwarded headers, direct-backend blocking. |
| Credential/secret owner | Evaluates key scopes, caches, rotates/revokes if needed, restricts related permissions. |
| Data/business owner | Quantifies unauthorized actions, affected data, business rollback where appropriate. |
| Communications/compliance | Executes notifications, record keeping, or legal obligations per organizational policy. |

**Classify severity** by impact and exploitability, not solely by 401 log counts. A bypass on a non-sensitive health-read route differs from a bypass on money transfer, privilege granting, or account modification APIs. Evaluate **achievable permissions, accessible data, mutated transaction states, and exposure duration**.

A crucial practical principle: **evidence preservation and containment run in parallel**. Do not delay safe isolation to gather extra logs, yet avoid deleting records/credentials/configs before capturing investigative copies and storing them under access control.

## 6. Phased response workflow

```mermaid
flowchart TD
    D["Detection / report"] --> T["Triage: verify auth bypass"]
    T --> C["Containment: block bypass path, fail closed"]
    C --> E["Preserve evidence + scope impact"]
    E --> R["Root cause + eradication"]
    R --> V["Regression tests + independent verification"]
    V --> G{"Security invariants PASS?"}
    G -->|No| C
    G -->|Yes| P["Controlled recovery + observation"]
    P --> L["Post-incident review + prevention"]
```

Each phase can iterate as new evidence emerges. Never use "HTTP 2xx is back" as the sole recovery criterion; an API can be fast and available while continuing to bypass HMAC.

### 6.1. Detection and confirmation

- Intake reports from on-call, partners, audits, or authorized tests.
- Confirm which endpoints actually **must require HMAC** per official policy, avoiding confusion with public routes.
- Run a **controlled test in a safe environment** proving protected handlers are not invoked for unsigned/tampered requests; if production is affected, prefer authorized canary/test fixtures rather than generating real side effects.
- Compare authentication events and downstream business events by **trusted system-generated request ID**; never rely on self-declared client IDs.
- Inspect the actually deployed configuration, not only repository code: routes, filter chains, feature flags, proxy trust boundaries.

### 6.2. Containment

The goal is stopping unauthorized execution **even before knowing the exact root cause**:

1. Temporarily block sensitive routes/operations at a trusted point that **truly covers** all entry paths, or temporarily disable the operation per operational procedure.
2. Require authentication by default on protected endpoints; never switch to `permitAll` because clients are seeing 401s.
3. Block direct-backend paths outside the gateway, restrict ingress, and trust identity assertions only over authenticated service channels (e.g., mTLS with proper policy).
4. If a `skipSignatureVerification` or dev bypass flag is enabled, disable the flag **with verification** and confirm all nodes share the policy.
5. If nonce/credential stores are unavailable, ensure fail closed; apply edge quotas/rate limits as an extra layer, not a replacement for HMAC.
6. Consider rolling back config/software to a verified safe version; ensure rollback **does not resurrect revoked keys or banned legacy suites**.
7. If invariants cannot be guaranteed, prefer **controlled rejection** for protected actions over continuing to process unverified requests.

Rate limiting, CAPTCHA, WAF, or IP allowlists can reduce risk but **do not replace MAC and authorization**, especially in B2B systems with shared IPs/NAT. Do not consider a single gateway rule sufficient if the backend remains directly reachable.

### 6.3. Evidence preservation

Record under access control:

- UTC timestamps, incident ID, artifact versions, deployment/config hashes/IDs, feature flag states, key lifecycle metadata, route matching, and topology.
- Redacted **sensitive-data-minimized** audit events, access logs, request correlation IDs, transaction ID lists, and business outcomes.
- Gateway/filter/permission config snapshots at incident time per admin rights; per-node/region change states.
- Credential states (active/verify-only/revoked), **without copying shared secrets into tickets**.
- Nonce store health, timeout/eviction/TTL metrics, and concurrency evidence if relevant.
- Timeline of detector, notifications, containment changes, confirmation tests, and recovery.

Maintain chain of custody per policy: source, timestamp, accessor, read permissions, version/snapshot, and retention period. If current logs contain raw bodies/signatures/secrets, restrict access and handle as a **related sensitive-data incident** without spreading them across chat/issue trackers.

### 6.4. Scoping and impact

Proper scoping does not stop at one URL:

- How many **HTTP methods, route aliases, prefixes, query variants, hosts, and ingresses** reach the same handler?
- Do all instances/pods/nodes have the same security chain, policy, and version?
- Which clients/tenants could reach protected functionality, and which principals could be impersonated?
- Which data operations, transactions, permission grants, or exports occurred during the exposure window?
- Does authentication occur at the gateway before rewrite or at the backend, and are assertions verified by the backend?
- Can asynchronous retries/batches/events continue producing side effects after containment?
- Is a separate **key compromise** analysis needed if secrets also appeared in logs or credential stores show signs of compromise?

Impact scoping must state **evidence bounds and confidence levels**. Do not write "no unauthorized access" merely because raw requests weren't found: missing telemetry may itself be part of the incident.

### 6.5. Remediation and recovery

Fix the root cause at the security decision point, not just with a temporary rule at one hop. After fixing:

- Run regressions across every protected route/method and every HTTP entry point.
- Verify unsigned/tampered/expired/replayed/revoked requests do not reach handlers and cause no side effects.
- Verify valid requests with fresh nonces succeed and authorization behaves properly.
- Re-run through TLS gateway/proxy, direct-backend routes (if any path exists), and multi-node replay.
- Confirm key/replay store error paths all fail closed.
- Deploy via canary or staged rollout with monitoring, rollback guards, and owner approval.
- Keep containment active until all verification points are proven safe; never rely on a single passing node.

## 7. Bypass in Spring MVC: route matchers and filter chains

A common cause is **route protection not covering the actual execution path**. Spring Security can have multiple `SecurityFilterChain` beans with distinct `securityMatcher` or `requestMatchers`, each carrying its own policy. The first matching chain in configuration order wins; a new route or post-proxy-rewrite path may miss the intended HMAC chain.

### 7.1. Checks to perform

- Protected routes are **explicitly declared**, including methods, path aliases, API versions, and context paths.
- No broader public/`permitAll` chain accidentally matches a protected route before the HMAC chain.
- The HMAC filter is present in the actually selected chain and positioned appropriately for authentication exception handling.
- Handlers never trust `X-Client-Id` or "authenticated" headers before MAC succeeds.
- `AuthenticationEntryPoint`/failure handlers are not overridden to return success on verifier errors.
- Deny-by-default covers routes not intentionally public, with new route policies reviewed.
- After authentication, `AuthorizationFilter`/method security enforces business authorities/scopes.

**Conceptual configuration** example for a narrow public policy, protected routes, and default deny (must integrate a real HMAC verifier in `SecurityFilterChain`):

```java
@Bean
SecurityFilterChain apiSecurity(
        HttpSecurity http,
        HmacAuthenticationFilter hmacFilter) throws Exception {

    http
        .csrf(csrf -> csrf.disable()) // Only for stateless APIs with fitting threat model.
        .sessionManagement(sm -> sm.sessionCreationPolicy(
            SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/health/live").permitAll()
            .requestMatchers("/api/partner/**").authenticated()
            .anyRequest().denyAll())
        .addFilterBefore(hmacFilter, AuthorizationFilter.class);

    return http.build();
}
```

**Technical note:** This example is a skeleton for a single chain. `HmacAuthenticationFilter` must be written to reject requests lacking valid MACs, create `Authentication` **only after all checks**, and avoid executing out-of-scope without proper classification. `permitAll()` is an authorization policy and **does not automatically skip custom filters**; if the filter lacks proper public-route exclusion, health endpoints might wrongly demand HMAC. Conversely, if the filter skips everything not starting with `/api/partner/`, test that it leaves no gap on alias routes/other handlers.

With multiple filter chains, use unit/integration tests to verify which chain matches real requests. `addFilterBefore(..., AuthorizationFilter.class)` defines ordering relative to `AuthorizationFilter`, **not a guarantee** that exceptions are caught by `ExceptionTranslationFilter` in all setups; verify actual ordering and failure handlers/`AuthenticationEntryPoint`.

### 7.2. Do not treat every `SecurityContext` as proof of HMAC

A request may carry an authentication object from a session, basic auth, or another filter. On a route requiring **specifically HMAC**, plain `authenticated()` may pass a principal from another mechanism if the chain allows multiple authentication mechanisms.

To be certain:

- Enforce **required authentication scheme** on protected routes, or use authorization policies/checks bound to an `HmacVerifiedAuthentication` created by the trusted verifier.
- Do not trust any `Authentication` with `isAuthenticated=true` if its source and assurance level do not fit the route.
- Build principals only from verified key records; never derive authorities from client bodies/headers.
- When multiple authentication mechanisms coexist, test that bearer/session/basic credentials **cannot** substitute for HMAC on routes with mandatory request signing.

This is a subtle failure mode: the MAC verifier might not fail, yet another filter created a principal so `AuthorizationFilter` sees "authenticated" and lets it through.

## 8. Bypass in Spring WebFlux: asynchronous boundaries

In Spring WebFlux, authentication flows through `SecurityWebFilterChain`, `AuthenticationWebFilter` or custom `WebFilter`, Reactor Context, and `Flux<DataBuffer>`. A bypass can occur from miscomposed reactive logic: the handler branch runs even when the verifier emits empty/error, a side effect runs before the verification `Mono` completes, or the principal is read from an improperly scoped context.

### Reactive invariants

1. Subscribe and proceed downstream **only after** `verifyHmac(...)` emits a valid result.
2. Never use `switchIfEmpty(chain.filter(exchange))` to turn "no authenticated principal" into "allow through" on a protected route.
3. Never `onErrorResume(... -> chain.filter(exchange))` for MAC, key store, or replay store errors.
4. When the verifier must read the body, use a bounded body buffer/decorator so downstream reads **the exact signed bytes**; never let handlers run on unverified payloads.
5. Never `block()` on the event loop when querying Redis/key stores; if dependencies time out, fail closed.
6. Security identity travels via `ReactiveSecurityContextHolder`/Reactor Context—do not assume MVC's ThreadLocal `SecurityContextHolder` works in reactive pipelines.
7. Cancellation/retry/resubscribe paths must not forge authenticated results or reserve nonces repeatedly and trigger policy-violating side effects.

A defensive logic pattern in pseudocode:

```java
Mono<Void> authenticateThenContinue(
        ServerWebExchange exchange,
        WebFilterChain chain) {

    return verifier.verify(exchange)
        .switchIfEmpty(Mono.error(
            new BadCredentialsException("HMAC required")))
        .flatMap(verifiedPrincipal ->
            chain.filter(exchange)
                .contextWrite(
                    ReactiveSecurityContextHolder.withAuthentication(
                        verifiedPrincipal.toAuthentication())))
        .onErrorMap(ReplayStoreException.class,
            cause -> new ServiceUnavailableException(
                "Authentication dependency unavailable"));
}
```

This is **architectural pseudocode**, omitting body decorators, error response mapping, security filter ordering, and imports. `verifiedPrincipal` is emitted **only after MAC, freshness, nonce, and key state all succeed**. Never convert exceptions into success, and never set a principal before `verify` completes.

A standalone `WebTestClient.bindToController(...)` test may **bypass `SecurityWebFilterChain`**; use an application context with Spring Security or a real server. During investigation, inspect the **actual pipeline** rather than only reading a single `WebFilter`'s source code.

## 9. Gateways and identity assertions: a very dangerous bypass vector

When a gateway verifies HMAC at the edge and forwards authenticated requests to the backend, the backend may skip recomputing HMAC. This is valid **only if** the backend proves the identity assertion was genuinely created by a trusted gateway and properly bound to the request/policy.

### Risks

- Gateway passes through a caller-supplied `X-Authenticated-Client` header.
- Backend has direct public access bypassing ingress.
- Another proxy route forwards requests to the backend without invoking the HMAC verifier.
- One gateway verifies V2 while another does not verify, yet both attach identity headers.
- Client-controlled forwarded URI/Host selects auth policy or canonical bytes.
- Lack of gateway-to-backend authentication lets network clients spoof assertions.

### Proper trust boundaries

An architecture can choose:

- **Backend verifies:** backend verifies HMAC and anti-replay itself, trusting no unsigned identity headers.
- **Gateway verifies:** edge verifies MAC/timestamp/nonce and issues a strictly bound assertion; backend accepts connections only from authenticated gateways (e.g., mTLS with service-to-service authorization), validates assertions, and blocks direct bypass.
- **Multi-layer verification:** define the authoritative source so an unauthenticated layer cannot override another layer's decision.

```mermaid
flowchart LR
    C["Untrusted client"] --> E["Trusted gateway: HMAC + replay"]
    E -->|"mTLS + protected assertion"| B["Backend validates gateway identity/assertion"]
    B --> Z["Authorization"]
    Z --> H["Handler"]
    C -. "Direct access must be denied" .-> B
```

There is no "just add `proxy_set_header X-Authenticated-Client ...` and it's safe" recipe. The gateway must strip untrusted identity/forwarded headers before setting its own; the backend must authenticate the origin rather than unconditionally trusting a header string. With HTTP/2 and HTTP/1.1 differences around `Host`/`:authority` and path rewrites, test the canonical target at the **authoritative verification point**.

## 10. Fail-open and error semantics

A particularly important bug to investigate is exception-handling code that "lets requests through" to favor availability:

```java
// WRONG: replay-store errors turned into success.
try {
    nonceStore.reserve(nonceKey);
} catch (RuntimeException ignored) {
    // No proof the nonce is fresh.
}
return createAuthenticatedPrincipal();
```

For APIs requiring replay protection, the right behavior is **do not authenticate** when nonce freshness cannot be verified. Return an infrastructure error like `503` per API contract, log internal reason `REPLAY_STORE_UNAVAILABLE`, and trigger alerts.

| Cause | Correct behavior | Classification |
| --- | --- | --- |
| Missing tag/malformed MAC format | Reject authentication, no handler | e.g., `401` or `400` for syntax errors per contract. |
| MAC mismatch | Reject authentication, no handler | `401` with appropriate custom scheme and challenge policy. |
| Expired/future timestamp or nonce replay | Reject authentication, no handler | `401`, distinct internal reason. |
| Revoked, expired, or wrong-scope key | Reject authentication, no handler | `401`, without disclosing whether the key exists. |
| Credential store/replay store failure | **Fail closed**, no default principal | Infrastructure error, e.g., `503`. |
| Valid HMAC but missing authority | Authentication passes; authorization denies | `403`, not bad MAC. |
| Request body exceeds limit | Bound resources, no OOM | `413` per contract. |
| Gateway rate limit | Reject before verifier | `429` per policy; do not assume HMAC mismatch. |

`401` entails `WWW-Authenticate` requirements in HTTP authentication semantics. If an API uses `X-*` headers instead of a standard HTTP scheme, design challenges/documentation appropriately; do not treat table statuses as identical mandatory codes across all products.

A bypass may trigger only on **exception branches**. Testing only valid requests and wrong tags is insufficient; actively simulate **Redis timeouts, key lookup exceptions, body decoder exceptions, and invalid algorithm versions** to confirm safe error responses and stopped handlers.

## 11. Algorithm agility and fallback bypass paths

When upgrading HMAC-SHA256 to another suite, V1/V2 may coexist. If a verifier tries every algorithm, key, or canonicalization variant until a tag matches, authentication can escape client/tenant policy bounds.

**Safe design:**

1. Requests declare `suite/version` explicitly per a restricted grammar.
2. Server resolves allowed suites from an **allowlist** per endpoint/client/credential/time, never trusting any `X-Client-Capabilities` as selection authority.
3. Suite identity is inside the canonical request and MAC-protected.
4. Look up credentials scoped to tenant/client; key metadata binds allowed suites and revoked/verify-only states.
5. Verify **one** declared suite; never fall back on 401, 403, timeout, or gateway errors.
6. Old versions are accepted only within **policy-approved periods**, never extended merely because a client hasn't upgraded.

A client signing a valid HMAC with a leaked secret can still forge requests; **that is credential compromise**, not an "insufficiently long algorithm" bug. Merely changing HMAC-SHA256 to HMAC-SHA512 while continuing to use the exposed secret does not resolve forgery risk.

## 12. Evidence: building timelines without logging secrets

A frequent demand during incidents is turning on verbose debug logging and printing canonical requests/signatures to compare. This **can worsen the incident**, because canonical strings contain URIs/queries, signed headers, and body hashes; logs may capture tokens, PII, customer data, or replay material. Shared secrets leaked to logs also let attackers forge new signatures.

### Safe event schema

```json
{
  "event": "hmac.authentication",
  "schema_version": 1,
  "request_id": "f18aeaf9a23b4950959fdb24ca46e824",
  "route_id": "partner_orders_create",
  "decision": "REJECTED",
  "reason": "SIGNATURE_INVALID",
  "verification_point": "backend",
  "canonical_version": "HMAC-V1",
  "http_status": 401,
  "duration_ms": 7
}
```

For `ACCEPTED` decisions, if audited, log the same schema with a decision identifier linking to business events. **Do not** log shared secrets, `X-Signature`, expected MAC, raw nonces, full canonical strings, raw bodies, query tokens, full headers, or exceptions containing payloads.

`request_id` is generated/normalized by a trusted system at ingress. `route_id` and `canonical_version` come from server-defined finite lists, never copied from attacker-controlled raw inputs.

### Reconstructing event chains

```text
gateway request_received    request_id=R1 route=partner_orders_create
hmac authentication         request_id=R1 decision=REJECTED
authorization               request_id=R1 not_evaluated
business_side_effect        request_id=R1 none
```

Seeing a business side effect linked to `R1` without an accepted authentication decision is an **investigation signal**, not conclusive alone if architecture verifies at the gateway or event logging drops/samples. Cross-check authoritative audit sources and data collection gaps.

### Source correlation table

| Evidence | What it verifies | Limitations |
| --- | --- | --- |
| Gateway HTTP access logs | Ingress, response status, route, and upstream | Does not prove MAC was verified without verifier events. |
| HMAC verify metrics | Match/mismatch rates, key state or reason enums | Aggregated; not tied directly to individual transactions. |
| Authentication audit | Decisions by request ID/route | Must ensure timely emission and no out-of-policy sampling. |
| Authorization audit | Authority/scope checks after principal | Does not substitute for MAC verification existence. |
| Business audit/transaction ledger | Executed side effects, involved user/client, times | May require investigating permissions and identity origin. |
| Deployment/config history | When routes/filters/flags changed | Current version does not prove all past nodes matched. |
| Replay store metrics | Duplicate/error nonce reservations, timeouts, evictions | Does not confirm individual nonce states unless audited per policy. |
| Security tests/synthetic traffic | Reproduces behavior with test secret/tenant | Proves only the observed test topology and configuration. |

Never put raw canary tests or logs containing real secrets into public issues/tickets. If sensitive log copies are needed for investigation, handle them in an authorized investigative store with chain of custody.

## 13. When must shared secrets be rotated or revoked?

A bypass can happen **without anyone knowing the secret**: for instance, a filter failed to run. In that case, rotating secrets alone may **fail to block the bypass**. Conversely, if the secret was exposed or attackers could use a real credential to sign valid requests, rotation/revocation becomes critical.

### Decision matrix

| Evidence | Priority decision |
| --- | --- |
| Protected route set to `permitAll` or filter bypassed, no key leak seen | Block route/restore verifier first; analyze transactions and consider restricting clients. Global rotation alone won't fix the root cause. |
| Shared secret appears in uncontrolled logs/tickets/exports | Isolate logs, revoke/rotate affected credentials, audit access and copies, check key caches. |
| Revoked key still authenticates due to stale cache | Fix key-state validation/invalidation, enforce revocation; apply immediate containment. |
| Key belonging to tenant B authenticates as tenant A | Fix tenant isolation, assess permissions and reissue keys if compromise risked; test scopes. |
| Bypass via forged gateway identity header | Block direct access, authenticate gateway assertions; HMAC rotation alone may be insufficient. |
| Replay abuse with valid signatures | Fix nonce store/TTL/atomicity; rotate if secret leak evidenced or policy demands. |
| Out-of-policy algorithm downgrade | Block disallowed suites, fix verifier policy and key bindings; rotate if credentials affected. |

**Do not lump every incident into "rotate all keys".** That can cause major disruption while leaving logic bugs intact. Base decisions on credential exposure, blast radius, and revocation SLAs. Once key exposure is evidenced, **never treat timestamp/nonce as sufficient remediation**: an attacker knowing the secret can sign fresh requests with fresh nonces.

## 14. Technical containment must not open another bypass

Some "emergency fixes" easily widen incidents:

| Uncontrolled action | Why dangerous | Safe alternative |
| --- | --- | --- |
| Removing HMAC from route to stop client 401s | Turns incident into official bypass | Controlled route block, fix verifier, or roll back to safe version. |
| Allowing requests when Redis/key store times out | Drops anti-replay/credential checks right when dependencies weaken | Fail closed, alert outage, recover dependency. |
| Temporarily adding `permitAll("/api/**")` | Disables authorization across all matching endpoints | Narrow public allowlist, security rule review, and route matrix tests. |
| Trusting client-sent `X-Authenticated-Client` to cut latency | Allows identity spoofing without MAC | Assertions only from authenticated gateway bound to request. |
| Skipping revoked-key checks because caches lag | Continues accepting revoked credentials | Bound cache staleness, invalidate/fetch properly, fail closed when uncertain. |
| Falling back across all HMAC suites/secrets | Can bypass policy, spike CPU, and create oracles | Pin suites and allowed keys by credential state. |
| Enabling full request logging in production | Leaks secrets, bodies, signatures/nonces, or PII | Golden vectors, finite reason enums, stage metrics, and sanitized tracing. |
| Fixing only one gateway node | Load balancer still routes traffic through bypassable nodes | Prove every region/node/entry point enforces policy. |
| Rolling back entire credential policy | May reopen revoked keys/legacy suites | Separate code rollback from security policy and test impact. |

During an incident, **containment's goal is not "keep every request succeeding"**. When authentication cannot be assured, controlled denial of sensitive operations may be the safe choice requiring owner approval.

## 15. Regression testing: proving no bypass remains

Meaningful tests must verify **both response and side effects**. Asserting only 401 misses cases where a request created a record before an error handler altered the status.

### Core regression matrix

| Test | Fixture | Required assertion |
| --- | --- | --- |
| Missing signature | Protected request missing HMAC headers | Auth rejected; no principal, no side effect. |
| Altered signature | Syntactically valid tag with wrong MAC | `401` per contract; handler does not run. |
| Body altered after signing | Sign body A, send body B, keep signature A | MAC mismatch; no side effect. |
| Altered signed path/query/method | Tag from request A sent to route B still reaches verifier | Rejected for right reason; no routing bypass. |
| Validly signed expired timestamp | Use test signer with old timestamp, `Clock.fixed` | Rejected for freshness, not confused with MAC mismatch. |
| Used nonce | Resend identical signed request | Subsequent rejected; no duplicate business execution. |
| Multi-node concurrent replay | Two same-nonce requests nearly simultaneously via shared store | At most one passes guard. |
| Store unavailable | Simulate Redis/key store failure after valid MAC | Fail closed, no authenticated principal/handler. |
| Revoked key | Valid MAC under revoked old secret | Rejected on key state, not just testing bad tags. |
| Cross-tenant credential | Claim tenant A, sign with credential B | Principal A not created. |
| Invalid algorithm/version | Missing, unknown, duplicate, downgraded header | No fallback or skipped verify. |
| Principal from other mechanism | Session/bearer authenticated on HMAC-required route | Must not substitute for HMAC assurance when mandatory. |
| Authorization fail | Valid MAC/time/nonce but missing authority | `403`; no side effect. |
| Gateway identity spoof | Client sets assertion header directly | Stripped/ignored, direct backend does not bypass. |
| Path alias/encoded target | Every route variant accepted by gateway | Protected policy still applies. |
| Large body/client cancel | Oversized input or incomplete body | No handler, no buffer leak/OOM. |
| Single node with stale config | Canary traffic across every node/region | No node accepts unverified requests. |

### 15.1. Java: unit test core "principal only after verify"

A defensive pattern has the verifier return a **verified result type**, and the orchestrator builds principals solely from that type. `VerifiedHmacRequest` must be created by trusted code after all mandatory checks pass; do not expose a public constructor letting arbitrary paths forge success results.

```java
// Architectural pseudocode, not built-in Spring APIs.
final class HmacAuthenticationService {
    private final HmacVerifier verifier;

    HmacAuthenticationService(HmacVerifier verifier) {
        this.verifier = verifier;
    }

    Authentication authenticate(SignedRequest request) {
        // verify() must fail closed if:
        // - MAC invalid/missing; key revoked; timestamp invalid;
        // - duplicate nonce; replay store unavailable.
        VerifiedHmacRequest verified = verifier.verify(request);

        // Pull identity and authorities only from server-side source
        // bound to the verified key.
        return new HmacAuthenticatedToken(
            verified.clientId(),
            verified.authorities()
        );
    }
}
```

`HmacVerifier`, `SignedRequest`, `VerifiedHmacRequest`, and `HmacAuthenticatedToken` are application-defined types. Crucially, there must be **no** "catch and create anonymous-but-authenticated user" or "if signature empty, trust `X-Client-Id`" branch.

Unit test using Mockito:

```java
@Test
void missingSignatureNeverProducesAuthentication() {
    SignedRequest unsigned = fixtures.unsignedPartnerRequest();

    when(verifier.verify(unsigned))
        .thenThrow(new BadCredentialsException("HMAC required"));

    assertThrows(BadCredentialsException.class,
        () -> service.authenticate(unsigned));

    verify(verifier).verify(unsigned);
    // Neither token factory nor business handler invoked on error path.
}
```

This tests the orchestration layer inside a fixture. It **does not replace** integration tests of the real `SecurityFilterChain`, as the service can be safe while the filter is misconfigured for a route.

### 15.2. Spring MVC: MockMvc full security chain

```java
@SpringBootTest
@AutoConfigureMockMvc
class HmacBypassRegressionMvcTest {
    @Autowired MockMvc mvc;
    @SpyBean OrderService orderService; // Annotation varies by Spring Boot version.

    @Test
    void unsignedOrderIsRejectedWithoutSideEffect()
            throws Exception {

        mvc.perform(post("/api/partner/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"orderId\":\"test-only\"}"))
            .andExpect(status().isUnauthorized());

        verify(orderService, never()).create(any());
    }
}
```

**Conditions:** test configuration must include the real HMAC `SecurityFilterChain`, exact route scope, no mocked principal, and a service spy matching the Spring Boot version (e.g., corresponding supported annotation). If another route/policy returns 404/403 before reaching the verifier, asserting status alone does not prove HMAC ran. Add probe assertions or safe `MISSING_SIGNATURE`/verification event checks to confirm the path.

Do not use `@WithMockUser` in tests proving HMAC: it fabricates a principal and can mask bypass bugs. That helper is fine for **authorization** tests, not signature verification.

### 15.3. WebFlux: WebTestClient with real security chain

```java
webTestClient.post()
    .uri("/api/partner/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue("{\"orderId\":\"test-only\"}")
    .exchange()
    .expectStatus().isUnauthorized();

// Pair with test spy or database assertion:
// no order is created when signature is missing.
```

Use `WebTestClient` bound to an application context with `SecurityWebFilterChain` or a live HTTP server; standalone `bindToController` can skip HMAC security filters. In WebFlux, also test event cancellation, body replay/caching, and authentication context propagation.

### 15.4. Gateway end-to-end and multi-node

Use an authorized environment with test fixtures:

1. Sign a valid request using an **independent** signer and fake secret, testing via the public gateway with real host/TLS.
2. Hit the same route with wrong/missing tag, expired timestamp, replay, and revoked key; assert side effects are blocked.
3. Test route aliases, path rewriting, query encoding, duplicate signed headers, and untrusted forwarded metadata.
4. Probe direct-backend paths normal clients **are not allowed to reach**, ensuring they are blocked at network/auth boundaries or still strictly verified.
5. Send the same nonce to two verifier nodes nearly concurrently, asserting at-most-one success via shared replay store.
6. Simulate key/replay store timeouts in a lab to confirm every node fails closed.
7. Test across all supported ingresses/client languages/suites; never rely solely on a Java implementation sharing the server's canonicalizer.

Do not flood production with destructive requests to "prove bypass"; use canary fixtures and an approved test plan.

## 16. Observability and early alerts to detect bypasses

Metrics reflecting HMAC activity:

| Meter/source | Meaning | What to watch |
| --- | --- | --- |
| `hmac.authentication.requests` | Total `accepted/rejected/error` outcomes by route/reason | Can drop to zero if filter is completely bypassed. |
| `hmac.signature.verifications` | `match/mismatch` during actual MAC comparisons | 401s from missing headers/keys/timestamps may not count here. |
| `hmac.replay.reservations` | New/duplicate/store error nonces | Do not store raw nonces as labels. |
| `hmac.authorization.decisions` | Access allowed/denied after authentication | Distinguishes authorization bypass from MAC failure. |
| Protected business events | Side effects and origin identity | Must correlate auth decision at proper verification point. |
| Gateway protected route counters | Requests traversing edge/routes | Do not infer verifier ran merely from gateway HTTP status. |
| Replay/key store health | RTT, timeouts, evictions, key cache state | Detects fail-open or stale revocations. |
| Deployment/config audit | Versions, rule/flag changes | Finds time boundaries of impact. |

### Reconciliation alerting principles

One indicator can be **protected handler starts with fewer valid auth decisions than expected** in the same scope/window. However, never simply subtract two counters and jump to conclusions: authentication may happen at the gateway, one request may retry, one auth decision may yield multiple business events, metrics may be sampled, or windows may skew.

A more reliable approach:

- Every protected business operation carries a **trusted request ID** and a `verification_decision_id` or verified context assertion per architecture.
- Audit emits safe accepted/rejected events at the verifier and logs matching references at business execution.
- Run authorized **synthetic negative canaries** in suitable environments, expecting rejection and zero side effects.
- Alert on **route ID and finite error reason enums**, never arbitrary raw headers, signatures, nonces, key IDs, or client IDs.
- Alert on deployment drift when any gateway/node lacks the minimum policy or runs a mismatched verifier version.

### Illustrative PromQL queries

With appropriate counters in Prometheus:

```promql
sum by (route) (
  rate(hmac_authentication_requests_total{
    outcome="accepted"
  }[5m])
)
```

Correlate real verification activity:

```promql
sum by (route, result) (
  rate(hmac_signature_verifications_total[5m])
)
```

And replay store errors:

```promql
sum by (route) (
  increase(hmac_replay_store_errors_total[5m])
)
```

**Do not** use these queries alone as absolute bypass detectors. They help localize issues when combined with protected traffic and business audits. If a filter fails to run, both authentication and signature comparison metrics may vanish; signals **outside that filter itself** are required for detection.

## 17. Response scenario 1: a new route skips the HMAC chain

### Symptoms

After an API expansion, `POST /api/partner/v2/orders` goes live. Control checks show the new route creates test orders without signature headers, whereas `/api/partner/v1/orders` still returns 401 when unsigned.

### Systematic analysis

- Identify which ingress routes requests to the v2 handler.
- Inspect security chain matchers, chain ordering, filter exclusions, and path aliases.
- Check whether the controller reads `clientId` directly from HTTP headers as an authenticated identity.
- Check authorization policy: is `authenticated()` being satisfied by another mechanism?
- Find when the v2 route and HMAC config were deployed; audit all v2 requests during that span.
- Check any v2 side effects executed under unverified identities.

### Containment and root-cause fix

Block the v2 operation at a trusted gateway or temporarily disable the endpoint until a proper verifier covers it; fix route-to-chain policy so **every entry to v2** requires HMAC. Create tests for v1/v2, POST/GET/alternate paths, and principals from other mechanisms, asserting unsigned requests never reach the service.

**Insufficient:** merely adding `if (signature == null) return 401` inside the controller. That misses invalid signatures, freshness, replay, key state, and other paths, easily producing inconsistent enforcement.

## 18. Response scenario 2: forged gateway assertion trusted by backend

### Symptoms

The backend guards business logic using an internal header `X-Authenticated-Client`. Through the standard gateway, the gateway sets the header after verification; however, another route or host allows callers to reach the backend directly or pass client headers through unchanged.

### Classification

This is a **trust-boundary bypass**: the backend trusts authentication proof from an unverified source. Upgrading the HMAC algorithm alone or rotating all shared secrets **does not fix** acceptance of a forged header.

### Measures

- Restrict network reachability so only authorized gateways can reach the backend.
- Authenticate gateway-to-backend (mTLS or appropriate service auth); validate both gateway identity and permission to assert identity.
- Strip/overwrite client-supplied identity headers at the edge.
- Bind assertions to request/route/expiry if required by contract so they cannot be arbitrarily reused.
- Ensure the backend rejects requests when assertions are missing/unauthenticated.
- Test requests via gateway and direct-backend—signed, unsigned, and malformed—with test fixtures producing no real side effects.

Assess blast radius by **backend permissions granted via the assertion**, not only by invalid-signature request counts.

## 19. Response scenario 3: Redis times out yet orders are still created

### Symptoms

During a Redis timeout episode, business successes continue rising normally while `nonce reservation error` spikes. Some replayed requests may execute multiple times.

### Classification

This is **anti-replay fail-open** or a path skipping the nonce guard. MACs may be verified accurately, yet the failure breaks overall request authentication requirements. Separate business idempotency may reduce duplicate transaction harm, but **does not replace anti-replay**.

### Measures

1. Block/pause protected mutations whenever anti-replay cannot be guaranteed.
2. Investigate exception handling and nonce-reservation policies, confirming atomic insert-if-absent behavior.
3. Inspect multi-node shared stores, TTLs, clock skew, and Redis eviction policies.
4. Check business idempotency, reconcile side effects, and remediate transactions if needed.
5. Write regression tests injecting timeouts, concurrent replays, and failovers; assert no handler execution when the store is unavailable.
6. Recover under monitoring: nonce store healthy, valid requests with fresh nonces succeed, replays blocked.

Never "fix" this by endlessly widening the timestamp window or using unsynchronized node-local nonce caches.

## 20. Response scenario 4: legacy suite accepted out of policy

### Symptoms

After sunsetting `HMAC-V1`, some verifiers still accept validly signed V1 requests because key caches/policies weren't updated; other gateways accept only V2. Request outcomes vary across nodes.

### Causes to distinguish

- HMAC V1 remains strong in the threat model yet is **no longer allowed by policy**.
- Verifier falls back to V1 when V2 fails.
- `VERIFY_ONLY` key expired but cache wasn't invalidated.
- Gateway/backend deployment drift, or direct-backend bypassing edge policy.

### Remediation

Pin allowed suites per client/credential/time from server-side sources; enforce uniformly across all instances. Never try multiple algorithms or other tenants' keys. Test that valid V1 MACs are rejected after cutoff while active V2 keys succeed. During code rollbacks, ensure rollback **does not reopen banned suites/keys**.

## 21. Recovery: verifiable incident closure criteria

Before closing a signature bypass incident, responders need evidence for:

- All protected entry points, nodes/regions, and route aliases have been mapped and policy-reviewed.
- Unsigned/tampered/expired/replayed/revoked/unknown-suite requests are blocked **before side effects** in the real topology.
- Keys/credentials have been evaluated for exposure; exposed keys are revoked/rotated per plan.
- Gateway identity assertions are protected, direct-backend bypasses closed or backend also enforces verification.
- Replay store is shared/atomic and fails closed when timeout/failover/eviction compromises safety.
- Principals are created solely from authoritative verification results; authorization is kept separate.
- Regression tests run in CI and cover TLS/proxy/Spring MVC/WebFlux/multi-node within appropriate scope.
- Audits/metrics can detect similar bypasses without logging sensitive credentials.
- Unauthorized side effects have been assessed, reconciled/remediated, and communicated per applicable policy.
- Staged rollout/rollback verified safe; no node retains enabled bypass flags.
- RCA, incident timeline, containment decisions, and preventive action owners are documented.

**Closing an incident does not mean every attack indicator was proven or all historical logs were complete.** Reports must state uncertainties, data limitations, and remaining follow-ups.

## 22. Blameless postmortem and long-term improvements

A useful postmortem records **what the system permitted** rather than merely "who forgot to add the filter". For example:

| Question | Deliverable needed |
| --- | --- |
| Why wasn't a new route automatically protected? | Deny-by-default, route inventory, review/security test generator. |
| Why didn't the test suite catch it? | Full-chain HTTP tests, negative mutations, side-effect assertions. |
| Why was a gateway assertion wrongly trusted? | Trust-boundary specification, mTLS/backend ACLs, header-stripping rules. |
| Why didn't Redis timeouts block traffic? | Fail-closed defaults and fault-injection tests. |
| Why were there no alerts? | Authentication-decision audits and protected business telemetry at two independent points. |
| Why did old keys keep working? | Revocation/rotation SLAs, cache TTL/invalidation, and fleet-wide policy push. |
| Why was evidence lost? | Log schema allowlists, retention, incident evidence procedures, and access controls. |
| Why did rollback reopen the flaw? | Separation between software rollback and security policy/kill switches. |

Every action item needs an owner, acceptance criteria, regression tests, and verification in a deployment. Never rely solely on writing "be careful when adding routes" while ignoring build/CI and gateway guardrails.

### Distinguishing root-cause fixes from symptom patches

- **Patching symptoms:** adding a temporary WAF rule blocking the abused URL.
- **Fixing root cause:** security matchers and authorization policies properly cover API routes, identity sources are authenticated, verifiers fail closed, and anti-bypass tests exist.
- **Long-term impact reduction:** rate limiting, safe audits/logs, segmentation, credential lifecycle, idempotency, and incident runbooks.

A temporary control may only be removed once the root cause is resolved, fully deployed, and regression tests PASS.

## 23. Signature bypass response checklist

### Verification and containment

- [ ] Confirmed endpoints actually mandate HMAC; not confused with public routes.
- [ ] Evidenced whether unverified requests reached handlers or anti-replay/key-state policies were skipped.
- [ ] Identified all at-risk ingresses, proxies, security chains, routes/methods, nodes, and tenants.
- [ ] Blocked bypass path via a measure **covering all** entry points or paused the operation.
- [ ] Avoided fail-open, broad `permitAll`, algorithm/key fallbacks, or trusting forged client headers for availability.
- [ ] Assessed key exposure and made evidence-based revoke/rotation decisions.

### Evidence and investigation

- [ ] Incident timeline, deployment/config/flag snapshots, and trusted request/transaction IDs collected.
- [ ] Audits/logs avoid secrets, signatures, raw canonical strings, and sensitive body/query data.
- [ ] Checked gateway/backend trust boundaries, filter chain order, and authenticated principal sources.
- [ ] Checked timestamp/nonce, key state, rotation, replay store atomicity, and fail-closed behavior.
- [ ] Determined business impact, side effects, and necessary reconciliation/notification actions.
- [ ] Documented telemetry limitations and what cannot yet be asserted.

### Recovery and prevention

- [ ] Unit + Spring MVC/WebFlux integration + gateway/multi-node regression tests pass.
- [ ] Valid signed requests succeed with fresh nonces; unsigned/tampered/replayed/expired requests blocked.
- [ ] Revoked-key/unknown-suite/cross-tenant requests rejected even when MAC matches another key.
- [ ] Authentication/authorization cleanly separated, `403` not misattributed as signature failure.
- [ ] Key/replay store fault injection proves fail-closed behavior.
- [ ] Security canaries/alerts exist independently of the verifier to catch skipped filters.
- [ ] Recovery deployed across all nodes/regions and monitored post-rollout.
- [ ] Postmortem has owners, regression gates, and decisions on residual risks.

## 24. Self-assessment questions

1. How does signature bypass differ from signature mismatch?
2. If an attacker already knows the shared secret and computes a valid MAC, is that a bypass or credential compromise?
3. Why is an API returning 401 when missing a signature insufficient to prove all alternate routes are protected?
4. In Spring MVC, how can multiple `SecurityFilterChain` beans create a bypass via matcher ordering?
5. Why does `authenticated()` not necessarily guarantee a route was authenticated by **HMAC** when multiple auth mechanisms coexist?
6. When is the backend allowed to trust an identity assertion supplied by a gateway without recomputing the MAC?
7. Why can client-supplied `X-Authenticated-Client` never be treated as authentication proof?
8. A gateway strips path prefixes before the backend; what must be established so the verifier uses the exact canonical target?
9. If the Redis nonce store times out, why must the request not proceed even when the MAC is valid?
10. Upon finding a route accidentally marked `permitAll`, what containment options exist before code fixes deploy?
11. Why does rotating all shared secrets not fix a filter that fails to execute?
12. When a revoked key stays usable due to a stale cache, what must be verified before closing the incident?
13. Why correlate business side effects with authentication decisions using trusted request IDs?
14. Why might `hmac.signature.verifications` be 0 while a bypass is actively occurring?
15. Does a wrong-signature test returning 404 before the verifier prove HMAC rejected the request?
16. Why must an expired-timestamp test re-sign the actual expired timestamp value?
17. When two same-nonce requests hit two nodes concurrently, what must be asserted besides HTTP status?
18. In WebFlux, how can `onErrorResume(... -> chain.filter(exchange))` create a bypass?
19. What is the difference between **fail closed** and an HTTP 503 indicating an unavailable authentication dependency?
20. When should evidence be collected before/after containment, and how do you avoid leaking sensitive data?
21. A legacy algorithm suite remains deployed yet banned by server policy; is a valid MAC enough to accept?
22. Why must raw signatures, shared secrets, or full canonical strings never be used as investigative logs?
23. To prove a bypass is fixed, why test valid requests alongside negative requests and side effects?
24. What automated controls should a quality postmortem produce instead of "remember not to forget the filter"?

**Key takeaway:** **Signature bypass** is an incident where a request subject to HMAC **bypasses authentication conditions** via faulty routing/filters/trust-boundaries/fail-open logic, not merely an ordinary signature error. Proper response requires **blocking unsafe paths, preserving evidence, scoping impact, fixing the root cause, and regression-testing every entry point**. Create principals only after valid MAC + key + timestamp + nonce; trust gateway assertions only across authenticated trust boundaries; always separate authentication from authorization. Shared secret compromise is a separate credential incident that may require rotation/revocation, whereas bypass logic requires fixing the security decision point itself.
