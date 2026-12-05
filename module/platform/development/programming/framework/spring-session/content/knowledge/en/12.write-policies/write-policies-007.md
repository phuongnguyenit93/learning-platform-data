# Read-Only Session Access Can Still Update Access Time or Trigger Writes

A request may only read business data and still modify the session. When the application retrieves an HttpSession, Spring Session can update lastAccessedTime to reflect the user's latest activity. When the session is saved at the end of the request, the repository writes updated metadata and refreshes the corresponding expiration window. Consequently, a "read-only" endpoint can still generate Redis or JDBC write commands even if the controller never calls setAttribute.

To understand this behavior, separate three kinds of changes: session lifecycle metadata, session attributes, and business data. FlushMode decides when session changes are pushed to the repository; SaveMode decides which attributes are written. Neither policy guarantees that a read-only request will produce zero writes.

This lesson focuses on how sessions are accessed in Servlet requests, why access timestamps and TTL can change, how to choose FlushMode/SaveMode, and how to inspect actual write volume when running across multiple instances.

## 1. Three Kinds of Data to Distinguish

A session can hold metadata managed by Spring Session alongside attributes set by the application.

| Data type | Examples | Can change during a read-only request? |
|---|---|---|
| Lifecycle metadata | creationTime, lastAccessedTime, maxInactiveInterval | Yes; using the session can update lastAccessedTime |
| Session attributes | SPRING_SECURITY_CONTEXT, app.locale, app.activeCartId | Usually unchanged if only read; may still be marked for saving depending on SaveMode |
| Business data | Profiles, orders, carts in the database | Does not necessarily change if the endpoint only queries |

For example, a controller rendering a profile page might:

1. Read Authentication or an attribute from the session.
2. Call a service to load the profile with a SELECT query.
3. Return HTML or JSON without modifying the profile.

Business data is not updated. However, Spring Security or the controller accessing the session can update the session's activity timestamp. When the request finishes, Spring Session persists the updated metadata according to repository policy.

Therefore, "read-only" needs clear definitions:

- **Business read-only:** does not modify orders, profiles, or domain data.
- **No session attribute changes:** does not call setAttribute/removeAttribute and does not mutate mutable objects stored in the session.
- **No session writes of any kind:** does not change metadata, attributes, or TTL in the repository.

The first two do not guarantee the third.

## 2. When Is a Request Considered to Have Accessed the Session?

In Servlets, applications interact with HttpSession through HttpServletRequest. Common calls include:

~~~java
HttpSession session = request.getSession();
~~~

~~~java
HttpSession session = request.getSession(false);
~~~

Calling getSession() creates a session if the request does not already have a valid one. Calling getSession(false) only retrieves an existing session and returns null if none exists; it does not create a new session.

When Spring Session wraps the request, session access operations go through SessionRepositoryFilter and the request wrapper. When a session is retrieved to serve the request, lastAccessedTime can be updated. Persisting metadata afterward depends on the repository and FlushMode.

A SESSION cookie appearing on a request does not itself prove the controller modified the session. Distinguish:

- Request does not access HttpSession: the application may not need to load or save the session, depending on filters and lazy lookup behavior.
- Request calls getSession(false) and finds a session: the session was accessed; activity metadata may change.
- Request calls getSession() when no session exists: the application creates a new session, usually generating a write when the session is saved.
- Security filters access the session before the controller: even if the controller never calls HttpSession, the session may still be loaded and updated.

Spring Security may access the session to read or save SecurityContext, request cache, CSRF state, or other security data depending on configuration. Thus, inspect the entire filter chain when investigating an ostensibly read-only request.

### Example of a Session-Reading Endpoint

~~~java
@GetMapping("/account/summary")
public AccountSummary summary(
        HttpServletRequest request,
        @AuthenticationPrincipal AppPrincipal principal) {

    HttpSession session = request.getSession(false);

    // Do not create a new session if the request does not have one.
    // If a session exists, retrieving it can still update lastAccessedTime.

    return accountService.loadSummary(principal.userId());
}
~~~

This endpoint neither sets nor removes session attributes. However, when an existing session is retrieved, Spring Session can write activity metadata and refresh the idle timeout.

If an endpoint does not need a session, avoid calling getSession() merely to check or log. Use the principal already provided by Spring Security if sufficient for business logic, and check filter configuration to see whether the session is accessed before the controller.

