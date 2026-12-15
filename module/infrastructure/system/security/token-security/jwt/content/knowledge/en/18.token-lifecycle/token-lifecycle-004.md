# Refresh Token Rotation and Reuse Detection

## 1. Why Is Refresh Token Rotation Needed?

In OAuth 2.0, access tokens typically have a relatively short lifetime and are sent to resource servers to access APIs. When an access token expires, the client may need a way to obtain a new access token without prompting the user to log in again every time. **Refresh tokens** fulfill that role: the client sends a refresh token to the Authorization Server to request a new access token under the previously granted authorization.

Refresh tokens usually stay valid longer than access tokens and can mint many access tokens over the lifetime of a session. Therefore, if a refresh token is stolen, an attacker can keep exchanging it for new access tokens until the token expires or is revoked.

Example of a session:

~~~text
Login
   |
   v
Access token A1 + Refresh token R1
   |
   | A1 expires
   v
Send R1 to Authorization Server
   |
   v
Access token A2 + Refresh token R2
   |
   | A2 expires
   v
Send R2
   |
   v
Access token A3 + Refresh token R3
~~~

If R1 is stolen before it is used, an attacker can submit R1 and receive new tokens. If the system continues accepting R1 repeatedly, the attacker can maintain access for a prolonged period without the legitimate user easily noticing.

**Refresh token rotation** partially mitigates this risk by making each refresh token single-use: once R1 is used successfully, the Authorization Server invalidates R1 and issues R2. If R1 reappears after already having been used, the server detects potential token replay and can revoke the entire associated refresh token chain.

Core principle:

> **Each refresh token in a rotation chain may only be used once. The reappearance of an already consumed token is a replay signal that must be handled according to revocation and incident response policies.**

This lesson falls within the general security scope of JSON Web Tokens (JWT) and OAuth 2.0, applying to clients, Authorization Servers, and session management systems. Refresh tokens do not have to use the JWT format; they can be random opaque strings. What matters are lifecycle controls, client binding, and reuse state tracking.

## 2. Distinguishing Access Tokens and Refresh Tokens

| Attribute | Access token | Refresh token |
| --- | --- | --- |
| Purpose | Access resource server / API. | Request new access tokens from the Authorization Server. |
| Destination | Target resource server. | Authorization Server / token endpoint. |
| Lifetime | Typically short. | Typically longer, but must be bounded and revocable. |
| Permissions | Scopes/audience/claims for API access. | Tied to an authorization grant, client, and granted scope; not used directly to call business APIs. |
| Frequency | May be sent across many API requests until expiration. | Sent only when renewing tokens or per session management workflows. |
| Exposure risk | Attacker can call APIs within token scope until expiration/revocation. | Attacker can continuously obtain new access tokens as long as the token remains accepted. |

Never send a refresh token to a resource server as a bearer access token. A resource server should never accept a refresh token in place of an access token.

### 2.1. Refresh Tokens Can Be Opaque or JWT

OAuth 2.0 does not require refresh tokens to be JWTs. Many systems use a high-entropy opaque string and look up state on the server:

~~~text
rt_4vR2...random-secret...
~~~

Other systems may represent refresh tokens as signed JWTs. However, rotation and reuse detection still require server-side state to track whether a token has been used, revoked, or belongs to a particular family.

A JWT refresh token with a valid signature does not on its own tell you whether it has already been used. If one-time use is required, the server must maintain corresponding state, such as token ID, family ID, and consumed/revoked status.

## 3. What Is Refresh Token Rotation?

Rotation is the process of replacing the current refresh token with a new refresh token after each successful use.

Before refresh:

~~~text
Token family F-100
    R1: ACTIVE
~~~

After refreshing R1 successfully:

~~~text
Token family F-100
    R1: CONSUMED
    R2: ACTIVE
~~~

After the next refresh:

~~~text
Token family F-100
    R1: CONSUMED
    R2: CONSUMED
    R3: ACTIVE
~~~

The term **token family** is a common implementation pattern for grouping successive refresh tokens generated from the same authorization grant or session. It is a server-side state organization approach, not a mandatory JWT claim or a protocol term every implementation must name identically.

### 3.1. Successor Token Replaces Predecessor

When R1 is accepted:

1. Verify the client and refresh token.
2. Verify the token is still active, unexpired, and unrevoked.
3. Verify the token belongs to the right client/grant and satisfies other bindings.
4. Mark R1 as consumed.
5. Create a new R2 within the same family.
6. Issue a new access token according to currently valid permissions.
7. Return R2 to the client.

The client must replace R1 with R2 immediately upon receiving a successful response. Do not keep storing or using R1.

### 3.2. Why Retain the Link Between Old and New Tokens?

If the server simply deletes R1 and creates R2, when R1 reappears the server might only know that the token is no longer valid. It would not necessarily know whether R1 was previously a valid token that was already consumed.

To detect replay, the server must retain a minimal audit trail:

- R1 was issued.
- R1 belongs to family F-100.
- When R1 was consumed.
- R2 is the successor token in that family.
- Which token is currently active.
- Whether the family/grant has been revoked.

