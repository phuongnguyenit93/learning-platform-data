# Browser storage

Browser storage is the collection of mechanisms provided by browsers for websites to store data on the client side and reuse it across navigations, page loads, or sessions. Common mechanisms include cookies, localStorage, sessionStorage, IndexedDB, the Cache API, and storage areas managed by service workers. Some applications also use the File System Access API or Origin Private File System (OPFS) to work with large datasets and local files.

Browser storage improves performance, supports offline work, and preserves UI state. However, data stored in the browser resides in an environment accessible to users, extensions, same-origin JavaScript, and device software. If an application stores tokens, personal details, or business data without clearly defining purpose, lifetime, and revocation, browser storage can become a path for data exposure or session hijacking.

In attack surface management, browser storage must be viewed as part of the data flow and trust boundary. The question is not merely which storage API holds data, but which scripts can read it, when data is transmitted automatically, how users can alter values, how long data persists, and what happens upon logout, account switching, privilege revocation, or shared device usage.

This lesson explains how to inventory browser storage, understand origin and cookie scopes, choose appropriate data storage locations, protect tokens and sensitive data, control caching and service workers, manage data lifecycles, and test within an approved scope.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish cookies, localStorage, sessionStorage, IndexedDB, the Cache API, and other storage areas.
- Explain data access scope by origin, site, domain, path, and browsing context.
- Determine which data can be stored in the browser and which should stay on the server.
- Assess risks of XSS, CSRF, extensions, shared devices, and token theft.
- Select appropriate mechanisms for storing sessions, access tokens, refresh tokens, and UI data.
- Design consistent lifetimes, data deletion, logout, and account-switching behavior.
- Protect data inside IndexedDB, the Cache API, and service workers.
- Understand the limits of client-side encryption and defense-in-depth measures.
- Plan browser storage testing and track changes in the attack surface inventory.

## 1. Browser Storage in Web Architecture

Websites often use browser storage to avoid re-fetching data, support offline usage, remember preferences, or maintain state across pages. Each API has its own access model and lifecycle.

| Mechanism | Common purpose | Security traits to note |
|---|---|---|
| Cookie | Session IDs, small preferences, server-side signals | Browsers can auto-send on requests; supports Secure, HttpOnly, SameSite |
| localStorage | UI preferences, small long-lived data | Same-origin JavaScript can read/write; synchronous and lacks HttpOnly |
| sessionStorage | Temporary per-tab/browsing-context state | Accessible to same-origin JavaScript; typically cleared when tab/session closes |
| IndexedDB | Structured data, multiple records, offline caches | Accessible to same-origin JavaScript; supports transactions and object storage |
| Cache API | Stores Request/Response pairs for web apps and service workers | Application manages cache manually; private responses can persist post-logout |
| Service worker storage | Data and assets serving offline/interception | Service worker scripts can persist per browser lifecycle and scope |
| OPFS/File System Access | Large local files or datasets | Access permissions, lifecycle, and residual data require management |
| HTTP cache | Caches responses per HTTP rules | Requires appropriate Cache-Control, Vary, and CDN/browser policies |

Not all data needs persistent storage. Recomputable state should preferably be fetched from the server or regenerated as needed. Sensitive data requires explicit justification if stored on devices, alongside verifiable lifetimes and deletion mechanisms.

### 1.1. Reference Data Flow

~~~mermaid
flowchart LR
    U[User] --> B[Browser]
    B --> JS[Same-origin JavaScript]
    JS --> C[Cookie API]
    JS --> L[localStorage / sessionStorage]
    JS --> I[IndexedDB]
    SW[Service worker] --> CA[Cache API]
    JS --> SW
    B --> H[HTTP request]
    C -->|Automatic cookies per policy| H
    H --> S[Web application / API]
    S --> D[(Server-side data)]
    JS -->|Fetch/XHR| H
~~~

The diagram illustrates that browser storage has multiple access paths. Same-origin JavaScript can generally read localStorage, sessionStorage, IndexedDB, and the Cache API. Cookies can be configured HttpOnly so JavaScript cannot read them directly, yet browsers still transmit cookies per cookie rules. Therefore, HttpOnly cookies reduce value theft via JavaScript, but do not stop XSS from issuing requests using the active session.

## 2. Origin, Site, and Browsing Context Boundaries

The protection scope of browser storage relies on the same-origin policy model and rules specific to each API. Distinguish origin from site and domain.

### 2.1. Origin

An origin is defined by the tuple of scheme, host, and port. For example, https://app.example.com:443 and https://api.example.com:443 are two different origins because hosts differ. http://app.example.com and https://app.example.com are also different origins because schemes differ.

