# Limits on Attribute Size, Attribute Count, and Total Session Size

Spring Session enables multiple instances of a Spring application to read and write a session through a shared data store such as Redis or JDBC. Because session data is stored outside each instance's memory, session size directly impacts storage capacity, read/write latency, network traffic, and application scalability.

Spring Session provides a unified session management model, but it does not enforce a universal quota across all repositories for the number of attributes, individual attribute size, or total session size. Applications must define an appropriate policy based on actual data, the serializer, and the limits of Redis or the database management system in use.

## Objectives

After this lesson, you will be able to:

- Distinguish limits on attribute count, individual attribute size, and total session size.
- Identify whether a limit originates from Spring Session, the repository, the database, Redis, or cookies.
- Design a size policy and validate before writing attributes to HttpSession.
- Evaluate the impact of TTL, multiple instances, and concurrent requests.
- Test, monitor, and handle errors when a session exceeds its limits.

## 1. Three types of limits to manage

A session typically contains multiple attributes set by the application via HttpSession.setAttribute. For instance, a session might store a user ID, locale, workflow state, and several short-term selections. The following three quotas address three different concerns:

| Quota | Meaning | Risk when exceeded |
|---|---|---|
| Maximum attribute count | Number of application attribute names allowed in a single session | Increases the number of entries to serialize, read, write, and manage; creates many rows if the repository stores each attribute as a row |
| Maximum size of a single attribute | Number of bytes of a serialized value, often including the attribute name in application policy | A single large value can cause spikes in memory, network traffic, or LOB size |
| Maximum total session size | Sum of the representation sizes of all attributes in a session | A single session consumes excessive resources and slows down read/write operations |

You can model the application-level capacity to control as follows:

\[
S_{\text{app}} = \sum_{i=1}^{N} \left(B_{\text{name},i} + B_{\text{value},i}\right)
\]

Where:

- \(N\) is the number of application attributes in the session.
- \(B_{\text{name},i}\) is the byte count of the attribute name under the chosen encoding.
- \(B_{\text{value},i}\) is the byte count of the value after passing through the repository's serializer.

This is the application-level representation size, not the total physical memory consumed by Redis or the database. The store also carries metadata, data structures, indexes, allocation overhead, and replicas. Therefore, leave headroom when setting thresholds.

Do not use Java heap object size as the sole measurement. An object may occupy little memory in the JVM yet produce a large payload after serialization; conversely, a serializer may compress or represent data differently from the original object structure. Vietnamese text, emojis, and multi-byte data also cause character counts to differ from byte counts.

## 2. Which layer enforces the limit?

### 2.1. HttpSession API and Spring Session

The Servlet HttpSession API allows adding, reading, replacing, and removing attributes. This API does not define a general quota for attribute count or total session bytes. Spring Session replaces the default session storage mechanism with a repository, but does not automatically enforce a uniform capacity limit across all repositories.

Therefore, do not assume that merely enabling Spring Session protects the application from a huge attribute or a session containing hundreds of attributes. Policies must be enforced at the application layer or in a custom storage layer capable of controlling write operations.

### 2.2. Redis

Spring Session Data Redis stores session data in Redis. With the common Redis repository, session metadata and attributes are stored in a hash structure; attribute values are serialized before being sent to Redis. Key names, field names, payloads, metadata, and internal structures all contribute to actual storage consumption.

Redis has technical limits and server-level memory configurations, but those are not per-session application quotas. The maxmemory setting governs Redis's overall memory budget. If a session is too large, it can push Redis toward its memory threshold, triggering eviction or causing write failures depending on operational policy.

When using Redis, measure payloads using the exact serializer that Spring Session Redis uses. Changing the serializer, JSON format, data types, or metadata storage layout can change measured sizes and existing data compatibility. Concurrently running instances must agree on the same serialization format.

### 2.3. JDBC

Spring Session JDBC typically stores session metadata in the SPRING_SESSION table and attributes in the SPRING_SESSION_ATTRIBUTES table. The standard schema defines the ATTRIBUTE_NAME column with a finite declared length, usually VARCHAR(200), and the ATTRIBUTE_BYTES column using a binary type suited to the database system.

Actual limits depend on the deployed schema, database engine, LOB or BLOB type, row limits, packet limits, transactions, and driver settings. If changing the schema, ensure instances of the same version understand the new structure. Do not widen columns arbitrarily without evaluating migrations, indexes, and compatibility.

With JDBC, a high attribute count also generates many rows per session. Thus, capping the number of attributes helps even when individual values are small and the binary column has plenty of room.

