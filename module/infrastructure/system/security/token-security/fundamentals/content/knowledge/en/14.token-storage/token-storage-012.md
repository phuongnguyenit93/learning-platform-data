# Choosing Token Storage Based on Your Threat Model

One engineering team wants to keep OAuth access tokens in `localStorage` so the app stays logged in across page reloads. Another chooses `HttpOnly` cookies believing that makes them "completely immune to XSS." A mobile app places refresh tokens in a config file for convenient backups. A backend stores refresh tokens in a database alongside the decryption key under the same service account. **No option can be evaluated fairly by storage name alone**: you must know what privileges the token holds, who can read or invoke it, which attack channels exist, and how long sessions must last.

In the **Token storage** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this lesson guides you through **choosing token storage from a threat model**—modeling assets, adversaries, attack capabilities, trust boundaries, impacts, and controls. Scope covers JWT/opaque access tokens, refresh tokens, OIDC ID tokens, session cookies, and browser, mobile, backend, and service-to-service options. Storage must pair with issuance, `iss`/`aud`/`scope`/`exp` validation, revocation, and theft/replay defenses; **storage never replaces token validation or authorization**.

After this lesson, you will be able to:

- Build a concrete threat model before picking memory, Web Storage, cookies, BFF, OS credential stores, or backend secret stores.
- Compare **credential exfiltration** against **in-place session abuse (session riding)** under XSS, CSRF, device compromise, or server compromise.
- Design a **browser holding only a session cookie** while access/refresh tokens stay in a BFF, and explain why CSRF/XSS defenses remain necessary.
- Choose storage suited to **native mobile**, **CLI/desktop**, **confidential backend clients**, and **machine-to-machine** workloads.
- Apply mitigations such as short TTLs, refresh token rotation, sender-constrained tokens, key management, access controls, auditing, and revocation.
- Justify choices with a risk matrix stating explicit assumptions and **residual risks** instead of claiming any storage is "100% secure."

## 1. Defining "Token Storage" Properly

**Token storage** encompasses the mechanisms holding credentials across receipt, usage, renewal, and destruction. It is not just "which table holds the token," but also involves:

1. **Storage at rest:** is the token written to disk, a database, browser storage, Keychain/Keystore, or a vault?
2. **Storage in memory:** how long does the token live in process/JavaScript heaps, and which services can access it?
3. **In transit:** which TLS links, proxies, gateways, logs, event buses, or traces does the token cross?
4. **Usage boundary:** which component is allowed to send the token to the AS/token endpoint or resource server?
5. **Lifecycle:** expiration, refresh, rotation, logout, revocation, backup restore, and purging stale tokens.

### 1.1. Four Credentials Often Confused

| Credential | Intended Recipient | Role | Storage Sensitivity |
| --- | --- | --- | --- |
| **OAuth access token** | Resource server/API with matching audience | Requests operations per scope/policy | Copied bearer tokens can be replayed until expired or revoked |
| **OAuth refresh token** | Authorization server/token endpoint | Mints fresh access tokens within grant bounds | Usually more sensitive due to extended privilege renewal |
| **OIDC ID token** | OIDC client/Relying Party | Verifies login outcome and identity context | Contains identity/PII claims; **never use as an API access token** |
| **Application session cookie** | Web backend/BFF itself | Maintains web session independent of OAuth tokens | Also a sensitive credential, usually bearer-like |

Never conclude that **JWTs need one storage type and opaque tokens need another**. A signed JWT has a readable payload yet acts as a bearer secret just like an opaque access token. Opaque tokens are not safe from copying; JWT signatures do not stop someone else from **using an unexpired copy**.

At the same time, **token type dictates where it may be used**: refresh tokens never go to Orders API; access tokens never belong in an OIDC client's `id_token`; BFF session cookies must not be treated directly as downstream access tokens.

## 2. Threat Modeling: Pick Storage After Understanding Assets and Adversaries

A **threat model** defines what needs protecting, what adversaries can do, which trust boundaries could be crossed, and what the impact looks like. Instead of starting with "localStorage or cookie?", walk through six steps.

### Step 1 — Enumerate Assets

Example for an Orders application:

- Access token with `aud=orders-api`, `scope=orders.read`, TTL of a few minutes.
- Refresh token for a confidential BFF, able to request fresh access tokens for the user's grant.
- Backend client secret/private key and encryption keys.
- Session cookie binding the browser to the BFF session.
- Order data, user info, tenant memberships, and audit logs.

**Asset value depends on privilege scope.** An access token limited to reading public profiles differs drastically from a `payments.refund` token capable of moving money, even though both are bearer strings.

### Step 2 — Map Credential Paths and Trust Boundaries

```mermaid
flowchart LR
    U[Browser / user] -->|Session cookie over HTTPS| BFF[BFF web backend]
    BFF -->|Access token with right audience| API[Orders API]
    BFF <-->|Refresh grant, client authentication| AS[Authorization server]
    BFF <-->|Read/write encrypted tokens| STORE[(Credential store)]
    BFF -->|Decrypt under restricted permissions| KMS[KMS / secret service]
    API -->|Verify JWT or introspection| AS
    API --> DB[(Business data / policy)]
```

Boundaries to mark:

- **Browser ↔ BFF:** the browser does not need to own OAuth access/refresh tokens; it can hold only a session cookie.
- **BFF ↔ token store/KMS:** not every service or user with DB read access should have permission to decrypt tokens.
- **BFF ↔ AS:** only registered clients with valid authentication and grants may refresh.
- **Client/BFF ↔ API:** access tokens must pass issuer, audience, scope, lifetime, and object-level permission checks.
- **API/gateway ↔ logging/monitoring:** logs/traces must never become secondary token stores.

If the app is a pure SPA or mobile app, the map changes: the browser/device holds access tokens directly. The threat model must reflect that change in **who possesses the credential**.

### Step 3 — State Adversary Capabilities, Not Just Attack Names

| Adversary Can… | Tokens/Storage Potentially Affected | Question to Ask |
| --- | --- | --- |
| Execute JavaScript via XSS in app origin | Memory, `localStorage`, `sessionStorage`, IndexedDB; drive session cookies via browser | Can they **extract the token** or **issue in-session requests**? |
| Trick browser into sending requests from another site | Cookies auto-attached when scope matches | Are CSRF defenses and origin/intent checks in place? |
| Read browser profile, malicious extension, or compromised device | Browser storage, in-memory tokens, cookies per privileges | Can secrets be copied to another device? |
| Read device filesystem/app backups | Files, local DBs, backed-up secrets | Are OS encryption and backup policies enforced? |
| Read logs/traces or URL contents | Accidentally recorded access/refresh tokens | Are redaction, access restrictions, and retention applied? |
| Exploit backend bugs/SQL injection | Server credential stores, session mappings | Are DB rights, encryption keys, and process identities separated? |
| Compromise a workload or service account | RAM tokens, secret managers, credential caches | Are workload egress and scopes constrained? |
| Obtain a copy of a valid bearer token | Any location if leaked | What are TTL, audience, scope, revocation, and sender constraints? |

