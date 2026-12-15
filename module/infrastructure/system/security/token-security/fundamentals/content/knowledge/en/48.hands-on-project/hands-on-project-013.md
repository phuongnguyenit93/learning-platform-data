# Simulate an Incident and Perform Revocation

In this hands-on project, you will investigate an access token showing signs of theft, identify a replayed refresh token, revoke the token family, and verify that Resource Servers stop accepting affected credentials. The exercise walks through the full response loop: detection, evidence preservation, containment, revocation, propagation verification, and post-incident reporting.

This project belongs to the **Hands-on Project** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Content exercises JWTs, opaque access tokens, refresh token rotation, OAuth 2.0 revocation, and token introspection. All exercises use dummy data in an isolated local/lab environment; never use production tokens, accounts, or endpoints.

## 1. Objectives and Expected Outcomes

Upon completion, you can:

- Recognize events indicating a token may have been stolen or replayed.
- Correlate access tokens with subject, client, session, and refresh-token family using safe fingerprints.
- Distinguish expired tokens, revoked tokens, and tokens rejected for wrong audience/scope.
- Execute refresh token or token family revocation at the Authorization Server.
- Explain why revoking a refresh token does not automatically invalidate all already-issued JWT access tokens immediately.
- Verify revocation status via introspection or denylist/version-check mechanisms.
- Verify all Resource Server instances and caches have received the revocation state.
- Write an incident report containing timeline, impact scope, actions, and verification evidence.

**Completion condition:** compromised tokens can no longer be used per the lab's revocation policy; old refresh tokens cannot issue new access tokens; target services reject affected credentials; evidence contains no plaintext bearer tokens.

## 2. Incident Scenario

A simulated user `user-1042` logs into the `web-client` application. The Authorization Server issues an access token and a refresh token belonging to session `session-77`, token family `family-77`.

1. The user uses refresh token `RT-01` to obtain a new access token. The Authorization Server rotates successfully, marking `RT-01` used and issuing `RT-02`.
2. Another request reuses `RT-01` after rotation from an unfamiliar network source. This is refresh-token reuse.
3. `orders-api` observes the session's access token being used from two sources with incompatible behavior; some requests access sensitive data.
4. The operations team must determine the scope, revoke the token family, handle already-issued access tokens, and verify APIs no longer accept the affected credentials.

IDs, IPs, timestamps, and tokens in the lab are dummy data. Use fingerprints to correlate events; never store or include real tokens in logs, tickets, or reports.

## 3. Lab Model

| Component | Responsibility |
| --- | --- |
| Authorization Server (AS) | Issues access/refresh tokens, manages token families, rotation, and revocation |
| `orders-api` | Resource Server receiving access tokens and checking order-read permissions |
| `billing-api` | Second Resource Server to verify revocation propagation across multiple services |
| Event store / audit log | Stores redacted security events, timelines, and investigation results |

~~~mermaid
flowchart LR
    U["Lab client"] -->|"Login / refresh"| AS["Authorization Server"]
    AS -->|"Access token"| U
    U -->|"Bearer token"| O["orders-api"]
    U -->|"Bearer token"| B["billing-api"]
    AS -->|"Introspection / revoke state"| O
    AS -->|"Introspection / revoke state"| B
    AS --> E["Security events"]
    O --> E
    B --> E
    E --> IR["Incident response"]
~~~

### Token States in the Lab

| Object | Initial State | After Rotation | After Incident Revoke |
| --- | --- | --- | --- |
| `RT-01` | ACTIVE | ROTATED/USED | REVOKED or REUSE_DETECTED |
| `RT-02` | Does not exist yet | ACTIVE | REVOKED with family |
| Access token `AT-01` | ACTIVE | May remain valid until `exp` | REVOKED per lab policy |
| Access token `AT-02` | Does not exist yet | ACTIVE | REVOKED per lab policy |
| `family-77` | ACTIVE | ACTIVE | REVOKED |
| `session-77` | ACTIVE | ACTIVE | REVOKED |

Exact states depend on how the Authorization Server manages tokens. When reuse of a rotated refresh token is detected, the lab applies the policy to the entire family because the server cannot assume which request is the legitimate owner and which is the thief.