This enables a resubmitted R1 to be distinguished from a random or never-issued token.

## 4. Token Family and State Model

An illustrative data model:

~~~text
RefreshToken
------------
token_id
token_hash
family_id
parent_token_id
subject_id
client_id
grant_id
scope
resource
issued_at
expires_at
consumed_at
revoked_at
status
sender_binding
~~~

Field meanings:

| Field | Purpose |
| --- | --- |
| token_id | Server-side token record identifier. |
| token_hash | Hash/HMAC of the refresh token for lookup without storing the plaintext secret. |
| family_id | Groups rotated tokens within the same session/grant. |
| parent_token_id | Previous token in the chain, if stored as a linked chain. |
| subject_id | User or principal represented by the grant. |
| client_id | Client bound to the refresh token per the authorization grant. |
| grant_id | Identifier of the originating grant or consent. |
| scope/resource | Permitted privilege scope and resource servers. |
| issued_at/expires_at | Issuance and expiration timestamps. |
| consumed_at | Timestamp when the token was successfully used. |
| revoked_at | Timestamp when the token or family was revoked. |
| status | Current state such as ACTIVE, CONSUMED, REVOKED, or EXPIRED. |
| sender_binding | Binding metadata tying the token to a client/key/certificate if applicable. |

IP address, user agent, or device metadata may also be stored for investigation, but must not be treated as strong proof of identity. These values can change or be spoofed.

### 4.1. Core States

| State | Meaning | Eligible for refresh? |
| --- | --- | --- |
| ACTIVE | Token issued, not yet used or revoked. | Yes, if all other checks pass. |
| CONSUMED | Already used for a successful rotation. | No. Resubmission is a replay signal. |
| REVOKED | Revoked directly or via family/grant. | No. |
| EXPIRED | Past its expiration boundary. | No. |

Never transition a CONSUMED token back to ACTIVE. Rotation relies on its single-use property.

### 4.2. A Family Should Have Only One Active Successor Branch

In a sequential rotation model, a healthy family has at most one active refresh token at a time:

~~~text
R1 -> R2 -> R3 -> R4
                    |
                    +-- ACTIVE
~~~

If the same token spawns two independent successors:

~~~text
       +-> R2-A
R1 ----|
       +-> R2-B
~~~

then the system has created two privilege branches originating from a single refresh token. This condition must be prevented using atomic operations and appropriate unique constraints.

## 5. Normal Rotation Flow

A successful refresh can proceed as follows:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant DB as Token Store
    C->>AS: POST /token with refresh token R1
    AS->>AS: Verify client and token bindings
    AS->>DB: Read R1 and family F
    DB-->>AS: R1 ACTIVE, grant valid
    AS->>DB: Atomically consume R1 and create R2
    DB-->>AS: Commit succeeded
    AS->>AS: Create new access token
    AS-->>C: access token A2 + refresh token R2
    C->>C: Store R2, discard R1
~~~

Exact sequencing may vary, but the server must ensure no two requests can both consume R1 successfully.

### 5.1. Checks Before Rotating

The Authorization Server should verify:

- Does the refresh token exist and belong to the current issuer/store?
- Is the token currently ACTIVE?
- Is the token expired or revoked?
- Does the token belong to the right client?
- Has a confidential client authenticated properly?
- If sender-constrained, does the request prove possession of the right key/certificate?
- Are the authorization grant and subject still valid?
- Are the requested scopes/resources within grant bounds?
- Has the family or session been revoked?

Do not merely check whether the token string matches. Validate the entire grant and client context.

### 5.2. Issuing the New Access Token

The new access token must reflect currently authorized permissions at the time of refresh per Authorization Server policy. Do not blindly copy old claims if roles, memberships, consents, or scopes have changed.

If the client requests new scopes, the Authorization Server may only issue within the original grant and OAuth rules. A refresh token is not a way to broaden consent.

### 5.3. Client Replaces Old Token With New Token

Upon receiving a successful response, the client should:

1. Securely store the new refresh token.
2. Replace the old refresh token in storage.
3. Stop sending the old refresh token.
4. Synchronize state across client components that may refresh the same session.
5. Use the new access token strictly within its audience and lifetime.

If a client stores R1 across multiple tabs, processes, or devices concurrently, they may inadvertently submit the same token. This is a common source of false-positive reuse signals.

## 6. Reuse Detection: Identifying Reused Refresh Tokens

**Refresh token reuse** occurs when a refresh token already consumed during rotation is presented again at the token endpoint.

Example:

~~~text
1. Legitimate client sends R1.
2. Authorization Server consumes R1 and issues R2.
3. R1 transitions to CONSUMED.
4. Attacker holding a copy of R1 replays R1.
5. Server sees R1 is already CONSUMED.
6. Server treats this as a replay signal and revokes the token family per policy.
~~~

If the server only rejects R1 while leaving R2 active, the attacker might have already exchanged R1 for R2 earlier or might possess a successor token. Revoking the family invalidates the related successor chain.

