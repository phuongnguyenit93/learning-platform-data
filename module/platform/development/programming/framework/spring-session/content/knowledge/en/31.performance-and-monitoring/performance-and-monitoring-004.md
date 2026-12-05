# Number of Store Accesses Caused by a Session Read or Write Request

Each HTTP request can trigger one or more operations against the session store, though the access count does not always equal the number of times a controller calls getAttribute() or setAttribute(). Spring Session loads the session via SessionRepositoryFilter, retains the session within the current request, updates metadata, and saves changes when the response is committed. Flush mode, save mode, the Redis/JDBC repository, and components like Spring Security all influence the actual operation count.

To optimize performance, measure two layers separately:

- **Repository call:** the number of times the application calls createSession(), findById(), save(), or deleteById().
- **Backend operation:** the number of Redis commands, pipelines/scripts, or SQL statements that a single repository call produces.

A single findById() call may require multiple backend operations to read metadata, attributes, or indexes. A single save() call may write multiple fields, update TTL, and update indexes. Therefore, you cannot deduce the Redis command or SQL statement count solely from SessionRepository call counts.

## 1. Session lifecycle within an HTTP request

For Servlet applications, SessionRepositoryFilter wraps the request/response and supplies a repository-backed HttpSession. When a component in the application needs the session, the filter uses HttpSessionIdResolver to extract the session ID from a cookie or header and loads the session from the store.

High-level flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant F as SessionRepositoryFilter
    participant R as SessionRepository
    participant A as Controller/Security
    participant S as Redis/JDBC

    C->>F: HTTP request + session ID
    F->>F: Resolve ID; create request wrapper
    A->>F: getSession()
    F->>R: findById(id)
    R->>S: Read session data
    S-->>R: Session record
    R-->>F: Session object
    F-->>A: HttpSession wrapper
    A->>F: getAttribute / setAttribute
    Note over F,A: Attribute operations mostly act on the in-request object
    F->>R: save(session) if new or modified
    R->>S: Write data and expiration
    F-->>C: HTTP response
~~~

Key steps:

1. The resolver reads the identifier from the request. Reading the cookie/header itself does not necessarily hit Redis/JDBC.
2. The session is typically loaded when a component actually requests the HttpSession.
3. The filter caches the session object on the request wrapper so subsequent accesses reuse it.
4. Controller and security code read or modify attributes on the session object.
5. When the response commits, the filter saves a new or modified session according to the repository lifecycle.
6. If the session is invalidated, the filter/repository deletes the session and the resolver clears the identifier on the response.

This explains why repository call counts do not grow linearly with the number of getAttribute() calls within the same request.

## 2. Distinguishing repository calls from backend accesses

Suppose a controller calls getAttribute() five times. If the session was already loaded once earlier in the request, those five reads typically operate only on the in-memory session object for that request. They do not necessarily produce five findById() calls.

Conversely, a single save(session) can result in multiple backend operations:

- Redis: writing hashes/fields, updating TTL, updating expiration keys, or updating indexes depending on the repository and configuration.
- JDBC: updating the metadata row, inserting/updating/deleting attribute rows, and executing transaction or batch statements.

| Measurement layer | Example | Answers |
| --- | --- | --- |
| HTTP request | A GET or POST request | How much session load does one business operation generate? |
| Repository API | findById, save, deleteById | How many times does Spring Session invoke the abstraction? |
| Backend operation | Redis command, SQL statement | How many data operations does one repository call cost? |
| Network round trip | Request/response between app and store | How much does network latency contribute? |
| Resource usage | CPU, connection pool, Redis memory | What is the overall cost on the session store? |

When reporting performance, state clearly which layer is being counted. A metric named session store calls should not mix repository methods with Redis commands or SQL statements.

## 3. Requests that do not use the session

A public request that never accesses HttpSession typically does not need to load a session from the repository. If no controller, security filter, or framework component calls getSession(), the repository may receive neither findById() nor save() for that request.

However, do not look only at the controller to conclude a request does not use the session. The following components may access the session:

- Spring Security saving or loading SecurityContext depending on the session strategy.
- A CSRF token repository may use HttpSession.
- Saved requests or authentication flows may create a session.
- Flash attributes, MVC flows, or application libraries may use the session.
- Custom filters/interceptors may call getSession() to record metadata.

