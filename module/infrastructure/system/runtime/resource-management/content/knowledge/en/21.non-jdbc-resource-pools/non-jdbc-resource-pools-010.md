# Managing Redis Clients, Message Broker Clients, and Sessions by API

Redis clients, message broker clients, and sessions can all retain sockets, buffers, threads, subscriptions, or protocol state for long periods. However, each library defines sharing and lifecycles differently. Some objects are designed thread-safe for application-wide sharing; some may be owned by only one thread; some must be borrowed from a pool and returned; some represent a stateful session that cannot be used concurrently.

Therefore, never apply a blanket rule such as "create one client per request" or "put every connection into a pool". Read the concurrency contract and lifecycle contract of the exact API: which objects are shared, which need dedicated owners, whether `close` frees physical resources or returns a lease, and whether connection failures invalidate existing objects.

## 1. Distinguishing client, connection, and session

Naming is inconsistent across libraries. An application may have several resource layers:

| Layer | Role | Example |
| --- | --- | --- |
| Client | Configuration, transport management, factory, and shared resources | `RedisClient`, `KafkaProducer`, RabbitMQ `ConnectionFactory` |
| Physical connection | Socket/TCP/TLS connection to server | Redis TCP connection, broker connection |
| Session/channel | Stateful communication context or unit of operation | JMS `Session`, RabbitMQ `Channel`, Redis connection with transaction state |
| Producer/consumer | Endpoint sending or receiving messages | `KafkaConsumer`, JMS `MessageConsumer` |
| Subscription | Registration to receive events/messages | Redis Pub/Sub subscription, broker consumer subscription |
| Lease/handle | Temporary usage right to a pooled resource | `Jedis` borrowed from `JedisPool`, channel lease from a custom pool |

Not every API exposes all of these layers. A Redis connection can directly serve as the communication session; a Kafka producer is not called a session; a RabbitMQ `Channel` is a logical communication unit running over a `Connection`. Use the exact terminology of the library in use.

### 1.1. Four questions before sharing an object

For each object, answer:

1. Does the API guarantee thread safety?
2. Can multiple callers perform operations concurrently on the same instance?
3. Does `close`/`shutdown` free physical resources, return an object to a pool, or merely end a subscription?
4. After a timeout, network failure, or protocol error, does the object remain usable?

When uncertain, default to not sharing mutable objects across threads until checking documentation and running concurrency tests. An object having thread-safe methods does not mean all operations on that object can run in parallel without affecting semantics.

## 2. Classifying ownership and lifecycle

An operationally clean design assigns a single owner to each layer:

| Resource | Typical owner | Lifecycle |
| --- | --- | --- |
| Redis client | Application/service | Created at startup, closed when application stops |
| Thread-safe Redis connection | Component or client lifecycle | Reused per contract; closed when owner exits |
| `Jedis` instance borrowed from pool | Caller holding the lease | Borrowed in short scope, closed to return to pool |
| `KafkaProducer` | Application/service | Shared, flushed/drained then closed on shutdown |
| `KafkaConsumer` | Single consumer loop/thread | Created and used in owner thread, stopped then closed |
| RabbitMQ `Connection` | Application/service | Shared and long-lived |
| RabbitMQ `Channel` | Worker/consumer or lease | Never shared concurrently arbitrarily; closed when owner exits |
| JMS `Connection` | Application/container | Long-lived, closed with lifecycle |
| JMS `Session` | Single sequential processing flow | Never shared concurrently; closed after work finishes |
| Subscription | Registering component | Cancelled when component stops or no longer needs events |

Pool ownership differs from lease ownership. A component receiving an injected pool or client usually only borrows it; that component must not shut down shared resources on its own. Conversely, a component borrowing a session/channel must return or close it strictly per the API contract.

## 3. Redis clients: share clients, pick connections by semantics

Java has multiple Redis client libraries, each with its own contract. Two common choices are Lettuce and Jedis. You cannot apply the same connection-sharing rule to both.

### 3.1. Lettuce: shared client, connections can be thread-safe

Lettuce `RedisClient`/`RedisClusterClient` is designed to be long-lived and shared. `StatefulRedisConnection` in Lettuce also supports multi-threaded usage per the library's contract; many commands can be pipelined/sent asynchronously over the same connection.

Common lifecycle pattern:

~~~java
RedisClient client = RedisClient.create(redisUri);

