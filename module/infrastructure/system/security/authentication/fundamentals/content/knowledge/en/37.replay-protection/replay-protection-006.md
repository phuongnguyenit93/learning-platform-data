# Token Reuse — Distinguishing Legitimate Use from Replay Attacks

A mobile app sends an access token to an API many times during the token's lifetime. This is normal behavior: access tokens are typically designed to be used across multiple requests within their granted audience and scope. However, if an attacker copies a bearer token from logs, a device, or a proxy, they can also resend that token from another machine and be accepted until the token expires or is revoked. With refresh token rotation, the situation is even clearer: a client exchanges an old refresh token for a new one, yet the old token appears again later. The return of an already-used token can indicate that the token was copied and is being replayed.

**Token reuse** is the use of a token again after or outside the context the system intended. The phrase must be interpreted by token type and protocol: access tokens are usually legitimately reused; consumed refresh tokens in rotation normally must not be reused; one-time tokens or nonces must be accepted only once; and session cookies may be sent across many requests but must never be stolen and replayed by someone else. Therefore, the system must distinguish legitimate reuse, unauthorized replay, and compromise signals requiring response.

This lesson belongs to the **Replay Protection** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** course. Its content connects token reuse to credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity federation, and account recovery. Learners will be able to model trust boundaries, prevent phishing, replay, and login abuse, and design secure token issuance, rotation, binding, detection, and revocation.

## 1. Learning Outcomes

After this lesson, learners will be able to:

- Distinguish legitimate token reuse, replay attacks, token theft, and client retries.
- Explain the differences among access tokens, refresh tokens, ID tokens, session cookies, one-time tokens, and idempotency keys.
- Describe why a copied bearer token can be replayed by anyone possessing it.
- Design refresh token rotation, token families, and reuse detection.
- Handle concurrent refreshes, request retries, and race conditions without accidentally issuing multiple valid token branches.
- Apply audience, issuer, expiry, scope, nonce, `jti`, and transaction binding appropriate to each token type.
- Explain sender-constrained tokens via DPoP or mTLS and the limitations of each mechanism.
- Design a replay cache with atomic consumption and cross-node synchronization.
- Distinguish replay protection from idempotency and protect sessions/cookies.
- Establish detection, revocation, notification, and recovery workflows when tokens are leaked.
- Write test criteria for replay, refresh reuse, clock skew, cache outages, and concurrent requests.

## 2. What Are Token Reuse and Replay Attacks?

A token is a carrier of information or authority accepted by a system under a protocol. Some tokens are designed for repeated use; others are for a single transaction or a single token exchange. Systems must tie usage policies to token types rather than applying a "one-time use only" rule to everything.

### 2.1. Distinguishing Cases

| Case | Meaning | Example |
| --- | --- | --- |
| Legitimate reuse | Token used multiple times as designed by the right subject/context | Client sends the same access token for multiple API requests |
| Replay attack | Attacker resends a captured valid token or proof in an unauthorized context | Stolen bearer access token used from an attacker's device |
| Refresh token reuse | A refresh token already rotated/consumed reappears | Old token used after the server already issued the next token |
| One-time token replay | A single-use code/challenge is resubmitted | Password reset token or consumed nonce used a second time |
| Legitimate retry | Client resends the same operation due to timeout or lost response | Refresh request succeeded but the response was lost |
| Session hijacking | Attacker steals a session identifier/cookie and uses it as the user | Session cookie stolen via malware or logs |

You cannot conclude a replay merely because the same access token appears across multiple requests. You must consider token type, client binding, request context, timing, device, and protocol. Conversely, an old refresh token appearing after rotation has completed is a stronger signal, especially when the server tracks consumed state.

### 2.2. Bearer Tokens and Copying Risks

A bearer token grants authority to whoever holds the token. If the token leaks, the server typically cannot tell from the token string alone whether the sender is the original client. Someone who obtains the token can send it over TLS from their own machine; TLS protects the token on the current wire leg, but does not invalidate a token that was already stolen.

Common leak sources:

- Logs, traces, error reports, or analytics accidentally recording `Authorization` headers.
- Browser storage, malicious extensions, XSS, or malware-controlled devices.
- Proxies, debugging tools, crash dumps, clipboards, or configuration files.
- Mobile backups, insecurely stored secrets, or rooted/jailbroken devices.
- URL query strings, referrers, or redirects containing tokens.
- Tokens sent to the wrong audience or overly broad clients.