Thus, an endpoint that appears stateless can still generate repository traffic if the filter chain or middleware touches the session.

To verify, send requests through the full real filter chain and measure repository calls. Unit tests invoking the controller directly cannot detect hidden session accesses in the Servlet filter layer.

## 4. Loading the session once per request

When a request carries a valid session ID and a component requests the session, the filter typically calls findById() to load it. The session object is then held on the request wrapper.

Example:

~~~java
@GetMapping("/profile")
ProfileView profile(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    if (session == null) {
        throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
    }

    String displayName =
        (String) session.getAttribute("displayName");
    String locale =
        (String) session.getAttribute("locale");
    Integer cartCount =
        (Integer) session.getAttribute("cartCount");

    return new ProfileView(displayName, locale, cartCount);
}
~~~

In this request, the three getAttribute() calls normally read from the same already-loaded session object. There is no separate findById() per attribute. If code calls getSession(false) multiple times, the request wrapper usually returns the existing session instead of reloading it.

This behavior depends on using the HttpServletRequest wrapper provided by SessionRepositoryFilter. If code performs manual repository lookups outside the filter, calls SessionRepository directly multiple times, or runs tasks outside the request, access counts can increase.

## 5. Read-only session requests

A request that only reads attributes usually performs at least one session load if the session was not previously loaded. However, whether a save occurs at request end depends on whether the session is considered modified.

Spring Session updates lastAccessedTime when a session is used in the request lifecycle. This metadata update can require saving the session even when the controller never calls setAttribute(). Therefore, do not assume a session-reading request incurs only one repository call.

A common pattern:

| Step | Possible repository call | Reason |
| --- | --- | --- |
| Retrieve existing session | 1 findById | Load session by ID |
| Read multiple attributes | Usually 0 extra calls | Read from the in-request session object |
| Update lastAccessedTime | Not necessarily an immediate call | Metadata mutates in the session object |
| Commit response | Possibly 1 save | Persist lastAccessedTime or tracked changes |

With a repository and configuration optimized to skip writes when no tracked changes require saving, a read-only request may need only one findById. With an implementation that persists lastAccessedTime at request end, it may require an extra save. Measure on your actual version and configuration to know for sure.

## 6. Requests modifying one or more attributes

When a request loads a session and calls setAttribute(), changes are typically kept on the session object until the filter commits the response. With a flush mode that saves at request end, multiple modifications in the same request can be coalesced into a single save at the end.

Example:

~~~java
@PostMapping("/preferences")
void updatePreferences(
        HttpServletRequest request,
        @RequestBody PreferenceUpdate update) {
    HttpSession session = request.getSession(false);
    if (session == null) {
        throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
    }

    session.setAttribute("locale", update.locale());
    session.setAttribute("theme", update.theme());
    session.setAttribute("compactMode", update.compactMode());
}
~~~

If the session already exists, a typical pattern is one findById() on load and one save() on commit. Three setAttribute() calls do not mean three save() calls when changes are buffered until request end.

If the flush mode is IMMEDIATE, the repository may write as soon as changes occur. In that case, multiple updates can trigger multiple saves or backend writes. Some implementations may batch or partially optimize operations; never assume one setAttribute always equals exactly one Redis command.

## 7. Requests creating a new session

When a request calls getSession(true) and no valid session exists, Spring Session creates a new session object. createSession() typically allocates the object and ID at the repository layer; durable persistence normally happens when the session is committed.

Common pattern:

| Step | Repository call | Meaning |
| --- | --- | --- |
| Create session object | 1 createSession | Assign initial ID and metadata |
| Set multiple attributes | Not necessarily an immediate repository call | Mutate the new in-request object |
| Commit response | 1 save | Persist the new session to the store |
| Issue identifier | Not a repository call | Resolver writes cookie/header to response |

If the request carries a cookie with an old ID whose session does not exist or has expired, the filter may need a lookup before creating a new session. Thus, a new-session request with no cookie and a request carrying a stale cookie can have different repository call counts.

## 8. Invalidate or logout requests