localStorage, sessionStorage, and IndexedDB are partitioned by origin under the browser model. A script from another origin ordinarily cannot directly read the current origin's data through these APIs.

The same-origin policy does not protect against malicious scripts already running inside the application's own origin. If XSS or a compromised third-party dependency runs in the page, that script generally inherits the application's storage access privileges.

### 2.2. Site and Cookies

Cookies follow rules for domain, path, Secure, and SameSite. SameSite relies on the concept of site, which is not identical to origin. Two subdomains can be distinct origins yet belong to the same site as defined by the browser.

Setting cookies with a broad Domain allows them to be sent to many subdomains. A compromised or lower-trust subdomain can increase risks of cookie injection, data leakage, or cookie misuse. For sessions, prefer host-only cookies by omitting Domain.

Path controls which requests transmit cookies, but is not a strong security boundary between applications on the same host. Never rely on Path to isolate untrusted applications.

### 2.3. Browsing Context and sessionStorage

sessionStorage is partitioned by origin and top-level browsing context. Data normally survives reloads within the same tab, yet is not shared like localStorage across independent tabs. When a tab or browsing context closes, data is generally discarded; browser session-restore behavior can affect real-world persistence.

Do not use sessionStorage as a mechanism to protect secrets. Same-origin JavaScript can still read it, and data can survive longer than anticipated in certain tab or session-restore scenarios.

## 3. Threat Model for Browser Storage

Browser storage is a client-side storage environment; consequently, assume users can view and alter their own data, and scripts running in the origin can access most storage not protected by HttpOnly.

### 3.1. Threat Actors and Risk Sources

- XSS scripts injected via input, templates, dependencies, or user-generated content.
- Compromised third-party libraries permitted to execute in the page.
- Browser extensions with permissions to read or modify page data per granted rights.
- Shared, lost, or malware-compromised devices.
- Users modifying localStorage, IndexedDB, or requests via developer tools.
- Caches or service workers retaining stale data after logout or account switching.
- Unmanaged subdomains able to interact with broadly scoped cookies.
- Browser profile syncing or device backups persisting data elsewhere.
- Logic flaws causing the application to trust roles, tenants, or permissions stored by the client.

### 3.2. Assets to Protect

- Session IDs, access tokens, refresh tokens, and authentication details.
- Personal data, profiles, financial details, and business content.
- Tenant data and authorization state.
- Offline content, drafts, and downloaded files.
- CSRF tokens and challenge data.
- Application configuration, feature flags, and session state.
- Cached responses containing personal or internal data.

### 3.3. Primary Risks

| Risk | Cause | Impact |
|---|---|---|
| XSS token theft | Tokens reside in JavaScript-readable storage | Session hijacking or API calls |
| Client-side tampering | App trusts roles, tenants, or permission values in storage | UI control bypass or unauthorized API calls |
| Persistent sensitive data | Private data remains after logout | Next user or malware reads data |
| Cache leakage | Private responses stored in unpartitioned caches | Displays data for the wrong account |
| Cookie scope exposure | Cookie Domain too broad | Cookies sent to unneeded subdomains |
| CSRF | Browser auto-sends cookies on cross-site requests | Unintended actions under valid sessions |
| Service worker persistence | Old worker or cache continues serving content | Loads outdated scripts or data |
| Extension/device access | Software privileged on browser/profile reads data | Leaks locally stored data |
| Storage exhaustion | Storing excessive data or huge payloads | App errors, lost offline capability, or local denial of service |

Not all risks are solved by switching storage APIs. Determine who can read data, whether the application trusts that data, when data is sent automatically, and whether the server enforces permissions independently.

## 4. Classifying Data Before Storage

Before choosing storage, classify data by sensitivity, required retention duration, and regenerability.

| Data category | Example | Reference handling |
|---|---|---|
| Non-sensitive preferences | Language, theme, sidebar state | Can use localStorage or appropriate cookies |
| Temporary state | Active tab, UI filters, wizard steps | sessionStorage or memory |
| Offline data | Drafts, downloaded catalogs, offline work data | IndexedDB with classification, limits, and explicit deletion |
| Public data | Static assets, images, fonts | HTTP cache or Cache API |
| Personal data | Profiles, history, documents | Limit storage; if needed, partition by account and clear on logout |
| Session credentials | Session ID | Secure, HttpOnly, appropriate SameSite cookie or BFF model |
| Access/refresh tokens | Tokens for calling APIs | Avoid long-term storage in JavaScript storage; consider BFF or suitable token models |
| Long-lived secrets | API keys, private keys, passwords | Never store in standard web storage |

