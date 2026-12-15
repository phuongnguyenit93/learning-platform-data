# Token Leakage

## Learning Objectives

After this lesson, you will be able to:

- Explain token leakage and distinguish an exposed token from an expired or revoked token.
- Identify token and credential types vulnerable to exposure across applications, APIs, browsers, mobile, cloud, and pipelines.
- Assess impact based on permissions, scope, lifetime, audience, tenant, and token replayability.
- Find signs of tokens appearing in logs, URLs, source code, repositories, telemetry, and support systems.
- Design protections for tokens during issuance, storage, transmission, usage, and revocation.
- Build an incident response workflow for exposed tokens, including verification, containment, revocation, rotation, and impact assessment.
- Maintain inventories and monitoring to reduce detection and remediation times for token leakage.

## 1. What is Token Leakage?

**Token leakage** is a situation in which an authentication or authorization token is exposed to a person, system, or component not authorized to use it. Tokens can be copied from logs, URLs, source code, browsers, devices, telemetry, support tickets, or intermediary services.

Tokens typically represent access rights. If a token is a bearer token, any party holding it and meeting usage conditions can use it until the token expires, is revoked, or is blocked by another control.

Token leakage does not automatically mean every account or system has been compromised. Impact depends on token type, audience, scope, privileges, lifetime, client binding, and what actions have already been performed with that token.

Examples:

- A user's access token appears in application logs.
- A refresh token is written into a mobile crash report.
- A session cookie is included in a screenshot or support ticket.
- An API key with administrative permissions is committed to a repository.
- A cloud access token is saved in a configuration file or CI artifact.
- A URL containing a one-time token is forwarded via email or analytics systems.
- A service account token appears in dumped environment variables.

Tokens can be short-lived yet carry high value. Manage tokens as credentials and protect them throughout their lifecycle.

## 2. Token Types to Distinguish

| Type | Purpose | Risk When Exposed |
|---|---|---|
| Access token | Authorizes calling APIs or accessing resources | Holder can perform actions within scope and lifetime |
| Refresh token | Mints new access tokens without re-login | Can prolong access after old access tokens expire |
| ID token | Conveys user authentication details to OpenID Connect clients | Can leak identity info or be misused if mistaken for an access token |
| Session cookie | Links browser to an authenticated session | Enables session takeover if copied without extra bindings |
| API key | Identifies an application or grants API access | Impact depends on key privileges and management |
| Personal access token | Represents a user or account in developer tools | Can access repositories, packages, issues, or resources per scope |
| Service token | Allows services or workloads to call other systems | Can open cross-system access paths |
| Cloud credential/token | Authorizes calling cloud APIs or control planes | Can impact cloud resources, data, and configurations |
| Password reset/recovery token | Authorizes completing an account recovery step | Can lead to account takeover while valid and unused |
| Signed URL | Grants access to a resource within specific time or conditions | Can allow uploading, downloading, or acting on resources |

Token types are not interchangeable. ID tokens primarily convey authentication outcomes to clients; access tokens are presented to resource servers to access APIs. Never send an ID token to an API merely because it is also a JWT.

JWT is a token format that can be signed or encrypted per configuration. A signed JWT without payload encryption allows anyone holding the token to read its claims. Signatures verify integrity and origin; they do not make a token confidential.

## 3. Bearer Tokens and Sender-Constrained Tokens

### 3.1. Bearer Tokens

A bearer token can be used by whichever party holds it. If copied, another party can use it without possessing the original device or key.

That is why bearer tokens must be protected like passwords carrying access rights. Never put tokens in URLs, logs, or uncontrolled channels.

### 3.2. Sender-Constrained Tokens

Some architectures bind tokens to a client's key or identity, rendering copying the token alone insufficient for use.

Examples:

- **DPoP:** binds the token to a client's public key via per-request proofs.
- **Mutual TLS (mTLS):** binds token usage to the client certificate in the TLS connection.
- **Device-bound credentials:** binds credentials to a device or protected key storage, depending on platform.

Sender constraints reduce impact when a token is copied, yet do not eliminate the need to protect private keys, devices, and sessions. If both token and key are exposed, or a valid endpoint is compromised, risk remains.

## 4. Why Do Tokens Leak?

### 4.1. Logging Tokens

Applications may log full request headers, query strings, cookies, or response bodies for debugging. If logs contain `Authorization` headers, session cookies, or refresh tokens, anyone with log read access can harvest credentials.

