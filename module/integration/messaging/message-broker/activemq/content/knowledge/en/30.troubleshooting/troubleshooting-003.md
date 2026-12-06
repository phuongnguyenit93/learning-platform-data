# Consumer Not Receiving Due to Unstarted Connection, Selector, or Wrong Destination

> **Chapter:** Troubleshooting  
> **Scope:** Isolating why a producer sent a message but a Java/JMS consumer does not receive it in ActiveMQ Classic or Artemis. The three primary causes are **unstarted Connection/JMSContext**, **non-matching message selector**, and **consumer listening on the wrong destination or wrong Queue/Topic**. This guide uses broker evidence, JMS lifecycle, properties/selectors, and the address/queue model to pinpoint the exact cause.

## 1. Define the Symptom Before Changing Configuration

"Consumer not receiving" can mean:

1. Cannot create connection or session.
2. Connection was created, but `start()` has not been called, so delivery has not begun.
3. Consumer exists, but its selector filters out the message.
4. Consumer subscribes to a different destination name, destination type, or broker than the producer.
5. Message was received, but the handler threw an error, failed to log, or did not commit the transaction.
6. The monitored queue has no pending messages because they were already ACKed, expired, moved to DLQ, or consumed by another consumer.

Verify four points: which broker the producer sends to; which address/queue/topic the message routes to; which broker/destination the consumer connects to; and whether the connection and selector permit message dispatch.

~~~mermaid
flowchart TD
    P["Producer send"] --> R{"Send/commit succeeded?"}
    R -->|"No"| E["Endpoint, auth, exception, transaction"]
    R -->|"Yes"| D{"Right destination?"}
    D -->|"No"| X["Queue/Topic, address, queue binding"]
    D -->|"Yes"| Q{"Pending messages exist?"}
    Q -->|"No"| M["ACK, expiry, DLQ, or another consumer"]
    Q -->|"Yes"| C{"Connection started?"}
    C -->|"No"| S["Connection.start / JMSContext.start"]
    C -->|"Yes"| F{"Selector matches?"}
    F -->|"No"| L["Check property, type, selector"]
    F -->|"Yes"| O["Lifecycle, dispatch, exception, ACK"]
~~~

**Do not conclude from a single signal.** An open connection does not prove messages are in the right queue; messages in the queue do not prove the consumer is started; a consumer count greater than 0 does not prove the selector matches.

## 2. Distinguish the Three Causes

| Symptom | Unstarted Connection | Non-matching Selector | Wrong Destination |
|---|---|---|---|
| Connection created | Usually yes | Yes | Yes |
| Consumer object created | Possible | Yes | Possible |
| Producer queue has pending | Possible | Usually yes | Possibly on another queue |
| Consumer count | May increment | May increment | Increments on consumer's destination |
| Message dispatched | Not until started | No if selector evaluates false | No on the other destination |
| Primary check | Lifecycle | Properties + selector | Endpoint + type/name |

## 3. Cause 1: Connection Created but Not Started

### 3.1. Meaning of Connection.start()

In JMS, `ConnectionFactory.createConnection()` establishes the provider connection, but **message delivery to consumers only begins after the application calls `Connection.start()`**. This is a separate lifecycle step from creating the connection, session, and consumer.

Typical low-level JMS sequence:

1. Create Connection.
2. Create Session.
3. Create Queue/Topic and MessageConsumer.
4. Call `connection.start()`.
5. Call `receive()` or wait for listener callbacks.
6. Close consumer, session, and connection.

If step 4 is omitted, code may not throw an obvious exception; `receive(timeout)` simply times out even while the broker holds pending messages.

~~~mermaid
sequenceDiagram
    participant App as Consumer
    participant JMS as JMS client
    participant Broker
    App->>JMS: createConnection / createSession
    App->>JMS: createConsumer(queue)
    Note over JMS,Broker: Connection not started
    Broker-->>JMS: Messages waiting
    Note over JMS: Not dispatched to application
    App->>JMS: connection.start()
    Broker->>JMS: Deliver
    JMS-->>App: receive / onMessage
~~~

`start()` does not start the broker. It transitions the client connection into a state that allows message delivery.

