# RabbitListenerConfigurer and Programmatic Endpoint Registration

## 1. Why Register Listeners Programmatically?

In most **SPRING_AMQP** projects, you only need to declare a message-handling method:

```java
@RabbitListener(queues = "orders.created.q")
public void onOrderCreated(String orderId) {
    orderService.process(orderId);
}
```

Spring AMQP scans annotations, creates a **listener endpoint**, uses a **listener container factory** to build the container, and begins consuming messages from the queue. This works well when the number of listeners, queues, and handler methods is known at compile time.

Sometimes, however, an application needs **programmatic endpoint registration**:

- A library creates consumers without forcing callers to place `@RabbitListener` on individual methods.
- The list of endpoints is assembled at application startup from validated configuration.
- Each module provides a raw AMQP `Message` callback and wants to share the container infrastructure.
- A multi-tenant application needs to toggle per-tenant listeners at runtime.
- A centralized hook needs to choose the listener container factory or configure the message-handler method factory.

Spring AMQP provides **`RabbitListenerConfigurer`** and **`RabbitListenerEndpointRegistrar`** to register endpoints during listener setup, and **`RabbitListenerEndpointRegistry`** to look up, manage, or register containers while the application is running.

This lesson belongs to the **Declarative Listeners** chapter and aims to clarify how Spring creates listeners from configuration rather than solely via annotations. The examples tie together `RabbitTemplate`, exchanges, queues, bindings, and acknowledgements while also addressing retries, dead-lettering, transactions, idempotency, and observability for reliable asynchronous flows.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish the roles of `RabbitListenerConfigurer`, `RabbitListenerEndpointRegistrar`, `SimpleRabbitListenerEndpoint`, the listener container factory, and `RabbitListenerEndpointRegistry`.
2. Register a listener without `@RabbitListener` via `configureRabbitListeners(...)`.
3. Use an endpoint ID to query, stop, and restart a listener container.
4. Distinguish **startup-time registration** from **dynamic runtime registration after startup**.
5. Identify risks of duplicate IDs, missing queues, competing consumers, mis-timed startup, and throwing callbacks.
6. Decide when to use `@RabbitListener` vs. registrar/registry without overcomplicating the system.

## 2. Five Components and Responsibility Boundaries

```mermaid
flowchart TD
    C["RabbitListenerConfigurer<br/>configureRabbitListeners"] --> R["RabbitListenerEndpointRegistrar<br/>collects registrations"]
    R --> E["RabbitListenerEndpoint<br/>id, queues, callback"]
    F["RabbitListenerContainerFactory<br/>configures container"] --> G["RabbitListenerEndpointRegistry"]
    E --> G
    G --> L["MessageListenerContainer<br/>connects and consumes"]
    L --> Q["RabbitMQ Queue"]
    L --> H["MessageListener or<br/>handler method"]
```

| Component | Primary Function | Handles Business Messages Directly? |
| --- | --- | --- |
| `RabbitListenerConfigurer` | Hook to configure the listener mechanism and register endpoints during infrastructure init | No |
| `RabbitListenerEndpointRegistrar` | Accepts `registerEndpoint(...)` and forwards endpoints to the appropriate registry/factory | No |
| `RabbitListenerEndpoint` | Describes a listener: ID, queues, and callback/target method | Does not run on its own |
| `RabbitListenerContainerFactory` | Creates/configures the listener container for an endpoint | Does not handle business logic |
| `RabbitListenerEndpointRegistry` | Manages containers created by listener endpoint infrastructure, looks up by ID, manages lifecycle | Does not process message bodies directly |
| `MessageListenerContainer` | Opens consumers, receives deliveries, invokes callbacks; manages concurrency, prefetch, ACK/errors | Performs execution mechanics |
| `MessageListener` / handler method | Executes business message processing | Yes |

**Key point:** registering a `SimpleRabbitListenerEndpoint` only **declares how to consume**; the container is created and run by the infrastructure. If the queue does not exist, there is no connection, or the container has not started, the callback will not receive messages.

Common classes and packages:

```java
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.annotation.RabbitListenerConfigurer;
import org.springframework.amqp.rabbit.config.RabbitListenerEndpointRegistrar;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerEndpoint;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
```

Similar names, different roles: **registrar** is used while declaring endpoints; **registry** manages registered containers. Never use the two terms interchangeably.

## 3. Initialization Flow When Using `@RabbitListener`

Before registering endpoints yourself, see how Spring handles annotations:

```mermaid
sequenceDiagram
    participant B as Spring Boot Context
    participant A as RabbitListener Annotation Infrastructure
    participant R as Endpoint Registrar
    participant G as Endpoint Registry
    participant F as Container Factory
    participant M as RabbitMQ
    B->>A: Initialize beans with @RabbitListener
    A->>R: Create endpoints from annotations
    A->>A: Invoke RabbitListenerConfigurer
    A->>R: Add programmatic endpoints
    R->>G: Register endpoints
    G->>F: Create listener container
    F-->>G: Configured container
    G->>M: Container starts and consumes queue
```

`@EnableRabbit` activates `@RabbitListener`/endpoint processing in Spring configuration. Spring Boot provides auto-configuration supporting listener infrastructure in standard setups; this example includes `@EnableRabbit` explicitly so learners see what activates it.

From here, there are **two ways to create endpoints**:

- **Annotation-driven:** the framework detects `@RabbitListener` and builds the endpoint.
- **Programmatic:** your code creates the endpoint and calls `registrar.registerEndpoint(...)`.

Both paths use the same listener container infrastructure and registry. The difference lies in the **source of endpoint declarations**.

You do not need to manually open a RabbitMQ `Channel` or call `basicConsume` just to build a programmatic endpoint. The container still manages connections, error handling, and ACKs.

## 4. `RabbitListenerConfigurer`: Standard Startup Extension Point

### 4.1. Interface Contract

