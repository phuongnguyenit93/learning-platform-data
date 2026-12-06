# Connecting ActiveMQ with Apache Camel or Spring Integration

> **Chapter:** Integration Patterns  
> **Scope:** Using **Apache Camel JMS** or **Spring Integration JMS** to connect Java applications with ActiveMQ Classic/Artemis for receive → transform/route → send pipelines. Focuses on *endpoints*, *channels/routes*, *transactions*, *error propagation*, and *what happens when the broker redelivers*; does not repeat basic JMS queue/topic theory.

A plain JMS consumer only knows how to receive messages and invoke code. Real systems often need to read commands from `orders.in`, validate format, transform into events, send to `orders.accepted`, and sometimes call a database or external service. Writing all of this directly with `MessageConsumer`, `Session`, and `MessageProducer` easily mixes routing logic with connection/transaction management.

**Apache Camel** and **Spring Integration** provide abstractions to wire those steps together, yet they do not change the broker's fundamentals: queues still have competing consumers, sessions still have acknowledgment/transactions, and an error **after a side effect but before JMS commit** can still cause redelivery.

## 1. Two ways to express the same integration pipeline

```mermaid
flowchart LR
    A["Producer"] --> Q["ActiveMQ / Artemis<br/>queue orders.in"]
    Q --> C["Camel JMS consumer<br/>or Spring Integration<br/>JMS inbound adapter"]
    C --> V["Validate / transform / route"]
    V --> P["JMS outbound producer/adapter"]
    P --> R["Queue orders.accepted"]
    R --> D["Downstream service"]
    V -.->|"Unhandled error<br/>rollback/unacknowledged"| Q
    Q -.->|"Exceeded delivery attempts"| DLQ["Dead-letter queue"]
```

| Question | Apache Camel | Spring Integration |
|---|---|---|
| How is the flow expressed? | **Route** across endpoint URIs: `from(...).process(...).to(...)`. | **IntegrationFlow** from inbound adapter, through message channels, transformers/handlers, to outbound adapter. |
| How does it connect to JMS? | `camel-jms` component using a compatible Jakarta `ConnectionFactory`. | `spring-integration-jms` inbound/outbound adapters or gateways using a compatible Jakarta `ConnectionFactory`. |
| Where does business logic run? | `Processor` / bean / transformer / router in the route. | Service activator/handler, transformer, router in the flow. |
| Who receives messages and manages consumers? | Camel JMS component uses internal Spring JMS listener/consumer mechanics per endpoint config. | JMS message-driven inbound adapter manages the listener container. |
| What determines whether a message is redelivered? | JMS endpoint transaction/ack + exception from route + broker policy. | Inbound adapter/container transaction/ack + synchronous flow exception + broker policy. |
| Where are errors commonly swallowed? | `onException(...).handled(true)`, `doTry/doCatch`, `wireTap`/asynchronous handoff. | `errorChannel`, `ExecutorChannel`/`QueueChannel`, or a handler catching and swallowing exceptions. |

**General rule:** For the broker to know a delivery is **incomplete**, the error must propagate back to the **JMS receive boundary** while the session can still roll back. If the framework hands work off to an async task and treats inbound delivery as finished, a later exception **cannot turn back time to roll back the old JMS session**.

### 1.1. Choosing Camel or Spring Integration

- Choose **Camel** when a pipeline spans many endpoints/protocols, multiple routing/EIP steps such as `content-based router`, `split`, `aggregate`, `enrich`, routing to HTTP/SFTP/JMS, or when route structure is the application's primary model.
- Choose **Spring Integration** when the app is primarily built around Spring Messaging: `MessageChannel`, service activators, transformers, gateways, channel interceptors, and deep integration with existing Spring beans.
- **Do not use both just to move messages from one queue to another.** Attaching two frameworks to the same source also increases container/consumer counts and risks two pipelines competing for messages.

## 2. Execution and transaction boundaries must be settled before writing routes

Consider the command `ORDER|A-101|OK`:

```text
          JMS receive transaction (if transacted consumer is enabled)
Broker --deliver--> [JMS inbound] --validate--> [transform] --send--> orders.accepted
                        |                                        |
                        +---- exception propagates --------------+
                        |
                  JMS commit / rollback
```

**Two levels of guarantees must be distinguished:**

1. **Local JMS transaction** can protect JMS receive/send operations participating in **the same transaction manager, connection factory, and broker**. Do not infer from both endpoints using `jms:` that they automatically share one transaction: verify the actual transaction manager and configuration.
2. A JDBC/REST operation inside the route **is not automatically covered by the JMS transaction**. If the database commits and the JMS receive rolls back, the message can redeliver and the handler may run again. To keep business effects from repeating, use a business idempotency key, inbox/outbox, or proper coordination.

### 2.1. When does a handler error lead to broker redelivery?

```mermaid
sequenceDiagram
    participant B as Artemis broker
    participant C as JMS consumer/adapter
    participant H as Route / IntegrationFlow
    participant O as JMS outbound adapter
    B->>C: Deliver M
    C->>H: Invoke handler
    alt Flow succeeds and transaction is valid
        H->>O: Send transformed message
        H-->>C: Return normally
        C->>B: JMS commit
    else Exception propagates back to consumer
        H-->>C: Throw / propagate failure
        C->>B: JMS rollback
        B-->>C: Redelivery per broker policy
    else Async handoff completes inbound early
        H-->>C: Return after queueing a task
        C->>B: JMS commit
        Note over H,O: Subsequent task failure<br/>cannot roll back the old delivery
    end
```

**Do not confuse retry layers:** Camel can retry **within one route exchange** (Camel error handler), while Artemis/Classic can **redeliver the message from the broker** after rollback. If both are enabled, external service call counts can multiply beyond expectations.

## 3. Preparing the Artemis broker for the main example

