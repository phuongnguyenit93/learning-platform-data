# Token Rotation: Replacing Refresh Tokens After Each Use

Token rotation is a technique that replaces a refresh token with a new refresh token after each successful refresh. The authorization server marks the old token as used and issues the next token within the same token family. If the old token reappears, the server can detect potential credential copying and revoke the entire family according to policy.

Rotation is especially important for browser-based public clients because a refresh token is a high-value credential: anyone holding it can request new access tokens. If a refresh token is stolen, rotation and reuse detection help limit long-term usage and detect reuse of old tokens. However, rotation must be designed alongside concurrency handling, network errors, logout, browser storage, and session lifecycles; otherwise, legitimate clients themselves can trigger reuse scenarios.

This lesson belongs to the **Browser token security** chapter, following the **Token rotation** topic within **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY**: analyzing security boundaries between the browser, origin, cookies, and web applications to understand Same-Origin Policy, CORS, and isolation mechanisms; practicing XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, and security headers, and verifying real-world behavior.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why refresh token rotation replaces the old token after each use.
2. Distinguish between access token rotation, refresh token rotation, and signing-key rotation.
3. Describe token families, one-time use, and reuse detection.
4. Design server-side refresh token storage and atomic update workflows.
5. Handle race conditions across multiple requests, tabs, or devices.
6. Analyze cases where the server rotated the token but the response was lost.
7. Compare rotation with sender-constrained refresh tokens such as DPoP.
8. Evaluate XSS, CSRF, and browser storage risks for refresh tokens.
9. Design logout, revocation, expiration, and responses when reuse is detected.
10. Test successful rotation, old token reuse, concurrent refreshes, and network errors.

## 2. Why Is Token Rotation Needed?

Refresh tokens typically live longer than access tokens and are used to request new access tokens without requiring users to log in again every time an access token expires. Therefore, a refresh token is a high-value target if exposed.

If a refresh token can be reused repeatedly throughout its entire lifetime, an attacker who obtains a copy can keep exchanging it for new access tokens. It is difficult for the server to distinguish the legitimate user from someone using a copy when both present the same bearer credential.

Rotation changes credential state after every refresh:

- The client sends the current refresh token.
- The authorization server verifies the token and grant conditions.
- The server marks the current token as consumed.
- The server issues the next refresh token.
- The client replaces the old copy with the new token.
- If the old token reappears, the server recognizes an invalid usage attempt.

Rotation turns a refresh token into a single-use credential within a continuous chain. This mechanism helps detect replay, though it does not by itself prevent a thief from using the token before the legitimate owner.

### Bearer Refresh Tokens Are Possession-Based Credentials

A bearer refresh token does not prove the sender's identity. The server knows the request contains an issued token, not whether the sender is the original browser or someone who copied the token.

Therefore, you must combine:

- Sufficiently high token entropy and secure storage.
- Rotation and reuse detection.
- Lifetime, client, scope, and resource restrictions.
- Revocation per grant/session/device.
- Sender constraints when supported by the system.
- Addressing XSS and credential leakage channels.

## 3. Distinguishing Three Types of Rotation

The term "rotation" can refer to different types of credentials:

| Type | Replaced Component | Purpose |
| --- | --- | --- |
| Access token renewal/rotation | Old access token is replaced by a new access token | Keep access tokens short-lived and update permissions/lifetimes. |
| Refresh token rotation | Current refresh token is replaced by the next refresh token | Detect reuse and limit the lifecycle of long-lived credentials. |
| Signing-key rotation | JWT signing key is replaced by a new key | Reduce key usage duration and support key management. |

In this lesson, **token rotation** focuses on refresh token rotation in OAuth 2.0/browser authentication. Rotating JWT signing keys is a separate process; renewing an access token does not automatically mean the refresh token was also rotated.

### Access Tokens and Refresh Tokens Have Different Lifecycles

| Characteristic | Access Token | Refresh Token |
| --- | --- | --- |
| Purpose | Call resource APIs | Request new access tokens |
| Sent to | Resource server | Authorization server/token endpoint |
| Lifetime | Usually shorter | Usually longer, yet must be bounded |
| Rotation | Can be reissued on each refresh | Replaces the old token after each successful refresh |
| Risk when exposed | API access within the token's scope/audience and lifetime | Can request multiple new access tokens until expired/revoked/reuse detected |

