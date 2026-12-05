# Designing Session State for Idempotent Termination

Spring Session saves and restores Servlet sessions via a shared `SessionRepository` such as Redis or JDBC. When a user logs out, a session expires, or an administrator revokes a session, multiple requests and multiple instances may participate in handling it. A request may be re-sent, a browser may retry, an event may arrive late, or a worker may rerun after an error. Therefore, session termination logic must be designed so that performing an operation multiple times still leads to the same final outcome.

That property is **idempotency** (safe repeated execution). For session termination, the requirement is typically: after the first execution, the session ID can no longer restore the session; subsequent calls do not recreate the session, do not corrupt security state, and do not repeat dangerous side effects. The application must clearly define session state, who is authorized to transition states, which operations must execute business-wise exactly once, and how to handle concurrent requests.

## 1. What Does Idempotency Mean in the Session Lifecycle?

An operation is idempotent if executing it once or multiple times produces the same effective state. For example, requesting to log out an already-logged-out session can still return a success result because the desired end state—the session is no longer active—has already been achieved.

Compare two handling approaches:

| Scenario | Non-Idempotent Handling | Idempotent Handling |
|---|---|---|
| User clicks logout twice | Second attempt returns an inconsistent error or throws an internal error | Second attempt treats the session as already terminated |
| Browser retries due to lost response | Side effects like sending notifications or writing audits may happen twice | Business result is recognized as already processed |
| Two instances revoke the same session | One instance deletes, the other fails because data is gone | Both converge to the revoked state |
| Worker reprocesses expiration event | Auxiliary data cleanup runs repeatedly and fails | Handler checks state and executes safely on repeat |
| Session TTL expired before logout | Endpoint reports an error even though the goal is met | Missing session is treated as already terminated |

Idempotency does not mean every call must return the exact same HTTP status code or never raise infrastructure errors. It means the application clearly defines the desired outcome and avoids corrupting state when an operation is re-sent. If Redis or JDBC is unreachable, the application cannot claim revocation succeeded merely because the logout request was called multiple times.

## 2. Distinguishing Session State from Business State

`HttpSession` holds temporary state serving user requests. It typically contains attributes such as user ID, shopping cart, or workflow state. When `invalidate()` is called or the repository deletes the session, session attributes are removed. The session itself is not the place to store full history of who requested revocation, for what reason, and whether secondary tasks have completed.

If you only need to log out the current session, the repository is the authoritative source for whether the session still exists. If business logic needs to track revocation status, revoke multiple sessions, audit, synchronize notifications, or retry auxiliary tasks, manage the business lifecycle with a dedicated record carrying a stable identifier.

A business state model might look like:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Create session or log in
    ACTIVE --> TERMINATING: Initiate revocation
    TERMINATING --> TERMINATED: Delete session and complete required tasks
    ACTIVE --> EXPIRED: Timeout reached
    EXPIRED --> TERMINATED: Clean up data and finalize processing
    TERMINATING --> TERMINATING: Safe retry
    TERMINATED --> TERMINATED: Repeated termination request
