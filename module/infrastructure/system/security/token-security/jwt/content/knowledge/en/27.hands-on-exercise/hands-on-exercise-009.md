# Simulating Stolen Tokens and Selecting Mitigation Controls

## 1. Exercise Objectives

JWT access tokens are commonly used as bearer credentials: any party holding the token and sending it to a resource server can exercise the permissions the token represents, provided the token remains valid and all other verification checks pass. Digital signatures protect integrity and issuing origin; signatures do not prevent another party from using a stolen copy of the token.

This hands-on exercise simulates a controlled scenario: a legitimate user obtains an access token, the token is copied to another client, and the second client attempts to call the API with that token. Learners observe the default behavior of bearer tokens, then progressively apply mitigations and measure the improvement.

Controls evaluated:

- Reducing access token lifetime.
- Revoking by token ID using a denylist or token status.
- Refresh token rotation and reuse detection.
- Sender-constrained tokens using DPoP or mutual TLS (mTLS).
- Protecting token storage and reducing token appearances in logs.
- Incident response procedures when a leaked token is detected.

This is a comprehensive hands-on exercise in the **Security - JSON Web Token (JWT)** module. The steps apply generally to OAuth/JWT systems and distributed APIs, independent of Java, Spring, or any specific programming language.

## 2. Target Outcomes

After this exercise, learners will be able to:

1. Explain why a copied bearer token can be replayed from another client.
2. Distinguish a stolen token from a compromised signing key.
3. Demonstrate that client-side logout does not necessarily invalidate an access JWT.
4. Measure the risk window created by access-token lifetimes.
5. Implement or simulate revocation by `jti` and understand the cost of revocation state.
6. Test refresh token rotation and reuse detection.
7. Compare bearer tokens against DPoP-bound tokens and mTLS-bound tokens.
8. Audit token leakage across browser storage, request logs, proxies, and telemetry.
9. Choose a combination of controls based on threat model, sensitivity, and operational requirements.
10. Write a stolen-token incident response runbook with post-response verification criteria.

## 3. Lab Safety Scope

Perform this exercise only in a controlled, authorized lab environment:

- Use synthetic issuers, signing keys, clients, accounts, and data.
- Copy only tokens issued by the lab itself for simulation purposes.
- Never take tokens from real browsers, real accounts, production logs, or someone else's device.
- Never submit lab tokens to public decoder websites or third-party services.
- Never use lab endpoints to access external APIs.
- Never include tokens or private keys in reports, screenshots, tickets, or chats.
- Upon completion, revoke lab sessions and delete token fixtures per instructions.

If you discover an exposed production token while performing another activity, stop interacting with that token and switch to your organization's incident response process. Never continue using a real token to complete the exercise.

## 4. Simulation Scenario

An employee with permission to read order records logs into an internal application. The issuer grants an access token with a record-reading scope. The token is stored on the client to be sent in the `Authorization` header.

An incident exposes a copy of the token, such as:

- Malware or a malicious browser extension reads the token storage area.
- XSS executes within an origin authorized to use the token.
- An operator accidentally logs the `Authorization` header.
- The token appears in a crash report or debugging tool.
- The user's device is lost or compromised.

The attacker does not need the private signing key. The attacker needs only a valid copy of the bearer token and the ability to send requests to the API.

### 4.1. Roles

| Role | Lab Responsibility |
| --- | --- |
| Issuer | Issues synthetic access tokens and refresh tokens |
| Client A | Legitimate application of `user-100` |
| Attacker B | Second client holding only a leaked copy of the token |
| Resource API | Verifies tokens and executes profile reading operations |
| Security operator | Revokes tokens/sessions and inspects audit events |
| Observer | Measures timing, request results, and redacted log events |

### 4.2. Initial Flow Diagram

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Client A
    participant I as Issuer
    participant R as Resource API
    participant B as Attacker B
    U->>A: Log in
    A->>I: Request token
    I-->>A: Access token T1
    A->>R: Bearer T1
    R-->>A: 200 OK
    Note over A,B: Copy of T1 leaked in lab
    B->>R: Bearer T1
    R-->>B: 200 OK if T1 remains valid
~~~

The diagram illustrates the behavior to verify. Actual outcomes depend on signature validation, issuer, audience, expiry, scope, revocation, and sender-constraint policies.

## 5. Lab Architecture and Contract

The exercise does not mandate a specific framework. You may use an internal mock issuer/resource API or a provided training harness. For reproducible steps, the lab should provide operations equivalent to the contract below.

### 5.1. Mock Endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/lab/issue` | Issue test access token and refresh token |
| GET | `/api/profile` | API requiring `profile:read` scope |
| POST | `/lab/refresh` | Exchange refresh token for a new token pair |
| POST | `/lab/logout` | Revoke refresh session and simulate clearing client tokens |
| POST | `/lab/revoke` | Operator revokes a `jti` in the lab |
| GET | `/lab/status` | Inspect simulated status of `jti`/session |
| GET | `/lab/audit` | Inspect redacted events |
| POST | `/lab/clock/advance` | Lab only: advance clock to test expiry |

