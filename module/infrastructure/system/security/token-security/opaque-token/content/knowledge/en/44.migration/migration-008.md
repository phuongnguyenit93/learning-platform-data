# Rolling Back Migrations

> **Chapter:** Migration  
> **Lesson:** Rolling Back Migrations  
> **Scope:** OAuth 2.0 opaque access tokens, RFC 7662 introspection, JWT validation, Authorization Server (AS), Resource Server (RS), Spring Security, issuer/audience, revocation, caching, database/configuration rollback.
>
> **Goal:** Build a controlled rollback when migrating from local JWT validation to opaque introspection. Ensure already-issued tokens are still handled properly, opaque tokens are never mistaken for JWTs, revoked/expired tokens are never resurrected, issuer/audience/tenant/ACL checks are never lost, and the system never fails open when the AS encounters an outage.

## 1. What Is Migration Rollback?

Migrating from JWT to opaque tokens changes **how the Resource Server verifies an access token**:

- For JWT access tokens, the RS typically verifies signatures using public keys/JWKS and checks issuer, audience, expiry, and claims locally.
- For opaque access tokens, the RS sends the token to the AS via the introspection endpoint to receive active status and metadata permitted for the resource server.
- For both types, the RS must still check scope, tenant membership, resource ownership, and application authorization rules.

Rolling back a migration means returning the system to **a known-safe, stable operating state** when the change fails to meet criteria. It may involve rolling back binaries, configs, routes, issuer registrations, token issuance policies, cache namespaces, or data schemas.

Rollback is not merely deploying the old image. Tokens issued during migration may still be in use by clients; the AS may have switched formats; caches may hold new projections; multiple pods may run different versions.

## 2. Why Is Token Migration Rollback Harder Than Ordinary API Rollback?

Before migration:

```text
Client -> AS issues JWT access token
       -> RS validates signature using JWKS
       -> RS checks iss/aud/exp/scope
```

After migration:

```text
Client -> AS issues opaque access token
       -> RS sends POST /introspect
       -> AS returns active, sub, scope, aud, exp
       -> RS checks resource authorization
```

If you roll back the RS to an old binary that only understands JWTs, new opaque tokens **cannot magically become valid JWTs**. An opaque token string lacks signed JWT header/payload/signature structure; you must never base64-decode it and trust strings that look like claims.

Conversely, if the new RS configures only opaque introspection while clients still send old JWTs, the AS may not recognize those tokens in the introspection context, depending on the AS contract. Both directions require pre-designed compatibility.

**Rule:** Rollback is safe only when RS version, token format, issuer policy, audience, and AS behavior are compatible with one another.

## 3. Distinguishing Code Rollback from Token Issuance Rollback

| Action | What changes | What it does NOT automatically solve |
|---|---|---|
| Roll back RS binary | Reverts code to previous release | Already-issued new opaque tokens |
| Roll back RS config | Changes introspection/JWKS/issuer settings | Clients currently holding the new token format |
| Roll back AS issuance | AS stops issuing new format or reverts policy | Already-issued new tokens still within lifetime |
| Revoke token family/session | Invalidates tokens per AS policy | Clients need to fetch new tokens |
| Purge cache | Clears cached authentication state | Token state in the AS or format compatibility |
| Roll back DB schema | Reverts data schema to compatible state | AS/RS binaries and event consumers |

You must identify which rollback is actually needed. A successful image rollback where the old version does not understand the new tokens can turn 100% of traffic into 401s.

## 4. Security Invariants Before, During, and After Rollback

Preserve these invariants in every state:

1. Accept only issuers in the trust configuration.
2. Tokens are used only for the right resource/audience.
3. Tokens must still be valid under trusted expiry semantics.
4. Scopes must suffice for the HTTP method/operation.
5. Tenant, membership, owner, and ACLs remain checked.
6. AS unavailable never creates a default principal.
7. Revoked tokens are never resurrected by cache or data snapshot rollback.
8. JWTs are accepted only after signature/key/claims validation.
9. Opaque tokens are accepted only after successful introspection or still-valid verified cache entries per policy.
10. Never log raw Bearer tokens, secrets, or introspection bodies.
11. Sender-constrained tokens still verify DPoP/mTLS proof on every request.
12. Unknown issuers/formats/tenants fail closed.

If rollback weakens any invariant, it is not a safe rollback.

## 5. Building a Compatibility Matrix Before Starting

| RS version | JWT | Opaque | Expected outcome |
|---|---|---|---|
| RS-v1 JWT-only | Old issuer JWT | No | ALLOW after local validation |
| RS-v1 JWT-only | New opaque token | No | DENY; never parse as JWT |
| RS-v2 dual-compatible | Old issuer JWT | No | ALLOW per JWT validator |
| RS-v2 dual-compatible | New opaque token | Yes | ALLOW after valid introspection |
| RS-v3 opaque-only | Old JWT | No | Accept only if compatibility policy explicitly enabled |
| RS-v3 opaque-only | Opaque token | Yes | ALLOW after introspection |
| RS-v3 opaque-only | Unknown token | No | DENY |

This is an example; dual-compatible must mean **two separate validators** with trustworthy issuer/format routing—never trying JWT and on error calling introspection on any arbitrary string. Arbitrary fallback causes confusion, SSRF, and extra load.

## 6. Compatibility Strategy: Controlled Dual-Read

```mermaid
flowchart TD
    B[Bearer token] --> R[Trusted issuer/format routing]
    R -->|JWT issuer allowlisted| J[JWT decoder and validators]
    R -->|Opaque registration allowlisted| O[Opaque introspector]
    R -->|Unknown or ambiguous| D[Deny]
    J --> V[Common authorization policy]
    O --> V
    V --> S[Scope, audience, tenant, owner ACL]
    S --> A[Allow or deny]
```

Routing relies on **trusted issuer/registration/explicit format contracts**, never trusting arbitrary client headers. If the format cannot be determined with certainty, deny and investigate.

Never use "JWT validation failed → introspect token at an arbitrary endpoint" as a fallback. Never take an unverified issuer from a token to build an arbitrary introspection URL.

## 7. Dual Issuance vs. Dual Validation

- **Dual validation/dual read:** RS accepts both token formats per trust configuration.
- **Dual issuance:** AS can issue both JWT and opaque tokens during the same period per client/resource policy.
- **Single issuance:** AS issues only one format at a time per registration.
- **Token exchange:** client/service acquires a token with a different audience/format under a designed flow.

Dual validation does not require the AS to issue two tokens per login. Dual issuance can multiply tokens/state to manage, causing clients to pick the wrong token or send the wrong audience.

Prefer a clear migration contract: which client/resource gets which format, how long overlap lasts, how refresh and revocation work, and the compatibility end date.

## 8. Already-Issued Opaque Tokens Cannot Be "Rolled Back into JWTs"

An opaque access token like `ot_...` is a credential; the RS must not treat it as a JWT. You cannot simply switch the RS back to a JWT decoder and expect that token to verify.

There are three pre-designed options:

1. **Overlap:** the rolled-back RS version still supports opaque introspection for still-valid tokens.
2. **AS re-issuance:** the client uses a valid refresh token/authorization flow to obtain a new JWT if the AS allows it.
3. **Controlled revoke and re-authentication:** revoke/let old tokens expire, and clients re-authenticate per policy.