Logs are routinely replicated to SIEMs, APMs, storage systems, data lakes, and monitoring providers. One unsafe log line can generate many copies.

### 4.2. Placing Tokens in URLs

Tokens in query strings can appear in:

- Browser history and bookmarks.
- Reverse proxy or web server access logs.
- Analytics and tracking tools.
- `Referer` headers when browsers navigate elsewhere, depending on policy.
- Screenshots, emails, chats, or tickets containing URLs.

Prefer transmitting tokens in headers or appropriate protocol mechanisms. If a specialized flow requires a URL token, restrict lifetime, permissions, scope, and reusability, while avoiding logging full URLs.

### 4.3. Source Code and Repositories

Tokens can be committed in source code, config files, notebooks, scripts, test fixtures, sample requests, or internal docs. Removing a token from a new commit does not erase it from Git history, forks, caches, or published artifacts.

### 4.4. Browsers and Frontends

Tokens can leak via local storage, session storage, IndexedDB, JavaScript state, extensions, source maps, or XSS bugs. Same-origin code with access to client-side data can extract tokens stored in JavaScript-readable areas.

`HttpOnly` cookies prevent JavaScript from reading cookies directly, yet do not eliminate the risk of XSS executing actions on the user's behalf within the session.

### 4.5. Mobile and Desktop Devices

Tokens can appear in application logs, crash dumps, backups, clipboards, notifications, deep links, cache files, or unprotected storage. Storing tokens in OS-protected areas mitigates risk yet requires proper implementation.

### 4.6. CI/CD and Build Systems

Tokens can leak via:

- Job console output.
- Debug traces or shell history.
- Artifacts and caches.
- Printed environment variables.
- Test reports or dependency scanner output.
- Shared runners or compromised runners.
- Config files baked into images.

Secret masking is a useful layer, yet does not guarantee every encoding or display format is masked.

### 4.7. Telemetry and Third-Party Systems

APMs, analytics, error tracking, session replay, and support tooling can capture URLs, headers, form fields, or browser data. Without masking configured, tokens can be shipped to unintended providers.

### 4.8. Manual Sharing and Support Operations

Staff may send tokens via email, chat, screenshots, or tickets while requesting support. Tokens used to reproduce bugs can remain valid long after the issue is resolved.

### 4.9. Proxies, Gateways, and Intermediaries

Reverse proxies, API gateways, service meshes, or debug middleware may log or forward headers. Control where tokens are read, stored, and forwarded, as well as who can access each component.

## 5. Impact of Exposed Tokens

Impact must be assessed by the permissions the token represents and the systems it can reach.

### 5.1. User Session Takeover

A user's session cookie or access token can grant access to data and features within the session scope. For high-privilege users, impact can far exceed ordinary accounts.

### 5.2. Data Access

Tokens with read scopes can expose profiles, documents, orders, reports, or personal data. Determine data types, tenants, record counts, and how long the token could have been used.

### 5.3. Data Modification or Deletion

Tokens with write, delete, or admin scopes can alter business state, configurations, accounts, or access rights. Do not inspect only read capabilities.

### 5.4. Cross-System Access

Service account or workload tokens may be accepted across many APIs. A token seemingly intended for one service can open paths to databases, message brokers, cloud APIs, or deployment systems.

### 5.5. Persistent Access

Refresh tokens, long-lived API keys, or credentials can outlive access tokens. Revoking only the access token while the refresh token stays active allows holders to mint new tokens.

### 5.6. Incident Blast Radius

A token leaked into centralized logs may be accessible to many people or systems. A token committed to a public repository can be copied rapidly. Incident scoping must account for every copy, environment, and client that may have received the token.

## 6. Assessing Token Leakage Severity

Do not assess solely by token name or whether the token is unexpired. Consider these factors:

| Factor | Question |
|---|---|
| Token type | Access, refresh, session, API key, or recovery token? |
| Identity | Which user, service, or application does the token represent? |
| Privilege | Does the token grant read, write, admin, or credential-minting rights? |
| Scope | Which APIs and actions are permitted? |
| Audience | Which resource servers accept the token? |
| Tenant | Is the token scoped to one tenant or broader? |
| Expiration | When does the token expire? |
| Revocation | Can it be revoked immediately or must it wait to expire? |
| Sender constraint | Is the token bound to a key or device? |
| Exposure channel | Exposed in a public repo, internal log, or restricted ticket? |
| Copies | How many copies exist and who can access them? |
| Observed use | Are there signs the token was used unexpectedly? |

