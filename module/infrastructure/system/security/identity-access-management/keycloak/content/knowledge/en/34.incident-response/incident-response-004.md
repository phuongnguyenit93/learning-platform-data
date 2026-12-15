# Evaluating Whether Tokens Remain Accepted by APIs After Revocation

## 1. The Problem That Must Be Proven

An administrator has logged out a user, revoked a token, or disabled a client in Keycloak, yet requests to an API still succeed. This may be a known architectural limitation, an unrefreshed cache, an incorrectly scoped revocation operation, or an enforcement bug at the API. Looking only at the status in the Admin Console is not enough to distinguish these causes.

The objective of this lesson is to evaluate evidence: which tokens were handled, which APIs still accept them, over what time window, and why. The content applies to Keycloak together with APIs in any language/framework; the focus is on protocols, state, and actual verification paths.

After this lesson, learners will be able to:

- Distinguish logout, token revocation, session revocation, disabling a user/client, and rotating credentials.
- Identify whether an API verifies JWTs locally, calls introspection, or uses another state mechanism.
- Design a revocation experiment with a baseline, control tokens, and clear timestamps.
- Correctly interpret introspection results, HTTP statuses, and access-decision logs.
- Measure the window during which APIs still accept tokens and propose narrowing measures based on risk.

Examples use the `workforce` realm, application client `portal`, and resource server `orders-api`. This is an illustrative configuration. Specific behaviors must be verified on the exact Keycloak version, verification library, gateway, and deployed topology.

## 2. “Revocation” Can Mean Different Operations

| Operation | Direct Target | What Should Not Be Assumed |
| --- | --- | --- |
| Delete application cookies/sessions | End local login | All tokens issued at Keycloak are invalidated across all APIs |
| Logout SSO session | End the related login session | All issued JWT access tokens are immediately rejected by local APIs |
| Call token revocation endpoint | Revoke tokens/grants per server capabilities and policy | HTTP success proves every resource server has updated |
| Revoke user sessions | Prevent continued session use under new state | Every API looks up session state on every request |
| Disable user | Block capability based on user state | Old tokens automatically change their contents or signature |
| Disable client | Prevent/limit client activity per configuration | All old tokens for that client vanish from APIs |
| Rotate client secret or client key | Prevent client authentication with old credentials | Already-issued access tokens automatically lose validity |
| Remove role | Change user's source permissions | Role claims inside old JWTs are rewritten |
| Update not-before policy | Set a revocation cutoff within supported scopes | Any arbitrary JWT library automatically knows the new cutoff |