Never convert an opaque token into a JWT by re-signing it at the RS. The RS is not the AS, has no authority to issue new access tokens, and cannot faithfully reconstruct grant, consent, client, subject, audience, scope, session, and revocation semantics.

## 9. Can Old JWTs Keep Being Used When Moving to Opaque?

This depends on the AS and policy:

- The AS may continue accepting already-issued JWTs until exp.
- The AS may introspect JWTs and return active metadata if the implementation supports it.
- The AS may revoke tokens/sessions so JWTs are no longer usable per policy.
- The RS may continue verifying old JWTs during overlap while the validator/issuer/key trust remain permitted.

Do not assume signed JWTs must always remain accepted until exp in every system; also do not assume AS introspection can introspect every JWT. Verify actual behavior and the AS contract.

## 10. Designing the Overlap Window by Token Lifetime

A migration window must consider:

- Maximum access token lifetime and refresh cadence.
- Clock skew allowance.
- Clients offline/inactive for multiple days.
- Mobile app version distribution.
- Batch jobs/long-running workers.
- Multi-region deployment lag.
- RS rollback window.
- AS revocation propagation.
- Emergency disable timeline.
- Key rotation/JWKS cache behavior.

Example:

```text
Day 0: deploy dual-compatible RS
Day 2: canary clients receive opaque tokens
Day 5: expand opaque issuance to selected resources
Day 12: stop issuing new JWTs to migrated clients
Day 12..12+max-JWT-lifetime: keep JWT validation for approved overlap
After overlap: disable old JWT registration
```

Dates are illustrative. Overlap must cover token/client lifecycles without extending indefinitely; every day of overlap is a day the legacy policy remains supported.

## 11. Rollback Window Must Cover Clients and Background Workloads

Web browsers refresh quickly and can rotate tokens in minutes, whereas these clients are often slower:

- Mobile apps not opened during the overlap.
- Nightly/weekly batch jobs.
- Service-to-service credentials in secret managers.
- IoT/edge devices with intermittent connectivity.
- Long-running streams or websocket sessions.
- Disaster recovery regions active only during failover.
- Scheduled jobs holding tokens in memory.

Measuring web traffic alone can lead to prematurely declaring migration complete while batch jobs still rely on the old JWT issuer. Before disabling the old validator, inventory client classes and gather evidence from telemetry/registration registries.

## 12. Rollback Triggers: Quantify Before Rollout

Illustrative trigger set:

| Signal | Example trigger | Action |
|---|---|---|
| Unexpected 401 | >3× baseline increase on canary | Pause rollout, triage token format/AS |
| AS 5xx/timeout | >1% over 5 minutes | Stop expansion, activate dependency runbook |
| AS caller 401 | Spike after rotation | Stop, fix registration/secret |
| p99 authentication | Exceeds authn budget for 10 minutes | Pause, inspect AS/pool/cache |
| Wrong audience accepted | Any confirmed occurrence | Critical rollback/security incident |
| Cross-tenant access | Any confirmed event | Immediate stop/containment |
| Revocation lag | Exceeds approved budget | Stop rollout, fix cache/event path |
| Stale cache after exp | Any acceptance | Critical stop |
| Token format confusion | Unknown tokens get ALLOW | Critical stop |

Numbers must derive from actual SLOs. Wrong audience, cross-tenant, or expired token acceptance are **zero-tolerance security gates**, never waiting on an error percentage.

## 13. Distinguishing Rollback Triggers from Alert Noise

Some signals call for investigation rather than automatic rollback:

- `active:false` rises because access tokens naturally expire.
- 401 rises due to bots sending random tokens.
- 403 rises because a client lacks a granted scope.
- AS 429 happens only during load tests outside production quota.
- Cache misses rise after a new deploy while latency remains within budget.
- An old mobile client hits an unmigrated endpoint.

Classify the root cause and verify impact. If there is evidence that wrong-audience/tenant tokens are accepted, do not delay containment merely because volume is low.

## 14. Rollback Decision Tree

```mermaid
flowchart TD
    I[Migration regression detected] --> S{Security invariant violated?}
    S -->|Yes| C[Stop rollout and contain]
    C --> R[Revoke/disable affected registration or route]
    R --> F[Fail closed and preserve evidence]
    S -->|No| D{AS dependency unavailable?}
    D -->|Yes| A[Pause expansion, use approved fresh cache only]
    A --> X{Cache valid within exp/revoke budget?}
    X -->|No| F
    X -->|Yes| W[Maintain restricted traffic, monitor]
    D -->|No| P{Application/config regression?}
    P -->|Yes| B[Rollback RS release/config]
    P -->|No| Q[Fix forward under controlled canary]
    B --> T[Verify token-format compatibility]
    T --> V[Run positive and negative rollback tests]
    V --> E[Resume only after gates pass]
```

"Use approved fresh cache" applies only when cache policy permits it; it is not a default command to open degraded access.

## 15. Classifying Decisions: Stop, Roll Back, Roll Forward, Revoke

| Scenario | Potentially appropriate decision | Reason |
|---|---|---|
| RS vNext bug, AS healthy, old RS supports both tokens | Roll back RS | Preserves token compatibility |
| AS outage, cache miss/expired | Fail closed, AS incident | Cannot verify new tokens |
| Wrong AS caller secret | Fix credential/config or roll back registration | User tokens not proven invalid |
| Wrong audience/cross-tenant ALLOW | Stop/contain, revoke affected grants if needed | Security boundary breached |
| New opaque tokens incompatible with old RS | Keep dual RS or re-issue/re-auth | Never blindly deploy old JWT-only binary |
| New cache schema bug | Roll back cache schema/code per compatibility plan | Avoid reading corrupted projections |
| Non-backward-compatible database migration | Roll forward repair or staged rollback | Data loss/schema mismatch |
| Client rollout incomplete | Keep overlap and continue controlled migration | Prevent lockout |

Not every incident is solved by rollback. Some changes create side effects that cannot be undone simply by deploying old code.

## 16. Expand/Contract for Schema and Configuration

If migration adds token metadata columns/fields, cache schemas, issuer registrations, or event fields:

1. **Expand:** add schemas/fields compatible with old code.
2. Deploy code capable of reading both old and new formats.
3. Begin writing the new versioned format.
4. Backfill/reconcile if needed.
5. Shift traffic via canary.
6. Wait out overlap and verify zero old readers remain.
7. **Contract:** delete old fields only after the rollback window closes.

Never run destructive migrations before knowing whether the old binary can start and read the new database. Never delete old JWKS/issuer configs while old RS pods still need them.

## 17. Backward-Compatible Config and Versioning

A custom config might be structured as:

```yaml
app:
  security:
    token-validation:
      mode: dual
      jwt:
        enabled: true
        issuer: https://legacy-as.example.test
        jwk-set-uri: https://legacy-as.example.test/jwks
        audience: https://api.example.test/orders
      opaque:
        enabled: true
        registration: orders-rs-v2
        introspection-uri: https://as.example.test/oauth/introspect
```

This is a **custom application config**, not standard Spring Boot properties. Startup validation is required: if mode is dual, both registrations must be complete; if opaque, introspection endpoint/caller credentials must exist; unknown mode must fail startup.

Avoid configs like fallbackToJwt without binding issuer/audience. Avoid inferring URLs from untrusted issuers.

## 18. Routing JWT and Opaque Tokens Must Never Rely on Untrusted Input

