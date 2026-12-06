# Fundamentals and Learning Path: From a Single Broker to Multi-Broker Systems

> **Scope:** Apache ActiveMQ Classic and Apache ActiveMQ Artemis in asynchronous integration with Java/JMS. This lesson establishes the mental model, hands-on sequence, and verification criteria when progressing from a single broker to redundant and multi-broker topologies. In-depth configuration lessons can build upon this foundation later.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Explain the roles of **producer, broker, destination, and consumer**, and distinguish **queues** from **topics**.
2. Understand that ActiveMQ Classic and Artemis both support asynchronous messaging while differing in routing models, storage configuration, and multi-broker topologies.
3. Build a simple Java/JMS flow and verify what happens when consumers fail, roll back, the broker restarts, or messages move to a dead-letter queue (DLQ).
4. Distinguish **durability**, **high availability (HA)**, and **load scaling**; choose the right progression from one broker to multiple brokers.
5. Design messages for safe reprocessing, monitor queue state, secure the broker, and test recovery procedures instead of only verifying “sent and received”.

**End-to-end scenario:** an e-commerce system emits new order events. Payment, inventory, and notification services process at different times. If one service pauses, the system must know where messages reside, whether they will be redelivered, and what to do if errors repeat.

## 2. Minimal Mental Model of a Messaging System

~~~mermaid
flowchart LR
    P["Order Service<br/>Producer"] -->|JMS send| B["ActiveMQ Broker"]
    B -->|Queue: one message per consumer| C1["Payment Worker A"]
    B -->|Same queue, competing for jobs| C2["Payment Worker B"]
    B -->|Topic: event to each subscription| S1["Inventory Subscription"]
    B -->|Topic: event to each subscription| S2["Notification Subscription"]
~~~

The diagram illustrates **two logical destination types**. In real designs, payment usually receives commands via a dedicated queue, while inventory and notification receive events via topic subscriptions; never assume one message automatically branches from a queue to every subscriber as a broadcast mechanism.

Concepts to distinguish clearly:

| Concept | Practical Meaning | Question to Answer |
|---|---|---|
| **Producer** | Application creating and sending messages | When is a send considered successful? |
| **Broker** | Ingests, stores when configured, routes, and delivers messages | Where does the broker persist data, and what happens on disconnect? |
| **Destination** | Logical target producers send to | Is this a queue, a topic, or an address backed by queues? |
| **Consumer** | Application receiving and processing messages | When is processing finished and acknowledged to the broker? |
| **Queue** | A message is normally delivered to **one** consumer among those competing on that queue | Do we need to distribute work across multiple workers? |
| **Topic / subscription** | Each matching subscription receives a logical copy of the event | Which business groups need independent delivery? |
| **Persistent message** | Message requesting durable provider storage per contract and config | Will restarting the broker lose unprocessed messages? |
| **Acknowledgment (ack)** | Consumer confirmation of receipt/processing at the application-chosen boundary | If the process dies before ack, will the message be redelivered? |
| **Transaction** | Group of JMS operations committed or rolled back together within a session | What happens if messages are sent/received without committing? |
| **DLQ** | Target for messages that could not be processed after policy attempts | Who monitors, fixes root causes, and replays? |

**JMS (Java Message Service / Jakarta Messaging)** is a Java programming API/contract, not a network wire protocol itself. Applications program against JMS yet still need a **client library compatible with the broker and transport protocol**. Never assume any TCP port or any Classic/Artemis client interoperates interchangeably.

### Queue and Topic in the Order-Processing Problem

- **Queue – task distribution:** Order Service sends a “process payment” command to the **payment.commands** queue; two payment workers subscribe to share load. Normally one worker handles each message at a time, yet **redelivery can occur** on failure.
- **Topic – event publication:** Order Service emits **OrderCreated** to the **orders.events** topic. Inventory and Notification maintain separate subscriptions so the same event serves both needs. For non-durable subscribers, events published while offline may not be retained for them.
- **Durable subscription:** used when a subscriber must receive eligible messages missed while offline, given proper subscription identity, storage, and policies. “Persistent message” and “durable subscription” are **two separate conditions**; enabling only one does not guarantee expected offline retention.
- **Message selector:** consumers can filter by properties; use only when needed, as filter expressions and subscription counts change operational cost.

## 3. ActiveMQ Classic and ActiveMQ Artemis: Same Goal, Different Models