`RabbitListenerConfigurer` is a Spring callback interface with one method:

```java
void configureRabbitListeners(RabbitListenerEndpointRegistrar registrar);
```

Implement the interface on a Spring bean, typically `@Configuration`:

```java
@Configuration
@EnableRabbit
public class ProgrammaticListeners
        implements RabbitListenerConfigurer {

    @Override
    public void configureRabbitListeners(
            RabbitListenerEndpointRegistrar registrar) {
        // Create endpoint and call registrar.registerEndpoint(...).
    }
}
```

The infrastructure calls this method while preparing listener endpoints. You **should not call** `configureRabbitListeners(...)` yourself, nor keep the registrar around to add/remove listeners indefinitely after startup.

### 4.2. `SimpleRabbitListenerEndpoint`: Endpoint from a Raw `MessageListener`

When you want to register a callback accepting `org.springframework.amqp.core.Message` directly, use:

```java
SimpleRabbitListenerEndpoint endpoint =
        new SimpleRabbitListenerEndpoint();

endpoint.setId("orders-processor-v1");
endpoint.setQueueNames("orders.process.q");

endpoint.setMessageListener(message -> {
    byte[] body = message.getBody();
    // Process body and MessageProperties here.
});

registrar.registerEndpoint(endpoint);
```

Key APIs:

| API | Meaning |
| --- | --- |
| `setId(...)` | Unique ID in the registry; used to look up and start/stop the container |
| `setQueueNames(...)` | Queue names already declared on the broker or provisioned separately |
| `setMessageListener(...)` | Raw message callback; typically a `MessageListener` |
| `registerEndpoint(endpoint)` | Registers using the default listener container factory |
| `registerEndpoint(endpoint, factory)` | Registers with an explicitly specified factory |

**`setId` is the listener endpoint ID, not the RabbitMQ queue name.** One queue can have multiple competing consumers, yet each endpoint in the registry must have a **unique ID** to avoid management conflicts.

### 4.3. Registrar and Default Factory

When calling:

```java
registrar.registerEndpoint(endpoint);
```

Spring requires a default listener container factory. In a Spring Boot AMQP application with listener type **simple**, the default factory normally has bean name `rabbitListenerContainerFactory` and type `SimpleRabbitListenerContainerFactory`.

When using a custom factory, register it explicitly:

```java
registrar.registerEndpoint(endpoint, customFactory);
```

Or configure the default container factory on the registrar according to your version's API.

If an application only has `RabbitTemplate` and lacks listener infrastructure or an appropriate container factory, creating an endpoint object **is not enough** to start a consumer. You must declare/auto-configure the factory and enable listener annotation infrastructure.

## 5. Hands-On Lab: Two Ways to Register Endpoints in One Application

We design:

- **One direct exchange:** `demo.jobs.exchange`.
- **Queue started via `RabbitListenerConfigurer`:** `demo.jobs.configured.q`.
- **Queue whose consumer registers at runtime:** `demo.jobs.runtime.q`.
- **One dead-letter exchange/queue:** `demo.jobs.dlx` → `demo.jobs.dead.q`.
- **One shared business handler** processing two distinct routing keys.
- A `RabbitTemplate` producer sending both valid and failing messages to verify lifecycle, ACKs, and the DLQ.

```mermaid
flowchart LR
    P["RabbitTemplate"] --> X["demo.jobs.exchange"]
    X -->|"jobs.configured"| Q1["demo.jobs.configured.q"]
    X -->|"jobs.runtime"| Q2["demo.jobs.runtime.q"]
    Q1 --> C1["EndpointRegistrar<br/>startup listener"]
    Q2 --> C2["EndpointRegistry<br/>runtime listener"]
    C1 --> H["JobProcessor"]
    C2 --> H
    Q1 -.->|"reject"| D["demo.jobs.dlx"]
    Q2 -.->|"reject"| D
    D --> DLQ["demo.jobs.dead.q"]
```

**Separate queues for clear comparison:** if both consumers read the same queue, they would act as competing consumers and **would not** both receive every message. Each queue in this lab receives messages via its own routing key.

### 5.1. Preparing RabbitMQ and Dependencies

Requires Java 17+, Spring Boot with AMQP auto-configuration, Maven Wrapper or Maven, and RabbitMQ.

You can run RabbitMQ locally:

```bash
docker run -d --name rabbitmq-endpoint-lab \
  -p 5672:5672 -p 15672:15672 rabbitmq:4-management
```

If ports `5672`/`15672` are already bound by another broker, use your existing broker or change the port mapping; do not run two brokers on the same ports.

Management UI: `http://localhost:15672`. Default `guest/guest` credentials are only for a local lab broker—never use them in production.

`pom.xml` dependency in the Spring Boot project:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

The examples below do not need Spring Web; the listener container and `ApplicationRunner` are enough to run the demo.

### 5.2. Configuring `application.yml`

Create `src/main/resources/application.yml`:

```yaml
spring:
  application:
    name: programmatic-rabbit-listeners
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        concurrency: 1
        prefetch: 10
        default-requeue-rejected: false
```

Meaning:

- `type: simple` selects the simple listener container factory in Spring Boot.
- `acknowledge-mode: auto`: container ACKs **after the callback succeeds**.
- `concurrency: 1`, `prefetch: 10`: example setup with one consumer and capped unacked deliveries per QoS.
- `default-requeue-rejected: false`: when the listener throws an exception, the container rejects without requeuing so messages can enter the DLQ.

**Warning:** setting `default-requeue-rejected=false` **without a target DLX/queue** can drop failed messages. In real systems, classify transient errors and apply bounded retries with backoff before dead-lettering when appropriate.

### 5.3. Project Structure

```text
src/main/java/com/example/endpointdemo/
  EndpointDemoApplication.java
  JobTopology.java
  JobProcessor.java
  ConfiguredListenerRegistration.java
  RuntimeListenerManager.java
  DemoPublisher.java
```

