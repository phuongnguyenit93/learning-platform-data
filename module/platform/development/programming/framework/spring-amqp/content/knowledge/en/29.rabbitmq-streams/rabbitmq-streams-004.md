# Declaring a Stream with QueueBuilder or StreamAdmin Based on Connection Type

## 1. The Problem: One RabbitMQ Stream, Two Declaration Paths

In the **RabbitMQ Streams** chapter of the **SPRING_AMQP** module, we integrate RabbitMQ using `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, and mechanisms for confirmation, retries, dead-lettering, and monitoring. When an application moves from standard work queues to **streams**, the first question is: **what creates the stream on the broker, and which connection carries that declaration?**

Spring AMQP supports two primary options:

- **`QueueBuilder.durable(name).stream()` + `RabbitAdmin`:** declares a `stream`-type queue over **AMQP 0-9-1**. Appropriate when the application opens an AMQP connection (e.g., `RabbitTemplate`, `SimpleMessageListenerContainer`, `DirectMessageListenerContainer`).
- **`StreamAdmin` + `com.rabbitmq.stream.Environment`:** declares via the **RabbitMQ Stream protocol**. Appropriate when the application uses only `RabbitStreamTemplate`/`StreamListenerContainer`, opens no traditional AMQP connection, or needs native client stream options.

**Both create the same stream resource in RabbitMQ**, yet the two initialization paths differ in **protocol, dependencies, and when admin declaration runs**. Choosing the wrong one can leave your application starting up cleanly while the stream does not yet exist, or leave producers/listeners unable to find the stream they need.

> **Quick rule:** Active AMQP flow and `RabbitAdmin` → use `QueueBuilder.stream()`. Using only the native Stream client or needing advanced stream configuration → use `StreamAdmin`. When using both, designate **a single owner of configuration** to avoid overlapping declarations.

## 2. What Is a RabbitMQ Stream?

A RabbitMQ Stream is an **append-only log**: publishers append messages sequentially to the log; consumers read by **offset**, starting from a saved position or re-reading a historical range still retained by policy. A consumer reading a message **does not delete** it from the stream, unlike typical classic/quorum work queues.

This fits workloads such as:

- Recording domain events, audit logs, and event streaming.
- Multiple independent consumer groups reading the same history.
- Reprocessing after business-logic changes.
- High throughput with data retained by age or size.

Streams are **not** the default choice for every queue: single-execution task processing with queue-style retries/DLQ may still fit **quorum queues** or classic queues better depending on requirements.

| Property | Standard work queue | RabbitMQ Stream |
| --- | --- | --- |
| Storage | Message queue; ACKs normally let the broker drop messages from the queue | Append-only log; data is kept until retention deletes older segments |
| Progress tracking | Consumer acknowledgment / delivery state | Offset or stream consumer tracking; readers can replay |
| Multiple independent groups reading history | Requires designing additional exchanges/queues | Can read the same stream from independent offsets |
| Capacity limits | TTL, queue length, related policies | `max-age`, `max-length-bytes`, segment size |
| Protocol | Typically AMQP 0-9-1 on port 5672 | Accessible over AMQP 0-9-1 or native Stream protocol typically on port 5552 |

When declared over AMQP, a stream is still a **queue of type `stream`** and can bind to exchanges. That does not give it `classic` queue semantics simply because both use Spring's `Queue` class.

## 3. Choosing the Admin by Connection Type: Decision Diagram

```mermaid
flowchart TD
    A["Application needs to declare a RabbitMQ Stream"] --> B{"Does the app have an AMQP 0-9-1 connection<br/>where RabbitAdmin will run?"}
    B -->|Yes| C["QueueBuilder.durable(...).stream()<br/>+ RabbitAdmin"]
    B -->|No| D{"Is there a native Stream client<br/>Environment?"}
    D -->|Yes| E["StreamAdmin(Environment, callback)"]
    D -->|No| F["Add Environment configuration<br/>or use separate provisioning"]
    C --> G["RabbitMQ stream resource"]
    E --> G
    G --> H["Publisher / consumer<br/>via AMQP or Stream protocol"]
