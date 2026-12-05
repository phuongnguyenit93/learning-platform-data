# Choosing Exchanges, Routing Keys, and Domain-Driven Naming Conventions

In the **Message Routing** chapter of **SPRING_AMQP**, the most important decision is not how to call **RabbitTemplate.convertAndSend(...)**, but determining **which processing group a message must reach** and **whether the routing contract stays stable as the system evolves**. RabbitMQ routes based on **exchanges**, **routing keys**, and **bindings**; the receiving side uses **@RabbitListener** to consume messages from queues.

This lesson establishes rules for choosing exchanges, designing routing keys, and naming resources by **business domain (bounded context)**. The running example is an e-commerce system: after an order is placed, the billing service and analytics service need to receive events independently. These decisions lay the groundwork for implementing retries, dead-lettering, delivery confirmations, and observability in a reliable asynchronous system.

## 1. The right mental model for message routing

~~~mermaid
flowchart LR
    P["Order Service<br/>RabbitTemplate"] -->|"routing key:<br/>order.placed.v1"| E{"Topic exchange<br/>commerce.orders.events"}
    E -->|"binding:<br/>order.placed.v1"| BQ[("billing.order-placed.q")]
    E -->|"binding:<br/>order.*.v1"| AQ[("analytics.orders.q")]
    BQ --> B["Billing Service<br/>@RabbitListener"]
    AQ --> A["Analytics Service<br/>@RabbitListener"]
~~~

Read the diagram from left to right:

1. **Producer** emits one message to exchange **commerce.orders.events** with routing key **order.placed.v1**.
2. **Topic exchange** evaluates the routing key against its bindings.
3. Both **order.placed.v1** and **order.*.v1** match, so both queues receive the message.
4. Each service group consumes from its **own queue**. If Billing runs three instances listening to **billing.order-placed.q**, those three instances **share work from the same queue**; they do not receive three copies of the same message.

**The exchange decides which queues receive the message; consumers pull messages from queues.** Producers do not pick consumers directly, and a routing key is neither a Java method name nor an instance address.

One message can be **routed to multiple queues** if multiple bindings match. If a single queue has multiple bindings that all match the same message, RabbitMQ does not create duplicate copies inside that queue just because multiple bindings overlap.

## 2. Choosing exchange types by business intent

RabbitMQ provides four standard AMQP 0-9-1 exchange types, plus the special **default exchange**.

| Exchange | Routing mechanism | When suitable | Example |
|---|---|---|---|
| **Direct** | Routing key must exactly match binding key | Dispatching commands by task type to known groups | **invoice.generate** |
| **Topic** | Matches dot-delimited routing keys with wildcards | Domain events requiring multi-group filtering | **order.placed.v1**, **order.*.v1** |
| **Fanout** | Ignores routing key; delivers to every bound queue | Broadcast notices without key filtering | Cache refresh notifications |
| **Headers** | Evaluates message headers and **x-match** conditions | Filtering across multiple header attributes | Document type + region |
| **Default exchange** | Empty-named direct exchange **""**; queues implicitly bound by queue name | Sending directly to a known queue | Routing key **jobs.work.q** |

### 2.1. Direct: explicit targeting by task type

For example, the Billing system receives a command to generate an invoice:

~~~text
Exchange: billing.commands            (direct)
Routing key: invoice.generate          (exact match)
Queue: billing.invoice-generate.q
Binding key: invoice.generate
~~~

The producer needs to send a **command** to the billing worker group. A direct exchange is simple and explicit, preventing other services from accidentally subscribing with overly broad wildcards.

**A direct exchange can still route to multiple queues** if those queues share the same binding key. If business rules require *one job to be processed by only one worker*, have multiple workers listen to **one shared queue**; never assume "single consumer" just from using a direct exchange.

### 2.2. Topic: the standard choice for business events

For example, **commerce.orders.events** carries events belonging to the orders domain:

~~~text
order.placed.v1
order.paid.v1
order.cancelled.v1
~~~