Do not send refresh tokens to resource APIs. Do not use ID tokens in place of access tokens or refresh tokens.

## 4. Token Families and Rotation Chains

A token family is the group of refresh tokens generated from the same authorization grant/session. Each successful refresh creates the next token in that family.

Example:

```mermaid
flowchart LR
    A["RT-1<br/>active"] -->|"refresh"| B["RT-1<br/>consumed"]
    B --> C["RT-2<br/>active"]
    C -->|"refresh"| D["RT-2<br/>consumed"]
    D --> E["RT-3<br/>active"]
    E -->|"refresh"| F["RT-3<br/>consumed"]
    F --> G["RT-4<br/>active"]
    B -. "RT-1 reappears" .-> H["Reuse detected"]
    H --> I["Revoke token family"]
```

Once RT-1 has been consumed to create RT-2, another request using RT-1 is no longer a valid refresh. If the server detects an old token being reused, the server can revoke RT-2, RT-3, and the related token family per policy.

### Attributes That Should Be Managed

A refresh token/family record may need:

| Attribute | Meaning |
| --- | --- |
| token_id | Internal record identifier. |
| token_hash | Hash of the secret refresh token for lookup without storing raw tokens. |
| family_id | Groups tokens belonging to the same grant/session. |
| subject_id | User or authorized subject. |
| client_id | OAuth client that received the grant. |
| issued_at / expires_at | Issuance and expiration timestamps. |
| consumed_at | Timestamp when the token was used to rotate. |
| replaced_by | Record ID of the next token if present. |
| revoked_at / revoke_reason | Revocation status and reason. |
| scope / resource | Permitted scope per grant. |
| sender_key_thumbprint | Key thumbprint if the token is sender-constrained. |

Specific fields depend on the system. Do not store raw refresh tokens in the database if a hash can be stored securely and the raw token returned only once upon issuance.

### Why Store Hashes?

A refresh token should be a high-entropy random string, for instance generated from a CSPRNG with at least 256 bits of randomness. The server stores a hash of the token so that if a read-only database backup is exposed, an attacker does not immediately obtain usable credentials.

Because the token has high entropy and randomness, an appropriate cryptographic hash like SHA-256 can be used for lookup; slow password hashing like Argon2 is unnecessary to prevent brute-forcing a 256-bit secret. A pepper/HMAC managed outside the database can be added per the threat model.

Do not generate tokens using Math.random(), timestamps, user IDs, or predictable strings. Do not use a simple hash of low-entropy data as a refresh token.

## 5. Refresh Token Rotation Flow

Basic flow:

```mermaid
sequenceDiagram
    participant C as Browser Client
    participant AS as Authorization Server
    participant DB as Token Store
    participant API as Resource API
    C->>API: Request with access token
    API-->>C: 401 expired token
    C->>AS: Token request with refresh token RT-1
    AS->>DB: Look up hash of RT-1
    DB-->>AS: RT-1 active, family F
    AS->>DB: Consume RT-1 and create RT-2
    DB-->>AS: Commit rotation
    AS-->>C: New access token + RT-2
    C->>API: Safely retry request with new access token
    API-->>C: Resource response
```

The server only returns the next token after the rotation state update commits successfully. The client must replace the old refresh token with the new refresh token before making the next refresh attempt.

### Verification Steps at the Token Endpoint

1. Verify the client/grant is authorized to refresh.
2. Look up the token by hash and confirm the token exists.
3. Verify the token is not expired, not revoked, and not consumed.
4. Verify the family/session is not revoked.
5. Verify client binding, subject, scope/resource, and sender constraints if present.
6. Perform an atomic update: consume the old token, create the new token, and link the two records.
7. Issue a new access token per policy.
8. Return the next refresh token over TLS without writing tokens to logs/caches.

If any condition fails, do not issue new tokens.

## 6. One-Time Use and Reuse Detection

### One-Time Use

An active refresh token can only be consumed successfully once. Once rotation completes, the old token must transition to a consumed/replaced state and must not be reused to create another token branch.

The server must not process it like this:

1. Read the old token and see it is still active.
2. Create a new token.
3. Afterward mark the old token as used.

Two concurrent requests could both read the token as active and create two successors. The update must be locked or use a conditional update/transaction so only one request wins.

### Reuse Detection

