# Securing Session Management and Minimizing Exposed Device Information

The "Logged-in Devices" or "Session Management" feature lets users view active sessions and revoke sessions they do not recognize. This is a sensitive feature because it accesses the session list, can terminate authenticated sessions, and displays information about devices or login activity. If an endpoint accepts an arbitrary session ID and deletes it directly, an attacker can exploit an IDOR vulnerability to act on someone else's session. If it returns raw session IDs, cookies, IP addresses, or User-Agents, the session management UI may inadvertently expose data usable for hijacking or tracking users.

Spring Session provides a shared repository to find and revoke sessions across multiple Spring instances. Spring Security identifies the principal and access permissions. The application must combine these two parts to only allow users to manage sessions belonging to their own identity while disclosing only the strictly necessary amount of device information.

Within the scope of `SPRING_SESSION`, this lesson focuses on securing session listing/revocation endpoints, preventing cross-user access, keeping session IDs server-side, and minimizing displayed device data. The goal is to build safe session management when multiple servers share Redis or JDBC as the session store.

## 1. Threat model of session management

Session management typically includes these operations:

- Listing active sessions of the current account.
- Identifying the session currently used on the current browser.
- Renaming a device label or viewing the last activity timestamp.
- Revoking a specific session.
- Logging out of all other devices.
- In some systems, administrators assisting users or investigating suspicious sessions.

Key risks:

| Risk | Example | Impact |
|---|---|---|
| IDOR / Broken Object Level Authorization | User A sends a session ID belonging to User B to the revoke endpoint | A can log B out or view B's session information |
| Session ID disclosure | API returns `HttpSession.getId()` in JSON | Session ID can be used as a bearer credential if leaked in logs, browser storage, or analytics |
| Device fingerprint over-collection | Storing full IP, raw User-Agent, location, and unnecessary browser traits | Excessive user tracking, increasing impact if data is breached |
| CSRF | Browser automatically sends cookies and another site triggers a revoke action | User is logged out unexpectedly |
| Session enumeration | API reveals whether a handle belongs to another account | Attackers probe session or account information |
| Overly broad admin privileges | Endpoint accepts arbitrary principals without checking roles | Staff or compromised accounts can revoke sessions in bulk |
| Incomplete revocation | Deleting the Spring Session while forgetting separate refresh tokens or remember-me tokens | User can still authenticate through other mechanisms |
| Secrets in audit logs | Logging cookies or full session IDs during revocation | Logs become a credential leakage source |

Endpoint design must assume the caller can tamper with every ID, handle, principal, and device payload submitted. All ownership must be determined server-side from trusted `Authentication` and the repository.

## 2. Managing only the current principal's sessions

With principal-indexed Spring Session, the application can use `FindByIndexNameSessionRepository` to locate a user's sessions. The repository returns a map with the session ID as key and the session as value.

```java
Map<String, ? extends Session> sessions =
        sessionRepository.findByPrincipalName(principalName);
```

`principalName` must come from the server-side authenticated identity. Never take a principal from query parameters, request body, or client-set headers and use it to look up sessions.

For example, a self-service endpoint should determine identity as follows:

```java
@GetMapping("/api/me/sessions")
@PreAuthorize("isAuthenticated()")
public List<SessionView> mySessions(
        Authentication authentication,
        HttpServletRequest request) {

    String principalName = principalIdentity(authentication);
    return sessionManagementService.listSessions(
            principalName, request.getSession(false));
}
```

`principalIdentity` is an application function returning the canonical identifier used during indexing. In simple setups, the value may be `authentication.getName()`. If the system supports multiple issuers, tenants, or login methods, map to a stable internal user ID instead of a mutable username/email.

`@PreAuthorize("isAuthenticated()")` is the initial access control layer. The service must still scope queries to the authenticated principal; merely protecting the URL with authentication is insufficient if a request can specify another user.

## 3. Do not use the session ID as a public ID

