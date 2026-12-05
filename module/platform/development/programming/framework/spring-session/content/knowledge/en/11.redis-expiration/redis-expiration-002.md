# Session Data, Expiration Tracking Data, and Auxiliary Keys

Spring Session can store sessions in Redis so multiple application instances can read and update them together. A session is not just a single key holding attributes. Specifically with RedisIndexedSessionRepository, Spring Session also maintains auxiliary keys to track expiration times, publish lifecycle events, and look up sessions by principal.

Understanding this data structure helps distinguish when a session expires logically from when Redis deletes the physical key. It also helps diagnose cases where a session has expired yet its hash still exists, an index has not been cleaned up, or an expiration event is not emitted as expected.

This lesson focuses on three groups of data: the hash storing session contents, expiration tracking keys, and auxiliary structures such as the principal index. The illustrative key names are based on Spring Session's common default namespace; actual names and internal details can vary by repository, version, and configuration. Applications should operate through the Spring Session API rather than depending directly on internal key structures.

## 1. One Session Can Correspond to Multiple Redis Keys

At the application level, developers work with HttpSession: creating a session, reading attributes, updating data, or invalidating the session. At the Redis layer, the repository translates that state into appropriate keys and data structures.

With RedisIndexedSessionRepository, a session may involve:

| Data group | Illustrative key | Role |
|---|---|---|
| Session hash | spring:session:sessions:<session-id> | Stores creation time, last access time, timeout, and session attributes |
| Expiration marker key | spring:session:sessions:expires:<session-id> | Has a TTL matching the logical expiration time, used to trigger expiration processing |
| Expiration minute bucket set | spring:session:expirations:<minute-bucket> | Groups expiration keys by time interval so background tasks can touch them and help emit notifications |
| Principal index | spring:session:index:... | Maps a principal name or other indexed value to session IDs |
| Event channel | spring:session:channel:... | Delivers lifecycle notifications across listening instances |

The exact key names and internal contents are implementation details of the repository. For example, an index key name may include the index name and the principal value; the channel structure depends on the emitted event. Do not build application logic based on parsing key strings.

The key point is that the session hash and the expiration tracking key have different lifecycles. A session may already be logically expired while its hash remains for an extra period so Spring Session can finish event processing and clean up auxiliary structures.

## 2. What Data Does the Session Hash Store?

The hash is where session state is stored. With the default namespace, the key typically has the form:

~~~text
spring:session:sessions:<session-id>
~~~

Internal fields typically include:

| Field | Meaning |
|---|---|
| creationTime | Time when the session was created |
| lastAccessedTime | Time when the session was last accessed |
| maxInactiveInterval | Maximum inactive interval |
| sessionAttr:<name> | Value of each session attribute |

For example, a session might contain:

~~~text
creationTime = 2026-11-26T08:00:00Z
lastAccessedTime = 2026-11-26T08:12:00Z
maxInactiveInterval = 1800 seconds
sessionAttr:SPRING_SECURITY_CONTEXT = ...
sessionAttr:app.activeCartId = ...
~~~

This is a conceptual representation; actual values are serialized according to the repository configuration. Some attributes may be byte arrays rather than human-readable strings. Do not assume you can visually read the entire hash or edit a field directly using redis-cli.

The hash can contain SecurityContext, user data, and application state. Therefore, never print HGETALL output or session attribute contents into public logs. When inspecting production, prioritize observing metadata, TTL, and key counts; only read detailed values in controlled test environments.

## 3. How Is the Logical Expiration Time Calculated?

Spring Session uses a maximum inactivity duration, commonly called maxInactiveInterval. Conceptually, the expiration time is determined by adding the maximum inactive interval to the last accessed time:

~~~text
expirationTime = lastAccessedTime + maxInactiveInterval
~~~

For example:

| Value | Timestamp / Duration |
|---|---|
| lastAccessedTime | 10:00:00 |
| maxInactiveInterval | 30 minutes |
| expirationTime | 10:30:00 |

If the user sends another valid session request at 10:20, the access time is updated and expirationTime is recalculated. The session can then remain valid until 10:50.

This is an idle timeout, not an absolute lifetime. If business requirements dictate that a session must expire after a fixed period since login even while the user remains active, the application must implement a separate absolute timeout policy. Setting maxInactiveInterval alone does not enforce an absolute session age limit.

### When Is TTL Refreshed?

In a Servlet application, the Spring Session filter loads the session and updates the access time during the request lifecycle. When session changes are saved to the repository, the repository updates the data and corresponding key expirations. Exact write timing is also influenced by FlushMode and SaveMode.