## 4. Environment Setup and Safety Rules

Before starting:

- Use an Authorization Server, Resource Servers, and event store running locally or in an isolated sandbox.
- Create users, OAuth clients, signing keys, and refresh tokens strictly for the lab.
- Use local/test HTTPS if supported by the lab; never transmit credentials over public networks.
- Disable integrations with production issuers, databases, or APIs.
- Never use access tokens/refresh tokens from real accounts.
- Never log raw tokens, Authorization headers, client secrets, or private keys.
- Prepare a lab data reset operation so you can re-run from the initial state.

If the lab uses JWTs, generate tokens with a test signing key and keep the private key out of source control. If the lab uses opaque tokens, store random tokens and record only fingerprints/HMACs in audit events.

### Dummy Dataset

| Attribute | Lab Value |
| --- | --- |
| Subject | `user-1042` |
| OAuth client | `web-client` |
| Session | `session-77` |
| Refresh-token family | `family-77` |
| First refresh token | `RT-01` |
| Post-rotation refresh token | `RT-02` |
| Resource servers | `orders-api`, `billing-api` |
| Access scopes | `orders:read`, `billing:read` |
| Incident ID | `INC-2026-0077` |

`RT-01` and `RT-02` are reference labels only. When practicing, the program must generate real random tokens; never use these label strings as bearer credentials.

## 5. Step 1 — Create the Initial Session and Tokens

Log in the simulated user via Authorization Code Flow with PKCE or use a test-only token issuance helper. Record:

- Authenticated subject and client.
- Session ID and refresh-token family ID.
- Access token audience and scopes.
- Issuance time, access token expiry, and refresh token expiry.
- Token fingerprint/HMAC for event correlation.

Example verified JWT access token metadata:

~~~json
{
  "iss": "https://as.lab.example/",
  "sub": "user-1042",
  "aud": ["orders-api", "billing-api"],
  "client_id": "web-client",
  "scope": "orders:read billing:read",
  "iat": 1795400000,
  "exp": 1795400900,
  "jti": "at-01",
  "sid": "session-77"
}
~~~

The payload is only a decoded example, not proof of verification. Resource Servers must verify signature, issuer, audience, timestamps, token type, and permissions per configuration. Never trust a payload merely because it can be decoded.

Test calling both APIs:

~~~http
GET /api/orders HTTP/1.1
Host: orders.lab.example
Authorization: Bearer <LAB_ACCESS_TOKEN>
~~~

~~~http
GET /api/billing/summary HTTP/1.1
Host: billing.lab.example
Authorization: Bearer <LAB_ACCESS_TOKEN>
~~~

Initial calls should succeed if tokens and scopes are properly configured. Record request IDs, outcomes, services, and token fingerprints; redact the Authorization header before logging.

## 6. Step 2 — Rotate the Refresh Token

Use the first refresh token to obtain a new access token. The Authorization Server performs rotation:

1. Verifies the refresh token, client binding, session, and token family state.
2. Marks the old refresh token as used.
3. Issues a new refresh token belonging to the same family.
4. Issues a new access token with permitted audiences/scopes.
5. Emits a security event for the rotation.

Illustrative request:

~~~http
POST /oauth/token HTTP/1.1
Host: as.lab.example
Authorization: Basic <LAB_CLIENT_AUTH>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<LAB_REFRESH_TOKEN_RT_01>
~~~

Sample response:

~~~json
{
  "access_token": "<LAB_ACCESS_TOKEN_AT_02>",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "<LAB_REFRESH_TOKEN_RT_02>"
}
~~~

After receiving the response, the client must atomically store the new refresh token and remove the old copy from active state. Never allow multiple threads or tabs to refresh the same token simultaneously without synchronization.

Verify audit events show:

- Family remains `family-77`.
- `RT-01` is marked USED/ROTATED.
- `RT-02` becomes the active refresh token.
- No raw tokens appear in logs.

## 7. Step 3 — Simulate Compromise Indicators

Create two events in the lab.

**Event A: replay the old refresh token.** Re-send `RT-01` after rotation succeeded. The Authorization Server must recognize the already-used token and detect reuse.

