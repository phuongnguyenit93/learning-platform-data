# Consuming from Multiple Queues and Allocating Consumers Across Queues

In **Spring AMQP**, an application does not necessarily consume messages from only one queue. For example, an order-processing service may need to listen simultaneously to **orders.priority** (fast-response work) and **orders.normal** (standard work). Both are routed by RabbitMQ through an **exchange and bindings**, and then one or more listener containers invoke **@RabbitListener** to process them.

The crucial question is not merely listing two queue names, but **how many consumers are created for each queue, how they share processing threads, and how capacity is allocated when the two queues carry uneven loads**. That depends on the listener container type:

- **SimpleMessageListenerContainer (SMLC):** a single consumer worker can subscribe to multiple queues; worker count is configured via **concurrentConsumers**, **maxConcurrentConsumers**, or the **concurrency** attribute.
- **DirectMessageListenerContainer (DMLC):** creates **dedicated consumers per queue**; consumers **per queue** are configured via **consumersPerQueue**.

This lesson belongs to the **Listener container** chapter of the **SPRING_AMQP** module: learning RabbitMQ integration with **RabbitTemplate**, **@RabbitListener**, exchanges/queues/bindings, while examining ACK, retry, dead-lettering, transactions, and monitoring to build reliable asynchronous processing.

After this lesson, you will be able to:

1. Configure **a single @RabbitListener listening to multiple queues** and identify which queue a message originated from.
2. Accurately distinguish **SMLC concurrency** from **DMLC consumersPerQueue**.
3. Estimate consumer/subscription counts, channels, and parallelism for one or multiple instances.
4. Choose between **one shared listener** and **multiple separate listeners** when queues require different priorities or resources.
5. Tune **prefetch, ACK, and retry**, add/remove queues at runtime, and monitor backlog and consumer counts.

## 1. What Does Multiple Queues Mean in RabbitMQ?

A producer sends messages to an **exchange**, not directly "to a listener." The exchange uses **bindings** and **routing keys** to select which queue receives each message. The listener container registers consumers on one or more corresponding queues.

~~~mermaid
flowchart LR
    P["Publisher / RabbitTemplate"] --> E{"Direct exchange<br/>lab.orders.events"}
    E -->|"order.priority"| Q1[("lab.orders.priority")]
    E -->|"order.normal"| Q2[("lab.orders.normal")]
    Q1 --> LC["One listener container<br/>listening to both queues"]
    Q2 --> LC
    LC --> H["@RabbitListener<br/>process message"]
~~~

In this model:

1. Messages with key **order.priority** arrive at the priority queue.
2. Messages with key **order.normal** arrive at the normal queue.
3. The same listener method can receive deliveries from **both queues**.
4. Each message still belongs to **one specific queue**, with its own Ready/Unacked/ACK lifecycle.
5. If one event is routed to **two queues**, each queue holds an independent copy; consumers on the two queues can process the same event for different purposes.

**Key point to remember:** a listener consuming from two queues **does not mean RabbitMQ splits messages evenly between the two queues**. Which queue a message enters is decided by **exchanges and bindings**. The container only decides which consumer receives and processes messages **already in a queue**.

### Two Configurations with Different Meanings

| Topology | Meaning |
| --- | --- |
| **One queue, multiple consumers** | Consumers **compete** to receive messages from the same queue to share load |
| **Two queues, one shared listener** | One handler receives messages from both queues; each queue still has container consumer subscriptions |
| **Two queues, two separate listeners** | Each queue has its own container/handler; concurrency, retry, ACK, and executors can differ |
| **One fanout exchange, two queues** | The same event is copied into two queues; consumers process independently |
| **Two queues with Single Active Consumer** | Each queue has **its own single active consumer**; remaining consumers on each queue stand by |

## 2. Distinguishing Simple and Direct Before Setting Concurrency

Spring AMQP offers two common container types for RabbitMQ AMQP 0-9-1.

### 2.1. SimpleMessageListenerContainer (SMLC)

SMLC uses an **internal queue** to pass deliveries from the RabbitMQ Java client to Spring **consumer worker threads**. One worker can subscribe to **all queues** configured on the container, using one channel for that queue set.

~~~mermaid
flowchart TD
    Q1[("orders.priority")] --> C1["SMLC consumer 1<br/>subscribed to both queues"]
    Q2[("orders.normal")] --> C1
    Q1 --> C2["SMLC consumer 2<br/>subscribed to both queues"]
    Q2 --> C2
    C1 --> H["Same handler"]
    C2 --> H
~~~

Tune SMLC with **concurrentConsumers** and **maxConcurrentConsumers**. As load grows, SMLC can scale workers up to the maximum based on activity and timing thresholds; when idle, it scales back down. This is **container-wide scaling**, not an explicit allocation like "4 dedicated workers for priority, 1 dedicated worker for normal."

### 2.2. DirectMessageListenerContainer (DMLC)

DMLC invokes the listener using RabbitMQ Java client threads, without SMLC's intermediate queue. Each queue gets its own dedicated consumers; the count per queue is set via **consumersPerQueue**.

~~~mermaid
flowchart TD
    Q1[("orders.priority")] --> P1["Priority consumer 1"]
    Q1 --> P2["Priority consumer 2"]
    Q2[("orders.normal")] --> N1["Normal consumer 1"]
    Q2 --> N2["Normal consumer 2"]
    P1 --> H["Same handler"]
    P2 --> H
    N1 --> H
    N2 --> H
~~~

For example, **consumersPerQueue=2** with two queues creates **two consumers on each queue**, totaling **four consumers**. Each DMLC consumer uses its own channel. DMLC **lacks SMLC-style min/max auto-scaling**; you can change `consumersPerQueue` via API or split into multiple containers to assign different capacities.