A session ID is a bearer credential: anyone possessing a valid value can send it in a cookie to ask the server to restore the session. Therefore, never place the session ID in API responses, HTML, URLs, logs, analytics, or email notifications.

The session management API should return a separate, random public handle with no authentication meaning. This handle is used solely to select an item in the UI; the server must still verify it belongs to the current principal before performing any operation.

Safer DTO example:

```java
public record SessionView(
        String handle,
        String deviceLabel,
        Instant createdAt,
        Instant lastSeenAt,
        boolean current) {
}
```

The DTO has no `sessionId`, cookie value, CSRF token, `SecurityContext`, authorities, or raw session attributes. `handle` can be generated as a random UUID at login and stored in a dedicated session attribute, such as `app.session.public-handle`.

A handle is not proof of ownership. If a client submits another session's handle, the server must search within the current principal's session list and act only if the handle is found in that set. Never search the entire Redis keyspace by a client-supplied handle.

### 3.1. Example generating a handle on login

After authentication succeeds and the session is created, the application can register minimal metadata:

```java
public void registerCurrentSession(
        HttpServletRequest request,
        String requestedDeviceLabel) {

    HttpSession session = request.getSession(true);
    if (session.getAttribute("app.session.public-handle") == null) {
        session.setAttribute(
                "app.session.public-handle",
                UUID.randomUUID().toString());
        session.setAttribute(
                "app.session.created-at",
                Instant.now());
    }

    session.setAttribute(
            "app.session.device-label",
            sanitizeDeviceLabel(requestedDeviceLabel));
}
```

This is a Servlet-stack example; call it from an authentication success handler or a session registration step after identity has been verified. Do not derive the handle from the session ID, and never accept a client-supplied value as a handle without validation. `sanitizeDeviceLabel` must enforce length limits, strip control characters, and encode output when rendered.

Spring Session will persist attributes through the repository per the request lifecycle. If the application uses a custom authentication flow, ensure filter order and `SecurityContextRepository` are properly configured so the session, principal index, and metadata are saved in the same workflow.

### 3.2. Random handles still require authorization checks

An unguessable UUID reduces handle enumeration, yet does not replace authorization. An IDOR vulnerability still exists if an endpoint merely validates handle format and calls `deleteById` on a session ID mapped from an unchecked source.

Mandatory rule: **look up within the current principal's scope, confirm the handle belongs to one of that principal's sessions, and only then execute the action**. Never treat UUID unguessability as a security boundary.

## 4. Listing sessions without exposing sensitive information

A session management screen typically only needs:

- A human-friendly label such as "Chrome on Windows" or "My Phone".
- Creation time or last activity time, which can be displayed in relative form.
- An indicator for the current session.
- Optionally a coarse client type such as browser or mobile app.
- An action to revoke the session.

Do not return:

- Session ID or cookie value.
- Raw `SecurityContext`, principal object, authorities, or authentication details.
- The full User-Agent header.
- Full IP address unless there is a clear security need.
- Coordinates, precise location, or detailed browser fingerprints.
- All session attributes, CSRF tokens, refresh tokens, or business data.

Example service using the principal index and constructing DTOs only:

```java
public List<SessionView> listSessions(
        String principalName,
        HttpSession currentHttpSession) {

    String currentId = currentHttpSession == null
            ? null : currentHttpSession.getId();

    return sessionRepository.findByPrincipalName(principalName)
            .entrySet()
            .stream()
            .map(entry -> {
                Session session = entry.getValue();
                String handle = session.getAttribute(
                        "app.session.public-handle");

                if (handle == null) {
                    return null;
                }

                String label = session.getAttribute(
                        "app.session.device-label");
                Instant createdAt = session.getAttribute(
                        "app.session.created-at");

                return new SessionView(
                        handle,
                        safeLabel(label),
                        createdAt,
                        session.getLastAccessedTime(),
                        entry.getKey().equals(currentId));
            })
            .filter(Objects::nonNull)
            .toList();
}
```

