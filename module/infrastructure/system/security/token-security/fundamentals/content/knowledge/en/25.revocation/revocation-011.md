# Idempotent Revoke Requests

An OAuth client sends a request to revoke **refresh token RT-17** at the Authorization Server. The server marks the token revoked, yet the connection drops before the client receives the HTTP response. Uncertain whether the request succeeded, the client resends the same token. What should the Authorization Server do?

**For valid revocation requests from the right client, re-sending must be safe:** an already-revoked token **remains revoked**, no new grant is spawned, the token is never reactivated, and the server typically returns **HTTP 200 OK** just as it does for any invalid token. That is the essence of **idempotent revoke requests** in **OAuth 2.0 Token Revocation (RFC 7009)**.

This does not mean "anyone sending any token string must get HTTP 200" or "HTTP 200 guarantees every Resource Server immediately rejects the token." The Authorization Server must still **authenticate or identify the client properly, verify revocation authority, obey supported token types**, and implement sound state and propagation mechanics.

This lesson belongs to the **Revocation** chapter of module **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**. It situates revocation idempotency inside the OAuth 2.0/OIDC trust model, distinguishing JWTs, opaque tokens, access tokens, refresh tokens, Authorization Servers/Resource Servers, scopes/audiences/claims, storage, theft/replay defense, and incident handling.

After this lesson, you will be able to design revocation endpoints supporting safe retries, distinguish duplicate revocations from unauthorized revocations, enforce atomic state across multiple instances, avoid duplicate side effects, integrate with introspection/caching, plan JWT revocation, and build a test matrix covering network faults, concurrent requests, and revocation propagation.

## 1. What Does Idempotent Mean in Token Revocation?

**Idempotence** describes an operation that, when executed multiple times with the same inputs in the same context, leaves a **target state equivalent** to executing it once.

For a token **T** in a stateful system:

~~~text
Before:      T.status = ACTIVE
revoke(T):   T.status = REVOKED
revoke(T):   T.status = REVOKED     (unchanged)
revoke(T):   T.status = REVOKED     (unchanged)
~~~

A simple model:

\[
R(R(S,T),T)=R(S,T)
\]

where **S** is token-management state, **T** is the revoked token, and **R** is the revocation transition. This equation expresses **the final revocation effect**, not guaranteeing every HTTP call by the same client at any time yields identical status if **client permissions, credentials, or AS health** changed.

| Situation | Token State After Request | Typical HTTP Result for Valid Request |
|---|---|---|
| T is ACTIVE, client has permission to revoke | Transitions to REVOKED | **200 OK** |
| T is already REVOKED, client calls again | Remains REVOKED | **200 OK** |
| T is EXPIRED or no longer valid | Remains invalid | **200 OK** for invalid tokens per RFC 7009 |
| T is unrecognized by the AS | No token changes state | **200 OK** on valid request carrying invalid token |
| Caller fails AS-required authentication | No mutation permitted | **Authentication error**; idempotence never skips auth |
| Token belongs to another client without revoke rights | Cannot revoke someone else's token | **Rejected per authorization check** |
| AS does not support revoking that token type | Must not claim success | **`unsupported_token_type`** error per RFC 7009 |

**Idempotence does not mean the API returns 200 unconditionally.** It prevents valid revocation retries from turning into business errors merely because the client didn't know the token was already handled.

## 2. RFC 7009: A Standard Endpoint for Token Revocation

**RFC 7009** defines **OAuth 2.0 Token Revocation**. The client sends the token to revoke to the Authorization Server's **revocation endpoint** via **HTTP POST** with an **`application/x-www-form-urlencoded`** body. The endpoint must be protected by **TLS** and appropriate client authentication/authorization.

Illustrative confidential-client request:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.org
Authorization: Basic <client-authentication>
Content-Type: application/x-www-form-urlencoded

token=<refresh-token-RT17>&token_type_hint=refresh_token
~~~

Strings in angle brackets are **placeholders**, not real tokens or credentials. Real requests **form-URL-encode** parameters. Never send raw tokens in query strings, browser URLs, or logs.

| Component | Role |
|---|---|
| **`token`** | The access or refresh token value the client requests to revoke; **required parameter** |
| **`token_type_hint`** | Hint **`access_token`** or **`refresh_token`** helping AS search faster; **not proof of token type** |
| **Client authentication** | Confidential clients authenticate via registered methods, e.g., `client_secret_basic`, `private_key_jwt`, or mTLS |
| **Client binding/ownership** | AS ensures the client has authority to revoke the target token |
| **Revocation policy** | AS decides whether related tokens/grants also revoke and how state propagates to RSs |

Under RFC 7009, the AS **must support revoking refresh tokens** and **should support revoking access tokens**. In implementation, verify exact endpoint capabilities and AS policies; never assume every deployment can immediately kill all issued JWT access tokens.

### Distinguishing Three Endpoints

| Endpoint | What Client/RS Sends | Purpose |
|---|---|---|
| **Token endpoint** | Authorization code, refresh token, client credentials, or supported grant | **Issues new access tokens** on valid grants |
| **Revocation endpoint** | Token to revoke, matching client authentication | **Ends token validity** per policy |
| **Introspection endpoint** | Token to inspect, authorized introspection caller | **Queries status and metadata**, e.g., `active=true/false` |

**Revoke is not refresh**: revoked tokens cannot obtain new tokens. **Revoke is not introspection**: a 200 response from revocation carries no scope/audience evaluation for an RS.

## 3. Why Does RFC 7009 Return 200 for Already-Invalid Tokens?

In RFC 7009, **HTTP 200 OK** is the success response both when a token was revoked **and when the client submitted an invalid token**. Responses normally carry no meaningful body; clients must never treat body contents as an identity/status oracle.

Example:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Pragma: no-cache
Content-Length: 0
~~~

Why not return an **"already revoked"** error?

1. **Goal achieved:** the client wants the token unusable; if it is already invalid, no further state change is needed.
2. **Enables retries after timeouts:** the client need not discover whether the first call succeeded before deciding whether to resend.
3. **Mitigates token-status oracles:** avoids exposing whether a token string ever existed or was just revoked, especially if unauthorized observers watch responses.
4. **Simplifies clients:** clients avoid branching between "revoked now" and "already revoked" to confirm their objective.

### What HTTP 200 Does Not Prove

**HTTP 200 is not a receipt proving the token ever existed**, not a guarantee "all related access tokens were revoked," not a replacement for real-time RS state checks, and not proof an account logged out of all devices.

The AS should avoid responses like:

~~~json
{
  "token_exists": true,
  "revoked_now": false,
  "owner_user_id": "user-42"
}
~~~

Those fields **are not part of standard success responses** and risk leaking token/account metadata. For valid revocation requests, **there is no need to disclose whether the token existed**.