The `/lab/*` endpoints are solely a test-environment control surface. Never deploy them as public administrative APIs in production. `/lab/clock/advance` must be excluded from production builds.

### 5.2. Requirements for Token Fixtures

The issuer should issue a test access JWT with a clear profile. Illustrative payload:

~~~json
{
  "iss": "https://issuer.lab.invalid/",
  "sub": "user-100",
  "aud": "https://api.lab.invalid/profile",
  "iat": 1760000000,
  "exp": 1760000600,
  "jti": "lab-token-0001",
  "client_id": "lab-client-a",
  "scope": "profile:read"
}
~~~

Protected header may use:

~~~json
{
  "alg": "RS256",
  "kid": "lab-signing-key-01",
  "typ": "at+jwt"
}
~~~

This is illustrative data only; timestamps must be generated by the lab issuer using the current lab clock. Do not treat this payload as a signed token. A valid JWT must be signed by the issuer with the test key and verified by the resource API with the corresponding public key.

### 5.3. Baseline Validation

Before enabling mitigations, the Resource API must:

- Trust only the configured lab issuer.
- Accept only the audience intended for the profile API.
- Permit only configured signing algorithms; reject `alg=none`.
- Verify signatures using a trusted public key.
- Validate `exp` and `nbf` if present.
- Validate token profile/type per contract.
- Validate `profile:read` scope.

In the baseline, the lab intentionally leaves access-token denylists and sender constraints disabled. The access token is a standard bearer token. Refresh tokens are managed separately.

### 5.4. Request Contract

Example token issuance:

~~~http
POST /lab/issue HTTP/1.1
Host: localhost:8080
Content-Type: application/json

{
  "subject": "user-100",
  "audience": "https://api.lab.invalid/profile",
  "scopes": ["profile:read"],
  "access_ttl_seconds": 600,
  "refresh_enabled": true
}
~~~

Illustrative response:

~~~json
{
  "token_type": "Bearer",
  "access_token": "<LAB_ACCESS_TOKEN>",
  "refresh_token": "<LAB_REFRESH_TOKEN>",
  "expires_in": 600,
  "jti": "lab-token-0001"
}
~~~

Example API call:

~~~http
GET /api/profile HTTP/1.1
Host: localhost:8080
Authorization: Bearer <LAB_ACCESS_TOKEN>
~~~

The lab may use different endpoint names or request formats, provided it delivers equivalent behavior and differences are documented in the exercise results.

## 6. Preparing the Environment and Data

### 6.1. Prerequisites

- Issuer and Resource API running on the lab network.
- Signing key is a dedicated test key; public key is configured on the verifier.
- Two independent clients A and B are available.
- A separate operator channel is available to revoke tokens/sessions.
- Redacted audit events can be inspected.
- Lab clock can be controlled or expiry can be waited out safely.
- Denylist, refresh rotation, and sender constraint can be toggled on/off.

If the lab does not support one of these controls, explicitly document that control as a design/simulation portion and do not mark it as execution-tested.

### 6.2. Synthetic Data

Use only:

- Subject: `user-100`.
- Resource: test profile.
- Scope: `profile:read`.
- Issuer: `https://issuer.lab.invalid/`.
- Audience: `https://api.lab.invalid/profile`.
- Client A: `lab-client-a`.
- Client B: `lab-client-b`.

Never use real emails, phone numbers, addresses, employee IDs, or user data.

### 6.3. Setting Up the URL

Example with a Bash-compatible shell:

~~~bash
export LAB_URL="http://localhost:8080"
~~~

On PowerShell, set the equivalent variable:

~~~powershell
$env:LAB_URL = "http://localhost:8080"
~~~

When using PowerShell, invoke `curl.exe` to avoid the `curl` alias for `Invoke-WebRequest`.

## 7. Exercise 1 — Issue a Token and Verify Normal Operation

### 7.1. Issue Token

Send a request to `/lab/issue` per the lab contract, requesting subject `user-100`, profile API audience, `profile:read` scope, and 600-second access TTL.

Store the access token in Client A's temporary variable space. Do not print the full token to terminal transcripts or shared logs. Record `jti`, issuance timestamp, and `expires_in`.

### 7.2. Call the API from Client A

~~~bash
curl -i "$LAB_URL/api/profile" \
  -H "Authorization: Bearer $ACCESS_TOKEN"
~~~

Expected outcome:

- HTTP 200.
- Response contains only synthetic profile data.
- Audit records a valid request along with verified subject and client context.
- Audit does not record the raw `Authorization` header or raw JWT.

### 7.3. Inspect the Token Profile

Decode the header/payload using a local lab tool or internal parser. Decoding is solely to inspect claims; it does not replace signature verification.

Confirm:

- `iss` matches the lab issuer.
- `aud` matches the profile resource.
- `exp` is in the future.
- `jti` has a unique value for the token.
- `scope` includes `profile:read`.
- `typ`/claims match the access token profile.
- No secrets or real personal data are present.

### 7.4. Record the Baseline

Record:

| Metric | Value to Record |
| --- | --- |
| Access TTL | 600 seconds in baseline configuration |
| Client A outcome | HTTP status and latency |
| `jti` | Record lab value only |
| Revocation check | Disabled in baseline |
| Sender constraint | Not enabled |
| Refresh rotation | Explicitly note whether enabled or disabled |
| Log redaction | Record inspection result |

## 8. Exercise 2 — Simulate a Stolen Token

### 8.1. Create a Controlled Copy

In the lab, simulate token exposure by copying the test access token from Client A to Client B's temporary variable space. This simulates a leaked copy; never extract tokens from real devices or real accounts.

Example:

~~~bash
ATTACKER_TOKEN="$ACCESS_TOKEN"
~~~

In a two-terminal lab setup, transfer the token via a lab-only temporary channel. Never paste tokens into tickets, chats, documents, or shell history.

### 8.2. Call the API from Client B

~~~bash
curl -i "$LAB_URL/api/profile" \
  -H "Authorization: Bearer $ATTACKER_TOKEN"
~~~

Expected baseline outcome: HTTP 200, because the token is unexpired, the signature is valid, issuer/audience/scope match, and the verifier has not bound the token to Client A.

Record:

- Client A and Client B are distinct, yet the token is identical.
- The Resource API receives the same bearer credential.
- The token itself does not know whether the request comes from the legitimate holder or someone holding a copy.
- Having a valid signature does not prove the request sender is the original device.

### 8.3. Observe the Audit Trail

The audit log may show the same `jti` or token fingerprint being used from two different client/network contexts. If the lab lacks fingerprinting, record correlation IDs and synthetic request metadata.

Do not use a standalone IP address as definitive proof of an attacker. NAT, proxies, VPNs, mobile networks, and shared egress can place multiple users behind the same IP address.

### 8.4. Exercise Conclusion

If Client B is accepted, that is expected behavior for a bearer token lacking sender constraints and revocation state. This is a property that must be managed through architecture and operations, not a flaw in JWT signatures.

## 9. Exercise 3 — Prove Client-Side Logout Does Not Revoke an Access JWT

### 9.1. Perform Logout

Call `/lab/logout` from Client A per the lab contract. This simulates:

- Deleting the access token from Client A's memory/storage.
- Revoking the refresh session on the issuer side.
- Writing a logout audit event.

In the baseline, the lab has not yet added the access-token `jti` to a denylist.

### 9.2. Check Client A

Client A no longer holds the local access token, so it cannot construct requests with an `Authorization` header using that credential. Sending a request without a token must yield HTTP 401 from the API.

### 9.3. Check Client B

Client B still holds a copy of the test token. Resend the request:

~~~bash
curl -i "$LAB_URL/api/profile" \
  -H "Authorization: Bearer $ATTACKER_TOKEN"
~~~

The result may still be HTTP 200 until the access token expires, is revoked via `jti`/session state, or is blocked by another policy.

### 9.4. Answer the Questions

1. Why can Client B still call the API after Client A logs out?
2. Does revoking a refresh token immediately invalidate an already-issued access JWT?
3. If the API checks only signature and `exp`, does it know the issuer logged out the session?
4. What should users be informed about logout scope in the current architecture?

Document the conclusion clearly: removing a token from a client is local cleanup; revoking a refresh session and revoking an access token are distinct operations.

## 10. Exercise 4 — Reduce Access-Token Lifetime

### 10.1. Modify Lab Configuration

Change the access TTL from 600 seconds to 60 seconds. Issue a new token T2 and record `jti`, `iat`, and `exp`.

Do not change issuer, audience, scope, or algorithm during this trial. Change only one variable so results can be attributed accurately.

### 10.2. Attempt Immediate Replay After Issuance

Copy T2 to Client B and call the API immediately. Because the token is a bearer token without sender constraints, the request can still succeed.

This demonstrates that a short TTL does not prevent token use during its validity window.

### 10.3. Advance the Lab Clock

Use the lab's clock control to advance time past `exp` plus the clock-skew allowance, or wait for the token to expire naturally if the lab does not support time travel.

Call the API again from Client B. Expected result: HTTP 401 `invalid_token` or equivalent error per API contract.

### 10.4. Measure the Replay Window

Record:

| Quantity | Meaning |
| --- | --- |
| `t_issue` | Time the token was issued |
| `t_exp` | Expiration time per `exp` claim |
| `t_reject` | Time the verifier began rejecting the token |
| Clock skew | Verifier's time tolerance |
| Replay window | Duration during which a copied token remains accepted |

Do not assume the replay window equals the exact TTL. Clock skew, caching, verifier clock drift, and policy implementation can alter the actual window.

### 10.5. Evaluate Trade-Offs

Short TTLs:

- Reduce how long a stolen token can be replayed.
- Reduce how long stale claims remain accepted.
- Increase refresh frequency and load on the issuer/token endpoint.
- Can disrupt applications when the refresh endpoint experiences errors.
- Do not immediately revoke a freshly leaked token.

Do not pick one fixed TTL for every API. Base it on resource sensitivity, potential damage, latency, availability, and refresh capability.

## 11. Exercise 5 — Revoke Access Tokens by `jti`

### 11.1. Enable Revocation State

