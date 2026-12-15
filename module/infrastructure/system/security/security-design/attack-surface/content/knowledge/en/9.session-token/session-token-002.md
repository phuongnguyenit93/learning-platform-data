# Session Identifier

## Learning Objectives

After this lesson, you will be able to explain what a session identifier is and its role in maintaining login state, distinguish a session identifier from an access token and other token types, design unpredictable session identifiers that carry no sensitive information, and manage the session lifecycle from creation, usage, and renewal to expiration and revocation. You will also learn how to protect cookies, reduce risks of session fixation, theft, and replay, monitor sessions across multiple servers, and test within an approved scope.

## 1. What is a Session Identifier?

A **session identifier** is a value that a client sends back in requests so the server recognizes that those requests belong to the same interactive session. In web applications, the session identifier is typically stored in a cookie and sent automatically on requests matching the domain, path, and cookie policy.

HTTP does not inherently maintain login state between requests. After a user authenticates successfully, the application needs a mechanism to associate subsequent requests with the authenticated state. A common approach is for the server to create a session record, issue a random identifier to the client, and use that identifier to look up the session on subsequent requests.

For example, a browser might receive a cookie:

```http
Set-Cookie: __Host-session=<opaque-random-value>; Path=/; Secure; HttpOnly; SameSite=Lax
```

In this example, the cookie value is the session identifier. The server uses it to look up the corresponding session state. The cookie should not contain passwords, personal data, client-modifiable roles, or unnecessary secret data.

A session identifier is a bearer credential: anyone holding a valid value may be able to use the corresponding session. Therefore, the identifier must be sufficiently unpredictable, transmitted over a protected channel, stored and logged properly, bounded in lifetime, and revocable.

## 2. How Does a Session Identifier Differ from an Access Token?

The terms session, session ID, access token, and refresh token are sometimes used interchangeably in everyday conversation, yet they serve distinct roles.

| Component | Role | Common Management Practice |
|---|---|---|
| Session identifier | Reference to a server-managed session | Opaque, random value; server looks up session store |
| Session record | Server-side stored session state | Contains user ID, lifetime, status, and required permissions/context |
| Access token | Credential authorizing API access within a specific scope and lifetime | Can be an opaque token or self-contained token like JWT; verified per API design |
| Refresh token | Credential used to obtain a new access token | Stored securely, rotated, and checked for reuse per policy |
| CSRF token | Value supporting verification that requests originate from the legitimate app in certain designs | Never used in place of a session ID or access token |
| Password reset token | Token for a specific action, typically single-use and short-lived | Bound to account and reset purpose; revoked after use |

An application may use a session cookie to authenticate the user to a web backend while the backend calls another API using a service access token. Another application may use access tokens directly for APIs. It is essential to identify exactly which credential is sent in each flow and which system is responsible for verification.

A JWT is not inherently a session identifier. JWTs typically carry signed claims for the recipient to verify without looking up state on every request, whereas an opaque session identifier is usually a lookup key referencing server-side state. If JWTs are used for login sessions, lifetimes, revocation, rotation, and logout handling must still be designed; a valid signature does not automatically invalidate a token immediately when a user logs out.

## 3. Lifecycle of a Session

A session lifecycle needs clear states and transition conditions. A common web flow includes:

```mermaid
flowchart TD
    A[Unauthenticated client] --> B[Log in and verify]
    B --> C[Create new session]
    C --> D[Issue session identifier]
    D --> E[Subsequent request sends cookie]
    E --> F[Server looks up and checks session]
    F --> G{Session valid?}
    G -->|Yes| H[Execute with current permissions]
    G -->|No| I[Reject or require login]
    H --> J{Lifecycle event?}
    J -->|Activity| E
    J -->|Expire / logout / revoke| K[Invalidate session record]
    K --> L[Delete client-side cookie]
```

Steps to define:

1. **Session creation:** After successful authentication, the server generates a new session identifier using a cryptographic random source.
2. **Issuance:** Send the identifier via a cookie or client-designed mechanism.
3. **Request verification:** Look up the session, check its status, expiration, and required context.
4. **Update:** Update last active timestamp, permissions, or session data per policy.
5. **Rotation:** Replace the identifier after events that alter trust level or permissions.
6. **Expiration/revocation:** Invalidate the session record and prevent reuse.
7. **Client-side deletion:** Instruct the browser to delete the cookie with matching scope attributes.