Both are message brokers in the Apache ActiveMQ ecosystem, yet **they are not two names for the same implementation**.

| Perspective | ActiveMQ Classic | ActiveMQ Artemis |
|---|---|---|
| Common JMS mental model | Queues and topics are standard destinations | **Address** receives messages; one or more **queues** bind to the address to store/deliver messages |
| Routing | Classic queue/topic mechanics | **ANYCAST** typically serves competing queues; **MULTICAST** broadcasts to multiple queues/subscriptions |
| Connecting brokers | **Network of Brokers** uses network connectors to forward messages based on demand/subscriptions and config | **Cluster connections**, **HA policies**, **federation**, and other linking mechanisms by goal |
| Storage | Commonly uses **KahaDB** in Classic setups | Artemis journal, paging, and address/queue policies |
| Protocol/client | Typically tied to OpenWire and Classic clients; other connectors optional | Supports multiple protocols such as Core, AMQP, OpenWire per version/config; pair client with matching acceptor |
| Retry/DLQ configuration | Typically via Classic redelivery policy and dead-letter strategy/policy | Typically via address-settings: redelivery delay, max delivery attempts, dead-letter address |

In **Artemis**, picture it as:

~~~text
Address: orders.events        [MULTICAST]
    ├── Queue: inventory-sub
    └── Queue: notification-sub

Address: payment.commands     [ANYCAST]
    └── Queue: payment.commands
            ├── Payment Worker A
            └── Payment Worker B
~~~

With MULTICAST, every matching subscription queue can receive a copy of the message. With ANYCAST, the broker picks one eligible queue to route the message; consumers attached to the **same queue** compete to receive. Never confuse “multiple consumers on one queue” with “multiple queues on one address”.

**Learning rule:** first describe behavior at the JMS level (send, receive, ack, commit). Switch to Classic- or Artemis-specific terminology when configuring the broker. Never copy cluster, DLQ, or security configs verbatim between the two products.

## 4. Guarantees to Understand Before Writing Code

### 4.1. Asynchrony Changes the Boundary of Success

An HTTP request normally returns the outcome right away; with messaging, **send succeeded** confirms only the send step under the provider contract and current transaction. It **does not** mean the receiver completed the business work. A user may receive an order ID immediately while payment or email runs later.

Explicitly recognize at least three states:

1. **Request recorded:** the source business domain saved state, or the producer has a reliable publication mechanism.
2. **Broker accepted the message:** depends on delivery mode, transactions, and broker persistence.
3. **Consumer completed business work:** e.g., payment worker committed results to its database before acking.

### 4.2. Why Can a Message Be Processed Twice?

Suppose a consumer updates the database successfully and loses connectivity **before acking**. Unsure whether processing finished, the broker may redeliver the message. Another worker reads the same event, and without duplicate protection, the order could be charged or deducted from stock a second time.

Application solution: attach a stable **eventId** to each event and use an inbox table or unique constraint for **idempotent** handling:

~~~text
Begin database transaction
  Attempt to insert eventId into processed_events (unique key)
  If eventId already exists: treat as already processed
  If not present: update business state and insert processed_events
Commit database
Ack message with broker
~~~

If a crash hits after database commit and before ack, redelivery simply confirms “already processed” without applying the business effect twice. In PostgreSQL, for example, use **INSERT ... ON CONFLICT DO NOTHING** and inspect affected row count; use the equivalent construct on other databases.

**Never equate “exactly-once delivery” with “exactly-once business effect”.** A single JMS transaction does not automatically cover an external database transaction. **Transactional outbox** on producers and **idempotent inbox** on consumers are usually easier to control in distributed systems; XA/2PC can be used in specific contexts if operational costs are weighed.

### 4.3. Ack, Transactions, TTL, and Ordering

| Mechanism | Behavior to Know | Common Mistake |
|---|---|---|
| **AUTO_ACKNOWLEDGE** | JMS provider auto-acknowledges per receive/listener rules | Assuming successful database processing is a precondition for auto-ack |
| **CLIENT_ACKNOWLEDGE** | Application explicitly acks; within a session, ack normally confirms **all** unacked messages consumed by that session | Acking one message and thinking only that single message was confirmed |
| **SESSION_TRANSACTED** | JMS operations in the session finalize on commit; rollback makes received messages eligible for redelivery | Calling commit and expecting a later rollback to recall the message |
| **PERSISTENT** | Requests durable storage per JMS contract and storage configuration | Assuming persistent creates broker backups or protects against every failure type |
| **TTL / expiration** | Messages can expire before consumers receive them | Assuming every unconsumed message goes to DLQ; expired messages often follow separate policies/targets |
| **Message ordering** | Can depend on queue, concurrency, dispatch, retries, and broker topology | Assuming global ordering holds when multiple consumers run in parallel |