```

This is a conceptual model for lifecycle management workflows. Spring Session does not automatically provide a full business state machine with `TERMINATING` and `TERMINATED` states; the application must implement additional state management if persistence, auditing, or task orchestration is required.

For simple sessions, two effective states may suffice: present and absent. For device or login session management, a dedicated business record can store `sessionRecordId`, principal, creation time, status, revocation time, and reason. Never store plaintext session IDs in audit tables unnecessarily; if correlation is needed, use a hashed value or controlled internal identifier.

## 3. Designing Safe Repeatable Logout Operations

With the Servlet API, retrieve an existing session via `getSession(false)`. If no session exists, the logout request has already achieved its goal and can finish normally. If a session exists, call `invalidate()` to invalidate it server-side:

```java
@PostMapping("/logout")
public ResponseEntity<Void> logout(HttpServletRequest request) {
    HttpSession session = request.getSession(false);

    if (session != null) {
        try {
            session.invalidate();
        } catch (IllegalStateException alreadyInvalidated) {
            // Session was already terminated by another request.
            // Desired state remains having no active session.
        }
    }

    return ResponseEntity.noContent().build();
}
```

This example illustrates handling a session that disappeared or was already invalidated while the request was running. In production implementations, catch `IllegalStateException` strictly around the invalidate call and treat it as a safe repeat termination only after confirming the appropriate cause. Never swallow all exceptions and return success: repository connection errors or write failures must be handled as real errors.

`getSession(false)` avoids creating a new session during logout. Using `getSession()` or `getSession(true)` in a logout endpoint can accidentally create a new session only to delete it immediately, complicating the flow and potentially issuing unnecessary cookies.

With Spring Security, prefer the built-in logout flow. `SecurityContextLogoutHandler` can clear `SecurityContext` and invalidate `HttpSession` per configuration; other `LogoutHandler` implementations can delete cookies or handle related tokens. Avoid letting Spring Security invalidate the session while also manually invalidating across uncoordinated layers. Pick one flow to own termination and test repeated calls.

A logout endpoint can usually return `204 No Content` when the session has already ended or no longer exists. If the API needs to distinguish outcomes, it can return an `already-terminated` indicator, without exposing session IDs or details of another user's session. For browsers, the response should clear the cookie with matching name, path, and domain; client-side cookie deletion never replaces server-side invalidation.

## 4. Handling Two Requests Terminating the Same Session Concurrently

In a multi-instance environment, two requests carrying the same cookie can hit two servers nearly simultaneously:

1. Instance A reads the session and begins processing logout.
2. Instance B also reads the session before A deletes it.
3. A invalidates the session and saves the change.
4. B continues invalidating or saving the state it read earlier.

Simply checking `session != null` does not eliminate the race condition. Between reading and invalidating, another request may have ended the session. For simple operations, treat absence as a valid final outcome and catch invalidated-session errors narrowly, as shown earlier.

For complex revocation workflows, a shared coordination point is required. For example, a session management table can use a conditional update:

```sql
UPDATE USER_SESSION_RECORD
SET status = 'TERMINATING', requested_at = CURRENT_TIMESTAMP
WHERE session_record_id = :recordId
  AND status = 'ACTIVE';
```

The updated row count reveals which request transitioned the status from `ACTIVE` to `TERMINATING`. If the count is 0, read the current state: the record may already be `TERMINATING`, `TERMINATED`, or nonexistent. Those cases must not restart the termination workflow blindly. Exact SQL syntax and row-count retrieval depend on the database engine.

After transitioning state, a worker can delete the session in the repository and execute secondary tasks. Upon completion, update the record to `TERMINATED`. If a worker fails partway through, another worker can pick up based on the `TERMINATING` status and retry. Use a timeout or lease to detect stalled work, along with safeguards preventing two workers from running unsafe duplicate tasks simultaneously.

## 5. Using Idempotency Keys for Revocation Requests

When a request may be retried over the network, an idempotency key identifies retries of the same business intent. The client generates a random key for the revocation request; the server stores that key alongside the processing outcome in a datastore with a unique constraint.

Example record structure:

| Field | Meaning |
|---|---|
| `idempotency_key` | Request identifier key with a unique constraint |
| `principal_id` | Actor authorized to request revocation |
| `target_session_record_id` | Business session to terminate |
| `status` | `REQUESTED`, `PROCESSING`, `COMPLETED`, or `FAILED_RETRYABLE` |
| `result_code` | Determined business outcome |
| `created_at`, `updated_at` | Request receipt and update timestamps |

Upon receiving a request, the server authenticates the caller, checks permissions on the target session, and creates or reads the record by idempotency key. If the key already has a completed result, return the stored result. If the first request is still processing, return an in-progress status or instruct the client to retry per API contract. If the same key arrives with a different payload, reject it because the client is misusing the key.

Never use an idempotency key in place of authentication or authorization. A caller must never be permitted to revoke another principal's session merely by knowing a key. Keys should have high entropy, bounded retention, and no personal data.

## 6. Revoking All Sessions for a Principal

A user can log in across multiple browsers or devices. Upon password change, account lock, or security incident response, the application may need to revoke all sessions. Spring Session provides `FindByIndexNameSessionRepository` for repositories supporting session lookup by principal name.

Illustrative example:

```java
@Service
public class PrincipalSessionRevoker {

