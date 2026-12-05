# Designing Safe Behavior When Authentication State Cannot Be Read or Written

Spring Session stores session state in a data store such as Redis or JDBC so multiple application instances can restore the same HttpSession and SecurityContext. The session store therefore sits directly on the authentication path. When Redis loses connectivity, the database overloads, requests time out, or write operations fail, the application cannot assume the user is unauthenticated or that an authentication operation succeeded.

Safe design must distinguish three situations:

- **Session does not exist or has expired:** the repository operates normally yet finds no matching session. This is typically an anonymous request or one requiring re-authentication.
- **Cannot read session:** the repository fails to return a result due to an infrastructure error. Authentication state is unknown; this error must never be treated as a nonexistent session.
- **Cannot write or delete session:** the application cannot confirm that the new state was saved or revoked. It must never report login, privilege updates, or log-out-all-devices as successful when required persistence operations remain unconfirmed.

This lesson focuses on failing closed for operations requiring authentication state, handling session read/write/delete failures, designing timeouts and retries, containing blast radius during session store outages, and fault-injection testing in multi-instance systems.

## 1. The Session Store Sits on the Authentication Path

In Servlet applications, Spring Security typically stores SecurityContext inside HttpSession. Spring Session replaces the container's default session storage with a shared repository. A request carrying a session ID cookie generally passes through these steps:

1. SessionRepositoryFilter reads the session ID via HttpSessionIdResolver.
2. The filter asks the repository to load the session from Redis/JDBC.
3. Spring Security restores SecurityContext from the session.
4. Authorization checks Authentication and authorities.
5. When the request modifies the session, Spring Session saves changes according to flush/save mode.
6. The response completes per filter and session repository lifecycles.

~~~mermaid
flowchart TD
    A[HTTP request + session cookie] --> B[SessionRepositoryFilter]
    B --> C{Repository readable?}
    C -->|Yes| D{Session exists and valid?}
    C -->|No: timeout/store error| X[Authentication state unknown]
    D -->|No| G[Anonymous or login required]
    D -->|Yes| E[Restore SecurityContext]
    E --> F[Spring Security authorization]
    F --> H[Controller / service]
    H --> I{Session modified?}
    I -->|Yes| J[Save session]
    J --> K{Write confirmed?}
    K -->|Yes| L[Complete response]
    K -->|No| Y[Do not confirm operation succeeded]
    I -->|No| L
    X --> Z[Fail closed for authenticated routes]
~~~

If the session store is unavailable, the application cannot tell whether the cookie points to a valid session. Treating connection errors as "no session" can mask outages, lose authentication state, and cause inconsistent behavior across nodes.

## 2. Distinguishing Session Misses from Repository Failures

This is the single most important distinction in error-handling design:

| Situation | Meaningful Outcome | Appropriate Behavior |
| --- | --- | --- |
| No session cookie | Request carries no session ID | Create new session when needed; protected routes require login |
| Cookie carries nonexistent ID | Repository reads cleanly yet finds no session | Treat as unauthenticated; require login if route needs it |
| Session expired | Repository or expiration logic determines session is invalid | Do not restore old Authentication |
| Redis/JDBC timeout on read | Unknown whether session exists | Report service unavailable for auth-dependent routes |
| Session deserialization error | Cannot restore trustworthy state | Fail closed; record data compatibility error |
| Error saving session | Cannot confirm new state was persisted | Do not report session-saving operation as successful |
| Error deleting/invalidating | Cannot confirm session was revoked | Do not declare logout/revocation complete |

findById returning empty when a session does not exist differs fundamentally from a repository call ending in an exception. Similarly, a session deleted by TTL is not the same as a Redis read timing out.

Never catch all exceptions and convert them into Optional.empty(), Mono.empty(), or anonymous Authentication. Doing so turns infrastructure failures into wrong business outcomes and blinds monitoring to outages.

## 3. Fail-Closed Principle for Authentication State

