# Sensitive Data, Retention Duration, and Revocation Responsibilities

Spring Session enables Servlet applications to store sessions in a shared data store such as Redis or JDBC. The browser keeps a cookie containing the session ID; session attributes are stored server-side and restored when a request carrying a valid cookie arrives. This structure supports multiple instances serving the same user, but does not automatically decide which data should be stored, how long it is kept, or who is responsible for revoking sessions.

A session can still contain sensitive information even when that data is not inside the cookie. Anyone with read access to Redis, the database, backups, or heap dumps can access that data. Therefore, session design requires a clear data policy, explicit lifetimes, and revocation workflows when a user logs out, an account is locked, or access permissions change.

## 1. Determining what data is allowed in the session

Sessions are suited to holding a small amount of temporary state required across consecutive requests, such as a cart ID, UI choices, multi-step workflow state, or framework-managed authentication details. Before adding an attribute, answer three questions:

1. Does the next request genuinely need this value?
2. Can a short reference ID be stored instead, reading data from the business service when needed?
3. If the session is read without authorization, copied, or lives longer than intended, what is the impact?

A practical classification:

| Data type | Example | Handling in session |
|---|---|---|
| Temporary UI state | Language, active tab, search filters | Can be stored if small and bounded in lifetime |
| Business reference IDs | `cartId`, `draftId`, `workflowId` | Generally suitable; verify ownership on every use |
| User identifiers | Principal name or user ID | Store only when needed; avoid using as a substitute for authentication and authorization |
| Personal data | Email, phone number, address | Minimize; prefer looking up from a service with access control and auditing |
| Authentication secrets | Passwords, OTP codes, refresh tokens, API keys | Do not store directly in the session without a specialized security design; never store plaintext passwords |
| Sensitive payment data | Full card numbers, CVV codes, payment auth payloads | Do not store in the session; use a payment provider and reference tokens as they require |
| Large data or complex domain objects | Full shopping cart, ORM entities, large query results | Avoid; store in the business store and keep a reference ID in the session |

Do not treat Redis or JDBC as an unconditionally safe zone. Session stores can still be accessed via operational accounts, misconfigured permissions, backups, diagnostic logs, monitoring tools, or server compromises. Sensitive server-side data still requires read access restrictions, transport encryption, storage protection, and minimal retention time.

## 2. Applying data minimization principles

Store only attributes genuinely needed to handle the next request. If a page needs to display a name and avatar, keep the user ID in the authentication context and fetch display information from the profile service. Avoid copying entire personal profiles into the session because data can go stale and creates an extra place to erase when a user updates or requests deletion of their data.

The example below stores a shopping cart reference ID and uses a business service to load the data. The service must still verify that the cart belongs to the current user:

```java
@PostMapping("/cart/select")
public String selectCart(HttpServletRequest request,
                         @RequestParam String cartId) {
    HttpSession session = request.getSession(true);
    session.setAttribute("cartId", cartId);
    return "redirect:/cart";
}

@GetMapping("/cart")
public CartView viewCart(HttpServletRequest request,
                         Authentication authentication) {
    HttpSession session = request.getSession(false);
    if (session == null) {
        throw new ResponseStatusException(HttpStatus.NOT_FOUND);
    }

    String cartId = (String) session.getAttribute("cartId");
    if (cartId == null) {
        throw new ResponseStatusException(HttpStatus.NOT_FOUND);
    }

    return cartService.loadForUser(cartId, authentication.getName());
}
```

This example only illustrates storing a reference ID. In a real application, validate data types, handle expired sessions, and return appropriate status codes. Never trust `cartId` merely because it is in the session: session data is application-managed state, while resource access rights must be verified at the business layer.

Do not store passwords, OTPs, account recovery answers, private keys, API keys, or payment card data in the session. For access tokens or refresh tokens, consider dedicated token storage and revocation mechanisms, short lifetimes, least-privilege scopes, and key protection. Putting a secret into Redis does not automatically make it secure.

## 3. Protecting the session store and data paths

Because sessions hold state capable of representing a logged-in user, the session store must be treated as a critical security component.

**With Redis:**

- Allow connections only from authorized applications and operational components; place Redis in a private network and never expose its port directly to the Internet.
- Enable authentication and ACLs following least-privilege principles; separate read/write permissions and environments where infrastructure supports it.
- Use TLS for connections across untrusted networks and configure certificates properly.
- Apply encryption at rest and backup encryption policies according to your environment's standards.
- Monitor capacity, evictions, connection errors, latency, and session counts. Eviction policies must not inadvertently drop active sessions at scale.
- Use appropriate namespaces to isolate applications or environments; do not treat namespaces as an access control substitute for ACLs.

**With JDBC:**