Within one queue, a broker may dispatch messages in order, yet **business completion order** diverges when workers process concurrently or earlier messages redeliver. If strict ordering by **orderId** is mandatory, design per-key partitioning or message grouping (e.g., `JMSXGroupID` if supported by the provider), while measuring throughput impact.

## 5. First Lab: One Artemis Broker and Java/JMS

### 5.1. Preparation

Pick an **Artemis** version suitable for your environment; create a broker instance with persistent storage, an application user account, and a client-compatible acceptor. Messaging port **61616** and web console port **8161** are common in default setups, yet **verify against your actual broker config**; neither port is guaranteed across every deployment.

Prerequisites:

- JDK compatible with your chosen client version, Maven or a Java IDE.
- Local running broker with an account granted send/consume rights on **orders.in**.
- Queue **orders.in** pre-created, or broker configured to auto-create addresses/queues on demand.
- Environment variables **MQ_URL**, **MQ_USER**, **MQ_PASSWORD**, e.g., local URL **tcp://localhost:61616**.
- Use the **org.apache.activemq:artemis-jms-client** dependency from the compatible branch and the **javax.jms** API for the example below. If your project uses **jakarta.jms**, pick the corresponding **Jakarta client** and update imports; never mix javax and jakarta in one program.

Calling **createQueue** in the JMS API creates a **client-side Destination handle**. Depending on broker settings, it does not necessarily pre-create a durable server-side queue. Always verify the queue in the admin console or broker config.

### 5.2. Producer/Consumer Program with Ack and Rollback

~~~java
import java.util.UUID;
import javax.jms.ConnectionFactory;
import javax.jms.DeliveryMode;
import javax.jms.JMSContext;
import javax.jms.Message;
import javax.jms.Queue;
import javax.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public class ArtemisOneBrokerLab {
    private static final String DESTINATION = "orders.in";

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Choose one command: send | consume | rollback");
        }

        String url = env("MQ_URL");
        String user = env("MQ_USER");
        String password = env("MQ_PASSWORD");

        ConnectionFactory factory = new ActiveMQConnectionFactory(url);

        switch (args[0]) {
            case "send":
                send(factory, user, password);
                break;
            case "consume":
                consume(factory, user, password);
                break;
            case "rollback":
                rollback(factory, user, password);
                break;
            default:
                throw new IllegalArgumentException("Invalid command");
        }
    }

    private static void send(ConnectionFactory factory,
                             String user, String password) throws Exception {
        try (JMSContext context = factory.createContext(user, password)) {
            Queue queue = context.createQueue(DESTINATION);
            TextMessage message = context.createTextMessage(
                "{\"orderId\":\"OD-1001\",\"type\":\"OrderCreated\"}");
            message.setStringProperty("eventId", UUID.randomUUID().toString());

            context.createProducer()
                   .setDeliveryMode(DeliveryMode.PERSISTENT)
                   .send(queue, message);

            System.out.println("Sent eventId="
                + message.getStringProperty("eventId"));
        }
    }

    private static void consume(ConnectionFactory factory,
                                String user, String password) throws Exception {
        try (JMSContext context = factory.createContext(
                 user, password, JMSContext.CLIENT_ACKNOWLEDGE)) {
            Queue queue = context.createQueue(DESTINATION);
            Message message = context.createConsumer(queue).receive(5000);

            if (message == null) {
                System.out.println("No message within 5 seconds");
                return;
            }

            System.out.println("Processing eventId="
                + message.getStringProperty("eventId")
                + ", redelivered=" + message.getJMSRedelivered());

            // In production: commit database changes keyed by eventId.
            // Ack only after business execution succeeds.
            message.acknowledge();
            System.out.println("Acknowledged");
        }
    }

    private static void rollback(ConnectionFactory factory,
                                 String user, String password) throws Exception {
        try (JMSContext context = factory.createContext(
                 user, password, JMSContext.SESSION_TRANSACTED)) {
            Queue queue = context.createQueue(DESTINATION);
            Message message = context.createConsumer(queue).receive(5000);

            if (message == null) {
                System.out.println("No message to roll back");
                return;
            }

            System.out.println("Received but intentionally rolling back "
                + message.getStringProperty("eventId"));
            context.rollback(); // Not acked: broker can redeliver.
        }
    }

    private static String env(String key) {
        String value = System.getenv(key);
        if (value == null || value.isEmpty()) {
            throw new IllegalStateException("Missing env: " + key);
        }
        return value;
    }
}
~~~