All Java files in the example use `package com.example.endpointdemo`. Keep all classes under the root package of `@SpringBootApplication` so component scanning finds them.

### 5.4. Declaring Exchange, Queues, Bindings, and DLQ

Create `JobTopology.java`:

```java
package com.example.endpointdemo;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JobTopology {

    public static final String EXCHANGE = "demo.jobs.exchange";
    public static final String CONFIGURED_QUEUE = "demo.jobs.configured.q";
    public static final String RUNTIME_QUEUE = "demo.jobs.runtime.q";
    public static final String CONFIGURED_KEY = "jobs.configured";
    public static final String RUNTIME_KEY = "jobs.runtime";

    public static final String DEAD_EXCHANGE = "demo.jobs.dlx";
    public static final String DEAD_QUEUE = "demo.jobs.dead.q";
    public static final String DEAD_KEY = "jobs.failed";

    @Bean
    DirectExchange jobExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    DirectExchange deadExchange() {
        return new DirectExchange(DEAD_EXCHANGE);
    }

    @Bean
    Queue configuredQueue() {
        return QueueBuilder.durable(CONFIGURED_QUEUE)
                .deadLetterExchange(DEAD_EXCHANGE)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean
    Queue runtimeQueue() {
        return QueueBuilder.durable(RUNTIME_QUEUE)
                .deadLetterExchange(DEAD_EXCHANGE)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean
    Queue deadQueue() {
        return QueueBuilder.durable(DEAD_QUEUE).build();
    }

    @Bean
    Binding configuredBinding(
            @Qualifier("configuredQueue") Queue queue,
            @Qualifier("jobExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(CONFIGURED_KEY);
    }

    @Bean
    Binding runtimeBinding(
            @Qualifier("runtimeQueue") Queue queue,
            @Qualifier("jobExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(RUNTIME_KEY);
    }

    @Bean
    Binding deadBinding(
            @Qualifier("deadQueue") Queue queue,
            @Qualifier("deadExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(DEAD_KEY);
    }
}
```

In a standard setup, Spring Boot's `RabbitAdmin` declares `Queue`, `Exchange`, and `Binding` beans when connecting to the broker. If the app lacks declare permissions or `RabbitAdmin` is disabled, provision the topology from infrastructure before containers start.

A queue that already exists with different arguments triggers `PRECONDITION_FAILED`. Labs should use distinct names and clean up intentionally—**never delete production queues** to silence redeclaration errors.

### 5.5. Shared Handler for Endpoints

Create `JobProcessor.java`:

```java
package com.example.endpointdemo;

import org.springframework.stereotype.Component;

@Component
public class JobProcessor {

    public void process(String payload) {
        if (payload.startsWith("bad:")) {
            throw new IllegalArgumentException(
                    "Invalid job: " + payload
            );
        }

        System.out.println("[PROCESSOR] completed: " + payload);
    }
}
```

The handler uses raw `String` for easy observation. In real business logic, parse payloads according to `contentType`/schema, validate inputs, and apply idempotency keys when updating databases or calling side-effecting APIs.

### 5.6. Registering an Endpoint at Startup with `RabbitListenerConfigurer`

Create `ConfiguredListenerRegistration.java`:

```java
package com.example.endpointdemo;

import java.nio.charset.StandardCharsets;

import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.annotation.RabbitListenerConfigurer;
import org.springframework.amqp.rabbit.config.RabbitListenerEndpointRegistrar;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerEndpoint;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class ConfiguredListenerRegistration
        implements RabbitListenerConfigurer {

    public static final String ENDPOINT_ID = "configured-job-listener";

    private final JobProcessor processor;

    public ConfiguredListenerRegistration(JobProcessor processor) {
        this.processor = processor;
    }

    @Override
    public void configureRabbitListeners(
            RabbitListenerEndpointRegistrar registrar) {

        SimpleRabbitListenerEndpoint endpoint =
                new SimpleRabbitListenerEndpoint();

        endpoint.setId(ENDPOINT_ID);
        endpoint.setQueueNames(JobTopology.CONFIGURED_QUEUE);

        endpoint.setMessageListener(message -> {
            String payload = new String(
                    message.getBody(),
                    StandardCharsets.UTF_8
            );

            System.out.println("[CONFIGURED] received: " + payload);
            processor.process(payload);
        });

        registrar.registerEndpoint(endpoint);
    }
}
```

Why is this **programmatic registration**?

1. Code creates `SimpleRabbitListenerEndpoint` directly.
2. Code assigns ID, queue name, and `MessageListener` callback.
3. Code calls `registrar.registerEndpoint(endpoint)`.
4. Spring uses the default factory to create the listener container, manage the consumer, and invoke the callback on deliveries.

No method in `ConfiguredListenerRegistration` needs `@RabbitListener`. `@EnableRabbit` provides the infrastructure that invokes `RabbitListenerConfigurer`.

Because the callback receives a raw `org.springframework.amqp.core.Message`, the example decodes UTF-8 manually. `SimpleRabbitListenerEndpoint` **does not automatically infer a DTO** the way a `@RabbitListener` method with an `OrderCreatedEvent` parameter does.

### 5.7. Registering an Endpoint While the Application Is Running

Create `RuntimeListenerManager.java`:

```java
package com.example.endpointdemo;

import java.nio.charset.StandardCharsets;

import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerEndpoint;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class RuntimeListenerManager {

    public static final String ENDPOINT_ID = "runtime-job-listener";

    private final RabbitListenerEndpointRegistry registry;
    private final SimpleRabbitListenerContainerFactory factory;
    private final JobProcessor processor;

    public RuntimeListenerManager(
            RabbitListenerEndpointRegistry registry,
            @Qualifier("rabbitListenerContainerFactory")
                    SimpleRabbitListenerContainerFactory factory,
            JobProcessor processor) {
        this.registry = registry;
        this.factory = factory;
        this.processor = processor;
    }

    @EventListener(ApplicationReadyEvent.class)
    public void registerWhenReady() {
        register(ENDPOINT_ID, JobTopology.RUNTIME_QUEUE);
    }

    public synchronized void register(String id, String queueName) {
        if (registry.getListenerContainer(id) != null) {
            System.out.println("[RUNTIME] already registered: " + id);
            return;
        }

        SimpleRabbitListenerEndpoint endpoint =
                new SimpleRabbitListenerEndpoint();

        endpoint.setId(id);
        endpoint.setQueueNames(queueName);
        endpoint.setMessageListener(message -> {
            String payload = new String(
                    message.getBody(),
                    StandardCharsets.UTF_8
            );

            System.out.println("[RUNTIME] received: " + payload);
            processor.process(payload);
        });

        registry.registerListenerContainer(
                endpoint,
                factory,
                true
        );

        System.out.println("[RUNTIME] registered: " + id);
    }

    public void stop() {
        MessageListenerContainer container =
                registry.getListenerContainer(ENDPOINT_ID);
        if (container != null) {
            container.stop();
            System.out.println("[RUNTIME] stopped");
        }
    }

    public void start() {
        MessageListenerContainer container =
                registry.getListenerContainer(ENDPOINT_ID);
        if (container != null && !container.isRunning()) {
            container.start();
            System.out.println("[RUNTIME] started");
        }
    }
}
```

This is the core difference:

| Phase | Registration API | Effect |
| --- | --- | --- |
| While listener infrastructure initializes | `registrar.registerEndpoint(endpoint)` inside `RabbitListenerConfigurer` | Endpoint becomes part of initial startup registration |
| After the application is running | `registry.registerListenerContainer(endpoint, factory, true)` | Registry creates and can immediately start a new container |
| Managing an existing listener | `registry.getListenerContainer(id)` → `start()`/`stop()` | Controls an existing container without registering another endpoint |

The final `true` in `registerListenerContainer(..., true)` requests **immediate start** when current registry/lifecycle state allows. It **does not automatically create the queue on RabbitMQ**. The target queue must already be provisioned and accessible.

**Do not call `registerListenerContainer` repeatedly for the same ID** without checking the registry; container IDs must be unique. In this demo, `synchronized` only guards calls within **one instance**, providing no coordination across multiple clustered instances.

**Boot note:** This example sets `spring.rabbitmq.listener.type=simple`, so the default factory is `SimpleRabbitListenerContainerFactory`. If you switch to `direct`, the default factory type differs; inject the matching interface/factory and adjust configuration accordingly.

### 5.8. Producer Sending Data via `RabbitTemplate`

Create `DemoPublisher.java`:

```java
package com.example.endpointdemo;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class DemoPublisher {

    private final RabbitTemplate template;

    public DemoPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publishSampleJobs() {
        publish(JobTopology.CONFIGURED_KEY, "configured:job-101");
        publish(JobTopology.CONFIGURED_KEY, "bad:configured-job-102");

        publish(JobTopology.RUNTIME_KEY, "runtime:job-201");
        publish(JobTopology.RUNTIME_KEY, "bad:runtime-job-202");
    }

    public void publish(String routingKey, String payload) {
        template.convertAndSend(
                JobTopology.EXCHANGE,
                routingKey,
                payload
        );

        System.out.printf(
                "[PUBLISH] key=%s payload=%s%n",
                routingKey,
                payload
        );
    }
}
```

With `String`, `SimpleMessageConverter` is sufficient for the lab. When sending DTOs, configure consistent JSON converters and schemas between producer and consumer.

The producer has no knowledge of whether an endpoint was declared via annotation or programmatically. It only knows **exchange, routing key, and payload**; RabbitMQ routes to queues based on bindings.

### 5.9. Starting the Project

Create `EndpointDemoApplication.java`:

```java
package com.example.endpointdemo;

import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class EndpointDemoApplication {

    public static void main(String[] args) {
        SpringApplication.run(EndpointDemoApplication.class, args);
    }

    @Bean
    ApplicationRunner seedDemo(DemoPublisher publisher) {
        return args -> publisher.publishSampleJobs();
    }
}
```

Run from the Maven project directory:

```bash
./mvnw spring-boot:run
```

Or in PowerShell:

```powershell
.\mvnw.cmd spring-boot:run
```

Important lifecycle sequence:

1. Spring creates beans and performs initial endpoint registration via `RabbitListenerConfigurer`.
2. The `configured-job-listener` container is started by Spring during startup.
3. `ApplicationRunner` publishes messages to both queues.
4. `ApplicationReadyEvent` fires **after the runners**, so `RuntimeListenerManager` then registers the runtime listener.
5. Messages in `demo.jobs.runtime.q` can sit in the **Ready** state before the runtime listener starts, and are delivered afterward.

**A runtime endpoint does not need to exist before the producer publishes:** once queues and bindings are declared properly, messages are held awaiting consumers. Naturally, consider durability, persistent delivery mode, publisher confirms, and real broker behavior before treating this as a data-loss guarantee.

### 5.10. Expected Output

The following lines are illustrative; log ordering across threads/containers may vary:

```text
[PUBLISH] key=jobs.configured payload=configured:job-101
[PUBLISH] key=jobs.configured payload=bad:configured-job-102
[PUBLISH] key=jobs.runtime payload=runtime:job-201
[PUBLISH] key=jobs.runtime payload=bad:runtime-job-202

[CONFIGURED] received: configured:job-101
[PROCESSOR] completed: configured:job-101
[CONFIGURED] received: bad:configured-job-102
... IllegalArgumentException ...

[RUNTIME] registered: runtime-job-listener
[RUNTIME] received: runtime:job-201
[PROCESSOR] completed: runtime:job-201
[RUNTIME] received: bad:runtime-job-202
... IllegalArgumentException ...
```

Once listeners finish processing and containers ACK:

- Queue `demo.jobs.configured.q` normally has 0 ready/unacked messages.
- Queue `demo.jobs.runtime.q` normally has 0 ready/unacked messages.
- DLQ `demo.jobs.dead.q` is expected to contain **2 failed messages** if reject/dead-lettering succeeded, no consumer is reading the DLQ, and the lab started clean.
- Both endpoints are visible in the registry by ID.

Each run of `ApplicationRunner` publishes **four messages** again. When verifying counts, track each run or reset lab queues cleanly.

## 6. How Does `RabbitListenerEndpointRegistry` Manage Lifecycle?

### 6.1. Looking Up Containers by Endpoint ID

You can inject `RabbitListenerEndpointRegistry` into an internal management service:

```java
MessageListenerContainer container =
        registry.getListenerContainer("configured-job-listener");

if (container == null) {
    System.out.println("Endpoint not registered yet");
} else {
    System.out.println("Running = " + container.isRunning());
}
```

Use the endpoint ID, **not the queue name**, to look up a container. Two endpoints can consume from the same queue while maintaining distinct IDs.

### 6.2. `start` and `stop` Are Not Queue Deletion

- `container.stop()` stops the consumer/container; it **does not** delete the queue, exchange, or binding.
- New messages continue entering the queue per routing as long as topology and the broker remain up.
- `container.start()` resumes consumption; backlogged messages are delivered.
- Stopping can affect in-flight deliveries depending on timing/lifecycle; review shutdown timeouts and graceful shutdown behavior for long-running work.

```mermaid
stateDiagram-v2
    [*] --> Registered
    Registered --> Running: start
    Running --> Stopped: stop
    Stopped --> Running: start
    Running --> Stopped: broker/channel unavailable
    Stopped --> [*]: remove/destroy under controlled lifecycle
```

This diagram illustrates logical management states; containers also run recovery flows when broker connections drop, so do not equate every connection loss with an administrative `stop()` call.

### 6.3. Stopping Does Not Mean Unregistering

`registry.getListenerContainer(id).stop()` **only stops** the container; the ID remains registered in the registry. Consequently, calling `registerListenerContainer` again with the same ID can fail as a duplicate registration.

When replacing an endpoint with new configuration:

1. Stop the existing container and settle any unacked deliveries per system rules.
2. Use the unregister/lifecycle API appropriate for your **Spring AMQP version** and dispose of container resources safely if truly needed.
3. Create the new endpoint with clear ID/rules and register it with the right factory.
4. Confirm no unintended duplicate consumers remain on the old or new queue.

**For periodic pauses**, simply calling `start`/`stop` on an existing container is usually safer and simpler than repeatedly creating and destroying endpoints.

### 6.4. The Registry Does Not Manage Every Container You Create

`RabbitListenerEndpointRegistry` primarily manages listener containers created via endpoint/annotation registration. If you declare a standalone `SimpleMessageListenerContainer` `@Bean` and attach a `MessageListener` manually, that container lives under Spring's bean lifecycle and does not automatically appear as a registered endpoint in the registry.

Distinction:

```text
@RabbitListener or registrar/registry
    → listener endpoint
    → listener container managed by registry

Manually declared @Bean SimpleMessageListenerContainer
    → standalone Spring bean container
    → no automatic endpoint ID in RabbitListenerEndpointRegistry
```

If your goal is managing endpoints by ID in the same registry, create them through the endpoint registration APIs.

## 7. Choosing Container Factories and Tuning Concurrency

### 7.1. Why Does the Container Factory Matter?

The listener container factory configures operational characteristics before creating consumers:

- `AcknowledgeMode.AUTO`, `MANUAL`, or `NONE`.
- Prefetch, concurrency, and consumer counts.
- Error handler, retry advice, requeue behavior.
- Message converter and matching adapters when using method handlers.
- Container transactions and lifecycle, depending on config/queue type.

For a new endpoint, picking a factory means **choosing the operational policy for that consumer**, not merely instantiating an object.

Example creating a dedicated factory to cap resources:

```java
@Bean("slowJobListenerFactory")
SimpleRabbitListenerContainerFactory slowJobListenerFactory(
        org.springframework.amqp.rabbit.connection.ConnectionFactory connectionFactory) {

    SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();

    factory.setConnectionFactory(connectionFactory);
    factory.setConcurrentConsumers(1);
    factory.setPrefetchCount(5);
    factory.setAcknowledgeMode(
            org.springframework.amqp.core.AcknowledgeMode.AUTO
    );
    factory.setDefaultRequeueRejected(false);

    return factory;
}
```

Then register the endpoint with this bean:

```java
registrar.registerEndpoint(endpoint, slowJobListenerFactory);
```

Both snippets illustrate configuration within the **same Spring scope**, though to compile you must inject or obtain `slowJobListenerFactory` where the registrar runs. Never create a new factory **per message**.

### 7.2. Concurrency and Prefetch Do Not Turn a Queue into a Broadcast

When you register two endpoints on the same queue:

```text
queue jobs.shared.q
  ├── endpoint worker-A
  └── endpoint worker-B
```

Both endpoints compete for deliveries; a given message is processed by **one consumer** in the group, not copied to every endpoint.

If two services both need every event, create **two separate queues** bound to the same exchange/routing key, or evaluate streams when multiple groups genuinely need to replay event history.

### 7.3. IDs, Queue Names, and Bean Names Differ

| Name / ID | Example | Where Used |
| --- | --- | --- |
| Endpoint ID | `configured-job-listener` | Registry lookup and container lifecycle control |
| Queue name | `demo.jobs.configured.q` | RabbitMQ storage and delivery |
| Exchange name | `demo.jobs.exchange` | Publisher routing |
| Routing key | `jobs.configured` | Exchange binding matching |
| Container factory bean name | `rabbitListenerContainerFactory` | Infrastructure selecting consumer configuration |