The Resource API adds a denylist or token-status lookup mechanism. When an operator revokes a token, the system records the revoked `jti` until the token can no longer be accepted.

Fields to store:

- `jti` or a fingerprint of `jti`.
- Issuer namespace.
- Token's `exp`.
- Revocation timestamp.
- Standardized reason/incident reference.

Never store raw JWTs as denylist keys.

### 11.2. Issue Token T3

Issue a new token with a unique `jti`. Confirm Client A calls the API successfully and Client B can replay the token in baseline bearer mode.

### 11.3. Operator Revokes `jti`

Call the lab control endpoint:

~~~http
POST /lab/revoke HTTP/1.1
Host: localhost:8080
Content-Type: application/json
Authorization: Bearer <LAB_OPERATOR_CREDENTIAL>

{
  "issuer": "https://issuer.lab.invalid/",
  "jti": "lab-token-0003",
  "reason": "simulated-token-theft"
}
~~~

Operator credentials must be provisioned separately in the lab. Never send operator credentials alongside user access tokens.

### 11.4. Replay After Revocation

Resend token T3 from both Client A and Client B. Expected outcome: both are rejected because the token ID has been revoked. With Bearer tokens, revocation applies to the credential regardless of who holds a copy.

The API may return HTTP 401 `invalid_token`. If the revocation store is unreachable, the system must enforce its defined failure policy; where strict revocation is required, never skip the check and allow access.

### 11.5. Denylist Retention

A denylist entry can be retained until `exp` plus clock-skew allowance and necessary operational margins. Once the token can no longer be valid anywhere, the entry may be purged per policy.

Do not keep entries forever without purpose. Do not delete them too early while tokens could still be accepted by verifiers with different clock skew or cache policies.

### 11.6. Measure Costs

Record:

- Added per-request latency from status lookups.
- Cache hit/miss ratio if caching is used.
- Delay from operator revocation until all instances reject the token.
- Behavior when the revocation store times out.
- Behavior when an instance has not yet received the invalidation event.

## 12. Exercise 6 — Refresh Token Rotation and Reuse Detection

### 12.1. Why Refresh Tokens Need Protection

Refresh tokens typically outlive access tokens and can mint new access tokens. If a refresh token is stolen, an attacker can maintain access after the old access token expires.

Refresh token rotation issues a new refresh token after each successful use and invalidates the previous one. If the old token is reused, that may signal a leaked copy.

### 12.2. Create a Refresh Family

Issue a test access/refresh token pair. The lab stores the family/session identifier server-side. Refresh tokens are treated as one-time-use per policy.

### 12.3. Valid Refresh

Client A calls `/lab/refresh` with R1. The issuer returns a new access token and refresh token R2 while marking R1 consumed.

Expected outcome:

- R2 can be used for the next refresh.
- R1 is no longer accepted.
- Audits record the rotation event without logging raw refresh tokens.

### 12.4. Simulate Reuse from Client B

In the lab, Client B holds a copy of R1 from earlier. After Client A uses R1 to obtain R2, Client B attempts to reuse R1.

Expected outcome per reuse-detection policy:

- Server detects that an already-consumed token was presented.
- Associated refresh family/session is revoked per policy.
- Client A must re-authenticate or execute a recovery flow.
- A security event is logged.

Do not assume revoking a refresh family immediately invalidates all already-issued access JWTs. If unexpired access tokens must be blocked, use a denylist, introspection, session epoch, or equivalent mechanism.

### 12.5. Handling Legitimate Retries

The network can drop a response after the issuer rotates R1 to R2. A client retrying R1 can look like a reuse attack.

The design must decide:

- Whether to have a grace/idempotency window.
- Whether there is a safe client retry mechanism.
- How to distinguish a lost-response retry from reuse by another device.
- Acceptable false-positive tolerance.
- When to revoke the entire family and require re-authentication.

Do not create a grace window so long that an attacker can replay an old refresh token repeatedly.

## 13. Exercise 7 — Sender-Constrained Tokens with DPoP

### 13.1. Objective

DPoP (Demonstrating Proof of Possession) binds an access token to a client's public key. Holding only a copy of the access token is no longer enough; the client must generate a proof using the corresponding private key.

The access token can carry a confirmation claim, for example:

~~~json
{
  "cnf": {
    "jkt": "<JWK-THUMBPRINT-OF-CLIENT-PUBLIC-KEY>"
  }
}
~~~

### 13.2. Proof Request

The client sends a DPoP proof JWT in the `DPoP` header. Typical proof attributes:

- JOSE `typ` is `dpop+jwt`.
- Header `jwk` contains the public key used to verify the proof.
- Claim `htm` binds the HTTP method.
- Claim `htu` binds the target URI.
- Claim `iat` limits proof validity time.
- Claim `jti` identifies the proof and supports replay protection.
- Claim `ath` binds the proof to the access token.
- A `nonce` may be required by the server per profile.

The verifier must verify the proof signature, confirm the key thumbprint matches `cnf.jkt`, verify method/URI, verify `ath`, validate timestamps, and verify `jti` has not been used within the anti-replay window.

### 13.3. Experiments