## 4. Idempotence Must Never Become a Flaw Allowing Revocation of Others' Tokens

Before mutating token state, the AS must verify **the calling client has authority to revoke this token**. Confidential clients authenticate via registered methods. Public clients cannot guard long-lived shared secrets like confidential backends; the AS needs **client identification, binding, and protective rules** suited to the client type/profile.

~~~mermaid
flowchart TD
    A["POST /revoke"] --> B{"Request/TLS/format valid?"}
    B -->|No| X["Reject"]
    B -->|Yes| C["Authenticate/identify client per policy"]
    C --> D{"Client valid and permitted to revoke?"}
    D -->|No| X
    D -->|Yes| E["Look up token by digest/type hint securely"]
    E --> F{"Token known and owned by this client?"}
    F -->|No matching token| G["Return 200: invalid/no-op"]
    F -->|Belongs to another client| X
    F -->|Right client| H{"Token still active?"}
    H -->|No| G
    H -->|Yes| I["Atomic ACTIVE -> REVOKED"]
    I --> J["Write audit/outbox once"]
    J --> K["Commit"]
    K --> G
~~~

This is an **illustrative flow**. For unknown token strings, the AS can return **200 without disclosing existence** per RFC 7009; for a token identified as belonging to another client, never delete that token. Normalize **error responses** per security contract and authn/authz rules to avoid creating verbose oracles.

### Two Opposite Mistakes

**Mistake A — too permissive:** any caller knowing a token string can call revoke and kill someone else's token. That enables **denial of service and unauthorized revocation**.

**Mistake B — too verbose:** non-existent tokens return 404, already-revoked return 409, active return 200, plus owner metadata. That creates an **oracle** for probers and complicates client retries.

The fix is placing **authentication/ownership before state mutation**, then applying idempotence within **valid revocation requests**.

## 5. `token_type_hint` Is a Hint, Not Authority Over Revocation

RFC 7009 lets clients supply **`token_type_hint`** with two common values:

~~~text
token_type_hint=access_token
token_type_hint=refresh_token
~~~

The AS can use the hint to search the matching access/refresh store first. However:

- **Never trust the hint to skip verifying the real token type.** A refresh token does not turn into an access token because the caller wrote `access_token`.
- If the token is absent from the hinted store, the AS must search across other token types it supports per RFC 7009.
- Unrecognized hint values should be treated as **an unhelpful lookup hint**, never disclosing the real token type.
- **`unsupported_token_type`** concerns the server **not supporting revocation of that token type**, not permission to trust arbitrary caller-declared hints.
- Never put the hint into cache keys or audits as proof the token belonged to a specific type.

| Request | What Must Be Checked | Principled Outcome |
|---|---|---|
| RT17 + hint `refresh_token` | Find exact RT17 record under client binding | Revoke RT17 if active |
| RT17 + hint `access_token` | Not in access store; check supported token types | Must not skip RT17 just because hint was wrong |
| RT17 + no hint | AS still searches supported tokens properly | Can revoke |
| Non-existent string + any hint | No token to mutate | 200 for valid revocation request |
| Token belongs to another client | Check ownership on actual record | Never revoke another client's token |

**Idempotence must never depend on the client sending an accurate hint.** Safety rests on **the token identified and bound to the right client by the AS**.

## 6. State Machine: Active, Revoked, Expired, and Unknown

A simple model:

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: AS issues token
    ACTIVE --> REVOKED: Valid revocation
    ACTIVE --> EXPIRED: Lifetime ends
    REVOKED --> [*]
    EXPIRED --> [*]
~~~

This is a **conceptual model**. **Unfound** tokens hold no state, and systems may also track **grant revoked, token family compromised, rotated, consumed**, or similar states. The crucial rules:

~~~text
revoke(ACTIVE)  => REVOKED
revoke(REVOKED) => REVOKED
revoke(EXPIRED) => remains invalid
revoke(UNKNOWN) => creates no new state/token
~~~

A **revoked token must never return to ACTIVE** due to retries, replayed requests, out-of-order events, or unrelated rollbacks. To regain access, a client must execute a **valid new grant/token issuance flow**, never "undoing revocation" on the same credential.

### Tokens and Grants Do Not Share One Flat State

If the system models:

~~~text
grant G1:
  RT1 (refresh token)
  AT1 (access token)
  AT2 (access token)
~~~

then revoking RT1 may:

- Stop only RT1 from refreshing per policy.
- Revoke all of grant G1 and related tokens if AS applies that policy.
- Trigger invalidation steps for AT1/AT2 via introspection, denylists, or state checks.

**Never automatically claim revoking RT1 instantaneously invalidates AT1/AT2.** Cascade scope is an AS policy and capability choice; document it clearly and test in your actual environment.

## 7. Sending the Same Request Three Times: Request/Response Examples

Suppose confidential client **`orders-bff`** holds ACTIVE refresh token RT17. On the first call:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.org
Authorization: Basic <orders-bff-credentials>
Content-Type: application/x-www-form-urlencoded

token=<RT17>&token_type_hint=refresh_token
~~~

The Authorization Server transitions RT17 to REVOKED and returns:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Pragma: no-cache
Content-Length: 0
~~~

If the HTTP response **drops on the network**, `orders-bff` resends:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.org
Authorization: Basic <orders-bff-credentials>
Content-Type: application/x-www-form-urlencoded

token=<RT17>&token_type_hint=refresh_token
~~~

The AS sees RT17 is already REVOKED, **produces no second revocation side effect**, and still returns:

~~~http
HTTP/1.1 200 OK
Content-Length: 0
~~~

If the client submits a **random non-existent token**, once request/client checks pass, RFC 7009 likewise mandates **200 OK** for invalid tokens. The client **must never infer from 200 that the token ever existed**.

### Separating Client Authentication Errors

If the client secret, mTLS credential, or JWT client assertion is wrong/expired, the AS **never skips authentication just to return 200**. It returns the proper error such as **`invalid_client`**, typically HTTP 401/challenge per the authentication method. Idempotence never grants unauthenticated callers token-management rights.

## 8. Retrying After Timeouts: What Is Safe and What Is Not?

Network failures produce **ambiguous completion**:

~~~text
10:00:00  Client sends revoke(RT17)
10:00:01  AS commits REVOKED state
10:00:01  200 response is lost
10:00:03  Client times out
10:00:04  Client retries revoke(RT17)
10:00:05  AS sees RT17 already REVOKED, returns 200
~~~

Here, **bounded retries** are safe because revocation is idempotent. Still, "duplicate-safe" **never means infinite retries**.

Client guidance:

1. Use **TLS** and the revocation endpoint from trusted AS configuration/metadata.
2. On lost responses from timeouts/resets/transient 503s, perform **bounded** retries with backoff and jitter per policy.
3. Never blindly retry **client authentication failures**, malformed tokens/requests, or unsupported token types; fix the root cause first.
4. Never swap in **another token** inside the same retry loop without a new business decision.
5. On logout/disconnect, **stop using the token locally immediately** per policy; never claim AS revocation succeeded on a timeout.
6. When retrying after local logout, balance purging device tokens with retry needs: use a trusted server-side workflow or short-lived protected storage, **never unencrypted queues/logs**.
7. Upon HTTP 200, treat the response as **revocation request completed per contract**, never calling introspection to find out "which kind of 200."

### Special Case: 503 Service Unavailable

RFC 7009 notes the AS may return **HTTP 503** when the revocation service is temporarily unavailable. Clients can perform bounded retries after appropriate delays, honoring `Retry-After` if provided. **Never treat 503 as already revoked**; the token may still be active.

### Revocation and Payments Are Not Identical

Never generalize "all POSTs are idempotent" from revocation to payment, issuance, or order-creation APIs. **Idempotence here arises from credential-revocation semantics**, not from HTTP POST being inherently idempotent.

## 9. Concurrent Revoke: Avoiding Non-Atomic Read-Then-Write

Two revoke requests for RT17 can hit **two AS instances** simultaneously. Unsafe pattern:

~~~text
Request A: SELECT RT17 -> ACTIVE
Request B: SELECT RT17 -> ACTIVE
Request A: UPDATE RT17 -> REVOKED, emits event and increments counter
Request B: UPDATE RT17 -> REVOKED, emits event twice and increments counter again
~~~

The **final token state** ends up REVOKED, yet side effects duplicate: two notifications sent, two revoke jobs spawned, wrong token family cleanup, double-counted incidents, or races with new sessions.

An **atomic conditional update**:

~~~sql
UPDATE oauth_tokens
SET status = 'REVOKED',
    revoked_at = CURRENT_TIMESTAMP,
    revision = revision + 1
WHERE token_digest = :digest
  AND client_id = :authenticated_client_id
  AND status = 'ACTIVE';
~~~

If **1 row** updates, that is the `ACTIVE → REVOKED` transition; write **one outbox event** in the same transaction. If **0 rows** update, reliably distinguish **already invalid/unknown** (no-op) from **owned by another client/validation failure**. Never blindly assume 0 rows proves valid client rights, and never return owner info to callers.

**Note:** the SQL only illustrates the update condition. Real systems must verify token type, grant binding, client state, related policies, and proper transactions/locking. If tokens span multiple tables by type, search uniformly so wrong hints never break ownership checks.

### Atomicity Must Cover Important Side Effects

When a transition happens, you often need:

~~~text
transaction:
    update token state to REVOKED (once)
    insert outbox event TOKEN_REVOKED (once)
commit
~~~

A worker then publishes events **at-least-once**, with **idempotent** consumers. If the DB commits and the process dies before publishing, the outbox ensures later delivery. If an event delivers twice, RSs/gateways must never revert a REVOKED token back to ACTIVE.

**Idempotent revocation is a property of the whole workflow**, not one `UPDATE`. Account for token state, grant state, token families, events, caches, and audits.

## 10. Token Families and Refresh Token Revocation

In OAuth 2.0, **refresh tokens** let clients get new access tokens while grants remain valid. With **refresh token rotation**, the AS issues RT2 and invalidates RT1 after a valid refresh; if RT1 is reused at the **token endpoint**, that signals potential **refresh token replay**.

Example:

~~~text
Grant G1 / refresh token family F1
    RT1 (rotated/invalid)
      -> RT2 (rotated/invalid)
          -> RT3 (ACTIVE)

User selects "Disconnect":
    revoke(RT3) -> token family/underlying grant per policy
~~~

### Never Confuse Revoke Retries with Refresh Replays

| Action | Endpoint | Meaning of Resubmission |
|---|---|---|
| **`revoke(RT3)`** call 1 | Revocation endpoint | Invalidates RT3 |
| **`revoke(RT3)`** call 2 | Revocation endpoint | Idempotent no-op; must not trigger a token family replay alarm just for repeated revokes |
| **`refresh(RT3)`** after RT3 rotated/revoked | Token endpoint | Potential **refresh-token reuse/replay**, triggering token-family defenses |
| **`introspect(RT3)`** | Introspection endpoint for authorized caller | Queries status; does not issue tokens |
| **Sending RT3 as Bearer to Orders API** | Resource Server | Wrong credential type; must be rejected |

**Never treat two revoke calls as a blind "refresh token reuse" alert without context.** A bad refresh carries severe security implications; a duplicate revoke after timeout is normal workflow behavior.

### Document Cascade Scope Clearly

An AS may:

- Revoke a **specific refresh token**.
- Revoke the **entire refresh token family** on suspected compromise or per policy.
- Revoke the **underlying authorization grant** to stop further token issuance.
- Locate and revoke **related access tokens** if supported.

Behavior varies across AS implementations. **RFC 7009 does not automatically make every RT revocation kill all active ATs immediately across every Resource Server.**

## 11. Access Token Revocation: How Opaque and JWT Differ in Observability

An **opaque access token** is typically checked by Resource Servers via **RFC 7662 introspection**. Once the AS transitions AT1 to REVOKED, valid introspection of AT1 returns **`active=false`**.

~~~mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: POST /revoke token=AT1
    AS->>AS: Commit AT1=REVOKED
    AS-->>C: HTTP 200 OK
    RS->>AS: Introspect AT1
    AS-->>RS: HTTP 200, active=false
    RS-->>C: Reject AT1
~~~

However, if the RS cached **`active=true`**, it may trust stale state until TTL expiry or invalidation arrives. That is **revocation propagation lag**, compatible with the AS's revocation endpoint being idempotent.

**Self-contained JWT access tokens** can be validated by RSs solely via signature, **`iss`, `aud`, `exp`, `nbf`**, scopes, and policies. If an RS **does not query revocation state**, an AS-revoked JWT **can still be accepted until `exp`**.

| Token / Architecture | What AS Revocation Changes | When RS Knows |
|---|---|---|
| **Opaque AT + per-request introspection** | Token state `active → false` | Next RS introspection after change |
| **Opaque AT + positive cache** | AS marks inactive | When cache TTL expires or invalidation arrives |
| **JWT AT + offline validation** | AS records revoked / grant disabled | Cannot know automatically if checking only signature and `exp` |
| **JWT AT + denylist/epoch/introspection** | AS marks state and emits events | When RS queries/receives state per design |
| **Refresh token at AS** | Blocks refresh token exchanges | Enforced at token endpoint |

**Never treat "HTTP 200 revoke" as a signal to rotate public signing keys.** Ordinary revocation targets **one token/grant**, not trust in every JWT from the issuer. **AS private signing key compromise** requires a separate emergency playbook.

