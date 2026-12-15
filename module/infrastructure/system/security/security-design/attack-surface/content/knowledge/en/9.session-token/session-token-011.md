# Token Storage

Tokens are data carrying access rights or authentication details among users, applications, and services. When a token is stolen, an actor can use it as the legitimate principal until the token expires, is revoked, or is rejected by the system. Therefore, how tokens are stored directly affects an application's attack surface, even when login flows and signature verification are properly designed.

Not all tokens share the same purpose or sensitivity. Access tokens are typically sent to resource servers to access APIs; refresh tokens can mint new access tokens and usually live longer; ID tokens convey user authentication information to clients in OpenID Connect; session identifiers link clients to server-managed sessions. Each type must be stored, transmitted, rotated, and revoked according to its exact role.

No single storage location suits every application. Browsers, mobile apps, backends, workloads, and integrated systems face different threat models. This lesson explains how to classify tokens, choose appropriate storage locations, protect tokens throughout their lifecycle, reduce theft and reuse risks, and test and monitor token storage within approved scope.

## 1. Token Storage in the Attack Surface

Token storage is how an application retains a token after receiving it, for as long as needed for requests or until expiration or revocation. Tokens can reside in:

- Process or browser tab memory.
- Browser cookies.
- Local storage or session storage.
- Mobile device Keychain or Keystore.
- Secret managers, vaults, or KMS.
- Server-side session databases or token stores.
- Distributed caches.
- Configuration files, environment variables, or mounted secrets.
- Logs, traces, crash reports, backups, and artifacts if handled improperly.

Risk does not lie solely in the storage location. Tokens can also leak during transmission via URLs, redirects, headers, telemetry, clipboards, crash dumps, browser extensions, or support systems. A token encrypted in a database can still leak if the application decrypts and logs it.

Assess the full lifecycle:

1. Which issuer creates the token?
2. Through which channel does the client or workload receive the token?
3. Where is the token stored and for how long?
4. Which components can read or use the token?
5. To which resource servers is the token sent?
6. Can the token be refreshed, copied, or reused?
7. How are the token and related sessions revoked?
8. What evidence demonstrates the token does not appear in unauthorized places?

## 2. Distinguishing Token Types

Before choosing storage, identify what the token protects and who consumes it.

| Type | Purpose | Risk When Exposed |
|---|---|---|
| Access token | Access APIs or resource servers | Used as a bearer credential within active scope and lifetime |
| Refresh token | Request new access tokens | Extends or prolongs access duration |
| ID token | Convey user authentication info to OIDC clients | Forges authentication result if mishandled by client |
| Session ID | Reference a server-side session | User session takeover |
| API token / API key | Authenticate a client or integration | Calls APIs with granted permissions |
| CSRF token | Prove request context in anti-CSRF mechanisms | Bypasses CSRF control if exposed or mishandled |
| Password reset token | Authorize completing password reset workflow | Account takeover while valid |
| Device token | Identify or bind a device | Device impersonation or maintaining trusted state |

Access tokens and refresh tokens typically hold high security value. ID tokens should not be used in place of access tokens to call APIs. CSRF tokens serve a specific purpose and do not replace session authentication. Session IDs are typically bearer secrets even when not called access tokens.

Never infer permissions solely from a token's name. Inspect issuer, audience, scope, subject, lifetime, verification mechanism, and how resource servers consume it.

## 3. Bearer Tokens and Storage Implications

Bearer tokens allow whoever holds the token to use it without proving additional possession factors. If copied, an actor can send requests indistinguishable from the legitimate client within the token's bounds.

Therefore:

- Do not treat tokens as ordinary configuration data.
- Do not share tokens across users or workloads without explicit delegation design.
- Do not place tokens in URLs, query strings, or navigation fragments.
- Do not store tokens in documentation, tickets, chats, or source code.
- Restrict audience and scope to the target resource server and task.
- Use appropriate lifetimes and refresh token rotation when supported by the platform.
- Monitor usage from unexpected devices, workloads, or sources.
- Revoke tokens upon detecting exposure or significant permission changes.