A helpful rule is storing only data truly required for client-side features. Do not store copies of entire profiles or API responses simply because they might be reused later. If data can be safely re-fetched from the server, consider not storing it or storing only a reduced-sensitivity subset.

## 5. Cookies for Sessions and Authentication

Cookies offer the advantage that browsers can transmit them automatically on requests while servers set protective attributes. For web sessions, HttpOnly cookies are typically safer than letting JavaScript read session IDs.

### 5.1. Critical Attributes

- Secure: transmit cookies exclusively over HTTPS.
- HttpOnly: prevent ordinary JavaScript from reading cookies.
- SameSite: govern cookie transmission in certain cross-site contexts.
- Domain: if omitted, cookies usually apply only to the host that set them.
- Path: restricts request paths sending cookies; not a strong security boundary.
- Expires/Max-Age: sets browser-side cookie lifetime; server must still verify session expiry independently.

Example host-only session cookie:

~~~http
Set-Cookie: __Host-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The __Host- prefix requires Secure, Path=/, and no Domain on supporting browsers. It helps mitigate certain risks of cookies being overwritten by subdomains. Cookies must still be verified and revoked on the server.

### 5.2. Cookies and CSRF

Because browsers attach cookies automatically, state-changing endpoints require CSRF protections. Controls can include:

- Session-bound CSRF tokens.
- Checking Origin or Referer per policy.
- SameSite aligned with application flows.
- Never using GET for state-changing operations.
- Restricting CORS credentialed requests to necessary origins.

SameSite is a risk-reduction layer, not a complete substitute for CSRF protection. SSO flows or cross-site integrations may require SameSite=None; Secure and must enforce appropriate state/nonce, Origin, and CSRF controls.

### 5.3. Cookies Do Not Replace Authorization

A valid cookie proves the browser is transmitting a session credential. The server must still check that the session remains active, the account is not locked, current tenant membership holds, and permissions exist on each object. Never trust roles or tenants merely because a client sends them in unprotected cookies or another storage mechanism.

## 6. localStorage

localStorage stores string key/value pairs per origin and generally persists across page loads and browser restarts until deleted or evicted by the browser.

Appropriate use cases:

- Language and theme.
- Non-sensitive UI preferences.
- Reconstructible UI state.
- Cache version markers or migration flags holding no secrets.

Should not store:

- Passwords or primary credentials.
- Long-lived refresh tokens.
- High-privilege session IDs.
- API keys or secrets.
- Personal data that does not need long-term persistence.
- Roles, permissions, or tenant memberships used by the server as an authority.

Same-origin JavaScript can read localStorage. HttpOnly does not apply to localStorage. If XSS occurs, attackers can read data and exfiltrate it. Hence, do not use localStorage for credentials simply for convenience or because the application encrypts values before writing.

### 6.1. Validating and Processing Values

Data retrieved from localStorage must be treated as untrusted input. Users can edit values via developer tools or other scripts. Parse against a schema, validating types, versions, lengths, and value ranges before use.

Example:

~~~javascript
const raw = localStorage.getItem("ui-preferences");

let preferences = { theme: "system", language: "en" };

if (raw !== null) {
  try {
    const parsed = JSON.parse(raw);

    if (
      parsed !== null &&
      typeof parsed === "object" &&
      ["light", "dark", "system"].includes(parsed.theme) &&
      ["vi", "en"].includes(parsed.language)
    ) {
      preferences = parsed;
    }
  } catch {
    localStorage.removeItem("ui-preferences");
  }
}
~~~

This validates UI data. Never use similar logic to verify access permissions. The server must independently authenticate and authorize every sensitive operation.

## 7. sessionStorage

sessionStorage suits temporary per-tab state such as:

- Active search filters.
- Current step in a multi-step flow.
- Temporary transaction IDs granting no standalone access rights.
- UI state needing to survive reloads within the same tab.

Data remains readable and modifiable by same-origin JavaScript. Do not store tokens, passwords, or sensitive data assuming closing the tab guarantees erasure of all traces.

If an application opens multiple tabs, define state synchronization behavior. sessionStorage is not a cross-tab session sync mechanism. BroadcastChannel or storage events can broadcast non-sensitive state notifications, while the server remains the authority for sessions and permissions.

## 8. IndexedDB and Offline Data

IndexedDB is a browser-side database supporting object stores, indexes, transactions, and structured data. It suits offline-first applications, drafts, sync queues, or data exceeding localStorage capacity.

