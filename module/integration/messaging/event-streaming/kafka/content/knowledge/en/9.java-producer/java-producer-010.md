# Metadata Refresh and Reacting to Leader Changes

A Kafka producer does not send records to a single fixed broker address. Each partition has its own leader, and the producer must know which broker currently holds leadership to send Produce requests to the right target. When leadership changes, metadata cached by the producer can become stale. The Kafka client must detect this state, refresh metadata, and retry batches against the new leader within configured retry and timeout limits.

This lesson explains the Java producer's metadata cache, bootstrapping and refresh mechanics, common errors during leader handoffs, retrying while preserving ordering, and how to configure and inspect this behavior in Java/Spring Kafka.

## 1. Metadata determines where the producer sends records

Metadata describes the cluster and how partitions are distributed. For each topic, the producer needs to know:

- Which partitions exist for the topic.
- Which broker is currently the leader for each partition.
- Which brokers hold replicas and which replicas are in the ISR.
- Host/port addresses the client can use to connect to brokers.
- The current leader epoch to recognize leadership generations.

Example `orders` topic with three partitions:

| Partition | Current Leader | Replicas |
|---|---|---|
| orders-0 | Broker 1 | Broker 1, 2, 3 |
| orders-1 | Broker 2 | Broker 2, 3, 1 |
| orders-2 | Broker 3 | Broker 3, 1, 2 |

If the producer selects partition 1, it must send batches to Broker 2. If Broker 2 stops and Broker 3 is elected as the new leader, the producer needs updated metadata to send subsequent batches to Broker 3.

Metadata is not static configuration. Leaders, ISR membership, broker membership, and partition assignments can change throughout an application's runtime.

### 1.1. Distinguishing controller leader from partition leader

In Kafka, these two leader concepts have distinct responsibilities:

- **Controller leader:** coordinates cluster state and metadata. In KRaft, the controller leader belongs to the metadata quorum.
- **Partition leader:** the broker that handles Produce and Fetch requests for a specific partition.

A cluster has one controller leader but can have thousands of partition leaders spread across brokers. Producers route by partition leader; producers do not send records through the controller leader.

If the controller leader changes while the leader of a partition the producer writes to stays the same, the producer does not necessarily need to change its target broker for that partition. What the producer tracks is metadata for the partitions and brokers it interacts with.

## 2. How does a producer obtain metadata?

### 2.1. Bootstrap is only the starting point

`bootstrap.servers` is a seed list of brokers the producer uses for initial connection. After connecting to one broker, the client sends a Metadata request to discover the cluster, including all brokers and partition leaders.

Example:

~~~properties
bootstrap.servers=broker-1.example.com:9092,broker-2.example.com:9092,broker-3.example.com:9092
~~~

You do not need to list every broker in the cluster. Supply two to three seed addresses so the client can still bootstrap if one address is unreachable.

After bootstrapping, the producer manages connections to known brokers and caches metadata. It does not route all Produce requests through a bootstrap broker.

### 2.2. What does a Metadata response contain?

A Metadata response informs the client which topics/partitions exist in the cluster and which broker leads each one. For each partition, key fields include:

- Partition ID.
- Leader broker ID; unknown/absent if the partition currently has no leader.
- Latest known leader epoch.
- Replica list.
- ISR list.
- Broker endpoints.

The producer uses the broker ID to look up its endpoint and open the corresponding connection. When a leader changes, fresh metadata provides the new leader ID and endpoint so the producer updates its route.

### 2.3. Metadata cache

The Java producer keeps metadata in memory so it does not have to send a Metadata request before every record. When records flow continuously, this cache cuts administrative request overhead and latency.

Basic workflow:

1. Producer initializes and connects to a broker in `bootstrap.servers`.
2. Client fetches cluster and topic metadata for required topics.
3. Partitioner selects a partition for each record.
4. Producer looks up metadata to find the partition's leader.
5. Sender batches records and transmits them to the leader broker.
6. When metadata becomes stale or reaches refresh age, the client updates its cache.

