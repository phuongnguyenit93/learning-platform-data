# Token storage across browser, mobile, and server

## 1. Why does storage location determine security?

In many systems, tokens act as bearer credentials: whoever obtains a token and presents it properly can act under the identity or permissions it represents. JWT signatures, HTTPS, or short lifetimes cannot save a token if the application stores it somewhere easy to read, accidentally writes it into logs, or allows another component to use it out of scope.

Token storage is a trust-boundary decision. Browsers have JavaScript and multiple storage mechanisms sharing an origin; mobile devices have OS-managed secure vaults; servers have secret managers, KMS, databases, and process memory. Each environment has a different threat model, so there is no single storage location appropriate for all token types.

A design must answer:

- Who does the token represent: a user, an application, a tenant, or a workload?
- Is the token a short-lived access token, a long-lived refresh token, an API key, or a service-calling credential?
- Which component needs to read the token to send requests? JavaScript, a native app, a backend, or a worker?
- Can an attacker read memory, execute same-origin scripts, extract device backups, access logs, or compromise a server?
- Is the token encrypted at rest, permission-bounded, rotated, revoked, and deleted on time?
- When a user logs out, loses a device, or has permissions revoked, where must copies of the token be invalidated?

The general principle is to store tokens where the fewest components can access them, keep lifetimes as short as business needs allow, and restrict permissions to their exact intended use. Do not treat disk encryption or database encryption as sufficient if an untrusted process can still read the token.

## 2. Classifying tokens before choosing storage

Do not treat every string called a token the same way. Exposure likelihood and impact vary by type.

| Type | Purpose | Storage characteristics |
|---|---|---|
| Access token | Call resource APIs | Usually short-lived; scoped to needed scopes/audiences; may reside in memory while active |
| Refresh token | Obtain new access tokens | Long-lived value, high risk; requires strict protection, rotation, and reuse detection |
| ID token | Prove authentication result to the client | Used to confirm identity; do not use by default instead of an access token to call APIs |
| API key | Identify or authorize an integration | Can be long-lived; requires secret management, scoping, expiration, and rotation |
| Client secret | Authenticate a confidential client with the authorization server | Stored only in controlled server environments; never embedded in browsers or publicly distributed mobile apps |
| Service/workload credential | Allow services to call services or cloud APIs | Prefer platform-issued identities and short-lived credentials |
| Opaque session token | Reference a server-side session | Server holds session state; client holds only a random, unpredictable identifier |

JWT is a token format, not a storage method. A JWT can be an access token or an ID token; an opaque token can also be an access token. Storage choices must be based on purpose, sensitivity, lifecycle, and which component needs to use the token.

Also distinguish two server-side situations:

1. **Server issuing or verifying the system's own tokens:** may only need signing keys, issuer/audience configuration, and revocation state; does not necessarily store every JWT access token.
2. **Server storing user-granted tokens to call external services:** for example, OAuth refresh tokens for a storage or calendar provider. The server must retain that secret to act on the user's behalf; it usually must encrypt it using separately managed keys.

## 3. Threat model for token storage

Common token exposure paths:

| Attack path | Impact | Primary controls |
|---|---|---|
| XSS or third-party scripts | Reads tokens accessible to JavaScript or sends requests on the user's behalf | Mitigate XSS, CSP, dependency control; avoid placing long-lived tokens where JS can read them |
| CSRF | Browser automatically sends session cookies to unintended endpoints | SameSite, CSRF tokens, Origin/Referer checks, and no state-changing GET requests |
| Lost or rooted/jailbroken mobile device | Reads files, backups, or tampers with processes | Keychain/Keystore, encryption, backup restrictions, short-lived tokens, and risk detection |
| Compromised server or container | Reads tokens in memory, files, environment, or secret store | Least-privilege processes, short-lived credentials, secret manager, workload isolation, and monitoring |
| Logs, traces, crash reports | Tokens copied to observability or support systems | Redaction at source; do not log Authorization, cookies, or sensitive bodies |
| URL, query string, or referrer | Tokens saved in history, proxies, analytics, or Referer | Never pass bearer tokens in URLs |
| Backups, sync, and shared devices | Tokens persist outside application lifecycle | Backup exclusion rules, data clearing, logout, and server-side revocation |
| Clipboard, screenshots, notifications | Tokens or auth codes exposed to other apps or observers | Do not display tokens; restrict copying; never place secrets in notifications |
| Malicious dependencies or extensions | Reads data in application context | Least privilege, supply chain controls, and origin/process isolation |