### 8.1. Security Risks

- Same-origin JavaScript can access the data.
- Data can persist post-logout if the application fails to clear it.
- Legacy schemas can retain sensitive fields after application version upgrades.
- Client-modified data can be synchronized back to the server.
- Multiple tabs or workers can update records concurrently.
- Storage is subject to quotas or eviction.
- An XSS flaw can read or modify records if executing in the same origin.

### 8.2. Designing Offline Data

- Store only fields necessary for offline features.
- Partition data by account/tenant and assign explicit ownership.
- Never treat offline records as sources of authentication or authorization.
- Check schema versions and validate records on read.
- Use transactions for related updates to avoid partial states.
- Handle conflicts when syncing with the server.
- Clear sensitive data upon logout or account switching.
- Enforce storage capacity and expiration limits.
- Never store long-lived secrets or refresh tokens in ordinary object stores.

### 8.3. Handling Account Switching

If a browser profile supports multiple accounts, every record needs an account/tenant namespace. When a user switches accounts, the application must ensure the UI does not display the prior account's data and never syncs stale records under the new identity.

Applications may delete sensitive per-account data on logout or retain encrypted offline data under explicit policies. Either way, the server must verify owner and permissions upon receiving synced data. Never trust an owner_id field inside a record just because the client application wrote it.

## 9. Cache API and HTTP Cache

Caching reduces load times and supports offline access. However, cached responses can contain per-account or per-tenant information. If cache keys, cache names, or deletion workflows are misdesigned, a previous user's data can surface to a subsequent user.

### 9.1. Cache API

The Cache API lets websites and service workers store Request/Response pairs. Applications manually manage adding, reading, updating, and deleting entries. Do not assume the Cache API automatically enforces all HTTP cache policies like the browser HTTP cache.

Principles:

- Prefer caching versioned public assets.
- Never place private responses in shared caches.
- If per-account data must be cached, partition explicitly and verify ownership.
- Clear caches appropriately upon logout, account switching, or permission revocation.
- Never store tokens or responses containing secrets.
- Limit cache size and entry counts.
- Verify cache keys, query strings, headers, and Vary per design.
- Maintain a versioning and stale-cache cleanup strategy.

### 9.2. HTTP Cache and Cache-Control

For sensitive responses, the server must choose an appropriate Cache-Control. no-store is commonly used when neither browsers nor intermediaries should store responses; private allows client-specific caching while preventing shared caches per HTTP semantics; public applies only when content is genuinely public and identity-independent.

Do not apply one blanket policy to every endpoint. CDNs, reverse proxies, and browsers can introduce multiple caching layers. Test end-to-end to confirm user A's response is never returned to user B.

### 9.3. Cache Invalidation

When data changes or is revoked, caches may keep serving stale versions. Determine:

- Which events trigger cache purging or deletion.
- Which caches are managed by browsers, service workers, CDNs, or the application.
- Maximum duration stale data is tolerated.
- Behavior when a purge fails.
- How versions update so clients stop using stale caches.

## 10. Service Workers and Offline Applications

Service workers are scripts running in a worker context that can intercept network requests, manage caches, and support offline mode. They can remain active per browser lifecycle even when the page is closed.

### 10.1. Risks to Evaluate

- Stale service workers continuing to serve outdated assets or API responses.
- Caches holding private data left uncleared after logout.
- Compromised scripts or updates pushed from insecure pipelines.
- Scopes broader than the application requiring service.
- Fetch logic serving cached responses to another user's or tenant's requests.
- Multiple worker versions active during rollout transitions.
- Workers processing messages or data from pages without validation.

### 10.2. Controls

- Register service workers exclusively from trusted HTTPS origins (except localhost in development environments).
- Restrict scope to necessary bounds.
- Protect service worker files and release workflows like critical application code.
- Version caches and delete old caches during the activate phase.
- Never cache sensitive responses using cache-first strategies.
- Validate requests and responses prior to serving from cache.
- Clear per-account data upon logout or account switching.
- Monitor worker updates and retire outdated workers.
- Never treat service worker scope as a security boundary between same-origin applications.

## 11. Storing Tokens in the Browser: Architectural Choices

Token storage choices must align with application model, client type, sensitivity, and defenses against XSS/CSRF.

### 11.1. localStorage and sessionStorage

Advantages include simple APIs, ease of use for SPAs, and tokens not being sent automatically with every request. Disadvantages are that same-origin JavaScript can read them, allowing XSS to exfiltrate tokens. Persistent tokens can also linger after the browser closes.