Fail-closed means that when required state cannot be verified, the application rejects the protected operation. With Spring Session, if the session store cannot be read, the application cannot prove the current request holds valid Authentication.

Applying the principle:

- Authenticated routes must never proceed merely because the session store errored.
- Public routes may continue if they genuinely do not depend on session state or personalized data.
- Never replace the shared repository with a temporary local session.
- Never trust stale cached Authentication without validity checks if policy requires immediate revocation.
- Never return success for session creation or auth-state updates before writes are confirmed.
- Never declare logout/revocation complete before deletes are confirmed.

Fail-closed does not mean every endpoint in the application must halt. A public help page or health endpoint requiring no login state can continue serving. However, endpoints for viewing profiles, making payments, administration, or fetching private data must deny access when Authentication cannot be verified.

### 3.1. Never Silently Turn Store Errors into Anonymous Requests

If a valid cookie arrives while Redis is unreachable, the request cannot reliably be classified as anonymous. Returning a login page as if the session expired confuses users and masks infrastructure failures.

Distinguish responses:

- 401 Unauthorized: no valid Authentication or invalid credentials under normal system operation.
- 403 Forbidden: authenticated, yet lacking permission for the action.
- 503 Service Unavailable: cannot reach the authentication state store required to decide the request.

Applications may choose error pages or API responses matching their UI, while preserving the semantic distinction. Never return internal Redis hostnames, SQL details, credentials, or stack traces to clients.

## 4. Behavior When Sessions Cannot Be Read

Read failures can arise at several points:

- Failing to acquire a connection from the pool.
- DNS, network, TLS, or firewall breaking connections to Redis/database.
- Ongoing Redis failover or database failover.
- Read command timeout.
- Session data incompatible with the serializer.
- Database deadlocks or query errors.

When failures occur before controllers execute, the application must handle errors at the proper filter/servlet container layer. ControllerAdvice only catches exceptions passing through the Spring MVC dispatcher; it is not guaranteed to intercept exceptions thrown earlier inside SessionRepositoryFilter or the Spring Security filter chain.

One implementation pattern places servlet filter/container error handling around the session and security filters, or configures appropriate error dispatches. Error-handling filters must check that the response is uncommitted before setting status/body. Once committed, status cannot be changed; only cleanup and internal error logging remain.

Never write a broad catch Exception block that returns 401. Identify only classified repository/data-access infrastructure errors; programming bugs or unknown errors should route through general error handling and separate observability.

Example response body on session store failure:

~~~json
{
  "type": "about:blank",
  "title": "Session service unavailable",
  "status": 503,
  "detail": "Authentication state is temporarily unavailable. Please try again later."
}
~~~

Responses must contain no session IDs, cookies, SQL statements, Redis endpoints, credentials, or internal exception messages. Retry-After may be returned if the system has a suitable recovery estimate.

## 5. Behavior When Sessions Cannot Be Created or Written

Passing password verification does not mean the user holds a session usable on the next request. After authentication, Spring Security and Spring Session must save the SecurityContext/session and issue the corresponding cookie.

If save fails:

- Never return a response implying login succeeded normally.
- Never send a cookie carrying a session ID the server has not confirmed it can restore.
- Never stash Authentication in local memory to "rescue" the next request.
- Return a temporary service error, typically 503, and log the internal cause.
- On an ambiguous write timeout, treat state as unknown; the server may have persisted the session while the acknowledgement was lost.

Write timeouts are a special case: a client lacking confirmation does not guarantee Redis skipped the write. The session may have been saved while the response/cookie never reached the browser. When repositories use random session IDs and finite TTLs, orphaned entries expire naturally; never issue the session ID to clients when the application cannot confirm persistence state.

When updating session attributes mid-request, responses should report success only after the session save lifecycle completes per repository contract and flush mode configuration. Spring Session may save at request end or write immediately; understand your active configuration. Never fire-and-forget subscribe or return early before a business-critical save finishes.