```

Comparison table:

| Criterion | `QueueBuilder.stream()` + `RabbitAdmin` | `StreamAdmin` |
| --- | --- | --- |
| Declaration protocol | AMQP 0-9-1 via `ConnectionFactory` | Native RabbitMQ Stream protocol via `Environment` |
| Client/factory | `CachingConnectionFactory`/`RabbitAdmin` | `com.rabbitmq.stream.Environment`/`StreamAdmin` |
| Common ports | `5672` (AMQP), `5671` for TLS | `5552` (Stream), `5551` for TLS |
| When created | `RabbitAdmin` scans declarables when an **AMQP connection opens** and declaration is enabled | `StreamAdmin` implements `SmartLifecycle` and runs its callback during lifecycle startup |
| Basic configuration | `QueueBuilder.durable(name).stream().build()` | `creator.stream(name).create()` |
| Advanced configuration | AMQP queue arguments, exchange bindings, and AMQP declarables | `StreamCreator` API: `maxAge`, `maxLengthBytes`, `maxSegmentSizeBytes`, and other stream options |
| Ideal scenario | Mixed AMQP + stream app; `RabbitAdmin` already present | App with only `RabbitStreamTemplate`/`StreamListenerContainer`, or managing via Stream protocol |
| Common pitfall | No AMQP connection opens → admin never triggers | Missing native `Environment`, disabled Stream plugin/port, topology discovery errors |

### Version Milestones

- Spring AMQP **2.4** introduced initial support for the RabbitMQ Stream Java client and added `QueueBuilder.stream()`.
- The `StreamAdmin` class (`org.springframework.rabbit.stream.support` package) was introduced in **Spring AMQP 2.4.13**. Projects on 2.4.0–2.4.12 cannot use examples featuring this class as-is.
- To use the native Stream client in Spring AMQP, add the **`org.springframework.amqp:spring-rabbit-stream`** dependency aligned with the Spring AMQP version managed by your project. The RabbitMQ Java Stream client comes as a transitive dependency of this integration.
- Inspect your actual dependency tree before copying code; Spring Boot may manage versions via its BOM. Starter names and auto-configuration can differ across Spring Boot generations.

## 4. RabbitMQ Prerequisites Before Declaring

Either way, RabbitMQ must support the **stream queue type**. If using the native Stream protocol, the broker must enable the **RabbitMQ Stream plugin** and expose the Stream listener.

Example in a development environment:

```bash
rabbitmq-plugins enable rabbitmq_stream
```

Regarding ports:

| Resource | Typical default port | When needed |
| --- | ---: | --- |
| AMQP 0-9-1 | 5672 | `RabbitTemplate`, `RabbitAdmin`, `QueueBuilder` over AMQP |
| AMQP TLS | 5671 | AMQP over TLS if the broker enables a TLS listener |
| Native Stream protocol | 5552 | `Environment`, `StreamAdmin`, `RabbitStreamTemplate` |
| Native Stream TLS | 5551 | Stream protocol over TLS if the broker enables a TLS listener |
| RabbitMQ Management | 15672 | Management UI; not an AMQP/Stream protocol port |

**Never point `Environment` at 5672** or `CachingConnectionFactory` at 5552. Those are two different wire protocols. Enabling the Stream plugin enables the native protocol; declaring a stream queue type over AMQP depends on your broker version's stream queue support.

Access permissions also matter: the user/vhost must have permission to declare queues/streams, and the native Stream client must be able to reach the nodes advertised in broker metadata. In containers/Kubernetes, publishing port 5552 for only one node without resolving other nodes' advertised addresses can cause native producers/consumers to fail after leader/replica discovery.

## 5. Option A: QueueBuilder.stream() and RabbitAdmin over AMQP

### 5.1. Declaring a Stream with a Queue Bean

When the app already uses an AMQP connection, declaring a `stream`-type queue is concise:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AmqpStreamDeclaration {

    @Bean
    Queue auditEventsStream() {
        return QueueBuilder.durable("audit.events.stream")
                .stream()
                .build();
    }
}
```

`QueueBuilder.stream()` adds the queue argument equivalent to **`x-queue-type=stream`**. Providing a `Queue` bean in Spring is a **declaration definition**; the bean itself neither opens a connection nor sends `queue.declare` to the broker.

For the broker to actually create the stream, an **active `RabbitAdmin`** wired to an AMQP `ConnectionFactory` is required. In Spring Boot apps with `spring-boot-starter-amqp` (on Boot generations supporting that starter), `AmqpAdmin` is typically auto-configured when auto-configuration conditions match. When configuring Spring AMQP manually, you can define:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.context.annotation.Bean;

