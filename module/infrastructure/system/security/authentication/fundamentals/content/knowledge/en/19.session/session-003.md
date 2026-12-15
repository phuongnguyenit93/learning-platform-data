# Session Creation — Creating a Secure Session After Authentication

> **Chapter:** Session  
> **Topic:** Session creation  
> **Scope:** Lesson in the SECURITY_AUTHENTICATION_FUNDAMENTALS module, exploring identity authentication from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. This lesson focuses on creating a session after the verifier succeeds, binding the session to the principal and authentication context, protecting the session identifier, preventing session fixation, and maintaining trust boundaries throughout the session lifecycle.

## 1. What Is a Session?

A **session** is an interactive state maintained by the server to recognize an authenticated client across subsequent requests. After a user completes login, the server can create a session and send the client a random **session identifier** (session ID). The client returns this ID in a cookie or equivalent mechanism; the server looks up the corresponding session to determine the principal and authentication context.

For example, Mai logs into the learning platform using a passkey. The server verifies the WebAuthn signature, challenge, origin, and RP ID. After successful authentication, the server creates a new session bound to Mai's account, the authentication timestamp, the method used, and session limits. The browser receives a cookie containing the session ID. On the next request, the server validates the cookie, session status, account, and access permissions before returning data.

**A session is not the root credential.** A password, passkey, or certificate is used to prove control of an authenticator. A session is the access state issued after the authentication result. If a session ID is stolen, an attacker can use it as a bearer credential within the session's scope without repeating the entire login process.

### Learning Objectives

After this lesson, learners can:

1. Distinguish authentication, principal, session, session identifier, and authorization.
2. Determine the safe time to create a session and how to handle temporary pre-MFA sessions.
3. Generate sufficiently random session IDs, protect them on client/server, and prevent session fixation.
4. Bind sessions to account, tenant, authentication time, method, and assurance context.
5. Design cookies, CSRF protection, idle timeouts, absolute timeouts, and logout/revocation.
6. Manage sessions in multi-instance systems, handle race conditions, and process account state changes.
7. Distinguish server-side sessions from access tokens and refresh tokens.

## 2. Authentication, Principal, Session, and Authorization

These concepts frequently appear together but answer different questions:

| Concept | Question | Example |
| --- | --- | --- |
| **Authentication** | What evidence was checked and what was the outcome? | Valid password; valid WebAuthn assertion; MFA completed. |
| **Account** | Which internal account is managed by the system? | Mai's internal account ID. |
| **Principal** | Which entity is making the request? | Mai's account in tenant Alpha, along with necessary trust attributes. |
| **Session** | What access state is the server maintaining for the principal? | Opaque session S created after login. |
| **Session ID** | What value does the client use to reference the session? | Random, unpredictable cookie carrying no profile data. |
| **Authorization** | Is the principal allowed to perform this action on this resource? | Mai can view enrolled lessons but cannot edit others' grades. |

Conceptual flow:

~~~text
Credential / authenticator
          |
          v
Authentication verifier
          |
          | verified successfully per policy
          v
Principal + authentication context
          |
          | create new session
          v
Session record <---- opaque session ID ----> Client
          |
          v
Each request: check session + status + authorization
~~~

A valid session only proves the server recognizes a principal within the session's scope. It does not automatically grant permissions across all APIs or all tenants. Every request must still check the principal's permissions for the specific action and resource.

## 3. When Should a Session Be Created?

The server should only issue an **authenticated session** after completing all mandatory authentication steps required by policy. If the system requires password + MFA, a successful password check is only the first step; a full-privilege session must not be created before the additional factor succeeds.

A **pre-authentication transaction** or temporary session may exist to hold state between login steps. A temporary session may only access endpoints necessary for login/MFA; it must not read user data or call business APIs like an authenticated session.

~~~mermaid
flowchart TD
    A["Client initiates login"] --> B["Server creates pre-auth transaction"]
    B --> C["Verify primary factor"]
    C --> D{"Primary factor valid?"}
    D -- "No" --> X["Reject / rate limit attempts"]
    D -- "Yes" --> E{"Policy requires MFA/step-up?"}
    E -- "Yes" --> F["Verify additional factor"]
    F --> G{"MFA valid?"}
    G -- "No" --> X
    G -- "Yes" --> H["Create principal and authentication context"]
    E -- "No" --> H
    H --> I["Destroy or upgrade pre-auth state"]
    I --> J["Generate new session ID"]
    J --> K["Store session and issue cookie"]
    K --> L["Subsequent requests check session + permissions"]
