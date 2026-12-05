# Testing Behavior When the Repository Throws Exceptions

In a Servlet application, Spring Session replaces `HttpSession` storage with a `SessionRepository` such as Redis or JDBC. `SessionRepositoryFilter` restores the session before the request enters application handling and saves changes according to the response lifecycle. If the repository throws an exception due to a Redis timeout, unavailable database, serialization failure, or schema violation, the application must treat it as an infrastructure incident.

The most important distinction when testing is separating **a missing session** from **an inability to read the session because the repository is failing**. Under the `SessionRepository` contract, `findById` returns `null` when there is no matching session or the session is no longer valid. An exception from the backend means the system could not determine the session state. Never catch the exception and return `null`, because the request could be treated as anonymous and continue down a different code path without reflecting the real failure.

This lesson focuses on testing the entire Servlet path when the repository fails: restoration, creation, saving, deletion, and expiration handling. The goal is to prove failures are clearly observable, data is not leaked, storage failures are not turned into false logouts or false authentications, and an operation requiring durable session state does not report success when saving failed.

## 1. Understanding the error contract of SessionRepository

`SessionRepository` is the synchronous API used in Servlet applications. Its core operations:

| Method | Purpose | Normal outcome |
|---|---|---|
| `createSession()` | Creates a new in-memory session for the request to use | Returns a new session |
| `findById(id)` | Restores a session by ID | Returns the session or `null` if absent/invalid |
| `save(session)` | Saves session state | Completes or throws an exception |
| `deleteById(id)` | Deletes a session | Completes or throws an exception |

Storage errors are typically unchecked exceptions, such as `DataAccessException` from Spring JDBC or Redis client exceptions. Custom repositories may also wrap errors into `SessionStoreUnavailableException` or a dedicated infrastructure exception.

Never conflate these cases:

| Scenario | Meaning | How to handle |
|---|---|---|
| `findById` returns `null` | Session does not exist or is no longer valid | Treat as a request without a session |
| `findById` returns a valid session | Repository restored the session | Proceed according to `SecurityContext` and policy |
| `findById` throws a connection error | Session state could not be determined | Report infrastructure failure; do not pretend the session is missing |
| `findById` throws a deserialization error | Data exists but could not be restored | Record data failure; do not use a corrupted payload |
| `save` throws an error | Session changes were not durably saved | Do not assume the request has new persisted session state |
| `deleteById` throws an error | Session revocation could not be confirmed | Do not claim logout succeeded on the server side |

Verifying this distinction is part of contract testing. If a repository catches backend exceptions and returns `null`, tests must catch that design flaw.

## 2. Points in the request lifecycle where the repository may be called

With Servlet, `SessionRepositoryFilter` wraps the request/response so the application continues using `HttpSession`. Repository operations can happen at different points:

1. Request carries a session cookie: the filter calls `findById` to restore the session.
2. Application calls `getSession(true)`: a new session is created via `createSession`.
3. Controller or service modifies session attributes: data is marked dirty.
4. Response commits or the request ends per filter lifecycle: the repository is called to save changes.
5. Logout or invalidation: the repository must delete the session.

Therefore, testing a controller in isolation may miss `save` or `delete` failures. Requests must run through the full servlet filter chain, including `SessionRepositoryFilter` and the Spring Security filter chain if the application uses authentication.

In a standard setup, `SessionRepositoryFilter` must run before the Spring Security filter chain so `SecurityContextRepository` can read/write the `HttpSession` managed by Spring Session. If a test registers filters manually or constructs MockMvc by hand, confirm the filter order matches the real application.

Do not assume every repository call happens inside the controller. An error can arise during response commit after the controller has already returned. This affects how tests observe exceptions and how the application translates errors into HTTP responses.

## 3. Defining a fail-closed policy

When the repository cannot determine a session, the application must protect sensitive resources in a fail-closed manner. That means disallowing requests that depend on an `Authentication` the server cannot restore and verify per policy.

Principles:

- Do not turn a backend timeout into `findById` returning `null`.
- Do not create an anonymous session and allow the request to access resources requiring login.
- Do not rely on a stale local cache to continue authenticating if policy forbids stale sessions.
- Do not switch temporarily to a local repository while other nodes continue using Redis/JDBC.
- Do not return protected resource content when session store state is undetermined.
- Record infrastructure failures separately from bad credentials or expired sessions.

