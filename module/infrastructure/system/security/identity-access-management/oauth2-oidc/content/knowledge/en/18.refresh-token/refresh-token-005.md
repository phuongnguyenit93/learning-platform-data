# Reuse Detection and Implementation-Dependent Limits

A **refresh token** allows an OAuth client to obtain a new access token without requiring the user to repeat the entire authorization process. Because refresh tokens typically live longer than access tokens and can generate multiple subsequent access tokens, they are high-value credentials. If a refresh token is stolen, an attacker can keep obtaining new tokens within the grant's scope until the token is revoked, expires, or is blocked by Authorization Server (AS) policy.

A critical safeguard is **refresh token rotation**: on each successful refresh, the AS issues a new refresh token and invalidates the token just used. If an invalidated old token reappears, the AS can detect signs of replay/reuse and revoke the entire group of related tokens. However, rotation must be implemented alongside client-side concurrency controls, network error handling, and clear limit policies; otherwise, legitimate parallel refresh requests or retries after timeouts could be mistaken for attacks.

This lesson covers general OAuth 2.0 and OpenID Connect (OIDC) across web servers, SPAs, native apps, CLIs, workloads, APIs, and services. The principles are independent of Java, Spring, or any specific framework. The content focuses on reuse detection and limits that depend on how the AS is implemented.

## 1. Role and Sensitivity of Refresh Tokens

Access tokens typically have short lifetimes and are sent to a Resource Server to access APIs. Refresh tokens are sent to the AS's token endpoint to obtain new access tokens. The two token types serve different purposes and destinations.

| Attribute | Access Token | Refresh Token |
| --- | --- | --- |
| Purpose | Access resources/APIs within scope and audience. | Request a new access token under an issued grant. |
| Destination | Corresponding Resource Server/API. | Only the token endpoint of the AS that issued the token. |
| Lifetime | Usually shorter. | Can be longer, depending on AS policy. |
| Exposure Value | Can access APIs until expiration or blocked. | Can generate new access tokens repeatedly while still valid. |
| Protection Measures | Restrict audience/scope, short lifetime, and transport security. | Store as a long-lived credential, rotation, reuse detection, sender constraints, and revocation. |

A refresh token is not sign-in proof for displaying identity, is not an ID token, and must not be sent to business APIs. In OIDC, the ID token conveys user authentication results to the client; a refresh token is used solely with the AS under the granted authorization and policy.

### 1.1. When Does a Client Receive a Refresh Token?

The AS only issues a refresh token when policy, client type, grant, scope, and consent allow it. Clients must not assume every token response includes a refresh token. In OIDC, some OPs require the `offline_access` scope and appropriate consent to grant access when the user is not present; exact rules depend on the OIDC profile and provider.

For public clients such as SPAs or native apps, refresh tokens require special protection because the client cannot hold a shared client secret. OAuth 2.0 Security Best Current Practice requires refresh tokens for public clients to be sender-constrained or use rotation with reuse detection. The choice also depends on AS capabilities and the client platform.

### 1.2. Refresh Tokens May Be Opaque or Structured

Refresh tokens are typically random opaque strings. Clients should not decode, interpret, or infer permissions from token contents. Some implementations may use tokens with an internal structure, yet that format does not alter the principle: only the AS has authority to determine state and accept a refresh token.

The AS should generate tokens with high, unpredictable entropy; store hashes or secure references instead of raw values when architecture permits. Tokens must be bound to the client, subject/grant, scope, resource/audience, and appropriate lifecycle state.

## 2. How Does Refresh Token Rotation Work?

Under rotation, a refresh token is single-use. When a client sends the current token and the AS accepts it, the AS executes a state transition:

1. Verify the refresh token, client, and grant.
2. Mark the current refresh token as used/invalidated.
3. Issue a new access token.
4. Issue the successor refresh token if policy continues to allow refreshing.
5. Associate the new token with the same token family/grant to enable later reuse detection.

Illustrative token family:

```text
RT-1 (ACTIVE)
   |
   | successful refresh
   v
RT-1 (USED) ----> AT-1
   |
   +------------> RT-2 (ACTIVE)
                    |
                    | successful refresh
                    v
                  RT-2 (USED) ----> AT-2
                    |
                    +------------> RT-3 (ACTIVE)
```

After the second refresh, `RT-1` and `RT-2` can no longer be used to refresh. `RT-3` is the family's current token. If `RT-1` reappears, the AS knows a credential marked `USED` is being presented again. This signal may indicate token duplication or replay.

### 2.1. Rotation Must Be Atomic

The AS must update token state and issue the new token consistently. If two concurrent requests both use `RT-1`, only one request may win per policy. The other request must not fork an independent token branch that the AS cannot track.

Invalidating the old token and issuing the new token must be guaranteed within the same transaction boundary or equivalent mechanism. If state is updated partially, the system could issue multiple active tokens or falsely flag a legitimate token as reused.

### 2.2. Token Family

A token family is a group of consecutive refresh tokens across rotations, typically bound to a grant or session/device depending on AS design. When an old token in the family is detected being reused, the AS can revoke the active refresh token of that family to block both the attacker and the client holding the suspected credential.

There is no single mandatory family model across all providers. Some ASs manage families per grant; some bind them per client, device, or session; others use different terminology. Clients and operations teams must review the provider's exact semantics, especially revocation scope when reuse is detected.

## 3. Refresh Token Reuse Detection

**Reuse** occurs when a refresh token already invalidated after a prior use is sent again to the token endpoint. With strict rotation, the AS recognizes this token is no longer the family's active token.

Typical scenario:

1. The legitimate client receives `RT-1` and stores it.
2. An attacker copies `RT-1` from the client's device or memory.
3. The legitimate client uses `RT-1`; the AS issues `RT-2` and marks `RT-1` as used.
4. The attacker submits the copied `RT-1`.
5. The AS detects a used token reappearing.
6. The AS enforces its reuse policy, typically revoking the family's active token and requiring re-authentication/re-authorization.

```mermaid
sequenceDiagram
    participant C as Legitimate Client
    participant AS as Authorization Server
    participant A as Party with Token Copy

    C->>AS: Refresh with RT-1
    AS-->>C: AT-1 + RT-2
    Note over AS: RT-1 transitions to USED; RT-2 ACTIVE
    A->>AS: Replay RT-1
    AS->>AS: Detect RT-1 already USED
    AS->>AS: Apply reuse policy to token family
    AS-->>A: Reject refresh
    Note over C,AS: RT-2 may be revoked; client must re-authenticate
```

### 3.1. Why Is Reuse a Strong Signal?

When rotation works properly, the client should only use the latest token issued by the AS. An old token reappearing indicates a copy may exist outside the legitimate flow. Because the AS cannot always distinguish the real client from the attacker, safe policies usually favor revoking the affected family rather than trusting an unverified branch.

However, reuse is not absolute proof of an attacker. A client might send two concurrent refresh requests, retry an old token after a timeout, or restore an old backup. These cases must be addressed in client and operational design.

### 3.2. How Can the AS Respond?

Upon detecting reuse, the AS may:

- Reject the request using the old refresh token.
- Revoke the active refresh token or the entire related family.
- Revoke the corresponding grant or session if policy dictates.
- Log a security event and trigger alerts for monitoring systems.
- Require the user to re-authenticate and re-authorize.
- Subject the client/device/session to risk evaluation or temporary lockout.

Action scope is an implementation decision. Never assume every AS revokes the entire family or all already issued access tokens. Verify specific policies and test actual behavior.

## 4. Risk of Concurrent Refresh Requests

A common cause of false positives is the same client sending multiple refresh requests with the same token before receiving the first response.

For example, two browser tabs both detect that the access token is about to expire. Both send `RT-1`:

- Request A reaches the AS first, rotates `RT-1` successfully, and the AS returns `RT-2`.
- Request B arrives next, still sending `RT-1` because it has not received or shared the new state.
- The AS sees `RT-1` is `USED`, treats it as reuse, and revokes the family.