~~~http
POST /oauth/token HTTP/1.1
Host: as.lab.example
Authorization: Basic <LAB_CLIENT_AUTH>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<LAB_REFRESH_TOKEN_RT_01>
~~~

Expected result: the request is rejected per policy, typically with an invalid grant error; the server emits a `refresh.reuse_detected` event linked to `family-77`. Do not disclose to the caller whether the token is still valid.

**Event B: anomalous access token activity.** Send requests to the Resource Server using `AT-01` or `AT-02` from a test client simulating a different origin. Generate events with:

- Same token fingerprint but different network/device source compared to baseline.
- Distinct request IDs and timestamps.
- API and action invoked.
- Authentication and authorization outcomes.

No high-volume traffic is needed. Generate just a few controlled requests to prove correlation and alerting.

## 8. Step 4 — Investigate and Preserve Evidence

Before revoking, build a timeline from related events. Never copy bearer tokens into reports.

| Timestamp | Event | Evidence to Inspect |
| --- | --- | --- |
| T0 | User login | Subject, client, session, family, issuer, audience |
| T1 | Refresh rotation succeeded | Old/new fingerprints, USED/ACTIVE status, request ID |
| T2 | Old refresh token re-submitted | Reuse detection, client auth, request source, family ID |
| T3 | Access token used from anomalous source | Fingerprint, service, source context, scope, action |
| T4 | Incident opened | Incident ID, owner, severity, initial scope |

### Investigation Questions

1. Did the old refresh token actually rotate before its subsequent reuse?
2. Do both requests share the same token family and client?
3. Could this be a concurrent retry or race condition from a legitimate client?
4. Which access tokens were issued from the affected family/session?
5. Which services accepted those tokens and during what timeframe?
6. Were tokens used to access tenants or data outside normal scope?
7. Are there signs that client secrets, private keys, or session cookies were also exposed?

Refresh token reuse after rotation is a strong signal, though concurrency and retry behavior must be considered. When policy requires immediate containment, revoke the family and continue investigating afterward; never delay protective actions just to finish answering every question.

## 9. Step 5 — Execute Revocation

Choose the revocation scope based on evidence and token linkability:

| Scope | When to Use | Action |
| --- | --- | --- |
| Single access token | Only one specific token is exposed and identifiable | Revoke token or block by `jti`/fingerprint |
| Single refresh token | One refresh token is exposed and policy does not require revoking the whole family | Revoke token; check related newer tokens |
| Refresh-token family | Reuse detected after rotation or suspected session-wide compromise | Revoke family and all active refresh tokens in the family |
| Session/grant | Need to terminate the user/client authorization session | Revoke session/grant per AS policy |
| Client credential | Workload client secret/private key compromised | Disable/rotate credential, inspect related grants and tokens |

In this scenario, choose **revoking the entire `family-77` and `session-77`** because an old refresh token was replayed after rotation. The Authorization Server must mark `RT-01` and `RT-02` unusable, block new token issuance from that family, and record an audit event.

### Calling the OAuth 2.0 Token Revocation Endpoint

RFC 7009 defines the revocation endpoint. The client authenticates as required by the Authorization Server and sends the token to revoke over HTTPS:

~~~http
POST /oauth/revoke HTTP/1.1
Host: as.lab.example
Authorization: Basic <LAB_CLIENT_AUTH>
Content-Type: application/x-www-form-urlencoded

token=<LAB_REFRESH_TOKEN_RT_02>&token_type_hint=refresh_token
~~~

A typical success response is:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
~~~

Per RFC 7009, a 200 response does not tell the client whether the token was previously valid or already revoked; the endpoint avoids leaking token state. Whether revoking one refresh token revokes the entire family/session depends on Authorization Server policy. If the AS provides dedicated family/session revocation, use the protected and audited internal management API; do not assume a single RFC 7009 call automatically revokes all related tokens.

In the lab, execute both parts per policy:

1. Revoke the active refresh token and `family-77`.
2. Revoke `session-77` and prevent issuing new refresh tokens from that session.
3. Mark access tokens issued from the affected family/session so Resource Servers reject them per the chosen mechanism.
4. Record the operator actor, incident ID, reason, timestamp, and revocation scope.