try {
    StatefulRedisConnection<String, String> connection =
            client.connect();

    try {
        RedisCommands<String, String> commands = connection.sync();
        commands.set("status", "ready");
        String value = commands.get("status");
        use(value);
    } finally {
        connection.close();
    }
} finally {
    client.shutdown();
}
~~~

This snippet shows the owner creating the client and connection and closing them in reverse order. In a long-running service, the client is usually created once at application scope; connections can be retained or created by workload role. Never create a new `RedisClient` for every command.

### 3.2. One connection does not fit every Redis operation

Even though a Lettuce connection supports concurrency, certain operations mutate state or occupy the connection for long periods:
- Pub/Sub switches the connection into subscription mode.
- `MULTI`/`EXEC` transactions create connection-bound state.
- Blocking commands such as `BLPOP` can tie up the connection while waiting.
- Large pipelines or batches can build command/response backlogs.
- Stateful command flows may require specific ordering.

Use dedicated connections for Pub/Sub, blocking commands, or stateful workflows if sharing could cause callers to interfere with each other. Connections for normal commands should never be monopolized by a long-lived subscription.

### 3.3. Lettuce connection lifecycle

One client can manage multiple connections. Closing one connection does not shut down the whole client. When the application stops:
1. Stop accepting new commands.
2. Cancel subscriptions and stop consumers.
3. Complete or cancel in-flight commands per policy.
4. Close component-owned connections.
5. Shut down the client after dependent connections have stopped.

Never shut down a client owned by a shared component. For shared clients, the application-level owner is responsible for closing it once.

### 3.4. Jedis: do not share raw `Jedis` instances concurrently

Traditional `Jedis` instances are not designed for concurrent calls from multiple threads. When using `JedisPool`, callers borrow a `Jedis` for a short duration and close it to return to the pool:

~~~java
try (Jedis jedis = jedisPool.getResource()) {
    jedis.set("status", "ready");
    String value = jedis.get("status");
    use(value);
}
~~~

When `Jedis` is obtained from `JedisPool`, calling `close` on the borrowed instance typically returns the resource to the pool per the library's contract rather than closing the entire pool. Never hold raw `Jedis` in a shared field or pass it to multiple threads.

`JedisPooled` is a higher-level API designed for callers to share without manually managing raw `Jedis` leases per operation. Choose the right API for your Jedis version and read that version's concurrency/lifecycle documentation.

### 3.5. `JedisPool` does not mean pooling every Redis object

`JedisPool` manages `Jedis` resources according to Jedis semantics. It is not a reason to create separate pools for Redis client objects, URIs, serializers, or DTOs. Pooling should wrap only the exact resource type whose contract requires borrow/return.

### 3.6. Redis Pub/Sub needs an isolated lifecycle

Subscribers typically hold connections long-term to receive messages. Separate subscription connections from normal command connections if the library requires it or if subscriptions can monopolize the connection.

When stopping a subscriber:
- Send unsubscribe or cancel the subscription.
- Wait for callbacks/consumers to finish within a deadline.
- Close the subscription connection.
- Free associated threads, executors, and buffers.
- Never close the shared client unless the subscriber owns that client.

If callbacks push messages onto an internal queue, bound that queue. A subscriber reading faster than consumers process can still grow heap indefinitely even when the connection is properly managed.

## 4. Kafka producer: one shared instance

`KafkaProducer` is designed thread-safe. Typically, create one producer per producer configuration and share it across threads in the application rather than creating a producer per message or per request.

~~~java
Properties properties = new Properties();
properties.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers);
properties.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
properties.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());

KafkaProducer<String, String> producer =
        new KafkaProducer<>(properties);

try {
    ProducerRecord<String, String> record =
            new ProducerRecord<>("events", "key-1", "payload");
    producer.send(record, (metadata, failure) -> {
        if (failure != null) {
            recordFailure(failure);
        } else {
            recordSuccess(metadata);
        }
    });
} finally {
    producer.close(Duration.ofSeconds(10));
}
~~~

This snippet demonstrates async sending and closing the producer. In a real application, never place `close` inside every request; the producer belongs to the application lifecycle and closes on service shutdown.

### 4.1. Producers have buffers and background I/O

`KafkaProducer` buffers records and sends them in batches. Settings such as:
- `buffer.memory` limits total record buffer memory per client.
- `batch.size` guides batch sizing.
- `linger.ms` allows waiting for more records to form a batch.
- `max.block.ms` bounds certain send operations waiting on metadata or buffer capacity.
- `delivery.timeout.ms` bounds record delivery time per producer semantics, including retries and related waits.