The user gets signed out even though no token was stolen. This is a client-side concurrency coordination bug.

### 4.1. Single-Flight Refresh

The client should ensure each session has at most one active refresh request at a time. Other requests needing a new access token should await the same refresh operation and use the new result once complete.

Implementation approaches by platform:

- Web server: lock per session/grant in the backend or use an atomic session update queue.
- SPA: use a shared promise/lock in the application context; across multiple tabs, coordinate across tabs or use a BFF.
- Native app: use an in-process lock and update secure storage atomically.
- Multi-instance workload: use a distributed lock/lease or centralized token management service; avoid having every instance refresh the same credential.

Single-flight must be scoped to the exact refresh token family/session. Do not use a global lock that blocks unrelated users on one another.

### 4.2. Atomically Persisting the New Token

Upon receiving a response with a new refresh token, the client must save the new token before allowing other requests to proceed. Once saved successfully, delete or overwrite the old token in memory/storage. If persistence fails, the client should not keep using the old token as if rotation never occurred.

With multiple processes or tabs, ensure all see the latest token or only one component handles refreshing. If each process holds an independent copy of the refresh token, race-induced reuse becomes more likely.

## 5. Timeouts and Lost Responses After AS Rotation

A difficult situation happens when the AS accepts `RT-1`, marks it `USED`, and generates `RT-2`, yet the response is lost in transit. The client only sees a timeout and still holds `RT-1`.

If the client resends `RT-1`, the AS may detect reuse and revoke the family. This is not necessarily an attack; it can be a network fault preventing the client from receiving the new token.

The client cannot determine with certainty whether the AS committed the rotation based solely on a timeout. Therefore:

- Do not retry infinitely using the old refresh token after an indeterminate timeout.
- If the AS offers an official idempotency/recovery mechanism, use that exact mechanism.
- If the AS provides a grace period for recently rotated tokens, understand its duration and security impact before enabling it.
- If no safe recovery mechanism exists, treat it as an unknown state and require re-authentication/re-authorization when needed.
- Log the timeout event without the token; correlate with AS logs using a request ID/correlation ID if available.

### 5.1. Grace Periods and Security Trade-Offs

Some ASs allow the old token to be accepted during a short grace period to handle retries or delayed requests. This reduces false sign-outs from races/timeouts, but widens the window during which a copy of the old token remains accepted.

A grace period is not a universal OAuth requirement. If used, you should:

- Choose a short window matching network and client characteristics.
- Limit reuse count or permit only a single retry if supported by the AS.
- Monitor old tokens reused within the grace window.
- Evaluate whether returning the new response to the same client can be done safely.
- Be able to disable or tighten it when risk levels rise.

Never synthesize a grace period on the client by continuing to resend old tokens. Only the AS can decide how to accept rotated tokens.

## 6. Sender-Constrained Refresh Tokens

Rotation is one way to detect reuse. Another approach is binding the refresh token to a key held solely by the legitimate client. Even if the token is copied, an attacker lacking the corresponding key cannot use the token.

Two common mechanisms:

- **DPoP (Demonstrating Proof of Possession):** the client proves key possession using a signed proof per request per DPoP rules.
- **mTLS certificate-bound tokens:** the token is bound to a client certificate; requests must prove possession of the corresponding private key over TLS.

Sender constraints reduce the value of an isolated copied refresh token. They do not eliminate the need for key protection, rotation, expiry, and monitoring. If an attacker compromises both the token and the private key, or controls the client runtime, risk remains.

### 6.1. DPoP

With DPoP, the client holds a private key and sends a signed JWT proof on each request per DPoP rules. The AS binds the refresh token to the registered or presented public key/thumbprint. When refreshing, the client must prove possession of the matching key.

Benefits:

- A copied refresh token alone cannot be used without the private key.
- Usable in some public client environments without needing a shared client secret.
- Reduces token replay from other devices.

Limitations:

- The DPoP key must be stored and protected securely.
- Nonce, timestamps, `jti`, and replay handling must follow the specification.
- Does not protect if an attacker compromises both the process and the key on the device.
- DPoP and refresh token binding support depend on the AS/client.

### 6.2. mTLS

With mTLS, the AS binds the token to a client certificate. The client must present the matching certificate when calling the token endpoint or Resource Server per configuration. With only the refresh token and without the certificate's private key, an attacker cannot use the token as an ordinary bearer credential.

mTLS typically fits workloads, backends, or environments capable of managing certificates. On end-user devices, distributing, protecting, and rotating certificates can be more complex.

## 7. Implementation-Dependent Refresh Token Limits

OAuth defines how refresh tokens are used, yet many lifecycle and reuse-detection policies depend on the AS. Clients must clearly understand limits enforced by the OP/AS and never hardcode one provider's assumptions into generic behavior.

| Limit/Policy | Questions to Verify | Impact |
| --- | --- | --- |
| Absolute lifetime | Maximum lifetime of a token family/grant from initial issuance? | Caps the maximum time refreshes can extend access. |
| Inactivity/idle lifetime | How long without refreshing before the token expires? | Revokes unused grants. |
| Rotation | Does every refresh issue a new refresh token? | Dictates whether the client must update the token on every refresh. |
| Reuse detection | How does the AS detect reuse of an old token? | Determines replay detection and response behavior. |
| Family revocation | Upon reuse, does the AS revoke the current token, whole family, or whole grant? | Defines sign-out scope and user impact. |
| Grace period | Is an old token accepted again within a short window? | Reduces false positives but widens the replay window. |
| Concurrent refresh | How does the AS handle two requests using the same token? | Shapes the client's single-flight design. |
| Client binding | Is the refresh token bound to client ID or authentication method? | Prevents tokens from being used by another client. |
| Sender constraint | Does the AS support DPoP or mTLS for refresh tokens? | Reduces isolated token-copying risk. |
| Scope/resource restriction | Can refresh requests reduce scope or restrict resources? | Prevents privilege escalation beyond the original grant. |
| Device/session limit | Is there a cap on active sessions, devices, or token families per account? | Controls the number of long-lived access points. |
| Revocation propagation | Does revocation immediately affect both refresh and access tokens? | Determines actual time needed to block access. |

### 7.1. Absolute Lifetime

Absolute lifetime caps the maximum age of a grant or token family, even if the client refreshes continuously. It prevents sessions from existing forever just because an app runs in the background.

Clients must prepare for refresh tokens being rejected upon hitting absolute lifetime and guide the user through re-authentication/re-authorization. Avoid trying to extend lifetimes by creating multiple background grants without valid consent and policy.

### 7.2. Inactivity Lifetime

Inactivity lifetime caps how long a token can go unused. The AS may revoke a refresh token if there is no activity within a defined period. This reduces the number of lingering stale credentials.

Do not send periodic refresh requests solely to keep a token alive when the user is not using the application. Background refreshes require valid purpose, limits, and appropriate consent.

### 7.3. Concurrent Devices and Sessions

Some ASs enforce a limit on active sessions/devices per user or client. When exceeded, the AS may reject new grants or revoke old sessions per policy. The RP should clearly indicate which device will be terminated before the user confirms.

Never assume one refresh token corresponds to one device across all implementations. Verify whether token families are tied to grants, clients, sessions, or devices.

## 8. Scope and Resource Limits During Refresh

A refresh token is not a way for a client to request higher permissions than granted by the user or AS. Per OAuth, if `scope` is sent in a refresh request, it must not exceed the originally granted scope. The AS may grant a narrower scope or enforce other policies per consent.