## 6. Behavior When Sessions Cannot Be Deleted or Invalidated

Logout and session revocation are also write/delete operations on the session store. If the repository fails to delete:

- Never declare the session revoked.
- Never assume clearing the browser cookie suffices to revoke the server-side session.
- Never fall back to deleting a local session while Redis/JDBC still retains the session.
- Record the incomplete revocation and execute retries/reconciliation per policy.
- For locked or compromised accounts, use an independent account status/security version to reject sensitive requests while session deletion remains pending.

Clearing client cookies reduces further sending by the browser, yet copied cookies can still be used while the session remains in the repository. Thus, cookie clearing never replaces server-side invalidation.

If a logout request cannot invalidate the session due to a store outage, you cannot guarantee subsequent requests will be rejected across every node. Return service unavailable and explain that logout has not been confirmed. For high-security policies, maintain account-level revocation or security epochs checked by all nodes independently of the failing session store.

## 7. Never Fall Back to Local Sessions

An anti-pattern occurs when, upon Redis failure, each instance creates local sessions so users can keep working. This breaks the shared-session assumption:

1. User sends request 1 to node A; A creates a local session.
2. Next request lands on node B; B lacks A's session and creates another session.
3. Logging out on A cannot delete B's local session.
4. When Redis recovers, local sessions do not automatically merge into shared data.
5. Privileges and authentication states diverge across nodes.

Local fallback raises risks of session fixation, stale authorization, and broken centralized revocation. It also makes application behavior depend on which node the load balancer picks.

If a degraded mode is needed, explicitly design which routes can operate without sessions. For example, public informational pages or public read-only tasks may continue. Authenticated routes must reject requests when sessions cannot be verified.

## 8. Retries, Timeouts, Circuit Breakers, and Bulkheads

When the session store slows down or disconnects, unbounded retries worsen the outage. Each request ties up threads, connections, or waiting resources; multiple nodes retrying together trigger a retry storm.

Design should include:

- **Short, bounded timeouts:** cap Redis/JDBC command wait times and connection acquisition times.
- **Selective retries:** retry only transient errors and safe-to-retry operations.
- **Backoff and jitter:** avoid all instances retrying in lockstep.
- **Circuit breakers:** once failures cross a threshold, stop flooding the store and fail fast.
- **Bulkheads/connection pool limits:** prevent session store issues from exhausting request-handling resources.
- **Queue bounds:** prevent unbounded buildup of waiting requests.

Never retry serialization errors, misconfigurations, incompatible schemas, or authentication failures as if they were transient network glitches.

For saves reusing the same session ID, retries may be safer than operations with external side effects, yet timeout ambiguity and repository semantics still matter. Never retry new-session creation if each retry mints a different ID without cleaning up prior entries.

Example timeout configuration to tune for your active client and pool:

~~~yaml
spring:
  data:
    redis:
      timeout: 2s
      connect-timeout: 1s
~~~

Property names here illustrate certain Spring Boot lines; verify your exact version and Redis client. JDBC requires separate configuration for connection pools, query timeouts, and transaction timeouts.

## 9. Circuit Breakers Must Never Open the Door on Protected Routes

A circuit breaker can transition to the open state when store failures persist. Session reads then fail fast instead of waiting out per-request timeouts.

For routes requiring Authentication, an open circuit breaker must produce an unverified authentication state, rejecting the route. Never configure fallbacks returning true, fabricating default principals, or reusing stale cached sessions indefinitely.

Valid fallbacks include:

- A 503 response with a generic message.
- A public maintenance page.
- Health/readiness endpoints signaling the instance is unready for authenticated traffic.
- Continuing only routes explicitly designed as public and sessionless.

Circuit breakers do not make authorization decisions. Authorization must still fail closed whenever authentication data cannot be read.

## 10. Caching Authentication and Stale State Risk

Some applications cache user details, authorities, or security versions to cut queries. Caching can help serve certain reads during database slowdowns, but must never act as an indefinite substitute for the session repository.

