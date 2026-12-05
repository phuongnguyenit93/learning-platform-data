# Logout concurrent with in-flight requests

In a Spring Session application, a user can send multiple requests almost simultaneously: one loading data, one updating a cart, one invoking a long-running API, and one logging out. When logout happens while other requests are running, deleting the session in Redis/JDBC does not automatically stop requests that have already started, nor does it clear the `SecurityContext` already loaded into the memory of each request's processing thread.

Logout ensures subsequent requests cannot restore the revoked session, provided the repository and nodes share state. For requests that have already passed authentication, the application must explicitly decide whether those requests are allowed to complete or must re-check revocation state before executing critical mutations. In multi-instance systems, you also need to test races among session reads, session updates, invalidation, and end-of-request session saves.

## 1. Logout is not a command to abort all running requests

When a request arrives, the Servlet container assigns it to a thread. The Spring Session filter reads the session ID and loads the session; Spring Security restores `SecurityContext` for that request. After authentication and authorization succeed, controllers and services continue processing based on the authentication already present in the request context.

If the user sends logout on another request, the logout handler can clear the logout request's `SecurityContext`, invalidate `HttpSession`, and clear the cookie on its response. Those actions do not reach into the earlier running request's thread to halt code execution, roll back transactions, or erase the local `Authentication` that request already received.

Example:

1. Request A loads the session and authenticates user `user-42`.
2. Request A starts processing an order state transition command.
3. Request B sends logout with the same session cookie.
4. Request B invalidates the session in the repository and clears the cookie on response B.
5. Request A can still continue using the `SecurityContext` restored at the start of the request.

Therefore, distinguish two goals:

- **Revoking the session for new requests:** the old session ID can no longer be restored by the repository as a valid session.
- **Preventing in-flight requests from continuing actions:** requires a dedicated revocation check or cancellation mechanism; invalidating the session alone is not enough.

This is a property of concurrent request processing, not a bug specific to Redis or JDBC. A servlet container can process multiple requests sharing the same cookie on different threads; multiple instances mean those requests can even run in different processes.

## 2. What happens to the SecurityContext of an in-flight request?

In standard Servlet configurations, Spring Security stores `SecurityContext` in `SecurityContextHolder` for the duration of request processing. `SecurityContextHolder` typically uses a `ThreadLocal`-based strategy. Each request has a context bound to the thread handling it.

When logout request B clears request B's own context, that does not automatically clear the context sitting on request A's thread. Two requests may start from the same session, yet hold separate copies of context/request state once initialized.

Illustrative flow:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B (logout)
    participant S as Spring Session / Redis
    participant C as Spring Security
    A->>S: Load session by cookie
    S-->>A: Session snapshot
    A->>C: Restore SecurityContext
    C-->>A: Valid Authentication
    Note over A: A continues business processing
    B->>S: Load same session
    B->>C: Process logout
    B->>S: Invalidate / delete session
    S-->>B: Session revoked
    Note over A: Loaded context does not disappear automatically
    A->>A: Can continue to commit step