## 3. lastAccessedTime and Idle Timeout

Spring Session tracks when the session was most recently accessed. Conceptually, the idle expiration timestamp is computed as:

~~~text
expirationTime = lastAccessedTime + maxInactiveInterval
~~~

Example:

| Time | Event |
|---|---|
| 09:00 | User logs in |
| 09:10 | Visits profile page |
| 09:10 | lastAccessedTime is updated |
| 09:40 | Expected expiration if timeout is 30 minutes |
| 09:35 | User views orders page |
| 09:35 | lastAccessedTime is updated |
| 10:05 | New expected expiration time |

A read-only operation can still extend the idle timeout. That is sensible if policy defines any authenticated activity as keeping the login session alive. If the system wants only specific actions to refresh the idle timeout, design a dedicated access policy; you cannot rely on SaveMode to enforce that rule.

### Idle Timeout Differs from Absolute Timeout

Idle timeout expires when the user is inactive for maxInactiveInterval. Absolute timeout caps the total age of the session since creation or login, even when the user remains continuously active.

Example:

- Idle timeout: 30 minutes of inactivity.
- Absolute timeout: 8 hours from login.

A read-only request can refresh the idle timeout, yet should not automatically extend an absolute timeout if policy caps session lifetime. The application must store the authentication timestamp or session creation timestamp and enforce it explicitly when handling requests.

## 4. Why Can Read-Only Requests Still Write to Redis/JDBC?

When a session is accessed, Spring Session may update lastAccessedTime. The repository needs to persist that metadata change so other instances see the latest activity timestamp and TTL adjusts to the idle timeout.

With Redis, operations can include updating the session hash, the session key TTL, and expiration-tracking keys depending on the repository. With RedisIndexedSessionRepository, related expiration/index structures are also updated. With JDBC, the repository may update access time and expiry time columns in the session table.

A read-only request can trigger operations such as:

| Scenario | Data that may be written |
|---|---|
| Reading an existing session | lastAccessedTime and corresponding expiration |
| Reading a session attribute with SaveMode.ON_GET_ATTRIBUTE | The read attribute may be included in the set to save |
| Setting a new attribute | The new attribute and related metadata |
| Calling getSession() when no session exists | A new session record and ID cookie |
| Querying only the business database without accessing the session | May produce no session writes from that request |

Do not conclude that every request carrying a cookie always produces a write. Actual behavior depends on whether the request accesses the session, whether the filter chain uses the session, which repository is configured, and save/flush policies.

### Impact Under Heavy Load

Suppose there are 10,000 read requests per minute and most access the session. Even without updating any attributes, access metadata can still be refreshed. That can generate substantial write load on Redis or the session database.

Potential impacts include:

- Increased write commands and bandwidth between the application and Redis/JDBC.
- Higher transaction, connection pool, and write-log load on the database.
- Higher tail latency at the end of requests if the session must flush before the response completes.
- Higher Redis replication traffic and persistence overhead.
- Greater likelihood of two concurrent requests writing session metadata.
- More cleanup/expiration activity when sessions have short TTLs and high volume.

Measure using repository metrics, Redis command statistics, database monitoring, and tracing with sensitive information masked. Do not assume that because a controller never calls setAttribute, the system performs no writes.

## 5. FlushMode: Session Write Timing

FlushMode determines when session changes are written to the data store. Two common modes:

| Mode | Behavior | Impact |
|---|---|---|
| ON_SAVE | Repository writes when SessionRepository.save is called; in Servlet flow usually near request end | Batches changes during the request and reduces intermediate writes |
| IMMEDIATE | Changes are written to the repository as early as possible after a mutating operation | Changes appear sooner, but may increase I/O operations |

Redis configuration example:

~~~java
@Configuration
@EnableRedisHttpSession(
    maxInactiveIntervalInSeconds = 1800,
    flushMode = FlushMode.ON_SAVE,
    saveMode = SaveMode.ON_SET_ATTRIBUTE
)
public class SessionConfiguration {
}
~~~

With ON_SAVE, a request can access the session, update lastAccessedTime, and save only when the request ends. That does not mean metadata will not be saved; it only governs flush timing.