Fail-closed does not mean every endpoint must stop working. Public endpoints that do not depend on a session can keep serving if the architecture allows it. However, requests requiring session-backed `Authentication` must be rejected or return a temporary error rather than silently falling back to anonymous access.

## 4. Classifying failures to test

A good test suite does not use only a single generic `RuntimeException`. Simulate failure categories with distinct behaviors:

| Failure category | Examples | Testing goal |
|---|---|---|
| Transient | Timeout, connection reset, pool exhausted | Verify bounded timeout/retry and that requests are not mis-authenticated |
| Backend unavailable | Redis down, database unavailable | Verify fail-closed behavior and observable error handling |
| Storage auth/authorization | Redis ACL denied, database permission denied | Detect configuration/permission errors without infinite retries |
| Schema | Missing table/column/index, bad migration | Report clear deployment errors |
| Serialization | Incompatible class, corrupted payload | Refuse to use corrupted session data |
| Transaction | Deadlock, transaction rollback | Verify save success is not reported when commit fails |
| Capacity | Redis OOM, database quota full | Verify create/save failures propagate properly |
| Concurrency | Optimistic conflict or write race | Verify retry/conflict behavior matches defined semantics |

Transient errors may be retried with bounded attempts and deadlines if the operation is safe. Schema or permission errors normally require configuration fixes and should not be retried aggressively. Serialization errors must be logged as incompatible or corrupted data, not treated as a missing session if that hides the fault.

## 5. Testing findById throwing exceptions

This is the most critical case for logged-in requests. Create a valid session, retain the session ID cookie, and configure the repository test double to throw an exception when the filter calls `findById`.

Outcomes to verify:

- The request does not reach a protected controller as an anonymous user.
- Protected content is not returned.
- The exception is recorded or translated into an infrastructure error response per the application's error handling.
- No fallback to a local session or stale authentication data outside policy occurs.
- Logs/metrics contain only the operation, backend, and correlation ID; never the session ID or cookie.

Example with Mockito when testing a component directly:

~~~java
doThrow(new SessionStoreUnavailableException("session store unavailable"))
        .when(repository).findById("known-session");

assertThrows(SessionStoreUnavailableException.class,
        () -> repository.findById("known-session"));
~~~

The snippet above only proves the mock is configured to throw. To test Spring Session's behavior, wire the failing repository into the application context or filter chain and send an HTTP request carrying the matching session cookie.

Do not hardcode a rule that every application must return the exact same status code across every environment. If the exception occurs before `DispatcherServlet`, `@ControllerAdvice` may not catch it because the error happens in a filter. Servlet container error pages, filter-level handlers, or error dispatches may participate. Check the observable response at real runtime; `503` for temporarily unavailable backend or `500` for internal errors are common choices, but never return `200` with missing data.

## 6. Testing createSession throwing exceptions

A request may create a new session when the controller calls `getSession(true)`, when an authentication flow needs to save `SecurityContext`, or when the application writes flash/session attributes. If `createSession` fails, the request has no valid new session to use.

Test cases:

- Endpoint creating a new session while the repository is unavailable.
- Login succeeding on credentials while the repository fails to create/save the session.
- Public requests working without a session; state-changing requests requiring a session handling the failure explicitly.
- No fake session cookie emitted as if a durable session were created.

If the application uses form login, the error can occur during `SecurityContext` creation or save depending on configuration and lifecycle. Tests must verify the final outcome: the next request must not become authenticated with a session that does not exist in the repository.

Do not merely check whether the controller calls `createSession`. Send the next request using the cookie from the previous response and verify the repository can restore the session along with `Authentication`. That is a durable end-to-end check.

## 7. Testing save throwing exceptions

`save` can be called when a session is created or modified. In Servlet apps, saving may happen when the response commits or the filter finishes its lifecycle, so exceptions can occur after controller logic has run.

A save failure test should:

1. Send a request that modifies a session attribute.
2. Configure the repository to throw on `save`.
3. Observe the final exception/response after the response lifecycle completes.
4. Use a new request or inspect the repository directly to verify the unsaved change does not appear as durable state.
5. Verify no misleading success logs are emitted.