## 12. Idempotence and "Successfully Revoked" Semantics

To avoid returning 200 prematurely, separate three timestamps:

~~~text
T1: AS receives valid revoke request.
T2: AS durably writes/commits revoked token state.
T3: RSs/caches observe the new state.
~~~

**T2 is the critical boundary for the AS to report revocation executed in its state store.** Never return "success" before the DB transaction commits, risking tokens continuing to refresh after a rollback/crash. If an endpoint merely enqueues a job that can permanently fail, **never treat enqueuing alone as completed revocation** unless the architecture guarantees durable execution under an explicit contract.

**T3** may trail T2 due to caches, replication, offline JWTs, or AS/RS propagation. That is the **revocation effectiveness SLO**, evaluated separately from endpoint idempotence.

### What Makes a Good Idempotent Revoke Outcome?

- Retries cause no multiple state transitions.
- Invalid tokens are never **restored or reissued** by retries.
- Grant/token-family updates never escalate permissions or delete wrong targets.
- Audits/notifications deduplicate by **event/revision**, not per HTTP request.
- Callers learn nothing about token existence from success bodies.
- AS never reports success without durable state guarantees per contract.
- RSs enforce documented/evaluated **visibility bounds**, never confused with HTTP 200 semantics.

## 13. Transactions, Outboxes, and Event Consumers Must Preserve Idempotence

In real systems, revocation is more than `UPDATE oauth_tokens`. It often spans:

~~~text
Commit grant/token revoked
  |
  +--> Write audit event
  +--> Emit introspection cache invalidation event
  +--> Invalidate refresh token family if policy requires
  +--> Notify session/device management
  +--> Update denylist or grant epoch
~~~

If code checks ACTIVE and invokes downstream services directly one by one without idempotence controls, request retries repeat the entire chain.

### Outbox Pattern

~~~mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Revocation API
    participant DB as Token DB + Outbox
    participant W as Outbox Publisher
    participant RS as Resource Server
    C->>AS: Revoke RT17
    AS->>DB: Transaction: conditional revoke + outbox event
    DB-->>AS: Commit success
    AS-->>C: 200 OK
    W->>DB: Read unpublished events
    W->>RS: TOKEN_REVOKED event with revision
    RS->>RS: Invalidate cache / update epoch
    W->>DB: Mark event published
    C->>AS: Retry revoke RT17
    AS->>DB: RT17 already REVOKED, no-op
    AS-->>C: 200 OK
~~~

An outbox solves **DB commit succeeded, process died before publishing**. Yet message brokers generally guarantee **at-least-once** delivery; consumers must handle duplicate events themselves.

Internal event payload:

~~~json
{
  "event_id": "evt-example-701",
  "event_type": "TOKEN_REVOKED",
  "issuer_ref": "auth-main",
  "token_ref": "token-record-17",
  "grant_ref": "grant-example-9",
  "revision": 4,
  "reason_code": "CLIENT_REQUEST",
  "recorded_at": "2026-11-23T09:30:00Z"
}
~~~

**Illustrative schema**, not an RFC 7009 format. Token references must be protected internal identifiers, **not raw refresh/access tokens**. Fingerprints/epochs may cross services under strict contracts and access controls.

### Idempotent Consumer

~~~text
receive TOKEN_REVOKED(tokenRef, revision=4):
    knownRevision = store.getLastAppliedRevision(tokenRef)
    if knownRevision >= 4:
        acknowledge without re-applying
        return
    markTokenRevokedInLocalIndex(tokenRef)
    store.setLastAppliedRevision(tokenRef, 4)
    invalidateMatchingIntrospectionEntries(tokenRef)
~~~

Across multiple nodes, reading and updating **`lastAppliedRevision`** must be sufficiently consistent. Never let an older "active" event overwrite a newer revoked revision. Specifically, if an introspection request started pre-revoke and returns **`active=true`** late, the RS needs **generation fencing** or bounded TTLs to prevent stale repopulation.

## 14. When Revocation Meets Resource Server Caching

**RFC 7662** lets RSs introspect tokens for active status. If an RS caches **`active=true`** too long, accurate AS revocation fails to stop access quickly.

~~~text
10:00:00  RS introspects AT1: active=true
10:00:00  RS caches active result for 20 minutes
10:02:00  Client revokes AT1 cleanly at AS
10:02:00  AS introspection for AT1 now returns active=false
10:03:00  Attacker uses AT1 at RS -> cache hit active=true
10:20:00  Cache expires -> RS queries AS and rejects
~~~

That **18-minute stale window** is a design flaw, not end-to-end revocation success.

### Bounding TTL by Policy and `exp`

Rule of thumb:

\[
TTL_{\text{active}} =
\max\left(0,\min\left(T_{\text{policy}},T_{\text{exp}}-T_{\text{now}}-\Delta_{\text{safety}}\right)\right)
\]

where **$T_{\text{policy}}$** is the risk-based max positive cache ceiling, **$T_{\text{exp}}$** is token expiration, **$T_{\text{now}}$** is current time, and **$\Delta_{\text{safety}}$** is clock/rounding margin. Without **`exp`** or a reliable expiry contract, **disabling positive caching** is the safe default.

Use **hard/fixed expiration**, never **sliding TTLs** extending on every token use. Combine **reliable event invalidation** with a short fallback TTL; events can still drop, arrive out of order, or lag.

**Revocation HTTP 200 does not flush RS caches.** If an API carries a **5-second** revocation visibility SLO, a **10-minute** positive cache TTL breaches requirements regardless of how idempotent the revoke endpoint is.

### Fail Closed When AS Is Unavailable

Once cached active state expires and AS/introspection fails, the RS **must never default to allow** simply because the token used to be active. Handle dependency errors safely; any `stale-while-revalidate` or `stale-if-error` exception for **`active=true`** requires explicit security approval and must never be enabled by default on sensitive APIs.

## 15. Is an Idempotency-Key Necessary for OAuth Revocation?

Business APIs often use **`Idempotency-Key`** headers to prevent re-executing operations on retries. Yet **RFC 7009 does not require `Idempotency-Key`**. Revocation is already idempotent at **token state** and standardized responses.

Example:

~~~text
POST /revoke token=RT17
POST /revoke token=RT17
POST /revoke token=RT17

=> RT17 does not return to ACTIVE and AS creates no extra grants.
~~~

When building a **custom orchestration API** such as "log out all devices of user-42," an **idempotency key** or **command ID** can protect side effects like notifications, history logs, or jobs. Even then:

- Never make it a mandatory parameter on standard RFC 7009 endpoints.
- Never treat a caller-supplied idempotency key as proof of authority to revoke another's token.
- Never store **raw tokens** in idempotency tables to compare retries.
- Never cache a **fake 200** when the actual revocation transaction rolled back or failed to persist.
- Never extend token/credential retention just to support idempotency comparisons.