Different services can subscribe:

- Billing: **order.placed.v1** to create an invoice after an order is placed.
- Analytics: **order.*.v1** to aggregate three-segment order events on version v1.
- Audit: **order.#** if it truly needs every event prefixed with order and can tolerate new event types or versions.

A topic exchange fits well when **the publisher does not need to know every downstream consumer**, while each consumer group decides which event types it cares about via bindings.

### 2.3. Fanout: broadcasting without key classification

For example, a **catalog.cache-invalidated** message needs to reach every independent cache group:

~~~mermaid
flowchart LR
    P["Publisher"] --> F{"Fanout exchange<br/>catalog.cache-broadcast"}
    F --> Q1[("web.cache-refresh.q")]
    F --> Q2[("mobile.cache-refresh.q")]
    F --> Q3[("search.cache-refresh.q")]
~~~

Fanout ignores the routing key provided by the producer. If every group needs its own copy, create a separate queue per group. If workers simply **share load on the same job**, use one queue with multiple consumers instead of multiple queues.

### 2.4. Headers: use only when criteria truly live in headers

A headers exchange can match multiple fields such as **documentType=invoice** and **region=apac**, using **x-match=all** or **x-match=any** on the binding. In exchange, topology management is harder to read than topic routing when business labels already follow a clear hierarchy.

For most event/command streams, start with **direct** or **topic**. Choose headers only when routing genuinely requires matching independent metadata attributes that should not be encoded into a routing key.

## 3. Understanding topic exchange wildcards precisely

Topic routing keys are split into **words** by dots (**.**). The two wildcards for **binding keys** are:

- **\***: matches **exactly one** word.
- **#**: matches **zero or more** words.

Binding examples:

| Binding key | Matches | Does not match |
|---|---|---|
| **order.placed.v1** | **order.placed.v1** | **order.paid.v1** |
| **order.*.v1** | **order.placed.v1**, **order.paid.v1** | **order.placed.v2**, **order.placed.apac.v1** |
| **order.#** | **order.placed.v1**, **order.paid.v2**, **order** | **payment.paid.v1** |
| **#.v1** | **order.placed.v1**, **payment.paid.v1** | **order.placed.v2** |
| `order.placed.*` | **order.placed.v1**, **order.placed.v2** | **order.paid.v1**, **order.placed.apac.v1** |

For instance, binding `order.placed.*` accepts both `order.placed.v1` and `order.placed.v2`, yet does not match `order.placed.apac.v1`.

**Wildcards belong in topic exchange bindings.** Producers should send **concrete** business routing keys like **order.placed.v1**, not publish a generic key containing **#** or **\*** to "send everywhere." On direct exchanges, **\*** and **#** have no wildcard meaning.

### 3.1. Same key, different queues receiving messages

Suppose we have three queues:

~~~text
billing.order-placed.q   <- order.placed.v1
analytics.orders.q       <- order.*.v1
audit.orders.q           <- order.#
~~~

| Published routing key | Billing | Analytics | Audit |
|---|:---:|:---:|:---:|
| **order.placed.v1** | ✓ | ✓ | ✓ |
| **order.paid.v1** | — | ✓ | ✓ |
| **order.placed.v2** | — | — | ✓ |
| **order.cancelled.v1** | — | ✓ | ✓ |
| **order.placed.v1.priority** | — | — | ✓ |
| **payment.paid.v1** | — | — | — |

Thus, binding **order.#** is very flexible yet broad: the queue will also receive message types never anticipated when the consumer was designed. Use wildcards intentionally and evaluate schema compatibility before expanding subscriptions.

## 4. Naming by bounded context instead of by server

In multi-service systems, resource names become the **communication contract** among producers, consumers, operations teams, and deployment pipelines. Consistent conventions make topologies easier to read, secure, and troubleshoot.

### 4.1. Recommended naming conventions

