# Client-Side Refresh Token Storage

## Learning objectives

After this lesson, you will be able to:

- Explain why a **refresh token (RT)** is a sensitive credential and why storing RTs client-side must be decided based on **client type and threat model**, not the convenience of a storage API.
- Distinguish risks across **confidential clients**, **Backend-for-Frontend (BFF)**, **pure browser SPAs**, **mobile**, **desktop/CLI**, and distributed devices.
- Understand the limitations of **memory, localStorage, sessionStorage, IndexedDB, HttpOnly cookies, Keychain, Android Keystore**, and backend secret stores.
- Design handling for **refresh token rotation**, consistent persistence of new tokens, concurrent access, multiple tabs, network failures, and token reuse detection.
- Know how to reduce damage if an RT is stolen via **TLS, key protection, sender-constraining, permission limits, expiration, revocation, and monitoring**.
- Build an implementation checklist to keep refresh tokens out of Resource Servers, URLs, logs, crash reports, backups, or source code.

## 1. Why is storing refresh tokens a critical security decision?

In OAuth 2.0, an **access token (AT)** is used by the client to call a Resource Server. A **refresh token (RT)** is sent by the client to the Authorization Server's (AS) **token endpoint** to request a new access token while conditions remain valid.

Imagine a logged-in application:

~~~text
Access token:   short lifetime, audience = orders-api, scope = orders:read
Refresh token:  can allow requesting new access tokens within authorized permissions
~~~

If an access token leaks, an attacker can try using the AT during the window it remains accepted. If a refresh token leaks, an attacker can **try sustaining the ability to obtain new ATs** across multiple refresh rounds, depending on lifetime, client binding, rotation, and AS policy.

This does not mean an RT always has broader permissions than an AT. Refresh tokens are typically bound to **client, grant, authorization, scope, and session state**; the AS must enforce these limits when issuing new tokens. The issue is that an RT can maintain access **over a longer duration**, making where the RT is stored a critical control point.

**Principle:** A refresh token is a **high-value secret**. Do not store it on the client simply because the client can easily call a storage API; evaluate **who can read, copy, reuse, or synchronize that token**.

## 2. Distinguishing refresh tokens from other credentials

| Data type | Where is it used? | If exposed, what is the primary risk? | Typical handling |
| --- | --- | --- | --- |
| **Access token** | Resource Server designated by audience. | Used to attempt API calls within the token's accepted scope. | Short lifetime, narrow scope/audience, protect in storage and transit, revoke when needed. |
| **Refresh token** | Token endpoint of the Authorization Server. | Used to attempt requesting new ATs or hijacking session continuity. | Strict storage, client binding, rotation or sender-constraining, revocation. |
| **ID token (OIDC)** | Client/relying party verifying authentication details. | Exposes identity info or misused in a flawed implementation. | Proper OIDC verification; never use as AT or RT. |
| **BFF session cookie** | Browser ↔ same application backend. | Abused to act within the session or via CSRF/session hijacking. | Secure, HttpOnly, SameSite per policy; CSRF/XSS defenses; server-side session management. |
| **Client secret/private key** | Confidential client authentication at the AS. | Client impersonation or loss of confidentiality. | Secret manager, narrow keys/permissions, rotation, never embed in public clients. |

**An RT is not a credential for Resource Servers.** Putting an RT into the HTTP Authorization header when calling the Orders API violates the OAuth flow; an RT should only go to the trusted AS token endpoint (or the internal component responsible for token management under a trusted design).

## 3. Start from the threat model rather than a storage API name

Before choosing where to store refresh tokens, answer:

1. **Who controls the device and process?** Organization-managed backend, employee laptop, user's browser, or partner device?
2. **Who can execute code in the same context?** Malicious scripts via XSS, extensions, third-party libraries, malware, or a rooted user?
3. **Where and for how long does the RT exist?** RAM, persistent storage, cookies, databases, backups, logs, snapshots, synchronization systems?
4. **Which parties use the RT?** One backend, one tab, multiple tabs, multiple workers, or multiple devices?
5. **What measures does the AS enforce?** Rotation, sender-constraining, absolute expiry, inactivity timeout, token family tracking, revocation?
6. **What are the login UX requirements?** Must the app persist sessions across restarts, offline periods, device changes, or only while the window stays open?
7. **If the RT is copied, what is the blast radius?** Reading reports, modifying orders, payments, tenant administration?

From there, select the design. There is no simple one-size-fits-all answer like **"always store in localStorage"** or **"HttpOnly cookies are always completely safe"** across every client type.

### Two distinct risk dimensions to separate

- **Token extraction:** An attacker obtains the **RT value** to take elsewhere. Measures such as hardware-backed secure storage, preventing JavaScript from reading cookies, or sender-constraining reduce this risk.
- **Session abuse:** An attacker does not need to extract the RT, yet can control the app or send requests using the logged-in session—for example, XSS triggering actions while executing within the legitimate origin.

A mechanism may defend well against **RT extraction** while still requiring protection against **session abuse**. HttpOnly cookies and hardware-backed keys do not replace XSS, CSRF, or authorization controls.

## 4. Storage decision table by client type

