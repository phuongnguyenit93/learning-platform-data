# Sessions by User, Browser, and Device

A user can be logged in simultaneously on a personal computer, phone, tablet, and multiple browsers. Spring Session stores each HTTP session in a shared repository such as Redis or JDBC; Spring Security restores the authenticated identity and applies access policies for each request. To manage multiple logins properly, three perspectives must be distinguished: which user the session belongs to, which browser profile the session is used through, and which device the session is labeled for.

A session ID identifies a specific session, not reliably a physical user or a device. Tabs within the same browser profile typically share cookies and therefore share the same session. Two different browser profiles on the same machine typically have separate cookie jars and can create two independent sessions. One user can have multiple sessions; a single session can also be used across multiple devices if the credential is copied. Therefore, applications must design session listing, limiting, and revocation based on the principal and trusted metadata, rather than inferring the device solely from the session ID.

## 1. Distinguishing user, browser profile, device, and session

Related but distinct concepts:

| Concept | Meaning | Example |
|---|---|---|
| User / principal | Authenticated account identity | Account with internal ID U-1042 |
| Browser profile | Cookie and storage space of a browser profile | Personal Chrome profile, work Firefox profile |
| Device | Physical device or application client | Laptop, phone, tablet |
| Session | A server-stored stateful HTTP context | Login session with its own session ID |
| Session ID | Session-identifying credential sent via cookie/header | SESSION cookie value |
| Device metadata | Descriptive client information attached to a session | Label "Work Laptop", client type "web" |

An account can have multiple session IDs at the same time. Each session typically has its own creation time, last accessed time, timeout, and attributes. A session can exist before login—for example, to store an anonymous shopping cart—so a session is not automatically synonymous with a login session.

A browser profile can open multiple tabs. Tabs with the same origin and the same cookie scope typically send the same session cookie. Opening a new tab does not automatically create an independent session. If the user logs out in one tab, the remaining tabs will typically also lose the session on the next request because the cookie was deleted or the server-side session was invalidated.

The same device using a different profile or a different browser typically has a separate cookie jar, and therefore can have independent sessions. Conversely, if the user copies cookies or shares a profile across multiple devices, the same session ID can be sent from multiple places. A session ID is not hardware proof.

## 2. One user can have multiple login sessions

In the stateful authentication model, Spring Security stores the user's SecurityContext in HttpSession. When the user logs in from a different browser profile, the application typically creates or uses another session, with a different session ID.

Example:

| User | Client | Session ID | Created at |
|---|---|---|---|
| alice | Laptop / Chrome profile A | S-A | 08:10 |
| alice | Phone / mobile app | S-B | 09:25 |
| alice | Laptop / Firefox profile B | S-C | 10:40 |

All three sessions can belong to the same principal alice, yet have independent lifecycles and states. Logging out session S-B does not necessarily terminate S-A or S-C. To log out all devices, the application must find and revoke all sessions of the principal.

A login session is typically created or becomes an authenticated session after authentication succeeds. Spring Security can change the session ID to prevent session fixation. The application needs to let the framework perform the ID rotation and let the client receive the new cookie/header. Do not manually assign the same session ID to multiple devices or derive the ID from the user ID.

## 3. How tabs and browser profiles share sessions

Cookies are managed by the browser according to attributes such as host/domain, path, Secure, and SameSite. Tabs belonging to the same profile share a cookie jar. Therefore, if the SESSION cookie has the same scope, requests from different tabs typically send the same session ID.

| User action | Typical behavior |
|---|---|
| Open another tab in the same profile | Uses the same cookie and current session |
| Open a new window in the same profile | Typically uses the same cookie jar and session |
| Open a private/incognito window | Uses a separate cookie store for the private session |
| Open a different browser | Typically has a separate cookie jar |
| Use a different profile in the same browser | Isolated cookie jar |
| Clear cookies or site data | Client loses the session ID; server-side session may remain until expiration |
| Copy cookie to another client | Can use the same session if the server accepts the ID |

