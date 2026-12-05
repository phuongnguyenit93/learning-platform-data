# Metadata, Attributes, and Conceptual Session Data Organization

When Spring Session uses Redis, the session is stored server-side as Redis data. The browser typically holds only the session ID in a cookie; the session ID allows the application to locate the corresponding session data in the repository. To operate and troubleshoot the system, you need to understand what parts make up session data, how metadata differs from business attributes, and how Redis organizes those parts.

Spring Session Data Redis typically represents a session as a Redis hash. The hash contains lifecycle management metadata and the application's attribute fields. Depending on the repository, Spring Session version, and configuration, Redis may also contain keys for tracking expiration, indexes for session lookup, and event-publishing channels. These auxiliary keys are implementation details; applications should manipulate sessions through Spring Session APIs rather than modifying Redis structures directly.

## Objectives

After this lesson, you will be able to:

- Distinguish session metadata from application-stored attributes.
- Understand the Redis hash structure representing a session.
- Explain the roles of namespaces, session IDs, expiration keys, and indexes.
- Understand why attribute values must be serialized.
- Keep session data compact, consistent, and compatible across upgrades.
- Use read-only Redis commands to inspect session data safely.

## 1. A Session Consists of Metadata and Application Attributes

A session has two main data groups:

| Data Group | Examples | Who Manages It? |
|---|---|---|
| Session metadata | ID, creation time, last accessed time, max inactive interval | Spring Session and the repository |
| Session attributes | User ID, cart ID, locale, workflow state | Application set via the session API |

Metadata lets Spring Session know when the session was created, when it was last accessed, and when it should expire. Application attributes hold the state that business logic wants to share across multiple requests.

For example, an e-commerce application might store `cartId`, `locale`, and a few UI preferences in the session. Detailed user profiles, full product catalogs, or large file contents should live in an appropriate business data store; the session should hold only the necessary reference IDs.

In a Servlet application, code typically works with `HttpSession`:

~~~java
HttpSession session = request.getSession();
session.setAttribute("cartId", cartId);
session.setAttribute("locale", "vi");

String currentLocale =
        (String) session.getAttribute("locale");
~~~

With Spring Session, the Servlet API stays unchanged. The Redis repository captures changes and persists session data on the server side. The application does not need to construct Redis keys or serialize individual attributes manually.

## 2. The Redis Hash Representing a Session

In the common Spring Session Data Redis structure, each session has its own Redis hash. With the typical default namespace `spring:session`, the hash key has the form:

~~~text
spring:session:sessions:<sessionId>
~~~

Where `<sessionId>` is the ID assigned by Spring Session. The hash holds metadata fields and attribute fields. You can visualize the structure as follows:

~~~text
Redis
└── spring:session:sessions:<sessionId>   (HASH)
    ├── creationTime                      (metadata)
    ├── lastAccessedTime                  (metadata)
    ├── maxInactiveInterval                (metadata)
    ├── sessionAttr:cartId                 (attribute)
    ├── sessionAttr:locale                 (attribute)
    └── sessionAttr:checkoutStep           (attribute)
~~~

This is the conceptual model of the common Redis repository, not a guarantee that every version or repository uses the exact same field names. Do not build business logic on internal key names. When you need to check the exact layout, consult the documentation for your specific Spring Session version and your application's namespace configuration.

Three common metadata fields:

- `creationTime`: When the session was created, typically stored as epoch time in milliseconds.
- `lastAccessedTime`: The most recent access timestamp recorded by the repository.
- `maxInactiveInterval`: Maximum inactivity period before the session expires, typically in seconds.

Fields starting with `sessionAttr:` hold the application's attribute values. This prefix separates business data from metadata managed by Spring Session.

## 3. Session ID, Namespace, and Redis Keys

The session ID is a session's identifier. The session cookie typically carries this ID so subsequent requests can send it back. Spring Session uses the ID to look up the corresponding hash in Redis.

A namespace is a prefix that isolates data across applications or environments sharing Redis. For example:

~~~yaml
spring:
  session:
    redis:
      namespace: portal:session
~~~