The code uses the JMS 2.x API under the **javax.jms** namespace with the matching Artemis client; choose library versions matching your project's broker and JDK. To run, compile with the declared dependency, set the three environment variables, and pass **send**, **consume**, or **rollback** as the main argument. **Never** put real environment passwords in source code.

Test in sequence:

1. Run **send** once; confirm one message waits on the queue if no consumer is active.
2. Run **consume**: observe eventId and acknowledgment; the queue returns to zero pending messages.
3. Run **send**, then **rollback**, then **consume**: confirm the message is redelivered. **JMSRedelivered** indicates a redelivery; timing and max attempts depend on configuration.
4. Run **send** while the consumer is offline; check the backlog. With a durable queue and persistent storage configured, stop the broker **gracefully**, restart it, and run **consume**.
5. Add more workers reading the same queue and observe message sharing. Repeat with a topic having two subscriptions to observe fan-out differences.

**Intentional limitation of the lab:** “business processing” currently only logs to stdout. To achieve safe business at-least-once semantics, replace the comment with a database transaction and idempotency key; never treat a log print as a complete order-processing system.

## 6. From Transient Errors to Redelivery and DLQ

Consumers can fail due to database timeouts, unresponsive external APIs, invalid data, or bugs. Do not handle every failure with infinite retries.

~~~mermaid
flowchart TD
    Q["Message in queue"] --> C["Consumer receives"]
    C --> D{"Processing succeeded?"}
    D -->|Yes| A["Commit business then ack/commit JMS"]
    D -->|No| R["Rollback / no ack"]
    R --> N{"Attempts left per policy?"}
    N -->|Yes| W["Wait redelivery delay"] --> Q
    N -->|No| DLQ["Dead-letter queue"]
    DLQ --> I["Inspect, fix error, controlled replay"]
~~~

In Artemis, policies are configured via **address-settings**, structurally like:

~~~xml
<address-setting match="orders.#">
    <dead-letter-address>DLQ</dead-letter-address>
    <max-delivery-attempts>3</max-delivery-attempts>
    <redelivery-delay>2000</redelivery-delay>
</address-setting>
~~~

This illustrates Artemis configuration only and does not apply to Classic. Ensure the **DLQ address and target queue** are provisioned or allowed by auto-create; check wildcard matching rules for your broker version/config. Here, the broker is configured for up to three delivery attempts per policy semantics and a 2,000 ms redelivery delay. Do not assume retries fire on exact wall-clock ticks when the broker/client is under load or reconnecting.

**Classic** uses a different redelivery policy and dead-letter strategy model. Some Classic setups share a common **ActiveMQ.DLQ** destination, though config can route to per-destination DLQs. Never hardcode that name when working with Artemis.

Classifying errors guides policy selection:

| Error Type | Examples | Appropriate Action |
|---|---|---|
| **Transient** | Database timeout, downstream HTTP 503 | Bounded retries with delay/backoff |
| **Invalid data** | Missing orderId, unsupported schema version | Move to DLQ/quarantine early, alert to fix producer or transform data |
| **Known business error** | Order canceled prior to payment | Record valid outcome for this state; do not retry blindly |
| **Poison message** | Always throws an exception in a consumer | Isolate so the main queue does not stall |
| **Extended outage** | Database down for minutes | Throttle hot retries, monitor backlog, actively adjust consume rate |

When handling DLQs, store **eventId, JMSMessageID, error category, timestamp, attempt count, schema version**, and replay tooling. Replays must be rate-limited, idempotent, and audit-logged. **A DLQ is not a place to dump errors and forget them.**

## 7. When Is One Broker Enough, and When Do You Need Multiple Brokers?

### 7.1. Single Broker: The Right Starting Point