    private final FindByIndexNameSessionRepository<? extends Session> repository;

    public PrincipalSessionRevoker(
            FindByIndexNameSessionRepository<? extends Session> repository) {
        this.repository = repository;
    }

    public void revokeAll(String principalName) {
        Map<String, ? extends Session> sessions =
                repository.findByPrincipalName(principalName);

        sessions.values().forEach(session ->
                repository.deleteById(session.getId()));
    }
}
```

Lookup capability depends on the repository and how principals are indexed. Confirm your active module and version support this feature. The example demonstrates deleting discovered sessions; for idempotent production handling, pair this with business state or principal-wide revocation mechanisms, because the list can change during iteration and new requests can create sessions after the query runs.

If the goal is logging out all devices after a password change, calling `findByPrincipalName()` once may miss a session created concurrently. Combine it with account status or a `sessionVersion`/`credentialVersion` checked on request authentication, so old sessions are rejected even if a record remains. Synchronize version increments with the password-change event and ensure all instances query the same state source.

## 7. Session Versions and Revocation Markers

For systems needing broad session revocation, one design pattern ties sessions to an authentication version on the principal. For instance, the user profile holds `sessionVersion`; at login, the application writes the current version into the session. On password change or global revocation, increment `sessionVersion`. Every sensitive request compares the session's version with the principal's current version. If they differ, reject the request and terminate the session.

```java
public boolean isSessionCurrent(HttpSession session, UserAccount account) {
    Object value = session.getAttribute("sessionVersion");
    if (!(value instanceof Long sessionVersion)) {
        return false;
    }

    return sessionVersion.equals(account.getSessionVersion());
}
```

This snippet illustrates comparison logic. The application must ensure `sessionVersion` is written at login after successful authentication, updated atomically during credential changes, and read from a source with appropriate consistency. If the version is cached too long, requests may still be accepted after revocation. If querying the database on every request, evaluate load and latency.

A `revocation marker` can store a revoked session identifier or the principal's latest revocation timestamp. The marker must survive at least as long as an old session ID could remain acceptable, even after the session record itself is purged. If the marker expires too early, an old cookie copy or session data restored from backup could unexpectedly become valid again. Align this policy with session TTL, backup/restore procedures, and maximum authentication age.

Not every application needs session versioning. It is an option for global revocation or strict authorization checks. For ordinary applications, invalidating the current session through Spring Session and handling repeated logouts safely may be sufficient.

## 8. Lifecycle Events and Idempotent Handlers

Spring Session publishes events such as `SessionCreatedEvent`, `SessionDeletedEvent`, and `SessionExpiredEvent`. Applications can use listeners to clean up auxiliary resources, update metrics, or write audits. However, event listeners should never be the sole authority deciding whether a session remains valid.

Example of a listener performing only a repeatable secondary task:

```java
@Component
public class SessionCleanupListener {

    private final SessionMetadataService metadataService;

    public SessionCleanupListener(SessionMetadataService metadataService) {
        this.metadataService = metadataService;
    }

    @EventListener
    public void onDeleted(SessionDeletedEvent event) {
        metadataService.markTerminatedIfActive(event.getSessionId());
    }

