# Token Rotation: Rotating Refresh Tokens Safely, Detecting Reuse, and Governing the IAM Lifecycle

**Token rotation** is the mechanism of **replacing an active token with a new token according to policy**, while limiting or terminating the usability of the old token. In OAuth 2.0, the focus is typically **refresh token rotation**: each time a client uses a valid refresh token to obtain new tokens, the Authorization Server issues a **successor refresh token** and renders the just-used refresh token **invalid for any further refreshes**. Related tokens form a **token family/lineage**, enabling the server to detect when an old token reappears.

Example: A mobile app holds refresh token `RT-1`. When it validly uses `RT-1` to request a new access token, the server issues `AT-2` and `RT-2`, marking `RT-1` as used. If another request later presents `RT-1`, the server records a **reuse/replay signal** and applies protective policy—such as invalidating the at-risk family and forcing reauthentication.

**Key point:** **Rotation is not merely extending a token's `exp`**, does not mean “every API call must mint a new access token,” and **does not automatically revoke already-issued access tokens** at Resource Servers. To be secure, address **token families, storage, atomicity, connection drops, multi-tab/multi-device scenarios, replay detection, event-driven revocation**, and **IAM impacts under Joiner–Mover–Leaver**.

This lesson belongs to the **Tokens and Credentials** chapter in the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The module studies identity lifecycle management across Joiner, Mover, and Leaver, connecting **IdP/SSO, OAuth/OIDC, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access**. The material treats **token rotation as an enforcement control** within IAM rather than sole proof that access was revoked.

**Core principle:** **A refresh token should not be reusable outside the Authorization Server's rules.** Yet **observed reuse alone is insufficient to prove an attack**, because network errors and concurrent legitimate client requests can produce identical events. Responses must follow secure design, evidence, and recoverable user experience.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **access tokens, refresh tokens, ID tokens, authorization grants, sessions, client credentials, signing keys**, and each component's role.
2. Describe **refresh token rotation** across issuance, single use, old-token invalidation, successor creation, and token family handling.
3. Explain **reuse detection, replay, token theft, token family invalidation, suspicious activity**, and inference limits from logs.
4. Understand why **multi-tab concurrency, retries, network errors, timeouts, and refresh storms** cause unintentional reuse.
5. Design **server-side atomic updates** and **client-side singleflight** to govern refresh token lifecycles.
6. Choose token protections for **browsers/BFFs, mobile/native clients, server apps, and multi-device sessions**.
7. Distinguish refresh token rotation from **sender-constrained tokens**, **client secret/API key rotation**, and **JWT signing-key rollover/JWKS**.
8. Explain the limits of **access token `exp`**, token revocation, IdP logout, SSO sessions, SCIM, and RBAC/ABAC permission changes.
9. Connect rotation to **Joiner–Mover–Leaver, privileged access, service accounts/workloads, and risk events**.
10. Propose logs/metrics/runbooks and tests ensuring **reused tokens are properly rejected** without triggering widespread outages.

## 2. Map of Token and Credential Types

In IAM, the word “token” can denote many distinct artifacts:

| Component | Primary Function | Presented By Whom to Whom? | Subject to Rotation in the Same Sense? |
|---|---|---|---|
| **Access token** | Tells Resource Server a request may be authorized | Client → API | Usually **issues a new token when needed** and lets old tokens expire/revoke; lacks refresh-style token families |
| **Refresh token** | Lets client request new access tokens under an allowed grant | Client → Authorization Server | **Can enforce rotation on every use** |
| **ID token (OIDC)** | Conveys authentication event info to Relying Party | IdP → OIDC client | Has own `exp`; never used as refresh token or API bearer access token |
| **Authorization code** | Short-lived value exchanged in authorization flow | Client → Token endpoint | **Single-use**, though not called refresh token rotation |
| **Session cookie/ID** | Identifies app/IdP session | Browser → app/IdP | Can regenerate/rotate session ID on auth/privilege change; distinct from token family |
| **Client secret/private key** | Proves client identity | Client → Token endpoint or peer | **Credential rotation**; requires migration and old secret/key revocation |
| **JWT signing key** | Signs JWTs so recipients verify issuer | Authorization Server/IdP signs tokens | **Signing-key rollover**; has multi-key trust overlap window |
| **API key/PAT** | System integration credential or token | Tool/client → API | Issue new key, migrate client, revoke old key; semantics vary by product |
| **PAM/JIT activation token** | Enables activating or using bounded privileges | Subject/PAM → target | Requires TTL/revocation/session controls; not OAuth refresh rotation by default |

**Never use an ID token as an access token.** For OAuth/OIDC, Resource Servers must verify **exact token type/audience/issuer/expiry/scope** per design, not merely JWT signatures.

### 2.1. Three Lifecycles That Must Stay Separate

- **Authentication/session lifecycle:** Is the human or workload authenticated and is the session valid?
- **Authorization/grant lifecycle:** What privileges does the subject currently hold on resources, tenants, and actions?
- **Credential/token lifecycle:** Is the token/secret valid, rotated, revoked, or expired?

Rotation handles **part of the credential/token lifecycle**, yet **does not replace** updating grants when a subject undergoes Mover/Leaver or resources change owners.

## 3. Distinguishing Rotation, Renewal, Expiration, Revocation, and Rollover

| Concept | Meaning | Example |
|---|---|---|
| **Rotation** | Replaces active token/credential with a new value, restricting reuse of old value | `RT-1 → RT-2` |
| **Renewal/refresh** | Requests a new access token via permitted mechanism | Using `RT-2` to obtain `AT-3` |
| **Expiration** | Token passes the validity timestamp trusted by verifier | `AT-3.exp` has passed |
| **Revocation** | Proactively invalidates token/grant prior to expiry per supported mechanism | Leaver triggers refresh-token family revocation |
| **Replay/reuse detection** | Detects re-presentation of an already-used/invalidated token | `RT-1` reappears after `RT-2` was issued |
| **Credential rotation** | Replaces secrets, API keys, private keys, or certificates | Swapping OAuth client secret |
| **Signing-key rollover** | Changes server token-signing key and updates public key source | `kid=old` to `kid=new` |
| **Session renewal** | Refreshes session context after valid auth/reauth | Browser receives new session ID |

An organization may run **multiple rotations concurrently**, yet their impacts on clients, Authorization Servers, APIs, and users **differ**.

### 3.1. Two Questions Not to Conflate

- **“Can the old refresh token still obtain new tokens?”** → Authorization Server/refresh rotation.
- **“Do already-issued access tokens still permit calling APIs?”** → Resource Server/introspection/revocation/authorization.

These two questions can have **opposite answers at the exact same moment**.

## 4. Why Are Refresh Tokens Critical Protection Targets?

Access tokens are designed to be relatively short-lived, whereas refresh tokens let clients **keep obtaining new access tokens** over a longer span. If a refresh token is stolen and usable as a bearer token, an attacker can try extending access.

Rotation produces an **anomaly signal if the same refresh token is presented more than once**, provided the server stores and tracks lineage:

~~~text
Without rotation:
  RT-X -> AT-1
  RT-X -> AT-2
  RT-X -> AT-3
  Anyone holding RT-X can keep refreshing within its lifetime.

With rotation:
  RT-1 -> AT-1 + RT-2  (RT-1 becomes invalid)
  RT-2 -> AT-2 + RT-3  (RT-2 becomes invalid)
  RT-1 reappears -> REUSE SIGNAL / REJECT / DEFENSE POLICY
~~~

**Do not claim rotation stops all token theft.** If an attacker steals the **current refresh token and uses it before the legitimate client**, the attacker receives the successor. When the real client later sends the old token, the server detects reuse and can block the family, yet cannot automatically identify which party is the attacker. Rotation is thus a **detection/abuse-window-reduction control** needing secure storage, sender constraints, auditing, and revocation.

## 5. Basic Refresh Token Rotation Model

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Legitimate client
    participant AS as Authorization Server
    participant STORE as Token family store
    participant API as Resource Server
    participant SEC as Security monitoring

    C->>AS: Refresh request using RT-1
    AS->>STORE: Check RT-1 ACTIVE + grant, client, family
    STORE-->>AS: Valid, generation=1
    AS->>STORE: Atomically: RT-1 USED; create RT-2 ACTIVE
    STORE-->>AS: Commit succeeded
    AS-->>C: AT-2 + RT-2
    C->>API: Call API with AT-2
    API->>API: Check token + scope + resource policy
    API-->>C: Response per authorization
    C->>AS: Next refresh using RT-2
    AS->>STORE: Atomically: RT-2 USED; create RT-3 ACTIVE
    AS-->>C: AT-3 + RT-3
    Note over AS,STORE: If RT-1 or RT-2 is re-presented<br/>per policy, log reuse event
    AS-->>SEC: Token reuse signal / revoke event
~~~

**Key conditions:**

1. Client is authenticated/identified appropriately for its **client type** and auth method.
2. Refresh token is bound to **grant/client/subject/session/device context** per design.
3. Server verifies **family state, expiry, revocation, subject eligibility, and client binding**.
4. Only **one request can consume the active token once**.
5. Successor token is generated with adequate entropy and metadata.
6. **Old tokens cannot keep refreshing**, barring narrowly reasoned grace/exception mechanisms.
7. State mutations are **atomic** so two active branches never fork unintentionally.
8. Security/audits log traceable events **without storing verbatim tokens**.

### 5.1. Rotation Is Not Enabled on Every Client