This is a pattern for synchronous repositories implementing `FindByIndexNameSessionRepository`; generic types and attribute access should match your Spring Session version. `entry.getKey()` is the session ID used internally only to identify the current session, never placed into `SessionView`. In real applications, handle expired sessions or missing metadata safely without leaking repository details.

If the repository does not support principal indexing, a dedicated registry designed and synchronized with the lifecycle is needed. Never replace indexing by scanning all Redis keys on every session management request.

## 5. Limiting collected device data

Device details help users recognize unfamiliar sessions, yet collecting more data increases privacy risk and breach impact.

### 5.1. User-Agent is not a device identity

User-Agent is sent by the client and can be spoofed or reduced in detail by browsers. It does not prove a specific device and should never be used as the sole factor to allow login, bypass MFA, or confirm a familiar session.

If display is needed, parse into coarse info such as:

- Browser family: Chrome, Firefox, Safari, Edge, or Unknown.
- OS family: Windows, macOS, Linux, Android, iOS, or Unknown.
- High-level device type: desktop, mobile, or tablet if the detection library is sufficiently reliable.

Never return the raw header to the client. Never use the full User-Agent as a stable fingerprint; it can contain version numbers and device details and changes across browser updates.

### 5.2. IP address and location

IP can help detect unusual logins, yet it is contextually sensitive data and does not accurately identify an individual. Users may use VPNs, mobile networks, NAT, or proxies causing IPs to change frequently.

If the business genuinely needs to store IPs:

- Define the purpose, retention period, and who is permitted to view them.
- Only extract addresses from a trusted, configured request source; never trust client-sent `X-Forwarded-For` if requests do not pass through a trusted proxy.
- Consider truncating to a subnet or using a keyed HMAC for anomaly-detection comparisons, noting that hashed data can still constitute personal data.
- Do not display the full IP in self-service screens if only a "recent network" indicator or change alert is needed.
- Do not infer exact location from IP and do not display city/country if accuracy is insufficient or unnecessary.

### 5.3. Do not build excessive fingerprints

Combining canvas, fonts, resolution, timezone, plugin lists, and numerous browser attributes to build a fingerprint can track users across sessions. Session management features generally do not require this level of collection.

Prefer minimal server-derived metadata from the login request, creation time, last access, and user-assigned labels. If anomaly detection is required, use a risk assessment system with defined purpose, retention, access controls, and clear user explanations; do not turn the session management screen into a detailed tracking tool.

## 6. User-defined device labels

Users may assign names like "Company Laptop" or "Personal Phone". This is untrusted input and must be handled as user-controlled content.

Rules:

1. Limit length, e.g., 40–80 characters per UI constraints.
2. Strip control characters and excess whitespace.
3. Disallow labels containing markup or scripts from being rendered as HTML.
4. Contextually encode when embedding in HTML; do not rely solely on input filtering at save time.
5. Provide a neutral default value if the label is blank.
6. Never use labels to authenticate devices or make authorization decisions.

Simple sanitization helper example:

```java
public String sanitizeDeviceLabel(String input) {
    if (input == null || input.isBlank()) {
        return "Unnamed device";
    }

    String normalized = input
            .replaceAll("[\\p{Cntrl}]", "")
            .trim();

    if (normalized.length() > 60) {
        normalized = normalized.substring(0, 60);
    }

    return normalized.isBlank()
            ? "Unnamed device" : normalized;
}
```

The function above only normalizes length and control characters; templates/API clients must still escape output. Never use this regex as a general HTML sanitizer.

## 7. Protecting session listing and revocation endpoints

API design should clearly express the "mine" scope:

| Illustrative endpoint | Method | Permissions and impact |
|---|---|---|
| `/api/me/sessions` | `GET` | Authenticated user views their own sessions |
| `/api/me/sessions/{handle}` | `PATCH` | Renames a session belonging to the current user |
| `/api/me/sessions/{handle}` | `DELETE` | Revokes a session belonging to the current user |
| `/api/me/sessions/others` | `DELETE` | Revokes all other sessions, keeping the current session if policy requires |
| `/api/admin/users/{userId}/sessions` | `GET`/`DELETE` | Only support/admin roles granted explicit permissions |

