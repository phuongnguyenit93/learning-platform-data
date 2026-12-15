# Session Cookie

A session cookie is a mechanism by which a browser stores a session reference identifier and sends it back in subsequent requests. After a user logs in successfully, the application typically creates a session on the server side and sends the session identifier in a cookie. When the browser calls an API or opens a protected page, the cookie is sent automatically according to domain, path, security rules, and the SameSite policy. The server uses the session identifier to look up the user's authentication state, identity, and current permissions.

The session cookie is a critical part of the identity attack surface because it acts as a credential that carries access rights. Anyone who obtains a valid session ID can use that session within the scope of its permissions and lifetime. Therefore, protecting passwords at login time is not enough; the application must also protect cookies during creation, transmission, storage, usage, rotation, and revocation.

This lesson explains how to design secure session cookies for web applications. Topics include the session lifecycle, cookie attributes, server-side session storage, protection against session fixation and CSRF, lifetimes, logout, session revocation, multi-server operations, monitoring, and testing within an approved scope.

## Learning Objectives

After this lesson, you will be able to:

- Explain session cookies, session IDs, and the relationship between cookies and server-side session state.
- Distinguish session cookies from preference cookies and access tokens.
- Configure appropriate Secure, HttpOnly, SameSite, Domain, Path, and expiration attributes.
- Protect sessions against session fixation, session hijacking, and CSRF.
- Rotate session IDs after login, privilege escalation, and sensitive events.
- Design idle timeout, absolute timeout, logout, and session revocation.
- Manage session stores, session locking, and operations across distributed systems.
- Log and test the cookie lifecycle without exposing credentials.

## 1. What is a Session Cookie?

A cookie is a name-value pair sent by the server in an HTTP response using the `Set-Cookie` header. The browser stores the cookie according to its accompanying attributes and automatically sends it back in matching requests using the `Cookie` header.

For a session cookie, the value is typically a random identifier that does not directly contain passwords, roles, or personal data. The server uses this identifier to look up a session record in memory, a database, or a distributed session store. A session record may contain a principal ID, creation time, last active time, MFA status, tenant, permissions, or a reference to session data.

Example basic flow:

1. The user logs in and completes the authentication steps.
2. The server creates a new session record with a random identifier.
3. The server sends the identifier in `Set-Cookie` with protective attributes.
4. The browser stores the cookie and sends it automatically in matching requests.
5. The server reads the cookie, looks up the session record, and verifies that the session is still valid.
6. Upon logout, expiration, or a revocation event, the server invalidates the session record and clears the cookie on the browser side.

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant A as Application
    participant S as Session Store
    U->>B: Log in
    B->>A: Send credentials over HTTPS
    A->>A: Verify identity and MFA
    A->>S: Create new session
    S-->>A: Random Session ID
    A-->>B: Set-Cookie with protective attributes
    B->>A: Subsequent request with Cookie
    A->>S: Look up and verify session
    S-->>A: Valid session state
    A-->>B: Return authorized resource
    U->>B: Log out
    B->>A: POST logout with cookie and CSRF token
    A->>S: Revoke session
    A-->>B: Clear cookie
~~~

The cookie does not by itself prove that the user is still permitted access. The server must check that the session still exists, has not expired, has not been revoked, and matches the account state and current policies.

## 2. Distinguishing Session Cookies from Other Cookie Types

Not every cookie carries authentication authority. The inventory needs to classify them to apply the right policies.

| Cookie Type | Purpose | Typical Data Contained | Key Controls |
|---|---|---|---|
| Session cookie | Maintain login session | Session ID or session reference | Secure, HttpOnly, SameSite, rotation, timeout, revocation |
| Persistent preference cookie | Store language or UI preferences | Non-sensitive preference values | Expiration, domain/path scope, privacy |
| Remember-me cookie | Maintain login capability longer | Separate token exchangeable for a new session | Token rotation, hash storage, reuse detection, revocation |
| CSRF cookie | Support anti-forgery request mechanisms | CSRF token | Bound to session and verified on server |
| Analytics cookie | Measure usage | Identifier or telemetry data | Consent, data minimization, and retention limit |
| Access token cookie | Hold access token per architecture | Token with scope and audience | Permission limits, expiration, CSRF and XSS protection |