Refresh tokens can be riskier than short-lived access tokens because they can mint new credentials. Nevertheless, a short-lived admin access token can still cause major impact if used immediately.

## 7. Detecting Token Leakage

### 7.1. Secret Scanning in Repositories

Run secret scanning across pull requests, repositories, and commit histories. Address both new tokens and historical credentials.

When detected, never copy tokens into tickets or reports. Record only credential type, location, commit, timestamp, owner, and a safe reference.

### 7.2. Reviewing Logs and Telemetry

Audit logging, APM, error tracking, and session replay configs for fields risking token capture. Organization-approved detection rules matching header names, cookies, or credential patterns can be used.

Avoid exporting raw logs containing tokens to another location for investigation. Use masked queries, least privilege, and secure evidence storage.

### 7.3. Detecting Anomalous Usage

Signals include:

- Same token appearing from incompatible sources or devices.
- Token used outside normal hours or regions.
- APIs called with unexpected scopes or endpoints.
- Sudden spikes in request frequency.
- Token used after user logout or password change, depending on session design.
- Refresh token used from a different client or location.
- Service token accessing resources outside known dependencies.

Different IPs do not automatically prove token theft. Users switch networks, use VPNs, or traverse proxies. Combine multiple signals.

### 7.4. Detection via Cloud and Identity Audits

Review token issuance events, consents, API key creation, scope changes, app registrations, service principal creations, and permission changes. Unusual credential issuance can signal persistence attempts.

### 7.5. Monitoring Tokens in URLs

Inspect access logs and telemetry to detect query parameters matching token names or patterns. When found, mask values in outputs and identify which components collected those URLs.

## 8. Protecting Tokens in Transit

### 8.1. Using TLS

Transmit tokens over HTTPS with properly configured TLS. Avoid sending tokens over unencrypted HTTP or via redirects to untrusted origins.

### 8.2. Avoiding Bearer Tokens in URLs

For APIs, prefer sending access tokens in the `Authorization` header per protocol. For cookie-based sessions, use properly configured cookies alongside CSRF defenses.

If a special flow requires tokens in URLs, assess it separately since URLs are frequently saved and shared across many components.

### 8.3. Controlling Redirects

Do not automatically forward tokens or `Authorization` headers to other hosts. Clients and proxies must handle redirects per policy, especially across origin or scheme changes.

### 8.4. Client Binding When Appropriate

For high-assurance systems, consider sender-constrained tokens such as DPoP or mTLS. Managing corresponding keys and certificates is part of this control.

## 9. Protecting Tokens at Rest

### 9.1. Server-Side

- Store tokens and secrets in a secret manager or suitable credential vault.
- Encrypt at rest and restrict read permissions.
- Never hardcode tokens in source code or images.
- Never share a single long-lived token across multiple applications.
- Separate credentials by environment and workload.
- Monitor access to secret vaults.
- Maintain rotation and revocation procedures.

If systems store tokens only for verification, store hashes when protocol design permits. Never apply hashing arbitrarily to tokens that must be sent back to resource servers.

### 9.2. Browsers

Prefer architectures minimizing direct JavaScript custody of long-lived tokens. For session cookies, evaluate `Secure`, `HttpOnly`, and `SameSite`, and implement CSRF protections.

`localStorage` and `sessionStorage` are readable by same-origin JavaScript. Storing tokens there exposes them to XSS or third-party scripts.

No single storage choice fits every architecture. Evaluate OAuth/OIDC flows, frontend models, backend-for-frontend, CSRF, XSS, and revocability.

### 9.3. Mobile and Desktop

Use OS-protected credential storage, such as Keychain or Keystore where appropriate. Avoid writing tokens to logs, config files, clipboards, or notifications. Check backups, crash reports, and debug mechanisms.

### 9.4. CI/CD

Use secret managers or short-lived credential issuance for jobs. Scope secrets by repository, environment, and job. Never print environment variables or tokens to consoles. Restrict runner permissions and credential lifetimes.

## 10. Protecting Access Tokens

Access tokens should carry the minimal required scopes and audiences. Resource servers must validate tokens before authorizing actions.

For JWT access tokens, checks typically include:

- Signature using trusted algorithms and keys.
- Matching issuer.
- Audience matching the API.
- Expiration and time claims.
- Required scopes or permissions.
- Tenant and subject matching the resource.
- Supplemental claims per agreed profile.

Never accept algorithms or signing keys merely because the token declares them. Never skip audience, issuer, or expiration checks.