State-changing operations should never use GET. For applications authenticating via session cookies, keep CSRF protection enabled for `PATCH`/`DELETE`/`POST`. CORS does not replace CSRF. If an API uses bearer tokens not sent automatically by the browser, evaluate CSRF based on how credentials are transmitted rather than disabling it just because the endpoint is called a "REST API".

### 7.1. Listing the current user's sessions

The endpoint obtains the principal from `Authentication`:

```java
@GetMapping("/api/me/sessions")
@PreAuthorize("isAuthenticated()")
public List<SessionView> listMySessions(
        Authentication authentication,
        HttpServletRequest request) {
    return service.listSessions(
            principalIdentity(authentication),
            request.getSession(false));
}
```

The client does not pass `principalName`. This prevents a common class of IDOR bugs: endpoints like `/api/users/{username}/sessions` accidentally letting any logged-in user swap the username in the URL.

### 7.2. Revoking a session by handle

The service searches within the current principal's session list before deleting:

```java
public boolean revokeOwnSession(
        String principalName,
        String publicHandle,
        String currentSessionId) {

    Map<String, ? extends Session> sessions =
            sessionRepository.findByPrincipalName(principalName);

    for (Map.Entry<String, ? extends Session> entry
            : sessions.entrySet()) {
        Session session = entry.getValue();
        String handle = session.getAttribute(
                "app.session.public-handle");

        if (publicHandle.equals(handle)) {
            String internalSessionId = entry.getKey();

            if (internalSessionId.equals(currentSessionId)) {
                throw new IllegalArgumentException(
                        "Use the current logout flow to end this session");
            }

            sessionRepository.deleteById(internalSessionId);
            return true;
        }
    }

    return false;
}
```

This is a synchronous Servlet/repository pattern. `internalSessionId` exists only in server code and is never returned. Before calling the service, the controller obtains the principal from `Authentication` and the current session ID from `request.getSession(false)`. If the handle does not belong to the current principal, return not-found or a uniform response per API policy; never disclose whether the handle exists on another account.

`deleteById` removes the session from the repository. It cannot clear cookies from a remote browser because the server does not control responses to that browser. The old cookie may remain, yet its session ID no longer maps to a valid session. When that browser sends the old cookie, the application treats it as a non-existent session and may issue a new session as configured.

### 7.3. Revoking all other sessions

"Log out of all other devices" must identify the current session internally and preserve it if the user triggers the action from the current session:

```java
public int revokeOtherSessions(
        String principalName,
        String currentSessionId) {

    Map<String, ? extends Session> sessions =
            sessionRepository.findByPrincipalName(principalName);

    int revoked = 0;
    for (String sessionId : sessions.keySet()) {
        if (!sessionId.equals(currentSessionId)) {
            sessionRepository.deleteById(sessionId);
            revoked++;
        }
    }
    return revoked;
}
```

The example only illustrates synchronous behavior and may need to handle expired sessions, repository errors, or races with other requests. Never return the list of deleted session IDs to the client. You can return a total count or success message without disclosing specific device details.

For high-impact actions like revoke-all, requiring recent re-authentication or MFA step-up is appropriate. If the current session must also end, invoke the logout flow after the revocation operation finishes.

## 8. IDOR and server-side authorization

IDOR occurs when an application accepts an object identifier from a client and acts on it without verifying ownership. Renaming the parameter from `sessionId` to `deviceId` does not fix the bug if the backend still uses it to delete any session.

Authorization must be enforced at every layer:

1. The endpoint requires authentication.
2. The principal is obtained from the verified `SecurityContext`.
3. The repository query searches only sessions for that principal.
4. The handle must match a session in that result.
5. The revocation operation uses the internal session ID from the verified entry.
6. If an admin flow exists, specific roles/permissions and auditing are checked separately.