Deleting the cookie in the browser is not enough to end a session if the server still accepts the old session identifier. Conversely, invalidating the session record without deleting the cookie may cause the browser to keep sending an invalid value. Both sides must be handled.

## 4. Designing a Secure Session Identifier

### 4.1. Randomness and Entropy

The session identifier must be generated using the platform's **cryptographically secure pseudorandom number generator (CSPRNG)**. Do not use timestamps, sequence numbers, usernames, emails, auto-incrementing database IDs, simple hashes of predictable data, or ordinary PRNGs.

The identifier needs sufficient entropy so that guessing an active session is infeasible within the system's threat model. The generally recommended minimum is at least 128 bits of entropy for randomly generated session identifiers; systems may use higher levels depending on standards and platform libraries. String length does not equal entropy: a long string generated from a timestamp or predictable data remains weak.

Use the language or framework's secure random number generation API rather than inventing custom algorithms. If the identifier is encoded as Base64URL or hex, ensure the encoding conversion does not reduce entropy.

### 4.2. Opaque and Free of Business Data

A session identifier should be an opaque value that does not reveal user ID, email, role, tenant, creation time, or account status. The client only needs to store and send back the value; the server keeps session data in the session store.

Do not use structures like `userId=123&role=admin` as a session identifier, even if Base64-encoded. Representational encoding provides neither confidentiality nor integrity. If self-contained data must be transmitted, use a properly designed, signed, and verified token mechanism; do not turn a session ID into a homemade data package.

### 4.3. Unique and Non-Reusable

New identifiers must have negligible collision probability. When creating a session, the server should ensure the value is not already used by an existing session. Old session IDs should not be reused for other users, even after the session has expired.

Do not reuse a pre-login session ID for an authenticated session. After a user logs in or escalates privileges, generate a new identifier and invalidate the previous one to mitigate session fixation risks.

### 4.4. Do Not Place Session IDs in URLs

Avoid transmitting session identifiers via URL query strings, paths, or fragments. URLs can appear in browser history, bookmarks, access logs, analytics, screenshots, shared links, and HTTP `Referer` headers. Cookies with proper attributes are usually a better choice for web sessions.

If a specialized protocol or client forces transmitting a credential in a URL, evaluate leakage risks separately, restrict lifetime, scope, and permissions, and never use that approach for ordinary web login sessions.

## 5. Protecting Session Cookies

Cookies are a common mechanism for storing session identifiers in browsers. Cookie attributes govern how browsers store and transmit the credential.

| Attribute | Effect | Notes |
|---|---|---|
| `Secure` | Sends cookie only over HTTPS connections | Required for session cookies; the entire login flow must be protected by TLS |
| `HttpOnly` | Prevents JavaScript from reading cookie via standard browser APIs | Reduces direct cookie theft via XSS, but does not prevent XSS from performing actions on the user's behalf |
| `SameSite` | Restricts sending cookies in certain cross-site contexts | `Lax` is often a practical default; `Strict` is tighter; `None` requires `Secure` and separate CSRF evaluation |
| `Path` | Restricts request paths for which the browser sends the cookie | Not a strong security boundary between applications on the same host |
| `Domain` | Specifies hosts/domains receiving the cookie | Omit this attribute to create a host-only cookie if subdomain sharing is unnecessary |
| `Max-Age` / `Expires` | Specifies how long the cookie persists on the client | Does not replace server-side session timeouts and state |

Example host-only cookie with the `__Host-` prefix:

```http
Set-Cookie: __Host-session=<random-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

The `__Host-` prefix requires the cookie to be set with `Secure`, `Path=/`, and without a `Domain` attribute according to browsers supporting this prefix. This helps restrict the cookie to the issuing host. If an application needs to share cookies across subdomains, design the domain scope and corresponding risks explicitly; do not use a broader scope merely for configuration convenience.

`SameSite` does not replace all CSRF defenses. For applications using cookies automatically attached to requests, evaluate CSRF according to the architecture and combine controls such as CSRF tokens, `Origin`/`Referer` checks, re-confirmation for sensitive actions, and method/content-type rules. XSS can also issue requests from a valid origin even if the cookie is `HttpOnly`.

### 5.1. TLS and HSTS

Session cookies are only protected in transit when connections use TLS properly. HTTP-to-HTTPS redirection should occur early, avoid issuing session cookies over HTTP, and consider HTTP Strict Transport Security (HSTS) for appropriate domains. Do not allow mixed content or unprotected endpoints to expose credentials.

### 5.2. Domain and Subdomain Scope

Setting cookies on a parent domain can cause them to be sent to many subdomains. If a legacy or vendor-managed subdomain is compromised, a broad scope can increase exposure or session abuse risks. Prefer host-only cookies if the architecture allows. If session sharing is required, document trusted subdomains, owners, and corresponding controls.

## 6. Session Fixation

**Session fixation** is a situation in which an attacker causes a victim to use a session identifier that the attacker already knows or controls. If the application retains that identifier after the victim logs in, the attacker can use the same identifier to continue the authenticated session.

The most important defense is to **rotate the session ID after successful authentication**. Also rotate after events that change trust level or privileges, such as MFA completion, tenant switching, privilege escalation, password changes, or re-authenticating for sensitive actions per policy.

The rotation process should ensure:

- The server generates a new session ID using a CSPRNG.
- The new session is bound to the correct user and updated authentication state.
- The old session ID is invalidated or restricted to a very brief transition window if compatibility requires it.
- The new cookie is sent with full protective attributes.
- Concurrent requests do not allow the old session to continue being accepted unexpectedly.
- The rotation event is logged without recording the session ID value.

Do not rotate only after login. If the application has an anonymous pre-login session state, ensure that identifier cannot become the identifier of the authenticated session.

## 7. Session Theft and Replay

**Session theft** is when an attacker obtains a session identifier or equivalent credential. **Replay** is reusing a captured valid credential to send requests as the session owner.

Risk sources include:

- XSS or third-party scripts able to execute actions in the user's context.
- Cookies sent over HTTP or exposed on unprotected networks.
- Session IDs appearing in URLs, logs, analytics, error reports, or screenshots.
- Malware or malicious extensions accessing browser data.
- Shared devices not properly logged out or cleared.
- Backups, session stores, or monitoring systems storing credentials insecurely.
- Credentials exposed via servers, proxies, or support tools.

Mitigations:

- Use HTTPS, `Secure`, `HttpOnly`, `SameSite`, and narrow cookie scope.
- Reduce XSS via output encoding, proper sanitization, CSP, and dependency management.
- Do not write raw session IDs or cookies into logs and telemetry.
- Limit session lifetimes, privileges, and scope.
- Rotate after authentication and sensitive events.
- Revoke sessions on logout, password change, suspected compromise, or permission changes per policy.
- Monitor for anomalous behavior and allow users to terminate other sessions.
- Protect devices and session stores.

Do not rely solely on IP or User-Agent to bind sessions. IP addresses can change due to mobile networks, VPNs, or NAT; User-Agent strings can change and are easily spoofed. Overly rigid binding can lock out legitimate users without stopping a well-informed attacker. If device or context signals are used, treat them as supplemental risk signals with a process to handle legitimate changes.

## 8. Session Lifetimes: Idle Timeout and Absolute Timeout

Sessions need time limits to reduce the usage window of an exposed credential.

- **Idle timeout:** the session expires after a period without qualifying activity.
- **Absolute timeout:** the session expires after a maximum total time since creation or authentication, regardless of activity.
- **Reauthentication:** requiring re-authentication before or during sensitive operations, even while the session remains valid.

Idle timeout ends abandoned sessions. Absolute timeout limits how long a session can exist continuously. Specific values should be based on sensitivity, application type, device, regulations, and user experience; administrative sessions or applications handling sensitive data generally require tighter policies.

Do not allow every request to extend an absolute timeout indefinitely. If sliding expiration is used, clearly define which activities count as valid activity, how timestamps are updated, and maximum limits. Background requests or heartbeats should not necessarily keep a login session alive forever.

Client-side cookie expiration does not replace server-side timeouts. A user or attacker can retain and resend a previous cookie value; the server must verify the lifetime and status of the session record on every request.

## 9. Revocation, Logout, and Concurrent Session Management

Logout must invalidate the session on the server and delete the cookie on the client. Deleting only the cookie leaves a previously copied session ID functional. Invalidating only the server record leaves the browser continuing to send a stale value, potentially causing errors or unnecessary retries.

Events that should trigger session revocation or re-evaluation:

- User explicitly logs out.
- Administrator disables the account or revokes the session.
- Password is changed or reset.
- Indicators of credential or device compromise.
- Permissions, roles, or memberships change per policy.
- Account is locked, suspended, or deleted.
- Session exceeds idle timeout or absolute timeout.
- Completion of a sensitive workflow requiring session termination or upgrade.

Applications may support multiple concurrent sessions across multiple devices. Decide whether users can view their session list, terminate a specific session, or terminate all sessions. Each session record should contain minimal metadata to distinguish devices or logins without over-collecting or displaying sensitive data.

When a user selects "log out of all devices," the server must invalidate all related sessions in a verifiable operation. A user-level session version or centralized revocation mechanism can be used, but caches and replicas must be handled so old sessions are not still accepted due to synchronization lag.

## 10. Server-Side Session State Storage

With an opaque session ID, the server typically stores a session record in a database, cache, or dedicated session store. The record may contain:

- The session ID or a corresponding secure lookup value.
- User ID and authentication status.
- Creation time, last activity time, and absolute expiration time.
- Completed authentication details, such as MFA level or reauthentication time.
- Necessary tenant or context details, with handling for membership changes.
- Minimal device metadata for session management and investigation.
- Active/revoked status and termination reason if needed.

Do not store passwords, private keys, or unnecessary access tokens in the session record. Permissions can be queried from the authoritative policy source instead of keeping long-lived copies; if a snapshot is cached for optimization, provide an update or revocation mechanism when permissions change.

### 10.1. Protecting the Session Store

The session store holds credentials referencing authenticated accounts and must be protected as a sensitive asset. Restrict read/write permissions, encrypt connections and data at rest as required, protect backups, monitor access, and do not expose the store unnecessarily on the network.

Consider storing only a hash or HMAC of the session ID in the store to reduce the value of unauthorized reads. Because a session ID has high entropy and does not need to be recovered from the store, the system can compute the lookup value from the received ID. If applied, design consistent key management, rotation, and lookups. This is a defense-in-depth layer; it does not replace strict access controls, encryption, and store monitoring.

### 10.2. Multiple Servers and Caching

In a multi-instance architecture, all servers must verify the same session state. A shared session store or a consistent state distribution mechanism can be used. Sticky sessions only route a user to the same instance; they do not inherently solve failover, centralized session revocation, or multi-region session access.

If sessions are cached, define TTL, invalidation, and behavior when the store is unavailable. Caches must never continue accepting revoked sessions. For sensitive operations, reading state with stronger consistency or checking a revocation version may be necessary.

## 11. CSRF, XSS, and Session Security

Session cookies are typically sent automatically by browsers on matching requests. This creates CSRF risk: an external site can cause the browser to send requests to a logged-in application. `SameSite` helps mitigate some scenarios, but should not be treated as the sole measure for every architecture.

For state-changing operations, evaluate CSRF tokens, `Origin`/`Referer` checks, `SameSite`, HTTP method and content-type checks, and additional confirmation for sensitive actions. Do not use `GET` for state-changing operations.

XSS can allow malicious scripts to make requests within the application's context. `HttpOnly` prevents scripts from directly reading the cookie, but does not stop scripts from sending requests to which the browser automatically attaches the cookie. Therefore, session security must go hand in hand with XSS prevention: output encoding, context-aware sanitization, CSP, third-party script management, and dependency updates.

## 12. Inventorying Sessions and Tokens in the Attack Surface

Session identifiers and related credentials should be recorded in the inventory along with the issuing and verifying systems.

Fields may include:

| Field | Purpose |
|---|---|
| Session mechanism ID | Identifier for the session mechanism or application |
| Client/application | Web, mobile, admin console, or service client |
| Issuer/validator | Components that create and verify sessions |
| Transport/storage | Cookie, header, or other client mechanism; server-side storage location |
| Cookie attributes | Secure, HttpOnly, SameSite, Path, Domain, and prefix |
| Identifier design | Opaque, CSPRNG, entropy, and format |
| Rotation events | Login, MFA, privilege/tenant change, or reauthentication |
| Expiration policy | Idle timeout, absolute timeout, and reauthentication |
| Revocation events | Logout, password reset, account disable, and incident response |
| Session store | Store type, network zone, owner, and access permissions |
| Concurrent session policy | Session limits, device management, and revoke-all |
| CSRF/XSS controls | Request and client-content protection measures |
| Monitoring | Events, alerts, and anomaly metrics |
| Owner / last verified | Responsible team and verification timestamp |

Illustrative record example:

```yaml
session_mechanism_id: WEB-CUSTOMER-SESSION
application: customer-portal
client: browser
identifier_type: opaque_random
generation: platform_cs_prng
entropy_bits: 128
transport: host_only_cookie
cookie:
  name: __Host-session
  secure: true
  http_only: true
  same_site: Lax
  path: /
  domain: omitted
