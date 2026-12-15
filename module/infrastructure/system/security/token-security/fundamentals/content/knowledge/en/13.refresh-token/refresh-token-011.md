# Refresh Token Replay

## 1. The problem: a reused refresh token can prolong access

In the **Refresh token** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, we examine a critical token-lifecycle scenario: **refresh token replay**—a compromised or copied refresh token sent back to the Authorization Server (AS) to request new access tokens.

Suppose an order management application has user Alice:

1. Alice completes a valid OAuth 2.0/OIDC flow. The client receives **access token** `A1` and **refresh token** `R1`.
2. `A1` has a short lifetime, e.g., 15 minutes, used to call the Orders API.
3. When `A1` approaches expiry, the client sends `R1` to the token endpoint to obtain `A2`.
4. If another party obtains `R1`, that party can also try sending `R1` to obtain new access tokens.

If the system allows `R1` to be reused repeatedly without binding or reuse-detection mechanisms, a holder of the stolen token can continuously request new access tokens throughout the refresh token's lifecycle. **A short access token TTL is insufficient to solve a leaked refresh token.**

**Replay** here does not necessarily mean an attacker broke a JWT signature. They can simply **re-present the exact issued credential string**. Protecting refresh tokens must therefore span issuance, storage, token-endpoint usage, rotation, time bounds, revocation, and reuse detection.

### Learning objectives

After this lesson, you will be able to:

- Distinguish refresh token replay from access token replay, authorization code replay, and other authentication errors.
- Explain **refresh token rotation**, **token families**, and why the AS must detect use of replaced tokens.
- Understand the risks of **two concurrent refresh requests**, post-timeout retries, and loosely designed grace windows.
- Contrast **rotation** with **sender-constrained refresh tokens** using DPoP/mTLS where supported.
- Design a refresh endpoint with client binding, scope/audience bounds, TTLs, storage, atomic updates, and safe auditing.
- Write a test matrix verifying reuse detection, revocation reactions, and effects on unexpired access tokens.

## 2. How do refresh tokens differ from access tokens?

| Token type | User | Recipient | Purpose | Risk if stolen |
|---|---|---|---|---|
| **Access token** | OAuth client | **Resource server** (API) with matching audience | Call APIs within granted permissions | Another party calls APIs while valid |
| **Refresh token** | OAuth client | **Authorization Server/token endpoint** | Request new access tokens per granted authorization | Another party can sustain or recreate API access |
| **ID token** (OIDC) | OIDC client | Client verifying login | Describes user authentication outcome | Exposes identity data or abused if client/API misuses it |

**JWT vs. opaque** is how a credential is represented, not its purpose. Refresh tokens are usually created as random opaque strings, though an implementation may use another structure; clients **should not decode or infer permissions** from refresh tokens. The AS must verify the token per exact contract.

A semantic point: access tokens can carry `scope`, `aud`, `sub`, `iss`, and `exp` claims; refresh tokens must be **bound to the client and grant** by the AS so they do not become arbitrary permission-minting credentials.

### 2.1. Why short-lived access tokens alone are not enough

~~~text
10:00   AS issues A1 (15 minutes) + R1 (longer lifecycle)
10:05   Attacker captures R1
10:15   A1 expires
10:16   Attacker uses R1 to obtain A2
10:31   A2 expires
10:32   If R1 stays usable -> obtains A3, A4, ...
~~~

Times in this example are purely illustrative. Real abuse exposure depends on client type, grant, lifetime policies, client authentication, sender constraints, and anti-replay controls.

**Bounding access token TTL shrinks how long each individual access token can be used**, yet curbing the creation of additional tokens requires protecting refresh tokens and the renewal process.

### 2.2. Refresh tokens are not meant for resource servers

Wrong:

~~~http
GET /api/orders/order-721 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <REFRESH_TOKEN>
~~~

The Orders API must **reject refresh tokens** due to wrong credential type/purpose. Refresh tokens may be presented only to the AS token endpoint over a protected channel—never in query strings, logs, or business APIs.

## 3. How does a replay attack work?

A bearer refresh token can be used by whichever party holds the exact string, unless the AS requires additional proof. Common leak sources include:

- **XSS** or third-party scripts in the browser accessing the token store.
- **Malware** on the device, app backups, or a compromised device.
- Refresh tokens written to **logs, telemetry, crash reports, debug files, CI/CD**.
- Tokens placed in **URLs/query strings**, emails, chats, or configs committed to repositories.
- Exposed **client secret/private key** on a confidential client allowing another party to pass client authentication.
- Misconfigured transport or secret managers.

Token exposure does not automatically mean an attack succeeded. If a refresh token is **bound to a client** and the client must authenticate with an unexposed secret/key, a party holding only the refresh token may be unable to exchange it. For public clients, `client_id` is an **identifier rather than a secret proof**, so suitable mechanisms like **rotation** or **sender constraints** are required.

### 3.1. Example of a reused refresh token

