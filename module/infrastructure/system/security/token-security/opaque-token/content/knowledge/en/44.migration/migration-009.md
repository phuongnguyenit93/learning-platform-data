# Deprecating Legacy Formats

## 1. Scenario: JWTs Are Issued, Yet Opaque Tokens Are Still Accepted

An OAuth 2.0 system migrated `orders-api` to JWT access tokens. The Authorization Server (AS) stopped issuing opaque tokens for new Clients. However, several old Clients still hold refresh tokens and keep requesting opaque tokens; an old gateway still calls introspection; a batch job storing access tokens in a secret store has not been updated. Operations saw JWT traffic rise, assumed migration was done, and turned off `/oauth2/introspect`.

After the change:

```text
Client web mới       -> JWT -> orders-api: OK
Mobile app cũ        -> opaque -> orders-api: 401
Batch job cũ         -> opaque -> orders-api: 401
billing-api          -> opaque -> AS introspection: 503
Gateway legacy       -> /introspect: connection refused
```

This incident is not simply "turning off old tokens." It shows that **stopping issuance**, **stopping acceptance**, **revoking live tokens**, and **decommissioning introspection infrastructure** are four distinct actions with different timings and scopes.

The lesson **"Deprecating Legacy Formats"** belongs to the **"Migration"** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The module helps understand opaque access tokens in OAuth 2.0, differences from JWT, Resource Server verification via introspection, managing scope/audience/expiration/revocation/caching, and fault tolerance.

**Lesson goal:** plan safe retirement of opaque access tokens after migrating one or more Clients/Resource Servers to JWT; determine when issuance may stop, when legacy tokens may be rejected, when credentials may be revoked, and when introspection infrastructure may be decommissioned.

> **Principle:** Retire a format only after proving every in-scope consumer has migrated or been intentionally blocked, all old tokens have expired/been revoked per policy, and a rollback path remains viable during the approved window.

## 2. What Is the "Legacy Format" and How Is Retirement Scope Defined?

In this lesson, the **legacy format** is the **opaque access token** verified by the RS via RFC 7662 introspection; the **target format** is the JWT access token verified by signature and claims under the selected profile/contract. These terms describe the two verification paths in the migration.

An opaque token may be a random string, a prefixed string, or another internal format. Do not assume any token lacking three JWT segments is a valid opaque token; format classification only picks the validator and grants no trust.

Before retiring, document the scope:

| Scope | Example | Questions to answer |
|---|---|---|
| Issuer | `auth-primary` | Are other issuers still issuing opaque? |
| Client | `web-orders`, `mobile-orders` | Which Clients still receive opaque? |
| Audience/resource | `orders-api` | Do any other APIs still need opaque? |
| Grant type | authorization code, client credentials, refresh token | Which grants still pick the old format? |
| Environment/region | production region A/B | Are any regions unrolled-out? |
| Token family | access token, refresh token, session | What is actually being retired? |

**Do not treat refresh tokens as opaque access tokens.** Refresh tokens can continue existing to obtain JWT access tokens if the AS supports it and policy allows. Also do not treat stopping opaque for `orders-api` as a reason to turn off introspection for `billing-api` if billing has not migrated yet.

## 3. Four Distinct Milestones: Stop Issuance, Stop Acceptance, Revoke, Decommission

| Milestone | Meaning | Immediate impact on old tokens? |
|---|---|---|
| **Stop issuance** | AS stops issuing new opaque access tokens for cohort | No; already-issued tokens may remain valid |
| **Stop acceptance** | RS rejects opaque tokens in retired scope | Yes; legacy Clients are blocked |
| **Revoke** | AS marks tokens/grants/sessions inactive | Takes effect per propagation/cache policy |
| **Decommission** | Remove introspection clients, endpoints, store paths, or unused infrastructure | Safe only after dependencies have drained |

Milestones can be separated by days or weeks. Example:

```text
Day 0: stop opaque issuance for orders cohort
Day 0–N: accept existing opaque tokens until exp/revoke policy
Day N: reject all remaining opaque tokens for orders-api
Day N+M: remove orders-api introspection credentials
Later: decommission shared introspection service only if no other RS uses it
```

**Stopping issuance does not automatically revoke issued tokens.** **Stopping acceptance does not necessarily require deleting the token store.** **Endpoint decommissioning must never happen before all legitimate consumers have stopped calling.**

## 4. Why Must Retirement Be Controlled?

Keeping the legacy format indefinitely has costs:

- The AS must keep maintaining issuance/introspection policies and client credentials.
- RSs must maintain two validators, two error paths, and more test combinations.
- Cache/introspection infrastructure keeps carrying attack surface, operational load, and secret rotation.
- Client teams lack incentive to finish migrating.
- Metrics and incident triage struggle to distinguish the legacy path from the JWT path.
- An old validator may become an unintended fallback, causing token confusion.

Retiring too early is also dangerous:

- Un-upgraded Clients lose access.
- Unexpired old access tokens may be rejected before the drain window ends.
- Old refresh tokens may keep receiving the old format because AS grant policy was not updated.
- An unmigrated RS or gateway may suffer an outage.
- Turning off introspection globally can break audiences still using opaque.

**The goal is reducing complexity with evidence**, not minimizing endpoint count at all costs.

## 5. Prerequisite: JWT Migration Must Truly Be Complete for Each Cohort

Before scheduling opaque retirement for a Client/resource, require evidence that:

1. JWT issuance is enabled for the right Client/grant/audience.
2. All relevant RSs have deployed trusted JWT validators.
3. RS checks signature, algorithm allowlist, issuer, audience, token profile, `exp`/`nbf`, and scope.
4. Principal/authority mapping matches the legacy opaque flow.
5. Tenant/object authorization and sender-binding were not dropped.
6. JWKS distribution, cache refresh, and signing-key rotation are tested.
7. The JWT revocation model is approved by the security owner.
8. Clients store and send the right JWT access token, not ID tokens or refresh tokens.
9. Telemetry can separate JWT and opaque traffic.
10. Rollback, drain, and support plans are approved.