These timeouts are not equivalent to application deadlines. `Producer.send` can return a `Future` before the broker acknowledges; callers must decide whether to await acknowledgement and how overall deadlines are managed.

### 4.2. Do not create a `KafkaProducer` per message

Creating a new producer usually initializes network clients, metadata, a sender thread, and buffers. Creating a producer per message multiplies threads, sockets, handshakes, memory, and connection churn.

Use a long-lived producer per configuration. If partitioning by security identity or cluster is required, create a finite number of producers per intentional configuration/tenant boundary, never per request.

### 4.3. Flush and close

`flush` requests that records already buffered in the producer be pushed and awaited per the API contract. `close` closes the producer and frees network/background resources; the timeout overload bounds shutdown wait time.

Shutdown should:
1. Stop accepting new messages.
2. Wait for in-flight producer calls to finish.
3. Flush if policy requires.
4. Close the producer with a deadline.
5. Record incomplete records or delivery failures.

Never invoke `flush`/`close` concurrently from uncoordinated components. The producer owner should coordinate lifecycle.

## 5. Kafka consumer: single-thread ownership

`KafkaConsumer` is not thread-safe. One thread should own the consumer and perform `poll`, `subscribe`, `assign`, `commit`, `pause`/`resume`, and `close`. The `wakeup` method is the designed exception allowing another thread to wake a polling consumer.

~~~java
KafkaConsumer<String, String> consumer =
        new KafkaConsumer<>(consumerProperties);

try {
    consumer.subscribe(List.of("events"));

    while (running) {
        ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofMillis(500));

        for (ConsumerRecord<String, String> record : records) {
            process(record);
        }

        consumer.commitSync();
    }
} catch (WakeupException wakeup) {
    if (running) {
        throw wakeup;
    }
} finally {
    consumer.close(Duration.ofSeconds(10));
}
~~~

This snippet illustrates a simple consumer loop. The `running` flag must be managed safely across threads; a shutdown coordinator thread can call `consumer.wakeup()` to break out of `poll`, and then the owner thread executes `close`.

### 5.1. Do not pool `KafkaConsumer` for multiple workers to call `poll`

If multiple threads concurrently invoke `poll` or `commit` on one `KafkaConsumer`, internal state and group coordination can break. To process records in parallel:
- The consumer owner thread calls `poll`.
- The owner hands records to a bounded worker queue.
- Workers process records.
- The owner coordinates offset commits according to ordering and chosen semantics.
- Pause partitions when worker backlog reaches high-water.
- Resume when backlog drops to low-water.

Never commit offsets past unprocessed records if at-least-once processing is required. Track completed offsets per partition and handle rebalances while tasks remain in-flight.

### 5.2. `wakeup` does not replace `close`

Another thread can call `wakeup` to wake `poll`. `WakeupException` is handled on the owner thread; the owner checks the shutdown flag and invokes `close`. Never let another thread arbitrarily close the consumer while the owner is still using it.

### 5.3. `max.poll.interval.ms` and poll progress

A Kafka consumer must keep calling `poll` within `max.poll.interval.ms` per group behavior. If record processing takes too long on the consumer thread, the consumer may be considered stalled and trigger a rebalance.

You can offload processing to a worker pool, provided you bound the queue, manage offsets, and implement pause/resume. Increasing `max.poll.interval.ms` merely stretches the allowed window; it does not replace backpressure or processing time bounds.

## 6. RabbitMQ: `Connection` can be shared, `Channel` needs a clear owner

In the RabbitMQ Java client, `Connection` is typically shared across threads and kept long-lived. `Channel` is the logical communication unit created from a connection. A `Channel` should not be used concurrently by multiple threads because methods and protocol frames can interact unsafely.

Common pattern:
- One or a few long-lived `Connection` instances per application.
- A dedicated `Channel` per consumer or worker.
- Serialized access to a `Channel` if there is a reason to share it.
- Never open a new TCP connection per message.
- Never close the shared `Connection` when a single worker stops.

### 6.1. Creating channels by owner

~~~java
Connection connection = connectionFactory.newConnection();

try {
    Channel channel = connection.createChannel();
    try {
        channel.queueDeclare("jobs", true, false, false, null);
        channel.basicPublish("", "jobs", null, payload);
    } finally {
        channel.close();
    }
} finally {
    connection.close();
}
~~~