| Client architecture | Who holds the RT? | Commonly considered options | Limitations/risks to address |
| --- | --- | --- | --- |
| **Backend confidential client** | Organization-managed backend. | Protected data/secret store, encryption at rest, access by service identity. | DB/log/backup leaks, tenant or session mix-ups, concurrent refreshes. |
| **Web with BFF** | Backend/BFF; browser holds a **session cookie**, not the raw RT. | RT strictly in server-side session/token store; Secure/HttpOnly session cookie. | XSS can still trigger actions, CSRF, session loss, token store exposure. |
| **Pure in-browser SPA** | Browser JavaScript/runtime if the AS issues an RT. | Prefer minimizing lifetime and scope; consider BFF; pure SPAs need profile/AS-aligned protections. | XSS can read or abuse RT; Web Storage is not a secret vault. |
| **Mobile app** | User's device. | Keychain/Keystore and platform credential protections. | Root/jailbreak, malware, backups, accessibility/debugging; keys do not stop all runtime attacks. |
| **Desktop/CLI** | User's machine. | OS credential store/keyring when available, restricted file permissions, encryption at rest per threat model. | Config files, shell history, multiple users/processes, machine syncing. |
| **IoT/edge device** | Field device. | Secure element/TPM or hardware keystore when available, session limits, and re-provisioning. | Device capture, firmware/flash extraction, device loss, prolonged offline use. |
| **Service-to-service client credentials** | Usually no RT. | Use confidential client credentials to request access tokens when needed. | Avoid creating unnecessary RTs; manage client secrets/keys safely. |

**Generally safer web option:** When the application can reasonably adopt a **BFF**, the browser never needs to hold raw OAuth access or refresh tokens; the backend manages tokens and the browser uses an app session. However, a BFF does not exempt the system from session and backend protection requirements.

## 5. Web with Backend-for-Frontend: keeping RTs out of JavaScript

In a **BFF** architecture, the OAuth client can be a backend confidential client. The browser does not directly manage the RT.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant F as BFF / Web Backend
    participant AS as Authorization Server
    participant API as Resource Server

    B->>F: HTTPS login
    F->>AS: Appropriate OIDC/OAuth authorization flow
    AS-->>F: Authorization code
    F->>AS: HTTPS POST /token with code, PKCE/client auth
    AS-->>F: AT + RT if issued
    F->>F: Store RT server-side bound to session
    F-->>B: Secure, HttpOnly, SameSite session cookie
    B->>F: HTTPS request with session cookie
    F->>API: HTTPS request using session's access token
    API-->>F: Result
    F-->>B: Authorized data
    Note over F,AS: When AT expires, BFF uses RT to call token endpoint
~~~

Key points:

- The browser holds an **application session cookie**, not the RT directly in JavaScript or localStorage.
- The backend maintains the mapping **session → user/client/tenant → token set** and uses the RT server-side.
- Upon a successful refresh, the backend updates the new RT following rotation/atomicity procedures.
- The browser must never be allowed to supply a user ID or token handle to access another session's token set.
- The BFF must still rely on API/Resource Server authorization checks; a valid session does not automatically grant every permission.

### What attributes should the session cookie have?

Illustrative header example:

~~~http
Set-Cookie: __Host-session=EXAMPLE_OPAQUE_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

**Cookie attributes play different roles:**

- **Secure**: restricts cookie transmission to appropriately protected channels; not an authorization grant.
- **HttpOnly**: prevents JavaScript from reading the cookie value via standard browser APIs.
- **SameSite**: mitigates some cross-site cookie transmission flows, with Strict/Lax/None modes depending on business needs.
- **__Host- prefix**: when supported by the browser, enforces requirements such as Secure, Path=/, and no Domain attribute, narrowing cookie scope.
- **Path and Domain**: control where the cookie is sent; avoid unnecessary sharing.

The example **SameSite=Lax** is not mandatory for every BFF. It must be selected based on login flows, cross-site environments, and CSRF policies; cookies requiring SameSite=None must satisfy corresponding browser requirements, including Secure.

### HttpOnly does not solve XSS and CSRF by itself

HttpOnly can stop scripts from reading the **raw cookie value**, yet **same-origin XSS** can still send requests to which the browser attaches the cookie and read responses accessible to the script. **CSRF** must also be addressed for cookie-authenticated requests, especially state-changing operations.

A BFF should include:

- XSS prevention via context-appropriate output encoding, avoiding HTML injection, CSP, and third-party library controls.
- CSRF protection for state-changing operations, combining SameSite, Origin/Referer checks, and CSRF tokens or equivalent mechanisms.
- Session ID management against fixation/hijacking, timeouts, and server-side logout.
- Never returning raw RT/AT to browsers via debug endpoints or unnecessary responses.
- Backend and Resource Server policy checks for every action.

**BFF reduces the browser's ability to extract OAuth RTs; it does not turn the frontend into an unconditionally trusted environment.**

## 6. Pure in-browser SPA: localStorage, sessionStorage, IndexedDB, or memory?

For a **Single-Page Application (SPA)** without a backend holding tokens, JavaScript running in the origin may need to use access tokens, and in some architectures the AS also issues a refresh token to the SPA.

Storage options carry these tradeoffs:

| Storage location | Persistence | Security considerations |
| --- | --- | --- |
| **Variable in JS runtime memory** | Typically lost on reload/context close. | Reduces persistent storage, yet same-context XSS scripts can still exploit or invoke code holding the token. |
| **sessionStorage** | Usually bound to the tab context; depends on browser behavior. | Same-origin JavaScript can read it; not an XSS-proof secret store. |
| **localStorage** | Persists across browser restarts until cleared. | Same-origin JavaScript can read it, so an RT can be extracted if XSS occurs. |
| **IndexedDB** | Persistent storage supporting structured data. | Scripts executing in the origin can access it via API and cause extraction/abuse. |
| **HttpOnly Cookie** | Browser sends cookie automatically per scope/attributes. | Not directly readable by JS; using it for tokens or sessions requires addressing CSRF, backend, CORS, and protocol details. |