~~~

### Temporary Sessions Must Not Become a Bypass

If the client sends a flag such as `mfaCompleted=true`, the server must not trust it. MFA status must come from the verifier and server-stored transaction. Do not allow business endpoints to accept a pre-auth session simply because it carries a valid cookie.

When login fails, expires, or is canceled by the user, the server must destroy the temporary transaction and prevent the pending state from being used later. When MFA succeeds, create a new session or upgrade via a secure rotation workflow; never continue using a session ID that an attacker could have known before authentication.

## 4. Session Identifier: Opaque, Random, and Data-Free

A session ID is typically a **bearer secret**. Anyone with a valid ID can reference the session within system limits, so the ID must:

- Be generated using a CSPRNG (cryptographically secure pseudorandom number generator).
- Have sufficiently high entropy; 128 random bits is a common minimum baseline, while 256 bits provides a wide safety margin.
- Be unpredictable from account ID, email, timestamp, IP address, counters, or profile data.
- Not be reused after logout, expiration, or revocation.
- Not contain role, tenant, email, account ID, or directly readable sensitive information.
- Be transmitted over a protected channel, typically HTTPS and cookies with appropriate attributes.

Example ID generation in Java:

~~~java
byte[] random = new byte[32]; // 256 bits
secureRandom.nextBytes(random);

String sessionId = Base64.getUrlEncoder()
    .withoutPadding()
    .encodeToString(random);
~~~

This is an illustrative example; use the platform's standard CSPRNG. Do not use `Math.random()`, time-based UUIDs, sequential numbers, or hashes of emails as session IDs.

### Opaque IDs and Session Records

The client only needs to hold an opaque string. The actual state lives on the server:

~~~text
Client cookie:
  __Host-app_session = <random opaque value>

Server session record:
  session_id_digest
  account_id
  tenant_id
  authenticated_at
  authentication_methods
  assurance_context
  created_at
  last_seen_at
  idle_expires_at
  absolute_expires_at
  revoked_at
~~~

A digest/HMAC of the session ID can be stored instead of the raw value to reduce impact if the session store is read. When the client sends the ID, the server computes the digest using the same mechanism and looks it up. This design requires considering performance, key rotation, and revocation capabilities. Never store session IDs in logs.

## 5. Preventing Session Fixation by Generating a New ID

**Session fixation** occurs when an attacker causes a victim to use a session ID that the attacker already knows or can predict. If the application keeps that ID after login and merely upgrades its status from anonymous to authenticated, the attacker can use the same ID to hijack the authenticated session.

Example vulnerability:

~~~text
1. Client receives session ID = S1 while unauthenticated.
2. Attacker knows or fixes S1.
3. Victim logs in successfully.
4. Server keeps S1 and binds the victim's account to the session.
5. Attacker sends S1 and accesses the authenticated session.
~~~

**Defense:** after successful authentication, the server must generate a new session ID, invalidate the old ID, and bind the new session to the principal. If a pre-auth transaction exists, retain necessary state via a secure server-side reference, but never retain the old bearer session ID as the ID of the authenticated session.

~~~text
Before authentication:
  anonymous session = S1

After password/MFA/passkey satisfies policy:
  revoke S1
  create fresh session = S2
  bind S2 -> authenticated principal

S1 cannot be used to access the logged-in account.
~~~

Additional rotation is needed upon significant trust-level changes, such as completing step-up or changing permissions per policy. Do not rotate indiscriminately on every request, as this can break multiple tabs or concurrent requests; clearly define the events and transition mechanism.

## 6. Binding the Session to the Principal and Authentication Context

The session record should contain a reference to the internal account and the authentication attributes verified by the verifier. Do not use email or username as the session's primary key because they can change.

A conceptual structure:

~~~json
{
  "sessionId": "<opaque>",
  "principal": {
    "accountId": "account-1742",
    "tenantId": "tenant-alpha"
  },
  "authentication": {
    "authenticatedAt": "2026-11-22T10:00:00Z",
    "methods": ["webauthn"],
    "userVerified": true,
    "assurancePolicy": "standard-v2"
  },
  "lifecycle": {
    "createdAt": "2026-11-22T10:00:00Z",
    "lastSeenAt": "2026-11-22T10:04:00Z",
    "idleExpiresAt": "2026-11-22T10:34:00Z",
    "absoluteExpiresAt": "2026-11-22T18:00:00Z"
  }
}
~~~