### 3.2. Broken vs. fixed code

Broken example: creates consumer but forgets to start the connection.

~~~java
Connection connection = factory.createConnection(user, password);
Session session = connection.createSession(
        false, Session.AUTO_ACKNOWLEDGE);
Queue queue = session.createQueue("billing.commands");
MessageConsumer consumer = session.createConsumer(queue);

// Wrong: connection.start() was not called.
Message message = consumer.receive(5_000L);
~~~

Fix:

~~~java
Connection connection = factory.createConnection(user, password);
try {
    Session session = connection.createSession(
            false, Session.AUTO_ACKNOWLEDGE);
    try {
        Queue queue = session.createQueue("billing.commands");
        MessageConsumer consumer = session.createConsumer(queue);
        try {
            // Start the exact connection owning this consumer.
            connection.start();

            Message message = consumer.receive(5_000L);
            if (message == null) {
                System.out.println("NO_MESSAGE_WITHIN_TIMEOUT");
            } else {
                System.out.println("RECEIVED "
                        + message.getJMSMessageID());
            }
        } finally {
            consumer.close();
        }
    } finally {
        session.close();
    }
} finally {
    connection.close();
}
~~~

This example uses `javax.jms`, common with ActiveMQ Classic 5.x. Artemis Jakarta JMS projects use `jakarta.jms` and the corresponding client artifact. Do not mix both namespaces in the same compilation unit; the `start()` lifecycle semantics remain the same.

### 3.3. JMSContext also requires start()

`JMSContext` combines Connection and Session, yet **creating a context does not mean delivery has started**. Artemis Jakarta JMS example:

~~~java
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

try (ActiveMQConnectionFactory factory =
             new ActiveMQConnectionFactory("tcp://localhost:61616");
     JMSContext context = factory.createContext(
             user, password, JMSContext.AUTO_ACKNOWLEDGE)) {

    Queue queue = context.createQueue("billing.commands");
    JMSConsumer consumer = context.createConsumer(queue);

    context.start();

    Message message = consumer.receive(5_000L);
    if (message == null) {
        System.out.println("NO_MESSAGE");
    } else {
        System.out.println("RECEIVED " + message.getJMSMessageID());
    }
    consumer.close();
}
~~~

If using ActiveMQ Classic 5.x, the common API is `javax.jms`; verify the artifact/client generation. The example above uses the Artemis Jakarta client and `jakarta.jms`.

### 3.4. Spring JMS manages start/stop

With `@JmsListener`, the Spring listener container manages connection/session/consumer and lifecycle. **Never call `Connection.start()` manually inside a listener method.**

Check:

- Has the listener container been initialized and auto-started?
- Does `JmsListenerEndpointRegistry` report the container as running or stopped?
- Was `autoStartup=false` or a delayed lifecycle phase configured?
- Are there exceptions creating connections/consumers in startup logs?
- Does the injected `ConnectionFactory` match the right provider and broker URL?

A `@JmsListener` bean existing in the `ApplicationContext` does not prove the listener subscribed successfully. If the container is stopped, fix lifecycle/configuration; do not add `start()` inside callbacks.

## 4. Cause 2: Selector Does Not Match

### 4.1. Selectors filter headers/properties, not JSON bodies

A JMS selector is an expression based on an SQL-92 syntax subset. It evaluates JMS headers such as `JMSPriority`, `JMSCorrelationID`, `JMSType`, and application properties set via `setStringProperty`, `setIntProperty`, `setBooleanProperty`, etc.

Selectors **do not parse JSON/XML bodies**. If `orderType` exists only inside the JSON payload, the selector `orderType = 'EXPRESS'` will not find that field.

Consumer example:

~~~java
MessageConsumer consumer = session.createConsumer(
        queue,
        "priority >= 5 AND region = 'south'");
~~~

Producer must set properties with exact names and types:

~~~java
TextMessage message = session.createTextMessage(
        "{\"orderId\":\"O-100\",\"kind\":\"EXPRESS\"}");
message.setIntProperty("priority", 7);
message.setStringProperty("region", "south");
message.setStringProperty("eventType", "OrderCreated");
producer.send(queue, message);
~~~