### 2.3. Key Comparison Table

| Criterion | SMLC | DMLC |
| --- | --- | --- |
| Concurrency unit | Worker count for the **whole container** | Consumer count **per individual queue** |
| Primary config | concurrentConsumers, maxConcurrentConsumers | consumersPerQueue |
| Example @RabbitListener concurrency | **"2"** or **"2-4"** | **"2"**; do not use range "2-4" |
| One consumer and multiple queues | One worker receives deliveries from all configured queues | One consumer binds to **one queue** |
| Channel | One channel per worker even when listening to multiple queues | Each per-queue consumer uses its own channel |
| Processing dispatch | Through internal queue to Spring worker | Directly from RabbitMQ client thread |
| Auto-scaling by load | Possible when max and triggers are configured | Not min/max style; adjust consumersPerQueue |
| Adding/removing queues at runtime | May cancel/recreate **all consumers** after draining prefetched messages | Adds/cancels consumers only for the changed queue with minimal impact on others |
| SMLC `batchSize` and `consumerBatchEnabled` | Supported | Not the exact same feature; DMLC has separate `messagesPerAck` |

**Neither type is always better.** Choose based on concurrency control needs, queue count, runtime topology changes, batching, latency, and monitoring requirements.

## 3. Consumer Count Examples: Compute Correctly Before Scaling

Suppose **one instance** listens to **3 queues**: Q1, Q2, Q3.

| Configuration | App workers/consumers | Subscriptions per queue | Total broker subscriptions | Typical channels |
| --- | --- | --- | --- | --- |
| SMLC concurrency = 1 | 1 worker | 1 | 3 | 1 channel for the worker |
| SMLC concurrency = 2 | 2 workers | 2 | 6 | 2 channels for 2 workers |
| SMLC concurrency = 2-4 | 2–4 workers by load | 2–4 | 6–12 | 2–4 channels |
| DMLC consumersPerQueue = 1 | 3 dedicated consumers | 1 | 3 | 3 channels |
| DMLC consumersPerQueue = 2 | 6 dedicated consumers | 2 | 6 | 6 channels |

*Numbers above assume all queues exist, containers are started, subscriptions succeed, and no other instances exist.*

**Why can the same "6 consumers" shown on the broker behave differently under load?** With SMLC concurrency=2, **two workers** process deliveries from all three queues, whereas DMLC consumersPerQueue=2 has **six queue-specific consumers** sharing the RabbitMQ client thread pool. You cannot infer true processing thread count solely from the **Consumers** number in the Management UI.

If you deploy **3 replicas** of the same app, subscription counts typically **multiply by the replica count**. For example, DMLC 2 consumers/queue × 3 queues × 3 replicas = **18 subscriptions** system-wide, with **6 registered consumers** per queue. Final numbers also depend on connected pods, queue errors, rebalancing, or SAC.

### Concurrency Is Not Priority Ordering

Configuring multiple consumers **does not guarantee** messages in the priority queue are processed before messages in normal. Two queues do not share a global FIFO order; the broker delivers based on subscriptions and prefetch, while completion time depends on actual task duration. If priority is an SLA requirement, design prioritized processing with **isolated resources**, scheduling, or appropriate queue topology rather than relying on queue names alone.

## 4. Preparing the Project and Two-Queue Topology

The examples below use **Java 17 + Spring Boot 3.x + Spring AMQP 3.x**, RabbitMQ AMQP 0-9-1, and lab credentials. In Spring Boot 3.x, Gradle dependency:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
}
~~~

With Maven:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

**Version note:** Spring Boot 4.x reorganizes RabbitMQ starters, e.g., **spring-boot-starter-rabbitmq** for AMQP 0-9-1. Listener container APIs must be verified against the exact Spring AMQP/Boot version your project uses; this setup intentionally targets Boot 3.x.

Local connection settings in **application.yml**:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: app
    password: local_dev_password
    virtual-host: /
~~~

The username and password are for lab illustration only; matching user/vhost must exist on the broker. Production should source secrets from a dedicated secure configuration.

### 4.1. Declaring Exchange, Queues, and Bindings

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableRabbit
public class MultiQueueTopology {
    public static final String EXCHANGE = "lab.orders.events";
    public static final String PRIORITY_QUEUE = "lab.orders.priority";
    public static final String NORMAL_QUEUE = "lab.orders.normal";
    public static final String PRIORITY_KEY = "order.priority";
    public static final String NORMAL_KEY = "order.normal";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue priorityQueue() {
        return QueueBuilder.durable(PRIORITY_QUEUE).build();
    }

    @Bean
    Queue normalQueue() {
        return QueueBuilder.durable(NORMAL_QUEUE).build();
    }