    @EventListener
    public void onExpired(SessionExpiredEvent event) {
        metadataService.markExpiredIfActive(event.getSessionId());
    }
}
```

Verify exact API names and session ID accessors against your Spring Session version. When storing identifiers in metadata, avoid storing raw session IDs unnecessarily; map through internal keys or hashed values instead. Both `mark...IfActive` methods should use conditional updates so subsequent runs do not overwrite an already finalized outcome.

Events may be emitted by different mechanisms depending on the repository. With Redis, expiration events depend on keyspace notifications and listener setup. With JDBC, detecting and purging expired sessions ties to the cleanup mechanism. Never assume every event is delivered exactly once, in strict order, or remains available during datastore disconnects. Handlers must tolerate retries, repeated invocations, and already-missing records.

If a listener sends emails, invokes webhooks, or publishes messages, use an outbox or a task table with a unique constraint to prevent unintended duplicate deliveries. Avoid calling external services inside a transaction holding database locks for long periods. Auxiliary tasks need timeouts, bounded retries, and a dead-letter or error-handling workflow.

## 9. Combining Transactions and Outbox for Auxiliary Tasks

Terminating a session can trigger several follow-up actions: updating device management status, writing audit logs, sending notifications, and revoking other credentials. These systems rarely share a single transaction with Spring Session's Redis/JDBC repository. If deleting the session succeeds while sending a notification fails, or vice versa, states can drift out of sync.

A common pattern is the transactional outbox:

1. Inside the business datastore transaction, transition the session management record to `TERMINATING` or `TERMINATED` per rules, while writing an outbox event with a unique event key.
2. A worker reads the outbox and executes the session deletion or secondary tasks.
3. The worker marks the event processed upon completion; on rerun, the event key and business state prevent duplicate side effects.
4. A reconciliation job detects records stuck in `TERMINATING` too long for retry or alerting.

An outbox does not create a distributed transaction between the business database and Redis. It durably persists processing intent alongside the business transaction, then executes work asynchronously with retries. Design ordering so access is revoked at the time required by security policy; mark the principal/session invalid first, then clean up auxiliary data afterward.

## 10. Handling Expiration, Logout, and Revocation as Distinct Termination Causes

Termination causes may differ in meaning, yet all must converge to an inactive effective state:

| Cause | Origin | Primary Action | Potential Secondary Actions |
|---|---|---|---|
| Active logout | User submits logout request | Invalidate current session | Clear cookie, write audit |
| TTL expiration | Repository determines session expired | Refuse restoring expired session; purge record | Update metrics, clean up metadata |
| Account lock | User management service | Reject linked session and revoke sessions | Security notification, audit |
| Password change | Credential update flow | Increment session version or revoke all sessions | Send alert, revoke other tokens |
| Admin revocation | Authorized admin tool | Revoke selected session or all sessions | Record reason and actor |
| Compromised session ID | Incident response workflow | Revoke affected session and markers | Investigate, rotate other credentials if needed |

Do not force every cause through the same public endpoint without authorization context. Users may only log out their own sessions; administrators may revoke others' sessions per policy with auditing. TTL expiration is repository behavior, whereas password change is an account business event.

## 11. Preventing Unintended Session Recreation

A common bug occurs when a logout request deletes the session, yet another filter, controller, or callback calls `getSession(true)`. As a result, the response may issue a new session ID, making users think logout failed or creating unnecessary anonymous sessions.

After logout, do not call `getSession(true)` in the same request to store flash messages if the goal is completely ending the session. If messaging is needed, use the response body or redirect to a page that requires no session. Audit filters that write flash attributes, save locale, or create default sessions to avoid recreating sessions after logout.

With Spring Security, ensure `SecurityContext` is cleared and logout handlers run in configured order. Never create a new session in a success handler or filter executing after logout. Include tests confirming the logout response issues no new session cookie while clearing the old cookie with matching attributes.

## 12. Testing Idempotency

Tests should cover repeated calls, retries, concurrency, and multiple instances:

| Scenario | How to Test | Expected Outcome |
|---|---|---|
| Single logout | Create session, call logout | Session can no longer be restored |
| Repeated logout | Call logout again with old cookie or no session | Business outcome remains terminated; no new session created |
| Stale cookie after logout | Resend old cookie to an authenticated endpoint | Request is rejected or redirected to login |
| Two concurrent logout requests | Send same session to two instances | No unhandled business errors; final session does not exist |
| Revoke all sessions | Log in from two clients then revoke principal | All old sessions are no longer accepted |
| Worker retry | Stop worker after deleting session but before finishing metadata, then rerun | Worker completes without repeating dangerous side effects |
| Duplicate events | Replay the same event type in a handler test | Metadata and secondary actions are not duplicated |
| Concurrent session creation | Revoke sessions while another request logs in | Version/revocation policy clearly determines which request is accepted |
| Redis/JDBC outage | Simulate repository error on logout | Never report revocation succeeded when state could not be confirmed |

An HTTP-level test can send the same cookie twice:

```java
MvcResult created = mockMvc.perform(post("/test/session"))
        .andExpect(status().isOk())
        .andReturn();