~~~mermaid
sequenceDiagram
    actor A as Alice
    participant C as Legitimate Client
    participant AS as Authorization Server
    participant X as Holder of leaked token
    A->>C: Log in and authorize
    AS-->>C: Access token A1 + refresh token R1
    Note over X: R1 leaks via an insecure channel
    C->>AS: Refresh using R1
    AS->>AS: Validate R1 and mark used
    AS-->>C: Access token A2 + refresh token R2
    X->>AS: Try refreshing with already-used R1
    AS->>AS: Detect reuse of R1
    AS->>AS: Revoke active token family per policy
    AS-->>X: invalid_grant, issue no token
    C->>AS: Try refreshing with R2
    AS-->>C: Reject; require re-authorization
~~~

In this example, **rotation and reuse detection** turn reusing `R1` into an anomaly signal, enabling the AS to block the entire related refresh token chain.

### 3.2. You cannot always tell who the attacker is

A more dangerous case: **the attacker sends `R1` first**.

~~~text
T0: AS issued R1 to the client.
T1: Attacker learns R1 and sends a refresh request first.
T2: If other checks pass, AS issues R2 to the first request.
T3: Legitimate client sends R1, detected as reuse.
T4: AS invalidates the refresh token family per policy.
~~~

The AS **cannot deduce** that the first request belongs to the legitimate user merely because it arrived first. Replay detection helps **detect competing usage** and cut off further refreshing, yet cannot guarantee the attacker never received an access token or accessed APIs before being blocked.

**Detecting reuse is a signal of suspected credential exposure, not definitive proof of which party stole it.** Duplicate requests can also stem from client retry bugs or multiple tabs.

## 4. Rotation: replacing the refresh token on every use

**Refresh token rotation** is a mechanism where the AS **issues a new refresh token on each successful refresh and invalidates the refresh token just used**.

Illustrative lifecycle:

~~~text
R1 (ACTIVE)
  |
  +-- refresh succeeds --> R1 (USED), R2 (ACTIVE)
                                    |
                                    +-- refresh succeeds
                                         --> R2 (USED), R3 (ACTIVE)
~~~

A request attempting to reuse `R1` or `R2` after replacement will be rejected and handled under replay-detection policy.

### 4.1. What is a token family?

A **token family** is a common implementation pattern representing the **chain of refresh tokens spawned from a single grant/session**. This is an **AS-internal design concept**, not a mandatory standard OAuth 2.0 field.

Illustrative AS-side metadata:

~~~json
{
  "family_id": "fam-example-501",
  "grant_id": "grant-example-881",
  "client_id": "shop-web",
  "subject_id": "alice-123",
  "status": "ACTIVE",
  "absolute_expires_at": "2030-02-01T00:00:00Z",
  "current_refresh_token_id": "rt-003",
  "generation": 3
}
~~~

This is **illustrative metadata**, not a refresh token payload and not a mandatory schema. An AS can store parent–child relationships, version/grant states, or another structure as long as it reliably detects previously used tokens.

### 4.2. Useful states

| State | Meaning | Usable to request new tokens? |
|---|---|---|
| **ACTIVE** | Current token, unused and still valid | Yes, if client/grant/policy checks all pass |
| **USED / ROTATED** | Token already exchanged for its successor | **No**; a request reusing it is a replay signal |
| **REVOKED** | Token or family revoked per policy | No |
| **EXPIRED** | Token expired per absolute/idle lifetime | No |
| **COMPROMISED** (if used) | Family flagged as suspected exposed | No, unless a dedicated re-authenticated recovery mechanism exists |

Many designs enforce **a single ACTIVE token per family**. When reuse of a replaced token is detected, the AS typically **invalidates the family's current token** so neither party can keep using that chain.

### 4.3. Why retain traces of old tokens?

If the AS **immediately deletes every record of R1** upon issuing R2, a request reusing R1 may look identical to a nonexistent token. The AS will lack information linking that event to the active family and **struggle to detect family-level replay**.

Retain identifiers/verifiers of used tokens for as long as retention policy requires in order to:

- Determine that it was once valid and which family it belonged to.
- Distinguish **reuse of an old token** from a **never-issued random token string**.
- Revoke the related family and emit an audit event.

There is no need to store **raw refresh tokens**. Store a lookup identifier, a protected hash/HMAC of the high-entropy random token, status, `family_id`, and necessary metadata. Old records must have TTLs and purge policies.

## 5. Atomicity: preventing two concurrent refreshes from both succeeding

A severe mistake:

~~~text
Thread A: reads R1 -> sees ACTIVE
Thread B: reads R1 -> sees ACTIVE
Thread A: issues R2, marks R1 USED
Thread B: issues R3, also marks R1 USED
~~~

Without synchronization, **two different child tokens** can be issued from one refresh token. That breaks the single-use assumption and complicates replay detection.

### 5.1. State updates must be atomic

Common solutions:

- DB transaction combined with **row-level locking** on the family/grant.
- **Compare-and-swap**: transition status from ACTIVE to USED only if current status is still ACTIVE.
- Unique constraints or version numbers ensuring there cannot be two valid ACTIVE child tokens in the same family.
- Generate new token, record state, and commit **as one consistent transaction**; on failure, roll back instead of persisting half-completed state.

Illustrative SQL showing a one-time condition:

~~~sql
UPDATE refresh_tokens
SET status = 'USED',
    used_at = CURRENT_TIMESTAMP
WHERE token_hash = :verified_token_hash
  AND status = 'ACTIVE'
  AND expires_at > CURRENT_TIMESTAMP;
~~~

Only **one transaction** is permitted to move a row from ACTIVE to USED. **Updated row count** is one signal deciding whether the request may continue; however, ensuring both child token and family state remain consistent still requires transactions and extra constraints.

### 5.2. Re-read state after locking

An implementation using family locking needs to:

1. Look up relevant metadata using the safely processed token.
2. Lock the family/grant row inside a transaction.
3. **Re-read** token and family state after acquiring the lock; never trust pre-lock reads.
4. If token is already USED, record a replay event, revoke family per policy, and return `invalid_grant`.
5. If token is ACTIVE, verify client/grant/scope and time boundaries.
6. Mark old token USED and insert the new ACTIVE token inside the transaction.
7. Return new credentials to the client only after commit completes.

With distributed storage, multi-region deployments, or asynchronous replication, locking on a single node alone cannot guarantee system-wide single-use. A state source with sufficiently strong consistency or equivalent concurrency control is needed.

## 6. Retries, timeouts, and multiple tabs: replay is not always intrusion

Suppose a client sends `R1`; the AS commits issuance of `R2`, yet the HTTP response drops on the wire. The client **does not know R2**, so it retries with `R1`. Under pure rotation, that retry is **reuse of a consumed token** and can revoke the entire family.

Another case: two tabs both see the access token nearing expiry and send refresh requests with R1 concurrently.

~~~mermaid
sequenceDiagram
    participant T1 as Tab A
    participant T2 as Tab B
    participant AS as Authorization Server
    T1->>AS: refresh(R1)
    T2->>AS: refresh(R1)
    AS->>AS: Process one request first, R1 moves to USED
    AS-->>T1: A2 + R2
    AS->>AS: Second request sees R1 USED
    AS-->>T2: invalid_grant or replay reaction per policy
~~~

This must be engineered from the start; otherwise users may face repeated logouts even with no attacker present.

### 6.1. Reducing client-side contention

- Use **single-flight refresh**: within a session, requests await one Promise/refresh operation instead of sending multiple requests.
- Across multiple tabs, consider **BroadcastChannel**, leader election, shared workers, or an appropriate coordination mechanism—still designed safely against XSS and sync bugs.
- In a BFF, keep tokens/refresh operations server-side for a single coordination point; across multiple BFF instances, use locks or trusted shared state.
- Proactively refresh slightly before access token expiry with a small safety margin, yet **never fire parallel refreshes**.
- When refresh is rejected, clear invalid credential state and send the user to re-login/re-authorization; avoid infinite retries.

### 6.2. Should the server allow a grace period?

Some systems choose a **grace period** for network-error retries. This is a **security tradeoff**, not a mandatory OAuth feature.

If the AS simply "lets R1 be reused for 30 seconds and keeps minting new tokens," an attacker holding R1 can exploit that window. Such a design **weakens replay detection**.

If retries/idempotency are genuinely needed:

1. Define clear requirements: client type, network reliability, risk level.
2. Bind retries to appropriate **client/sender proof**; an old bearer token **alone** cannot reliably identify a legitimate retry.
3. Avoid spawning additional independent child tokens from one old token.
4. Keep the retry window very narrow, with auditing and abuse analysis.
5. Never label all reuse "safe retry"; when unproven, prefer rejecting and handling suspected token exposure.

A self-submitted idempotency key from a public client **does not automatically defend against attackers** if an attacker can copy or guess that data. Threat-model before allowing credentials to be returned on repeated requests.

## 7. Sender-constrained refresh tokens: proving the sender holds the key

Rotation detects reuse of a refresh token; **sender constraint** tries to prevent someone who only captured the token string from using it. A refresh token bound to a key/certificate can require refresh requests to prove possession of the corresponding cryptographic material.

### 7.1. DPoP

With **DPoP (RFC 9449)**, the client uses an asymmetric key to produce a **proof JWT** for requests to the token endpoint. When the AS issues a refresh token bound to a DPoP key, subsequent refreshes must include a valid proof per profile rules.

The AS may need to verify:

- Proof signature and matching public key.
- HTTP method (`htm`) and URI (`htu`) per DPoP rules.
- Timestamp (`iat`), `jti`, and proof-replay prevention mechanisms.
- Nonce when required by the AS per DPoP.
- Match between the **request's DPoP key** and the **binding stored for the refresh token**.