    @Bean
    Binding priorityBinding(
            @Qualifier("priorityQueue") Queue queue,
            @Qualifier("ordersExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(PRIORITY_KEY);
    }

    @Bean
    Binding normalBinding(
            @Qualifier("normalQueue") Queue queue,
            @Qualifier("ordersExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(NORMAL_KEY);
    }
}
~~~

These beans describe topology. With an active **RabbitAdmin** and sufficient RabbitMQ permissions, Spring AMQP normally declares the exchange/queues/bindings when the connection opens. Check **RabbitMQ Management → Exchanges, Queues, Bindings** before testing; declaring Java beans does not guarantee the broker already has the resources.

### 4.2. Publisher Sending to the Right Queue via Routing Key

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class MultiQueuePublisher {
    private final RabbitTemplate rabbitTemplate;

    public MultiQueuePublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void sendPriority(String orderId) {
        rabbitTemplate.convertAndSend(
                MultiQueueTopology.EXCHANGE,
                MultiQueueTopology.PRIORITY_KEY,
                "priority:" + orderId
        );
    }

    public void sendNormal(String orderId) {
        rabbitTemplate.convertAndSend(
                MultiQueueTopology.EXCHANGE,
                MultiQueueTopology.NORMAL_KEY,
                "normal:" + orderId
        );
    }
}
~~~

These are **two routing keys**, not two `ConnectionFactory` beans or two `RabbitTemplate`s. The exchange routes each message to the right queue per binding. To stay focused on the lesson goal, we use String payloads; when moving to JSON DTOs, configure a matching **MessageConverter** and schema.

## 5. One @RabbitListener Receiving from Multiple Queues

Spring AMQP lets you declare an **array of queue names** in the **@RabbitListener** annotation:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Component;

@Component
public class MultiQueueOrderListener {

    @RabbitListener(
            id = "multiQueueOrders",
            queues = {
                    MultiQueueTopology.PRIORITY_QUEUE,
                    MultiQueueTopology.NORMAL_QUEUE
            })
    public void handle(
            @Payload String payload,
            @Header(AmqpHeaders.CONSUMER_QUEUE) String queue) {

        System.out.printf("[queue=%s] %s%n", queue, payload);
    }
}
~~~

**Meaning:**

- The framework creates **one listener endpoint/container** for this method.
- The container registers consumers on **both queues** according to SMLC or DMLC semantics.
- **AmqpHeaders.CONSUMER_QUEUE** tells you which queue the delivery came from.
- The body is converted to String using the configured **MessageConverter**.
- If the container is in **AUTO acknowledge** mode, it ACKs when the handler completes normally; failures follow container policy.

You can also receive raw **MessageProperties**:

~~~java
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(queues = {
    MultiQueueTopology.PRIORITY_QUEUE,
    MultiQueueTopology.NORMAL_QUEUE
})
public void inspect(String payload, MessageProperties properties) {
    System.out.println("queue=" + properties.getConsumerQueue());
    System.out.println("routingKey=" + properties.getReceivedRoutingKey());
    System.out.println("payload=" + payload);
}
~~~

This is an **alternative** to the previous listener—do not run both subscribed to the same two queues just to observe: they become competing consumers, so each method receives only **a portion** of messages.

### Branching by Queue Without Relying on Content

~~~java
if (MultiQueueTopology.PRIORITY_QUEUE.equals(queue)) {
    // Apply priority processing policy.
} else if (MultiQueueTopology.NORMAL_QUEUE.equals(queue)) {
    // Apply normal processing policy.
} else {
    throw new IllegalArgumentException("Unknown source queue: " + queue);
}
~~~

This snippet lives **inside the handle method**, using the `queue` variable injected via **@Header**. Never inspect payloads for a **priority:** prefix to guess the queue when the broker already provides reliable queue metadata on delivery. However, queue name is **not a tenant authentication or business authorization mechanism**; you must still validate messages and application permissions.

### Same Method, No Global Ordering

If the priority queue holds P1, P2 and the normal queue holds N1, N2, the container may interleave them:

~~~text
priority.queue: P1 -> P2
normal.queue:   N1 -> N2

One of many possible execution schedules:
P1, N1, N2, P2
~~~

There is no guarantee that P1/P2 finish before N1/N2, or that business tasks complete in order simply because one annotation listens to both queues. With multiple consumers and large prefetch, completion order diverges even further from broker delivery order.

## 6. Option A: SimpleMessageListenerContainer

If the application needs a shared worker pool processing messages from multiple queues and wants SMLC min/max scaling, configure **application.yml** on Spring Boot 3.x:

~~~yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 5
        acknowledge-mode: auto
~~~

With the listener from section 5, SMLC starts roughly **2 workers**, each subscribing to **both queues**. When load persists and meets container scaling conditions, workers can scale up to **4** and gradually back down when idle.

**Distinguish clearly:**

- **concurrency=2** does not mean 1 worker for priority and 1 worker for normal.
- Nor does it mean "priority gets 2 workers and normal gets 2 separate workers."
- Every SMLC worker can receive deliveries from **both queues**. Thus heavy priority queue load can occupy workers and delay the normal queue.
- In RabbitMQ Management, you will see roughly **2 consumer subscriptions per queue** when stable; JVM worker count remains **2**.

### How Does SMLC Scale?

When **maxConcurrentConsumers** exceeds **concurrentConsumers**, SMLC monitors active/idle cycles to add or remove consumers. Properties such as **consecutiveActiveTrigger**, **startConsumerMinInterval**, **consecutiveIdleTrigger**, and **stopConsumerMinInterval** govern this behavior.

**It is not a per-queue autoscaler.** If priority is heavily loaded while normal is nearly empty, the algorithm reacts primarily to **whole-container** activity rather than dedicating a fixed worker pool exclusively to priority.

You can override concurrency per **@RabbitListener** when using SMLC:

~~~java
@RabbitListener(
    id = "multiQueueOrders",
    queues = {
        MultiQueueTopology.PRIORITY_QUEUE,
        MultiQueueTopology.NORMAL_QUEUE
    },
    concurrency = "2-4"
)
public void handle(String payload) {
    // ...
}
~~~

This illustrates an **alternative to the annotation in section 5**. With SMLC, **"2-4"** means min=2, max=4. The annotation value **overrides** concurrency inherited from the listener factory for that listener.

### When SMLC Fits

- Multiple queues share the **same processing style** and do not require distinct per-queue resource quotas.
- You want auto-scaling between container min/max bounds.
- You need SMLC-oriented batching/receive features.
- The queue list does not change constantly at runtime, or recycling consumers when updating the queue list is acceptable.

## 7. Option B: DirectMessageListenerContainer

If you want a **deterministic consumer count per queue**, configure the Direct container:

~~~yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        consumers-per-queue: 2
        prefetch: 5
        acknowledge-mode: auto
~~~

With **two queues**, DMLC creates **2 consumers for priority** and **2 consumers for normal**, totaling **4 consumers** in the instance. Each consumer has its own channel. Changing the queue count changes total consumers:

~~~text
2 queues x 2 consumers/queue = 4 consumers
5 queues x 2 consumers/queue = 10 consumers
10 queues x 2 consumers/queue = 20 consumers
~~~

**Budget resources carefully:** many consumers/channels increase memory and management overhead on both application and broker. DMLC lacks SMLC's **concurrentConsumers → maxConcurrentConsumers** auto-scaling. DMLC processing threads depend on the RabbitMQ Java client's executor, so **consumer count does not automatically equal distinct physical threads**; monitor the thread pool when raising `consumersPerQueue`.

### Setting Concurrency per Direct Listener

Setting **@RabbitListener(concurrency="3")** on a listener backed by a Direct factory sets **consumersPerQueue=3** for **each queue** that listener watches:

~~~java
@RabbitListener(
    id = "multiQueueOrders",
    queues = {
        MultiQueueTopology.PRIORITY_QUEUE,
        MultiQueueTopology.NORMAL_QUEUE
    },
    concurrency = "3"
)
public void handle(String payload) {
    // ...
}
~~~

Provided both queues exist and connections are healthy, each queue gets **3 consumers**, totaling 6. Never use **"2-4"** with Direct: min/max range syntax belongs to **Simple containers**, not **consumersPerQueue**.

### When DMLC Fits

- You want a predictable **n consumers per queue**.
- Queues may be added/removed at runtime and you want to avoid recycling consumers on unaffected queues.
- You want to bypass SMLC's internal handoff queue.
- You do not need SMLC-only batch features and are ready to manage DMLC/Java client concurrency.

### Practical Comparison with Two Queues

Suppose both queues have a backlog:

| Setting | Priority | Normal | What NOT to infer |
| --- | --- | --- | --- |
| SMLC concurrency=2 | Two workers can consume | Those same two workers can consume | There are no two independent worker groups |
| DMLC consumersPerQueue=2 | Two dedicated consumers | Two different dedicated consumers | Does not guarantee enough CPU to run all four simultaneously |
| DMLC consumersPerQueue=4 | Four consumers | Four consumers | Scales both queues identically, even low-traffic queues |

**Note:** both models may display the same **2 Consumers** per queue in the Management UI, yet their execution models differ. Inspect **worker threads, channel counts, throughput, and latency** together.

## 8. For Uneven Allocation: Split Listeners by Queue

A multi-queue listener applies one concurrency policy across its queue set. If priority needs more resources than normal, the **cleanest approach** is usually declaring **two listener endpoints**, each reading one queue with its own concurrency.

Example on **DMLC** where priority needs 4 consumers and normal needs only 1:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SeparatedOrderListeners {
    private final OrderWorkService workService;

    public SeparatedOrderListeners(OrderWorkService workService) {
        this.workService = workService;
    }

    @RabbitListener(
            id = "priorityOrderListener",
            queues = MultiQueueTopology.PRIORITY_QUEUE,
            concurrency = "4")
    public void processPriority(String payload) {
        workService.handlePriority(payload);
    }

    @RabbitListener(
            id = "normalOrderListener",
            queues = MultiQueueTopology.NORMAL_QUEUE,
            concurrency = "1")
    public void processNormal(String payload) {
        workService.handleNormal(payload);
    }
}
~~~

This snippet assumes your application defines an **OrderWorkService** bean. The two methods get two infrastructure-created containers; the service class is omitted because business logic varies by project.

When **spring.rabbitmq.listener.type=direct**, `concurrency="4"` means **4 consumers on the priority queue** and `concurrency="1"` means **1 consumer on the normal queue**. If switched to SMLC, each annotation sets **that container's dedicated worker count for its queue**; both endpoints remain isolated.

**Important:** the two listeners here are an **alternative** to **MultiQueueOrderListener** in section 5. Do not run both approaches simultaneously when testing allocation, or the broker will register extra unexpected consumers.

### Configuring Two Separate Factories

When priority and normal require **distinct ACK, prefetch, or retry policies**, declare two listener container factories and select them via **containerFactory** on each annotation.

Example with SMLC and Spring Boot 3.x, preserving base Boot settings via configurer:

~~~java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderListenerFactories {

    @Bean("priorityListenerFactory")
    SimpleRabbitListenerContainerFactory priorityFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setConcurrentConsumers(4);
        factory.setPrefetchCount(2);
        return factory;
    }

    @Bean("normalListenerFactory")
    SimpleRabbitListenerContainerFactory normalFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setConcurrentConsumers(1);
        factory.setPrefetchCount(10);
        return factory;
    }
}
~~~