Example request:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&
refresh_token=REFRESH_TOKEN_VALUE&
scope=profile.read
```

For confidential clients, the request must authenticate the client using its registered method. Some ASs support `resource`/`audience` parameters per profile or extension; clients may only use them if registered and supported by the AS. Never add new resources or broader scopes to bypass consent.

If new permissions are needed, the client must go through an appropriate authorization/consent flow rather than attempting to silently escalate privileges with the current refresh token.

## 9. Refresh Token Storage by Client Type

Refresh tokens are long-lived credentials. Storage strategies depend on platform and architecture.

| Client Type | Storage Strategy | Key Notes |
| --- | --- | --- |
| Web server | Server-side session store/secret store, encrypted with restricted read access. | Browser only holds an opaque session cookie; never expose refresh tokens to JavaScript. |
| BFF | Backend holds refresh tokens; browser holds a secure session cookie. | CSRF defenses, session controls, and never return refresh tokens to the SPA. |
| Pure SPA | Prefer architectures avoiding long-term credential storage; if AS issues refresh tokens, follow sender constraint/rotation and storage rules. | XSS can read tokens in runtime or storage; consider a BFF. |
| Native app | OS secure storage, hardware-backed keys if available. | Never store in logs, plain files, clipboard, or unprotected backups. |
| CLI | OS credential store or secret store; restrict file permissions and user account access. | Never store in shell history, terminal output, or shared config files. |
| Workload/service | Secret manager, HSM/KMS, or workload identity. | Isolate credentials per workload, environment, and trust boundary. |

### 9.1. Do Not Store Tokens Where They Are Easily Copied

Avoid:

- Source code, repositories, container images, or public config files.
- URLs, query strings, browser history, or Referer headers.
- Logs, traces, crash dumps, analytics, telemetry, and support tickets.
- Clipboards, temporary files, shell history, or terminal transcripts.
- Shared storage across applications outside the same trust boundary.
- Unencrypted backups or backups without access controls.

When the client receives a new refresh token, it must replace the old token in storage. If the AS rotates the token but the client keeps the old one due to a write failure, the next refresh can trigger reuse detection.

## 10. Safe Client-Side Refresh Workflow

A client should manage refreshes as a locked stateful operation, not an arbitrary background request.

Recommended workflow:

1. Check the current access token and its expiration; refresh only when needed per policy.
2. Acquire the single-flight lock for the appropriate session/token family.
3. Read the latest refresh token from secure storage.
4. Send one request to the token endpoint over HTTPS, including client authentication or sender proof if required.
5. If successful and a new refresh token is returned, persist the new token atomically.
6. Update the access token and expiration/scope metadata.
7. Remove the old token and release the lock so waiting requests proceed.
8. If the AS returns a terminal error like `invalid_grant`, do not retry infinitely; mark the session for re-login and handle credentials per policy.

Pseudocode example:

```text
function getValidAccessToken(session):
    if accessTokenIsValid(session):
        return session.accessToken

    acquireSingleFlightLock(session.id)
    try:
        reloadLatestSessionState(session.id)

        if accessTokenIsValid(session):
            return session.accessToken

        oldRefreshToken = secureStore.read(session.refreshTokenRef)
        response = refreshAtAuthorizationServer(oldRefreshToken)

        if response.success:
            if response.refresh_token exists:
                secureStore.atomicReplace(
                    session.refreshTokenRef,
                    response.refresh_token
                )
            session.accessToken = response.access_token
            session.expiresAt = calculateExpiry(response.expires_in)
            persistSessionMetadata(session)
            return session.accessToken

        if response.error == "invalid_grant":
            markSessionReauthenticationRequired(session)
            clearUnusableRefreshToken(session)
            return REAUTHENTICATION_REQUIRED

        handleTransientFailureWithBoundedRetry(response)
    finally:
        releaseSingleFlightLock(session.id)