**A DPoP proof is not an access token** and does not replace the refresh token. It is supplementary evidence proving the sender holds the bound key.

### 7.2. mTLS and certificate binding

An AS can authenticate clients via mTLS and bind refresh tokens to client credentials or certificates per supported mechanisms. Binding must be **enforced by the AS at refresh time**, not merely checking for an HTTPS connection.

Distinguish:

- **Standard TLS:** protects transit, yet does not prove the same client across separate refreshes.
- **mTLS client authentication:** client proves possession of the certificate's private key upon connecting.
- **Sender-constrained token:** AS/RS additionally verifies the token is bound to the sender's key/certificate per the applicable profile.

### 7.3. Comparing rotation and sender constraints

| Measure | Primary goal | Limitations |
|---|---|---|
| **Refresh rotation** | Detect old token reuse, cut family on suspected replay | Attacker may use token before real client; benign retries can trigger reuse |
| **Sender-constrained refresh token** | Block parties holding only the token string without key/cert | Does not protect if both token and key leak or are abused on a compromised device |
| **Client authentication** | Authenticate confidential clients at the token endpoint | Does not replace public-client protections; bypassed if client secret leaks |
| **TTL and revocation** | Shrink token survival window and stop minting new tokens | Does not prove the holder is the legitimate party |

Under **OAuth 2.0 Security Best Current Practice (RFC 9700)**, for refresh tokens issued to **public clients**, the AS must use **sender-constrained refresh tokens or refresh token rotation** to detect/prevent replay per profile. Combining both provides defense in depth where supported, though one should not assume every deployment implements both.

**PKCE protects the authorization code exchange**; it does not turn an already-issued refresh token into a sender-constrained token on later refreshes.

## 8. Protecting refresh tokens by client type

### 8.1. SPA/browser

Browsers face XSS and third-party script risks; keeping refresh tokens in JavaScript or stores like localStorage expands exposure surface. Architectural choices:

- **Backend-for-Frontend (BFF):** browser uses a securely configured session cookie while backend keeps access/refresh tokens server-side.
- If a public browser client holds refresh tokens directly, the AS needs rotation or sender constraints per security requirements; the client minimizes exposure, coordinates refreshes, and handles reuse.
- Restrict third-party scripts, apply proper CSP, defend against XSS, and protect code delivery integrity.
- Never place refresh tokens in URLs, query strings, fragments, WebSocket URLs, frontend logs, or telemetry.

BFFs need protection against **CSRF, session fixation, and XSS-driven unauthorized actions**, securing cookies with appropriate `Secure`, `HttpOnly`, `SameSite`, and server-side authorization checks. `HttpOnly` restricts JavaScript from reading cookies, yet does not stop malicious actions executed within the user's session.

### 8.2. Mobile/native

- Store refresh tokens in OS credential-protection mechanisms where possible, e.g., keychain/keystore.
- Use **Authorization Code + PKCE** with native-app redirects/deep links and protect callbacks.
- Never embed long-lived client secrets and claim to be a confidential client; distributed client binaries can be inspected.
- Consider key binding via DPoP or other sender constraints if AS/client support them.
- On user logout or lost devices, revoke grants/device sessions per policy.

A rooted/jailbroken or malware-controlled device can bypass secure storage benefits; no storage completely withstands an actively compromised device.

### 8.3. Backend/confidential client

- Authenticate client to the token endpoint using the registered method such as protected client secret, `private_key_jwt`, or mTLS.
- Bind refresh tokens to the **exact client and grant**; never use Client A's token at Client B.
- Keep secrets in a secret manager/keystore, scoped per workload/environment, using TLS and redaction.
- Coordinate refreshes across multiple instances to avoid requests reusing old tokens.
- If a workload uses only the **Client Credentials Grant**, refresh tokens normally need not be issued; the client can re-authenticate to request new access tokens.

## 9. Lifecycle and revocation policies

Refresh tokens generally outlive access tokens, so multiple boundaries must be enforced:

| Boundary | Meaning | Risk if omitted |
|---|---|---|
| **Absolute lifetime** | Maximum lifetime of grant/token family since issuance | Repeated rotation can sustain access indefinitely |
| **Idle timeout** | Revoked if refresh token/session goes unused for a period | Unused credentials live too long |
| **Per-token expiry** | Individual refresh tokens may carry their own limits | Leaked token leaves a long retry window |
| **Client/grant binding** | Token belongs to right client, subject, and authorization scope | Token misused by wrong app or privilege escalation |
| **Revocation/logout** | Stop further issuance on logout, password change, account lock, or replay detection | Another party can keep obtaining access tokens |
| **Token family state** | Track active/used tokens and reuse events | Unaware when old tokens are replayed |

A sound policy never allows rotation to extend **absolute lifetime** beyond the initial limit without re-authorization, when that is a product security requirement.

### 9.1. Rotation does not automatically widen scope