Attach to endpoints:

~~~java
@RabbitListener(
    queues = MultiQueueTopology.PRIORITY_QUEUE,
    containerFactory = "priorityListenerFactory"
)
public void priority(String payload) {
    // ...
}

@RabbitListener(
    queues = MultiQueueTopology.NORMAL_QUEUE,
    containerFactory = "normalListenerFactory"
)
public void normal(String payload) {
    // ...
}
~~~

When using this approach, **do not add an overriding `concurrency` attribute** on the annotation if you want to keep the factory's setting. One application can define multiple listener factories; the factory named on the annotation is the one governing that listener.

### When Does Splitting Make Sense?

| Need | Recommendation |
| --- | --- |
| Two queues with identical SLA and handler logic | One multi-queue `@RabbitListener` may suffice |
| Priority needs 4 consumers, normal needs 1 | Two endpoints with separate concurrency |
| One queue needs low prefetch and one needs high prefetch | Separate factories or separate containers |
| One queue needs different retry/DLQ rules from the other | Split listeners for clear policy control |
| Want to prevent priority backlogs from starving normal on SMLC | Split containers and resources; measure real CPU/threads |
| Want fewer consumers across dozens of low-volume queues | Re-evaluate SMLC vs. DMLC; avoid setting large `consumersPerQueue` out of habit |