This is common browser behavior, though details depend on the browser, profile, private mode, and cookie configuration. Applications should not rely on tab count to count login sessions.

If the requirement is "only one session per device", clearly define what "device" means in the product. A practical option is for each browser profile or each mobile app installation to have its own device registration ID. This is an application-managed concept; it is not automatically provided by HttpSession.

## 4. Finding all sessions by principal

To list a user's sessions, the repository needs to support lookup by the principal index. Spring Session provides FindByIndexNameSessionRepository and the constant PRINCIPAL_NAME_INDEX_NAME for this purpose.

Query example:

~~~java
Map<String, ? extends Session> findUserSessions(
        FindByIndexNameSessionRepository<? extends Session> repository,
        String principalName) {

    return repository.findByIndexNameAndIndexValue(
            FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
            principalName
    );
}
~~~

The returned Map has the session ID as the key and Session as the value. The application can read the creation time, last accessed time, maximum inactive interval, and stored metadata attributes.

The principal index is typically built from the Authentication information in the session using PrincipalNameIndexResolver or the repository's corresponding resolver. In a standard configuration, the principal name corresponds to Authentication.getName(). If the application uses a custom principal, usernames can change, or multiple tenants can share the same username, a stable and unique identifier must be defined.

Do not use a display name or mutable email as a long-term management key if the system has an immutable user ID. You can customize IndexResolver to index by the canonical identifier, but ensure all instances use the same rule and existing stored data is compatible.

## 5. Configuring a shared SessionRegistry across multiple instances

Spring Security has SessionRegistry to support session management and concurrent login control. The default SessionRegistryImpl stores information in a single JVM's memory. In a multi-instance deployment, node A's local registry does not automatically know about sessions created only on node B.

Spring Session provides SpringSessionBackedSessionRegistry backed by FindByIndexNameSessionRepository. As a result, looking up sessions by principal relies on the shared repository rather than a list that exists only in a single JVM.

Bean configuration example:

~~~java
@Bean
SpringSessionBackedSessionRegistry<? extends Session> sessionRegistry(
        FindByIndexNameSessionRepository<? extends Session> sessionRepository) {
    return new SpringSessionBackedSessionRegistry<>(sessionRepository);
}
~~~

Then use the registry in the Spring Security configuration:

~~~java
@Bean
SecurityFilterChain securityFilterChain(
        HttpSecurity http,
        SessionRegistry sessionRegistry) throws Exception {

    return http
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated()
        )
        .sessionManagement(session -> session
            .maximumSessions(3)
            .sessionRegistry(sessionRegistry)
        )
        .formLogin(Customizer.withDefaults())
        .build();
}
~~~

The example illustrates limiting to three concurrent sessions per principal. Verify that the repository in use implements FindByIndexNameSessionRepository and that the principal index is actually updated when Authentication is saved. Not every SessionRepository implementation supports querying by principal.

If using local SessionRegistryImpl, consider HttpSessionEventPublisher so the registry knows when a session is destroyed and removes the corresponding entry. When using SpringSessionBackedSessionRegistry, state is read from the repository; follow the integration documentation of your Spring Session/Spring Security version rather than mechanically copying local registry event configuration.

## 6. Policies when login limits are exceeded

Spring Security allows limiting concurrent sessions via maximumSessions. When the limit is reached, the application must decide whether to reject the new login or allow it and expire the old session.

Example allowing a new login and marking the old session as expired:

~~~java
http.sessionManagement(session -> session
    .maximumSessions(2)
    .maxSessionsPreventsLogin(false)
);
~~~

Example rejecting a new login when the session limit is reached:

~~~java
http.sessionManagement(session -> session
    .maximumSessions(2)
    .maxSessionsPreventsLogin(true)
);
~~~

The product semantics must be clearly explained:

| Policy | When session limit is reached | Experience |
|---|---|---|
| Allow new login | Older session may be marked expired per registry strategy | New device gets in; old device is prompted to re-authenticate on the next request |
| Prevent new login | New authentication is rejected | User must log out an older session first |
| Unlimited | No concurrency limit applied | Convenient, but requires separate revocation and monitoring policies |

When using session limits, configure a compatible SessionRegistry and test behavior when requests are handled across multiple instances. Do not assume that configuring maximumSessions with an in-memory registry will automatically enforce a cluster-wide limit.

If a friendly message such as "You are already logged in on three devices" is needed, handle the limit-exceeded outcome with an appropriate authentication failure/expired strategy. Do not expose session IDs or sensitive data in messages.

## 7. Attaching browser and device metadata to a session

Spring Session does not automatically determine client hardware. The application can store descriptive client metadata in the session after a successful login, for example:

- Client type: web, Android, iOS, or desktop.
- User-defined label: "Company Laptop", "Personal Phone".
- Session registration timestamp.
- Summarized User-Agent parsed into browser/OS family.
- Approximate region information if the product truly requires it and has a dedicated policy.

Example of storing metadata:

~~~java
public void attachClientMetadata(
        HttpSession session,
        String clientType,
        String deviceLabel,
        String userAgentSummary) {

    session.setAttribute("client.type", clientType);
    session.setAttribute("client.label", sanitizeLabel(deviceLabel));
    session.setAttribute("client.userAgent", userAgentSummary);
    session.setAttribute("client.registeredAt", Instant.now());
}
~~~

Invoke this logic after successful authentication or in an appropriate authentication success handler. If Spring Security rotates the session ID on login, check whether metadata is preserved across the configured session fixation strategy. Do not assume all custom attributes are always carried over under every strategy.

Client-supplied device labels are purely descriptive for user recognition; enforce length limits, strip control characters, and never use them as a basis for authorization. User-Agent can be spoofed or change when a browser updates. Do not treat it as a unique device identifier.

## 8. Device registration ID and limitations of fingerprinting

If the product needs to recognize an application installation or browser profile across multiple logins, a separate device registration record can be created. The record can have a server-issued random ID, stored on the client in an appropriate store and linked to the account after authentication.

Example model:

    User account
       |
       +-- Device registration D-01
       |       |
       |       +-- Session S-101
       |       +-- Session S-102 (if policy allows)
       |
       +-- Device registration D-02
               |
               +-- Session S-201

A device registration identifier differs from a session ID:

- A device registration can persist across multiple login sessions.
- A session ID typically changes on logout, expiration, or session fixation protection.
- One device registration may have multiple sessions depending on policy.
- Deleting a device registration can trigger revocation of all linked sessions.

Do not build invasive fingerprints from canvas, fonts, plugins, screen resolution, or hardware characteristics to identify devices. Fingerprints can be inaccurate, volatile, hard to explain, and impact privacy. If device registration is needed, use a random ID with a clear purpose, inform the user, and allow them to remove registered devices.

Do not use a device ID as the sole credential for authentication. Users may copy or lose a device; authentication still needs to rely on an appropriate login/token mechanism.

## 9. Displaying the list of logged-in sessions and devices

A "Logged-in Devices" page typically needs to display human-readable information instead of raw session IDs:

| Display field | Appropriate source |
|---|---|
| Device name | User-defined metadata or device registration |
| Client type | Application metadata |
| Browser/OS | High-level parsed User-Agent |
| Logged in at | Session or device registration creation time |
| Last activity | Session.getLastAccessedTime() |
| Expires after | Session.getMaxInactiveInterval() combined with last access |
| Current session | Comparing the current session ID with IDs in the result |
| Action | Log out this session or revoke another session |

Example service producing display data from the repository:

~~~java
Map<String, ? extends Session> sessions =
        sessionRepository.findByIndexNameAndIndexValue(
                FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
                principalName
        );