If the producer sends `priority` as String `"7"`, or sets `Region` instead of `region`, the selector no longer matches. Selectors compare by data type; property names must match spelling and case.

### 4.2. NULL, literals, and data types

In selectors, comparing against a missing/NULL property never evaluates to TRUE; only messages where the selector evaluates to TRUE are selected. Use `IS NULL`/`IS NOT NULL`, never `= NULL`.

| Intent | Selector |
|---|---|
| String equals | `region = 'south'` |
| Numeric | `attempt >= 3` |
| Boolean | `urgent = TRUE` |
| One of multiple values | `kind IN ('created','updated')` |
| Missing property | `kind IS NULL` |
| Present property | `kind IS NOT NULL` |
| Correlation header | `JMSCorrelationID = 'req-9'` |
| String with apostrophe | `owner = 'O''Reilly'` |

Do not write `region = south` if `south` is a String value; String literals must be enclosed in single quotes. Do not write `attempt >= '3'` if the producer sets a numeric property.

### 4.3. Narrow down selectors one condition at a time

Suppose the selector is:

~~~sql
eventType IN ('InvoiceCreated','InvoiceUpdated')
AND tenantId = 'vn-01'
AND priority >= 4
AND retryable = TRUE
~~~

Isolate in order:

1. On a test queue, create a consumer without a selector to verify messages exist.
2. Test a simple selector `tenantId = 'vn-01'`.
3. Add conditions one by one: `eventType`, `priority`, `retryable`.
4. Verify the producer sets properties with matching names and types.
5. Use a message with a dedicated marker and log property names/types in the test.
6. Fix either the producer contract or the selector at the exact failing condition.

Never run a selectorless consumer against a production queue if it could receive and ACK business messages. Selectors only filter messages a user already has permission to consume; they do not replace authorization or tenant isolation.

## 5. Cause 3: Wrong Destination or Wrong Queue/Topic

### 5.1. Queues and Topics are not equivalent

| Producer | Consumer | Result |
|---|---|---|
| Queue `billing.commands` | Queue `billing.commands` | Competing consumers share messages; one message goes to one consumer |
| Topic `billing.events` | Topic `billing.events` | Each matching subscription gets a copy per topic semantics |
| Queue `billing.commands` | Topic `billing.commands` | Does not automatically receive queue messages |
| Topic `billing.events` | Queue `billing.events` | Does not automatically receive topic messages |

Identical names do not make a Queue and a Topic the same destination. In JMS, both the object type created (`createQueue`/`createTopic`) and broker mapping matter.

A non-durable topic subscriber that is offline during publish has no backlog to receive later. If offline delivery is needed, design a durable subscription with a stable client ID/subscription name and appropriate policy.

### 5.2. ActiveMQ Classic: physical destinations

JMS API creates destinations:

~~~java
Queue queue = session.createQueue("billing.commands");
Topic topic = session.createTopic("billing.events");
~~~

Compare physical destinations in Web Console/JMX:

- Queue or Topic?
- Do names differ in case, dots, hyphens, or prefixes?
- Is the producer using a virtual/composite destination or a regular destination?
- Do wildcards/patterns match the right destination type?
- Are producer and consumer connected to the right broker URL/network topology?

A producer sending to `billing.command` while a consumer listens on `billing.commands` uses two different destinations; the broker may create both without reporting a typo error.

### 5.3. Artemis: address, queue, and routing type

Artemis uses an address and queue model:

- Producers send to an address.
- Queues bind to an address and hold messages according to routing type.
- `ANYCAST` is typically used for queue/point-to-point.
- `MULTICAST` is typically used for topic/fan-out.
- An address can bind multiple queues; do not assume the queue name matches the address name if configured otherwise.

Example address/anycast queue:

~~~xml
<addresses>
  <address name="billing.commands">
    <anycast>
      <queue name="billing.commands" durable="true"/>
    </anycast>
  </address>
</addresses>
~~~

Example multicast address:

~~~xml
<addresses>
  <address name="billing.events">
    <multicast/>
  </address>
</addresses>
~~~

