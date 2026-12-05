# Sending Your First Message and Receiving It with @RabbitListener

## 1. Lesson Objectives

In the **Setup** chapter of the **Spring AMQP** module, we will build a small Spring Boot application that can **send a message through RabbitMQ and receive that exact message using `@RabbitListener`**. This is the foundational hands-on step before diving into message routing, publisher confirms, acknowledgements, retries, dead-lettering, transactions, and operational observability.

After this lesson, you will be able to:

- Start RabbitMQ on your development machine and configure Spring Boot to connect to the broker.
- Declare a **direct exchange**, a **queue**, and a **binding** connecting them.
- Use `RabbitTemplate.convertAndSend(...)` to publish a `String` payload.
- Use `@RabbitListener` to receive messages from a queue without manually managing connections/channels.
- Trace a message's path, understand the limitations of a first send/receive test, and troubleshoot common configuration errors.

To keep this exercise focused, **the producer and consumer run inside the same Spring Boot application**, though architecturally they can be split into separate services without changing the exchange → queue → consumer mechanism.

## 2. Overview of the Message Flow

Suppose the application sends the string:

```text
Hello RabbitMQ from Spring AMQP!
```

The data flow will look like this:

```mermaid
flowchart LR
    P["DemoPublisher<br/>RabbitTemplate"] -->|"exchange=demo.events<br/>routingKey=demo.hello"| E["Direct exchange<br/>demo.events"]
    E -->|"binding key=demo.hello"| Q["Queue<br/>demo.hello.q"]
    Q -->|"deliver message"| C["DemoConsumer<br/>@RabbitListener"]
    C -.->|"ack after processing succeeds"| Q
    subgraph App["Spring Boot Application"]
        P
        C
    end
    subgraph Broker["RabbitMQ"]
        E
        Q
    end
```

| Component | Where does it live? | Role in this lesson |
| --- | --- | --- |
| `RabbitTemplate` | Java application | Converts the string into a message and sends it to the broker. |
| **Exchange** `demo.events` | RabbitMQ | Receives messages and decides the target queue based on bindings. |
| **Routing key** `demo.hello` | Metadata when publishing | Value used by the direct exchange to match against binding keys. |
| **Binding** | RabbitMQ | Connects exchange `demo.events` to queue `demo.hello.q`. |
| **Queue** `demo.hello.q` | RabbitMQ | Holds messages for consumers to fetch and process. |
| `@RabbitListener` | Java application | Registers a consumer and invokes the handler method upon delivery. |

**Distinction:** `@RabbitListener` listens to a **queue**, not directly to an exchange. The producer publishes to an **exchange** without needing to know which consumers are active.

Here we use **AMQP 0-9-1**, the protocol used by `RabbitTemplate` and standard Spring AMQP listener containers.

## 3. Preparing the Environment

### 3.1. Prerequisites

- **JDK 17 or higher** and a compatible Spring Boot environment.
- **Maven** or Maven Wrapper (`mvnw`) to run the project.
- A running **RabbitMQ** instance; the most convenient option on a development machine is running it via Docker.
- A Java IDE such as IntelliJ IDEA, VS Code, or a terminal.

There is no need to split into two separate producer/consumer projects in this first lesson; we use one project with two separate Spring components.

### 3.2. Starting RabbitMQ with Docker

If you already have RabbitMQ running at `localhost:5672`, skip creating the container.

Example running RabbitMQ 4.x with the management UI:

```bash
docker run -d --name spring-amqp-demo-rabbit \
  -p 5672:5672 \
  -p 15672:15672 \
  rabbitmq:4-management
```

With **PowerShell**, you can run the command on a single line:

```powershell
docker run -d --name spring-amqp-demo-rabbit -p 5672:5672 -p 15672:15672 rabbitmq:4-management
```

Inspect the container:

```bash
docker ps --filter name=spring-amqp-demo-rabbit
docker logs spring-amqp-demo-rabbit
```

Two commonly used ports:

| Port | Purpose |
| --- | --- |
| `5672` | AMQP 0-9-1 connection from the Spring Boot application. |
| `15672` | RabbitMQ Management UI when the management plugin is enabled. |