**Same name "XSS," different consequences:** malicious JavaScript can read `localStorage` and take the token elsewhere; with `HttpOnly` cookies, scripts usually cannot read the cookie string directly, yet **can still issue in-session requests** if app/browser permissions allow. Claiming "HttpOnly stops XSS completely" is false.

### Step 4 — Estimate Impact

The consequence of a token leak depends on:

- **Scope:** `orders.read`, `orders.write`, or `payments.refund`?
- **Audience:** one API or multiple resource servers?
- **Time window:** short-lived access token or multi-day refresh token?
- **Sender binding:** pure bearer or DPoP/mTLS where suitable?
- **Subject:** one user, one tenant, or a system-wide client?
- **Revocation:** how fast can you revoke/denylist/introspect?
- **Data:** public info, PII, financial assets, or internal operations?

### Step 5 — Select Controls and Storage

A sound choice often spans **multiple layers**: access tokens in backend memory, refresh tokens in an encrypted DB, encryption keys via KMS, session cookies in the browser, and audience/scope/object policies on APIs. Not all credentials have to sit in one place.

### Step 6 — Document Residual Risks

For instance, a BFF prevents **browser JavaScript from directly grabbing OAuth refresh tokens**; however, if an attacker hijacks the browser session, finds XSS, or gets RCE on the BFF, they can still abuse granted privileges. Residual risks belong explicitly in architecture docs and test plans, never hidden behind a "secure" label.

## 3. Properties to Compare When Selecting Storage

A single "secure ↔ insecure" axis cannot describe storage choices. Compare:

| Property | Meaning | Example |
| --- | --- | --- |
| **Persistence** | Does the token survive reloads, restarts, reboots? | `localStorage` persists longer than JS memory |
| **JS readability** | Can same-origin scripts read the token string? | `HttpOnly` cookies block direct JS reading |
| **Auto-submission** | Does the browser automatically attach the credential to requests? | Cookies attach per domain/path/site policy |
| **Sharing scope** | Single tab, origin, user profile, or backend instance? | `localStorage` shares across tabs per origin |
| **Theft on lost device** | Can credentials be extracted from disk/backups? | Mobile OS credential stores apply dedicated hardware/OS protections |
| **Runtime privileges** | Which process or service can use the secret? | Backend service accounts can read the token store |
| **Revocability** | How quickly can a leaked token be invalidated? | Opaque introspection vs. offline JWT TTL |
| **Auditability** | Can logs identify sessions/tokens without leaking secrets? | Auditing via protected IDs/fingerprints |

**Persistence** improves UX yet extends credential exposure windows on devices. **In-memory storage** shrinks on-disk footprints without eliminating XSS and impacts reload UX. **`HttpOnly` cookies** curb JS token extraction while adding CSRF/session management duties. Optimize for your actual threat model.

## 4. Comparing Browser Storage Options

| Location | Persistence | Directly Readable by Same-Origin JS? | Auto-Sent on Requests? | Prominent Threats |
| --- | --- | --- | --- | --- |
| **JavaScript memory** | Usually lost on reload/tab close | **Yes** if script can reach the variable/context | No, app adds `Authorization` | XSS can read/use it; reloads lose session |
| **`sessionStorage`** | Usually per tab/page session | **Yes** | No | XSS, browser profile/restore, tab lifecycles |
| **`localStorage`** | Survives reloads and browser restarts | **Yes** | No | XSS exfiltration, persistence of leaked tokens |
| **IndexedDB** | Persistent structured origin storage | **Yes**, via origin APIs and permissions | No | XSS/extensions, abuse of app logic |
| **Service Worker / Web Worker memory** | Tied to worker lifecycle; can be killed | Not always readable directly from window if isolated cleanly | Worker/app can use token | XSS can abuse messaging/APIs; worker tampering or leaks |
| **JS-readable cookie** | Per `Max-Age`/`Expires` | **Yes** if lacking `HttpOnly` | **Yes** per cookie policy | Both XSS exfiltration and CSRF |
| **`HttpOnly` cookie** | Per cookie lifetime | **Not directly readable** via `document.cookie` | **Yes** per cookie policy | CSRF, XSS session riding, off-JS cookie theft |
| **BFF: tokens on server, browser holds `HttpOnly` session cookie** | Per session policy | Cannot read OAuth tokens directly | Browser sends session cookie to BFF | BFF compromise, CSRF/XSS sending valid commands, session theft |

**Note:** "Readable by same-origin JS" means malicious scripts running with origin privileges can invoke storage APIs—tokens don't have to be global variables. Workers shift access boundaries yet **do not stop all XSS consequences**.

### 4.1. Why Is `localStorage` Frequently Warned Against?

Example SPA storing tokens:

```javascript
// Illustrates an anti-pattern only: DO NOT treat as a recommendation.
localStorage.setItem("refresh_token", refreshToken);
```

If the application has XSS:

```javascript
// PSEUDOCODE risk illustration: same-origin scripts can read stored data.
const stolen = localStorage.getItem("refresh_token");
// Attacker may attempt exfiltrating the secret externally.
```

Under bearer semantics, **a copied refresh token** can sustain access far longer than an access token if the AS permits. Even with rotation, a leaked refresh token remains an incident; rotation detects and limits certain replay cases rather than making XSS-accessible storage safe.

**Replacing `localStorage` with memory does not "cure" XSS either:** malicious scripts can still invoke APIs in the active session, hook token-fetching functions, or manipulate the UI; memory designs curb long-term off-device extraction without stopping in-place abuse.

## 5. Decision Tree by Architecture and Risk