Not every Authorization Server issues refresh tokens for all OAuth flows, and some apps use **sender-constrained refresh tokens** or other strategies depending on risk/capabilities. **Verify your IdP/Authorization Server's contract** rather than assuming every response returns a new `refresh_token`.

## 6. Token Family: A Successor Chain, Not Independent Tokens

A token family groups refresh tokens descended from a single grant/session:

~~~text
Family F-77 (client: mobile-app, subject: P-2048, device: D-5)
  RT-1 [USED]
    └─ RT-2 [USED]
         └─ RT-3 [ACTIVE]
              └─ RT-4 [NOT YET ISSUED]

A new RT is issued on each valid refresh.
Normally, only one current token is considered
ACTIVE at a time along a linear rotation chain.
~~~

Logical fields typically needed:

| Logical Field | Meaning |
|---|---|
| `familyId` | Groups successor tokens under one grant |
| `tokenId` | Internal ID; not the raw refresh token |
| `parentTokenId` | Predecessor → successor link |
| `generation` | Version/generation within the family |
| `clientId` | Client permitted to refresh |
| `subjectId` | Person or entity bound to grant |
| `sessionId`/`deviceId` | Isolates sessions/devices per architecture |
| `issuedAt`/`expiresAt` | Issuance and expiration timestamps |
| `usedAt` | Timestamp of valid consumption |
| `status` | `ACTIVE`, `USED`, `REVOKED`, `EXPIRED`... |
| `familyRevokedAt` | Timestamp entire family was invalidated |
| `reasonCode` | `REUSE_DETECTED`, `LEAVER`, `USER_LOGOUT`... |

**One family does not necessarily equal every session of one user.** A user may sign in on two devices, each with its own grant/family. Revoking one family logs out only that device; **revoking all** requires policy and lookup across subject/client.

### 6.1. Grant Provenance Matters

Families should link back to authorizing sources: client registration, consent/grant, authentication event, and policy. If a Mover loses access to project A, grants tied to A may need revocation or narrowing; an ACTIVE token family never proves project A rights remain valid.

## 7. How Does Replay/Reuse Detection Work?

Example valid sequence:

~~~text
09:00:00  RT-A ACTIVE
09:05:00  Client refreshes RT-A -> RT-B ACTIVE; RT-A USED
09:20:00  Client refreshes RT-B -> RT-C ACTIVE; RT-B USED
~~~

Subsequently, a request presents `RT-A`:

- Server confirms the token belonged to the family yet is already **USED**.
- Server **issues no new tokens from `RT-A`**.
- Logs `REFRESH_TOKEN_REUSE_DETECTED` or equivalent.
- Per policy, may **revoke the entire family**, force reauthentication, alert user/security, or assess device risk.
- Audit logs **token reference/family/client/session**, timestamp, and IP/device signals if permitted and needed.

### 7.1. Reuse Detection Is More Than `invalid_grant`

An OAuth `invalid_grant` response can stem from many causes:

- Token never existed or malformed.
- Token expired.
- Token revoked after logout/Leaver.
- Token belongs to another client.
- Token already USED, signaling replay.
- Grant no longer eligible per policy.

**Do not treat every `invalid_grant` as token theft.** Classify internal causes for security triage while avoiding external error payloads that leak detailed token state to attackers.

### 7.2. You Cannot Always Tell Which Party Is the Attacker

If both the real client and an attacker present the same refresh token, the server knows **reuse occurred** yet often **cannot prove which request was legitimate**. IP/User-Agent aid investigation, not conclusive proof—especially behind NATs, VPNs, and mobile carriers.

## 8. When Must the Entire Token Family Be Revoked?

Secure designs typically employ **family invalidation** upon suspicious reuse, because the current successor may now sit in attacker hands.

~~~text
RT-1 was used to mint RT-2.
RT-1 reappears.

Cannot assume:
  "RT-2 is definitely still with the legitimate client."

Possible response:
  REVOKE FAMILY F
  -> block all further refreshes in this family
  -> require reauthentication to establish a new grant
  -> emit security event
~~~

### 8.1. Family Revoke vs. Subject-Wide Revoke

| Scope | Impact | When Used |
|---|---|---|
| **Single refresh token** | Blocks specific token | Token already USED/expired |
| **Single family/session** | Stops further refreshes for that session/device | Reuse or single-device logout |
| **All families of a client** | Logs out client across devices/sessions | Client credential/registration compromise |
| **All grants/sessions of subject** | Blocks identity-wide access | Leaver/severe compromise per policy |
| **All tokens signed by leaked key** | Requires broad trust incident response | Signing-key compromise; separate IR |

Do not trigger an **enterprise-wide logout** just because a client sent a duplicate request on one family; yet **do not downgrade response** when signs point to broad compromise.

### 8.2. Post-Family-Revoke Client Behavior

Clients must **stop retrying the old token**, wipe invalid state, and route users back through authentication/authorization flows. Apps should handle draft preservation, session recovery, and clean messaging rather than looping refresh calls infinitely.

## 9. Race Conditions: Two Requests Presenting One Refresh Token

Multiple components inside an app can trigger refreshes:

- Two browser tabs noticing the access token is about to expire simultaneously.
- Two HTTP calls in a mobile app receiving 401 together.
- Two worker processes sharing one credential store.
- Browser background timer and foreground request refreshing simultaneously.
- Load balancers/retries duplicating requests.
- Network timeouts causing clients to resend old requests.

Example:

~~~text
RT-9 ACTIVE

Tab A: POST /token using RT-9
Tab B: POST /token using RT-9 nearly simultaneously

Server:
  A wins -> RT-10 ACTIVE, RT-9 USED.
  B loses -> RT-9 already USED -> reuse/invalid_grant.

If B overwrites A's token state with stale values:
  Client loses RT-10, and the next refresh cycle fails.
~~~

### 9.1. Server Side Must Enforce Atomicity

If both requests read `RT-9 ACTIVE` before updating, **they must never create two ACTIVE successors** unintentionally. Use transactions/CAS/unique constraints or equivalent synchronization.

### 9.2. Client Side Needs Singleflight

**Singleflight** coalesces concurrent refresh calls within one process/client context so **only one refresh executes**, while other callers await its outcome:

~~~text
Request A sees AT expired -> starts refreshing RT-9
Request B sees AT expired -> awaits A's promise
Request C sees AT expired -> awaits A's promise

Refresh A succeeds:
  AT-10, RT-10 stored safely
  A, B, C use AT-10 for new requests
~~~

**In-process JavaScript singleflight alone does not coordinate multiple tabs, service workers, multiple servers, or two devices.** Design state ownership and synchronization appropriate to your architecture.

## 10. Retries, Lost Responses, and “Token Used Yet Client Never Received New One”

A tricky failure mode:

1. Client sends `RT-7`.
2. Authorization Server **commits rotation**: `RT-7 USED`, `RT-8 ACTIVE`.
3. Response carrying `RT-8` drops on the network.
4. Client still holds only `RT-7`.
5. Client retries `RT-7` and triggers reuse/`invalid_grant`.

This is not necessarily an attack. Yet **the server cannot casually accept `RT-7` again**, as attackers could exploit that window.

### 10.1. Design Options and Trade-Offs

| Option | Benefit | Risk / Conditions |
|---|---|---|
| **Fail closed, reauthenticate** | Simple, never allows old tokens | Network drops can log users out |
| **Client singleflight + bounded retry policy** | Eliminates client-origin duplicates | Does not solve committed-but-lost responses |
| **Cross-tab/process refresh coordination** | Reduces local races | Must manage ownership, storage, and failures |
| **Tightly bounded server grace/overlap** | Softens closely timed collisions | Opens replay windows if misdesigned |
| **Strictly bound idempotent refresh recovery** | Can return exact result to valid retry | Requires proving retry isn't an attacker; complex storage/expiry/consistency |
| **Sender-constrained refresh token** | Stolen token string harder to reuse elsewhere | Needs private key protection and implementation support |

**There is no universal safe “30-second grace period” trick.** Any grace mechanism must define **how to distinguish legitimate retries, whether successors are re-returned, replay caps, and abuse responses**, grounded in the threat model.

### 10.2. Retries Must Understand OAuth Errors

Stop resending the same refresh token infinitely upon explicit `invalid_grant`. Clients should break the loop, clear invalid grant state, and prompt reauthentication or follow policy. Retrying network/5xx errors must account for the fact that **the server may already have committed rotation**.

## 11. Atomic Rotation at the Authorization Server

The server must guarantee **a single state transition** from current token to successor token.

Transaction model:

~~~text
Input: RT-old
  -> compute token lookup/hash; verify client, family, expiry, grant
  -> lock / compare-and-set current generation
  -> confirm RT-old == ACTIVE current token
  -> generate unpredictable RT-new
  -> mark RT-old USED
  -> persist RT-new ACTIVE with parent and family
  -> commit in same transaction
  -> respond AT-new + RT-new

If commit fails:
  Never return tokens lacking consistent state.

If RT-old already USED:
  Mint no successor from old token.
  Classify replay/duplicate per policy.
~~~

### 11.1. Invariants to Test

1. **A USED token must never continue minting access tokens.**
2. **Along a linear rotation branch, never allow two concurrent ACTIVE successors against policy.**
3. **If a family is REVOKED, every token in it is rejected on refresh.**
4. **New tokens bind to exact client/grant/subject and permitted scopes.**
5. **Expired/unknown/client-mismatched tokens cannot spawn new families.**
6. **Concurrent requests have no race path turning an old token ACTIVE again.**
7. **Responses never report success if state updates failed.**
8. **Logs contain zero raw refresh tokens or secrets.**