Risks:

- Caches retain old roles after an administrator revokes privileges.
- Caches keep an account enabled after lockout.
- Node A receives invalidation while node B does not.
- Cache TTL exceeds the window permitted by policy for stale privileges.
- During a store outage, cache fallbacks cannot tell whether cached entries remain valid or are stale.

If business rules permit bounded stale reads, enforce strict TTLs, invalidation mechanisms, and define exactly which routes may use cached data. For payments, administration, sensitive data, or irreversible actions, verify current state from an authoritative source or a sufficiently consistent security version.

Never cache the entire SecurityContext in local memory just to keep serving authenticated requests when the session store goes down, unless a separate authentication architecture has been explicitly designed and reviewed.

## 11. Security Versions to Support Independent Revocation

When old sessions must be blocked even while the session repository fails, store a securityVersion or credentialVersion on the account record in an independent data source:

~~~text
Account:
  principal = alice
  enabled = true
  securityVersion = 42

Session:
  principal = alice
  securityVersion = 42
~~~

When locking accounts, changing passwords, or revoking critical privileges, increment the version in the authoritative source. Sensitive requests compare the session's version against the current version:

~~~java
if (!account.isEnabled()
        || sessionSecurityVersion != account.getSecurityVersion()) {
    throw new ReauthenticationRequiredException();
}
~~~

This snippet illustrates the rule only; handle types, nulls, caching, transactions, and session version retrieval according to your real model.

If the version source itself is unreachable, session validity cannot be confirmed; sensitive routes must still fail closed. When caching versions, align TTLs and invalidation with revocation targets. Security versions decouple part of revocation control from the session store, yet do not solve every outage on their own.

## 12. Distinguishing Authentication Errors from Infrastructure Errors

Never return the exact same response for every situation:

| Situation | Typically Appropriate HTTP Semantics | Internal Logging |
| --- | --- | --- |
| Wrong password | 401 or login failure flow | Authentication failure |
| No session on protected route | 401 or login redirect | Anonymous request |
| Authenticated yet lacking permission | 403 | Authorization denied |
| Session repository timeout | 503 | Store unavailable/timeout |
| Session deserialization error | 503 or classified service error | Serialization incompatibility |
| Session save failure on login | 503 | Session persistence failure |
| Session delete failure on logout-all | 503 or tracked pending state | Revocation incomplete |

External responses should stay concise and reveal no infrastructure details. Internal logs should capture correlation ID, node ID, read/write/delete operation, error category, and timing. Never log session IDs, cookies, tokens, passwords, or SecurityContext contents.

## 13. Handling Errors in the Filter Chain

Some errors occur before controllers run, so ControllerAdvice is not the sole mechanism. Understand filter ordering:

- SessionRepositoryFilter must wrap requests so Spring Security interacts with Spring Session-managed sessions.
- Error handlers must sit where they can catch exceptions from session and security filters.
- If an exception occurs after the response commits, status cannot be changed to 503.
- If errors throw during async dispatches, handle async lifecycles properly.

You can use servlet error mappings or a dedicated filter ordered appropriately to translate classified session-store errors into 503 responses. Verify filter order against real Spring Boot/Spring Session filter registrations; never copy a fixed Order integer blindly.

Pseudocode example for an outer filter-chain error handler:

~~~java
try {
    filterChain.doFilter(request, response);
}
catch (SessionStoreUnavailableException ex) {
    if (!response.isCommitted()) {
        response.resetBuffer();
        response.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
        response.setContentType("application/problem+json");
        response.getWriter().write(
            "{\"title\":\"Session service unavailable\",\"status\":503}");
    }
    else {
        throw ex;
    }
}
~~~

SessionStoreUnavailableException is an application-defined exception produced after classifying repository errors; it is not a built-in Spring Session class. Real implementations must place this inside a properly ordered filter wrapper with logging and async handling.

## 14. Behavior per Critical Business Flow

### 14.1. Login