This snippet illustrates nested ownership, not a pattern for opening connections/channels per message in production. In practice, keep `Connection` long-lived; channels can be created per consumer or worker and closed when that worker stops.

### 6.2. Do not use a single `Channel` concurrently from multiple threads

If multiple threads must publish, you can:
- Give each publisher worker its own channel.
- Use a single publisher thread/channel receiving commands via a bounded queue.
- Use a framework abstraction managing channels.
- Use a channel pool if the library or application enforces a lease contract preventing concurrent usage.

Never assume `Channel` is thread-safe merely because `Connection` is thread-safe. Serializing method calls with locks avoids concurrent access, though throughput and confirm/return ordering must be evaluated.

### 6.3. Publisher confirms and channel lifecycle

Publisher confirms tie acknowledgements to a channel and sequence numbers. If a channel closes or a connection drops, unconfirmed publishes must be treated as indeterminate. The application must handle retries with message IDs/idempotency or deduplication.

Never reuse a channel after a fatal protocol error or shutdown if the client marks it closed. Open a new channel from a healthy connection or recover the connection per lifecycle.

### 6.4. Consumer callbacks and acknowledgements

Consumer callbacks may run on the client's dispatcher thread or a configured executor. Define which thread may operate on the channel and send acks. When offloading messages to another worker:
- Define ownership of the delivery tag.
- Ack/nack according to the API and channel owner.
- Never ack after the channel closed or the delivery is no longer valid.
- Bound unacknowledged messages via prefetch/QoS.
- Use a bounded worker queue to avoid retaining messages indefinitely.

## 7. JMS: `Connection`, `Session`, and producer/consumer

JMS defines `Connection` and `Session` with distinct concurrency contracts. `Connection` is typically used by multiple threads; `Session` is designed for a single sequential flow and must not be accessed concurrently by multiple threads. `MessageProducer` and `MessageConsumer` are created from a `Session` and bound to that `Session`'s lifecycle.

A `Session` can hold transaction state, acknowledgement mode, and consumer/producer state. Never share one `Session` across multiple concurrent requests.

### 7.1. Separating shared `Connection` and per-worker `Session`

Common model:
- `Connection` is long-lived and shared per provider contract.
- Each worker or sequential processing unit has its own `Session`.
- Producers/consumers are created from their corresponding `Session`.
- `Session` is closed when the worker finishes.
- `Connection` is closed on application/container shutdown.

### 7.2. JMS `Session` example

~~~java
Connection connection = connectionFactory.createConnection();

try {
    Session session = connection.createSession(
            false, Session.AUTO_ACKNOWLEDGE);

    try {
        Queue queue = session.createQueue("jobs");
        MessageProducer producer = session.createProducer(queue);

        try {
            TextMessage message = session.createTextMessage("payload");
            producer.send(message);
        } finally {
            producer.close();
        }
    } finally {
        session.close();
    }
} finally {
    connection.close();
}
~~~

This snippet illustrates lifecycle ordering. In an application server or framework, the connection may be managed by a container/pool; components must not close container-owned connections if the contract dictates container management. When using transactions, acknowledgements, and session modes, close resources per the framework in use.

### 7.3. Do not share a `Session` across workers

If multiple threads create messages, send, receive, or commit on the same `Session`, behavior can be unsafe. Create a `Session` per worker or use listener/container concurrency management.

With Spring JMS, `JmsTemplate` and listener containers can manage `Session`/producer lifecycles and concurrency. Prefer framework mechanisms over building an external parallel session pool when the framework already manages it.

### 7.4. `JMSContext` and API versions

JMS 2.0 added `JMSContext` combining `Connection` and `Session` in a simpler API. However, never deduce that this object is implicitly thread-safe for concurrent use. Check the concurrency contract in the JMS specification and provider docs; absent a concurrent-sharing guarantee, use one context/session per sequential owner.

## 8. Comparing concurrency contracts across APIs

