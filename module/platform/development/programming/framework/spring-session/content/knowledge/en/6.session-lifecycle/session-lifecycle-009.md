# In-Flight Requests When a Session Expires or Is Revoked

In a Spring Session application, a session can expire due to inactivity, be logged out by the user, be revoked by an administrator, or be invalidated by the security system. A tricky situation arises when a request has already started running, yet its session expires or is revoked before the request finishes.

The first thing to understand is that deleting a session from Redis, JDBC, or another repository does not automatically stop the thread processing the request. That request may already have read the session and authenticated the user before the session was revoked. Therefore, the application must distinguish the session's state in the data store from the ongoing processing state inside the request, and decide which business operations must re-check authorization before completing.

## Objectives

After this lesson, you will be able to:

- Distinguish expiration due to inactivity from active revocation.
- Explain how an in-flight request can continue after a session is deleted.
- Identify race conditions between a request writing a session and a logout/revocation operation.
- Design session-state checks for sensitive operations.
- Safely handle invalidated-session errors and long-running requests.
- Test scenarios where multiple requests and multiple instances access the same session concurrently.

## 1. Distinguishing Session Expiration and Revocation

Two categories of events typically cause a session to stop being accepted:

| Scenario | Cause | Meaning |
|---|---|---|
| Inactivity expiration | No request accessed the session within the configured interval | Repository or Servlet container considers the session past its inactivity timeout |
| Active revocation | User logs out, admin ends session, account is locked, or security policy requires revocation | Session is invalidated even though the timeout has not elapsed |

With Servlets, `HttpSession.setMaxInactiveInterval(seconds)` sets the maximum duration a session may remain unaccessed before expiring. The value is in seconds. A zero or negative value indicates the session does not expire from inactivity per the Servlet contract; in real systems, security policies and storage limits still apply.

Spring Session applies timeouts via the repository and application configuration. With Redis, session data TTL is managed according to repository policy. With JDBC, the repository and cleanup mechanism determine how expired sessions are detected and removed. Exact physical deletion timing and event emission can differ across repositories.

Active revocation typically starts from operations such as:

- `HttpSession.invalidate()` in a Servlet application.
- Spring Security logout.
- Deleting a session ID via `SessionRepository.deleteById(...)` or the repository's corresponding API.
- Policies that revoke all sessions of an account upon password change, account lock, or risk detection.
- Concurrent session control in Spring Security.

Both expiration and revocation prevent subsequent requests from continuing to use the session as before. However, they may differ in how they are detected, when data is cleaned up, and which lifecycle events fire.

## 2. What Happens to an Already-Started Request?

When a request passes through Spring Session, `SessionRepositoryFilter` wraps the request and response. During processing, the application or Spring Security may already have retrieved `HttpSession`, read attributes, and constructed `SecurityContext` for the current request.

If another request or a background task deletes the session while the first request is still running, there is no universal mechanism that automatically sends a cancellation signal to the running thread. That thread usually keeps executing with the data already read into request memory. Subsequent accesses to the session object can behave differently depending on the version, repository, timing of invalidation, and how sessions are saved.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Instance A
    participant R as Shared Repository
    participant B as Instance B or Logout
    C->>A: Request 1 carrying session ID
    A->>R: Look up session
    R-->>A: Return active session
    A->>A: Authenticate and start business processing
    C->>B: Request 2: logout or revocation
    B->>R: Delete or mark session revoked
    R-->>B: Complete repository operation
    Note over A: Request 1 is still running
    A->>A: Continue processing with previously read state
    A->>R: May issue end-of-request save operation
    A-->>C: Response for Request 1
    C->>A: Next request with old session ID
    A->>R: Look up session
    R-->>A: Not found or expired
    A-->>C: Require re-authentication
~~~

The diagram illustrates the general scenario. Whether request A overwrites old data after B revokes the session depends on the repository, flush/save mode, how the session is updated, and the timing between the two competing operations. Do not assume every repository handles this race condition identically.

Three points are essential:

1. **In-flight requests are not automatically stopped.** Deleting a session in the repository does not equate to aborting an HTTP request, interrupting a thread, or rolling back a business transaction.
2. **Request data may already have been read prior to revocation.** `Authentication`, `SecurityContext`, and attributes copied into local variables may remain in request memory.
3. **End-of-request saves can race with deletion.** An older request may attempt to save the session after another request has revoked it; the exact outcome depends on the repository and configuration.

Therefore, a successful logout usually guarantees that subsequent requests cannot use the old session after the repository processes the revocation. It is not a guarantee that every request already authenticated before logout will stop immediately.

## 3. Expiration While a Request Is Running