- Wrong credentials while the identity store works: return normal authentication failure.
- Valid credentials while session save fails: do not create local login state; return temporary service error.
- Issue the session cookie only after the session saves per repository contract.
- On ambiguous write timeouts, withhold the cookie and let unused entries expire via TTL or cleanup.

### 14.2. Authenticated Requests

- Session read succeeds: proceed with normal authentication/authorization.
- Session missing or expired: treat as anonymous.
- Store unreadable: reject authenticated routes with a service error; never silently downgrade to anonymous.

### 14.3. Changing Privileges or Authentication Attributes

- Write the change to the authoritative data source.
- Save the security version or session state per policy.
- Return success only once mandatory writes are confirmed.
- If one part commits while another fails, record incomplete state and run reconciliation.

### 14.4. Logout and Revoke-All

- Invalidate/delete sessions in the shared repository.
- Clear client cookies via the resolver, without treating that as proof server-side deletion succeeded.
- If deletion fails, do not report revocation complete.
- On account compromise, lock the account or bump the security version via an independent source to block new requests while retrying revocation.

### 14.5. Public Routes and Health Checks

- Public routes independent of sessions may keep serving.
- Personalized routes must never silently return anonymous data if doing so alters business meaning.
- Liveness can remain passing while the process stays healthy.
- Readiness should report unready for session-dependent traffic when the required store is unavailable, integrated with the application's health indicators.

## 15. Health Checks and Readiness

Do not check only whether the process is alive to conclude the application is ready to serve authentication. When the session store is a mandatory dependency, readiness must reflect dependency reachability per policy.

Distinguish:

- **Liveness:** JVM/process is running and does not need a restart.
- **Readiness:** instance can accept its assigned traffic classes.
- **Dependency health:** whether Redis/JDBC can execute required operations.

If Redis suffers a transient outage, liveness can stay healthy to prevent orchestrator restart loops. Readiness can flip unready so the load balancer stops sending session-dependent requests. If the application serves independent public routes, finer-grained health/routing policies may be preferable to pulling the entire process out of rotation.

Health checks must never create real sessions or write user authentication data. Use lightweight health indicators with short timeouts that do not burden the store.

## 16. Observing Session Store Errors

Track at minimum:

| Metric | What to Detect |
| --- | --- |
| Session read latency | Redis/JDBC slowing down before requests time out |
| Session read errors | Inability to restore Authentication |
| Session save errors | Logins or session updates failing to persist |
| Session delete errors | Incomplete logouts/revocations |
| Connection pool exhaustion | Failure to obtain connections even when store may be up |
| Circuit breaker state | Store isolated after consecutive errors |
| Retry count | Detecting retry storms or flaky dependencies |
| 503s from session store | Real user impact on authenticated routes |
| Serialization failures | Nodes incompatible with stored session data |
| Revoke backlog | Pending revocation commands |

Tag metrics by operation and node, never by session ID or username. Logs use correlation IDs to link requests and store failures. Alerts should separate read failures, write failures, delete failures, and open circuits because their business impacts differ.

## 17. Fault-Injection Testing

Unit tests with mocked repositories verify exception-handling code, but cannot prove real timeouts, connection pools, or failovers. Build integration tests against Redis/JDBC test instances with fault injection.

Scenarios:

1. **Read timeout:** log in first, then make Redis/JDBC unreachable; requests with the old cookie must not enter protected controllers and must not be treated as normal session misses.
2. **Normal session miss:** delete a session while the store stays healthy; requests must be treated as anonymous, distinct in response/metrics from outages.
3. **Login save failure:** valid credentials while repository writes fail; responses must not report login success or issue usable cookies.
4. **Ambiguous write timeout:** simulate client timeout after the server may have received the write; verify the application neither sends cookies nor reports false success.
5. **Logout delete failure:** repository fails to delete; API must not declare logout-all complete and must record pending/failed revocation.
6. **Recovery:** restore the store; new requests can read validly saved sessions, while pending revocations resolve per policy.
7. **Circuit breaker open:** protected routes fail fast without relying on stale cached Authentication; independent public routes keep working if permitted by design.
8. **Multi-instance:** nodes A and B share a repository; outage/recovery behaves consistently with no local fallback.
9. **Serializer mismatch:** a node fails to read a session from another version; error is classified properly without silently degrading to anonymous.
10. **Readiness:** session store failure reflects accurately in readiness for authentication traffic while liveness avoids restart loops.
11. **Security version:** stale session versions are rejected when account version increments; if the version store also fails, sensitive routes still fail closed.
12. **No data leaks:** responses and logs contain no cookies, session IDs, tokens, credentials, or stack traces.

Use test containers, network fault proxies, or controlled service stop/start hooks to inject faults reliably. Use bounded timeouts, latches, or polling; avoid long Thread.sleep calls and timing-flaky tests.

## 18. Common Design Mistakes

- **Turning all repository errors into empty sessions:** masks outages as anonymous traffic and hides auth failures.
- **Failing open on protected routes:** letting requests proceed when Authentication cannot be verified.
- **Falling back to local sessions:** creates divergent state across instances and breaks centralized revocation.
- **Returning login success before save:** browser gets a cookie that other nodes cannot restore.
- **Reporting logout success when delete fails:** old sessions remain usable.
- **Clearing only browser cookies:** stolen copies can still access the server-side session.
- **Infinite retries:** exhaust connections/threads and amplify outages.
- **Using stale caches indefinitely:** revoked privileges remain accepted.
- **Relying solely on ControllerAdvice:** misses errors thrown before Spring MVC controllers.
- **Readiness checking only the JVM:** load balancer keeps routing authenticated traffic to nodes unable to read sessions.
- **Logging session IDs for debugging:** creates another credential leak surface.

## 19. Implementation Checklist

Before release, confirm:

- [ ] Nonexistent sessions are clearly distinguished from repository read failures.
- [ ] Routes requiring Authentication fail closed when sessions cannot be read.
- [ ] Public routes continue only if independent of session state.
- [ ] Login neither reports success nor issues cookies until session save is confirmed.
- [ ] Logout/revocation never reports complete until delete is confirmed.
- [ ] No fallback to local sessions when the shared store fails.
- [ ] Timeouts, retries, backoff, circuit breakers, and bulkheads are bounded.
- [ ] Authentication/security version caches enforce proper TTLs and invalidation.
- [ ] Filter-chain exceptions have error handling at the right layer.
- [ ] 503 responses reveal no Redis/JDBC details or credentials.
- [ ] Readiness reflects session store reachability; liveness avoids restart loops.
- [ ] Separate metrics track reads, saves, deletes, retries, and revocation backlogs.
- [ ] Fault injection is tested across multiple instances.
- [ ] Session IDs, cookies, tokens, or SecurityContexts are never logged.

## 20. Self-Check Questions

You have mastered this lesson if you can answer:

- Why does a repository returning no session differ from a repository timeout?
- Why must a Redis read exception never be converted into an anonymous session?
- How does fail-closed affect authenticated routes versus public routes?
- Why does login succeed only after session state is persisted per contract?
- Why does deleting a cookie not prove the server-side session was revoked?
- Why does local fallback break session sharing and multi-node logout?
- How should retries and circuit breakers be bounded to avoid retry storms?
- When can caching Authentication produce stale authorization?
- Why might ControllerAdvice miss errors thrown by SessionRepositoryFilter?
- What tests prove the application handles session read, write, or delete failures safely?

When authentication state cannot be read or written, the application must treat that state as unverified and reject protected operations. Separate session misses from repository outages, confirm login/logout only after mandatory store writes/deletes complete, and use timeouts, bounded retries, circuit breakers, and readiness checks to contain incidents. In multi-instance systems, never fall back to local sessions and never trust stale Authentication caches to grant access while the shared store is unavailable.