@Bean
RabbitAdmin rabbitAdmin(ConnectionFactory amqpConnectionFactory) {
    return new RabbitAdmin(amqpConnectionFactory);
}
```

**Crucial point:** `RabbitAdmin` declares `Queue`, `Exchange`, and `Binding` beans when an **AMQP connection is opened** (per admin configuration). If the application **uses only the native Stream protocol** and nothing opens an AMQP connection, simply adding `QueueBuilder.stream()` may never create the resource on the broker. That is precisely why Spring AMQP recommends `StreamAdmin` for stream-only apps.

### 5.2. Binding the Stream to an Exchange and Routing Key

Because a stream is still a RabbitMQ queue type, it can be bound to an exchange over AMQP:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AuditStreamTopology {

    @Bean
    DirectExchange auditExchange() {
        return new DirectExchange("audit.x", true, false);
    }

    @Bean
    Queue auditStream() {
        return QueueBuilder.durable("audit.events.stream")
                .stream()
                .build();
    }

    @Bean
    Binding auditBinding(
            @Qualifier("auditStream") Queue auditStream,
            @Qualifier("auditExchange") DirectExchange exchange) {
        return BindingBuilder.bind(auditStream)
                .to(exchange)
                .with("audit.created");
    }
}
```

This is a **complete replacement configuration** for the Queue-only snippet in section 5.1; within one application, define **only one bean owning `audit.events.stream`** (do not activate both duplicate declarations).

An AMQP publisher can then send through the exchange:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class AuditAmqpPublisher {

    private final RabbitTemplate rabbitTemplate;

    public AuditAmqpPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String eventJson) {
        rabbitTemplate.convertAndSend(
                "audit.x",
                "audit.created",
                eventJson
        );
    }
}
```

`RabbitTemplate` uses AMQP to send to the exchange; the stream receives the message via the binding. **Offset-based replay** and efficient consumer management with the native Stream client must be configured separately, rather than inferred from a traditional queue-style `@RabbitListener`.

### 5.3. Configuring Retention at Declaration Time with QueueBuilder

A stream is a log governed by retention policies, so set size/time limits to avoid filling disk:

```java
@Bean
Queue auditStreamWithRetention() {
    return QueueBuilder.durable("audit.events.stream")
            .stream()
            .withArgument("x-max-age", "24h")
            .withArgument("x-max-length-bytes", 2L * 1024 * 1024 * 1024)
            .withArgument("x-stream-max-segment-size-bytes", 128L * 1024 * 1024)
            .build();
}
```

Parameters:

- `x-max-age`: maximum data retention age using RabbitMQ-supported duration syntax, e.g., `24h`.
- `x-max-length-bytes`: total stream size cap in bytes.
- `x-stream-max-segment-size-bytes`: segment file size, affecting when and how granularly older data is purged.

**Use this bean in 5.3 instead of `auditStream()` in 5.2**—never register two beans declaring the same stream name with differing arguments. Stream retention deletes by **segment**, so age/size caps are not enforced strictly to the single message or byte; the broker can temporarily hold more until segment rollover.

Specifically:

- **`QueueBuilder.maxLength(...)`** specifies message count under traditional queue semantics; **do not use** it as a substitute for stream byte retention. For streams, explicitly set `x-max-length-bytes` when capping by bytes.
- `x-queue-type=stream` is fixed at declaration time; you cannot turn an existing classic/quorum queue into a stream by editing a bean and restarting.
- Changing immutable or incompatible arguments on an existing queue can cause the broker to return **`PRECONDITION_FAILED`** due to inequivalent declaration arguments. Plan migrations properly and manage mutable retention settings via broker policies where policies support them.

## 6. Option B: StreamAdmin and Environment over Native Stream Protocol

When an application only publishes/consumes using `RabbitStreamTemplate` and `StreamListenerContainer`, declare directly with `StreamAdmin` rather than waiting for an AMQP connection to open.

### 6.1. Creating a Native Environment

`Environment` is the entry point for the RabbitMQ Stream Java client, managing connections, stream metadata, producers, and consumers. An application typically uses one `Environment` per cluster and closes it on shutdown.

Spring Bean example for a practice environment (requires a compatible `spring-rabbit-stream` dependency):

```java
import com.rabbitmq.stream.Environment;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class NativeStreamConnectionConfig {

    @Bean(destroyMethod = "close")
    Environment streamEnvironment() {
        return Environment.builder()
                .host("localhost")
                .port(5552)
                .username("guest")
                .password("guest")
                .virtualHost("/")
                .build();
    }
}
```

`guest/guest` is used here **strictly for local illustration**; RabbitMQ restricts remote logins with the `guest` account by default. Production deployments need dedicated users, secret management, TLS, and real node addresses.

If using a Spring Boot version with **Stream Environment auto-configuration**, leverage Boot's `Environment` bean and customize it via supported properties/beans instead of registering two competing beans manually. Check documentation for **your exact Boot version**, since starter names and Stream protocol properties can vary.

### 6.2. Declaring with StreamAdmin

This is the Spring AMQP–recommended pattern:

```java
import com.rabbitmq.stream.ByteCapacity;
import com.rabbitmq.stream.Environment;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.support.StreamAdmin;