For sender-constrained tokens, such as certificate-based or device-key-bound mechanisms, stealing the token alone may be insufficient to use it. Still, private keys or devices can be compromised; protect both tokens and bound keys.

## 4. Choosing Storage by Client Type

The client model dictates which components can access a token and what controls can be enforced.

| Environment | Typically Suitable Option | Key Considerations |
|---|---|---|
| Traditional web | Server-side sessions, session ID in secure cookie | CSRF, cookie scope, session rotation |
| Browser SPA | BFF or short-lived tokens in memory when needed | XSS, refresh flow, multiple tabs |
| Mobile application | OS-provided secure storage | Backups, device compromise, root/jailbreak |
| Desktop app | OS credential store or equivalent protection | User profile, process memory, local malware |
| Backend service | Secret manager, vault, or workload identity | Least privilege, secret injection, rotation |
| Container / Kubernetes | Workload identity or protected secret volume | RBAC, token projection, node and pod boundaries |
| CI/CD | Federation and short-lived tokens | Trust policies, runner isolation |
| Server-side integration | Secret manager or encrypted credential store | Owner, auditing, revocation |

Storage decisions must consider platform capabilities, token type, lifetime, privilege level, offline requirements, and the impact of device or workload compromise. Avoid choosing a location merely because its storage API is convenient.

## 5. Tokens in the Browser

Browsers are environments where multiple JavaScript scripts execute together. Scripts from the application, third-party libraries, or XSS payloads can run within the application's origin. Consequently, tokens readable by JavaScript risk theft during XSS or dependency compromise.

### 5.1. Local Storage

`localStorage` persists across tab and browser restarts until cleared. Same-origin JavaScript can read values stored there.

Risks:

- XSS can read and exfiltrate tokens.
- Tokens persist long-term if the application fails to clear them promptly.
- Users or local tools on the machine can access browser profile data.
- Multiple tabs on the same origin can read the same data.
- Browser extensions or device malware can increase exposure risk.

Avoid storing refresh tokens or high-privilege, long-lived tokens in `localStorage` when safer options exist. Encrypting tokens with a key accessible to same-origin JavaScript does not defeat XSS: malicious code in the same context can usually invoke decryption or use the token directly.

### 5.2. Session Storage

`sessionStorage` is typically tied to a single tab and scoped to the tab's session. It limits sharing across tabs yet remains readable by same-origin JavaScript. XSS can still extract tokens while the tab is active.

`sessionStorage` is not a secret vault. Do not use it as an XSS defense or substitute for authorization controls.

### 5.3. JavaScript Memory

Holding access tokens in application memory avoids persisting tokens long-term in durable storage. When the tab or process closes, data is generally cleared from application memory.

Limitations:

- Active XSS can read variables or use tokens to call APIs.
- Tokens can appear in state dumps, error reports, or debug tools.
- Multiple tabs may require session synchronization mechanisms.
- Page reloads may require re-initializing sessions or calling a BFF.

In-memory storage reduces durable token persistence, yet does not eliminate token misuse inside an already-compromised session.

### 5.4. HttpOnly Cookies

Cookies with the `HttpOnly` attribute prevent ordinary JavaScript from directly reading cookie values. Paired with `Secure` and appropriate `SameSite`, they mitigate certain theft and cross-site request risks.

Important attributes:

- **Secure:** send cookie only over secure connections per browser rules.
- **HttpOnly:** prevent JavaScript from accessing cookies via standard APIs.
- **SameSite:** limit certain cross-site cookie transmission contexts.
- **Domain:** identify the host or host scope receiving the cookie.
- **Path:** restrict request paths sending the cookie.
- **Max-Age / Expires:** set client-side persistence duration.

Prefer host-only cookies unless sharing across subdomains is required. Choose narrow `Path` when appropriate and avoid broad `Domain` values that expand cookie reception scope.