```

Do not call `SecurityContextHolder.clearContext()` during logout expecting to cancel authentication across all running requests. That method only affects the context bound to the current execution context. Nor should you use a `static` variable inside the JVM as a global logout flag; it is not shared across instances and lacks distributed synchronization semantics.

## 3. Session invalidation and requests holding an old reference

`HttpSession.invalidate()` marks the current session invalid and asks the container/Spring Session to destroy it. Session attributes are handled according to the session lifecycle. After invalidation, code that continues accessing the old session may receive `IllegalStateException` or invalid-state behavior per API/implementation.

Meanwhile, another request may have obtained the session object before logout occurred. That request may hold a snapshot or wrapper of the old session. When it continues modifying attributes or reaches the session save step, the outcome depends on the repository, save/flush mode, operation order, and implementation version.

Possible situations:

- Request A only reads the session, then B invalidates: A may still finish with what it already read.
- Request A modifies an attribute before B invalidates: the change may be saved before or after deletion depending on flush timing and transactions.
- Request A holds the old session and saves after B has deleted it: depending on repository and write behavior, an error may occur, nothing may be restored, or related state may be written back if the implementation allows updating by the old key.
- Request A keeps calling methods on an invalidated session: exceptions may be thrown; never assume an old session object remains valid.

Do not assume every repository behaves identically under concurrent save/invalidation. Redis and JDBC repositories differ in representation, delta updates, SQL statements, and transactions; Spring Session versions can also alter details. Test your exact backend, version, flush/save mode, and how requests complete in your application.

The safe design rule is not to rely on the session as a synchronization lock for business operations. Data that must be protected after logout needs its own revocation state, checked at action execution or commit time.

## 4. Filter order and invalidation timing

In a Servlet application, `SessionRepositoryFilter` runs before `springSecurityFilterChain`. Spring Security receives the `HttpSession` managed by Spring Session. The logout filter processes logout requests and calls configured logout handlers.

Basic configuration:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers("/login", "/public/**").permitAll()
            .anyRequest().authenticated()
        )
        .formLogin(Customizer.withDefaults())
        .logout(logout -> logout
            .logoutUrl("/logout")
            .invalidateHttpSession(true)
            .clearAuthentication(true)
            .deleteCookies("SESSION")
        );
    return http.build();
}
```

This example assumes the Spring Session cookie is named `SESSION`; replace it with your actual cookie name. With standard Spring Security configuration, logout handlers clear the context, invalidate the session, and invoke the remember-me service per configuration. If the application customizes logout handlers, verify equivalent actions still run.

Logout should be a state-changing request, typically `POST` with CSRF protection enabled. Never convert logout to `GET` just for convenience in the browser; `GET` can be triggered unintentionally by links, crawlers, or embedded content.

Clearing a cookie on the logout response affects only the browser receiving that response. Another tab or a request already sent earlier can still carry the old cookie. Server-side invalidation is the actual mechanism revoking the session ID; clearing the cookie simply helps the client stop sending it on future requests.

## 5. Consistency across multiple instances

In a multi-instance deployment, request A may hit node 1 while logout request B hits node 2. If both share the same Spring Session repository and consistent configuration, node 2 can delete the session in the shared store. Subsequent new requests hitting any node must be treated as having no valid session.

To achieve this, nodes must agree on:

- The same Redis/JDBC endpoint and database/schema.
- The same session namespace, table name, and serializer.
- The same cookie/session ID resolver configuration.
- The same timeout, save/flush mode, and compatible versions.
- The same Spring Security configuration for session creation, security context, and logout.

If node 1 uses a different namespace than node 2, logout on node 2 may only delete the session in node 2's namespace; subsequent requests reaching node 1 could still restore the old session. If a node uses an in-memory local repository, load balancer sticky sessions cannot substitute for a shared session store when cluster-wide revocation is required.

Do not rely on sticky sessions to guarantee cluster-wide logout. Sticky routing can reduce cross-node hops, but it does not handle concurrent requests, failovers, or requests sent directly to another node.

## 6. Placing a revocation check before critical actions

If the security requirement is "once logout is confirmed, no request may commit a sensitive action using the old login state," you need a revocation check near the commit point. Checking the session at the beginning of a request is insufficient because logout can occur after that check.

A common pattern is storing an `authVersion` or `sessionEpoch` for the principal in a shared data store:

1. Upon authentication, the request captures the principal's current version.
2. When global logout or a critical security event occurs, increment the version/revocation counter in the database or Redis.
3. Before committing a sensitive action, the service re-reads the current version.
4. If the version in the request no longer matches, reject the operation and roll back the transaction.

Illustrative example:

```java
@Service
class SensitiveOperationService {

    private final AccountSecurityStateRepository securityStateRepository;
    private final OrderRepository orderRepository;

    SensitiveOperationService(
            AccountSecurityStateRepository securityStateRepository,
            OrderRepository orderRepository) {
        this.securityStateRepository = securityStateRepository;
        this.orderRepository = orderRepository;
    }

    @Transactional
    public void approveOrder(
            Long orderId,
            String principalId,
            long authenticatedVersion) {

        long currentVersion = securityStateRepository
                .findVersionForUpdate(principalId);

        if (currentVersion != authenticatedVersion) {
            throw new AuthenticationRevokedException();
        }

        Order order = orderRepository.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));
        order.approve();
    }
}
```