```mermaid
flowchart TD
    START[Does the app need to hold OAuth tokens?] --> BACKEND{Trusted backend managing sessions?}
    BACKEND -->|Yes| BFF[Evaluate BFF first: server-side tokens, browser session cookie]
    BACKEND -->|No| DEVICE{Where does the app run?}
    DEVICE -->|Browser SPA| SPA[Minimize scope/TTL, consider memory and OAuth SDK; avoid refresh tokens]
    DEVICE -->|Mobile/native| MOBILE[OS Keychain/Keystore, token lifetime, and device policies]
    DEVICE -->|Desktop/CLI| CLI[OS credential store or suitable secret store]
    BFF --> BT{Refresh tokens present?}
    BT -->|Yes| STORE[Encrypted server token store + KMS/RBAC + rotation/revocation]
    BT -->|No| SESSION[Manage sessions and short-lived access-token cache]
    SPA --> THREATS[Assess XSS, token exfiltration, tab loss, and refresh policy]
    MOBILE --> THREATS
    CLI --> THREATS
    STORE --> FINAL[Enforce issuer, audience, scope, expiry, policy, and residual risks]
    SESSION --> FINAL
    THREATS --> FINAL
```

This is a **decision guide**, not a rigid mandate. Pure SPAs occasionally must hold OAuth tokens in the browser; mobile apps need offline access; services using Client Credentials need no refresh tokens at all. Decisions must stem from assets, behavior, and adversary capabilities—not framework preferences.

## 6. Browser SPAs: Memory, Web Storage, and Service Workers

### 6.1. Access Tokens in Memory

An SPA can receive an access token via Authorization Code + PKCE, hold it in memory, and attach Bearer headers only when calling APIs:

```javascript
// Minimal illustration: token comes from a flow-verified OAuth SDK.
// No localStorage/sessionStorage in this example.
let currentAccessToken = null;

export function setAccessToken(token) {
  currentAccessToken = token;
}

export async function getOwnOrders() {
  if (!currentAccessToken) throw new Error("Valid OAuth session required");
  return fetch("https://api.example.com/orders", {
    headers: {
      Authorization: "Bearer " + currentAccessToken,
      Accept: "application/json"
    }
  });
}
```

This illustrates **storage location and header attachment**, not a full OAuth SDK: you still need PKCE, `state`, issuer/client validation, token renewal, CORS, error handling, consent, logout, and XSS defenses. Module-scoped variables avoid direct exposure like `window.token`, yet **same-origin scripts with execution can abuse token-using functions**. Never emit tokens to logs, URLs, or analytics.

Pros: tokens generally disappear on reload/tab close, limiting persistence. Cons: must handle re-authentication/refresh gracefully, tabs do not auto-sync, and XSS remains a major threat.

### 6.2. How Do `sessionStorage` and `localStorage` Differ?

- `sessionStorage` binds to a page session/tab under browser rules; it is not an "XSS-proof secret area." Tab duplication and session restore behaviors must be tested on target browsers.
- `localStorage` persists longer and same-origin scripts with access can read it, letting a stolen refresh token sustain long-lived impact.
- **IndexedDB** handles richer data and transactions, yet is **not a secure enclave**. XSS can read the database with origin privileges.

Never adopt "encrypt tokens and store in `localStorage`" as a general solution if **the decryption key lives in the same JavaScript/origin**: an attacker controlling JS can extract the key or invoke app decryption/usage paths. Encryption helps when keys stay behind an **independent boundary**, yet cannot make an XSS-compromised origin trustworthy.

### 6.3. Do Web Workers / Service Workers Solve Everything?

Workers can isolate some state from window JavaScript using controlled message protocols. However:

- Malicious scripts can **send valid messages** asking the worker to call APIs or generate proofs within existing privileges.
- Worker scripts and message validation logic can be exploited; never trust messages solely because they come from "same-origin" code without validating commands, data flows, and actions.
- Service Workers have distinct lifecycles, updates, and persistence; never assume worker memory always survives.
- Workers **do not replace API authorization**, CSP, script-source controls, or refresh token policies.

A worker is **one extra isolation layer** inside a tested design, never an absolute vault.

### 6.4. Public Clients and Refresh Tokens

A browser SPA is a **public OAuth client**, unable to guard client secrets like a confidential backend. When an AS issues refresh tokens to public clients, OAuth Security BCP requires **refresh token rotation or sender-constrained refresh tokens** to detect/mitigate replay under applicable rules. The AS must also enforce lifetimes, inactivity policies, scope/resource limits, and revocation.

None of this **makes `localStorage` safe from XSS**. Under strict security needs, consider a BFF to keep refresh tokens out of the browser; if infeasible, accept and document residual risks alongside XSS hardening, least privilege, and session bounds.

## 7. `HttpOnly` Cookies: Stops Raw Reading, Not Session Riding

`HttpOnly` cookies are managed by the browser and auto-attached to requests matching host/path, `SameSite`, `Secure`, and cookie policies. Standard JavaScript cannot read `HttpOnly` cookie values via `document.cookie`, curbing **XSS string-extraction theft**.

However, if an attacker achieves XSS inside the app page, they can **make the browser send requests with the cookie attached**. Distinguish two goals:

1. **Preventing exfiltration:** stopping scripts from stealing secrets out of the browser for off-device use.
2. **Preventing session riding / action abuse:** stopping untrusted scripts/origins from triggering actions within a valid session.

`HttpOnly` helps with the first goal in many cases, **never solving the second goal alone**.

### 7.1. Session Cookies for a BFF

Example header when a backend sets a **random session identifier**, **not an OAuth refresh token**:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

Characteristics:

- `__Host-` prefix requires `Secure`, `Path=/`, and **no `Domain` attribute** in supporting browsers, curbing cookie injection and overly broad domain scoping.
- `Secure` restricts sending to HTTPS where supported; proper HTTPS/TLS and subdomain controls remain mandatory.
- `HttpOnly` prevents direct JS reads of the session ID.
- `SameSite=Lax` curbs certain cross-site CSRF vectors without **replacing CSRF protection** on mutations or same-site cross-origin cases.
- `Path=/` makes cookies attach across matching host paths; design routes and session boundaries properly.
- Omit `Domain` to keep cookies **host-only** rather than exposing them to unneeded subdomains.

`SameSite=Strict` blocks more cross-site contexts at the cost of login/navigation friction; `SameSite=None; Secure` fits only genuine cross-site cookie needs paired with strict CSRF/trust controls. Pick based on UX and threat model rather than copying one config everywhere.

### 7.2. Cookies Carrying Access/Refresh Tokens Differ from Session Cookies

When a server places **OAuth access or refresh tokens directly in cookies**, the browser still holds OAuth credentials—`HttpOnly` merely hides them from direct JS reads. This differs from a BFF storing tokens server-side and issuing only a **session identifier carrying no standalone OAuth authority**.