`HttpOnly` does not stop XSS from making requests under the user's session. If malicious code runs in the origin, it can still send requests and read responses the user is authorized to access. Therefore, XSS defenses, server-side authorization checks, and session impact limits remain essential.

### 5.5. Cookies and CSRF

Browsers automatically attach cookies based on domain, path, `SameSite`, and secure-context rules. This creates CSRF risk if another website can make the browser issue requests on the user's behalf.

Appropriate controls may include:

- `SameSite=Lax` or `Strict` per business flow; use `None; Secure` only when cross-site usage is genuinely required.
- Server-verified CSRF tokens for state-changing actions.
- `Origin` or `Referer` checks against an allowlist in appropriate contexts.
- Never using `GET` for state-changing operations.
- Requiring extra confirmation for sensitive actions.
- Proper CORS configuration without reflecting arbitrary origins alongside credentials.

`SameSite` is a useful defense layer, yet does not replace full CSRF design, especially with subdomains, cross-site integrations, or older browsers.

## 6. Backend for Frontend (BFF)

BFF is an architecture where the browser communicates with a backend dedicated to the frontend; the BFF keeps service access tokens server-side while the browser holds only a session cookie. The BFF calls downstream APIs on the client's behalf.

General flow:

~~~mermaid
flowchart LR
    B[Browser] -->|Session cookie| F[BFF]
    F -->|Server-side access token| API[Resource API]
    API --> F
    F -->|Filtered response| B
    F --> S[Session store]
    F --> V[Secret manager / token service]
~~~

Benefits:

- Refresh tokens need not be exposed to browser JavaScript.
- Downstream tokens can remain server-side.
- The BFF can restrict APIs and data accessible to the frontend.
- Provides a central point for session control, logging, and revocation.

Risks and requirements:

- The BFF becomes a component with token access and must be protected.
- Session cookies still require `Secure`, `HttpOnly`, `SameSite`, and CSRF protection.
- The BFF must enforce authorization per user and resource.
- Do not turn the BFF into an arbitrary proxy for any URL or API.
- Isolate sessions by user, tenant, and client.
- Protect session stores, backups, and caches.
- Rotate tokens server-side and handle logout/revocation.
- Scope response payloads to avoid the BFF returning excessive data.

BFF is valuable when reducing token presence in browser JavaScript. It does not automatically resolve XSS, authorization flaws, or business logic bugs.

## 7. OAuth 2.0 and OpenID Connect in Browser Applications

For public web applications, use the Authorization Code Flow with PKCE per current OAuth and OpenID Connect guidance. Never embed client secrets into JavaScript or user-distributed binaries.

Principles:

- Use PKCE to bind the authorization code to the initiating client.
- Validate `state` to correlate responses with the initial login request.
- Use `nonce` in applicable OIDC flows to prevent ID token replay.
- Validate token issuer, audience, signature, and lifetime.
- Use exact registered redirect URIs.
- Never put access tokens or refresh tokens in URLs.
- Never use ID tokens as API access tokens.
- Store tokens according to the appropriate model: BFF/session or short-lived memory.
- Restrict scopes and audiences.
- Explicitly handle errors, timeouts, logout, and refreshes.

PKCE protects the authorization code exchange; it is not a token storage mechanism. Clients must still protect tokens after receiving them.

## 8. Mobile and Desktop Applications

Native applications can use OS-managed credential vaults rather than saving tokens in unprotected configuration files or application databases.

### 8.1. iOS and macOS Keychain

Keychain provides OS-managed credential storage. When using it, choose an accessibility class and synchronization policy aligned with sensitivity. Do not assume all items receive identical protection.

Consider:

- Is the token backed up or synced across other devices?
- Can the item be accessed while the device is locked?
- Can other apps access the item via access groups?
- Does the policy depend on a passcode or device state?
- Must the token be device-bound or require user authentication?

### 8.2. Android Keystore