Changing an **endpoint ID** does not change the physical queue. Changing a **queue name** requires aligning topology, existing backlogs, and publisher routing.

## 8. `MethodRabbitListenerEndpoint` and `MessageHandlerMethodFactory`

`SimpleRabbitListenerEndpoint` fits when attaching a `MessageListener` that receives raw AMQP messages. If you want to register **a bean method** just like an annotation-driven handler, explore `MethodRabbitListenerEndpoint`.

Core concept:

```text
SimpleRabbitListenerEndpoint
    setMessageListener(MessageListener)
    -> callback receives org.springframework.amqp.core.Message

MethodRabbitListenerEndpoint
    setBean(handler)
    setMethod(reflectedMethod)
    -> Spring adapter resolves method arguments, payload, and headers
```

Choosing between them:

| Goal | Usually Appropriate Endpoint |
| --- | --- |
| Raw `Message` callback for a generic adapter | `SimpleRabbitListenerEndpoint` |
| Method handler / DTO / `@Payload` through listener infrastructure | `MethodRabbitListenerEndpoint`, or more simply `@RabbitListener` |
| Multiple handler methods by payload type | Explore `MultiMethodRabbitListenerEndpoint` or `@RabbitHandler` |
| Only swapping queue names via config | Placeholders/SpEL in `@RabbitListener` are usually enough |

**Advanced method endpoint registration** typically also requires configuring a `MessageHandlerMethodFactory` for parameter mapping/validation along with the right `MessageConverter`. Spring lets `RabbitListenerConfigurer` customize this via the registrar, e.g.:

```java
@Override
public void configureRabbitListeners(
        RabbitListenerEndpointRegistrar registrar) {
    registrar.setMessageHandlerMethodFactory(customHandlerMethodFactory);
    // Method endpoints can also be registered here.
}
```

This is an **illustrative snippet**: `customHandlerMethodFactory` is a bean you must supply, such as a `DefaultMessageHandlerMethodFactory` with an attached validator. Do not copy this snippet as a standalone class.

Some mapping errors occur **before the business method is invoked**, such as JSON failing to deserialize into a DTO, missing required headers, or validation failures. The container's error handler/ACK/DLQ must cover those failures too.

For ordinary business services, `@RabbitListener` remains more readable and carries less boilerplate than building method endpoints manually.

## 9. When to Use Registrar, Registry, or Annotations?

| Requirement | Approach to Consider | Reason |
| --- | --- | --- |
| One method consuming from a fixed queue | `@RabbitListener` | Concise, clear, easy to test |
| Queue name from properties at startup | `@RabbitListener(queues = "${app.queue}")` | Usually **no need** for programmatic registration |
| Batch-creating raw callbacks from startup-known config | `RabbitListenerConfigurer` + registrar | Dynamically creates multiple endpoints using Spring containers |
| Choosing a different factory for a group of endpoints | `registrar.registerEndpoint(endpoint, factory)` | Custom concurrency/ACK configuration |
| Enabling consumers after app readiness | `RabbitListenerEndpointRegistry.registerListenerContainer(...)` | Dynamic registration/lifecycle |
| Pausing a queue temporarily for maintenance | Registry lookup then `stop()`/`start()` | No re-registration needed |
| DTO handler with validation and headers | `@RabbitListener` or method endpoint | Supports method argument conversion |
| Fine-grained ACK/NACK via RabbitMQ Channel | `ChannelAwareMessageListener` or `@RabbitListener` `MANUAL` | Direct channel access with explicit ack responsibility |
| Many tenants with constantly changing queues | Registry plus bounded provisioning/lifecycle management | Must enforce quotas, IDs, permissions, deduplication, and cleanup |

**Practical takeaway:** programmatic registration does not automatically improve reliability. It mainly changes **how listeners are described and managed**. Publisher confirms, ACKs, retries, dead-lettering, idempotency, and broker resources must still be designed just like any other consumer.

## 10. Error Handling and Acknowledgements with Programmatic Endpoints

### 10.1. `AUTO`: Container ACKs When Callback Succeeds

The Section 5 example uses `AcknowledgeMode.AUTO` via the default factory. Inside the callback:

```java
endpoint.setMessageListener(message -> {
    String payload = new String(
            message.getBody(),
            StandardCharsets.UTF_8
    );
    processor.process(payload);
});
```

If `processor.process(payload)` returns normally, the container ACKs. If it throws an exception, the container applies configured retry/reject/requeue rules.

**Do not confuse Spring listener container `AUTO` with `autoAck=true`** in the RabbitMQ client: in Spring `AUTO`, the framework acknowledges after the callback succeeds; in Spring `NONE`, the broker considers deliveries settled immediately without waiting for application ACKs.

### 10.2. `MANUAL`: Handling ACK/NACK Yourself with `Channel`

When direct delivery control is needed, use `ChannelAwareMessageListener` with `AcknowledgeMode.MANUAL` or `@RabbitListener(ackMode = "MANUAL")`.

Illustrative logic:

```java
long tag = message.getMessageProperties().getDeliveryTag();

try {
    processBusinessWork();
    channel.basicAck(tag, false);
} catch (InvalidPayloadException ex) {
    channel.basicReject(tag, false);
} catch (TransientFailureException ex) {
    channel.basicNack(tag, false, true);
}
```

This is **not standalone runnable code**: the helper methods, exceptions, and `channel` must exist inside a channel-aware listener.

- `basicAck(tag, false)`: confirms a single delivery on the channel.
- `basicReject(tag, false)`: rejects without requeue; message may be dead-lettered.
- `basicNack(tag, false, true)`: requeues; persistent errors will cause a hot loop.
- Delivery tags are valid only on the channel that received the message; ACKing twice closes the channel.

**Never leave a raw `SimpleRabbitListenerEndpoint` on default `AUTO` while manually ACKing inside it** without reconfiguring the factory and listener callback consistently. Align the mode across container and handler code.

### 10.3. Retry and Dead-Lettering