| API object | Share across multiple threads? | Recommended model |
| --- | --- | --- |
| Lettuce `RedisClient` | Yes, per client contract | One long-lived client per application |
| Lettuce `StatefulRedisConnection` | Thread-safe supported, but consider stateful/blocking workloads | Reuse by operation type; isolate Pub/Sub/blocking/transactions when needed |
| Raw `Jedis` instance | No concurrent sharing | Borrow from `JedisPool` in short scope |
| `JedisPool`/`JedisPooled` | Pool/client API designed for reuse | Clear owner lifecycle; callers borrow raw `Jedis` or use thread-safe facade |
| `KafkaProducer` | Yes | One long-lived producer per corresponding configuration |
| `KafkaConsumer` | No; `wakeup` is the thread-safe exception | One owner thread for polling and state |
| RabbitMQ `Connection` | Shareable | One or a few long-lived connections |
| RabbitMQ `Channel` | Never use concurrently arbitrarily | Dedicated channel per worker/consumer or serialize access |
| JMS `Connection` | Usually supports concurrent use per contract | Long-lived connection, application-level owner |
| JMS `Session` | No concurrent sharing | One session per sequential processing flow |

This table is a guide at the common API level; verify against your exact client/provider version. Framework wrappers may add synchronization or pooling, yet do not automatically remove every limitation of the underlying object.

## 9. When do you need a pool vs. just a shared client?

Not every client API needs an application-built pool.

### 9.1. Shared clients fit when the API is thread-safe

Examples:
- `KafkaProducer`.
- Lettuce `RedisClient`.
- Thread-safe HTTP clients.
- RabbitMQ `Connection`.

Creating one long-lived instance reuses threads, sockets, metadata, TLS state, and internal buffers. If concurrency needs capping, use dispatcher APIs, semaphores, or admission control.

### 9.2. Pools fit when callers must borrow resources exclusively

Examples:
- Non-thread-safe raw `Jedis` instances.
- Certain mutable native contexts.
- Buffers or channels with exclusive ownership.
- Sessions/handles requiring single-caller access and a reset contract.

The pool must manage leases, validation, reset, timeouts, and destruction. Callers close the lease to return the resource per API; they never close the whole pool.

### 9.3. Do not pool objects merely because they are named client/session

Some clients already manage internal connection pools. Wrapping an outer pool around them can create two queue layers, two timeouts, and difficulty seeing which resource is held.

Before adding a pool, identify what the pool actually manages: client, physical connection, channel, session, or buffer. Pool only the layer whose contract matches borrow/return semantics.

## 10. Backpressure and resource limits

A thread-safe client does not mean infinite capacity. A shared `KafkaProducer` still has finite buffer memory; a Redis subscriber can still push callbacks faster than consumers handle them; a RabbitMQ channel can hold many unacked deliveries; a JMS listener can spawn too many sessions/workers.

Cap:
- Physical connections.
- Channels/sessions/consumers.
- In-flight commands or messages.
- Total queued buffer bytes.
- Waiters/pending acquires.
- Callbacks actively processing.
- Resource hold times.
- Retries and dead-letter messages.

### 10.1. Redis backpressure

For Redis commands, cap concurrent commands and pipeline sizes. Oversized pipelines retain many commands/responses in memory and increase connection latency. For Pub/Sub, keep callbacks fast; offload heavy work to a bounded queue with a full-queue policy.

For blocking Redis commands, use dedicated connections and appropriate timeouts. Never let a `BLPOP` or blocking stream read tie up a connection used by latency-sensitive commands.

### 10.2. Kafka backpressure

Producers need appropriate `buffer.memory` and `max.block.ms`; callers must handle send failures and delivery timeouts. Consumers can pause partitions when worker queues fill, resume when backlogs fall, and keep offset/ack semantics exact.

Never make worker queues unbounded just to avoid pausing the consumer. Large queues merely move the backlog from the broker onto the heap.

### 10.3. RabbitMQ backpressure

Consumer prefetch/QoS bounds unacknowledged messages. When worker capacity drops, lower prefetch or temporarily pause consumption. Publishers should monitor confirms, returns, and connection/channel flow signals per client API.

If you ack before processing completes, crashes can lose work per queue semantics. If you ack too late, messages may be redelivered; processing must be idempotent.

### 10.4. JMS backpressure

Listener container concurrency, session counts, prefetch, and acknowledgement modes dictate how many messages are handed to the application. Size concurrency to downstream capacity and bounded worker capacity. Never raise session counts merely to hide slow consumers.

## 11. Error handling and reconnection

When a network connection drops, the application-level client object may remain valid while an underlying connection/session/channel is replaced or closed. Conversely, a session/channel object can become stale and must not be reused.