With ON_SAVE mode, changes are usually written when the session is saved at the end of the request. With IMMEDIATE, the repository writes changes earlier. Regardless of mode, applications should not assume every HTTP request refreshes every session: a request may not carry a session ID, may not access the session, or may not be processed by the filter as a session-using request.

If a session no longer exists or has expired, resending the old cookie does not restore the session. The application must handle the request as having no valid session and apply the appropriate authentication flow.

## 4. Why Is a Separate Expiration Marker Key Needed?

Redis supports TTL on keys, but the time a key expires and the time Redis actually deletes the key do not necessarily match.

Redis uses both mechanisms:

- **Passive expiration:** when a client accesses an expired key, Redis detects it and removes the key.
- **Active expiration:** Redis runs background cycles to sample a subset of keys with TTL and remove expired keys.

As a result, a key whose TTL has elapsed can still physically exist for a while before Redis detects and removes it. If Spring Session relied solely on the session hash disappearing at an exact moment, publishing expiration events and cleaning up indexes would be difficult to control.

RedisIndexedSessionRepository uses a separate expiration key per session. The key typically takes the form:

~~~text
spring:session:sessions:expires:<session-id>
~~~

This key is given a TTL matching the session's logical expiration time. When the expiration key expires, Redis can emit a keyspace notification so Spring Session processes the expiration event.

Meanwhile, the main session hash can be kept longer than the logical expiration time, commonly by an extra 5 minutes in the indexed Redis mechanism. This extra retention window gives listeners an opportunity to load the required session information when handling the expiration event and cleaning up indexes. Therefore:

- The hash still existing does not prove the session is still valid.
- The hash's TTL can be longer than the session's logical TTL.
- The repository API is what the application must use to determine whether a session is still valid.

The extra retention period is an implementation detail, not a guarantee for the application to store more data or keep allowing users to use the session.

## 5. Minute Sets Support Expiration Tracking

Redis may delay emitting an expiration notification until a key is accessed or processed by an active expiration cycle. To help detect expirations more reliably, RedisIndexedSessionRepository also uses sets that group expiration keys by time interval.

An illustrative set key looks like:

~~~text
spring:session:expirations:<minute-bucket>
~~~

The set holds references to expiration keys expected to expire within that minute bucket. A periodic background task can read the set for the target time window and access those expiration keys. If a key has passed its deadline but has not yet been actively removed by Redis, touching it prompts Redis to recognize the expiration and emit a notification.

Conceptual flow:

~~~mermaid
flowchart TD
    A[Session is saved] --> B[Write session hash]
    B --> C[Create expiration key with TTL]
    C --> D[Add expiration key to minute set]
    D --> E[Cleanup window arrives]
    E --> F[Background task touches expiration keys]
    F --> G{Key expired?}
    G -->|Yes| H[Redis emits expiration notification]
    G -->|No| I[Continue tracking]
    H --> J[Spring Session handles expiration]
    J --> K[Clean up indexes and publish appropriate event]
~~~

The minute set is an auxiliary tracking structure. It is not a list of active sessions, nor does it replace the expiration key's TTL. Do not use this set to display a list of currently logged-in users.

Background tasks and notifications may run later than the expected expiration time. Therefore, the application must verify session validity through the repository on every request; do not rely on event timing to grant access.

## 6. Related Indexes and Event Channels

In addition to expiration data, RedisIndexedSessionRepository can maintain a principal index. For example, one principal having multiple sessions:

~~~text
principal: linh.nguyen
  -> session-A
  -> session-B
  -> session-C
~~~

The index enables calling findByPrincipalName to find a user's sessions. When a session is deleted or expires, the repository needs to update the index so stale associations are not kept forever.

Redis Pub/Sub channels help deliver lifecycle events across instances. Applications can listen to SessionCreatedEvent, SessionDeletedEvent, or SessionExpiredEvent to perform side tasks such as updating metrics or cleaning up session-bound resources.

Distinguish clearly:

- The session hash stores the session's data.
- The expiration key and minute set help detect expiration timing.
- The principal index supports lookups by identity.
- Pub/Sub channels deliver lifecycle notifications.

Not every Redis repository includes full indexing and events. The simpler RedisSessionRepository focuses on storing and finding sessions by ID; RedisIndexedSessionRepository provides principal indexing and related event mechanisms. Verify which implementation is in use before relying on these auxiliary keys.

## 7. Configuring Redis Keyspace Notifications

For Spring Session to receive expiration events from Redis, Redis needs appropriate keyspace notifications enabled. A common configuration for RedisIndexedSessionRepository is:

~~~text
CONFIG SET notify-keyspace-events Egx
~~~

In this configuration string:

- E enables keyevent notifications.
- g enables required generic events.
- x enables expired events.

If Redis is managed or the application lacks permission to run CONFIG, an administrator can configure notifications on the Redis side. When the application is not permitted to auto-configure Redis, ConfigureRedisAction.NO_OP can be declared per Spring Session guidance to skip running CONFIG at startup. NO_OP does not enable notifications; Redis must still be configured properly by an administrator.

Do not change notify-keyspace-events on production Redis without checking the impact on other applications. This is a Redis server-level setting that can affect other subscribers. Verify actual configuration and related ACL permissions before deploying.

### Events Are Not a Durable Queue

Redis keyspace notifications and Pub/Sub can drop notifications when a listener disconnects or the application is stopped. Never use SessionExpiredEvent as the sole proof to execute critical business transactions, mandatory audit logging, or permission revocation on another system.

Listeners should be short, idempotent, and safe to retry. If business logic requires guaranteed processing, record events in a separate durable mechanism such as a transactional outbox or a persistent queue.

## 8. Sequence of Saving, Accessing, and Expiring a Session

A session's lifecycle in indexed Redis can be described in these steps:

1. The initial request asks to create a session.
2. Spring Session creates the session object and the repository saves the session hash.
3. The repository creates an expiration key with a TTL based on maxInactiveInterval.
4. The repository adds the expiration key to the corresponding minute bucket set.
5. If the session has a principal, the repository maintains the principal index.
6. A subsequent request loads the session, updates lastAccessedTime, and recalculates the expiration time.
7. When saving the session, the repository updates the hash, TTL, and expiration tracking data.
8. When the session expires, the expiration key can emit a notification.
9. The listener handles the expiration, publishes the appropriate event, and cleans up index links.
10. The main session hash is cleaned up by Redis after the extra retention period.

This is a conceptual model. Exact Redis command ordering, transactions/pipelines, and save timing depend on the repository version. Applications should not rely on internal operation ordering to build business logic.

## 9. Inspecting TTL and Keys in Redis

You can use redis-cli to inspect metadata in a test environment or during controlled operations.

List keys by namespace using SCAN:

~~~bash
redis-cli --scan --pattern 'spring:session:sessions:*'
~~~

Find expiration keys:

~~~bash
redis-cli --scan --pattern 'spring:session:sessions:expires:*'
~~~

Check the TTL of a known key:

~~~bash
redis-cli PTTL 'spring:session:sessions:expires:<session-id>'
~~~

PTTL returns remaining time in milliseconds. Common special return values:

| Result | Meaning |
|---|---|
| Positive number | Milliseconds remaining before the key expires |
| -1 | The key exists but has no expiration |
| -2 | The key does not exist |

Do not compare the session hash TTL against the expiration key TTL and conclude the repository is broken. The hash may be kept longer to support expiration handling; the marker reflects the nearest logical expiration time in the indexed mechanism.

Avoid running KEYS on a large production keyspace. KEYS can block Redis while scanning. SCAN is more appropriate for partial inspection, though you still need to rate-limit it and handle cursors properly.

Do not use HGETALL to print entire production session hashes. Hashes may contain SecurityContext or personal information. If inspection is necessary, use a test environment with synthetic data or only check TYPE, TTL, and key counts.

## 10. Diagnosing Expiration Scenarios

| Symptom | Possible cause | What to check |
|---|---|---|
| Session can no longer be used but hash still exists | Hash is retained past logical expiration time | Check the expiration key and call findById through the repository |
| Session expired but event did not arrive | Keyspace notifications not enabled, listener disconnected, or event missed | Check notify-keyspace-events, subscriptions, and listener logs |
| Principal index still holds old IDs | Cleanup has not completed or notification was lost | Verify sessions via the repository; check notification and index configuration |
| Session expires prematurely | TTL refreshed improperly, request not routed through same repository, or Redis eviction | Compare lastAccessedTime, maxInactiveInterval, and eviction metrics |
| One instance sees the session, another does not | Different namespace, Redis endpoint, or serializer | Compare runtime configuration across nodes |
| Auxiliary keys grow abnormally | Cleanup not running, too many sessions created, or TTL not applied | Track key counts by prefix and inspect background tasks |
| Events arrive late | Redis expiration does not guarantee millisecond-exact timing | Check TTL, notifications, and cleanup schedule; do not rely on events for access control |