## 3. Distinguishing Token Types

| Type | Purpose | Usage Pattern | Key Controls |
| --- | --- | --- | --- |
| Access token | Call resource servers/APIs | Usually reused until expiry/revocation | Audience, scope, expiry, sender constraints, revocation strategy |
| Refresh token | Obtain new access tokens | Usually longer-lived; rotation may consume old tokens | Rotation, family, reuse detection, client binding |
| ID token | Carry authentication info to client in OIDC | Validated in authentication responses | Issuer, audience, nonce, signature, time claims |
| Session cookie | Reference a server-side login session | Sent across many browser requests | Cookie flags, session rotation, server-side revocation, CSRF |
| Password reset token | Permit a bounded recovery action | Single-use, short-lived | One-time consumption, purpose binding, expiry |
| Email verification token | Verify control of an address | Single-use or per transaction | Recipient/purpose binding, expiry, replay prevention |
| DPoP proof | Prove client holds private key bound to token | Fresh proof per request | Signature, `htm`/`htu`, `iat`, `jti`, `nonce`, `ath` |
| Idempotency key | Identify retries of an operation | Can be resent with same request | Bind principal/operation/body, store result and TTL |

### 3.1. Access Tokens Are Permitted to Be Reused

An access token can be sent across many requests within its validity period. The resource server must check signature or introspection, issuer, audience, expiry, scope/authorization, and other bindings. If every access token use were treated as a replay, applications could not function normally.

### 3.2. Refresh Token Rotation Changes the Rules

Under rotation, the current refresh token is exchanged for a new refresh token. The old token is marked consumed and must not continue to be used for fresh exchanges. If the old token appears later, the server can detect either a copied token or an improperly handled client retry.

### 3.3. ID Tokens Are Not Access Tokens

An ID token is meant for the client to verify an OIDC authentication result; it is not by default a credential for calling APIs. Using an ID token as an access token or accepting tokens without checking audience can create confused-deputy flaws and widen replay exposure.

## 4. Threat Model and Trust Boundaries

A token flow typically traverses the client, authorization server/identity provider, API gateway, resource server, session store, token store, and logging/monitoring systems. Any of these places can become a leak point or an acceptance point.

~~~mermaid
flowchart TD
    C[Client / device] -->|Access token| G[API gateway]
    G --> R[Resource server]
    C -->|Refresh token| A[Authorization server]
    A --> T[(Refresh token family store)]
    R --> S[(Session / revocation state)]
    C -. token leaked .-> X[Attacker]
    X -->|Replay bearer token| G
    G --> D[Validation and risk policy]
    D --> R
    T --> D
~~~

### 4.1. Assets and Boundaries

- **Token issuer:** Issues tokens and manages lifecycle/revocation.
- **Client:** Stores and sends tokens; may be a browser, mobile app, desktop app, or workload.
- **Resource server:** Validates tokens and decides whether requests may proceed.
- **Token/session store:** Stores refresh family state, sessions, denylists, or revocation epochs.
- **Proxy/gateway:** Processes headers and might accidentally log tokens.
- **Device/authenticator:** Holds the private key if sender constraints are used.
- **Notification/recovery:** Channel where users receive alerts and regain control.

Never trust a client claiming that a token was rotated, revoked, or unused. Authoritative state must be stored and verified at the server or appropriate authority.

## 5. Core Principles for Limiting Replay

No single token attribute prevents all forms of replay. Multiple controls must be combined:

1. **Time limits:** Short expiry aligned with token value and refresh capability.
2. **Scope limits:** Clear issuer, audience, scope, subject/client, and purpose.
3. **Transaction binding:** Bind tokens/challenges to the exact transaction, redirect, resource, or operation.
4. **One-time consumption:** Single-use tokens must have consumed state updated atomically.
5. **Proof anti-replay:** Nonce/`jti`/timestamp and cache checking reuse within the allowed window.
6. **Sender constraints:** Bind tokens to client keys via DPoP or mTLS where appropriate.
7. **Reuse detection:** Track token family/rotation state and detect returning old tokens.
8. **Revocation:** Revoke related tokens/sessions/credentials and propagate state to validators.
9. **Storage protection:** Do not log tokens, keep tokens out of URLs, and protect client storage.