For opaque tokens, resource servers can use introspection or equivalent status checks. Protect the introspection channel and resource server access credentials.

## 11. Protecting Refresh Tokens

Refresh tokens usually carry high value because they can mint new access tokens.

Key measures:

- Restrict which clients may use them.
- Store more securely than access tokens.
- Use refresh token rotation when supported by the platform.
- Detect reuse of superseded tokens.
- Revoke the token family on detected reuse per policy.
- Enforce lifetimes and idle timeouts.
- Bind to client or device where appropriate.
- Revoke on user logout, password change, or security incidents per policy.

### 11.1. Refresh Token Rotation

In rotation, each successful refresh issues a new refresh token and invalidates the old token. If the old token reappears, it may indicate the token was copied.

Clearly define handling for race conditions, retries, and multiple devices to avoid locking out legitimate users accidentally. Systems should record token families or grants without storing raw token values.

## 12. Protecting Session Cookies

Session cookies are typically bearer credentials tied to browser sessions.

Attributes to evaluate:

- **Secure:** send cookie only over HTTPS.
- **HttpOnly:** prevent JavaScript from directly reading the cookie.
- **SameSite:** control cookie sending in cross-site contexts.
- **Path/Domain:** restrict cookie transmission scope appropriately.
- Reasonable lifetimes and server-side expiration mechanisms.
- Regenerate session ID after authentication or permission changes.
- Revoke session upon logout, account lock, or incidents.

Cookie flags do not replace authorization, CSRF protection, XSS controls, or server-side session revocation.

## 13. Preventing Tokens in Logs, URLs, and Telemetry

### 13.1. Multi-Layer Redaction

Mask tokens before data is written to logs. Layers may include applications, frameworks, reverse proxies, API gateways, WAFs, APMs, and support systems.

Do not mask only the `Authorization` header if tokens can also appear in cookies, query strings, request bodies, or exception messages.

### 13.2. Log Field Allowlists

Prefer logging necessary fields such as request ID, endpoint, client ID, authentication result, scope, or token type. Do not log full headers and bodies by default.

### 13.3. Telemetry Masking

Configure exclusions or masking for URL queries, form fields, cookies, and sensitive headers. For session replay, avoid capturing page contents or inputs in areas holding credentials.

### 13.4. Testing with Dummy Data

Generate dummy tokens in test environments to verify logs, APM, error reports, and ticket integrations mask values. Never use real production tokens to test masking.

## 14. Preventing Token Leakage in Development Workflows

### 14.1. Secret Scanning

Enable secret scanning on commits, pull requests, repositories, and artifacts. Maintain processes for handling false positives and discovered real credentials.

### 14.2. Keeping Secrets Out of Build Artifacts

Inspect Docker images, packages, frontend bundles, source maps, mobile packages, and config files. Never put server-side secrets into frontend apps or public artifacts.

### 14.3. Limiting Pipeline Permissions

Each job should receive only credentials needed for its task. Use short-lived credentials whenever possible, isolate untrusted runners, and protect logs.

### 14.4. Change Reviews

Review changes affecting OAuth scopes, token lifetimes, logging, redirect URIs, cookies, storage, secret managers, and service account permissions.

### 14.5. Staff Guidance

Never send tokens via email, chat, or tickets. When requesting support, provide request IDs, timestamps, credential types, and redacted info. If a token was shared, treat it as an event requiring assessment and appropriate revocation.

## 15. Incident Response Process for Exposed Tokens

When token leakage is discovered, coordinate incident response, application owners, identity teams, and receiving system owners.

### Step 1: Record and Preserve Evidence

Record token type, discovery location, timestamp, owner, environment, and source. Mask token values in tickets and reports. Store evidence in controlled vaults rather than replicating tokens across places.

### Step 2: Identify Token and Permissions

Find issuer, subject, client, audience, scope, tenant, expiration, refresh grant, and associated permissions. If the token cannot be decoded or its source is unclear, contact the owner/IdP to look up by ID or safe fingerprint.

### Step 3: Assess Exposure Extent

Determine where the token appeared, who had access, duration of exposure, copy count, likelihood of download, and anomalous usage signs.

### Step 4: Containment

Depending on credential type and impact, consider:

- Revoking related sessions or grants.
- Revoking refresh tokens and token families.
- Disabling affected API keys or service credentials.
- Suspending affected clients or integrations.
- Restricting scopes or permissions.
- Blocking access via measures approved by owners and incident commanders.

Do not delete logs or evidence before responders confirm required data is preserved.