| Component | Suggested pattern | Example | Rationale |
|---|---|---|---|
| **Event exchange** | **domain.aggregate.events** | **commerce.orders.events** | Producer publishes events for the orders domain |
| **Command exchange** | **domain.commands** or **service.commands** | **billing.commands** | Distinguishes imperative commands from events |
| **Event routing key** | **entity.past-action.version** | **order.placed.v1** | Expresses a business fact that already occurred |
| **Command routing key** | **entity.verb** | **invoice.generate** | Expresses an action requested to be performed |
| **Consumer queue** | **consumer.purpose.q** | **billing.order-placed.q** | Queue belongs to consumer group; worker count can scale |
| **Dead-letter exchange** | **consumer.dlx** | **billing.dlx** | Assigns ownership to error-handling paths |
| **Dead-letter queue** | **consumer.purpose.dlq** | **billing.order-placed.dlq** | Easy to locate failed messages per consumer |

These are **design conventions**, not mandatory RabbitMQ syntax. If your organization already has an established standard, prioritize consistency over renaming everything at once.

Several core principles:

1. **Name after business roles**, not pod names, IP addresses, instance counts, or threads. Instances in the same processing group must read from the **same queue** when sharing work.
2. **Queues belong to consumers**: Billing and Analytics need separate queues because they have independent processing needs, throughput, retries, and DLQs.
3. **Exchanges belong to the publishing domain**: Order Service can emit events to **commerce.orders.events** without knowing which consumers will appear in the future.
4. **Never embed PII, tokens, card numbers, or secrets** in exchange/queue/routing key names. Topologies, metrics, and logs expose these names.
5. **Avoid per-message high-cardinality IDs in routing keys** unless partitioning/routing strictly requires them; e.g., **order.placed.ord-123456** creates excessive keys that are hard to govern and unsuitable for stable bindings.
6. **Isolate environments** using vhosts/clusters, namespaces, or strict deployment rules; never let a local app accidentally point at a production exchange.

### 4.2. Naming events from the "already happened" perspective

An event states a **business fact that has occurred**:

~~~text
order.placed.v1
payment.authorized.v1
shipment.dispatched.v1
~~~

A command states a **requested action to execute**:

~~~text
invoice.generate
shipment.schedule
payment.capture
~~~

This distinction clarifies responsibility boundaries: with events, the publisher does not dictate what every subscriber must do; with commands, the sender expects an owning group to carry out a specific task.

**Avoid overly generic keys** like **process**, **created**, or **doWork**. They easily collide across domains and obscure what a message represents to operators.

### 4.3. Do you always need a version in the routing key?

**No.** Both strategies are valid:

| Strategy | Example | When to choose |
|---|---|---|
| Version in routing key | **order.placed.v1**, **order.placed.v2** | Consumers need explicit version selection at the routing layer |
| Stable key, version in message | **order.placed** and header/payload **schemaVersion=2** | Backward-compatible changes without updating bindings on every schema bump |

If placing versions in keys, account for **order.*.v1** and **order.#** wildcards when launching v2. If placing versions in payloads, consumers must still validate schemas. **Renaming routing keys cannot substitute for backward-compatible data design.**

For breaking changes, coordinate dual support, roll out consumers in planned order, and retire the old route only after draining remaining messages.

## 5. The "one publisher, multiple bounded contexts" event pattern

Suppose Order Service emits **OrderPlaced**. Billing must create an invoice, Analytics must record data, and later Search may need to update search indexes.

~~~mermaid
flowchart TB
    O["Order Service<br/>publish: order.placed.v1"] --> X{"commerce.orders.events<br/>topic"}
    X -->|"order.placed.v1"| BQ[("billing.order-placed.q")]
    X -->|"order.*.v1"| AQ[("analytics.orders.q")]
    X -->|"order.placed.v1"| SQ[("search.order-placed.q")]
    BQ --> BW["Billing workers"]
    AQ --> AW["Analytics workers"]
    SQ --> SW["Search workers"]
~~~

When adding Search, you only create a new queue and binding. **The producer needs no extra send call for Search**, because the exchange routes via queue bindings.