The metadata cache is an internal detail of the Kafka client. Applications do not need to build their own partition-to-broker mapping table or manually track leaders.

## 3. When does the producer refresh metadata?

The Kafka producer refreshes metadata in several scenarios.

### 3.1. First time using a topic

When the producer has no metadata for a topic yet, it must fetch topic and partition information before resolving target brokers. If metadata is not ready, `send()` may block briefly.

The `partitionsFor(topic)` API can also block waiting for metadata if partition information is not yet cached.

### 3.2. Broker reports stale metadata

If the producer sends a request to a broker that is no longer the partition leader, the broker returns an appropriate error, commonly `NOT_LEADER_OR_FOLLOWER`. The client recognizes that its cached metadata is stale and triggers a refresh.

Related errors:

| Error | Meaning | What to Understand |
|---|---|---|
| `NotLeaderOrFollowerException` | Broker receiving the request is no longer the leader or valid replica for the partition | Refresh metadata and retry if retriable |
| `LeaderNotAvailableException` | Partition currently has no available leader, typically during an election or if all replicas are down | Wait for recovery, retry with backoff and timeout |
| `UnknownTopicOrPartitionException` | Topic or partition does not exist yet or is not yet recognized by the broker | Refresh metadata; also verify topic name and creation status |
| `NetworkException` / disconnect | Connection to broker dropped or broker unresponsive | Reconnect; if all known brokers are unreachable, rebootstrap may be needed |
| `NotEnoughReplicasException` | ISR is below `min.insync.replicas` | This is a replication/durability issue; metadata refresh alone cannot resolve it |

These errors do not share the same root cause. Metadata refresh helps when broker routing or partition leadership state is stale; it cannot fix ACLs, authentication, missing replicas, or a misspelled topic name.

### 3.3. Periodic refresh based on metadata age

Kafka 4.4 includes the setting:

~~~properties
metadata.max.age.ms=300000
~~~

The default is 300,000 ms (5 minutes). After this interval, the producer proactively refreshes metadata even without encountering leadership errors, enabling discovery of new brokers or partitions.

This value is a proactive refresh interval, not how long the producer waits to notice a leader change. Errors indicating stale metadata cause the client to refresh sooner.

Lowering `metadata.max.age.ms` increases Metadata request frequency. Do not slash it drastically just to handle leader failovers; let error-driven refresh handle failovers and adjust the periodic interval only with clear measured justification.

### 3.4. Metadata for idle topics

`metadata.max.idle.ms` defaults to 300,000 ms. It controls how long the producer retains metadata for a topic with no produce activity. When a topic sits idle too long, its metadata can be evicted from cache; the next send triggers a fresh metadata fetch.

This is neither a periodic refresh interval nor a timeout for detecting leader changes.

### 3.5. Rebootstrap when no known brokers remain reachable

Kafka 4.4 includes metadata recovery settings:

~~~properties
metadata.recovery.strategy=rebootstrap
metadata.recovery.rebootstrap.trigger.ms=300000
~~~

By default, `metadata.recovery.strategy` is `rebootstrap`. When all brokers in the latest metadata appear unreachable, the client can fall back to `bootstrap.servers` to rediscover the cluster. `metadata.recovery.rebootstrap.trigger.ms` defaults to 5 minutes and helps govern when to re-attempt bootstrapping when known brokers are unreachable.

This mechanism addresses situations where the entire known broker set is no longer usable—such as cluster broker replacements or prolonged client disconnects. It does not replace normal metadata refresh when a single partition changes leader.

## 4. What happens when a partition switches leader?

Suppose the producer holds stale metadata:

- Topic `orders`, partition 0.
- Metadata cache says leader is Broker 1.
- Broker 1 stops or loses leadership.
- Controller elects Broker 2 as the new leader.

Flow:

~~~mermaid
sequenceDiagram
    participant P as Java Producer
    participant B1 as Broker 1 (old leader)
    participant B2 as Broker 2 (new leader)
    P->>B1: Produce batch using stale metadata
    B1-->>P: NOT_LEADER_OR_FOLLOWER
    P->>P: Mark metadata stale / needing refresh
    P->>B2: Metadata request via reachable broker
    B2-->>P: Partition 0 leader is Broker 2
    P->>B2: Retry Produce batch
    B2-->>P: Produce response / ACK
    P->>P: Complete Future on success
~~~

Step by step:

1. Producer picks partition 0 and sends the batch to Broker 1 per cached metadata.
2. Broker 1 returns `NOT_LEADER_OR_FOLLOWER` because it is no longer the leader.
3. The Kafka client detects the metadata-related error and requests updated partition metadata.
4. Client fetches fresh metadata from an accessible broker.
5. Fresh metadata identifies Broker 2 as leader for partition 0.
6. Sender retries the batch against Broker 2 if the error is retriable and delivery timeout has not expired.
7. Upon receiving a successful ACK, the producer completes the record's callback or Future.

An election may create a brief window where the partition has no leader. During that window, the producer may receive `LeaderNotAvailableException` or other transient errors. The client waits according to retry backoff and proceeds within timeout limits.

### 4.1. Leader epoch identifies leadership generations

A leader epoch is a generation number incremented whenever a partition changes leader. Fresh metadata carries the new leader epoch so brokers and clients recognize leadership transitions.

Modern Kafka protocols can return current leader and leader epoch information directly inside Produce error responses for leadership errors. The client combines this information with metadata refresh to update its send route.

Applications never increment leader epochs, override leaders in metadata, or call special APIs to announce new leaders. Brokers/controllers and the Kafka client coordinate this automatically.

### 4.2. Request succeeded on broker, but ACK was lost

A tricky case occurs when a broker writes a record but the connection drops before the producer receives the ACK. The producer cannot tell from a disconnect alone whether the record was already written.

On retry, without idempotence enabled, the record can be written twice. Kafka producer idempotence uses a producer ID and sequence numbers so brokers recognize retries of the same batch within a producer session.

Consequently, idempotence is especially vital during leader changes, flaky networks, or lost ACKs.

## 5. Retries, timeouts, and ordering during leader changes

Metadata refresh and retries are closely linked, yet distinct:

- **Metadata refresh** updates leader and endpoint information.
- **Retry** re-sends requests or batches that failed transiently.
- **Timeout** bounds the total time the producer waits for an outcome.

### 5.1. Relevant configurations

The defaults below follow Kafka 4.4 producer documentation:

| Config | Default | Role |
|---|---:|---|
| `metadata.max.age.ms` | 300,000 ms | Periodic metadata refresh |
| `metadata.max.idle.ms` | 300,000 ms | Retention time for idle topic metadata in cache |
| `max.block.ms` | 60,000 ms | Wait limit for `send()` and `partitionsFor()` on metadata/buffer |
| `request.timeout.ms` | 30,000 ms | Wait time for a response to one request |
| `delivery.timeout.ms` | 120,000 ms | Maximum total time from `send()` returning until success or failure |
| `retry.backoff.ms` | 100 ms | Initial wait before retrying a request |
| `retry.backoff.max.ms` | 1,000 ms | Maximum backoff interval |
| `retries` | 2,147,483,647 | Max retry attempts; `delivery.timeout.ms` typically bounds first |
| `max.in.flight.requests.per.connection` | 5 | Max unacknowledged requests per connection |

Do not inflate `retries` needlessly or configure huge timeouts to work around leader changes. Let `delivery.timeout.ms` govern overall delivery time and rely on backoff to avoid hammering recovering brokers.

### 5.2. Distinguishing max.block.ms and delivery.timeout.ms

`max.block.ms` bounds how long a `send()` call blocks when waiting for metadata or buffer allocation. It also applies to `partitionsFor()` when metadata is missing.

After `send()` returns a Future, ACK waiting and record retries are governed primarily by `delivery.timeout.ms`, `request.timeout.ms`, and retry behavior.