Do not use localStorage to store long-lived refresh tokens or broad-privilege bearer credentials merely for frontend convenience.

### 11.2. HttpOnly Cookies and Backend-for-Frontend

A common pattern keeps only an HttpOnly session cookie in the browser while a backend-for-frontend (BFF) holds access/refresh tokens server-side and calls APIs on the browser's behalf. This reduces exposure of OAuth tokens in JavaScript.

Cookies are still sent automatically by browsers, requiring Secure, HttpOnly, SameSite, and CSRF protection. The BFF must enforce server-side sessions and authorization, protect tokens server-side, and constrain which APIs the browser can invoke.

### 11.3. Tokens in Memory

SPAs can hold access tokens in memory rather than persistent storage. This reduces persistence across reloads and mitigates certain residual-data risks on devices. However, active XSS can read in-memory state or invoke tokens through the application. Never treat memory as an anti-XSS boundary.

### 11.4. OAuth/OIDC for Browser Applications

For public clients, use Authorization Code Flow with PKCE per platform guidance. Validate state, nonce, issuer, audience, and redirect URIs. Never embed client secrets in JavaScript because any user can extract them.

Where architecture permits, BFFs typically centralize management of refresh tokens and sensitive credentials. If an SPA holds tokens directly, restrict scopes, audiences, lifetimes, and harden the entire origin against XSS.

## 12. Browser-Side Data Encryption and Its Limits

Applications can use the Web Crypto API to encrypt data before storage. This helps in end-to-end encryption designs or protecting offline data under private-key models. However, client-side encryption does not automatically protect against malicious scripts running in the same origin.

If keys are stored in the same storage or obtainable by JavaScript at runtime, XSS can read decrypted data or ask the application to decrypt on the attacker's behalf. Non-exportable CryptoKeys can restrict raw key extraction in some models, yet same-origin scripts can still invoke encryption/decryption operations exposed by the application.

Questions to answer:

- Who generates and owns the key?
- Where is the key protected and when is it unlocked?
- Can the key be exported or used solely via API?
- Can XSS or extensions invoke decryption operations?
- What happens if users forget passwords or lose devices?
- Are keys backed up or synced?
- Are rotation, revocation, and recovery mechanisms in place?

Never invent cryptographic algorithms or protocols. Use the Web Crypto API and professionally reviewed cryptographic designs. Browser-side encryption at rest can reduce risks from direct file reads, yet does not replace XSS controls, device access controls, or server-side authorization.

## 13. XSS, Third-Party Scripts, and Supply Chain

XSS is among the most critical threats to browser storage because scripts running in the origin can read or modify most web storage data.

XSS sources include:

- User data inserted into HTML unencoded.
- Unsafe templates or DOM APIs.
- Compromised frontend dependencies.
- Third-party scripts running in the page.
- Over-privileged tag managers or analytics.
- Loose CSPs permitting unnecessary inline scripts.
- DOM-based XSS from URLs, messages, or storage.

Controls:

- Contextually encode output for HTML, attributes, URLs, JavaScript, and CSS.
- Prefer textContent or safe DOM APIs over innerHTML for untrusted data.
- Deploy Content Security Policy with constrained script sources.
- Consider Trusted Types to mitigate DOM XSS in supporting applications.
- Minimize third-party script counts and privileges.
- Pin/version dependencies, verify provenance, and update deliberately.
- Use Subresource Integrity for static external assets where appropriate.
- Avoid placing credentials in JavaScript storage when viable alternative architectures exist.
- Audit tag manager permissions and scripts permitted in production.

CSP and Trusted Types are risk-reduction layers. They do not prove the application lacks XSS and do not replace proper data handling.

## 14. Extensions, Browser Profiles, and Shared Devices

Browser extensions can request permissions to read page content, access websites, or alter requests. A malicious or compromised extension can affect displayed data and portions of browser data.

For enterprise applications:

- Manage extensions via policy on managed devices.
- Restrict installing unapproved extensions.
- Use separate profiles or browser contexts for sensitive tasks when needed.
- Never store credentials in bookmarks, clipboards, or unprotected notes.
- Enforce screen-lock and device encryption policies.
- Provide server-side logout and session management.
- Clear sensitive offline data and caches when users log out or devices are revoked.
- Instruct users against using public browser profiles for sensitive data.

Browsers can sync bookmarks, passwords, tabs, or other data across a user's account. Do not assume locally stored data stays on a single device. Define sync and backup policies appropriate for enterprise data.

## 15. Logout, Account Switching, and Data Lifecycle