In our example, payloads starting with `bad:...` throw `IllegalArgumentException`. Because the factory is configured not to requeue on reject and the queues define a DLX, failed messages route to the DLQ.

Notes:

- **A DLQ does not appear just because an app throws an exception.** RabbitMQ requires a DLX, binding, and target queue.
- **Not every exception should go straight to a DLQ.** DB 503s or network timeouts often warrant bounded retries with backoff.
- **Conversion errors** can happen before method handlers run; container error handling must cover them.
- **Dead-lettering also has reliability conditions:** never assume messages in a DLQ are immune to every broker failure scenario.
- **Poison messages** need a bounded exit path so they do not block queues forever.

## 11. Dynamic Multi-Tenant Registration: Common Traps

Programmatic endpoints shine when queues/consumers change at runtime, yet introduce extra operational concerns:

### 11.1. Ensure the Queue Exists

`registry.registerListenerContainer(...)` **does not automatically create queues and bindings**. Queues can be provisioned by `RabbitAdmin` or infrastructure. If a queue does not exist, the listener container logs errors, retries startup, or fails depending on missing-queue/fatal declaration settings.

If a user supplies a tenant ID used to derive a queue name:

1. Verify the tenant is authorized for that queue.
2. Validate naming patterns to prevent accessing resources belonging to other tenants.
3. Provision the exchange/queue/binding before starting the listener.
4. Cap total containers/consumers via quotas.
5. Monitor and clean up endpoints when a tenant is deactivated.

### 11.2. Each Application Instance Has Its Own Registry

In a three-instance Spring Boot cluster, each process holds its own **in-memory** registry. Endpoint ID `tenant-42-listener` can exist on all three instances without being a single shared object.

If all three consume the same RabbitMQ queue, they are competing consumers. If you want **only one active consumer**, use proper coordination/leadership or broker features like single-active-consumer where appropriate; identical IDs do not perform cross-process leader election.

### 11.3. Preventing Duplicate Registration and Races

Common scenarios:

- A tenant-created event is processed twice → attempts to register a duplicate ID.
- A stopped container still has its ID in the registry → cannot register a new one with the same ID.
- Two threads both see `getListenerContainer(id) == null` and both register → race condition without synchronization.
- App restarts and re-registers listeners while the queue still holds unprocessed messages → old messages are processed, requiring idempotency.

On a single instance, a synchronized service as shown in the example protects registration. Across multiple instances, design explicit coordination/ownership if business rules forbid multiple consumers per queue.

### 11.4. Never Create Unbounded Numbers of Containers

Every container/consumer consumes threads, channels, network sockets, prefetch buffers, and memory. Spawning tens of thousands of dedicated containers per tenant can overwhelm both the broker and the application.

Alternatives to consider:

- Sharded queues shared by tenant groups instead of one queue per tenant.
- Putting the tenant ID in message headers/body and validating inside the handler.
- Worker pools or appropriate workload-partitioning models.
- When multiple independent groups need to replay event history, evaluate RabbitMQ Streams instead of creating endless work queues.

## 12. Observing and Testing Endpoint Management

### 12.1. Inspecting in RabbitMQ Management UI

Open `http://localhost:15672` and verify:

1. Exchange `demo.jobs.exchange` exists with type **direct**.
2. Both work queues have distinct binding keys.
3. On startup, `demo.jobs.configured.q` shows a consumer registered at startup.
4. `demo.jobs.runtime.q` shows a consumer after `ApplicationReadyEvent` registers the runtime endpoint.
5. DLQ `demo.jobs.dead.q` holds two failed messages once dead-lettered and with no DLQ consumer running.
6. Ready/Unacked counts and deliver/ACK rates move as processing happens.

**Zero Ready messages does not prove messages never entered the queue.** They may have been delivered and ACKed rapidly. Check delivery/ack rates and logs to confirm.

### 12.2. Inspecting the Registry by ID

You can add inspection code in a service or runner:

```java
var fixed = registry.getListenerContainer(
        ConfiguredListenerRegistration.ENDPOINT_ID
);

var runtime = registry.getListenerContainer(
        RuntimeListenerManager.ENDPOINT_ID
);

System.out.println(
        "Configured listener exists = " + (fixed != null)
);
System.out.println(
        "Runtime listener exists = " + (runtime != null)
);
```

Timing matters: if inspected inside `ApplicationRunner`, the runtime listener **may not exist yet**, because this example registers it on `ApplicationReadyEvent` after runners finish. After that event, both are expected to be present.

### 12.3. Experimenting with Stopping and Restarting a Listener

In a lab environment, call:

```java
runtimeListenerManager.stop();
```

Then publish another message with routing key `jobs.runtime`. With no other consumer on that queue, the message waits in `demo.jobs.runtime.q`. Next:

```java
runtimeListenerManager.start();
```

Watch the queued message get delivered as soon as the container restarts.

**Stopping a container does not delete the queue or backlog.** If another instance has a consumer on the same queue, that consumer can still pick up the message; never judge cluster-wide consumption from a single instance.

### 12.4. Duplicate Experiment

Simulate a consumer committing to the DB and failing before ACK. RabbitMQ redelivers the message; registering an endpoint via the registrar does not alter this behavior. Attach a stable business ID to payloads and enforce unique constraints/idempotency on reprocessing.

### 12.5. Missing Queue Experiment

In an isolated lab, register an endpoint pointing to an unprovisioned queue. Observe container logs and how `missingQueuesFatal`/container retry behaves for your version and config. Then create the queue/binding and verify recovery.

Never test this by deleting a queue holding real data; deletion drops backlogs.

## 13. Relationship to Transactions, Outbox, and Publisher Confirms

Programmatic listener registration only changes **how consumers are created**. It does not link database transactions with RabbitMQ.