A session cookie typically has no `Expires` or `Max-Age` and is therefore treated as a browser session cookie. However, closing the browser window does not guarantee that the cookie is always deleted immediately: some browsers can restore sessions after a restart. Therefore, security lifetimes must be enforced on the server rather than relying on the assumption that "closing the browser logs the user out."

Persistent cookies are not automatically less secure than session cookies; risk depends on content, privileges, and how the server uses them. A remember-me token may carry value equivalent to a credential and thus requires stricter controls than ordinary preference cookies.

## 3. Threat Model for Session Cookies

A session cookie is a bearer credential: any party possessing a valid value and able to send it in the appropriate context can attempt to use the session. Major risks include:

| Threat | How It Occurs | Impact |
|---|---|---|
| Session hijacking | An attacker obtains a valid cookie | Access using the victim's session |
| Session fixation | The victim is forced to use a session ID already known to the attacker | The attacker reuses the ID after the victim logs in |
| Cross-site request forgery | The browser automatically sends cookies to the target site from another site | Unintended actions performed using a valid session |
| Cookie theft via XSS | Malicious scripts read cookies if unprotected or exploit browser context | Session takeover |
| Cookie injection | A cookie with the same name or broad scope is set from a subdomain or another response | Cookie confusion and potential authentication errors |
| Weak session ID | Predictable ID or low entropy | Session guessing and takeover |
| Stale session | Session remains valid after logout, password reset, or privilege revocation | Continued unauthorized access |
| Overlong session | Session persists too long or lacks idle timeout | Increases the window of usability if the cookie is exposed |
| Insecure transport | Cookie is sent over an unencrypted connection | Eavesdropping or theft in transit |
| Shared-device exposure | Session remains open on a shared computer | Subsequent user accesses the previous session |
| Session store compromise | Attacker reads or modifies the session store | Forgery or takeover of multiple sessions |

An assessment needs to determine where the cookie is sent from, where the server stores state, what permissions the session holds, how long it lasts, and what events can revoke it. A cookie containing only a random string is still highly sensitive because that string can represent access authority.

## 4. Generating Secure Session IDs

A session ID should be a random, unpredictable value carrying no business meaning. Do not include username, email, timestamp, sequence number, tenant ID, or permission details in the session ID.

Principles:

- Use a cryptographically secure pseudorandom number generator (CSPRNG) provided by a trusted platform.
- Ensure sufficient entropy; for new systems, at least 128 bits of true entropy is commonly chosen.
- Encode the value using a cookie-safe representation, such as Base64url or an appropriate random character string.
- Do not reuse expired or revoked session IDs.
- Do not use the session ID as a public reference for business data.
- Do not write the full session ID into logs, URLs, analytics, or error messages.
- Do not allow clients to choose their own session ID that the server treats as authenticated.

A session ID does not need encryption to hide its content if it is merely a random value carrying no data. What must be protected is confidentiality, unpredictability, and revocability. If a session cookie contains structured data instead of a reference identifier, evaluate signing, encryption, key rotation, and replay risks separately.

## 5. Cookie Protection Attributes

The server configures cookie attributes in `Set-Cookie`. Each attribute controls one aspect and must be chosen according to the application architecture.

### 5.1. Secure

`Secure` instructs the browser to send the cookie only over a secure HTTPS connection. Authentication cookies should always have `Secure` in production environments.

HTTPS must be used from the browser to a trusted TLS termination point. If TLS terminates at a load balancer or reverse proxy, protect the connection from the proxy to the application and configure the proxy so the application recognizes the original scheme correctly. Do not rely on client-sent headers to decide whether to omit `Secure`.

### 5.2. HttpOnly

`HttpOnly` prevents ordinary JavaScript from reading the cookie via the `document.cookie` API. This attribute reduces the ability of malicious scripts to directly extract the session ID in certain XSS scenarios.

`HttpOnly` does not prevent XSS from making requests using the user's session, because the browser still sends the cookie automatically to the target website. Therefore, XSS defenses are still required via output encoding, appropriate CSP, dependency controls, and other application protections.

### 5.3. SameSite

`SameSite` controls when the browser sends a cookie in cross-site request contexts.

| Value | General Behavior | Common Use Cases |
|---|---|---|
| Strict | Restricts sending cookies in most navigations originating from another site | Applications that can function without cross-site flows |
| Lax | Allows cookies in certain safe top-level navigations, while restricting many other cross-site requests | Suitable default for many standard web applications |
| None | Allows sending in cross-site contexts | Certain SSO flows, iframes, or cross-site integrations; must be paired with Secure |