Under RFC 6749, refresh requests must not request scopes **broader than the originally granted scope**. Example:

~~~text
Granted: orders:read
Refresh request: orders:read orders:delete
=> AS must not additionally grant orders:delete merely because R1 is valid.
~~~

The AS must enforce:

- Granted client/grant permissions.
- Permitted scopes at refresh time (may be narrowed by policy).
- Permitted audience/resource; never blindly accept another resource.
- User/tenant/workload status and re-authorization requirements when needed.

If new scopes are needed, the client must go through an appropriate authorization flow. **Refresh rotation protects credentials; scope migration changes permissions.**

### 9.2. Revoking a refresh token differs from revoking an access token

Suppose R1 is replayed and the AS revokes the family. That blocks **requests for new access tokens** via that refresh token family. However, already-issued access token A2 may:

- Continue to be accepted until `exp` if it is an **offline-verified JWT** and the RS performs no extra state checks.
- Be rejected earlier if the RS uses **opaque token introspection**, denylists/session versions, or an appropriate revocation mechanism.

Hence, reacting to refresh replay must also consider **still-living permissions** at resource servers. Simply revoking R2 does not undo data already accessed earlier.

## 10. Designing the token endpoint to issue nothing on replay

A typical OAuth 2.0 refresh request:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<REFRESH_TOKEN>&client_id=shop-web
~~~

This illustrates a **public client** request. Confidential clients must include **client authentication** matching their registered method, typically via headers, client assertions, or certificates. `client_id` alone does not authenticate a confidential client.

### 10.1. Validation order at the AS

1. Request arrives over HTTPS with a properly formatted body; reject refresh tokens in query strings.
2. Authenticate confidential clients or identify and bind public clients per profile.
3. Verify the `refresh_token` grant type is allowed for the client.
4. Safely verify the refresh token, locate the grant/family, and verify it belongs to the right client.
5. For sender-constrained tokens, verify the proof/key/certificate attached to the token.
6. Check token and family state, absolute/idle expiry, and revoked/compromised flags.
7. Check subject/client remain allowed to refresh per policy; scope/audience stay within bounds.
8. **Atomically consume old token and create new token** when using rotation.
9. If a replaced token is reused, record replay, revoke family per policy, and issue no new credentials.
10. Return a safe response over HTTPS with anti-cache headers, logging no raw tokens.

All requests need resource limits and appropriate monitoring; **rate limiting does not replace rotation or sender constraints**.

### 10.2. Java pseudocode: handling families safely

Types `RefreshTokenStore`, `RefreshFamily`, `ClientContext`, `RefreshGrant`, and `TokenIssuer` below are **conceptual application types**, not built-in Spring Security classes.

~~~java
// Pseudocode: all family-related changes occur inside a transaction.
TokenResponse refresh(
        ClientContext client,
        String presentedRefreshToken,
        Set<String> requestedScopes) {

    require(client.isAllowedGrant("refresh_token"));

    String verifier = tokenVerifier.secureLookupKey(presentedRefreshToken);
    RefreshMetadata metadata = refreshStore.lookup(verifier);
    if (metadata == null) {
        throw new InvalidGrantException();
    }

    RefreshOutcome outcome = transaction.run(() -> {
        RefreshFamily family = refreshStore.lockFamily(metadata.familyId());
        RefreshTokenRecord oldToken =
            refreshStore.findTokenRecordForUpdate(verifier);

        require(family.belongsTo(client));
        clientProofPolicy.verifyBinding(client, family);

        // Once locked, RE-READ current state.
        if (oldToken.isUsedOrRotated()) {
            refreshStore.revokeFamily(family.id(), "suspected-replay");
            audit.recordRefreshReuse(family.id(), client.id());
            // Return result so transaction COMMITS the revocation.
            return RefreshOutcome.replayDetected();
        }

        require(oldToken.isActive());
        require(family.isActiveAndWithinLifetime());
        require(grantPolicy.allowsRefresh(family, client, requestedScopes));

        IssuedCredentials next = tokenIssuer.issueWithinGrant(
            family.grant(), requestedScopes
        );

        refreshStore.markUsed(oldToken.id());
        refreshStore.storeNextActiveToken(
            family.id(), next.refreshTokenVerifier()
        );
        audit.recordRotation(family.id(), client.id());
        return RefreshOutcome.success(next.toOAuthResponse());
    });

    // Throw error ONLY AFTER transaction commits revocation state.
    if (outcome.isReplayDetected()) {
        throw new InvalidGrantException();
    }
    return outcome.tokenResponse();
}
~~~

**Caveats when translating to real code:** the snippet only illustrates responsibilities. `RefreshOutcome` is a hypothetical type letting revocation state commit **before returning an error**; throwing an exception directly inside the transaction can cause the framework to roll back the revocation/audit too. A real implementation needs proper transaction boundaries and result types, never returning tokens when transactions fail.