Android Keystore supports managing keys and performing cryptographic operations inside a protected environment. Applications can encrypt tokens using Keystore-managed keys and store the ciphertext in appropriate storage.

Consider:

- Whether keys are hardware-backed.
- Whether keys require user authentication.
- Behavior when users change screen locks or clear app data.
- Whether backups carry ciphertext without the corresponding key.
- How rooted devices or compromised app processes might use tokens.

### 8.3. Desktop Apps

Use OS credential stores or equivalent protective mechanisms. Keep tokens out of user files, registries, command-line arguments, clipboards, and logs. If long-lived tokens must be saved, design deletion workflows for logout, account switching, revocation, or uninstallation.

OS vaults reduce direct file-reading risks, yet do not fully protect against compromised devices or hijacked running processes.

## 9. Server-Side and Workload Tokens

Backends and workloads usually have access to secret managers, workload identities, or protected credential vaults. Prefer issuing short-lived tokens over storing long-lived access keys.

Principles:

- Each workload has a distinct identity.
- Tokens hold only required audiences and scopes.
- Use managed identities or federation when supported by the platform.
- Fetch tokens only when needed and retain them in memory for minimal duration.
- Never write tokens to logs, traces, exceptions, or metric labels.
- Never pass tokens to downstream services that do not need them.
- Never store tokens in images, repositories, or artifacts.
- Restrict permissions of processes, containers, and nodes able to read secrets.
- Define how tokens are revoked if a workload is compromised.

### 9.1. Environment Variables and Files

Environment variables are convenient for configuration, yet can appear in process dumps, debug output, crash reports, or admin tools. Secret files can be read by users or processes with broad filesystem permissions.

If used:

- Restrict file permissions and process execution users.
- Avoid printing environment variables in logs or diagnostics.
- Never bake secrets into container image layers.
- Use secret volumes or platform injection mechanisms.
- Do not let temporary token files persist longer than needed.
- Protect backups and snapshots.
- Prefer workload identity when static secrets can be eliminated.

### 9.2. Kubernetes

A Kubernetes `Secret` is an object for managing sensitive data, yet storing data as a `Secret` does not automatically guarantee secrecy. Base64 is merely encoding. Configure encryption at rest for etcd data, restrict RBAC, protect backups, nodes, and `Secret` read permissions.

For service account tokens:

- Disable automatic token mounting if a workload does not need it.
- Use projected tokens with appropriate lifetimes and audiences when supported.
- Assign distinct ServiceAccounts per workload.
- Restrict permissions to read Secrets and create Pods.
- Monitor changes to ServiceAccounts, RoleBindings, and tokens.
- Avoid storing tokens in images or ConfigMaps.

## 10. Storing Tokens in Databases: Hashing or Encryption?

Storage design depends on whether the system only validates tokens or needs to retrieve them to call external services.

### 10.1. Token Verification Only

If the server issues random tokens and only compares them when presented, store a hash of the token instead of the raw value. Upon receiving a token, the server computes the hash per design and compares it against the record.

Ensure tokens have high entropy and use a hash suited to random token data. Do not apply this approach under the same assumptions to user passwords; passwords require dedicated slow hashing such as Argon2id, scrypt, or bcrypt.

### 10.2. Credential Reuse Needed

If a backend must retrieve a token or client secret to call external APIs, the system must recover the original value. In that case, store ciphertext using encryption with managed keys:

- Use KMS or envelope encryption.
- Separate data-read permissions from key-usage permissions where appropriate.
- Restrict which services and operators may decrypt.
- Log audit events for decrypt or retrieve actions.
- Rotate encryption keys per policy.
- Never log plaintext in logs or error output.
- Protect backups, replicas, and recovery environments.

Never invent custom encryption algorithms or store keys alongside ciphertext in the same location with identical access permissions. Use maintained cryptographic libraries and services with appropriate nonces and authenticated modes.

## 11. Protecting Refresh Tokens