These are `broker.xml` fragments; merge into the `addresses` section per schema version. Topic subscription queues can be created via JMS/durable subscription mechanisms; declaring a multicast address alone does not guarantee a durable subscriber already exists.

For queues under an address with a different name, Artemis supports Fully Qualified Queue Name (FQQN) syntax:

~~~text
address::queue
~~~

For example, `billing::commands-v1` is valid only if address `billing` has queue `commands-v1`. Verify bindings on the broker instead of guessing FQQNs.

### 5.4. Producer and consumer connected to two different brokers

In a cluster, a producer on A and a consumer on B share messages only if cluster routing, queue bindings, and forwarding are configured properly. Two independent brokers with the same destination name **do not share messages**.

Compare broker URL/hostname/port, protocol (OpenWire, Artemis Core, AMQP), cluster connections/network connectors, the node holding the queue, message load balancing/forwarding/redistribution, and reconnect endpoints.

## 6. Distinguish Destination Mismatch from Authorization/Auto-Create

If consumer creation or consumption fails, read the exception before concluding the queue is wrong:

| Error/symptom | Investigation direction |
|---|---|
| Authentication failure | Username/password, JAAS/LDAP, secret version |
| Authorization denied | Permissions to consume/browse/create queue/address |
| Destination not found when auto-create disabled | Provision destination or enable controlled auto-create |
| Consumer created, receive times out | Connection start, selector, backlog, destination mapping |
| Producer send succeeds, expected queue empty | Producer routing address/destination, endpoint, send transaction commit |
| Queue pending grows, consumer count is 0 | Consumer failed to create or is listening on another destination |
| Consumer count grows, delivering count is 0 | Not started, selector mismatch, messages not routed to that queue, or consumer has no credits |

The broker can create destinations automatically if auto-create is enabled. That prevents typos from failing fast: a misconfigured producer can create a new queue where messages sit unread. In critical environments, provision destinations explicitly, restrict auto-create, and monitor unexpected destinations.

## 7. Small Probe: Controlled Test for Connection, Selector, and Destination

A useful probe isolates one hypothesis at a time. Never combine queue creation, message sending, and complex selectors into a single test where you cannot tell which step failed.

### 7.1. Send a test message with a unique marker

~~~java
String testId = java.util.UUID.randomUUID().toString();

TextMessage message = session.createTextMessage("probe:" + testId);
message.setStringProperty("probeId", testId);
message.setStringProperty("probeType", "consumer-diagnostic");
message.setIntProperty("probeVersion", 1);

producer.send(queue, message);
session.commit(); // if session is transacted
~~~

If the session is non-transacted, omit `commit()` and use the appropriate acknowledgment/delivery mode. Record destination, broker endpoint (masking sensitive info), `testId`, timestamp, and send outcome.

### 7.2. Selectorless consumer probe

On the test queue:

~~~java
MessageConsumer consumer = session.createConsumer(queue);
connection.start();

Message message = consumer.receive(5_000L);
if (message == null) {
    System.out.println("NO_MESSAGE");
} else {
    System.out.println("PROBE_RECEIVED id="
            + message.getStringProperty("probeId")
            + " jmsId=" + message.getJMSMessageID());
}
~~~

If it still receives nothing without a selector:

1. Verify `connection.start()`.
2. Verify queue/address pending count.
3. Verify the producer committed.
4. Verify same broker and exact physical destination.
5. Verify consumer permissions and that it was created on the right queue.

If the selectorless probe receives the message while the production selector does not, the issue lies in the **property/selector contract** or the selector filtering out the message.

### 7.3. Do not use probes that steal business messages

On a production queue, a probe consumer can **consume real messages**. `AUTO_ACKNOWLEDGE` may ACK immediately upon `receive`, removing the message even if the probe only logs it. Never run test consumers against production destinations unless covered by a safe procedure using dedicated marker selectors and explicit acknowledgment/rollback design.

Preferably use a dedicated test queue with the same broker policy, or a non-destructive management/browse observer if supported by the broker/provider and authorized.

## 8. Diagnostic Sequence from Least Invasive to Deep Checks

### Step 1 — Confirm the producer actually succeeded