Examples use **Spring Boot 3.3.5**, **Apache Camel 4.8.1**, **Java 17**, and Artemis with a compatible acceptor at `tcp://127.0.0.1:61616`. Versions are for reproducing the example structure, not asserting the latest release. Verify compatibility/BOMs before production use.

In `<artemis-instance>/etc/broker.xml`, fragments **inside the existing `<addresses>` block**:

```xml
<address name="orders.in">
    <anycast>
        <queue name="orders.in" durable="true"/>
    </anycast>
</address>

<address name="orders.accepted">
    <anycast>
        <queue name="orders.accepted" durable="true"/>
    </anycast>
</address>

<address name="lab.DLA">
    <anycast>
        <queue name="lab.DLQ" durable="true"/>
    </anycast>
</address>
```

And a fragment **inside existing `<address-settings>`**:

```xml
<address-setting match="orders.in">
    <dead-letter-address>lab.DLA</dead-letter-address>
    <max-delivery-attempts>3</max-delivery-attempts>
    <redelivery-delay>1000</redelivery-delay>
</address-setting>
```

**Do not copy duplicate root elements verbatim** into `broker.xml`. Verify there are no duplicate addresses/queues, the policy matches the source address, send/consume permissions are set, and restart the lab broker via the supported procedure.

| Address | Queue binding | Role |
|---|---|---|
| `orders.in` | `orders.in` | Receives commands from producers. |
| `orders.accepted` | `orders.accepted` | Receives processed events. |
| `lab.DLA` | `lab.DLQ` | Holds messages from `orders.in` exceeding delivery attempts; FQQN `lab.DLA::lab.DLQ`. |

Choose **ANYCAST** because these are JMS queues in the lab. Do not assume `JMS Queue("lab.DLQ")` automatically points to the queue bound under address `lab.DLA`; when address and queue names differ, use the FQQN when inspecting with an Artemis consumer/browser.

## 4. Camel JMS route: Maven and connection

### 4.1. Dependencies