With a BFF, **keep refresh/access tokens server-side**: when a browser holds only a session ID and that session is revoked, the backend cuts off token usage cleanly, with clearer log/tracing boundaries and scope controls. Session cookies remain sensitive credentials requiring protection.

### 7.3. Session Fixation and Cookie Theft

`HttpOnly` cookies do not automatically stop:

- Pre-authentication fixed session IDs (session fixation).
- Cookie theft via malicious extensions, malware, browser exploits, or device compromise.
- Session hijacking across misconfigured TLS/proxies/redirects.
- Same-session API calls from XSS without reading the cookie.

Backends must **rotate session IDs after authentication**, enforce session expiry/idle timeouts, revoke on logout, apply risk checks, and secure cookie transport paths.

## 8. BFF: Moving OAuth Tokens Out of the Browser

A **Backend-for-Frontend (BFF)** is well worth considering when web apps must shield access/refresh tokens from browser JavaScript and can run a trusted backend.

```mermaid
sequenceDiagram
    participant USER as Browser
    participant BFF as BFF / confidential client
    participant AS as Authorization server
    participant STORE as Encrypted token store
    participant API as Orders API
    USER->>BFF: Sign in via UI
    BFF->>AS: OAuth/OIDC Authorization Code + PKCE + client authentication
    AS-->>BFF: Access/refresh tokens per policy
    BFF->>STORE: Store tokens securely per grant/session
    BFF-->>USER: Set-Cookie HttpOnly/Secure session
    USER->>BFF: GET /api/orders + session cookie
    BFF->>STORE: Look up token bound to verified session
    BFF->>API: Bearer access token with right audience/scope
    API-->>BFF: Return only user/tenant-authorized data
    BFF-->>USER: Authorized JSON data
```

### 8.1. What Are the Benefits of a BFF?

- Browser JavaScript **never directly receives OAuth refresh token strings**.
- Backend keeps client authentication credentials and refresh tokens inside an encrypted store.
- Tokens stay scoped to specific APIs/resources, avoiding broadcasting access tokens across browser tabs/origins.
- Central control point for refresh, rotation, revocation, and auditing; easier enforcement against retry races.
- Browsers can rely on short-lived session cookies instead of persisting OAuth tokens across reloads.

### 8.2. What Are the Risks of a BFF?

- The BFF becomes a high-value target: RCE/SSRF, dependency flaws, or DB/secret-manager misconfigurations can expose many tokens.
- An XSS-compromised browser can still **call BFF endpoints** under the active session. Backends must enforce policy/CSRF checks and never act as open proxies for arbitrary URLs.
- Exposing `/proxy?url=...` with client-chosen destinations invites **confused deputy/SSRF and Bearer token leaks** to attacker hosts. Allow only preconfigured upstreams with matching token audiences.
- Mismatched session-to-grant mappings in the session store create IDOR bugs leaking another user's/tenant's tokens.
- Concurrent token refreshes across multiple instances require **single-flight, rotation, and state consistency**.

**A BFF shifts risk rather than eliminating the threat model.** It moves secrets from the browser to the server, demanding matching backend security and operations.

### 8.3. Java-Style Pseudocode Example

```java
// PSEUDOCODE - illustrative API and class names, not a specific framework.
HttpResponse getOrders(HttpRequest request) {
    Session session = sessionService.verifyCookie(
        request.cookie("__Host-session")
    );
    if (session == null || session.isRevoked()) {
        return unauthorized();
    }

    // Grant ID comes from verified session, NEVER from request body/query.
    CredentialHandle handle = credentialStore.lookupForSession(
        session.grantId(), session.userId()
    );
    AccessToken token = tokenManager.getUsableAccessToken(
        handle,
        "https://api.example.com/orders",
        Set.of("orders.read")
    );

    // Send token only to configured Orders API, never arbitrary URLs.
    OrdersResponse result = ordersClient.getOwnOrders(token.value());
    return ok(result.allowedFieldsFor(session.userId()));
}
```

In production, `tokenManager` must protect refresh tokens, partition access-token caches by grant/client/audience/scope, serialize concurrent refreshes, validate AS token responses, and never log tokens. Resource servers **still validate access tokens and data permissions themselves**, never trusting a BFF blindly just because it is an internal backend.

## 9. CSRF, XSS, and CORS: Three Different Mechanisms

**Picking the wrong storage because XSS and CSRF are conflated** is a common mistake:

| Attack Capability | Bearer Access Token in JS Memory | `HttpOnly` Session Cookie + BFF |
| --- | --- | --- |
| XSS reads raw OAuth token | Possible depending on JS architecture and script privileges | Browser never receives OAuth tokens, reducing direct extraction |
| XSS calls APIs using active session | Possible | Still possible if scripts run in the same origin |
| Cross-site CSRF auto-sends credentials | Harder when JS must attach Bearer tokens unavailable to attacker | Must defend because cookies can attach automatically |
| XSS alters application data | Possible | Possible |
| CORS blocks cross-origin scripts from reading responses | Depends on CORS policy | Depends on CORS policy; not an authentication layer |

### 9.1. Defending BFFs Against CSRF

On mutation endpoints, combine controls per architecture:

1. Appropriate `SameSite` cookie flags without over-broadening `Domain`.
2. Server-bound **CSRF tokens** (synchronizer token or properly designed signed double-submit).
3. `Origin`/`Referer` or Fetch Metadata (`Sec-Fetch-Site`) validation per policy with explicit fallback and browser compatibility handling.
4. Block state mutations via `GET`; require appropriate HTTP methods and `Content-Type` on mutations.
5. Exact CORS allowlists—never reflect arbitrary origins with credentials enabled.
6. Backend authorization on every action and object.

Example JavaScript calling a same-origin BFF with a **server-issued, session-bound** CSRF token per design:

```javascript
// Illustrates BFF session + CSRF: zero OAuth tokens in JS.
await fetch("/api/orders/42/cancel", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": csrfTokenFromTrustedPageBootstrap
  },
  body: JSON.stringify({ reason: "duplicate-order" })
});
```

A JS-readable CSRF token **does not stop XSS**: same-origin malicious scripts can read it or issue requests. It protects against **cross-site request forgery** when the attacker **lacks same-origin script execution**. Each control addresses a different adversary.

### 9.2. CORS Does Not Protect a Stolen Bearer Token

CORS is a **browser policy** governing which origins' scripts may read responses from another origin. Non-browser HTTP clients or attackers holding a stolen bearer token can hit APIs directly **bypassing CORS completely**. APIs must verify signatures/status, audience, scope, and data permissions regardless of strict CORS settings.