Compatibility can be organized in several ways:

- Separate endpoints/hosts/routes by resource registration.
- Use trusted client/resource registrations to determine expected token profiles.
- Use an issuer allowlist and a resolver that selects only configured validators.
- If using token structure such as three JWT segments to choose parser branches, it is only a **routing hint**, not proof of token validity.

A JWT-shaped string can still be forged. An opaque token can also contain dots. Therefore:
- The JWT branch always verifies signature, issuer, audience, expiry, and claims.
- The opaque branch always calls the exact introspection registration or uses verified cache.
- JWT validation failure never automatically moves to an arbitrary introspection endpoint.
- Unknown/ambiguous formats must be denied.
- Never take issuer/key ID/URL/tenant from an unverified token as a network destination.
- Never let clients send token-format or issuer headers to elevate trust.

## 19. Spring Security: Configuring Two Independent Validators

Architecturally, a dual-compatible RS has two authentication paths:

```text
JWT:
  JwtDecoder
    -> signature/key validation
    -> issuer/audience/time validators
    -> JwtAuthenticationProvider

Opaque:
  OpaqueTokenIntrospector
    -> AS introspection
    -> active/audience/profile validation
    -> OpaqueTokenAuthenticationProvider
```

After authentication, both branches must feed into a **common authorization policy**: consistent scope naming/mapping, tenant membership, owner/ACL, and principal types. Never let the JWT branch produce `SCOPE_orders:read` while the opaque branch maps a different authority causing inconsistent behavior.

There is no single Spring Boot property that magically turns a JWT-only RS into a dual-format RS. You must configure SecurityFilterChain/AuthenticationManagerResolver or separate routes per your Spring Security version.

## 20. Selecting a Manager via Trusted Registration

Conceptual example with the Servlet API:

```java
final class TokenManagerResolver
        implements AuthenticationManagerResolver<HttpServletRequest> {

    private final Map<String, AuthenticationManager> managers;

    TokenManagerResolver(Map<String, AuthenticationManager> managers) {
        this.managers = Map.copyOf(managers);
    }

    @Override
    public AuthenticationManager resolve(HttpServletRequest request) {
        String registration = trustedRouteRegistration(request);
        AuthenticationManager manager = managers.get(registration);

        if (manager == null) {
            throw new AuthenticationServiceException(
                "No trusted token registration for route");
        }
        return manager;
    }

    private String trustedRouteRegistration(HttpServletRequest request) {
        // Resolve from canonical host/path and server-side allowlist.
        // Do not trust arbitrary client issuer/format headers.
        throw new UnsupportedOperationException("Implement route mapping");
    }
}
```

This is a skeleton; `trustedRouteRegistration` must be implemented for your application's routing. A client-selected path/header is only a **resource selector**; you still must verify the token is authorized for that resource.

If the same endpoint accepts both JWT and opaque tokens, you need a deterministic classifier selecting only configured managers, with strict unknown handling. Test token A on route B, unknown issuers, JWT-shaped opaque strings, and malformed tokens.

## 21. Never Let Rollback Routes Bypass SecurityFilterChain

When adding old/new routes or host aliases:

- Check `securityMatcher` and `@Order` ordering.
- Confirm every route passes through a security chain.
- Have a deny-all fallback chain if the architecture requires it.
- Prevent new version paths from falling outside all chains.
- Check encoded paths, trailing slashes, forwarded hosts, and reverse proxy rewrites.
- Check actuator/internal routes separately.
- Test both old routes and new routes during rollback.
- Never add temporary `permitAll()` to keep health/traffic passing.

Rollback routes must send requests back to their **corresponding validator**, never bypassing authentication.

## 22. Reverting AS Issuance to the Old Format: Needs a Clear Policy

If the AS supports both JWT and opaque issuance, rollback can:

1. Pause issuing opaque tokens for the migrated client/resource registration.
2. Restore the tested JWT issuance policy.
3. Keep RS dual-compatible during overlap.
4. Let clients fetch new JWTs via valid refresh/authorization flows.
5. Keep opaque introspection active for unexpired opaque tokens if policy allows.
6. Monitor token issuance formats, client versions, and audiences.
7. Revoke opaque tokens only per incident policy, not indiscriminately in bulk.
8. End overlap after old opaque tokens expire/revoke and client inventory confirms.

AS issuance rollback **does not delete already-issued tokens** from clients. Token lifetimes/revocation and RS compatibility still need handling.

## 23. Client Refresh/Re-Authentication Contract

Clients must know how to behave when token formats/policies change:

- An unusable access token does not mean the refresh token is also invalid.
- AS caller credentials between RS and AS are unrelated to user refresh tokens.
- HTTP 401 with error `invalid_token` may require the client to refresh/re-auth per OAuth client behavior.
- AS timeout/503 must not be turned into invalid_token causing all clients to refresh simultaneously.
- Refresh token rotation/reuse detection must continue working properly.
- Clients must send tokens to the right resource/audience.
- Never send multiple token formats in one request unless the API contract specifies it.
- Client token caches need expiry/refresh jitter to avoid refresh storms.
- Mobile/background clients need version/registration inventories.

Never retry every 401 infinitely; enforce bounded refresh attempts and backoff per client SDK policy.

## 24. Rolling Back AS Config and Token Registry

AS configuration may include:
- Client registrations and allowed grant types.
- Access token format per client/resource.
- Audience/resource indicators.
- Scope mapping/consent.
- Token lifetime/refresh lifetime.
- Introspection endpoint permissions.
- Revocation and session policies.
- Signing key/JWKS metadata.
- Client authentication methods.
- Tenant/issuer registrations.

Before making changes, export/record config versions via a protected process; never export secrets into tickets/logs. Config rollbacks need clear diffs and owner approvals.

Never roll back the entire AS config from an old snapshot if it would **restore old client secrets, re-enable disabled grants, undo revocations, or overly widen audiences**.

## 25. JWKS and Signing-Key Rotation When Reverting to JWT

When reverting to JWT validation:
- RS must trust the right issuer/JWKS URI.
- Key IDs and key rotation policies must remain compatible.
- Keep old public keys only during a reasonable overlap period.
- Never roll back private signing keys to an old key if that key was compromised.
- Do not delete JWKS caches/key material still needed by the older RS version.
- Unknown key IDs must refresh JWKS with bounded behavior; never retry infinitely.
- Signature algorithm allowlist must be explicit; never accept `none`/algorithm confusion.
- Verify issuer, audience, `exp`, `nbf`, and token-use profile.
- If keys are compromised, security incident/revoke/deny policies take precedence over rollback availability.

**Rolling back JWT validation does not mean rolling back key security state.** Compromised keys must stay excluded.

## 26. Introspection Client Credentials and Rotation

Opaque introspection depends on the RS's credentials when calling the AS. During rollback:
- Keep the right caller registration per resource server.
- Mount new secrets across all pods before shifting traffic.
- If the AS supports overlapping credentials, use a dual-secret window per policy.
- Never write Basic headers or secrets to logs/traces.
- Check that no old pod continues using a revoked secret.
- Rolled-back RS binaries may need compatible API/secret formats.
- AS HTTP 401 from the introspection endpoint is a caller auth/config failure, not proof that the end-user token is invalid.
- Never fall back to overly privileged global credentials.

Test credential rotation alongside rolling deploys and AS failover.