`SameSite` is a layer of CSRF mitigation, not a complete replacement for CSRF tokens or Origin checks when the application has cross-site flows. Actual browser behavior, HTTP methods, redirects, and SSO callbacks should be tested.

### 5.4. Domain

If the `Domain` attribute is omitted, the cookie is typically host-only and is sent only to the host that created it. This is usually the safer choice for sessions.

Setting a broad `Domain` such as `example.com` can cause the cookie to be sent to many subdomains. If a less-trusted subdomain is compromised, it can increase the risk of cookie leakage or injection. Only set `Domain` when there is a clear architectural requirement and every covered subdomain has been evaluated.

### 5.5. Path

`Path` restricts which request paths the browser sends the cookie to. `Path=/` can be set for application-wide sessions or a narrower scope if the architecture separates components.

`Path` is not a strong security boundary between applications on the same host. Applications should not rely on `Path` to isolate untrusted components on the same domain. Prefer separate hosts and host-only cookies when clear boundaries are needed.

### 5.6. Expires and Max-Age

`Expires` specifies the cookie expiration date and time; `Max-Age` specifies the duration from receipt. If both are set, browsers typically prioritize `Max-Age`.

For session cookies, both can be omitted so the browser treats them as session cookies. However, the server must still enforce idle timeout and absolute timeout. For cookies with an explicit lifetime, do not set a lifetime longer than the period the server accepts the credential.

### 5.7. __Host- and __Secure- Prefixes

Browsers supporting cookie prefixes can enforce additional rules:

- A cookie starting with `__Host-` must have `Secure`, `Path=/`, and no `Domain`.
- A cookie starting with `__Secure-` must have `Secure`.

For host-only session cookies over HTTPS, the `__Host-` prefix helps reduce certain cookie injection risks from subdomains. Verify client support and do not use the prefix if the mandatory attributes are not met.

## 6. Example Set-Cookie Configuration

A host-only session cookie can be set as follows:

~~~http
Set-Cookie: __Host-session=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The value in the example is only a placeholder. The server must generate an actual random session identifier and not include personal data or permissions in the cookie value.

If the application requires clearly defined cross-site flows, the cookie may use `SameSite=None; Secure`, but appropriate CSRF controls must be added and the need to send cookies cross-site must be evaluated.

Do not set session cookies via client-side JavaScript if they can be sent from the server via `Set-Cookie` with `HttpOnly`. When using a JavaScript-accessible cookie for CSRF purposes, never use the same value as the session credential.

## 7. Server-Side Session Storage

A common model is that the cookie contains only the session ID while session state is stored on the server side. This approach lets the server revoke sessions and update permissions without waiting for a token to expire on its own.

A session record may contain these fields:

| Field | Purpose |
|---|---|
| Session ID hash | Session identifier in hashed or protected form |
| Principal ID | Authenticated user or service |
| Tenant ID | Organizational scope for multi-tenant applications |
| Created at | Session creation timestamp |
| Last seen at | Timestamp of most recent activity |
| Absolute expiry | Absolute expiration timestamp |
| Authentication time | Timestamp of most recent authentication |
| MFA state | Completed factors and verification time |
| Authentication strength | Assurance strength of the authentication |
| Session version | Version or revocation marker |
| Revoked at | Revocation timestamp, if any |
| Device/context reference | Necessary context reference without storing excess data |

Storing a hash of the session ID instead of the raw value can reduce impact if the session store is read unauthorizedly. Upon receiving the cookie, the server hashes the value and looks up the corresponding record. This approach must be implemented consistently and without incompatible ID format changes.

The session store must be protected with least privilege, encryption in transit and at rest per policy, administrative access controls, proper backups, and auditing. Never write raw session IDs into database logs or monitoring systems.

## 8. Managing Sessions Across Multiple Servers

Applications running multiple instances need a mechanism for every instance to verify the same session state.

Common models:

- A shared session store such as Redis or a database.
- Session affinity at the load balancer combined with an appropriate synchronization mechanism.
- A distributed store with TTL and a revocation mechanism.
- A stateless token architecture with a dedicated revocation strategy.