### 9.3. XSS Defenses Independent of Storage

Prioritize:

- Context-aware output escaping/encoding (HTML/JS/URL); never feed untrusted input into dangerous sinks.
- Strong Content Security Policy (CSP) restricting inline scripts and script origins; consider Trusted Types where supported.
- Audits/controls on dependencies, third-party scripts, DOM APIs, and HTML rendering paths.
- Keeping tokens out of DOM, HTML attributes, URLs, console, source maps, and telemetry.
- Ongoing security testing with realistic XSS payloads rather than assuming a CSP header suffices.

## 10. Native Mobile: Keychain, Keystore, and Device Threat Models

Android/iOS apps often need credentials across restarts or offline periods. Unlike browsers, operating systems offer **credential storage APIs** tailored for app secrets:

| Platform | Suitable Storage | Considerations |
| --- | --- | --- |
| **iOS/iPadOS** | **Keychain**, picking suitable accessibility class and access groups | Device lock state, backup/migration, app group permissions, optional biometric gating |
| **Android** | Encrypt credentials with keys managed in **Android Keystore**; prefer hardware-backed when available | Device integrity, backups, OS versions, key invalidation, encryption, app permissions |
| **Desktop/native** | OS credential manager/Keychain/Secret Service or equivalent | Multi-user OS, disk encryption, backups, privileges, process compromise |

**Keystore is generally a key-management facility**, not a uniform API dumping plaintext refresh tokens directly. Android apps typically use a Keystore-protected AES key to encrypt token blobs in app-private storage via supported formats/libraries. Never roll your own cryptography or hardcode encryption keys in APKs.

### 10.1. Separating Access Tokens and Refresh Tokens

For native clients:

- **Access tokens:** usually short-lived; keep in app memory when feasible, never log, and avoid copying to unneeded components.
- **Refresh tokens:** if issued by AS and needed to persist sessions, store in OS credential storage/encryption with device-lock/backup policies and token rotation.
- **ID tokens:** extract only needed UI/session claims; avoid replicating full tokens across unnecessary caches.

Native clients are **public OAuth clients**; use **Authorization Code + PKCE** with the system browser and validated redirect URIs. Never embed shared client secrets inside app binaries as trusted secrets.

### 10.2. Lost Devices, Root/Jailbreak, and Malware

Keychain/Keystore raise the bar against disk extraction per platform guarantees, yet are not absolute shields against:

- Rooted/jailbroken devices or privileged malware.
- Runtime hooking/instrumentation or code injection in the app process.
- Users letting others unlock their device.
- Backups configured to migrate credentials unexpectedly.
- Leaks via logs or crash reporters despite encrypted storage.

For highly sensitive data, **user presence/biometric gating** can guard key access per OS support, yet local biometrics **do not equal a fresh OIDC `auth_time` or authorization-server MFA**.

### 10.3. Logout and Token Deletion on Mobile

Removing refresh tokens from Keychain/Keystore-backed storage **does not revoke grants at the AS**. Logout must combine local deletion, AS revocation where supported, ending local sessions, and handling unexpired access tokens per policy. After refresh token rotation, replace **the old value atomically with the new value** so crashes never revert to stale tokens.

## 11. Confidential Backend Clients: DB, Vault, and KMS Storage

Web backends can hold OAuth tokens for thousands of sessions/grants. Server storage choices should limit **blast radius** if one DB account, instance, or secret leaks.

### 11.1. Separating Encrypted Token Stores from Encryption Keys

Reference architecture:

```mermaid
flowchart TD
    BFF[BFF service identity] -->|Read record by grant/session| DB[(Encrypted credential records)]
    BFF -->|Request unwrap/decrypt with specific permissions| KMS[KMS / HSM]
    KMS -->|Key material/crypto op per policy| BFF
    BFF -->|Refresh token + client authentication| AS[Authorization server]
    AUDIT[Audit / monitoring] -->|Metadata only, no plaintext tokens| LOG[(Protected logs)]
    BFF -.-> AUDIT
    KMS -.-> AUDIT
```

A record may contain:

```text
session_or_grant_id
issuer_id
client_id
allowed_resource_ids
granted_scopes
encrypted_access_token
encrypted_refresh_token
encrypted_data_key_or_key_version
access_token_expires_at
refresh_token_expires_at_or_policy_reference
rotation_generation
last_used_at
revoked_at
```

This is a **conceptual schema**: never include raw tokens or encryption keys "for debugging." Under envelope encryption, DEKs are wrapped by KMS-managed keys; KMS usage rights should be isolated from and audited separately from DB read access if required by the threat model. **Encryption at rest helps only if an attacker does not simultaneously possess decryption rights.**

### 11.2. Scoping Access and Preventing Cross-Tenant Leaks

Protect:

1. Services may read only tokens belonging to the session/grant they currently serve; never look up by client-supplied `userId` without session binding.
2. Isolate production/staging credentials, DB principals, and KMS keys.
3. Restrict admin/debug exports, backup restores, and bulk credential reads.
4. Enforce RBAC/ABAC, short-lived workload identities, network segmentation, and KMS decrypt auditing.
5. Use secret managers/vaults for client authentication credentials; never hardcode secrets in repos, images, CI logs, or public `application.properties`.
6. Maintain plans for key rotation, re-encryption, grant revocation, and incident response if a KMS key or workload identity leaks.

### 11.3. AS Refresh Token Storage Differs from Client Storage

Distinguish both sides:

- **Authorization servers issuing opaque refresh tokens** can store **digests/HMACs of high-entropy random strings** to validate presentations without retaining plaintext.
- **Confidential clients must present the actual refresh token on the next redeem**, requiring storage that supports **safe recovery** (e.g., encrypted at rest and decrypted on use).
- **User passwords** require dedicated password hashing like Argon2id/bcrypt, distinct from hashing high-entropy random tokens.

Never dictate "every party must hash refresh tokens," as holding only an irreversible digest prevents the client from redeeming the token.

## 12. Service-to-Service: Do You Even Need Refresh Tokens?

A backend service using OAuth **Client Credentials** can normally mint fresh access tokens using its own workload identity and client authentication. RFC 6749 specifies that refresh tokens **should not be issued** in the Client Credentials flow. Hence many S2S systems **should avoid creating a refresh token store altogether** when unnecessary.

Instead:

1. Authenticate the workload to the AS using private-key JWTs, mTLS, federation/workload identity, or appropriate credentials.
2. Request access tokens **scoped strictly to the target API/resource and required scopes**.
3. Cache short-lived access tokens keyed by **issuer, client/workload, audience/resource, scope, and expiration**.
4. Renew near `exp` per policy with bounded retries when the AS is unavailable.
5. Never forward API A's token to API B; acquire separate tokens or use AS-sanctioned token exchange.

```text
cacheKey = (issuer, workloadClientId, targetAudience, grantedScopes)
token = cache.get(cacheKey)
if token absent or nearExpiry:
    token = authorizationServer.clientCredentialsGrant(
        targetAudience,
        requestedMinimalScopes,
        workloadAuthentication
    )
    cache.put(cacheKey, token, effectiveLifetime)
return token
```

**Never key caches solely by `client_id`** when a service calls multiple APIs, or you risk sending a validly signed access token with the **wrong audience**. Protect caches inside process/shared memory, and keep raw tokens out of metric tags, logs, and tracing.

### 12.1. Environment Variables, Config Files, and Container Secrets

Environment variables simplify credential injection yet remain exposed via process inspection, crash dumps, debug endpoints, or privileged ops tools. Config files can leak inside container images, backups, or artifacts. When using these channels, assess runtime permissions, secret rotation, logging, and lifecycle.

**Prefer workload identity and tightly scoped secret delivery** where available rather than long-lived client secrets baked into container images. Never assume "putting it in an env var encrypts it"; environment variables are merely a delivery mechanism into the process.

## 13. CLI and Desktop: Protecting Against History, Filesystem, and Cloud Sync

CLI/desktop apps differ from browsers because tokens can surface in shell commands, config files, or user filesystems.

Common risks:

- Tokens recorded in shell history: `mycli --access-token SECRET`.
- Tokens stored in `~/.mycli/config.json` with overly permissive read permissions.
- Files synced to cloud drives or unprotected backups.
- Debug mode, crash reports, or HTTP logs printing raw `Authorization` headers.
- Shared workstations where other OS users or malware read local files and process memory.

Options to consider:

- **OS credential stores** for refresh tokens/long-lived credentials when supported.
- **Memory** for short-lived access tokens.
- Config files holding **token references/metadata**, avoiding plaintext secrets.
- Strict file permissions, disk encryption, screen locks, and backup exclusions.
- Revocation/grant reset on user logout, OS account switch, or device loss.

CLIs must still use proper public/native OAuth flows such as Authorization Code + PKCE or Device Authorization Grant as supported by the AS; never fall back to the OAuth password grant simply to avoid proper credential storage.

## 14. Lifecycle: Storage Must Align with Expiration, Refresh, and Revocation

Storing tokens safely **without an exit strategy to end privileges** remains dangerous. Manage:

- **Access token TTL:** short enough for UX/API tolerances; offline JWTs can stay valid until `exp` on logout without revocation-aware checks.
- **Refresh token absolute/idle lifetime:** enforce maximum and inactivity bounds; never let rotating refreshes extend sessions forever by default.
- **Refresh rotation:** when the AS issues a new refresh token, the client replaces the old one; the AS maintains state to detect reuse where enforced.
- **Grant/session revocation:** handle user logout, password resets, lost permissions, lost devices, client compromises, and "logout everywhere."
- **Deletion at rest:** purge from credential stores, caches, and backups per retention policies; locate copies in telemetry.
- **Sender constraints:** with DPoP/mTLS, manage keys/certificates, rotation, and proof verification as well.

```mermaid
stateDiagram-v2
    [*] --> Issued: AS issues token under grant
    Issued --> Stored: Client saves in chosen store
    Stored --> Used: Present access token to matching API
    Used --> Stored: Token still valid
    Stored --> Refreshing: Access token near/at expiry
    Refreshing --> Stored: New AT + new RT if rotated
    Refreshing --> Reauth: invalid_grant / session ended
    Stored --> Revoked: Logout, reuse, compromise, or policy
    Used --> Revoked: Token/grant revoked
    Stored --> Expired: Absolute/idle lifetime ended
    Revoked --> Cleanup: Wipe credentials and caches
    Expired --> Cleanup
    Reauth --> Cleanup
    Cleanup --> [*]
```

### 14.1. Refresh Token Rotation and Race Conditions

In multi-instance BFFs, two requests can notice an expiring access token and present the **same old refresh token**. When the AS enforces rotation and reuse detection, the second request can look like replay and revoke the whole grant.

Design requirements:

1. **Single-flight refresh** per session/grant or distributed coordination.
2. Token store updates access/refresh tokens plus generation/version **atomically**.
3. If the refresh response is lost after AS consumption, never infinitely retry the old token; follow recovery/re-authorization policy.
4. Never keep both old and new RTs indefinitely "as a fallback."

This is a **lifecycle and state-management problem**, never solved merely by moving from a database to Redis or cookies to memory.

## 15. Token Theft, Replay, and Sender-Constrained Tokens

A stolen bearer token can be replayed against APIs with **matching audience and scope** until expiration. Good storage lowers theft probability without eliminating impact once an attacker holds the token.

Impact-limiting layers:

| Control | What It Protects | Does Not Replace |
|---|---|---|
| **HTTPS/TLS** | Limits eavesdropping on the wire | XSS, malware, log leaks |
| **No logging/URL tokens** | Eliminates accidental secret copies | Runtime/server theft |
| **Minimal scopes** | Bounds actions attacker can perform | Token validation and object checks |
| **Restricted audience** | Limits which APIs accept the token | Token protection at target API |
| **Short TTL** | Shrinks usable window for leaked tokens | Immediate revocation when needed |
| **Refresh rotation/reuse detection** | Curbs and detects refresh token reuse | Stopping full runtime compromise |
| **Introspection/denylist** | Helps block revoked tokens | Owner/tenant authorization |
| **DPoP/mTLS sender constraint** | Binds access token usage to matching key/cert | Stopping XSS/RCE completely or omitting `aud`/`scope` checks |

### 15.1. DPoP and Storing the Private Key

With DPoP (RFC 9449), clients sign per-request proofs; resource servers validate the bound key proof, HTTP method, URI, timestamp, access-token hash, and replay protections per profile. Protect the **DPoP private key** appropriately (e.g., non-exportable hardware/OS/WebCrypto keys where supported).

If an attacker steals only the **access token string** without the key, off-device replay is blocked. Yet if XSS controls the client runtime and induces legitimate code to generate proofs, the attacker can still abuse privileges **within the active session**. **Sender constraints do not cure XSS**, and APIs must still validate issuer, audience, scope, expiration, and object permissions.