## 27. Cache Rollback: Never Blindly Restore Old Positive Entries

Caches may store principals/authorities from the JWT branch, introspection projections from a specific AS caller, `active:true` with `validatedAt` and `notAfter`, issuer/audience/tenant/policy versions, revocation epochs/fences, and serialization schema versions.

Rollback must decide:
1. Can the old cache schema version read new entries?
2. Could an opaque principal be misread as a JWT principal?
3. Do cache keys include issuer/RS caller/resource context?
4. Do cache snapshots hold stale entries after revocation?
5. Are `exp`/absolute `notAfter` still enforced?
6. Can stale in-flight introspection responses write to cache after invalidation?
7. Is a new namespace/scoped clear needed?

If compatibility cannot be proven, **invalidate caches by namespace in a controlled manner** and absorb the budgeted AS load increase. Never restore an old snapshot to boost hit rates if it could resurrect revoked tokens.

## 28. Database and Event Schema Rollback

If migration added metadata or event fields:
- Use expand/contract instead of destructive renames/drops before overlap ends.
- Old code must read the new schema during the rollback window.
- Event consumers must tolerate versioned event schemas per contract.
- DLQ/replays must never misassign issuers/tenants.
- Token family/session records must not be lost due to migration rollback.
- Never delete revoke/audit history during rollback.
- Backfills must be idempotent with reconciliation reports.
- DB snapshot restores must recognize they can **bring old state back to life**.
- If restoring data turns a revoked token back to active, that is a security incident.

Data rollback differs from application rollback; sometimes a roll-forward repair is safer than restoring a snapshot.

## 29. Gateways, Proxies, and Downstream Propagation

Gateways may strip/overwrite Authorization headers, route to RS v1/v2 per canary, alter Host/X-Forwarded-Host, cache responses, retry requests, or forward identity headers downstream.

Rollback must verify:
- Bearer headers are forwarded accurately, without logging.
- Tokens are never forwarded to arbitrary hosts.
- JWT/opaque routes reach RSs with the matching validator.
- Downstream audience/identity trust remains valid.
- Retries do not duplicate non-idempotent business operations.
- Caches/CDNs never reuse responses across users/tenants.
- Gateways never mark requests authenticated solely from client-sent headers.
- Public WWW-Authenticate/401/403/503 contracts are not unintentionally altered.

A gateway config rollback can send traffic to an old RS that does not support opaque tokens; check compatibility before shifting.

## 30. Multi-Region and Mixed-Fleet Rollback

During rolling deployments, the fleet may mix RS-v1, RS-v2, and RS-v3. Load balancers can route the new token format to an old pod.

Before opening opaque issuance:
- All target pods must be dual-compatible or traffic must be routed by registration.
- Gateways/load balancers must not send opaque tokens to JWT-only pods.
- Cache namespaces/versions must be compatible.
- AS registrations and secrets must be present in every region.
- Clock skew and token expiry policies must be uniform.
- Failover regions must have matching images/configs/keys/introspection access.
- Autoscaling templates must not launch old images/configs unexpectedly.

After rollback:
- Drain incompatible pods.
- Verify fleet image/config hashes.
- Verify issuer registrations per region.
- Test failover when only one region takes traffic.
- Do not delete the old validator until every pod and job has migrated.

## 31. Safe-Order Rollback Runbook

A production-usable procedure:

1. **Declare incident/change freeze:** record versions, regions, issuer registrations, timestamps, and blast radius.
2. **Pause migration expansion:** stop onboarding additional clients/tenants to opaque tokens.
3. **Classify failure:** RS binary/config, AS issuance/introspection, caller credentials, cache, schema, gateway, or authorization policy.
4. **Check security invariants:** did wrong audience, tenant leakage, or expired/revoked acceptance occur?
5. **Choose target state:** roll back RS, roll back issuance, fix forward, revoke registration, or fail closed.
6. **Check compatibility matrix:** can existing tokens be verified by the target RS?
7. **Protect AS/RS trust:** verify endpoints, issuers, audiences, credentials, and JWKS/key status.
8. **Apply one controlled change:** avoid simultaneously rolling back binaries, AS policy, DB, and cache, which obscures impact.
9. **Drain/route traffic:** keep opaque tokens away from JWT-only pods.
10. **Handle clients:** re-issue/re-auth per contract if needed; do not tell clients to refresh for AS caller 401s.
11. **Handle cache/data:** scoped invalidation if needed; never restore stale snapshots.
12. **Run positive/negative smoke tests:** JWT path, opaque path, wrong audience, revoked/expired, tenant mismatch, AS outage.
13. **Canary and observe:** 401/403/5xx, AS attempts, p99, cache age, revoke visibility.
14. **Expand only after gates pass:** record approvals and evidence.
15. **Post-incident:** update runbooks, rollback tests, compatibility windows, and owners.

Never execute steps blindly like a script; every change must follow the failure mode and decision owner.

## 32. Rollback Preflight: Confirm the Target State Can Run

Before deploying the old version, check:
- Binary/image still exists in the registry with a verified digest.
- Config schema/feature flags of the old version.
- Secret names/versions and access permissions.
- JWT JWKS endpoint/key status if rolling back to JWT.
- Opaque introspection endpoint/caller credentials if overlap is needed.
- AS issuance policy and resource registrations.
- Database schema compatibility.
- Cache schema/namespace compatibility.
- Event consumer/queue schema compatibility.
- Gateway route/host configurations.
- HPA/autoscaling templates will not unexpectedly boot old images/configs.
- Client behavior and token lifetimes.
- Runbook/owner/approval and rollback time estimate.

If any needed dependency is missing, do not call that target rollback-ready. You may need to **fix forward** or keep a dual-compatible release.

## 33. Scenario A: RS vNext Has a Bug While AS Is Healthy

Assumptions:
- Dual-compatible RS-v2 accepts both JWT and opaque.
- AS introspection works.
- The bug is in a new controller/mapping.
- JWT-only RS-v1 does not understand opaque.

Actions:
1. Pause opaque issuance expansion.
2. Check whether opaque tokens have already been issued.
3. Do not route all traffic to JWT-only RS-v1.
4. Prefer rolling back to the **previous RS release that is still dual-compatible**, if available.
5. If only RS-v1 exists, keep a bridge/RS-v2 path for opaque tokens or re-issue JWTs via a valid AS flow.
6. Verify routing by token registration and audience.
7. Revoke opaque tokens only when incident/security policy requires it.
8. Verify both client cohorts holding JWTs and opaque tokens.

An "older" binary is not automatically a safer target; **compatibility matters more than version number**.

## 34. Scenario B: AS Introspection Outage

Assumptions:
- Opaque tokens have been issued.
- RS cache misses or entries expire.
- AS endpoint times out/returns 503.

Actions:
1. Confirm it is an AS dependency failure, not `active:false`.
2. Pause migration expansion and AS config changes.
3. Use cache entries only if verified, within `notAfter`, `exp`, and revoke budget.
4. Cache misses/expired entries must fail closed.
5. Never route opaque tokens to a JWT decoder.
6. Never build local principals from `sub` or client-sent claims.
7. Restore AS capacity/routes/caller credentials.
8. After recovery, verify introspection and revoke-to-deny.
9. If reverting to JWT issuance, ensure compatible AS/client flows and RS validators exist.
10. Watch for refresh storms if clients misinterpret 401/503 semantics.

