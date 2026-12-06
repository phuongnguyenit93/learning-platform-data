# Managing Shared Producers and Thread Safety

In Java applications, a Kafka producer is typically created once and shared across multiple processing threads. This is the intended usage pattern because **`KafkaProducer` is designed to be thread-safe**: multiple threads can call `send` concurrently on the same instance. The producer manages buffers, batches, and a background I/O thread to deliver data to brokers.

Creating a new producer per request or per message usually wastes connections, buffers, threads, and broker resources. In Spring Kafka, `KafkaTemplate` is also designed to be shared across the application; the template uses a `ProducerFactory` to manage underlying producers.

Sharing an instance does not mean every related object is automatically thread-safe. Service state, custom serializers, partitioners, interceptors, and callbacks still require careful design. In particular, transactions carry state and do not allow multiple concurrent transactions on the same producer.

## 1. Why share a KafkaProducer?

A `KafkaProducer` is not just a configuration holder. Upon initialization, it sets up and manages numerous components for sending data:

- Connections to brokers and topic/partition metadata retrieval.
- `RecordAccumulator` to group records into batches by partition.
- Buffers to hold data waiting to be sent.
- A background `Sender` thread to dispatch requests and process broker responses.
- Configured serializers, partitioners, and interceptors.
- Metrics and state for retries, idempotence, or transactions when enabled.

Creating a producer per request can spawn excessive connections, threads, and buffers. Repeatedly creating and closing producers also forfeits batching benefits, adds overhead, and puts pressure on brokers.

The standard pattern:

~~~text
Application
    |
    +-- Request thread 1 ----+
    +-- Request thread 2 ----+----> Shared KafkaProducer
    +-- Worker thread 3 -----+             |
    +-- Worker thread 4 -----+             v
                                      RecordAccumulator
                                             |
                                             v
                                        Sender thread
                                             |
                                             v
                                      Kafka brokers
~~~

Multiple threads call `send` on the same producer. The producer batches records by partition and sends batches via the background I/O thread. The application does not need to spawn a sender thread for each request.

## 2. What does KafkaProducer thread-safety mean?

`KafkaProducer` allows multiple threads to call producer APIs concurrently on a single instance. For instance, multiple requests can simultaneously invoke:

- `send(record)`
- `partitionsFor(topic)`
- `metrics()`
- `flush()`

The producer coordinates internal state so concurrent send operations execute safely.

Simple example:

~~~java
ProducerRecord<String, String> record =
    new ProducerRecord<>("orders", "order-42", "created");

producer.send(record);
~~~

When `producer` is a shared instance, multiple threads can call `send` concurrently without manually wrapping every call in `synchronized`.

However, `KafkaProducer` thread-safety does not make application data or custom plugins thread-safe. Distinguish the following:

| Component | Shareable? | What to Watch Out For |
|---|---|---|
| `KafkaProducer` | Yes | Designed to be thread-safe; manage lifecycle properly |
| `KafkaTemplate` | Yes | Thread-safe when paired with an appropriate `ProducerFactory` |
| `ProducerFactory` | Yes | Uses consistent configuration and producer management strategy |
| Publisher service | Yes | Avoid holding per-request mutable state in fields |
| Custom `Serializer` | May be called concurrently | Keep stateless or guard mutable state |
| Custom `Partitioner` | May be called concurrently | Do not use unsynchronized mutable data |
| `ProducerInterceptor` | May receive callbacks across threads | Handle concurrency between `onSend` and `onAcknowledgement` |
| Callback | May run on I/O thread | Do not block for long or perform heavy work |

A practical rule is to keep the producer and configuration shared, while placing per-send data in local variables or immutable objects.

## 3. Managing the producer lifecycle

The producer should be initialized, used, and closed in line with the application lifecycle.

### 3.1. Creating the producer once

In plain Java, you can create the producer at the application management layer and pass it to services that publish events:

~~~java
import java.util.Properties;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.common.serialization.StringSerializer;