1. Enable DPoP on the lab issuer and resource API.
2. Issue token T4 bound to Client A's public key.
3. Client A sends the access token with a valid proof and receives HTTP 200.
4. Copy only access token T4 to Client B, without copying the private key.
5. Client B sends T4 with no proof: request must be rejected.
6. Client B generates a proof with a different key: thumbprint mismatch, request rejected.
7. Replay the same proof `jti` within the replay window: second request rejected.
8. Change the HTTP method or URI in the proof: request rejected.
9. Swap the access token while keeping the old `ath`: request rejected.

### 13.4. Limitations of DPoP

DPoP reduces the value of a standalone stolen token, but does not solve every scenario:

- If an attacker steals the private key too or can invoke the client's signing capability, risk remains.
- Same-origin XSS can manipulate the application and invoke signing capabilities depending on design.
- Private keys must be protected and have a lifecycle/rotation.
- Replay caches/nonces must work consistently across multiple instances.
- DPoP proofs do not replace issuer, audience, scope, and expiry validation.

Explicitly state in your report which attacker models DPoP mitigates and which attacker models remain.

## 14. Exercise 8 — Sender-Constrained Tokens with mTLS

### 14.1. Objective

With OAuth mTLS certificate-bound access tokens, tokens are bound to a client certificate. Access tokens can contain a confirmation claim:

~~~json
{
  "cnf": {
    "x5t#S256": "<BASE64URL-SHA256-CERTIFICATE-THUMBPRINT>"
  }
}
~~~

The resource server compares the certificate thumbprint presented during TLS client authentication against the thumbprint bound inside the token.

### 14.2. Experiments

1. Issue token T5 bound to Client A's certificate C-A.
2. Client A connects over mTLS using C-A and sends T5: request succeeds.
3. Copy only T5 to Client B using certificate C-B: request is rejected.
4. Use T5 without a client certificate: request is rejected if the endpoint requires mTLS.
5. Use an expired or revoked certificate: apply certificate validation policy and reject.

### 14.3. Limitations of mTLS

mTLS suits service-to-service calls or clients capable of managing certificates. It adds requirements for provisioning, renewal, revocation, TLS termination, and securely forwarding certificate identity through proxies.

If TLS terminates at a gateway, the backend may trust a gateway-forwarded certificate identity only when the gateway-to-backend channel and header forwarding are protected, authenticated, and impossible for clients to spoof.

## 15. Exercise 9 — Protecting Token Storage and Reducing Token Leakage

### 15.1. Audit Where Tokens Can Appear

Review within the lab scope:

- Browser local storage/session storage.
- Cookies and cookie attributes.
- Application memory.
- Mobile secure storage.
- URLs, query strings, and referrers.
- Application logs and API gateway logs.
- APM, tracing, crash reports, and error trackers.
- Clipboards, screenshots, debug dumps.
- Queues, retry stores, and dead-letter queues.

### 15.2. Test Log Redaction

Send requests with test tokens through the gateway and API. Confirm logs redact:

- `Authorization` headers.
- `Cookie`/`Set-Cookie` headers containing credentials.
- Token endpoint bodies.
- Query parameters containing credentials.
- DPoP proofs or sensitive certificate metadata if policy requires protection.

Logs must never contain raw access tokens or refresh tokens. When event correlation is needed, use `jti` or a policy-compliant fingerprint; never use the bearer token as a correlation identifier.

### 15.3. Browser Storage

Compare options:

| Storage Location | Characteristics | Risks to Test |
| --- | --- | --- |
| JavaScript-accessible storage | Application reads via script | XSS can read and exfiltrate the token |
| Memory | May be lost when tab/app closes | Same-origin scripts can still use the token during the session |
| `HttpOnly` cookie | JavaScript cannot read the cookie directly | Browser sends cookie automatically; requires CSRF defense and proper `SameSite`/`Secure` flags |
| Backend-for-Frontend session | Browser holds session cookie, backend holds OAuth tokens | Requires securing session, CSRF, and backend token store |
| Mobile secure storage | Uses platform-provided protection | Device compromise, backups, debugging, and key accessibility |

`HttpOnly` reduces cookie reading by JavaScript, but does not stop XSS from making same-origin requests. Because cookies are sent automatically, CSRF must be evaluated. No single storage option fits every architecture.

### 15.4. Never Pass Tokens in URLs

Never place bearer tokens in query strings or URL fragments as a default pattern. URLs can appear in browser history, server logs, analytics, proxies, and referrers. Use the `Authorization` header or a cookie/session mechanism suited to the architecture.

## 16. Exercise 10 — Building a Stolen-Token Incident Response Process

### 16.1. Incident Classification

Distinguish at least:

| Incident | Blast Radius |
| --- | --- |
| Access token copied | One or a few tokens/sessions may be replayed |
| Refresh token copied | Attacker can maintain or extend sessions via refresh |
| Client device compromised | Multiple tokens and proof-generation capability may be exposed |
| Signing private key compromised | Attacker can forge arbitrary tokens within key scope |
| Unauthorized JWKS/issuer configuration change | Verifiers may trust the wrong keys or issuers |

