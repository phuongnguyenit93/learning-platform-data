# Designing Sessions and Credential Storage

## 1. Objectives and scope

This lesson belongs to module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, and covers authorization codes, PKCE, scopes, access tokens, ID tokens, token verification, session management, consent, refresh, revocation, and attack defenses in web, mobile, and service applications.

This lesson focuses on session design and selecting credential storage locations across OAuth/OIDC integration architectures. A system may simultaneously maintain a login session at the OpenID Provider (OP), an application session at the Relying Party (RP), access tokens for APIs, refresh tokens, device sessions, and workload identities. These states are related but do not constitute a single credential.

A sound design must answer:

- Which session is being managed: the SSO session at the OP, the application session at the RP, or a device session?
- Which credential is stored: session identifier, access token, refresh token, private key, or client secret?
- Who needs to use the credential and for how long?
- Does the data reside in the browser, device, server, database, or secret manager?
- How are rotation, expiration, revocation, and logout handled?
- How can multiple instances verify and update session state consistently?

After this lesson, learners can:

- Distinguish sessions from access tokens, refresh tokens, and ID tokens.
- Choose an appropriate server-side session, cookie session, or token-based session model.
- Design sessions for web apps, SPAs, BFFs, native mobile apps, and service-to-service workloads.
- Select credential storage locations based on sensitivity and execution environment.
- Configure session rotation, idle timeouts, absolute lifetimes, and concurrent-session policies.
- Handle refresh-token rotation, token revocation, and properly scoped logout.
- Synchronize sessions across multi-instance systems.
- Mitigate session fixation, session hijacking, XSS, CSRF, and credential leakage risks.

The scope is general protocol and security architecture, independent of language or framework. Guidance specific to Java, Spring, or Spring Security is not used.

## 2. Sessions, tokens, and credentials are distinct concepts

A **session** is the state maintaining a login or interaction relationship between a principal and an application over a period of time. A **credential** is data or evidence used to authenticate or prove authorization. A **token** is a type of credential with protocol-defined structure and semantics.

An OIDC application typically has multiple layers of state:

| Component | Managed by | Purpose |
|---|---|---|
| OP SSO session | OpenID Provider | Records that the user is signed in at the OP |
| RP application session | Application/Relying Party | Maintains signed-in state within the application |
| Access token | Issued by Authorization Server; used by client | Calls resource servers per audience and scope |
| Refresh token | Issued by Authorization Server; stored by client | Requests new access tokens per grant/policy |
| ID token | Issued by OP for OIDC client | Assertion about an authentication event and subject |
| Device session | Application or device management service | Manages a specific installation or device |
| Workload identity/credential | Workload platform and authorization server | Authenticates a service or workload |

States can terminate at different times. Logging out of an RP does not necessarily mean logging out of the OP. Revoking a refresh token does not necessarily invalidate already-issued JWT access tokens immediately. Deleting a cookie from the browser does not automatically delete the server-side session record.

Therefore, the scope of each logout, revocation, and expiration operation must be defined explicitly.

## 3. Do not use an ID token as an API session credential

An ID token proves an OIDC authentication event for a client with a matching audience. It is not an access token meant for a resource server.

An application can use a verified ID token to complete login and establish an RP session. Afterward, the browser or native app uses a session cookie or appropriate credential mechanism to maintain state with the application.

Do not:

- Send ID tokens to APIs merely because they are JWTs.
- Use an ID token in place of an access token in an Authorization header.
- Store an ID token as a non-expiring session.
- Treat the `sub` claim in an ID token as proof that every subsequent request is authenticated without checking the session.

An ID token must be verified per OIDC: signature, issuer, audience, expiration, `nonce` when applicable, and relevant rules. After verification, the application typically creates an internal session with the subject bound to `(issuer, sub)`.

## 4. Session management models

### 4.1. Server-side session with an opaque identifier

The server generates a random, unpredictable session identifier and sends it to the client via a cookie. The cookie holds only the identifier; session data is stored server-side.

Conceptual flow:

    Browser
      |
      | Cookie: session_id=random_opaque_value
      v
    Web App / BFF
      |
      | lookup session record
      v
    Session Store
      |
      | subject, auth_time, expiry, grants, state
      v
    Application

Advantages:

- Sessions can be invalidated immediately on the server.
- Session data does not travel through the browser on every request.
- Concurrent sessions, idle timeouts, and centralized logout are straightforward to manage.
- Easy to bind sessions to account status, tenant, and policy.

In return, the session store becomes a critical component for availability, latency, and security. Replication, backups, access control, encryption, and error handling must be designed carefully.

This is usually the right choice for traditional web apps and BFFs.

### 4.2. Stateless token-based session

In a stateless model, the client holds a signed token containing claims or session context. The server verifies the token without looking up a session record on every request.

Advantages:

- Reduces session store lookups on the request path.
- Easy to verify across multiple instances if instances trust the same keys and policies.
- Suitable for certain APIs or distributed systems.

Limitations:

- Difficult to revoke immediately without revocation state or introspection.
- Tokens may remain valid until `exp` if resource servers check only signature and expiry.
- Large tokens can inflate request sizes.
- Permission or account status changes may not reflect immediately in older tokens.

Do not assume JWTs are always better than server-side sessions. Choose the model based on revocation requirements, load, latency, consistency, and risk level.

### 4.3. Hybrid model

A system may use server-side sessions for browsers, access tokens for APIs, and separately stored refresh tokens. The RP session holds references to the grant/token set or needed metadata rather than embedding full tokens into cookies.

A hybrid model often balances web UX, revocation capability, and API integration.

## 5. Designing the session record

A session record should store the minimum data needed to identify who is signed in, which application the session belongs to, when it was created, and whether it remains valid.

Conceptual structure example:

    session_record:
      session_id_hash
      issuer
      subject
      client_id
      tenant_id
      created_at
      last_seen_at
      idle_expires_at
      absolute_expires_at
      authenticated_at
      authentication_context
      device_reference
      status
      session_version

This is a design suggestion, not a standard OAuth/OIDC schema. Depending on the application, locale, risk state, consent reference, or authorization context may also be stored.

Do not store user passwords, authorization codes, PKCE verifiers, client secrets, or access tokens in the session record without an explicit need. If a session needs to reference a token set, use a credential reference and a dedicated protected store.

### 5.1. Session identifier

A session identifier must:

- Be generated from a cryptographic random source.
- Have sufficient entropy to be practically unguessable.
- Contain no user ID, email, timestamp, or meaningful information.
- Never appear in URLs, logs, analytics, or notifications.
- Be rotated after login and significant security events.

A hash or HMAC of the session identifier can be stored in the session store. When receiving a cookie, the server computes the hash/HMAC and looks up the record. This limits impact if the session database is read without authorization, since attackers do not directly obtain active cookie values.

If using HMAC for lookup, manage key versioning and a rotation plan so old records remain readable during transitions.

### 5.2. Keep sensitive data out of cookies

Session cookies should hold an opaque identifier. Never embed profiles, permissions, access tokens, refresh tokens, or personal data in a cookie merely because the cookie has `HttpOnly`.

`HttpOnly` stops normal JavaScript from reading the cookie, yet the browser still transmits the cookie automatically per domain/path/SameSite rules. Data inside cookies can still surface in backups, debugging tools, or compromised devices.

## 6. Cookies for RP sessions

For a web app or BFF, a session cookie typically looks like:

    Set-Cookie: __Host-app_session=OPAQUE_RANDOM_ID;
      Path=/;
      Secure;
      HttpOnly;
      SameSite=Lax;
      Max-Age=1800

Attributes:

| Attribute | Role |
|---|---|
| `Secure` | Send cookie only over secure connections |
| `HttpOnly` | Prevent normal JavaScript from reading the cookie |
| `SameSite` | Restrict sending cookies on cross-site requests |
| `Path` | Limit paths where the browser sends the cookie; not a security boundary |
| `Domain` | If omitted, cookie is host-only |
| `Max-Age`/`Expires` | Browser-side cookie lifetime limit |
| `__Host-` prefix | Requires `Secure`, `Path=/`, and no `Domain` in prefix-supporting browsers |

Cookie expiry does not replace server-side session expiry. The server must check session status and lifetime on every protected request.

### 6.1. SameSite and OIDC callbacks

`SameSite=Lax` generally supports top-level GET redirects in Authorization Code Flow. If the OP returns a callback via cross-site POST with `response_mode=form_post`, `Lax` cookies are typically omitted.