With IMMEDIATE, changes can be sent to the store earlier. If a request sets multiple attributes sequentially, multiple separate saves or repository updates may occur depending on the implementation. Do not pick IMMEDIATE just to get "the freshest session"; weigh I/O load and consistency requirements.

FlushMode is not a read-only mode. It does not disable saving session metadata or attributes.

## 6. SaveMode: Which Attributes Are Written?

SaveMode decides which set of session attributes is included in a save operation. Common modes:

| Mode | Attributes saved | When it fits |
|---|---|---|
| ON_SET_ATTRIBUTE | Attributes set or modified via setAttribute | Sensible default when the application updates attributes explicitly |
| ON_GET_ATTRIBUTE | Attributes set or read during the request | When the application mutates mutable objects in place after retrieving them from the session |
| ALWAYS | All session attributes saved on every save | When the entire state must be saved and higher write volume is acceptable |

For example, if a session holds a list:

~~~java
@SuppressWarnings("unchecked")
List<String> recentItems =
        (List<String>) session.getAttribute("app.recentItems");

recentItems.add(itemId);
~~~

This snippet mutates the mutable object in place without calling setAttribute again. Under ON_SET_ATTRIBUTE, the repository may not mark that attribute as changed. Under ON_GET_ATTRIBUTE, the read attribute can be included in the save set, giving the internal mutation a chance to persist.

A clearer approach is creating a new collection and re-setting the attribute:

~~~java
List<String> updated = new ArrayList<>(recentItems);
updated.add(itemId);
session.setAttribute("app.recentItems", updated);
~~~

### SaveMode Does Not Govern Metadata

This is a key point when analyzing read-only requests:

- ON_SET_ATTRIBUTE limits which attributes are written, yet does not ensure session metadata remains unchanged.
- ON_GET_ATTRIBUTE can cause read-only attributes to also enter the save set.
- ALWAYS can rewrite all attributes on every save, even when the request only reads.
- lastAccessedTime and expiration metadata belong to session lifecycle, not business attributes set by controllers.

Thus, switching from ALWAYS to ON_SET_ATTRIBUTE can reduce attribute serialization and write volume, without necessarily eliminating metadata or TTL updates.

## 7. Choosing FlushMode and SaveMode Together

The two policies answer two different questions. They can be combined as follows:

| FlushMode | SaveMode | Meaning |
|---|---|---|
| ON_SAVE | ON_SET_ATTRIBUTE | Writes when the request saves; saves only attributes explicitly set/changed |
| ON_SAVE | ON_GET_ATTRIBUTE | Writes near request end; also saves read attributes to support in-place object mutation |
| ON_SAVE | ALWAYS | Writes near request end; serializes/saves all attributes |
| IMMEDIATE | ON_SET_ATTRIBUTE | Writes attribute changes early; only attributes set/changed |
| IMMEDIATE | ON_GET_ATTRIBUTE | Writes early; read attributes may also be saved |
| IMMEDIATE | ALWAYS | Policy likely to generate the most I/O and largest payloads |

For typical web applications, ON_SAVE + ON_SET_ATTRIBUTE is usually a solid starting point. This pair batches saving at request end and avoids unnecessary serialization of all attributes. Still, measure whether access metadata and TTL create significant write load.

If existing code mutates mutable objects in the session without calling setAttribute, fix the update pattern or consider ON_GET_ATTRIBUTE after measuring impact. Do not switch to ALWAYS as a blanket workaround for lost-update bugs.

## 8. Configuration in Spring Boot and Java Applications

In annotation-driven applications, FlushMode and SaveMode can be set on the appropriate repository configuration. Redis example:

~~~java
@Configuration
@EnableRedisHttpSession(
    flushMode = FlushMode.ON_SAVE,
    saveMode = SaveMode.ON_SET_ATTRIBUTE
)
class SessionConfiguration {
}
~~~

JDBC also has corresponding session configuration supporting write policies:

~~~java
@Configuration
@EnableJdbcHttpSession(
    flushMode = FlushMode.ON_SAVE,
    saveMode = SaveMode.ON_SET_ATTRIBUTE
)
class JdbcSessionConfiguration {
}
~~~

In Spring Boot, properties and configuration capabilities depend on the Spring Boot/Spring Session version. Check the configuration metadata of your dependencies, and avoid enabling auto-configuration while simultaneously declaring annotations that create a second repository/filter.