Identify what the adversary is targeting. If the goal is stealing a refresh token to maintain persistent access, reducing only the access token lifetime is insufficient. If the goal is executing transactions via an active session, storing a token in an HttpOnly cookie does not stop XSS from sending requests on the user's behalf. If a server suffers full code execution compromise, encrypting tokens inside the same process typically will not prevent an attacker from using tokens after the application decrypts them.

## 4. Browser: storage options

Browsers offer several mechanisms, but data persistence must be distinguished from JavaScript readability.

| Location | Lifecycle and scope | Readable by same-origin JS? | Assessment for tokens |
|---|---|---|---|
| In-memory variable | Typically lost on reload/tab or process close | Yes, within running context | Reduces persistent storage; active XSS can still steal or use it |
| sessionStorage | Per origin and tab; usually ends when tab closes | Yes | Does not stop XSS; may suit temporary data if risk is accepted |
| localStorage | Persists across browser restarts; per origin | Yes | Unsuitable for keeping refresh tokens or long-lived secrets under XSS risk |
| IndexedDB | Structured storage, persists across sessions | Yes | Not a secret vault; same-origin scripts can read it |
| Cache API / service worker storage | Caches requests/responses or app data | Accessible via same-origin script/service worker | Do not cache Authorization headers or responses containing tokens without explicit justification |
| HttpOnly Cookie | Managed and auto-sent by browser per domain/path/attributes | Not directly readable by JavaScript | Useful for session cookies/BFF; requires CSRF protection and scope configuration |
| Non-HttpOnly Cookie | Sent by browser per cookie rules | Yes | Should not be used for sensitive bearer tokens if JavaScript does not need to read them |

### 4.1 localStorage and sessionStorage

localStorage persists across browser sessions and can be accessed by any script running in the same origin. An XSS payload, compromised third-party dependency, or suitably privileged extension can read the token value and exfiltrate it. sessionStorage limits lifetime and scope to a tab, but it remains readable by same-origin JavaScript; it is not an XSS defense.

Avoid storing long-lived refresh tokens in localStorage. Encrypting a token with a key that JavaScript can also access usually fails to solve the problem: malicious script can steal both the token and the key, or invoke the application's own decryption function.

### 4.2 IndexedDB and Cache API

IndexedDB suits large, structured application data or offline needs. It is not designed as a secret vault against same-origin scripts. Cache API and service workers can retain responses beyond page lifetime; if authentication responses or Authorization headers are cached, tokens may persist unexpectedly.

Cache only data needed for offline capability and clearly classify what may be stored. Avoid caching responses containing access tokens, refresh tokens, session secrets, or sensitive personal data. Implement cache clearing on logout, account switch, or permission changes.

### 4.3 In-memory variables

Keeping access tokens in memory reduces how long tokens reside in persistent storage and prevents tokens from remaining after closing the browser. However, tokens can still be read by active XSS, debuggers, extensions, or scripts executing in the page context.

This model is generally preferable to storing long-lived access tokens in localStorage when an SPA must call APIs directly. Combine short-lived access tokens, minimal scopes, CSP, Trusted Types where appropriate, third-party script control, and a secure refresh flow. If page reloads lose the token, design an explicit session-recovery flow instead of silently moving long-lived refresh tokens into localStorage.

## 5. Browser: cookies, CSRF, and the BFF pattern

Cookies with the HttpOnly attribute prevent JavaScript from reading the cookie value. Secure ensures cookies are sent only over HTTPS. SameSite controls certain cases where cookies are sent in cross-site contexts. Path and Domain restrict where the browser sends cookies; avoid overly broad Domain values unless cross-subdomain sharing is required.

Example session cookie:

~~~http
Set-Cookie: __Host-session=opaque-random-value; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

The `__Host-` prefix requires the cookie to be `Secure`, have `Path=/`, and omit the `Domain` attribute in browsers enforcing these rules. Use a random, unpredictable session ID; the server maintains session state and can revoke it. Do not place long-lived access tokens directly into cookies solely because cookies support HttpOnly.

### 5.1 HttpOnly does not eliminate all XSS risks

HttpOnly blocks scripts from reading cookie values, yet an XSS script can still send requests from the browser while the cookie is automatically attached. Thus, XSS can still perform actions under the user's session, read responses accessible to the page, or alter displayed content.