Expiry only bounds how long a token can be abused; it does not prevent replay within that period. Nonces and `jti` only work if the server checks uniqueness/consumption; merely adding claims to a token without storing state does not prevent a bearer token from being resent.

## 6. Refresh Token Rotation and Token Families

Refresh tokens typically live longer than access tokens and grant authority to continue a session. Consequently, if a refresh token is stolen, an attacker can maintain access after the old access token expires.

### 6.1. Basic Rotation

A token family represents the chain of refresh tokens issued sequentially for the same grant/client:

~~~text
RT-1 ACTIVE
   |
   | refresh exchange succeeds
   v
RT-1 CONSUMED  --->  RT-2 ACTIVE
                         |
                         | next successful exchange
                         v
                    RT-2 CONSUMED ---> RT-3 ACTIVE
~~~

Once `RT-1` has been consumed, the server persists state so `RT-1` is not accepted as a fresh token. The new token `RT-2` is linked to the same family and grant. If `RT-1` returns after `RT-2` was issued, that is a signal two parties may hold copies of `RT-1`.

### 6.2. Reuse Detection

When receiving a refresh token:

1. Verify the token belongs to a valid issuer/client/grant.
2. Look up token and family state in the authoritative store.
3. If the token is active and unexpired, process rotation inside a transaction/atomic operation.
4. Mark the old token consumed and mint the new token in the same logical operation.
5. If the token is already consumed/revoked, apply the reuse policy.
6. Record a security event and evaluate whether the entire family/grant/session must be revoked.

Many systems choose to revoke the entire token family upon detecting reuse because the server cannot know whether the party holding the old token is the legitimate client or the attacker. Specific decisions depend on protocol, client-binding capability, and retry handling.

### 6.3. Why Reuse Is a Signal Rather Than Absolute Proof

An old refresh token may reappear because:

- An attacker copied the token and used it after the real client.
- The client sent concurrent refresh requests from two tabs/devices.
- A successful response was lost so the client retried the old token.
- A mobile app was suspended/crashed and restored stale state.
- Two workers processed the same token due to a queue or race condition.
- A token store replica/cache returned stale state.

Therefore, systems need client-side single-flight refresh, proper idempotency/response recovery, and atomic rotation state persistence. Never create an overly wide grace window just to mask concurrency bugs; a grace window can give attackers extra opportunity to use a copied token.

### 6.4. Token Families and Blast Radius

When revoking a family, revoke all descendant refresh tokens belonging to that family. Determine whether access tokens already issued from the family are affected. If access tokens are self-verifying JWTs, they may remain valid until expiry unless resource servers check session/family revocation. Policy must clarify scope:

- Revoking a refresh family blocks minting new access tokens.
- Revoking a session can cause subsequent requests to be rejected if resource servers check session state.
- Existing access tokens require short TTLs, introspection, denylists, or revocation epochs if early blocking is needed.
- Compromised credentials/devices may need separate unlinking or resets.

## 7. Handling Concurrent Refreshes and Legitimate Retries

A client may fire multiple requests almost simultaneously when an access token expires. If every request refreshes independently, two requests may send the same old refresh token. The server processes the first and rotates to a new token; the second arrives later and may be flagged as reuse.

### 7.1. Client-Side Single-Flight

The client should maintain a single in-flight refresh operation per session/token family. Other requests await that result rather than firing parallel refreshes. After receiving new tokens, the client atomically updates token state and retries necessary requests.

### 7.2. Idempotent Refresh Handling

A short-lived retry mechanism can be designed if the client proves the same transaction/client and the server can return the committed result without minting another token branch. This mechanism requires:

- A random operation ID or idempotency key bound to principal, client, token family, and request.
- Short-term storage of the committed exchange result while protecting new token data.
- Returning the result only to the verified matching client context.
- Bounded TTL and retry count.
- Never letting an arbitrary idempotency key turn a revoked token back into active.

If the retry cannot be verified as the same legitimate transaction, treat it as reuse per policy and require re-authentication/recovery.

### 7.3. Atomic State Transition

Transitioning a refresh token must be an atomic operation or serialized per token family. If two nodes both read `RT-1` as active and mint `RT-2a` and `RT-2b`, the system creates two valid branches and loses the ability to track the token family cleanly. Use compare-and-swap, unique constraints, row locks, or an appropriate transactional store so only one exchange succeeds.

## 8. Access Tokens: Replay, Expiry, and Revocation