Never write a service like:

```java
// Unsafe: client can specify someone else's session.
sessionRepository.deleteById(request.getSessionId());
```

Even when the endpoint has `@PreAuthorize("isAuthenticated()")`, the snippet above still has an IDOR vulnerability. Authentication only proves the caller is logged in; it does not prove the caller owns the submitted session ID.

For admin endpoints, never reuse self-service logic by accepting an arbitrary `principalName`. Separate an explicitly privileged service method, verify roles such as `SESSION_ADMIN`, enforce tenant bounds, record audit entries, and optionally require an operation reason. Do not allow support roles to view raw tokens or cookies.

## 9. CSRF, re-authentication, and rate limiting

Because session cookies are typically sent automatically by browsers, revocation actions can be triggered by another site without CSRF protection. Keep CSRF enabled for state-changing endpoints in browser/session-based applications.

Additional safeguards:

- Require valid CSRF tokens for `DELETE`, `PATCH`, and `POST`.
- Never mutate state over `GET`.
- Require password re-entry or recent MFA verification for "revoke all", password changes, security email changes, or admin session revocation.
- Rate-limit session management endpoints to mitigate handle probing and bulk logout abuse.
- Do not produce overly detailed response differences between non-existent handles and handles belonging to other users.
- Audit revocation events with actor, timestamp, outcome, and reason, without logging session IDs/cookies.
- Protect endpoints with HTTPS and appropriate cookie flags.

A CSRF token does not replace authorization. A request with a valid CSRF token must still be rejected if the handle does not belong to the current principal.

## 10. Limiting device information disclosed in the API

Design responses following data minimization principles. Example:

```json
{
  "sessions": [
    {
      "handle": "a3a4c8a0-opaque-example",
      "deviceLabel": "Chrome on Windows",
      "createdAt": "2026-11-20T08:30:00Z",
      "lastSeenAt": "2026-11-26T09:15:00Z",
      "current": true
    }
  ]
}
```

The illustrative payload contains no session ID, full IP, raw User-Agent, cookie, internal principal ID, or session attributes. Use coarse labels so users recognize devices; avoid supplying unnecessary technical details.

### 10.1. Never return the full Session object

Never serialize `Session`, `MapSession`, `WebSession`, or `Authentication` directly into JSON responses. These objects can contain session IDs, internal attributes, authentication data, or structures that change across versions. Map to an allowlist DTO like `SessionView`.

Never return `session.getAttributes()` hoping the client will only display a few fields. Returning the entire map can inadvertently expose `SPRING_SECURITY_CONTEXT`, CSRF state, saved requests, or business data.

### 10.2. Timestamp information

`lastSeenAt` can rely on `Session.getLastAccessedTime()`. This is the access timestamp recorded by the repository per its semantics, not necessarily exact to every single request or millisecond. You can display "Recently active" instead of overly granular timestamps if not needed.

Do not confuse a session's `createdAt` with the exact moment the user successfully authenticated. A session may be created prior to login by request caching or CSRF. If login time is needed, store a separate field upon authentication success.

## 11. Managing the principal index and session registry

`FindByIndexNameSessionRepository` supports finding sessions by principal name. `SpringSessionBackedSessionRegistry` can integrate with Spring Security to manage concurrent login limits.

Two purposes must be distinguished:

- **Session inventory:** UI for users to view and revoke their sessions.
- **Concurrent session control:** policy limiting session counts, rejecting new logins, or expiring old sessions.

`maximumSessions(1)` does not automatically create a device UI, decide which information is shown, or solve IDOR bugs on session management endpoints. Conversely, a session inventory page does not automatically limit login counts.

For the principal index to work:

1. Use a suitable indexed repository, such as Redis indexed HTTP session or JDBC indexed repository.
2. Ensure `Authentication.getName()` or the canonical principal resolver returns the exact same value on write and query.
3. If using custom authentication, store the principal name in the session via a mechanism supported by the repository/index resolver.
4. Use an immutable internal user ID if usernames/emails can change.
5. Test multiple sessions for the same principal and sessions created across multiple instances.