Logout must terminate server-side sessions and purge client data per policy. Deleting cookies alone does not guarantee localStorage, IndexedDB, or the Cache API have been cleared.

A logout flow can include:

1. Sending a logout request to the server with CSRF protection if using cookies.
2. Server revoking sessions and related tokens per policy.
3. Clearing session cookies via Set-Cookie with matching scope.
4. Clearing access tokens from memory.
5. Clearing localStorage/sessionStorage holding session data if applicable.
6. Deleting account-related IndexedDB records unless preserved offline by policy.
7. Clearing private Cache API entries and per-user caches.
8. Notifying other tabs to update UI and purge local state.
9. Verifying protected APIs reject requests post-logout.

When switching accounts, execute the same cleanup before loading new account data. Never reuse user A's cache in user B's context. If the product supports multiple concurrent accounts, namespace data explicitly and verify ownership on the server.

### 15.1. Limits of Data Deletion

Applications can purge data via browser APIs, yet cannot fully control screenshots, clipboards, downloads, extensions, OS backups, or browser syncing. Consequently, minimizing stored data upfront and enforcing short lifetimes is usually more effective than relying entirely on end-of-session cleanup.

## 16. Storage Quotas, Persistence, and Stale Data

Browsers enforce storage quotas varying by browser, device, and free disk space. Browsers can evict data, especially when storage is not marked persistent or devices run low on space.

Points to handle:

- Never assume offline data persists indefinitely.
- Handle QuotaExceededError and transaction failures.
- Use navigator.storage.estimate() to monitor capacity where appropriate.
- Request persistent storage only when features have clear justification.
- Check navigator.storage.persisted() to determine persistence state.
- Never use persistent storage for long-lived secrets.
- Maintain recovery strategies when caches or IndexedDB are evicted.
- Purge expired records and legacy schemas during migrations.

Persistence lowers browser eviction risk under certain conditions; it does not protect confidentiality, integrity, or data access control.

## 17. BroadcastChannel, Storage Events, and Tab Synchronization

Multi-tab applications can use storage events or BroadcastChannel to broadcast logout, theme changes, or data state updates. This is a client-side coordination channel, not an authority.

Never transmit access tokens, refresh tokens, passwords, or secrets over broadcasts. An XSS-compromised tab can receive or emit messages within the same origin. Send only minimal signals such as "session state changed" or "clear local account data," and have each tab verify status via the server when needed.

Storage events behave differently depending on the API and originating tab. Never rely on events as proof that all tabs cleared data. Server-side session revocation remains the decisive control.

## 18. CSP, CORS, and the Same-Origin Policy

These three mechanisms address different problems:

| Mechanism | Role | Does not solve |
|---|---|---|
| Same-Origin Policy | Restricts scripts from reading resources of other origins | Same-origin XSS, user self-tampering |
| CORS | Permits or denies specific cross-origin responses to be read by JavaScript | Not authentication, does not replace CSRF |
| CSP | Restricts content and script sources allowed to load/run | Does not guarantee absence of XSS or safety of permitted scripts |
| SameSite cookies | Reduces cookie transmission in certain cross-site requests | Does not replace full CSRF protection |
| HttpOnly | Prevents ordinary JavaScript from reading cookies | Does not stop XSS from sending session requests |

Overly broad CORS paired with credentials can leak responses to unintended origins. Use exact origin allowlists, never reflect Origin arbitrarily, and validate Access-Control-Allow-Credentials appropriately.

## 19. Scoped Browser Storage Testing

Testing uses test accounts, browser profiles, and synthetic data. Never extract real users' tokens or data. The objective is verifying data types, access scopes, lifecycles, and behavior during security events.

### 19.1. Inventory and Classification

- Enumerate cookies by host, Domain, Path, SameSite, Secure, HttpOnly, and expiration.
- Inspect what data localStorage, sessionStorage, and IndexedDB store.
- Enumerate Cache API entries and service worker registrations.
- Identify sensitive data, tokens, personal information, and regenerable data.
- Cross-check storage against business purposes and retention lifetimes.

### 19.2. Access Control and Tampering Tests

- Modify role, tenant, or account values in test storage and verify the server grants no extra privileges.
- Test IndexedDB records with invalid schemas or wrong owners.
- Verify the application rejects invalid local data.
- Verify another origin cannot read the application origin's web storage.
- Verify host-only cookies are not sent to unneeded subdomains.
- Check which data same-origin scripts can read and whether sensitive data genuinely belongs there.

### 19.3. XSS and Script Supply Chain