When the application calls HttpSession.invalidate() or a Spring Security logout handler terminates the session, the repository must delete the corresponding session. If the session was not already loaded, logout may need a lookup to identify the session; if already loaded, the filter may already hold the ID and session object in the request.

A logout flow can include:

- Loading the current session if needed.
- Clearing SecurityContext and attributes per logout handlers.
- Calling deleteById() or an equivalent operation to delete the session.
- The resolver emitting an expired Set-Cookie or empty identifier header.

Clearing the cookie/header is a response operation, not a repository call. A logout request may perform one findById and one deleteById, though actual counts depend on whether the session was loaded earlier and how the logout filter integrates with Spring Session.

Do not build a custom logout endpoint that only calls removeAttribute() as a substitute for invalidate when the goal is to terminate the entire session.

## 9. FlushMode and write timing

For Spring Session Redis, flush mode determines when session changes are written to Redis:

- ON_SAVE: writes changes when repository save is invoked, typically at the end of the request when the filter commits the session.
- IMMEDIATE: writes changes as early as possible when the session is modified.

Configuration example:

~~~yaml
spring:
  session:
    redis:
      flush-mode: on-save
~~~

ON_SAVE generally helps batch multiple changes within a request and reduce write count. In return, data is only persisted when the request completes/commits per the lifecycle. If the process stops mid-request, uncommitted changes may not be persisted.

IMMEDIATE suits certain needs requiring early writes, though it can increase write traffic when a request modifies multiple attributes. Measure save counts and backend commands before choosing.

Specific properties and behavior must be verified against the Spring Session version in use. Do not apply conclusions from the Redis repository to JDBC or custom repositories if implementations have different semantics.

## 10. SaveMode and the scope of attributes written

The Redis repository's save mode determines which attributes are included in a save operation:

- ON_SET_ATTRIBUTE: saves attributes set during the request.
- ON_GET_ATTRIBUTE: saves attributes set or accessed, depending on implementation semantics.
- ALWAYS: saves all session attributes.

Example:

~~~yaml
spring:
  session:
    redis:
      save-mode: on-set-attribute
~~~

SaveMode is not a repository call counter. It affects the scope of data written during a save. A repository save() may still be a single API call while serializing/writing different numbers of attributes.

If the application stores many large attributes, ALWAYS can increase serialization and transferred data. ON_SET_ATTRIBUTE can reduce write volume, but requires code to update attributes in a way the implementation detects as changed. Test both mutable objects and removeAttribute() calls.

## 11. Redis: one repository call can become multiple commands

A Redis repository may store a session as a hash and manage expiration/indexes via auxiliary keys. Depending on the implementation, a single findById() or save() may require multiple Redis commands.

Examples of backend operations can include:

- Reading the hash containing session metadata and attributes.
- Updating lastAccessedTime.
- Writing modified attribute fields.
- Setting or extending TTL.
- Creating/deleting expiration keys.
- Updating the principal index if using an indexed repository.
- Deleting the session and auxiliary keys on logout/expiration.

Pipelining, scripting, or client implementations can alter round-trip counts. Redis Cluster can also affect key distribution and latency. Therefore, measure using Redis command stats, client metrics, or tracing at the Redis layer when detailed analysis is needed.

Do not assume one save() always equals one HSET command or one findById() always equals one HGETALL command. Those are implementation details and can change between versions.

## 12. JDBC: one repository call can become multiple SQL statements

Spring Session JDBC typically stores metadata in a session table and attributes in a secondary table. A single findById() may read the session row and attribute rows; a single save() may insert/update metadata and mutate attribute rows.

Contributing factors:

- Number of attributes.
- Which attributes changed or were removed.
- Batch updates and transactions.
- Indexes and query plans.
- Connection pool and database latency.
- Expired session cleanup mechanism.

Counting repository.save() does not reveal the exact SQL statement count. Use a datasource proxy, JDBC metrics, or database statement statistics to measure SELECT/INSERT/UPDATE/DELETE counts and durations.

Do not enable SQL bind parameter logging containing sensitive session attributes in production solely to count queries. Use safe metrics or a test environment with synthetic data.

## 13. Factors that increase store access counts

A request can generate extra repository calls due to:

- Multiple filters/interceptors accessing the session, though the wrapper cache may still avoid repeated lookups.
- Code calling the repository directly instead of using the current HttpSession.
- Principal/session index lookups to find a user's sessions.
- Session fixation protection rotating the ID after authentication.
- Logout or session revocation.
- A new session created in a request that originally did not need one.
- FlushMode IMMEDIATE causing multiple updates to be written early.
- Retries when the backend fails or transactions re-run.
- Event listeners or background tasks performing separate lookups.

Conversely, certain operations do not create repository calls:

- Reading multiple attributes from a session object already loaded in the request.
- Calling getSession() a second time in the same request when the wrapper already holds the session.
- Reading cookies/headers to extract the ID before the repository is actually requested.
- Writing the response cookie once the ID has been determined.

Analyze the actual call graph rather than counting occurrences of getAttribute() in source code.

## 14. Measuring repository calls with a decorator

You can wrap SessionRepository to count calls to each method at the abstraction level. The example below illustrates a decorator using Micrometer:

~~~java
import org.springframework.session.Session;
import org.springframework.session.SessionRepository;
import io.micrometer.core.instrument.MeterRegistry;

class MeteredSessionRepository<S extends Session>
        implements SessionRepository<S> {

    private final SessionRepository<S> delegate;
    private final MeterRegistry meters;

    MeteredSessionRepository(
            SessionRepository<S> delegate,
            MeterRegistry meters) {
        this.delegate = delegate;
        this.meters = meters;
    }

    private void count(String operation) {
        meters.counter(
            "spring.session.repository.calls",
            "operation", operation
        ).increment();
    }

    @Override
    public S createSession() {
        count("create");
        return delegate.createSession();
    }

    @Override
    public void save(S session) {
        count("save");
        delegate.save(session);
    }

    @Override
    public S findById(String id) {
        count("find");
        return delegate.findById(id);
    }

    @Override
    public void deleteById(String id) {
        count("delete");
        delegate.deleteById(id);
    }
}
~~~

This is an illustrative pattern; register the decorator so it wraps the exact repository used by SessionRepositoryFilter. Avoid dependency cycles where the decorator bean injects the very bean it replaces. You can use a qualified delegate bean or a BeanPostProcessor/FactoryBean suited to your application configuration.

Do not attach session ID, username, tenant ID, or cookie as metric tags, as that creates high cardinality and can leak sensitive data. Use tags with small value sets such as operation, backend, and result.

The decorator above counts method calls, not Redis commands or SQL statements. To measure the backend, add instrumentation at the Redis client or DataSource layer.

## 15. Measuring latency and errors per operation

Beyond call counts, measure durations and error rates:

- findById latency and errors.
- save latency and errors.
- deleteById latency and errors.
- createSession rate.
- Repository call count per HTTP request.
- Backend connection pool wait and network round trips.

Micrometer Timer can record the duration of each operation. When implementing, use try/finally so the timer is always stopped even if the delegate throws an exception. Separate success/error outcomes with a low-cardinality tag.

Measure p50, p95, and p99 instead of looking only at averages. A small fraction of requests with slow saves or Redis timeouts can heavily impact p99 and login experience.

## 16. Testing repository call counts for a request

You can use the call-counting repository decorator in integration tests. Reset counters to 0 before the request, send the request through the HTTP filter chain, and read the find/save/delete counts.

Example matrix:

| Scenario | findById | createSession | save | deleteById |
| --- | ---: | ---: | ---: | ---: |
| Request not using session | Usually 0 | 0 | 0 | 0 |
| Create new session with no old ID | 0 | Usually 1 | Usually 1 | 0 |
| Read existing session | Usually 1 | 0 | May be 0 or 1 | 0 |
| Modify existing session with ON_SAVE | Usually 1 | 0 | Usually 1 | 0 |
| Modify session with IMMEDIATE | Usually 1 | 0 | May be more than 1 | 0 |
| Invalidate existing session | May be 1 | 0 | Usually 0 | Usually 1 |

This table shows typical patterns, not an invariant guarantee across all versions/repositories. Reading a session can trigger a save to persist lastAccessedTime. A request carrying a stale cookie may need a lookup before creating a new session. Security filters can also alter call counts.