### 11.2. Database Design Must Account for Multi-Region

If token services span multiple regions, one request may hit region A while another hits B. Reading unsynchronized replicas lets both view a token as ACTIVE. Require **consistent write sources, locks/CAS, sticky routing with guarantees, or split-brain-proof protocols**, not TTL caches alone.

## 12. Server Pseudocode Illustrating One-Time Rotation

The following illustrates **business logic steps**, not production code:

~~~python
def rotate_refresh_token(raw_refresh_token, authenticated_client, now, store):
    # raw_refresh_token stays strictly in necessary memory.
    # Never log, never place raw tokens in exceptions/tracing.
    lookup_id = store.lookup_reference(raw_refresh_token)

    with store.transaction_for_token(lookup_id) as tx:
        token = tx.get_token_for_update(lookup_id)

        if token is None:
            return {"error": "invalid_grant"}

        if token.client_id != authenticated_client.client_id:
            tx.audit("CLIENT_BINDING_MISMATCH", token.reference)
            return {"error": "invalid_grant"}

        family = tx.get_family_for_update(token.family_id)

        if family.revoked or token.expires_at <= now:
            return {"error": "invalid_grant"}

        if token.state != "ACTIVE":
            tx.audit("REFRESH_TOKEN_REUSE_SIGNAL", token.reference)
            tx.revoke_family_if_policy_requires(family, "REUSE_DETECTED")
            return {"error": "invalid_grant"}

        if not tx.subject_and_grant_currently_eligible(token):
            tx.revoke_family(family, "GRANT_OR_SUBJECT_INELIGIBLE")
            return {"error": "invalid_grant"}

        successor = tx.create_secure_successor(
            family_id=family.id,
            parent_id=token.id,
            client_id=token.client_id,
            now=now,
        )

        tx.mark_used(token.id, used_at=now)
        tx.set_current_token(family.id, successor.id)
        tx.commit()

    # In real implementations, access tokens also need issuance policies,
    # scope/audience/session checks, and appropriate transaction boundaries.
    return {
        "access_token": "AT_NEW_PLACEHOLDER",
        "refresh_token": successor.one_time_response_value,
        "token_type": "Bearer",
        "expires_in": 600,
    }
~~~

**Important:** This is **educational pseudocode**. Real storage schemas, crypto, transaction APIs, idempotency, key management, token formatting/entropy, rate limiting, and error consistency are omitted. Never copy it as a production Authorization Server.

### 12.1. How Should Servers Store Tokens?

For high-entropy **opaque** refresh tokens, servers can store **protected hashed/lookup values** instead of plaintext; hashing and indexing must match architecture and verification needs. When issuing a new token, **return its value securely once during issuance**; never retain plaintext arbitrarily for debugging.

If refresh tokens are JWTs, even after checking signatures/`exp`, **rotation still needs state** to track whether a token was USED/revoked and identify families. **JWT signatures alone cannot detect reuse properly.**

## 13. Client Side: Singleflight and Atomic Storage of New Tokens

Clients can break if an **older response arrives after a newer response** and overwrites token state.

Logical model example:

~~~javascript
// Pseudocode: coalesces refreshes within a single process only.
// Do not use verbatim for multi-tab browsers or production.
let inFlightRefresh = null;

async function getFreshAccessToken() {
  if (hasUsableAccessToken()) {
    return readAccessTokenFromSecureStore();
  }

  if (!inFlightRefresh) {
    inFlightRefresh = refreshThroughTrustedTokenHandler()
      .then(async (result) => {
        // Token handler must validate response, protect storage,
        // and update AT/RT as one consistent mutation.
        await persistTokenPairAtomically(result);
        return result.accessToken;
      })
      .finally(() => {
        inFlightRefresh = null;
      });
  }

  return inFlightRefresh;
}
~~~

**Limitations:** This covers one process only. It does not solve multi-tab, service workers, dual backend workers, crashes mid-save, browser JS leaks, or server replay detection. Storage must match **client type, threat model, and platform**.

### 13.1. Practical Considerations

- **Never send the same old RT from concurrent requests** inside the same client context.
- Persist **AT and RT successors as one consistent state version** where possible.
- Keep refresh tokens out of logs, error reports, analytics, and query strings.
- On storage write failures post-refresh, define clear recovery/reauth flows.
- Never silently replay old tokens after `invalid_grant`.
- Prevent **refresh storms** when hundreds of requests hit 401 together.
- Do not assume every 401/403 means “refresh token expired”; 403 may be an **RBAC/ABAC authorization DENY**.

## 14. Refresh Token TTL: Absolute Lifetime vs. Inactivity Lifetime

**Rotating on each use** does not bound how long a refresh grant can live. Two distinct limits are often needed:

- **Absolute refresh token/grant lifetime:** Hard ceiling beyond which the family cannot persist regardless of refreshes.
- **Inactivity expiration:** Grant/family expires if the client performs no valid refresh/activity within the configured window.

Example:

~~~text
Family createdAt:        Dec 01 08:00
Absolute grant expiry:   Dec 31 08:00
Inactivity limit:        7 days (hypothetical)

Dec 01: RT-1 -> RT-2
Dec 02: RT-2 -> RT-3
Dec 20: RT-3 presented after 18 days of silence
        -> Rejected if inactivity policy expired.

Even with daily refreshes:
  Dec 31: absolute grant expiry still triggers
          if policy enforces a hard stop.
~~~

Numbers are illustrative only, **not mandatory limits**. Providers may implement sliding expiration, absolute bounds, or both. Systems must verify real contracts and configs.

### 14.1. Mistake: Resetting Absolute Expiry on Every Rotation

If every refresh sets `grantExpiresAt = now + 30 days`, a grant can **survive forever** despite policies intending a hard cap. Separate **refresh token instance TTL** from **family/grant absolute lifetime**.

## 15. Unexpired Access Tokens After Refresh-Token Reuse

Consider this timeline:

~~~text
10:00: RT-1 -> AT-1 + RT-2
10:01: Reuse of RT-1 -> reuse detected -> family REVOKED
10:02: AT-1 still has exp until 10:10

If API only checks JWT signature/exp/audience:
  AT-1 may stay accepted until 10:10.

If policy demands immediate blocking:
  Revocation/status enforcement or other controls are needed
  at Authorization Server/Resource Server/PEP.
~~~

**Closing a refresh token family does not instantly expire issued access tokens.** Systems can combine **short access token TTLs, token introspection, revocation lists/token versions, subject state checks, proof-of-possession**, or matching controls to hit risk windows.

### 15.1. Revocation Latency Must Be Designed

A low-sensitivity reporting viewer and a production admin API may demand different **revocation latencies**. Define your organization's maximum tolerable lag and **measure at Resource Servers**, not just Authorization Servers.

## 16. Token Revocation and Grant/Session State

Rotation must integrate with **revocation** on signals like:

- User logs out on a device.
- User chooses “log out all devices.”
- Suspicious refresh token reuse.
- User/contractor **Leaver**.
- User **Mover** invalidates old grant scopes.
- Client registration revoked or credential exposed.
- Security detects account takeover or device compromise.
- Access review decides REVOKE.
- Consent/permission withdrawn.
- Workload decommissioned.

### 16.1. Layers That Must Align on State

| Component | Responsibility |
|---|---|
| **Authorization Server** | Issues no new tokens from revoked grants/families |
| **IdP/session service** | Handles sessions/reauth per supported scope |
| **Resource Server/PEP** | Denies out-of-policy actions on existing access tokens |
| **IAM/IGA** | Propagates JML/role/review events, manages desired access |
| **SCIM/target apps** | Updates accounts/roles where supported |
| **PAM/PIM** | Revokes elevated grants/eligible roles and inspects target sessions |
| **Audit/monitoring** | Logs decisions, effects, errors, and unverified states |

**A “Revoke refresh token” button in a UI does not prove every token, local session, and direct ACL across all apps lost effect.**

## 17. OIDC, SSO, and Refresh-Token Rotation

In an OIDC system, an application may:

1. Use Authorization Code flow with PKCE where appropriate.
2. Receive tokens from the Authorization Server after user authentication.
3. Maintain an independent app session.
4. Use refresh tokens, if issued, to request new access tokens per policy.
5. Replace old tokens in storage whenever refresh rotation is active.
6. Execute proper reauthentication upon reuse or grant revocation.

**Refresh-token families and IdP SSO sessions are not necessarily the same object.** Revoking a refresh family may send the client back to the OIDC authorization flow, yet the IdP might still hold an active SSO session and skip password prompts depending on `max_age`, `prompt`, `auth_time`, and policy.

### 17.1. Rotation Is Not a Fresh MFA Check

Obtaining a new access token via refresh token **does not mean the user just passed MFA**. For sensitive operations, apps must verify **authentication freshness/assurance** and require reauthentication/step-up when needed.

### 17.2. Refresh Tokens Differ from ID Tokens

An expired ID token `exp` does not mean “the refresh token was reused.” Never implement rotation by sending ID tokens to call the token endpoint or APIs.

## 18. Browser Clients: Where Should Refresh Tokens Live?

Browsers carry a unique threat model: JavaScript can be compromised via **XSS or supply-chain dependencies**, and multiple tabs run concurrently.