If an already-consumed token is presented again, the server detects reuse. With bearer refresh token rotation, this is a signal that the token may have been copied or the client resent an old request.

Common responses:

- Revoke the active token family.
- Invalidate descendant refresh tokens of the replayed token.
- Record a security event with family ID, client ID, subject, and timestamp.
- Do not log the raw refresh token.
- Require the user to re-authenticate per policy.
- Possibly revoke related sessions/authorization grants.

### Reuse Detection Does Not Conclusively Identify the Attacker

An old token can reappear due to:

- An attacker using a stolen copy.
- Two tabs refreshing the same token concurrently.
- A client retrying after failing to receive a response.
- Browser restoring old state or a suspended tab.
- Synchronization bugs across multiple authorization server instances.

The server cannot rely solely on a single reuse event to know for certain which party is the legitimate owner. Reuse is a strong security signal warranting investigation, yet the client system must minimize legitimate reuse cases caused by races/network errors.

## 7. Atomic Server-Side Rotation Updates

Rotation must ensure only one request can consume the current token. Use transactions, row locks, or conditional updates in a datastore with atomic semantics.

### Transaction Pseudocode

The example below describes logic without tying to a specific database library:

```text
BEGIN TRANSACTION

1. Find refresh-token record by hash(token).
2. Lock the related record/family.
3. Check token is active, unexpired, and family is not revoked.
4. Verify client, grant, and sender binding.
5. If token is already consumed:
     mark family revoked due to reuse;
     record security event;
     COMMIT;
     return invalid_grant error.
6. Generate a new random refresh token.
7. Store hash of new token in the same family.
8. Mark old token consumed and replaced_by = new token.
9. Update last_used_at / family expiry per policy.

COMMIT

Return new access token and new raw refresh token to client.
```

Do not send a success response before the transaction commits. If the transaction rolls back, the old token must remain in its prior state and there must be no inaccessible active successor.

### Conditional Update

One implementation approach is updating the record only if it is still active:

```sql
UPDATE refresh_tokens
SET consumed_at = CURRENT_TIMESTAMP
WHERE token_hash = :token_hash
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP;
```

Check the number of updated rows. Only the request that updates exactly one row may proceed to create a successor within the same transaction. If zero rows are updated, the token is no longer valid or was already used.

This is illustrative SQL; syntax and isolation level must be adapted to the database. Creating the successor, updating replaced_by, checking the family, and consuming the old token must all happen within the same transaction.

### Two Concurrent Requests

Suppose tab A and tab B both send RT-1:

- One transaction consumes RT-1 successfully and creates RT-2.
- The other transaction sees RT-1 is already consumed.
- The server does not create an independent RT-3 from RT-1.
- Under a strict reuse policy, the second use may cause the family to be revoked.

This is why the client needs to ensure a single refresh authority for the same session and avoid sending parallel refreshes.

## 8. Race Conditions in the Browser

An SPA can fire multiple API requests almost simultaneously. If all receive 401 and independently trigger a refresh, multiple requests will send the current refresh token together.

### Single-Flight Within One Runtime

Within the same tab, a token manager can share one refresh promise:

```js
let refreshInFlight = null;

async function refreshOnce() {
  if (!refreshInFlight) {
    refreshInFlight = performRefresh()
      .finally(() => {
        refreshInFlight = null;
      });
  }

  return refreshInFlight;
}
```

All requests in the tab await the same result instead of sending multiple token requests. Once the refresh finishes, the token manager updates the new access token and refresh token once.

### Multiple Tabs on the Same Origin

Single-flight within one tab does not coordinate with other tabs. If two tabs hold the same refresh token, they can create a race:

```mermaid
sequenceDiagram
    participant A as Tab A
    participant B as Tab B
    participant AS as Authorization Server
    A->>AS: Refresh RT-1
    B->>AS: Refresh RT-1
    AS-->>A: RT-2
    AS-->>B: invalid_grant / reuse detected
    Note over AS: Strict reuse policy may revoke the family
```

Approaches to handle this:

- Use a BFF to centralize refresh tokens on the server and lock by session/family.
- Use a central token manager such as a SharedWorker if appropriate for browser support and architecture.
- Coordinate refreshes across tabs using the Web Locks API or a coordination mechanism; waiting tabs must read the new state from a securely designed shared source.
- Use BroadcastChannel/storage events only to send "token state changed/refresh completed" signals, not to broadcast raw refresh tokens.