With this namespace, session keys may start with `portal:session:sessions:` instead of `spring:session:sessions:`. Auxiliary key names are also organized under that namespace according to the repository.

Namespaces are useful when:

- Multiple applications share one Redis cluster.
- Staging and production need data separation.
- One application maintains multiple independent session groups.
- Key collisions between services must be avoided.

A namespace is not a separate Redis database. It is a prefix in the key name. If two applications share the same namespace and ID convention, data can collide or be misread. Set a distinct, stable, easily identifiable namespace per application/environment.

Never place usernames, emails, access tokens, or sensitive data in a namespace or key name. Keys can appear in logs, metrics, monitoring tools, and data dumps.

## 4. Session Attributes Are Serialized

Values in Redis are not live Java objects sitting on the JVM heap. Spring Session must serialize attributes into bytes before storing them and deserialize them when loading the session.

For example, the application stores an object:

~~~java
session.setAttribute("cartSummary", cartSummary);
~~~

The repository uses the configured serializer to convert `cartSummary` into data suitable for Redis storage. When another request loads the session, the serializer converts that data back into the object used by the application.

The serializer directly affects:

- The byte format stored in each attribute field.
- Data readability across instances running different application versions.
- Payload size and serialization/deserialization latency.
- Compatibility when classes or object structures change.
- Security risk if untrusted data is deserialized unsafely.

Spring Session Data Redis typically defaults to Java serialization if the application does not configure another serializer. The application can supply a serializer bean named `springSessionDefaultRedisSerializer` to customize the format. The following example illustrates using JSON:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.serializer.GenericJackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.RedisSerializer;

@Configuration
public class SessionRedisSerializationConfiguration {

    @Bean
    RedisSerializer<Object> springSessionDefaultRedisSerializer() {
        return new GenericJackson2JsonRedisSerializer();
    }
}
~~~

This is an illustrative example; verify the bean name and serializer hook against the Spring Session version you use. With JSON, design appropriate type metadata and allowed-type deserialization policies. Do not enable broad polymorphic typing for untrusted data. Only store controlled application types and test cross-version compatibility.

Do not swap the serializer on only a subset of instances while sessions are active if new nodes cannot read data written by old nodes. When changing formats, plan a migration: support reading the old format during the transition window, migrate data in a controlled manner, or wait for old sessions to expire before removing the legacy serializer.

## 5. Organizing Session Attributes

Sessions suit small, short-lived state needed across multiple requests. Prefer storing:

- Authenticated user ID or tenant ID.
- Reference IDs for carts, drafts, or business workflows.
- Locale, timezone, or a few UI preferences.
- Small status flags and temporary navigation state.

Avoid storing:

- Full JPA entities or object graphs with many relationships.
- Large search result lists or entire multi-item shopping carts.
- Files, images, large binary payloads, or report data.
- Objects holding connections, streams, requests, responses, or runtime resources.
- Passwords, long-lived access tokens, or secrets unnecessary for subsequent requests.

An oversized session increases Redis memory consumption, network traffic, serializer overhead, and read/write latency. When multiple concurrent requests update the same session, large payloads also increase processing cost and the risk of overwriting updates.

For example, instead of storing an entire order object:

~~~java
// Avoid: large object graph that may contain continuously changing data.
session.setAttribute("order", orderEntity);

// Cleaner: store only the necessary reference ID.
session.setAttribute("activeOrderId", orderId);
~~~

When order details are needed, the service reads by `orderId` from the database and checks authorization. The session should not become a secondary copy of the business database.

## 6. Naming Attributes and Avoiding Conflicts

Attribute names should be meaningful, stable, and consistent across modules. If multiple components share the session, agree on a naming convention to prevent accidental overwrites.

For example:

| Attribute Name | Content | Notes |
|---|---|---|
| `auth.userId` | User ID | Use only if aligned with the current security mechanism |
| `cart.id` | Cart ID | Primary data resides in the database |
| `ui.locale` | Language code | Small value |
| `flow.checkoutId` | Checkout flow ID | Primary business state lives in service/domain store |

Dotted names are merely an application-chosen string convention; the Redis hash field may store this name after the `sessionAttr:` prefix. Spring Session does not automatically interpret dots as nested structures.