Also implement protection for verifier secrets, missing-token handling, client verification, constant-time comparisons, default scopes when omitted, resource/audience checks, concurrency, and policy-based incident reactions. **Do not implement OAuth/cryptographic protocols from scratch when a trusted Authorization Server framework is available.**

### 10.3. Protecting refresh token data

Opaque refresh tokens can be generated via a **CSPRNG** with sufficiently high entropy. The AS should avoid storing raw tokens in the database unless necessary. It can store:

~~~text
non-secret lookup_id / token_id
token_verifier = HMAC or appropriate hash for high-entropy random secret
family_id
grant_id, client_id, subject_id
status = ACTIVE | USED | REVOKED
issued_at, expires_at, used_at
sender_binding_reference (if any)
~~~

When using HMAC as a verifier, keep the HMAC key separate and protected. When using hash/HMAC, the goal is preventing raw token leaks from the DB while allowing exact lookups; algorithm choice must reflect **token entropy** and threat model, never treating reversible encryption or arbitrary hash strings as automatically safe.

### 10.4. SQL and constraints for one ACTIVE token per family

Example invariants:

~~~text
Each ACTIVE family has at most one ACTIVE refresh token.
Each token transitions ACTIVE -> USED at most once.
Child tokens are created only after verifying and consuming the parent token.
Once a family is REVOKED, no refresh in that family can issue new tokens.
~~~

Transactions, row locks, optimistic versions, and appropriate unique constraints can enforce these invariants. Placing a unique constraint solely on the token value is **insufficient**, as it does not prevent two distinct child tokens from being created from one parent token.

## 11. OAuth errors and client reactions

When a refresh token is invalid, expired, belongs to another client, was revoked, or was reused, the token endpoint typically returns the OAuth **`invalid_grant`** error per RFC 6749.

Example response:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
~~~

Never return raw tokens, sensitive family IDs, subjects, or credential-probing hints in responses. When **confidential client authentication** fails, the appropriate error is normally **`invalid_client`**, carrying its own OAuth status/header rules.

### 11.1. What should clients do upon receiving `invalid_grant`?

- Do not retry indefinitely with the same refresh token.
- Halt requests requiring the invalidated credential.
- Remove related access/refresh tokens from stored state where appropriate.
- Direct the user to re-login/re-authorization or notify them the session expired.
- Across multiple tabs, synchronize logout state so other tabs do not keep using old refresh tokens.
- Never log tokens on error; record only safe metadata.

`invalid_grant` has multiple causes (expired, used, wrong client, revoked...), so clients must not parse arbitrary messages to deduce security internals. The AS can record exact reasons in **protected internal audits**.

## 12. Protecting token responses and reducing exposure surface

An illustrative OAuth refresh response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<NEW_ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "<NEW_REFRESH_TOKEN>",
  "scope": "orders:read"
}
~~~

When rotation applies, the client must **consistently replace the old refresh token with the new token** after a successful response. Never keep both R1 and R2 as valid tokens to alternate between.

Measures:

1. Use TLS; never put refresh tokens in URLs or query strings.
2. Include anti-cache headers and prevent proxies from caching token responses.
3. Redact `refresh_token`, `access_token`, Authorization headers, client assertions, and secrets in logs, traces, and APM.
4. Never send tokens via analytics, crash reporting, support tickets, or consoles.
5. When storing new tokens, update state atomically/consistently across client instances.
6. Restrict token access within the client by **least privilege**.

Flawed persistence of a new refresh token can make the client lose R2 and retry R1, triggering reuse and session revocation. That is why **client storage and concurrency** are integral to replay protection design.

## 13. Reuse detection, revocation, and monitoring

### 13.1. What should be observed?

| Signal | Operational meaning |
|---|---|
| Successful refreshes by client/grant | Normal issuance; watch for anomalous traffic |
| USED token re-presented | Replay signal or client retry/concurrency bug |
| Many `invalid_grant` errors post-rotation | Possible client bug or attempts with stolen credentials |
| Same family refreshed from unusual contexts | Investigate; do not conclude from IP alone |
| Abnormally high refresh rate | Possible app loop, abuse, or misconfigured TTL |
| Spike in family revocations after deploy | Possible multi-tab sync bug or new app version issue |
| Tokens mixed across issuers/clients | Possible client binding or tenant-isolation misconfiguration |

Logs can record **`requestId`, `clientId`, protected grant/family identifier, event type, timestamp, rejection reason, policy version**, plus device/IP metadata processed per personal-data policies. **Never log raw tokens or HMAC keys.**

### 13.2. Responding to suspected token compromise

1. Revoke affected families/grants to stop issuing further access tokens.
2. Assess already-issued access tokens and early-invalidation options at resource servers.
3. Require user re-login or re-authorization when needed; consider step-up auth for sensitive accounts.
4. Identify the leak vector: XSS, malware, logs, storage, client secrets, proxies, or app bugs.
5. Review suspicious API actions during the suspected window.
6. Close the credential leak path and monitor for recurrence.