- Log `send()` exceptions.
- If transacted, verify `commit()` succeeded.
- Record broker URL, destination type/name, and `testId`/business ID.
- For persistent delivery, verify delivery mode and durable queue as required.

Client-side `send()` success does not always prove the message landed in the **queue the consumer listens on**: the producer might have sent to a topic, different address, or different broker.

### Step 2 — Verify which broker and queue hold the message

Use management console/JMX/management API/CLI for the exact broker version:

- Locate the physical queue/address.
- Check message/pending count, delivering count, consumer count.
- Check DLQ, expiry address/queue, and similarly spelled destination typos.
- Check which cluster node holds the message.

Do not purge queues or restart the broker before capturing evidence.

### Step 3 — Verify connection/consumer lifecycle

- Are connection create/start logs present?
- Does `Connection.start()`/`JMSContext.start()` run on the **exact connection** containing the consumer?
- Did an exception occur before the `start()` line?
- Was the connection closed immediately after creating the consumer?
- Is the listener container running/auto-starting?

Starting a different connection in the same process **does not start the connection holding the consumer**.

### Step 4 — Remove the selector in a test environment

Create a selectorless consumer on a test queue holding a marker message. Once received, re-add selector conditions one by one to find the non-matching property.

### Step 5 — Compare producer and consumer destinations side-by-side

Compare simultaneously:

| Attribute | Producer | Consumer |
|---|---|---|
| Broker URL/endpoint | Actual value | Actual value |
| Protocol | OpenWire/Core/AMQP… | Protocol used by client |
| Destination kind | Queue/Topic | Queue/Topic |
| JMS destination name | Physical/logical name | Physical/logical name |
| Artemis address | If applicable | Bound address |
| Artemis queue/subscription | Routing target | Queue/consumer binding |
| Selector | Not applicable or routing | Actual expression |
| Security principal | Sending user | Consuming user |

### Step 6 — Check permissions and policies

If consumer creation fails, read the authorization error. If creation succeeds yet no messages arrive, inspect queue/address policies, auto-create, routing types, and consumer selectors. Never grant admin rights just to "see if it receives."

## 9. Scenario Examples and Conclusions

| Observation | Evidence | Likely cause | Action |
|---|---|---|---|
| `receive(5000)` always null, queue has pending | Consumer code lacks `start()` | Connection not started | Call `start()` on the right connection after creating consumer |
| Consumer count rises, queue pending flat, selector filters `tenant='a'` | Message only has `tenantId='a'` | Wrong property name | Align producer/selector |
| Producer queue `orders.new`, consumer listens on `orders` | Management shows two queues | Destination typo | Fix physical name, check old messages in wrong queue |
| Producer uses Topic, consumer uses Queue with same name | Different destination types | Queue/Topic mismatch | Align semantics |
| Artemis address has queue `commands.v2`, consumer uses queue `commands` | Mismatched bindings | Wrong queue/address/FQQN | Specify address and queue explicitly |
| Producer sends to broker A, consumer to independent broker B | No cluster/bridge between brokers | Different brokers | Fix endpoint or configure forwarding |
| Consumer create throws security exception | Broker logs authorization denied | Missing consume permission | Grant least-privilege role |
| Consumer runs in Spring with no delivery | Container stopped/autoStartup false | Listener lifecycle not started | Start container, check startup errors |
| Consumer receives but no business logs | JMS callback throws before logging or thread died | Adapter/handler bug | Log correlation ID, exceptions, thread lifecycle |

## 10. Common Code Mistakes

### 10.1. Starting the wrong connection

An application has two connections:

~~~java
Connection producerConnection = factory.createConnection();
Connection consumerConnection = factory.createConnection();

Session consumerSession = consumerConnection.createSession(
        false, Session.AUTO_ACKNOWLEDGE);
Queue consumerQueue = consumerSession.createQueue("billing.commands");
MessageConsumer consumer = consumerSession.createConsumer(consumerQueue);

// Wrong: only starts the producer connection, not the consumer connection.
producerConnection.start();

// Right: start the connection that owns the consumer.
consumerConnection.start();

// After processing, close consumer, consumerSession, and both connections
// in reverse creation order.
~~~