List<SessionSummary> summaries = sessions.values().stream()
        .map(session -> new SessionSummary(
                session.getId(),
                session.getCreationTime(),
                session.getLastAccessedTime(),
                session.getMaxInactiveInterval(),
                session.getAttribute("client.label"),
                session.getAttribute("client.type")
        ))
        .toList();
~~~

This is illustrative code; SessionSummary should be defined per the application and should not return the full session ID to the UI unless necessary. For logging out a specific session, the server must verify that the session belongs to the current principal before deleting it.

If the repository returns multiple sessions, the order may not match login order. Sort by lastAccessedTime or creationTime in the service. Expired sessions or stale index data must be handled according to the repository's semantics.

## 10. Logging out a single session, a device, or all devices

These three actions are distinct:

- Log out current session: invalidate the HttpSession attached to the current request.
- Log out another session: delete a specific session ID after verifying ownership.
- Log out all devices: find all sessions of the principal or device registrations and revoke them.

Example revoking a specific session after verifying it belongs to the principal:

~~~java
public void revokeSession(
        String principalName,
        String targetSessionId) {

    Map<String, ? extends Session> sessions =
            sessionRepository.findByIndexNameAndIndexValue(
                    FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
                    principalName
            );

    if (sessions.containsKey(targetSessionId)) {
        sessionRepository.deleteById(targetSessionId);
    }
}
~~~

Example revoking all sessions of a principal:

~~~java
public void revokeAllSessions(String principalName) {
    Map<String, ? extends Session> sessions =
            sessionRepository.findByIndexNameAndIndexValue(
                    FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
                    principalName
            );

    for (String sessionId : sessions.keySet()) {
        sessionRepository.deleteById(sessionId);
    }
}
~~~

These examples must be called from a service with authorization checks. Never accept an arbitrary principalName from a request body to delete someone else's sessions; obtain the current principal from SecurityContext or verify administrative privileges. Never allow a user to pass an arbitrary session ID and delete it without an ownership check.

For logging out the current session, use Spring Security's logout flow and invalidateHttpSession as configured. Clearing the cookie only cleans up the client-side credential; the repository must delete the server-side session for true revocation.

## 11. Logging out by device registration

If the application has a dedicated device registration table, sessions can be linked to a device ID. When the user chooses "Log out this device", the service finds all sessions attached to the device registration and deletes them. When choosing "Remove device", the service can mark the registration as revoked and then revoke the associated sessions.

Suggested data model:

| Table/collection | Fields | Purpose |
|---|---|---|
| UserDevice | deviceId, userId, label, clientType, createdAt, revokedAt | List of registered clients |
| DeviceSessionLink (if needed) | deviceId, sessionId, createdAt | Links devices to individual sessions |
| Spring Session repository | session ID, principal index, attributes | HTTP session state |

A separate link table is not strictly necessary if session metadata is sufficient. However, if a device registration must persist across multiple logins and requires a revoked status independent of sessions, a separate domain record is clearer.

When removing a device, do not just delete the record while leaving active sessions untouched. Mark it revoked first, block new session creation from that device per policy, and then revoke existing sessions. If a request is already in flight, it may have loaded the session before revocation; for sensitive operations, check device/account status at critical authorization points.

## 12. Concurrent session management and account-level limits

Limiting sessions per principal is useful when the product requires "at most N logged-in devices". Spring Security's maximumSessions typically limits the number of sessions for a principal. However, "session count" and "device count" are not always identical.

For example, a browser profile may create multiple sessions across logins, while a device registration may be linked to multiple sessions. If the requirement is at most three browser profiles, a session limit may be an approximation rather than an exact guarantee. If the requirement is that one device registration has only one active session, check the device ID and revoke older sessions via business logic.

Some patterns:

| Requirement | Implementation approach |
|---|---|
| Max 3 sessions for an account | Spring Security maximumSessions + shared SessionRegistry |
| Single session for an account | maximumSessions(1), decide whether to reject new login or expire old session |
| Max 1 session per device registration | Find sessions by principal and device ID, revoke old session |
| Log out all devices | Find all sessions by principal and delete them |
| Display device list only | Principal index + sanitized metadata |
| Revoke when account is locked | Mark account disabled/revoked and delete sessions; check account status per policy |

Do not use an IP address as a device ID or limiting key. Users can switch networks, use VPNs, go through NAT, or use mobile networks; multiple people can also share a single IP.

## 13. Handling race conditions during concurrent logins

Two logins for the same account can occur almost simultaneously on two instances. Both requests may query the current session count before the new session is saved, and both conclude there is still room. If the limit is two, the result may temporarily exceed the limit.

A shared SessionRegistry lets nodes see the same data, but it does not automatically turn the "count then create session" sequence into an atomic transaction across every repository. Exact behavior depends on Spring Security, the repository, and how sessions are saved.

If the limit is a strict security or licensing requirement:

- Test two or more parallel logins across different instances.
- Use a per-account synchronization/claim mechanism if the repository does not guarantee atomic operations.
- Use a database constraint or distributed coordination suited to your infrastructure if appropriate.
- After successful authentication, confirm the session is indexed by principal.
- Have a reconciliation job to detect limit overruns and apply the policy.
- Clearly define eviction priority when revoking sessions: oldest session, least recently active, or user-selected.

Do not use SessionRegistry as a distributed lock unless the implementation explicitly guarantees those semantics. The registry is designed for lookup and concurrency control support; do not assume every operation is an atomic transaction across nodes.

## 14. Expiration, last access, and stale session data

Each session has its own timeout. A user can have multiple sessions with different access times and expiration deadlines. One active session does not extend all other sessions of the same user.

The device list should display lastAccessedTime and an appropriate status, but it is important to understand when the repository updates this timestamp. A session may expire on the server before the browser deletes the cookie. A lingering cookie does not revive an expired session.

Repository indexes also need to be handled according to the implementation's mechanism. Redis, JDBC, and other repositories differ in how they clean up expired sessions and emit events. If the device page requires accurate data, verify that the session still exists and has not expired before displaying it or allowing revocation.

Do not store the device registry solely inside the session if the product needs the device list to survive session expiration. Metadata inside a session disappears with the session; device records need their own lifecycle.

## 15. Security and privacy of the session list

The session management page is a sensitive feature because it allows viewing and revoking active credentials.

Principles:

- Only authenticated users may view their own sessions.
- Administrative accounts may only view others' sessions under explicit permissions and clear purpose.
- Do not return the full session ID to the UI unless necessary.
- Do not log cookies, session IDs, or raw authorization headers.
- Do not treat User-Agent, IP, or device labels as proof of authentication.
- Limit device-identifying data and retention periods according to privacy policies.
- Protect revoke endpoints with CSRF when using cookie-based sessions.
- Verify session ownership before deletion.
- When an account is locked or suspected of compromise, allow requiring revocation of all sessions.
- Record audit events for revocation actions while avoiding logging raw credentials.

IP addresses can be useful for unusual login alerts, but should not be used as a permanent device identifier. If storing IPs, define retention limits, purpose, and data access rules.

## 16. Testing multiple sessions across browsers and instances

A good test suite needs to simulate multiple independent cookie jars. Using the same cookie jar for every request only tests a single session; it does not prove multiple login management works.

Scenarios to test:

1. Log in as alice in browser profile A and record session A.
2. Log in as alice in browser profile B with a separate cookie jar and verify session B differs from session A.
3. Open two tabs in profile A and verify both use the same session A.
4. Log in with the same principal from a mobile client and verify the third session is found by principal.
5. Query the principal index and verify the list contains the active sessions.
6. Verify device label/type metadata displays correctly without exposing the session ID.
7. Log out session B and verify A and C remain active.
8. Log out all sessions of alice and verify the revoked IDs no longer restore Authentication.
9. Test maximumSessions when the limit is reached under both policies.
10. Send two concurrent logins across two instances to detect limit overruns.
11. Verify session ID rotation after login and confirm the browser uses the new cookie.
12. Let a session expire and verify the device list no longer treats it as active.
13. Attempt to revoke another user's session and verify the request is rejected due to the ownership check.
14. Verify session registry behavior when an instance restarts or another node handles requests.
15. Verify logs/audits do not contain session IDs or credentials.

With Spring Security, MockMvc and separate session/cookie requests can be used to test the filter chain. With Redis/JDBC, integration tests using a real repository or compatible environment are needed. For browser profiles, use two independent cookie jars in the test client or two browser contexts. For multiple instances, route requests to nodes A and B to verify the shared registry and repository.

## 17. Diagnosing common issues

| Symptom | Possible cause | What to check |
|---|---|---|
| Two tabs in the same browser are counted as two devices | Counting tabs or unintentionally creating new sessions | Check the cookie jar and session-creating endpoints |
| Two browser profiles share one session | Cookie was shared/copied or domain/path scope is too broad | Check browser storage and cookie attributes |
| A user logs in on node A but does not appear on node B | Local registry or unshared repository/index | Check SpringSessionBackedSessionRegistry and principal index |
| Session does not appear in principal list | Authentication not saved or resolver does not extract principal | Check SecurityContext and IndexResolver |
| Logging out one device logs out all devices | Service deletes by principal instead of session ID | Check target session ownership and deleteById |
| Logging out all leaves one session active | Concurrent login or new session created during revocation | Check race conditions and account-level revocation |
| Session limit exceeded | Unshared registry or non-atomic check/create | Test concurrency across nodes |
| Device displays wrong name | Trusting User-Agent or client label as a hard identifier | Use device registration ID and let users rename labels |
| Expired session still shows in UI | Index/metadata not reconciled | Verify repository and timeout before displaying |

When investigating, separate four questions: is the principal identified correctly; does the repository find all sessions; is client metadata trusted only at a descriptive level; does the revoke operation verify ownership and delete the right session.

## 18. Workflow for designing device management

When building a "Login Sessions" page, follow this sequence:

1. Choose an immutable and unique principal identifier.
2. Confirm the repository implements FindByIndexNameSessionRepository and the principal index is updated.
3. Use SpringSessionBackedSessionRegistry if shared concurrency control across multiple instances is needed.
4. Decide whether the product counts sessions, browser profiles, or device registrations.
5. Store minimal metadata after successful login.
6. List sessions by principal and build a display DTO with sensitive credentials stripped.
7. Build an endpoint to revoke a single session with an ownership check.
8. Build an endpoint to revoke all sessions and handle concurrent logins.
9. If long-term device management is needed, store device registrations separately from HttpSession.
10. Test independent cookie jars, multiple tabs, multiple instances, session fixation, expiration, and logout.
11. Monitor session count per principal, index errors, revocation counts, and rejected logins.
12. Define policies for password changes, account locks, or unusual login detection.

If only limiting login counts is needed, Spring Security concurrency control may suffice. If a persistent device list, user labels, per-device revocation, or login alerts are needed, maintain a dedicated device registration model and use Spring Session as the session state storage layer.

## Conclusion

Sessions by user are identified via the principal index; sessions by browser profile depend on the cookie jar; and sessions by device require application-managed metadata or device registrations. A single user can have multiple session IDs, multiple tabs in the same profile typically share a session, and a session ID is not a hardware identifier. Use FindByIndexNameSessionRepository to look up sessions by principal, SpringSessionBackedSessionRegistry for multi-instance concurrency control, verify ownership before revoking, and separate device registrations from sessions when long-term device management is required. Test multiple cookie jars, session fixation, individual/full logout, and concurrent logins to ensure correct behavior in a distributed environment.