Do not treat BroadcastChannel as a secret store. Same-origin scripts can join the channel if they know its name and have access in the context.

### Do Not Solve Races by Loosening Reuse Indefinitely

A grace period can reduce false positives from races, but simultaneously creates a window for an old token to be replayed. If implementing a grace/idempotent retry window, you must:

- Keep it very short with a clear operational rationale.
- Bind it to the client/session and a unique rotation transaction ID.
- Return the same successor result for a properly identified retry, without creating a new branch.
- Never allow an old token to open a new successor chain.
- Log and monitor reuses within the grace window.

Some systems choose strict reuse detection and require re-login when the refresh outcome is ambiguous. This is a trade-off between security and user experience; choose explicitly in the threat model.

## 9. Response Lost After Server Already Rotated

A tricky scenario:

1. Client sends RT-1.
2. Server consumes RT-1, creates RT-2, and commits.
3. Server sends response containing RT-2.
4. Network drops before the client receives the response.
5. Client still only knows RT-1.
6. Client retries RT-1.

The server sees RT-1 is already consumed. If strict reuse detection is applied, the server may revoke the family even though the retry came from the legitimate client.

### How to Handle It

- Do not automatically retry indefinitely using the old refresh token.
- If the client does not know whether rotation succeeded, handle it per the designed recovery policy.
- A rotation transaction ID/idempotency mechanism bound to the client/session can be used so the server recognizes an exact retry of the same operation; this mechanism must prevent someone with a stolen token from creating arbitrary successors.
- Some systems allow a very short grace window; understand that it reduces reuse detection sensitivity during that window.
- If the outcome cannot be safely determined, requiring re-authentication is the cleanest option.

There is no way for the client to tell from a network error alone whether the server committed. This is a distributed transaction problem between the browser and the authorization server.

## 10. Rotation and Sender-Constrained Refresh Tokens

Rotation makes the old token unusable after a successful refresh. Sender-constrained tokens bind token usage to a specific key or client credential, reducing the value of an individually stolen token copy.

OAuth 2.0 Security Best Current Practice requires public clients to use sender-constrained refresh tokens or refresh token rotation with replay detection according to system capabilities. These two measures can complement each other and are not mutually exclusive.

### DPoP

Demonstrating Proof of Possession (DPoP) uses asymmetric keys so the client generates a proof for requests. Access/refresh tokens can be bound to a public key thumbprint; the server verifies the corresponding proof before accepting the token.

At a high level:

1. The client creates a key pair.
2. The client sends the public key/proof per the DPoP protocol.
3. The authorization server binds the token to the key thumbprint.
4. When using the token, the client generates a DPoP proof for the corresponding HTTP method/URL and timestamp.
5. The server checks the proof, token binding, and replay constraints.

A DPoP proof typically includes claims such as htm (HTTP method), htu (HTTP target URI), iat (creation time), and jti (unique proof ID). When using an access token, the proof may require the ath claim bound to the access token; the authorization server/resource server may require a nonce per policy. The server must check timing, method, URI, thumbprint, and prevent jti reuse within an appropriate window.

### DPoP in the Browser Has Limits

Browsers can keep the private key in Web Crypto with extractable=false in suitable environments. This can make exporting the raw private key harder, but does not completely protect against XSS running in the origin: a malicious script can invoke code that uses the key or make requests directly within the session.

DPoP helps reduce an attacker's ability to use an exfiltrated token on another device without the private key. It does not replace XSS defense, CSP, Trusted Types, token rotation, expiry, or authorization.

### Comparing Rotation and Sender Constraints

| Mechanism | Primary Risk Reduced | Limitations |
| --- | --- | --- |
| Refresh token rotation | Old token reused after being consumed | Thief can use the token before the owner; races can trigger reuse. |
| Reuse detection | Identifies old tokens being re-presented | Cannot conclusively determine which party is the attacker. |
| DPoP/sender constraint | Individually stolen token is hard to use on another client | Active XSS can use the key within the browser. |
| Short access-token lifetime | Limits how long a token accesses APIs | Does not automatically revoke already-issued JWTs immediately. |
| BFF/server-side token storage | Browser does not hold upstream refresh tokens | BFF must protect session cookies and defend against CSRF. |