**At standard revocation endpoints, idempotence belongs primarily in state transitions, client authorization, and side effects.**

## 16. Logout, Disconnect, Grant Revocation, and End-User Sessions

Users click **Log out** in an app or **Disconnect** on an OAuth integration. Those actions trigger distinct behaviors:

| Action | Direct Effect | Not Automatically Guaranteed |
|---|---|---|
| Delete token from app (local logout) | App stops using local credentials | AS/RS invalidated copies sitting elsewhere |
| Revoke refresh token at AS | Blocks using that RT per grant/policy | All old access tokens rejected immediately at RSs |
| Revoke access token at AS | Marks AT inactive if supported by AS | Self-contained JWT immediately rejected at offline RSs |
| Revoke entire grant/consent | Stops token-issuance basis per policy | Previously downloaded third-party data deleted |
| End OIDC login session | Affects login session per protocol/product | Auto-revokes all OAuth tokens across all clients |
| Delete browser cookies | Clears browser state | All devices, CLIs, BFFs, and service tokens instantly expire |

### Designing a "Disconnect" Button

A safe workflow:

1. Authenticate user and select the **exact client/connection** to stop.
2. Disable local token use and ask the AS to revoke RTs/grants per permitted mechanism.
3. AS commits durable state ensuring **retries trigger no wrong side effects**.
4. AS emits invalidation events or exposes introspection/epochs for RS awareness.
5. UI states the exact guarantee level: **"Disconnected in this app"** vs. **"All sessions/tokens across all APIs immediately invalidated."**

On network errors, the client may clear local tokens while AS revocation remains uncertain. Use honest UI phrasing, controlled server-side retries, or link to grant-management portals—**never claim absolute success from a timeout**.

## 17. Public Clients vs. Confidential Clients: Protecting Revocation

Confidential web backends authenticate to the revocation endpoint via **`client_secret_basic`, `private_key_jwt`, or mTLS** per registration. Public clients such as SPAs/native apps **cannot guard shared secrets like servers**; they rely on AS-permitted identification/binding alongside token and grant protections.

| Client Type | Strength / Constraint | Must Ensure |
|---|---|---|
| **Confidential BFF/backend** | Keeps secrets/private keys server-side | Authenticate client properly; revoke only permitted tokens/grants |
| **Mobile public client** | App reversible; secrets untrustworthy | Never rely on hardcoded secrets; AS enforces client/token binding per policy |
| **SPA public client** | Browser subject to XSS/extensions | Call only AS-permitted CORS/flows; keep tokens out of URLs/logs |
| **Service client-credentials** | No normal end-user consent screen | Revoke tokens owned by service principal; never alter other services |

**Public clients lacking `client_secret` still need protection against unauthorized revocations**, though preventing someone holding both raw token and `client_id` from revoking has inherent limits depending on design. ASs should enforce client binding, rate/abuse limits, sender constraints where fitting, and least-privilege revocation bounds.

Never send tokens to revoke via **GET/query** from browsers just to dodge CORS. If web clients cannot call revocation directly, route via a **BFF/server-side workflow** or AS-supported pattern rather than putting server secrets into JS bundles.

## 18. Java: Idempotent Revocation Handling at the Authorization Server

The snippet below is a **Java/Spring architectural model**, not a drop-in production Authorization Server. **`TrustedClient`, `TokenStore`, `TokenRecord`, `OutboxRepository`** are conceptual interfaces.

~~~java
@Service
public final class RevocationService {
    private final TokenStore tokens;
    private final OutboxRepository outbox;
    private final TokenFingerprint fingerprints;
    private final Clock clock;

    public RevocationService(
            TokenStore tokens,
            OutboxRepository outbox,
            TokenFingerprint fingerprints,
            Clock clock
    ) {
        this.tokens = tokens;
        this.outbox = outbox;
        this.fingerprints = fingerprints;
        this.clock = clock;
    }

    @Transactional
    public void revoke(
            TrustedClient authenticatedClient,
            String rawToken,
            String untrustedTokenTypeHint
    ) {
        // Request parser/controller must verify TLS, client authentication,
        // form body, token size limits, rate limits, and policies.
        // Hint only guides search order; NEVER proves token type.
        String digest = fingerprints.hmac(rawToken);
        TokenRecord token = tokens.findAcrossSupportedTypesForUpdate(
                digest, untrustedTokenTypeHint
        );

        if (token == null) {
            // RFC 7009: invalid/non-existent token is a success no-op
            // given a valid request and client context.
            return;
        }

        if (!token.issuedTo(authenticatedClient.id())) {
            // Prevent another client from revoking this token.
            // Public error mapping follows security contract.
            throw new UnauthorizedTokenRevocation();
        }

        if (!token.isActive(clock.instant())) {
            // Already revoked/expired; emit no new token or transition event.
            return;
        }

        token.markRevoked(clock.instant());
        tokens.save(token);

        // Outbox event written in SAME transaction as state change.
        // Unique event key per transition/revision prevents duplicates.
        outbox.insertOnce(
                token.revocationEventId(),
                token.revocationEventWithoutRawCredential()
        );
    }
}
~~~

**What this sample intentionally omits**: per-profile revocation support, OAuth/HTTP error mapping, detailed confidential/public client verification, transaction isolation levels, lookup/digest implementations, refresh token family policies, broader grant revocation, token lineage, distributed topologies, and framework tests.

### Real-World Implementation Constraints

1. **Never use plain hashes for low-entropy tokens**. Access/refresh tokens require high entropy; keyed HMACs keep raw credentials out of indexes/logs.
2. **`@Transactional` alone does not guarantee atomicity** if repositories skip row locks/conditional updates or span non-transactional distributed stores.
3. **`findAcrossSupportedTypesForUpdate`** must validate true token type and ownership even when callers intentionally supply wrong `token_type_hint`s.
4. **Never return 200 when a transaction rolled back**. Write responses only after commit succeeds.
5. **`Outbox insertOnce`** requires real DB uniqueness on event ID/transition, not a local Java flag.
6. **Being revoked does not mean wiping ownership history**. If records purge early, old tokens look unknown and still get 200 post-client validation; never let missing history infer authorization.
7. **Never let error messages include `rawToken`** in exceptions, logs, APM, debugger snapshots, or HTTP responses.

### Conceptual HTTP Controller

~~~text
POST /oauth2/revoke:
    parse application/x-www-form-urlencoded
    require token parameter
    authenticate client when applicable
    identify client under AS policy
    check request size, TLS and abuse limits
    service.revoke(client, token, token_type_hint)
    if transaction committed or token invalid/no-op:
        return 200 with empty response
    else:
        return appropriate OAuth error/dependency status