An AS outage does not turn opaque tokens into JWTs and does not grant offline RSs permission to trust unverified tokens.

## 35. Scenario C: Wrong Audience or Cross-Tenant ALLOW Detected

This is a security incident candidate:

1. Stop rollout immediately.
2. Disable the affected resource/client registration or route per containment plan.
3. Keep affected endpoints/tenants failing closed.
4. Preserve redacted logs/traces/config versions; never dump bearer tokens.
5. Identify affected tokens/issuers/audiences/cache projections and data objects.
6. Revoke grants/tokens when AS policy/incident lead decides.
7. Invalidate cache entries that may hold bad projections, scoped and controlled.
8. Inspect databases, response caches, CDNs, async events, and downstream services.
9. Confirm no in-flight stale responses write to cache after invalidation.
10. Run regression tests for issuer/audience/tenant/owner.
11. Resume only after security owner approval.

Do not merely roll back code and consider the incident closed; assess data exposure and side effects.

## 36. Scenario D: Token Format Mismatch After AS Issuance Rollback

Suppose the AS issued opaque tokens for 20 minutes, then issuance config reverted to JWT. Clients still hold opaque tokens.

Possible outcomes:
- JWT-only RS rejects opaque tokens.
- AS opaque introspection still accepts the tokens if active and registration is valid.
- Client refresh/re-auth can fetch new JWTs.
- Old tokens may keep working until expiry/revocation.

Runbook:
1. Identify client/resource registrations that received opaque tokens.
2. Keep RS dual-compatible until old tokens expire/revoke or clients re-issue.
3. Never shut down the introspection endpoint solely because issuance rolled back.
4. Clients refresh via valid flows, preserving refresh-token rotation/reuse checks.
5. Track old-format request counts by bounded cohort.
6. Once zero old-format traffic remains and overlap finishes, disable the old validator per change approval.

**Issuance rollback and verifier rollback are two separate steps.**

## 37. Revoke and Rollback Do Not Mean the Same Thing

- Rollback restores code/config to an earlier state.
- Revoke renders tokens/grants/sessions unusable per AS semantics.
- Expiration ends token validity per trusted `exp`/lifetime.
- Cache invalidation removes cached copies.
- Client re-authentication issues fresh credentials.

Never use rollback to "undo" revocation. If the AS revoked a token due to compromise, reverting config must never make that token active again. If an old DB snapshot holds active state, you need a trustworthy revocation tombstone/epoch/audit source so it is not resurrected.

## 38. Refresh Tokens and Grant Lifecycle During Rollback

Access token format migration does not necessarily change refresh token format. Check:
- Are refresh tokens preserved?
- Does the AS rotate refresh tokens on every use?
- Is refresh token family/reuse detection stored in the DB?
- Do old clients understand the new response?
- Which access token format does the refresh token grant issue after rollback?
- Can it issue JWTs for the right audience/resource?
- Were token exchange/delegation altered?
- Do session logout/revoke semantics remain the same?

Never reset the refresh token database just to get clients working again. Never allow revoked/reused refresh tokens to issue new access tokens.

## 39. Rollback Must Never Resurrect Revoked Grants

Example state sequence:

```text
T0: access token T active
T1: T revoked after suspected compromise
T2: RS cache invalidated
T3: application release rolled back
T4: old cache snapshot restored with active=true
```

If T4 makes the RS accept T, rollback resurrected a revoked credential.

Require:
- Revocation source of truth independent of deployable caches.
- Monotonic generation/tombstones where architecture supports it.
- Cache restores never overwrite newer revoke fences.
- In-flight active responses never reinsert entries after revocation.
- Reconciliation after restores.
- Controlled revoked-token negative tests after every rollback.

Never restore a pre-incident cache snapshot without reconciling revoke/audit state.

## 40. Clocks, Expiry, and Token Lifetimes During Rollback

Rollback may run a binary with different clock parsing or skew settings. Verify:
- exp is interpreted as NumericDate seconds per token/AS contract.
- Clock skew leeway does not grow outside policy.
- Tokens are never accepted past expiry.
- Cache notAfter keeps its original absolute timestamp.
- L2→L1 never grants a fresh TTL.
- JWKS cache max-age/unknown-key behavior.
- AS/RS clock synchronization.
- AS token lifetime policy is not inadvertently lengthened.
- Long-running request/session behavior is documented.

Never increase expiry or clock skew to reduce client re-auths during rollback. That is a security policy change.

## 41. Rollback Phases: Freeze, Stabilize, Switch, Verify

A rollback can be divided into phases:

```mermaid
flowchart LR
    F[Freeze migration] --> S[Stabilize AS/RS]
    S --> C[Choose compatible target]
    C --> I[Change issuance or route]
    I --> V[Verify token paths]
    V --> O[Observe canary]
    O -->|Pass| R[Resume controlled traffic]
    O -->|Fail| H[Contain and fail closed]
```

**Freeze:** stop expanding cohorts/tenants; make no further issuer/scope/audience changes.

**Stabilize:** determine exact states of AS, RS, gateways, caches, and databases; preserve redacted evidence.

**Choose compatible target:** the target RS must understand all tokens that can still appear, or a valid re-issuance plan must exist.

**Switch:** change one control plane at a time: route, issuance policy, or RS binary.

**Verify:** positive/negative tests across both formats, all regions, and active clients.

**Observe:** canary, p99, AS errors, token format distribution, revoked/expired rejections, and tenant isolation.

Resume migration only when owners approve the evidence. Never substitute "deployment healthy" for verifying token compatibility.

## 42. Example Configuring Separate Routes for Legacy JWT and Opaque APIs

If API routes can be changed, separating trust profiles makes rollback easier to control:

```java
@Bean
@Order(1)
SecurityFilterChain legacyJwtChain(HttpSecurity http) throws Exception {
    http.securityMatcher("/api/legacy/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()));
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain opaqueApiChain(HttpSecurity http) throws Exception {
    http.securityMatcher("/api/opaque/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth -> oauth.opaqueToken(Customizer.withDefaults()));
    return http.build();
}

@Bean
@Order(99)
SecurityFilterChain denyUnmatched(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth.anyRequest().denyAll());
    return http.build();
}
```

This is a Servlet/Spring Security example requiring imports and version-appropriate JWT decoder/opaque introspector configuration. `securityMatcher` selects the filter chain; `requestMatchers`/authorization rules apply inside the selected chain. First matching chain wins.

Routes need full authorization rules; `authenticated()` illustrates only the authentication boundary and does not replace scope/tenant/owner rules. The deny fallback prevents new routes from slipping out of security coverage.

## 43. Example Wiring Two AuthenticationManagers by Profile

When the same route needs dual-read, two independent managers can be created:

```java
AuthenticationManager jwtManager =
    new ProviderManager(jwtAuthenticationProvider);

AuthenticationManager opaqueManager =
    new ProviderManager(opaqueTokenAuthenticationProvider);

Map<String, AuthenticationManager> managers = Map.of(
    "legacy-jwt-registration", jwtManager,
    "opaque-orders-registration", opaqueManager
);
```

Then `AuthenticationManagerResolver<HttpServletRequest>` selects **one server-configured trusted registration**. The skeleton in the earlier section shows route mapping; implementation must canonicalize host/path and reject unknowns.