This is an illustrative structure, not a token format. Authentication values must only be recorded after the verifier verifies the evidence. Never accept `tenantId`, `role`, `userVerified`, or `assuranceLevel` from a client request body to attach to the session.

### Authentication Time vs. Session Creation Time

- **authenticatedAt:** the time the credential was actually verified per policy.
- **createdAt:** the time the session record was created.
- **lastSeenAt:** the time of the most recent request counted as activity.
- **refreshedAt:** the time the token/session was refreshed if the system has that mechanism.

Do not update `authenticatedAt` to the current time just because the user refreshes the page, calls an API, or refreshes an access token. Doing so would falsify policies requiring fresh authentication.

### Tenant Context and Membership

An account may belong to multiple tenants. A session can be scoped to one tenant after the server verifies membership, or account-scoped and require resolving the tenant on each request. Regardless of the model, do not take a client-sent tenant ID and write it into the principal without verification. Roles must also be verified against current membership; do not assume roles stored in a session remain valid if membership is revoked or changed.

## 7. Cookies for Carrying Session IDs

For web applications, cookies are typically the appropriate way to carry an opaque session ID. Cookies must be configured according to the threat model.

| Attribute | Role | Recommendation |
| --- | --- | --- |
| **Secure** | Send cookie only over HTTPS | Enable in production. |
| **HttpOnly** | JavaScript cannot read cookie directly | Enable for session cookies to reduce XSS theft risk; XSS can still make requests on the user's behalf. |
| **SameSite** | Restricts sending cookies in certain cross-site contexts | Choose Lax/Strict/None per flow; None requires Secure. Do not treat SameSite as a complete replacement for CSRF protection. |
| **Path** | Restricts cookie sending path | Typically `/` for app sessions; avoid broader scope than needed. |
| **Domain** | Selects hosts/subdomains receiving cookie | If subdomain sharing is unnecessary, omit Domain so the cookie is host-only. |
| **Max-Age / Expires** | Browser-side cookie lifetime | Align with session policy; server must still check expiry independently. |

Example header:

~~~http
Set-Cookie: __Host-app_session=<opaque>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The **__Host-** prefix requires Secure, `Path=/`, and no Domain in browsers supporting this rule. It helps restrict the cookie to the host that set it, reducing certain overwriting risks from subdomains. Check client compatibility and select an appropriate cookie name.

Cookie expiry is not the final source of truth. A client can retain a cookie longer or delete it at any time; the server must check idle expiry, absolute expiry, revocation, and account status on every request.

### SameSite and Federated Login Flows

Some OIDC/SAML flows or callbacks from an identity provider may need cross-site transaction cookies. Temporary cookies for `state`/`nonce`/correlation must be designed separately from the main session cookie and configured with appropriate SameSite settings. Do not downgrade the entire session cookie to `None` just to make a callback work without analyzing CSRF and the architecture.

## 8. CSRF: Cookies Are Sent Automatically, So Requests Must Be Controlled

**Cross-Site Request Forgery (CSRF)** exploits the fact that browsers automatically send cookies to the target website. An attacker can cause the user's browser to send a state-changing request if the server does not verify origin and intent.

Measures that can be combined:

- Unpredictable CSRF tokens bound to the session or transaction and verified on the server.
- Appropriate `SameSite` cookie attribute.
- `Origin`/`Referer` checking per policy for state-changing requests.
- Never use GET for creating, deleting, transferring funds, changing credentials, or side-effecting actions.
- Content-type and custom header checks per the API model; CORS is not a standalone CSRF defense.
- Reauthentication or step-up for sensitive actions.

**HttpOnly does not prevent CSRF.** It prevents JavaScript from reading cookies directly, but the browser still automatically sends cookies on matching requests. **SameSite is also not a sole layer**: legitimate cross-site flows, browser differences, and complex domain/subdomain setups exist.

## 9. Idle Timeout and Absolute Timeout

Sessions require usage time limits. Two timeout types are commonly combined:

- **Idle timeout:** the session expires after a period without qualifying activity.
- **Absolute timeout:** the session expires after a maximum total duration from creation or authentication, regardless of continuous activity.

Illustrative policy example:

~~~text
createdAt          = 09:00
idleTimeout        = 30 minutes
absoluteTimeout    = 8 hours

lastSeenAt          = 09:20
idleExpiresAt       = 09:50
absoluteExpiresAt   = 17:00

If a valid request arrives at 09:40:
  new lastSeenAt    = 09:40
  new idleExpiresAt = 10:10
  absoluteExpiresAt remains 17:00
~~~

Idle timeout should not be extended by meaningless requests, uncontrolled heartbeats, or failed requests. Define which actions count as activity and how `lastSeenAt` is updated under concurrent requests.

Absolute timeout prevents sessions from living forever due to continuous activity. For high-risk tasks, reauthentication before absolute timeout ends or step-up based on `authTime` may be required.

Specific durations depend on risk, account type, device, standards, and user experience; do not apply one universal number to all applications.

## 10. Session Rotation, Refresh, and Concurrent Requests

Rotation replaces the current session ID with a new ID. It is useful when:
- login succeeds,
- MFA/step-up completes per policy,
- privilege level changes,
- suspected session fixation or compromise is detected,
- tenant context changes if the session model requires a new session.

When rotating, the server must:
1. Generate a sufficiently random new ID.
2. Create a new session record bound to the correct principal and context.
3. Invalidate the old session ID or set a very short, controlled transition window if needed to support in-flight requests.
4. Issue the new cookie.
5. Never allow the old session to continue holding elevated privileges after rotation.

### Concurrent Requests

A browser may send multiple requests simultaneously. If request A rotates the session while request B still uses the old cookie, B may fail. The design must decide whether to allow a brief transition grace period or require the client to retry with the new cookie. If an alias/overlap is allowed, restrict its duration and permissions; never let the old ID live indefinitely.

### Race Between Logout and In-Flight Requests

Logout can occur while another request is being processed. If only the browser cookie is deleted while the session record remains active, an attacker can use a copied cookie. The server must revoke the session record; new requests must be rejected. For sensitive operations, check session status near commit time to reduce races.

## 11. Server-Side Session Stores and Multi-Instance Systems

In the server-side session model, the client only holds an opaque ID, while state is stored in a server-side store such as a database, Redis, or a dedicated session service.

| Model | Advantages | Considerations |
| --- | --- | --- |
| **In-memory per instance** | Simple, low latency | Sessions lost on restart; load balancing must be sticky; unsuitable for scale-out without replication. |
| **Shared Redis/cache** | Fast access across instances, native TTL | Requires HA, network/credential protection, eviction policy, persistence, and consistency. |
| **Database** | Transactions, auditability, and constraints | May increase latency and load; needs indexing/cleanup. |
| **Hybrid** | Fast cache and durable backing store | Invalidation, consistency, and failure modes are more complex. |

Across multiple instances, every server must observe the same session state or use guaranteed routing mechanisms. If logout occurs on instance A while instance B holds an active cache entry, the session might still be accepted. Clear invalidation/TTL and revocation SLAs are required.

### Session Store Outages

If the server cannot verify session status, the decision depends on risk level. For sensitive operations, do not automatically accept a session based on the cookie just because the store failed. Return a temporary error and ask the user to retry later; do not fail open to preserve availability at all costs.

### Storing Session IDs Safely

Store a hash/digest of the session ID instead of the raw ID, using indexed lookup and TTL. Protect the store via network isolation, access controls, encryption at rest where appropriate, secret rotation, and auditing. Never allow user-controlled queries to select arbitrary session records.

## 12. Logout, Revocation, and Account State Changes

**Logout** must invalidate the session on the server, not merely delete the cookie on the client.

A logout flow:

1. Check request/logout CSRF per the cookie model.
2. Retrieve the session from the verified cookie.
3. Mark the session revoked or delete the record per audit retention policy.
4. Revoke related refresh tokens if present.
5. Delete the cookie with matching Path/Domain/SameSite attributes.
6. Write an audit event containing no session secret.

Events that may require session revocation:

- User clicks logout or logout all devices.
- Password/passkey/MFA changes or credential compromise.
- Account is locked, suspended, or closed.
- Membership/tenant access is revoked.
- Administrator revokes sessions of an offboarded employee.
- Session anomaly or stolen token detected.
- Security policy requires reauthentication after a change.

Some systems retain revoked session records briefly for auditing and anti-replay; immediate physical deletion is not always required. If a session ID is revoked, requests using that ID must be rejected.