~~~mermaid
flowchart LR
    P["Multiple producers"] --> B["Broker A<br/>Persistent storage"]
    B --> W1["Worker 1"]
    B --> W2["Worker 2"]
    B --> W3["Worker 3"]
~~~

One broker can still serve **many queues, topics, connections, and consumers**. Before adding brokers, measure throughput, latency, error rate, backlog, disk I/O, and CPU. Adding consumers will not speed things up if a downstream database or API is already the bottleneck.

Risk to note: a single broker can become a **single point of failure**. **Persistent storage** preserves messages across clean restarts, yet does not protect against total loss of the broker, host, or volume.

### 7.2. HA: One Active Broker, One Backup Broker

~~~mermaid
flowchart LR
    APP["JMS Clients<br/>Failover/reconnect"] --> L["Active Broker"]
    L <-->|Replication or shared storage| BK["Backup Broker"]
    L --> S["Queue / message processing"]
~~~

In Artemis, HA can be designed via **replication** or **shared-store** (depending on version and policy). Goal: let another broker take over when the active broker fails. Configuration must address **quorum, fencing, storage, network partitions**, and client reconnection to reduce the risk of both sides claiming active status (**split brain**).

**HA does not double throughput by default.** The backup may sit idle waiting; scaling processing across multiple active brokers requires additional cluster/routing design. Furthermore, **client reconnect** does not confirm whether an in-flight transaction right before the drop committed: applications must still tolerate ambiguous outcomes and duplicate messages.

### 7.3. Cluster: Multiple Brokers Sharing Load

~~~mermaid
flowchart LR
    P1["Producer A"] --> A["Broker A"]
    P2["Producer B"] --> B["Broker B"]
    A <-->|Cluster routing| B
    A --> CA["Consumers A"]
    B --> CB["Consumers B"]
~~~

In Artemis, cluster connections let nodes coordinate routing/distribution according to topology, queue bindings, and policies. Putting two brokers in a cluster **does not** mean every message is durably replicated to every node. You must verify **which node hosts each queue**, where consumers connect, how messages forward, and what happens if one node goes down.

If you need **both HA and scale**, you can combine multiple active/backup pairs clustered at the active tier under a tested design. Never treat running two broker processes as proof of achieving both goals.

### 7.4. Classic Network of Brokers and Federation

ActiveMQ **Classic** typically links brokers via **network connectors**. Brokers can forward messages based on demand/subscriptions, connecting producer and consumer groups on separate brokers. Test **dynamic/static network connectors**, routing loops, TTL/hop limits, subscriptions, and queue behavior during link outages separately. This is not an HA mechanism like an active/backup pair.

With **Artemis federation**, brokers/sites can exchange messages or demand according to policy, supporting multi-region or multi-domain links. Federation, clustering, and replication solve different problems; saying “multiple brokers” alone is not enough to pick a topology.

### 7.5. Scaling Direction Table

| Observed Need | Preferred Direction | Decisive Test |
|---|---|---|
| One broker is not overloaded, need to cut downtime risk | HA + client failover | Kill active broker; measure recovery time, message loss/duplication |
| One broker overloaded by destinations/connections, need traffic spread | Clustering or workload partitioning | Benchmark routing, consumer locality, and per-node backlog |
| Two data centers exchanging events across noticeable WAN latency | Policy-driven federation/bridge | Sever WAN and reconnect; check ordering, duplicates, and latency |
| Multiple teams wanting independent deploys, permissions, and lifecycles | Separate brokers/namespaces along operational boundaries | Verify ownership, access control, quotas, and change workflows |
| Slow downstream driving backlog growth | Optimize consumers/backpressure first | Measure real throughput after scaling consumers up/down |

## 8. Mandatory Changes When Going from One to Multiple Brokers

### 8.1. Clients Cannot Assume Connections Stay Alive

Reconnect/failover testing must answer:

- Do clients reconnect when a host dies or a broker fails over?
- Do producers sending during switchover receive an error, timeout, or ambiguous success? How does the app handle retries via **business messageId/eventId**?
- Do consumers mid-transaction during a drop roll back, receive redeliveries, or check uncertain state?
- Are endpoints, protocols, TLS, and authentication consistent across nodes?

Use reconnect/failover configuration **specific to your client and product**; for example, Classic failover URIs do not apply identically to Artemis. Test physically by killing processes, dropping networks, and restarting nodes—never trust a setting just because it says “failover”.