### Step 5: Rotation

Issue new credentials via secure workflows, update secret managers and dependent workloads, then invalidate old credentials. Check all copies in repositories, pipelines, devices, and vendors.

Do not automatically rotate all system signing keys merely because a single access token leaked. Signing key rotation has wide impact and is necessary only when signing keys or issuance mechanisms are compromised.

### Step 6: Investigate Usage

Review authentication, API gateway, resource server, cloud audit, and application logs to identify requests made using the token. Check read, modified, deleted, or exported data; identify involved accounts and systems.

### Step 7: Recovery and Verification

Confirm old tokens are no longer accepted via revocation or expiration. Verify legitimate clients use the new credentials, services operate normally, and alerts are active.

### Step 8: Lessons Learned

Determine root cause, propagation path, missing controls, and owner accountability. Update procedures, logging, secret scanning, token lifetimes, and training.

## 16. Revocation and Rotation: Key Distinctions

### 16.1. Expiration Is Not Revocation

Expired tokens will no longer be accepted after `exp` if resource servers validate properly. Revocation is actively invalidating tokens before expiration via system mechanisms.

### 16.2. Stateless JWTs Can Be Hard to Revoke Immediately

If APIs verify only JWT signature and expiry without querying state, tokens may remain valid until expiration. Shrink risk windows using short-lived access tokens, introspection, TTL-bounded denylists, credential versions, or suitable policy mechanisms.

### 16.3. Revoking Refresh Tokens

Revoking refresh tokens or grants typically stops minting new access tokens. However, already-issued access tokens may stay valid until expiry or until rejected by resource servers via extra mechanisms.

### 16.4. Credential Rotation

Rotation requires coordination across issuance, secret managers, and consuming workloads. Avoid replacing credentials without a transition plan, which can disrupt services or leak new tokens along the old path.

### 16.5. Signing Key Rotation

If a private signing key is exposed, coordinate with the IdP and resource servers to replace keys, update JWKS/trust configurations, identify affected tokens, and handle already-issued tokens. This is an issuance-level incident, distinct from a single copied token.

## 17. Inventory and Token Lifecycle Management

Storing individual token values is unnecessary. Manage metadata to know which credentials exist, who owns them, and how to revoke them.

| Field | Content |
|---|---|
| Credential ID | Internal identifier or safe fingerprint |
| Token type | Access, refresh, session, API key, or service token |
| Issuer | Issuing component |
| Subject/owner | User, service, or application |
| Client | Authorized application |
| Audience | Target resource server or API |
| Scope/privilege | Granted permissions |
| Environment | Production, staging, or development |
| Issued/expiry | Issuance and expiration timestamps |
| Storage location | Secret manager or approved storage location |
| Rotation policy | Rotation cadence or conditions |
| Revocation method | How revocation is executed |
| Last reviewed | Review date |
| Evidence | Provisioning, audit, or test reference |

Illustrative metadata example:

~~~yaml
credential_id: CRED-API-042
type: service_access_token
issuer: enterprise-identity-provider
subject: reporting-service
client_id: reporting-worker
audience:
  - reporting-api
scopes:
  - reports.read
environment: production
storage:
  location: approved-secret-manager
  raw_value_stored_in_inventory: false
lifecycle:
  short_lived: true
  rotation: automatic
  revocation: revoke_client_grant
owner: data-platform
review_date: "2027-05-01"
~~~

This example describes metadata only. Never store raw tokens, refresh tokens, cookies, private keys, or secrets in the inventory.

## 18. Real-World Example: Access Token Logged to APM

A web application calls an API through a backend. After debug mode is enabled, middleware logs the full `Authorization` header into APM traces. Traces are shared across multiple engineering teams and a monitoring vendor.

Response workflow:

1. **Detection:** secret scanning or trace review spots token-like data in the `Authorization` field.
2. **Verification:** owner identifies token type, issuer, client, audience, scope, and lifetime.
3. **Scoping:** identify affected traces, dashboards, exports, retention, and groups with access.
4. **Containment:** revoke appropriate grants or sessions; handle refresh tokens and token families if present.
5. **Investigation:** inspect API gateway and resource server logs for unexpected activity.
6. **Rotation:** issue new credentials if needed, update usage sites, and invalidate old credentials.
7. **Source fix:** configure middleware to log only allowlisted metadata and mask `Authorization`, `Cookie`, and query tokens.
8. **Verification:** use dummy tokens in a test environment to verify APM stores no sensitive values.
9. **Recurrence prevention:** add logging configuration checks to code reviews and deployment pipelines.