A leaked token does not automatically mean the signing private key was leaked. Do not rotate the entire issuer signing key just because one access token was copied without evidence of key compromise; doing so can cause an outage without fixing the leak source.

### 16.2. Incident Response Runbook

1. **Confirm scope**: identify issuer, subject, audience, `jti`, issuance/expiration times, client, and involved resources from redacted logs.
2. **Block credentials**: revoke `jti` or session per system capabilities; revoke the refresh-token family if refresh token exposure is possible.
3. **Assess unexpired access tokens**: check whether resource servers have denylist/introspection/session epoch or rely solely on `exp`.
4. **Eliminate the leak source**: remediate XSS, malware, log redaction gaps, storage issues, or compromised devices.
5. **Assess prior activity**: review requests and business actions starting from the suspected exposure time.
6. **Protect the account**: require re-authentication or revoke related sessions per risk policy.
7. **Verify propagation**: confirm all resource servers/instances have received revocation state.
8. **Monitor**: watch for replay attempts, refresh reuse, and anomalous auth failures.
9. **Preserve evidence securely**: retain redacted audit events per incident retention policy.
10. **Close incident**: verify old tokens are rejected, the leak source is fixed, and preventive actions are in place.

### 16.3. Deciding When to Rotate Signing Keys

Emergency signing-key rotation is needed only when there are signs the private signing key or key management system was compromised, or when incident policy mandates it. When only a bearer token leaked, prioritize revoking the token/session and closing the leak source.

If a signing key is compromised:

- Stop signing with the affected key.
- Issue a new key under emergency procedures.
- Distribute revocation state to verifiers.
- Do not allow stale-if-error for compromised keys.
- Assess forged tokens that may have been issued.
- Revoke sessions and require re-authentication across the affected scope.

### 16.4. Verifying Response Effectiveness

After the operator revokes:

- The leaked token must be rejected across all relevant resource servers.
- Old refresh tokens cannot mint new tokens.
- Valid new tokens continue working per policy.
- Logs do not leak tokens during investigation.
- Cache/revocation state is synchronized.
- Requests committed prior to revocation are assessed separately; revocation does not automatically undo completed transactions.

## 17. Comparing Mitigations

| Mitigation | Blocks Replay of Copied Token? | Operational Impact | Limitations |
| --- | --- | --- | --- |
| Short access-token TTL | Does not block immediately; narrows window | Increases refresh traffic | Token remains usable before `exp` |
| `jti` denylist | Yes, once revocation reaches verifiers | Requires state store/cache and invalidation | Online dependency and consistency trade-offs |
| Introspection | Yes, if server marks token inactive | Adds network calls/cache policy | Availability and latency depend on authorization server |
| Refresh rotation/reuse detection | Limits sustaining sessions with copied refresh tokens | Requires token family and retry handling | Does not invalidate already-issued access tokens |
| DPoP | Blocks standalone token use without matching private key | Key management, proof validation, and replay cache | Does not block attackers controlling the client or holding the key |
| mTLS-bound token | Blocks token use with a different certificate | Certificate lifecycle and TLS deployment | Best suited for clients capable of certificate management |
| Secure storage/BFF | Reduces token extraction from clients | Architectural and session-handling changes | Does not eliminate all XSS/device compromises |
| Log redaction | Prevents token leaks via telemetry/logs | Must configure across every layer | Does not prevent leaks from other sources |
| Anomaly detection | Detects suspicious behavior | Requires telemetry and tuning | Does not guarantee blocking before the first request |

No single control addresses every cause of token theft. Selection must be based on attacker capabilities, API sensitivity, response time requirements, and tolerance for online dependencies.

## 18. Comprehensive Test Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| ST-01 | Client A calls API with valid token | 200 |
| ST-02 | Client B uses unexpired copied bearer token | Baseline may return 200; log replay |
| ST-03 | Client A logs out and deletes local token | Client A no longer has a token to send |
| ST-04 | Client B uses copy after client-only logout | May still return 200 if access token is unrevoked/unexpired |
| ST-05 | Token past `exp` and clock-skew allowance | 401 |
| ST-06 | `jti` revoked | 401 `invalid_token` or equivalent error |
| ST-07 | Revocation store unavailable | Fail closed per policy; never bypass revocation |
| ST-08 | Valid refresh token rotated | New token issued, old token inactive |
| ST-09 | Old refresh token reused | Reuse detected and family revoked per policy |
| ST-10 | Old access token after refresh-family revocation | Blocked immediately only if access-token revocation/state check exists |
| ST-11 | DPoP token with valid proof/key | Accept |
| ST-12 | DPoP token with token only, no proof | Reject |
| ST-13 | DPoP proof using wrong key | Reject |
| ST-14 | Replayed DPoP proof `jti` | Reject |
| ST-15 | mTLS token with matching certificate | Accept |
| ST-16 | mTLS token with different certificate | Reject |
| ST-17 | `Authorization` header traverses gateway | Raw token does not appear in logs |
| ST-18 | Missing `profile:read` scope | 403 |
| ST-19 | Wrong audience or issuer | 401 |
| ST-20 | Token revoked but instance cache missed invalidation | Propagation gap detected; do not mark control PASS |
| ST-21 | Token leaked without signing key compromise | Revoke token/session; do not rotate signing key unnecessarily |
| ST-22 | Signing private key compromised | Emergency key rotation and trust revocation per incident policy |