public final class KafkaProducerProvider {
    private final KafkaProducer<String, String> producer;

    public KafkaProducerProvider(String bootstrapServers) {
        Properties properties = new Properties();
        properties.put("bootstrap.servers", bootstrapServers);
        properties.put(
            "key.serializer",
            StringSerializer.class.getName()
        );
        properties.put(
            "value.serializer",
            StringSerializer.class.getName()
        );
        properties.put("acks", "all");
        properties.put("enable.idempotence", "true");

        this.producer = new KafkaProducer<>(properties);
    }

    public KafkaProducer<String, String> getProducer() {
        return producer;
    }

    public void close() {
        producer.close();
    }
}
~~~

The provider object should be managed at the application level. Services receive the same producer instance via dependency injection or constructor injection.

Avoid letting individual controllers or message handlers construct a new `KafkaProducer`.

### 3.2. Closing the producer when the application stops

`close()` releases connections, buffers, and background threads. When closing, Kafka attempts to finish pending requests according to close behavior and configured timeouts.

In plain Java, try-with-resources is a clean way to manage producers with a well-defined scope:

~~~java
Properties properties = new Properties();
// Configure bootstrap servers, serializers, and other properties.

try (KafkaProducer<String, String> producer =
         new KafkaProducer<>(properties)) {
    producer.send(
        new ProducerRecord<>("orders", "order-42", "created")
    );
    producer.flush();
}
~~~

In a long-running service, the producer normally lives alongside the application context. Close it only when the application shuts down or its owning component terminates.

Do not call `close()` after each `send()`. Once a producer is closed, other threads can no longer use that instance.

### 3.3. Do not close the producer while other threads are still sending

A common bug is one request calling `close()` while other requests are still using the producer. In that situation, subsequent sends fail or do not complete as intended.

Shutdown should follow an ordered sequence:

1. Stop accepting new work that requires publishing to Kafka.
2. Wait for active sender tasks to finish calling `send`.
3. Flush or wait for send futures to complete per application policy.
4. Close the producer.
5. Complete application shutdown.

In Spring Boot, let the container manage the lifecycle of beans and the producer factory instead of closing the producer manually inside individual service methods.

## 4. Sending concurrently from multiple threads

The example below shares a single producer across multiple worker threads:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Properties;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.serialization.StringSerializer;

public class ConcurrentProducerExample {

    public static void main(String[] args) throws Exception {
        Properties properties = new Properties();
        properties.put("bootstrap.servers", "localhost:9092");
        properties.put(
            "key.serializer",
            StringSerializer.class.getName()
        );
        properties.put(
            "value.serializer",
            StringSerializer.class.getName()
        );
        properties.put("acks", "all");
        properties.put("enable.idempotence", "true");

        try (KafkaProducer<String, String> producer =
                 new KafkaProducer<>(properties)) {

            ExecutorService workers =
                Executors.newFixedThreadPool(4);

            try {
                List<Future<?>> tasks = new ArrayList<>();

                for (int i = 0; i < 100; i++) {
                    final int eventNumber = i;

                    tasks.add(workers.submit(() -> {
                        String key = "order-" + (eventNumber % 10);
                        String value = "event-" + eventNumber;

                        producer.send(
                            new ProducerRecord<>(
                                "orders",
                                key,
                                value
                            )
                        );
                    }));
                }

                for (Future<?> task : tasks) {
                    task.get();
                }

                // Wait for sent records to finish before exiting.
                producer.flush();
            } finally {
                workers.shutdown();
                if (!workers.awaitTermination(1, TimeUnit.MINUTES)) {
                    workers.shutdownNow();
                }
            }
        }
    }
}
~~~

In this example:

- Only one `KafkaProducer` is created.
- Four worker threads call `send` concurrently.
- Each send uses its own key and value.
- `flush()` is called after all workers finish calling `send`.
- The producer is closed upon exiting try-with-resources.

`send()` is asynchronous, so returning from `send` does not mean the broker has acknowledged the record. `flush()` at the end waits for previously sent records to complete before closing the producer.