You must call `start()` on `consumerConnection`, or share one connection per application design with consistent lifecycle management. Never rely on another connection being started.

### 10.2. Defining a selector without setting the producer property

Consumer:

~~~java
MessageConsumer consumer =
        session.createConsumer(queue, "eventType = 'PaymentCaptured'");
~~~

Producer sets only the JSON body:

~~~java
TextMessage message =
        session.createTextMessage("{\"eventType\":\"PaymentCaptured\"}");
producer.send(queue, message);
~~~

The message **has no `eventType` JMS property**. Fix the producer:

~~~java
TextMessage message =
        session.createTextMessage("{\"eventType\":\"PaymentCaptured\"}");
message.setStringProperty("eventType", "PaymentCaptured");
producer.send(queue, message);
~~~

To filter on fields inside a JSON body, promote that field to a JMS property at publish time or filter at a consumer/application layer. JMS selectors do not parse JSON.

### 10.3. Creating a Topic in producer and a Queue in consumer

Producer:

~~~java
Topic events = session.createTopic("billing.events");
MessageProducer producer = session.createProducer(events);
~~~

Consumer:

~~~java
Queue events = session.createQueue("billing.events");
MessageConsumer consumer = session.createConsumer(events);
~~~

Both objects share a name yet have different semantics. Align destination types and broker configuration; if fan-out is required, both sides must use matching topic/subscription semantics.

### 10.4. Closing the session immediately after creating the consumer

Broken lifecycle example:

~~~java
MessageConsumer createConsumer(Connection connection)
        throws Exception {
    Session session = connection.createSession(
            false, Session.AUTO_ACKNOWLEDGE);
    MessageConsumer consumer =
            session.createConsumer(session.createQueue("billing.commands"));
    session.close(); // consumer depends on closed session
    return consumer;
}
~~~

`MessageConsumer` depends on `Session`; never return a consumer after closing its session. Connection, Session, and Consumer lifetimes must span the entire receive and processing lifecycle.

## 11. Spring JMS: Verify Container and Factory

Listener factory example:

~~~java
import jakarta.jms.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;

@Configuration
public class JmsListenerConfig {
    @Bean
    DefaultJmsListenerContainerFactory billingListenerFactory(
            ConnectionFactory connectionFactory) {

        DefaultJmsListenerContainerFactory factory =
                new DefaultJmsListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrency("1-4");
        factory.setSessionTransacted(true);
        return factory;
    }
}
~~~

Listener:

~~~java
import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {
    @JmsListener(
        destination = "billing.commands",
        containerFactory = "billingListenerFactory")
    public void onMessage(String payload) {
        System.out.println("received billing command");
        // Business processing; exception handling per transaction policy.
    }
}
~~~

This example uses Jakarta JMS; Classic 5.x with `javax.jms` requires the corresponding Spring/provider generation. Do not mix `javax.jms.ConnectionFactory` with a listener container expecting `jakarta.jms.ConnectionFactory`.

Spring containers manage starting connections upon container startup. When a listener receives nothing:

- Check container status in `JmsListenerEndpointRegistry`.
- Verify the factory bean is registered under the exact name.
- Check `autoStartup`, lifecycle phase, and context startup errors.
- Verify `destination` and `containerFactory` on the annotation.
- Check listener/connection recovery exception logs.
- Confirm the listener was not stopped by management code.

Never call `connection.start()` inside `onMessage`; callbacks only run after the container has already received delivery.

## 12. Inspect via Management Console/JMX

### 12.1. Metrics to cross-check

Exact attribute names vary by broker/version, but look for these concepts:

| Metric | Diagnostic meaning |
|---|---|
| Message count/pending | Are messages waiting in the queue? |
| Delivering count/in-flight | How many messages has the broker dispatched without ACK? |
| Consumer count | Are consumers registered on the queue? |
| Enqueue/dequeue/ack count | How are messages sent, received, and acknowledged? |
| Expired count | Did messages expire TTL before consumption? |
| DLQ count | Were messages moved out of the primary queue? |
| Address/queue binding | Is the queue bound to the expected address/routing type? |
| Connection/session count | Did clients connect and create sessions? |