Distinguish:
- The client object is alive.
- The physical connection reconnected.
- The session/channel remains valid.
- Subscriptions were restored.
- Consumer group assignments changed.
- Whether a message was acknowledged or remains uncertain.

### 11.1. Do not retain stale references

After a connection failure:
- Stop using closed channels/sessions.
- Verify whether the library auto-recovers or requires recreation.
- Re-register subscriptions/consumers if needed.
- Restore topology/consumer state per contract.
- Destroy old resources and release buffers/leases.
- Avoid spawning competing reconnect loops.

### 11.2. Retries and duplicate delivery

A network timeout does not prove the server never processed the command/message. A Redis command may have executed while the response was lost; a broker publish may have been persisted while the confirm was lost; a consumer may have applied side effects while the ack was lost.

Use idempotency keys, message IDs, deduplication, or transactional outbox/inbox patterns when business logic requires deduplication. Never retry infinitely and never apply one blanket retry policy to all operations.

### 11.3. Distinguish resource errors from business errors

A command rejected for invalid data does not mean the connection is broken. A channel hitting a protocol exception may need eviction, whereas a message validation error only requires rejecting the message. Classify severity using exception types, protocol state, and client contracts before destroying resources.

## 12. Shutdown in dependency order

Shutting down out of order can drop messages, abandon callbacks, or close connections while workers still use sessions.

General sequence:
1. Stop accepting new requests/messages.
2. Stop producers from generating more work.
3. Pause or stop consumers per protocol.
4. Wait for in-flight callbacks and workers within a deadline.
5. Commit offsets/acks/confirms per semantics.
6. Cancel subscriptions.
7. Close component-owned sessions/channels.
8. Close application-owned connections or clients.
9. Shut down owner-created executors/maintenance schedulers.
10. Record unfinished operations and recovery state.

Exact details depend on the API. For example, a Kafka consumer needs its owner thread to exit `poll` before closing; a RabbitMQ consumer needs to cancel consumer tags and settle acks; a JMS listener container has its own lifecycle; Redis Pub/Sub must unsubscribe before closing the subscription connection.

### 12.1. Closing a lease differs from closing a pool

With `JedisPool`, closing a borrowed raw `Jedis` typically returns the resource to the pool. Closing the pool itself stops the pool and closes pool-managed resources. For a worker-owned channel/session, `close` terminates that resource; it does not close the parent connection/client.

Name variables and wrapper APIs to distinguish `lease.close()`, `session.close()`, `client.shutdown()`, and `pool.close()`.

### 12.2. Bounded shutdown deadlines

Never wait indefinitely on in-flight operations. Set a drain deadline:
- When time expires, cancel operations per contract.
- Close hung resources if safe.
- Record unconfirmed messages/offsets.
- Let redelivery/recovery handle uncommitted work.
- Never mark success without acknowledgement.

## 13. Metrics to monitor

| Category | Metrics |
| --- | --- |
| Client lifecycle | Client count, creations/shutdowns, reconnect count |
| Connection | Active/idle, connection age, connect latency, resets/failures |
| Pool/lease | Active, idle, pending, acquire wait, timeouts, lease duration |
| Session/channel | Count, age, close reasons, protocol errors |
| Producer | Send rate, buffer bytes, pending sends, delivery latency, retries/failures |
| Consumer | Poll/receive rate, in-flight messages, processing duration, lag, unacked |
| Subscription | Active subscriptions, callback queue depth, redeliveries |
| Backpressure | Rejected, paused, pending bytes, high-water duration |
| Resource | Open FDs/sockets, heap/direct memory, native handles, thread count |
| Shutdown | Drain duration, in-flight at deadline, close failures |

Do not measure only client object counts. One `KafkaProducer` can manage multiple broker connections; one RabbitMQ `Connection` can host many `Channel`s; one JMS `Connection` can host many `Session`s. Metrics must reflect the resource layer actually being constrained.

## 14. Example owner design for Redis and brokers

A service can define an application-level owner:

~~~java
final class MessagingResources implements AutoCloseable {
    private final RedisClient redisClient;
    private final KafkaProducer<String, String> kafkaProducer;
    private final Connection rabbitConnection;

    MessagingResources(
            RedisClient redisClient,
            KafkaProducer<String, String> kafkaProducer,
            Connection rabbitConnection) {
        this.redisClient = redisClient;
        this.kafkaProducer = kafkaProducer;
        this.rabbitConnection = rabbitConnection;
    }