```mermaid
sequenceDiagram
    participant P as Producer / RabbitTemplate
    participant B as RabbitMQ Broker
    participant L as Programmatic Listener
    participant D as Business Database
    P->>B: Publish event
    B-->>P: Publisher confirm
    B->>L: Deliver to endpoint/container
    L->>D: Persist business state
    D-->>L: Commit
    L-->>B: Consumer ACK
```

If the DB commits successfully and the connection drops before ACK, the broker redelivers. If a producer updates the DB and publishes without an outbox, the DB can commit while the event is never sent.

Safeguards required by business needs:

- **Publisher confirms + returns:** verify the broker accepted the publish and catch unroutable messages when mandatory is enabled.
- **Post-processing consumer ACK:** container `AUTO` or code `MANUAL` aligned with the work lifecycle.
- **Idempotency:** prevent duplicate side effects on redeliveries/retries.
- **Bounded retries and DLQ:** separate transient from unrecoverable errors.
- **Transactional outbox:** tie producer business writes atomically to outbound events.
- **Observability:** trace event IDs from producer through queue, listener endpoint ID, and consumer to final state.

**Never equate publisher confirms with consumer ACKs.** A publish can be confirmed before any listener starts, or a listener may fail processing long after the confirm arrived.

## 14. Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `configureRabbitListeners(...)` never called | Missing `@EnableRabbit` infrastructure or class is not a Spring bean | Enable listener infrastructure; check component scan and configuration |
| Endpoint registered, but receives nothing | Wrong/missing queue, no connection, or consumer not started | Check topology, queue names, container logs, registry, and consumer count |
| `registerEndpoint(...)` reports missing factory | No default factory or matching bean name | Configure `rabbitListenerContainerFactory` or pass factory explicitly |
| Registering same ID fails | Endpoint ID already exists in registry | Pick unique IDs and check old containers; `stop` is not `unregister` |
| Two endpoints on same queue don't both get every message | Competing consumers | Use separate queues if each service needs a copy |
| Runtime endpoint appears late | Registered on `ApplicationReadyEvent` after `ApplicationRunner` | Account for lifecycle; queues buffer backlog until consumer starts |
| `registry.getListenerContainer(id)` returns `null` | Passed queue name instead of ID, called too early, or unregistered | Use the exact endpoint ID and check timing |
| Manual ACK causes `unknown delivery tag` | Double ACK or tag belongs to a different channel | ACK only on the owning channel with the exact delivery tag |
| Failed message loops endlessly | Unbounded exception requeue | Bounded retry/backoff, DLQ/quarantine |
| Failed message disappears, DLQ empty | Missing DLX/binding or rejected without requeue | Check topology and confirm dead-letter routing |
| Listener stopped, yet queue Ready grows | No active consumer while producer keeps publishing | Start listener carefully or apply producer backpressure |
| Container count grows unbounded | Tenant registration lacks quotas/lifecycle cleanup | Cap consumers and monitor registry and resources |
| Changed queue name in code, old messages unprocessed | Old queue still holds backlog or topology un-migrated | Plan queue migration and drain old messages |
| Test only logs `[PUBLISH]` and assumes broker received it | Confirms/returns not tracked | Enable publisher confirms/returns and verify results |

## 15. Production Readiness Checklist

1. **Why not `@RabbitListener`?** If you only need a queue from properties and a handler method, annotations are usually enough.
2. **Are endpoint IDs unique and stable?** IDs are needed for lifecycle control and logging.
3. **Are queues/bindings/exchanges provisioned?** Registrar/registry do not replace routing setup.
4. **Is the factory properly configured?** Verify ACK mode, prefetch, concurrency, retries, and error handlers.
5. **Is startup ordering intentional?** Distinguish startup registrar registration from runtime registry registration.
6. **Is runtime registration bounded?** Enforce quotas, tenant authorization, and duplicate guards.
7. **Is stopping a listener safe?** Plan for in-flight deliveries, graceful shutdown, backlogs, and restarts.
8. **What if a consumer crashes before ACK?** Ensure side effects are idempotent with clear transaction boundaries.
9. **What if a payload fails to parse?** Test DLX/DLQ, alerts, and replay paths.
10. **Is end-to-end observability in place?** Track producer confirms, queue depth, consumer IDs, errors, retries, and business outcomes.

## 16. Summary

`RabbitListenerConfigurer` lets you participate in Spring AMQP's **listener configuration phase**. Inside `configureRabbitListeners(...)`, you build a `RabbitListenerEndpoint`, set its ID, queues, and callback, and call `RabbitListenerEndpointRegistrar.registerEndpoint(...)`.

`RabbitListenerEndpointRegistry` is where you query and control **containers by endpoint ID**, and it can also register new containers at **runtime** given an appropriate factory.

```text
At startup:
  RabbitListenerConfigurer
    → RabbitListenerEndpointRegistrar.registerEndpoint(...)
    → RabbitListenerEndpointRegistry
    → ListenerContainer → RabbitMQ queue

While running:
  RabbitListenerEndpointRegistry.registerListenerContainer(...)
    → ListenerContainer (can start immediately)
    → RabbitMQ queue

Control:
  registry.getListenerContainer(endpointId)
    → start() / stop()
```

**Choose `@RabbitListener` for most business consumers; choose programmatic endpoints when you genuinely need dynamic callbacks/configuration or explicit lifecycle management.** Either way, reliability rests on RabbitMQ topology, publisher confirms/returns, timely acknowledgements, retry/dead-lettering, idempotency, transactions/outbox, and observability—not merely on how the listener is registered.

### Official References

- [Spring AMQP Reference — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [Spring AMQP Reference — Programmatic Endpoint Registration](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [Spring AMQP Reference — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP Reference — Receiving Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages.html)
- [Spring AMQP API — RabbitListenerConfigurer](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/rabbit/annotation/RabbitListenerConfigurer.html)
- [Spring AMQP API — RabbitListenerEndpointRegistry](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/rabbit/listener/RabbitListenerEndpointRegistry.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