Do not assume every partially sent response can be changed into a `5xx`. If the response already committed before the failure was detected, the container may only log the error or close the connection. Therefore, tests must cover both pre-commit failures and commit-time failures. Application design should avoid sending critical business confirmations before mandatory writes complete.

The session is not the source of truth for business transactions. If a business transaction already committed while saving the session failed, the business transaction may still have succeeded. APIs need idempotency and status lookup capabilities so clients do not create duplicate transactions on retry.

## 8. Testing deleteById throwing exceptions during logout

Logout has at least two goals: clearing `SecurityContext`/`Authentication` from the current context and revoking the session on the server side. If `deleteById` fails, clearing the cookie in the browser does not prove the session was revoked. A copy of the old cookie may still work if the session remains in the repository.

A logout failure test should:

- Log in and retain the session ID.
- Configure the repository to throw on `deleteById`.
- Invoke the logout endpoint.
- Observe the response/error per the logout handler configuration.
- Resend the old session ID from an independent client.
- Verify protective policy applies while revocation is unconfirmed.

If security requirements demand immediate revocation, use a revocation marker or credential/session version in a datastore with appropriate consistency. Markers must be checked on protected requests and have an expiration/cleanup mechanism. This is an application-level addition; Spring Session repositories do not automatically create revocation markers when `delete` fails.

Do not report logout as complete if the server has not confirmed session invalidation or an alternative revocation mechanism has not been verified. If the logout response cleared the cookie while `delete` failed, emit warnings and handle it so users are not misled into thinking all copies of the session ID are void.

## 9. Distinguishing expired sessions from repository errors

An expired session is a normal business outcome. The repository may return `null` after checking expiry and cleaning up according to its implementation. Backend unavailability is an infrastructure failure; the repository cannot determine whether the session still exists.

| Scenario | Expected outcome |
|---|---|
| Session ID not in store | Request has no session |
| Session exceeded `maxInactiveInterval` | Request has no valid session |
| Redis/JDBC unreachable | Session-dependent request encounters an infrastructure error |
| Session payload fails deserialization | Data/serialization error is observed, not treated as anonymous |
| Cleanup job fails while `findById` still checks expiry | Expired session is still not returned as valid |

With JDBC, an expired record may remain in the table until the cleanup job runs, yet the repository must check expiry when looking up by ID. With Redis, key expiration and events can lag; do not rely solely on notifications to decide if a session is valid. Tests must distinguish logical state from whether physical data has been purged.

## 10. Building a repository test double with toggleable failures

A useful technique is wrapping the real repository with a decorator that can throw exceptions per operation. The test double must preserve normal behavior when no failure is armed and throw only on the selected method.

~~~java
enum RepositoryOperation {
    CREATE, FIND, SAVE, DELETE
}

final class FailingSessionRepository
        implements SessionRepository<MapSession> {

    private final SessionRepository<MapSession> delegate;
    private final AtomicReference<RepositoryOperation> failOn =
            new AtomicReference<>();

    FailingSessionRepository(SessionRepository<MapSession> delegate) {
        this.delegate = delegate;
    }

    void failOn(RepositoryOperation operation) {
        failOn.set(operation);
    }

    void recover() {
        failOn.set(null);
    }

    private void maybeFail(RepositoryOperation operation) {
        if (failOn.compareAndSet(operation, null)) {
            throw new SessionStoreUnavailableException(
                    "Injected repository failure: " + operation);
        }
    }

    @Override
    public MapSession createSession() {
        maybeFail(RepositoryOperation.CREATE);
        return delegate.createSession();
    }

    @Override
    public MapSession findById(String id) {
        maybeFail(RepositoryOperation.FIND);
        return delegate.findById(id);
    }

    @Override
    public void save(MapSession session) {
        maybeFail(RepositoryOperation.SAVE);
        delegate.save(session);
    }

    @Override
    public void deleteById(String id) {
        maybeFail(RepositoryOperation.DELETE);
        delegate.deleteById(id);
    }
}
~~~

This is an illustrative test-double pattern. `SessionStoreUnavailableException` is an application-defined exception; imports and bean wiring must be added per project. `compareAndSet` triggers the failure once for the chosen operation, allowing tests to observe retries or subsequent requests.