Visit **http://localhost:15672** and log in with `guest` / `guest` in the default local setup. RabbitMQ normally restricts the `guest` account to loopback connections; for remote or production environments, create a dedicated user with appropriate permissions and manage passwords securely.

> Note: Commands and settings in this lesson assume **the Spring Boot application runs directly on the host machine** and the RabbitMQ container publishes its ports to `localhost`. If Spring Boot also runs inside Docker Compose, `localhost` points to the application container itself; in that case, use the RabbitMQ service name on the Compose network instead of `localhost`.

## 4. Creating a Spring Boot Project with AMQP Support

You can generate a project using **Spring Initializr** and choose:

- Project: Maven.
- Language: Java.
- Spring Boot: a stable version compatible with your JDK.
- Dependency: **Spring for RabbitMQ** (Spring AMQP).

For an existing Maven Spring Boot project, add the following dependency to `pom.xml` (version managed by Spring Boot dependency management):

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

If using Gradle:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-amqp'
```

This starter provides Spring AMQP/RabbitMQ integration and Spring Boot auto-configuration, including beans like `RabbitTemplate`, the connection factory, listener infrastructure, and declaring topology objects when configured with defaults.

**This lesson does not need `spring-boot-starter-web`:** the message is sent once when the application is ready, instead of building a REST API to trigger the publisher.

Example project structure once complete:

```text
spring-amqp-first-message/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── com/example/amqpdemo/
        │       ├── SpringAmqpDemoApplication.java
        │       ├── RabbitConfig.java
        │       ├── DemoPublisher.java
        │       └── DemoConsumer.java
        └── resources/
            └── application.yml
```

All Java classes in the example use package `com.example.amqpdemo`. If your project uses a different package, update it consistently across all files.

## 5. Connecting Spring Boot to RabbitMQ

Create `src/main/resources/application.yml`:

```yaml
spring:
  application:
    name: spring-amqp-first-message
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    listener:
      simple:
        acknowledge-mode: auto
