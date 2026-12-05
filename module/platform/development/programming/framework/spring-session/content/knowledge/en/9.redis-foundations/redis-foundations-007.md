# Creating, Reading, Saving, Deleting, and Changing Session IDs in Redis

## Lesson Objectives

Redis is an in-memory key-value data store commonly used as a shared session repository when a Spring application runs across multiple instances. To operate Spring Session with Redis, you need to understand basic Redis operations and how Spring Session maps a session's lifecycle onto the repository.

After this lesson, you will be able to:

- Explain how Redis organizes keys, values, hashes, and TTLs.
- Distinguish direct Redis operations from session operations through Spring Session.
- Describe how sessions are created, read, updated, saved, and deleted in Redis.
- Understand why session data can be written at the end of a request or immediately upon change.
- Safely change the Session ID through the Servlet API.
- Inspect keys, data types, and TTLs with `redis-cli` without corrupting session data.
- Recognize the risks of manually modifying or deleting Spring Session's internal keys.

## 1. Redis Stores Data by Key

Redis is a key-value data store. Each value is accessed via a key. A key can represent a string, hash, list, set, sorted set, or another data type supported by Redis.

Some basic commands:

| Command | Effect |
|---|---|
| `SET key value` | Creates or overwrites a string value |
| `GET key` | Reads a string value |
| `DEL key` | Deletes one or more keys |
| `EXPIRE key seconds` | Sets a time to live in seconds |
| `TTL key` | Views remaining seconds before the key expires |
| `PTTL key` | Views remaining time in milliseconds |
| `TYPE key` | Views the data type of a key |
| `HSET key field value` | Writes a field into a hash |
| `HGET key field` | Reads a field from a hash |
| `HGETALL key` | Reads all fields and values of a hash |

Example of creating a standalone key for application data:

~~~text
SET demo:cart:42 "cart-2026"
GET demo:cart:42
EXPIRE demo:cart:42 1800
TTL demo:cart:42
DEL demo:cart:42
~~~

This example illustrates basic Redis operations. The `demo:cart:42` key is application data created by the example, not an internal Spring Session key.

### Key Namespace

Keys should have a namespace to distinguish applications, environments, and data types. For example:

- `shop:dev:cart:42`
- `shop:prod:cache:product:1001`
- `shop:session:sessions:<session-id>`

Spring Session has its own namespace. The default namespace typically starts with `spring:session`; you can configure a different namespace depending on your environment and Spring Boot version.

Avoid letting multiple applications share a namespace if they have different data structures or session policies. Namespaces prevent key collisions, but they do not replace Redis access permissions or data separation across applications.

## 2. Redis Hashes and TTL

Spring Session Redis typically stores session data as a hash and auxiliary key structures managed by the repository. A hash can hold multiple fields, such as creation time, last accessed time, inactivity timeout, and serialized session attributes.

Standalone hash example illustrating Redis:

~~~text
HSET demo:profile:42 name "An" locale "vi"
HGET demo:profile:42 name
HGETALL demo:profile:42
TYPE demo:profile:42
~~~

`HGETALL` output depends on the stored data. For real sessions, some values may be serialized as byte arrays or formats that `redis-cli` does not display as human-readable text.

### What Is TTL?

TTL (time to live) is the remaining time before a key expires. Redis can automatically remove a key when its TTL reaches zero.

Example:

~~~text
SET demo:temporary "value"
EXPIRE demo:temporary 60
TTL demo:temporary
~~~

Common return values of `TTL`:

- A positive number: the key exists and has that many seconds remaining.
- `-1`: the key exists but has no expiration set.
- `-2`: the key does not exist.

For sessions, the inactivity timeout is configured in Spring Session. The repository translates this policy into retention lifetimes in Redis. Exact details of when physical keys are deleted and when the repository detects session expiration depend on the implementation.

Do not arbitrarily set TTLs manually on individual internal Spring Session keys. If a key's TTL falls out of sync with session metadata, the repository may read, delete, or emit lifecycle events unexpectedly.

## 3. How Spring Session Maps Sessions to Redis

In Servlet applications, controllers typically interact via `HttpSession`. Spring Session plugs into the Servlet filter chain and translates session operations to the Redis repository.

Key components:

| Component | Role |
|---|---|
| `HttpSession` | Servlet API used by controllers and filters |
| `SessionRepositoryFilter` | Wraps request/response and replaces session management |
| `RedisIndexedSessionRepository` | Common Redis repository supporting session indexing |
| `RedisConnectionFactory` | Provides connections to Redis |
| `CookieHttpSessionIdResolver` | Reads and sends Session IDs via cookies |
| Session ID | Identifier used by the repository to locate the session data |