Access tokens are usually bearer tokens used multiple times. Replay protection should focus on reducing the value of stolen tokens and detecting anomalous use.

### 8.1. Limiting Lifetime and Scope

- Use an appropriate access token TTL, typically shorter than refresh tokens.
- Issue only necessary audiences; API A should not accept tokens meant for API B.
- Scope/permissions per least privilege.
- Do not put unnecessary sensitive data inside tokens.
- Verify issuer, signature, algorithm allowlist, expiry, not-before, and audience.
- Never trust claims solely because a token is signed; verify semantics and policy.

### 8.2. Revocation Strategy

Self-contained JWT access tokens can be verified offline. Issuer revocation does not invalidate the signature. Options:

- Short TTL to limit the abuse window.
- Opaque/reference tokens and introspection to the authorization server.
- Denylist by token ID or session reference.
- Principal/session revocation epoch checked by resource servers.
- Sender-constrained tokens so a copied token is insufficient without the private key.

Each option has trade-offs in latency, availability, privacy, and cost. If an API does not check revocation state, do not claim that access tokens are invalidated instantaneously.

### 8.3. Do Not Use jti Alone to Block Access Token Reuse

The `jti` claim identifies a token and can aid denylists/auditing. However, normal access tokens are allowed to be used many times, so storing `jti` and rejecting the second use breaks semantics. Only enforce one-time use for token/transaction types designed that way, or use `jti` for duplicate detection within a clearly defined protocol.

## 9. Sender-Constrained Tokens: DPoP and mTLS

Bearer tokens can be replayed if an attacker simply copies the token string. Sender-constrained tokens add proof that the request was sent by the client holding the key bound to the token.

### 9.1. DPoP

Demonstrating Proof of Possession (DPoP) uses a client-held asymmetric key to create per-request proofs. A token can be bound to a public key thumbprint; the resource server checks that the proof matches the key bound to the token.

A DPoP proof typically contains fields such as:

- HTTP method (`htm`).
- Target URI (`htu`) per protocol normalization rules.
- Issuance time (`iat`).
- Unique proof ID (`jti`).
- Server-supplied `nonce` if policy requires.
- Access token hash (`ath`) when the proof is used on a resource request.

The server verifies signature, key binding, method/URI, time, token hash, and nonce. To prevent proof replay, the server must store used `jti` values within the allowed time window or use stateful nonces. Checking only signature and `iat` lets an attacker resend the same proof within the acceptance window.

DPoP reduces the chance that a stolen token alone can be used from another client. It does not protect if an attacker compromises both the private key/client runtime, can ask the legitimate client to sign proofs, or controls the device.

### 9.2. mTLS

Mutual TLS authenticates the client using a certificate during the TLS handshake. Tokens can be bound to the client certificate/key; the resource server checks that the connection's certificate matches the binding inside the token.

mTLS suits many service-to-service or managed-client environments. Certificate lifecycles, private keys, rotation, revocation, and proxy termination must be managed. If TLS terminates at a proxy, the backend must receive client-certificate proof over an authenticated, trusted proxy channel; never trust client-supplied headers.

### 9.3. Limitations of Sender Constraints

- If the private key is stolen alongside the token, sender constraints no longer protect.
- If the client is compromised, malware can use the on-device key to mint valid proofs.
- Skewed clocks can cause valid proofs to be rejected or widen replay windows.
- DPoP/mTLS requires coordinated support from issuer, client, and resource server.
- Token binding must be checked at every resource server, not just the gateway.

## 10. Nonce, Timestamp, jti, and Replay Cache

A nonce is a random or unique value bound to a challenge/transaction. A timestamp bounds request/proof age. `jti` identifies a token or proof. These fields aid replay protection only when the verifier enforces an appropriate checking policy.

### 10.1. One-Time Nonce

A one-time challenge flow:

1. Server generates nonce via CSPRNG.
2. Stores nonce with principal/client, purpose, transaction, creation time, and TTL.
3. Sends nonce to client over an authenticated channel.
4. Client includes nonce in signed or protected proof/request.
5. Server verifies signature, transaction binding, TTL, and unconsumed state.
6. Server atomically marks nonce used before executing side effects.
7. Resubmissions with the same nonce are rejected or receive stored idempotent results per design.

### 10.2. Replay Cache

A replay cache stores used markers, e.g., a key combining issuer, client/key thumbprint, and `jti`. The cache requires:

- TTL at least equal to the replay acceptance window plus allowed clock skew.
- Atomic insert-if-absent or atomic consumption operation.
- Synchronization across nodes/regions where the same proof could be sent.
- Protection against premature eviction or data loss on restart to the required assurance level.
- Size bounds and flood protection against nonce/`jti` exhaustion.
- Failure policy: for sensitive operations, if replay cannot be checked, do not accept automatically.

Per-node local in-memory caches are insufficient if an attacker can send the same proof to different nodes. Use a shared store, key-based partitioning, or a mechanism with appropriate consistency guarantees.

### 10.3. Clock Skew

Timestamps help bound the replay window, yet controlled clock-drift tolerance is necessary. Too wide a window gives attackers extra time; too narrow breaks devices with skewed clocks. Use trusted server clocks, managed NTP, bounded skew, challenge nonces when needed, and clock-drift monitoring.

## 11. Session Cookies and Replay

Session cookies are normally sent on every browser request matching the domain/path. A cookie appearing multiple times is expected. The risk lies in an attacker stealing the cookie and using it from a different environment.

### Protective Measures

- Use HTTPS and `Secure` cookies.
- Use `HttpOnly` to reduce JavaScript cookie access; XSS prevention is still required.
- Set appropriate `SameSite` and CSRF protection for state-changing operations.
- Restrict `Domain`/`Path`; do not widen cookies to unnecessary subdomains.
- Rotate session IDs after login, step-up, and privilege changes.
- Enforce idle timeouts and absolute lifetimes.
- Revoke sessions server-side and synchronize across nodes.
- Never log cookies/session IDs or put them in URLs or analytics.
- Detect concurrent session use from anomalous contexts, while avoiding conclusions based solely on IP.

Session binding with device signals can help detect anomalies, though fingerprints are not cryptographic keys. For high assurance, consider sender-constrained tokens, device certificates, or passkey step-up.

### 11.1. CSRF and Replay Differ

CSRF causes a browser to send requests carrying the user's session cookie to a target site controlled by an attacker's trigger. Replay is resending a captured token/request/proof. The two issues can overlap but need distinct controls: `SameSite`/CSRF tokens/origin checks for CSRF; nonces, `jti`, timestamps, one-time consumption, and sender constraints for replay per protocol.

## 12. Request Signing and HMAC Replay Protection

Some APIs use HMAC or request signing instead of bearer tokens. The client signs request data with a secret/key; the server verifies the signature. To prevent replay, the signature must cover enough data to bind the request:

- HTTP method.
- Canonical request target/path/query under a single consistent rule.
- Body hash or payload digest.
- Timestamp.
- Unique nonce/request ID.
- Key ID/client identity and audience.

The server verifies signature and timestamp, then atomically consumes the nonce/request ID. Without a nonce or anti-duplication state, an attacker can replay the exact signed request within the timestamp window.

Canonicalization must be tightly specified: handling of query parameters, percent-encoding, duplicate headers, whitespace, body encoding, and proxy rewriting. Client and server must produce the exact same canonical representation; otherwise legitimate requests may be rejected or two different requests conflated.

HMAC only proves the sender holds the matching secret; if the secret leaks, an attacker can mint new signatures. Use per-client secrets, rotation, scoping, secure storage, and revocation.

## 13. Idempotency Does Not Replace Replay Protection

Idempotency handles resending the same operation due to retries without creating duplicate side effects. Replay protection prevents an old credential/proof/request from being used without authorization. The two mechanisms can work together:

| Mechanism | Goal | Example |
| --- | --- | --- |
| Replay protection | Reject already-used one-time proofs/tokens or wrong senders | Replayed DPoP `jti` |
| Idempotency | Return consistent results when a valid operation is retried | Client retries payment creation after timeout |
| Rate limiting | Bound request volume over a time interval | Mitigating floods on the token endpoint |
| Revocation | Stop credentials/sessions from continuing to be accepted | Revoking a refresh token family |

An idempotency key is not a secret and does not authenticate the sender. It must be bound to principal/client, operation, payload hash, and TTL. If the same key is used with a different payload, reject it. If used by another principal, never share results.

For financial operations or credential changes, idempotency records must be persisted durably long enough and tied to committed results. Never allow retrying a request that was rejected for authentication/authorization as if it were a successful transaction.

## 14. Detecting and Responding to Token Reuse

Signals may include:

- A consumed refresh token reappearing.
- Duplicate DPoP `jti` within the replay window.
- A used one-time nonce appearing again.
- A token family refreshed from a mismatched client/device.
- A session token used concurrently from inconsistent contexts.
- Refresh token rotation producing two branches or anomalous descendants.
- An access token used after principal/session revocation.
- A token appearing in logs, URLs, telemetry, or secret scans.

### 14.1. Response Workflow

1. Identify token type, issuer, client, subject, audience, and token family.
2. Verify status: active, consumed, revoked, expired, or unknown.
3. Distinguish legitimate retry/concurrency from unauthorized reuse using operation ID, client binding, timing, and history.
4. If compromise is indicated, revoke the refresh family/grant/session per policy.
5. Block related access tokens as feasible: introspection, denylist, session epoch, or wait out short TTL if instant revocation is unavailable.
6. Revoke/rotate client credentials or keys if private keys/secrets may be exposed.
7. Notify via verified contact channels; direct users to open the official application themselves.
8. Audit account changes, passkey/MFA changes, recovery methods, and executed actions.
9. Preserve audit evidence without raw tokens.
10. Recover using authentication/recovery of commensurate assurance and monitor subsequent logins.

Do not automatically permanently lock an account solely because an access token was used from a new IP. Conversely, do not ignore confirmed refresh reuse solely because the request came from a familiar IP.

### 14.2. Notification and Recovery

Notifications should not contain tokens or bearer links that revoke every session in one click. If the user does not recognize the activity, direct them to the official session management page, require re-authentication with a still-trusted factor, and support revoking sessions/credentials. If the notification email or device may also be compromised, use an independent recovery channel.

## 15. Pseudocode: Refresh Rotation with Atomic Consumption

The conceptual code below illustrates refresh token state transitions. Do not use it in place of OAuth/OIDC protocols or reviewed libraries.

~~~ts
async function rotateRefreshToken(presentedToken, clientContext) {
  const tokenRef = await identifyRefreshToken(presentedToken);
  if (!tokenRef) return rejectRefresh();

  return database.transaction(async (tx) => {
    const current = await tx.lockRefreshToken(tokenRef.id);

    if (!current || current.clientId !== clientContext.clientId) {
      return rejectRefresh();
    }

    if (current.status === "CONSUMED" || current.status === "REVOKED") {
      await tx.revokeTokenFamily(current.familyId, "REFRESH_TOKEN_REUSE");
      await tx.insertSecurityEvent({
        type: "REFRESH_TOKEN_REUSE_DETECTED",
        familyRef: current.familyRef,
        clientRef: clientContext.safeClientRef
      });
      return { action: "REAUTHENTICATE" };
    }

    if (current.status !== "ACTIVE" || current.expiresAt <= now()) {
      return rejectRefresh();
    }

    const next = await createNextRefreshToken(tx, current);
    await tx.markConsumed(current.id, now());
    await tx.insertRefreshToken(next);

    return { action: "ROTATED", refreshToken: next.secret };
  });
}
~~~

This is illustrative pseudocode. A production implementation must:

- Store verifiers/hashes of refresh tokens rather than plaintext tokens where architecture permits.
- Use unique constraints/row locks/compare-and-swap so one token has at most one active-to-consumed transition.
- Never send the new token out before the transaction commits.
- Handle lost responses via client-bound idempotent exchanges if supported by the system.
- Never return details that help attackers probe token families or account state.
- Revoke the family per policy and address already-issued access tokens.
- Emit events via an outbox so notifications/monitoring do not corrupt the transaction.

## 16. Real-World Scenario: Refresh Token Reused

A mobile app receives `RT-17` and uses it to request a new access token. The authorization server marks `RT-17` consumed, issues `RT-18`, and returns the response. Later, another request carrying `RT-17` arrives from a different device. The system must decide whether this is an attacker or a legitimate retry due to a lost prior response.

### Analysis

1. Check that `RT-17` was marked consumed and `RT-18` was issued in the corresponding family.
2. Check client/device binding, operation ID, and timestamp of the initial exchange.
3. If the second request is a retry of the committed operation with verifiable matching client context, return the stored result idempotently without minting `RT-19`.
4. If it cannot be proven to be the same operation or client binding mismatches, treat as suspicious reuse.
5. Revoke the family per policy, handle active access tokens, and require the user to re-authenticate.
6. Record audit events, alert via verified channels, and inspect recent changes.

### Design Mistakes to Avoid