## 11. Storing Refresh Tokens in the Browser

Rotation does not solve the question of where tokens are stored. If the next token is stored where same-origin JavaScript can read it, XSS can grab the new token after every rotation.

### localStorage

localStorage persists across reloads and is easy to use, yet same-origin JavaScript can read it. Long-lived refresh tokens should not be stored here if a safer architecture exists.

### sessionStorage

sessionStorage is more tied to a tab session than localStorage, yet can still be read by same-origin JavaScript. It does not protect refresh tokens against XSS.

### Memory

Keeping tokens in memory reduces persistent data across reloads, yet runtime XSS can read or use the token. Refresh tokens would need to be reissued after reload per the designed flow.

### HttpOnly Cookie

HttpOnly cookies cannot be read via document.cookie. However, cookies are sent automatically by the browser per domain/path/SameSite and are therefore ambient credentials requiring CSRF protection.

An architecture can place refresh/session credentials in server-managed HttpOnly cookies, but must clearly define the token endpoint, CSRF controls, rotation transactions, and cookie scope. Do not simply move refresh tokens into cookies while ignoring CSRF.

### BFF

With a BFF, the browser holds an HttpOnly session cookie; the BFF keeps refresh tokens in a server-side token store and performs rotation centrally. The BFF can lock refreshes per session/family, reducing multi-tab races and avoiding sending refresh tokens to JavaScript.

The BFF still needs:

- Secure, HttpOnly, and appropriate SameSite cookies.
- CSRF tokens/Origin validation for state-changing requests.
- Session fixation protection and session expiry.
- Server-side encryption/secret management for the token store if needed.
- Revoking the token family upon logout or reuse detection.

## 12. XSS, CSRF, and Security Boundaries

### XSS

XSS running in the application origin can read refresh tokens in Web Storage, IndexedDB, or memory if an access path exists. Even if the token cannot be exported, a malicious script can call the token manager or refresh endpoint using the application's permissions.

Defenses:

- Contextual output encoding and using textContent for text.
- Avoid unnecessary innerHTML/eval/DOM execution sinks.
- Strict CSP, nonces/hashes, and restricted script sources.
- Trusted Types for DOM sinks in supported browsers.
- Control dependencies and third-party scripts.
- Reduce token lifetime and scope.
- Prefer a BFF if the threat model requires refresh tokens to be absent from JavaScript.

### CSRF

If refresh tokens are sent automatically via cookies, an attacker may try to make the browser send requests to the token endpoint. Appropriate SameSite, CSRF tokens or equivalent measures, and Origin/Referer checks per policy are required.

If an SPA sends the refresh token explicitly via Authorization/body attached by JavaScript, the browser does not automatically add bearer refresh tokens to ordinary cross-site forms. However, XSS can still call the endpoint and CORS does not replace CSRF controls for cookie-auth flows.

### CORS

CORS controls whether the browser lets JavaScript read cross-origin responses. It does not authenticate refresh tokens and does not prevent non-browser clients from calling the token endpoint. If the token endpoint supports cross-origin browser clients, configure an exact origin allowlist and allow only required methods/headers.

### Origin and Cookie Scope

Do not set a cookie Domain broader than necessary. With a same-host BFF, host-only cookies help narrow scope. Different subdomains may have different trust levels; do not share refresh/session cookies across all subdomains unless needed.

## 13. Expiry, Inactivity, and Family Limits

Rotation does not mean tokens can live indefinitely. A family needs a lifecycle policy:

- Absolute expiration: maximum time at which the grant/session must end.
- Inactivity expiration: expires after a period of non-use.
- Per-token expiration: each refresh token has its own expiry.
- Session/device revocation: revoke per device or session.
- Grant revocation: revoke all permissions granted to the client.
- Scope/resource constraints: refresh must not expand permissions beyond the grant.

An idle timeout refreshed by legitimate activity can be combined with an absolute lifetime that cannot be extended past a limit. Rotating a token should not automatically extend absolute expiry indefinitely.

### Refresh Must Not Self-Grant Additional Scopes

The authorization server must verify scope/resource against the grant and policy. A client cannot send a broader scope to escalate privileges simply by calling refresh. If new permissions are needed, an appropriate authorization/consent flow must be performed.

## 14. Logout and Revocation