Do not change the primary session cookie to `SameSite=None` just to make callbacks work without evaluating CSRF. Choose an appropriate response mode or use a dedicated, short-lived transaction cookie with `SameSite=None; Secure` if the architecture genuinely requires it.

Because authentication cookies are sent automatically by browsers, state-changing endpoints still require appropriate CSRF protections. `SameSite` is a mitigation layer, not a complete replacement for CSRF checks.

## 7. Session fixation and session rotation

Session fixation occurs when an attacker forces a victim to use a session identifier known or controlled by the attacker. If the application keeps the same identifier after the user signs in, the attacker can exploit the elevated session.

Countermeasures:

- Generate a new session identifier after successful authentication.
- Destroy or invalidate pre-login session identifiers.
- Rotate session IDs after permission changes, privilege escalation, or critical re-authentication.
- Reject session IDs supplied via URLs or client-chosen parameters.
- Never allow clients to set session state or user identity directly.

During rotation, the server must handle in-flight and concurrent requests to avoid leaving two valid sessions unintentionally. A very brief grace window or controlled replacement mechanism may be used, but the old session must be invalidated per policy.

## 8. Idle timeout and absolute lifetime

Two lifetime limits generally need to be combined:

- **Idle timeout:** the session expires after a period without valid activity.
- **Absolute lifetime:** the session expires after a maximum duration since creation or authentication, even if the user remains active.

Illustrative examples:

| Session type | Idle timeout | Absolute lifetime |
|---|---:|---:|
| Low-sensitivity internal app | 30 minutes | 12 hours |
| Admin portal | 10 minutes | 4 hours |
| Sensitive transaction session | 5 minutes | 1 hour |

These values are only examples. Select limits based on risk, data classification, operational needs, and organizational policy.

Do not rely solely on cookie `Max-Age`. The server must store and verify `last_seen_at`, `idle_expires_at`, and `absolute_expires_at`. Background requests or heartbeats must not extend the absolute lifetime automatically.

For sensitive operations, re-authentication or step-up authentication may be required even while a session remains valid.

## 9. OP session and RP session

OIDC distinguishes sessions at the OP from sessions at the RP:

- The OP session represents login state at the identity provider.
- The RP session represents login state within a specific application.

A user may have one OP session alongside multiple RP sessions across different applications. Logging out of one RP may leave the user logged into the OP and other RPs.

Conversely, terminating the OP session does not automatically guarantee all RP sessions terminate immediately. Synchronizing logout requires mechanisms such as RP-Initiated Logout, Front-Channel Logout, or Back-Channel Logout, along with session handling at each RP.

Never use a single global `logged_in` flag to represent all sessions. Manage sessions per issuer, client/RP, subject, and specific device or session.

## 10. Access tokens, refresh tokens, and RP sessions

Access tokens are used to call resource servers. Refresh tokens are used at the token endpoint to request new access tokens when grant/policy permits. The RP session is the login state in the application. All three have distinct lifecycles.

An RP session may persist even after an access token expires if the application holds a valid refresh token and policy permits refreshing. Conversely, a refresh token may be revoked while the RP session still holds a cookie; the application must handle that state and may prompt the user to re-authenticate.

Do not store access tokens or refresh tokens in session cookies. If a BFF needs tokens, store them in a server-side credential store and let the session record reference only the token set.

## 11. Designing for web apps and BFFs

For web apps or a Backend for Frontend (BFF), the browser usually only needs an opaque session cookie. The BFF holds access tokens and refresh tokens server-side and calls resource APIs.

Diagram:

    Browser
      |
      | Secure + HttpOnly + SameSite session cookie
      v
    BFF
      |
      | session lookup
      v
    Session Store ---- Credential Store
                         |
                         | access/refresh token
                         v
                      Resource API

Advantages:

- Tokens do not need to appear in browser JavaScript.
- Refresh tokens can be protected with server-side access controls and encryption.
- Logout can invalidate the RP session and revoke tokens.
- The BFF can restrict audience/scope when calling each API.

Risks and controls:

- Cookie authentication requires CSRF defenses.
- The BFF must verify sessions on every protected endpoint.
- Never trust user ID headers sent directly by the browser.
- Do not return tokens from the BFF to the frontend unnecessarily.
- The credential store needs its own access control so not every service can read every token.
- Control caching and logging to prevent leaking token responses.