With mTLS-bound access tokens, resource servers check certificate bindings; keep workload keys/certificates inside KMS/HSM or dedicated key protection systems. Never assume every `Authorization: Bearer` header is plain bearer if certificate-bound profiles apply: know your token profile.

## 16. Case Study 1: Internal Reporting SPA

**Context:** An SPA renders sales charts; access token `aud=reports-api`, `scope=reports.read`, short TTL. Users want sessions to survive page reloads. The team proposes storing access/refresh tokens in `localStorage`.

**Threat model:**

- The app uses JS dependencies and dashboard plugins, making XSS/supply-chain scripts a realistic risk.
- Tokens only read reports, yet data sensitivity varies across tenants.
- A copied refresh token can extend access far longer than an access token.
- The team can operate a dedicated BFF and accept moderate backend overhead.

**Justified choice:** prefer a **BFF** keeping OAuth tokens server-side while the browser holds an `HttpOnly` session cookie. Sessions survive reloads without placing refresh tokens in Web Storage. The BFF defends CSRF, sessions, and the token store; APIs verify audience, scope, and tenant.

**Residual risks:** XSS can still invoke BFF APIs during the active session; BFF compromise affects many tokens. Apply frontend and backend hardening, rate limits, auditing, and minimal permissions.

**If a BFF is impossible:** in-memory tokens + Authorization Code/PKCE, strong XSS mitigations, short TTLs, and AS-compliant public-client refresh policies can be acceptable after evaluation. Never claim `localStorage` is "safe because the access token is a signed JWT."

## 17. Case Study 2: High-Value Refund System

**Context:** A financial portal exposes `payments.refund`; leaked tokens could let attackers trigger high-impact payouts.

**Threat model:**

- High-value scope requiring strict object/amount authorization.
- Browser XSS risk and potential malware on employee workstations.
- Prolonged sessions must not retain refund capability indefinitely without re-authentication.

**Recommended design:**

1. BFF/confidential client holds OAuth tokens in a server-side encrypted store with KMS/RBAC.
2. `Secure`/`HttpOnly`/`SameSite` session cookies matching flows; CSRF defense on all mutations.
3. Access tokens dedicated solely to Billing API, minimal scope, short TTL; consider operation-specific tokens and step-up authentication.
4. API enforces user, owner/tenant, limits, idempotency, order state, and live permissions—never just `scope=payments.refund`.
5. Fast revocation policy, anomaly monitoring, rotation/expiry, and sender-constrained tokens per threat model.

**Residual risks:** a compromised BFF or hijacked active admin session remains dangerous. Add business/transaction approvals where risk demands rather than assuming "tokens in KMS cannot be abused."

## 18. Case Study 3: Offline-Capable Mobile App and Lost Devices

**Context:** A mobile sales app needs API access across launches even when users do not re-run OAuth login every time.

**Threat model:** lost phones, app data backups, rooted/jailbroken devices, crash reports, shared devices, and long-lived refresh tokens.

**Choice:** access tokens in memory; refresh tokens (if issued by AS) stored in **Keychain (iOS)** or encrypted with keys protected by **Android Keystore** per OS features. Use Authorization Code + PKCE, rotation/sender constraints for public clients per Security BCP, expiry/idle timeouts, and revocation on logout/device loss.

**Residual risks:** attackers controlling the process/runtime or unlocked devices can still use the active session. Local biometric gating is a device control and does not independently create an OP MFA event.

## 19. Case Study 4: Service-to-Service Batch Job

**Context:** `inventory-sync` runs periodically and calls Pricing API with `prices.read`.

**Threat model:** CI/CD log credential leaks, overly broad Kubernetes secrets, process dumps, cross-API shared caches, and attackers calling Pricing API with stolen tokens.

**Choice:** **Client Credentials** via workload identity/private keys/mTLS; AS mints short-lived access tokens for `aud=pricing-api`, `scope=prices.read`. Cache access tokens in memory keyed by issuer/client/audience/scope; usually **no refresh token is needed**. Keep secrets in credential managers, never in images or logged `env` dumps.

**Residual risks:** if the service account/workload is compromised, attackers can request new tokens within granted privileges; apply least privilege, egress restrictions, and anomaly detection.

## 20. Decision Matrix and Residual Risk Assessment

Record decisions with **rationales and prerequisites** rather than arbitrary scores like "cookies 10/10 secure."

| Architecture / Goal | Candidate Storage | Primary Adversaries | Mandatory Controls | Residual Risks to Accept |
| --- | --- | --- | --- | --- |
| Pure SPA, UX across reloads | Memory or browser storage per risk review | XSS / third-party JS | PKCE, CSP/XSS defense, TTL, scope, refresh policy | XSS can abuse active tokens; memory is volatile |
| Web with BFF, long-lived sessions | Server-side OAuth tokens; `HttpOnly` session cookie | XSS, CSRF, BFF compromise | Session/CSRF controls, KMS/RBAC, rotation, API authz | XSS session riding; centralized server secrets |
| Native mobile | Access token in memory; refresh in OS credential store | Device loss, malware, backups | Keychain/Keystore, device policies, revocation, rotation | Runtime compromise, unlocked device |
| CLI/desktop | OS credential store; access token in memory | Filesystem/history/backups | OS permissions, log redaction, login/revocation | Compromised user workstation |
| S2S Client Credentials | Short-lived access token cache; workload secret manager | Service account/CI compromise | Workload auth, audience/scope, egress, logging | Compromised workload can mint new tokens |
| AS managing opaque RTs | Server-side digest/HMAC and grant state | DB dump, replay | High entropy, atomic rotation, client binding | Compromised AS or key/policy |

**Risk cannot be reduced to one universal number.** Organizations may rate "high/medium/low" via **likelihood × impact**, yet must state explicitly:

- Adversary assumptions (XSS only, or backend RCE too?).
- Impact of losing an **access** vs. **refresh** token.
- Actual revocation latency rather than wishful targets.
- Control owners across app, identity, infrastructure, device, and SOC teams.
- Test evidence and triggers for re-review when architecture evolves.

### 20.1. Example Architecture Decision Record (ADR)

```yaml
decision: BFF holds OAuth access/refresh tokens server-side
application: orders-web
assets:
  - per-user-grant refresh token
  - access token with scope orders.read
threats:
  - XSS can read browser Web Storage
  - browser extensions can access frontend data
  - backend RCE/DB compromise requires dedicated controls
controls:
  - host-only HttpOnly Secure SameSite session cookie
  - CSRF tokens and Origin/Fetch Metadata policies for mutations
  - encrypted token store and KMS authorization
  - refresh rotation, atomic updates, and revocation
  - API checks issuer, audience, scope, and tenant
residual_risks:
  - XSS can issue requests through BFF session
  - BFF RCE can use runtime tokens
review_triggers:
  - adding write or payment APIs
  - changing OAuth provider or client classification
  - changing session duration or token lifetimes
```