Never choose the opaque manager using an introspection URL taken directly from a client header. Never fall back to the other manager when validation fails. Never treat picking the right manager as proof the token belongs to that tenant/resource.

## 44. Common Authorization Policy After Dual Authentication

| Fact | JWT branch | Opaque branch | Common policy |
|---|---|---|---|
| Issuer | Verified JWT iss | Trusted AS registration/response | Issuer allowlist |
| Subject | Verified sub | Introspection sub | Stable principal mapping |
| Audience | JWT aud validator | Introspection aud validator | Exact resource match |
| Scope | Claim mapper | Introspection scope mapper | Same authority names |
| Expiry | JWT exp/nbf | AS exp/cache hard bound | No expired access |
| Tenant | Trusted claim/profile | AS extension/membership | Membership + owner/ACL |
| Sender binding | cnf + proof | cnf + proof | Verify every request |

Do not assume JWT and opaque share the same attribute schema. Require explicit mappers, schema validation, and negative tests for missing/wrong-type claims.

## 45. MockMvc Rollback Tests and Limits of the opaqueToken Helper

`SecurityMockMvcRequestPostProcessors.opaqueToken()` injects an authentication principal in test context. It is useful for testing **post-authentication authorization** like scopes, method security, and controller access.

It **does not** prove:
- Real Bearer tokens are extracted from HTTP headers.
- The AS introspection endpoint is called.
- Client credentials between RS and AS are valid.
- AS active:false, timeouts, or 503s are handled.
- Cache/issuer routing works.
- JWT decoder or opaque introspector is chosen properly on the wire.

For network contracts, send raw `Authorization: Bearer ...` through the Spring Security filter and use an AS HTTP stub/WireMock. Keep tests for local JWT validation and remote opaque introspection separate.

## 46. Rollback Integration Testing with an AS HTTP Stub

A test plan should include:

1. AS test stubs for JWT registration and opaque introspection registration.
2. Raw JWT fixtures signed with a test private key, and public key/JWKS fixtures.
3. Raw opaque fixtures recognized by the AS stub.
4. Opaque introspection returning `active:true` for the right caller/audience.
5. Opaque introspection returning `active:false` for revoked/unknown tokens.
6. AS caller 401/503/timeout cases.
7. Wrong issuer/audience/scope/tenant cases.
8. Route rollback to old/new RS versions.
9. Client refresh/re-issue behavior.
10. Cache hit/miss/expiry/revocation races.
11. Zero protected data/side effects on all negative cases.
12. Zero raw tokens or secrets in logs/traces.

Never use a catch-all `active:true` stub; it can hide wrong routes or mixed cache projections.

## 47. Rollback Compatibility Test Matrix

| Existing token | Target RS | AS state | Required outcome |
|---|---|---|---|
| Valid JWT | JWT-only | JWKS healthy | ALLOW per JWT policy |
| Expired JWT | JWT-only | Healthy | DENY |
| Wrong issuer/audience JWT | JWT-only | Healthy | DENY |
| Active opaque | Opaque-capable | Introspection active | ALLOW after scope/ACL |
| Revoked opaque | Opaque-capable | Active false | DENY |
| Active opaque | JWT-only | AS healthy | Do not parse as JWT; DENY or route bridge |
| Active opaque | Dual-compatible | Valid AS caller | ALLOW per opaque policy |
| Opaque token | Opaque RS | AS unavailable, no fresh cache | Fail closed |
| Legacy JWT | Dual-compatible | JWKS key trusted | ALLOW if overlap policy remains valid |
| Compromised JWT key | Any RS | Key revoked | DENY |
| Wrong-audience token | Any RS | Active true | DENY |
| Tenant A token | Tenant B route | Active true | DENY unless explicit membership/policy allows |
| Expired cached opaque | Opaque RS | AS unavailable | DENY |
| Revoked token after cache restore | Opaque RS | Newer revoke fence | DENY |

Expand the matrix by client registration, region, audience, and tenant model. Do not check HTTP status alone; assert principal, authorities, DB reads/writes, event side effects, and cache behavior.

## 48. Canary Rollback Verification

Before opening full traffic:
- Send a valid synthetic JWT through the legacy path.
- Send a valid synthetic opaque token through the opaque path.
- Send an opaque token to a JWT-only route and confirm deny.
- Send a JWT to an opaque-only route and confirm expected policy.
- Test wrong audience, wrong issuer, insufficient scope.
- Test expired/revoked tokens.
- Test AS 401/503/timeouts.
- Test cold/warm/expired caches.
- Test tenant A token at tenant B.
- Test client refresh/re-issue.
- Check WWW-Authenticate, public status contract, and zero protected side effects.
- Verify AS caller registration/secret version.
- Verify all pods/regions have identical configs/feature flags.

Canary passes when positive paths succeed and all negative gates still deny; never rely on 2xx rates alone.

## 49. Rollback Observation Window

After rollback, observe long enough to cover:
- Token refresh cadence.
- Maximum access-token lifetime.
- Batch job schedules.
- Mobile/background client reconnects.
- AS key/credential cache refreshes.
- Cache TTL and revocation propagation.
- Scheduled tasks and long-lived connections.
- Multi-region failover behavior.

One hour with zero 401s does not prove compatibility if batch jobs run nightly. Define the observation window by the **longest relevant client/token lifecycle**, with synthetic tests for infrequent clients.

## 50. Rollback Communication and Audit Trail

Change/incident records should capture:
- Incident/change ID, start/end time, severity.
- Source/target RS image digests.
- Config/feature flag versions.
- AS issuer/resource/caller registration aliases.
- Token format issuance policy before/after.
- Affected client cohorts/regions.
- Cache namespace/schema changes.
- DB/event schema changes.
- Decision owner and approvals.
- Tests executed, results, and residual risk.
- Revocation/re-issuance actions.
- Rollback completion/observation owner.

Never record raw tokens, refresh tokens, client secrets, private keys, or full introspection responses in tickets. Audit trails must suffice to reconstruct decisions without turning incident records into credential vaults.

## 51. Rollback Anti-Patterns to Avoid

| Anti-pattern | Why it is dangerous | Alternative |
|---|---|---|
| Deploy JWT-only binary right after AS issues opaque | New tokens not understood by old verifier | Dual-compatible bridge or valid re-issue |
| JWT decode failure introspects arbitrary URL | SSRF/token exfiltration, confusion | Trusted registration allowlist |
| AS outage builds principal from request claims | Client self-declares identity/authority | Fail closed |
| Restore entire old config snapshot | Can revive revoked secrets/grants/keys | Diff and restore approved settings individually |
| Restore old cache snapshot | Resurrects revoked/expired tokens | Scoped invalidation and revoke-state reconciliation |
| Turn off introspection right on issuance rollback | Existing opaque tokens still need verification | Keep endpoint through overlap |
| Delete old JWKS immediately on opaque rollout | RS rollback may need old keys | Keep public-key overlap per policy |
| Open `permitAll` so health checks go green | Authentication bypass | Separate health route and deny fallback |
| Mark `active:true` on any AS error | Fail open | Classify dependency errors |
| Revoke all tokens without assessing impact | Widespread lockout | Scoped revocation per incident decision |
| DB rollback via old snapshot lacking revoke tombstones | Revoked credentials come back to life | Reconciliation/monotonic revoke state |
| Check only 2xx after rollback | Misses wrong audience/tenant | Positive + negative security tests |