- Verify user data never enters the DOM via unsafe sinks.
- Inspect CSP and permitted script sources.
- Audit dependencies, tag managers, and third-party scripts.
- Confirm session cookies carry HttpOnly.
- Check that tokens do not reside in localStorage or logs unless explicitly required by architecture.
- Confirm offline data cannot be exfiltrated via arbitrary same-origin scripts through APIs.

### 19.4. Cache and Service Workers

- Log in with account A, generate test cached data, log out, then log in with account B.
- Verify A's private data does not appear in B's view.
- Verify Cache API and IndexedDB are cleared per policy.
- Test service worker updates, cache versioning, and stale cache purging.
- Confirm private responses are not mistakenly served by CDNs/shared caches.
- Verify the app handles cache eviction or storage quota exceeded errors.

### 19.5. Logout and Revocation

- Verify session cookies are revoked server-side.
- Verify in-memory tokens are cleared.
- Verify localStorage/sessionStorage, IndexedDB, and Cache API comply with logout policy.
- Open multiple tabs and verify state updates.
- Replay API calls post-logout and verify server rejection.
- Verify sessions revoked from another device take effect per policy.

### 19.6. Stop Conditions

Stop testing if real data belonging to other users, production tokens, out-of-scope endpoints, or unapproved data-loss behaviors are encountered. Record browser/version, test account, storage API, timestamp, and result; omit token values or sensitive data from reports. Escalate per Rules of Engagement.

## 20. Example: Task Management App with Offline Mode

A task management application lets employees view task lists and edit drafts while offline. It uses session cookies for authentication, IndexedDB to store drafts, and the Cache API to store UI assets.

Reference design:

| Component | Data | Controls |
|---|---|---|
| Session cookie | Session ID | Secure, HttpOnly, SameSite; server-side revocation |
| localStorage | Theme and language | No tokens or roles stored |
| sessionStorage | Tab state and temporary filters | No secrets stored |
| IndexedDB | Unsynced drafts | Namespaced per account, schema-validated, cleared on logout per policy |
| Cache API | JS/CSS/fonts and public assets | Versioned caches, no caching of personal responses |
| Service worker | Offline and cache orchestration | Reviewed script, restricted scope, controlled update/purge |
| Server API | Tasks and access permissions | Validates session, tenant, and per-task permissions |

When employee A logs out and employee B logs in on the same browser profile, the app must revoke session A, clear A's local data per policy, reload state from the server, and never load A's drafts inside B's session. If business requirements demand preserving offline drafts, data must be protected and recoverable only upon verifying the exact account; never mix data across identities.

## 21. Browser Storage Control Profile Template

The YAML below illustrates how to document a web application. Values should be tailored to actual architecture and data classification.

~~~yaml
browser_storage:
  application:
    id: work-portal
    environment: production
    owner: web-platform-team
  origin:
    scheme: https
    host: app.example.com
    allowed_origins:
      - https://app.example.com
  cookies:
    session:
      name: __Host-session
      secure: true
      http_only: true
      same_site: Lax
      host_only: true
      server_side_session: true
    domain_wide_session_cookie: forbidden
  web_storage:
    local_storage:
      allowed_data:
        - ui_preferences
      credentials: forbidden
    session_storage:
      allowed_data:
        - temporary_ui_state
      credentials: forbidden
    indexed_db:
      allowed_data:
        - offline_drafts
      account_partitioning: required
      validate_on_read: true
      clear_on_logout: policy_defined
    cache_api:
      public_assets_only: true
      private_response_cache: forbidden
      versioned_cache: true
  service_worker:
    enabled: true
    scope: /
    script_change_review: required
    purge_old_cache: required
  security:
    csp: enforced
    csrf_protection: required
    server_side_authorization: required
    token_in_web_storage: forbidden
  lifecycle:
    clear_on_account_switch: required
    server_session_revocation: required
    retention: policy_defined
  audit:
    log_secret_values: false
    log_storage_content: false
    record_policy_changes: true
  review:
    last_verified: "2026-11-28"
    test_suite: browser-storage-security
~~~

Values such as retention, clear_on_logout, and scope must match offline requirements, sensitivity, and multi-tenant design. Examples do not substitute for verifying behavior on supported browsers.

## 22. Monitoring Metrics and Change Management

Because browser storage resides primarily on the client, servers cannot observe every read/write directly. Monitor via application telemetry, release policies, browser testing, and server-side events.