- Use a dedicated database account for the application, granting only required permissions on Spring Session tables.
- Protect database connections with TLS where appropriate; protect credentials in a secret manager or platform secret management mechanism.
- Apply controlled schemas and migrations; restrict direct access by operational users.
- Include session tables and backups in the organization's backup, retention, recovery, and data deletion policies.
- Monitor table size, indexes, slow queries, and expired-session cleanup jobs.

With either store, never log session IDs or full session attributes. When diagnostics are needed, log a request correlation ID, instance name, timestamp, cookie name, and session presence status. If session ID correlation is required, use a masked value or controlled hash; never paste real cookies into tickets, chat, or analytics systems.

## 4. Distinguishing inactivity timeout from absolute lifetime

Spring Session configures the maximum session inactivity duration via `maxInactiveInterval`. When a session goes unused for the configured duration, the repository treats it as expired. This is usually a **sliding expiration** policy: valid activity can refresh the last access timestamp and remaining lifetime.

Example Servlet configuration:

```java
@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1200)
public class SessionConfiguration {
}
```

In this example, the maximum inactivity duration is 1,200 seconds, or 20 minutes. A similar configuration can be used with the JDBC repository via its corresponding annotation. The exact value should be based on sensitivity, typical user interaction duration, and the application's re-authentication requirements.

Inactivity timeout does not mean **absolute lifetime**. If a user continuously sends requests, a session with sliding expiration can remain alive far longer than 20 minutes. For sensitive areas such as administration, security settings changes, or transaction confirmation, you may need to cap the maximum age since login even while the session stays active. Absolute policies must be enforced using application logic or appropriate Spring Security rules, such as storing the most recent authentication timestamp and requiring re-authentication when exceeded.

Illustrative example checking authentication timestamp:

```java
private static final String AUTHENTICATED_AT = "authenticatedAt";
private static final long MAX_AUTH_AGE_SECONDS = 8 * 60 * 60;

public boolean authenticationTooOld(HttpSession session) {
    Object value = session.getAttribute(AUTHENTICATED_AT);
    if (!(value instanceof Instant authenticatedAt)) {
        return true;
    }

    return Duration.between(authenticatedAt, Instant.now()).getSeconds()
            > MAX_AUTH_AGE_SECONDS;
}
```

This snippet illustrates an authentication-age policy; production code must handle timezones/clocks, update the timestamp at the exact point of authentication, manage concurrency, and route users through a secure re-authentication flow. With Spring Security, prefer integrating this rule into existing authentication and authorization mechanisms rather than building a custom login mechanism in controllers.

Browser cookies have their own lifetime. A session cookie may be a browser session cookie or have `Max-Age`/`Expires`; this attribute does not determine the TTL of the record in Redis/JDBC. If the cookie remains after the server-side session expires, that session ID cannot restore old data. If the browser deletes the cookie, the server-side record is not necessarily deleted immediately either. Therefore, design both sides while always relying on server-side session lifetime and state to decide access.

## 5. Building a retention policy for sessions

Retention defines how long data is permitted to exist and how it is deleted once it no longer serves a purpose. A practical policy should answer:

- Which types of sessions are created and for what purpose?
- What is the maximum inactivity duration?
- Is an absolute age limit or re-authentication requirement needed?
- When is a session revoked immediately?
- Does the repository remove expired data via TTL, a cleanup job, or another mechanism?
- How long do backups, data exports, logs, and recovery environments retain data?
- Who is responsible for monitoring and verifying that the policy remains in effect?

Reference policy matrix example:

| Scenario | Reference policy | Rationale |
|---|---|---|
| General content browsing session | Short inactivity TTL matching usage cycle | Limits how long a session ID remains valid |
| Area with personal data or sensitive actions | Shorter TTL and possible re-authentication based on auth age | Limits exposure if a device is left unattended |
| Administrative session | Short TTL, absolute auth age, MFA or step-up auth for critical actions | Elevated privileges amplify the impact of a hijacked session |
| Multi-step workflow | Keep temporary state for the required work window; delete on completion or cancellation | Avoids retaining draft data too long |
| Logged-out or revoked session | Invalidate immediately in repository and delete matching cookie | Prevents reuse of old session IDs |

Intervals in the matrix must be chosen by the organization based on risk and business requirements; these are not mandatory defaults for every application. Do not use sessions to store profiles, orders, or business data requiring long-term retention. Such data belongs in a business store with its own retention policy.

TTL is a repository expiration mechanism, not a guarantee that every byte instantly vanishes from every copy. Redis can expire keys according to Redis mechanics; JDBC may require a cleanup task to delete expired rows. Actual cleanup timing depends on the repository, configuration, and system load. Backups, snapshots, logs, or exports have their own lifecycles and must be managed accordingly.

## 6. Revoking sessions in business scenarios