~~~

**Never place raw tokens in URL paths**, and never return token metadata in success bodies. If client authentication fails, never proceed to delete tokens before returning the error.

## 19. Java: Unit Testing Idempotent State Transitions

To grasp basic idempotence, **`AtomicReference`** can model it in unit tests. This is strictly a **single-process** model and cannot replace database transactions across multi-instance ASs.

~~~java
import java.util.concurrent.atomic.AtomicReference;

final class InMemoryRevocationState {
    enum Status { ACTIVE, REVOKED }

    private final AtomicReference<Status> status =
            new AtomicReference<>(Status.ACTIVE);

    // true means this call performed the transition;
    // false means no transition remained.
    boolean revoke() {
        return status.compareAndSet(Status.ACTIVE, Status.REVOKED);
    }

    boolean isRevoked() {
        return status.get() == Status.REVOKED;
    }
}
~~~

JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class InMemoryRevocationStateTest {
    @Test
    void revokeTwiceHasOnlyOneStateTransition() {
        InMemoryRevocationState state = new InMemoryRevocationState();
        assertTrue(state.revoke());
        assertFalse(state.revoke());
        assertFalse(state.revoke());
        assertTrue(state.isRevoked());
    }
}
~~~

**Never deploy a multi-node AS relying on in-memory `AtomicReference`.** The real danger isn't one Java variable flipping twice—it is **two processes reading stale state, updating grant/token families, and publishing conflicting events**.

### Integration Tests Must Hit Real Endpoints

~~~text
Given:
  AS holds RT17 ACTIVE, owned by client C1.
  C1 holds valid client authentication.

When:
  C1 calls revoke(RT17) and gets 200.
  C1 retries revoke(RT17) multiple times, including parallel calls
  to different AS instances.

Then:
  RT17 stays REVOKED.
  Token endpoint rejects refresh(RT17).
  ACTIVE -> REVOKED transition count equals 1.
  Revocation events carry one valid revision/transition.
  Zero new grants/refresh tokens issue from RT17.
  Zero raw RT17 leaks in telemetry.
~~~

Tests must never assert only **HTTP 200 twice**: an AS could return 200 while leaving the refresh token ACTIVE or dropping an uncommitted event.

## 20. Error Handling, HTTP Semantics, and Privacy

| Situation | Expected HTTP / OAuth Handling | Should Token Change? |
|---|---|---|
| Valid client, active token owned by client | **200 OK** after successful handling | Yes, ACTIVE → REVOKED |
| Valid client, already-revoked token | **200 OK** | No, no-op |
| Valid client, expired/unknown token | **200 OK** | No, no-op |
| Confidential client wrong credentials | **`invalid_client`** / appropriate HTTP error | **No** |
| Request missing `token` parameter | **`invalid_request`** | **No** |
| Token belongs to another client | Denied per authority and privacy rules | **Never** revoke another party's token |
| Token type unsupported by AS revocation | **`unsupported_token_type`** where applicable | Never fake success |
| Backend failed to commit state | Server/dependency error, possibly 5xx | Never return fake success |
| Revocation service temporarily unavailable | **503** per RFC 7009; bounded client retries | Never claim revoked |
| Bad CORS/transport, client unauthorized for endpoint | Reject per transport/policy | Never bypass client auth |

### Illustrative Error Response

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "unsupported_token_type"
}
~~~

Never treat every unfound token as **`unsupported_token_type`**: **non-existent/invalid** tokens follow **200** semantics once requests are valid; **`unsupported_token_type`** applies strictly when the revocation service genuinely cannot revoke that token type per contract.

### Timing and Side-Channels

Returning identical HTTP statuses with vastly different processing times between existing and non-existent tokens can create a **timing oracle** in certain contexts. Don't promise absolute constant-time across databases/networks (impractical), yet do:

- Minimize response details, headers, and error messages.
- Enforce rate limits and abuse controls.
- Keep token IDs/subjects/clients out of public responses.
- Mitigate huge lookup latency disparities if your threat model demands it.
- Keep secure internal audits for investigation rather than switching public responses to "token exists" for debugging.

**Random token values submitted in revoke requests remain sensitive credentials.** Using them merely to delete access never makes raw tokens safe for public logs.

## 21. Auditing and Observability: Separate Attempts from State Transitions

In operations, track two distinct event classes:

1. **Revoke request/attempt**: an incoming call, which may time out, be invalid, retry, or be rejected.
2. **Revocation state transition**: a token/grant actually flipping from ACTIVE to REVOKED.

Example:

~~~text
Request r-101: revoke RT17 -> transition 1, HTTP 200
Request r-102: retry RT17 -> no transition, HTTP 200
Request r-103: retry RT17 -> no transition, HTTP 200

Metrics:
  revocation_requests_total       = 3
  revocation_state_transitions    = 1
  revocation_public_response_200  = 3
~~~

**Never force `requests_total` to equal `transitions_total`.** Retries are real requests worth counting, yet **the token was not revoked three times**.

Safe event:

~~~json
{
  "event_type": "TOKEN_REVOKED",
  "request_id": "req-example-701",
  "issuer_ref": "auth-main",
  "client_ref": "orders-bff",
  "token_ref": "token-record-17",
  "grant_ref": "grant-example-9",
  "state_transition": "ACTIVE_TO_REVOKED",
  "revision": 4,
  "source": "OAUTH_REVOCATION_ENDPOINT"
}
~~~

**`token_ref`** here is an internal reference, not a real bearer or refresh token. When raw-token correlation is required, use a keyed **HMAC fingerprint** with tight access controls; never put fingerprints/tokens/account IDs into public metric labels or casual debug logs.

### Useful Operational Metrics

| Metric | What It Measures | Meaning |
|---|---|---|
| **`revocation_requests_total`** | Requests hitting endpoint | Spots retry loops or traffic anomalies |
| **`revocation_state_transitions_total`** | Active → revoked transitions | Verifies idempotence |
| **`revocation_error_total`** | 400/401/503/5xx by cause | Separates client mistakes from AS outages |
| **`revoke_commit_latency`** | Valid request → durable commit | Measures AS performance |
| **`revoke_propagation_latency`** | AS commit → RS sees invalid token | Measures end-to-end freshness SLO |
| **`invalidation_delivery_lag`** | Outbox/event lag reaching RS | Catches slow nodes/caches |
| **`repeat_revoke_attempts`** | Post-revoke no-op requests | Often normal retries; don't auto-flag attacks |
| **`refresh_after_revoke_denials`** | Refreshes rejected on revoked RTs | Verifies token-endpoint enforcement |

Measuring propagation accurately requires knowing when the AS **committed**, how RSs introspect/cache, and expected policy behavior for offline JWTs.

## 22. Real-World Scenario: Disconnecting the Sales Report App