High-level flow:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant F as SessionRepositoryFilter
    participant R as Redis Session Repository
    participant D as Redis

    B->>F: Request + SESSION Cookie
    F->>R: findById(sessionId)
    R->>D: Read session data
    D-->>R: Hash and metadata
    R-->>F: Session
    F->>F: Wrap request as HttpSession
    F-->>B: Response
    F->>R: Save session changes
    R->>D: Write data and expiration
~~~

Redis acts as the shared state store. Each application instance can read the same session provided it uses the same Redis endpoint, namespace, serializer, and compatible configuration.

Spring Session manages internal keys and data. Applications should not guess the full Redis schema to write or delete those keys directly.

## 4. Creating a Session in Redis

Typically, a session is created when the application or framework requests a new session. With the Servlet API:

- `request.getSession()` returns the existing session or creates a new one if none exists.
- `request.getSession(false)` returns only an existing session; otherwise it returns `null`.

Example controller creating a session when adding an item:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CartController {

    @PostMapping("/cart")
    public String createOrUpdateCart(
            HttpServletRequest request,
            @RequestParam String cartId) {

        HttpSession session = request.getSession();

        session.setAttribute("cartId", cartId);
        return "Cart stored in session";
    }
}
~~~

If the request does not already have a session, Spring Session creates one through the repository. As the response completes through the filter chain, the repository saves the data and the resolver sends the Session ID back to the client, usually via a cookie.

Depending on flush settings, some changes may be pushed to Redis immediately during processing. Under end-of-request save mode, the repository writes changes when the request finishes.

Do not create a session on every endpoint if the endpoint does not need state. Use `getSession(false)` to check for an existing session without inadvertently creating a new one.

## 5. Reading a Session from Redis

The client sends back the Session ID in a cookie or header according to the configured resolver. Spring Session uses that ID to look up the session in the Redis repository.

Example reading an attribute without creating a new session:

~~~java
@GetMapping("/cart")
public String readCart(HttpServletRequest request) {
    HttpSession session = request.getSession(false);

    if (session == null) {
        return "No active session";
    }

    String cartId = (String) session.getAttribute("cartId");

    return cartId == null ? "Cart not found" : "Cart: " + cartId;
}
~~~

Read sequence:

1. Client sends a cookie containing the Session ID.
2. `SessionRepositoryFilter` reads the ID via the resolver.
3. The repository looks up the session in Redis.
4. If found, the session is attached to the request wrapper.
5. The controller reads the attribute via `getAttribute`.

If Redis does not have a matching session, the session has expired, or the ID is invalid, `getSession(false)` returns `null`. If the controller calls `getSession()`, a new session may be created.

### Inspecting Data with `redis-cli`

You can use `SCAN` to find keys by namespace:

~~~text
SCAN 0 MATCH spring:session:* COUNT 100
~~~

`SCAN` returns a cursor and a batch of keys. Continue calling `SCAN` with the new cursor until the cursor becomes `0`. Results may shift as keys are added or deleted concurrently.

Once you have a specific key, you can inspect:

~~~text
TYPE <key>
TTL <key>
PTTL <key>
HGETALL <key>
~~~

Internal key and field structures depend on the repository and Spring Session version. Treat these commands as inspection tools. Do not assume every session key is a hash or every attribute is readable as plain text.

In production environments, avoid `KEYS` with broad patterns because it can block Redis when key counts are high. `SCAN` is better suited for iterating over keys in batches.

## 6. Updating and Saving Session Changes

When a controller calls `setAttribute`, Spring Session marks the attribute as updated according to the repository's save mechanism.

Example:

~~~java
HttpSession session = request.getSession();
session.setAttribute("cartId", "cart-100");
session.setAttribute("locale", "vi");
~~~

Two concepts should be distinguished:

- `SaveMode` determines which set of attributes should be saved when the session is written.
- `FlushMode` determines when changes are pushed down to the repository.

Specific modes and defaults depend on the Spring Session version and repository. Under common configurations:

| Mode | General Behavior |
|---|---|
| `SaveMode.ON_SET_ATTRIBUTE` | Saves attributes that were set or marked as changed |
| `SaveMode.ON_GET_ATTRIBUTE` | Also includes attributes that were read in the set to be saved |
| `SaveMode.ALWAYS` | Saves all attributes whenever the session is saved |
| `FlushMode.ON_SAVE` | Batches changes and writes when the session is saved, typically at request end |
| `FlushMode.IMMEDIATE` | Writes changes as early as possible after update operations |

