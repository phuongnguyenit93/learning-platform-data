# Recovering from Listener Disconnections or Redis Node Changes

Spring Session can rely on Redis keyspace notifications to detect when a session is deleted or expires and publish lifecycle events such as SessionDeletedEvent or SessionExpiredEvent. These notifications are delivered over Redis Pub/Sub. If the listener disconnects, Redis changes its primary, or the application restarts while a notification is emitted, the listener can miss the event.

When designing recovery, keep in mind that keyspace notifications are not a durable queue. Redis does not store notifications to replay to a newly reconnected subscriber. Therefore, you must restore subscriptions, re-check session state in the repository, and reconcile auxiliary tasks that may have been missed. Session TTL itself is still enforced by Redis; losing an event does not make an expired session valid again.

## 1. Redis Keyspace Notifications and Limits When Listeners Disconnect

Redis can emit notifications when a key is deleted or expires. For key-event notifications, channels take the form:

~~~text
__keyevent@0__:expired
__keyevent@0__:del
~~~

Spring Session Redis can subscribe to the required notifications to publish application events. Redis configuration typically needs the corresponding event groups enabled, for example:

~~~text
notify-keyspace-events Egx
~~~

Here E enables key-event notifications, g includes generic commands such as DEL, and x includes key expiration events. Actual channel names and event sets depend on the database, repository, and library version.

Pub/Sub has important properties:

- Redis sends notifications to subscribers listening at emission time.
- Disconnected subscribers have no offset or position to request replay of older notifications.
- Notifications can be lost while a listener loses network connectivity, reconnects, or switches nodes.
- Redis expiration does not necessarily emit notifications the instant TTL reaches 0; expiration processing can be delayed.

Thus, a listener receiving one event is not proof that all events were received. Nor is the observed event count an authoritative source for counting active sessions.

## 2. Distinguishing Session State from Auxiliary Events

Sessions are stored in Redis with a TTL. When the key expires, Redis no longer retains that session data. When the next request carrying the old session ID reaches the application, the repository finds no valid session and the application must handle it as an expired session.

Events serve as signals for the application to perform auxiliary work, such as:

- Updating aggregate metrics for expired session counts.
- Cleaning up an auxiliary record tied to the session.
- Recording an audit event containing no raw session ID.
- Signaling another component that the user must re-authenticate on the next request.

If the listener disconnects, session TTL remains in force. What may be delayed or missed are the auxiliary actions triggered solely by events.

| Component | What happens when the listener disconnects |
| --- | --- |
| Session TTL in Redis | Still managed by Redis if Redis data and config remain intact |
| Request using expired session ID | Repository finds no valid session |
| SessionExpiredEvent | May not be published in the ApplicationContext if the notification was missed |
| Application auxiliary records | May persist until reconciled or cleaned up by other means |
| Event counter metrics | May undercount actual expired sessions |

Never use events as the sole mechanism for revoking critical access or executing financial transactions. Decisions to allow requests must rest on the session and current permissions verified on the backend.

## 3. What Happens When a Listener Disconnects?

Common causes include:

- Redis restart, failover, or primary promotion.
- Network interruption between the application and Redis.
- Pub/Sub connection closed by the server or a proxy.
- Redis ACL changes revoking the application account's subscribe permission.
- Managed Redis service changing endpoints or topology.
- Application restarting while keys expire.
- Listener callback running too slowly or failing repeatedly, causing the listener system to fall behind.

Conceptual failure flow:

~~~mermaid
flowchart TD
    A["Redis emits keyspace notification"] --> B{"Is listener subscribed?"}
    B -->|Yes| C["Spring Session receives notification"]
    C --> D["Publish SessionDeletedEvent / SessionExpiredEvent"]
    B -->|No| E["Notification is not stored for replay"]
    E --> F["Listener reconnects"]
    F --> G["Receives new notifications"]
    F --> H["Reconcile session state and auxiliary data"]
~~~

Once connected again, the listener can receive new notifications from the moment it resubscribes. It cannot automatically ask Redis to resend every event emitted during the interruption.

## 4. Restoring Subscriptions in Spring