## 19. Measuring and Analyzing Results

### 19.1. Metrics to Measure

| Metric | How to Measure |
| --- | --- |
| Replay success rate | Accepted requests from Client B / total replay requests |
| Revocation latency | Time from operator revocation until all verifiers reject |
| Effective replay window | Time from token exposure until token is no longer accepted |
| Refresh reuse detection time | Time from reuse attempt until family is revoked |
| Added request latency | Latency overhead from denylist/introspection/DPoP/mTLS |
| Availability impact | Legitimate requests failing when revocation/introspection dependencies degrade |
| Log leakage count | Number of locations containing raw tokens in logs/test evidence |
| False positive rate | Legitimate requests blocked by detection or retry policies |

### 19.2. Experimental Results Table

Populate with measured lab data; never use assumed values to draw conclusions:

| Configuration | Immediate Replay | Replay After Logout | Replay After Revoke | Replay After `exp` | Added Latency |
| --- | --- | --- | --- | --- | --- |
| Baseline bearer | | | | | |
| 60-second TTL | | | | | |
| `jti` denylist | | | | | |
| Refresh rotation | | | | | |
| DPoP | | | | | |
| mTLS | | | | | |
| Selected combination | | | | | |

### 19.3. How to Interpret

- If short TTL allows immediate replay to succeed, that is expected.
- If logout deletes only local tokens and Client B replay still succeeds, the system does not revoke access tokens.
- If denylist revocation succeeds on one instance while another accepts, propagation/consistency is incomplete.
- If refresh reuse is detected but old access tokens still work, evaluate adding access-token revocation.
- If a DPoP token is rejected without a key proof yet succeeds when an attacker controls the browser runtime, revisit the threat model and key isolation.
- If application logs lack raw tokens while gateway/APM logs retain them, redaction does not cover the full path.

## 20. Control Selection Exercise by Threat Model

Choose controls for each scenario and explain why:

### Scenario A — Standard Profile API

Access token has low-sensitivity read scope, short TTL, and clients can refresh frequently. Consider short TTL, secure storage, and log redaction; evaluate whether an online denylist justifies its operational cost.

### Scenario B — Payment-Details Modification API

High-impact operation requiring fast revocation and near-real-time permission verification. Consider short access TTL, `jti`/session revocation or introspection, step-up authentication, and authorization checks at execution time.

### Scenario C — Service-to-Service in Internal Infrastructure

Workloads have certificate identities and server lifecycle management. Consider mTLS-bound tokens, service-specific audiences, least-privilege scopes, and certificate rotation.

### Scenario D — Public Client Application

Cannot safely hold a client secret. Consider authorization code flow with PKCE, refresh token rotation, suitable sender constraints, secure storage, and architectural XSS/CSRF controls. Never treat an embedded shared secret in an app as confidential.

### Scenario E — Token Found in Logs

The token may have been copied into telemetry systems. Immediately redact, determine log/index/backup blast radius, revoke tokens/sessions per risk, restrict evidence access and retention, then re-verify the entire pipeline.

### 20.1. Decision Matrix

| Scenario | Primary Controls | Supporting Controls | What to Verify |
| --- | --- | --- | --- |
| A | Short TTL and storage hygiene | Refresh rotation | Refresh load and replay window |
| B | Revocation/introspection | Step-up, short TTL, audit | Revocation latency and failure policy |
| C | mTLS-bound tokens | Dedicated audience/scope | Certificate lifecycle and proxy boundary |
| D | PKCE and refresh rotation | DPoP, secure storage/BFF per architecture | XSS, key protection, reuse detection |
| E | Redaction and token/session revocation | Log retention cleanup, incident review | All copies and propagation |

Do not apply the matrix mechanically. Learners must explain why choices fit the attacker model and system capabilities.

## 21. Deliverable Requirements

Each group or learner submits a report containing:

1. Lab and trust boundary diagram.
2. Synthetic token profile, required claims, and access TTL.
3. Evidence of Client A and Client B using the same bearer token in baseline.
4. Logout results explaining why the copy can still work.
5. Replay window measurements when reducing TTL.
6. `jti` revocation results and propagation latency.
7. Refresh rotation and reuse detection results.
8. DPoP or mTLS results if supported by the lab.
9. Log redaction/storage hygiene inspection results.
10. Stolen-token response runbook and containment verification criteria.
11. Final selected controls, trade-offs, costs, and residual risks.

Do not attach raw access tokens, refresh tokens, private keys, or operator credentials.

### 21.1. Technical Conclusion Template

~~~text
Threat model:
  Attacker possesses a copy of the access token.
  Attacker lacks the signing private key.
  Attacker can send requests to the resource API.

Baseline:
  Replay result:
  Logout behavior:
  Effective replay window:

Controls tested:
  Short TTL:
  jti revocation:
  Refresh rotation:
  DPoP or mTLS:
  Storage/log redaction:

Selected design:
  Primary control:
  Supporting controls:
  Revocation objective:
  Availability trade-off:
  Residual risk:

Evidence:
  Test run IDs:
  Revocation propagation:
  Log redaction result:
~~~

## 22. Evaluation Criteria

| Category | Points | Criteria |
| --- | ---: | --- |
| Understanding bearer-token replay | 15 | Accurately explains why a copied token remains usable |
| Baseline and logout tests | 10 | Proves difference between local deletion and server revocation |
| Short TTL | 10 | Measures replay window and explains trade-offs |
| `jti` revocation | 15 | Tests denylist, propagation, and failure policy |
| Refresh rotation | 10 | Tests token reuse and analyzes already-issued access tokens |
| Sender constraint | 15 | Tests DPoP or mTLS aligned to threat model |
| Storage/log hygiene | 10 | Verifies redaction across relevant layers |
| Incident response | 10 | Runbook includes containment, validation, and recovery |
| Residual risk analysis | 5 | Does not claim any single control eliminates all risk |
| **Total** | **100** | |

Submissions fail if they use production tokens, include raw tokens in reports, or mark controls as tested when only described theoretically.

## 23. Common Mistakes During Execution

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Thinking JWT signatures prevent replay | Signatures verify content, not who holds the token | Test bearer replay and sender constraints |
| Thinking logout always revokes access tokens | Logout may only clear client state/revoke refresh sessions | Verify server-side access revocation |
| Thinking short TTLs block tokens immediately | Tokens stay valid until `exp` and clock-skew policy | Measure actual replay window |
| Thinking revoking a refresh token invalidates all access tokens | Already-issued access JWTs may remain valid | Combine with access-token revocation when needed |
| Using `jti` without querying state | The `jti` claim alone creates no revocation | Verifier must check denylist/introspection/epoch |
| Unsynchronized denylists across instances | Some APIs still accept the token | Measure propagation and consistency |
| Passing requests when revocation store fails | Fail-open defeats the revocation goal | Define fail-closed policies per risk |
| Using IP as sole proof | NAT/proxies/VPNs make IPs non-unique to users | Combine signals and investigate |
| Thinking DPoP stops attackers controlling the client | Attackers may call signing capabilities or steal keys | Clearly define key isolation and attacker capabilities |
| Enabling mTLS only at gateway without backend binding | Certificate identities can be spoofed via headers | Secure gateway-backend channel and authenticate forwarded identity |
| Missing refresh reuse detection | Stolen old tokens continue sustaining sessions | Implement rotation, family state, and reuse policies |
| Logging tokens for debugging | Creates additional copies of credentials | Redact and use safe correlation IDs |
| Rotating signing keys after every token theft | Misses the actual incident scope | Rotate signing keys only when key/system is compromised |
| Skipping token fixture cleanup | Test credentials persist after the lab | Revoke sessions and delete test data |

## 24. Lab Environment Cleanup

Upon completion:

1. Revoke all lab refresh-token families.
2. Revoke unexpired access token fixtures.
3. Clear tokens from environment variables, clipboards, and temporary files.
4. Delete test keys per lab procedures if no longer needed.
5. Clean up denylist/session/audit fixtures per lab retention.
6. Disable clock-control and administrative lab endpoints.
7. Confirm no fixture tokens exist in logs or reports.
8. Return lab configuration to a clean state before the next cohort.

Do not delete required audit evidence prior to evaluation completion, but evidence must be redacted and stored per retention policy.

## 25. Self-Assessment Questions

1. Why can a copy of a JWT bearer token be used from another client?
2. What does a JWS signature protect, and what does it not protect?
3. Why might client-side logout fail to invalidate an access token?
4. Which risks do short TTLs mitigate, and which risks do they leave unaddressed?
5. Does `jti` provide revocation capability on its own? Why?
6. Until what timestamp should a denylist retain an entry?
7. Why can refresh-token reuse signal token theft?
8. Why does revoking a refresh family not necessarily invalidate already-issued access tokens?
9. How does DPoP bind an access token to a key?
10. Which claims in a DPoP proof help prevent replay and bind requests?
11. How does an mTLS-bound token differ from a standard bearer token?
12. What risk does an `HttpOnly` cookie reduce, and what risk remains?
13. Why can XSS still make same-origin requests even without reading an `HttpOnly` cookie?
14. When should an issuer rotate its signing key after an incident?
15. How do you confirm every resource server has applied revocation state?
16. Which controls would you choose for a sensitive API requiring near-immediate revocation? Explain the trade-offs.

## 26. References

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750), bearer-token semantics and leaked-token risks.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519), time claims, subject, audience, and `jti`.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515), JWS signatures and integrity protection.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009), revoking access tokens and refresh tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662), querying token status.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700), protecting refresh tokens, public clients, and sender-constrained tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449), proof-of-possession for access tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705), mTLS and certificate-bound tokens.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068), access-token profile and `typ=at+jwt`.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), session and credential management.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html), protecting sensitive data in logs.
- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html), reducing XSS risks that lead to token exposure or abuse.