Refresh tokens typically carry high value because they can mint new access tokens after old ones expire. Storage and usage of refresh tokens require strict control.

Measures:

- Store server-side or in client-appropriate secure storage.
- Restrict refresh tokens by client, user, device, or session where feasible.
- Use refresh token rotation if supported by the issuer.
- Detect reuse of superseded refresh tokens.
- Revoke the token family when reuse or compromise is detected per policy.
- Bound absolute lifetimes and inactivity timeouts.
- Bind audience and scope of newly minted access tokens.
- Log timestamps for issuance, refresh, rotation, and revocation.
- Never allow refresh tokens to appear in URLs or logs.

### 11.1. Rotation and Reuse Detection

A common rotation pattern issues a new refresh token and invalidates the old token upon each valid refresh. If an old token is reused, it may indicate a copied token.

Illustrative flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: Refresh token R1
    AS->>AS: Validate R1 and session
    AS->>AS: Revoke R1, issue R2
    AS-->>C: Access token A2 and refresh token R2
    C->>RS: API request with A2
    RS-->>C: API response
    Note over AS: Reuse of R1 can trigger token-family revocation
~~~

Reuse handling depends on issuer and policy. Some systems revoke the entire token family or session; others use alternate detection logic. Clients must handle race conditions when multiple tabs or requests refresh the same token concurrently.

## 12. Access Tokens, JWTs, and Caching

Access tokens can be opaque tokens or JWTs. How they are stored does not change the requirement to protect them as bearer credentials.

### 12.1. Opaque Tokens

Opaque tokens do not allow clients to read claims directly. Resource servers can call introspection or use state lookup mechanisms. Tokens still require protection because any holder can use them to access APIs.

### 12.2. JWTs

JWTs are typically signed and can contain claims. Signatures verify integrity and issuer, yet do not encrypt payloads when using standard JWS. Never place secrets or sensitive data into claims assuming the JWT is encrypted.

Never log full JWTs. Never place JWTs in URLs. Validate issuer, audience, expiry, not-before, algorithm, and keys against trusted configurations. Short lifetimes reduce the usability window of exposed tokens, yet do not replace proper revocation mechanisms.

### 12.3. Token Caching

Token caching reduces calls to the issuer, yet creates extra copies needing protection. Ensure:

- Partition caches by principal, client, tenant, audience, and scope.
- Never share a single cache key across tokens with different privileges.
- Cap TTLs so they never exceed token lifetimes.
- Evict or invalidate caches upon logout, revocation, or permission changes.
- Protect Redis or distributed caches with authentication, transport encryption, and network policies.
- Restrict cache read permissions.
- Never place tokens inside cache keys, metric labels, or logs.
- Define behavior when the cache is unavailable.

If caches are shared across instances, handle race conditions during refresh and revocation. One instance must not keep using an old token merely because its cache has not received invalidation.

## 13. Tokens Must Not Appear in URLs

Do not transmit access tokens, refresh tokens, session IDs, or reset tokens in query strings or URL fragments as a standard practice.

URLs can appear in:

- Browser history.
- `Referer` headers during navigation.
- Proxy and CDN access logs.
- Analytics and telemetry.
- Screenshots or clipboard copies.
- Links shared via email or chat.
- Support systems and error reports.

The OAuth implicit flow formerly used fragments to return tokens to older clients; new applications should use the Authorization Code Flow with PKCE per current guidance. If legacy systems put tokens in URLs, plan removal and revoke potentially exposed tokens.

## 14. XSS, CSRF, and Token Theft

XSS and CSRF affect tokens differently.

- **XSS:** malicious code running in the origin can read JavaScript-accessible tokens or issue requests using the active session.
- **CSRF:** another website can induce the browser to send cookies automatically in certain contexts, even if that site's scripts cannot read the response.
- **Session fixation:** an actor fixes or learns a session identifier beforehand and exploits the user's login.
- **Token replay:** a stolen token is replayed from another client.
- **Malicious extensions / local malware:** software on the device can access data or manipulate sessions.
- **Dependency compromise:** compromised third-party scripts can run within the application's context.