A shared session store enables centralized session revocation and fast state updates. Evaluate availability, latency, replication, TTL, eviction, and administrative permissions. If the store fails, the application must behave fail-closed for resources requiring authentication; unverified sessions must never be treated as valid automatically.

Session affinity can reduce store queries but should not be the sole mechanism guaranteeing security. When an instance is replaced or a user switches nodes, the session must still be handled properly.

If using a cache with TTL, ensure the record's TTL does not exceed the absolute expiry. Do not rely solely on cache TTL because logout, password reset, or security incidents may require immediate revocation.

## 9. Preventing Session Fixation

Session fixation occurs when an attacker causes a victim to use a session ID already known to the attacker. After the victim logs in, if the server keeps that same ID and upgrades its state to authenticated, the attacker can reuse it.

The core mitigation is rotating the session ID:

- Generate a new session ID after successful login.
- Destroy or invalidate the pre-authentication session ID.
- Rotate upon privilege escalation or MFA completion if the session assurance level changes.
- Rotate after sensitive events per policy.
- Do not accept a client-supplied session ID as an authenticated session ID.
- Verify that the application does not reuse an old session after redirects or SSO callbacks.

Simply re-setting the cookie with the same value is not rotation. Rotation must generate a new identifier and update server-side state, while invalidating the old session by design.

## 10. Preventing CSRF with Session Cookies

Browsers send cookies automatically based on domain, path, and SameSite rules. This is convenient for applications but also enables Cross-Site Request Forgery (CSRF): another website can cause the browser to send a request to a logged-in application.

Common controls:

- Use a random CSRF token bound to the session or a properly designed double-submit mechanism.
- Verify the token on the server for state-changing requests.
- Check `Origin` or `Referer` per policy when appropriate.
- Choose an appropriate `SameSite` value, typically `Lax` or `Strict` if application flows allow.
- Do not use `GET` for operations that modify data or state.
- Restrict credentialed CORS requests to defined origins.
- Do not treat CORS as a substitute for CSRF tokens.

The CSRF token should not be identical to the session ID. If the token is placed in a cookie that JavaScript needs to read, that cookie must not contain the session credential. The server must verify the token according to the chosen mechanism; checking only for the presence of an arbitrary string is insufficient.

For SSO flows or cross-site integrations, `SameSite=None` may be necessary. In such cases, validate `state`/`nonce` in OAuth/OIDC, verify `Origin` appropriately, and ensure endpoints do not accept unexpected state-changing requests.

## 11. Cookie Scope and Application Isolation

Cookies are sent based on host, domain, path, scheme, and the `SameSite` attribute. Domain design should reflect trust boundaries.

For example, if the main application runs at `app.example.com` and a content system managed by another team runs at `uploads.example.com`, using `Domain=example.com` can cause the session cookie to be sent to both hosts. If `uploads` carries different risks or controls, that scope is too broad.

Principles:

- Prefer host-only cookies by omitting `Domain`.
- Use the `__Host-` prefix if requirements are met.
- Separate hosts for applications with different trust levels.
- Do not allow untrusted subdomains to set cookies with colliding names and broad scope.
- Set an appropriate `Path`, but do not treat `Path` as an isolation boundary.
- Check for duplicate cookie names and sending order when multiple cookies share the same name.

When multiple applications share a host, consider separate cookie names, separate session stores, and separate host architectures. Never allow one application to accidentally read or overwrite another application's session.

## 12. Session Lifetimes: Idle Timeout and Absolute Timeout

Sessions need lifetimes to reduce the window during which an exposed cookie can be used.

**Idle timeout** limits the period of inactivity. If the user does not send valid activity within the specified interval, the server revokes the session or requires re-authentication.

**Absolute timeout** limits the total lifetime of a session from creation, even while the user remains active. This prevents sessions from living indefinitely due to background requests or automated actions.

Determine:

- Idle timeout based on risk level and application type.
- Absolute lifetime based on business requirements and policy.
- Re-authentication intervals for sensitive operations.
- Behavior when a user is uploading data or working on unsaved changes.
- Session renewal rules and when `last seen` is updated.
- How sessions on shared devices are handled.

Do not update `last seen` unconditionally on every request if it can be abused to keep a session alive forever. Valid activities, update frequency limits, and a fixed absolute timeout can be used.

Banking applications, infrastructure administration, or systems processing sensitive data may require shorter lifetimes than applications reading public content. Do not copy a single timeout value for every account type.