Splitting containers improves management isolation, yet **does not provide strict resource isolation** if containers still share the same process, executor, connection, CPU, or database pool. For truly divergent SLAs, consider separate service deployments or infrastructure resources.

## 9. Prefetch and Load Distribution: Why Multiple Consumers Still Run Unevenly

RabbitMQ uses **prefetch** to cap how many unacknowledged messages the broker can deliver to a consumer under QoS settings. When one consumer holds many unacked deliveries, those messages sit in its waiting/processing buffer, leaving another consumer idle without access to messages already pushed to the first.

Illustrative example:

~~~text
Queue A has 10 messages

Consumer C1, prefetch=10:
  receives many messages and keeps them Unacked

Consumer C2 joins later:
  cannot receive messages already dispatched to C1
~~~

With multiple queues, prefetch interacts with subscription counts and how the container pulls messages. Even when one method handles A and B, **there is no guarantee of a 50/50 CPU split** between queues, especially if one queue has high publish volume or slow processing.

| Prefetch | Pros | Cons |
| --- | --- | --- |
| **1** | Few Unacked messages per consumer; usually improves fairness and ordering visibility | More round-trips/overhead; may reduce throughput |
| **5–20** | Reasonable starting point for average tasks | One consumer can buffer several messages before ACKing |
| **Very large** | Can boost throughput for fast, uniform tasks | Easily inflates Unacked/memory, uneven distribution, and redelivery blast radius on failure |

**No single prefetch number fits every system.** Measure processing time, payload size, network latency, concurrency, ordering requirements, and ACK rate. Modern Spring AMQP versions default to prefetch > 1; in the lab, we deliberately set 5 or 1 for easier observation.

### Understanding Prefetch Scope Correctly

RabbitMQ AMQP 0-9-1 applies prefetch per consumer subscription, whereas SMLC and DMLC build channels and subscriptions under two different models. Never compute a single Unacked figure solely from **worker count**. Inspect **Consumer count, Unacked, and effective prefetch** in RabbitMQ Management while measuring per-queue latency.

### ACK and Message Redelivery

In Spring's **acknowledge-mode: auto**:

1. The container invokes the handler with the message.
2. The handler returns normally.
3. The container ACKs the delivery per configuration.
4. If the handler throws an error, the container/error handler decides reject/requeue per policy.

**Spring AUTO is not AMQP no-ack.** If manual ACK is required, configure **MANUAL** and explicitly invoke `basicAck`/`basicNack` with the matching delivery tag and channel. Never add manual ACK calls inside the AUTO example above, as double-ACKing causes errors.

With multiple queues and consumers, parallel processing can make completion order differ from publish order. If ordered processing is required on **a single queue**, consider low prefetch, bounded concurrency, or **Single Active Consumer**; still design idempotency and sequence checks for redeliveries.

## 10. How Errors on One Queue Can Affect Another Queue

Suppose a shared listener calls an external API, and tasks from **orders.priority** encounter transient errors requiring long retries.

~~~mermaid
flowchart TD
    Q1[("Priority backlog")] --> H["One shared listener"]
    Q2[("Normal backlog")] --> H
    H --> R{"Priority processing times out"}
    R --> W["Prolonged retry/backoff"]
    W -.->|"Occupies active worker"| H
    H --> OK["Normal messages may have to wait"]
~~~

With SMLC, the same worker pool processes deliveries from all queues, so slow work on one queue delays others. With DMLC, consumers are created per queue, yet **the same process, client executor, or database pool** can still experience contention if asynchronous or blocking work is unbounded.

### Do Not Use One Retry Strategy for Every Error

| Error type | Handling approach |
| --- | --- |
| External API temporarily unavailable | Bounded retry with backoff; consider delayed retry queues |
| Malformed JSON or invalid headers | Classify as unrecoverable; infinite retries will never heal it |
| Database overloaded | Protect connection pool, shed/pace load, apply backpressure |
| Consumer loses connection before ACK | Expect redelivery; enforce idempotent handling |
| Wrong routing/binding causing missing events | Inspect publisher confirms/returns and topology instead of blaming the listener |

A **Dead-letter exchange (DLX)** routes dead-lettered messages off the main queue when configured properly. It does not appear automatically simply because you have two queues. If **defaultRequeueRejected=true** or unbounded retries are enabled, a poison message can loop endlessly, starving capacity for other queues.

### Idempotency Contract Across Multiple Queues

When the same event appears on **multiple queues** serving independent groups, deduplication must normally be scoped by **business consumer + eventId**. Using a single global `eventId` key to block all consumers can wrongly drop processing for another business group.

When a consumer triggers redelivery due to crashing before ACK, preserve a stable `eventId`. High concurrency or DMLC with many consumers never creates exactly-once automatically.

## 11. Adding and Removing Queues While the Application Is Running

Spring AMQP lets a listener container add or remove listened queue names at runtime when supported by the version and container type. Typical APIs: **addQueueNames(...)**, **addQueues(...)**, **removeQueueNames(...)**, **removeQueues(...)**.

**Key difference:**

- **SMLC:** when changing the queue list, it typically **cancels and recreates all consumers** after processing already-prefetched messages. Unchanged queues may still see a brief pause.
- **DMLC:** adds/removes **only the consumers of the affected queue**, avoiding cancelling consumers on unchanged queues.

If you frequently add tenant queues, shard queues, or routing partitions at runtime, this is an operational advantage of DMLC.