### Logout Across All Devices

There must be a mapping from the account to all active sessions, or an account/session version. Incrementing the session version causes sessions with older versions to be rejected if verifiers check the current version. Versioning can reduce the cost of enumerating every session, provided fresh state checks occur quickly enough.

## 13. Session Assurance and Step-Up Authentication

Sessions should retain information about **authentication timestamp and method** so APIs can enforce different assurance requirements depending on the action.

Examples:
- Viewing a lesson may accept any currently valid session.
- Viewing sensitive personal data may require recent authentication.
- Adding a passkey, changing recovery email, or removing MFA may require step-up.
- Administrative tasks may require a passkey/WebAuthn with user verification or a phishing-resistant method per policy.

Do not confuse **session age** with **authentication age**. A session may have just been recreated or an access token just refreshed, yet the credential may have been verified long ago. The server must store `authenticatedAt` and verified methods; never increase assurance level merely because a new request arrived.

~~~text
Session:
  authenticatedAt = 09:00
  createdAt       = 09:00
  lastSeenAt      = 11:30

11:30 token/session refresh:
  lastSeenAt may change
  createdAt may change depending on mechanism
  authenticatedAt does not change automatically

Action requiring authentication within 5 minutes:
  09:00 evidence is stale at 11:30
  -> require step-up/re-authentication
~~~

Step-up results should be bound to the session, account, tenant, action, and a time limit. If the user switches tenants or resources while a challenge is pending, the server must re-verify the binding before proceeding.

## 14. Server-Side Sessions vs. Access Tokens and Refresh Tokens

Systems may use session cookies, JWT access tokens, or opaque tokens. Do not refer to all of them indiscriminately as "sessions."

| Characteristic | Server-side session | Access token | Refresh token |
| --- | --- | --- | --- |
| Role | References server-managed session state | Carries API access rights within scope/audience/lifetime | Used to request new access tokens |
| Client-held data | Opaque session ID | Token (JWT or opaque) | Secret token potentially longer-lived |
| State | Typically queries session store | JWT can be self-verified; opaque usually introspected | Server must manage rotation/revocation |
| Revocation | Revoke session record/version | Depends on TTL, denylist, introspection, or sender constraint | Revoke token family/record |
| CSRF | If cookies auto-send, needs CSRF controls | If bearer in Authorization header, different CSRF model; XSS/token theft still dangerous | If refresh token is in a cookie, needs CSRF protection |
| Permissions | Server looks up principal/context then authorizes | Scope/audience are boundaries; API still needs authorization | Should not be used directly to call business APIs |

JWTs are not inherently more secure sessions. A signed JWT can still be stolen and used until it expires if no binding/revocation mechanism exists. Conversely, server-side sessions can be revoked rapidly but depend on store availability.

### Access Tokens Are Not Proof of Recent User Authentication

A token issued at 10:00 may be refreshed at 10:30. The new token issuance time is not necessarily when the user entered credentials or completed MFA. Use the `auth_time` claim or authentication context with a trusted source and defined meaning; never infer from `iat` that the user just reauthenticated.

## 15. Protecting Sessions Against Common Attacks

| Risk | How It Happens | Control |
| --- | --- | --- |
| **Session fixation** | Old ID retained after login | Rotate ID after authentication/privilege change. |
| **Session hijacking** | Attacker obtains cookie/session ID | HTTPS, Secure/HttpOnly, XSS defense, expiration, revocation, and alerts. |
| **CSRF** | Browser automatically sends cookies from another site | CSRF token, SameSite, Origin checks, never use GET for side effects. |
| **XSS** | Malicious script performs requests on user's behalf or steals readable tokens | Output encoding, CSP, sanitization, HttpOnly, and reducing third-party scripts. |
| **Predictable ID** | ID can be guessed or deduced | CSPRNG, high entropy, opaque ID. |
| **Replay** | Cookie/token is resent | Expiry, revocation, sender constraint if appropriate, anomaly detection. |
| **Privilege persistence** | Session retains old roles after permissions are removed | Check current membership/roles or use versioning/invalidation. |
| **Concurrent logout race** | Another request still processes after logout | Recheck session status at commit point for sensitive tasks. |
| **Cross-tenant confusion** | Session or cache holds stale/wrong tenant | Tenant context verified and scoped on every request. |
| **Session store compromise** | Attacker reads/writes session records | Least privilege, network isolation, encryption, audit, digest, and rotation. |