Controls should combine:

- CSP and XSS-reduction measures.
- Context-aware output encoding and avoiding unsafe DOM APIs.
- Dependency and third-party script governance.
- `HttpOnly` cookies for sessions where appropriate.
- CSRF tokens and `Origin` checks for cookie-authenticated state changes.
- Session rotation after login and privilege changes.
- Narrow access token scopes and appropriate lifetimes.
- Refresh token rotation and reuse detection.
- Monitoring logins and anomalous session behavior.

No single cookie attribute or storage location solves both XSS and CSRF by itself.

## 15. Logout, Revocation, and Token Invalidation

Client-side logout may only clear tokens from memory or cookies. If the issuer and resource servers still accept the token, stolen copies can continue to be used.

Distinguish:

- **Client-side logout:** client deletes local tokens or session state.
- **Session termination:** server ends the corresponding session.
- **Token revocation:** issuer marks the token or grant invalid per supported mechanisms.
- **Refresh token revocation:** blocks minting new access tokens from the refresh token.
- **Access token invalidation:** resource servers stop accepting the token via introspection, denylists, versioning, or other mechanisms.
- **Credential rotation:** replacing secrets or keys used to authenticate or sign tokens.

Self-verifying JWTs can remain valid until expiration unless resource servers check revocation state. Options include short lifetimes, introspection, TTL-bounded denylists, token versions, or planned key rotation. Each option trades off performance, latency, and revocability.

When a user changes passwords, is locked, leaves the organization, or is suspected of compromise, define policy for all related sessions and tokens. Never assume deleting cookies in one browser revokes copies on other devices.

## 16. Logging, Telemetry, and Sensitive Data

Tokens must not appear in logs or telemetry. One accidental log line can propagate copies across storage, search systems, backups, and observability vendors.

Locations to inspect:

- Web server access logs.
- API gateways and reverse proxies.
- Application logs and exceptions.
- APM traces and distributed tracing.
- Analytics events.
- Crash reports and mobile diagnostics.
- Support bundles and debug dumps.
- CI/CD output and test reports.
- Caches, message queues, and dead-letter queues.

Rules:

- Never log full `Authorization`, `Cookie`, refresh tokens, or session IDs.
- Mask or strip tokens before logging and before sending telemetry.
- Never place tokens in URLs or metric names.
- If correlation is needed, use request IDs or non-authenticating fingerprints.
- Restrict log read access and retention durations.
- Maintain procedures to delete or restrict data if tokens are logged accidentally.
- Verify redaction at every layer, not only inside the application.

Avoid using simple hashes of tokens as log labels if they could aid guessing or unnecessary sensitive correlation. Prefer separate correlation identifiers unusable as credentials.

## 17. Backups, Sync, and Retention

Tokens can be replicated via database backups, VM snapshots, device sync, or user profile backups. Protecting the primary copy while overlooking replicas still leaves risk.

Determine:

- Are tokens included in backups?
- Are backups encrypted and who can restore them?
- Are device tokens synced via the cloud?
- Upon app deletion or logout, where do copies persist?
- Do old snapshots contain revoked credentials?
- Can recovery workflows accidentally restore invalidated sessions?
- Do retention policies align with business and legal requirements?

Do not restore old tokens as valid sessions if policy requires fresh sessions after restore. For sensitive tokens, consider excluding them from backups or encrypting them with keys having separate lifecycles. Upon recovery, verify tokens and sessions against current issuer state.

## 18. Encryption Key Management and Token Store Access

If tokens are encrypted before storage, encryption keys become assets requiring independent protection.

Principles:

- Use KMS or HSM where appropriate.
- Separate key administration permissions from data-read permissions.
- Use envelope encryption for data encrypted at scale.
- Restrict which workloads can request decryption.
- Audit encrypt/decrypt operations and policy changes.
- Rotate keys per policy with a re-encryption plan.
- Protect key metadata backups and recovery procedures.
- Do not place keys and ciphertext in the same location with identical access permissions.
- Audit operator and break-glass privileges.
- Never implement custom cryptographic algorithms.

Encryption at rest does not stop an authorized application from reading plaintext tokens. Control application, process, operator, and backup access permissions alike.

## 19. Scoped Token Storage Testing

Testing should verify tokens appear only where intended and do not leak through side channels. Use test accounts and test tokens in authorized environments.

### 19.1. Test Matrix

| Check | Method | Expected Result |
|---|---|---|
| Browser storage | Inspect local/session storage, cookies, and memory behavior | Sensitive tokens absent from unsuitable storage |
| Cookie attributes | Inspect `Set-Cookie` and session configuration | Appropriate `Secure`, `HttpOnly`, `SameSite`, and scope |
| URL leakage | Inspect redirects, history, and request URLs | No bearer tokens or session secrets in URLs |
| Log redaction | Check logs, traces, and error reports with dummy token | Token value does not appear |
| Refresh rotation | Execute refresh per test flow | Old token invalidated per policy |
| Reuse detection | Submit rotated test token in controlled environment | Detected and handled per design |
| Logout | End session and retry per policy | Related sessions and tokens handled properly |
| Expiry | Use expired token | Resource server rejects |
| Audience / scope | Use test token with wrong audience or scope | API rejects |
| Backup | Review configuration and test backups | Tokens protected or excluded per policy |
| Mobile storage | Inspect secure storage and backup behavior | Tokens absent from ordinary files or logs |
| Cache | Check cache keys, TTL, and invalidation | Tokens never shared across principals or tenants |

### 19.2. Safety Boundaries

- Never use real user or customer tokens.
- Never send tokens to out-of-scope endpoints.
- Never include plaintext tokens in reports.
- Never attempt to replay exposed tokens in production.
- Never issue requests modifying real data.
- Use dummy tokens or narrowly scoped test tokens.
- Bound request counts and duration.
- Stop if out-of-scope tokens or data are encountered.
- Record redacted configurations, request IDs, and outcomes.

## 20. Responding to Exposed Tokens

When a token appears in repositories, logs, URLs, tickets, unprotected backups, or compromised devices, treat the token as potentially copied.

Response steps:

1. Identify token type, issuer, subject, audience, scope, and expiration from metadata.
2. Locate where the token was exposed and systems that may have received copies.
3. Revoke the token or grant at the issuer if supported.
4. Terminate related sessions, refresh token families, or device sessions.
5. Rotate credentials or signing keys if the root cause involves an exposed key.
6. Audit usage logs before and after discovery.
7. Identify resources, data, and actions potentially accessed.
8. Delete or restrict leaked copies in accordance with evidence preservation procedures.
9. Issue new tokens with minimal scope and update consumers.
10. Verify old tokens are no longer accepted per design.
11. Remediate the leak source and add controls.
12. Update inventory, incident records, and post-incident lessons.

If a token is committed to Git, removing it from a new commit does not revoke copies in history, forks, caches, or clones. Revoke first, then scrub history and copies per procedure. Never use an exposed token to test whether it still works.

## 21. Common Mistakes

**Storing refresh tokens in `localStorage`.** XSS can read tokens and maintain access. Prefer BFF or client-appropriate secure storage.

**Assuming `HttpOnly` blocks all XSS.** `HttpOnly` stops JavaScript from reading cookies, yet XSS can still send requests using the active session. Defend against XSS and enforce authorization.

**Encrypting tokens with keys readable by the same JavaScript.** Same-origin malicious code can call decryption or use the token. Choose appropriate architecture and trust boundaries.

**Putting tokens in URLs.** URLs enter history, `Referer`, and logs. Use headers or cookies by design.

**Logging `Authorization` or `Cookie`.** Logs create additional credential copies. Use allowlists and redaction at every layer.