Example configuration via properties:

~~~properties
spring.session.redis.namespace=shop:session
spring.session.redis.flush-mode=on-save
spring.session.redis.save-mode=on-set-attribute
spring.session.timeout=30m
~~~

Check the property names and supported values in your project's exact Spring Boot/Spring Session versions. When auto-configuration is already active, avoid adding overlapping manual configuration.

### Mutating Mutable Objects

If a session holds a `List`, `Map`, or mutable object, modifying the object in place might not be detected by dirty tracking the way you expect.

Example:

~~~java
@SuppressWarnings("unchecked")
List<String> items =
        (List<String>) session.getAttribute("items");

items.add("BOOK-01");

// Re-set to explicitly indicate the attribute changed.
session.setAttribute("items", items);
~~~

An easier-to-reason-about approach is to create a new object and call `setAttribute`. This is especially helpful with a shared repository and concurrent requests.

Do not treat `FlushMode.IMMEDIATE` as a transaction mechanism. It controls write timing; it does not prevent lost updates when concurrent requests modify the same attribute.

## 7. Deleting a Session in Redis

When a user logs out or the application needs to destroy a session, it can call `invalidate()`:

~~~java
@PostMapping("/logout")
public String logout(HttpServletRequest request) {
    HttpSession session = request.getSession(false);

    if (session != null) {
        session.invalidate();
    }

    return "Logged out";
}
~~~

Spring Session handles deleting the session through the repository. The resolver can also emit instructions for the client to clear the cookie or stop sending the Session ID.

High-level steps:

1. The application retrieves the existing session.
2. The application calls `invalidate()`.
3. Spring Session marks the session as terminated.
4. The repository deletes the session data and updates any necessary auxiliary structures.
5. The resolver sends a response expiring the cookie or identifier per the active mechanism.

Do not use `DEL` directly on a Redis session key as a substitute for `invalidate()`. A session can involve multiple keys, indexes, or metadata. Deleting one key manually can leave orphaned auxiliary data or suppress necessary events.

If an administrative operation needs to delete a specific session, use the repository API or an application-provided admin feature rather than modifying internal Redis structures directly.

### Deleting an Independent Redis Key

For application-managed data that you own yourself, you can use `StringRedisTemplate`:

~~~java
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

@Service
public class TemporaryValueService {

    private final StringRedisTemplate redis;