No single cookie attribute addresses every risk. For example, HttpOnly reduces the ability to read cookies via JavaScript, yet XSS can still perform actions on behalf of the user within a trusted origin.

## 16. Server-Side Session Creation Example

Illustrative Java pseudocode after the authentication service has returned a valid verification result:

~~~java
SessionResult createAuthenticatedSession(
        VerifiedAuthentication verified,
        TenantContext tenantContext) {

    Account account = accountStore.requireActive(verified.accountId());

    if (tenantContext != null) {
        membershipService.requireActive(
            tenantContext.tenantId(), account.id());
    }

    // Do not reuse pre-login session ID.
    String rawSessionId = sessionIdGenerator.generateSecureRandom();

    SessionRecord record = new SessionRecord();
    record.setSessionIdDigest(sessionHasher.digest(rawSessionId));
    record.setAccountId(account.id());
    record.setTenantId(
        tenantContext == null ? null : tenantContext.tenantId());
    record.setAuthenticatedAt(verified.authenticatedAt());
    record.setAuthenticationMethods(verified.methods());
    record.setAssuranceContext(verified.assuranceContext());
    record.setCreatedAt(clock.instant());
    record.setLastSeenAt(clock.instant());
    record.setIdleExpiresAt(clock.instant().plus(idleTimeout));
    record.setAbsoluteExpiresAt(clock.instant().plus(absoluteTimeout));
    record.setRevokedAt(null);

    sessionRepository.insert(record);

    return new SessionResult(
        rawSessionId,
        cookiePolicy.secureSessionCookie(rawSessionId));
}
~~~

This is pseudocode explaining responsibilities, not a complete implementation. In real code:
- Account, membership, and policy checks must handle races with account suspension or membership revocation.
- Creating the record and revoking the pre-auth session need a transaction or consistent workflow.
- Raw session ID must only be returned once over a secure channel; never log it.
- Cookie attributes must be configured per actual domain, path, HTTPS, and flow.
- Errors when the session store is unavailable must be handled; never issue a cookie if the record was not saved successfully.
- Never use the client's clock to compute expiration.

### Handling Subsequent Requests

~~~java
Principal requirePrincipal(HttpRequest request) {
    String rawId = cookieReader.requireSessionCookie(request);
    String digest = sessionHasher.digest(rawId);

    SessionRecord session = sessionRepository.findActiveByDigest(digest)
        .orElseThrow(UnauthenticatedException::new);

    Instant now = clock.instant();
    if (session.isRevoked()
            || now.isAfter(session.idleExpiresAt())
            || now.isAfter(session.absoluteExpiresAt())) {
        throw new UnauthenticatedException();
    }

    Account account = accountStore.requireActive(session.accountId());
    return principalFactory.fromSession(session, account);
}
~~~

The illustration needs additions for production: controlled updates to `lastSeenAt`, tenant/membership checks, session version, risk signals, concurrency handling, and resource authorization. The repository should not return revoked or expired sessions as active.

## 17. Testing Session Creation and Lifecycle

| Test Case | Expected Result |
| --- | --- |
| Valid password/passkey and policy does not require MFA | New session created after verifier succeeds. |
| Correct password but MFA not yet completed | Only limited pre-auth state exists; no full session. |
| Client submits `mfaCompleted=true` | Does not alter server state. |
| Pre-login session ID retained after login | Test fails; must rotate to a new ID. |
| Session ID predictable from timestamp/account ID | Test must detect non-compliant generator. |
| Cookie missing Secure in production | Configuration rejected by security test/config check. |
| JavaScript reads session cookie | Cannot read HttpOnly cookie. |
| State-changing cross-site request | Rejected by CSRF protection. |
| Idle timeout elapsed | Session is rejected. |
| Absolute timeout elapsed despite continuous activity | Session is rejected. |
| Session revoked after logout | Requests using old cookie are rejected. |
| Account locked after session creation | Subsequent requests are rejected per policy. |
| Tenant membership revoked | Tenant-scoped requests are no longer permitted. |
| Two requests rotate session concurrently | Consistent state; old ID retains no permissions outside policy. |
| Logout occurs while sensitive request is processing | Commit point checks status/revocation per policy. |
| Session store unavailable | Does not automatically fail open for sensitive operations. |
| Access token refresh | Does not automatically update `authenticatedAt`. |
| User completes step-up | Authentication context updated per verified event, with time limit. |
| Cookie deleted on client while server record remains | Server-side logout must still revoke the record. |
| One session ID sent from multiple anomalous devices/locations | Apply risk policy, alert, or revoke depending on severity. |