When investigating, determine whether the repository actually returns a valid session. If findById returns null, the request must be treated as having no valid session, even if the physical hash still exists in Redis. If Redis times out or fails to connect, that is an infrastructure failure rather than session expiration.

## 11. Testing Session Data and Expiration Keys

An integration test suite should verify both session logic and expiration structures.

| Test case | How to run | Expected result |
|---|---|---|
| Session creation | Save a session through the repository | Session hash is created |
| Short timeout | Configure a short maxInactiveInterval in test | Repository treats session as expired after the inactivity period |
| Session refresh | Access session before expiration | lastAccessedTime and expiration time are updated |
| Inactivity | Send no requests past timeout | findById does not return a valid session |
| Check expiration key | Inspect the marker in test Redis | Marker has a TTL matching logical expiration |
| Check retained hash | Compare hash TTL with marker | Hash may persist longer than logical expiration |
| Principal index | Create session with a principal | findByPrincipalName returns the right session |
| Explicit deletion | Call deleteById | Session is deleted and index is updated |
| Expiration event | Enable keyspace notifications and listen for events | Listener receives expiration event per repository mechanism |
| Redis disconnection | Disconnect in integration test | Infrastructure failure is identified separately |

Repository API test example:

~~~java
Session session = repository.createSession();
session.setMaxInactiveInterval(Duration.ofSeconds(2));
repository.save(session);

String id = session.getId();

assertThat(repository.findById(id)).isNotNull();

// Wait for expiration with bounded polling in an integration test.
await().atMost(Duration.ofSeconds(5))
       .untilAsserted(() ->
           assertThat(repository.findById(id)).isNull()
       );
~~~

This example requires a configured repository and Redis test environment. Do not use long fixed sleeps in unit tests; bounded polling makes tests more reliable. Depending on the API and version, the Session generic type may differ, but the principle is to check validity through the repository rather than merely checking whether a key still exists in Redis.

To test events, register a test listener for SessionExpiredEvent, enable notifications in the Redis test container, and wait for the event with a finite timeout. Do not use a mocked event listener as proof that production Redis has notifications properly enabled.

## 12. What Not to Do with Internal Keys

Session and expiration keys are structures managed by the repository. Avoid:

- Manually creating keys prefixed with spring:session and expecting Spring Session to treat them as valid sessions.
- Deleting the expiration key or minute set to force an event to fire.
- Editing the TTL directly on the session hash without updating the related marker and index.
- Removing principal index entries directly with SREM or DEL without understanding the full lifecycle.
- Using KEYS * to scan production.
- Using FLUSHDB or FLUSHALL to clean up one application's sessions.
- Relying on Pub/Sub events to guarantee a business action executes exactly once.
- Relying on a surviving hash to allow requests to keep using a session.

If you need to revoke a session, use SessionRepository.deleteById or the appropriate logout mechanism. If you need to revoke by principal, use FindByIndexNameSessionRepository when supported by the repository. The API ensures the repository updates related keys and indexes according to internal logic.

## 13. Expiration Operations Checklist

Before deploying Spring Session Redis to production, confirm:

- The namespace is isolated per application and environment; all instances of the same application share one namespace.
- maxInactiveInterval aligns with the login policy.
- Cookie timeout and server-side timeout are designed separately yet consistently.
- You understand that the session hash and expiration key have different lifecycles.
- Redis keyspace notifications are enabled if the indexed repository requires expiration events.
- Background tasks and listeners can connect to Redis, and error logs are monitored.
- ACLs permit required key patterns, commands, and Pub/Sub channels.
- Durable business transactions do not depend on expiration events.
- Metrics exist for session counts, lookup misses, auxiliary keys, TTL, Redis memory, and listener errors.
- Integration tests confirm logical session expiration, index cleanup, and working events on a production-like topology.

When inspecting Redis data, keep the three layers in mind: the session hash holds state, the expiration marker and minute buckets track expiration timing, and indexes and channels support lookups and lifecycle notifications. Redis may retain some physical keys after a session logically expires; that is part of expiration processing. Applications should rely on the repository to determine valid sessions while operating notifications and cleanup properly so auxiliary structures do not accumulate.

## References

- [Spring Session — Redis Configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [RedisIndexedSessionRepository Javadoc](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/data/redis/RedisIndexedSessionRepository.html)
- [Spring Session — Session Events](https://docs.spring.io/spring-session/reference/api.html)
- [Redis — EXPIRE command](https://redis.io/docs/latest/commands/expire/)
- [Redis — Keyspace notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/)
- [Redis — PTTL command](https://redis.io/docs/latest/commands/pttl/)