**A JWT with a valid signature does not prove migration parity.** Check exact resource/audience/scope and negative cases.

## 6. Inventory: Find Every Place That May Issue or Consume the Legacy Format

Do not search only inside the RS's source code. Opaque tokens may be held or forwarded by:

| Consumer/producer | Traces to inspect |
|---|---|
| Browser/BFF/mobile | Token endpoint responses, refresh flows, secure storage, API headers |
| Batch/cron jobs | Secrets/configs, service accounts, scheduled jobs |
| API gateway/ingress | Token validation plugins, auth filters, header propagation |
| Service-to-service | Client credentials, downstream token forwarding, token exchange |
| Resource Server | `OpaqueTokenIntrospector`, `BearerTokenAuthenticationFilter`, custom resolvers |
| Shared libraries | Security starters, common auth modules, cached introspectors |
| Observability | Introspection request metrics, AS caller IDs, traces |
| Operations | Secret manager entries, IAM policies, firewall/DNS allowlists |
| Test/automation | Synthetic clients, smoke tests, load tests, support scripts |

Inventories need **owner, environment, audience, grant, last-seen timestamp, traffic volume, and migration status**. A row claiming "Client migrated" must have actual token-format evidence from telemetry or contract tests.

## 7. Data to Collect to Prove Zero Legacy Traffic Remains

Suggested bounded telemetry:

```text
oauth_rs_authentication_attempts_total{
  resource_server, region, token_profile="opaque|jwt|unknown",
  outcome="accepted|rejected|unavailable"
}

oauth_as_token_issuance_total{
  client_profile, audience_profile, token_profile, result
}

oauth_rs_introspection_http_attempts_total{
  resource_server, region, outcome
}
```

This is a **system-defined metric taxonomy**, not default Spring Security or RFC metrics. Labels should use finite values like `orders-api`, `region-a`, `mobile-orders`; never attach raw tokens, subjects, emails, or dynamic tenant IDs.

To prove retirement:

- Zero opaque issuance for the cohort after the stop-issuance milestone.
- Zero opaque acceptance at RSs after the stop-acceptance milestone.
- Zero introspection calls from RS/gateways within the retired scope.
- Zero refresh flows silently re-issuing opaque tokens.
- Zero legacy Clients hidden behind gateways or service accounts.
- Metric scraping remains healthy; "no series" does not equal zero traffic.

**Use synthetic probes and controlled audit logs** to distinguish "true zero traffic" from "missing telemetry." Never store raw access tokens to count distinct tokens.

## 8. Determining How Long Old Tokens Survive

For each cohort, know:

- Maximum access-token lifetime the AS ever issued.
- Timestamp of the last opaque token issued.
- Applied clock skew/leeway.
- Positive cache TTL across all RSs/gateways.
- Revocation propagation and invalidation delays.
- Request retries, queues, or jobs that may hold tokens longer.
- Tokens stored on offline clients or infrequently connected devices.

A conservative drain timestamp can be estimated:

```text
last_opaque_issuance_at
+ maximum_opaque_access_token_lifetime
+ approved_clock_skew_margin
+ operational_propagation_margin
```

This is an **estimate of when tokens expire naturally**, not proof that every token is already invalid. Tokens may have been revoked early; caches or replicas can keep stale state alive. Check actual policies and synthetic tests.

If the AS lacks `exp` or a reliable lifetime inventory, do not invent an arbitrary drain window and call it safe. You may need to **proactively revoke the cohort/grant**, block by issuance cutoff, or extend acceptance within a security-owner-approved window.

## 9. Access Tokens and Refresh Tokens: Which Format Stops, Which Credential Stays?

A refresh token is normally sent to the AS token endpoint, never to a Resource Server. When retiring the opaque **access-token format**, refresh tokens may stay if:

- The AS supports refresh grants and can issue JWT access tokens for the right Client/audience.
- Refresh token policies, rotation, replay detection, and consent remain as planned.
- Clients handle the new response and store JWT access tokens properly.
- No refresh endpoint fallback issues opaque tokens for migrated Clients.

Example:

```text
Before:
  refresh_token R1 -> AS /token -> opaque access token O1

After:
  refresh_token R1 -> AS /token -> JWT access token J1
```

**Do not turn refresh tokens into JWT access tokens.** Also never send refresh tokens to APIs. If refresh-token grants or sessions must be retired, that is a separate change with its own blast radius and revocation plan.

## 10. Stopping Issuance at the Authorization Server

The AS should have a policy selecting token profiles by **Client, grant, audience/resource, or rollout cohort**. When reaching stop issuance:

1. Switch the cohort to tested JWT issuance.
2. Reject or stop offering the opaque format for that cohort.
3. Preserve behavior for unmigrated Clients/resources.
4. Record an audit event with policy version and effective timestamp.
5. Alert if the AS keeps issuing opaque tokens for a retired cohort.
6. Check refresh grant, client credentials, and token exchange paths—not only the authorization-code happy path.

**Do not rely on Client requests declaring `format=jwt` to issue tokens without an allowlist policy.** Clients must not self-select a profile that AS/RS do not yet trust.

### Example cohort policy

```yaml
token-issuance:
  profiles:
    orders-web:
      access-token-format: jwt
      audience: https://orders.example.test
      status: active
    billing-legacy:
      access-token-format: opaque
      audience: https://billing.example.test
      status: legacy-allowed
```

This is an **illustrative config template**, not a standard OAuth schema. Real policies must be stored/deployed via AS mechanisms with validation, auditing, and rollback.

## 11. Stopping Acceptance at the Resource Server

Stop acceptance is when the RS stops accepting opaque tokens for the retired audience/cohort. Before cutoff, the RS may dual-accept; after cutoff, routes use only the configured JWT validator.

Requirements:

- JWT validator always checks signature, issuer, audience, expiry, and profile.
- Never fall back from JWT validation failure to opaque introspection.
- Never fall back from unrecognized opaque tokens to `permitAll`.
- Unknown/ambiguous tokens are rejected.
- Audiences still using opaque have separate validators and endpoints during overlap.
- Have tests confirming opaque tokens are rejected after cutoff.

**Stop acceptance must roll out in sync with Clients/AS**, otherwise a window opens where the AS still issues opaque tokens while the RS already rejects them.

## 12. Replacing Dual Acceptance with Explicit JWT-Only

During overlap, an RS may use two separate validators. Once the cohort retires opaque, narrow the config to **JWT-only** for that resource. Never leave an old `AuthenticationManagerResolver` continuing to call an opaque manager after cutoff.

Example filter chain for a migrated API:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersJwtOnlySecurity {
  @Bean
  SecurityFilterChain ordersApi(
      HttpSecurity http, JwtDecoder ordersJwtDecoder) throws Exception {
    return http
        .securityMatcher("/api/orders/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .jwt(jwt -> jwt.decoder(ordersJwtDecoder)))
        .build();
  }
}
```

This example is for a **stateless Bearer API**; disabling CSRF is appropriate only when the API does not rely on browser cookies/sessions. `securityMatcher` covers only `/api/orders/**`; the app must have a fallback chain protecting remaining URLs. `JwtDecoder` still must enforce issuer, audience, access-token profile, signature algorithm, and time claims.

**Do not merely delete the `OpaqueTokenIntrospector` bean while forgetting another resolver or chain.** Audit all request routing/filter chains and dependency injection; an old chain may still match before the JWT-only chain.

## 13. Never Fall Back When Legacy Tokens Are Rejected

After cutoff:

```text
JWT valid + expected issuer/audience + valid exp -> continue authorization
JWT invalid signature/claims                     -> reject
Opaque token                                    -> reject
Unknown/ambiguous token                         -> reject
No token on protected route                     -> authentication entry point
```

**Never implement logic like**:

```text
try JWT
if JWT fails:
    call old introspection endpoint
if introspection unavailable:
    trust cached principal forever
```

A JWT with an invalid signature must never be retried on the legacy path; an opaque token must never be "rescued" by speculatively parsing claims. Validator failure is a failure, not a hint to switch trust boundaries.

Once the old format is retired for an audience, **keep no hidden compatibility fallbacks** in gateways, sidecars, shared libraries, or downstream services.

## 14. Error Semantics After Cutoff

The RS needs clear and consistent error responses:

| Request | Expected outcome | Meaning |
|---|---|---|
| No Bearer token on protected route | 401 `WWW-Authenticate: Bearer` | Unauthenticated |
| Legacy opaque token on JWT-only route | 401 `invalid_token` | Credential format no longer accepted |
| JWT invalid signature | 401 `invalid_token` | Untrusted JWT |
| JWT expired | 401 `invalid_token` | Expired |
| Valid JWT missing scope | 403 `insufficient_scope` | Authenticated, missing permissions |
| Valid JWT wrong object/tenant | 403 or 404 per policy | Business authorization denial |
| JWKS/validation dependency unavailable and no valid cached key | Fail closed, map dependency error per contract | Cannot verify |

Do not turn every error into 401 `invalid_token`. For example, missing scope is 403; JWKS fetch errors can be dependency failures needing separate observability. **Never return stack traces, issuer internals, key details, or token values to the Client.**

### Example response for a legacy opaque token

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token", error_description="The access token is not accepted"
Cache-Control: no-store
```

Public messages should be neutral; internal logs record only `token_profile=opaque`, resource, policy version, and protected request ID, never raw Bearer tokens.

## 15. Handling Still-Valid Opaque Tokens at Cutoff

There are three main options:

| Option | When suitable | Consequence |
|---|---|---|
| **Natural drain** | Short token lifetime, cohort can wait | Keeps acceptance for a defined period |
| **Proactive revoke** | Security requirement or hard cutoff | Clients must acquire new JWTs; measure propagation |
| **Hard cutoff** | Old tokens must be blocked at announced time | May disrupt Clients still on legacy |

Choose one option per risk, never leaving a "drain while accepting forever" state. Rollout docs must record:

- `last_opaque_issuance_at`.
- `maximum_opaque_lifetime`.
- `acceptance_cutoff_at`.
- `revocation_effective_at` if proactively revoking.
- `clock_skew_margin` and cache/replica propagation budgets.
- Which cohorts are exempt or on a different schedule.

**If an opaque token is revoked before `exp`, an RS may still hold a positive cache snapshot within the allowed window.** Check TTL, invalidation, and replica consistency; never infer from an AS revoke HTTP 200 that every RS stopped accepting immediately.

## 16. Revoke by Token, Grant, Client, or Cohort?

Revocation scope must match the goal:

| Scope | Example | Risk |
|---|---|---|
| Token-specific | One opaque access token leaked | Requires exact token identifier/state |
| Grant/session | User/device's entire grant | May affect multiple tokens |
| Client-wide | Client secret compromised | Wide blast radius |
| Cohort/audience | Retiring opaque for orders | May accidentally block Clients still using it |
| Issuer-wide | Emergency AS incident | Impacts multiple resources/Clients |

**Do not revoke an entire issuer just to retire one audience** if other resources still need tokens. Use the smallest scope meeting security needs, yet never so small that known compromised credentials survive.

If the token store lacks exact queries by format/cohort, build a verified revocation plan using grants/clients/time cutoffs. Never write ad-hoc SQL/scripts based on unverified schema assumptions.

## 17. Legacy Caches: Invalidation and TTL Must Retire Too

After stop acceptance, positive introspection caches may still retain metadata:

- Local Caffeine cache on each RS pod.
- Shared Redis/L2 cache.
- API gateway cache or sidecar auth cache.
- Custom `OpaqueTokenIntrospector` decorators.
- Caches inside shared libraries.

When retiring the opaque path:

1. Block issuing Authentication from the legacy cache.
2. Invalidate cache namespaces belonging to the retired cohort.
3. Drain/close in-flight introspection calls.
4. Ensure no late loaders write back entries after invalidation.
5. Delete cache metadata per retention/privacy policy.
6. Retain logs/metrics required for auditing per retention policy, never keeping raw tokens.

**Clearing the cache does not replace stop acceptance.** If the validator remains active, the next request reloads from the AS. Conversely, once the RS is JWT-only, any leftover cache entry must never create a principal.

## 18. Handling In-Flight Requests at Cutoff

A request may have started authenticating with an opaque token just before cutoff while awaiting the introspection response. Define:

- Does cutoff apply to **requests starting after time T** or every response after T?
- Can a request authenticated before T whose business transaction commits after T complete?
- Are connection/pod drains or policy epochs needed so old requests do not cross cutoff?
- Can jobs/batches hold tokens in queues and execute after cutoff?

For sensitive operations, attach a **policy epoch/version** to the authentication context and recheck at commit time. For routine requests, requests already started before cutoff can finish per approved policy.

**Do not assume new config deploys simultaneously across every pod.** Rolling deployments create intervals where instances run different policies. Check per-pod versions, rollout completion, and load balancer drains.

## 19. Removing Introspection Caller Credentials in Order

Once RSs no longer call introspection within scope:

1. Confirm zero outbound calls from all pods/regions.
2. Confirm gateways/sidecars/shared libraries no longer use the credential.
3. Disable the credential for the **exact RS caller profile** at the AS.
4. Monitor caller-rejected alerts to spot any overlooked consumer.
5. Delete the secret from the secret manager per retention/change policy.
6. Revoke unneeded IAM permissions, workload identity bindings, and network allowlists.
7. Remove configs/env vars from deployment manifests and CI/CD secrets.

**Never delete credentials before confirming owners and consumers.** If one secret is shared across multiple RSs, split credentials by caller before retiring a cohort. Compromised credentials require immediate emergency revocation per incident procedures, even if consumers remain; that is incident response rather than routine migration.

## 20. Should the Entire `/introspect` Endpoint Be Turned Off?

Only when **no legitimate Resource Server or integration remains using the endpoint** across the entire scope it serves.

Before turning it off:

- Inventory all introspection caller identities.
- Inspect AS metrics and gateway logs over a duration representative of batch/low-frequency traffic.
- Confirm synthetic probes and monitoring pipelines still operate.
- Check whether other audiences/clients still use opaque.
- Check token exchange, admin tools, support tools, and legacy internal services.
- Issue notice, assign owners, define a deprecation window and rollback plan.

If `billing-api` or a partner resource still needs opaque, **keep the endpoint or isolate endpoints/policies by caller**. You can disable one RS client credential or one audience cohort without shutting down the entire AS introspection service.

## 21. Spring Security: Removing Opaque Configuration After Cohort Retirement

Old opaque properties might include:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
```

Once `orders-api` moves to JWT-only, remove opaque config from profiles/deployments **while verifying no beans or chains still use it**. Do not merely edit YAML and leave secrets in CI/CD or env.

Example JWT configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
app:
  security:
    expected-audience: https://orders.example.test
```

`issuer-uri` lets Spring discover issuer metadata per the version's supported mechanism; audience still needs a dedicated validator. Production must verify exact issuer, algorithm/profile, JWKS timeouts/caches, and error handling.

**Do not apply one JWT-only config system-wide** if other services remain opaque. Isolate configuration per application/resource and keep contracts independent.

## 22. Spring Security: Testing That Opaque Tokens Are Actually Rejected

After cutoff, tests must go through the real filter chain:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersLegacyTokenRetirementTest {

  @Autowired MockMvc mockMvc;

  @Test
  void legacyOpaqueTokenIsRejected() throws Exception {
    mockMvc.perform(get("/api/orders/42")
            .header("Authorization", "Bearer synthetic-legacy-opaque"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            "WWW-Authenticate",
            org.hamcrest.Matchers.containsString("Bearer")));
  }

  @Test
  void validJwtStillWorks() throws Exception {
    // Use a test JWT signed by the test key and accepted by test JWKS/decoder.
    mockMvc.perform(get("/api/orders/42")
            .header("Authorization", "Bearer " + validTestJwt()))
        .andExpect(status().isOk());
  }
}
```

This is a **test skeleton**: `validTestJwt()` must construct a valid test JWT with the right issuer, audience, scope, and expiry; the endpoint/controller must exist in the app. Never use `@WithMockUser` or `jwt()` post-processors to claim the Bearer filter rejects opaque tokens, because test post-processors bypass real decoder/filter behavior.

Add assertions:

- Opaque tokens never call the introspection stub after cutoff.
- JWT with valid scope is authorized.
- JWT with wrong issuer/audience/expired is rejected.
- JWT with valid signature missing scope gets 403.
- Unknown token formats do not fall back.
- Controllers/services do not execute when authentication fails.
- All `SecurityFilterChain`s and gateway routes are tested.

## 23. Gateways and Service-to-Service: Leave No Hidden Legacy Paths

A gateway may:

- Validate opaque tokens before forwarding requests.
- Forward the raw Authorization header downstream.
- Cache introspection responses.
- Call an auth sidecar instead of the AS directly.
- Perform token exchange for the next service.

When retiring:

1. Determine whether the gateway is an enforcement point or merely a proxy.
2. Disable the exact opaque validator plugins/routes in the migrated cohort.
3. Verify downstreams receive JWTs with the right audience; never forward Orders JWTs to billing.
4. Remove gateway-specific caches/credentials after drain.
5. Check sidecar/agent versions and config reloads across all nodes.
6. Test direct-to-service traffic if network policies allow bypassing the gateway.

**Do not fix only the RS and forget the gateway.** If the gateway keeps accepting opaque tokens and forwarding principal headers, a legacy trust path remains open.

## 24. Token Forwarding and Audience: Retiring Old Tokens Must Not Create a Confused Deputy

In a multi-service system:

```text
Client -> orders-api (aud=orders)
orders-api -> billing-api
```

`orders-api` should not forward the raw `aud=orders` access token to `billing-api` expecting billing to accept it. Use proper token exchange/delegation to obtain an `aud=billing` token, or dedicated service credentials per architecture.

When retiring opaque:

- Inspect downstream call graphs and token propagation.
- Switch token exchange to issue JWTs for the right audience.
- Never open wildcard audiences to cut down migration errors.
- Never accept Orders JWTs at billing merely because they share an issuer/signing key.
- Preserve client identity/subject semantics and delegation chains per contract.

**A successful migration must preserve audience boundaries**, never turning a new token into a bearer credential accepted by every API.

## 25. Client Communication and Deprecation Schedule

Client owners need actionable information:

- Affected cohort/Client ID aliases and audiences.
- Date the AS stops issuing opaque tokens.
- Date the RS stops accepting opaque tokens.
- Token lifetime/drain windows and required refresh actions.
- JWT profile, issuer, audience, scope, and key discovery details.
- Expected error responses after cutoff.
- How to check Client versions and where to report errors.
- Deadlines, owners, and escalation paths.

Never send real access tokens, refresh tokens, secrets, or usable credential examples in emails/tickets. Use synthetic values.

### Technical notice template

```text
Subject: Retire opaque access tokens for orders-api

Scope:
  Client cohorts: web-orders, mobile-orders, batch-orders
  Resource: https://orders.example.test

Timeline:
  Stop opaque issuance: <date/time UTC>
  Stop opaque acceptance: <date/time UTC>

Required action:
  Update token handling to use JWT access tokens for the
  orders audience. Continue using refresh tokens only at the
  Authorization Server token endpoint where supported.

Validation:
  Verify issuer, audience, access-token profile and scopes.
  Do not send ID tokens or refresh tokens to the API.

Support:
  <owner/team/channel>
```

This is a **content template**; placeholders must be replaced with real dates/owners before sending.

## 26. Phased Retirement Roadmap and Exit Criteria

Sample schedule:

| Phase | Action | Exit criteria |
|---|---|---|
| P0 — Inventory | List AS/Clients/RSs/gateways/grants/audiences | Owners and last-seen telemetry complete |
| P1 — Prepare | JWT contract, keys, validators, client releases | Negative/positive contract tests PASS |
| P2 — Stop issuance | AS issues JWTs for cohort, no new opaque | Opaque issuance counter equals zero; refresh flows tested |
| P3 — Drain | Keep accepting old opaque within finite window | Token lifetime, cache/revoke margins elapsed |
| P4 — Stop acceptance | RS/gateway reject opaque in cohort | Opaque acceptance = zero; JWT SLO stable |
| P5 — Remove callers | Revoke RS introspection credentials for cohort | Zero remaining valid caller traffic |
| P6 — Decommission | Remove endpoints/stores/infra if no consumers remain | All dependents confirmed |

**Do not skip P3 simply because the AS stopped issuing opaque tokens.** Clients may hold already-issued unexpired tokens. Also do not extend P3 indefinitely; require an announced cutoff and accountable owner.

## 27. Cutoff Control: Policy Version and Effective Timestamp

Represent cutoff via an explicit, versioned, audited policy:

```yaml
legacy-token-acceptance:
  resource: orders-api
  audience: https://orders.example.test
  accepted-profiles:
    - jwt-access-token
  policy-version: 12
  effective-at: 2027-03-01T00:00:00Z
  owner: identity-platform
```

This is an **illustrative schema**, not a standard Spring Security/OAuth configuration. In practice, policy must:

- Be validated before rollout, rejecting conflicting configs.
- Have immutable audit records for versions/effective times.
- Distribute consistently to RS pods/gateways.
- Expose health metrics for policy version on every instance.
- Never take `effective-at`, audience, or token profile from Client requests.
- Have an approved rollback version, never auto-relaxing trust when the config service goes down.

Across multiple regions, measure **policy convergence**: the time until the last instance applies the new version. If cutoff requires a strict wall-clock boundary, define behavior when a pod has not yet received the policy: drain/remove the pod from load balancing or fail closed for the legacy path.

## 28. Cutoff Rollout: Control Plane and Data Plane

```mermaid
flowchart TD
    A[Approve retirement cohort] --> B[AS stop legacy issuance]
    B --> C[Observe issuance and refresh telemetry]
    C --> D[Wait approved token drain window]
    D --> E[Deploy JWT-only RS policy]
    E --> F[Verify all pods and gateways converged]
    F --> G[Reject legacy opaque tokens]
    G --> H[Disable cohort introspection caller]
    H --> I{Any other opaque consumers?}
    I -->|Yes| J[Keep shared introspection service]
    I -->|No| K[Plan global decommission]
```

**Control plane** is where policies/issuance change; **data plane** is the RS/gateway enforcing requests. Both sides need effective versions, rollout health, and alerts on drift.

Do not judge success by config management reporting "deploy complete" while an old pod still receives traffic. Observe instance-level policy versions or verify via probes routed to individual instances.

## 29. Conditions to Prove Zero Legacy Traffic

Zero traffic must be proven across multiple independent sources:

1. **AS issuance:** zero opaque tokens issued for the cohort after stop issuance.
2. **RS authentication:** zero remaining opaque token attempts/acceptances.
3. **Introspection calls:** zero outbound calls from retired RS/gateway caller profiles.
4. **Gateway/sidecar:** zero legacy plugins/caches invoked.
5. **Client inventory:** every Client owner has confirmed version/flow.
6. **Batch schedule:** observe at least one cycle of infrequent jobs.
7. **Synthetic monitoring:** legacy-path probes yield expected rejections; JWT-path probes succeed.
8. **Telemetry health:** scrapes, logs, and trace pipelines remain receiving data.

A quiet period proves only that **no traffic was observed during the observation window**. If a Client runs only quarterly, require owner attestation or proactively disable/test that integration.

**Do not use `sum(rate(metric[5m])) == 0` as sole proof.** Counters can lose series, pods may fail scrapes, metric labels may change, or traffic may be sparser than the window. Use `absent`, scrape health, audits, and inventories.

## 30. Stop-Acceptance Canary and Hard Cutoff

Before hard cutoff, you can run **shadow reject telemetry**:

- RS receives opaque tokens, verifies on the legacy path, yet records a hypothetical "would reject" decision.
- The JWT path is the official path for the cohort.
- Compare legacy request counts, owners, routes, and business impact.
- Shadow mode is used only for an approved phase; never extend indefinitely.

Once the cohort is ready, enforce hard cutoff:

- Opaque tokens are rejected at every RS instance.
- Gateways create no trusted principals from legacy tokens.
- No fallback to introspection.
- Clients receive clear error contracts with refresh/migration guidance.
- Metrics distinguish legacy rejections from invalid JWTs.

**Do not keep introspecting opaque tokens and merely discarding the result** after hard cutoff without a bounded shadow purpose. Doing so preserves the dependency, retains credentials, and risks accidentally granting Authentication.

## 31. Rollback Conditions: Roll Back Issuance, Acceptance, or Entire Migration?

Rollback can happen per layer:

| Layer | Rollback action | Conditions/risks |
|---|---|---|
| AS issuance | Temporarily reissue opaque for cohort | Only if AS policy, token store, and security review permit |
| RS acceptance | Temporarily reopen opaque validator | Only while introspection stays healthy and credentials valid |
| Client release | Roll back Client version | May require refreshing access tokens |
| JWKS/signing | Keep or rotate keys per incident | Never delete keys while JWTs remain valid, unless key compromise |
| Introspection infra | Keep service through rollback window | Do not retire before approval |

Rollback never means **accept any token**. Every format still must be verified by the right validator, issuer/audience, and expiry.

### Illustrative rollback triggers

- Invalid JWT rate breaches threshold post-deploy due to profile/claim incompatibility.
- JWKS distribution/key rotation has not converged.
- A Client cohort cannot refresh JWTs.
- Scope/authority parity regressions or wrong-audience acceptances.
- Revocation behavior breaches the approved SLO.
- A legitimate RS/gateway consumer was missed.

**Do not roll back solely because legacy traffic rises** without knowing the source; it may be forged tokens/scans. Investigate and separate legitimate legacy Clients from untrusted traffic.

## 32. Rollback Runbook: Bounded Recovery

1. Stop expanding cohorts and pause subsequent stop-issuance rollouts.
2. Identify whether the regression is in issuance, Clients, JWT validation, JWKS, revocation, or RS routing.
3. If rollback is needed, reopen opaque issuance/acceptance **only for the specific cohort** with an expiration date.
4. Confirm the introspection endpoint, caller credentials, TLS, and AS capacity remain operational.
5. Keep the JWT validator for already-issued unexpired JWTs; never delete public keys carelessly.
6. Never open a generic validator fallback for unknown tokens.
7. Re-verify issuer/audience/scope/object authorization and revoked-token tests.
8. Monitor AS QPS, caller rejections, cache hits/misses, RS p95/p99, and error rates.
9. Notify exact Client owners; do not force all users to log out if the bug affects only one cohort.
10. Record timestamp, policy version, rollback scope, and re-entry conditions.

If rolling back due to **signing private-key compromise**, follow emergency key response. Never reopen a compromised trust path merely to restore availability.

## 33. Decommissioning Introspection Service: Dependency Graph Before Deletion

One endpoint may be shared by multiple teams. Before removing it, map dependencies:

```mermaid
flowchart LR
    O[orders-api] --> I[AS introspection]
    B[billing-api] --> I
    G[legacy gateway] --> I
    P[partner integration] --> I
    S[support tool] --> I
    I --> T[(Token state store)]
    I --> M[Metrics and audit]
```

After orders migrates, only `orders-api` detaches from the graph. `billing-api`, partners, or support tools may still need the endpoint. **Never delete a shared dependency just because one consumer finished migrating.**

Decommission in order:

1. Confirm consumer graph and owners.
2. Disable issuance/acceptance by cohort.
3. Drain tokens and revoke/retire credentials within scope.
4. Turn off caller-specific routes/policies.
5. Observe zero traffic over a representative window.
6. Back up/audit token-state per retention/legal policy.
7. Remove app instances, endpoint routes, secrets, IAM, and network rules.
8. Delete database/cache schemas only when all consumers and retention obligations have expired.
9. Update runbooks, dashboards, inventories, and disaster recovery docs.

**Do not delete the token database or audit records simply because the introspection endpoint receives zero traffic.** Data retention and legal/security investigations are separate decisions.

## 34. Secret, IAM, Network, and Data Cleanup

After retirement:

- Revoke RS introspection client secrets or private-key credentials per exact caller.
- Delete secrets from secret managers, CI variables, Kubernetes Secrets, and deployment manifests per policy.
- Revoke IAM permissions used solely for legacy introspection.
- Remove unneeded network egress/ingress allowlists.
- Remove DNS/service discovery entries if the endpoint is decommissioned globally.
- Clear cache namespaces and metadata per retention policy.
- Retain necessary audit logs; apply access controls/retention.
- Rotate other credentials if the old secret was ever shared.

**Never delete shared credentials still used by other services.** Separate caller identities first, then retire each credential individually. If there is evidence a secret leaked, incident response may demand immediate revocation with corresponding downtime handling.

## 35. Auditing and Privacy During Retirement

A minimum audit record should show:

```json
{
  "event": "legacy_token_profile_retired",
  "resource_server": "orders-api",
  "audience_profile": "orders",
  "policy_version": 12,
  "effective_at": "2027-03-01T00:00:00Z",
  "change_id": "CHG-EXAMPLE-1042",
  "approved_owner": "identity-platform",
  "result": "completed"
}
```

This is an **illustrative audit schema**, not an OAuth standard. Audits need trustworthy timestamps, actor/change IDs, scopes, and policy versions. Never put raw access tokens, refresh tokens, Client secrets, private keys, or unnecessary PII into audit events.

During incident support, use synthetic token identifiers or access-controlled request IDs. Token hashes/HMACs can still be linkable data; store them only with approved purpose, key protection, and retention.

## 36. Observability After Cutoff: Proving the Legacy Format Is Blocked

Suggested metrics (application-defined names):

```text
oauth_rs_authentication_attempts_total{
  resource_server, region, token_profile, outcome
}

oauth_rs_legacy_token_rejections_total{
  resource_server, region, reason_class
}

oauth_rs_introspection_http_attempts_total{
  resource_server, region, caller_profile, outcome
}

oauth_as_token_issuance_total{
  client_profile, audience_profile, token_profile, result
}

oauth_rs_policy_version{resource_server, region, pod, version}
```

**Never attach raw tokens, subjects, emails, session IDs, refresh tokens, or Client secrets to labels.** Pods and versions can have bounded cardinality per deployment; if clusters are very large, aggregate appropriately and keep diagnostic details in protected inventories.

Dashboards should include:

| Panel | Question |
|---|---|
| Opaque issuance by cohort | Is the AS still issuing the old format after cutoff? |
| Opaque acceptance/rejection | Where is the RS still receiving or seeing old tokens? |
| Introspection calls by caller | Which consumers still call the AS? |
| JWT accepted/invalid by reason | Is the target format working properly? |
| Policy version convergence | Which pods/gateways have not applied cutoff? |
| JWKS fetch/unknown kid | Is JWT trust distribution healthy? |
| Client refresh outcomes | Are Clients acquiring new JWTs cleanly? |
| Revocation/security canaries | Are revoked/expired tokens being accepted? |
| Telemetry freshness | Is zero traffic actually due to lost metrics? |

**A legacy rejection spike after cutoff is not necessarily an outage**: it may be an unmigrated Client or a scanner. Classify by trusted Client profile/route/source context; never let raw user input self-declare identity.

## 37. Runbook: Opaque Tokens Keep Appearing After Stop Issuance

When AS metrics show opaque issuance continuing after cutoff:

1. Identify cohort, Client profile, grant type, audience, region, and policy version.
2. Check token issuance routes: authorization code, refresh token, client credentials, token exchange, and custom grants.
3. Identify which AS node is running an old policy or un-reloaded config cache.
4. Check whether a Client profile was mistakenly mapped to a legacy cohort.
5. Check for AS replicas/regions with out-of-sync policies.
6. Pause issuance for the exact Client/cohort if needed; do not disable the issuer globally while other resources remain opaque.
7. Switch the Client to JWT issuance per contract and test refresh flows.
8. Audit policy versions/effective timestamps and confirm counters drop to zero.

**Do not delete the token store or revoke all grants merely upon seeing unexpected issuance.** First classify config bug, legitimate consumer, or abuse; if credentials are compromised, execute incident response.

## 38. Runbook: Legacy Opaque Traffic After Hard Cutoff

When the RS receives opaque tokens after cutoff:

1. Identify RS, route, pod, region, gateway, and policy version.
2. Distinguish legitimate legacy Clients from token scans/unknown traffic via caller inventories.
3. Check Client releases and token refresh paths; Clients may hold old access tokens in secure storage.
4. Check whether gateways/sidecars forward or cache old tokens.
5. Check batch jobs/crons/partners with cycles longer than the observation window.
6. Confirm the RS is truly JWT-only, with zero remaining opaque managers/resolvers/fallbacks.
7. Maintain rejection after cutoff; guide legitimate consumers to fetch JWTs with the right audience.
8. Do not re-enable introspection globally just to handle one legacy Client.
9. If rollback is necessary, reopen only for that cohort with an owner, expiry, and security approval.
10. Document root cause and add inventory/tests so the consumer does not reappear.

**Do not silently return 401 to every legacy request without supporting Clients**, yet never accept old tokens past hard cutoff merely to cut ticket counts.

## 39. Matrix of 50 Test Cases for Retiring the Legacy Format

| ID | Scenario | Expectation |
|---|---|---|
| R01 | AS issues JWT for new cohort | JWT issuance counter increases |
| R02 | AS receives old refresh token from migrated cohort | Issues JWT only per policy |
| R03 | AS receives refresh token from unmigrated cohort | Legacy behavior remains permitted |
| R04 | Migrated client credentials grant | Correct JWT audience/scope |
| R05 | Migrated token exchange | Correct JWT downstream audience |
| R06 | AS attempts opaque issuance after stop issuance | Rejected/not issued by policy |
| R07 | AS replica uses old config | Policy convergence alert |
| R08 | Unexpired opaque token during drain window | Handled per published schedule |
| R09 | Opaque token revoked before exp | Never accepted past revoke budget |
| R10 | Opaque token after hard cutoff | 401 invalid_token |
| R11 | Valid JWT after cutoff | Verified and authorized |
| R12 | JWT invalid signature | Reject, no fallback |
| R13 | JWT wrong issuer | Reject |
| R14 | JWT wrong audience | Reject |
| R15 | Expired JWT | Reject |
| R16 | JWT nbf in future beyond leeway | Reject |
| R17 | JWT missing scope | 403 |
| R18 | JWT wrong tenant/object owner | Business deny |
| R19 | Unknown token format | Reject |
| R20 | Opaque containing dots | Not auto-classified as valid JWT |
| R21 | JWT signature failure | Never tries opaque introspection |
| R22 | JWT unknown kid | Bounded JWKS refresh then reject if missing |
| R23 | JWKS endpoint timeout, valid cached trusted key | Behaves per key policy |
| R24 | JWKS endpoint timeout, unknown key | Fail closed |
| R25 | JWT ID token sent to API | Rejected by access-token profile |
| R26 | Refresh token sent to RS | Reject |
| R27 | Client sends ID token instead of access token | Reject |
| R28 | Gateway still has opaque validator | Cutoff test fails |
| R29 | Sidecar cache still holds legacy principal | Never constructs Authentication |
| R30 | One pod lacks new policy version | Drained from traffic or fails closed |
| R31 | In-flight introspection response arrives after cutoff | Grants no permissions if outside policy |
| R32 | Quarterly batch job | Inventory/owner confirmed before decommission |
| R33 | Partner integration still on opaque | Do not shut down shared introspection |
| R34 | Billing audience remains opaque | Billing path keeps working |
| R35 | Orders opaque client credential revoked | Orders can no longer call introspection |
| R36 | Shared credential still used by billing | Do not delete shared credential |
| R37 | Stop issuance while old opaque token unexpired | Acceptance follows drain/cutoff plan |
| R38 | Hard cutoff across all orders pods | Opaque rejected consistently |
| R39 | Metrics scrape down | Never conclude zero legacy traffic |
| R40 | Missing metric series | Triggers telemetry health/absence check |
| R41 | Legacy rejection spike from old mobile app | Alert right owner; token stays rejected |
| R42 | Legacy rejection spike from scanner | Security telemetry; no fallback opened |
| R43 | Rollback reopens opaque for dedicated cohort | Issuance/acceptance have expiry/owner |
| R44 | Rollback after signing key compromise | Never re-trust compromised key |
| R45 | Opaque introspection endpoint off while billing uses it | Test catches outage; decommission gate fails |
| R46 | Zero consumers calling introspection | Global decommission can be scheduled |
| R47 | Audit log contains raw token | Privacy/security test fails |
| R48 | Secret deleted from pod but remains in CI secrets | Cleanup gate fails |
| R49 | JWT/opaque principal scope mapping differs | Parity test fails |
| R50 | Retirement marked complete while old token still accepted | Critical security failure |

The matrix should be split across unit, integration, AS contract, Client/gateway, multi-region, deployment, and operational drills. Parts inapplicable to your topology must be marked **NOT APPLICABLE** with justification rather than pretending they were tested.

## 40. Production Checklist, Anti-Patterns, and Takeaways

### Checklist before hard cutoff

| Item | PASS evidence |
|---|---|
| Cohort/issuer/audience/grant defined? | Owned inventory |
| AS stopped opaque issuance? | Issuance telemetry + negative tests |
| Refresh grant issues JWT for right Clients? | Client/AS integration tests |
| All RSs/gateways support JWT? | Deployment inventory + contract tests |
| JWT signature/iss/aud/exp/scope checked? | Positive/negative vectors |
| Revocation strategy approved? | Security signoff + E2E probes |
| Old opaque tokens have drain/cutoff plan? | Timestamp/lifetime/clock/cache budgets |
| Policy versions converged? | Instance-level version telemetry |
| Opaque acceptance rejected after cutoff? | Real Bearer filter tests |
| Zero remaining validator fallbacks? | Code/config scan + negative tests |
| Client owners notified? | Acknowledgement/support plan |
| Gateways/sidecars/batches/partners inventoried? | Consumer graph |
| Introspection credentials retired per scope? | IAM/secret audit |
| Shared endpoint still has other consumers? | Dependency graph |
| Metrics/logs leak no credentials? | Redaction/security scans |
| Rollback is bounded and has expiry? | Approved runbook |
| Decommission preserves audit/data retention? | Data owner signoff |

### 20 anti-patterns to avoid

1. **Stop issuance means old tokens are instantly invalid.** False; tokens can remain unexpired.
2. **Zero traffic for 5 minutes proves no Clients remain.** False; batches/partners have longer cycles.
3. **Shut down introspection once orders migrates.** False if billing/partners still use it.
4. **Delete refresh tokens when retiring the access-token format.** Both credentials have distinct roles.
5. **Hard cutoff without notifying Clients.** Causes avoidable outages.
6. **Change AS only without changing RS.** RS may still understand only opaque.
7. **Change RS only while leaving AS issuing opaque.** New Clients keep getting the old format.
8. **Keep JWT-fail → opaque fallback.** Creates token confusion and trust bypasses.
9. **Count dots to trust JWTs.** Syntax does not verify signatures.
10. **Open wildcard audiences so old Clients pass.** Expands blast radius.
11. **Shut down introspection globally instead of by caller/audience.** Breaks unmigrated resources.
12. **Delete a shared RS secret while another service uses it.** Causes out-of-scope outages.
13. **Clear caches while leaving the old validator active.** Caches simply refill.
14. **Delete YAML configs while forgetting CI/CD/secret managers.** Credentials persist.
15. **Skip per-pod policy convergence checks.** One old instance keeps accepting.
16. **Ignore in-flight requests and queued jobs.** Old requests can cross cutoff.
17. **Roll back via accept-all.** Destroys the authentication boundary.
18. **Delete JWKS keys right when stopping opaque.** Unrelated and can break valid JWTs.
19. **Delete token DB/audits when endpoint traffic hits zero.** Violates retention/investigation needs.
20. **Mark migration complete simply because JWT traffic rose.** Requires proof of zero legacy issuance/acceptance and dependency cleanup.

### Takeaways

**Deprecating legacy opaque access tokens** is a controlled retirement process, not merely deleting an endpoint. Separate the four milestones **stop issuance, stop acceptance, revoke, and decommission**; specify exact **Clients, grants, issuers, audiences, and Resource Servers**. Before hard cutoff, prove JWT contracts, signature/issuer/audience/expiry/scope checks, revocation strategy, JWKS rotation, and authorization parity. Stop opaque issuance first, drain or revoke old tokens within lifetime/cache/clock budgets, then deploy JWT-only policies and reject legacy tokens without fallback. Monitor every pod, gateway, sidecar, batch job, and partner; retire exact introspection caller credentials and turn off shared endpoints only when zero consumers remain. Rollback must be scoped by cohort, preserve security validation, and carry an expiry. **Migration is truly complete only when zero legacy issuance/acceptance remains in scope, all old tokens are handled per policy, and legacy infrastructure is removed without impacting other resources.**