This example shows tokens can leak even when applications use HTTPS and APIs lack direct vulnerabilities. A misconfigured observability system can itself become a credential leakage source.

## 19. Token Leakage Prevention and Response Checklist

- [ ] Inventoried token and credential types in use.
- [ ] Every token has a clear owner, issuer, client, audience, and scope.
- [ ] Tokens have appropriate lifetimes and least-privilege permissions.
- [ ] Refresh tokens are protected with rotation/revocation workflows.
- [ ] Tokens are kept out of URLs unless covered by an approved exception design.
- [ ] `Authorization` headers, cookies, and sensitive bodies are masked in logs.
- [ ] APM, analytics, crash reports, and session replay are reviewed for masking.
- [ ] Repositories, Git history, artifacts, and images undergo secret scanning.
- [ ] Frontends contain no server-side secrets or unnecessary long-lived tokens.
- [ ] Mobile/desktop apps use proper storage and do not log tokens to crashes/logs.
- [ ] CI/CD issues credentials per job with bounded lifetimes.
- [ ] Redirects and proxies do not forward tokens to untrusted origins.
- [ ] JWTs verify signature, issuer, audience, lifetime, and scope.
- [ ] API keys and service tokens support revocation.
- [ ] Anomalous token usage detection is in place.
- [ ] Containment, revocation, rotation, and investigation workflows exist.
- [ ] Logs and evidence are preserved without spreading tokens.
- [ ] Post-remediation testing verified old tokens are rejected.
- [ ] Masking is tested using dummy data.
- [ ] Owners and credential review dates are recorded.

## 20. Common Mistakes

**Treating tokens like ordinary data:** tokens are credentials capable of granting access. Secret controls must apply.

**Masking only the `Authorization` header:** tokens can also appear in cookies, URLs, bodies, exceptions, telemetry, or crash reports.

**Assuming HTTPS prevents all leaks:** TLS protects data in transit yet does not stop logs, browser history, extensions, or intermediaries from storing tokens.

**Removing tokens only from new commits:** Git history, forks, caches, and old artifacts can still retain credentials.

**Revoking only access tokens:** related refresh tokens or API keys can keep minting access.

**Assuming signed JWTs are secret:** signatures do not encrypt payloads. Avoid placing sensitive data in claims without proper design.

**Using long-lived, broad-privilege tokens:** increases duration and blast radius upon exposure.

**Trusting secret masking unconditionally:** masking can miss alternate encodings, formats, or logging paths. Test with dummy data.

**Deleting logs immediately upon discovery:** can destroy forensic evidence. Restrict access and preserve per incident workflows.

**Rotating all signing keys for every token incident:** signing key rotation has broad impact; choose measures matching the credential actually exposed.

**Skipping post-revocation verification:** confirm old tokens are rejected and legitimate clients operate with new credentials.

## 21. Conclusion

Token leakage can turn a logging, configuration, or information-sharing mistake into unauthorized access across applications, APIs, cloud platforms, and identity systems. Impact depends on token type, owner, scope, audience, lifetime, revocability, and usage evidence.

Sound management requires protecting tokens everywhere: during issuance, transit, storage, logging, client usage, pipeline execution, and revocation. When a leak is detected, preserve evidence, determine permissions, contain, revoke, execute scoped rotation, investigate activity, and verify old tokens are no longer accepted. Inventories, secret scanning, masking, short token lifetimes, and continuous monitoring help reduce both the likelihood and duration of incident impact.

## Key Terms to Remember

- **Token leakage:** exposure of a token to unauthorized people or components.
- **Bearer token:** a token usable by whichever party holds it.
- **Access token:** a credential used to access APIs or resources.
- **Refresh token:** a credential used to request new access tokens.
- **ID token:** a token conveying user authentication claims in OpenID Connect.
- **Session cookie:** a cookie linking a browser to an authenticated session.
- **JWT:** a token format that can be signed or encrypted.
- **Audience:** the resource server or target for which a token is issued.
- **Scope:** the set of actions or resources a token is permitted to access.
- **DPoP:** a mechanism binding tokens to client keys via per-request proofs.
- **Token rotation:** replacing old tokens or credentials with new ones per procedure.
- **Revocation:** invalidating a credential before its natural expiration.
- **Secret scanning:** detecting credentials or secrets embedded in source code and artifacts.
- **Containment:** actions limiting scope and stopping an incident from spreading further.