Whether using Redis or JDBC, the semantics of both policies must be understood separately: FlushMode controls write timing; SaveMode controls which attributes are saved. Neither alters authentication or authorization rules.

## 9. Does getSession(false) Avoid Writes?

getSession(false) avoids creating a new session if the request has no current session. This is useful for public endpoints where the application only wants to check whether a session exists.

~~~java
HttpSession session = request.getSession(false);

if (session == null) {
    return ResponseEntity.ok("anonymous");
}

return ResponseEntity.ok("session-present");
~~~

However, if a session exists and is returned, accessing it can still update lastAccessedTime. Hence, getSession(false) avoids writes from creating a new session, but does not guarantee zero metadata writes.

Do not call getSession() on every request just to fetch an ID or write logs. When no session exists, that call can create an unnecessary new session, issuing a cookie and writing data to the repository.

If an endpoint does not need a session, it is best not to access HttpSession. Still, Spring Security or another filter may use the session before the controller. Check SecurityContextRepository, request cache, CSRF, and custom filters. Stateless configuration for a group of APIs can reduce session usage if the authentication architecture allows it, but should not be changed solely to save I/O while ignoring security requirements.

## 10. Read-Only Business Transactions Do Not Prevent Session Writes

A service may use:

~~~java
@Transactional(readOnly = true)
public AccountSummary loadSummary(UUID userId) {
    return accountRepository.loadSummary(userId);
}
~~~

readOnly=true is a hint/policy for the business transaction per the transaction manager and database in use. It does not automatically make Spring Session read-only.

If sessions are managed by Redis, session saving happens through RedisConnectionFactory and is outside the business database's read-only transaction. If sessions are managed by JDBC, the session repository may use its own transaction manager and propagation depending on configuration. Therefore, never assume a service's read-only transaction blocks or rolls back saving session metadata.

If an endpoint must not write to the business database, verify business queries and transactions. If it must not trigger writes to the session store, inspect HttpSession access, the filter chain, and the repository separately.

## 11. Concurrent Requests and Metadata Updates

A user can open multiple tabs or send parallel requests. Two requests may load the same session close together and then update lastAccessedTime or attributes on different schedules.

Example:

1. Request A loads the session with lastAccessedTime at 10:00:00.
2. Request B loads the same session afterward with a newer timestamp.
3. Request B saves the session.
4. Request A finishes later and saves an older snapshot.

Depending on the repository, flush/save mode, and how the session was modified, a later save can overwrite part of newer data if the same attribute is updated. Do not treat the session repository as an atomic transaction mechanism across all attributes.

Guidelines:

- Avoid storing large business objects or mutable collections in the session.
- Use ON_SET_ATTRIBUTE and re-set attributes after creating new values.
- Put data requiring consistency into the business database with optimistic locking/transactions.
- Do not use the session as a transaction counter or source of truth for balances, inventory, and payment states.
- Test two concurrent requests when both read and write the session.

lastAccessedTime is activity metadata; it should not be used to order business transactions or replace audit timestamps.

## 12. Measuring and Diagnosing Writes from Read-Only Requests

When suspecting a read-only endpoint generates excessive Redis/JDBC operations, observe both the web layer and the repository layer.

Metrics to monitor:

- Requests accessing HttpSession per endpoint.
- Unexpected new session creations.
- Session save count and save duration.
- Session-related Redis commands, latency, and bytes written.
- UPDATE/INSERT statement count on Spring Session JDBC tables.
- Ratio of business-read requests that still perform session writes.
- lastAccessedTime updates and TTL refreshes if measurable via instrumentation.
- Connection pool, transaction, serialization, and timeout errors.

Never log session IDs, cookies, or SecurityContext. Metric labels should use route templates, repository type, environment, and outcome; avoid using principals or session IDs as high-cardinality labels.

### Diagnostic Workflow

1. Pick an endpoint expected to be read-only.
2. Confirm the controller/service does not call setAttribute, removeAttribute, or mutate mutable objects in the session.
3. Check the filter chain to see if Spring Security or custom filters access the session.
4. Send requests with and without cookies to compare.
5. Compare requests that never access the session against requests calling getSession(false).
6. Observe Redis commands or SQL statements from the session repository.
7. Test ON_SAVE + ON_SET_ATTRIBUTE and compare against current configuration.
8. Verify TTL still satisfies idle timeout and authentication behavior remains unchanged.
9. Check concurrent load and end-of-request latency.