**No Web Storage API turns a bearer RT into an absolute secret against same-origin XSS.**

### Why is localStorage usually a poor choice for RTs?

An RT in localStorage can survive across multiple app opens, giving a single XSS in the origin an opportunity to extract a long-lived credential. In particular, an attacker can exfiltrate the RT and use it from another machine if the RT is not sender-constrained and has not been invalidated by rotation/revocation.

Putting ATs in localStorage carries similar risks; however, an RT's ability to obtain new tokens usually makes its lifecycle a greater concern.

### Is memory "safe from XSS"?

No. Memory prevents tokens from **persisting durably** in storage, yet malicious code running in the same context can:

- Invoke application functions authorized to use the RT.
- Hook/intercept fetch or token responses if execution rights exist.
- Trigger API actions using the currently valid access token.
- Interfere with the refresh flow during the current session.

Storing tokens inside a closure or worker can **reduce some direct read paths**, yet does not guarantee protection against all XSS or same-origin malware. A specific threat model is required rather than treating it as an "unconditionally safe vault."

### Should a refresh token be encrypted before storing in localStorage?

Only meaningful if the **decryption key is independently protected** from the adversary being defended against. If both ciphertext and key (or logic able to use the key) reside in the same origin's JavaScript, XSS can find ways to call the decryption logic or use the RT.

**Encrypting a token with a key hardcoded in the frontend** does not solve extraction by XSS. WebCrypto or non-extractable keys can support certain key-binding architectures, yet do not turn a compromised JavaScript context into a trusted one.

### Practical options

Whenever possible, consider a BFF to keep RTs out of the browser. If the architecture must be a pure SPA and the AS decides to issue an RT, evaluate at minimum:

- RT rotation or sender-constraining as required by the OAuth 2.0 Security BCP.
- Absolute lifetime and inactivity timeout, authorization scope, and audience.
- Storage minimizing unnecessary extraction/persistence.
- XSS/CSP/supply-chain controls, origin isolation, and reducing third-party scripts.
- Cross-tab refresh synchronization and logout detection/cleanup.
- The option of not issuing an RT and re-running the authorization flow if UX and AS capabilities suit it.

**Do not issue RTs to every SPA by default** without weighing risks and benefits.

## 7. Mobile: how much do Keychain and Android Keystore solve?

A mobile app is a **public client**: a user or attacker holding the device can inspect the binary and runtime environment. A secret embedded in the app is not proof of a confidential client.

### iOS/iPadOS: Keychain

**Keychain** provides an OS-managed credential storage mechanism. When storing an RT, the app must select access-control/accessibility attributes suited to risk and UX—for instance, restricting access while the device is locked and deciding whether data is backed up/synced per platform attributes.

Not every Keychain item is automatically tied to the Secure Enclave, and not every app using Keychain can withstand a jailbroken/compromised device. Distinguish **storing an RT string** from **holding a non-exportable private key to prove token possession**.

### Android: Keystore and protected data storage

**Android Keystore** supports cryptographic key management with platform protection properties, potentially hardware-backed depending on the device. A common pattern uses a Keystore-managed key to protect RT data stored in an appropriate location, with app-sandbox access controls and an explicit backup policy.

**Keystore is not by default a direct storage container for arbitrary RT strings**; it primarily manages keys and cryptographic operations. Choose supported libraries/storage mechanisms and avoid rolling ad-hoc cryptography.

### General mobile principles

1. Use **Authorization Code + PKCE** with the system browser; avoid capturing passwords in arbitrary webviews.
2. Issue an RT only when session persistence is needed and permitted by the AS.
3. Store RTs in OS-protected credential mechanisms, never in plaintext preferences/files/logs.
4. Restrict backup/cloud sync per policy; an RT may be a device/key-bound credential that must not be copied to another device.
5. On app logout or account disablement, delete the local RT and request AS revocation when feasible.
6. When using sender-constrained tokens, protect the corresponding private key and handle key loss/rotation.
7. Do not assume Keychain/Keystore stops malware running with equivalent app permissions or context.

## 8. Desktop, CLI, and resource-constrained devices

### 8.1 Desktop applications

Desktop apps are typically public clients, even when installed on corporate machines. RT storage options include:

- Windows Credential Manager/DPAPI per OS design.
- macOS Keychain.
- Appropriate Linux Secret Service/keyring when available.
- An encrypted file store with a separate key, if OS and threat model permit.

Do not assume a **`.json` or `.env` file in the home directory** is a secret vault. Consider file permissions, full-disk encryption, backups, EDR, malware, multiple users, and whether other processes can read the data.

### 8.2 CLIs and developer tools

CLIs using OAuth to log into services often must persist sessions across runs. Without an OS keyring, asking the user to log in again or using short-lived credentials may be safer than storing plaintext RTs.

Characteristic risks:

- Printing the RT to the terminal or debug files; the token enters terminal scrollback/logs.
- Passing the RT as a **command-line argument**, which can appear in shell history or process listings on some systems.
- Placing the RT in an environment variable and accidentally dumping the full environment in crash reports or build logs.
- Copying configuration files containing RTs into container images, git repositories, or CI artifacts.
- Sharing a personal account's RT for CI/CD scripts.

For CI/CD or machine-to-machine automation, prefer workload/client credentials and appropriate short-lived tokens; never store a personal session RT merely for script convenience.

### 8.3 IoT/edge/offline

Distributed devices may struggle to protect keys, lack login screens, or stay disconnected for days. Decide **whether to issue an RT at all**, bound absolute/inactivity lifetimes, and define device replacement procedures.

If a secure element/TPM is available, sender-constraining keys can reside in hardware; firmware, security updates, certificates, and stolen-device invalidation still require protection.

An offline device cannot prove to the AS on its own that an RT has not been revoked; refresh eligibility is determined only upon reconnection when the AS applies current state.

## 9. Backend confidential client: storing RTs as server-side secrets

In a confidential client, the backend can authenticate to the AS using appropriate credentials (client secret, `private_key_jwt`, mTLS). The RT is stored server-side and never needs to reach the frontend.

### Storage and session-binding model

~~~text
SessionTokenRecord
    session_id              // internal session identifier
    principal_id            // verified internal user
    issuer                  // issuing AS
    client_id               // client issued the RT
    tenant_context          // if required by policy
    encrypted_refresh_token // protected ciphertext
    token_family_id         // when using rotation, separate metadata
    generation              // version used for optimistic locking
    access_token_expiry
    absolute_session_expiry
    last_used_at
    status                  // ACTIVE / REVOKED / EXPIRED
~~~

This is an illustrative structure, **not a standard OAuth schema**. Unused fields do not need to be stored, and a guessable token family ID must never substitute for AS grant verification.

Design requirements:

- **Protect data at rest** with an appropriate solution such as envelope encryption using KMS/key manager, or a tightly access-controlled secret store.
- **Protect keys separately**: encryption keys must not be hardcoded beside token data or shared across every service.
- **Restrict read permissions:** Only the service/workflow responsible for refreshing should read required RTs; avoid granting read access to reporting systems or unrelated workers.
- **Bind accurately to session/user/client/issuer:** Never use session A's RT to refresh session B or send it to another issuer's token endpoint.
- **Protect backups, snapshots, replicas, and logs:** DB encryption is insufficient if backups hold plaintext tokens/keys or audit logs recorded the RT.
- **Delete upon expiration:** Have retention and deletion procedures aligned with revocation/logout and audit needs.
- **Prevent cross-tenant access:** Token store tables contain sensitive RTs; tenant/user mappings must enforce server-side authorization checks.

**Encryption at rest does not replace access control.** If a compromised service has both RT ciphertext and KMS decryption access, an attacker can still obtain the RT. Minimize blast radius, monitor, and maintain revocation capability.

## 10. Refresh token rotation and persisting the new version

**Refresh token rotation** is a model where the AS issues a new RT when the client uses the current RT to refresh, while invalidating the old RT per AS rules.

~~~mermaid
sequenceDiagram
    participant C as Client / BFF
    participant S as Secure token store
    participant AS as Authorization Server

    C->>S: Read generation-1 RT
    S-->>C: RT-1
    C->>AS: POST /token grant_type=refresh_token, RT-1
    AS->>AS: Verify RT-1, client, policy
    AS-->>C: AT-2 + RT-2
    C->>S: Write RT-2 replacing RT-1 and update generation
    S-->>C: Commit succeeded
    Note over C,S: Subsequent refreshes use only RT-2
~~~

Points to note:

- **RT-1 must not be reused after being exchanged** if the AS has invalidated it.
- The client must persist **RT-2** before clearing state needed so subsequent requests do not keep using RT-1.
- If the refresh result returns narrower scopes or a different lifetime than expected, the client must handle the **actually granted permissions**.
- The token endpoint must be called over TLS, with client authentication/binding when required by profile.
- Writing the new RT must be protected against crashes, race conditions, and overwrites by stale requests.

### Reuse detection and token families

The AS can link RTs in a **token family** to recognize when an RT is reused after rotation. Reuse may indicate theft; many implementations respond by invalidating the related family/session and requiring re-authentication.

However, **reuse does not automatically prove an attack**. Two tabs refreshing simultaneously, a request retry after a network error, or a client failing to persist RT-2 can trigger reuse from an application bug. Design to minimize races and maintain risk-based incident policies.

**Never write client logic saying "if RT-1 is rejected, keep retrying until it succeeds"**: such behavior can elevate attack suspicion, trigger session lockouts, or loop errors.

## 11. Concurrent refreshes: the multi-request and multi-tab problem

This is a common bug even when a solid RT store is chosen.

Suppose the access token expires and three API requests simultaneously receive 401:

~~~text
Request A -> refreshes using RT-1
Request B -> refreshes using RT-1
Request C -> refreshes using RT-1

AS receives A first -> issues RT-2, invalidates RT-1
AS receives B/C next -> RT-1 is no longer valid, potentially triggering reuse detection
~~~

### Single-flight refresh

**Single-flight** is the principle that within a session-management scope, if a refresh operation is already running, other requests **wait on the same result** instead of sending multiple requests sharing the RT.

Pseudocode for a client manager:

~~~text
function getValidAccessToken(session):
    if session.accessTokenIsUsableWithSafetyMargin():
        return session.accessToken

    return singleFlight.forKey(session.id, async function():
        latest = tokenStore.load(session.id)

        // Double-check after entering synchronized section:
        if latest.accessTokenIsUsableWithSafetyMargin():
            return latest.accessToken

        result = await authorizationServer.refresh(
            refreshToken = latest.refreshToken,
            clientBinding = latest.clientBinding
        )

        tokenStore.replaceAtomically(
            sessionId = session.id,
            expectedGeneration = latest.generation,
            newAccessToken = result.accessToken,
            newRefreshToken = result.refreshTokenIfRotated,
            newGeneration = latest.generation + 1
        )

        return result.accessToken
    )
~~~

This pseudocode **is not a production implementation**. It must add cancellation handling, timeouts, network errors, rate limiting, client authentication, token endpoint result validation, and in-memory secret protection.

### Single-process locking is not enough

An **in-memory mutex** only synchronizes requests within that process. In a multi-instance BFF or a multi-tab SPA, refreshes using the same RT can still happen from multiple places.

Options by architecture:

- **Multi-instance backend:** distributed locks, optimistic concurrency via database generation, or a centralized token management service. Must handle the case where the AS rotated the RT but the DB commit failed.
- **Multi-tab SPA:** tab-coordination mechanisms like BroadcastChannel or browser-supported lock APIs can reduce duplicate requests, though they do not make storage safe from XSS. Tabs must receive the latest token version per policy.
- **Multi-worker mobile:** a single token manager/service coordinates refreshes and updates Keychain/Keystore-protected storage.
- **Multi-process desktop:** file locks, IPC, or a credential broker if available; never let processes refresh the same RT independently without synchronization.

### Hard failure: AS rotated the RT, yet the response was lost

~~~text
1. Client sends RT-1.
2. AS receives and processes successfully, issues RT-2, invalidates RT-1.
3. Connection drops before client receives RT-2.
4. Client holds only RT-1.
5. Retrying RT-1 may be treated as reuse.
~~~

The client **cannot reliably recover RT-2 on its own** without receiving that value. Do not fabricate a new RT or tamper with signatures. Recovery behavior depends on the AS contract and policy: re-login/re-authorization may be required. Only if the provider has a documented safe retry mechanism should that exact contract be applied.

**Atomic local writes solve consistency once the new RT is received; they do not solve every lost-response failure between two systems.**

## 12. Distinguishing access token refresh from refresh token rotation

Separate these token-issuance concepts:

- **Access token refresh:** using a valid RT to request a new AT.
- **Refresh token rotation:** the AS also issuing a **new RT** and invalidating the old RT.
- **Refresh token reuse detection:** checking whether an old RT was reused after rotation or policy violation.
- **Refresh token revocation:** invalidating an RT upon user, client, administrator, or AS action.
- **Session expiration:** ending a session due to timeout, inactivity, or login policy.

Not every request for a new AT is required to return a new RT under every profile. If the AS does not return a new RT in a response where the contract keeps the old RT, the client must handle that properly. Do not automatically delete a still-valid RT just because the response lacks a `refresh_token` field, yet **do not keep the old RT if the AS indicates it was rotated/invalidated**. Final behavior must follow the registered AS contract.

Furthermore, a new AT issued after a refresh **does not prove** the user just logged in or completed MFA. If a transaction requires recent authentication, check **`auth_time`/`max_age`** per OIDC or an appropriate step-up policy.

## 13. Sender-constraining: reducing the risk of a copied RT being used elsewhere

A **bearer RT** carries the risk of being copied and used by another party unless the AS enforces an appropriate binding layer. OAuth 2.0 Security Best Current Practice (RFC 9700) requires that for **public clients**, refresh tokens be protected by one of two approaches: **sender-constrained refresh tokens** or **refresh token rotation**.

### What does a sender-constrained RT mean?

The AS binds the RT to a client key/certificate or proof method. When the RT is sent to the token endpoint, the sender must prove possession of the bound credential. Simply having the **RT string** is insufficient to exchange tokens when the AS enforces binding properly.

Related models:

| Mechanism | Idea | Limitations |
| --- | --- | --- |
| **DPoP** | Asymmetric key proof bound to request/token per profile. | Key must be protected; malicious scripts can still leverage the key if executing within the client context. |
| **mTLS binding** | Uses client key/certificate in TLS and verifies binding. | Suited to many backends/workloads; certificate and connection management add overhead. |
| **Refresh token rotation** | Old RT becomes invalid when new RT is issued; AS can detect reuse. | Does not guarantee stopping first-use exposure; races/retries add complexity and require AS support. |

With DPoP/mTLS, **binding must be verified at the token endpoint** per protocol; merely adding a header or enabling standard TLS is insufficient. When a client is completely compromised, an attacker can still abuse the legitimate environment to request refreshes even without extracting the key.

**Sender-constraining does not make broad scopes safe.** The RT and the ATs issued from it still need narrow scopes/audiences and proper policies.

## 14. What does a secure refresh request send and where does it go?

Example of a client sending a refresh token to the **token endpoint**:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=EXAMPLE_REFRESH_TOKEN&client_id=dashboard-public
~~~

This is an **illustrative request**: it must travel over **HTTPS**, and if the profile/client registration requires DPoP, mTLS, or client authentication, the corresponding proof must be attached/configured properly. Never use this dummy string as a real credential.