Revocation makes a session ID no longer accepted for accessing a session. Events that commonly require revocation include:

- The user explicitly logs out.
- The account is locked, disabled, or deleted.
- The password is changed or there are signs of account compromise.
- Permissions or roles change, rendering the current session inappropriate.
- An administrator terminates a suspicious session.
- A session ID exposure or device loss is detected.
- The session reaches its absolute age or violates a security policy.

With the Servlet API, `HttpSession.invalidate()` invalidates the current session:

```java
@PostMapping("/logout")
public String logout(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    if (session != null) {
        session.invalidate();
    }
    return "redirect:/login?logout";
}
```

If the application uses Spring Security, use Spring Security's logout flow to clear `SecurityContext`, invoke configured `LogoutHandler` instances, and handle sessions/cookies consistently. Do not merely delete the cookie in the browser: an old copy of the cookie remains usable if the server-side session has not been invalidated.

After changing a password, locking an account, or revoking permissions, ending only the current session may be insufficient because the user may be logged in across multiple devices. The application needs a policy to terminate all sessions associated with the principal. Spring Session provides `FindByIndexNameSessionRepository` for repositories supporting session lookup by principal name. The following example illustrates deleting indexed sessions for a user:

```java
@Service
public class UserSessionRevocationService {

    private final FindByIndexNameSessionRepository<? extends Session> repository;

    public UserSessionRevocationService(
            FindByIndexNameSessionRepository<? extends Session> repository) {
        this.repository = repository;
    }

    public void revokeAllSessions(String principalName) {
        repository.findByPrincipalName(principalName)
                .values()
                .forEach(session -> repository.deleteById(session.getId()));
    }
}
```

Principal lookup capability depends on the repository and integration setup so that principals are indexed. Verify that your repository supports this feature, configure the index properly, and test against a real data store. Without a principal index, build an appropriate session-tracking mechanism; you cannot assume knowing only a user ID automatically finds every session ID.

When calling `revokeAllSessions`, execute it after verifying the caller's identity and authority. For a compromised account, tokens or credentials outside Spring Session may also need revocation, because deleting a session does not automatically revoke standalone access tokens, API keys, or cookies from another system.

## 7. Handling sessions in concurrent use

In a multi-instance environment, two requests can use the same session simultaneously. For example, request A is processing a profile update while request B logs out or an administrator revokes the session. Deleting the record in the repository does not automatically halt code already executing in request A. If request A continues writing the session after revocation, the outcome depends on the repository, flush mode, and operation ordering.

Therefore, for sensitive operations, verify authentication state and permissions close to the point of executing business logic. Do not rely on a single session check at the start of a request for a long-running task. You may need to check account status or session revocation in the service layer right before writing critical data. For strict revocation requirements, design a version/revocation marker or centralized re-validation mechanism, then test scenarios with in-flight requests and newly arriving requests.

Example scenario to test:

1. Instance A receives a request to update sensitive information with a valid session ID.
2. Instance B processes a password change request and deletes all sessions for the user.
3. The older request on A proceeds to the data write step.
4. A new request carrying the old cookie arrives at B.

Expected outcomes should be defined by risk level: the new request must be rejected after the session is revoked; the older request must re-check status prior to the sensitive operation or be aborted per policy. Tests must use a shared repository and multiple instances/contexts to expose race conditions; testing only with an in-memory `MockHttpSession` is insufficient.

## 8. Session events and handling responsibilities

Spring Session provides lifecycle events such as `SessionCreatedEvent`, `SessionDeletedEvent`, and `SessionExpiredEvent`. Applications can listen to them to update metrics, clean up auxiliary resources, or record security activity:

```java
@Component
public class SessionEventsListener {

    @EventListener
    public void onCreated(SessionCreatedEvent event) {
        // Increment created-session metric; do not log session IDs or sensitive attributes.
    }

    @EventListener
    public void onDeleted(SessionDeletedEvent event) {
        // Clean up related auxiliary data if business rules require.
    }

    @EventListener
    public void onExpired(SessionExpiredEvent event) {
        // Record expired session and handle auxiliary resources.
    }
}
```

Events and delivery timing depend on the repository. For example, detecting expired Redis keys relates to keyspace notifications; deleting expired JDBC rows relates to cleanup tasks. Do not treat event listeners as the sole mechanism guaranteeing revocation or as a complete audit ledger. Events can arrive late, be unavailable in some situations, or be reprocessed depending on operational mechanics. Handlers should be idempotent, include error metrics, and avoid blocking main requests on unnecessary auxiliary work.

Revocation decisions must take place in explicit business flows, such as logout handlers, account-locking flows, or session management services. Event listeners are useful for synchronizing downstream cleanup afterward, but do not replace deleting the session in the repository.

## 9. Cleaning up expired data and managing copies