Architectures to evaluate:

| Architecture | Implementation | Trade-Offs |
|---|---|---|
| **Backend for Frontend (BFF)** | Backend holds refresh tokens; browser uses protected session cookies | Keeps RTs out of JS, yet backend/sessions/CSRF need hardening |
| **Server-rendered app** | Server keeps grants/refresh tokens in controlled storage | Requires server session management, encryption, and revocation |
| **Browser public client with RT** | Browser holds tokens per capabilities and AS policy | Higher XSS/storage and multi-tab risks; needs rotation/sender constraints |
| **No RTs issued to browsers** | Relies on sessions/BFF/reauth and supported flows | May require more frequent reauthentication |

### 18.1. Cookies Are Not Automatically Safe

A BFF can use `HttpOnly`, `Secure`, and appropriate `SameSite` cookies to restrict JS reads, yet still needs:

- Proper CSRF defenses.
- High-entropy session IDs with idle/absolute caps.
- Server-side logout and grant revocation.
- Minimal cookie/domain scope.
- Session fixation/hijacking protections.
- Backend token store and log protection.

### 18.2. LocalStorage Is Not a Secret Vault

If refresh tokens sit in `localStorage` or JS runtime memory, **XSS can read or invoke tokens** depending on the attack. Rotation curbs some stale reuse yet never replaces XSS prevention, CSP, dependency review, or choosing a BFF.

## 19. Mobile/Native Clients and Secure Storage

Native apps often need longer sessions and offline support. When issued refresh tokens:

- Use platform secure storage matching the threat model.
- Keep RTs out of logs, unprotected backups, or analytics.
- Guard refresh flows across app foreground/background transitions.
- Synchronize token state across concurrent requests in the same process.
- Handle crashes/network drops and `invalid_grant` cleanly.
- Separate grants/families per device when supported by the server.
- Let users/security revoke single devices or all devices.
- Never treat self-asserted device IDs as proof of possession.
- Consider sender-constrained tokens where supported.
- Define session locks/reauth for sensitive data.

### 19.1. Device Binding Requires Real Trust

A client-supplied string `deviceId=phone123` does not prove requests actually came from that phone. **Sender-constrained tokens** require cryptographic key bindings or protocol-level possession proofs, not arbitrary headers.

## 20. Token Rotation and Sender-Constrained Tokens

A **sender-constrained token** binds token usage to **proof of possession of a client key or cryptographic material**. For example, OAuth architectures may use **mTLS-bound tokens** or **DPoP** when supported by platforms.

- With **bearer tokens**, anyone holding the string can attempt to use it absent other limits.
- With **sender-constrained tokens**, presenting the token alone **is insufficient**; recipients must also validate the corresponding proof of possession.
- **Refresh token rotation** makes reusing old tokens detectable.
- Sender constraints can **combine** with rotation to lower risk if a token string leaks alone.

### 20.1. Sender Constraints Are Not Magic

If an attacker compromises the device/runtime or steals the private key, they can still generate valid proofs within that compromised boundary. Ensure:

- Secure key management.
- Protocol validation of issuer, audience, proof, timestamps/`jti`/nonces/replay.
- Real support across both Authorization Server and Resource Server.
- Rotation/revocation when credentials/devices are compromised.
- Impact handling when keys are lost, apps reinstalled, or devices swapped.

**Never add a `DPoP` header alone and call the token sender-constrained.** All protocol verification steps must be enforced.


## 21. Rotation Differs from Rotating OAuth Client Secrets or API Keys

**Client secret rotation** swaps **the credential a client uses to authenticate to the Authorization Server**. It differs from **refresh token rotation**, which replaces the token sustaining an already-issued grant.

Example:

~~~text
OAuth client: billing-integration
Current client credential: SECRET-v1
Current refresh token: RT-25
Active access token: AT-101

Rotate client secret:
  SECRET-v1 -> SECRET-v2
  Does NOT automatically revoke RT-25/AT-101 immediately.

Rotate refresh token:
  RT-25 -> RT-26
  Does NOT automatically invalidate SECRET-v1.

Revoke access grant:
  RT family revoked
  APIs may still accept AT-101 until
  token expiry/status enforcement takes effect.
~~~

### 21.1. Safe Client Credential Rotation Workflow

1. Register secret/key replacement and owner per policy.
2. Generate **new credential** securely; never copy plaintext into tickets.
3. If the target permits **dual-credential overlap**, configure a bounded cutover window.
4. Update workloads/BFF/CI/CD from secret stores or new key references.
5. Test authentication with the new credential and verify scoped access.
6. Revoke the old credential **at the Authorization Server/target**, not just deleting config lines.
7. Verify the old credential is rejected.
8. Inspect issued access/refresh tokens and surviving rights.
9. Record audits, owners, expiry, and partial-failure handling.

If a client secret **leaked**, emergency steps beat routine rotation: fast revocation, evaluating issued tokens, and blocking targets if policy requires.

### 21.2. Do Not Use API Keys for Everything

API keys are credentials in many systems, **not synonymous with OAuth refresh tokens**. You cannot blindly apply OAuth family/reuse detection to an API key meant for repeated normal calls. For API keys, issue a new key, migrate clients, revoke the old key, limit scopes, and monitor usage.

## 22. JWT Signing-Key Rotation and JWKS Rollover Are Separate Processes

An IdP/Authorization Server can sign JWTs with a private key and publish **public keys** via JWKS for clients/Resource Servers to verify. **Signing-key rotation** swaps the issuer's signing key, not refresh tokens.

### 22.1. Controlled Signing-Key Rollover

~~~mermaid
flowchart TD
    A["Issuer signs with key-old<br/>JWKS holds public key-old"] --> B["Generate key-new securely<br/>Private key stays secret"]
    B --> C["Publish public key-new in JWKS<br/>while keeping public key-old"]
    C --> D["Verify consumers can read<br/>and cache key-new"]
    D --> E["Issuer begins signing new JWTs<br/>with key-new/kid=new"]
    E --> F["Keep validating<br/>valid JWTs signed by key-old"]
    F --> G["After TTL + clock skew + cache policy<br/>and consumer checks"]
    G --> H["Retire old verification key<br/>with audit + monitoring"]
~~~

These steps illustrate a **normal rollover**; responding to a **compromised private signing key** is far more urgent and may force revoking/restricting old JWTs before `exp`.

### 22.2. Details to Verify

- **`kid`** helps recipients pick a verification key; it is not self-authorizing trust.
- Public keys in JWKS must never contain **private keys**.
- APIs must pin **allowed issuers, audiences, and algorithms**, never trusting JWT headers to dictate algorithms.
- Handle **JWKS caching**, refreshing on unknown `kid` per policy while avoiding unstable network loops.
- Retain old public keys long enough to verify **unexpired tokens** during normal rollovers.
- Never keep old keys forever once trust ends.
- Monitor token verification failure rates, key lookup errors, and latency.
- Have safe rollbacks if `key-new` misbehaves, yet **never “roll back trust”** to a compromised `key-old`.

### 22.3. Token Families and JWT Keys Are Independent Layers

A JWT access token signed with `key-new` can still be rejected because of **subject Leaver or RBAC deny**. A reused refresh token must still be caught even if the Authorization Server just rotated its signing key.

**Changing `kid` does not replace refresh-token reuse detection.**

## 23. Scope, Audience, and Grants During Rotation

When using a refresh token for a new access token, the server must never **broaden rights** just because the client asked.

Checks required:

- **Client:** Which client was issued the RT, and is its auth/binding valid?
- **Subject:** Is the human/workload still eligible?
- **Grant:** Does consent/authorization still stand?
- **Scope:** Are requested rights within granted bounds and current policy?
- **Audience/resource:** Does the new token target the intended API rather than another system?
- **Tenant/project:** Do privileges still match current assignments?
- **Risk:** Any security hold, SoD conflict, or anomalous behavior?
- **Freshness:** Do sensitive actions require fresh reauthentication instead of refresh?
- **Lifetime:** Would the new token exceed the absolute grant/session cap?

### 23.1. Rotation Does Not Automatically Update Roles

If an employee Moves from Sales to Finance, issuing `RT-2` from `RT-1` **does not automatically reconcile all roles**. Depending on design, the Authorization Server may issue narrowed scopes per policy, require re-authorization, or revoke the old grant.

### 23.2. Avoid Overbroad Privileges When Tokens Lack Granular Scopes

A token with `role=reader` fails to stop cross-tenant access if the API **skips resource tenant checks**. RBAC/ABAC/PBAC at the Resource Server must ensure resource actions genuinely fit **desired access**.

## 24. Non-Human Accounts and OAuth Client Credentials

In machine-to-machine (M2M), many clients use the **OAuth Client Credentials grant** to acquire access tokens by authenticating themselves, usually **needing no refresh token**: upon access token expiry, workloads fetch new access tokens via valid client authentication.

~~~mermaid
sequenceDiagram
    autonumber
    participant W as Workload / Service Account
    participant AS as Authorization Server
    participant API as Resource Server
    participant I as IAM / Service catalog
    W->>AS: Client authentication + token request
    AS->>I: Check client, workload, allowed scope
    I-->>AS: Eligible + policy-bound grants
    AS-->>W: Access token with TTL/scope/audience
    W->>API: API call with access token
    API->>API: Validate issuer, audience, time, access
    API-->>W: Response
    Note over W,AS: Token expires -> obtain new token<br/>via appropriate client authentication