### 6.1. Why Must the Family Be Revoked?

The server cannot always tell with certainty who sent the second request:

- The legitimate user resent the token due to a sync bug.
- An attacker replayed a stolen token.
- A legitimate request was retried after a timeout.
- Two tabs/processes refreshed concurrently.

What the server does know is that a one-time token was presented again. Under a rotation policy, this is evidence that the refresh token may have been duplicated. The safe response is to revoke active tokens in the family or associated grant and require re-authentication.

### 6.2. The Server Cannot Always Identify Which Party Is the Attacker

Suppose an attacker uses R1 before the legitimate user does:

~~~text
R1 (stolen)
   |
   +-- Attacker uses first -> server issues R2 to attacker
   |
   +-- User reuses R1 -> server detects reuse
                             |
                             v
                        revoke family
~~~

If the legitimate user uses R1 before the attacker, the detection outcome is similar when the attacker later sends R1. The server only observes two uses of a one-time token; it cannot conclude which request was legitimate and which was the attacker solely from bearer possession.

Thus, reuse detection typically prioritizes protecting the grant by revoking the chain and forcing the user to log in again. This is a trade-off that may disrupt a legitimate session, but stops the compromised refresh chain from continuing.

### 6.3. Response When Reuse Is Detected

A response workflow can include:

1. Flag the token as reused and record the event.
2. Revoke active refresh tokens in the family.
3. Mark the family/grant as compromised or revoked.
4. Block all subsequent refreshes from the family.
5. Apply policy to access tokens previously issued under the grant.
6. Notify the session/account subsystem if needed.
7. Write an audit record and emit signals to fraud-detection systems.
8. Require user re-authentication, potentially with elevated verification.

Never write raw refresh tokens to logs or alerts. Use token ID, family ID, grant ID, or a protected fingerprint instead.

## 7. Race Conditions: Two Concurrent Refresh Requests

While rotation detects reuse, it also introduces legitimate contention scenarios.

Example with two tabs both holding R1:

~~~text
Tab A                  Authorization Server                Tab B
  |                           |                                |
  |------ refresh R1 -------->|                                |
  |                           |<--------- refresh R1 ----------|
  |                           |                                |
  |                           | Two competing requests         |
  |                           |                                |
  |<------ R2 ----------------|                                |
  |                           |------ reuse / reject ---------->|
~~~

One request consumes R1 successfully; the other sees R1 as already CONSUMED and may be treated as reuse. Under a family-revocation policy, the newly issued R2 might also be invalidated immediately.

### 7.1. Atomic Consumption

The server must transition R1 from ACTIVE to CONSUMED atomically. Conceptual example:

~~~sql
UPDATE refresh_tokens
SET status = 'CONSUMED',
    consumed_at = CURRENT_TIMESTAMP
WHERE token_id = :token_id
  AND status = 'ACTIVE'
  AND revoked_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP;
~~~

Only the request that updates exactly one row earns the right to issue the successor token. If zero rows are updated, the server must inspect current state to distinguish nonexistent, expired, revoked, or already consumed tokens.

Consuming R1 and creating R2 must be protected by a transaction or equivalent mechanism. If consumption succeeds but creating R2 fails, the system needs clear recovery rules; never leave a token consumed with no defined handling path.

### 7.2. Single-Successor Constraint

Apply a unique constraint or transactional guard to ensure each parent token has at most one valid successor in the family:

~~~text
UNIQUE(parent_token_id)
~~~

This illustrates a data invariant; real schemas may vary. The goal is ensuring no two successor branches are ever created for the same parent token.

### 7.3. Clients Need Single-Flight Refresh

Clients should ensure at most one refresh operation is in flight for a given current token/session:

- Tabs or processes share a coordination mechanism.
- Once one refresh starts, other callers await its outcome.
- Once refresh succeeds, all components adopt the new token.
- Never dispatch multiple requests simultaneously carrying the same refresh token.

This reduces false reuse caused by concurrency, though it never replaces atomic enforcement on the Authorization Server. Clients can crash or be bypassed by attackers.

## 8. Lost Response After Server Rotation

A difficult edge case:

1. Client sends R1.
2. Server consumes R1 and commits R2.
3. Server sends the response containing R2.
4. The connection drops before the client receives the response.
5. Client still only has R1 stored and retries.
6. Server sees R1 is already CONSUMED and flags reuse.

This is a synchronization failure between server and client, yet from the server's perspective it resembles an attacker replay.

### 8.1. Do Not Automatically Retry Indefinitely

If the client retries R1 repeatedly, it can continuously trigger reuse detection. The client needs to distinguish:

- Request was not sent or definitely never reached the server.
- Request reached the server with an unknown outcome.
- Response was fully received and the new token was persisted.

When unsure whether the server committed, retrying with the same refresh token risks revoking the family. Never retry automatically without bounds.

### 8.2. Designing Idempotent Recovery When Needed

A system can design controlled recovery, for example:

- The client sends an idempotency key for the refresh operation.
- The server retains the committed refresh outcome for a short duration.
- Retries must prove the same client/session and request context.
- The response is stored or encrypted so only the rightful party can retrieve it.
- For public clients, consider sender-constrained proofs to reduce the risk of an attacker replaying both token and key.

This is a system-designed extension, not behavior automatically guaranteed by OAuth 2.0. An idempotency key alone is not proof of identity: if an attacker steals both the refresh token and the key, they could still attempt replay. Enforce short retention windows, client bindings, and risk evaluation.

### 8.3. Grace Periods Involve Security Trade-Offs

Some implementations allow old tokens to be accepted during a short grace period to reduce failures from retries or concurrent requests. This weakens the single-use guarantee unless additional bindings are enforced.

If applied:

- Keep the window short and measured.
- Restrict it to a verified client/session context.
- Prefer combining with sender-constrained tokens.
- Never mint multiple independent successors for the same token.
- Never allow arbitrary repeated use of the old token throughout the grace window.
- Enforce auditing, retry limits, and race/replay testing.

Do not use long grace periods to mask client synchronization bugs. A better solution is usually single-flight coordination paired with explicit recovery design.

## 9. Binding Refresh Tokens to Clients

Refresh tokens must be bound to the client to which they were issued. When a token is presented at the token endpoint, the Authorization Server must verify the client according to client type and grant.

### 9.1. Confidential Clients

A confidential client can safeguard authentication secrets, such as a service running in a controlled server environment. On refresh, the client must authenticate via its registered method, and the server must verify that the refresh token was issued to that client.

Never accept Client A's refresh token just because Client B knows the token string.

### 9.2. Public Clients

Public clients, such as applications running on user devices or environments incapable of keeping a client secret confidential, cannot rely on an embedded secret as trustworthy proof of identity.

Per OAuth 2.0 Security Best Current Practice (RFC 9700), for public clients the Authorization Server must use one of the following mechanisms to detect or prevent refresh token replay:

- **Refresh token rotation:** issue a new refresh token on each use and detect reuse of old tokens.
- **Sender-constrained refresh tokens:** bind the token to a client key or certificate so a stolen token string alone cannot be used.

Both mechanisms can be combined for defense in depth when supported by the architecture and profile.

### 9.3. Sender-Constrained Refresh Tokens

A sender-constrained token requires the client to prove possession of the bound key/certificate. Example mechanisms:

- OAuth 2.0 Mutual-TLS Certificate-Bound Access Tokens (RFC 8705).
- Demonstrating Proof of Possession (DPoP, RFC 9449), in applicable profiles and flows.

Sender constraints reduce the risk of an attacker simply copying the token string to use it. They do not protect if the attacker also compromises the private key or controls the client itself.

### 9.4. Never Treat `client_id` as a Secret

`client_id` is typically a public application identifier. For public clients, knowing `client_id` does not prove a request came from the legitimate application. Rotation or sender constraints per security requirements—alongside appropriate client validation—remain necessary.

## 10. Restricting Scope, Resource, and Grant During Refresh

A refresh token is not a fresh grant allowing a client to request arbitrary new permissions. It merely continues an existing authorization grant within applicable policy and consent limits.

### 10.1. Scope Cannot Expand Arbitrarily

Under OAuth 2.0, when a client specifies `scope` in a refresh request, the requested scope must not exceed what was originally granted. The Authorization Server can issue the same scope or a narrower scope per policy.

Example:

~~~text
Original grant:
    invoice.read
    invoice.approve

Refresh request:
    invoice.read

Allowed result:
    invoice.read
~~~

A request asking for `invoice.delete` must be rejected unless that permission was part of the grant or obtained via a new authorization flow.

### 10.2. Resource/Audience Must Also Be Bounded

If the system uses resource indicators or multiple resource servers, refresh tokens must be bound to the appropriate resources/authorization grant. Never let a client use a refresh token from API A to obtain broad access tokens for API B unless permitted by the grant.

### 10.3. Client Binding and Grant Binding

Refresh token records should bind to:

- The client issued the token.
- The represented subject/user or principal.
- The authorization grant/consent.
- Granted scopes and resources.
- Tenant or context if specified in the contract.
- Sender constraints if applicable.

Verify all of these bindings on every refresh, not merely the token hash lookup.

## 11. Expiration, Idle Timeout, and Absolute Lifetime

Rotation does not mean a session may extend indefinitely. If every refresh sets a brand-new `expires_at` with no overall cap, an attacker or abandoned client could keep a family alive forever.

Distinguish clearly:

- **Token expiration:** when a specific refresh token expires.
- **Idle timeout:** when the family/session expires after a defined period of inactivity.
- **Absolute lifetime:** the maximum total lifetime of the grant/family since creation.
- **Session lifetime:** session duration per authentication and business policies.

Example:

~~~text
Family created: 2026-11-01 09:00
Absolute expiry: 2026-11-08 09:00
Idle timeout: 12 hours
Current refresh token expiry: min(now + token TTL, idle deadline, absolute expiry)
~~~

This is a policy example, not a mandatory OAuth duration.