### 2.4. Cookies and HTTP header limits

In a server-side Spring Session configuration, the cookie normally carries only the session ID for the browser to send back on subsequent requests. Attribute contents are stored in Redis or JDBC, not crammed into the cookie. Therefore, cookie size limits are not the total size limit of the server-side session.

Many browsers enforce a cookie size limit of around 4 KiB per cookie, though exact limits depend on the browser and environment. If a cookie carrying a session ID, signature, or extra data grows too large, requests can fail due to cookie or header limits at the browser, proxy, or server, such as 400 or 431. If an application designs a custom mechanism storing all state in cookies, that is a different model and must evaluate cookie limits, encryption, and security separately.

## 3. Setting a size policy for the application

Start from the data the application genuinely needs to store in the session. The configuration example below merely illustrates an internal policy; the keys under app.session.limits are application-defined properties, not standard Spring Boot properties:

~~~yaml
app:
  session:
    limits:
      max-attributes: 32
      max-attribute-bytes: 16384
      max-session-bytes: 65536

spring:
  session:
    timeout: 30m
    redis:
      namespace: portal:sessions
~~~

In this example, the application allows at most 32 attributes, up to 16 KiB per attribute, and up to 64 KiB total for attribute data. These are not Spring Session defaults or mandatory recommendations. Tune them based on measured payloads, concurrent session counts, Redis or database budgets, and latency requirements.

The three limits complement one another. Capping only total size still permits a session with very many tiny attributes, increasing management overhead. Capping only attribute count still permits a single attribute holding a huge list. Capping only individual attribute size still permits many large values to add up to an oversized session.

Define a clear policy for handling threshold violations:

1. Reject the write and return a handleable business error.
2. If business rules allow, replace large data with a reference ID pointing to a database or object storage.
3. Remove old attributes when business state is no longer needed.
4. Never silently truncate payloads or drop partial data, as doing so can corrupt business state.

## 4. Measuring payloads with the repository serializer

The size to check is the post-serialization size. Build a shared sizer and configure it with the repository's actual serializer. With Spring Session Redis, if the application has configured a serializer bean named springSessionDefaultRedisSerializer, you can create an adapter like this:

~~~java
import java.nio.charset.StandardCharsets;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.data.redis.serializer.RedisSerializer;

@Bean
SessionAttributeSizer sessionAttributeSizer(
        @Qualifier("springSessionDefaultRedisSerializer")
        RedisSerializer<Object> serializer) {
    return (name, value) -> {
        byte[] payload = serializer.serialize(value);
        int nameBytes = name.getBytes(StandardCharsets.UTF_8).length;
        return nameBytes + (payload == null ? 0 : payload.length);
    };
}
~~~

The adapter above is only accurate when the injected serializer is the exact serializer used by the repository to store attributes. If the application uses JDBC or a different serializer, write an adapter matching the repository's actual converter or serializer. Measuring with an arbitrary JSON mapper cannot accurately represent payloads if the repository persists in a different format.

The sizer interface can stay independent of the repository:

~~~java
@FunctionalInterface
public interface SessionAttributeSizer {
    int serializedBytes(String name, Object value);
}
~~~

The size computed in the example includes the attribute name bytes and serialized payload. It does not yet include metadata, Redis hash overhead, or JDBC row and index overhead. Use it as an application-level policy threshold and leave headroom for store overhead.

## 5. Checking before writing an attribute

Centralize session write operations in a service so business flows share the same policy. The example below illustrates checking attribute count, new attribute size, and total size before calling HttpSession.setAttribute:

~~~java
import java.util.Enumeration;
import java.util.Objects;

import jakarta.servlet.http.HttpSession;

public final class SessionBudget {
    private final SessionAttributeSizer sizer;
    private final int maxAttributes;
    private final int maxAttributeBytes;
    private final long maxSessionBytes;

    public SessionBudget(
            SessionAttributeSizer sizer,
            int maxAttributes,
            int maxAttributeBytes,
            long maxSessionBytes) {
        this.sizer = Objects.requireNonNull(sizer);
        if (maxAttributes < 1 || maxAttributeBytes < 0
                || maxSessionBytes < 0) {
            throw new IllegalArgumentException("Invalid session limits");
        }
        this.maxAttributes = maxAttributes;
        this.maxAttributeBytes = maxAttributeBytes;
        this.maxSessionBytes = maxSessionBytes;
    }