~~~

### 24.1. Four Distinct Workload Rotation Categories

1. **Access token issuance/renewal:** Fetching a new token when the old one expires or nears expiry.
2. **Client credential rotation:** Swapping secrets/private keys/certificates if used.
3. **Workload identity trust/key management:** Updating platform certificates or trust configs when needed.
4. **OAuth refresh token rotation:** **Applies only if refresh tokens genuinely exist** and the provider/flow supports them.

**Never fabricate dummy refresh tokens for Client Credentials just to reuse mobile-login code.**

### 24.2. Workload Owners Are Also Part of the Lifecycle

A service principal needs a technical owner, purpose, tenant, environment, allowed audience, credential reference, and review deadline/trigger. **Auto-expiring tokens do not remove unused role assignments or retired principals.**

## 25. Token Rotation for PAM/PIM Privileged Access

A privileged session might involve:

- Cloud admin console cookies/sessions.
- OAuth access/refresh tokens in admin clients.
- PIM/JIT activation tokens.
- PAM session handles or credential checkouts.
- Temporary cloud CLI credentials.
- Long-lived DB/SSH sessions.

**Not all of these need or support OAuth refresh token rotation.** Yet they share one goal: **bounding duration and reusability of elevated privileges**.

Example:

~~~text
20:00  Engineer opens emergency/PIM grant until 20:30
20:05  Admin client receives AT-1, RT-1
20:15  RT-1 -> AT-2, RT-2
20:30  JIT grant expires
20:32  Client attempts to refresh RT-2?

Safe expectation:
  Authorization Server must check JIT/grant eligibility,
  not just "is RT-2 still ACTIVE".
  Resource Server/target must block privileged actions
  past policy cutoff, even if tokens/sessions remain unexpired.
~~~

### 25.1. Activation Timeouts Differ from Rotation

If `RT-2` stays unexpired after the JIT grant expires, the server must still refuse issuing ungrounded privileged scopes. Rotation **never extends activation TTLs**.

### 25.2. Break-Glass and Emergency Operations

Emergency sessions may require fallback auth/credentials when IdP/PAM fails. Yet privileged refresh families/tokens must never linger indefinitely post-incident. Execute **revocation, session termination, logging/alerts, and post-reviews** aligned with resilience.

## 26. Joiner: Issuing Tokens Aligned with Initial Accounts and Rights

In **Joiner**, organizations verify the person, create accounts, and assign task-appropriate roles:

- HR/VMS confirms **identity/engagement/`effectiveAt`**.
- IAM/IGA grants baseline roles from approved catalogs.
- IdP/Authorization Server issues tokens/grants only to eligible subjects/clients.
- Clients store tokens safely and rotate when refresh tokens apply.
- APIs/PEPs enforce scope, tenant, and resource beyond token signatures.
- Onboarding/test accounts stay isolated; never reuse a predecessor's credentials.
- Token families link clearly to grant sources and issuance timestamps, bound to sessions/clients/devices as needed.

**Never issue operational privilege tokens before the start date** merely because the Joiner account was pre-staged. If policy allows pre-start setup, isolate **onboarding access** from production business privileges.

## 27. Mover: Changed Privileges Cannot Wait for Rotation to “Self-Heal”

When employees switch roles, departments, projects, or locations, old access tokens can retain prior claims/scopes, and refresh token families may remain ACTIVE.

Example:

~~~text
Before Mover:
  P-2048: sales.export@tenant-A
  AT-1: scope=sales.export

After Mover:
  P-2048: finance.read@project-B
  sales.export must be revoked per policy.

If client uses RT-2 to mint AT-3:
  Never automatically grant sales.export simply because
  RT-2 has status ACTIVE.
~~~

### 27.1. Coordinated Workflow

1. HR/VMS emits **Mover event** with identity and effective timestamp.
2. IAM/IGA recomputes **desired access** for the new role.
3. Withdraw old roles/groups/direct ACLs and evaluate grants tied to the prior role.
4. Authorization Server decides whether to **revoke token family, trim scopes, or force re-authorization** per policy.
5. Resource Servers enforce current permissions across tenants/resources/actions.
6. Verify whether issued access tokens/sessions retain any old-privilege window.
7. Reconcile new rights supporting legitimate duties.
8. Audit and read back, monitoring sync errors/regrants.

**A fresh refresh token does not prove privileges updated**; only target permission checks or corresponding enforcement evidence confirm that.

### 27.2. Dual Engagements and Multiple Token Families

A contractor working on projects A and B may hold separate grants/families. If A concludes while B stays valid, **revoke A's grant and related privileges** without necessarily killing all of B's sessions unless policy mandates it.

## 28. Leaver: Event-Driven Revocation Instead of Waiting for RT Expiry

**Leaver** illustrates most clearly why **token rotation alone falls short**. When employment/engagement ends, organizations must cut access by the policy deadline rather than letting refresh tokens keep rotating toward absolute expiry.

~~~mermaid
flowchart TD
    H["HR/VMS<br/>Leaver event + effectiveAt"] --> I["IAM/IGA<br/>Canonical subject + engagements"]
    I --> AS["Authorization Server<br/>Revoke grants/token families"]
    I --> IDP["IdP / SSO<br/>Disable auth + revoke sessions"]
    I --> SCIM["SCIM/API/Directory<br/>Remove role, group, local account"]
    I --> PAM["PAM/PIM<br/>Revoke elevated grants/sessions"]
    AS --> R["Resource Servers / PEP<br/>Enforce state & deny actions"]
    IDP --> R
    SCIM --> R
    PAM --> R
    R --> V["Readback/negative tests<br/>Effective access"]
    V --> Q{"Matches desired state<br/>per policy?"}
    Q -->|Yes| C["Verified closure + audit"]
    Q -->|No / Unknown| E["Exception / owner / mitigation"]
    E --> R
~~~

### 28.1. Self-Contained Tokens Can Survive Family Revocation

If APIs skip current-state checks and rely purely on `iss`/`aud`/`exp`, pre-Leaver access tokens may stay accepted until `exp`. Strict immediate-cutoff policies require **revocation, authorization state checks, tightly matched token lifetimes, or PEP controls** meeting required timelines.

### 28.2. Do Not Treat `SCIM active=false` as “Logged Out Everywhere”

SCIM updates accounts/roles at supporting targets, yet does not automatically revoke **local sessions, refresh tokens, JWTs, PATs, SSH keys, or direct ACLs**. Workflows need inventory and readback at exact target systems.

### 28.3. Rejoiners Do Not Restore Old Families

Returning staff need fresh verification/eligibility for current duties and brand-new grants/sessions. Never reactivate Leaver-revoked refresh-token families just because an old email or username gets reused.

## 29. Authorization and Revocation Under RBAC/ABAC/PBAC

Token rotation is a **credential-usage control**, whereas RBAC/ABAC/PBAC govern **resource privileges**.

Suppose:

~~~text
Client refreshed successfully:
  AT-new has 10 minutes left
  scope: "reports.read"

Subject post-Mover:
  allowedTenant: tenant-B

Request:
  GET /tenants/tenant-A/reports

Right outcome:
  DENY due to invalid resource/tenant,
  even though AT-new was just issued with a valid signature.
~~~

### 29.1. Stale Claims vs. Authorization State

JWTs carry role/scope snapshots from issuance time. When IAM policies shift, Resource Servers must decide **which claims remain acceptable for the TTL** and **which rights require live state lookups**. No single cache TTL suits every risk tier.

### 29.2. Refreshing Never Elevates Privileges Automatically

Requesting expanded scopes normally requires fresh **authorization/consent/approval** per policy. Never let clients use an RT to “ask for `admin`” beyond the active grant simply by widening `scope` in the request body.

## 30. Detecting and Handling Reuse in Operations

Reuse events require **contextual triage** to catch compromises without logging everyone out due to routine races.

| Signal | What It Might Mean | Next Check |
|---|---|---|
| USED token reappears nearly simultaneously | Two-tab race, retry, or theft | Client version, request correlation, family timeline |
| Reuse from different location/device | Potential token theft | Bindings, device proofs, network risk, identity telemetry |
| Reuse hours/days later | Stale storage, backup restore, or attacker | Device resets, leaked tokens, credential exposure |
| Same client floods `invalid_grant` | Refresh loop or attack | SDK logs, rate limiting, issued family counts |
| Revoked grant keeps attempting refresh | Stale client state or abuse attempt | Revoke reason, source IP, session history |
| JWT/API still works post-reuse revoke | Resource Server skips status checks or token unexpired | Revocation propagation, `exp`, API enforcement |
| Many users fail post-deployment | SDK/backend race or provider config drift | Release ID, feature flags, rollback strategy |
| Refresh carries mismatched client binding | Client misconfiguration or tampering | Client registration, secret/key changes, tampering |
| Token spotted in logs | Credential leak | Secret exposure response, purge/rotation/revocation |

**Never log raw RTs to “make cross-checking easier.”** Use **token references, family IDs, generations, event IDs, client IDs, and subject IDs per privacy policy**.

### 30.1. Suspicious Reuse Response Pattern

1. Server rejects reuse of USED token per policy.
2. Flag the event and family state reliably.
3. Decide whether to revoke the family and alert client/user/security.
4. On signs of broad compromise, evaluate subject/client scope and issued access tokens.
5. Guide the client through controlled reauthentication.
6. Verify whether APIs still accept any privileges post-revocation.
7. Investigate concurrent refreshes, network errors, and storage to prevent recurrence.
8. Measure elapsed time from signal to **verified blocking** per risk tier.