In production applications, handle exceptions from individual tasks, bound shutdown time, and observe send outcomes. Avoid an unbounded loop generating tasks if producer buffers or brokers cannot keep up with ingestion speed.

## 5. Asynchronous `send()` and callback execution

`KafkaProducer.send()` normally returns immediately after adding the record to internal buffers rather than waiting for the broker write to finish. The background `Sender` thread batches records and dispatches requests to brokers.

Errors can occur in two places:

- **Synchronous errors during `send`:** for example, serializer errors, invalid records, or inability to obtain buffer/metadata within the wait timeout.
- **Asynchronous errors:** broker rejects the request, request timeout, or errors during transmission; the application receives these via `Future` or callback.

Example using a callback:

~~~java
producer.send(
    new ProducerRecord<>("orders", "order-42", "created"),
    (metadata, exception) -> {
        if (exception != null) {
            // Record send failure and route to appropriate error policy.
            return;
        }

        System.out.printf(
            "topic=%s partition=%d offset=%d%n",
            metadata.topic(),
            metadata.partition(),
            metadata.offset()
        );
    }
);
~~~

`KafkaProducer` callbacks typically execute on the producer's I/O thread. Therefore:

- Do not run slow database queries inside the callback.
- Do not make synchronous HTTP calls inside the callback.
- Do not wait on another future that might depend on the producer itself.
- Do not run heavy computations that block the sender thread.
- If follow-up work is needed, offload it to a separate resource-bounded executor.

Callbacks may be invoked while the producer is processing responses. If a callback stalls the I/O thread, other requests can be delayed as well.

### 5.1. Futures and waiting for outcomes

You can await send outcomes via `Future.get()`, but avoid calling `get` immediately after every `send` in high-throughput paths:

~~~java
Future<RecordMetadata> future = producer.send(record);
RecordMetadata metadata = future.get();
~~~

This turns an asynchronous operation into a synchronous wait on the calling thread. If many requests wait on the broker concurrently, the number of blocked threads can grow rapidly.

Choose an appropriate pattern:

- Callbacks or `CompletableFuture` for asynchronous follow-up processing.
- Await the future when a synchronous result is required at a specific business boundary.
- Collect multiple futures and await them in batches when controlled synchronization is needed.
- Always configure timeouts and explicit error handling when waiting.

### 5.2. `send()` is not completely non-blocking

Although sending is asynchronous, `send()` can still wait in some situations, such as waiting for metadata or waiting for buffer availability. Wait limits are governed by settings like `max.block.ms` and the producer's state.

If the producer continuously receives data faster than it can send, buffers can fill up. The application then needs backpressure or a cap on pending work rather than creating unbounded threads and tasks.

## 6. Using a shared producer in Spring Kafka

In Spring Boot, `KafkaTemplate` is the standard abstraction for sending records. You can declare `ProducerFactory` and `KafkaTemplate` as shared beans.

Example configuration:

~~~java
@Configuration
public class KafkaProducerConfig {

    @Bean
    public ProducerFactory<String, OrderCreated> producerFactory() {
        Map<String, Object> properties = new HashMap<>();

        properties.put(
            ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
            "localhost:9092"
        );
        properties.put(
            ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class
        );
        properties.put(
            ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
            JsonSerializer.class
        );
        properties.put(
            ProducerConfig.ACKS_CONFIG,
            "all"
        );
        properties.put(
            ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG,
            true
        );

        return new DefaultKafkaProducerFactory<>(properties);
    }

    @Bean
    public KafkaTemplate<String, OrderCreated> kafkaTemplate(
            ProducerFactory<String, OrderCreated> producerFactory) {
        return new KafkaTemplate<>(producerFactory);
    }
}
~~~

This example illustrates the required beans; the application needs the corresponding imports and Spring Kafka dependencies. In production environments, bootstrap servers, serializers, security, and other properties should live in external configuration.