`delivery.timeout.ms` should be greater than or equal to `request.timeout.ms + linger.ms`, giving the producer enough budget for a request plus configured batch linger delay.

For instance, if `send()` returns a Future quickly while a partition leader is changing, the Future stays pending while the producer refreshes metadata and retries. If the delivery budget expires, the Future fails with an error.

### 5.3. Idempotence helps preserve ordering within a partition

Recommended configuration for producers needing high reliability:

~~~properties
acks=all
enable.idempotence=true
max.in.flight.requests.per.connection=5
delivery.timeout.ms=120000
~~~

In Kafka 4.4, idempotence is enabled by default when no conflicting settings exist. When idempotence is enabled:

- `acks` must be `all`.
- `retries` must be greater than 0.
- `max.in.flight.requests.per.connection` must be less than or equal to 5.
- Kafka maintains producer sequences to detect batch retries and preserve ordering.

`acks=all` requires the leader to wait for current ISR replicas to acknowledge. `min.insync.replicas` sets the minimum ISR threshold for brokers to accept `acks=all` writes. If ISR drops below that threshold, the producer receives `NotEnoughReplicasException`; refreshing metadata does not increase synchronized replicas. Followers must recover or durability policy must be evaluated.

If idempotence is disabled while multiple in-flight requests are allowed, a later batch can be written before an earlier batch that failed and retried, reordering records within the same partition.

Ordering in Kafka is guaranteed by the append order within a partition. When business logic requires entity-level ordering, use a stable key so events for that entity land in the same partition.

### 5.4. Idempotence does not replace business-level idempotency

An idempotent producer protects retries at the Kafka producer layer within a producer session. It does not automatically deduplicate events caused by an application restarting and re-emitting the same business action, or multiple services emitting the same event.

For critical workflows, pair a stable `eventId` with consumer-side deduplication, or use a Transactional Outbox to keep database updates and emitted events consistent.

### 5.5. Leader change does not alter ordering

The new leader continues serving the same partition and extends the partition log under replication rules. Switching the broker leader does not change a record's partition ID.

However, if you increase a topic's partition count, a hash-based partitioner may map the same key to a different partition. Old and new events for the same key could then reside in two separate partitions, and Kafka provides no global ordering across partitions.

Do not confuse a leader change with changing partition counts or changing partitioners.

## 6. Java producer configuration

The example below configures a Java producer with three bootstrap brokers, idempotence, and explicit timeouts:

~~~java
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.serialization.StringSerializer;

import java.util.Properties;

public class OrderProducer {
    public static KafkaProducer<String, String> createProducer() {
        Properties props = new Properties();

        props.put(
            ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
            "broker-1:9092,broker-2:9092,broker-3:9092"
        );
        props.put(
            ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName()
        );
        props.put(
            ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName()
        );

        props.put(ProducerConfig.ACKS_CONFIG, "all");
        props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);
        props.put(
            ProducerConfig.MAX_IN_FLIGHT_REQUESTS_PER_CONNECTION,
            5
        );

        props.put(ProducerConfig.METADATA_MAX_AGE_CONFIG, 300_000);
        props.put(ProducerConfig.DELIVERY_TIMEOUT_MS_CONFIG, 120_000);

        return new KafkaProducer<>(props);
    }

    public static void sendOrder(
            KafkaProducer<String, String> producer,
            String orderId,
            String json
    ) {
        ProducerRecord<String, String> record =
                new ProducerRecord<>("orders", orderId, json);

        producer.send(record, (metadata, exception) -> {
            if (exception != null) {
                // Log eventId/orderId and classify the final failure.
                System.err.println(
                    "Send failed for " + orderId + ": "
                    + exception.getMessage()
                );
                return;
            }

            System.out.printf(
                "topic=%s partition=%d offset=%d%n",
                metadata.topic(),
                metadata.partition(),
                metadata.offset()
            );
        });
    }
}
~~~

The producer fetches and updates metadata automatically when needed. Applications do not need to catch `NotLeaderOrFollowerException` and manually resend records to another broker. Let the Kafka producer handle metadata refreshes and retries; the callback receives the final outcome after success or when a non-retriable error/delivery timeout occurs.