Do not rely on a single run. Test with sufficient request volume under matching conditions to avoid skewed conclusions from caches, connection pools, or background tasks.

## 13. Write Policy Test Matrix

| Test case | Action | What to verify |
|---|---|---|
| Request without a session | Call public endpoint without accessing HttpSession | No unintended session created |
| getSession(false), no session | Send request without cookie | Returns null and creates no new session |
| getSession(false), with session | Send valid cookie | Session is read; check whether metadata and TTL update |
| Read attribute only | Call getAttribute | SaveMode behaves as configured |
| Set attribute | Call setAttribute | Attribute is saved per SaveMode |
| Mutate object in place | Read collection and mutate without re-setting | Confirm ON_SET_ATTRIBUTE and ON_GET_ATTRIBUTE differ |
| ON_SAVE | Modify session during request | Write happens when repository saves |
| IMMEDIATE | Modify session | Write happens earlier; measure I/O operations |
| ALWAYS | Read-only session request | Check whether all attributes are rewritten |
| Read-only business transaction | Query service with @Transactional(readOnly=true) | Distinguish business writes from session repository writes |
| Two parallel requests | Access/update same session concurrently | Check for overwritten updates or lost data |
| Multiple instances | Route next request to another node | Other node sees metadata/session via repository |

Integration tests should run against the corresponding Redis or JDBC repository. MockHttpSession can test controllers, but does not prove TTL, write commands, transactions, or FlushMode/SaveMode of a real repository.

## 14. Choosing Policies by Goal

| Goal | Approach |
|---|---|
| Reduce intermediate writes within a request | Evaluate FlushMode.ON_SAVE first |
| Avoid serializing every session attribute | Evaluate SaveMode.ON_SET_ATTRIBUTE |
| Application mutates mutable objects in session without re-setting | Fix code to re-set; or consider ON_GET_ATTRIBUTE with measurement |
| Keep idle timeout accurate to activity | Allow lastAccessedTime updates per session access policy |
| Public endpoint not needing a session | Avoid accessing HttpSession and avoid creating new sessions |
| Stateless API | Configure stateless security fitting architecture; verify filters do not use sessions |
| Prevent read requests from extending login sessions | Design dedicated idle/absolute timeout policy; do not expect SaveMode to solve it |
| Business data requiring atomicity | Store in business database with appropriate transactions/locking |

Do not sacrifice idle timeout semantics just to save a few writes. If any authenticated activity should keep the login session alive, updating lastAccessedTime is required behavior. If only a specific subset of actions may extend a session, define that subset clearly and implement dedicated timeout checks.

## 15. Checklist Before Optimizing Write Policies

Before changing session write policies, verify:

- Distinguished session metadata, session attributes, and business data.
- Identified which requests/filters actually access HttpSession.
- Understood that getSession(false) avoids creating a new session but does not necessarily avoid updating lastAccessedTime.
- Selected FlushMode based on needed write timing and I/O budget.
- Aligned SaveMode with how the application updates attributes.
- No unguarded mutations of mutable objects in the session without understanding dirty tracking.
- Read-only business transactions are not mistaken for read-only session repositories.
- Measured Redis/JDBC write load before and after changes.
- Tested idle timeout, absolute timeout, and logout.
- Tested concurrent requests and multiple instances.
- Never logged session IDs or authentication data into logs/metrics.

A read-only request can still constitute session activity. When a request accesses HttpSession, Spring Session may update lastAccessedTime and refresh TTL to reflect idle timeout. SaveMode helps control which attributes are saved and FlushMode helps control flush timing; both must be chosen alongside how the filter chain uses sessions and your application's security requirements.

## References

- [Spring Session — Redis Configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session — JDBC Configuration](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
- [FlushMode Javadoc](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/FlushMode.html)
- [SaveMode Javadoc](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/SaveMode.html)
- [Spring Session — HttpSession Integration](https://docs.spring.io/spring-session/reference/http-session.html)
- [Jakarta Servlet — HttpSession](https://jakarta.ee/specifications/servlet/)