Spring Data Redis provides RedisMessageListenerContainer to manage subscriptions, connections, and listener registrations. The container has recovery logic when a subscription connection fails. For application-managed listeners, you can configure the reconnection attempt interval and use a connection factory that supports the deployed topology.

Example of a custom application listener receiving expiration notifications:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.Message;
import org.springframework.data.redis.connection.MessageListener;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.listener.ChannelTopic;
import org.springframework.data.redis.listener.RedisMessageListenerContainer;
import java.nio.charset.StandardCharsets;

@Configuration
class AuxiliaryRedisListenerConfiguration {

    @Bean
    MessageListener expiryListener() {
        return (Message message, byte[] pattern) -> {
            String expiredKey =
                new String(message.getBody(), StandardCharsets.UTF_8);
            // Update auxiliary data only; do not log keys or session IDs.
            handleExpiredAuxiliaryRecord(expiredKey);
        };
    }

    private static void handleExpiredAuxiliaryRecord(String expiredKey) {
        // Locate and clean up auxiliary records idempotently.
    }

    @Bean
    RedisMessageListenerContainer auxiliaryListenerContainer(
            RedisConnectionFactory connectionFactory,
            MessageListener expiryListener) {

        RedisMessageListenerContainer container =
            new RedisMessageListenerContainer();
        container.setConnectionFactory(connectionFactory);
        container.setRecoveryInterval(5_000L);
        container.addMessageListener(
            expiryListener,
            new ChannelTopic("__keyevent@0__:expired")
        );
        return container;
    }
}
~~~

This example is for an application-registered auxiliary listener. Spring Session configures its own internal listener container to monitor session events; do not create an extra container just to replace that internal mechanism. If you need to customize Spring Session's configuration, use extension points supported by your dependency version.

setRecoveryInterval governs the wait between container recovery attempts. Choose an interval matching your load tolerance and target recovery time. Too short an interval can generate heavy reconnect churn when Redis is unhealthy; too long an interval lengthens the outage window.

A container reconnecting successfully is not enough to prove full functional recovery. Confirm the subscription is genuinely re-registered on the node receiving writes, the listener has no ACL errors, and a test session emits events to the handler.

## 5. Checking Redis Configuration and Subscribe Permissions

When a listener receives no events, check Redis before altering application code:

~~~bash
redis-cli CONFIG GET notify-keyspace-events
~~~

With Redis deployments permitting dynamic configuration and an account with sufficient privileges, you can inspect or enable configuration in a test environment:

~~~bash
redis-cli CONFIG SET notify-keyspace-events Egx
~~~

Not every managed Redis service allows CONFIG GET or CONFIG SET. Some providers manage parameters through a console or parameter group. In those cases, verify configuration status at the service tier and Pub/Sub permissions granted to the application user.

If Spring Session is configured not to modify Redis itself, ConfigureRedisAction.NO_OP can be used:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.ConfigureRedisAction;

@Configuration
class SessionRedisConfiguration {

    @Bean
    ConfigureRedisAction configureRedisAction() {
        return ConfigureRedisAction.NO_OP;
    }
}
~~~

NO_OP only prevents the application from running Redis configuration commands at startup. It does not enable keyspace notifications automatically. An administrator or service configuration must still enable the right event flags. At the same time, the Redis account needs permission to subscribe to the appropriate channels and read/write session keys per the repository.

## 6. When Redis Changes Primary or Topology Changes

In environments with replicas and failover, a node holding subscription connections can be replaced. Existing connections may close or remain pointed at a node that is no longer primary. The connection factory and Redis client must recognize the new topology and reconnect to the right endpoint.

Items to verify:

- The application connects through a stable Sentinel endpoint, cluster client, or managed service endpoint rather than hard-coding a replaceable node address.
- The Redis connection factory and client driver have failover detection or topology refresh enabled appropriately for the environment.
- The listener container can re-open subscriptions once the connection factory switches to the proper node.
- ACLs, TLS, username/password, and Pub/Sub permissions are identical across nodes or endpoints the application may reach.
- Redis keyspace notifications are enabled on nodes capable of emitting the relevant keyspace events.