HttpOnly primarily reduces the ability to exfiltrate a cookie for use on another device. Continue defending against XSS with output encoding, context-aware sanitization, CSP, dependency governance, and avoiding dangerous APIs.

### 5.2 Cookies and CSRF

Cookies are sent automatically by browsers according to domain/path/SameSite rules. This creates CSRF risk if another site can cause the browser to send state-changing requests to the API.

Typical protective layers include:

- Set appropriate SameSite. Lax is often a balanced default; Strict may disrupt navigations arriving from external sites; None requires Secure and should be used only when cross-site cookies are needed.
- Use CSRF tokens via the synchronizer token pattern or a securely designed double-submit cookie pattern.
- Verify Origin, and Referer where appropriate, on state-changing requests.
- Never use GET for state-changing operations.
- Configure CORS accurately; never reflect arbitrary Origins and never allow credentials with wildcard origins.
- Scope cookies tightly using Host/Path/SameSite and avoid broad domain scopes.

CORS is not a CSRF defense. CORS primarily controls whether JavaScript from another origin may read a response; certain requests can still be sent even if the browser blocks the script from reading the response.

### 5.3 Backend for Frontend (BFF)

For browser applications, the BFF pattern is often a strong choice for keeping access/refresh tokens server-side. The browser holds only an HttpOnly session cookie; the BFF stores OAuth tokens on the server and calls APIs on behalf of the browser.

Basic flow:

~~~text
Browser
  |  session cookie (HttpOnly, Secure, SameSite)
  v
BFF / application backend
  |  access token / refresh token stored server-side
  v
Authorization server and Resource API
~~~

Benefits:

- OAuth tokens are never exposed to JavaScript or browser storage.
- The BFF can enforce per-user scopes, audiences, quotas, and authorization.
- Sessions can be revoked server-side without clearing tokens from all browser storage.
- Provides a single control point for logging, refresh, timeouts, and dependency calls.

The BFF is also responsible for protecting session cookies and defending against CSRF. Do not let BFF endpoints turn into arbitrary proxies; authorize every operation, restrict target URLs/hosts, and never allow the browser to specify arbitrary access tokens or destinations.

### 5.4 When does an SPA hold access tokens directly?

An SPA may need to call resource servers directly. In that case, consider:

1. Using OAuth Authorization Code Flow with PKCE for public clients; do not use the implicit flow for new applications.
2. Keeping short-lived access tokens in memory.
3. Avoiding long-term refresh token storage in localStorage. If a provider supports refresh tokens for browser public clients, require rotation/reuse detection and carefully evaluate storage policy.
4. Restricting access token audience, scope, and lifetime.
5. Using an exact CORS allowlist; CORS does not replace API authorization checks.
6. Minimizing XSS and third-party scripts; providing logout mechanisms and handling token expiration.

If an application needs persistent sessions and long-lived refresh tokens, a BFF usually reduces token exposure surface compared to storing refresh tokens in JavaScript-accessible storage.

## 6. Mobile: storing tokens using OS security mechanisms

Mobile apps can be reverse-engineered, backed up, debugged, or run on rooted/jailbroken devices. File sandboxing isolates an app from other apps under normal conditions, but files inside the sandbox must not be treated as secret vaults resistant to privileged device access.

Common options:

| Platform | Mechanism | Usage |
|---|---|---|
| iOS / iPadOS | Keychain Services | Store refresh tokens or secrets; choose appropriate accessibility class and restrict sync/backup |
| Android | Android Keystore | Generate or protect encryption keys; private keys may be non-exportable from Keystore |
| Android | Encrypted storage using Keystore-backed keys | Encrypt token data; manage key lifecycle and handle key invalidation |
| Both | Process memory | Hold access tokens while calling APIs; clear references on logout or session end |

Do not store tokens in plain SharedPreferences, JSON files, unencrypted SQLite databases, logcat, crash logs, or configuration files. When using a secure storage library, understand how it actually uses Keychain/Keystore, whether insecure fallbacks exist, and whether data is included in backups or cloud sync.

### 6.1 iOS Keychain

Keychain is an OS service for storing sensitive items such as passwords, keys, and tokens. When storing refresh tokens:

- Choose an accessibility class matching whether the app needs access while the device is locked.
- Consider disabling iCloud Keychain sync; session tokens should generally not sync unintentionally to other devices.
- Use access controls bound to the device or user authentication if business requirements dictate.
- Handle item deletion, keychain restores, or device state changes.
- Never embed tokens or secret keys in binaries, plists, or assets.

Biometrics can gate Keychain access through OS policy. Do not store biometric templates yourself or treat a UI biometric prompt result as an authentication token for the server.

### 6.2 Android Keystore

Android Keystore can generate keys and perform cryptographic operations without private keys leaving OS management or secure hardware when supported by the device. One design pattern is generating an AES key in Keystore, encrypting the refresh token with it, and storing the ciphertext in app private storage.

Considerations:

- Check actual key protection level; not all devices have StrongBox or hardware-backed security.
- Handle key invalidation, lock-screen changes, backup/restore, and uninstallation.
- Exclude ciphertext or session data from Android backups if no secure recovery mechanism exists.
- Never store the encryption key alongside the ciphertext in plaintext.
- Do not rely on root detection as the sole defense; it can be bypassed and causes false positives.

### 6.3 Biometrics and device locks

Face ID, Touch ID, or Android BiometricPrompt can require user verification before decrypting or using a key. Biometrics here act as a local key access control layer; the server still must validate tokens, check permissions, and potentially require step-up authentication for sensitive operations.

If a device is compromised while the app is open, an attacker can act within the unlocked context. Limit session lifetimes, require re-authentication for critical actions, and support server-side session revocation.

## 7. OAuth on mobile and public clients

Mobile apps distributed to user devices are public clients: users can unpack, analyze, or modify the binary. A client secret cannot be reliably kept confidential inside a mobile app.

For OAuth/OIDC sign-in, the standard pattern includes:

1. Opening the authorization request using the system browser or an OS-managed browser mechanism.
2. Using Authorization Code Flow with PKCE.
3. Validating `state` to bind the response to the initiated login session; validating `nonce` when using OIDC ID tokens.
4. Using an exact registered redirect URI; preferring Universal Links/App Links or provider-supported redirect mechanisms.
5. Exchanging the authorization code with the PKCE verifier for tokens.
6. Holding the access token in memory and storing the refresh token in Keychain/Keystore or secure storage built upon them.
7. Rotating refresh tokens if supported by the authorization server; handling reuse detection and invalid-token errors.

Never embed client secrets in the app, never build custom OAuth logins in embedded WebViews if disallowed by the provider, never pass codes/tokens over unprotected deep links, and never log tokens into analytics. PKCE protects the authorization code against certain interception attacks; it does not encrypt tokens after they are issued.

## 8. Server: storing secrets and tokens as high-value data

Servers may need to hold:

- Client secrets or private keys to authenticate with authorization servers.
- User refresh tokens to call third-party services.
- Provider API keys.
- Short-lived workload access tokens.
- Self-issued session or opaque tokens.

### 8.1 Prefer secret managers and workload identity

Never commit secrets to Git, Docker images, frontend bundles, shared configuration files, or deployment scripts. Avoid storing long-lived secrets in environment variables if the platform can provision secrets via a secret manager or workload identity; environment variables can appear in process inspection, crash dumps, or diagnostic tools.

Prefer:

- Workload identity or managed identity so services obtain short-lived credentials without static keys.
- Secret manager/Vault to distribute secrets with least privilege, audit logging, and rotation support.
- KMS/HSM to manage encryption or signing keys separately from application code.
- Separate credentials per environment, service, and tenant where appropriate; never share one system-wide API key across all functions.
- Grant secret read permissions only to processes that actually need them; separate secret read permissions from secret administration permissions.

If secret files are unavoidable, restrict filesystem permissions, exclude them from images and source control, protect backups, rotate them, and delete old copies securely upon replacement. Never print secret contents during configuration checks.

### 8.2 Encrypting tokens when stored in a database

If a server must reuse an original token to call a provider, the database must not store plaintext. Use envelope encryption:

1. Generate a data encryption key (DEK) for the record or group of records.
2. Encrypt the token with the DEK using an authenticated algorithm such as AES-GCM or an appropriate AEAD mechanism.
3. Encrypt the DEK with a key encryption key (KEK) managed in KMS/HSM.
4. Store the ciphertext, nonce/IV, authentication tag, key version, and encrypted DEK.
5. When reading, an authorized service asks KMS to decrypt the DEK and then decrypts the token in memory.