| Metric | What to observe |
|---|---|
| Storage inventory coverage | Percentage of apps documenting storage APIs and data categories |
| Sensitive data in web storage | Findings of tokens or sensitive data inside local/session storage |
| Cookie policy compliance | Percentage of session cookies carrying required attributes |
| Logout cleanup success | Percentage of tests confirming client data clears per policy |
| Private cache findings | Private responses stored in improper caches |
| Service worker update failures | Stale workers or workers failing to update |
| Offline data age | Age of local data and unsynced payloads |
| Storage quota errors | Frequency of quota and transaction failures |
| CSP violations | Violations of script or resource policies |
| Third-party script changes | Changes to dependencies, tag managers, and script sources |
| Cross-account data incidents | Incidents where a prior account's data appears in another account's session |

Monitor changes across domains, subdomains, CSP, cookie policies, service workers, frontend dependencies, and stored data types. Whenever an app adds offline mode or modifies token architecture, update the inventory and re-evaluate logout, caching, tenant partitioning, and revocation capabilities.

## 23. Common Pitfalls

**Storing refresh tokens in localStorage for ease of implementation.** Same-origin XSS can read tokens and exfiltrate them. Prefer BFFs or token designs with appropriate lifetimes, scopes, and protections.

**Assuming sessionStorage is safer than localStorage.** It merely has a different lifecycle and browsing context scope; same-origin JavaScript can still read it.

**Trusting roles or tenants in browser storage.** Users can alter values. The server must independently verify permissions per object and tenant.

**Assuming HttpOnly stops all XSS impacts.** Malicious scripts can still issue requests using automatically attached cookies. Prevent XSS and CSRF alike.

**Using SameSite as the sole CSRF defense.** Some cross-site flows require cookies to be sent, and SameSite has limitations. Combine tokens and appropriate Origin checks.

**Caching private responses in the Cache API.** Data can linger post-logout or appear to other accounts. Cache only public assets or implement strict partitioning and cleanup.

**Failing to clear IndexedDB on account switches.** Drafts or profiles from the previous user can surface to the next user. Design per-account namespacing and lifecycle cleanup.

**Treating client-side encryption as XSS protection.** Same-origin scripts can access plaintext or trigger decryption operations. Analyze key storage and access privileges.

**Using cookie Path to isolate applications.** Path is not a strong security boundary. Prefer host-only cookies and separate origins when needed.

**Neglecting service worker management.** Stale workers can keep serving outdated assets or responses. Version caches, review scripts, and purge deliberately.

**Assuming deleted web storage vanishes everywhere.** Browser sync, backups, extensions, downloads, and OS layers may hold copies. Minimize stored data upfront.

**Skipping storage tampering checks.** Local data can be altered. Parse, validate, and treat it as untrusted input; never use it as an authorization source.

## 24. Browser Storage Review Process

A review cycle can proceed in order:

1. List origins, subdomains, browser clients, service workers, and storage APIs in use.
2. Identify data types, classification levels, purposes, and retention lifetimes for each key, store, or cache.
3. Map data flows from server to browser storage and from storage back to APIs.
4. Verify origin boundaries, cookie Domain/Path/SameSite, and script access privileges.
5. Inspect whether tokens, session credentials, secrets, or personal data are stored unnecessarily.
6. Audit XSS, CSP, third-party scripts, dependencies, and extension policies.
7. Audit IndexedDB schemas, account partitioning, validation, transactions, and offline sync.
8. Audit Cache API, HTTP caching, service worker scopes, versions, and invalidation.
9. Verify logout, account switching, password resets, and session revocation clean data per policy.
10. Inspect quotas, persistence, browser syncing, shared devices, and recovery behavior.
11. Execute tests using browser profiles and test accounts within approved scope.
12. Record findings, evidence, Owner, priority, and remediation deadlines; update the attack surface inventory.

Every application should maintain a record listing origins, storage APIs, data types, purposes, retention, scripts with access, cache policies, service workers, logout cleanup, and test evidence. Whenever changing frontend architecture, adding offline support, or integrating new scripts, re-evaluate these security assumptions.

## Conclusion

Browser storage is part of the attack surface because client-side data can persist long-term, be accessed by same-origin JavaScript, be modified by users, and be transmitted or served back by browsers under various rules. Safe design begins with classifying data and storing only what is needed; using HttpOnly cookies for sessions paired with CSRF defenses; avoiding long-lived credentials in web storage; validating local data; partitioning IndexedDB by account; avoiding arbitrary caching of private responses; and managing service workers, third-party scripts, and logout lifecycles. When inventories cover origins, storage APIs, data, script privileges, and deletion workflows, organizations reduce risks of token exposure, cross-account data leaks, and reuse of stale state after permissions change.