rotation:
  after_login: true
  after_mfa: true
  after_privilege_change: true
expiration:
  idle_timeout: policy_defined
  absolute_timeout: policy_defined
revocation:
  logout: server_side
  password_reset: revoke_related_sessions
store: shared_session_store
owner: identity-platform-team
last_verified: 2026-11-15
```

This is a structural example, not mandatory configuration values for every system. Never store real session IDs, cookies, tokens, or secrets in the inventory.

## 13. Controlled Session Identifier Testing

Testing needs a clear scope: application, environment, test accounts, devices, roles, tenants, and permitted actions. Do not collect or use real users' sessions; do not replay credentials outside test accounts.

A safe verification process:

1. **Confirm mechanism:** Identify the session cookie, validator, session store, and login/logout flows.
2. **Check cookie:** Verify `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, and appropriate prefixes.
3. **Check identifier:** Confirm the session ID is generated by a CSPRNG, contains no inferable data, and does not appear in URLs or logs.
4. **Check rotation:** Compare the session ID before and after login, MFA, or privilege changes using a test account; verify the old ID is invalidated.
5. **Check timeouts:** Verify idle and absolute timeouts on the server, not just client-side cookie lifetimes.
6. **Check logout/revocation:** Confirm the cookie is deleted and the old session ID is no longer accepted across relevant instances.
7. **Check CSRF/XSS controls:** Review cookie policies, CSRF tokens, CSP, and content handling; use only harmless test payloads in approved environments.
8. **Check concurrent sessions:** Verify revoke-one, revoke-all, and behavior after password change or account disablement.
9. **Check logs/monitoring:** Ensure logs contain no credentials and anomalous events are recorded.
10. **Retest:** Verify fixes across all in-scope nodes, regions, and clients.