Never invent custom encryption algorithms. Use maintained cryptographic libraries, unique nonces per algorithm requirements, and verify authentication tags. Never reuse the same key across unrelated purposes such as data encryption, token signing, and log HMACs.

Include key versions for rotation. When rotating a KEK, DEKs can be rewrapped without decrypting and re-encrypting every token; when rotating a DEK, implement procedures to read old versions and write new ones. Protect both ciphertext and metadata because token IDs, tenant IDs, or connection timestamps can also be sensitive.

### 8.3 When is hashing a token sufficient?

If the server only needs to verify an opaque bearer token without forwarding it to another service, it can store a hash instead of the original value. Upon receiving the token, compute the hash/HMAC per design and compare against the stored value. Tokens must be generated randomly with high entropy; do not blindly apply standard password-hashing schemes.

If using HMAC with a pepper, protect the pepper in KMS/secret manager and support key versioning. Hash/HMAC storage reduces the impact of unauthorized database reads. However, if the token must be forwarded to an OAuth provider, one-way hashing is insufficient; decryptable ciphertext must be stored.

For JWT access tokens verified by signature, resource servers typically verify signature, issuer, audience, timestamps, and claims without storing each token. If immediate revocation is needed, short-lived tokens, `jti` denylists, introspection, or session/version state may be used depending on architecture. Never assume stateless JWTs eliminate the need for lifecycle management.

### 8.4 Tokens in server memory

Even when databases are encrypted, tokens appear in memory while the application uses them. Minimize token exposure duration and scope:

- Read tokens right before calling the dependency; avoid keeping global copies unnecessarily.
- Never cache tokens longer than their lifetime or policy requires.
- Restrict access to heap dumps, core dumps, profilers, debuggers, and APM tools.
- Never include tokens in exception messages, tracing attributes, or metric labels.
- Never log requests/responses containing Authorization, Set-Cookie, refresh tokens, or API keys.
- Restrict process permissions, container privileges, shell access, and other workloads' ability to read memory.
- Clear or dereference values when no longer needed; understand that garbage collection does not guarantee immediate wiping of byte copies from memory.

If a server suffers code execution under the application's privileges, an attacker can use tokens in memory or make the application invoke services. Secret managers reduce storage and distribution risks; they do not replace runtime protection.

## 9. Server storing users' OAuth tokens

A backend integrating calendars, email, or storage may receive refresh tokens from an authorization server to access services on a user's behalf. That token is a secret capable of granting long-term access and generally must be encrypted at rest.

The design should include:

1. Associating the token with user, tenant, provider, client registration, and granted scopes.
2. Storing ciphertext, key version, issuance/expiration timestamps, status, and necessary metadata; never storing plaintext in tables.
3. Scoping read/decryption permissions by service and purpose; workers may only fetch tokens for the tenant being processed.
4. Refreshing via provider-supported mechanisms; under refresh token rotation, atomically saving the new token before marking the old token retired.
5. Using locks or coordination so two workers do not simultaneously refresh the same token.
6. If the provider returns `invalid_grant` or detects reuse, marking the connection as needing re-authentication and stopping blind retries.
7. When a user disconnects, revoking the token at the provider if supported, and deleting or invalidating ciphertext, caches, and related jobs.
8. Auditing who connected, changed scopes, refreshed, revoked, or accessed secrets; never logging token values.

If a successful refresh returns a new refresh token, update the token and metadata in a transaction or recoverable workflow. If the server crashes between provider token rotation and database update, the new token may be lost while the old one is invalidated. Design pending-refresh states, distributed locks, or recovery flows aligned with provider capabilities.

## 10. Token lifecycle: issuance, usage, refresh, and revocation

Secure token storage must go hand in hand with lifecycle management. Storing tokens in the right place without rotating, revoking, or clearing on logout still leaves risk.

### 10.1 Issuing tokens

- Grant minimal scopes and the exact resource server audience.
- Access tokens should have lifetimes aligned with sensitivity and revocation capability.
- Issue refresh tokens only when the client and flow need them; bind to client, user, session, or device.
- For public clients, use PKCE and refresh token rotation/reuse detection where supported.
- Never issue client secrets to browsers or publicly distributed mobile apps.

### 10.2 Using tokens