Logical expiration and physical deletion can occur at different times. A repository may reject restoring an expired session before its record is purged from a table or memory. Therefore, distinguish:

- **Invalidation:** the session ID is no longer accepted to restore a session.
- **Repository cleanup:** records and attributes are deleted from Redis or JDBC tables.
- **Copy deletion:** data in backups, snapshots, exports, logs, and recovery environments ages out according to their respective retention policies.

With Redis, inspect session key TTLs, persistence/backup policies, access permissions, and expiration notification settings if the application relies on events. With JDBC, inspect the cleanup mechanism, schedule, indexes, count of remaining expired rows, and delete permissions of the application account. Avoid running manual delete commands against production stores without verifying exact namespace, schema, and filter conditions.

If the organization must delete data upon user request or internal policy, identify which data actually lives in the session, which data is replicated to other systems, and which backup schedules still hold older copies. Sessions are usually temporary data; profiles and business transactions must follow separate retention workflows. Never promise that deleting a session equates to deleting all related user data across every system.

## 10. Testing retention and revocation policies

Tests should exist at both the application layer and repository integration layer:

| Test | How to execute | Result to confirm |
|---|---|---|
| Inactivity TTL | Create a session, send no requests for longer than TTL | Old session is not restored |
| Sliding expiration | Create a session, send a valid request before TTL expires | Inactivity deadline is updated per repository config |
| Absolute age | Send requests continuously past maximum authentication age | User must re-authenticate per policy |
| Logout | Log out and resend the old cookie | Old session is no longer restored |
| Revoke all sessions | Log in with the same account on two clients, then revoke by principal | Neither session ID can access anymore |
| Account lock / password change | Change account state and attempt a request from an old session | Request is rejected per policy |
| Concurrent requests | One request runs while another revokes the session | Behavior is controlled; sensitive actions violating policy are disallowed |
| Data cleanup | Wait for cleanup or run cleanup procedure in test environment | Expired records are purged per configured mechanism |
| Cross-instance failover | Create session on A, read on B, revoke on A, retry on B | Shared state and revocation remain consistent |

An HTTP-level logout test can capture the cookie from a session-creating response, send a logout request, and then resend the old cookie. The test must confirm the endpoint is protected and the real session repository is used; merely checking a cookie-clearing response does not prove the server-side record was revoked.

For TTLs, avoid long `Thread.sleep` calls and millisecond-exact cleanup assumptions. Use short TTLs in a test profile, bounded conditional waits, or fake clocks if supported by the components. Integration tests should use a dedicated test Redis/database, an isolated namespace, and clean up data after tests.

## 11. Separating operational responsibilities

A session policy is only effective when clear owners maintain it:

- **Application development team** defines which attributes are stored, prohibited sensitive data types, TTL, authentication age, logout flows, and revocation triggers.
- **Platform/operations team** secures Redis or the database, configures networking, ACLs, TLS, backups, cleanup, capacity monitoring, and error alerts.
- **Security and data governance team** defines data classification, retention durations, audit requirements, incident response, and deletion request workflows per organizational policy.
- **Operations support team** accesses session data only when authorized and through audited procedures; never ask users to send cookies or session IDs over support channels.

In production, maintain dashboards or alerts for active session count, creation/expiration rates, repository read/write errors, revocation failure rates, Redis/JDBC latency, and lingering expired records. Metrics should be aggregated; never attach personal data or session IDs as labels, as doing so leaks information and causes massive cardinality.

## 12. Pre-production checklist

- [ ] Every session attribute has a specific purpose and is minimized.
- [ ] Passwords, OTPs, API keys, private keys, or sensitive payment data are never stored in the session.
- [ ] Reference IDs undergo ownership checks in the business layer.
- [ ] Redis/JDBC is protected with least-privilege permissions, appropriate network isolation, and TLS where needed.
- [ ] Session ID cookies configure `HttpOnly`, `Secure`, and `SameSite` appropriately; the application uses HTTPS.
- [ ] Inactivity TTL is configured and absolute session age requirements are evaluated.
- [ ] Logout invalidates the server-side session and clears the cookie with matching attributes.
- [ ] Processes exist to revoke all sessions on account lock, password change, or security incidents.
- [ ] Multi-instance, concurrent requests, TTL, logout, and cleanup are tested.
- [ ] Logs, metrics, backups, and exports do not expose session IDs or retain data beyond policy.
- [ ] Clear owners exist for retention, cleanup, and incident response policies.

Spring Session provides the mechanism for shared session storage and restoration. Responsibility for data protection remains with application design and operational processes: store only necessary state, bound lifetimes, revoke server-side sessions on security events, and govern copies of data as well. A clear policy ensures sessions serve their intended temporary purpose without turning into uncontrolled long-term storage.