### 11.1. Finding the Listener Container via the Registry

Containers generated from annotations are not direct application beans; they are managed by **RabbitListenerEndpointRegistry**. When the annotation has **id = "multiQueueOrders"** as in section 5, you can retrieve the container by ID:

~~~java
import org.springframework.amqp.rabbit.listener.AbstractMessageListenerContainer;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Service;

@Service
public class ListenerQueueMembership {
    private final RabbitListenerEndpointRegistry registry;

    public ListenerQueueMembership(RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void addQueue(String queueName) {
        MessageListenerContainer container =
                registry.getListenerContainer("multiQueueOrders");

        if (!(container instanceof AbstractMessageListenerContainer amlc)) {
            throw new IllegalStateException(
                    "Listener multiQueueOrders is unavailable");
        }

        amlc.addQueueNames(queueName);
    }

    public void removeQueue(String queueName) {
        MessageListenerContainer container =
                registry.getListenerContainer("multiQueueOrders");

        if (!(container instanceof AbstractMessageListenerContainer amlc)) {
            throw new IllegalStateException(
                    "Listener multiQueueOrders is unavailable");
        }

        amlc.removeQueueNames(queueName);
    }
}
~~~

This code uses Java 17 syntax and Spring AMQP 3.x APIs to demonstrate updating subscriptions. **Never** expose an unauthenticated public HTTP API allowing arbitrary `add`/`remove` calls: queue names must be validated/authorized against topology, and production rollouts need authorization and synchronization across replicas.

### 11.2. Adding a Queue Name Does Not Create the Queue

**addQueueNames("lab.orders.new")** tells the container to attempt to **subscribe to consume from that queue**; it **does not replace** declaring the queue and binding. Before adding a queue:

1. Confirm the queue is already declared on the **right broker/vhost** with consume permissions.
2. Ensure the exchange/binding routes messages to that queue as designed.
3. Verify compatible ACK, DLX, retry, and schema policies.
4. Update the registry/container in proper order, especially across multiple replicas.
5. Monitor consumer count and backlog after the change.

If you remove a queue from the listener list without **deleting the queue on RabbitMQ**, messages will keep accumulating if publishers still route there. Removing a subscription differs from **RabbitAdmin.deleteQueue(...)**.

### 11.3. Missing Queues at Startup or Runtime

When a container is configured with queues that do not exist yet, Spring AMQP has check/retry mechanisms; exact behavior depends on **missingQueuesFatal**, **autoDeclare**, `RabbitAdmin`, and container version. With multiple queues, one missing queue does not always halt all other queues, yet you should never assume silent recovery without monitoring.

**Verify:**

- Does the queue exist on the vhost the listener connects to?
- Which `RabbitAdmin` is responsible for declaring it, and is auto-declare enabled?
- Which **ConnectionFactory** does the listener use—could it point to the wrong broker/vhost?
- Was a consumer-cancel notification emitted because the queue was deleted?
- Do listener container logs show passive declare or connection recovery warnings?

If you **intentionally decommission a queue permanently**, update the container's queue list instead of leaving it polling a deleted queue.

## 12. Startup and Scenario Verification

### 12.1. Scenario A: One Multi-Queue Listener on SMLC

Use the topology and publisher from section 4, the multi-queue listener from section 5, and:

~~~yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 2
        prefetch: 1
        acknowledge-mode: auto
~~~

Set **max-concurrency=2** to keep worker count fixed and easy to observe in the lab. Send messages from the publisher:

~~~java
for (int i = 1; i <= 10; i++) {
    publisher.sendPriority("P-" + i);
    publisher.sendNormal("N-" + i);
}
~~~

This loop belongs inside a **test service/runner** referencing **MultiQueuePublisher publisher**. To build a complete runnable example without a REST API:

~~~java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration(proxyBeanMethods = false)
class DemoMultiQueueRunner {