@Configuration
public class NativeStreamDeclaration {

    @Bean
    StreamAdmin streamAdmin(Environment env) {
        return new StreamAdmin(env, creator -> {
            creator.stream("audit.events.stream")
                    .maxAge(Duration.ofHours(24))
                    .maxLengthBytes(ByteCapacity.GB(2))
                    .maxSegmentSizeBytes(ByteCapacity.MB(128))
                    .create();
        });
    }
}
```

Explanation:

- `new StreamAdmin(env, callback)` takes a configured `Environment` and a callback using `StreamCreator`.
- `creator.stream(name)` sets the stream resource name.
- `maxAge`, `maxLengthBytes`, and `maxSegmentSizeBytes` configure retention and segment size through the native API.
- `create()` asks RabbitMQ to create the stream; per the RabbitMQ Stream client, this operation is **idempotent when the name and configuration match the existing stream**.
- `StreamAdmin` implements `SmartLifecycle` and runs automatically during the Spring application lifecycle; you can adjust `autoStartup`/`phase` if you have specific startup ordering needs.

**Version milestone:** `StreamAdmin` was added in **Spring AMQP 2.4.13**. On 2.4 releases prior to that milestone, declare via native `Environment.streamCreator()` with manual lifecycle management or upgrade to a compatible version. Do not assume this class exists in every 2.4 release.

### 6.3. Creating a Stream Purely with the Native Client Without StreamAdmin

In an application already managing `Environment`'s lifecycle manually, you can invoke directly:

```java
environment.streamCreator()
        .stream("audit.events.stream")
        .maxAge(Duration.ofHours(24))
        .create();
```

However, this call on its own does not guarantee **proper timing** inside a Spring application. `StreamAdmin` integrates provisioning cleanly into the bean lifecycle and is generally easier to manage.

### 6.4. Native Producer and Listener to Verify Connectivity

Example configuring `RabbitStreamTemplate` to send directly to a stream without AMQP exchanges/bindings:

```java
import com.rabbitmq.stream.Environment;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;

@Configuration
class NativeStreamMessagingConfig {

    @Bean
    RabbitStreamTemplate auditStreamTemplate(Environment env) {
        return new RabbitStreamTemplate(env, "audit.events.stream");
    }
}
```

Publisher service:

```java
import java.util.concurrent.CompletableFuture;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;
import org.springframework.stereotype.Service;

@Service
class AuditStreamPublisher {
    private final RabbitStreamTemplate template;

    AuditStreamPublisher(RabbitStreamTemplate template) {
        this.template = template;
    }

    CompletableFuture<Boolean> publish(String eventJson) {
        return template.convertAndSend(eventJson);
    }
}
```

`convertAndSend` returns a `CompletableFuture<Boolean>` so the app can track native publish outcomes. **Never assume calling the method means business state is committed**: handle failed futures and retry with a stable message/event ID when needed.

Listener:

```java
import com.rabbitmq.stream.Environment;
import org.springframework.amqp.rabbit.listener.RabbitListenerContainerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.config.StreamRabbitListenerContainerFactory;
import org.springframework.rabbit.stream.listener.StreamListenerContainer;

@Configuration
class NativeStreamListenerConfig {

    @Bean("nativeStreamListenerFactory")
    RabbitListenerContainerFactory<StreamListenerContainer> nativeFactory(
            Environment env) {
        return new StreamRabbitListenerContainerFactory(env);
    }
}
```

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class AuditStreamConsumer {

    @RabbitListener(
            queues = "audit.events.stream",
            containerFactory = "nativeStreamListenerFactory")
    public void onEvent(String payload) {
        // Business logic: validate, persist, deduplicate if needed.
        System.out.println("Event: " + payload);
    }
}
```