### 11.1. Never Reset Absolute Expiry on Rotation

When issuing R2 from R1, the server can update the new token's expiration based on the idle timeout, but must preserve the family/grant's original absolute expiry. Rotation must never inadvertently create an immortal session.

### 11.2. Re-Authentication for Sensitive Actions

A valid refresh token does not imply the user authenticated recently or at a sufficient assurance level for every operation. Sensitive operations may require:

- Re-authentication.
- MFA or step-up authentication.
- Assurance-level checks.
- Device or risk-context evaluation.

A refresh token merely maintains a grant per policy; it does not substitute for fresh authentication requirements.

## 12. Refresh Token Storage and Minimizing Exposure Impact

Refresh tokens are high-value credentials, making storage and transport security critical to the lifecycle.

### 12.1. Generate Sufficiently Random Tokens

For opaque refresh tokens, use a CSPRNG with high entropy. Tokens must not be predictable from user IDs, timestamps, counters, or inferable inputs.

Example representation:

~~~text
rt_<high-entropy-random-value>
~~~

A prefix can aid format classification, but provides no security. The random secret itself is what requires protection.

### 12.2. Avoid Storing Raw Refresh Tokens Server-Side When Unnecessary

For opaque tokens, the server can store a hash or HMAC digest for lookup:

~~~text
raw refresh token
       |
       v
HMAC-SHA-256(server-side lookup key, token)
       |
       v
stored token_hash
~~~

Upon receiving a token, the server recomputes the digest and looks up the matching record. If the database is read without authorization, the attacker does not immediately obtain usable raw refresh tokens.

The lookup key/HMAC secret must be properly managed and rotated. Never use weak hashes or predictable values, and never log raw tokens in logs, traces, or exceptions.

### 12.3. Client-Side Storage

Clients should select storage suited to their platform and threat model:

- Never store refresh tokens in URLs or locations prone to history/log capture.
- Restrict JavaScript access to tokens in browser environments.
- Use OS/device local data protection mechanisms where available.
- Protect backups, cloud sync, and diagnostic exports.
- Do not share tokens across applications or devices outside grant scope.
- Delete tokens upon logout, revocation, or detected compromise.

No single storage type suits all clients. Evaluate XSS, malware, rooted/jailbroken devices, backups, and device control boundaries.

### 12.4. TLS and Transport Scope

Refresh tokens should only be transmitted to the Authorization Server over TLS. Never include tokens in query strings, URLs, analytics, referrers, or logs. Only endpoints and token clients with a legitimate need should receive them.

## 13. Revoking Refresh Tokens, Families, and Grants

Systems should distinguish revocation scopes:

| Scope | Meaning | Example |
| --- | --- | --- |
| Token | Revoke one specific refresh token. | R3 leaked with no evidence the entire family is compromised. |
| Family/session | Revoke the entire token chain of a session or device. | Reuse of R1 detected in family F-100. |
| Grant/consent | Revoke authorization granted to a client or a consent instance. | User revokes application consent. |
| User/account | Invalidate sessions or grants per account policy. | Account locked due to compromise. |
| Client | Revoke tokens/grants tied to a compromised client. | Partner application compromised. |

When reuse is detected in a family, the typical response is revoking active tokens in that family. It is not always necessary to log out all of a user's devices without reason; each device/session should have its own family to contain blast radius.

### 13.1. Logout

Logout should revoke the corresponding refresh token or family at the Authorization Server. Deleting the token on the client is necessary but insufficient, as stolen copies may still exist elsewhere.

### 13.2. Revocation Endpoint

RFC 7009 defines OAuth 2.0 Token Revocation. Clients can submit tokens to the revocation endpoint to request revocation. The Authorization Server can support revoking refresh tokens and access tokens per policy.

RFC 7009 states that when the submitted token is a refresh token, the Authorization Server **SHOULD** also invalidate access tokens issued based on the same authorization grant. This is an Authorization Server recommendation; how resource servers learn of revocation and stop accepting access tokens depends on the implementation architecture.

Systems must define whether revoking a refresh token affects:

- That specific token.
- Successor refresh tokens in the same family.
- Access tokens issued under the same grant.
- Associated sessions/consents.

Never assume every resource server will instantly know that a JWT access token has been revoked.

### 13.3. Revoking Refresh Tokens Does Not Always Invalidate JWT Access Tokens Immediately

JWT access tokens can be verified offline by resource servers via signature, issuer, audience, and expiration. Without online state checks, already issued access tokens can continue to be accepted until expiration.

To revoke access tokens faster, a system can:

- Use short access token lifetimes.
- Use introspection or centralized token state where appropriate.
- Use denylists, token versions, or session versions when needed.
- Broadcast revocation signals to resource servers.
- Restrict access token privileges and audiences.

This is a trade-off between revocation speed, latency, and availability.

## 14. Distinguishing Reuse Detection From Normal Refresh Errors

Not every failed refresh request is a reuse attack.