    RedisClient redisClient() {
        return redisClient;
    }

    KafkaProducer<String, String> kafkaProducer() {
        return kafkaProducer;
    }

    Connection rabbitConnection() {
        return rabbitConnection;
    }

    @Override
    public void close() throws Exception {
        // Callers must drain consumers/workers and close channels/sessions first.
        Exception failure = null;

        try {
            kafkaProducer.close(Duration.ofSeconds(10));
        } catch (Exception e) {
            failure = e;
        }

        try {
            rabbitConnection.close();
        } catch (Exception e) {
            if (failure == null) {
                failure = e;
            } else {
                failure.addSuppressed(e);
            }
        }

        try {
            redisClient.shutdown();
        } catch (Exception e) {
            if (failure == null) {
                failure = e;
            } else {
                failure.addSuppressed(e);
            }
        }

        if (failure != null) {
            throw failure;
        }
    }
}
~~~

This snippet illustrates an aggregate owner, not a universal shutdown order for every application. `close(Duration)` on the producer limits how long it waits for pending sends to finish; do not call an unbounded `flush` beforehand. If another component creates and injects these objects, this aggregate must not claim ownership. In production, drain consumers/workers first, apply an overall deadline for full shutdown, and log cleanup errors.

## 15. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating a Redis client per command | Connection/thread churn | Use a long-lived client |
| Sharing raw `Jedis` across multiple threads | Races and protocol state corruption | `JedisPool` leases or `JedisPooled` |
| Using a Redis Pub/Sub connection for regular commands | Connection stuck in subscription mode | Separate connections by workload |
| Creating a `KafkaProducer` per message | Wastes threads, buffers, and connections | One shared producer per configuration |
| Sharing `KafkaConsumer` across workers | Violates thread-safety contract | One owner thread and bounded worker queue |
| Using a RabbitMQ `Channel` concurrently from multiple threads | Frame/ordering and state races | Dedicated channel or serialized access |
| Sharing a JMS `Session` | Transaction/acknowledgement races | One session per sequential owner |
| Closing an injected client | Breaks other components | Ownership at application/container level |
| Not closing responses/consumers/sessions | Retains sockets, cursors, buffers, or threads | Close according to lifecycle |
| Unbounded callback queues | Heap grows even with thread-safe clients | Bounded queues and backpressure |
| Reconnecting while keeping old sessions | Uses stale resources | Recreate sessions/channels per contract |
| Retrying non-idempotent publishes/commands | Duplicate side effects or messages | Message IDs, deduplication, and acknowledgements |
| Shutting down clients before consumers | Lost callbacks or in-flight operations | Drain consumers/workers before clients |

## 16. Implementation checklist

- [ ] Identified exact object type: client, connection, session/channel, consumer, or lease.
- [ ] Read thread-safety contracts for the exact library and version.
- [ ] Assigned a single application-level owner for clients/pools/connections.
- [ ] Never create a new client/producer/connection per message.
- [ ] Use shared clients when the API is thread-safe.
- [ ] Use pool leases when raw resources require exclusive use and have a reset contract.
- [ ] Never share `KafkaConsumer` or JMS `Session` concurrently.
- [ ] Never use a RabbitMQ `Channel` concurrently from multiple threads.
- [ ] Isolate Redis Pub/Sub and blocking workloads from regular command paths when needed.
- [ ] Close leases/sessions/channels per semantics; only owners close pools/clients.
- [ ] Configure timeouts, bounded queues, and concurrency limits.
- [ ] Handle reconnects, stale resources, and subscription recovery.
- [ ] Design idempotency/acknowledgements for retries.
- [ ] Drain in-flight work before shutdown.
- [ ] Monitor connection, session, channel, queue, buffer, and resource metrics.
- [ ] Tested concurrent use, network failures, reconnects, cancellation, and shutdown.

Redis clients, message broker clients, and sessions must be managed strictly according to each API's contract. Lettuce clients and `KafkaProducer` are typically shared; raw `Jedis` needs isolated leases or a suitable facade; `KafkaConsumer` needs a single owner thread; RabbitMQ `Connection` can be shared while `Channel` needs dedicated management; JMS `Session` must not be used concurrently. When ownership, thread safety, backpressure, acknowledgements, and shutdown ordering are properly defined, the application cuts connection churn, avoids state corruption, and keeps runtime resources under tight control.