    public TemporaryValueService(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void save(String key, String value) {
        redis.opsForValue().set(key, value);
    }

    public String read(String key) {
        return redis.opsForValue().get(key);
    }

    public Boolean delete(String key) {
        return redis.delete(key);
    }
}
~~~

This operates on your own business keys. Do not use this service to write directly to internal keys managed by Spring Session.

## 8. Changing the Session ID

The Session ID is the identifier sent back by the client in requests. When a user logs in or changes privilege levels, the application should rotate the ID to protect against session fixation.

In the Servlet API, you can call:

~~~java
request.changeSessionId();
~~~

Spring Session integrates with the request wrapper to swap the ID and update the repository. The resolver sends the new identifier back to the client.

Illustrative example:

~~~java
@PostMapping("/login/complete")
public String completeLogin(HttpServletRequest request) {
    HttpSession session = request.getSession();

    // In practice, the user must be authenticated before this operation.
    request.changeSessionId();

    session.setAttribute("authenticated", true);
    return "Login completed";
}
~~~

This example only illustrates when to rotate the ID. Never set authentication attributes based on client input. In applications using Spring Security, use the framework's built-in session fixation protection and avoid implementing overlapping manual ID rotation logic.

### What Changes in Redis?

When the Session ID changes, the repository must make the new identifier point to the current session state and ensure the old ID can no longer be used as a valid session under the ID-change flow. Exact key operations, index updates, and save ordering depend on the repository.

Do not manually execute:

~~~text
RENAME spring:session:sessions:old-id spring:session:sessions:new-id
~~~

This command only renames a single key. It does not update all indexes, metadata, expiration keys, or state managed by Spring Session. Using `request.changeSessionId()` or Spring Security's built-in mechanism is much safer.

### Distinguishing ID Rotation from Creating a New Session

- Changing the ID preserves the current session context while swapping the identifier the client uses.
- Creating a new session starts a fresh context and does not necessarily retain all attributes from the old session.
- Invalidating destroys the current session and makes the old ID unable to load it.

Choose the operation matching your business objective. After changing the ID, test that the new ID loads the session and the old ID is no longer accepted.

## 9. TTL and Session Lifetime

Spring Session typically configures a session's maximum inactivity interval. For example:

~~~properties
spring.session.timeout=30m
~~~

This duration is generally mapped to TTLs in the Redis repository. When the session is accessed, the last accessed time and expiration can be updated per configuration.

Distinguish between:

- **Session timeout**: The server-side session inactivity policy.
- **Redis key TTL**: The remaining lifetime of a physical key.
- **Cookie Max-Age**: How long the browser retains the cookie.
- **Expiration event firing time**: May depend on Redis notifications and how the repository detects expiration.

These values are related but not identical. A surviving cookie does not guarantee the repository still holds the session. Nor does a key expiring mean listeners fire on the exact millisecond of the timeout.

When checking TTL, run `TTL` or `PTTL` on a specific key and understand which structure that key belongs to. Do not extend internal keys manually with `EXPIRE` to prolong a session; update lifetimes through configuration or the appropriate session APIs.

## 10. Namespaces and Checking Redis in Multi-Instance Environments

Application instances must agree on:

- The Redis endpoint or cluster.
- The Spring Session namespace.
- Serialization configuration.
- Timeout, save mode, and flush mode policies.
- Resolver and cookie/header configuration.
- Compatible versions during rolling deployments.

Example of two instances sharing the same configuration:

~~~properties
spring.data.redis.host=redis.internal
spring.data.redis.port=6379
spring.session.redis.namespace=shop:session
spring.session.timeout=30m
~~~

If App A writes sessions to the `shop:session` namespace while App B reads a different namespace, App B will not find the session even when connected to the same Redis server.

### Useful Inspection Commands

With a configured namespace, you can use:

~~~text
SCAN 0 MATCH shop:session:* COUNT 100
INFO keyspace
DBSIZE
~~~

These commands help inspect keys and Redis statistics. `DBSIZE` counts keys in the current database, not solely sessions. `INFO keyspace` provides per-database counts. Do not use these totals to deduce the exact session count if Redis also stores other data.

Do not run `FLUSHDB` or `FLUSHALL` to clear sessions in a shared environment. Those commands can wipe data for multiple applications and cause widespread outages.

## 11. Serialization and Data Compatibility

Redis stores bytes or strings; Java objects must be serialized before saving. Spring Session uses a serializer determined by repository configuration and library version.

When storing session attributes:

- Objects must be compatible with the serializer.
- Instances must use compatible serializers.
- Avoid storing objects tied to requests, connections, threads, or persistence contexts.
- DTOs in sessions should have stable schemas.
- Rolling deployments must account for older instances reading data written by newer instances.

If an instance cannot deserialize an attribute, requests may fail even though the key still exists in Redis. Inspect serialization logs, class versions, and serializer settings before deleting data.

When changing a DTO structure, maintain compatibility while both versions run concurrently or use versioning to convert data. Avoid relying on wiping all sessions to mask incompatibility errors if that unexpectedly destroys user state.

## 12. Direct Redis Operations to Avoid

Redis permits direct key manipulation, yet internal Spring Session keys are part of the repository's structure.

Avoid:

- Using `SET` to overwrite a session hash key with a string.
- Using `DEL` on a single key without accounting for related auxiliary keys.
- Using `RENAME` to manually rotate a Session ID.
- Using `EXPIRE` to extend TTL without updating session metadata.
- Using `KEYS *` on production Redis with large keysets.
- Using `FLUSHDB` or `FLUSHALL` to log users out.
- Reading or writing full session attributes into logs.

Prefer:

- Using `HttpSession` in controllers or web services.
- Using the Spring Session repository API for supported administrative operations.
- Using `RedisTemplate` for business keys owned by the application.
- Using `SCAN`, `TYPE`, `TTL`, and `PTTL` for data inspection.
- Using metrics and scrubbed logs without sensitive data for operations.
- Testing delete, expire, and ID rotation operations against an integrated repository.

## 13. Testing the Session Lifecycle in Redis

Tests should verify that sessions can be created, loaded, updated, deleted, and ID-rotated across multiple requests.

An integration test workflow:

1. Start a test Redis instance or Testcontainers.
2. Start the Spring application context with Spring Session Redis.
3. Send a request that creates a session and stores an attribute.
4. Capture the cookie or header containing the Session ID from the response.
5. Send a follow-up request with the same identifier and verify the attribute is restored.
6. Update the attribute and send a new request to verify the saved data.
7. Rotate the Session ID and verify the new ID loads the session.
8. Send a request with the old ID and verify it can no longer restore the session.
9. Invalidate the session and verify the repository no longer returns it.
10. Check TTL per configuration and verify expiration under controlled test conditions.

### Example Test via MockMvc

~~~java
MvcResult created = mockMvc.perform(post("/cart")
        .param("cartId", "cart-100"))
    .andExpect(status().isOk())
    .andReturn();

Cookie cookie = created.getResponse().getCookie("SESSION");

mockMvc.perform(get("/cart")
        .cookie(cookie))
    .andExpect(status().isOk());
~~~

This example only illustrates preserving the cookie across two requests. The cookie name must match the serializer/resolver configuration. To verify real Redis behavior, tests must run against an actual Redis repository; in-memory mock sessions do not test serialization, TTLs, or keyspaces.

### Testing TTLs

Do not rely on a single fixed `Thread.sleep` assuming events or key expiration happen at the exact moment. Use short timeouts, bounded polling, and repository state checks. Redis expiration follows server mechanics, so observed timing can lag slightly behind the nominal TTL figure.

### Testing Multiple Instances

Start two application contexts sharing the same Redis, namespace, and serializer. Create a session in App A, capture the ID, send a request to App B, and verify the attribute. Then update it on B and read it back on A. This test proves the session is shared via Redis rather than living only in one process's memory.

## 14. Common Issues

**Session is created but no key appears in Redis.**  
Check Redis connectivity, repository auto-configuration, namespace, filter registration, and whether the request actually called `getSession()`. Under end-of-request flush mode, check after the response completes.

**Key exists but the controller cannot read the session.**  
Check the Session ID sent by the client, cookie/header resolver, namespace, serializer, and TTL.

**TTL is -1.**  
The key may lack an expiration. Check whether the key is actually a session key or other data, then inspect timeout and repository settings. Do not apply TTL manually to internal keys.

**ID rotated but the old ID still loads the session.**  
Check the `request.changeSessionId()` flow, Spring Security session fixation configuration, and repository. Do not manually rename Redis keys as a fix.

**Deleted a key but the session still exists.**  
A session may span multiple keys and indexes. Invalidate or delete through the repository API instead of deleting a single key.

**App A sees the session but App B does not.**  
Check Redis endpoint, namespace, serializer, cookie name, resolver configuration, and application versions.

**Session loses data after a rolling deployment.**  
Check DTO class changes, serializer settings, and cross-version data compatibility. Keep session formats compatible during transitions.

## 15. Self-Check

1. What roles do Redis keys and values serve?
2. What special values does `TTL` return when a key does not exist or has no expiration?
3. Through which component does Spring Session connect `HttpSession` and the Redis repository?
4. Why should you not use `DEL` directly to log out a session?
5. How does `SaveMode` differ from `FlushMode`?
6. Why should changing the Session ID use `request.changeSessionId()`?
7. Are session timeout, Redis TTL, and cookie Max-Age the same?
8. Why must two instances use the same namespace and serializer?
9. When should you use `SCAN` instead of `KEYS`?
10. What should you test to verify a session is shared via Redis between two instances?

### Suggested Answers

1. A key is the identifier used to access data; a value is the data stored under that key.
2. `TTL` returns `-1` when a key exists without an expiration and `-2` when the key does not exist.
3. `SessionRepositoryFilter` wraps the request and delegates session operations to the repository.
4. Because a session can involve multiple keys, indexes, and metadata; calling `DEL` on one key can leave inconsistent auxiliary data behind.
5. `SaveMode` selects which attributes are saved; `FlushMode` selects when changes are written to the repository.
6. Because Spring Session integrates with the Servlet request and repository to update the identifier together with related data.
7. No. Timeout is the server-side session policy, TTL is the Redis key lifetime, and Max-Age is the client-side cookie lifetime.
8. If namespaces or serializers differ, an instance may fail to locate or read the session.
9. `SCAN` iterates through keys in batches and avoids large blocking operations like `KEYS` in production.
10. Create a session on A, send the same ID to B, verify the attribute, update it on B, and read it back on A.

## Conclusion

Redis provides key-value, hash, and TTL primitives for storing expiring data. Spring Session uses a Redis repository to create, find, update, and delete sessions, while Servlet applications continue interacting through `HttpSession`. The Session ID is transmitted via cookies or headers; when rotating the ID, applications should use `request.changeSessionId()` so the repository and resolver coordinate the update properly.

Internal Spring Session keys may include session data, indexes, and expiration metadata. Therefore, inspect Redis using `SCAN`, `TYPE`, `TTL`, and `PTTL`, while lifecycle operations must go through the Spring Session API. When multiple instances share Redis, namespaces, serializers, timeouts, and resolvers must align; integration tests should verify create, read, save, delete, and ID rotation end to end.