### 6.1. Inspecting partition metadata via API

For diagnostics, you can call `partitionsFor(topic)`:

~~~java
producer.partitionsFor("orders").forEach(partitionInfo -> {
    System.out.printf(
        "partition=%d leader=%s replicas=%s isr=%s%n",
        partitionInfo.partition(),
        partitionInfo.leader(),
        java.util.Arrays.toString(partitionInfo.replicas()),
        java.util.Arrays.toString(partitionInfo.inSyncReplicas())
    );
});
~~~

This API returns the metadata visible to the producer after fetching if necessary. Data can change right after it is read, so do not store the output as a static routing table inside the application.

## 7. Spring Kafka configuration

Spring Kafka uses the Kafka Java client underneath. `KafkaTemplate` sends records via `KafkaProducer`, so metadata refresh, leader discovery, retries, and idempotence remain managed by the Kafka client.

Example `application.yml`:

~~~yaml
spring:
  kafka:
    bootstrap-servers:
      - broker-1:9092
      - broker-2:9092
      - broker-3:9092
    producer:
      acks: all
      properties:
        "[enable.idempotence]": true
        "[max.in.flight.requests.per.connection]": 5
        "[metadata.max.age.ms]": 300000
        "[delivery.timeout.ms]": 120000
~~~

Sending an event with `KafkaTemplate`:

~~~java
@Service
public class OrderEventPublisher {

    private final KafkaTemplate<String, String> kafkaTemplate;

    public OrderEventPublisher(
            KafkaTemplate<String, String> kafkaTemplate
    ) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publish(String orderId, String payload) {
        kafkaTemplate.send("orders", orderId, payload)
            .whenComplete((result, exception) -> {
                if (exception != null) {
                    // Log with correlation ID for investigation.
                    log.error(
                        "Cannot publish order event: {}",
                        orderId,
                        exception
                    );
                    return;
                }

                var metadata = result.getRecordMetadata();
                log.info(
                    "Published orderId={} partition={} offset={}",
                    orderId,
                    metadata.partition(),
                    metadata.offset()
                );
            });
    }
}
~~~

There is no need to create a new `KafkaTemplate` or trigger manual metadata refreshes whenever a leader changes. Creating redundant producers wastes connections, buffers, and broker resources.

If a Future fails after retries exhaust the delivery timeout, the application must decide the business recovery action: persist to an outbox, retry at the application layer with a stable event ID, or route to error handling. Never loop retries infinitely inside callbacks, as doing so can amplify load during cluster incidents.

## 8. Inspecting metadata and monitoring the producer

### 8.1. Checking topic leaders

Use the command:

~~~bash
bin/kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --topic orders
~~~

Output shows each partition, leader, replicas, and ISR. Run it before and after a leader change to compare.

### 8.2. Metrics to monitor

Useful producer metrics:

| Metric | Diagnostic Meaning |
|---|---|
| `metadata-age` (if exposed by client) | Age of current cached metadata |
| `record-retry-rate` | Rate of records requiring retry |
| `record-error-rate` | Rate of failed record sends |
| `request-latency-avg` / `request-latency-max` | Broker request latency |
| `record-queue-time-avg` | Time records spend in producer buffers |
| `requests-in-flight` | Number of requests awaiting responses |
| `connection-count` | Current number of broker connections |
| `buffer-available-bytes` | Remaining free producer buffer capacity |

Exact metric names and availability depend on client version and metrics reporter setup. Inspect via JMX or your application's observability stack.

On brokers, also monitor:

- Offline partitions.
- Under-replicated partitions.
- ISR shrink/expand events.
- Leader election rate and election duration.
- Request handler queue, network processor, and produce request latency.

During a broker leader transition, a brief spike in retry rate and request latency can appear. If metrics do not return to normal, investigate the new leader broker, network, and ISR state.

### 8.3. Reading logs properly