Do not assume every repository supports principal indexing. If the implementation only offers basic `SessionRepository`, design a separate registry or switch to an appropriate indexed repository.

## 12. What are the limits of remote session revocation?

When an application calls `SessionRepository.deleteById(sessionId)`, the session is removed from the shared store per the repository's semantics. Subsequent requests carrying the old cookie cannot restore that session. However, there are several limitations:

- Requests that already loaded `SecurityContext` into memory prior to revocation may finish running until request completion.
- An already-committed business transaction is not rolled back merely because the session was deleted.
- Session cookies in a remote browser cannot be deleted immediately by the server if that browser does not send a request receiving cookie-deletion headers.
- Access tokens, refresh tokens, remember-me tokens, or sessions at an identity provider may have separate lifecycles and are not automatically revoked solely by deleting the Spring Session.
- Application-specific authentication caches may hold stale state if not synchronized or invalidated.

Therefore, session revocation revokes session-based credentials. If the user selects "log out everywhere" and the application also issues refresh tokens or remember-me tokens, invoke the corresponding revocation mechanisms as well. For sensitive actions, check account status and token revocation at the primary datastore.

## 13. Do not rely on event listeners as the sole guarantee

Spring Session can emit events such as `SessionDeletedEvent` or `SessionExpiredEvent` depending on repository and configuration. Listeners are helpful for auditing, metrics, or cleaning up secondary data. However, do not rely on a single event listener alone to guarantee instantaneous revocation across all systems.

If durable auditing is needed for revocation operations:

1. Record the revocation request and actor in an audit store with suitable durability.
2. Execute session deletion via the repository.
3. Record success/failure outcomes and correlation IDs.
4. If external systems must be notified, use a durable outbox/queue or an idempotent retry mechanism.
5. Never log session IDs, cookies, CSRF tokens, or serialized attributes in audit events.

If the repository deletes the session successfully while an event listener fails, the revoked session state should not be rolled back. Listeners should be designed so post-processing failures never revive a session.

## 14. Protecting data in audit logs and telemetry

Audit logs should answer who did what, when, and with what outcome, without needing to contain credentials.

Information safe to record:

- Internal user ID or subject protected per logging policy.
- Actor: self-revoking user or authorized administrator.
- Action: revoke one, revoke others, revoke all.
- Timestamp, outcome, reason, and correlation ID.
- A hashed handle or short-lived correlation code if events need linking; avoid logging raw handles if handles can be used to select sessions.

Do not log:

- Session IDs or cookie values.
- `Authorization` headers, access tokens, or refresh tokens.
- CSRF tokens.
- Raw `SecurityContext` or serialized session payloads.
- Raw User-Agent/IP unless purpose, access control, and retention are explicitly defined.

Metrics should use low-cardinality labels such as action, outcome, repository type, and error category. Never use session IDs, device handles, or user IDs as metric labels.

## 15. Security testing for session management endpoints

Tests must verify both permissions and returned data:

| Case | How to test | Expected result |
|---|---|---|
| Anonymous list | Call GET list while unauthenticated | Authentication required |
| User A list | Create sessions for A and call list as A | Returns only A's sessions |
| User B list | Call same endpoint as B | Does not see A's handles or metadata |
| IDOR revoke | B sends A's handle to revoke endpoint | A's session is not deleted; response does not leak ownership |
| Non-existent random handle | Send non-matching handle | Deletes no data and reveals no other sessions |
| Raw session ID injection | Try sending session ID in handle field | Not accepted as a valid handle |
| Revoke another session | A revokes handle belonging to another session of A | Session is deleted; next request of that session must re-authenticate |
| Revoke current | A requests deleting active session | Routes through logout flow or rejects per explicit policy |
| Revoke others | A triggers keep-current-session action | Other sessions are deleted; current session remains valid |
| Missing/invalid CSRF | Send DELETE/PATCH without valid token | Rejected |
| Re-auth/MFA | Revoke all with stale authentication | Step-up required per policy |
| Data minimization | Inspect JSON response | No session ID, cookie, raw UA, IP, or session attributes |
| Output encoding | Set device label containing HTML/script | Rendered as plain text, not executed |
| Rate limiting | Send many requests with random handles | Throttled and safely recorded |
| Multi-instance | Create session on A, list/revoke on B | Same repository and principal index used consistently |
| External tokens | Revoke Spring Session when refresh token exists | Out-of-session tokens handled per dedicated policy |