## 12. Designing for SPAs running directly in the browser

An SPA is a public client. Never embed a client secret in a JavaScript bundle because any user can extract it.

If an SPA calls APIs directly:

- Use Authorization Code Flow with PKCE.
- Prefer holding access tokens in memory and limiting their lifetime.
- Avoid `localStorage` or persistent browser storage for refresh tokens when safer options exist.
- Recognize that XSS can read tokens in memory or abuse page permissions to call APIs.
- Do not assume `HttpOnly` cookies solve tokens stored in `localStorage`.
- Enforce XSS defenses, CSP, dependency hygiene, and API authorization.

`localStorage` persists across browser restarts and is readable by same-origin JavaScript. `sessionStorage` is generally tied to a tab/browsing session but is also readable by JavaScript. Memory storage reduces long-term persistence yet does not stop malicious scripts running in the origin from accessing or using tokens.

If an application needs refresh tokens in the browser, it must follow authorization server policies and security guidance for browser-based apps. A BFF often removes the need to hold refresh tokens in JavaScript environments.

## 13. Designing for native mobile

A native mobile app is a public client. Never embed a shared client secret in the binary.

Practices:

- Use an external user-agent for OIDC login.
- Use Authorization Code Flow with PKCE S256.
- Store refresh tokens and long-lived credentials in OS-provided secure storage.
- Avoid storing tokens in plain files, logs, clipboards, notifications, or unprotected backups.
- Delete credentials upon logout, account removal, or device revocation.
- Bind tokens to devices or hardware keys when supported by the authorization server and platform.
- Protect deep link callbacks and transaction state.

Secure storage reduces extraction risk when the device is locked or the app is inactive. It does not guarantee absolute protection if a device is rooted/jailbroken, compromised by privileged malware, or instrumented at runtime.

Each installation or device can have its own token family. A device management page should allow users to view and revoke individual devices if the product requires it.

## 14. Designing for service-to-service and workloads

Workloads typically do not have an RP browser session. They use workload identities or client authentication to obtain access tokens under a service identity.

Prefer appropriate client authentication methods such as:

- Workload identities issued and verified by the platform.
- Mutual TLS when architecture requires binding credentials to connections.
- `private_key_jwt` with securely managed private keys.
- Client secrets only when necessary, stored in a secret manager.

Never hard-code secrets in source code, container images, committed environment files, or pipeline logs.

Workload token caches must be partitioned by client identity, audience, scope, and tenant. Never use a single broad-privilege token across every downstream API. For user-delegated permissions, use appropriate delegation flows or Token Exchange; never use client credentials to impersonate a user.

## 15. Credential storage locations by data type

No single store fits all credentials. Choose storage based on where the credential is used and the impact of compromise.

| Credential/data | Suitable storage | Avoid |
|---|---|---|
| Browser RP session ID | `Secure`, `HttpOnly`, `SameSite` cookie; opaque value | URLs, `localStorage`, logs |
| Server-side session record | Session store/database with access control and encryption | Public caches, overly broad shared DB users |
| BFF access token | Server-side credential store, appropriately protected memory/cache | Self-contained browser cookies, logs, URLs |
| BFF refresh token | Encrypted credential store, restricted service access | Frontend, source code, telemetry |
| SPA access token | Runtime memory when needed | Persistent storage when safer options exist |
| Native refresh token | OS secure storage/keystore/keychain | Plain files, unprotected backups |
| Client secret | Secret manager/vault or protected secret store | Git, images, scripts, logs |
| Private key | HSM/KMS or keystore with signing access control | Shared plaintext key files |
| Workload credential | Workload identity or secret manager | Static credentials baked into images |
| Consent/audit reference | Database with access control and retention | Storing raw intact tokens in records |

Disk or database encryption is insufficient if every process and operator can read the credentials. Restrict which identities are allowed to retrieve or decrypt each type of secret.

## 16. Protecting credentials stored server-side

Server-side credentials require:

- Encryption at rest using keys managed via KMS/HSM or equivalent mechanisms.
- Envelope encryption where appropriate: data encrypted with a data key, protected by a key-encryption key.
- Protection in transit across applications, session stores, credential stores, and secret managers via TLS; authenticate workload identities on internal connections.
- Limiting network exposure of session/credential stores; never expose admin endpoints or databases directly to the Internet.
- Access control by service identity and purpose.
- Auditing reads, writes, decryptions, rotations, and deletions.
- Isolating development, staging, and production environments.
- Encrypting backups/exports, restricting who can restore, and testing secure restore procedures.
- Redaction in logs, traces, error reports, and dashboards.
- Rotation and incident response procedures.

Never use a single hard-coded encryption key across the application to protect all tokens. If a shared key is compromised, the blast radius can be massive.

### 16.1. Hash or encrypt?

Session identifiers or refresh tokens issued by an authorization server can be stored as hashes/HMACs if the server only needs to compare values submitted back by clients. In that case, a database leak does not directly expose original credentials.

Clients/BFFs that must reuse refresh tokens later need to store recoverable values, so encryption rather than hashing alone is usually required. Distinguish the roles:

- Server verifying a credential: can store hash/HMAC.
- Client needing to re-send a credential: must protect the original value with secure storage/encryption.

Do not hash access tokens in a BFF if the BFF must send them to resource servers; store them in a protected credential store.

## 17. Refresh token storage and rotation

Refresh tokens can outlive access tokens and enable continued access when the user is absent. They therefore carry higher value and require strict protection.

Practices:

- Issue refresh tokens only when the client and use case require them.
- Use refresh-token rotation or sender-constrained tokens per capabilities/policy.
- Store tokens in secure storage suited to the client.
- Keep refresh tokens bound to client, subject, grant, and device/session reference.
- Never send refresh tokens to resource servers.
- Never write refresh tokens to logs or URLs.
- Revoke the token family when reuse or an incident is detected.

### 17.1. Rotation

With rotation, upon each successful refresh, the authorization server can issue a new refresh token and invalidate the old one. The client must update the token set atomically.

If two concurrent requests use the same refresh token, one may succeed while the other triggers reuse detection. Clients should use single-flight/locking per token family so only one refresh operation runs at a time.

If a refresh response was issued but the client fails to persist the new token, the state becomes uncertain. Do not keep retrying the old token repeatedly. Handle according to the authorization server's rotation/reuse policy and prompt re-authentication if needed.

### 17.2. Reuse detection

The authorization server can detect when an old refresh token is reused after rotation. Depending on policy, the server can revoke the token family to reduce the risk of an attacker and legitimate client using the same credential chain.

Clients must handle `invalid_grant`/reuse by terminating or recovering the session safely; never synthesize a new refresh token from stale data.

## 18. Token caching and permission isolation

Token caches must be keyed by attributes affecting authorization:

- Client identity.
- Subject or workload identity.
- Issuer/authorization server.
- Audience/resource.
- Scopes or actual granted permissions.
- Tenant.
- Sender-constraining key/certificate if present.

Never key a cache solely by user ID. The same user may hold different tokens for different resources, clients, tenants, or scopes.

Token caches must check expiration with reasonable clock skew, never return expired tokens, and handle revocation/invalid responses. Because token caches also hold sensitive credentials, they require access control and redaction.

## 19. Managing sessions across multiple instances

When multiple application instances serve the same user, session state must be shared or appropriately routed.

### 19.1. Shared session store

Instances read/write the same session store. This supports centralized logout and revocation, but requires addressing:

- Availability and replication.
- Consistency when sessions are invalidated.
- Races between session extension requests and logout.
- TTLs and cleanup.
- Per-service access permissions.
- Backups, encryption, and recovery.

### 19.2. Sticky sessions

A load balancer can route a user to the same instance. Sticky sessions do not solve every problem:

- An instance crash loses sessions if state lives only in RAM.
- Users can hit another instance when routing changes.
- Logout and revocation still require synchronization.
- Sticky sessions must not be relied upon as a security control.

Sticky routing can aid performance but does not replace a resilient session store design.

### 19.3. Stateless tokens and revocation state

If instances verify JWTs locally, they may not see revocations immediately. Short-lived access tokens, introspection, denylists, event propagation, or grant/session version checks may be used depending on requirements.

Choose mechanisms based on acceptable revocation windows, load, and consistency needs. Never claim instant logout if the architecture simply waits for JWTs to expire.

## 20. Session lifecycle