## 13. Logout and Session Revocation

Logout must invalidate the session on the server side. Deleting the cookie in the browser is necessary but insufficient if the session record remains valid.

A secure logout flow should:

1. Accept the logout request using a state-changing method, typically `POST`.
2. Verify the CSRF token or anti-forgery mechanism.
3. Identify the current session from the cookie.
4. Mark the session as revoked or delete the session record.
5. Clear the cookie using `Set-Cookie` with the same name, `Domain`, and `Path`, setting `Max-Age=0` or `Expires` in the past.
6. Log an audit event without including the raw session ID.
7. Return a response that does not disclose session data.

Events that may require session revocation:

- User logout.
- Administrator session revocation.
- Password change or reset.
- MFA removal or change per policy.
- Account disablement or suspected compromise.
- Revocation of permissions or tenant membership.
- Detection of anomalous sessions or exposed credentials.
- Termination of employment or access rights.

If a user has multiple devices, distinguish logging out of the current session from logging out of all sessions. The device management UI should display enough information for the user to recognize sessions without exposing the session ID.

## 14. Cookies, Tokens, and Permissions After Changes

When user permissions change, a session may hold stale information. If the application stores roles or memberships directly in the session without updating them, the user may retain revoked privileges.

Mitigations:

- Look up current permissions from an authoritative source when accessing sensitive resources.
- Use a session version or security stamp to detect stale sessions.
- Revoke related sessions upon role, tenant, or account status changes.
- Limit permission cache lifetimes and provide an invalidation mechanism.
- Require re-authentication for high-risk operations.
- Do not treat a valid cookie as proof that every permission in the session remains valid.

If an application uses stateless access tokens, permission changes may not take effect until the token expires or a revocation mechanism exists. Distinguish the session cookie lifecycle from access token and refresh token lifecycles.

## 15. Remember-Me and Extended Sessions

Remember-me allows users to stay logged in after a session cookie expires or the browser closes. This is a separate credential mechanism and should not simply extend the session cookie indefinitely.

If implemented:

- Use a high-entropy random token bound to a device or token record.
- Store only the hash of the token in the database where appropriate.
- Rotate the token after each successful use.
- Detect reuse of old tokens and revoke the related token family.
- Enforce an absolute lifetime limit and support revocation.
- Require re-authentication for sensitive operations.
- Notify on new devices or anomalous token usage.

Do not use passwords, emails, or user IDs as remember-me tokens. Do not issue a remember-me cookie with authority equivalent to an administrative session without additional verification steps.

## 16. Sessions on Shared Devices and Mobile Devices

On shared computers, users may forget to log out or the browser may restore old sessions. Applications should provide clear logout, appropriate timeouts, and avoid keeping sensitive sessions open for too long.

For mobile applications, cookie jars may be shared or managed differently depending on the platform and webview. Verify:

- Whether cookies are shared between webviews and the browser.
- That tokens/sessions are stored in OS secure storage when needed.
- Whether logout clears cookies and related credentials everywhere.
- Whether a lost device can have its sessions revoked from the server side.
- That deep links and redirects do not leak sessions or authorization codes.

Do not store session cookies in application logs, clipboards, configuration files, or unprotected storage. For native applications, use platform-supported libraries and storage mechanisms.

## 17. Caching, Proxies, and Cookie Leakage

Cookies and authentication responses can pass through reverse proxies, CDNs, gateways, and logging systems. Identify which components are permitted to see `Cookie` and `Set-Cookie` headers.

Measures:

- Do not cache personalized responses or responses containing authentication data in shared caches.
- Use appropriate `Cache-Control`, typically `private` or `no-store` for sensitive pages.
- Do not log raw `Cookie` or `Set-Cookie` headers in access logs.
- Mask cookie values in APM, tracing, error reporting, and support tools.
- Restrict log access and set retention limits.
- Do not forward cookies to third-party services without necessity and approval.
- Verify proxies do not strip `Secure`, `HttpOnly`, or `SameSite` when forwarding responses.

When TLS terminates at a proxy, protect internal traffic to the application and restrict which proxies are permitted to set headers indicating scheme or client IP. Misconfiguration can cause the application to issue non-`Secure` cookies or trust forged origin details.

## 18. Testing Session Cookies Within Approved Scope