Logout needs to invalidate the refresh token family on the server. Merely deleting the refresh token in the browser does not invalidate a stolen copy.

### Logout Workflow

1. Send a logout/revoke request to the BFF or authorization server per architecture.
2. Server revokes the appropriate family/session/grant.
3. Clear access tokens and refresh tokens from client-side memory/storage.
4. Expire cookies with matching Domain/Path and attributes.
5. Clear session-owned user data/offline caches if policy requires.
6. Reset state across all tabs; broadcast only logout signals, never broadcast tokens.
7. Confirm old tokens cannot refresh and the session is rejected per policy.

If the browser is offline, the client can clear local state immediately but cannot guarantee the server has revoked the token. Display appropriate status and perform revocation when connectivity returns or rely on session TTL/administrative revocation by design.

### Already-Issued Access Tokens

Revoking a refresh token family prevents minting new access tokens, yet already-issued access tokens may remain valid until expiration if the resource server verifies JWTs locally.

If near-immediate access token revocation is required, the system needs additional mechanisms such as introspection, denylists, session/version checks, or short access token lifetimes. Do not claim refresh reuse detection automatically invalidates all already-issued access tokens.

## 15. Handling Reuse Events

When the server detects an old refresh token being reused:

1. Reject the request with an appropriate OAuth error, typically invalid_grant.
2. Revoke the family or related grant per policy.
3. Log a security event without raw tokens.
4. Collect family ID, client ID, subject, device/session metadata, and IP/UA to the extent needed.
5. Notify the client that re-login is required.
6. Assess whether other access tokens/sessions need to be revoked.
7. Monitor reuse frequency to detect attacks or synchronization bugs.

### What Should and Should Not Be Logged

Should log:

- Event types such as refresh_success, reuse_detected, family_revoked.
- Internal token record ID/family ID.
- Client ID and subject ID per policy.
- Timestamp and correlation ID.
- Sender binding verification result.

Should not log:

- Raw refresh tokens.
- Authorization headers.
- Full token responses.
- Passwords, recovery codes, or unnecessary PII.

### Do Not Expose Sensitive Reasons to the Client

The client usually only needs to know the refresh credential is no longer valid and re-login is required. Details of reuse detection, family mapping, and device info belong in controlled security logs.

## 16. Inspecting Rotation with DevTools

DevTools helps observe token endpoint requests, responses, and where the application stores state. Tokens are secrets; use only dummy tokens or lab accounts and do not save HAR files containing real credentials.

### Network Panel

Open DevTools → **Network**:

- Filter requests to the token endpoint.
- Confirm grant_type is refresh_token if the flow uses the OAuth refresh grant.
- Check that the response includes a new access token and next refresh token when the server issues rotation.
- Compare old/new dummy tokens in the lab environment to confirm the value changes.
- Confirm token requests use HTTPS.
- Check that token responses have Cache-Control: no-store and Pragma: no-cache.
- Confirm Authorization headers/bodies are not written to logs.

Do not copy real tokens into documentation or screenshots. If evidence is needed, only record that the token changed by comparing hashes/dummy values in the lab.

### Application Panel

Inspect Local Storage, Session Storage, IndexedDB, and Cookies:

- Is the refresh token in JavaScript-accessible storage?
- Does a BFF leave only an HttpOnly session cookie in the browser?
- Do cookies have Secure, HttpOnly, SameSite, and the right scope?
- Are there sensitive tokens or responses in Cache Storage/service workers?

Do not print entire storage contents to the Console.

### Sources and Console

Review:

- Are there multiple places calling the refresh endpoint?
- Is there single-flight within the same runtime?
- Is there tab coordination when sharing a refresh credential?
- Are there automatic retries with the old token after network errors?
- Are Authorization headers or token responses logged?
- Are there XSS sinks or unnecessary third-party scripts?

## 17. Practice: Testing Refresh Token Rotation

Practice on a lab or staging authorization server you control. Use dummy accounts, refresh tokens, and resource APIs. Never replay production tokens or run race/flood tests against real systems.

### 17.1. Prepare a Lab Token Family

Create an authorization grant for a lab client and issue:

- Access token AT-1 with a short lifetime.
- Refresh token RT-1.
- Assumed Family ID F-100.

The server stores the hash of RT-1 with an active status. Do not store raw RT-1 in logs/databases.