### 8.2. Queue Placement and Message Routing Become Part of the Contract

On a single broker, producers and consumers see the same queues, hiding routing gaps. Across multiple brokers, explicitly document:

- Address names, queues, routing types, durable/non-durable status.
- Which nodes host queues, which nodes host consumers, and when messages hop brokers.
- Which subscriptions are independent and whether they retain messages while offline.
- Retry, DLQ, TTL/expiry, and size limit policies.
- Behavior when a cluster link breaks: do local queues accumulate, and does reconnection trigger forwarding/duplicates?

### 8.3. Transactions Do Not Automatically Span Multiple Systems

Standard JMS transactions apply within their session/provider. Adding more brokers, databases, or HTTP services widens failure windows. Apply:

- **Transactional outbox:** in one database transaction, write business state and an outbox row; a publisher sends from the outbox and marks it published. Because the publisher may duplicate on crash, consumers must be idempotent.
- **Inbox/dedup:** on receive, use eventId and a unique constraint to ensure single business execution.
- **Correlation ID:** link messages across a workflow for tracing.
- **Bounded retries and DLQ:** turn persistent failures into owned operational signals.

In multi-step workflows like order → payment → stock reservation → shipping, define who orchestrates outcomes, where retries live, and what compensating events are emitted. A message broker does not automatically become a business transaction coordinator.

## 9. Security, Operations, and Performance Are Part of the Curriculum

### Security

1. Use dedicated accounts per application with least-privilege **send/consume/create** permissions per destination; separate admin accounts.
2. Enable only required protocols/acceptors. Restrict management ports to trusted networks; never expose dashboards or broker ports publicly.
3. Enable TLS outside trusted local setups; validate certificates, hostnames, and secret rotation.
4. Never log or embed usernames/passwords/tokens in source code, message bodies, or logs. For messages carrying personal data, define encryption, retention, and access rules.
5. Configure authorization specifically for Classic or Artemis; sharing the JMS API does not make the two brokers' security policies identical.

### Observability and Alerting

| Signal | What Does It Answer? | When to Alert |
|---|---|---|
| **Queue depth / message count** | How many messages are waiting? | Backlog climbs steadily past system thresholds |
| **Enqueue vs. dequeue/ack rate** | Does inflow exceed processing rate? | Sustained high ingress while consumers fall behind |
| **Message age / end-to-end latency** | How long must messages wait to complete? | SLO breach even when queue depth looks small |
| **Consumer count / connection health** | Are consumers actively serving? | Zero consumers or rapid reconnect flapping |
| **Redelivery / DLQ / expiry** | Which messages are failing or expiring? | Growing DLQ, abnormal retry ratio |
| **Disk, memory, journal, paging** | Does the broker have storage and dispatch headroom? | Disk nearly full, prolonged paging, high I/O latency |
| **HA/cluster link status** | Are nodes healthy in their roles and connected? | Backup unavailable, broken cluster link |

Exact metrics, query APIs, and counter semantics vary by version and broker. Set thresholds from **measured baselines and SLOs**, not hardcoded numbers copied from another environment.

### Common Bottlenecks

- Oversized messages strain disk/memory/network; keep payloads lean and reference object storage when appropriate.
- Large prefetch/consumer windows boost throughput but buffer messages on clients, hurting fairness, retries, and in-flight counts.
- Too many consumers can overload downstream databases even further.
- Persistence, transactions, and journal sync increase safety at an I/O cost. Always benchmark under realistic config.
- Unbounded DLQs, expiry queues, and paging can turn minor errors into full disks.

## 10. Recommended Learning Sequence: Step by Step with Verification

Do not advance merely because “hello world” ran. Every step needs **one hypothesis**, **one intentionally injected failure**, and **one pass criterion**.