Testing uses test accounts, browsers, and environments that have been approved. Do not collect real users' cookies, do not attempt session takeover outside scope, and do not include session IDs in reports.

### 18.1. Checking Cookie Attributes

- Verify session cookies have `Secure` in HTTPS environments.
- Verify `HttpOnly` is set when JavaScript does not need to read the cookie.
- Verify `SameSite` matches login and SSO flows.
- Verify `Domain` is no broader than necessary; prefer host-only.
- Verify `Path` and expiration are configured consistently.
- If using `__Host-`, verify `Secure`, `Path=/`, and no `Domain`.
- Check for duplicate cookie names or scopes that could cause confusion.

### 18.2. Checking Lifecycle and Rotation

- Verify the session ID changes after login.
- Verify the old session can no longer be used after rotation.
- Verify privilege escalation or MFA completion produces an appropriate session state.
- Verify idle timeout and absolute timeout on the server.
- Verify logout invalidates the session immediately per policy.
- Verify password reset or account disablement revokes the necessary sessions.

### 18.3. Checking CSRF and Browser Behavior

- Verify state-changing requests missing a CSRF token are rejected.
- Verify incorrect tokens or tokens from another session are rejected.
- Verify `Origin`/`Referer` are handled per policy.
- Check `SameSite` in internal navigation, cross-site navigation, and SSO callbacks.
- Verify `GET` does not perform data-modifying operations.

### 18.4. Checking Storage and Logs

- Verify session IDs do not appear in URLs or logs.
- Verify `Cookie` and `Set-Cookie` are masked in proxies, APM, and error reporting.
- Verify the session store has restricted access permissions.
- Verify failover or instance switching does not misauthenticate sessions.
- Verify revoked sessions are not recreated from stale caches.

Stop testing if real user cookies or sessions are encountered, data outside the test set appears, service errors spike abnormally, or requests exceed scope. Record the situation and report to the point of contact per Rules of Engagement.

## 19. Example Session Cookie Design for a Multi-Tenant Application

A document management portal serves multiple enterprises. Users log in via password or SSO, then use a session cookie to access documents belonging to their tenant.

Reference design:

| Component | Control |
|---|---|
| Cookie name | `__Host-session` |
| Cookie scope | Host-only, `Path=/` |
| Transport | HTTPS, `Secure` |
| Script access | `HttpOnly` |
| SameSite | `Lax` if business flows allow |
| Session ID | Random, high entropy, contains no user info |
| Session store | Shared server-side store, TTL, and revocation |
| Tenant | Retrieved from verified session with object-level authorization |
| Idle timeout | Per application risk policy |
| Absolute timeout | Total session age limit |
| Rotation | After login, MFA completion, and privilege escalation |
| CSRF | Session-bound token verified on state-changing requests |
| Logout | Server-side revocation and cookie deletion |
| Audit | Principal reference, session fingerprint, timestamp, and outcome |

When a user in tenant A accesses a document, the backend must verify permissions on the document and tenant from server-side data. A valid cookie only confirms a session is established; it does not grant access to every tenant or every object.

## 20. Sample Session Cookie Configuration Profile

The following YAML illustrates how to document the attributes to control. Field names and values must be adjusted for the framework, browser support, and actual policies.

~~~yaml
session_cookie:
  id: web-session-v1
  cookie:
    name: __Host-session
    host_only: true
    path: /
    secure: true
    http_only: true
    same_site: Lax
    persistent: false
  session:
    id_source: cryptographically_secure_random
    minimum_entropy_bits: 128
    server_side_store: true
    store_session_id_as_hash: true
    idle_timeout_minutes: policy_defined
    absolute_timeout_hours: policy_defined
    rotate_after:
      - authentication
      - mfa_completion
      - privilege_change
    revoke_on:
      - logout
      - password_reset
      - account_disable
      - security_incident
      - tenant_membership_change
  csrf:
    protection_required: true
    token_bound_to_session: true
    validate_state_changing_requests: true
  logging:
    log_session_id: false
    log_cookie_header: false
    log_session_fingerprint: true
  ownership:
    asset_owner: web_application_team
    identity_owner: identity_platform_team
    review_date: "2026-11-28"
~~~

Timeout values and rotation policies in the example are placeholders. They must be determined by data classification, privilege level, business requirements, and revocation capabilities. Do not copy a sample configuration as a universal default for all applications.