In integration tests, place this decorator in the exact repository slot actually used by `SessionRepositoryFilter`. Avoid injecting the test double only into a service while the filter still uses another repository. When using Spring Boot auto-configuration, check bean overriding/`@Primary` and confirm the filter receives the right bean.

## 11. Example testing via MockMvc

MockMvc can run requests through Spring MVC and the filter chain when configured with `WebApplicationContext`. With Spring Boot, `@SpringBootTest` and `@AutoConfigureMockMvc` are commonly used to keep configuration close to the real application.

Conceptual example testing a failure while restoring a session:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class SessionRepositoryFailureMvcTests {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    FailingSessionRepository failingRepository;

    @Test
    void repositoryReadFailureMustNotReachProtectedController()
            throws Exception {
        failingRepository.failOn(RepositoryOperation.FIND);

        assertThrows(ServletException.class, () ->
                mockMvc.perform(get("/private")
                        .cookie(new Cookie("SESSION", "known-session"))));
    }
}
~~~

The test shows an exception can escape MockMvc if no error dispatch/handler translates it. In an application with error mapping, replace `assertThrows` with assertions on the appropriate status/body. Do not use a single assertion across all configurations; what must be proven is that protected endpoints do not return data and infrastructure failures are recorded.

The cookie name in the example must match the application's `CookieSerializer`/`HttpSessionIdResolver`. `known-session` should be prepared from the repository test fixture before arming the failure if filters or resolvers expect corresponding data.

If the MockMvc setup does not run `SessionRepositoryFilter`, this test cannot verify Spring Session. Verify the filter is present in `FilterChainProxy`/servlet filter registrations of the test context, or use an embedded servlet container with a real HTTP client.

## 12. Testing save failures at response completion

To catch failures happening when the response commits, create a test endpoint that only mutates the session:

~~~java
@PostMapping("/test/session-value")
ResponseEntity<Void> updateSession(HttpServletRequest request) {
    request.getSession(true).setAttribute("theme", "dark");
    return ResponseEntity.noContent().build();
}
~~~

Then configure the repository to fail on `SAVE` and send a POST through the full filter chain. Depending on commit timing, MockMvc may throw an exception or the response may already be committed. The test should record the actual behavior and verify a new request does not read back `dark` as though the save succeeded.

In production-like tests, use embedded Tomcat/Jetty/Undertow and an HTTP client to observe responses, logs, and connections. Certain commit/flush differences are not fully simulated by mock requests/responses.

## 13. Testing logout failures and replay

Logout has side effects across `SecurityContext`, the repository, and cookies. A strong test must retain the old cookie before logging out, because a normal browser will overwrite or delete the cookie after the response.

Sequence:

1. Log in through the real endpoint and capture the session cookie.
2. Call a protected endpoint to verify the cookie works.
3. Arm a `DELETE` failure in the repository test double.
4. Call logout and record the response/exception.
5. Disarm the failure or recover the backend.
6. Resend the old cookie from a client that does not share a cookie jar.
7. Verify the outcome matches actual revocation state; if delete failed, alternative protection or warnings must be active.

Maintain two separate tests:

- **Delete succeeds:** the old session ID can no longer be restored and the cookie is cleared.
- **Delete fails:** the application does not record revocation success; monitoring sees warnings and supplementary protective policies apply.

Do not write a test that only asserts logout returns `200` and concludes the session was deleted. Check repository state or test replaying the old ID.

## 14. Retries must be bounded and idempotent

Retries can help when Redis/the database hits transient failures, but retrying every operation indefinitely pins request threads, exhausts connection pools, and amplifies incidents.

| Operation | Retry characteristics | What to guarantee |
|---|---|---|
| `findById` | Usually safe for bounded retries | Total deadline fits the request; never convert errors into `null` |
| `createSession` | May create a new ID/session if the first call wrote before the response errored | Clear ID/operation semantics; avoid orphaned sessions |
| `save` | Can write repeatedly, but verify whether updates are idempotent | Versioning/CAS or upsert with clear semantics |
| `deleteById` | Repeated deletes are usually idempotent if the contract allows | Never report success before knowing final state |

If using Resilience4j or backend client retries, configure only one intentional retry layer with backoff and jitter. Never stack multiple retry layers that multiply attempts exponentially. Distinguish transient errors from permission, schema, or serialization errors that retries cannot fix.