This differs from calling three HTTP endpoints directly: the producer decouples from consumers' immediate availability, while each consumer manages its own backlog, delivery acknowledgements, retries, and DLQ.

Still, the producer must maintain an explicit contract for event contents and schema. RabbitMQ does not by itself guarantee every consumer always succeeds; that also depends on queue/message durability, publisher confirms, ACKs, and retry policies.

## 6. Hands-on Spring Boot and Spring AMQP example

### 6.1. Dependency and RabbitMQ connection

For a Maven-based Spring Boot application:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

Sample local RabbitMQ config assuming the vhost and account already exist:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: app_dev
    username: learn_amqp
    password: local-demo-only
~~~

Update values to match your actual broker. Passwords in examples are illustrative only; deployed applications should retrieve secrets from environment variables or a secret manager.

### 6.2. Declaring TopicExchange, Queues, and Bindings

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class OrderRoutingTopology {
    public static final String EVENTS = "commerce.orders.events";
    public static final String PLACED_KEY = "order.placed.v1";

    public static final String BILLING_QUEUE = "billing.order-placed.q";
    public static final String ANALYTICS_QUEUE = "analytics.orders.q";

    @Bean
    public Declarables orderRoutingDeclarables() {
        TopicExchange events = new TopicExchange(EVENTS, true, false);

        Queue billing = QueueBuilder.durable(BILLING_QUEUE).build();
        Queue analytics = QueueBuilder.durable(ANALYTICS_QUEUE).build();

        return new Declarables(
                events,
                billing,
                analytics,
                BindingBuilder.bind(billing)
                        .to(events)
                        .with(PLACED_KEY),
                BindingBuilder.bind(analytics)
                        .to(events)
                        .with("order.*.v1")
        );
    }
}
~~~

Explanation:

- **TopicExchange** supports dot-structured routing keys and pattern bindings.
- **durable=true** keeps exchange/queue definitions across broker restarts; protecting messages during broker crashes also requires considering persistent messages, publisher confirms, and data-safety policies.
- **billing.order-placed.q** receives only **order.placed.v1** per the binding in this example.
- **analytics.orders.q** can receive any message shaped like **order.<one-word>.v1**, such as **order.paid.v1**, when published to the same exchange.
- In standard Spring Boot setups, **RabbitAdmin** can declare these beans on RabbitMQ once a connection is established.

In real environments, Billing and Analytics are usually **two separate applications**. They can manage their own queues and bindings via provisioning. This example groups the topology into one configuration for learning convenience, without forcing microservices to share a repository.

### 6.3. Publishing with RabbitTemplate

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishOrderPlaced(String orderId) {
        rabbitTemplate.convertAndSend(
                OrderRoutingTopology.EVENTS,
                OrderRoutingTopology.PLACED_KEY,
                orderId
        );
    }
}
~~~

**convertAndSend(exchange, routingKey, payload)** uses the exchange and key for routing. Here the payload is **String orderId** for lab simplicity; real systems should use an event DTO/JSON carrying **eventId**, **orderId**, **occurredAt**, **schemaVersion**, required business fields, and an agreed serialization/deserialization contract.

Sample test invocation with **ApplicationRunner**:

~~~java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RoutingDemoRunner {
    @Bean
    ApplicationRunner publishDemo(OrderEventPublisher publisher) {
        return args -> publisher.publishOrderPlaced("ord-1001");
    }
}
~~~

### 6.4. Two listeners receiving the event through two queues

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class DemoOrderConsumers {
    @RabbitListener(queues = OrderRoutingTopology.BILLING_QUEUE)
    public void handleBilling(String orderId) {
        System.out.println("Billing received: " + orderId);
    }

    @RabbitListener(queues = OrderRoutingTopology.ANALYTICS_QUEUE)
    public void handleAnalytics(String orderId) {
        System.out.println("Analytics received: " + orderId);
    }
}
~~~

After starting the application, you may see:

~~~text
Billing received: ord-1001
Analytics received: ord-1001
~~~

Both log lines come from **two independent queues** receiving the same event. The order in which those two log lines appear is not guaranteed. If you launch a second instance consuming **billing.order-placed.q**, the Billing instances will **compete to process individual deliveries** from the Billing queue.

### 6.5. Testing another routing key

Try changing the publish call:

~~~java
rabbitTemplate.convertAndSend(
        OrderRoutingTopology.EVENTS,
        "order.paid.v1",
        "ord-1001"
);
~~~

With the declared bindings:

- **analytics.orders.q** receives the message.
- **billing.order-placed.q** does not receive the message.
- No Java listener code needed changing to express this distribution; the rule lives in **routing key + binding**.

## 7. What happens when a message is not routed?

One of the hardest bugs to spot in asynchronous systems is **"the exchange exists, publishing appears to succeed, yet no queue receives the message."**

Suppose the producer sends:

~~~java
rabbitTemplate.convertAndSend(
        "commerce.orders.events",
        "payment.completed.v1",
        "pay-1001"
);
~~~

If no matching binding exists, the topic exchange finds no target queue. In AMQP 0-9-1, an **unroutable** message is typically dropped unless other handling is configured, such as mandatory returns or an alternate exchange.

**Publisher confirm** and **publisher return** answer two different questions:

| Mechanism | Question answered | Limitation |
|---|---|---|
| **Publisher confirm** | Did the broker process the publish under confirm guarantees? | Broker ACK does not prove a consumer received or processed it |
| **Mandatory return** | Was the message routed to at least one queue? | Works only when mandatory/return is enabled with a proper callback; exception if an alternate exchange routes it |
| **Consumer ACK** | Did the consumer acknowledge a delivery? | Does not replace publisher confirms/returns |
| **Dead-letter exchange** | Do rejected/expired/over-limit messages reach an error stream? | Does not handle initial unroutable publishes by default |

### 7.1. Enabling confirms and returns in Spring Boot

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

Example registering callbacks on the active **RabbitTemplate**:

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.SmartInitializingSingleton;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PublisherDiagnostics {
    @Bean
    SmartInitializingSingleton publisherCallbacks(RabbitTemplate template) {
        return () -> {
            template.setReturnsCallback(returned -> {
                System.err.printf(
                        "Unroutable message: exchange=%s, key=%s, reason=%s%n",
                        returned.getExchange(),
                        returned.getRoutingKey(),
                        returned.getReplyText()
                );
            });

            template.setConfirmCallback((correlation, ack, cause) -> {
                if (!ack) {
                    System.err.println("Publish not confirmed: " + cause);
                }
            });
        };
    }
}
~~~

This example only illustrates callback wiring. Production systems need structured logging, correlation IDs linking confirms to messages, alerts, monitoring, and error strategies. **`RabbitTemplate` holds only one callback per type**, so integrate with existing callbacks rather than accidentally overwriting them in a large app.

If an **alternate exchange (AE)** is enabled on the primary exchange, messages unroutable by the primary exchange can be forwarded to the AE. If the AE routes to a queue, the message will not necessarily trigger a mandatory return. Always inspect AE topology as well when diagnosing.

**If the exchange does not exist at all**, publishing can raise a channel-closing error. That belongs to a different error category than an existing exchange lacking matching bindings.

## 8. Designing routing contracts across teams

An event consumed by multiple systems often outlives the code version that originally emitted it. Therefore, document an explicit **routing contract**.

Minimal contract example:

| Element | Agreed value |
|---|---|
| Publishing bounded context | **Commerce / Orders** |
| Business event | **OrderPlaced** |
| Exchange | **commerce.orders.events** |
| Exchange type | **topic** |
| Routing key | **order.placed.v1** |
| Payload | Event JSON with **eventId**, **orderId**, **occurredAt**, **schemaVersion** |
| Billing queue | **billing.order-placed.q** |
| Billing binding | **order.placed.v1** |
| Analytics queue | **analytics.orders.q** |
| Analytics binding | **order.*.v1** |
| Reliability requirements | Evaluate confirms/returns, ACK, retries, DLQ, idempotency |