    @Bean
    ApplicationRunner sendLabMessages(
            MultiQueuePublisher publisher,
            Environment environment) {

        return args -> {
            if (!environment.getProperty(
                    "demo.publish-on-start", Boolean.class, false)) {
                return;
            }

            for (int i = 1; i <= 10; i++) {
                publisher.sendPriority("P-" + i);
                publisher.sendNormal("N-" + i);
            }
        };
    }
}
~~~

**Default `demo.publish-on-start=false`** prevents re-sending on every consumer startup. When actively running the lab, toggle the flag **once**; when running multiple instances concurrently, enable it on only one publisher instance.

Logs may look like:

~~~text
[queue=lab.orders.priority] priority:P-1
[queue=lab.orders.normal] normal:N-1
[queue=lab.orders.priority] priority:P-2
...
~~~

**Log ordering is not guaranteed.** Confirm in Management that both queues have consumers, messages are delivered/ACKed, and Ready returns to 0 after completion.

### 12.2. Scenario B: Switching to DMLC

Keep topology, publisher, and listener identical; **change only the listener configuration**:

~~~yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        consumers-per-queue: 2
        prefetch: 1
        acknowledge-mode: auto
~~~

Restart the application. With two queues, expect **four consumer subscriptions** total (two per queue) instead of two SMLC workers shared across both queues. Inspect **Channels** to confirm each Direct consumer uses its own channel.

**Run only one option at a time when comparing.** If an SMLC instance remains listening to the same queues, consumer counts add up and you cannot attribute logs to the configuration under test.

### 12.3. Scenario C: Multi-Instance Execution

Run two instances with DMLC `consumersPerQueue=2` on the same broker/vhost. With two queues per instance, RabbitMQ should show **4 consumers per queue**, totaling 8 (assuming no other containers). Each message on a queue goes to only one competing consumer on normal delivery; it is **not automatically broadcast to every instance**.

**Result caveat:** if a queue enables **Single Active Consumer (SAC)**, even with many registered consumers the broker delivers messages to **only one active consumer per queue** at a time; increasing consumer count will not scale throughput proportionally.

## 13. How to Monitor to Tune Consumers

In **RabbitMQ Management**, track these metrics per queue:

| Metric | Question it answers |
| --- | --- |
| **Consumers** | How many subscriptions are registered on the queue? |
| **Ready** | How many messages are waiting for broker delivery? |
| **Unacked** | How many messages are delivered but not yet ACKed? |
| **Publish rate** | How fast are producers pushing messages into the queue? |
| **Deliver/Ack rate** | How fast are consumers receiving and finishing ACKs? |
| **Redelivered rate** | Are many messages being redelivered? |
| **Channels/Connections** | Do channel/connection counts match container configuration? |

If the broker runs via Docker Compose with service name **rabbitmq**:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_queues -p / name consumers messages_ready messages_unacknowledged
docker compose exec rabbitmq rabbitmqctl list_channels connection number consumer_count
~~~

Service and vhost names in the commands are examples; substitute your environment's values. **Consumers** on the broker counts AMQP subscriptions, not Java threads or handler calls. With SMLC, one worker can hold subscriptions across multiple queues; with DMLC, each consumer/queue uses a separate channel.

### Interpreting States

| Observation | Causes to check | Action |
| --- | --- | --- |
| Priority **Ready** climbs, Normal is fine | Priority publishes faster than consumption or priority tasks are slow | Split listeners, raise concurrency on that queue, measure dependencies |
| Both queues' Ready climb while CPU is very high | Both share process CPU, DB/API, or thread pools | Optimize processing, consider scaling instances / splitting workloads |
| High **Unacked**, low ACK rate | High prefetch, hung/slow handler, long transactions | Lower prefetch with measurement, check timeouts/deadlocks |
| One queue shows Consumers=0 | Container not started, wrong queue name, missing permissions, or missing queue | Cross-check logs, `ConnectionFactory`, and queue names |
| Consumer count is double expected | Both options running, extra replica, or another annotation on same queue | Audit all `@RabbitListener`s and running pods |
| Redelivered spikes | Consumer crash, repeated exception requeues, or lost ACKs | Check retry, DLQ, idempotency |
| DMLC consumers increase yet throughput stays flat | CPU, executor, database, SAC, or business lock bottleneck | Measure end-to-end bottlenecks, don't just raise `consumersPerQueue` |
| Many low-traffic queues creating too many channels | DMLC `consumersPerQueue` multiplied by queues and replicas | Consider lowering `consumersPerQueue` or using SMLC |

### In-Application Observability

Structured logs should capture at least:

~~~text
listener=multiQueueOrders
queue=lab.orders.priority
eventId=evt-001
outcome=PROCESSED
processingMs=27
~~~

Never use a per-message **eventId** as a metric label, as it creates unbounded cardinality. Use bounded labels like **queue, listenerId, eventType, outcome**. With Spring Boot/Micrometer, enable Observation/Tracing compatible with your version to correlate publish and consume flows.

## 14. Choosing Architecture for Real-World Goals

### Scenario A: 20 Low-Traffic Queues, Same Payload

If an app serves many queues with identical handlers and only a few messages per minute each, DMLC `consumersPerQueue=4` creates **80 consumer subscriptions per replica** unnecessarily. Start with SMLC and a few shared workers, then measure latency and starvation before scaling.

If queues are added/removed very frequently, SMLC's consumer recycling cost can matter; DMLC `consumersPerQueue=1` becomes worth considering despite higher channel count.

### Scenario B: 1 Queue with 100 ms SLA, 1 Batch Queue Taking 5 Seconds

With a shared SMLC listener, long batch handlers occupy workers and hurt fast-SLA messages. **Separate listener containers**, cap prefetch, and use isolated resources/executors when needed—or split into separate deployable services if SLAs are critical.

### Scenario C: Team Expects More Consumers to Preserve Order

Adding consumers **increases concurrency** and can complete messages out of order. If ordering per `aggregateId` is mandatory, consider **partitioning by key** across multiple queues with appropriate single-stream handling or enabling **Single Active Consumer**, while still designing for redelivery and idempotency.

### Scenario D: Two Features Both Need to Process One Event

If both **Billing** and **Analytics** must process **order.created**, create **two separate queues** both bound from the exchange. Never point two `@RabbitListener`s at **the same queue** expecting both to receive every message: that creates **competing consumers**, not broadcast.

### Scenario E: 4 Consumers for Priority, 1 Consumer for Normal

Use **two listener endpoints** with different concurrency as in section 8, rather than one DMLC container with `consumersPerQueue=4` across both queues. This simplifies resource control and keeps backlog and error metrics clear per business domain.

## 15. Common Mistakes and Misconceptions

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| "One listener on two queues always means two consumers." | Consumer count depends on container type and concurrency; one SMLC worker subscribes to multiple queues | Identify SMLC/DMLC and check RabbitMQ Consumers |
| "SMLC concurrency=4 means 4 consumers dedicated to priority queue." | SMLC workers process deliveries from **all queues** on the container | Split endpoints if priority needs dedicated capacity |
| "DMLC consumersPerQueue=4 with 10 queues creates only 4 consumers." | It is **4 per queue**, theoretically 40 in one instance | Multiply by queues and replicas before deploying |
| "`@RabbitListener(concurrency='2-4')` works for DMLC." | DMLC expects a single integer for `consumersPerQueue` | Use `"2"` or switch to SMLC |
| "Multiple consumers always split messages evenly." | Prefetch, processing duration, publish rate, and broker scheduling skew distribution | Tune prefetch from measurements |
| "Priority queue is automatically processed before normal queue." | Queues are independent; containers do not provide an automatic priority scheduler | Isolate resources/SLAs; measure per-queue latency |
| "Adding a queue via `addQueueNames` creates the queue and binding." | Container only updates subscriptions | Provision topology separately via `RabbitAdmin`/infra |
| "One missing queue definitely stops all other queues." | Recovery behavior depends on configuration and version | Inspect `missingQueuesFatal`, `autoDeclare`, and logs |
| "Two `@RabbitListener`s on the same queue both receive every event." | They compete for deliveries | Use separate queues for independent groups |
| "AUTO ACK means the broker does not require an ACK." | Spring AUTO ACKs after successful processing; unlike AMQP no-ack | Distinguish AUTO/MANUAL/NONE |
| "High concurrency guarantees exactly-once." | Crashing before ACK causes redelivery; publish retries can duplicate | Keep `eventId`, idempotency, and transactions |
| "With many DMLC consumers, client threads don't matter." | DMLC depends on the RabbitMQ client's executor/thread pool | Monitor thread pools, CPU, and blocked tasks |
| "We added consumers and backlog still grows, so the framework is broken." | May be DB/API bottleneck, faster publishers, or SAC limits | Measure throughput and end-to-end bottlenecks |

## 16. Self-Check Questions

**Question 1.** An SMLC listener listens to three queues with `concurrency=2` and `max-concurrency=2`. How many worker threads, how many subscriptions per queue, and roughly how many channels does the container have?

**Question 2.** A DMLC listener listens to three queues with `consumersPerQueue=2`. How many consumer subscriptions exist in one instance? Across two replicas, what can the total subscription count be?

**Question 3.** Why is seeing "2 Consumers" on both the priority queue and normal queue insufficient to tell whether the app uses SMLC or DMLC?

**Question 4.** Priority needs four consumers and normal needs only one. Should you use one multi-queue DMLC with `consumersPerQueue=4` or two separate listener endpoints?

**Question 5.** When using DMLC, can you write **@RabbitListener(concurrency="2-4")** to enable autoscaling?

**Question 6.** A listener is configured to listen to queues A and B. When calling **addQueueNames("C")**, does the API automatically create queue C and its binding on the broker?

**Question 7.** Why do two listeners on the same queue not guarantee that each listener sees every message?

**Question 8.** One consumer holds many Unacked messages due to high prefetch, leaving another consumer idle. What should you inspect before adding more consumers?

**Question 9.** When a consumer loses connection before ACKing, through which queue can a message be redelivered and how must business logic be protected?

**Suggested answers:**

1. **2 SMLC workers**, typically **2 subscriptions per queue** (6 total), and **2 channels** corresponding to the two workers when steady.
2. **6 subscriptions** per instance; **12** across two replicas if all subscribe successfully.
3. SMLC shares workers across the whole queue set, whereas DMLC has per-queue consumers/channels; identical subscription counts do not reveal execution structure.
4. **Two separate endpoints** to set concurrency 4 and 1 independently, rather than scaling both equally.
5. **No.** Direct expects an integer for `consumersPerQueue`; min-max ranges belong to Simple containers.
6. **No.** The queue/binding must exist or be created separately by `RabbitAdmin`/infrastructure.
7. Because consumers on the same queue **compete** for deliveries; each message is normally delivered to one consumer at a time.
8. Inspect **prefetch, Unacked, processing duration, ACK rate**, and bottlenecks rather than just raising consumer count.
9. Unacked deliveries can redeliver on the **same queue** to another consumer; protect with a stable `eventId`, idempotency, and appropriate transactions.

## 17. Production Checklist

Before choosing a listener container to consume from multiple queues, verify:

1. **Topology:** Which exchanges, routing keys, bindings, and queues does the service own?
2. **Purpose of listening to multiple queues:** Same handler/schema, or business flows with different SLAs?
3. **Container type:** Simple or Direct, and for what concrete technical reason?
4. **Consumer count:** Calculated as **queues × consumersPerQueue × replicas** for DMLC, or container-wide workers for SMLC?
5. **Uneven allocation:** Which queues need dedicated containers, factories, prefetch, and retries?
6. **Prefetch/ACK:** Aligned with processing duration, message size, and ordering requirements?
7. **Retry/dead-letter:** Could one poison message loop or starve the remaining queues?
8. **Idempotency:** Safe against redelivery, publisher retries, or crashes prior to ACK?
9. **Runtime queue changes:** Does adding/removing queues require coordination with `RabbitAdmin`, the broker, and replicas?
10. **Observability:** Tracking Consumers, Ready, Unacked, latency, ACK/redelivery rates, CPU, thread pools, and DLQ per queue?
11. **Broker/vhost:** Do all consumers use the right `ConnectionFactory` with valid consume permissions?
12. **Testing:** Tested under skewed load, missing queues, network faults, and replica scaling?

**Conclusion:** **@RabbitListener can listen to multiple queues**, yet consumer allocation depends on the **listener container** type. **SMLC** maintains a shared worker pool across queues with optional min/max scaling; **DMLC** provisions **consumersPerQueue** independently per queue, fitting dynamic queue membership and per-queue consumer sizing. When queues differ in load, SLA, or error policies, consider **splitting listener endpoints/containers** instead of forcing one shared setup. Combine container design with **RabbitTemplate, exchanges/bindings, prefetch, ACK, retry, dead-lettering, idempotency, and system observability** to sustain reliable asynchronous processing.

### References

- [Spring AMQP – Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html)
- [Spring AMQP – Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [Spring AMQP – Listener Container Queues](https://docs.spring.io/spring-amqp/reference/amqp/listener-queues.html)
- [Spring AMQP – Container Configuration Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP – Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [Spring AMQP – Container Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html)
- [Spring Boot – AMQP (by version)](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