**Never automatically declare an account definitely hacked** based solely on one USED-token replay event; evaluate retry/concurrency causes too.

### 13.3. Multi-device and multi-session handling

If the same user logs in on phone, browser, and desktop, a sensible design **separates families per client/session/device grant**. When a token on one device is replayed, policy can revoke just that family or broader scope if risk dictates. Never assume all devices share one single refresh token.

Whether to revoke all sessions or a single family must be defined upfront, aligned with logout and device-management features.

## 14. Testing replay protection

### 14.1. Server-side matrix

| Case | Expectation |
|---|---|
| R1 ACTIVE, valid client/grant, unexpired | Issue A2 and R2 per policy; R1 transitions to USED |
| Resend R1 after R2 was issued | Reject, detect reuse, handle family per policy |
| Two concurrent requests with same R1 | At most one ACTIVE-to-USED transition and successor issuance |
| Attacker uses R1 before real client | When second request reuses R1, detect contention and invalidate family; do not guess which was valid |
| Client A sends Client B's refresh token | Reject, issue no token |
| Refresh token past absolute lifetime | Reject |
| Refresh token past idle timeout | Reject |
| Family REVOKED | Issue no new access token |
| Grant has `orders:read`, request asks `orders:delete` | Do not escalate permissions |
| Token used for ungranted resource/audience | Grant no out-of-policy permissions |
| Sender-constrained token missing proof or wrong key | Reject |
| Replayed DPoP proof when replay check enabled | Reject per DPoP policy |
| Nonexistent/never-issued refresh token | `invalid_grant`, leak no family information |

### 14.2. Client-side matrix

| Case | Expectation |
|---|---|
| 20 API requests simultaneously see expiring access token | At most one refresh operation per session when feasible |
| Two tabs need refresh together | Coordination or consistent policy; no infinite loop |
| Network timeout after AS committed R2 | Do not retry R1 infinitely; reconcile state and re-login when needed |
| Client receives R2 successfully | Persist and use R2; stop using R1 |
| Browser reloads mid-refresh | Do not retain stale token marked ACTIVE |
| Refresh returns `invalid_grant` | Stop retrying that credential; clear state appropriately and prompt new authorization |
| App logs out | Delete client tokens and invoke AS revocation where possible |
| Client hits transient server errors | Bounded retry per policy, avoiding concurrent refresh bursts |

### 14.3. Infrastructure security checks

- Refresh tokens never appear in **queries, paths, browser history, business API Authorization headers**, support tickets, or logs.
- Token responses carry `Cache-Control: no-store` and transport protections.
- Secrets/DPoP keys or mTLS credentials stay inside trust boundaries.
- Multi-instance AS clusters cannot mint two ACTIVE child tokens from one parent token.
- Reuse detection logs audit events without returning secret data to callers.
- Once a family is revoked, successor refresh tokens are rejected.
- Offline JWT access tokens behave post-revocation per published policy (may remain valid until expiry).
- Metrics and alerts distinguish client retry bugs from abuse patterns using factual signals.

## 15. Common mistakes

| Mistake | Why is it dangerous? | Fix |
|---|---|---|
| Long-lived and infinitely reusable refresh tokens | Token holders can maintain access indefinitely | Rotation or sender constraints, lifetimes, and revocation |
| Rotating while erasing all traces of R1 | Cannot detect replayed old tokens | Retain verifier/status/family metadata per retention |
| Allowing two requests to exchange R1 concurrently | Mints two successor tokens, breaking single-use | Atomic transactions, locks/CAS, and constraints |
| Wide grace windows re-issuing tokens for R1 | Gives attackers an opportunity to use old tokens | Strongly bound retries or reject, guided by threat model |
| Assuming every reuse is definitely a hacker | Can stem from tabs/retries or timeouts | Audit, investigate, and reduce races while still protecting the family |
| Reducing only access-token TTL | Exposed refresh tokens can still mint new access tokens | Protect refresh tokens at both AS and client |
| Trusting a public client's `client_id` as strong auth | Anyone can know a `client_id` | Rotation/sender constraints; proper client classification |
| Treating PKCE as protection for every refresh | PKCE protects code exchange, not subsequent refresh tokens | Verify refresh grants/bindings separately |
| Putting refresh tokens in URLs or logs | Credentials get copied | Use POST/TLS token endpoint, redaction |
| Calling resource servers with refresh tokens | Wrong credential type and trust boundary | APIs accept only access tokens matching profile/audience |
| Refresh tokens granting new scopes | Privilege escalation outside grant | Retain or narrow scopes; request new permissions via authorized flows |
| Revoking R2 and assuming A2 dies immediately | Offline JWT access tokens may remain valid | Design TTLs and revocation at RS |
| Allowing rotation to extend sessions unbounded | Expands exposure duration | Explicit absolute lifetime/idle timeout |
| Failing to separate families per device/session | Single incident creates hard-to-scope blast radius | Isolate and manage sessions per grant/policy |