With Redis Sentinel, clients typically use Sentinel configuration to discover the current primary. Upon failover, verify the connection factory detects the new primary and active connections are recreated. With Redis Cluster, keyspace notifications are tied to the node handling the key; subscription and notification distribution behavior depends on topology, client, and service provider. Never assume subscribing on one node automatically receives events for all shards.

Some managed Redis services expose dedicated proxy or cluster endpoints. Follow the provider's documentation to configure subscriptions and verify events on the proper nodes. A test against standalone single-node Redis does not prove listeners behave properly after failover or in a cluster.

## 7. Can Failover Cause Session Data Loss?

Listener disconnection and session data loss are two separate failures. When Redis fails over, data is recovered from a replica or HA mechanism. Ultimate consistency depends on replication, persistence, failover configuration, and the Redis service.

If a session write did not replicate before the primary failed, failover can lose some recent updates depending on topology and durability policy. If session keys survive, TTLs and the repository continue managing them. If session data is lost, requests carrying old IDs will not find the session and users may need to log in again.

Do not automatically create new sessions during listener recovery to replace lost ones. Session creation is the responsibility of the request flow and authentication policy. After a failover:

1. Confirm the primary or cluster has stabilized.
2. Verify read/write connectivity and TTL state.
3. Verify listeners have resubscribed.
4. Send a test request with a surviving session to confirm the repository can read it.
5. Send a request with an expired or deleted session ID to confirm proper handling.
6. Reconcile auxiliary data that may have missed events.

If session data was lost due to a Redis incident, follow business and security policy: require re-authentication when necessary, never blindly restore old sessions from stale backups.

## 8. Reconciling After Listeners Resume Operation

Because Redis Pub/Sub does not replay past events, reconnecting only restores receiving new events. To handle missed work, you need a reconciliation step independent of subscriptions.

You can design this along several lines:

### Check State on Request

For auxiliary data attached to a session, before using that data in a request, check through the repository or session service layer that the corresponding session still exists and is valid. If the session is gone, clean up the auxiliary data idempotently.

### Reconcile via Business Indexes

If the application maintains its own table or store for session-bound tasks, store a session reference, expected expiration time, and processing status. A periodic job can find overdue records, verify whether the session still exists via supported repository APIs, and clean up auxiliary records. Handle the case where the session is renewed or has its deadline updated while the job is running.

### Reconcile by User

With FindByIndexNameSessionRepository, the application can look up sessions by principal name. This suits reconciling a single user's session state or revoking sessions by user. This API does not provide a list of every session across the entire system; design a business index if broad aggregation is required.

Do not rely on internal Spring Session key names to write custom queries or delete data unless there is a supported contract for your running version. Never use KEYS on production Redis to scan all keys because it can block the server. If key scanning is required, design batched scans with rate limits and a thorough understanding of that version's key structure.

A reconciliation job should:

- Be repeatable without producing erroneous side effects.
- Process in small batches with rate limits and timeouts.
- Emit metrics for checked, cleaned, and failed records.
- Support multiple instances via a claim/lock mechanism or work partitioning if duplicate processing must be avoided.
- Be safe to rerun after failure without losing valid data.

## 9. Designing Idempotent Listener Tasks

During failover or reconnect, the same change can be observed via multiple processing paths or multiple instances. Handlers should be idempotent, meaning processing the same event multiple times causes no invalid state.

For example, an auxiliary record with state:

~~~text
ACTIVE -> CLEANED
~~~

The handler can perform a conditional update only while state is still ACTIVE. If the event arrives a second time, the record is already CLEANED, so the subsequent run produces no additional side effects.

Some principles:

- Use a business key or stable event identifier for deduplication when available.
- Use conditional updates or delete operations that succeed safely when the record is already gone.
- Never send emails, issue invoices, or execute irreversible transactions directly from a keyspace notification alone.
- For critical work, persist processing requests in a durable queue or outbox before executing.
- Configure retries with backoff and dead-lettering for failed tasks.

Spring application events do not provide exactly-once guarantees on their own. @Async does not make events durable either: if the process stops after receiving an event but before finishing work, the task can be lost.