This is an **illustrative ADR**, not an automated deployment config. Controls listed under `controls` must be implemented, tested, and assigned real operational owners.

## 21. How Should You Test Storage Choices?

Test plans must mirror **adversary capabilities** instead of testing only "login succeeds."

| # | Test Case | Expected Result |
| --- | --- | --- |
| 1 | Reload SPA tab using in-memory access tokens | Token does not persist beyond design; policy-compliant reauth/renewal |
| 2 | Origin-privileged script tries reading `localStorage`/IndexedDB | Risks surfaced; refresh tokens never stored contrary to ADR |
| 3 | Script calls `document.cookie` on `HttpOnly` session cookie | Cookie value unreadable directly |
| 4 | XSS sends requests via active BFF session | System never claims HttpOnly blocks this; API enforces policy and limits blast radius |
| 5 | Cross-site POST to BFF mutation endpoint | Rejected by CSRF/Origin/Fetch Metadata policies |
| 6 | Cookie accidentally configured with extra `Domain` | Cookie prefix/config tests catch overly broad scope |
| 7 | Cross-origin request with `Authorization` | Proper CORS and API still validates token independently |
| 8 | Access token in URL/logs/traces | Redaction/filtering prevents token exposure |
| 9 | Service A uses `aud=A` token against API B | API B rejects despite valid signature |
| 10 | Validly signed JWT lacking scope or wrong tenant | API rejects via object-level authorization |
| 11 | Opaque introspection returns `active=false` | API denies protected data |
| 12 | AS/introspection unavailable | Fails closed or uses valid unexpired cache per policy; never auto-allows |
| 13 | Rotated old refresh token re-presented | AS rejects; proper reuse policy/auditing |
| 14 | Two BFF instances refresh same grant concurrently | Single-flight and atomic state updates |
| 15 | Client saves new RT then crashes/restarts | Token state stays consistent per recovery policy |
| 16 | User logs out/revokes from another device | Session/refresh grant handled and access token bounded by TTL/revoke SLA |
| 17 | DB backup read without KMS permission | Tokens cannot be decrypted where separation is required |
| 18 | Another service requests a different grant/user's token | RBAC/ABAC and session binding deny |
| 19 | Mobile backup/restore to another device | Credentials do not migrate contrary to device policy |
| 20 | Root/jailbreak/runtime instrumentation | Document OS storage limits and high-risk response |
| 21 | DPoP-bound token missing proof or wrong key | API rejects; never downgrades to plain bearer |
| 22 | Token with `exp` exceeding policy, wrong issuer/audience | Resource server rejects |
| 23 | Stale token/cache lingering after rotation or logout | Cleanup/invalidation executes per policy |
| 24 | KMS key rotation and backup restore | Tokens stay usable/revoked properly without widening decrypt rights |

Combine **unit tests** for token managers/session policies, **integration tests** against AS and APIs, **failure injection** (timeouts, lost refresh responses, crashes, stale caches), and **security reviews** against browser/device/backend threats. Finding "no tokens in localStorage" **is not enough to conclude** your architecture resists token theft and replay.

## 22. Threat-Model-Driven Token Storage Checklist

Before production, verify:

1. **What assets are stored?** Access tokens, refresh tokens, ID tokens, or session cookies; what are their scopes/audiences/TTLs and impact?
2. **How strong is the adversary?** Can they run XSS, launch CSRF, read extensions/backups, compromise devices, read logs, get backend RCE, or abuse service credentials?
3. **Who truly needs raw tokens?** Can a BFF let the browser hold only a session cookie?
4. **Is persistence required?** If yes, are UX vs. exfiltration/replay trade-offs documented?
5. **Are cookies configured cleanly?** `Secure`, `HttpOnly`, `SameSite`, host-only, prefixes, rotation, and session expiry?
6. **Are CSRF/XSS prevented independently?** Never treating HttpOnly, SameSite, CORS, or CSP as silver bullets?
7. **Do mobile/CLI use OS credential stores?** Evaluated backups, device locks, root/runtime compromise, and logout?
8. **Are backend stores protected?** Encryption at rest, KMS, least-privilege workload identity, separated DB/decrypt rights, auditing, and backups?
9. **Are refresh tokens protected properly?** Client/grant binding, rotation or sender constraint per client type, absolute/idle expiry, and reuse detection?
10. **Does S2S even need refresh tokens?** Under Client Credentials, can workloads mint fresh access tokens instead of adding long-lived secrets?
11. **Do APIs validate independently?** Issuer, signature/opaque status, token type, `aud`, `exp`, scope, and owner/tenant permissions?
12. **What if a token is copied?** Are TTLs, revocation, logging, DPoP/mTLS, alerts, and response plans enough to bound blast radius?
13. **Are secrets leaking elsewhere?** Kept out of URLs, logs, crash reports, metrics, analytics, source code, and support tickets?
14. **Is the decision evidenced?** Recorded ADR/threat model, clear control owners, negative tests, and review triggers?

**Conclusion:** There is no universal "safest storage" for every token and every application. **Threat-model-driven storage** means explicitly defining whether adversaries can **steal secrets, ride active sessions, or compromise workloads**, then picking storage and lifecycles accordingly. Browser memory limits persistence without eliminating XSS; `HttpOnly` cookies curb direct extraction without stopping session riding/CSRF; BFFs keep OAuth tokens out of browsers while requiring server security; mobile apps need OS credential stores; backends need encryption, KMS, and tight permissions. Finally, **issuer/audience/scope validation, object-level authorization, expiry/revocation, and replay defenses** remain mandatory regardless of where tokens reside.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): public/confidential clients, access/refresh tokens, grants, and scopes.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): transmitting bearer access tokens, TLS, and preventing token disclosure.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh token protection, rotation, sender constraints, and OAuth threats.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): protecting Authorization Codes for public clients.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens and proof verification.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access/refresh tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking opaque token status.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims and format.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): token type, audience, and claims for JWT access tokens.
- [OWASP HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html): Web Storage and browser API risks.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session IDs, cookies, logout, and fixation.
- [OWASP Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF tokens, origin checks, and defense in depth.
- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): output encoding and XSS prevention.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth clients, token handling, and practical mitigations.