Cookie cookie = created.getResponse().getCookie("SESSION");

mockMvc.perform(post("/logout").cookie(cookie))
        .andExpect(status().isNoContent());

mockMvc.perform(post("/logout").cookie(cookie))
        .andExpect(status().isNoContent());

mockMvc.perform(get("/private").cookie(cookie))
        .andExpect(status().isUnauthorized());
```

Adjust endpoints, cookie names, and status codes to match your application. To verify shared repository behavior, run integration tests against a test Redis or JDBC instance with two application instances/contexts pointing to that datastore. A single mock session cannot test race conditions or cross-node revocation.

For concurrency tests, use a latch or barrier so two requests pass the read step together before invalidating. Avoid relying on `Thread.sleep` to trigger races randomly. Verify the final state in the repository and confirm auxiliary tasks complete only once per idempotency key.

## 13. Observability and Auditing Without Exposing Session IDs

Operations need visibility into how many sessions were created, terminated, expired, or failed revocation. Metrics can count by event type, environment, repository, and outcome. Avoid placing session IDs, user IDs, or emails into metric labels because identifying data creates high cardinality and risks leaking sensitive information.

Audits should record only minimal necessary fields: internal principal, termination reason, requesting actor or system, timestamp, outcome, correlation ID, and policy version. Protect audit tables with dedicated access controls and appropriate retention. When session correlation is needed, use an internal ID or controlled hash; never log plaintext cookie values.

Useful alerts include `deleteById`/invalidate error rates, overdue `TERMINATING` records, worker retry counts, event handler failures, repository latency, and active sessions remaining after an account has been locked. Alerts should reflect business health rather than merely counting exceptions.

## 14. Design Principles

- Define termination states clearly: an expired or missing session is treated as already terminated.
- Use `getSession(false)` in logout flows to avoid accidentally creating a new session.
- Designate a single flow to own session invalidation; coordinate with Spring Security logout handlers.
- Handle races when two requests end the same session concurrently; ignore already-invalidated errors only for the verified cause.
- Use business records, idempotency keys, or version markers when multi-session management, auditing, and retries are required.
- Design event handlers and workers to be safely re-runnable; never rely on exactly-once event delivery.
- Never treat session deletion as revoking independent tokens or credentials.
- Test repeated logouts, stale cookies, concurrent requests, multiple instances, and repository failures.
- Never write plaintext session IDs or cookies into logs, metrics, or audits.

Spring Session provides shared session storage and deletion mechanics, while idempotency belongs to how the application defines states and orchestrates termination tasks. Once a session has expired or been revoked, all repeated requests must converge on the same outcome: the session is no longer accepted, secondary actions cause no dangerous duplicate effects, and management state can be safely inspected, retried, and audited.