`KafkaTemplate` is designed to be thread-safe and can be injected into multiple singleton services. `ProducerFactory` manages creating, reusing, or caching producers depending on configuration. Therefore, there is no need to instantiate a new `KafkaTemplate` per request.

### 6.1. Singleton publisher service

Spring services are singletons by default. A shared `KafkaTemplate` can be used as follows:

~~~java
@Service
public class OrderEventPublisher {

    private final KafkaTemplate<String, OrderCreated> kafkaTemplate;

    public OrderEventPublisher(
            KafkaTemplate<String, OrderCreated> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public CompletableFuture<SendResult<String, OrderCreated>> publish(
            OrderCreated event) {
        return kafkaTemplate.send(
            "orders",
            event.orderId(),
            event
        );
    }
}
~~~

The service holds no mutable state representing the current request. Each call receives the event via parameter and publishes through the shared `KafkaTemplate`.

If logging the outcome is needed:

~~~java
publisher.publish(event)
    .whenComplete((result, exception) -> {
        if (exception != null) {
            // Log event ID and failure cause.
            return;
        }

        RecordMetadata metadata = result.getRecordMetadata();
        // Record topic, partition, and offset.
    });
~~~

Avoid calling `get()` or `join()` on every request solely to wait for the outcome if the application can process asynchronously. Likewise, avoid performing heavy downstream work inside callbacks.

## 7. Custom components requiring care when shared

`KafkaProducer` is thread-safe, but application-supplied components can be invoked across multiple threads.

### 7.1. Custom Serializer

Serializers can be invoked concurrently when multiple threads send records. If a serializer maintains counters, reusable buffers, or mutable caches, thread-safe access must be ensured.

For example, a serializer should not share an unsynchronized mutable `StringBuilder`:

~~~java
public class UnsafeSerializer implements Serializer<MyEvent> {
    private final StringBuilder builder = new StringBuilder();

    @Override
    public byte[] serialize(String topic, MyEvent data) {
        builder.setLength(0);
        builder.append(data.id());
        builder.append(":");
        builder.append(data.name());
        return builder.toString().getBytes(StandardCharsets.UTF_8);
    }
}
~~~

In this example, two threads can mutate the same `StringBuilder` concurrently, scrambling serialized output.

A safer approach uses local variables:

~~~java
public class SafeSerializer implements Serializer<MyEvent> {