Integration tests should use real Redis/JDBC or Testcontainers and two application instances. Service unit tests alone are insufficient to verify principal indexing, session deletion, cookies, and shared state. Use test accounts and synthetic data; never test revocations on production sessions.

## 16. Common errors and fixes

| Symptom | Possible cause | Resolution |
|---|---|---|
| User can revoke another user's session | Backend uses client-supplied session ID without principal check | Query by current principal and verify handle belongs to result set |
| API returns session ID | Directly serializing Session or using internal entity as DTO | Create allowlist DTO excluding session ID and credentials |
| Screen displays overly detailed IP/UA | Collecting raw request headers and returning verbatim | Store/display only purposeful coarse metadata |
| Device misidentified | Trusting User-Agent as a hard identifier | Clearly mark it as a suggestive label only; never use for auth |
| CSRF can still trigger revocation | Endpoint uses cookie session without CSRF | Enable CSRF for state-changing actions |
| Revoking current session causes confusing errors | Deleting the session serving the revoke request | Use dedicated logout flow or keep current session per clear semantics |
| Revoke succeeds yet old device keeps cookie | Server cannot clear remote browser cookies | Server-side session is invalid; handle cookie on browser's next request |
| User still accesses via refresh token | Only Spring Session was deleted | Revoke refresh/remember-me/API tokens in their respective systems |
| Session list misses sessions | Principal index not set up or mismatched resolvers | Check canonical principal and indexed repository |
| Audit log leaks credentials | Logging request headers/session IDs or payloads | Redact secrets and log minimal events |
| Event listener failure causes revoke to report failure | Coupling post-processing side effects into revoke outcome | Separate revocation state from post-processing and use outbox if needed |

## 17. Secure implementation workflow

When building multi-login session management, follow this sequence:

1. Use Spring Security to determine the authenticated principal; select a stable canonical user ID.
2. Use a suitable indexed Spring Session repository or a tested custom registry to look up sessions by principal.
3. Generate separate random public handles; keep session IDs on the server and never return them in APIs.
4. Store minimal device metadata: label, creation time, last access, and browser/OS family if genuinely needed.
5. Never store or expose raw cookies, raw User-Agents, full IPs, or detailed fingerprints without a clear purpose.
6. Expose `/api/me/...` endpoints obtaining the principal from `Authentication`, never accepting arbitrary principals from clients.
7. On revocation, find the handle in the current principal's session list and delete using the internal ID.
8. Protect mutations with CSRF, rate limiting, and re-authentication/MFA for high-impact actions.
9. Separate self-service from admin operations; enforce admin permissions and dedicated auditing.
10. Revoke refresh tokens, remember-me tokens, or credentials outside Spring Session if the business requires logging out everywhere.
11. Record credential-free audits; design listeners and post-processing side effects to be retryable.
12. Test IDOR, data minimization, cookies, indexing, revocation, and multiple instances with a real datastore.

Secure session management must protect both operation authorization and displayed information. Using a server-derived principal, querying sessions scoped to that user, keeping session IDs internal, and returning only handles with minimal metadata reduces IDOR and credential leakage risks. Combined with CSRF, step-up authentication, controlled auditing, and multi-instance testing, users can identify and revoke suspicious sessions without turning the device UI into a source of sensitive data disclosure.