Interpretation:

- **Pending > 0, consumer = 0:** consumer failed to register, listens on another destination, or connection not started depending on broker metric.
- **Pending > 0, consumer > 0, delivering = 0:** suspect non-matching selector, unstarted connection, credits/prefetch, or routing.
- **Pending = 0, enqueue rises:** messages may have been ACKed, moved to DLQ/expiry, or consumed elsewhere.
- **Consumer count rises on a different queue:** destination mismatch is very likely.

`consumerCount` does not always mean the consumer is actually receiving messages; selectors and lifecycle still require verification.

### 12.2. Artemis and Classic have separate admin tools

- **Artemis:** Artemis management console/JMX/management API and CLI for addresses, queues, consumers, message count, delivering count, and bindings.
- **Classic:** Web Console/JMX MBeans for destinations, enqueue/dequeue, consumer count, connections, and DLQs.

Do not copy CLI commands from one provider to the other. Record the broker version and management endpoint before running commands; use read-only permissions when solely investigating.

## 13. 10-Minute Runbook for On-Call

1. **Confirm send:** did the producer throw a send exception? Did the transaction commit? Record `testId`/business ID.
2. **Locate message:** on the exact endpoint broker, inspect queue/address/DLQ/expiry; record pending count.
3. **Verify destination:** Queue or Topic? Exact name/case? Artemis address/queue/FQQN?
4. **Check consumer:** were connection/session/consumer created? Any creation exceptions?
5. **Check start:** in low-level JMS, was `Connection.start()` called on the right connection? Was `JMSContext.start()` called?
6. **Check selector:** test on a test queue with a simple selector and add properties incrementally.
7. **Check security:** are auth/authorization denials logged?
8. **Check client framework:** is the Spring listener container running with `autoStartup`?
9. **Run controlled probe:** test destination, dedicated marker, bounded timeout, avoid consuming production data.
10. **After fix:** confirm old messages are processed or safely remain in the right queue/DLQ; reconcile IDs and ACKs rather than just checking a single new message.

Do not purge queues, blank out selectors, or enable broker-wide auto-create as a default firefighting measure. Those changes can mask the root cause and corrupt data routing.

## 14. Checklist Before Blaming the Broker

- [ ] Did the producer send to the right broker URL/protocol/port?
- [ ] Did the producer transaction commit?
- [ ] Are messages in the right queue/address, or in DLQ/expiry?
- [ ] Do producer and consumer use the same Queue/Topic semantics?
- [ ] Does the destination name match exactly, including dots, prefixes, and case?
- [ ] Does the Artemis address have matching queue bindings/routing type?
- [ ] Is the consumer connected to the right node/broker?
- [ ] Has the connection owning the consumer been started?
- [ ] Was `start()` called on `JMSContext` if using low-level `JMSContext`?
- [ ] Is the Spring listener container running and not stopped?
- [ ] Does the selector reference existing properties with exact name, type, and value?
- [ ] Is the selector free of attempts to parse JSON/XML body fields?
- [ ] Does the user have consume permission and is the destination properly provisioned?
- [ ] Were consumer/session kept open rather than closed before receiving?
- [ ] Is there evidence from pending/delivering/consumer counts and `testId` logs?

## 15. Conclusion

When a consumer receives no messages, separate three questions: **has the connection been started**, **does the selector match the message**, and **is the consumer listening on the right destination**. Creating a JMS connection does not start delivery; selectors filter headers/properties using JMS syntax only; a Queue and a Topic with the same name remain two distinct distribution models. On Artemis, also cross-check address, queue binding, routing type, and FQQN when used.

An effective workflow proves producer commit, locates messages on the broker, reconciles destinations, confirms lifecycle `start()`, and reduces the selector condition-by-condition. With Spring, inspect listener container state since the framework manages start/stop. Only after gathering evidence on the exact broker, queue, and consumer should you conclude the broker is at fault.

A thorough diagnosis leaves clear evidence: endpoint, destination type/name, selector, test ID, pending/delivering/consumer counts, lifecycle state, and probe results. That data lets you fix the true root cause without losing messages or unintentionally widening access controls.