## 15. Do not use a local fallback to mask a repository outage

A fallback like "if Redis fails, switch to `MapSessionRepository`" can cause one node to create local sessions while other nodes still use Redis. Users will suffer random logouts depending on which node they hit, and some nodes may not enforce the same revocation policies.

A fallback is valid only if it is an explicitly designed degraded mode with limited functionality, does not preserve `Authentication` or sensitive permissions outside the authoritative store, and is thoroughly tested. In most session-authenticated applications, returning a temporary error for requests needing a session is safer than silently switching to a different store.

## 16. Testing against a real backend

Test doubles prove the application reacts to injected exceptions, but they do not emulate all network failures, timeouts, transactions, or connection pools. Add integration tests with a production-equivalent backend:

| Backend | How to induce failure in tests | What to observe |
|---|---|---|
| Redis | Stop container, block connection, set short timeout, or deny ACL | Redis client exceptions, retries, timeouts, and responses |
| JDBC | Stop database, revoke permissions, exhaust connection pool, or hit transaction timeout | `DataAccessException`, rollbacks, and pool recovery |
| Serialization | Store incompatible payload or make converter throw | Session is not treated as missing |
| Network | Proxy fault injection or controlled disconnect | Failure detection latency and fail-closed behavior |

Testcontainers can provide isolated Redis/databases for integration tests. For network faults, use proxy/fault injection in the test environment; never disrupt shared developer backends or other environments.

After the backend recovers, verify the repository can serve new requests, the connection pool re-establishes connections, and circuit breakers do not stay open past their expected window. Do not test only the moment of failure; test recovery as well.

## 17. Multi-instance testing

Spring Session is typically used to share sessions across nodes. When the repository fails, verify all instances behave consistently:

1. Log in via node A and save the cookie.
2. Send the next request via node B to confirm the session is shared.
3. Make the repository unavailable to one node or the entire cluster per the test scenario.
4. Send a request with the old cookie through each node.
5. Verify no node treats the store error as a missing session and permits an improper flow.
6. Recover the backend and verify session/revocation matches stored state.

If only one node loses connectivity, check whether the load balancer keeps routing requests to that node. Health/readiness checks can take a node out of rotation when it cannot serve session-dependent requests. Do not report healthy readiness if the application cannot perform core session-dependent functions.

## 18. Filter errors differ from controller errors

`SessionRepositoryFilter` sits before `DispatcherServlet`. Therefore, exceptions during session restoration can occur before any controller is called. `@ControllerAdvice` typically handles only exceptions flowing through `DispatcherServlet`'s handling mechanism; it does not automatically cover every exception thrown by an earlier servlet filter.

To handle errors properly:

- Use error pages/Servlet container error dispatch or appropriate filter-level exception handling.
- Maintain the exact filter order.
- Map infrastructure errors to a consistent response without exposing stack traces.
- Log with a correlation ID and operation name.
- Ensure responses contain no sensitive data.
- Test through an embedded container, not only controller unit tests.

If an error occurs after the response has committed, changing the status/body cannot be guaranteed. Detect and complete required operations before sending a successful response whenever possible, and emit metrics/logs for late commit failures.

## 19. Observability and alerting

Track:

- Error counts by repository operation: create, find, save, delete.
- Rates of timeouts, connection refused, pool exhaustion, and serialization failures.
- Repository latency and retry counts.
- Number of requests failed due to the session store.
- Failed logout/delete counts.
- Session lookups returning missing versus lookups throwing exceptions.
- Recovery time after a backend outage.
- Number of nodes failing readiness due to the session repository.

Never use session IDs as metric labels, as cardinality is huge and credentials could leak. Never log cookies or headers containing IDs. Use operation, backend type, exception class, node ID, and sanitized correlation IDs.

Alerts should distinguish sustained outages from single isolated timeouts. Rising find/save error rates warrant high-severity alerts because login, authentication, and user state are affected. Evaluate cleanup job failures separately since the repository may still enforce expiry inside `findById`.

## 20. Minimum testing matrix