Create a **separate Camel project** with the `pom.xml` below. Do not run both the Camel route bean and the Spring Integration flow on the same source queue when testing each framework separately.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.3.5</version>
        <relativePath/>
    </parent>
    <groupId>lab.activemq</groupId>
    <artifactId>camel-artemis-pattern</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
        <camel.version>4.8.1</camel.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.apache.camel.springboot</groupId>
                <artifactId>camel-spring-boot-bom</artifactId>
                <version>${camel.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.apache.camel.springboot</groupId>
            <artifactId>camel-spring-boot-starter</artifactId>
        </dependency>
        <dependency>
            <groupId>org.apache.camel.springboot</groupId>
            <artifactId>camel-jms-starter</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-artemis</artifactId>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

`camel-jms-starter` provides the Camel JMS component; `spring-boot-starter-artemis` provides the Artemis/Jakarta `ConnectionFactory` and Spring JMS. Do not add Classic 5.x `activemq-client` (`javax.jms`) into this Spring Boot 3/Jakarta example.

### 4.2. `application.yml`

```yaml
spring:
  main:
    web-application-type: none
  artemis:
    mode: native
    broker-url: tcp://127.0.0.1:61616
    user: ${ARTEMIS_USER}
    password: ${ARTEMIS_PASSWORD}

camel:
  springboot:
    main-run-controller: true

logging:
  level:
    lab.integration: INFO
```

`mode: native` means connecting to an Artemis broker **already running outside the application**. Set `ARTEMIS_USER`/`ARTEMIS_PASSWORD` for an account permitted to create connections, send to `orders.accepted`, and consume `orders.in`. `main-run-controller` keeps the Camel application running for continuous consumption in this non-web example; in orchestrated environments, use the application's shutdown lifecycle instead of a custom JVM keep-alive loop.

### 4.3. Why unify ConnectionFactory and transaction manager?

In the example, we explicitly bind **one Artemis `ConnectionFactory` and one `JmsTransactionManager`** to the Camel JMS component. This is necessary to establish a clear JMS transaction boundary rather than writing `jms:` URIs and guessing behavior.

```java
package lab.integration;

import jakarta.jms.ConnectionFactory;
import org.apache.camel.component.jms.JmsComponent;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.connection.JmsTransactionManager;

@Configuration
public class CamelJmsConfig {
    @Bean
    public JmsTransactionManager ordersJmsTransactionManager(
            ConnectionFactory connectionFactory) {
        return new JmsTransactionManager(connectionFactory);
    }

    @Bean("jms")
    public JmsComponent jmsComponent(
            ConnectionFactory connectionFactory,
            JmsTransactionManager ordersJmsTransactionManager) {
        JmsComponent component = new JmsComponent();
        component.setConnectionFactory(connectionFactory);
        component.setTransactionManager(ordersJmsTransactionManager);
        component.setTransacted(true);
        return component;
    }
}
```

Because the `jms` component has an explicit configuration bean, the application must ensure it does not accidentally create **a second Camel JMS component** using another `ConnectionFactory`. When relying on Camel Spring Boot auto-configuration, verify which component instance actually resolves from the Spring registry. `JmsTransactionManager` manages a **local JMS transaction** on this `ConnectionFactory`; it does **not** make HTTP or JDBC calls part of that transaction.

## 5. Runnable Camel route: receive, validate, transform, and send to another queue

### 5.1. Application + test producer

Create `src/main/java/lab/integration/CamelArtemisApplication.java`:

```java
package lab.integration;

import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.jms.core.JmsTemplate;

@SpringBootApplication
public class CamelArtemisApplication {
    public static void main(String[] args) {
        SpringApplication.run(CamelArtemisApplication.class, args);
    }

    @Bean
    ApplicationRunner sendDemo(JmsTemplate jmsTemplate) {
        return arguments -> {
            if (!arguments.containsOption("send-demo")) {
                return;
            }
            jmsTemplate.convertAndSend(
                    "orders.in", "ORDER|A-101|OK");
            jmsTemplate.convertAndSend(
                    "orders.in", "ORDER|A-102|TEMP");
            System.out.println("Demo: requested sending two messages.");
        };
    }
}
```

`ApplicationRunner` sends only when `--send-demo` is passed. If you restart the application with the same flag, it sends **two new JMS messages**, without knowing that A-101/A-102 were sent previously. For real workloads, producers must attach a stable **business idempotency key**.

### 5.2. `RouteBuilder` with `jms:queue:...` endpoints

Create `src/main/java/lab/integration/OrdersRoute.java`:

```java
package lab.integration;

import org.apache.camel.LoggingLevel;
import org.apache.camel.builder.RouteBuilder;
import org.springframework.stereotype.Component;

@Component
public class OrdersRoute extends RouteBuilder {
    @Override
    public void configure() {
        // No in-Camel retries in this lab. When the route fails,
        // the consumer JMS transaction rolls back and the broker handles retries.
        errorHandler(defaultErrorHandler().maximumRedeliveries(0));

        from("jms:queue:orders.in?concurrentConsumers=2")
            .routeId("orders-acceptance")
            .process(exchange -> {
                String payload =
                        exchange.getMessage().getBody(String.class);
                String[] parts = payload == null
                        ? new String[0]
                        : payload.split("\\|", -1);

                if (parts.length != 3 ||
                        !"ORDER".equals(parts[0]) ||
                        parts[1].isBlank()) {
                    throw new IllegalArgumentException(
                            "Invalid structure ORDER|id|status");
                }
                if ("TEMP".equals(parts[2])) {
                    throw new IllegalStateException(
                            "Simulated downstream unavailable");
                }
                if (!"OK".equals(parts[2])) {
                    throw new IllegalArgumentException(
                            "Unsupported order status");
                }

                // Reached only when message is valid.
                exchange.getMessage().setBody(
                        "ACCEPTED|" + parts[1]);
                exchange.getMessage().setHeader(
                        "requestId", parts[1]);
            })
            .to("jms:queue:orders.accepted")
            .log(LoggingLevel.INFO,
                    "Routed requestId=${header.requestId}");
    }
}
```

**Interpreting the route, not just reading syntax:**

1. `from("jms:queue:orders.in")` is a **Camel JMS consumer endpoint**, not a direct Java `MessageConsumer` managed manually by your app.
2. `concurrentConsumers=2` requests two concurrent consumers; the queue distributes messages among them, **not fanning out** a copy to each consumer.
3. `process(...)` executes synchronously within the exchange; exceptions are not swallowed so the Camel/JMS boundary sees the failure.
4. `to("jms:queue:orders.accepted")` sends the transformed message through the same Camel JMS component. If endpoints participate in the same Spring JMS transaction on one `ConnectionFactory`, inbound completion and outbound send can belong to the same **local JMS transaction**; verify with integration/recovery tests on your exact stack rather than assuming from the URI alone.
5. `errorHandler(...maximumRedeliveries(0))` disables **in-Camel retries** for this route, **not** redeliveries that Artemis triggers after a JMS rollback.

If you replace `process` with `wireTap`, `seda`, or a fire-and-forget thread pool, **the completion boundary can change**: the JMS consumer may commit before the background task finishes. Offload only with a durable handoff and dedicated retry rules.

### 5.3. How to run

Confirm lab Artemis is running, the three queues from section 3 exist, and no other consumers are listening on `orders.in`. From the Camel project directory:

```bash
mvn spring-boot:run "-Dspring-boot.run.arguments=--send-demo"
```

In the terminal/logs you may see:

```text
Demo: requested sending two messages.
Routed requestId=A-101
... IllegalStateException: Simulated downstream unavailable
... IllegalStateException: Simulated downstream unavailable
... IllegalStateException: Simulated downstream unavailable
```

**Do not rely on log ordering**: Camel has two consumers, the Spring Boot producer runs on startup, and the broker may hold leftover messages from earlier tests. Verify results on the broker:

| Payload | Route | Expected result |
|---|---|---|
| `ORDER|A-101|OK` | Validates and transforms to `ACCEPTED|A-101`; sends to `orders.accepted`. | Target queue contains the event; source delivery completes when JMS transaction commits. |
| `ORDER|A-102|TEMP` | Throws `IllegalStateException`. | JMS rollback → Artemis redelivery per policy; after exceeding `max-delivery-attempts=3`, moves to `lab.DLA::lab.DLQ`. |

If after sending you see `orders.accepted` has the message yet `orders.in` still holds A-101, check **transaction participation of the outbound producer**, inbound rollback/commit, other consumers, transport errors, and broker state. Never "fix" this by calling `acknowledge()` manually inside a `Processor`.

### 5.4. Inspecting results without consuming messages

In the Artemis management console, inspect `orders.accepted` and `lab.DLQ`. You can also use a JMS `QueueBrowser` in an admin tool or a standalone browse helper:

```java
// Snippet where jakarta.jms.ConnectionFactory is injected.
try (jakarta.jms.JMSContext context =
        connectionFactory.createContext(
                jakarta.jms.JMSContext.AUTO_ACKNOWLEDGE)) {
    jakarta.jms.Queue queue =
            context.createQueue("lab.DLA::lab.DLQ");
    jakarta.jms.QueueBrowser browser =
            context.createBrowser(queue);
    try {
        java.util.Enumeration<?> rows = browser.getEnumeration();
        while (rows.hasMoreElements()) {
            jakarta.jms.Message message =
                    (jakarta.jms.Message) rows.nextElement();
            System.out.println(message.getJMSMessageID());
        }
    } finally {
        browser.close();
    }
}
```

This is a **snippet**, not something to add to the active receiving route. A queue browser does not consume messages; its enumeration can shift if concurrent consumers/senders are active. `lab.DLA::lab.DLQ` is the Artemis **FQQN** when address and queue names differ. Never print sensitive payloads or test replays against a production broker.

## 6. Two retry layers: Camel error handler is not the broker's DLQ

When a Camel processor throws an exception, **two retry loops** can occur:

```mermaid
flowchart TD
    A["Broker delivers M attempt 1"] --> B["Camel route attempt 1"]
    B -->|"Route error + Camel redelivery"| C["Camel route retry in same exchange"]
    C -->|"More Camel retries left"| C
    C -->|"Retries exhausted, exception unhandled"| RB["JMS rollback"]
    RB --> D["Broker redelivery attempt 2, 3..."]
    D --> B
    D -->|"Exceeded broker max-delivery-attempts"| DLQ["Artemis dead-letter address"]
```

If Camel executes **3 route attempts per JMS delivery** and the broker allows **3 delivery attempts**, an external dependency can be called roughly **9 times** for the same request (exact count depends on configuration and exception types). Thus idempotency is mandatory, and timeouts must account for both *Camel retries* and *broker retries*.

### 6.1. `handled(true)` and `handled(false)` change the JMS outcome

Camel example:

```java
onException(IllegalArgumentException.class)
    .handled(true)
    .to("jms:queue:orders.invalid");
```

`handled(true)` tells Camel the exception **has been handled** inside the route. If this error-handling branch completes and the JMS transaction commits, the broker will not redeliver the original message due to that exception. This can be intentional for **permanent** errors, provided the rejection record is committed under the proper transaction.

Conversely:

```java
onException(IllegalStateException.class)
    .maximumRedeliveries(0)
    .handled(false);
```

The exception stays **unhandled**, propagating to the JMS rollback and redelivery boundary. If the broker lacks DLQ/attempt limits, a poison message can loop indefinitely.

**Do not place both snippets alongside generic handlers and assume code order always picks the right match for every exception.** Design `onException` precedence explicitly for your route and test each exception class. In the main lab, we intentionally **omit** `handled(true)` so the broker demonstrates its DLQ policy.

### 6.2. Camel's Dead Letter Channel differs from Artemis's DLQ

Camel's **Dead Letter Channel** is a **route error handler**: after route-level retries exhaust, Camel can send the exchange to a designated Camel endpoint. Artemis's **dead-letter address/queue** lives on the **broker**: messages move there after failed JMS deliveries per broker policy.

| Mechanism | Who decides? | When does the message move? | Warning |
|---|---|---|---|
| Camel `deadLetterChannel("jms:queue:...")` | Camel route error handler. | After Camel error handling/redelivery within an exchange. | Handler may mark the exchange handled, causing the JMS consumer to commit the original; verify transactions and target first. |
| Artemis `dead-letter-address` | Artemis broker policy. | After JMS delivery rollbacks exceed the limit. | Requires a queue binding on the target address; does not mean business success. |
| Application quarantine | Business code / Camel route explicitly. | When payload is classified non-retryable. | Avoid sending rejection and then accidentally rolling back the source. |

Do not name all three destinations `DLQ` if you cannot tell their origin apart. Dashboards should distinguish which queue comes from **Camel error handling**, which from **broker dead-lettering**, and which from **business rejection**.

## 7. Same problem with Spring Integration JMS

Spring Integration expresses pipelines not with Camel `from/to`, but with an **`IntegrationFlow`** of endpoints wired via Spring Messaging `MessageChannel`s. The JMS entry point is typically a **message-driven inbound channel adapter**; the JMS exit is an **outbound channel adapter**.

```mermaid
flowchart LR
    Q["Artemis<br/>orders.in"] --> A["JMS message-driven<br/>inbound adapter"]
    A --> C["DirectChannel<br/>invokes handler on same thread"]
    C --> T["Transformer<br/>validate + map"]
    T --> O["JMS outbound adapter"]
    O --> R["Artemis<br/>orders.accepted"]
    T -.->|"Unhandled exception"| A
    A -.->|"JMS rollback when container transacted"| Q
```

**Key point:** In the diagram, `DirectChannel` is **synchronous on the caller's thread**. Switching to `ExecutorChannel` or `QueueChannel` introduces a new handoff boundary; the inbound JMS adapter may complete receipt before downstream channel processing finishes. Never assume every `IntegrationFlow` rolls back to the JMS source the same way.

### 7.1. Dependencies for a *separate* Spring Integration project

Keep the same Spring Boot parent `3.3.5` and Java 17, but **do not add Camel starters**. Dependencies:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-integration</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.integration</groupId>
        <artifactId>spring-integration-jms</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-artemis</artifactId>
    </dependency>
</dependencies>
```

The Spring Boot BOM manages versions for Spring Integration/JMS and the Artemis client. You can reuse the `spring.artemis` section of `application.yml` from section 4.2, **omitting all `camel.springboot` keys**. Do not run the Camel app and the Spring Integration app simultaneously if both read `orders.in`, unless intentionally testing competing consumers.

### 7.2. `IntegrationFlow` with inbound and outbound adapters

Create `src/main/java/lab/integration/IntegrationJmsFlow.java`:

```java
package lab.integration;

import jakarta.jms.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.annotation.IntegrationComponentScan;
import org.springframework.integration.config.EnableIntegration;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.integration.jms.dsl.Jms;

@Configuration
@EnableIntegration
@IntegrationComponentScan
public class IntegrationJmsFlow {
    @Bean
    public IntegrationFlow ordersFlow(ConnectionFactory connectionFactory) {
        return IntegrationFlow.from(
                Jms.messageDrivenChannelAdapter(connectionFactory)
                    .destination("orders.in")
                    .configureListenerContainer(
                        container -> container.sessionTransacted(true)))
            // Synchronous flow; do not insert ExecutorChannel/QueueChannel.
            .<String, String>transform(payload -> {
                String[] fields = payload == null
                        ? new String[0]
                        : payload.split("\\|", -1);
                if (fields.length != 3 ||
                        !"ORDER".equals(fields[0]) ||
                        fields[1].isBlank()) {
                    throw new IllegalArgumentException(
                            "Invalid structure ORDER|id|status");
                }
                if ("TEMP".equals(fields[2])) {
                    throw new IllegalStateException(
                            "Downstream not ready");
                }
                if (!"OK".equals(fields[2])) {
                    throw new IllegalArgumentException(
                            "Unsupported status");
                }
                return "ACCEPTED|" + fields[1];
            })
            .handle(Jms.outboundAdapter(connectionFactory)
                    .destination("orders.accepted"))
            .get();
    }
}
```

In a Boot project with `@SpringBootApplication` in the same package, this registers a flow bean. `Jms.messageDrivenChannelAdapter` creates an inbound JMS consumer backed by a listener container, so do not add a separate `@JmsListener` on the same queue. `Jms.outboundAdapter` sends results to the target queue; this is a **one-way send** and does not wait for a downstream reply.

**Practical boundaries of the snippet:**

- `sessionTransacted(true)` on the inbound listener container causes exceptions from the **synchronous flow** to roll back the JMS receive, as long as the session remains healthy.
- The outbound JMS adapter is a separate send operation; **never claim send and receive are atomic solely because both use the same `ConnectionFactory`**. To ensure **receive + send share a JMS transaction**, explicitly configure a shared transaction manager/resource and test failures between the two steps, or use an outbox/coordinated pattern.
- `TEMP` is an intentional test failure. When broker policy allows, it redelivers; once past the limit, it moves to dead-letter. Spring Integration retries or an `errorChannel` can change when exceptions reach the inbound container.

### 7.3. `MessageChannel` choices can alter reliability

| Channel/handler in flow | Impact on delivery transaction | Notes |
|---|---|---|
| **`DirectChannel`** | Handler runs synchronously on the sender's thread; exceptions typically propagate back to inbound adapter. | Fits when business errors must roll back the JMS receive. |
| **`ExecutorChannel`** | Dispatches to another thread, creating an async boundary. | Inbound may complete/commit before downstream task runs; needs separate durability. |
| **`QueueChannel`** | Buffers messages into a Spring Integration queue for later polling. | In-memory channels do not become durable JMS queues; decouples receive transaction from business processing. |
| **`PublishSubscribeChannel`** | Can send to multiple subscribers and optionally use an executor. | Not equivalent to broker fan-out; must understand ack/error propagation and subscriber isolation. |
| **Error channel** | Receives `ErrorMessage` for observation or configured handling. | If the error is treated as handled without propagating to the JMS listener, the source message may commit. |

With Spring Integration, **choosing a channel is also choosing part of your delivery semantics**, not merely a code-organization style.

### 7.4. Adapters and gateways are different contracts

**Inbound/outbound channel adapters** fit **one-way** messaging: source queue → flow → destination queue. A **JMS outbound gateway** is used when a caller must send a request and **wait for a reply** over JMS, managing correlation IDs and reply destinations per configuration; it introduces timeouts, temporary/named reply queues, and the risk that a request processed while the reply was lost.

Do not turn every event flow into synchronous request–reply over the broker: a gateway blocked waiting for a reply holds threads/transactions and builds backlogs. Long-running workflows usually need correlation/state machines and asynchronous responses rather than blocking waits.

## 8. Integrating with ActiveMQ Classic: still JMS, different client

**You do not need to rewrite the whole Camel route or IntegrationFlow** just because the broker changes from Artemis to Classic, provided endpoints are JMS queues and the app uses a **compatible client/namespace**. However, provider configuration layers **are not interchangeable**:

| Item | Artemis in lab | ActiveMQ Classic |
|---|---|---|
| Broker config | `broker.xml` with addresses/queues, `address-settings`, dead-letter address. | `activemq.xml`, queue/topic destinations, KahaDB, destination policy/dead-letter strategy. |
| Spring Boot 3 integration | `spring-boot-starter-artemis`, `jakarta.jms.ConnectionFactory`. | `spring-boot-starter-activemq` with a **Jakarta-compatible** Classic client supported by the stack. |
| Concrete connection factory | `org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory`. | `org.apache.activemq.ActiveMQConnectionFactory` from the matching Classic client. |
| Retry/poison | Artemis `max-delivery-attempts` and `dead-letter-address` per source address. | Classic client redelivery policy and broker dead-letter strategy, per configuration. |
| Framework JMS path | `jms:queue:...` or `Jms.messageDrivenChannelAdapter`. | Same JMS component/adapter, though URIs, credentials, and provider behavior need verification. |

### 8.1. Spring Boot 3 uses Jakarta JMS

If moving the example to Classic on Spring Boot 3, choose the starter:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-activemq</artifactId>
</dependency>
```

And `application.yml`:

```yaml
spring:
  activemq:
    broker-url: tcp://127.0.0.1:61616
    user: ${ACTIVEMQ_USER}
    password: ${ACTIVEMQ_PASSWORD}
```

**Non-portable point:** Legacy ActiveMQ Classic 5.x clients using `javax.jms` are not compatible with Spring Framework 6 / Jakarta `ConnectionFactory`. Pick a **Jakarta-compatible Classic client** matching your Spring Boot and broker versions—never try to cast across packages or put both APIs on the classpath simultaneously.

If an environment must use a legacy `javax.jms` client, pick matching-generation Spring/Camel stacks or place a clear service boundary between them. Never mix `javax.jms` and `jakarta.jms` code in the same application assuming the interfaces are equivalent.

### 8.2. Do not copy DLQ and persistence settings across brokers

`<dead-letter-address>lab.DLA</dead-letter-address>` and `<max-delivery-attempts>3</max-delivery-attempts>` belong to **Artemis**, not `activemq.xml`. In Classic, rollback/redelivery policy is partly **client-side**, and dead-letter strategies live in Classic config. When migrating, verify DLQ source mappings, retry counts, subscription semantics, queue names/selectors, and transaction behavior on the target broker.

**Common discrepancy:** the Camel route / IntegrationFlow is unchanged, yet one broker sends failed messages to a differently named DLQ, or the Classic client has different redelivery behavior from Artemis. Never blame the processor solely because the Java route stayed identical.

## 9. Integration testing: verify the *transaction path*, not just output

Sending `ORDER|A-101|OK` once and seeing `ACCEPTED|A-101` is only a **happy-path** test; it does not prove retries, zero loss, or atomicity. With Camel or Spring Integration, run these tests on a **lab broker with clean queues**:

| Scenario | Action | Observation needed | Meaning |
|---|---|---|---|
| Success | Send `ORDER|A-101|OK`. | Output `orders.accepted` has the event; source delivery commits. | Wiring of connection, route/flow, and destinations works. |
| Transient error | Send `ORDER|A-102|TEMP`. | Exception from processor/transformer; JMS rollback and broker redelivery per policy. | No handler silently marks processing successful. |
| Retries exhausted | Keep `TEMP` failing until attempts run out. | Message leaves source and enters `lab.DLA::lab.DLQ`. | Artemis dead-letter address and queue binding are correct. |
| Schema error | Send `INVALID_PAYLOAD`. | Validation error is traced and follows designed error strategy. | No infinite retries on unfixable input. |
| Broker disconnect | Stop **lab** broker while route runs, then restart it. | Container/client recovery, connection metrics, and send/commit outcomes. | Separates connection recovery from message redelivery. |
| Error after outbound send | Inject fault after `orders.accepted`, before source completion in a separate test. | Duplicate output may appear if send/receive are not atomic. | Never claim atomicity just from using JMS on both endpoints. |
| Downstream DB writes before JMS commit | Write DB then simulate connection failure at commit boundary. | Source message may redeliver; business ID must not be written twice. | Proves need for DB/side-effect idempotency. |
| Test with async channel | Switch Spring Integration `DirectChannel` to `ExecutorChannel` in a separate test. | Failing task may fail to roll back an already-completed inbound delivery. | Async boundary changes failure propagation. |

### 9.1. A rollback test without shutting down the broker

In the main Camel route, payload `ORDER|A-102|TEMP` **always throws an exception**. With JMS transactions and broker DLQ configured, this gives a direct test without killing processes. Observe:

1. In Camel: how many times the processor runs for the same business ID, exception class, Camel `ExchangeId`.
2. In Artemis: source queue delivering/in-flight count, delivery count, redelivery delay, dead-letter queue depth.
3. In output queue: **no** `ACCEPTED|A-102`.
4. After max attempts exhaust: message sits in `lab.DLA::lab.DLQ` for triage.

Do not use `ExchangeId` as a business idempotency key: each JMS redelivery can create a new exchange. On producer retry, `JMSMessageID` can also change; carry a stable `requestId` in JMS properties/body and enforce it in the business store.

### 9.2. Receive–send atomicity test

If the system requires **receiving from queue A and sending to queue B in one local JMS transaction**, test by injecting a failure **between sending to B and committing the receive from A**:

```text
A: orders.in      B: orders.accepted
        |                 ^
        v                 |
  receive M1 -- transform -- send M2
        |
  [fault before JMS commit]
        |
  rollback/recovery
```

Expected outcome **when the same local JMS transaction genuinely covers both JMS operations**: rollback leaves no independently committed M2 in B, and M1 remains eligible for redelivery. If M2 appears in B after M1 rolls back, the two operations did not share the transaction you assumed, or another client/provider sent M2 independently.

**Limitation:** You cannot deduce the outcome of `commit()` from a client exception caused by disconnect; the broker may have committed while the response was lost. In production, use transaction outcome logging, business IDs, and reconciliation; in tests, combine broker management/journal inspection where available.

### 9.3. Idempotency when a route calls HTTP or a database

Consider a route `orders.in → validate → chargePayment → orders.accepted` with a dependency outside JMS:

```text
1. Camel/SI receives ORDER A-101 from broker.
2. chargePayment(A-101) succeeds at Payment Service.
3. JMS commit fails or process crashes.
4. Broker redelivers ORDER A-101.
5. Route calls chargePayment(A-101) again.
```

No single Camel or Spring Integration setting makes an HTTP call part of the same atomic transaction with Artemis. Pass `paymentRequestId` as an idempotency key to the Payment Service or persist business state with a unique constraint and reconciliation. When `send/commit` fails with an UNKNOWN outcome, never blindly retry a payment call before checking its status.

## 10. Operations: measure at the right layer and troubleshoot systematically

### 10.1. Useful correlated logging

Do not log only `Exception: ...`. Include these fields across producer, route/flow, and final consumer:

| Field | Purpose |
|---|---|
| `businessRequestId` | Identifies the same business request across producer retries and JMS redeliveries. |
| `JMSMessageID` | Identifies a specific JMS message; insufficient alone to prevent duplicate business requests. |
| `JMSCorrelationID` | Links request/reply or event chains when designed. |
| `routeId`/`flowId`, step | Pinpoints whether failure happened in inbound, transform, outbound, or downstream. |
| `deliveryCount`/`redelivered` if broker provides | Separates retry errors from fresh sends. |
| `transactionOutcome` | `COMMITTED` / `ROLLED_BACK` / `UNKNOWN`; never assume when commit loses its response. |
| `brokerEndpoint`, destination | Confirms messages hit the intended broker/address/queue. |
| `exceptionClass` and error code | Distinguishes validation errors from transport/transaction/dependency errors. |

Do not print entire payloads if messages contain PII, tokens, payment accounts, or sensitive data. For messages landing in the DLQ, enforce ACLs, retention, and an audit trail for browsing/replaying.

### 10.2. Layer-appropriate metrics

**Broker:** enqueue/dequeue counts, queue pending, delivering/in-flight, consumer count, redeliveries, expired and DLQ depth, resource usage.  
**Camel:** completed/failed exchanges, route latency, failing processors, thread pools, in-flight exchanges, and route state.  
**Spring Integration:** channel send/receive counts when instrumented, handler duration/errors, adapter/container state, channel queue depth if applicable.  
**Downstream:** DB transaction latency, HTTP timeouts, idempotency duplicate rates, circuit breakers, and connection pools.

A `started` route with zero matching broker consumers is still a deployment incident; a queue at `pending=0` does not prove all business effects completed if messages are still delivering or landed in output/DLQ.

### 10.3. Diagnostic runbook

| Symptom | Check first | Proper interpretation |
|---|---|---|
| Camel route receives no messages | Camel `jms` component, connection factory, endpoint URI, broker ACL/queue binding. | A running route annotation does not mean the JMS consumer connected to the right queue. |
| `No component found with scheme: jms` | Is `camel-jms-starter` present and a component named `jms` registered? | Camel core alone does not recognize the `jms:` URI scheme. |
| `ConnectionFactory` type-incompatibility error | Classpath `jakarta.jms`/`javax.jms`, Classic/Artemis client, Spring Boot major version. | Cannot be fixed by casting. |
| Message enters queue yet `orders.accepted` stays empty | Handler exception, destination name, queue ACL, transaction rollback, outbound adapter. | Inspect route exceptions and broker deliveries; do not guess the message vanished. |
| Invalid payload treated as success | Did Camel `handled(true)` or a Spring Integration error channel/handler swallow the error? | Inbound JMS transaction may commit even though business logic logged an error. |
| `TEMP` invoked more times than broker attempts | In-exchange Camel retries + broker redeliveries or producer retries. | Count each layer independently; bound retries that risk duplicate side effects. |
| After adding `ExecutorChannel`, redelivery stops on handler error | Async handoff split the transaction boundary. | Inbound may have committed before the task failed. |
| Broker redelivers a message already committed in DB | DB committed before JMS commit, or commit response lost. | Deduplicate by business ID; never assume the framework guarantees exactly-once. |
| Adding concurrent consumers causes out-of-order updates | Multiple parallel handlers without version locking or message grouping. | Concurrency affects ordering; design per entity key. |
| Message in DLQ while app logs "route handled" | Camel dead-letter/error handler and Artemis dead-letter policy can differ. | Check **which destination** received the failed message and the JMS commit state. |

### 10.4. High load and backpressure

Camel and Spring Integration can introduce extra buffers, thread pools, or channels between producer and consumer. When the broker or downstream slows down:

- Bound `concurrentConsumers` to DB/HTTP capacity.
- Avoid unbounded in-memory queues because they are **not durable**.
- Track memory, pending/in-flight counts, and outputs; do not measure throughput solely by started `from()` exchanges.
- If upstream is an HTTP API, apply rate limits, bounded work queues, and backoff; do not tie up unlimited HTTP threads on flow-controlled JMS sends.
- If events must survive application crashes, never hand off to async `ExecutorChannel`/`wireTap` without a confirmed durable handoff.

### 10.5. Controlled shutdown procedure

On receiving SIGTERM, mark readiness as not-ready, let Camel/Spring listener containers stop accepting new messages, wait for in-flight handlers during a grace period, and then close JMS connections. If a handler still has an uncommitted transaction when killed, the broker can redeliver after recovery. Never call `close()` directly on a framework-owned session from business threads.

Graceful shutdown is **not a way to move backlogs to the DLQ**; unconsumed messages remain safely in the source queue until a new instance comes up.

## 11. Design mistakes that slip past code review

### 11.1. Using `handled(true)` for every exception

```java
onException(Exception.class)
    .handled(true)
    .log("Error recorded");
```

With a transacted JMS consumer, Camel treats the exchange as handled; **JMS commit** can occur even though the business side effect failed. Use `handled(true)` only when taking an **explicit terminal action**: e.g., persisting a durable rejection record or reconciling the business state.

### 11.2. Offloading to background before commit

```java
from("jms:queue:orders.in")
    .to("seda:backgroundOrders"); // Async handoff; no longer in same scope.
```

With `seda`, the inbound route can complete without waiting for the downstream consumer. If the process crashes after the JMS consumer commits yet before the `seda` task finishes, work is lost at the application tier. If a durable handoff is required, use a second JMS queue with proper transaction/ack and business idempotency; do not treat `seda` as a durable broker.

### 11.3. Letting two frameworks compete on the same source queue

If both a Camel route and a Spring Integration inbound adapter target `orders.in`, the broker splits messages between them. A single message does **not** automatically flow through both pipelines. If both genuinely need every message, use **multicast/topics with subscription queues** or broker-level duplication to two queues per policy, and process each queue separately.

### 11.4. Assuming an exception from `send()` means definitely not sent

When outbound JMS `send()`/`commit()` throws because a network response was lost, the broker may already have accepted the message. Blind retries can produce duplicate outputs. Attach a stable `eventId`/`requestId` and enforce downstream idempotency; when JDBC is involved outside JMS, consider transactional outbox and inbox.

### 11.5. Treating correlation ID as "unique" without a contract

`JMSCorrelationID` is helpful for request–reply and tracing, but it acts as an idempotency key only if **producers and consumers agree on rules to generate, propagate, and retain it**. For events from multiple sources, maintain a dedicated `businessRequestId` or `eventId`, never assuming an arbitrary JMS header suffices for deduplication.

## 12. Scenario exercises and answers

**Exercise 1 — Trace a message's path yourself.** In the Camel route `from("jms:queue:orders.in").process(...).to("jms:queue:orders.accepted")`, `process` throws `IllegalStateException` and the route has no swallowing error handler. A transacted JMS consumer is active. What happens?

**Answer:** The exception propagates to the error boundary; if the session is still active, the JMS transaction rolls back. Artemis can redeliver the original message per `max-delivery-attempts`/`redelivery-delay` and eventually send it to the DLQ. Never call `message.acknowledge()` manually inside the processor.

**Exercise 2 — Misusing `handled(true)`.** A route added:

```java
onException(Exception.class)
    .handled(true)
    .log("Error recorded");
```

Afterwards the broker stopped redelivering messages even when side effects failed. Why?

**Answer:** Camel marks the exception as handled; once the exchange/transaction completes, the JMS consumer can commit the source message. Pick an explicit strategy: let exceptions propagate for broker retry, or deliberately quarantine within a proper transaction boundary before committing.

**Exercise 3 — Two retry layers can multiply.** Camel retries **2 additional times** after the first attempt; Artemis allows up to **3 delivery attempts** before DLQ. For a deterministic error, roughly how many times at most is the handler invoked?

**Answer:** Roughly **3 × 3 = 9 times** if each JMS delivery runs one initial attempt plus two Camel retries. This is a simple-case model, not a guarantee of HTTP side-effect counts: exception class, recoverability, rollbacks, transactions, and timing can reduce or vary the actual count.

**Exercise 4 — Source queue has two IntegrationFlows.** Flow A and flow B both have JMS inbound adapters pointing to `orders.in`. Will every message be processed by both?

**Answer:** No. Both adapters are **competing consumers** on the same queue. If both services must receive a copy, design routing/fan-out with separate queues/subscriptions.

**Exercise 5 — Why did `ExecutorChannel` alter acknowledgment?** Initially Spring Integration used a synchronous flow and transformer exceptions triggered JMS rollback. After inserting an `ExecutorChannel` before the transformer, messages were sometimes treated as processed by the broker even when the transformer failed.

**Answer:** The executor introduces an asynchronous boundary. The inbound JMS adapter can complete and commit right after placing the task onto the channel; exceptions thrown later on the worker thread cannot roll back the inbound consumer's session. Use a durable handoff or redesign the transaction/ack boundary.

**Exercise 6 — No messages seen in DLQ.** The broker has `dead-letter-address=lab.DLA`, yet the app reading `Queue("lab.DLQ")` sees an empty queue. What should you check?

**Answer:** Confirm address `lab.DLA` actually binds queue `lab.DLQ`; when address and queue names differ, browse using FQQN `lab.DLA::lab.DLQ`. Also verify the message actually exceeded delivery attempts, did not expire via TTL, and was not committed via `handled(true)`.

**Exercise 7 — Migrating from Artemis to Classic.** A team replaces `spring-boot-starter-artemis` with legacy `activemq-client:5.x`, keeps Spring Boot 3, and imports `jakarta.jms.ConnectionFactory`. Why does this fail?

**Answer:** Legacy Classic clients implement `javax.jms` rather than `jakarta.jms`; they are distinct Java types. Pick a Jakarta-compatible Classic starter/client managed by Boot 3, and verify Classic redelivery/DLQ and broker settings.

**Exercise 8 — Payment side effect completed, JMS commit outcome unknown.** An operator sees M1 redelivered. Should the payment call be invoked again just because Camel logged an error?

**Answer:** No. Query payment status by `paymentRequestId` and enforce idempotency at the Payment Service. A JMS transaction does not coordinate atomically with HTTP. A retried exchange does not prove the earlier side effect did not happen.

## 13. Pre-deployment checklist

- [ ] Choose **one** primary approach: Camel route or Spring Integration flow; avoid two pipelines unintentionally competing on the same queue.
- [ ] Pick the matching **Java/JMS API namespace** (`jakarta.jms` for Boot 3), broker client, and compatible BOM.
- [ ] Verify the broker runtime actually has source/output queues, proper address/routing types, send/consume permissions, and DLQ bindings.
- [ ] Use a **consistent** connection factory/transaction manager for JMS operations meant to share a local transaction; write rollback tests when outbound send fails.
- [ ] Verify explicitly which exceptions **propagate**, which are **handled**, and whether failed messages go to broker DLQ or application quarantine.
- [ ] Count retries across **both framework and broker**; tune delays and max attempts to avoid retry storms.
- [ ] Never offload non-durable work to `seda`, `ExecutorChannel`, or a thread pool and commit inbound early.
- [ ] Attach business idempotency keys on producers/consumers and handle duplicates when JMS commit outcome is UNKNOWN.
- [ ] Size concurrency, prefetch/credits, queue backpressure, and downstream capacity; measure throughput and errors at each layer.
- [ ] Have dashboards for pending/in-flight counts, consumer count, route/flow errors, DLQ, message age, and an access-controlled replay process.
- [ ] Test broker/app restarts, handler exceptions, network failures, DB commit before JMS commit, and shutdown while in-flight.

## 14. Key takeaways

**Apache Camel** expresses integration pipelines via **routes and endpoints**; **Spring Integration** expresses them via **inbound/outbound adapters, channels, and handlers**. Both help wire ActiveMQ to business code, yet **neither replaces JMS transactions, broker redelivery/DLQ, or idempotency**.

With Camel, pay attention to `camel-jms`, `RouteBuilder`, `JmsTransactionManager`, `onException`, and Camel retry limits. With Spring Integration, pay attention to `Jms.messageDrivenChannelAdapter`, `IntegrationFlow`, `DirectChannel` vs. asynchronous channels, and how errors propagate back to the listener container. On either ActiveMQ Classic or Artemis, reliability is determined not by how concise the framework configuration is, but by **when a message is considered complete, how far errors propagate, and whether side effects tolerate re-execution**.