A successful response may be:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "EXAMPLE_ACCESS_TOKEN_2",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read",
  "refresh_token": "EXAMPLE_REFRESH_TOKEN_2"
}
~~~

In this example the AS performs rotation. **900 seconds** is only an illustrative value for the AT, not the RT's lifetime or a recommended default.

On the client:

1. Send the RT only to a token endpoint **verified to belong to a trusted issuer**.
2. Do not allow the HTTP library to automatically follow redirects of an RT-bearing request to HTTP or another host.
3. Do not log request bodies, Authorization headers/client assertions, or responses containing tokens.
4. Authenticate the client per client type and AS configuration; a **public client's `client_id` is not a secret**.
5. Update AT/RT **according to the actual response**, never assuming scope or that the RT always changes.
6. Handle errors like **`invalid_grant`** per policy: the RT may be expired, revoked, reused, or for the wrong client.
7. On failure, never send the RT to the Orders API or try using the RT in place of an AT.

## 15. How do XSS, CSRF, CORS, and SameSite affect RTs?

These concepts are frequently conflated.

### XSS: malicious code executing within the application's origin

If a malicious script runs with the SPA's privileges:

- It can read RTs from storage accessible to same-origin JavaScript.
- It can invoke functions holding tokens in memory or trigger refreshes.
- It can send business requests using the valid session even when it cannot see HttpOnly cookies.

Foundational defenses: context-aware output encoding, preventing injection/DOM XSS, Content Security Policy, managing dependencies and third-party scripts, and least-privilege APIs.

### CSRF: the browser automatically attaches cookies in unintended requests

With the **BFF session cookie** model, the browser may send cookies automatically depending on cookie attributes and request context. Therefore, state-changing endpoints need appropriate **CSRF** checks (SameSite, Origin/Referer validation, CSRF tokens, or design-specific mechanisms).

**HttpOnly prevents JS from reading cookies; it does not automatically prevent all CSRF.**

### CORS: rules for reading responses across origins

CORS governs whether JavaScript on one origin may read responses from another origin under browser policy. **CORS is not a client authentication mechanism or proof of RT ownership.**

The token endpoint should enable CORS only as needed for AS-supported public client architectures, never blindly enabling wildcards with credentials. A backend is not constrained by browser CORS like an SPA, so CORS can never serve as the sole defense against RT misuse.

### SameSite: affects cross-site cookie transmission

SameSite can reduce some CSRF vectors, yet does not replace anti-CSRF tokens/Origin validation in all scenarios. OIDC flows, domains, iframes, cross-origin calls, and cookie partitioning require dedicated analysis; never pick SameSite=Strict/Lax/None merely from an online snippet.

## 16. Backups, logs, and crash reports: where RTs are forgotten

An RT storage location may look secure, yet credentials can still be copied into other environments:

| Leak vector | Example | Control |
| --- | --- | --- |
| **Application logs** | Logging the entire token response after refresh. | Redact `access_token`, `refresh_token`, `client_secret`, and assertion fields. |
| **Gateway/proxy logs** | Recording POST bodies of the token endpoint. | Do not log sensitive bodies; restrict log access and retention. |
| **Crash reports/analytics** | Automatically capturing all preferences or network traces. | Scrub data before sending; test crash reporting. |
| **Backups/snapshots** | RT inside SQLite/preferences/database backups. | Encrypt and restrict backup access; exclude session data where appropriate. |
| **Clipboard/screenshots** | Debug UI displaying tokens for staff to copy. | Never display/allow copying RTs in production. |
| **Git/CI artifacts** | Credential files committed or bundled into images. | Secret scanning, ignore rules, separate CI credentials, and rotation. |
| **Browser extensions/devtools** | Browser environment privileged via extensions or malware. | Minimize tokens in JS, browser threat modeling, BFF where appropriate. |
| **Shared workstations** | Another user reading token files on a shared machine. | OS credential stores, account permissions, and proper logout. |

An RT stored in Keychain or a secret manager still leaks if the **app retrieves the RT and prints it to a debug log**. Protection must span the entire path **generation → transit → storage → usage → rotation → deletion**.

## 17. Logout, revocation, and local deletion are not the same thing

When a user selects **Log out**, two distinct actions are usually needed:

1. **Clear or invalidate local client/session state**, so the application stops using stored RTs/ATs.
2. **Ask the AS to revoke the RT or session/grant** when protocol and policy allow, so any previously captured copy cannot keep exchanging for new ATs.

State example:

~~~text
T0: RT-3 is stored on the device.
T1: A copy of RT-3 was captured (if not sender-constrained).
T2: App deletes local RT-3 on logout.
T3: Attacker tries using the copied RT-3 elsewhere.
~~~

Doing only T2 leaves the copy potentially acceptable to the AS if the RT was not revoked and no other binding/block exists. Therefore, server-side revocation or corresponding session management must be designed.

### Revocation does not immediately invalidate all ATs

OAuth 2.0 token revocation (RFC 7009) lets clients request token revocation. However, **already-issued JWT access tokens** may still be accepted by RSes until `exp` if the RS only verifies offline and checks no revocation state. When immediate cutoff is required by business policy, use state/denylist/introspection or dynamic policies with measured latency.

### When a user loses a device

The app should support:

- Revoking RTs and sessions **per device** if the system distinguishes sessions/devices.
- Invalidating associated sender-binding keys when needed.
- Requiring re-login or step-up for new devices.
- Notifying/recording security events and detecting anomalous refreshes.
- Avoiding accidentally revoking all devices when the goal is one session, unless risk policy requires it.