Tests should pin:

- Spring Session version and backend.
- FlushMode/SaveMode.
- Filter chain and controller.
- Cookie/header resolver.
- Initial session state.
- Presence or absence of Spring Security.

Then assert against your application's contract. If a version upgrade changes call counts, investigate why before adjusting tests; do not automatically loosen assertions to hide a regression.

## 17. Testing backend operation counts

To count Redis commands:

- Use Redis client metrics or appropriate instrumentation.
- Use command statistics in an isolated test environment.
- Separate commands issued by Spring Session from commands from caches or other applications.
- Attach correlation IDs in tracing, not session IDs.

To count SQL:

- Use datasource-proxy or JDBC instrumentation.
- Filter statements by the session schema/tables.
- Distinguish executed statements, batched statements, and round trips.
- Disable bind parameter capture if payloads contain sensitive data.

Do not run Redis MONITOR or broad SQL debug logging continuously in production; these tools can introduce heavy overhead or expose data. Use them briefly in a controlled environment only if truly necessary.

## 18. Optimizing when access counts are too high

If each request generates more repository calls than expected:

1. Identify which component calls getSession() first.
2. Check whether code calls the repository directly multiple times outside the request wrapper.
3. Check FlushMode and SaveMode.
4. Check whether multiple filters/interceptors mutate attributes.
5. Check Session ID rotation, principal indexes, and logout flows.
6. Measure backend commands/SQL to spot heavy saves or slow lookups.
7. Reduce the size and count of session attributes.
8. Move large or frequently mutated business data to a dedicated cache/database.

Do not disable lastAccessedTime updates just to save one write if doing so alters timeout semantics. Understand security and session lifetime impacts before customizing.

If a request only needs a small value yet loads a huge session, consider shrinking the data stored in the session. Sessions should hold authentication state and essential transient data, not a copy of a full user profile or a massive cart.

## 19. Common measurement mistakes

| Misconception | Why it is wrong | How to measure properly |
| --- | --- | --- |
| Five getAttribute calls mean five Redis reads | Attributes are usually read from the already-loaded session object | Count findById at the repository and commands at Redis |
| One save equals one SQL UPDATE | JDBC may update metadata and multiple attribute rows | Use JDBC statement instrumentation |
| Session-reading requests never write | lastAccessedTime may be updated and saved | Measure save at request end with real config |
| Cookie presence means Redis was read | Resolver may only read the header; repository load is often lazy | Measure when the session is actually accessed |
| Every POST request creates a session | Only requests with a component demanding a session create one | Inspect filter chain and session creation |
| FlushMode IMMEDIATE is strictly faster | It can increase write count and round trips | Compare throughput, write count, and p99 |
| Repository call count equals network round trips | One method may use pipelining or multiple commands | Measure at the client/backend layer |

## 20. Monitoring and testing checklist

- [ ] Measure createSession, findById, save, and deleteById separately.
- [ ] Count repository calls per request and by endpoint category.
- [ ] Measure Redis commands or SQL statements separately at the backend layer.
- [ ] Record p50/p95/p99 latency and error rates for each operation.
- [ ] Verify that requests not using the session truly do not hit the repository.
- [ ] Verify whether read requests update lastAccessedTime and trigger save.
- [ ] Compare ON_SAVE against IMMEDIATE with a realistic workload.
- [ ] Compare SaveModes by attribute size and write frequency.
- [ ] Measure the impact of Spring Security, CSRF, saved requests, and logout.
- [ ] Never use session IDs, cookies, or usernames as metric tags.
- [ ] Never enable Redis MONITOR or SQL bind logging continuously in production.
- [ ] Keep call count assertions tied to a pinned version, backend, and configuration.

The number of store accesses per request depends on whether a session is requested, whether the session exists or must be created, whether metadata changed, whether the request modifies attributes, whether the session is invalidated, and which flush/save mode the repository uses. Within a single request, multiple attribute reads typically reuse the already-loaded session object; repository call counts therefore do not scale with each getAttribute(). To optimize accurately, measure the repository API and backend operations separately, then cross-reference the results with the SessionRepositoryFilter lifecycle and actual Redis/JDBC configuration.