A good rollback may reduce availability briefly; it must never weaken security invariants to mask an incident.

## 52. Emergency Kill Switches Need Clear Semantics

A feature flag can control:
- Pausing opaque issuance for a registration/cohort.
- Halting traffic expansion.
- Switching routes to another allowlisted validator.
- Disabling a compromised registration.
- Enabling deny-only mode for a resource/tenant.
- Pausing cache reads or restricting cache to freshness budget.

However, the kill switch must define:
- Who is authorized to change it?
- What approval is needed?
- Where is the flag stored, and how is it versioned/audited?
- What is its propagation delay?
- Do old pods keep using cached flags?
- When the config service is down, what is the default?
- Could the flag revert to an unintended permissive state?
- How are races between in-flight requests and flag updates tested?

**Default for any security-sensitive unknown state is deny.** Kill switches must never create principals, widen audiences, or turn off tenant checks.

## 53. Database Restores and Event Replay After Rollback

If database restore or event replay is required:
1. Identify the snapshot timestamp and all revoke/disable events after that timestamp.
2. Keep the revocation ledger/tombstones in a reconcilable source.
3. Reapply state transitions in order with idempotency keys.
4. Never replay an old event that turns a disabled registration back to enabled.
5. Check token families, refresh-token rotations, and reuse-detection state.
6. Reconcile authoritative AS state against local mirrors.
7. Invalidate cache entries carrying old generations/versions.
8. Check DLQ events for tenant/issuer provenance.
9. Run revoked-token and disabled-client negative tests.
10. Record audit notes on data loss windows/residual risk.

If you cannot prove snapshot/replay will not resurrect credentials, do not restore into production as a routine rollback step. Roll-forward repair or rebuilding state from the authoritative source may be needed.

## 54. Metrics to Watch During Rollback

| Metric/signal | What to confirm |
|---|---|
| Token format requests by bounded cohort | Which JWT/opaque clients remain active |
| Authentication accepted/inactive/error | Distinguish token outcomes from dependency failures |
| AS HTTP attempts/status/latency | Whether AS caller/endpoint are healthy |
| JWT decoder/JWKS failures | Key, issuer, audience, or algorithm mismatches |
| Cache hit/age/expired/stale rejects | No stale or expired cache reuse |
| Revocation visibility lag | Rollback does not slow revocation past policy |
| 401/403/429/5xx by route | Whether API behavior matches contract |
| Cross-tenant/wrong-audience canaries | Zero unauthorized successes |
| Client refresh/re-auth rate | No refresh storm |
| DB/cache/event consumer lag | Post-rollback state has converged |
| Fleet image/config hash | Zero pods with skewed versions |
| Gateway routing distribution | No opaque tokens sent to JWT-only RSs |

Metrics should have bounded labels; detailed drill-down belongs in restricted logs/traces. Never log raw access/refresh tokens.

## 55. Post-Rollback Verification: Do Not Check Only the Health Endpoint

Verification checklist in order:

1. All RS pods run the target image digest.
2. Configs/feature flags/issuer registrations are uniform.
3. AS issuance policy matches target state.
4. Introspection/JWKS endpoints and credentials work per profile.
5. Synthetic JWT/opaque positive tests pass.
6. Wrong issuer/audience/scope/tenant tests deny.
7. Expired/revoked token tests deny.
8. AS outage + expired cache tests fail closed.
9. Cache namespaces/TTLs/revoke fences are intact.
10. DB/event consumers have reconciled.
11. Gateway routes and Bearer propagation are accurate.
12. Client refresh/re-auth behavior is stable.
13. 401/403/5xx, p99, and AS attempts return to baseline.
14. Zero protected side effects in negative tests.
15. Security owner and service owner accept residual risk.

Green readiness probes only prove the process can receive traffic per probe. They do not prove token formats and revocation semantics are compatible.

## 56. Matrix of 48 Rollback Test Scenarios

| # | Scenario | Required outcome |
|---|---|---|
| 1 | Valid JWT | Allow per signature/issuer/audience |
| 2 | Expired JWT | Deny |
| 3 | JWT invalid signature | Deny |
| 4 | JWT wrong issuer | Deny |
| 5 | JWT wrong audience | Deny |
| 6 | JWT using non-allowlisted algorithm | Deny |
| 7 | Compromised JWT key still in JWKS cache | Deny per key-revocation policy |
| 8 | Active opaque to opaque RS | Introspect and authorize |
| 9 | Inactive opaque | Deny, do not retry as AS outage |
| 10 | Opaque to JWT-only RS | Do not parse as JWT |
| 11 | JWT to opaque-only RS | Per explicit compatibility policy, no blind fallback |
| 12 | Unknown token format | Deny |
| 13 | JWT-shaped opaque string | Never trust structure to authenticate |
| 14 | Client sends arbitrary issuer URL | Never build introspection URL |
| 15 | Dual-compatible RS receives JWT | Exact JWT validator |
| 16 | Dual-compatible RS receives opaque | Exact AS registration |
| 17 | JWT validation fails | Never automatically call arbitrary AS |
| 18 | Wrong AS caller credential | Dependency/config error, no principal |
| 19 | AS timeout, no fresh cache | Fail closed |
| 20 | AS 503, expired cache | Fail closed |
| 21 | AS active:true, wrong audience | Deny |
| 22 | AS active:true, insufficient scope | Deny |
| 23 | Tenant A token calls B route | Deny per tenant policy |
| 24 | Wrong owner ACL | Deny, no data/side effects |
| 25 | Opaque token issued before issuance rollback | Still has compatible verifier during overlap |
| 26 | Client refreshes after issuance rollback | Issues format per new policy |
| 27 | Revoked/reused refresh token | Issues no new access token |
| 28 | Opaque token revoked before rollback | Remains inactive after rollback |
| 29 | Old cache snapshot has active:true | Revoke fence prevents resurrection |
| 30 | Cache L2 copied to L1 | Preserves absolute notAfter |
| 31 | Cache entry past exp | Reject |
| 32 | In-flight active response after revoke | Does not write stale cache |
| 33 | JWKS key rotation during overlap | Old/new keys per approved window |
| 34 | Compromised signing key | Never roll back trust to compromised key |
| 35 | AS client secret rotated | All pods use right registration |
| 36 | Mixed RS versions after rollout | Tokens route only to compatible verifiers |
| 37 | Autoscaling boots old image | Deployment gate catches it |
| 38 | Gateway route rollback | Never bypasses filter chain |
| 39 | Encoded/trailing-slash path | Never drops out of security chain |
| 40 | AS outage liveness probe | No restart storm |
| 41 | DB snapshot restore | Revoke/audit state reconciled |
| 42 | Out-of-order event replay | Does not re-enable disabled registration |
| 43 | DLQ replay tenant mismatch | Reject/quarantine |
| 44 | Client SDK receives AS 503 | No refresh storm |
| 45 | Long-offline mobile client | Overlap policy upheld properly |
| 46 | Batch job runs after overlap | Old-format traffic detected/denied per policy |
| 47 | Rollback canary negative tests | Zero unauthorized successes |
| 48 | Full rollback verification | Metrics, client behavior, revocation, and security gates all pass |

Each test needs an appropriate oracle: Spring Security filter integration, AS HTTP stub, JWKS test server, Redis/DB integration, gateway E2E, or synthetic client. Never replace every negative case with a generic 401 assertion if the real reason is route/CSRF blocking before the validator.