## 21. Session Monitoring Metrics

Metrics help evaluate session management quality and detect abuse:

| Metric | Meaning |
|---|---|
| Active session count | Number of active sessions by application and tenant |
| Session age distribution | Distribution of session ages and count exceeding thresholds |
| Idle expiration rate | Proportion of sessions expiring due to inactivity |
| Absolute expiration rate | Proportion of sessions reaching the absolute age limit |
| Session rotation success | Proportion of events requiring rotation handled successfully |
| Revocation latency | Time from revocation request until the session is no longer valid |
| Concurrent session anomalies | Number of concurrent sessions showing anomalous patterns |
| CSRF rejection rate | Proportion of requests rejected by CSRF checks |
| Cookie configuration compliance | Proportion of endpoints issuing cookies with correct attributes |
| Session store availability | Availability and error rate of the session store |

Baselines should be built by user type and function. Multiple concurrent sessions may be legitimate when users use multiple devices; combine timing, device, source address, and post-login actions before alerting.

## 22. Common Mistakes

**Only deleting the cookie in the browser on logout.** The server-side session record may remain valid. Revoke the session on the server before deleting the cookie.

**Not rotating the session ID after login.** Pre-authentication sessions can be fixed. Generate a new ID and invalidate the old ID.

**Using cookies without `Secure`.** Cookies may be sent over insecure connections. Enforce HTTPS and `Secure` in production.

**Allowing JavaScript to read session cookies unnecessarily.** This increases impact during XSS. Use `HttpOnly` for session credentials.

**Treating `SameSite` as the only CSRF defense.** Cross-site flows or differing browser behaviors can render the policy insufficient. Use CSRF tokens and appropriate `Origin` checks.

**Setting `Domain` too broadly.** Cookies are sent to more subdomains than necessary. Prefer host-only cookies and evaluate subdomain boundaries.

**Using `Path` as a security boundary.** `Path` only controls cookie transmission scope and does not strongly isolate applications. Separate hosts when needed.

**Lacking an absolute timeout.** Background activity can keep sessions alive forever. Combine idle timeout and absolute timeout.

**Relying solely on browser cookie expiration.** The server might still accept old session records. Check lifetimes and state on the server.

**Storing session IDs in logs.** Logs become repositories of bearer credentials. Mask cookies and log only fingerprints or reference IDs.

**Not revoking sessions when permissions change.** Sessions may retain stale roles or tenants. Use versioning, look up current permissions, and revoke related sessions.

**Using remember-me as an indefinitely extended session.** Long-lived tokens can be abused. Separate tokens, rotate them, limit lifetimes, and support revocation.

## 23. Session Cookie Review Process

A review cycle can follow this sequence:

1. List all hosts and endpoints that issue or receive session cookies.
2. Identify application, environment, Asset Owner, Identity Owner, and domain scope.
3. Check cookie name, host-only status, `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, and expiration.
4. Verify the session ID has sufficient entropy and contains no identifying data.
5. Inspect the session store, access permissions, TTL, backups, replication, and logs.
6. Verify rotation after login, MFA, privilege escalation, and sensitive events.
7. Check idle timeout, absolute timeout, logout, and session revocation.
8. Review CSRF tokens, `Origin`/`Referer`, `SameSite`, and cross-site flows.
9. Check sessions across subdomains, proxies, CDNs, browsers, and mobile clients.
10. Test with test accounts within the approved scope.
11. Record findings, evidence, Owner, priority level, and remediation deadline.
12. Retest after fixes and update the attack surface inventory.

Each application must maintain records of its cookies, session store, timeouts, rotation, CSRF, logout, revocation mechanisms, and dependencies. Whenever there are changes to domains, proxies, the Identity Provider, or session storage, re-evaluate the impact on cookie scope and trust boundaries.

## Conclusion

A session cookie represents the access rights of an authenticated session and therefore must be protected as a credential. Secure design starts with a random, data-free session ID, host-only cookies with appropriate `Secure`, `HttpOnly`, and `SameSite` flags, server-controlled session state, rotation after login and privilege escalation, CSRF protection, idle and absolute timeouts, and true revocation upon logout or security events. When inventory and testing cover cookies, session stores, proxies, browsers, and cross-site flows alike, organizations can reduce session hijacking risks and maintain proper access control throughout the authentication lifecycle.