A session lifecycle can be modeled as:

    ANONYMOUS
       |
       | OIDC authentication succeeds
       v
    SESSION_CREATED
       |
       | rotate identifier, persist state
       v
    ACTIVE
       |
       | idle timeout / absolute expiry / logout / revoke
       v
    INVALIDATING
       |
       | remove session, revoke related credentials
       v
    TERMINATED

Additional states may include `LOCKED`, `REAUTH_REQUIRED`, `COMPROMISED`, or `REVOKED`. State names vary by system; what matters is that transitions are explicit and atomic.

### 20.1. Upon successful login

1. Complete the OIDC flow and verify the ID token.
2. Identify the subject via `(issuer, sub)`.
3. Check account/tenant policies.
4. Generate a new session ID.
5. Persist the session record server-side.
6. Issue appropriate cookies or credentials.
7. Save the token set in the credential store if the architecture requires it.
8. Write an audit event free of credentials.

Never create a session merely upon receiving an authorization code. Complete the token exchange and verify required results before establishing an application session.

### 20.2. While active

- Check session status, expiry, and account state.
- Update `last_seen_at` per policy, avoiding database writes on every request if safe batching is available.
- Extend idle timeouts within bounds.
- Enforce absolute lifetimes.
- Rotate session IDs after critical events.
- Require re-authentication or step-up for sensitive actions.

### 20.3. Upon logout

Local RP logout typically includes:

1. Invalidate the RP session server-side.
2. Clear the cookie via `Set-Cookie` with matching name and `Domain`/`Path` scope.
3. Revoke the refresh token or token family if policy requires.
4. Revoke access tokens if supported by the server and needed.
5. Stop background tasks using the session's credentials.
6. Write an audit event.

To terminate the OP SSO session or other RP sessions, use appropriate OIDC logout mechanisms. Local logout and OP logout have distinct scopes.

## 21. Concurrent sessions and device management

Applications may allow a user to sign in across multiple browsers or devices. Policies must define:

- How many concurrent sessions are allowed?
- Are limits scoped by user, tenant, device, or client?
- When a password changes or risk is detected, which sessions are revoked?
- Can users view and log out individual devices?
- Does a new session replace older sessions?

Each session should have its own identifier and minimal device metadata. Device fingerprints should not be treated as strong authentication evidence because they can change or be spoofed.

If policy allows only one session, state updates must be atomic so two simultaneous logins cannot both bypass the limit.

## 22. CSRF, XSS, and session hijacking

### 22.1. CSRF

Because browsers attach cookies automatically, attackers may induce browsers to send requests carrying session cookies. Defenses:

- CSRF tokens for state-changing operations.
- Checking `Origin`/`Referer` per policy.
- Appropriate `SameSite` settings.
- Never using GET for data-modifying operations.
- Re-authentication or step-up for sensitive actions.

### 22.2. XSS

`HttpOnly` prevents normal JavaScript from reading cookies, yet does not stop malicious scripts from sending requests within the active session. Apply output encoding, sanitization, CSP, dependency controls, and avoid placing tokens in the DOM.

### 22.3. Session hijacking

Attackers may steal session identifiers through malware, compromised devices, logs, URLs, backups, or insecure transport channels.

Countermeasures:

- HTTPS and `Secure` cookies.
- Appropriate `HttpOnly` and `SameSite`.
- Random, opaque session IDs with rotation.
- Never pass session IDs in URLs.
- Idle/absolute timeouts.
- Anomaly detection and revocation capabilities.
- Securing session stores and logs.

Never treat IP address or User-Agent as sufficient proof to authenticate a session. Both can change legitimately and can be spoofed.

## 23. Logout, token revocation, and session invalidation

These actions have different effects:

| Action | Effect |
|---|---|
| Cookie deletion | Browser stops sending the cookie; does not delete the server-side session |
| Session invalidation | RP rejects the session identifier within the application |
| Token revocation | Authorization server invalidates tokens/grants per supported capability |
| OP logout | Terminates or alters login state at the OP |
| Device removal | Revokes sessions/tokens bound to a specific device |

A complete logout workflow must define the scope the user expects. For instance, "Sign out of this app" may only invalidate the RP session; "Sign out of all devices" requires locating and revoking multiple sessions; "Disconnect app" requires revoking grants/tokens.