Never place real tokens into command history or shell transcripts if the environment retains history. Use lab fixtures/secret injection.

## 10. Step 6 — Handle Already-Issued Access Tokens

This step is easily overlooked. Revoking a refresh token prevents obtaining new access tokens with that refresh token. It **does not automatically invalidate self-contained JWT access tokens being verified offline by Resource Servers immediately**.

Choose the mechanism based on access token type:

### Opaque Access Tokens

Resource Servers call the introspection endpoint or check status via a mechanism provided by the Authorization Server. After revocation, the response must show the token is no longer active:

~~~json
{
  "active": false
}
~~~

If Resource Servers cache introspection results, you must account for TTL and cache invalidation; otherwise, tokens may remain accepted during the stale cache window.

### Self-Contained JWT Access Tokens

JWTs can be verified offline via signature, issuer, audience, and timestamps. If Resource Servers do not check external state, signed tokens can still be accepted until `exp`.

To revoke early, the architecture can use one or a combination of:

- Denylist by `jti` or token fingerprint at Resource Servers.
- Session/authorization version checks by `sid` or subject/session state.
- Revocation events broadcast to gateways and all Resource Servers, paired with cache invalidation.
- Introspection or authorization-state checks for sensitive endpoints.
- Short access token lifetimes to bound the validity window when immediate revocation is unavailable.

Never treat deleting a signing key or rotating all issuer keys as a routine way to revoke a single token; that action invalidates tokens en masse and causes outages. Perform emergency key rotation only when a private signing key is actually compromised, under its dedicated procedure.

### Example Denylist Check

Illustrative logic at a Resource Server after JWT verification:

~~~java
public void rejectIfRevoked(Jwt verifiedJwt) {
    String jwtId = verifiedJwt.getId();
    String sessionId = verifiedJwt.getClaimAsString("sid");

    if (jwtId != null && revocationStore.isTokenRevoked(jwtId)) {
        throw new InvalidBearerTokenException("Token revoked");
    }

    if (sessionId != null && revocationStore.isSessionRevoked(sessionId)) {
        throw new InvalidBearerTokenException("Session revoked");
    }
}
~~~

This is an illustrative example. In real applications, `revocationStore` requires high availability, clear cache TTLs, safe key namespacing, and failure handling. If the store is unreachable, fail-open vs. fail-closed behavior must be defined per API sensitivity; never leave individual services to choose arbitrarily.

## 11. Step 7 — Verify Revocation Propagation

Do not close the incident immediately after the AS reports revocation succeeded. Verify every access path and every instance:

| Check | Expected Result |
| --- | --- |
| Refresh using `RT-01` | Rejected; reuse event logged |
| Refresh using `RT-02` | Rejected because family/session is revoked |
| Call `orders-api` with `AT-01` | Rejected per revocation policy |
| Call `orders-api` with `AT-02` | Rejected per revocation policy |
| Call `billing-api` with `AT-01` | Rejected per revocation policy |
| Call `billing-api` with `AT-02` | Rejected per revocation policy |
| Introspect related opaque tokens | `active=false` |
| Inspect denylist/session state | Token/session marked revoked |
| Inspect caches across instances | No stale active entries remain beyond propagation SLA |
| New login/session | User must re-authenticate before receiving new tokens |

If any instance still accepts a token, record the instance, cache key, time the revocation event arrived, and root cause. Do not test only the gateway; also verify services reachable directly on internal networks.

Define a concrete revocation propagation SLA for the system, such as a few seconds for sensitive APIs, and measure from the moment the AS commits revocation until all Resource Servers reject the token. Actual figures must reflect architecture, cache TTLs, and business requirements; never treat example numbers as default commitments.

## 12. Step 8 — Close the Incident and Report

Once containment and propagation are verified, write a minimal incident report:

~~~text
Incident ID: INC-2026-0077
Status: CONTAINED
Affected subject: user-1042
OAuth client: web-client
Session: session-77
Refresh-token family: family-77
Detection: refresh token reuse after rotation + unusual access-token use
Actions:
  - Revoked refresh-token family
  - Revoked session/grant
  - Invalidated related access-token state
  - Verified orders-api and billing-api reject affected tokens