### 17.2. Perform a Valid Refresh

Send a token request:

```http
POST /oauth/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&client_id=browser-spa-lab&refresh_token=RT-1
```

Expected:

1. Server verifies RT-1 is active and belongs to a valid grant.
2. Server consumes RT-1 and creates RT-2 in one transaction.
3. Server returns a new access token and RT-2.
4. Client replaces RT-1 with RT-2.
5. RT-1 is no longer active.

Illustrative response:

```json
{
  "access_token": "AT-2",
  "token_type": "Bearer",
  "expires_in": 300,
  "refresh_token": "RT-2"
}
```

Real responses must include Cache-Control: no-store and Pragma: no-cache. Token values here are dummy data only.

### 17.3. Attempt to Reuse RT-1

After RT-1 has been rotated, resend RT-1 in the lab.

Expected under strict reuse policy:

- Server detects the token is already consumed.
- Server rejects the request with invalid_grant.
- Server revokes family F-100 and active RT-2.
- Security event reuse_detected is logged without raw tokens.
- Client must re-authenticate.

### 17.4. Test Two Concurrent Refreshes

Create a new family F-200 with RT-A. From two tabs or two lab requests, send RT-A nearly simultaneously.

Expected:

- Server transaction guarantees only one request consumes RT-A.
- Two active successors are not created from the same token.
- The remaining request is handled per reuse/race policy.
- Client-side coordination prevents this situation in normal flows.

Repeat with a BFF using per-session locks to compare.

### 17.5. Simulate a Lost Response

In the lab, have the server commit rotation RT-B → RT-C while simulating a dropped response before the client receives RT-C. Observe that the client still holds RT-B.

Test recovery policies:

- Strict policy: retrying RT-B triggers reuse detection and revokes the family.
- Grace/idempotent policy: accepts only a retry of the exact identified transaction, within a bounded window and from the same client/session.

Note the trade-off: a grace window improves recovery but opens an additional replay opportunity. Never deploy a grace period without binding and auditing.

### 17.6. Test Multiple Tabs

Open two tabs of the same lab SPA:

1. Allow both to request refreshes.
2. Trigger multiple 401 API responses close together.
3. Observe the number of refresh requests.
4. Enable single-flight in each tab and confirm it only reduces requests within that tab.
5. Test a tab coordination mechanism or move refresh authority to a BFF.
6. Confirm raw refresh tokens are not sent over BroadcastChannel/storage events.

### 17.7. Test Logout/Revocation

1. Refresh RT-3 into RT-4.
2. Log out and ask the server to revoke the family.
3. Clear client state and expire cookies if any.
4. Attempt to refresh with RT-4.
5. Confirm the server rejects it.
6. If access token AT-4 is a locally verified JWT, check whether the resource API keeps accepting it until expiry; note additional revocation mechanisms if required by the system.

### 17.8. Evidence to Save

| Evidence | What to Confirm |
| --- | --- |
| Successful rotation | Old RT consumed, new RT active. |
| Reuse detection | Using old RT rejected and family handled per policy. |
| Atomicity | Two concurrent requests do not create two active successors. |
| Lost response | Client handles ambiguous state per recovery policy. |
| Multi-tab | Coordination works; no raw tokens broadcast. |
| Sender constraint | DPoP proof/key binding verified if enabled. |
| Logout | Family/session revoked and old tokens cannot refresh. |
| Cache/log hygiene | Token responses no-store; logs contain no raw tokens. |

## 18. Common Issues

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Old refresh token works multiple times | Token not consumed or rotation state not stored | Server-side one-time use and reuse detection. |
| Two requests create two new tokens | Rotation is not atomic | Transactions/conditional updates and per-token/family locks. |
| Users get randomly logged out | Multiple tabs refresh the same token or retry after response loss | Single refresh authority, coordination, and clear recovery policy. |
| Token rotated only on client | Client swaps value while server still accepts old token | Server must manage token families and consumed/revoked state. |
| Raw token appears in DB/logs | Credentials stored/logged directly | Store hashes, redact logs, and restrict token store access. |
| Refresh token lives forever | Rotation keeps extending expiry indefinitely | Absolute lifetime and inactivity expiry for the family/grant. |
| Reuse does not revoke successor | Only old token is rejected | Revoke the token family per policy to cut off the issued branch. |
| Using DPoP while skipping XSS defense | Misinterpreting sender constraints as anti-XSS | DPoP reduces off-device replay; still need CSP, Trusted Types, and output encoding. |
| Refresh cookie lacks CSRF controls | Only adding HttpOnly/Secure | SameSite, CSRF tokens/Origin validation, and endpoint policy. |
| Logout only clears local state | Server-side family not revoked | Revoke grant/session and handle already-issued access tokens. |
| JWT access token still works after revoke | Resource server verifies offline until expiry | Introspection/denylist/version check or short access token lifetime. |
| Retrying POST after refresh duplicates transaction | Request is not idempotent | Idempotency keys and checking outcome before retrying. |