## 16. Scenario exercises

### Scenario A — R1 is reused

The AS rotated `R1` into `R2` for Alice. Later a request re-presents `R1`.

**Question:** Is returning `invalid_grant` for R1 alone sufficient?

**Answer:** Under rotation/reuse detection, this must be treated as suspected replay with the defined reaction—typically invalidating the active refresh token family, logging an audit, and requiring re-authorization. Simply rejecting R1 while leaving R2 usable lets whoever holds R2 (potentially an attacker who sent first) keep refreshing.

### Scenario B — attacker arrives first

An attacker holds `R1`, sends a refresh request, and receives `R2` before the legitimate client. The real client later presents `R1`.

**Question:** Can the AS tell the first request was the attacker solely by arrival order?

**Answer:** No. The first request can receive tokens if all checks pass. Reuse on the later request signals contention; the AS should revoke the family per policy and review already-issued access tokens.

### Scenario C — two tabs refresh concurrently

Two browser tabs both use `R1`. One gets `R2`; the other gets `invalid_grant` and the family is revoked.

**Question:** Is the security logic broken or is the client under-engineered?

**Answer:** The client likely lacks refresh coordination, leading to operationally benign reuse. The server must still protect rotation; use single-flight, cross-tab coordination, and consistent state persistence to reduce occurrences.

### Scenario D — TLS is enabled

An app sends refresh tokens over HTTPS, yet saves them in a publicly readable debug file.

**Question:** Is TLS sufficient against replay?

**Answer:** No. TLS protects transit, not files/logs from being read. Storage protection and rotation/sender constraints are required.

### Scenario E — refresh token invalidated while access token remains valid

The AS revokes a family due to reuse. A previously issued JWT access token has 10 minutes left and Orders API verifies offline.

**Question:** Will Orders API automatically reject this JWT?

**Answer:** Not necessarily. Without additional state checks at Orders API, the JWT may remain accepted until `exp`. Design revocation/session-state mechanisms or shorten TTLs per risk.

### Scenario F — public client with `client_id`

An SPA sends `client_id=shop-web` alongside a refresh token. Developers say `client_id` protects the token from attackers.

**Question:** Is that enough?

**Answer:** No. A Client ID is a public identifier, not a secret proving the authentic app is running. Public clients require rotation or sender constraints under modern security practices.

### Scenario G — refresh requests admin privileges

A client holds an `orders:read` grant, yet sends `scope=orders:read orders:admin` when refreshing.

**Question:** Can the AS grant it because the refresh token is valid?

**Answer:** No. Refresh requests must not expand scopes beyond the granted authorization; gaining admin rights requires a new authorization/approval process.

### Scenario H — DPoP and a compromised device

A refresh token is bound to a device's DPoP key. An attacker steals only the token string from logs.

**Question:** Can the attacker easily refresh?

**Answer:** When the AS enforces binding properly, an attacker lacking the key may fail to use the token. However, if malware on the device compromises both the token and the ability to sign with the private key, sender constraints are no longer absolute; defense in depth remains necessary.

## 17. Takeaways

Track **three separate yet connected lifecycles**:

1. **Access token:** short-lived credential to call resource servers; must validate issuer, audience, timestamps, scope, and per-resource/action permissions.
2. **Refresh token:** credential to request new tokens at the AS; must be bound to client/grant and protected against theft/replay.
3. **Refresh token family/grant:** longer-lived per-session/device state; requires rotation or sender constraints, expiry, reuse detection, and revocation.

Core operational rules:

~~~text
R1 ACTIVE -> valid refresh -> R1 USED, R2 ACTIVE
R1 USED   -> reused        -> suspected replay, block family per policy
R2 ACTIVE -> family revoked -> cannot refresh further
~~~

**Rotation makes reuse of old refresh tokens detectable; sender constraints block parties lacking keys from using tokens.** Both must operate within a system featuring consistent transactions, client protections, grant bounds, TTLs, auditing, and incident response.

Validly signed, unexpired access tokens can still be abused if refresh tokens are stolen. Conversely, **revoking refresh tokens does not automatically revoke all issued offline JWT access tokens**. Coordinate token protection across clients, token endpoints, and resource servers to prevent sustained unauthorized access.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework, Section 6](https://www.rfc-editor.org/rfc/rfc6749#section-6): refresh token grant, client binding, and scope limits.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): requiring refresh token rotation or sender constraints for public clients, reuse detection, and grant protection.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking refresh/access tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying token state via introspection.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession and key-bound tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS, client authentication, and certificate-bound tokens.
- [RFC 9068 — JSON Web Token Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): claims, scope/audience, and access tokens.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT validation and trust boundaries.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, clients, and refresh flows in OIDC.
- [OWASP OAuth2 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): guidance on securing OAuth flows and tokens.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session management, credential storage, and session protection.