**Using ID tokens to call APIs.** ID tokens serve OIDC client authentication; APIs need access tokens with matching audience and scope.

**Assuming JWTs are encrypted.** JWS is usually only signed; payloads are readable. Never put secrets or sensitive data in claims.

**Logout clearing only client-side tokens.** Copied tokens may remain valid. Handle sessions, refresh tokens, and server-side revocation.

**Ignoring refresh token reuse.** Reused old tokens may indicate copying. Use rotation and reuse detection if supported by the issuer.

**Failing to protect backups and caches.** Tokens can survive in snapshots or caches after primary deletion. Manage all copies and invalidation.

**Treating secret stores as sufficient.** Overly broad vault read permissions or plaintext logs still leak tokens. Control both application permissions and observability pipelines.

**Failing to separate tokens by audience and scope.** Tokens can be used against unintended APIs. Restrict resource servers and privileges at issuance.

## 22. Token Storage Review Checklist

- [ ] Classified access tokens, refresh tokens, ID tokens, and session IDs.
- [ ] Identified issuer, subject, audience, scope, and lifetimes.
- [ ] Mapped tokens from issuance through revocation.
- [ ] Browser does not store sensitive long-lived tokens in `localStorage` when safer options exist.
- [ ] Session cookies carry `Secure`, `HttpOnly`, `SameSite`, and appropriate scope.
- [ ] Cookie-based state changes have CSRF protection.
- [ ] Browser apps use suitable OAuth flows and PKCE where applicable.
- [ ] BFF or backend holds downstream tokens when architecturally appropriate.
- [ ] Mobile/desktop apps use OS secure storage.
- [ ] Backends prefer workload identities or short-lived tokens.
- [ ] Secrets do not reside in source code, images, logs, or artifacts.
- [ ] Databases store only hashes if verification-only; managed-key encryption if recovery is needed.
- [ ] Refresh tokens implement rotation, reuse detection, and expiry policies where supported.
- [ ] JWTs verify issuer, audience, signature, expiry, and algorithms.
- [ ] Token caches are partitioned by principal, tenant, audience, and scope.
- [ ] Logout and revocation handle sessions, refresh tokens, and access tokens per policy.
- [ ] Backups, snapshots, and device sync are included in the threat model.
- [ ] Logs, traces, crash reports, and analytics implement redaction.
- [ ] Testing covers storage, URL leakage, logging, expiry, rotation, and revocation.
- [ ] Incident procedures exist for exposed tokens and verifying old tokens become invalid.

## 23. Required Outputs

A token storage review should produce:

1. **Token inventory:** token type, issuer, client, subject, audience, scope, expiry, and status.
2. **Data flow:** where tokens are issued, transmitted, stored, used, refreshed, and revoked.
3. **Storage decision record:** rationale for choosing cookies, memory, secure storage, BFF, vault, or database.
4. **Threat model:** XSS, CSRF, replay, device compromise, log leakage, backups, and caches.
5. **Access matrix:** which principals and workloads can read, use, decrypt, or revoke tokens.
6. **Key management record:** KMS/HSM, decrypt permissions, rotation, and backups.
7. **Session lifecycle:** login, renewal, rotation, logout, revocation, and expiry.
8. **Test evidence:** storage inspection, cookie attributes, redaction, refresh reuse, and revocation.
9. **Incident procedure:** containment, token revocation, key rotation, log review, and recovery.
10. **Exception register:** static tokens, non-compliant storage, legacy clients, and remediation plans.

Outputs must link tokens to principals, clients, resource servers, storage locations, and accountable owners. Whenever an application changes architecture, adds clients, switches issuers, or adopts a BFF, storage decisions and revocation mechanisms must be re-evaluated.

Token storage is part of identity and session design. When tokens are stored in the right places, readable only by necessary components, scoped and time-bounded, kept out of logs and URLs, and revocable during incidents, organizations reduce session takeover likelihood and limit the impact of stolen credentials.