**Important constraint of Stream listeners:** `StreamRabbitListenerContainerFactory` uses the native client's `Environment`. Do not carry over `SimpleRabbitListenerContainerFactory` expectations such as prefetch, ACK/requeue, or `@RabbitListener` `concurrency` to a stream container without checking the documentation for your version. Streams have their own **offsets, tracking, and replay**, and annotation attributes are more limited than on traditional AMQP containers.

This example only verifies **declaration and connectivity**; real applications must design starting read positions (`first`/`next`/`last`/saved offset), tracking, idempotency, error handling, and consumer observability.

## 7. Do You Need Both Declaration Forms Together?

**Normally no.** Designate a single **provisioning owner** per stream.

For example, suppose an app defines both:

```java
@Bean
Queue auditStream() {
    return QueueBuilder.durable("audit.events.stream")
            .stream()
            .withArgument("x-max-age", "12h")
            .build();
}
```

and:

```java
@Bean
StreamAdmin streamAdmin(Environment env) {
    return new StreamAdmin(env, creator ->
            creator.stream("audit.events.stream")
                    .maxAge(Duration.ofHours(24))
                    .create());
}
```

The two beans declare **two different retentions for the same stream**. Once one side creates the stream, the other side can fail with an incompatible declaration error. Pick **one single configuration**, or separate ownership—for example, infrastructure provisions the stream while the app only publishes/consumes.

### 7.1. Rules for Mixing Protocols Across Declaration, Publishing, and Consumption

| Declared with | Published with | Consumed with | Possible? | Key points to remember |
| --- | --- | --- | --- | --- |
| `QueueBuilder.stream()` / AMQP | `RabbitTemplate` / AMQP | Stream client / native | Yes | Stream already exists and port 5552 is ready; consumer uses offsets |
| `StreamAdmin` / native | `RabbitStreamTemplate` / native | Stream client / native | Yes | No AMQP connection needed just to create the stream |
| `StreamAdmin` / native | `RabbitTemplate` / AMQP to exchange | Stream client / native | Yes, if matching AMQP exchange/binding exists | `StreamAdmin` creates the stream but **does not create AMQP bindings** |
| `QueueBuilder.stream()` / AMQP | `RabbitStreamTemplate` / native | Stream client / native | Yes | Only when `RabbitAdmin` has run and actually declared the stream |
| `QueueBuilder.stream()` / AMQP with no AMQP connection | Native producer | Native consumer | Not guaranteed | The Spring Queue bean exists, but the stream may never be declared on the broker |

Do not confuse **“declaration path”** with **“messaging path”**: you can create a stream over AMQP and publish natively, or create it natively and publish over AMQP (with routing configured). Just ensure consistent naming, vhosts, permissions, and broker state.

## 8. Differences Between Queue Arguments and StreamCreator

| Purpose | AMQP / `QueueBuilder` | Native / `StreamCreator` |
| --- | --- | --- |
| Choose queue type | `.stream()` ⇒ `x-queue-type=stream` | `.stream("audit.events.stream").create()` |
| Retain max 24 hours | `.withArgument("x-max-age", "24h")` | `.maxAge(Duration.ofHours(24))` |
| Cap around 2 GiB | `.withArgument("x-max-length-bytes", 2147483648L)` | `.maxLengthBytes(ByteCapacity.GB(2))` |
| Segment ~128 MiB | `.withArgument("x-stream-max-segment-size-bytes", 134217728L)` | `.maxSegmentSizeBytes(ByteCapacity.MB(128))` |
| Extended options | `withArgument(key, value)` if supported by broker | Methods provided by RabbitMQ Stream Java client |
| Exchange binding | `BindingBuilder` + `RabbitAdmin` | Separate AMQP operation; `StreamAdmin` does not replace binding declarations |

**Unit note:** `ByteCapacity.GB(2)` expresses capacity using the native client API; when comparing against raw byte counts in AMQP, verify how the library computes units. Never assume “2 GB” and “2 GiB” are identical numbers without checking the conversion.

**Retention is not consumption confirmation:** offsets let consumers remember their read position, yet data older than retention can be deleted even if a consumer has not processed it yet. When long retention is required for business reasons, define RPO, consumer lag tolerances, publish rates, and storage budgets.

### 8.1. When the Name Already Exists with Another Queue Type