Messages such as `NotLeaderOrFollower`, `LeaderNotAvailable`, `DisconnectException`, and `TimeoutException` can appear during failover.

Correlate logs using:

- `client.id`.
- Topic and partition.
- Broker ID/endpoint.
- Timestamp of the leader transition.
- Request latency and retry count.
- Final callback/Future error.

An isolated `NotLeaderOrFollower` during a leader switch usually indicates stale metadata. A sustained stream of timeouts can signal an incomplete leader election, wrong advertised endpoints, network issues, or an unhealthy new leader broker.

## 9. Common errors and troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Brief `NotLeaderOrFollowerException` during failover | Producer sent with stale metadata | Let client refresh and retry; inspect new leader if persistent |
| Repeated `LeaderNotAvailableException` | Election incomplete or no eligible replica to lead | Check brokers, ISR, controller, and partition state |
| Producer fetches metadata but cannot reach leader | `advertised.listeners` returns hostname/port unreachable from application | Check DNS, firewall, routing, and advertised listeners |
| `TimeoutException` after `delivery.timeout.ms` | Prolonged retries, missing broker ACKs, or slow network | Check request latency, ISR, broker logs, and timeouts |
| `UnknownTopicOrPartitionException` | Wrong topic name, topic not created, or metadata not yet updated | Verify topic name, topic existence, and permissions |
| `NotEnoughReplicasException` | ISR below `min.insync.replicas` | Restore replicas and inspect replication; metadata refresh cannot fix this |
| `TopicAuthorizationException` | Principal lacks write permission on topic | Check ACLs and application identity |
| `OutOfOrderSequenceException` | Producer sequence mismatch, possibly related to retry/session issues | Check idempotence, producer lifecycle, and broker logs |

### 9.1. Bootstrap succeeds, but leader broker is unreachable

This is a frequent configuration mistake. The producer connects to a seed broker and fetches metadata, but metadata returns internal leader endpoints unreachable from the application host.

For instance, the broker advertises `kafka-1.internal:9092`, while an external application cannot resolve that hostname.

Fix this by configuring `advertised.listeners`, DNS, and routing appropriately for the client network. Adding more `bootstrap.servers` will not fix invalid broker-advertised leader endpoints.

### 9.2. Confusing replication errors with metadata errors

If a partition has a leader while ISR is below `min.insync.replicas`, the producer can receive `NotEnoughReplicasException`. The producer already knows where the leader is; the problem is unmet durability requirements.

Do not lower `min.insync.replicas` or change `acks` simply to silence the error without evaluating data-loss risk.

## 10. Lab: observing a producer during a partition leader switch

Goal: continuously send events to a topic, change a partition's leader, and observe the producer automatically refreshing metadata.

### Step 1: Prepare the cluster

Use a test cluster with at least three brokers and a topic with replication factor 3:

~~~bash
bin/kafka-topics.sh --create \
  --bootstrap-server localhost:9092 \
  --topic orders \
  --partitions 3 \
  --replication-factor 3
~~~

Check leaders and ISR:

~~~bash
bin/kafka-topics.sh --describe \
  --bootstrap-server localhost:9092 \
  --topic orders
~~~

Note the current leader of partition 0.

### Step 2: Run the producer

Use the Java producer above to send multiple records with a stable key such as `order-1001`. Log topic, partition, and offset results.

Observe:

- Records with the same key go to the same partition while partition count stays unchanged.
- The producer caches metadata and sends to the corresponding leader.
- Callbacks report final errors only if the client fails to deliver within the timeout.

### Step 3: Trigger a leader change in the lab

In a test cluster, you can request a preferred leader election for partition 0:

~~~bash
bin/kafka-leader-election.sh \
  --bootstrap-server localhost:9092 \
  --election-type preferred \
  --topic orders \
  --partition 0
~~~

This command succeeds only if the preferred replica is eligible to become leader. If the preferred replica is unavailable or not in ISR as required, check replica status before proceeding.

Verify again:

~~~bash
bin/kafka-topics.sh --describe \
  --bootstrap-server localhost:9092 \
  --topic orders
~~~

### Step 4: Observe the producer

In producer logs, watch for `NotLeaderOrFollower` during the transition, metadata refresh, and retries. Record:

- Old leader and new leader.
- Duration from leader change until producer sends succeed again.
- Retry counts and request latency.
- Whether any records failed after `delivery.timeout.ms`.
- Ordering of records in the same partition.

### Step 5: Test additional failure modes

In an isolated lab environment, test:

- Stopping a broker holding leadership.
- Restarting the broker and observing replicas catching up.
- Interrupting network connectivity from producer to broker endpoints.
- Using an unresolvable `advertised.listeners` hostname in a test environment to observe routing errors.
- Sending to a nonexistent topic to see how errors differ from a leader switch.

Never run broker shutdown or listener-change experiments on a production cluster.

## 11. Common misconceptions

| Misconception | Correct Understanding |
|---|---|
| Producers send all records to bootstrap brokers | Bootstrap brokers only aid cluster discovery; Produce requests go to partition leaders |
| Producers must constantly poll metadata | Clients cache metadata and refresh on demand or periodically |
| `metadata.max.age.ms` is leader-failover detection time | Broker errors trigger refresh sooner than the periodic interval |
| `metadata.max.idle.ms` is the refresh interval | It controls how long idle topic metadata stays cached |
| The controller leader receives all Produce requests | Producers send to partition leaders |
| Applications must catch NotLeader errors and manually resend to another broker | The Kafka producer manages metadata refresh and retries |
| Increasing `retries` solves every error | Non-retriable errors, ACLs, bad endpoints, and delivery timeouts still fail sends |
| Idempotence prevents business-level duplicates | It protects producer-session retries; applications still need event IDs/deduplication |
| Changing partition leader changes record partitions | Leadership moves between brokers; partition IDs stay the same |
| Increasing partition count does not affect key ordering | Hash mapping can change, routing the same key to a different partition |

## 12. Producer deployment checklist

- [ ] `bootstrap.servers` lists multiple reachable seed brokers.
- [ ] `advertised.listeners` returns endpoints reachable from the application environment.
- [ ] Producer relies on its metadata cache instead of maintaining a custom leader table.
- [ ] Team understands the distinction between controller leader and partition leader.
- [ ] `metadata.max.age.ms` is set sensibly and not lowered arbitrarily.
- [ ] Team understands `metadata.max.idle.ms` and `metadata.recovery.strategy`.
- [ ] `max.block.ms`, `request.timeout.ms`, and `delivery.timeout.ms` are clearly distinguished.
- [ ] Producer enables idempotence and `acks=all` when high reliability is required.
- [ ] `max.in.flight.requests.per.connection` does not exceed 5 with idempotence enabled.
- [ ] Logs and metrics capture retries, error rate, request latency, and broker connections.
- [ ] Leader election has been tested in a lab environment.
- [ ] Tested advertised-endpoint errors, low ISR, and nonexistent topics.
- [ ] Application has a strategy for failed Futures and stable event IDs.

## 13. References

- [Apache Kafka 4.4 – Producer Configs](https://kafka.apache.org/44/configuration/producer-configs/)
- [Apache Kafka 4.4 – Protocol](https://kafka.apache.org/44/design/protocol/)
- [Apache Kafka 4.4 – Producer API](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/producer/KafkaProducer.html)
- [Apache Kafka 4.4 – NotLeaderOrFollowerException](https://kafka.apache.org/44/javadoc/org/apache/kafka/common/errors/NotLeaderOrFollowerException.html)
- [Spring for Apache Kafka – Sending Messages](https://docs.spring.io/spring-kafka/reference/kafka/sending-messages.html)

Metadata refresh enables producers to adapt to broker and leader changes without the application managing send routes manually. Combined with proper retries, timeouts, and idempotence, producers can continue delivering data across brief leadership transitions while maintaining partition ordering and reporting clear failures if the cluster does not recover within configured limits.