This is an architectural example; `findVersionForUpdate` must be implemented using transaction/locking semantics appropriate for your database. `authenticatedVersion` must come from verified authentication state, never directly from user input. When strict ordering between logout and commit is required, the version increment and business operation must have clear locking/transaction rules to prevent a race between the final check and commit.

Storing the version solely inside the same `HttpSession` is insufficient: once a request has loaded the session, it can continue using its local copy. The revocation marker must live in a shared store independent of the session being deleted, and must be re-checked at security-relevant points.

## 7. Cancelling long-running tasks

Some requests only read data; others trigger long-running work such as report exports, file processing, or workflows. Invalidating a session does not automatically stop tasks already handed off to an executor, message broker, or external system.

If business requirements call for cancelling work on logout, design explicit cancellation:

- Assign a `jobId` to the task and persist job state in a shared store.
- Associate the job with the principal or security epoch; do not hold `HttpServletRequest` or `HttpSession` inside workers.
- On logout or privilege revocation, mark the job `CANCEL_REQUESTED` or increment the revocation version.
- Have workers check cancellation at checkpoints and before writing final results.
- External side effects need idempotency keys or compensating actions if they cannot be cancelled after dispatch.

Do not rely on thread interrupts as a guarantee for cancelling every task; many I/O calls or libraries ignore interrupts. For work dispatched to a message broker, implement status/revocation checks when consumers execute.

## 8. Single-session logout vs. all-session logout

Single-session logout typically invalidates the active session ID. All-device logout has broader scope: the application must look up all sessions for the principal via an indexed repository/`SessionRegistry`, then revoke each session or update account-level revocation state.

Even after deleting all session IDs, in-flight requests on those sessions may still hold loaded `SecurityContext` instances. Therefore, if logout-all is a response to an account security incident, combine:

- Deleting existing sessions.
- Revoking remember-me/persistent tokens if used.
- Incrementing authentication version or revoking principal-level credentials.
- Checking the version on sensitive operations.
- Cancelling or invalidating running async jobs per policy.

If the application uses stateless JWTs, deleting Spring Session does not revoke independent JWTs. You need token revocation, short-lived access tokens, refresh-token rotation, or appropriate version/introspection mechanisms.

## 9. Remember-me can re-login after logout

When an application enables Spring Security remember-me, a logout that only invalidates the session without clearing the remember-me cookie/token can cause the browser to automatically re-authenticate on the next request. Users may think logout failed, whereas the old session was deleted and a new session was created by the remember-me credential.

With standard logout, check whether the remember-me service participates in logout handling. If using a custom cookie name or persistent token repository, ensure logout clears the cookie and revokes the corresponding token record. For logout-all, deleting sessions does not automatically revoke all remember-me tokens.

In-flight requests can also continue to completion if they authenticated prior to logout. If "immediate logout" requires blocking already-authenticated but uncommitted requests, combine it with the revocation marker described earlier; clearing cookies cannot achieve that.

## 10. Policies for in-flight requests

Not every application needs to abort all in-flight requests. Classify by business consequence:

| Request type | Typical appropriate policy | Rationale |
| --- | --- | --- |
| Reading public content or non-sensitive data | Can complete | Creates no critical security mutation |
| Reading personal data | Can check revocation before returning results or before loading sensitive data | Avoids continuing to serve data after access is revoked |
| Ordinary profile updates | Check permissions/revocation inside transaction before commit | Prevents writing changes from a revoked request |
| Payments, approvals, permission changes | Check version/authorization at commit point using transactions | High impact if stale request completes |
| Long-running or async tasks | Cancellation state and checkpoints | No request thread left for logout to control directly |
| Upload/download streams | Decide whether to abort stream or only block new requests | Response may already be streaming and sent bytes cannot be recalled |

A partially sent HTTP response cannot be "recalled" from the browser. Once data has been transmitted before logout finishes, the server cannot make the client unsee it. Perform authorization checks before starting sensitive streams and bound processing duration/size.

## 11. Testing races between requests and logout

Sequential testing misses many concurrency bugs. Write tests with latches/barriers to control ordering:

1. Log in and obtain the session cookie.
2. Send Request A to the test endpoint, pause after authentication right before the commit step.
3. Send Request B using the same cookie to call logout and wait for its response to complete.
4. Release Request A to continue.
5. Verify the chosen policy: either A completes or is rejected at the revocation check.
6. Send Request C with the old cookie to the same instance and another instance; C must not restore the invalidated session.

Cases worth testing:

| Scenario | What to verify |
| --- | --- |
| Logout before new request starts | New request does not restore the old session |
| Request already authenticated, then logout | In-flight request behaves according to policy |
| Request updates attribute concurrently with logout | No stale session unexpectedly saved back; verify via repository/version |
| Request A and logout on two instances | Revocation is shared through the shared repository |
| Logout then resend old cookie | Old session is not restored |
| Remember-me cookie remains after logout | No auto-reauthentication if logout requires remember-me revocation |
| Logout-all | Sessions across all instances are revoked and revocation state updated |
| Async task running | Worker stops at checkpoint or refuses to commit after revocation |
| Temporary Redis/JDBC failure | Application explicitly handles unconfirmed logout state |

Use real Redis/JDBC or Testcontainers for repository tests. Run at least two application contexts if your application deploys across multiple instances. For race tests, use `CountDownLatch`, `CyclicBarrier`, or equivalent test synchronization primitives to ensure Request A truly passed authentication before logout starts. Never rely on random `sleep` calls to stage races.

## 12. Handling errors when logout cannot be confirmed

If the session store is unreachable during logout, the application may be unable to confirm the session was deleted. Never return an unconditional success response if server-side revocation failed in a system requiring revocation guarantees.

Policies to define:

- Block subsequent sensitive requests while the revocation store is unreachable?
- Retry invalidation, and is the retry idempotent?
- Record a pending logout for reconciliation/reprocessing?
- Revoke principal-level credentials via an alternate store?
- What message does the client receive when the server cannot confirm logout?

Clearing the cookie on the response while the backend store is failing may stop the browser from sending the cookie in the current tab, but does not guarantee old cookies in other tabs or devices are revoked. For high-security systems, prefer fail-closed for sensitive actions until revocation state is confirmed.

Do not swallow Redis/JDBC exceptions and treat them as "session not found." Distinguish a deleted session from an unavailable repository. Emit safe logs and metrics without recording session IDs, cookies, or tokens.

## 13. Operational observability

Signals to monitor:

- Logout success/failure counts and repository latency.
- Invalidation errors, timeouts, deadlocks, or serialization errors at request completion.
- Count of authenticated requests continuing past confirmed logout timestamps, if revocation instrumentation exists.
- Count of revocation checks rejecting actions due to mismatched authentication versions.
- Async jobs cancelled or rejected at commit after logout.
- Drift between repository session counts and business principal/device records.
- Rate of stale requests presenting revoked cookies.

Never use session IDs as metric labels or public log identifiers because they are bearer credentials. Use correlation IDs and protected/anonymized principal identifiers per data policy.

## 14. Implementation checklist

- `SessionRepositoryFilter` runs before Spring Security and all filters using `HttpSession`.
- Logout uses `POST` and keeps CSRF protection enabled.
- Logout handlers clear `SecurityContext`, invalidate the session, and clear the right cookies.
- Remember-me cookies/tokens are handled if remember-me is enabled.
- All instances share the repository, namespace, serializer, and timeout.
- Never assume `invalidate` aborts already-authenticated requests or running async jobs.
- For sensitive operations, check revocation/authentication version at the commit point.
- Use appropriate transactions or distributed coordination when strict ordering between logout and commit is needed.
- Test in-flight requests, concurrent session updates, cross-node logout, stale cookies, and repository failures.
- Monitor invalidation errors, races, and post-revocation rejections; never log credentials.

Logout in Spring Session revokes the session so new requests can no longer reuse the old ID. It does not automatically stop already-authenticated requests, clear `SecurityContext` on other threads, or cancel asynchronous work. When security requirements demand blocking in-flight mutations as well, applications must add principal-level or transaction-level revocation checks, define policies per request type, and test races against the actual repository and multi-instance environment.