There is no need to guess session IDs or attempt to capture someone else's cookies to evaluate entropy. Review CSPRNG calls, designed length/entropy, configuration checks, and test harnesses. Do not generate heavy load on the session store or send excessive concurrent requests without approved thresholds.

## 14. Anomaly Detection and Response

Signals to monitor may include:

- A session ID appearing from anomalous device or location contexts within a short window.
- High volume of requests rejected due to expired, revoked, or invalid sessions.
- Old session IDs continuing to be sent after rotation or logout.
- An account showing an unusual spike in sessions or logins.
- A session being used after a password change, account lock, or role revocation.
- Out-of-process changes to cookie policy, session timeout, or session store configuration.
- Unusual access to the session store, backups, or related secrets.
- Spikes in CSRF, XSS, or sensitive requests lacking appropriate authentication context.

Do not conclude session theft solely from a change in IP or User-Agent. Use multiple signals, user context, and operation sensitivity to assess risk. For high-confidence indicators, require re-authentication, revoke the affected session, or revoke all sessions for the account per response procedures.

When session compromise is suspected:

1. Identify the account, session mechanism, timeframe, and related requests.
2. Revoke the affected session ID or credential in the server-side store.
3. Consider revoke-all and requiring re-login/MFA if scope is unclear.
4. Preserve credential-scrubbed logs, audit events, and session store evidence.
5. Investigate the leakage source such as XSS, malware, logs, proxies, devices, or cookie configuration.
6. Rotate related secrets or keys if exposure is indicated.
7. Verify nodes and replicas no longer accept the old session.
8. Update the inventory, root cause, and preventive controls.