- Send bearer tokens via the `Authorization` header over TLS.
- Never place tokens in query strings, URL paths, fragments, filenames, or cookies lacking clear policy.
- Verify audience, issuer, scope, expiry, and token status at the resource server.
- Never use ID tokens as access tokens.
- Never forward a token issued for one audience to another API solely because the signature is valid.
- Avoid writing tokens to logs, analytics, crash reports, clipboards, or notifications.

### 10.3 Refreshing tokens

Refresh tokens are typically higher-value than access tokens because they can mint new access tokens. Protect refresh tokens more strictly:

- Send only to the authorization server matching the exact issuer over TLS.
- Rotation: on each successful use, replace the old token with a new one.
- Reuse detection: if an old token is reused after rotation, treat it as a cloning signal and revoke the related token family/session.
- Limit absolute lifetime and inactivity duration.
- Bind to client/device or use sender-constrained tokens where supported by the platform.
- Limit concurrent sessions/devices and provide a management page for user revocation.

Rotation must be implemented consistently across server and client. If two concurrent refresh requests use the same token, one may cause the other to be treated as reuse. Clients should coordinate refreshes via a single-flight flow and persist new results atomically.

### 10.4 Logout and revocation

Client-side logout must clear access tokens in memory, refresh tokens in secure storage if held by the client, session cookies, and related cached data. Server-side logout must revoke sessions or refresh tokens per policy, clear server-side records, and invalidate issued credentials where possible.

Clearing tokens on the client does not automatically revoke copied tokens. If an access token remains valid, an attacker can keep using it until expiration unless resource servers enforce revocation or state checks. Consider short-lived access tokens, introspection, denylists, session versions, or token family revocation based on risk.

For a lost device, users should be able to revoke that specific session/device without necessarily logging out all other devices. For server-to-server credentials, ensure rotate/revoke processes can execute without halting the entire service.

## 11. Keeping tokens from straying outside intended storage

A securely stored token can still leak elsewhere during use.

### 11.1 URLs and browsers

Never put bearer tokens in query strings. URLs can appear in browser history, access logs, reverse proxies, analytics, monitoring, screenshots, and `Referer` headers. Fragments are not sent to servers in standard HTTP requests, yet they remain accessible to JavaScript, extensions, and browser history; do not use fragments as secret storage.

### 11.2 Logs, traces, and telemetry

Configure redaction across client loggers, gateways, applications, APMs, and centralized logging systems. Mask or exclude:

- `Authorization` and `Proxy-Authorization`.
- `Cookie`, `Set-Cookie`, and session IDs.
- Access tokens, refresh tokens, API keys, and client secrets in bodies or custom headers.
- Signed URLs and query parameters containing credentials.
- Sensitive request/response bodies.

Do not rely solely on regex scanning to scrub tokens after logs have been shipped. Better yet, avoid putting secret fields into logs from the start; if correlation is needed, generate a separate random ID unusable for authentication.

### 11.3 Clipboard, crash reports, and backups

Do not allow users to copy raw tokens to the clipboard. Crash reports may capture memory snapshots, local variables, or request contexts; configure secret exclusions. Mobile backups must exclude tokens or only back up data encrypted with keys not included in the same backup. Browser storage may be synced or restored depending on browser/profile policy.

### 11.4 Headers and caching

Do not inadvertently cache requests or responses containing credentials. Responses containing tokens in the body require appropriate `Cache-Control`; `Authorization` request headers must be redacted at proxies. Configure CDNs not to cache authenticated responses unless the endpoint is genuinely public and cache keys are safely isolated.

## 12. Token storage by environment

| Environment | Access token | Refresh token / long-lived credential | Preferred model |
|---|---|---|---|
| Browser with BFF | BFF holds and uses it; browser does not need OAuth tokens | Server stores in secret store/encrypted database | Browser holds `HttpOnly`, `Secure`, `SameSite` session cookie |
| SPA calling API directly | Memory while needed to call APIs | Avoid persistent storage; if unavoidable, rotate and assess risk thoroughly | Authorization Code + PKCE, minimal scopes, short-lived access token |
| iOS native app | Memory during active use | Keychain with appropriate accessibility | Authorization Code + PKCE, external user agent |
| Android native app | Memory during active use | Keystore protecting encryption key for token in app storage | Authorization Code + PKCE, secure storage and backup policy |
| Backend web application | Memory while calling resource servers | Secret manager or KMS-encrypted database | Server-side session, workload identity where possible |
| Worker/service-to-service | Short-lived memory | Managed identity or short-lived credentials; secret manager when needed | Workload identity, minimal audience/scope |