## 10. Incident Recovery Runbook

An operational runbook can proceed in this order:

1. **Determine scope:** which listeners disconnected, which Redis nodes changed roles, and start/end times of the interruption.
2. **Stabilize Redis:** confirm primary/cluster health, replication, and endpoint stability.
3. **Verify configuration:** check keyspace notifications, Pub/Sub ACLs, TLS, and credentials.
4. **Restore subscriptions:** check listener container reconnection or restart listener components via supported mechanisms.
5. **Verify new events:** create a test session, delete or expire it in a test environment, and verify listeners receive the right event.
6. **Reconcile missed work:** run the reconciliation job to clean or update auxiliary data against actual session state.
7. **Assess session data:** verify valid sessions remain readable and lost/expired sessions are no longer accepted.
8. **Document root cause:** record interruption duration, estimated missed events, reconciliation results, and preventive measures.

Never flush or delete all sessions simply because a listener failed. Doing so logs out large numbers of users without fixing the subscription issue. Only revoke sessions per security policy or when evidence shows session data was compromised.

## 11. Testing Listener Disconnections and Redis Failover

Test in staging or an integration environment with Redis matching production. Useful scenarios:

| Scenario | How to induce | What to verify |
| --- | --- | --- |
| Listener disconnection | Pause the container or block subscription traffic | Container attempts reconnect; events during disconnect are not assumed to replay |
| Session expires while listener stopped | Create short-TTL session then stop listener | Session becomes invalid after TTL; auxiliary work is handled by reconciliation |
| Redis restart | Restart Redis in test environment | Client reconnects, repository works, and listener resubscribes |
| Sentinel failover | Controlled primary switchover | Connection factory detects new primary and listener resumes |
| Cluster topology change | Migrate slots or replace nodes per test procedure | Subscriptions on required nodes are restored |
| ACL change | Revoke Pub/Sub permission then re-grant | Errors are observed, alerted, and listener recovers once valid permissions return |
| Duplicate events | Re-invoke handler with same payload | Auxiliary work is not executed twice |
| Slow listener | Simulate slow callback processing | Backlog/error metrics appear; Redis notification thread is not stalled indefinitely |

For each test, record both session state in the repository and auxiliary task state. Checking listener logs alone is not enough: an unlogged event could stem from a missed notification, an unsubscribed listener, or a handler error after receipt.

## 12. Monitoring and Alerting

Monitor these signals:

- Redis connection status for the application and listener container.
- Reconnect counts and time elapsed from disconnection to resubscription.
- Authentication, ACL, TLS, and subscribe errors.
- Events received by type, handler errors, and processing latency.
- Expiration event processing latency; Redis may emit notifications later than TTL.
- Count of overdue auxiliary records found and cleaned by reconciliation.
- Count of requests failing to find a session in the repository.
- Session and index counts before/after failover when safe measurement exists.

Alert when a listener stays inactive beyond threshold, reconnect loops continuously, reconciliation backlog grows, or the rate of missing-session requests spikes unusually. Never log session IDs or cookies for investigation; use request IDs and non-sensitive correlation IDs.

## 13. Recovery Principles

- Treat Redis keyspace notifications as lossy Pub/Sub signals, not a durable event log.
- Separate session TTL enforcement in the repository from event-triggered auxiliary tasks.
- Use listener containers and connection factories that support reconnect and topology for your Redis deployment.
- After reconnect or failover, confirm subscriptions actually work by testing a fresh event.
- Reconcile potentially missed work via the repository or supported business indexes.
- Design idempotent listeners and reconciliation with retries and monitoring.
- Never bulk-delete sessions simply because a listener disconnected.
- For transactions requiring guaranteed processing, use a durable queue or outbox instead of relying solely on Pub/Sub.

When a listener disconnects or Redis changes nodes, Spring Session can continue relying on TTL and the repository to determine whether sessions are still valid, even though events emitted during the outage may not be redelivered. Complete recovery requires restoring subscriptions on the new topology, verifying receipt of fresh events, and reconciling auxiliary data against actual session state. This design keeps Spring instances behaving reliably even when Redis or network links experience interruptions.