| Case | Signal | Typical Behavior |
| --- | --- | --- |
| Token does not exist | No matching digest/record found. | Reject; cannot necessarily conclude reuse. |
| Token expired | `expires_at` has passed. | Reject and require re-login. |
| Token revoked | `revoked_at`/status indicates revocation. | Reject; audit with reason. |
| Token consumed | `consumed_at` or successor exists. | Reuse signal; evaluate and revoke family per policy. |
| Wrong client binding | Token belongs to a different client. | Reject; log binding failure. |
| Wrong sender proof | Invalid DPoP/mTLS proof. | Reject; could indicate token theft or client bug. |
| Grant revoked | Consent/session no longer valid. | Reject and stop issuing new tokens. |
| Concurrent requests | Two requests submit the same active token. | One wins atomic consumption; the other may be flagged as reuse. |
| Retry after lost response | Client unsure if rotation committed. | May trigger reuse detection without a recovery protocol. |

The server should track internal reason codes to distinguish events, while public responses should avoid leaking excessive details that help attackers probe token state.

## 15. Reuse Detection Is Not the Only Defense

Rotation detects replay; it does not guarantee a refresh token cannot be stolen or used first.

### 15.1. Token Theft Before Next Use

If an attacker steals R3 while R3 is still ACTIVE and uses it before the legitimate subject does, the server may accept that first request. The attacker receives R4. Only when R3 is presented again will reuse detection catch the replay.

Therefore, combine:

- Sender constraints where supported by clients/profiles.
- Client-side storage hardening.
- TLS and minimizing token leakage paths.
- Rotation and reuse detection.
- Absolute and idle lifetime limits.
- Behavioral anomaly monitoring.
- Family/grant revocation upon compromise signals.

### 15.2. Sender Constraints Complement Rotation

If a refresh token is bound to a client's private key, an attacker who steals only the token string cannot use it. Rotation remains valuable for detecting and bounding replay if credentials or the device are more deeply compromised.

### 15.3. Never Rely Solely on IP or User-Agent

IP addresses change due to mobile networks, VPNs, NAT, or proxies. User-Agent strings are easily spoofed. They are useful as risk and investigative signals, not substitutes for token binding, client authentication, or proof-of-possession.

## 16. Pseudocode: Secure Refresh and Rotation

The example below illustrates a server-side flow. Storage and transaction operations are conceptual; implementations must use atomic primitives of the underlying datastore.

~~~text
function rotateRefreshToken(request):
    client = authenticateClientIfRequired(request)
    if client.failed:
        return INVALID_CLIENT

    presentedToken = request.refresh_token
    tokenDigest = secureLookupDigest(presentedToken)

    begin transaction

    record = findRefreshTokenForUpdate(tokenDigest)
    if record is null:
        rollback
        return INVALID_GRANT

    if record.client_id != client.id:
        rollback
        auditClientBindingFailure(record.family_id)
        return INVALID_GRANT

    family = loadFamilyForUpdate(record.family_id)
    if family.status != ACTIVE:
        rollback
        return INVALID_GRANT

    if record.status == CONSUMED:
        revokeActiveTokensInFamily(family.id)
        markFamilyCompromised(family.id)
        commit
        auditRefreshReuse(family.id, record.token_id)
        return INVALID_GRANT

    if record.status != ACTIVE or record.expired:
        rollback
        return INVALID_GRANT

    if not senderProofValid(request, record.sender_binding):
        rollback
        return INVALID_GRANT

    grant = loadCurrentGrant(record.grant_id)
    if not grant.active:
        revokeFamily(family.id)
        commit
        return INVALID_GRANT

    effectiveScope = calculateAllowedRefreshScope(
        originalGrant = grant.scope,
        requestedScope = request.scope,
        tokenConstraints = record.scope
    )
    if effectiveScope.invalid:
        rollback
        return INVALID_SCOPE

    markConsumed(record)
    successor = createNextRefreshToken(
        family = family,
        parent = record,
        client = client,
        subject = grant.subject,
        scope = effectiveScope,
        expiresAt = min(
            now + refreshTokenTTL,
            family.idleDeadline,
            family.absoluteExpiresAt
        ),
        senderBinding = record.sender_binding
    )
    save(successor)

    commit transaction

    accessToken = issueAccessToken(
        subject = grant.subject,
        client = client,
        scope = effectiveScope,
        resources = grant.resources
    )

    return SUCCESS(accessToken, successor.rawValue)
~~~

This pseudocode illustrates one pattern. Some systems generate the access token before committing or persist responses for idempotency; what matters is ensuring two requests cannot both consume one refresh token and never returning a successor before rotation state is safely committed.

Production implementations must explicitly handle:

- Nonexistent tokens.
- Expired/revoked tokens.
- Client authentication failures.
- Sender proof failures.
- Revoked grants or users.
- Transaction failures.
- Reuse detection.
- Lost responses after commit.
- Concurrent requests.

## 17. Pseudocode: Handling Reuse and Revoking a Family