When changes occur, answer these questions:

1. **Is this a new event, a new schema version, or just a key rename?** Each change affects bindings differently.
2. **Can legacy consumers read the new payload?** If not, plan a migration or dual-routing transition.
3. **Which queues still hold unprocessed messages?** Changing exchanges or queues without accounting for backlogs can drop business work.
4. **Who owns bindings?** Establish a consistent provisioning workflow instead of letting each environment drift into custom topologies.
5. **Who receives alerts on unroutables or backlog growth?** Resource names and diagnostic fields must clearly identify ownership.

### 8.1. Do not change an existing exchange's type by redeclaring it

If **commerce.orders.events** was already created as **direct**, and an application redeclares the same name with **type=topic**, RabbitMQ typically rejects it due to inequivalent exchange attributes (**406 PRECONDITION_FAILED**). The broker does not silently convert direct into topic.

When changing exchange types, create a new exchange with a distinct name, deploy new bindings, and migrate producers/consumers deliberately. Never delete live exchanges or queues just to silence startup errors.

### 8.2. Do not use routing keys as a substitute for authorization

A routing key is **routing metadata**, not an access-control check for whether a user may view data. Producers must hold publish permissions, consumers need permissions on queues and vhosts, and sensitive payloads may also require encryption or separate controls.

If a multi-tenant app needs strong isolation, evaluate per-tenant vhosts/clusters and permissions according to requirements rather than merely putting **tenantId** in the routing key and trusting everyone not to mis-subscribe.

## 9. Observing where messages went

When encountering "publish ran, yet consumer received nothing," check in order:

~~~mermaid
flowchart TD
    A["Publisher calls RabbitTemplate"] --> B{"Does exchange exist?"}
    B -->|"No"| C["Channel error / topology declaration"]
    B -->|"Yes"| D{"Does a binding match the routing key?"}
    D -->|"No"| E["Unroutable: return, AE, or dropped"]
    D -->|"Yes"| F{"Did message enter queue?"}
    F -->|"No"| G["Check vhost, TTL, policies, permissions"]
    F -->|"Yes"| H{"Is a consumer active?"}
    H -->|"No"| I["Messages Ready may grow"]
    H -->|"Yes"| J["Check Unacked, ACK, processing errors / retry"]
~~~

| Symptom | Where to check first |
|---|---|
| **404 NOT_FOUND** when publishing | Does the exchange exist with that exact name in the current vhost? |
| **406 PRECONDITION_FAILED** at startup | Do exchange type or queue arguments conflict with the broker? |
| Publisher confirm ACKed, yet Billing has no message | Routing key, bindings, mandatory return, alternate exchange |
| Analytics receives it, yet Billing does not | Is Billing bound accurately to **order.placed.v1**? |
| Message is in queue, yet listener does not run | Queue name in `@RabbitListener`, consumer count, read permissions |
| Queue **Unacked** grows | Listener still processing or stuck, ACK mode, prefetch |
| Duplicate messages or double processing | Consumer redelivery, ACK timing after commit, idempotency |
| DLQ grows | Processing errors/TTL/reject; inspect headers and DLX rules |

In the RabbitMQ Management UI, select the **right virtual host**, open the exchange to inspect **Bindings**, then inspect queues and **Ready**, **Unacked**, and **Consumers** metrics. Producers should also log **exchange**, **routing key**, and **message ID** to correlate with consumer logs, while avoiding logging sensitive payloads.

**Observing routing is only part of reliability.** A message entering a queue successfully can still fail processing; you still need timely ACKs, bounded retries, DLQs, and idempotent business logic.

## 10. Common design mistakes