**Ending the local session**, **revoking the RT**, **revoking the AT**, **logging out of the IdP**, and **clearing the SSO cookie** can all be separate actions; clearly specify what the product promises to perform.

## 18. Time boundaries of refresh tokens

Refresh tokens generally live longer than access tokens, yet **there is no single mandatory TTL across all products**. The AS should enforce policies per client and risk:

- **Absolute lifetime:** final limit of the authorization/RT or token family.
- **Inactivity timeout:** automatically expires after a period without refresh activity.
- **Session/revocation lifetime:** invalidated upon logout, account lock, authorization withdrawal, or security policy changes.
- **Scope/audience grant:** refresh must not expand permissions beyond the original authorization.
- **Client binding:** RT usable only with the issued client; public clients protected via rotation/sender-constraining.
- **Risk events:** password change, lost device, reuse detection, or anomalous login may trigger revocation or re-authentication.

A rule to get right: **rotation should not silently extend the final deadline indefinitely** if absolute policy requires a maximum cap. The AS must manage deadlines/sessions independently of issuing new RTs.

A refresh token may also not be a JWT, so the client **must not decode it to guess `exp`**. The AS determines RT validity; if metadata on `expires_in`/expiry is provided per a specific extension, read the contract properly rather than applying JWT access token rules to opaque RTs.

## 19. Handling errors without introducing extra risk

Common token endpoint errors:

| Situation | Safe client behavior |
| --- | --- |
| **invalid_grant** | Invalid, expired, revoked, or binding-violating RT/code; clear unusable state and restart authorization when needed. |
| **invalid_client** | Check confidential client config/auth; do not retry infinitely with wrong credentials. |
| **Timeout before response arrives** | Account for the possibility that the AS rotated the RT; do not blindly retry the same RT indefinitely. |
| **AT returns 401 from API due to expiry** | If policy permits, attempt controlled refresh; cap request retries by clear rules. |
| **AT returns 401 due to wrong issuer/audience** | Simply refreshing usually will not fix misconfiguration; inspect root cause. |
| **AT returns 403** | Insufficient scope/permission; do not self-request higher privileges or loop refreshes to bypass policy. |
| **Saving new RT fails** | Do not treat refresh as safely completed; apply recovery rules or force re-login. |
| **AS detects reuse** | Handle as a security event or synchronization bug per severity; do not try to evade session lockout. |

**Do not use refresh tokens in response to every API error.** Distinguish expiration from wrong audience, forged tokens, network failures, insufficient scope, and policy denials.

### Avoiding refresh loops

A common bug:

~~~text
API returns 401
  -> refresh AT
  -> retry API
  -> still 401
  -> refresh again
  -> infinite retry loop
~~~

Limit to **one refresh attempt per valid error-handling cycle** and apply backoff/circuit breakers when the AS fails. For data-mutating or payment operations, API retries must also verify **idempotency** to avoid duplicate transactions.

## 20. Comprehensive scenario: one app, three RT storage options

An employee application calls the Orders API and wants to maintain sessions across a workday.

### Option A: SPA stores RT in localStorage

~~~text
Browser
    localStorage: refresh_token = RT-1
    JavaScript: reads RT and POSTs /token
    API: calls with AT
~~~

**Pros:** simple to develop, state survives reloads.

**Risks:** malicious scripts in the origin can read the RT from localStorage; RTs can persist longer than necessary; multiple tabs can race rotation; requires CORS/PKCE/RT protections per AS contract. Never default to Option A solely for implementation ease.

### Option B: SPA keeps tokens in memory

~~~text
Browser
    Memory: access token / refresh token if issued
    Reload: runtime state lost
    Auth flow: may need to re-acquire session
~~~

**Pros:** reduces persistent storage and some storage-extraction paths.

**Limitations:** XSS in runtime can still call privileged logic; reloads lose the RT; does not inherently solve multi-tab risk or session continuity. Session-persistence needs must be carefully evaluated.

### Option C: BFF keeps RT server-side

~~~text
Browser
    Session cookie: __Host-session=opaque-id; Secure; HttpOnly
          |
          | HTTPS
          v
BFF
    Server-side token store: RT-1, client binding, session mapping
    Refresh manager: single-flight, rotation, revocation
          |
          v
Authorization Server / Resource Server
~~~

**Pros:** browser does not need read access to the RT; backend can centralize key management, auditing, concurrency, and revocation.

**Limitations:** must operate the BFF/token store and guard against session fixation, CSRF/XSS, and backend token leaks. Never treat HttpOnly as sufficient by itself against session abuse.

If the application has a sufficiently trusted backend and architecture allows, **C is usually the strongest candidate** to reduce RT exposure to JavaScript. However, final choices depend on deployment feasibility, privacy, SLAs, environment, and AS policy.

## 21. Scenario exercises

**Scenario 1 — localStorage and XSS**

An SPA stores an RT in localStorage and claims "the RT is encrypted," yet the decryption key is hardcoded in the JavaScript bundle.

**Analysis:** Malware executing in the origin can locate or invoke the key-using logic; encryption creates no new secret boundary. Consider moving the RT to a BFF or limiting lifetime/applying rotation/sender-constraining per SPA model, alongside XSS defenses.

**Scenario 2 — HttpOnly cookie**