Suppose a `classic` queue named `audit.events.stream` already exists. Adding `.stream()` to config and restarting **will not upgrade that queue into a stream**. Queue type is fixed at creation; the broker will reject the redeclaration with `PRECONDITION_FAILED` or an equivalent error.

How to handle it:

1. Verify the existing queue type and any data inside it.
2. Create a new stream with a distinct name (e.g., `audit.events.v2.stream`).
3. Plan the cutover for publishers, consumers, routing, retention, and remaining backlog.
4. Shift traffic cleanly, validating data integrity and lag.
5. Delete the old resource only after verifying migration and archival policies.

Never delete a production queue/stream just to clear a declaration error, as that can permanently lose data.

## 9. Reliability When Streams Are Created and Used

### 9.1. At Startup

`RabbitAdmin` and `StreamAdmin` differ in lifecycle behavior:

- `RabbitAdmin` typically declares when an **AMQP connection opens**. In native-only apps, a `Queue` bean may exist without the broker ever creating the stream.
- `StreamAdmin` provisions via `Environment` and its callback during the Spring lifecycle. If the broker is unavailable, startup can raise exceptions depending on configuration and version. Never silently assume a native consumer auto-creates a missing stream in place of an admin.
- When deploying multiple replicas concurrently, verify idempotency and race behavior when instances declare **identical configs**. If instances specify differing retention values, startup errors are hard to avoid.

In production, some teams **separate provisioning from application startup** (infrastructure as code, deployment jobs, RabbitMQ definitions), leaving applications to merely verify the stream exists. That prevents old and new app versions from racing over topology definitions.

### 9.2. During Publishing and Consuming

- **Publisher confirms** (AMQP) or native publish results reflect broker/client publish status; they **do not** prove the consumer has applied business logic.
- **Offset/stream consumer tracking** lets consumers persist and replay read positions. Storing an offset and committing to a DB **do not automatically form a distributed transaction**: crashing after DB commit but before storing the offset can reprocess the same event.
- Use **`eventId`/business key + idempotent consumers** for critical workflows. For example, commit an inbox/unique-constraint row in the same DB transaction as the business update to prevent duplicate effects.
- **Retry/DLQ** on AMQP work queues and **replay/offsets** on streams have different semantics. Do not assume classic queue `basicNack(requeue=true)` or dead-letter routing applies to a native stream consumer.
- **Retention** bounds log storage; if a consumer falls behind segment deletion speed, needed history may disappear. Monitor offset lag and the oldest retained offset.

### 9.3. Multi-Node Brokers and Clusters

The native Stream client connects to the **stream leader/replica** advertised in metadata; client `Environment` tries entry addresses and follows node hints from the broker. In Docker, Kubernetes, or behind load balancers, ensure **broker-advertised addresses** are reachable from client hosts or configure an appropriate address resolver.

Exposing port 5552 on multiple nodes **does not automatically replicate data** nor guarantee quorum availability after node loss. Account for stream type, replica count, node placement, and disk capacity.

## 10. Verifying Both Approaches

### 10.1. Verifying Option A (AMQP + RabbitAdmin)

1. Start a broker supporting stream queues; configure AMQP at `localhost:5672`.
2. Run an app with `QueueBuilder.durable("audit.events.stream").stream()` and `RabbitAdmin`.
3. **Ensure an AMQP connection actually opens**—for instance, start `RabbitTemplate` or an AMQP listener; running only a native client will not trigger `RabbitAdmin`.
4. Use RabbitMQ Management or CLI to verify `audit.events.stream` shows **type = stream** with matching arguments.
5. Bind the stream to an exchange, send an event via `RabbitTemplate`, and confirm the stream receives it.
6. Bounce the AMQP connection and observe when `RabbitAdmin` re-declares per its lifecycle; do not assume readiness merely from having a `Queue` bean.

### 10.2. Verifying Option B (Native + StreamAdmin)

1. Enable the `rabbitmq_stream` plugin and native listener on port 5552; configure `Environment` with valid credentials/vhost.
2. Run an app **without opening an AMQP connection**, configured with `StreamAdmin` and `creator.stream(...).create()`.
3. Verify the stream appears on the broker with the right type and retention.
4. Publish an event via `RabbitStreamTemplate` and consume it via `StreamRabbitListenerContainerFactory`.
5. Test offsets: re-read from an explicit position, restart the consumer, and observe tracking (when configured).
6. Block the native port or stop the leader node in a test environment; observe connection/discovery/recovery and publish error handling.