| Step | Core Focus | Hands-On Exercise | Completion Criteria |
|---|---|---|---|
| **1. Foundations** | Producer, consumer, destination, queue/topic, JMS, Artemis addresses | Diagram payment queue and orders topic flows | Explain who gets each message with 2 workers and 2 subscriptions |
| **2. Single broker** | Connection, session/JMSContext, persistent send, queue provisioning | Run the Java program in section 5 | Stable send/receive; inspect queue state |
| **3. Delivery and failures** | Ack, transacted session, rollback, redelivery, TTL | Kill consumer before ack, use rollback, restart broker | Identify redelivery cases and where messages reside |
| **4. Dedup and DLQ** | Idempotency, inbox/outbox, retries, poison messages | Force 3 failures, watch DLQ, perform controlled replay | Zero double business updates; DLQ monitored |
| **5. Single-broker ops** | ACL, TLS, backup, disk, paging, metrics | Restrict accounts, build backlog, scale consumers | Basic dashboard/alerts and measured throughput |
| **6. HA** | Active/backup, replication/shared store, reconnect, quorum | Kill active broker mid-send/receive | Measure RTO, spot ambiguous txns, verify dedup |
| **7. Multi-broker active** | Artemis cluster/routing or Classic Network of Brokers | Two brokers with producer and consumer on different nodes | Trace message path, measure per-broker backlog, break link |
| **8. Production readiness** | Federation if needed, DR, upgrades, monitoring, runbooks | Rehearse downtime, recovery, DLQ replay, planned upgrade | Measured results, topology map, alerts, recovery runbook |

**Why this order?** Without mastering ack/rollback on one broker, duplicate messages in a cluster look indistinguishable between app bugs and normal broker behavior. Without single-broker metrics, adding nodes only makes diagnosis harder.

### Capstone Integration Exercise

Design an order-processing system meeting these requirements:

- Order Service records orders and emits **OrderCreated** without dropping events on process crash.
- Payment Service runs two instances on one queue and never double-charges on redelivery.
- Inventory and Notification each own a subscription; one service offline for 10 minutes still receives events per chosen durable subscription policy.
- Invalid-schema messages reach the DLQ after finite attempts, triggering alerts and a replay workflow.
- When the active broker stops abruptly, clients reconnect; document what is preserved, what can duplicate, and how to verify.
- When adding a second broker, diagram where each queue lives, message paths, worker connections, and how HA stays distinct from throughput scaling.

**Deliverables:** topology diagram; table of destination/address/queue names; message contracts with eventId, correlationId, version, and timestamp; Java code; failure test cases and results; backlog/redelivery/DLQ metrics/screenshots; short recovery runbook.

## 11. Misconceptions to Test Yourself Against

1. **“Using a queue means zero message loss.”** False unless durability, transactions, storage, and recovery are verified.
2. **“A message is always processed exactly once.”** No universal guarantee covers business side effects across broker and database; consumers must expect redelivery.
3. **“Topic means every process always gets a copy.”** Copy count depends on subscriptions, durable vs. non-durable, selectors, connection state, and routing policy.
4. **“Two brokers provide both HA and scale automatically.”** Failover, data durability, and load distribution must be verified individually for the topology.
5. **“More consumers always make it faster.”** They may simply shift the bottleneck to the database or worsen duplicates and out-of-order effects.
6. **“A DLQ fixes errors.”** A DLQ holds failed items; engineers still need to analyze and recover them.
7. **“Classic and Artemis are both ActiveMQ so configs copy over.”** False: destination models, connectors, HA, persistence, and policies differ.
8. **“Sending a message means the business task is done.”** Producer send success and consumer business commit are two separate milestones.

## 12. Checklist Before Declaring a Topology Production-Ready

- [ ] Clearly documented **Classic vs. Artemis**, version, protocol/client, and **javax.jms/jakarta.jms** namespace.
- [ ] Table of destinations, queues/topics or addresses/routing types, durable subscriptions, and auto-create policies.
- [ ] Reliable producer publication rules; consumer idempotent on eventId.
- [ ] Tested rollback, disconnects, consumer crashes, broker restarts, expiry, and DLQ routing.
- [ ] Proved zero duplicate business side effects when DB commit succeeds and ack fails.
- [ ] Least-privilege accounts, appropriate TLS, and protected admin interfaces.
- [ ] Measured backlog, message age, throughput, redelivery rate, DLQ, and resource usage.
- [ ] If HA: tested failover and split-brain prevention per HA policy.
- [ ] If cluster/network/federation: tested link drops, routing, reconnect, and throughput limits.
- [ ] Clear ownership, runbooks, backup/restore, and RTO/RPO criteria.

**Key takeaway:** Effective ActiveMQ mastery means learning **the path and state of every message under both normal operation and failure**. Start with one broker to nail JMS contracts and idempotency, then introduce HA, clustering, or federation based on measured, verified needs.