Suppose:

~~~text
Authorization Server: https://auth.example.org
Client: sales-report-bff (confidential)
User: user-42
Grant: G1
Refresh token: RT17
Access token: AT51 (aud=orders-api, scope=orders:read)
RS: Orders API
~~~

### Case A — User Clicks Disconnect

1. BFF authenticates user session and resolves **exact grant G1**.
2. BFF sends **revoke RT17** with valid client authentication.
3. AS commits RT17 REVOKED, updates grant per policy, and returns HTTP 200.
4. BFF deletes stored tokens from session/server storage and stops calling Orders API.
5. If policy requires revoking AT51 too, AS/RS apply state checks so AT51 stops being accepted.

**Idempotence** ensures double-clicking **Disconnect** leaves grant state clean and consistent.

### Case B — Response Lost, BFF Retries

The first revoke committed, then the response dropped. BFF retries RT17. AS returns **200** without emitting a second transition event. **Idempotence resolves request ambiguity**, avoiding forcing the user to log back in just to "delete one more time."

### Case C — Attacker Holds AT51

Even with RT17 revoked, AT51 can still work at Orders API if:

- AS policy did not revoke AT51;
- AT51 is a self-contained JWT and RS checks only signature/`exp`;
- Or RS cached introspection `active` pre-revocation.

When business demands early cutoff, enforce **AT revocation, short TTLs, introspection/denylists/epochs, and cache invalidation**. Deleting the RT locally in the BFF won't stop an off-device bearer copy of AT51.

### Case D — Another Client Tries Revoking RT17

Client **`billing-worker`** sends raw RT17 without owning the grant. AS **must not revoke RT17** merely because the string matches. Enforcing **client authentication/ownership** complements idempotence—it is a prerequisite for valid revocation.

### Case E — Switching Accounts or Tenants

User-42 accesses both `tenant-A` and `tenant-B`, yet the BFF is connected only to `tenant-A` grant G1. Never let "disconnect tenant-A" wipe `tenant-B` tokens/grants solely because subjects match. Enforce proper operation scope, actor authority, and audits.

## 23. Idempotent Revoke Request Test Matrix

Every test uses **test tokens, test clients, and a real AS in a test sandbox**. Verify HTTP responses, token state, grants/token families, event outboxes, and Resource Server behavior.

| ID | Scenario | Expected Outcome |
|---|---|---|
| **S01** | Valid client revokes ACTIVE RT | **200**, token becomes REVOKED |
| **S02** | Same client revokes already-REVOKED RT | **200**, no second transition created |
| **S03** | Client revokes unknown token string | **200** on valid request, existence undisclosed |
| **S04** | Client revokes EXPIRED token | **200**, token never resurrects |
| **S05** | Revoke AS-supported access token | AT inactive per policy, success response |
| **S06** | Revoke without `token_type_hint` | AS still processes token properly |
| **S07** | Wrong hint, real RT sent with `access_token` hint | AS searches supported types and handles properly |
| **F01** | Missing `token` parameter | **`invalid_request`**, no state mutated |
| **F02** | Confidential client wrong secret/assertion | **`invalid_client`** or equivalent, no revocation |
| **F03** | Caller unauthorized to revoke another client's RT | Never revokes other party's token |
| **F04** | Auth header/method downgraded or skipped | Cannot bypass client authentication |
| **F05** | Actual token type unsupported for revocation | Proper error, never fakes revocation |
| **F06** | Caller sends random hint | Hint never trusted as token-type proof |
| **F07** | Attacker puts token in URL query | Transport/policy blocks credential leak |
| **F08** | Raw token appears in access logs/APM | Test catches secret-leakage bug |
| **F09** | HTTP 200 response includes `token_exists` or user info | Test catches state/metadata leak |
| **F10** | 200 response lost, client retries | Token stays REVOKED, retries safe |
| **F11** | Two AS nodes revoke same RT concurrently | At most one `ACTIVE→REVOKED` transition |
| **F12** | 100 concurrent revoke requests | Never creates 100 token-family jobs or duplicate side effects |
| **F13** | DB transaction rolls back post-conditional update | Never returns fake success; token state consistent |
| **F14** | DB commits, publisher dies before emit | Outbox resends; event never permanently lost |
| **F15** | Consumer receives `TOKEN_REVOKED` twice | Idempotent apply, never reactivates token |
| **F16** | Stale event arrives after newer revision | Never overwrites revoked with active |
| **F17** | Old `active=true` introspection arrives after invalidation | Fencing prevents repopulating stale true where required |
| **F18** | AS revokes AT, RS caches active past SLO | Test catches out-of-bound stale acceptance |
| **F19** | Revoked JWT AT checked offline by RS via signature/`exp` | Test exposes limit; never claims instant revocation |
| **F20** | RT revoked while AT unrevoked by AS | RS behaves per AS state/policy, never assuming AT inactive |
| **F21** | Revoked RT used for refresh grant | Token endpoint refuses new tokens |
| **F22** | Repeated RT revokes misclassified as refresh replay | Test catches misclassified endpoint/event |
| **F23** | AS returns 503 or network timeout | Client executes bounded retries; never assumes revoked |
| **F24** | AS unavailable yet gateway returns 200 | Test catches fail-open or fake success |
| **F25** | Client logged out locally, server revoke uncertain | UI/monitoring never falsely claims all-session revocation |
| **F26** | Active token with `aud=orders-api` sent to `payments-api` | RS rejects wrong audience independently of revocation |
| **F27** | ID token or refresh token sent as Bearer to API | RS rejects wrong credential kind |
| **F28** | Active token lacks scope or targets wrong tenant | RS rejects per authorization policy |
| **F29** | User disconnects `tenant-A` grant while `tenant-B` grant stays | No out-of-scope accidental revocation |
| **F30** | Client secret revoked between two revoke calls | Second call must re-authenticate; idempotence never bypasses |
| **F31** | Non-existent tokens probed at high rate | Rate limiting and anti-oracle protections engage |
| **F32** | Unpermitted browser client sends revocation | Cannot bypass CORS/auth via GET/query |
| **F33** | AS commit to RS denial latency measured | Revocation freshness meets published SLO |
| **F34** | Revoked token's outbox event redelivered | No-op emits no new transition event |
| **F35** | BFF deleted raw RT and needs post-outage retry | Never logs/stores credentials illegally; recovers safely or reports limit |
| **F36** | AT and RT share grant, AS policy revokes both | Follows lineage ensuring zero related tokens are missed |

### Test 1: Revoking Twice After Lost Response

~~~text
Given:
  RT17 ACTIVE, owned by authenticated client C1.
When:
  Request A: revoke RT17, AS commits yet response is blocked.
  Request B: retry revoke RT17.