    @Override
    public byte[] serialize(String topic, MyEvent data) {
        if (data == null) {
            return null;
        }

        String value = data.id() + ":" + data.name();
        return value.getBytes(StandardCharsets.UTF_8);
    }
}
~~~

If a serializer uses a library with mutable objects or pooled buffers, check that library's documentation and protect state accordingly.

### 7.2. Custom Partitioner

Partitioners can be invoked concurrently as multiple threads send records. Avoid storing shared mutable state in a partitioner without proper synchronization.

If partitioning logic needs caches or routing tables, use structures that are read-only after initialization or appropriate concurrent collections. Partitioning rules must also be consistent across producers if events with the same key must always map to the same partition.

### 7.3. ProducerInterceptor

`ProducerInterceptor` has two points to watch:

- `onSend()` runs on the thread calling `send`.
- `onAcknowledgement()` runs when the producer processes send outcomes, typically on the I/O thread.

Thus, a single interceptor instance can be accessed by multiple threads and its methods can run concurrently. Avoid using unprotected mutable fields to store per-record state. If a correlation ID is needed, attach it to a record header or a per-send object.

### 7.4. Callbacks and service state

A callback may execute after the `publish` method has returned. Do not retain references to request objects that could be mutated or freed by another thread.

Best practices:

- Use immutable events.
- Copy needed data into local variables.
- Do not update shared mutable collections without synchronization.
- Offload heavy work to a bounded executor.
- Include a correlation ID in logs to link producer requests with callbacks.

## 8. Sharing a producer and ordering

Multiple threads can call `send` on the same producer, but doing so does not automatically guarantee ordering matching the order requests began on those threads.

If two threads concurrently send events for the same key, record order is determined by the order in which the producer actually accepts and appends records to the partition, not necessarily the business timestamp when the two threads were created or started.

Example:

~~~text
Thread A: starts sending OrderCreated
Thread B: starts sending PaymentAuthorized

Due to scheduling:
  Thread B calls send first
  Thread A calls send second

Partition may receive:
  PaymentAuthorized
  OrderCreated
~~~

If business logic requires ordering, enforce publish ordering at the application layer:

- Serialize event publishing per aggregate or key.
- Include a sequence number or version per entity.
- Publish the next event only after the previous step is confirmed per business requirements.
- Use the same key so records route to the same partition.
- On the consumer, check versions and handle duplicates or out-of-order events.

Kafka guarantees ordering within a single partition. A shared producer guarantees thread-safe API access; it does not replace business-level ordering coordination across threads.

## 9. Transactions and sharing limits on a producer

`KafkaProducer` supports transactions, but transactions are stateful: begin, send records, commit, or abort. A transactional producer can have only one open transaction at a time.

Do not let multiple threads call `beginTransaction()`, `commitTransaction()`, or `abortTransaction()` concurrently on the same producer without coordination. If two flows interleave transaction calls, data boundaries can mix or one thread can terminate another thread's transaction.

With a plain Java producer:

~~~java
producer.beginTransaction();
try {
    producer.send(recordA);
    producer.send(recordB);
    producer.commitTransaction();
} catch (Exception exception) {
    producer.abortTransaction();
    throw exception;
}
~~~

This snippet illustrates a transaction driven sequentially by a single logical flow. Never use the same producer to open multiple concurrent transactions from different threads.

### 9.1. Spring Kafka and thread-bound transactions

Spring Kafka supports transactional producers via `ProducerFactory`, `KafkaTransactionManager`, and `KafkaTemplate` transaction support.

In the Spring model, transactions are typically bound to the executing thread. `ProducerFactory` supplies an appropriate transactional producer and manages caching/lifecycle. This lets `KafkaTemplate` be injected and shared across the application while transactional resources are managed per thread context.

Conceptual example:

~~~java
@Configuration
public class KafkaTransactionConfig {

    @Bean
    public ProducerFactory<String, OrderCreated> transactionalProducerFactory() {
        Map<String, Object> properties = new HashMap<>();
        properties.put(
            ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
            "localhost:9092"
        );
        properties.put(
            ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class
        );
        properties.put(
            ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
            JsonSerializer.class
        );
        properties.put(
            ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG,
            true
        );

        DefaultKafkaProducerFactory<String, OrderCreated> factory =
            new DefaultKafkaProducerFactory<>(properties);

        factory.setTransactionIdPrefix("orders-service-");
        return factory;
    }