## 31. Illustrative Schema: Token Family and Rotation State

~~~json
{
  "familyId": "FAM-8801",
  "clientId": "mobile-finance-app",
  "subjectId": "P-2048",
  "deviceContextRef": "DEV-REGISTERED-72",
  "grantRef": "GRANT-144",
  "status": "ACTIVE",
  "familyCreatedAt": "2026-12-01T08:00:00+07:00",
  "absoluteExpiresAt": "2027-01-01T08:00:00+07:00",
  "currentTokenRef": "RT-REF-4",
  "currentGeneration": 4,
  "lastRotationAt": "2026-12-05T10:00:00+07:00",
  "tokenInstances": [
    {
      "tokenRef": "RT-REF-3",
      "parentTokenRef": "RT-REF-2",
      "generation": 3,
      "status": "USED",
      "usedAt": "2026-12-05T10:00:00+07:00"
    },
    {
      "tokenRef": "RT-REF-4",
      "parentTokenRef": "RT-REF-3",
      "generation": 4,
      "status": "ACTIVE",
      "usedAt": null
    }
  ],
  "security": {
    "reuseDetected": false,
    "revokedAt": null,
    "revocationReason": null
  }
}
~~~

**Educational data only**, not a standard OAuth or IAM vendor format. `tokenRef` values are **reference IDs**, never usable plaintext tokens. Production records must guard PII, concurrency, retention, transactions, and policy fields.

### 31.1. Never Send Full Lineage to Browsers

Family/`usedAt`/risk telemetry belongs to Authorization Servers and audits. Clients need no full lineage history just to refresh; over-sharing metadata exposes internals or aids attackers.

## 32. Auditable Sample Rotation Policy

~~~yaml
# Educational example, NOT a standard provider config.
policyId: oauth-refresh-rotation-v1
owner: iam-security
humanInteractiveClients:
  refreshTokenRotation: true
  rejectAlreadyUsedRefreshToken: true
  reuseResponse: REVOKE_AFFECTED_FAMILY_AND_REQUIRE_REAUTH
  familyAbsoluteLifetime: POLICY_DEFINED
  inactivityLifetime: POLICY_DEFINED
  concurrentRefreshBehavior: SINGLE_SUCCESSOR
  lostResponseRecovery: REAUTH_IF_NO_SECURE_RECOVERY
  rawTokenLogging: PROHIBITED
  requireScopeAndAudienceValidation: true
browser:
  preferBackendManagedTokenStorageWhereFeasible: true
  requireCsrfAndSessionProtection: true
native:
  requirePlatformAppropriateSecureStorage: true
workloadClients:
  humanRefreshTokenRulesNotAssumed: true
  preferShortLivedAccessTokenAndStrongClientAuthentication: true
  ownerAndCredentialLifecycleRequired: true
revocationTriggers:
  - LEAVER
  - GRANT_WITHDRAWN
  - SECURITY_COMPROMISE
  - REUSE_DETECTED
  - AUTHORIZED_LOGOUT
resourceServers:
  enforceTokenIssuerAudienceAndExpiry: true
  enforceCurrentAuthorizationByRisk: true
  trackRevocationPropagation: true
audit:
  tokenReferencesOnly: true
  recordFamilyAndPolicyVersions: true
  verifyNoResidualAccessWhenRequired: true
~~~

### 32.1. Policy Does Not Replace Implementation

Writing `refreshTokenRotation=true` in YAML **does not make the Authorization Server atomic**. Confirm actual provider support, proper client SDK RT replacement, database concurrency control, and matching Resource Server revocation/authorization.

## 33. Audit Events to Monitor

| Event | Meaning | Key Fields |
|---|---|---|
| **`REFRESH_TOKEN_ISSUED`** | Created initial RT or successor | Family, token ref, client, subject, issuance time |
| **`REFRESH_TOKEN_ROTATED`** | Valid RT consumed and replaced | Parent ref, successor ref, generation, time |
| **`REFRESH_TOKEN_REUSE_DETECTED`** | Used RT re-presented | Family, token ref, classification, client, time |
| **`TOKEN_FAMILY_REVOKED`** | Halted all refreshes in family | Reason, actor/system, time, policy version |
| **`REFRESH_FAILED`** | Refresh failed | Error category, correlation ID, zero raw tokens |
| **`REAUTH_REQUIRED`** | Client needs fresh auth flow | Subject/client/session ref, reason |
| **`ACCESS_TOKEN_ISSUED`** | New AT issued | Token ref, audience, allowed scope, TTL |
| **`CLIENT_CREDENTIAL_ROTATED`** | Client auth material replaced | Client ref, old/new key reference |
| **`SIGNING_KEY_ACTIVATED`** | Issuer switched active signing key | `kid`, key ref, rollout version |
| **`JML_GRANT_REVOKE`** | Mover/Leaver altered eligibility | Event, `effectiveAt`, impacted grants |
| **`RESOURCE_ACCESS_DENIED`** | API rejected action | Subject/client, resource, reason, policy |
| **`REVOCATION_VERIFIED`** | Actual rights removed within scope | Verification method, target, time |
| **`REMEDIATION_EXCEPTION`** | Unable to verify/revoke cleanly | Owner, risk, deadline, mitigating controls |

### 33.1. Sample Event

~~~json
{
  "eventType": "REFRESH_TOKEN_REUSE_DETECTED",
  "eventId": "EVT-2026-1142",
  "time": "2026-12-05T10:00:04+07:00",
  "familyRef": "FAM-8801",
  "tokenRef": "RT-REF-3",
  "clientId": "mobile-finance-app",
  "subjectRef": "P-2048",
  "observedTokenState": "USED",
  "responsePolicy": "REVOKE_FAMILY",
  "familyStatusAfter": "REVOKED",
  "confidence": "REUSE_OBSERVED_ACTOR_UNKNOWN",
  "correlationId": "AUTH-REQ-7719",
  "policyVersion": "oauth-refresh-rotation-v1",
  "rawTokenStored": false
}
~~~

This example **records only observed reuse**, without asserting who the attacker is. `rawTokenStored=false` is an audit objective; it cannot prove zero leaks across other logs/traces unless verified.

## 34. Metrics: What to Track Properly?

| Metric | Goal | Interpretation Caveat |
|---|---|---|
| **Rotation success rate** | Share of valid refreshes succeeding | 100% success does not prove RTs are safe from XSS |
| **Reuse signal count/rate** | Detects reappearing old tokens | Races and network retries are also causes |
| **Family revoke rate** | Measures impact of reuse/security events | Sudden spikes may mean SDK bugs |
| **Unexpected reauthentication rate** | UX/availability post-rotation | Separate security vs. legitimate failures |
| **Lost-response/retry incidents** | Network resilience | Never log tokens to debug |
| **Concurrent refresh collision** | Client/server races | Not automatically an attack |
| **AT issued after grant revoke** | Violations or propagation lag | Verify accurate clock sources |
| **Residual API access after revoke** | Surviving access window | Must measure at Resource Servers |
| **P95 revocation latency** | Time until targets deny | P95 can hide dangerous long-tail gaps |
| **Signing key validation failure** | JWKS/`kid` issues post-rollover | Not always compromise |
| **Client-credential expiry failures** | Missed secret/key rotations | Never justify keeping old keys forever |
| **Orphan grant/family count** | Ownerless grants or ineligible subjects | May need post-JML cleanup |
| **Device-specific revocations** | Accurate per-session/device cuts | Avoid overly broad or overly narrow cuts |
| **Auth retry storms** | Token endpoint overload | Rate limits and client backoff |
| **Audit coverage/retention** | Reliable evidence trail | Do not just count emitted log lines |

### 34.1. The Trap of “High Rotation Success Rate”

A buggy client firing millions of refreshes can still show a high rotation success rate while overloading servers and widening risk. Measure **abnormal refresh counts per session/client**, cache tokens properly, and enforce rate limits.

### 34.2. Security Events Do Not Replace Target Rights

“Family REVOKED” is an **Authorization Server state**. If policy requires blocking APIs prior to `exp`, measure **Resource Server denials/readbacks** separately.

## 35. Runbook When Detecting Reuse or Refresh Storms

1. **Scope it:** Family ID, client, subject, device context, and grant type.
2. **Cross-check token state:** Was RT USED/EXPIRED/REVOKED or presented by the wrong client?
3. **Inspect timing and correlation:** Concurrent requests, network retries, token endpoint errors?
4. **Hold safety invariants:** Never re-open USED tokens casually to improve UX.
5. **Apply family revocation per policy:** If needed, prompt reauthentication and store reason.
6. **Check threat signals:** Credential leaks, device compromise, tokens in logs, unusual IPs.
7. **If compromised:** Trigger security incident response and review issued access tokens/credentials.
8. **Check API remaining access:** Verify Resource Servers blocked actions on time.
9. **Recover client:** Stop refresh loops; guide user to re-authenticate or recover via approved paths.
10. **Fix root cause:** Multi-tab coordination, singleflight, token storage, network recovery, SDK version.
11. **Monitor post-fix:** Reuse rates, login failures, revocation latency, residual accesses.
12. **Audit:** Grounded conclusions; never blame malicious actors when logs only prove duplicates.

### 35.1. If All Users Get Logged Out Simultaneously