Evidence:
  - Event IDs and request IDs
  - HMAC token fingerprints
  - Revoke timestamp and propagation checks
Secrets recorded: none
Follow-up:
  - Review client refresh concurrency
  - Review browser/device token storage
  - Review access-token lifetime and revoke cache policy
~~~

Never put raw tokens, client secrets, private keys, or session cookies into the report. Use only reference IDs, protected fingerprints, and event IDs.

Recovery may require forcing the user to log in again, inspecting devices, rotating credentials if there is evidence of secret exposure, and confirming suspicious requests have ceased. Never automatically reopen an old session after revocation.

## 13. Common Mistakes During Revocation

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Revoking only the active refresh token | Related token family or session may still hold live credentials | Apply family/session policies upon reuse detection |
| Assuming revoking a JWT at the AS blocks all APIs immediately | Offline Resource Servers may keep accepting JWTs until `exp` | Denylist, introspection, version checks, or short lifetimes |
| Checking only one Resource Server | Other services keep accepting the token | Check all in-scope APIs and instances |
| Caching introspection too long | Revoked tokens stay accepted | Short TTLs and event-driven cache invalidation |
| Logging raw tokens to search logs | Logs become a repository of bearer credentials | Use HMAC fingerprints and request IDs |
| Revoking the entire user when only one client is affected | Broad impact, wrongly locking out other sessions | Scope to client/session/family and expand when evidence requires |
| Ignoring refresh concurrency | Legitimate clients self-trigger reuse detection | Single-flight refresh and atomic token replacement |
| Not testing tokens after revocation | Unknown whether containment took effect at APIs | Run propagation verification across every Resource Server |

## 14. Acceptance Test Suite

Run the following test cases in the lab after resetting data:

| ID | Action | Expected Result |
| --- | --- | --- |
| LAB-01 | Log in and call API with valid access token | 200 per scope |
| LAB-02 | Rotate refresh token once | Old token becomes USED/ROTATED, new token ACTIVE |
| LAB-03 | Reuse old refresh token | Rejected and reuse detected |
| LAB-04 | Revoke token family/session | All active refresh tokens in the family are invalidated |
| LAB-05 | Use new refresh token after revocation | No new access token issued |
| LAB-06 | Use revoked opaque access token | Introspection returns `active=false` |
| LAB-07 | Use revoked JWT access token | Resource Server rejects per denylist/version/introspection policy |
| LAB-08 | Call both Resource Servers after revocation | Both reject affected tokens |
| LAB-09 | Call an instance with stale cache | Cache invalidated within SLA; token no longer accepted |
| LAB-10 | Inspect audit/logs | Contains timeline and actor, no raw tokens/secrets |
| LAB-11 | Start a new session after containment | Only tokens from the re-authenticated session are accepted |
| LAB-12 | Simulate revoke endpoint receiving invalid token | Response does not disclose whether token existed per RFC 7009 |

### Acceptance Criteria

- Neither old nor new refresh tokens in the revoked family can issue new tokens.
- Resource Servers enforce policy on related access tokens; propagation window is measured and within SLA.
- No logs, traces, reports, or metrics contain plaintext bearer tokens.
- Incident report includes event IDs, request IDs, fingerprints, actions, and results.
- The lab can be reset and the entire scenario re-run cleanly.

## 15. Lab Cleanup

After completion:

1. Revoke all simulated tokens, sessions, and grants.
2. Delete fixture users/clients and test data using the lab reset mechanism.
3. Delete test private keys/certificates from temporary directories per procedure.
4. Confirm no tokens remain in logs, shell history, screenshots, or unintended artifacts.
5. Retain the redacted incident report and test results for review.

Never reuse test tokens after resetting. If the lab uses shared test signing keys across multiple exercises, delete them only when no remaining exercise depends on them; do not alter keys outside this lab's scope.

## 16. Reference Standards

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revocation endpoint, requests, and responses.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): checking token status at Resource Servers.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): refresh token rotation, reuse detection, and OAuth protections.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): using and protecting Bearer access tokens.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html): validating JWT access tokens at Resource Servers.