Do not let multiple modules independently use generic names like `data`, `state`, or `user` with conflicting meanings. When renaming an attribute, account for active sessions written by the older version. You can read both the old and new names during a transition period, then remove the old name once legacy sessions expire.

## 7. Metadata and TTL: Key Lifecycles

The `lastAccessedTime` and `maxInactiveInterval` metadata allow Spring Session to compute expiration times. Redis also supports key-level TTLs. The repository combines metadata and expiration mechanisms to manage session lifecycles.

Do not assume a session has only one key or that a Redis TTL represents the entire lifecycle policy. Redis repositories may create auxiliary expiration keys, keep the main hash slightly longer to process events, or maintain indexes. Specific layouts depend on the repository and version.

With an indexed Redis repository, there may be separate expiration keys so Redis emits expiration events, alongside keys/hashes for session lookup. Some internal structures are retained longer than the logical TTL to ensure expiration events are processed. Therefore, when inspecting Redis, do not conclude a session is still valid solely because an auxiliary key still exists.

Session TTLs should be configured through Spring Session or appropriate session APIs. Never manually run `EXPIRE`, `PERSIST`, or `DEL` on internal keys to alter a session's lifecycle. Modifying one key without updating metadata, expiration keys, and indexes can leave state inconsistent.

## 8. Indexes and Auxiliary Data

Besides the primary hash, a repository may maintain indexes to look up sessions by an attribute, such as principal name. This supports operations like finding all sessions belonging to a user or revoking an account's sessions.

An index is not a regular business attribute inside the session hash. It is an auxiliary structure managed by the repository. When a session is created, updated, or deleted, the repository updates the corresponding index.

Do not manually add or remove index members using Redis commands. If an index drifts out of sync with session hashes, lookup queries can return IDs that no longer exist or miss valid sessions. Use Spring Session APIs such as `FindByIndexNameSessionRepository` if your active repository supports index lookups.

Some repositories also use Redis Pub/Sub or keyspace notifications to detect expired/deleted sessions and emit lifecycle events. These mechanisms support synchronization and observability; applications should not depend directly on internal channel names or key structures without a specialized integration requirement.

## 9. Inspecting Redis Data with Read-Only Commands

When troubleshooting, you can use `SCAN` to search keys by namespace. Avoid `KEYS` on production Redis because it scans the entire keyspace and can impact latency.

Example using the default namespace:

~~~bash
SCAN 0 MATCH "spring:session:sessions:*" COUNT 100
~~~

After identifying a specific key in a test or staging environment, you can inspect its data type:

~~~bash
TYPE "spring:session:sessions:<sessionId>"
~~~

If the key is a hash, you can inspect its fields:

~~~bash
HGETALL "spring:session:sessions:<sessionId>"
~~~

And check its TTL:

~~~bash
PTTL "spring:session:sessions:<sessionId>"
~~~

These commands are strictly for observation. Attribute values may be serialized bytes that do not render as human-readable strings. Do not assume binary data is corrupted just because `redis-cli` displays strange characters.

When inspecting production:

- Never put real session IDs into tickets, screenshots, or shared logs.
- Never run `HGETALL` in bulk across all sessions.
- Never output attribute values that may contain personal information or secrets.
- Use masked namespaces and IDs or synthetic data in examples.
- Prefer aggregate metrics such as session counts, TTLs, sizes, and serializer errors.

## 10. Flush Mode, Save Mode, and Attribute Updates

Spring Session provides policies for persisting session changes. Depending on version and repository, configuration controls when flushes occur and which attributes are marked for saving. This matters when the application keeps a mutable object in the session.

For example:

~~~java
Cart cart = (Cart) session.getAttribute("cart");
cart.add(productId);
~~~

If you only mutate the object's contents in memory without calling `setAttribute` again, change detection depends on `SaveMode` and how the repository tracks attributes. Under a policy that saves only when an attribute is set, internal mutations might not be persisted as expected.

A clearer pattern is to re-set the attribute after modifying it:

~~~java
Cart cart = (Cart) session.getAttribute("cart");
cart.add(productId);
session.setAttribute("cart", cart);
~~~