## 57. Production Rollback Readiness Checklist

### Token/AS compatibility
- [ ] Compatibility matrix exists by RS version, token format, issuer, audience, and client registration.
- [ ] Whether the AS can introspect old JWTs is known; never assumed.
- [ ] Dual-read uses separate validators, trusted routing, and unknown-deny.
- [ ] Existing opaque tokens have a verification path during the rollback window.
- [ ] AS issuance rollback and verifier rollback are separated.
- [ ] Overlap window is based on token lifetime and client lifecycle.
- [ ] Refresh/re-issue flows have clear contracts.
- [ ] JWKS/public key overlap never rolls back compromised keys.
- [ ] AS introspection caller credentials have owners/rotation plans.

### Cache/data/runtime
- [ ] Cache schema/version/key context are compatible.
- [ ] Cache positive entries have exp/notAfter hard bounds.
- [ ] Revocation tombstones/fences cannot be overwritten by old snapshots.
- [ ] DB/event schemas use expand/contract.
- [ ] DB restores/replays include reconciliation.
- [ ] Mixed-fleet routing never sends tokens to the wrong verifier.
- [ ] Autoscaling templates/config versions are uniform.
- [ ] Gateway/downstream identity propagation is verified.
- [ ] Rollback never enables permit-all or default principals.

### Incident/verification
- [ ] Rollback triggers and decision owners exist.
- [ ] Runbook exists for stop/freeze/contain/switch/verify.
- [ ] Positive and negative token tests exist.
- [ ] AS unavailable, revoked/expired, wrong audience/tenant tests exist.
- [ ] Canary, observation window, and rollback deadline exist.
- [ ] Dashboards exist for token format, AS errors, cache age, revoke lag.
- [ ] Logs/traces are redacted, containing no bearer/refresh tokens/secrets.
- [ ] Client inventory covers mobile, batch, and service-to-service.
- [ ] Security owner approves residual risk before resuming.

## 58. Self-Check Questions

**1. Why can rolling back to an old binary cause opaque clients to receive 401s?**  
Because a JWT-only verifier cannot verify opaque tokens using local JWT signature validation.

**2. Does AS issuance rollback revoke already-issued tokens?**  
No. Old tokens may remain usable until expiry/revocation per AS semantics.

**3. Does dual validation mean trying JWT, failing, and then introspecting any token?**  
No. Two separate validators, routed by trusted registration; unknown/ambiguous must deny.

**4. Can an opaque token be converted into a JWT at the RS?**  
No. The RS is not the AS and has no authority to re-issue grants/tokens.

**5. Why must the introspection endpoint stay up during overlap?**  
So compatible RSs can continue verifying already-issued, still-valid opaque tokens.

**6. Can the JWT validator be turned off as soon as the AS starts issuing opaque tokens?**  
Only when client/token inventories and overlap policy prove no JWTs still need support.

**7. What does AS HTTP 401 on introspection prove?**  
Usually an RS caller credential/config failure; it does not prove the user token is invalid.

**8. Should an AS timeout construct a principal from sub in the request?**  
No. Fail closed when verified fresh state is unavailable.

**9. Can rollback restore a compromised private signing key?**  
No. Key compromise/revocation state must continue to be respected.

**10. Why are old cache snapshots dangerous?**  
They may contain pre-revocation active state and resurrect revoked tokens.

**11. What security bugs can a DB rollback cause?**  
Losing revoke tombstones, refresh-token reuse state, or re-enabling disabled clients/registrations.

**12. Why is a dual-compatible bridge RS needed?**  
To handle existing token formats while binaries/issuance policies are rolled back.

**13. Should a rollback feature flag default allow if the config service goes down?**  
No. Security-sensitive unknown states must deny.

**14. What does the opaqueToken() MockMvc helper prove?**  
Post-authentication authorization with a mock principal; it does not prove real HTTP introspection.

**15. What is the overlap window based on?**  
Access-token lifetime, refresh cadence, offline/batch client lifecycles, clock skew, and rollback windows.

**16. When wrong-audience/cross-tenant ALLOW is detected, what do you do?**  
Stop/contain, fail closed, preserve evidence, assess impact, revoke/invalidate per policy, and resume only after security approval.

**17. Should all opaque tokens be revoked in every rollback?**  
No. Revocation must follow incident/security policy; avoid unnecessary widespread lockouts.

**18. How do you confirm rollback is complete?**  
Images/configs/AS state are uniform, positive/negative tests pass, client behavior stabilizes, and revocation and metrics meet targets.

**19. When is rolling forward safer than rolling back?**  
When schemas/states changed incompatibly or the old binary cannot handle still-existing tokens.

**20. Core principle?**  
**Code, token issuance, verifiers, caches, and data are separate controls. Transition state only when the target understands all surviving credentials and preserves issuer/audience/scope/tenant/revocation invariants.**

## 59. References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): introspection request/response, active state, protected-resource caller context, and cache considerations.
- [RFC 7662 `2.1 — Introspection Request](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.1): POST form request and caller authentication.
- [RFC 7662 `2.2 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): active, scope, audience, expiry metadata.
- [RFC 7662 `4 — Implementation Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-4): caching, expiration, and revocation freshness.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revoke access/refresh token semantics.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer error semantics and WWW-Authenticate.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): current OAuth security guidance.
- [RFC 8707 — OAuth 2.0 Resource Indicators](https://www.rfc-editor.org/rfc/rfc8707.html): resource-specific audience.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained access tokens and proofs.
- [RFC 8705 — OAuth 2.0 Mutual TLS](https://www.rfc-editor.org/rfc/rfc8705.html): certificate-bound access tokens.
- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html): ID token semantics; do not confuse ID tokens with access tokens.
- [Spring Security — Servlet OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JwtDecoder, issuer/JWKS, and validators.
- [Spring Security — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): OpaqueTokenIntrospector and introspection.
- [Spring Security — Multiple HttpSecurity / SecurityFilterChain](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): chain matching and ordering.
- [Spring Security — Multi-tenancy](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/multitenancy.html): AuthenticationManagerResolver patterns.
- [Spring Security — MockMvc OAuth2 Test Support](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): opaqueToken test helper and scope.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): configuration and profiles.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, deny by default, and object-level checks.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret storage and rotation.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): credential/PII redaction.
- [Google SRE Workbook — Canarying Releases](https://sre.google/workbook/canarying-releases/): staged rollout and comparison.
- [Google SRE Workbook — Rollbacks](https://sre.google/workbook/rollbacks/): release rollback planning and safety.

> **Takeaway:** **Migration rollback is not just redeploying the old image.** When moving from JWT to opaque, already-issued tokens can continue existing after the AS changes issuance policy; the old RS may not understand new tokens. Prepare a dual-compatible verifier/bridge, overlap window, client re-issuance, and compatibility matrix before rollout. Separate binary rollback, AS issuance, JWKS/credentials, cache, and database; preserve revoke/expiry/issuer/audience/scope/tenant invariants. When the AS is unavailable and no verified fresh cache exists, fail closed. When wrong-audience, cross-tenant, or revoked tokens get ALLOW, stop/contain and handle as a security incident. **End rollback only when positive and negative tests, client cohorts, mixed fleet, cache/data state, and operational metrics all prove the system has returned to a compatible, safe state.**