    public void setAttribute(
            HttpSession session, String name, Object value) {
        Objects.requireNonNull(session);
        Objects.requireNonNull(name);

        // Per the Servlet API, a null value is equivalent to removing the attribute.
        if (value == null) {
            session.removeAttribute(name);
            return;
        }

        int newBytes = sizer.serializedBytes(name, value);
        if (newBytes > maxAttributeBytes) {
            throw new IllegalArgumentException(
                    "Session attribute exceeds its size limit: " + name);
        }

        int otherAttributeCount = 0;
        long otherAttributeBytes = 0;
        Enumeration<String> names = session.getAttributeNames();
        while (names.hasMoreElements()) {
            String oldName = names.nextElement();
            // Replacing an existing attribute does not increase the count.
            if (oldName.equals(name)) {
                continue;
            }
            Object oldValue = session.getAttribute(oldName);
            if (oldValue != null) {
                otherAttributeCount++;
                otherAttributeBytes +=
                        sizer.serializedBytes(oldName, oldValue);
            }
        }

        if (otherAttributeCount + 1 > maxAttributes) {
            throw new IllegalArgumentException(
                    "Session has too many attributes");
        }
        if (otherAttributeBytes + newBytes > maxSessionBytes) {
            throw new IllegalArgumentException(
                    "Session exceeds its total size limit");
        }

        session.setAttribute(name, value);
    }
}
~~~

This example demonstrates an application-level policy, not a built-in quota feature in Spring Session. For Spring Boot 2 using the older Servlet API, replace jakarta.servlet imports with javax.servlet. In a production application, use a dedicated business exception and map it to an appropriate response for your protocol.

During validation, handle three cases properly:

- Adding a new name: attribute count increases by one.
- Overwriting an existing name: replaces the old size with the new size without increasing count.
- Writing a null value or calling removeAttribute: the attribute is excluded from both count and total size.

Iterating over all attributes before every write incurs cost proportional to attribute count. This works well when the attribute count limit is small. If sessions have many attributes or very frequent writes, consider a more compact session structure or a dedicated state manager.

Important: check-then-write consists of two separate operations. Two concurrent requests on the same session can both read the old total size, both pass the check, and then both write, causing the final total to exceed the limit. Synchronizing with synchronized in one instance does not protect other instances. If the quota is a hard constraint, serialize updates per session ID with a bounded distributed lock or implement atomic check-and-write at the repository layer. Locking mechanisms must have timeouts, error handling, and safe release to avoid hanging sessions.

For complete control, ensure all attribute write paths in the application go through the service or a controlled wrapper. If legacy code calls HttpSession.setAttribute directly in many places, audit write sites and consolidate them onto a shared path. A helper used by only a few controllers will not enforce an application-wide quota.

## 6. Designing compact session data

The most effective measure is usually reducing what needs to be stored in the session. Sessions fit short-lived, small state needed across requests, such as:

- User ID or business object ID.
- Language code, timezone, or UI preferences.
- A few status flags and timestamps.
- In-progress workflow ID or a reference ID to a draft stored elsewhere.

Avoid storing entire JPA entities, large search result lists, file contents, images, request/response objects, objects with circular references, or large copies of user profiles. Such objects bloat sessions, carry stale data, and tie compatibility to class versions when deploying new application releases.

For large shopping carts, multi-field drafts, or long-running workflows, store the primary state in a database or suitable store and keep only a reference ID in the session. When a request needs the data, the application loads state by ID and checks access rights. This keeps sessions small, lets business data be queried and updated independently, and avoids transferring large payloads through Redis or JDBC on every session save.

Store only objects serializable by the active serializer. If the serializer uses Java serialization, data types must satisfy its requirements. If using JSON, ensure data types, constructors, type metadata, and upgrade compatibility policies are in place.

## 7. Relationship between size, TTL, and multiple instances

TTL or maxInactiveInterval determines how long a session is retained while inactive. TTL does not limit the byte size of a session. A small session that lives a long time still contributes to total storage; a large session with a short TTL can still cause memory or traffic spikes during its lifetime.

You can roughly estimate a storage budget using:

\[
M \approx C \times \overline{S} \times F
\]

Where \(C\) is the number of concurrent sessions, \(\overline{S}\) is the average size per session, and \(F\) is a headroom factor for metadata, storage structures, replicas, and operational overhead. This is a budgeting estimate; confirm with Redis or database metrics.

With Spring Session using a shared repository, any instance can access the same session. An instance must not assume data currently in local memory is the authoritative source for quota checks. When deploying multiple instances:

- Use the same limit policy and serializer format across all instances.
- Ensure the new application version can read data written by the old version during rolling deployments.
- Check for serialization and deserialization errors after every class or serializer change.
- Test concurrent requests, overwriting updates, and session deletion.

When a user logs out, the application should invalidate the session via HttpSession.invalidate or the corresponding logout mechanism. Spring Session emits lifecycle events such as SessionDeletedEvent and SessionExpiredEvent; with Redis, receiving expiration events depends on keyspace notifications configuration and the repository. Events can be used to update metrics or clean up auxiliary data, but do not depend on asynchronous events to block an over-quota write.

Physical data removal may follow the repository's expiration or cleanup schedule. Thus, TTL and invalidate define the logical lifecycle of the session, while when physical resources are reclaimed depends on the backing store and operational configuration.

## 8. Testing limits and operational scenarios

Unit tests for the budget manager should cover boundary cases:

| Scenario | Expected result |
|---|---|
| Write attribute at exact size limit | Accepted |
| Write attribute one byte over limit | Rejected before writing |
| Add attribute when count is at maximum | Rejected |
| Replace existing attribute | Count does not increase; total size recalculated |
| Remove attribute | Count and total size decrease |
| Unicode or emoji data | Measured in encoded bytes, not character count |
| Non-serializable value | Clear error raised; no partial state written |
| Two requests updating the same session concurrently | Verify contention behavior and quota protection |

Beyond unit tests, write integration tests with the actual repository type deployed:

1. Start a test Redis or database with the production schema.
2. Write values near thresholds, read them back from the repository, and verify data integrity.
3. Start two application instances sharing that repository; create a session on the first instance and read/update it on the second.
4. Send concurrent requests to test race conditions when two requests add attributes simultaneously.
5. Test timeout, logout, session deletion, and lifecycle events if the application uses them.
6. Test rolling deployment when the serializer or attribute-holding classes change.

In production, monitor attribute counts per session, payload size distributions, rejections due to limit violations, serializer errors, read/write latency, and active session counts. With Redis, monitor memory usage, evictions, write errors, and command latency. With JDBC, monitor attribute table size, LOB storage, rows per session, transaction duration, and schema or packet limit errors.

Never log attribute values, tokens, credentials, or full session IDs just to measure size. Log only aggregated metrics, error categories, and safely handled identifiers when genuinely needed for investigation.

## 9. Common errors and how to handle them

| Symptom | Possible cause | Remediation |
|---|---|---|
| Session write fails when adding a large value | Payload exceeds application limit, LOB limit, or store limit | Measure payload with the actual serializer; shrink data or store large content elsewhere |
| Redis memory grows rapidly | Many concurrent sessions, oversized sessions, long TTLs, or unbudgeted overhead and replicas | Measure size distribution, enforce quotas, review TTL and memory budget |
| JDBC creates many rows per session | Too many small attributes | Reduce attribute count; group related state into a small versioned structure |
| One instance reads sessions while another fails deserialization | Incompatible serializer or classes across instances | Synchronize configuration and roll out planned data migrations |
| Cookie or request rejected due to oversized headers | Session ID cookie or extra cookies exceed client/proxy/server limits | Shrink cookies; do not place server-side session data in cookies |
| Total size occasionally exceeds threshold despite checks | Multiple requests check and write to one session concurrently | Serialize updates or enforce atomic quotas at the repository |

When rejecting a write, leave the application in a consistent state. Do not catch the error and continue as if the data had been saved. Depending on business rules, prompt the user to reload state, save large data to a dedicated store, or start a new session. Session persistence failures should be treated as real operational errors because subsequent requests may read stale state.

## 10. Pre-production checklist

- [ ] Limits on attribute count, individual attribute size, and total session size are clearly defined.
- [ ] The sizer uses the exact serializer or converter of the repository.
- [ ] All attribute write paths enforce the same policy.
- [ ] Replacement, removal, Unicode, and exact boundary cases are tested.
- [ ] Concurrent requests on the same session ID are evaluated.
- [ ] JDBC schema or Redis configuration accommodates expected sizes with headroom.
- [ ] TTL matches concurrent session volume and storage budget.
- [ ] Instances remain serializer-compatible during deployment rollouts.
- [ ] Metrics exist for session size, write errors, serializer errors, and store capacity.
- [ ] Logs do not expose sensitive data stored inside sessions.

Session size limits are an application policy implemented around the characteristics of the backing repository. By measuring with the actual serializer, bounding attribute count, individual attribute size, and total payload together, and testing concurrent requests across multiple instances, a Spring Session application keeps storage costs under control and reduces failures under load.