```

This is architectural pseudocode. Clients must handle indeterminate timeouts according to AS capabilities; never default to repeatedly resending the old token.

## 11. Error Handling and Distinguishing Causes

`invalid_grant` is a common error when a refresh token is expired, revoked, wrong client, wrong grant, or already rotated. An error code alone does not prove an attacker is present.

| Scenario | Indicator | Action |
| --- | --- | --- |
| Refresh token expired | `invalid_grant` or equivalent error. | Require re-authentication/re-authorization. |
| Token revoked | Refresh request rejected. | Terminate the related session and explain sign-in is required. |
| Old token reused | AS detects `USED` token reappearing; may revoke family. | Flag session as suspicious, require re-authentication, and investigate. |
| Two concurrent requests | One request succeeds, the other is rejected; may log reuse. | Fix single-flight/concurrency and check whether the family was revoked. |
| Response lost after rotation | Client times out while AS may have issued a new token. | Use official recovery if available; otherwise treat state as unknown and re-authenticate. |
| Wrong client authentication | `invalid_client`. | Check client credentials/method; do not confuse with refresh token reuse. |
| Invalid sender proof | DPoP/mTLS error or corresponding auth error. | Check key/certificate and proof; do not downgrade to a weaker bearer token. |
| Invalid scope | `invalid_scope` or equivalent error. | Request only scopes within the grant; obtain new consent if more permissions are needed. |

### 11.1. Do Not Retry Infinitely

Continuous retries with an invalid refresh token generate load, trigger additional alerts, and complicate investigations. Clients must distinguish transient network/service errors from terminal grant errors. Only retry transient errors with bounded backoff; never infinitely retry `invalid_grant`, `invalid_client`, or sender constraint errors.

### 11.2. What Should Users See?

If a refresh token is revoked or reuse is detected, the client should inform the user that the session has expired and they need to sign in again. Do not reveal technical details that could help an attacker evade detection. If a device management page exists, display that the session was terminated and prompt the user to review account activity.

## 12. Reuse Monitoring and Investigation

The AS should log reuse detection events with enough information for investigation without containing raw refresh tokens.

Fields that can be logged:

- Timestamp, request ID/correlation ID, and issuer.
- Client ID and internal grant/session/token family identifier.
- Hashed token identifier or internal reference; never log the raw token.
- Token state prior to request (`USED`, `REVOKED`, `EXPIRED`, ...).
- Sender constraint verification result, if applicable.
- IP/ASN/network region within policy-permitted bounds.
- Handling outcome: rejected, family revoked, re-authentication required.
- Reuse count per client, account, or family within a time window.

Never write refresh tokens to logs, traces, alerts, or tickets. To link events, use internal token IDs, controlled hashes, or non-credential family IDs.

### 12.1. Signals Worth Investigating

- A `USED` refresh token reappears from a different IP/ASN or device.
- Multiple reuse events in a short window for the same client/family.
- Unusual spikes in refresh requests or requests at times the client is typically idle.
- A family is repeatedly revoked immediately after rotation.
- A client emits many concurrent refresh requests due to multiple tabs/instances.
- Sudden spike in `invalid_grant` errors following a client release.
- Sender proof failures or unexpected DPoP key/certificate changes outside rotation schedules.

A reuse event may stem from an attack or a client bug. Correlate AS logs, client logs, deployments, request IDs, devices, and timeout timestamps before concluding. If credential theft is indicated, prioritize containment and account protection.

### 12.2. Metrics and Alerting

| Metric | Purpose |
| --- | --- |
| Refresh success/failure rate | Detect AS outages or broken client rollouts. |
| Reuse detection count | Measure how often used tokens reappear. |
| Token family revocation count | Track families revoked due to reuse or policy. |
| Concurrent refresh conflict | Detect multiple requests using the same token in one session. |
| Refresh latency/timeout rate | Identify lost responses or slow AS performance. |
| Reauthentication rate | Track user impact following revocation/rotation. |
| Sender proof failure rate | Detect DPoP/mTLS key errors or anomalous requests. |

Establish baselines per client, platform, and workload type. Never apply one fixed threshold across smart TVs, SPAs, web servers, and service-to-service workloads.

## 13. Revocation When Reuse Is Confirmed

If the AS detects reuse, policy typically revokes the associated token family so neither the old nor the new token can keep minting access tokens. The RP/client must treat the response as indicating an invalid session.

An incident response workflow can include:

1. AS rejects the reused refresh token and applies family revocation per policy.
2. AS logs a security event with family/client identifiers, without raw tokens.
3. Client receives the terminal error, deletes the invalid refresh token, and transitions the session to require re-authentication.
4. If a session management page exists, show the terminated session and provide account protection actions.
5. If theft is suspected, evaluate access tokens issued from the family and apply introspection/denylist/state checks if architecture supports them.
6. Investigate the leak source: storage, XSS, malware, backups, logs, lost devices, or compromised workloads.
7. Require obtaining a new grant/refresh token through an appropriate authorization flow after user authentication.

Revoking a refresh token does not automatically invalidate all self-contained access tokens at Resource Servers. If immediate blocking is required, the AS and Resource Server must use distributed state checks or denylists. Otherwise, already issued tokens may remain accepted until `exp`.

## 14. Implementation-Dependent Limits and Trade-Offs

The following policies can vary substantially across ASs. Confirm via documentation and testing rather than assuming.

| Policy | Strict Configuration | Permissive Configuration | Trade-Off |
| --- | --- | --- | --- |
| Reuse response | Revoke entire token family immediately when a `USED` token reappears. | Alert or partially revoke based on risk score. | Strict blocks replay better but easily forces re-authentication if clients race. |
| Grace period | Reject old token immediately after rotation. | Allow retry within a short window. | Short window reduces false positives but creates a replay window. |
| Rotation | Rotate on every refresh. | No rotation or periodic rotation. | Rotation catches reuse better; non-rotation requires sender constraints and compensating controls. |
| Absolute lifetime | Family has a fixed maximum age. | Refreshes extend lifetime with activity. | Maximum age limits long-term exposure but increases re-logins. |
| Inactivity timeout | Revoke after short period of non-use. | Keep token long even with low activity. | Short timeout trims lingering credentials but can hurt UX. |
| Session/device cap | Limit active token families. | Unlimited or very high cap. | Limits shrink attack surface but require good device management UX. |
| Sender constraint | Require DPoP/mTLS. | Bearer refresh tokens. | Sender constraints block isolated token replay but add key management complexity. |
| Revocation propagation | Resource Server checks state quickly. | JWT verified offline until expiry. | State checks enable immediate revocation but add AS latency/dependency. |

### 14.1. Policies Should Be Documented as an Operational Contract

Development teams need to know:

- Is rotation enabled for this client?
- At what exact moment is the old refresh token invalidated?
- Does reuse revoke the family, grant, or only the submitted token?
- Does a grace period exist, how long is it, and is retry count capped?
- How are two concurrent refresh requests with the same token handled?
- When a response times out, is there a recovery API or mechanism?
- What are the absolute lifetime and inactivity lifetime?
- Is the refresh token bound to a client, device, DPoP key, or mTLS certificate?
- How does revoking a refresh token affect already issued access tokens?
- Where can users view and revoke sessions/devices?

Answers must be recorded in the deployment documentation/runbook for each AS/client. Do not enforce one generic policy across all clients when risk levels and technical capabilities differ.

## 15. Example: Multi-Device Application

A user signs in on a laptop and a phone. Each device has its own RP session and refresh token family. The laptop uses `RT-L1`; the phone uses `RT-P1`.

| Device | Token Family | Current Refresh Token | Status |
| --- | --- | --- | --- |
| Laptop | `family-L` | `RT-L2` | Active |
| Phone | `family-P` | `RT-P3` | Active |

If a copy of `RT-L1` is reused after the laptop rotated to `RT-L2`, the AS may revoke `family-L`. Under a per-device isolated family model, the phone session `family-P` can continue working. If the AS manages both devices under a shared grant/family, revocation scope may be broader. The RP must verify semantics so the UI never promises only one device is logged out if the AS actually revokes the entire grant.

When the laptop is revoked, the RP should delete the laptop session, revoke the related refresh token family, and apply access token state checks if needed. The phone can continue operating if families are isolated and account policy does not mandate signing out all sessions.

## 16. Common Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Using refresh token as access token | Token sent to APIs inappropriately and exposed. | Only send refresh tokens to the AS token endpoint. |
| Storing refresh tokens in logs or URLs | Long-lived credential leaked via logs/history/analytics. | Redact and use protocol-compliant headers/bodies; never log raw tokens. |
| Failing to persist new refresh token after rotation | Client keeps sending old token and hits reuse detection. | Atomically persist new token and delete old copy. |
| Multiple tabs/instances refreshing simultaneously | Race condition creates false positives and revokes family. | Single-flight or distributed coordination per session. |
| Retrying old token after ambiguous timeout | AS may treat as replay and revoke family. | Use official recovery if available; otherwise re-authenticate as needed. |
| Disabling reuse detection to avoid sign-outs | Stolen tokens can continue being used undetected. | Fix concurrency/retries; only adjust grace policy after risk review. |
| Overly long grace period | Attackers gain extra time to use copied old tokens. | Keep short, monitor, and review regularly. |
| Allowing refresh scope broader than original grant | Can bypass original consent/permissions. | Never request broader scope; use a new authorization/consent flow. |
| No absolute lifetime | Refreshes can keep sessions alive indefinitely. | Configure appropriate absolute and inactivity lifetimes. |
| Assuming refresh revocation immediately kills JWT access tokens | APIs may keep accepting JWTs until `exp`. | Use introspection, denylists, or state checks if needed. |
| Sharing a refresh token uncontrolled across devices | Hard to pinpoint compromised devices and revoke individually. | Separate token families/sessions per device when AS supports it. |
| Not protecting DPoP/mTLS keys | Token and key stolen together defeat sender constraints. | Store keys in secure storage/HSM and enforce rotation workflows. |

## 17. Implementation and Operations Checklist

**AS Configuration**

- [ ] Define which clients receive refresh tokens and for what purpose.
- [ ] For public clients, use rotation/reuse detection or sender-constrained refresh tokens per OAuth Security BCP.
- [ ] Document how the AS invalidates old tokens and family revocation scope on reuse.
- [ ] Configure absolute lifetime and inactivity lifetime.
- [ ] Define grace period, concurrent refresh, and recovery behavior if applicable.
- [ ] Bind refresh tokens appropriately to client/grant/resource/scope.
- [ ] Provide a revocation endpoint/policy and test propagation.

**Client and Storage**

- [ ] Only send refresh tokens to the trusted AS token endpoint over HTTPS.
- [ ] Store tokens in a backend secret/session store or appropriate secure storage.
- [ ] Never write tokens to logs, URLs, analytics, clipboard, or unprotected backups.
- [ ] Enforce single-flight refresh per session/token family.
- [ ] Atomically persist new refresh tokens after rotation.
- [ ] Never infinitely retry old tokens after timeouts or `invalid_grant`.
- [ ] Only request scopes/resources within the grant; new permissions require authorization/consent.

**Detection and Response**

- [ ] Log reuse events using family/token references, never raw tokens.
- [ ] Track reuse counts, family revocations, refresh failures, timeouts, and sender proof failures.
- [ ] Distinguish true reuse from race conditions, lost responses, and buggy rollouts.
- [ ] On suspected reuse, revoke the family/grant per policy and require re-authentication.
- [ ] Assess already issued access tokens and the Resource Server's ability to block old tokens.
- [ ] Provide a way for users to view/revoke devices and sessions.
- [ ] Test rotation, replay, timeout, races, grace periods, and revocation propagation.

Refresh token rotation enables the AS to detect reuse of an old credential; sender constraints reduce the value of an isolated copied token. Both measures must be paired with concurrency management, secure storage, token age limits, and monitoring. When selecting policies, clearly specify token family boundaries, reuse behavior, grace periods, timeouts, and revocation latency according to actual AS capabilities. Clients must retain only the latest refresh token, prevent concurrent requests, and handle timeout states cautiously so coordination errors do not trigger unintended sign-out cascades.