A BFF uses HttpOnly/Secure cookies, yet the funds-transfer endpoint lacks CSRF checks and the frontend has DOM XSS.

**Analysis:** Keeping JS from reading the RT directly is beneficial, yet malicious scripts can still issue commands using the session and CSRF can act within context. Session protection and API authorization remain separate requirements.

**Scenario 3 — concurrent refresh token rotation**

Two tabs both hold RT-8 and send refreshes simultaneously. The AS issues RT-9 to the first tab and rejects the second tab.

**Analysis:** Must coordinate refreshes, update the latest RT consistently, prevent concurrent requests, and handle reuse per policy. Simply increasing RT lifetime will not fix this.

**Scenario 4 — lost refresh response**

The AS rotated RT-2 into RT-3, yet the connection dropped before the client received RT-3.

**Analysis:** The client cannot recover RT-3 by itself. Retrying RT-2 may trigger reuse detection; recovery policy must follow the AS and may require re-login.

**Scenario 5 — mobile backup**

An app stores the RT in a file encrypted with a device-specific key, yet automatic backup copies the ciphertext to a new device lacking the old key.

**Analysis:** The token is not necessarily readable on the new device, yet restore may fail; clear backup/restore policies and re-login handling are needed. If backups carry the protection key or plaintext RT, risk is much higher.

**Scenario 6 — logout deletes only locally**

A user clicks logout; the app deletes the local RT without revoking it at the AS. A copy of the RT had already been captured earlier.

**Analysis:** The copy may still remain usable if unbound and still valid. Server-side/session revocation is required, while recognizing that circulating ATs have their own lifecycles.

**Scenario 7 — client credentials**

A batch worker has confidential client credentials yet the team asks to store an RT in a file to "avoid requesting tokens."

**Analysis:** With `client_credentials`, the AS typically does not issue refresh tokens and per RFC 6749 refresh tokens **SHOULD NOT** be included in the response. The worker can request new ATs via client authentication when needed; avoid creating unnecessary long-lived credentials.

## 22. Client-side refresh token storage implementation checklist

Before taking an OAuth/OIDC client to production:

1. **Necessity:** Does the AS need to issue an RT for this client type? Can a BFF or re-login/re-authorization meet UX needs?
2. **Purpose:** RT is sent only to a trusted token endpoint, never used as an AT or ID token.
3. **Client type:** Are confidential, public SPA, mobile, desktop, and service-to-service types and client authentication rules properly separated?
4. **Storage:** Is the store chosen per threat model and ensured RTs never appear in logs/URLs/public config files?
5. **Browser:** Were XSS, CSRF, cookies, memory, and Web Storage analyzed; is localStorage/IndexedDB never treated as a secret vault?
6. **Mobile/desktop:** Are appropriate Keychain/Keystore/OS keyrings, backup policies, and rooted/jailbroken/compromised device risks addressed?
7. **Server storage:** Are access control, encryption at rest, key protection, retention, backups, and secure session/client/tenant mappings in place?
8. **TLS:** Do all refresh requests use HTTPS with certificate/hostname validation and a verified token endpoint, never redirecting to HTTP or another host?
9. **Rotation:** When the AS returns a new RT, does the client update safely, stop using the old RT, and detect persistence failures?
10. **Concurrency:** Are single-flight, multi-tab/process/instance handling, and avoiding blind retries of old RTs implemented?
11. **Sender-constraining:** For public clients, are RTs protected via rotation or sender-constraining per RFC 9700, with keys/proofs handled per profile?
12. **Lifecycle:** Are absolute/inactivity timeouts, scope/audience limits, account locks, revocation, and monitoring active?
13. **Logout/lost device:** Are local deletion and server-side revocation procedures implemented when appropriate, without misrepresenting already-issued ATs?
14. **API authorization:** Are new ATs after refresh still checked by RSes for issuer, audience, `exp`, scope, and per-resource permissions?
15. **Testing:** Have XSS/storage extraction, tokens in logs, concurrent refreshes, lost responses, `invalid_grant`, logout, backup restore, and reuse detection been tested?
16. **Audit/privacy:** Log only necessary session metadata; never put RTs, ATs, client secrets, or DPoP private keys into telemetry.

## Conclusion

**Client-side refresh token storage** is a decision about **trust boundaries and credential lifecycles**. No storage mechanism is completely immune to every attack: localStorage/IndexedDB are easily accessed by same-origin scripts; memory reduces persistence yet remains vulnerable when runtime is compromised; HttpOnly cookies reduce direct reading yet still require CSRF/XSS defenses; Keychain/Keystore provide platform credential protection yet cannot overcome full device compromise.

For web apps able to deploy a **BFF**, keeping RTs on the backend and letting browsers use protected session cookies is generally a strong approach to reduce RT exposure. For public clients holding RTs directly, apply **OAuth 2.0 Security BCP** protections—especially **rotation or sender-constraining**—alongside TLS, scope limits, expiration, revocation, and concurrency control.

The most important check is not "which API stores the RT," but **who can copy or use the RT, whether the client can safely replace it after rotation, and how the system will revoke/recover when credentials leak or sessions end**.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework, Section 1.5: Refresh Token](https://www.rfc-editor.org/rfc/rfc6749#section-1.5)
- [RFC 6749 — Section 6: Refreshing an Access Token](https://www.rfc-editor.org/rfc/rfc6749#section-6)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