Never assert that self-contained access tokens are immediately invalidated if resource servers do not check revocation state.

## 24. Session observability and auditing

Audit events should assist investigations without storing credentials:

- Session created, renewed, rotated, expired, revoked.
- Subject reference, issuer, client ID, and tenant.
- Device reference or client context to the extent needed.
- Timestamp, event source, and correlation ID.
- Reason for logout/revocation/expiry.
- Refresh outcomes and token family status.

Never log:

- Intact session cookies or session IDs.
- Intact access tokens, refresh tokens, or ID tokens.
- Authorization codes, PKCE verifiers, or client secrets.
- Private keys or secret manager values.

Logs need restricted access, retention policies, and integrity protection. Hashes/references can link related events without exposing credentials.

## 25. Common design mistakes

| Mistake | Risk | Mitigation |
|---|---|---|
| Calling resource APIs with an ID token | Confuses authentication assertion with access token | Use access tokens with the right audience |
| Storing access/refresh tokens in browser cookies | Tokens may be sent to unintended endpoints or leaked client-side | Use BFF/credential store or follow SPA guidance |
| Using `localStorage` for long-lived refresh tokens | XSS can read and exfiltrate credentials | Prefer BFF or appropriate secure storage |
| Keeping the same session ID after login | Session fixation | Rotate ID after authentication |
| Only deleting cookies on logout | Server session remains active if cookie was copied | Invalidate session record |
| Missing absolute lifetime | Session can live indefinitely via heartbeats | Combine idle and absolute timeouts |
| Using JWTs without a revocation strategy | Tokens remain valid until `exp` | Short lifetimes, introspection, or revocation state |
| Keying token cache solely by user ID | Wrong-audience/scope/tenant tokens may be misused | Partition by client, issuer, audience, scope, tenant |
| Parallel refreshes with the same token | Rotation race and reuse detection | Single-flight/atomic updates |
| Storing secrets in source code or images | Credentials leaked via repositories/artifacts | Secret manager/workload identity |
| Unprotected session store access control | One service can read another service's sessions | Least privilege, network isolation, encryption |
| Relying on sticky sessions for security | State loss on instance failure or routing changes | Shared state/recovery and revocation policies |
| Conflating RP logout and OP logout | Users misunderstand remaining login state | Clarify logout scope and use OIDC logout when needed |

## 26. Integration architecture examples

### 26.1. Web app using a BFF

    User Browser
       |
       | RP session cookie
       v
    BFF
       |---- Session Store
       |
       |---- Credential Store (access/refresh tokens)
       |
       | Authorization: Bearer access token
       v
    Resource API

The browser holds no refresh tokens. The BFF verifies the RP session, retrieves tokens with the right audience/scope, and calls APIs. CSRF defenses apply to cookie-authenticated requests.

### 26.2. Native mobile

    Mobile App
       |
       | external user-agent + PKCE
       v
    Authorization Server
       |
       | authorization code / token response
       v
    Mobile App
       |
       | secure storage
       v
    Device Credential Store
       |
       | access token
       v
    Resource API

A native app is a public client; there is no shared client secret. Refresh tokens must be protected in secure storage and bound to device/session policies.

### 26.3. Workload

    Service A
       |
       | workload identity / client authentication
       v
    Authorization Server
       |
       | access token audience=Service B
       v
    Service A Token Cache
       |
       v
    Service B

Workloads do not require browser sessions. Long-lived credentials should be replaced with workload identities or managed keys where supported by the platform.

## 27. Handling failure scenarios

**Session store temporarily unreachable:** Do not treat all sessions as valid. For sensitive operations, fail closed; for low-sensitivity operations, fallback behavior must be predefined by policy. Never create new sessions from unverified cookies.

**Refresh token expired or revoked:** Stop using the old token, mark the token set as requiring re-authentication, and direct the user through the appropriate login flow. Do not loop refreshes endlessly.

**One instance logs out while another still accepts the session:** Inspect shared store, cache TTLs, invalidation events, and consistency. Reduce caching or use version/revocation markers for sensitive sessions.

**User changes password or account is locked:** Determine whether policy requires revoking all RP sessions, refresh token families, and device sessions. Do not assume password changes automatically invalidate all access tokens.