**Do not run both verification tests simultaneously against the same stream name with differing retention.** Use separate test stream names or identical settings to draw accurate conclusions.

### 10.3. Symptom Matrix

| Symptom | Common cause | How to check |
| --- | --- | --- |
| `Queue` bean exists, stream missing on broker | `RabbitAdmin` never ran because no AMQP connection opened | Inspect connection/declaration lifecycle; use `StreamAdmin` if stream-only |
| `StreamAdmin` cannot connect | Native plugin disabled, wrong port 5552, TLS, username/vhost | Check Stream listener, logs, network policy, and credentials |
| Queue type inequivalent error | Queue with same name already exists as classic/quorum | Check existing queue type; migrate to a new name |
| Retention differs from expected | Two admins have different settings or segments haven't rolled over | Inspect arguments/policies and segment size/age |
| `RabbitStreamTemplate` send fails | Stream not created, wrong name/vhost, or leader metadata unreachable | Verify create lifecycle, topology, and networking |
| `RabbitTemplate` sends, stream stays empty | Missing exchange/binding or wrong routing key | Inspect AMQP topology and publisher returns |
| Native consumer does not read from start | Default offset is not the intended starting offset | Configure offset and tracking at consumer creation |
| Consumer re-reads old events on restart | Offset wasn't stored before crash | Enforce idempotency and review offset tracking strategy |
| Errors across two instances on deploy | Conflicting declarations or parallel startup with mismatched policies | Assign a single provisioning owner |

## 11. Project Selection Checklist

1. **Distinguish connection paths:** AMQP 0-9-1 via `ConnectionFactory`/`RabbitAdmin`, or Stream protocol via `Environment`?
2. If the app **actively opens an AMQP connection**, choose `QueueBuilder.durable(...).stream()` with `RabbitAdmin` to leverage Spring AMQP declarables and bindings.
3. If the app **uses only native Stream components**, choose `StreamAdmin` (Spring AMQP **2.4.13+**) with `Environment` so provisioning does not depend on an AMQP connection.
4. Ensure RabbitMQ supports stream queues, has the Stream plugin enabled, and exposes the native port when using the native protocol.
5. Designate **one configuration owner** per stream; never define two beans for the same name with conflicting retention.
6. Set retention (`maxAge`, `maxLengthBytes`, segment size) for capacity and replay needs; monitor offset lag, disk usage, and segment count.
7. If publishing via `RabbitTemplate` through an exchange, declare the **binding** explicitly; `StreamAdmin` does not create AMQP exchanges/bindings.
8. Remember queue type is immutable; moving from classic/quorum to stream requires **migration**, not in-place conversion.
9. Define where consumers start reading, how offsets are stored, and how replay, confirmations, and idempotency work.
10. Verify broker state on startup and test failover, publisher failures, offset recovery, and retention purging.

**Conclusion:** Both `QueueBuilder.stream()` and `StreamAdmin` create RabbitMQ Streams, but **they do not share the same declaration path**. `QueueBuilder` relies on `RabbitAdmin` and an active AMQP connection; `StreamAdmin` speaks directly through `Environment`/Stream protocol, fitting stream-only apps and rich stream configuration. Choosing the right mechanism for your connection model ensures streams provision reliably, producers and consumers connect cleanly, and asynchronous processing remains observable, recoverable, and safely replayable.

## References

- [Spring AMQP — Using the RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html): `QueueBuilder.stream()`, `RabbitAdmin`, `StreamAdmin`, and native Stream templates/listeners.
- [Spring AMQP — QueueBuilder API](https://docs.spring.io/spring-amqp/docs/3.1.x/api/org/springframework/amqp/core/QueueBuilder.html): `stream()` method (since 2.4) and queue arguments.
- [Spring AMQP — StreamAdmin API](https://docs.spring.io/spring-amqp/docs/3.1.x/api/org/springframework/rabbit/stream/support/StreamAdmin.html): constructor, `SmartLifecycle`, and 2.4.13 milestone.
- [RabbitMQ — Streams and Superstreams](https://www.rabbitmq.com/docs/streams): `stream` queue type, `x-max-age`, `x-max-length-bytes`, retention, and AMQP access.
- [RabbitMQ — Stream Plugin](https://www.rabbitmq.com/docs/stream): native protocol listener, port 5552, and enabling the plugin.
- [RabbitMQ Stream Java Client — Reference](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/): `Environment`, `StreamCreator`, retention, creation semantics, and offset tracking.