Prioritize checking **Authorization Server changes, SDK updates, cache consistency, token family logic, key rollovers, and client deployments**. Never blindly disable replay detection system-wide as a “hotfix” without risk sign-off; shrink blast radius via valid app config rollbacks and incident handling.

## 36. Test Matrix for Token Rotation

| Test Case | Expected Outcome |
|---|---|
| ACTIVE refresh token used first time | Issues new successor; old becomes USED |
| Old token reused | Mints no successor; applies reuse policy |
| Two concurrent refreshes with same RT | Never yields two ACTIVE successors against design |
| Retry after lost response | Does not replay old token against policy; recovery path exists |
| Client A presents Client B's RT | Client binding rejects |
| Token family revoked | Every RT in family cannot refresh |
| Family reaches absolute lifetime | Rotation does not extend past hard cap |
| Grant reaches inactivity lifetime | Refresh denied even if instance expiry looks distant |
| Client holds only access token, no RT | Never simulates RT rotation |
| Mover removes project A privileges | New tokens/Resource Servers block action A |
| Leaver prior to RT/AT expiry | Access blocked per JML policy without waiting for expiry |
| Single-device logout | Exact family/device revoked per design |
| Logout all | In-scope families revoked |
| OIDC SSO session alive, RT revoked | Client traverses auth flow per freshness policy |
| Multi-tab browser refresh | Singleflight/coordination curbs collisions |
| Mobile app background/foreground race | Storage stays consistent; new RT never overwritten |
| BFF session logout | Backend revokes grant and cookies/sessions in scope |
| Replay across datacenter regions | Atomicity/consistency prevents split token branches |
| New token minted yet DB commit fails | No orphaned usable successor created |
| 401/403 from API due to missing role | Client does not loop refresh infinitely to “get rights” |
| JWKS holds old/new keys | Unexpired old JWTs verify cleanly in normal rollover |
| Old signing key dropped too soon | Test catches verification failures |
| Compromised signing key | Incident path acts faster than routine rollover |
| Client secret rotated while AT unexpired | Correctly isolates credential vs. token lifecycles |
| Workload Client Credentials | Requests AT via client auth; no RT unless flow issues one |
| Revoke event hits connector/target outage | Holds exception and measures target readback |
| Access token leaked in logs | Incident response; logs never treated as token stores |
| Client/payload sends `scope=admin` | Server never widens rights beyond grant |
| Concurrent subject state update | Leaver/security deny wins over stale refresh |

### 36.1. Negative Tests Must Not Cause Harm

Use privilege-check endpoints, test environments, server state inspections, and read-only requests designed to deny. Avoid testing `delete`/`export` on real production data just to prove a token lost permissions. Record **timestamp, token reference, resource, expected/observed decision, and policy version**.

## 37. Practical Scenarios

### 37.1. Scenario A — Two Browser Tabs Refreshing Together

**Context:** A browser has two CRM tabs open. `AT-1` expires almost simultaneously; both tabs send `RT-1`. The Authorization Server processes Tab A first, making Tab B look like reuse.

**Mistake:** Disabling rotation or letting USED RTs refresh freely for long windows.

**Resolution:**

1. Inspect token family timeline and request correlation.
2. Adopt a BFF or multi-tab coordination suited to architecture.
3. Persist new token pairs atomically.
4. If the family was revoked per policy, reauthenticate cleanly.
5. Test races, reloads, and long-idle tabs.
6. Track reuse false positives without dropping protections.

**Lesson:** **Client concurrency is part of rotation design**, not solely the Authorization Server's burden.

### 37.2. Scenario B — Lost Rotation Response

**Context:** Mobile app sends `RT-8`; server creates `RT-9`, yet the response drops. Mobile retries `RT-8` and gets `invalid_grant`.

**Resolution:** Distinguish transport failures from definitive token responses; never mint from old RTs against policy. Design safe recovery or reauthentication. Verify retry/backoff limits and ensure UI messaging avoids wiping important unsaved drafts.

**Lesson:** **Server commit and client response receipt are two distinct events.**

### 37.3. Scenario C — Attacker Uses RT Before Legitimate Client

**Context:** A refresh token leaks via unprotected logs. An attacker uses it to obtain the successor. The real client later sends the old token and the server spots reuse.

**Resolution:**

1. Revoke the family per policy, stopping further refreshes.
2. Evaluate existing access tokens and how quickly Resource Servers can revoke them.
3. Investigate log leak sources without putting raw tokens into tickets.
4. Force user reauthentication over a trusted channel.
5. Record security event, impact window, and actual target access.
6. Remediate log sanitization and secret permissions.

**Lesson:** Rotation **detects family conflict**, yet cannot automatically identify who holds the successor.

### 37.4. Scenario D — Unexpired Token Post-Leaver

**Context:** A contractor's contract ends at 18:00. IGA revokes the refresh-token family and SCIM disables the user. A previously signed JWT access token still has `exp` at 18:45, and the API keeps allowing exports.

**Resolution:** Determine the exact cutoff milestone; check token status/authorization state at the Resource Server, tighten token TTLs, or enforce PEP blocks where feasible. Never announce “Leaver complete” from family REVOKED status alone.

**Lesson:** **Refresh-token revocation does not automatically revoke issued bearer access tokens.**

### 37.5. Scenario E — Mover Retains Old Scopes in New Tokens

**Context:** An transfers Sales → Finance, yet the Authorization Server keeps using a cached grant to mint `AT-new` containing `customer.export` whenever refresh tokens rotate.

**Resolution:** Audit grant provenance, sync desired access, invalidate caches, enforce API ABAC, and check direct ACLs. Revoke or narrow the grant and verify the API denies old-tenant exports.

**Lesson:** **A brand-new token does not guarantee accurate new privileges.**

### 37.6. Scenario F — Client Secret Rotated While Workload Forgotten

**Context:** Team rotates the client secret in the IdP. A nightly integration still holds the old secret and fails once the old key is revoked.

**Resolution:** Inventory dependencies, roll out new credentials, run positive tests on client authentication and negative tests on old secrets, and assess whether a bounded overlap is needed. Never leave the old secret active indefinitely just to dodge outages.

**Lesson:** **Client credential rotation updates trust between client and issuer**, distinct from RT rotation.

### 37.7. Scenario G — Signing-Key Rollover Causes Mass API Errors

**Context:** Authorization Server switches `kid` and signs new JWTs with the new key before Resource Servers refresh their JWKS caches. APIs return 401 even for valid sessions.

**Resolution:** Publish the new public key ahead of time, verify JWKS refresh behavior, check cache TTLs, and retain the old public key as needed during normal rollovers. If the old key was compromised, follow incident protocols prioritizing rapid trust removal.

**Lesson:** **JWT signing-key rotation requires controlled overlap; it is unrelated to RT families.**

### 37.8. Scenario H — Workload Issued Unnecessary Refresh Tokens

**Context:** A batch job uses Client Credentials with a protected client secret, yet the team builds a long-lived “refresh-token cache” to cut token endpoint calls.

**Resolution:** Verify whether the flow/provider even issues RTs; if not, stop simulating them. Use TTL-bounded access tokens, controlled caching/re-issuance, strong client auth, owners, and rate limits. Consider managed identity or workload federation to avoid long-lived secrets.

**Lesson:** **Do not force human token patterns onto NHAs inappropriately.**

### 37.9. Scenario I — User Logs Out of Phone Yet Tablet Stays Active

**Context:** A user holds two independent mobile sessions. On phone logout, the team considers revoking all subject refresh tokens for simplicity, logging out the tablet too.

**Resolution:** Scope families per device/session; align revocation scope with user intent and risk. For account compromise or “log out all devices,” broad revocation is warranted and audited.

**Lesson:** **Family scope dictates revocation blast radius.**

### 37.10. Scenario J — Elevating to Admin by Widening `scope` on Refresh

**Context:** A client holding `reports.read` sends a refresh request with `scope=reports.read admin`. The token endpoint trusts the requested `scope` string and mints an admin AT.

**Mistake:** Confusing requested scopes with granted scopes.

**Resolution:** Authorization Server verifies previously granted scopes and current policies; never elevate rights on refresh without proper authorization/approval. Resource Servers verify roles and target resources.

**Lesson:** **Rotation is not a privilege escalation path.**

### 37.11. Scenario K — Token Family Splits Across Multi-Region

**Context:** Two Authorization Server regions read the active RT from unsynchronized replicas and each issues a separate ACTIVE successor.

**Resolution:** Audit database consistency, transaction boundaries, CAS/locks, and routing/quorum design. Test concurrent cross-region refreshes and partition conditions; never trust cache TTLs alone for atomicity.

**Lesson:** **One-time use must be proven under real concurrency**, not just single-server runs.