These are guiding defaults. A system may have offline constraints, provider integrations, or compatibility requirements leading to a different design; in that case, document the threat model and explicitly accepted risks.

## 13. Example: SPA with BFF and mobile with Keychain/Keystore

### 13.1 Browser with BFF

1. The user signs in via the authorization server.
2. The BFF handles the callback, verifies state/nonce, and exchanges the code server-side.
3. The BFF stores the encrypted refresh token linked to the session and user.
4. The browser receives an opaque session cookie with `Secure`, `HttpOnly`, `SameSite`, and narrow scope.
5. The browser calls BFF endpoints; the BFF verifies session, permissions, and CSRF before calling resource APIs.
6. The BFF refreshes tokens when needed, updates new tokens atomically, and never returns OAuth tokens to JavaScript.
7. Logout revokes the session, handles refresh token revocation, and clears the cookie.

### 13.2 Mobile native

1. The app opens the system browser and initiates Authorization Code + PKCE.
2. The app verifies state, receives the authorization code via a registered redirect, and exchanges the code using the verifier.
3. Access token stays in memory; refresh token is stored in Keychain or encrypted using a Keystore key.
4. The app sends the access token in the `Authorization` header over TLS.
5. When the access token expires, a single refresh flow retrieves new tokens and updates secure storage.
6. On logout, the app deletes local tokens and calls the revoke/logout endpoint if available.

In both models, servers still validate tokens and access permissions on every endpoint. Token storage does not replace authorization, tenant isolation, or business validation.

## 14. Testing token storage

Testing must not only verify that a token can be read back after saving; verify that tokens are not leaked, do not persist too long, and cannot be used after revocation.

| Test group | Scenario | Expected outcome |
|---|---|---|
| Browser XSS exposure | Inspect storage and same-origin scripts | No long-lived refresh tokens in localStorage; XSS controls applied |
| Cookie flags | Inspect Set-Cookie over HTTPS and subdomains | Secure/HttpOnly/SameSite/Path/Domain match policy |
| CSRF | Send state-changing request from another origin | Request is blocked or unauthorized |
| CORS | Test disallowed origins and credentials | Arbitrary origins are not reflected |
| Mobile at rest | Inspect files, preferences, databases, and backups | No plaintext tokens outside secure storage |
| Mobile key lifecycle | Change lock/backup/restore state | App handles key invalidation and safely prompts re-login |
| Server secret access | Workload lacking permission reads secret | Denied; audit logged |
| Database disclosure | Read token record directly | Only ciphertext or hash visible per design |
| Log redaction | Trigger failed request with Authorization/cookie | No token in logs, traces, or crash reports |
| Refresh rotation | Use old token after rotation | Reuse detection/revocation per policy |
| Concurrent refresh | Two simultaneous refresh requests | New token is not lost and session state stays consistent |
| Logout/revocation | Log out then try old token | Session/refresh revoked; access token bounded per policy |
| Audience/scope | Use validly signed token with wrong audience/scope | Resource server rejects |
| Expiry | Use expired token or token before valid-from time | Resource server rejects per rules |

For mobile, test on real devices and emulators; verify backup/restore behavior across supported OS versions. For browsers, test full flows through CDNs/BFFs and real applications, not just local devtools. For servers, verify IAM/KMS permissions and rotation procedures in staging environments.

## 15. Monitoring and incident response for token leaks

Track events without logging token values:

- Token issuance, refresh, rotation, revocation, and rejection.
- Refresh token reuse or anomalous refreshes across multiple devices/IPs.
- Active session counts by user, client, and device.
- Changes to scopes, audiences, client registrations, or secret versions.
- Unusual secret manager/KMS accesses or workloads reading out-of-scope secrets.
- Rates of invalid, expired, and revoked tokens and introspection errors.
- Requests using the same token/session appearing concurrently from anomalous locations or devices, when appropriate signals exist.

When token compromise is suspected:

1. Identify token type, subject, scope, audience, timeframe, and systems that may have received the token.
2. Revoke affected sessions, refresh token families, API keys, or credentials according to incident scope.
3. If signing keys or client secrets were exposed, rotate keys/secrets and update dependent services; assess tokens signed with the old key.
4. Clear or invalidate stored tokens in databases, caches, devices, and pending jobs where possible.
5. Review logs/audits to determine actions performed; avoid putting tokens into incident reports.
6. Re-issue credentials with least-privilege scopes and require re-authentication where needed.
7. Fix the leak source: storage, logging, pipeline, backup, XSS, IAM permissions, or support workflow.