```

Explanation:

- `host` and `port` specify the RabbitMQ broker to which Spring AMQP will connect.
- `username` / `password` authenticate against the broker. Only use `guest/guest` in local labs.
- `acknowledge-mode: auto` is the mode where the listener container **sends an ack after processing succeeds**. This is not the RabbitMQ Java client's `autoAck=true`, which acknowledges immediately upon delivery.

`AUTO` mode is usually the default for Spring AMQP listener containers, though we write it explicitly to learn how delivery acknowledgement works. In this first lesson, there is no need to configure publisher confirms, manual acks, or retries.

To ensure the application uses proper secrets in real deployments, move credentials to environment variables; avoid committing production passwords to the repository.

## 6. Writing the Application Code

### 6.1. Spring Boot entry point class

File `src/main/java/com/example/amqpdemo/SpringAmqpDemoApplication.java`:

```java
package com.example.amqpdemo;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class SpringAmqpDemoApplication {

    public static void main(String[] args) {
        SpringApplication.run(SpringAmqpDemoApplication.class, args);
    }
}
```

The `@SpringBootApplication` annotation enables component scanning to find `@Configuration` and `@Component` classes in the current package and its subpackages.

### 6.2. Declaring the exchange, queue, and binding

File `src/main/java/com/example/amqpdemo/RabbitConfig.java`:

```java
package com.example.amqpdemo;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitConfig {

    public static final String EXCHANGE = "demo.events";
    public static final String QUEUE = "demo.hello.q";
    public static final String ROUTING_KEY = "demo.hello";

    @Bean
    public DirectExchange demoExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    public Queue demoQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    public Binding demoBinding(
            Queue demoQueue,
            DirectExchange demoExchange) {

        return BindingBuilder.bind(demoQueue)
                .to(demoExchange)
                .with(ROUTING_KEY);
    }
}
```

We declared three objects with distinct roles:

| Bean | Object created on broker | Purpose |
| --- | --- | --- |
| `demoExchange()` | Direct exchange named `demo.events` | Matches routing key against binding key using exact match. |
| `demoQueue()` | Durable queue named `demo.hello.q` | Where the consumer receives messages. |
| `demoBinding(...)` | Binding with key `demo.hello` | Connects the exchange to the queue. |

A **durable queue** means the queue definition survives a broker restart under the corresponding mechanism. This **does not automatically guarantee** every published message will be safely persisted: you also need to consider delivery mode, queue type, publisher confirms, and broker configuration.

With Spring Boot's typical default configuration, `RabbitAdmin` can automatically declare these `Queue`, `Exchange`, and `Binding` beans on the broker once a connection is established. Java beans themselves are not yet actual resources on RabbitMQ; they must be declared via the admin mechanism or management tools.

### 6.3. Sending a message with RabbitTemplate

File `src/main/java/com/example/amqpdemo/DemoPublisher.java`:

```java
package com.example.amqpdemo;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class DemoPublisher {

    private final RabbitTemplate rabbitTemplate;

    public DemoPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @EventListener(ApplicationReadyEvent.class)
    public void sendFirstMessage() {
        String message = "Hello RabbitMQ from Spring AMQP!";

        rabbitTemplate.convertAndSend(
                RabbitConfig.EXCHANGE,
                RabbitConfig.ROUTING_KEY,
                message
        );

        System.out.println("[PUBLISHER] Sent: " + message);
    }
}
```

Examine the core statement carefully:

```java
rabbitTemplate.convertAndSend(
    "demo.events",  // exchange
    "demo.hello",   // routing key
    message         // payload
);
```

- `convertAndSend(...)` uses a `MessageConverter` to convert the `String` into an AMQP message and publish it to the broker.
- The value `demo.events` must match the declared exchange name.
- Routing key `demo.hello` must match the binding key so the direct exchange routes the message to `demo.hello.q`.
- In this example, the payload is a plain string; no JSON converter or DTO class is needed yet.

**Why use `ApplicationReadyEvent`?** Spring invokes `sendFirstMessage()` once the application has started and is ready. This lets you test sending your first message without adding a REST controller. Each time the application starts, the publisher sends **one new message**.

The log line `[PUBLISHER] Sent` only confirms that **the publish call returned without throwing an exception in this snippet**. It **does not prove** that the broker persisted it durably, that the message was routed successfully, or that the consumer finished processing it. Those confirmations will be added in the lessons on publisher confirms and reliability.

### 6.4. Receiving the message with @RabbitListener

File `src/main/java/com/example/amqpdemo/DemoConsumer.java`:

```java
package com.example.amqpdemo;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class DemoConsumer {

    @RabbitListener(queues = RabbitConfig.QUEUE)
    public void receive(String message) {
        System.out.println("[CONSUMER] Received: " + message);
    }
}
```

The most important part:

```java
@RabbitListener(queues = "demo.hello.q")
public void receive(String message) {
    // Process payload received from the queue.
}
```

When Spring Boot initializes the listener:

1. Spring AMQP creates and manages a listener container.
2. The container registers a consumer with the broker for queue `demo.hello.q`.
3. When RabbitMQ delivers a message, Spring converts the payload and invokes `receive(String message)`.
4. If the method completes normally and the container is in `AUTO` mode, the container sends an acknowledgement for that delivery.

Connections, channels, consumer callbacks, and method invocation mechanics are handled by the framework. As a result, you can focus on business logic inside `receive(...)`.

**Do not add `@EnableRabbit` merely out of habit:** Spring Boot with AMQP auto-configuration normally sets up `@RabbitListener` support already. In plain Spring Framework setups (without Boot), you must enable annotation-driven listeners yourself, e.g., via `@EnableRabbit`, and configure the corresponding container factory.

## 7. Running and Observing the Results

### 7.1. Running the application

Make sure the broker is running, then from the project root directory run one of the appropriate commands:

**Windows PowerShell (Maven Wrapper):**

```powershell
.\mvnw.cmd spring-boot:run
```

**Linux/macOS (Maven Wrapper):**

```bash
./mvnw spring-boot:run
```

Or if Maven is installed globally:

```bash
mvn spring-boot:run
```

When it runs successfully, the console will contain lines similar to:

```text
[PUBLISHER] Sent: Hello RabbitMQ from Spring AMQP!
[CONSUMER] Received: Hello RabbitMQ from Spring AMQP!
```

The exact order of the logs can vary because sending and receiving happen asynchronously. If the application starts up and the consumer has not received the message immediately, inspect the logs and broker connection before concluding there is an error.

When you want to test again: stop the application with `Ctrl+C` and start it again. `ApplicationReadyEvent` will trigger another publish; the application does not remember previously sent messages.

### 7.2. Inspecting the RabbitMQ Management UI

At **http://localhost:15672**:

1. Open the **Exchanges** tab and find `demo.events`.
2. Verify the exchange has a binding from `demo.events` to queue `demo.hello.q` with routing key `demo.hello`.
3. Open the **Queues and Streams** tab (the exact tab name may vary slightly across versions) and select `demo.hello.q`.
4. View **Consumers**, **Ready**, **Unacked**, and the message rates chart.

If the listener is active and the message is acknowledged quickly, the **Ready** count may already be `0` when you open the page; that is **not** a sign of a failed send. Check consumer logs and delivery/ack counters to verify the message was consumed.

### 7.3. Tracing a single message

| Step | Component | What happens |
| --- | --- | --- |
| 1 | `ApplicationReadyEvent` | Spring invokes `DemoPublisher.sendFirstMessage()`. |
| 2 | `RabbitTemplate` | Converts the string into an AMQP message and sends it to exchange `demo.events` with routing key `demo.hello`. |
| 3 | RabbitMQ exchange | Checks bindings and selects queue `demo.hello.q`. |
| 4 | RabbitMQ queue | Accepts the message and delivers it to the registered consumer. |
| 5 | Listener container | Converts the message body to `String` and invokes `DemoConsumer.receive(...)`. |
| 6 | Consumer method | Prints the log confirming the payload reached the application. |
| 7 | Listener container | Upon successful processing in `AUTO` mode, sends an ack so the broker completes the delivery. |

Note: queue message state, delivery to the consumer, business execution, and ack are **distinct** events. Later on, you will need to design logic against duplicate processing if the consumer loses its connection or fails between steps.

## 8. Understanding Configuration Through Small Experiments

### Experiment A — Change the routing key and observe an unreceived message

In `DemoPublisher`, temporarily change:

```java
rabbitTemplate.convertAndSend(
    RabbitConfig.EXCHANGE,
    "demo.unknown",
    message
);
```

The direct exchange has no binding key `demo.unknown`, so the message will not arrive in `demo.hello.q`. With a normal publish, if `mandatory`/publisher returns or an alternate exchange is not configured, the message may be dropped by the broker without `convertAndSend` throwing an error to the application.

Restore `RabbitConfig.ROUTING_KEY` after the experiment. When you need to detect unroutable messages in real applications, configure **publisher returns** and handle the corresponding callback/result.

### Experiment B — Observe what the queue does when no consumer is running

When a single application both publishes and consumes, both roles stop together when you shut down the application. To observe a message waiting before being consumed, you can:

1. Run the application once so the exchange/queue/binding are declared.
2. Stop the application.
3. Use the **Publish message** section on the `demo.events` exchange in the Management UI, enter routing key `demo.hello`, and a sample payload such as `Hello while consumer is absent`.
4. Verify queue `demo.hello.q` shows a message in the **Ready** state.
5. Restart the application: the listener will read the waiting message (while `ApplicationReadyEvent` also sends a new one).

This experiment demonstrates that the broker and application do not always have to run at the same time; the broker can hold messages in a queue for consumers to pick up later, within the limits of actual durability guarantees and configuration.

### Experiment C — Add another listener on the same queue

If you create two consumers reading from `demo.hello.q`, RabbitMQ distributes deliveries across the competing consumers; **each message is normally delivered to one consumer at a time**, not broadcast as a copy to both by default.

If the goal is for one event to reach both an Email Service and an Audit Service, create **two independent queues** and bind both to the exchange. Each service uses `@RabbitListener` on its own queue.

## 9. Troubleshooting Common Issues

| Symptom | Possible cause | How to check and resolve |
| --- | --- | --- |
| `Connection refused` on startup | Broker is not running, wrong host/port, or container port not published. | Check `docker ps`, `docker logs`; verify the app connects to `localhost:5672` from the host machine. |
| `ACCESS_REFUSED` or authentication failure | Wrong username/password or `guest` account restriction. | Check `spring.rabbitmq.*` and where the app runs; create a user with proper permissions for non-local environments. |
| `NOT_FOUND - no exchange` | Exchange not declared, misspelled name, or `RabbitAdmin` did not run. | Check Exchanges tab, names in `RabbitConfig`, startup logs, and topology creation permissions. |
| Queue already exists but declaration fails with `PRECONDITION_FAILED` | Queue with the same name has different durable/arguments/type properties. | Compare actual broker topology; align configuration consistently. In labs, you can use a new name to avoid stale data. |
| Publisher logs send but consumer logs nothing | Wrong routing key, missing binding, listener not connected, or different virtual host. | Check exchange → binding → queue → consumer, listener logs, and connection config. |
| `@RabbitListener` is never invoked | Bean not scanned, missing AMQP starter, listener disabled, or wrong queue name. | Check package, `@Component` annotation, dependencies, and listener startup config. |
| Payload renders improperly | Producer and consumer use incompatible content converters. | Keep `String` for this first lesson; when using JSON, align format, content type, and converter. |
| Message received multiple times | Consumer threw an exception, lost connection before ack, or requeue is configured. | Check error logs, acknowledge mode, retry, and DLQ; design idempotent processing. |

An easily overlooked detail is **virtual host**. RabbitMQ can host multiple vhosts, each acting as an isolated topology namespace. Producer and consumer must connect to the same vhost containing the desired exchange/queue/binding. Default local examples usually use `/`; if using a custom vhost, configure `spring.rabbitmq.virtual-host` accordingly.

## 10. Things to Remember Before Building Reliable Systems

This lab demonstrated that Spring AMQP lets you send/receive messages without writing raw AMQP channel-handling code. However, a single successful run is **not enough** to claim a system is fault-tolerant.

| Area of concern | What the first lesson did | What else is needed in production? |
| --- | --- | --- |
| **Routing** | Direct exchange, queue, binding, and exact routing key. | Policy for messages with no matching binding; publisher returns/alternate exchange. |
| **Publishing** | `RabbitTemplate.convertAndSend(...)`. | Publisher confirms and handling when the broker does not confirm. |
| **Delivery** | `@RabbitListener` receives messages from a queue. | Intentional acknowledge/requeue behavior, appropriate prefetch and concurrency. |
| **Consumer errors** | Example only prints a string, never throws exceptions. | Bounded retries, error handlers, dead-letter exchange/queue, and error monitoring. |
| **Business data** | `String` payload. | Clear message contracts, schema/versioning, JSON converter when needed. |
| **Preventing duplicate actions** | No side effects yet. | Idempotency/deduplication when messages are redelivered. |
| **Transactions** | Not yet coordinated with a database. | Consider transaction boundaries and transactional outbox for publishing events from DB. |
| **Observability** | Console logs and RabbitMQ Management UI. | Metrics, tracing, alerts, backlog, and processing latency. |

One critical point: in `AUTO` mode, when `receive(...)` returns normally, the framework acknowledges the delivery. If your code **swallows exceptions** and returns normally even though business work was not completed, the broker still considers that delivery finished. Explicitly design both success and failure paths instead of assuming "having `@RabbitListener` guarantees successful processing."

### Summary

You have just built a minimal AMQP 0-9-1 cycle:

```text
RabbitTemplate.convertAndSend(...)
      -> DirectExchange ("demo.events")
      -> Binding ("demo.hello")
      -> Queue ("demo.hello.q")
      -> @RabbitListener(...)
      -> ack (if processing succeeds in AUTO mode)
```

From this foundation, you can build more realistic examples: publishing JSON `OrderCreated` messages to appropriate exchanges, using multiple queues per service, verifying publisher confirms, adding retry/dead-lettering, and observing RabbitMQ behavior when a consumer fails.

### Official Documentation for Further Reading

- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
- [Spring AMQP — Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