## 15. Example: Customer Portal Login Session

Suppose a customer portal uses cookies to maintain sessions after users log in with password and MFA.

The process is designed as follows:

1. The user submits login credentials over HTTPS; the server verifies the password and requires MFA per policy.
2. After authentication completes, the server creates a new session ID using a CSPRNG with at least 128 bits of entropy.
3. The server stores the session record in a shared store with user ID, MFA status, creation timestamp, idle expiry, and absolute expiry.
4. The server issues a host-only cookie `__Host-session` with `Secure`, `HttpOnly`, `SameSite=Lax`, and `Path=/`.
5. Every request is checked against the session record, account status, and current permissions.
6. When the user changes their password or membership, related sessions are rotated or revoked per policy.
7. Upon logout, the server invalidates the session record and sends an expired cookie with the matching name and scope.

During review, the team uses two test accounts. They verify the session ID changes after login, the old value is rejected, the cookie is not sent over HTTP, the cookie cannot be read by ordinary JavaScript, and timeouts are enforced on the server. The team also verifies revoke-all across multiple instances and ensures access logs do not contain cookies.

If a user logs in from two devices, the system creates two separate session records. Users can view and terminate individual sessions; administrators can revoke all sessions when an account shows signs of compromise. These actions are audited without logging raw session ID values.

## 16. Common Misconceptions

- **"A long session ID is secure enough."** True entropy from a CSPRNG is required; string length alone does not prove unpredictability.
- **"Base64 makes a session ID secret."** Base64 only encodes representation; it provides neither confidentiality nor integrity.
- **"Deleting the cookie is logging out."** The server must invalidate the session record so old credentials can no longer be used.
- **"HttpOnly prevents all XSS risks."** It stops JavaScript from reading cookies directly, but malicious scripts can still send requests in the user's context.
- **"SameSite replaces CSRF tokens in all cases."** Browser cookie-sending behavior and the application's threat model must be evaluated.
- **"When the cookie expires, the session expires."** The server must independently check idle and absolute timeouts.
- **"Keeping the session ID after login is fine because the user authenticated."** Rotation is required to mitigate session fixation.
- **"IP binding prevents session theft."** IPs can change or be shared; it is only a contextual signal.
- **"Sticky sessions solve session management."** They do not replace a shared session store, centralized revocation, or failover handling.
- **"JWTs are always better than session IDs."** Both models have different characteristics and revocation costs; choices must be based on architecture and requirements.

## 17. Session Identifier Review Checklist

- [ ] Is the session ID generated by a CSPRNG with sufficient entropy?
- [ ] Is the identifier opaque, free of user ID, role, tenant, or inferable data?
- [ ] Does the session ID appear in URLs, logs, analytics, or error reports?
- [ ] Does the cookie have `Secure`, `HttpOnly`, `SameSite`, and appropriate Domain/Path scope?
- [ ] Is HTTPS enforced for the entire flow and has HSTS been considered?
- [ ] Is the session ID rotated after login, MFA, and sensitive privilege changes?
- [ ] Is the old session ID invalidated after rotation?
- [ ] Are idle timeout, absolute timeout, and risk-based reauthentication enforced?
- [ ] Do logout, password reset, account disablement, and revoke-all invalidate sessions server-side?
- [ ] Is the session store restricted in permissions, backup-protected, and monitored?
- [ ] Do instances/replicas recognize session revocation promptly?
- [ ] Are CSRF and XSS addressed as risks related to session cookies?
- [ ] Is the concurrent session and device management policy clear?
- [ ] Do logs and alerts support investigation without writing raw credentials?
- [ ] Did testing use approved test accounts and environments within scope?

## Conclusion

A session identifier links requests to a session's login state and permissions, so it must be protected like a bearer credential. By generating opaque identifiers with a CSPRNG, using secure cookies, rotating after trust-level changes, enforcing server-side timeouts and revocation, protecting the session store, and monitoring for anomalies, teams can reduce session fixation, theft, and replay risks while maintaining consistent session management across the application.