## 19. Production Checklist

| Item | Review Question | Expected Outcome |
| --- | --- | --- |
| Public client | Does the browser client have appropriate rotation or sender constraints? | Replay protection per OAuth security guidance. |
| Token entropy | Is the refresh token sufficiently random? | CSPRNG, high entropy, unpredictable. |
| Storage | Does the server store raw refresh tokens? | Store hashes/secure lookup material; raw tokens returned only once. |
| Token family | Are there family IDs and successor relationships? | Can revoke the entire branch/grant on reuse. |
| One-time use | Is the old token consumed after a successful refresh? | Active tokens can only be used once. |
| Atomicity | Are consumption and successor creation in the same transaction? | Never two active successors from the same token. |
| Reuse detection | Is re-presentation of a consumed token detected? | Event logged; family revoked per policy. |
| Concurrency | Do multiple tabs/requests share a single refresh authority? | No unintended parallel refreshes sent. |
| Lost response | Is there a policy when the server commits but the client loses the response? | Strict reauth or tightly bound idempotent retry/grace. |
| Sender constraint | Is DPoP or a suitable mechanism in place when needed? | Tokens hard to reuse if exfiltrated alone. |
| Expiry | Are there absolute and inactivity lifetimes? | Rotation does not extend sessions forever. |
| Scope | Can refresh arbitrarily expand scopes? | Only grants permissions within the grant/policy. |
| Browser storage | Does the refresh token reside in JS-accessible storage? | Clear threat model; consider BFF/HttpOnly cookies. |
| CSRF | Do cookie-using refresh endpoints have CSRF controls? | SameSite and appropriate token/Origin validation. |
| XSS | Are CSP, Trusted Types, and output encoding present? | Reduces script ability to steal/use credentials. |
| Logout | Does logout revoke the family and reset client state? | Old tokens cannot refresh per policy. |
| Access token | Do issued access tokens have appropriate expiry/revocation mechanisms? | Narrow scope/audience, short TTL, or introspection/revocation. |
| Logging | Do raw tokens appear in logs/traces/HARs? | Redaction and auditing of the token endpoint. |
| Monitoring | Are there alerts for anomalous reuse/races? | Correlation ID/family ID and response playbook. |
| Testing | Have success, reuse, race, lost response, multi-tab, and logout been tested? | Staging/lab evidence available. |

## 20. Self-Check Questions

1. Why is a refresh token higher value than an access token in some theft scenarios?
2. How does a token family represent a rotation chain?
3. Why must the old refresh token be consumed after issuing a new token?
4. What does reuse detection help detect, and what can it not conclusively determine?
5. Why must consuming the old token and creating the successor be in the same transaction?
6. What problem can occur when two tabs refresh the same token simultaneously?
7. Why is a response lost after server commit a difficult scenario to handle?
8. What does a grace window improve and what does it weaken?
9. How does DPoP sender-constrain tokens and what are its limits against XSS in the browser?
10. Why does rotation not replace access-token expiry, logout, and revocation?
11. If a refresh token is in an HttpOnly cookie, what additional CSRF controls are needed?
12. Why can a BFF simplify refresh coordination across multiple tabs?
13. How does refresh token rotation differ from JWT signing-key rotation?
14. When reuse is detected, what should the server log and what must it never log?
15. How do you verify one-time use, atomicity, reuse detection, and logout in a lab?

**Completion criteria:** learners can design a refresh token family with one-time use and reuse detection, update rotation state atomically, handle multi-tab races and lost responses, evaluate DPoP/BFF alongside XSS/CSRF, set appropriate expiry/revocation, and verify the entire lifecycle using DevTools in a lab environment.