Or select an appropriate save mode and test it with your exact repository. Never assume that mutating any field inside an object is always detected automatically.

Flush mode controls when changes are sent to Redis. Immediate flushing can narrow the window of unpersisted data at the cost of more Redis operations; flushing on request completion batches changes, meaning updates may not be persisted until the end of the request. Weigh latency, concurrent requests, and application consistency requirements.

## 11. Concurrent Requests and Updating the Same Session

Redis hashes support per-field operations, but that does not automatically create an atomic business transaction for the whole session. Two requests can load the same session concurrently, modify the same attribute, and write back at different times. The later write can overwrite the earlier request's changes.

For example:

1. Request A reads `cart` containing two items.
2. Request B reads the exact same value.
3. A adds product X and saves.
4. B adds product Y based on the stale copy and saves.
5. The final value may contain only Y alongside the two original items, losing update X.

For critical data or state subject to concurrent updates, store business state in a database using transactions, optimistic locking, or suitable synchronization. Sessions should hold reference IDs and lightweight navigation state. If a session attribute must be updated by concurrent requests, define an explicit merge policy or serialize updates instead of relying on request arrival order.

## 12. Data Compatibility During Rolling Deployments

In multi-instance deployments, nodes may run two application versions simultaneously for a window of time. An older node may write attributes using an older class or serializer while a newer node loads the same session.

To avoid errors:

- Keep attribute structures stable across versions whenever possible.
- Avoid storing entities or frequently changing object graphs directly.
- Use simple data types or versioned DTOs.
- When changing serializers, build support for reading the old format during the transition period.
- Do not delete classes or rename fields in ways that break deserialization of active sessions before their TTL expires.
- Test requests alternating across old and new instances during rolling deployments.

Example of an attribute storing a versioned object:

~~~java
public record CheckoutState(
        int schemaVersion,
        String checkoutId,
        String currentStep) {
}
~~~

When loading state, the application can inspect `schemaVersion` and transform old data into the new structure. On a Java baseline without records, use a standard DTO with equivalent constructor/getters.

## 13. Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Redis contains many large session hashes | Application stores entities, lists, or large payloads | Move primary data to a database/object store; keep only IDs in the session |
| New nodes cannot read old sessions | Incompatible serializer or class changes | Support reading legacy formats, run a controlled migration, or let old TTLs expire |
| Changes to an object in session are not saved | Save mode only tracks set-attribute calls or repository misses internal mutations | Call `setAttribute` again and test the save mode |
| Sessions cannot be found by user | Principal index not configured or index data out of sync | Check repository/index support and use Spring Session APIs |
| Auxiliary keys remain after session expiration | Expiration/event cleanup has a different lifecycle from the main hash | Check your repository/version; do not judge from a single key |
| Sessions overwritten under concurrent requests | Requests read stale snapshots and write back | Move business data to a store with proper transactions/locking |
| Redis keys collide across applications | Shared namespace or unseparated environments | Set a distinct, stable namespace per application/environment |

## 14. Session Data Organization Checklist

- [ ] Clearly separate Spring Session-managed metadata from application-set attributes.
- [ ] Use a dedicated namespace per application and environment.
- [ ] Store only small data needed across multiple requests.
- [ ] Store reference IDs instead of full entities or large payloads.
- [ ] Use clear attribute names without cross-module collisions.
- [ ] Keep serializers consistent across all instances and plan migrations.
- [ ] Understand the `SaveMode` and `FlushMode` of your active configuration.
- [ ] Never manually alter internal keys, hash fields, expiration keys, or indexes.
- [ ] Test concurrent updates and rolling deployments.
- [ ] Inspect Redis with `SCAN` and read-only commands; never expose session IDs or sensitive data.

In Spring Session Data Redis, a session is typically organized as a hash containing lifecycle metadata and serialized attribute fields. Namespaces separate data across applications, while expiration keys and indexes help the repository manage lifecycles and lookups. Keeping sessions compact, choosing compatible serializers, and letting Spring Session manage internal structures make the application easier to operate, upgrade, and scale across instances.