| Problematic design | Consequence | How to improve |
|---|---|---|
| Every event uses one key **events** | Consumers cannot subscribe selectively | Reflect event type in the key, e.g., **order.placed.v1** |
| Every consumer reads directly by queue name via default exchange | Producer becomes coupled to every service's queue name | Use a domain exchange when multiple independent consumers are needed |
| Billing and Analytics share one queue | Only one group receives any given message | Give each independent processing group its own queue |
| Every consumer binds with **#** | Receives out-of-contract events, causing schema errors | Narrow patterns to what the consumer actually supports |
| Naming queues after pods/instances | Every scale-out spawns new queues and fragments messages | Name after consumer group/purpose |
| Embedding user IDs or secrets in keys | Leaks data in topology/logs and explodes key cardinality | Place private data in payload/headers appropriately |
| Changing routing keys without notifying consumers | Old bindings stop matching; messages turn unroutable | Govern contracts and plan migrations |
| Relying solely on publisher confirms | Misses unroutable messages | Enable mandatory returns or design an AE with monitoring |
| Switching direct to topic under the same exchange name | Fails with inequivalent argument/type errors | Create a new exchange and migrate cleanly |

## 11. Self-check exercises

### Exercise 1 — Choosing an exchange

For these three scenarios, choose an exchange type and explain why:

1. Billing receives command **invoice.generate**, and only one worker in the group should handle each job.
2. After emitting **order.placed.v1**, Billing, Analytics, and Search all need a copy of the event.
3. A cache-configuration change notice must reach every registered worker group.

Hint: case 1 can use direct + **one queue** with multiple consumers; case 2 fits topic + **one queue per group**; case 3 can use fanout.

### Exercise 2 — Predicting binding outcomes

Using topic exchange **commerce.orders.events**:

~~~text
Queue A <- order.placed.v1
Queue B <- order.*.v1
Queue C <- order.#
~~~

Try publishing keys **order.placed.v1**, **order.paid.v1**, **order.placed.v2**, **order.cancelled.v1**, and **payment.paid.v1**. Predict which queues receive each message before checking in the RabbitMQ Management UI.

### Exercise 3 — Fixing naming conventions

Suppose a legacy project has these names:

~~~text
exchange: all
routing key: handle
queue: worker-7
~~~

Redesign this for the **PaymentAuthorized** event in the **Payments** bounded context, with consumers **Fraud** and **Accounting**. Name the exchange, routing key, two queues, and bindings appropriately. Explain why a queue should not be named after instance **worker-7**.

### Exercise 4 — Detecting unroutable messages

1. Enable **publisher-confirm-type=correlated**, **publisher-returns=true**, and **template.mandatory=true**.
2. Send a message to **commerce.orders.events** with a key matched by no binding, such as **payment.completed.v1**.
3. Observe the publisher return and compare it with the publisher confirm.
4. Add a matching binding on a test queue and re-send.
5. Discuss why a successfully routed event does not mean consumer business processing has completed.

### Exercise 5 — Evolving schemas

An **order.placed.v1** event is extended with a new field. Evaluate two options: keep the old routing key with a backward-compatible payload, or emit **order.placed.v2** with new bindings. Outline steps so Billing misses zero messages during transition.

## 12. Summary of key takeaways

- **Exchanges** define the routing strategy; **bindings** express when a queue receives a message; **routing keys** are sent by producers for exchanges to match.
- **Direct** fits exact selection, **topic** fits structured events with multiple subscribers, **fanout** fits broadcasting, and **headers** fits attribute-driven routing.
- **One queue with multiple consumers** shares work; **multiple queues receiving the same event** fans out events independently to multiple groups.
- Routing keys and resource names should reflect **bounded context, event/command type, and ownership**, governed as a cross-service contract.
- **Topic wildcards** belong in bindings: **\*** matches one word, **#** matches zero or more words.
- **Publisher confirms** do not replace **mandatory returns**, and neither replaces **consumer ACKs**.
- Clean naming and routing lay the foundation for scaling **RabbitTemplate**, **@RabbitListener**, retries, DLQs, transactions, and observability in Spring AMQP asynchronous systems.