| ID | Failure point | Setup | Outcome to verify |
|---|---|---|---|
| R-01 | `findById` | Returns `null` | Request has no session and is not treated as authenticated |
| R-02 | `findById` | Throws timeout | Infrastructure failure observed; protected endpoint returns no data |
| R-03 | `findById` | Throws serialization exception | Not treated as a missing session |
| R-04 | `createSession` | Throws error | No fake successful cookie/session is emitted |
| R-05 | `save` | Throws error before commit | Session changes are not treated as saved |
| R-06 | `save` | Throws error on response commit | Late error recorded; durable success not reported |
| R-07 | `deleteById` | Throws error on logout | Revocation success not claimed; replay tested |
| R-08 | `deleteById` | Succeeds | Old ID does not restore session |
| R-09 | expiration | Session expired | Repository does not return a valid session |
| R-10 | recovery | Backend recovers | New requests work without restarting nodes if client supports |
| R-11 | multi-node | A and B share store | Every node applies consistent error/revocation outcomes |
| R-12 | fallback | Backend down | No silent switch to a local session store |

The test suite should run periodically against a real backend and in pipelines before upgrading Spring Session, Spring Security, Redis clients, or JDBC drivers.

## 21. Common mistakes when writing tests

| Mistake | Why it is insufficient | Fix |
|---|---|---|
| Mocking controller/service instead of repository | Does not go through `SessionRepositoryFilter` | Inject failures into the repository bean used by the filter |
| Testing only `findById` returning `null` | Does not test storage exceptions | Add timeout/unavailable/serialization failures |
| Asserting only status `500` | Does not prove protected data was withheld | Assert body, controller invocation, and `Authentication` |
| Asserting only logout returns `200` | Cookie may be cleared while server session persists | Replay old ID and inspect the repository |
| Writing only unit tests | Does not simulate filter order and response commit | Add MockMvc filter-chain and embedded-container tests |
| Catching exceptions and returning `null` | Hides backend outages | Preserve classified exceptions and error mapping |
| Retrying infinitely | Can exhaust thread/connection pools | Deadlines, backoff, retry limits, and circuit breakers |
| Testing on a single node only | Misses store/namespace mismatches | Alternate requests across instances |
| Logging cookies for debugging | Exposes bearer credentials | Redact and use correlation IDs |

## 22. Testing execution workflow

1. Identify the actual repository bean used by `SessionRepositoryFilter`.
2. List the operations and exceptions that can occur.
3. Write contract tests for missing, expired, and storage failure cases.
4. Use a repository decorator to inject per-operation failures.
5. Run MockMvc through the entire filter chain.
6. Run embedded-container tests for response commit and error dispatch.
7. Run integration tests with real Redis/JDBC and fault injection.
8. Run multi-instance tests and replay old cookies.
9. Verify metrics, logs, alerts, and recovery once the backend comes back up.
10. Document status codes, retry policies, and runbooks for the application.

## 23. Concluding principles

- `null` from `findById` means no session; an exception means state could not be determined due to an error.
- Never turn a backend outage into an anonymous session or an undesigned local fallback.
- Test `create`, `find`, `save`, and `delete`; each operation has its own failure timing.
- Test through `SessionRepositoryFilter` and the Spring Security filter chain.
- Confirm that `save` errors can occur during response commit after controller code has finished.
- Confirm logout completes only when the session is revoked or an alternative revocation mechanism is verified.
- Replay old cookies after logout/expiration to prove the ID can no longer be used.
- Use real backends, fault injection, and multiple instances to test timeouts, transactions, and recovery.
- Bound retries and distinguish transient failures from configuration/data errors.
- Never log session IDs, cookies, or `SecurityContext`.

Testing repository failures must prove the application preserves the boundary between a non-existent session and an unreachable session store. When the repository throws an exception, requests relying on session authentication must enter an observable error path and must never be granted access based on undetermined state. When `save` or `delete` fails, the application must accurately reflect that data was not persisted or not revoked. Only testing across the filter chain, response lifecycle, real backends, and multiple instances reveals whether that behavior holds in a live Servlet environment.

## References

- Spring Session – HttpSession integration: https://docs.spring.io/spring-session/reference/http-session.html
- Spring Session – SessionRepository API: https://docs.spring.io/spring-session/docs/current/api/org/springframework/session/SessionRepository.html
- Spring Framework – Servlet filters: https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html
- Spring Boot – Testing Spring Boot applications: https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html
- Testcontainers for Java: https://java.testcontainers.org/