Never paste tokens into chat, email, or support tickets to "ask someone to check." If evidence must be shared, use a masked token fingerprint or event ID.

## 16. Common design mistakes

1. **Storing refresh tokens in localStorage:** any same-origin script can read them.
2. **Assuming sessionStorage prevents XSS:** it only limits scope/lifetime; it does not block same-origin scripts.
3. **Assuming HttpOnly eliminates XSS:** scripts can still send requests using cookies held by the browser.
4. **Using cookies without CSRF protection:** browsers automatically attach cookies according to their rules.
5. **Embedding client secrets in mobile apps:** public binaries can be reverse-engineered.
6. **Storing mobile tokens in plaintext preferences/files:** backups or device access can expose them.
7. **Encrypting tokens with a key stored next to the token:** an attacker can read both.
8. **Hashing tokens that must be forwarded to providers:** one-way hashes cannot recover the original value.
9. **Encrypting tokens in the database while logging plaintext:** tokens still leak into observability systems.
10. **Failing to handle concurrent refresh token rotation:** workers/clients can invalidate legitimate sessions.
11. **Logout clearing only local storage:** copied tokens remain usable.
12. **Assuming JWT self-expiration is enough:** still-valid access tokens and refresh tokens can sustain access.
13. **Using ID tokens to call APIs:** confuses token purpose and audience.
14. **Sharing one secret across multiple services:** complicates isolation, rotation, and revocation.

## 17. Process for choosing token storage for an application

When designing an authentication flow or API integration, perform these steps:

1. Inventory every token/credential type and the principal it represents.
2. Identify which components genuinely need to read each token; eliminate unnecessary copies.
3. Define the environment's threat model: XSS/CSRF, device loss, root, server compromise, backups, and logs.
4. Choose storage by platform: BFF/session cookie for browsers where appropriate; memory and Keychain/Keystore for mobile; secret manager/KMS for servers.
5. Configure short-lived access tokens, refresh token rotation, minimal scopes/audiences, and session limits.
6. Design encryption/hashing per need: if forwarding is required, encrypt with managed keys; if only verifying opaque tokens, consider hash/HMAC.
7. Define refresh, concurrent refresh handling, logout, revocation, device loss, and key rotation.
8. Control side leakage paths: URLs, logs, traces, crash dumps, clipboards, backups, caches, and notifications.
9. Test storage, access permissions, token reuse, revocation, and recovery paths.
10. Establish auditing, alerting, and incident response procedures for leaked credentials.

## 18. Review checklist

- [ ] Access tokens, refresh tokens, ID tokens, API keys, and service credentials are classified.
- [ ] Components needing to read each token are identified and redundant copies are removed.
- [ ] Browsers do not store long-lived refresh tokens in localStorage or IndexedDB without an approved threat model and mitigations.
- [ ] Session cookies have appropriate Secure, HttpOnly, SameSite, and scoping; cookie-auth endpoints have CSRF protection.
- [ ] SPA/mobile public clients use Authorization Code + PKCE; client secrets are not embedded.
- [ ] Mobile stores secrets using Keychain/Keystore and defines backup/restore and key invalidation policies.
- [ ] Servers use workload identity/secret managers; tokens requiring retention are encrypted with separately managed keys.
- [ ] Verification-only tokens use hash/HMAC where appropriate; reusable tokens store ciphertext.
- [ ] Tokens do not appear in URLs, logs, traces, crash reports, clipboards, or analytics.
- [ ] Rotation, reuse detection, expiry, logout, and revocation are implemented.
- [ ] Concurrent refreshes are handled and new tokens are persisted atomically.
- [ ] Resource servers validate issuer, audience, scope, expiry, and object-level permissions.
- [ ] Auditing and incident response procedures exist for leaked tokens/secrets.

Secure token storage is a combination of storage location, access control, lifetime, and revocation lifecycle. Browsers must reduce JavaScript's ability to steal tokens; mobile must leverage Keychain/Keystore and control backups; servers must use secret managers, key-managed encryption, and runtime controls. When each token resides only in components that genuinely need it, with least privilege and clear rotate/revoke processes, the risk of token-based account takeover drops significantly.