## 38. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating RT rotation as changing `exp` | No real replay detection | One-time successors and family state |
| Issuing new RT while old RT stays usable forever | Attacker mints endless tokens | Invalidate old per policy and check reuse |
| Logging raw RTs | Severe credential leak | Token references + secret redaction |
| Assuming reuse = definitely hacker | Misguided triage, false positives | Distinguish race/retry vs. compromise with evidence |
| Letting `invalid_grant` retry infinitely | Refresh storms, repeated family locks | Break loop and reauthenticate |
| Ignoring multi-tab races | Self-inflicted reuse events | BFF, coordination, singleflight |
| Locking client only without atomic server | Can mint dual successors | Server CAS/transactions |
| Rotation resetting absolute lifetime | Grants live forever | Independent hard family expiry |
| Equating RT revoke with revoking all ATs | Residual API access | RS/PEP revocation per policy |
| Assuming new tokens hold accurate rights | Overgrants post-Mover | Re-evaluate scopes/tenants/resources |
| Waiting for token expiry on Leaver | Out-of-policy access persists | Event-driven revocation and readback |
| Giving every M2M workload an RT | Unnecessary credentials and risk | Proper Client Credentials/managed identity |
| Mixing client secret rotation and RT rotation | Unclear which keys/tokens remain | Manage two separate lifecycles |
| Deleting old JWKS key immediately | Valid JWTs rejected | Key rollover/cache planning |
| Keeping compromised signing key | Trust exposure | Dedicated incident response |
| Letting `kid` dictate trust | Key confusion | Pin issuer/alg/trust policies |
| Marking CLOSED while APIs still Permit | False reporting | Target effective-access readback |
| Sharing one family across all users/devices | Overly broad revocations | Scope cleanly per device/session |
| Leaving owners/expiries unmanaged | Orphaned tokens/grants | Inventories, reviews, JML triggers |
| Disabling reuse detection to help UX | Blind to token theft | Fix client races and recovery |

## 39. Self-Check Questions

**Question 1.** How does refresh-token rotation differ from access token expiration?

**Hint:** Rotation consumes the current RT and issues a successor RT, invalidating the old RT; AT `exp` is how long APIs accept a specific AT.

**Question 2.** Does a USED RT reappearing prove an attacker sent the request?

**Hint:** No; it could be retries, dropped packets, or dual tabs. Still, it remains a security signal needing protective policy.

**Question 3.** Why store `familyId` and `generation`?

**Hint:** To track lineage, locate the current token, detect reuse, and revoke the exact scope.

**Question 4.** Two concurrent refreshes on the same RT cause the server to mint two ACTIVE successors. What failed?

**Hint:** Missing atomicity/concurrency control, breaking the one-time-use guarantee.

**Question 5.** Server commits RT-1 → RT-2 yet the response drops. Can the client freely retry RT-1?

**Hint:** No. Retries can look like replay; use secure recovery or reauthentication per design.

**Question 6.** Does revoking a family immediately invalidate old JWT access tokens?

**Hint:** Not necessarily; depends on Resource Server status checks and token expiry.

**Question 7.** An app uses SSO via IdP and its RT family is revoked. Must the user immediately type their password?

**Hint:** Not always; the IdP may still hold an SSO session. Freshness/reauth policy decides.

**Question 8.** A Mover lost Sales rights, yet the new token still carries `sales.export`. Why?

**Hint:** Grants/caches/policies stayed out of sync or the server skipped scope re-evaluation. Rotation does not fix permissions by itself.

**Question 9.** Contractor Leaver: SCIM disabled user and RT family revoked. Is that enough proof all APIs are blocked?

**Hint:** Not yet; verify ATs/local sessions/ACLs/PEPs/Resource Servers and run readbacks.

**Question 10.** Must OAuth Client Credentials services use refresh-token rotation?

**Hint:** No; they typically fetch new access tokens via client authentication and often lack RTs.

**Question 11.** Does rotating an OAuth client secret automatically reject already-issued ATs?

**Hint:** Not by default; client credentials and access tokens follow separate lifecycles.

**Question 12.** JWKS contains both old and new public keys during rollover. Is that always misconfigured?

**Hint:** No; overlap is often necessary to validate unexpired old tokens during normal rollovers.

**Question 13.** Is a JWT's `kid` the authority deciding which keys are trusted?

**Hint:** No; it is merely a lookup hint inside a trusted context. Issuer/alg/keys must be pinned and validated properly.

**Question 14.** Why do mobile apps need singleflight and secure storage?

**Hint:** To minimize duplicate refreshes, stop overwriting successor tokens, and shield RTs from theft.

**Question 15.** If rotation success rate is high yet `ReuseDetected` spikes, what should you do?

**Hint:** Check SDK races/refresh storms, backend bugs, token theft, and signal triage; never reflexively turn off protections.

**Question 16.** What outcome proves residual access is resolved post-revocation?

**Hint:** Evidence that Resource Servers/targets reject actions outside valid scope, not merely Authorization Server dashboard status.

## 40. Token Rotation Design Checklist

- [ ] **Classification:** Separated access tokens, refresh tokens, ID tokens, sessions, client secrets, API keys, and signing keys?
- [ ] **Grants/flows:** Which clients actually receive refresh tokens? Do Client Credentials need RTs?
- [ ] **Client binding:** Can RTs only be used by the right client/subject/grant per policy?
- [ ] **Storage:** Are tokens protected and kept out of logs, URLs, analytics, and source control?
- [ ] **One-time use:** Can RTs no longer be reused after a valid refresh?
- [ ] **Families:** Tracked parent/generation/current status and family ID where rotation applies?
- [ ] **Entropy:** Are successors/token secrets generated with adequate randomness and protected?
- [ ] **Atomicity:** Do concurrent refreshes never spawn dual ACTIVE successors against policy?
- [ ] **Server invariants:** Never mint from EXPIRED/REVOKED/USED tokens?
- [ ] **Client singleflight:** Does the SDK coalesce concurrent refreshes per process?
- [ ] **Multi-tab/process:** Is coordination solved at the right boundary?
- [ ] **Retries:** Safe runbook for lost responses; never loop `invalid_grant` infinitely?
- [ ] **Reuse:** Signals, responses, family revocation, and audits without logging raw tokens?
- [ ] **Scope:** Does reuse revoke the right family/device/client/subject by risk?
- [ ] **Sender constraints:** Evaluated DPoP/mTLS/strong client auth where supported?
- [ ] **Absolute lifetime:** Does rotation never extend grants past hard caps?
- [ ] **Inactivity:** Enforced inactivity limits and abnormal refresh-storm caps?
- [ ] **Access tokens:** Issuer/audience/expiry/scope checks and API policies enforced?
- [ ] **Revocation:** When a family is revoked, is the surviving AT window evaluated?
- [ ] **OIDC/SSO:** RT families, ID tokens, IdP sessions, and reauth freshness separated?
- [ ] **Browsers:** BFF/server-managed RTs or hardened public-client storage per threat model?
- [ ] **Mobile:** Secure storage and crash/concurrency recovery handled?
- [ ] **Workloads:** Principals have owners, purposes, credential lifecycles without mimicking human sessions?
- [ ] **Client secrets:** Credential rotation covers rollout, expiry, negative tests, and token impact reviews?
- [ ] **JWT signing keys:** JWKS rollover enforces overlap/cache/`kid`/issuer/alg rules?
- [ ] **Privileged:** PAM/PIM/JIT expiry enforced at targets, not just token timeouts?
- [ ] **Joiner:** Grants/tokens respect `effectiveAt` and baseline roles?
- [ ] **Mover:** Old roles, stale scopes/tenants, and stale claims handled?
- [ ] **Leaver:** Never waits for RT/AT expiry when policy requires event-driven blocking?
- [ ] **SCIM:** User disable never mistaken for automatic revocation of all tokens/sessions?
- [ ] **RBAC/ABAC:** Resource Servers check current actions/resources/tenants?
- [ ] **Auditing:** Events for rotation, reuse, family revoke, issuance, and verification?
- [ ] **Monitoring:** Track reuse rates, auth errors, refresh storms, and revoke latency?
- [ ] **Concurrency testing:** Cross-tab, cross-region, retry, and lost-response tests executed?
- [ ] **Risk response:** Distinguishes benign races from compromise using evidence?
- [ ] **Exceptions:** Unrevoked paths carry owners, risk, deadlines, and compensating controls?
- [ ] **Readback:** Effective privileges checked post-grant-revoke, including safe negative tests?
- [ ] **Regrants:** Sync/automation blocked from re-granting revoked access?
- [ ] **Privacy:** No raw tokens/secrets retained in incident evidence or analytics?
- [ ] **End goal:** Token rotation protects refresh grants while coordinating with IAM so **zero unauthorized privileges linger**?

## 41. Conclusion

**Token rotation** is a vital control across the token/credential lifecycle, particularly **OAuth refresh token rotation**: the active token mints a successor, the old token is barred from reuse, and the system detects **reuse/replay** via **token families**. Doing this safely requires **reliable state, atomic updates, exact client/grant binding, expirations, and reuse policies** on the Authorization Server, alongside **secure storage, reduced concurrent refreshes, and clean network recovery** on clients.

**Never equate refresh-token rotation with access-token expiration, API key/client secret rotation, or JWT signing-key rollover.** Each protects a distinct trust boundary. Rotation can surface signs of leaked tokens, yet **cannot identify the attacker, update RBAC/ABAC, revoke issued JWT access tokens everywhere, or replace reauthentication when risk demands it**.

Across **Joiner–Mover–Leaver**, Token rotation must tie into **eligibility, authorization grants, sessions, IdP/SSO, SCIM, PAM/PIM, service/workload identities, auditing, and Resource Servers**. Once privileges lose their basis via Mover/Leaver or security events, **revoking the right tokens/grants/sessions and verifying target actions are Denied per policy** matters far more than merely seeing a token “rotated” cleanly.

**A compliant token rotation system does more than issue a fresh RT on every refresh; it detects reuse, caps abuse, recovers cleanly for legitimate clients, and proves disallowed privileges are genuinely blocked.**