~~~text
function handleRefreshReuse(consumedToken):
    begin transaction

    family = loadFamilyForUpdate(consumedToken.family_id)
    if family is null:
        rollback
        return

    if family.status == ACTIVE:
        family.status = COMPROMISED
        family.revoked_at = now
        family.revoke_reason = "REFRESH_TOKEN_REUSE"

        revokeAllActiveRefreshTokens(family.id)
        revokeOrMarkRelatedGrant(family.grant_id)
        save(family)

    commit transaction

    publishSecurityEvent(
        type = "refresh_token_reuse_detected",
        familyId = family.id,
        tokenId = consumedToken.token_id,
        subjectId = family.subject_id,
        clientId = family.client_id
    )

    requireReauthenticationForFamily(family.id)
~~~

It is not always necessary to revoke every family belonging to the user. When compromise is detected in one family, response scope should follow the grant/session and incident response policy. Escalate to the entire account when evidence or risk level warrants it.

## 18. Common Mistakes

| Mistake | Risk | Prevention |
| --- | --- | --- |
| Allowing refresh tokens to be reused repeatedly | Stolen tokens can be replayed long-term. | One-time rotation or sender constraints as required. |
| Deleting old tokens without leaving a trace | Cannot distinguish unknown tokens from reused tokens. | Persist consumed state and family lineage. |
| Revoking only the old token on reuse | Successor token may still be held by the attacker. | Revoke active tokens/family per policy. |
| Not binding tokens to the client | Another client can attempt to use a leaked token. | Client binding and sender constraints where appropriate. |
| Allowing two requests to consume the same token | Creates forked successors or false-positive reuse. | Atomic updates, transactions, and single-flight clients. |
| Blindly retrying after a lost response | Client triggers reuse detection on itself. | Implement a recovery protocol; avoid infinite retries. |
| Overly long grace periods | Old tokens can be replayed during the window. | Keep strictly bounded, enforce sender binding, and assess risk. |
| Resetting absolute expiry on every rotation | Family can live indefinitely. | Preserve the grant/family absolute lifetime. |
| Issuing broader scope than the grant | Refresh becomes a privilege escalation path. | Cap scopes/resources by grant and token constraints. |
| Not isolating families per session/device | One compromised session disrupts all devices or causes under-revocation. | Manage families per session/grant and define revocation scope. |
| Assuming refresh revocation invalidates JWT access tokens immediately | Offline APIs keep accepting unexpired access tokens. | Short-lived access tokens or online revocation/versioning checks. |
| Logging raw tokens | Logs become a credential-theft vector. | Log only protected IDs/fingerprints and reason codes. |
| Relying solely on IP/User-Agent | Attackers can spoof them; legitimate users switch networks. | Use as risk signals, never sole proof. |
| No reuse auditing | Unable to investigate replayed token families. | Safely log events, family, subject, client, and timestamps. |

## 19. Rotation and Reuse Detection Test Scenarios

Testing must cover normal flows, replay, concurrency, network faults, and revocation.

### 19.1. Normal Rotation Flow

~~~text
R1 ACTIVE
Client refreshes R1
    -> A2 + R2 issued
    -> R1 = CONSUMED
    -> R2 = ACTIVE

Client refreshes R2
    -> A3 + R3 issued
    -> R2 = CONSUMED
    -> R3 = ACTIVE
~~~

Verify R1 and R2 cannot be used again once consumed.

### 19.2. Replaying an Old Token

~~~text
R1 -> rotation succeeds -> R2 ACTIVE
Attacker replays R1
    -> reuse detected
    -> family revoked/compromised
    -> R2 can no longer refresh
~~~

Verify the server does not merely reject R1, but also invalidates the successor per policy.

### 19.3. Two Concurrent Requests

- Send two refresh requests with R1 nearly simultaneously.
- Only one request successfully consumes R1.
- Two active successors are never created.
- The losing request is handled per reuse/concurrency policy.
- If the family is revoked, the newly issued successor can no longer refresh either.

### 19.4. Lost Response and Retry

- Server commits R2, but the response is lost.
- Client retries R1.
- Verify behavior matches the designed recovery protocol.
- No unintended additional successor is created.
- A bare idempotency key alone never serves as proof permitting replay.

### 19.5. Binding and Scope

- Client A submits Client B's refresh token.
- Sender proof does not match the bound key/certificate.
- Refresh request asks for broader scope than the grant.
- Resource/audience is outside the grant.
- User or grant was revoked prior to refresh.

Invalid requests must be rejected without issuing a successor.

### 19.6. Expiration and Family Lifetime

- Token is expired.
- Idle timeout has elapsed.
- Absolute lifetime has elapsed even after recent rotation.
- Family was logged out/revoked.
- Revoking one family does not affect unrelated families outside policy scope.

### 19.7. Access Tokens After Family Revocation

- A JWT access token remains unexpired after the refresh family is revoked.
- Offline resource server continues verifying signatures.
- Verify whether the system enforces short TTL, introspection, versioning, or deny signals per policy.
- Confirm system documentation accurately reflects real revocation latency.

## 20. Monitoring and Incident Response

Reuse detection must be operated as a security signal, not merely an error branch at the token endpoint.