- Storing only the current token without tracking consumed token state.
- Two nodes concurrently accepting the same refresh token and creating two branches.
- Using a long grace period without client binding.
- Revoking a refresh token while claiming access JWTs are instantly invalidated when APIs do not check state.
- Treating every repeated access token use as an attack.
- Accepting arbitrary client-supplied idempotency keys without binding principal/client/payload.

## 17. Acceptance Criteria and Testing

| Scenario | Expected Result |
| --- | --- |
| Valid access token used across multiple API requests | Accepted per audience, scope, expiry, and policy |
| Bearer token copied and used from another client | Mitigated by sender constraints/risk policy; detected via available signals |
| Active refresh token exchanged first time | Old token consumed and next token active in same family |
| Consumed refresh token resubmitted | Reuse policy triggers; family/grant handled per design |
| Two refresh requests arrive concurrently | Only one active-to-consumed state transition succeeds |
| Refresh response lost and client retries | Idempotent recovery returns old result only for verified same operation/client |
| Retry uses idempotency key with different payload | Rejected for request fingerprint mismatch |
| DPoP proof has valid signature but used `jti` | Rejected within replay window |
| DPoP proof uses wrong HTTP method or URI | Rejected because proof is not bound to actual request |
| DPoP proof outside time window | Rejected or new nonce/challenge required |
| Consumed one-time nonce resubmitted | Rejected; side effects never execute twice |
| Same proof hits two different API nodes | Shared atomic replay store permits only one acceptance |
| Replay cache unavailable | Sensitive actions do not automatically accept if replay cannot be checked |
| Client uses mTLS with certificate mismatching token binding | Rejected |
| Revoked yet unexpired JWT access token | Resource server enforces defined revocation strategy/SLA; never assumes signatures auto-expire |
| Session cookie revoked server-side | Subsequent requests rejected even if browser sends old cookie |
| Refresh token family revoked | Cannot mint new tokens from any descendant |
| Clock skew exceeds limit | Proof rejected or switched to challenge per policy; never widens replay window indefinitely |
| Token appears in logs | Secret scanning/redaction detects it; logs handled per incident policy |
| Confirmed token reuse | Audit, revocation, notification, and recovery triggered within scope |

### Operational Metrics

Track refresh reuse counts by client/app version, refresh concurrency rate, token family revocations, DPoP replay rejections, duplicate nonces, replay cache latency/errors, clock skew, access token lifetimes, revocation propagation time, and false-positive rates from retries. Breaking metrics down by client version helps spot single-flight or timeout-retry bugs without weakening system-wide controls.

## 18. Self-Check Exercise

A platform has a web app, mobile app, and APIs. Access tokens are short-lived JWTs; refresh tokens are rotated; the mobile app may execute parallel requests. Some APIs support DPoP, while internal systems use mTLS. The security team observes an old refresh token appearing twice after a new token was already issued.

Tasks:

1. Distinguish legitimate access token reuse from suspicious refresh token reuse.
2. Draw a state machine for a refresh token family and list states of old/new tokens.
3. Design single-flight refresh and idempotent retries to handle lost responses.
4. Explain how atomic consumption prevents two nodes from creating two token branches.
5. Describe DPoP `jti`/`nonce`/`ath` and why proofs require a replay cache.
6. Compare sender constraints via DPoP vs. mTLS; note limitations when a private key is compromised.
7. Select a revocation strategy for JWT access tokens and define an SLA.
8. Write test cases for concurrent refreshes, replayed proofs, cache outages, clock skew, and session revocation.

**Evaluation Hints:** A strong answer distinguishes per-token semantics, defines token family state, enforces atomic rotation, handles retries without arbitrary grace windows, applies sender constraints, uses a distributed replay cache, and plans access/session revocation. Never treat `jti` or expiry alone as a complete replay protection solution.

---

**Key Takeaway:** Token reuse is not automatically replay: access tokens are normally used multiple times; consumed refresh tokens in rotation or reused one-time nonces/proofs are signals that must be handled per specific semantics. Use **refresh rotation and token families**, atomic state transitions, sender constraints (DPoP/mTLS), and nonces/`jti`/timestamps with a consistent replay cache; distinguish legitimate retries using client/operation-bound idempotency; and maintain plans for session/token revocation, user notification, and recovery. Expiry, valid signatures, or a standalone `jti` claim are not enough to stop all forms of replay.