A session timeout normally expresses inactivity duration, not an absolute cap on the execution time of a single request. Nevertheless, a long request can still encounter issues if processing exceeds the timeout or if the repository does not refresh TTL the way the application expects.

When `lastAccessedTime` updates, when TTL extends, and when the session is written depend on how Spring Session and the repository process the request. A request might update the access timestamp at the start, during save, or according to a flush policy. Therefore:

- Do not assume a running request guarantees the session cannot expire.
- Do not assume a long request continuously extends TTL automatically.
- Do not use `maxInactiveInterval` as a business task timeout or an HTTP request execution limit.
- Verify actual behavior against your repository, `FlushMode`, `SaveMode`, and application timeout configuration.

For example, a report-generation request takes 20 minutes while the session timeout is 15 minutes. If the session expires during that time, code already running may continue, yet new requests carrying the old session ID will fail to find the session. If the reporting request writes sensitive results or modifies critical data, re-verify authorization at the business boundary rather than relying solely on the authentication state at request start.

For long-running tasks, consider offloading work to a queue or job worker. The HTTP request creates a job and returns a tracking ID; the worker checks permissions, account status, and access policies according to job design. Never retain `HttpSession` or request objects inside a background task for use after the request ends.

## 4. When a Session Is Invalidated Within the Same Request

If the current request itself calls `session.invalidate()`, the session is invalidated per the Servlet contract. After this operation, do not keep using the session as a valid object. Operations that access invalidated session state, such as reading or writing attributes, may throw `IllegalStateException`.

Unsafe example:

~~~java
HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();

    // Do not use the session after invalidation.
    Object cart = session.getAttribute("cart");
}
~~~

Read any needed data before invalidating, or end session interaction immediately after revocation:

~~~java
HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}

// Do not access the invalidated session object again.
return "redirect:/login";
~~~

In applications using Spring Security, use the configured logout flow rather than scattering standalone `invalidate()` calls in a controller. The logout handler can clear `SecurityContext`, delete session ID cookies or headers, update the session registry, and perform related cleanup tasks.

## 5. Revocation from Another Request or Another Instance

In a multi-instance environment, request A may be processing on instance A while request B performs logout on instance B. Both share Redis or JDBC as the repository. The shared repository lets instances see the same stored state, but it does not place an automatic lock around the entire duration of request processing.

Example:

- Request A loads the session and begins processing a payment.
- Request B logs out and deletes the session.
- Request A continues processing with the previously built `Authentication`.
- Request A writes the business result or saves session attributes at the end of the request.

If the operation is merely viewing public data, allowing request A to finish may have negligible impact. If the operation transfers funds, changes an email, grants permissions, or updates security settings, checking the session only at the start of the request may fail immediate revocation requirements.

To handle this properly, determine the required guarantee level:

| Requirement | Approach |
|---|---|
| Already-started requests may finish | Accept request semantics authenticated at start; document the policy |
| New requests must be rejected immediately after logout | Delete session from repository and verify subsequent requests cannot load the session |
| Sensitive operations must re-verify authorization | Check account/session status at the business boundary before writing data |
| Revocation must win over all concurrent writes | Use synchronization or fencing tokens/state versions in a shared store coordinated with business transactions |

Atomicity cannot be achieved simply by calling `getSession(false)` a second time. The request wrapper may hold the previously loaded session object. If the latest revocation status is needed, the check must read from an authoritative shared state source, not a stale in-request copy.

## 6. Re-Checking Authorization Before Sensitive Operations

For high-impact operations, place a status check right before executing the business change. One implementation approach is maintaining centralized revocation status by session ID or by account. Every instance queries the same data source.

The example below uses an illustrative interface to decouple the verification policy from controllers:

~~~java
public interface SessionLiveness {
    boolean isActive(String sessionId);
}
~~~

A service checking the existing session and revocation status:

~~~java
public class ActiveSessionGuard {
    private final SessionLiveness sessionLiveness;

    public ActiveSessionGuard(SessionLiveness sessionLiveness) {
        this.sessionLiveness = sessionLiveness;
    }

    public String requireActiveSession(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            throw new SessionNoLongerActiveException();
        }

        String sessionId;
        try {
            sessionId = session.getId();
        } catch (IllegalStateException ex) {
            throw new SessionNoLongerActiveException();
        }

        if (!sessionLiveness.isActive(sessionId)) {
            throw new SessionNoLongerActiveException();
        }

        return sessionId;
    }
}
~~~

`SessionLiveness` is not a built-in Spring Session API; it is an application abstraction. Its implementation should read from an authoritative shared state source, such as a session status table or dedicated revocation store. Do not implement it using an in-memory map per instance because instances will produce inconsistent results.

Usage example in a business service:

~~~java
public Receipt confirmTransfer(
        HttpServletRequest request, TransferCommand command) {

    String sessionId = activeSessionGuard.requireActiveSession(request);
    return transferService.confirm(command, sessionId);
}
~~~

This is an additional check, not an atomic guarantee by itself. The session could still be revoked immediately after `isActive` returns `true` and before the transaction commits. If security requirements dictate that revocation must win over any concurrent update, the check and business update must be coordinated via transactions, distributed locks, or fencing tokens against the same synchronizable state source.

A stronger design can attach a `sessionVersion` or `revocationVersion` to authentication metadata and compare it against the account's current version in the datastore. When logging out all sessions or locking an account, increment the revocation version. Sensitive operations verify the version inside the same transaction as the business update. This detects requests carrying stale authentication even when the request still holds `SecurityContext` in memory.

## 7. Handling Requests When the Session Is No Longer Active

When the application detects that a session has expired or been revoked, terminate the request according to the endpoint's semantics:

- Authenticated APIs: return `401 Unauthorized` or the matching authentication error per the API contract.
- Web UI endpoints: redirect the user to the login page, optionally with a session-expired message.
- Unexecuted sensitive operations: stop before writing data and require re-authentication.
- Operations already committed in a transaction: return the committed transaction result; do not pretend a rollback occurred if data was already written.
- Background requests: re-verify authorization based on identity and job policy, independent of the ended HTTP session.

Do not catch `IllegalStateException` and proceed with business logic as if the session were still valid. If a session has been invalidated, end the processing flow or transition to an explicitly designed sessionless branch.

Example error handling in controller advice:

~~~java
@RestControllerAdvice
public class SessionExceptionHandler {

    @ExceptionHandler(SessionNoLongerActiveException.class)
    public ResponseEntity<Map<String, String>> handleExpiredSession() {
        return ResponseEntity.status(HttpStatus.UNAUTHORIZED)
                .body(Map.of(
                        "code", "SESSION_EXPIRED",
                        "message", "Session is no longer valid"));
    }
}
~~~

For MVC applications returning views, use a corresponding exception handler to redirect. Never include session IDs, tokens, or repository details in error payloads sent to clients.

## 8. Expiration and Revocation Events Are Not Request Cancellation Signals

Spring Session provides lifecycle events such as `SessionDeletedEvent` and `SessionExpiredEvent` when the repository and configuration support publishing them. Applications can listen to them to:

- Record metrics on expired or deleted sessions.
- Clean up auxiliary data associated with the session.
- Update dashboards or audit logs.
- Signal other components that a session has been revoked.

Example listener:

~~~java
@Component
public class SessionLifecycleListener {

    @EventListener
    public void onSessionDeleted(SessionDeletedEvent event) {
        // Record metrics or clean up auxiliary data according to application policy.
    }

    @EventListener
    public void onSessionExpired(SessionExpiredEvent event) {
        // Record expired session.
    }
}
~~~

Event names and package imports must match the Spring Session version in use. Event emission capability depends on the repository. For instance, Redis requires appropriate keyspace notifications configuration to detect expiration events; other repositories may detect or clean up sessions through their own mechanisms.

Events are typically processed asynchronously or when the repository detects a change. Never use listeners as the sole mechanism to block an in-flight request. A listener cannot guarantee execution before another request writes business data. For access control, use a revocation state source that can be checked synchronously at the protected point.

## 9. Long Requests, Async Processing, and Background Jobs

Servlets support asynchronous processing via `AsyncContext`, `Callable`, `DeferredResult`, or similar framework mechanisms. When a request switches to async processing, work may continue after the initial thread returns to the container. Processing time may outlive the session's lifetime.

Guidelines:

1. Read only necessary attributes from the session while the request is still valid.
2. Pass minimal data such as principal ID, tenant ID, and job ID into the job context.
3. Do not retain `HttpServletRequest`, `HttpSession`, or mutable session attributes in worker threads.
4. Re-check account status, permissions, and revocation version before sensitive actions.
5. Define a policy if the user logs out while the job runs: continue, cancel the job, or require re-confirmation.

If business rules require logout to cancel running jobs as well, build a dedicated cancellation mechanism. For example, store job IDs per account and send cancellation signals to workers. Deleting a session in Redis or JDBC does not automatically cancel a task already submitted to an executor or message queue.

## 10. Testing Race Conditions Between Requests and Revocation

Unit tests on a single controller are not enough to verify behavior when two requests run concurrently across two instances. Test against a real repository or an integration environment equivalent to production.

Key scenarios:

| Scenario | What to Verify |
|---|---|
| Request A starts, Request B logs out | Request B revokes the session; new requests afterward cannot use the old session ID |
| Request A reads session, Request B deletes session, A continues writing | Determine whether the repository can write back old data and how application policy handles it |
| Session expires during a long request | Running request finishes or is blocked per policy; new requests cannot use the expired session |
| Two concurrent requests update the same attribute | Identify lost-update behavior and synchronization strategy |
| Admin revokes session from another instance | All instances observe revocation status within designed latency and consistency bounds |
| Account locked while sensitive request is running | Business operation re-checks account status before committing |
| Background job continues after logout | Job follows continue/cancel policy and does not touch ended session objects |

You can use a latch or barrier in integration tests to force an exact sequence:

1. Request A loads the session and pauses right before the write operation.
2. Test sends Request B to log out or call the revocation API.
3. Verify the repository no longer has an active session.
4. Allow Request A to proceed with writing.
5. Inspect repository state, business outcome, and subsequent requests.

Do not check only Request B's response. Also inspect the repository after Request A finishes to catch cases where stale writes resurrect session state.

## 11. Reducing Risk in Multi-Instance Environments

When deploying multiple Spring Session instances, align policies and synchronization mechanisms:

- All instances use the same repository, namespace, serializer, and timeout configuration.
- Logout or revocation must update the shared state source.
- Do not rely on local caches to decide if a session is valid when caches can hold stale state.
- For critical operations, verify revocation status at the business boundary.
- If atomicity is required, use transactions or cluster-wide locking/fencing mechanisms.
- Monitor replication lag, consistency, and Redis/database connection errors.

If Redis is deployed in replication or cluster mode, understand your infrastructure's consistency and failover semantics. An acknowledged deletion on the primary does not necessarily mean every replica or secondary cache saw the change at the exact same instant. Similarly, a JDBC transaction only protects operations inside that transaction on the same datasource; it does not automatically lock requests running on other instances.

Do not use `synchronized` on singleton controllers or services to protect sessions in multi-instance systems. That lock only works within a single JVM. If distributed locking is needed, ensure it has a lease duration, proper renewal, handling for dead lock-holders, and fencing to prevent an expired lock-holder from continuing to write.

## 12. Observability and Diagnostics

Monitor these metrics:

- Counts of created, expired, logged-out, and revoked sessions.
- Requests rejected because the session is no longer valid.
- Session accesses encountering `IllegalStateException`.
- Failed session writes or detected update conflicts.
- Request durations and requests still running when sessions expire.
- Read, write, and delete latency at Redis/JDBC.

When investigating, log the request correlation ID, handling instance, event type, and a hashed session identifier. Avoid logging raw session IDs, cookies, access tokens, or attribute values. Clearly distinguish `expired`, `deleted`, `logout`, and `request rejected` events so operators do not assume every removed session resulted from a timeout.

## 13. Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Logout returns success yet a running request still updates data | Request was authenticated before session revocation | Re-check authorization at the business boundary; use transactions/fencing if strong guarantees are needed |
| Session reappears after logout | Old request wrote a session snapshot after deletion | Test races against real repository; prevent stale writes or use independent revocation state |
| Long request throws error accessing session | Session was invalidated or session data is no longer valid | Stop using the session; end the request or route to re-authentication branch |
| Expiration listener runs yet request still completes | Lifecycle events are not request cancellation mechanisms | Use synchronous checks at protected points and dedicated cancellation if needed |
| Instance A observes logout slower than Instance B | Cache, replication, or state source inconsistency | Define consistency requirements, reduce stale caching, and check shared revocation source |
| Background job fails after request ends | Job holds a reference to request/session or assumes session stays alive | Pass minimal job context and check permissions per job policy |

## 14. Design Checklist

- [ ] Decided whether in-flight requests are allowed to complete after logout.
- [ ] Distinguished inactivity timeout from active revocation.
- [ ] Not assuming session deletion automatically halts running requests or jobs.
- [ ] No accesses to `HttpSession` after calling `invalidate()`.
- [ ] Sensitive operations re-check account/permission status at the business boundary.
- [ ] Appropriate transactions, locks, or fencing exist if revocation must override all updates.
- [ ] Asynchronous listeners are not used as the sole protection mechanism.
- [ ] Async requests/background jobs do not retain `HttpSession` or request objects.
- [ ] Integration tests cover races between reads, writes, logout, and expiration.
- [ ] Metrics and logs distinguish expired, deleted, logout, and rejected requests.

In Spring Session, session expiration or revocation prevents subsequent requests from using the old session once the repository processes the change. Already-started requests may continue with previously read state, and end-of-request saves can compete with session deletion. Define a clear policy for in-flight requests, re-check authorization before sensitive operations, and test race conditions on your shared repository to protect data when operating multiple instances.