### 20.1. Events to Record

- Refresh token reuse detected.
- Client binding failure.
- Sender proof failure.
- Refresh token expired/revoked.
- Family revoked/compromised.
- Concurrent refresh conflict.
- Idempotent recovery success/failure.
- JWKS/token signing events if relevant to issuance systems.

### 20.2. Appropriate Audit Fields

~~~json
{
  "event": "refresh_token_reuse_detected",
  "family_id": "family-100",
  "token_id": "token-previous",
  "subject_id": "user-514",
  "client_id": "mobile-client",
  "grant_id": "grant-900",
  "detected_at": "2026-11-16T09:30:00Z",
  "action": "FAMILY_REVOKED",
  "reason": "CONSUMED_TOKEN_PRESENTED_AGAIN"
}
~~~

This is an illustrative event. Never log raw refresh tokens, access tokens, or sender private keys.

### 20.3. Distinguishing Replay From Client Sync Bugs

A reuse event can be caused by an attacker or by the client:

- Multiple open tabs/processes.
- Retries after timeout.
- Failure persisting the new token.
- Storage synchronization bugs.
- An older device still holding a rotated token.

Investigations can use timing, family, client, sender binding, device context, and request correlation. IP/User-Agent are supplementary signals only, insufficient on their own to establish identity.

### 20.4. Post-Event Response

Depending on policy, the system may:

- Revoke the affected family.
- Require re-login.
- Notify the user about the terminated session.
- Revoke the grant if signs indicate broader compromise.
- Step up verification on the next login.
- Retain audit logs for investigation.
- Inspect previously issued access tokens and potentially accessed resources.

Do not automatically lock an entire user account on a single reuse event without assessing scope and policy; doing so can create denial-of-service conditions for legitimate users.

## 21. Refresh Token Rotation Design Checklist

Before implementing, answer:

1. **Client type:** is the client confidential or public? What authentication/binding mechanism applies?
2. **Token format:** is the refresh token opaque or JWT? Where is one-time state persisted?
3. **Token family:** which session, device, grant, or consent does a family represent?
4. **One-time use:** can each token be consumed successfully only once?
5. **Atomicity:** how are token consumption and successor creation protected via transactions/compare-and-swap?
6. **Reuse detection:** how does the server distinguish ACTIVE, CONSUMED, REVOKED, and EXPIRED?
7. **Reuse response:** when an old token is detected, which token, family, or grant is revoked?
8. **Concurrency:** how do clients coordinate single-flight refreshes and how does the server handle competing requests?
9. **Lost response:** how do clients recover when rotation commits but the response is lost?
10. **Grace period:** is one used; what duration and sender bindings limit risk?
11. **Client binding:** is the token bound to the client/grant and sender key/certificate?
12. **Scope/resource:** which permissions can refresh maintain or narrow, and how is grant expansion prevented?
13. **Lifetime:** are token TTL, idle timeout, and absolute lifetime managed separately?
14. **Storage:** do tokens have high entropy; does the server avoid storing raw secrets; is client storage protected?
15. **Revocation:** how do logout, reuse, account disablement, and consent revocation affect families and access tokens?
16. **Access tokens:** how do APIs handle unexpired JWT access tokens after a refresh family is revoked?
17. **Observability:** are auditing, metrics, and alerts configured for reuse and concurrency?
18. **Testing:** are replay, race, lost response, sender binding, expiry, and family isolation tested?

## 22. Key Takeaways

- Refresh tokens can mint new access tokens, so they require stronger protection than short-lived access tokens.
- Rotation replaces the current token with a new one on every successful refresh; the old token becomes CONSUMED.
- The server must retain lineage between old tokens and successors to recognize reused tokens.
- When a CONSUMED token reappears, it signals replay; revoking the family invalidates related successor tokens.
- The server cannot always determine which request came from an attacker; reuse detection may force a legitimate session to re-login.
- Consumption must be atomic; clients need single-flight coordination to reduce races across tabs/processes.
- A lost response after commit can cause retries of an old token to look like reuse; recovery/idempotency must be designed with strict bindings rather than wide arbitrary grace windows.
- For public clients, RFC 9700 requires replay detection via rotation or sender-constrained refresh tokens.
- Rotation does not replace client binding, scope/resource limits, expiration, absolute lifetime, storage hardening, or revocation.
- Revoking a refresh family does not necessarily invalidate already issued JWT access tokens immediately; design appropriate access token lifetimes or revocation signals.

**Technical references:** RFC 6749 (The OAuth 2.0 Authorization Framework, refresh token grant); RFC 7009 (OAuth 2.0 Token Revocation); RFC 9700 (Best Current Practice for OAuth 2.0 Security, refresh token protection and replay detection); RFC 8705 (OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens); RFC 9449 (OAuth 2.0 Demonstrating Proof of Possession); RFC 7519 (JSON Web Token). These standards define OAuth behavior and token protection mechanisms; family models, transactions, concurrency recovery, and auditing must be implemented according to the Authorization Server's specific contract.