In Keycloak, documentation distinguishes signing out sessions from handling circulating access tokens; pushing revocation policies also depends on whether integrated clients support it. [Session revocation and client-side limits](https://www.keycloak.org/docs/latest/server_admin/index.html#_sessions)

Before investigating, write down the exact operation executed, target object, realm, timestamp, and outcome. Saying “revoked the user” does not specify whether you mean sessions, consent, offline access, or a particular token.

## 3. Why Can a Revoked Token Still Pass an API?

### 3.1. Local JWTs Do Not Automatically Query Current State

An API may verify a JWT in these steps:

```text
Valid signature under a trusted key
    + correct issuer
    + correct audience
    + valid lifetime and token constraints
    + sufficient scope/role and business permissions
        -> accept request
```

If the processing path does not query Keycloak or a revocation state store, the API only knows what is inside the token and its local configuration. A state-changing operation in Keycloak does not alter an already-issued JWT string.

The `exp`, `nbf`, and `iat` claims have distinct semantics. `exp` is expiration time; `nbf` is the not-before time; `iat` describes issuance time. They do not inherently carry a revocation list updated over time. [Registered JWT claims, RFC 7519](https://www.rfc-editor.org/rfc/rfc7519.html)

Do not confuse the `nbf` claim inside a token with a new not-before/revocation policy set in Keycloak. Old tokens are not automatically rewritten to contain a newly modified policy cutoff.

### 3.2. Introspection Provides State but Introduces Latency

Another verification path:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API/Gateway
    participant S as Token Verification Cache
    participant K as Keycloak
    C->>A: Bearer access token
    A->>S: Is a policy-usable cached result available?
    alt Cache miss or fresh check needed
        A->>K: Client-authenticated introspection
        K-->>A: active and permitted metadata
        A->>S: Store result per TTL/policy
    else Valid cached result present
        S-->>A: Stored result
    end
    A->>A: Check audience/scope and business permissions
    A-->>C: Accept or reject
```

If the cache still stores `active=true`, the API may not yet observe the new state. RFC 7662 explicitly notes the trade-off between freshness and query load; a result with `exp` must not be cached past that expiration time. [Token introspection and caching](https://www.rfc-editor.org/rfc/rfc7662.html)

Ask whether the API actually calls introspection or merely supports calling it in configuration. Some systems only introspect when claims are missing or along a separate request path; do not infer the entire API is checked online.

### 3.3. Application Sessions Can Replace Tokens Downstream

A gateway may accept a token once and then establish a local session or pass identity via internal headers. The backend may then never inspect the original token again. A token being blocked at one hop does not prove a session derived from it has been terminated.

Therefore, trace from the external request to the final decision: who verifies, who caches, who creates sessions, and who enforces permissions.

## 4. Three Independent Questions

A thorough evaluation must answer:

1. **State at Keycloak:** was the target token/session/grant processed by the revocation action?
2. **Continued issuance capability:** can the client still exchange a refresh/offline token or re-authenticate to obtain new tokens?
3. **Access capability using the old token:** does a specific API still accept the exact previously issued token?

The outcome might be:

```text
Session ended
Refresh no longer succeeds
Old access token is still accepted until exp by API performing local JWT validation
```

These three lines are not self-contradictory. The question is whether that behavior satisfies the system's revocation commitments.

Conversely, an API rejecting old tokens while the client can still acquire new tokens using exposed credentials fails to achieve the goal of stopping continued access by the subject. Response must address both the issuance source and consumption points.

## 5. Preparing a Properly Scoped Experiment

### 5.1. Lock Down the Revocation Requirement

| Sample Requirement | What Must Be Proven |
| --- | --- |
| Old tokens usable until expiration | API rejects after expiration and allowed clock leeway |
| Blocked within a target timeframe | Measure the entire distribution/cache path and replicas |
| Blocked immediately for sensitive operations | Requires an appropriate check at the point of action, not just TTL |
| Block only one token | Other tokens or sessions outside scope still follow contract |
| Block all access for a user | Account for multiple clients, sessions, offline access, and new issuance |
| Block a client with exposed secret | Account for credentials, service account, and issued tokens |

Do not treat Keycloak's default numbers as business requirements. Targets must reflect API sensitivity and the chosen enforcement mechanism.

### 5.2. Create a Control Set

In a test environment or authorized incident scope, prepare:

| Reference | Purpose |
| --- | --- |
| `AT-old` | Valid access token that will be affected by the tested operation |
| `RT-old` | Companion refresh token if testing continued issuance capability |
| `AT-control` | Token of a subject/session outside the defined revocation scope |
| `AT-new` | New token after the operation if policy allows re-issuance |
| Request without token | Verify the route is genuinely protected |
| Request with invalid token | Verify the API does not accidentally accept every request |

Do not store raw token strings in report tables. Keep tokens in a protected test store; use internal references to link results.

Each revocation test requires its own clean initial condition. Do not log out, disable the user, delete consent, and rotate the secret simultaneously and then conclude which operation caused the API to reject.

### 5.3. Choose a Read-Only Yet Genuinely Protected Request

Example test endpoint returning minimal identity context:

```http
GET /test/whoami HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <AT_OLD>
Cache-Control: no-cache
```

This is an illustrative request, not a default Keycloak endpoint. The test endpoint must sit under the corresponding protection mechanism of the API being evaluated, not return success unconditionally for every request.

Verify that the response genuinely comes from the backend and reflects the expected identity. A request `Cache-Control` header does not substitute for safe cache configuration on proxies/servers; do not let cached responses create false results indicating the token is still accepted by the API.

Do not use data-writing operations or financial transactions merely to check whether a token is still alive when an equivalently protected read operation is available.

## 6. Confirming the Baseline Before Revocation

Before the revocation timestamp, prove:

- `AT-old` successfully calls the exact endpoint with the expected identity.
- Requests without a token or with an invalid token are rejected at the expected layer.
- `AT-control` produces baseline-consistent results.
- Token lifetime has enough margin to observe revocation effects before `exp` if that is the objective.
- If using introspection for cross-checking, the same token and same introspection client return valid status before the operation.
- Request path, instance, and verification mode have been identified.

If a token could not call the API even before revocation, its rejection afterward proves nothing about the mechanism.

If introspection already returned `active=false` prior to revocation, do not use it as evidence that the subsequent operation deactivated the token. Resolve client authorization, audience, or wrong endpoint issues first.

Synchronize clocks and record timestamps with timezones. JWT `iat` and `exp` are typically NumericDate (seconds); do not confuse seconds with milliseconds when calculating remaining lifetime.

## 7. Executing Revocation and Recording Timestamps

### 7.1. Reading the Revocation Endpoint Result Accurately

Keycloak provides a per-realm token revocation endpoint supporting access/refresh tokens per documentation. [Keycloak revoke and introspect endpoints](https://www.keycloak.org/securing-apps/oidc-layers)

Illustrative request skeleton for a client using an appropriate authentication method:

```http
POST /realms/workforce/protocol/openid-connect/revoke HTTP/1.1
Host: sso.example.com
Authorization: Basic <CLIENT_CREDENTIALS_ENCODED>
Content-Type: application/x-www-form-urlencoded

token=<TOKEN_FORM_ENCODED>&token_type_hint=refresh_token
```

Placeholders must be substituted and encoded properly by a library. The client must be authenticated/identified according to its registered model and the token must fall within the scope it is allowed to revoke. Do not send tokens in query strings or log full bodies.

Per RFC 7009, HTTP `200` is returned both when a token is successfully revoked and when the submitted token was already invalid. Therefore, `200` alone does not prove you selected the right token, realm, and target object. Baseline and post-action checks are required. [Revocation response, RFC 7009](https://www.rfc-editor.org/rfc/rfc7009.html)

On errors or timeouts, do not record “revoked” merely because a request was sent. Distinguish requests that never reached the server, error responses, and unknown outcomes after transmission.

### 7.2. Observation Timeline

```text
T_base: prove AT-old is currently accepted by the API
T_req: send revocation operation
T_ack: receive confirmation response for operation
T_last_accept: last time API was observed accepting AT-old
T_first_reject: first time API was observed rejecting AT-old
T_exp: token exp timestamp
T_verify: verify results across chosen replicas/routes
```

Do not treat `T_req` or `T_ack` as proof the API stopped accepting the token. Those are control-plane milestones; `T_first_reject` is the observation milestone on the data plane.

A single sample only reveals behavior at that instant. If last acceptance occurred at 10:00:20 and first rejection at 10:00:25, the state transition lies within that observation interval, not known to exact millisecond precision.

### 7.3. Resend the Exact Same Token Without Letting SDKs Auto-Replace It

Many HTTP clients or application libraries automatically refresh when an old token expires or is rejected. If post-revocation requests silently use a new token, success does not prove `AT-old` remains valid.

In experiments, pin the tested token reference and track appropriate metadata. Do not print tokens into logs to compare them. Ensure no application cookie or fallback authentication mechanism lets requests succeed independently of the Bearer token under evaluation.

## 8. Using Introspection as a Cross-Check

### 8.1. Request Structure

```http
POST /realms/workforce/protocol/openid-connect/token/introspect HTTP/1.1
Host: sso.example.com
Authorization: Basic <RESOURCE_SERVER_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

token=<AT_OLD_FORM_ENCODED>&token_type_hint=access_token
```

Minimal response may be:

```json
{
  "active": false
}
```

Or an active response with permitted metadata. HTTP `200` on introspection means the request was processed per protocol; you must read the boolean `active`. Do not treat `active` as a string and do not use truthiness checks that evaluate the string `"false"` as true.

### 8.2. Introspection Client and Audience

Keycloak's introspection endpoint is intended for confidential clients per documentation. Version policies may also check audience or restrict which clients can view token state. Refresh/offline tokens relate to the issuing client specifically; do not assume an arbitrary administrative service account can introspect every token. [Introspection and audience validation](https://www.keycloak.org/docs/latest/server_admin/index.html#_audience)

Verify the exact same configuration returned `active=true` for `AT-old` before the operation. An `active=false` caused by an unauthorized client or a token outside visible scope does not prove global revocation.

Do not disable audience validation merely to get a convenient test result. Pick a client properly authorized to inspect the resource and check version policy.

### 8.3. `active=true` Does Not Automatically Permit Every Action

Even for an active token, the API must still validate audience, scope, tenant, and permissions on the specific object. Introspection does not turn a token meant for API A into valid credentials at API B.

Conversely, a request returning `403` due to missing business permissions may have already accepted the token's identity during authentication. Do not use an arbitrary `403` to conclude a token was revoked.

## 9. Interpreting Result Combinations

Assuming a valid baseline exists and an incorrect introspection client has been ruled out:

| Cross-Check State | API with Same Old Token | Interpretation Path |
| --- | --- | --- |
| Introspection inactive | API still grants access | API may validate locally, retain an active cache, use local sessions, or have an enforcement bug |
| Introspection inactive | API rejects due to invalid token | Consistent with fresh state-checking path; measure latency/scope |
| Introspection active | API still grants access | Scope may not have been revoked properly or operation does not deactivate token by design |
| Introspection active | API rejects | May be audience/scope, data permissions, separate policy, or another error |
| Refresh rejected | API still grants access | Continued issuance may be blocked while old access token remains locally valid |
| API intermittently allows/blocks | Same token, same logical route | Check replica, cache, route, or auth-mechanism divergence |

This table guides investigation rather than serving as a conclusion from a single pair of responses. Decision logs, timestamps, node identifiers, and verification modes are needed to confirm.

Invalid Bearer tokens are typically handled with `401` and an appropriate challenge; insufficient scope typically relates to `403`. Error codes and application representations must still be verified against its contract. [Bearer token error handling, RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html)

## 10. Measuring the Remaining Token Acceptance Window

### 10.1. With Purely Local JWT Verification

If an API validates lifetime properly on every request and holds no revocation state, the remaining acceptance window primarily depends on:

```text
time remaining until exp
+ configured leeway
+ actual clock skew within observed bounds
```

This estimates the window for that token-verification path, not a guarantee for the whole application. If the token created a longer-lived local session without re-checking, session behavior may exceed this interval.

Changing Access Token Lifespan in Keycloak only affects tokens issued under the new configuration; already-issued tokens retain their old `exp`. Do not report that the window shrank simply because you just edited the TTL.

### 10.2. With Introspection or a State Store

Factors to measure include:

- Time for new state to take effect at the verification source.
- Active cache TTL at the gateway, API, or library.
- Invalidation/event propagation time, if any.
- Skew across replicas or deployment regions.
- In-flight requests already being processed when state changed.

Do not mechanically sum all TTLs to claim a “guaranteed time.” Parallel paths, nested caches, and branches that bypass a cache can exist. Measure timelines at each hop and take the observed range.

### 10.3. Replica Coverage and Certainty

One blocked request does not prove every replica has updated. Track instance IDs via internal logs or controlled observability mechanisms, and sample across the actual load-balancing path.

You can record:

```text
Replica A: rejected prior to observation milestone X
Replica B: still accepted at milestone Y, rejected at milestone Z
Replica C unverified due to missing corresponding sample
```

Do not replace a required guarantee bound with an average or p95 value. If policy requires every request to be blocked after a deadline, a single stale replica remains a gap even if most requests are rejected.

### 10.4. Requests Received Prior to Revocation

A request authenticated before revocation may finish after revocation. Distinguish these from new requests initiated afterward.

If a sensitive operation must be blocked even at the moment of committing data changes, the architecture may need a re-check at the appropriate business boundary. Authentication at request entry does not automatically cancel long-running tasks when state changes mid-flight.

## 11. Causes of Misassessment

| Mistake | Why It Leads to False Conclusions |
| --- | --- |
| SDK auto-refreshes token | Successful request may have used a new token |
| Sending both cookie and Bearer token | Server may use the cookie session instead of the tested token |
| Response served by cache | Backend never re-evaluated access permissions |
| Endpoint is actually public | Invalid token still receives success |
| Testing only a route lacking scope | `403` may be missing permissions, not revocation |
| Wrong introspection client permissions/audience | `active=false` does not reflect the tested operation's effect |
| Token expired naturally during test | Rejection may be due to `exp`, not revocation |
| Confusing seconds and milliseconds | Wrong lifetime estimate |
| Changing multiple policies at once | Cannot tell which measure produced the result |
| Testing only one node | Misses divergent caches/configs |
| Clearing cache before measuring baseline | Fails to observe normal behavior requiring assessment |
| Calling API with an ID token | Testing the wrong token type |

Do not alter `exp` inside a payload to create an “expired test token” and then skip signature validation. Issue test tokens with appropriate lifetimes or wait until the milestone in a controlled test. Disabling signature checks fundamentally alters the object under evaluation.

## 12. Measures to Narrow the Risk Window

### 12.1. Short-Lived Access Tokens

The advantage is limiting how long a self-contained token can be accepted without per-request state checks. The trade-off is higher refresh frequency and reliance on keeping refresh tokens secure.

This measure does not replace revoking credentials or sessions when an attacker can still acquire new tokens. Both the issuance source and APIs must be checked.

### 12.2. Introspection with Bounded Caching

Suitable when APIs need fresher state. Define active TTL, cache-miss behavior, timeouts, and source-failure handling. For sensitive operations, do not treat introspection failure as proof a token is active.

Decisions when the state source is unavailable must be designed around risk and operability. An unconditional JWT-acceptance fallback can defeat the rapid-revocation guarantee the system relies upon.

### 12.3. Denylists or Revocation Cutoffs at Resource Servers

A system may add a token/session blocklist or per-user/client revocation cutoff. When designing it, consider:

- Token or session identifiers must come from verified data.
- Lookup keys must distinguish issuer and context; do not assume a `jti` or `sid` value is globally unique.
- Block entries must be retained until all associated tokens can no longer be accepted under lifetime/leeway.
- Issuance-timestamp resolution and race conditions require testing if using a cutoff.
- Every replica must receive/query the state consistently.
- Caching of the blocklist itself introduces a window that must be measured.

This is an architecturally designed supplementary mechanism, not a Keycloak toggle automatically understood by every API. Use maintained libraries and protocols rather than replacing a JWT verifier with a naive list lookup.

### 12.4. Terminating Application Sessions

If an application creates sessions from tokens, back-channel logout or a model-appropriate session-invalidation mechanism is needed. Verify the session store actually changes and replicas block new requests, not merely that an HTTP logout notification was received.

### 12.5. Temporary Isolation During an Incident

When administrative tokens or sensitive privileges may still be usable and revocation is unverified, restricting network/gateway paths or disabling functionality within affected scope can be an appropriate containment measure.

Document impact and removal criteria. Do not treat temporary ingress blocking as proof that underlying token revocation is fixed; root causes must still be verified after isolation.

## 13. Cases Requiring Separate Testing

### Service Accounts

Service accounts typically obtain tokens via client credentials or equivalent mechanisms. Logging out a human user does not affect a service account's credentials. Rotating secrets blocks using the old secret to request new tokens per policy, yet local APIs still need handling for already-issued tokens.

### Offline Access

Offline tokens have a different lifecycle and scope from online SSO sessions. Online session revocation must not be cited as proof all offline access is gone. Verify the exact client and offline/consent operations of the running version.

### Token Exchange

If a token was exchanged for another token targeting a downstream API, determine the actual revocation relationship. Do not infer revoking the upstream token automatically deactivates all downstream tokens. Include relevant tokens/issuers/audiences in the test matrix.

### Multiple Issuers or Tenants

A blocking mechanism keyed by user ID without issuer/tenant context may over-block or miss targets. Baselines and controls must include a token from another realm/tenant to verify boundaries.

### Long-Lived Connections and Background Jobs

WebSockets, streams, or already-accepted jobs might not re-run token middleware for every message/action. Define criteria for re-verification timing and task cancellation; do not use a single short HTTP request to represent all connection types.

## 14. Verifiable Results Reporting

A test record should include:

```text
Test/Incident ID:
Keycloak and API/gateway versions:
Issuer, client, and resource:
Actual verification mechanism:
Cache and failure policy when state source errors:

Token reference: AT-old (contains no token string)
Pre-operation baseline:
Exact revocation operation and scope:
T_req / T_ack:
T_last_accept / T_first_reject:
Configured exp and leeway:
Sampled replicas/routes:
Introspection and refresh cross-check:
Control token:

Conclusion against requirements:
Evidence limitations:
Retained containment measures:
Remediation actions and re-testing:
```

Example clear conclusion:

> Test session refresh was rejected after logout. The locally validating JWT API continued accepting the old access token until near exp and rejected it in the subsequent sample. No stateful revocation mechanism exists at the API, so the current design does not meet the requirement to block within a target window shorter than token lifetime.

Do not record “revoke failed” merely because an old token still works without distinguishing the operation and enforcement point. Likewise, do not record “now safe” just because Keycloak returned `200` or one replica rejected it.

## 15. Lab Exercise

In a test environment, stand up two observable API paths: one performing local JWT validation and one using introspection with explicitly configured caching. If both are unavailable, document the exact actual path and test limitations.

Steps:

1. Issue test tokens and prove the protected endpoint baseline.
2. Record necessary metadata and token references without logging credentials.
3. Choose one operation, such as session logout or revocation, with a defined scope.
4. Keep `AT-old` unchanged, sample requests after the operation, and confirm the client does not auto-refresh.
5. Cross-check introspection, refresh capability, and the control token.
6. Measure the transition interval from acceptance to rejection across observable replicas.
7. Vary one factor such as cache TTL in the test environment and repeat with a fresh set of tokens/transactions.
8. Write the conclusion against business requirements and state unverified portions.

The lab is complete when learners can explain why the API accepts or rejects old tokens, the difference between Keycloak state and API decisions, and the measured risk window. This is the evidence required before relying on “token revocation” as a containment measure in a real incident.