Then:
  B receives 200 if AS is healthy and request is valid.
  RT17 remains REVOKED, unrefreshable.
  Exactly one token state transition and one transition event occurred.
  Zero new access/refresh tokens created by retry.
~~~

### Test 2: Two Nodes Revoking Concurrently

~~~text
Given:
  RT17 ACTIVE in shared state store.
  AS node A and node B handle the same client/token.
When:
  Two concurrent requests start.
Then:
  Only one conditional update wins the ACTIVE->REVOKED transition.
  Side effects originate from one transition (outbox unique).
  Both valid requests may receive 200.
  No ACTIVE record state returns after the race.
~~~

### Test 3: HTTP 200 Does Not Mean RS Observed Revocation

~~~text
Given:
  Opaque AT51 cached active=true by RS with a 20-second hard TTL.
When:
  AS revokes AT51 and returns 200 post-commit.
  RS keeps receiving AT51 requests across subsequent intervals.
Then:
  With invalidation: token rejected early per contract.
  With TTL only: RS rejects no later than policy freshness bound.
  Cache hits never extend hard TTL.
  Never claim instant revocation if deployment lacks that guarantee.
~~~

## 24. Pre-Deployment Checklist for Revocation Endpoints

1. **RFC 7009:** Form-POST body, required `token`, 200 responses for already-invalid tokens in valid request contexts?
2. **Client auth:** Confidential clients authenticate via registered methods; public clients have binding/abuse policies?
3. **Ownership:** Clients revoke only tokens/grants they are authorized for, never deleting others' tokens just by knowing raw strings?
4. **Token types:** AS identifies true AT/RT without trusting `token_type_hint`; handles `unsupported_token_type` per contract?
5. **HTTP privacy:** Zero token existence, owner, grant, or raw token leaks in success bodies or error details?
6. **Transport:** Revocation endpoint runs over TLS; tokens barred from URLs/queries/logs?
7. **Idempotence:** Revoking ACTIVE, REVOKED, EXPIRED, UNKNOWN produces right state/responses without minting new tokens?
8. **Atomicity:** State changes use transactions/locking/CAS across all AS instances; zero read-then-write races?
9. **Commit:** Never return 200 before transitions commit durably per contract?
10. **Outbox:** State changes and events write consistently; consumers are idempotent on duplicate events?
11. **Ordering:** Late/out-of-order events cannot resurrect tokens or turn caches active again?
12. **Refresh families:** Explicitly decided whether to revoke single RTs, whole families, underlying grants, or related ATs?
13. **Replay:** Repeated revocations never misclassified as refresh-token reuse at the token endpoint?
14. **JWTs:** RSs understand self-contained JWT early-revocation limits; denylists/epochs/introspection added if required?
15. **Opaque:** Introspection returns `active=false` accurately and positive cache TTLs stay inside freshness policy?
16. **Audience/scope:** Resource Servers always check `iss`/`aud`/`exp`/scope and object permissions, not merely token active state?
17. **Logout:** Local credential deletion, AS revocation, and RS propagation clearly distinguished in UX/SLOs?
18. **Retries:** Clients use timeouts/backoff/jitter/attempt budgets without retrying bad credentials or looping infinitely?
19. **AS outages:** 503/5xx never treated as fake success; recovery/retry and monitoring in place?
20. **Audits:** Request attempts separated from state transitions; internal refs logged instead of raw secrets?
21. **Testing:** Covers unknown tokens, already-revoked, wrong clients, hint mismatches, rollbacks, concurrency, outboxes, JWT/opaque, and cache tests?
22. **Incident response:** Procedures exist to revoke grants/ATs/RTs, trace token lineage, and evaluate post-revocation access windows?

## 25. Self-Assessment Questions

**1. What does an idempotent revoke request mean?** Repeating a valid revocation on the same token must not revive the token or trigger duplicate state transitions and privileges; invalid tokens remain invalid.

**2. What does RFC 7009 return if a client sends a non-existent token?** For a valid revocation request, **HTTP 200 OK** so the endpoint cannot act as an oracle and because the goal of invalidating that token is already satisfied.

**3. Can any client revoke another client's token merely by knowing the string?** No. The AS must authenticate the client and verify token/grant authority; idempotence never skips authentication/authorization.

**4. Does `token_type_hint=refresh_token` prove the sent value is a refresh token?** No. Hints only assist lookups; the AS must determine the true token type from trusted records.

**5. Why do two concurrent revoke requests still need atomicity if the end state is REVOKED either way?** Because two concurrent runs can fire duplicate **outbox events, notifications, family revocations, or counters**; policy demands a single clean transition.

**6. If the first 200 response is lost, can the client retry?** Bounded retries are allowed per policy; valid revocation requests are designed to be idempotent. Never retry infinitely or drop client authentication.

**7. Does HTTP 200 prove all grant JWT access tokens are immediately rejected at RSs?** No. Self-contained JWTs remain accepted until `exp` unless RSs check revocation state; opaque introspection caches also introduce lag.

**8. Is revoking a refresh token twice a refresh-token replay attack?** No. The revocation endpoint terminates validity; refresh-token replay involves presenting rotated/revoked RTs at the **token endpoint** to mint new tokens.

**9. When the AS times out and the client receives no response, can we declare server-side revocation succeeded?** No. It might have committed or not; use bounded retries or trusted recovery workflows and report status accurately.

**10. Why is an outbox or equivalent mechanism needed?** So committed revocations do not lose RS notifications when a process crashes; consumers still must be idempotent because events can be redelivered.

**11. Can an API retain cached `active=true` for 30 minutes post-revocation?** Not by default. TTLs must honor freshness SLOs and never exceed `exp`; sensitive APIs may need invalidation or per-request state checks.

**12. Is local logout synonymous with revoking tokens at the AS?** No. Clearing local credentials, revoking AS tokens/grants, and RS enforcement are distinct steps.

**13. Must `Idempotency-Key` be added to every RFC 7009 request?** No. Revocation semantics are already idempotent over token state; custom orchestration APIs may use command IDs if guarding duplicate side effects.

**14. What is the single most important test?** Revoking the same token after a dropped response and concurrently across multiple AS nodes; confirming **one durable transition**, tokens cannot refresh/work against policy, and RS behavior meets the SLO.

**Key Takeaway:** An **idempotent revoke request** in OAuth 2.0 means a **valid** revocation request can be retried without reviving tokens, creating new tokens/grants, or duplicating side effects; **RFC 7009 returns HTTP 200 even when tokens are already invalid**. Idempotence always pairs with **client authentication, revocation authority checks, atomic state transitions, and audit/event deduplication**. After AS revocation, **introspection caches, offline JWT validation, and Resource Server authorization** still determine when access actually stops. Never equate **200 OK** with **instant system-wide revocation**; design and test a dedicated **revocation freshness SLO**.