**Suspected token store compromise:** Revoke credentials/token families, rotate encryption keys per incident plan, review access logs, restrict service permissions, and assess accessed data.

## 28. Session and credential storage design checklist

- [ ] Distinguish OP sessions, RP sessions, device sessions, and workload identities.
- [ ] Never use ID tokens as access tokens for resource APIs.
- [ ] Choose server-side, stateless, or hybrid model based on revocation requirements.
- [ ] Session identifiers are random, opaque, and rotated after login.
- [ ] Session cookies enforce `Secure`, `HttpOnly`, `SameSite`, and proper host/path scope.
- [ ] Never place tokens or sensitive data in cookies or URLs.
- [ ] Enforce server-side idle timeouts and absolute lifetimes.
- [ ] Implement session fixation defenses and rotation after security events.
- [ ] Define concurrent session and device management policies when needed.
- [ ] BFF stores tokens server-side; browser holds only session cookies if BFF architecture is chosen.
- [ ] SPAs embed no client secrets and implement XSS defenses.
- [ ] Native apps use external user-agents, PKCE, and secure storage.
- [ ] Workloads use appropriate workload identities/secret managers.
- [ ] Credential stores enforce encryption, access control, auditing, and key rotation.
- [ ] Token caches partition by issuer, client, subject/workload, audience, scope, and tenant.
- [ ] Refresh rotation uses atomic updates/single-flight.
- [ ] Reuse detection and `invalid_grant` handling are implemented.
- [ ] Logout invalidates RP sessions and handles tokens per policy.
- [ ] Revocation synchronization exists across multiple instances.
- [ ] Appropriate CSRF/XSS/session hijacking defenses are in place.
- [ ] Logs exclude session IDs, tokens, codes, verifiers, and secrets.
- [ ] Incident response procedures exist for credential store compromise.

## 29. Practice exercises

1. A web application stores access tokens and refresh tokens inside cookies. Analyze the risks and propose an alternative architecture.
2. A BFF holds refresh tokens server-side while the browser uses a session cookie. Describe the logout steps to execute.
3. A user holds one OP session and three RP sessions. When they log out of one RP, which states remain?
4. Design a session record containing idle timeout, absolute lifetime, issuer, subject, and device reference.
5. Two concurrent requests use the same refresh token in a rotation system. Describe the race and how single-flight prevents false reuse.
6. An issued JWT access token is still accepted by an API after the refresh token is revoked. Explain why and propose ways to shrink this window.
7. Compare `localStorage`, `sessionStorage`, memory, and BFF regarding credential persistence and XSS impact.
8. A session store suffers a data leak. If the server only stored hashes of session IDs, which risks are mitigated and which risks remain?
9. Design a token cache key for two tenants, three audiences, and two different scopes.
10. Construct a "sign out of all devices" workflow covering sessions, refresh token families, access tokens, and auditing.

## 30. Key terminology

| Term | Meaning |
|---|---|
| Session | State maintaining interaction/login within an application |
| Credential | Data or proof used to authenticate or prove authorization |
| OP session | Login session at the OpenID Provider |
| RP session | Application session at the Relying Party |
| Session identifier | Opaque value used to look up a session |
| Session fixation | Attack exploiting a session ID preserved across login |
| Idle timeout | Expiration after a period of inactivity |
| Absolute lifetime | Maximum lifetime measured from creation/authentication |
| Access token | Token used to call resource servers |
| Refresh token | Token used to request new access tokens per grant/policy |
| ID token | OIDC authentication assertion intended for the client |
| Token rotation | Replacing a refresh token with a new one upon refresh |
| Reuse detection | Detecting reuse of an old token after rotation |
| BFF | Backend for Frontend, holding tokens server-side for browser apps |
| Secure storage | Credential storage protected by the OS or platform |
| Secret manager | System to store, issue, rotate, and audit secrets |
| Token cache | Cache storing tokens partitioned by permission and resource context |
| Session invalidation | Marking a session as no longer accepted |

Designing sessions and credential storage starts by clarifying which session is being maintained and which credential proves authorization at each stage. Browsers typically need only an opaque session identifier; BFFs or servers hold tokens; native apps use secure storage; workloads use appropriate identities and secret management. Regardless of the model chosen, define explicit lifecycles, rotation, expiration, revocation, auditing, and consistent error handling across instances.