    @Bean
    public KafkaTransactionManager<String, OrderCreated>
            kafkaTransactionManager(
                ProducerFactory<String, OrderCreated> producerFactory) {
        return new KafkaTransactionManager<>(producerFactory);
    }
}
~~~

In real applications, the transaction ID prefix must be configured uniquely per concurrently running application instance, and `ProducerFactory` must be able to provision transactional producers matching concurrency needs. Never let two active producers share the same `transactional.id`, as the newer producer can fence the older one.

Spring Kafka transaction configuration depends on the Spring Kafka version and how the transaction manager integrates. Align the listener, `KafkaTemplate`, and transaction manager on the same `ProducerFactory` when they should participate in the same transaction.

### 9.2. Kafka transactions do not span external systems

Kafka transactions provide atomicity for Kafka operations included in the transaction, such as writing across multiple topics/partitions and coordinating consumer offsets in a consume-transform-produce pattern.

They do not automatically create a distributed transaction spanning databases or REST services. If a service updates a database and publishes to Kafka, design an outbox or other coordination mechanism to handle failures between the two systems.

## 10. Producer configuration supporting stable operation

Sharing a producer must go hand-in-hand with proper configuration. Key properties include:

| Config | Role |
|---|---|
| `bootstrap.servers` | List of brokers used for initial metadata discovery |
| `acks` | Acknowledgement level on write |
| `enable.idempotence` | Reduces duplicates from producer retries |
| `retries` | Number of retries for retriable failed requests |
| `delivery.timeout.ms` | Maximum total time to complete a send |
| `request.timeout.ms` | Wait time for a request response |
| `max.block.ms` | Wait limit for synchronous APIs waiting on metadata or buffers |
| `buffer.memory` | Buffer capacity holding records waiting to be sent |
| `batch.size` | Target batch size per partition |
| `linger.ms` | Wait time for additional records to form a batch |
| `compression.type` | Batch compression mechanism |

Do not increase `buffer.memory` or thread counts indefinitely when brokers fall behind. Cap pending requests and monitor send latency, buffer availability, and timeout errors.

For producers requiring durability, consider `acks=all` and idempotence. Idempotence settings must align with `retries`, `acks`, and in-flight requests per connection as required by your Kafka client version. Modern clients automatically enforce some compatible defaults when idempotence is enabled, but always verify the effective configuration.

## 11. Common pitfalls when managing a shared producer

- **Creating a producer per request:** increases connections, threads, buffers, and startup overhead.
- **Closing the producer after each send:** breaks other requests using the shared instance and violates lifecycle management.
- **Assuming every object invoked by the producer is thread-safe:** custom serializers, partitioners, interceptors, and service state must be verified separately.
- **Blocking in callbacks:** stalls the sender I/O thread and degrades other requests.
- **Calling `future.get()` right after every `send`:** serializes an asynchronous pipeline and reduces concurrency.
- **Not bounding input rate:** producer buffers fill when ingestion outpaces sending, causing `send` to block up to `max.block.ms`.
- **Using one producer for concurrent transactions:** corrupts transaction state; manage transactions per thread or use framework-provided producers.
- **Sharing transactional IDs across instances:** causes producer fencing.
- **Relying on thread start order to infer record order:** thread scheduling can invoke `send` in a different order.
- **Not waiting for pending sends during shutdown:** buffered records may not finish as expected.

## 12. Checklist for shared producer design

Before deploying, verify:

| Question | Approach |
|---|---|
| Where is the producer created? | Created once in the application lifecycle or managed by `ProducerFactory` |
| Is the instance shared across threads? | `KafkaProducer`/`KafkaTemplate` can be shared |
| Does the publisher service hold per-request mutable state? | Move state to local variables or use appropriate concurrent structures |
| Are serializers/partitioners/interceptors thread-safe? | Use stateless implementations or protect mutable state |
| Do callbacks perform heavy work? | Offload to a separate executor with bounded queues |
| Is send rate controlled? | Apply backpressure, cap tasks, and monitor buffers |
| Is shutdown ordered properly? | Stop accepting new work, wait for sends to complete, then close the producer |
| Are transactions used? | One open transaction per transactional producer; manage producers per thread |
| Do multiple instances have unique transactional IDs? | Configure non-overlapping prefixes/IDs across concurrent instances |
| Is key-based ordering required? | Coordinate event publishing order and use stable keys |

## 13. Conclusion

`KafkaProducer` is designed to be thread-safe and should generally be created once and shared across multiple threads. The producer manages buffers, batches, and a background sender thread, so sharing one instance lowers connection overhead and improves batching. In Spring Kafka, `KafkaTemplate` can likewise be injected into singleton services and used concurrently.

What requires active management are the lifecycle, callbacks, and custom components. Never close the producer while requests are still using it, never block the sender thread inside callbacks, and never assume custom serializers, partitioners, or service state are automatically thread-safe. For transactions, each transactional producer may hold only one active transaction at a time; Spring Kafka manages transactional producers per thread context through `ProducerFactory` and the transaction manager.

Good shared producer design combines an application-scoped instance, controlled asynchronous sending, appropriate idempotence, backpressure, and a clear shutdown procedure. With these in place, applications can publish events concurrently from multiple threads while maintaining error visibility and business consistency.