## 18. Operations, Observability, and Privacy

Operational metrics may include:
- active sessions by tenant and client type,
- session creation successes/failures,
- revoked sessions by reason,
- rate of sessions expiring due to idle/absolute timeout,
- session store errors, latency, eviction, and replication lag,
- session rotation counts and concurrent-request errors,
- new login, step-up, recovery, and logout-all-devices events,
- requests rejected due to revoked account/membership.

Audit logs should store account ID, verified tenant ID, non-raw-secret session reference, authentication method, auth time, rotation/revocation events, actor, and request ID. Never log session cookies, raw session IDs, access/refresh tokens, passwords, OTPs, or private keys.

Session metadata can contain device, IP, and behavioral information. Collect only necessary data and restrict access permissions and retention periods. Never treat device fingerprints as absolute proof of identity; such signals only support risk evaluation.

## 19. Case Study Exercise

An enterprise application creates a session immediately after a valid password, while MFA is verified on the subsequent request. The session ID is kept from the anonymous session. The cookie is marked Secure but not HttpOnly. The server runs three instances, each storing sessions in its own local memory. When a user logs out on instance A, the next request may be routed to instance B.

**Analysis Prompts:**

1. Why is creating a full session before MFA completes a vulnerability?
2. Why does keeping the anonymous session ID create a session fixation risk?
3. What risks does a cookie missing HttpOnly increase, and what does HttpOnly fail to solve?
4. Why does logging out on instance A not guarantee the session is invalidated on B?
5. Redesign the session creation timing, rotation, session store, and revocation.
6. What authentication context information must be attached to the session for step-up?
7. Why must every API still check authorization?

**Analysis Guide:** Only a restricted pre-auth transaction may be created prior to MFA. Once all policies pass, the server creates the principal and a new session ID, revoking the old ID. Cookies require Secure, HttpOnly, appropriate SameSite, and CSRF protection. Instances must use a shared session store or consistency/invalidation mechanisms with an SLA. Logout revokes the record in the shared state source. Sessions store account ID, verified tenant context, auth time, methods, assurance, and expiry. APIs check the session, account/membership, and resource permissions.

## 20. Review Checklist

- [ ] Full sessions are only created after the verifier completes all required factors.
- [ ] Pre-auth state is restricted and cannot access business APIs.
- [ ] Session IDs are generated via CSPRNG, high-entropy, opaque, and free of PII.
- [ ] Old session IDs are rotated after login and relevant privilege changes.
- [ ] Session records bind verified account ID and tenant context.
- [ ] Authentication context stores method, `authenticatedAt`, and assurance per verifier results.
- [ ] Cookies have appropriate Secure, HttpOnly, SameSite, Path, and Domain settings.
- [ ] CSRF is addressed; SameSite/HttpOnly alone are not treated as sufficient.
- [ ] Idle timeout and absolute timeout are enforced server-side.
- [ ] Logout/revocation invalidates sessions on the server, not just deleting cookies.
- [ ] Multi-instance session stores have clear consistency, invalidation, and failure policies.
- [ ] Session store outages do not fail open for sensitive tasks.
- [ ] Account, tenant membership, and roles are checked against current policy.
- [ ] Access token refresh does not fake a new authentication timestamp.
- [ ] Tests cover fixation, hijacking, CSRF, replay, expiration, logout, and concurrency.
- [ ] Logs contain no raw session IDs, cookies, access tokens, or refresh tokens.

## 21. Key Takeaways

**A session is the access state issued after successful authentication; the session ID is a bearer secret used to reference that state.** Secure session creation requires waiting for policy completion, generating random opaque IDs, rotating to prevent fixation, binding the principal and verified authentication context, protecting cookies, limiting lifetimes, and supporting rapid revocation.

A valid session still does not replace authorization. Each request must check session status, account, tenant/membership, and resource permissions. During reviews, ask: **After which authentication step was the session created? Was the old ID rotated? Is the cookie protected and CSRF-defended? Can the server revoke across all instances? Does auth time reflect the real authentication event? If the session is stolen or the account is locked, how does the system block subsequent access?**
