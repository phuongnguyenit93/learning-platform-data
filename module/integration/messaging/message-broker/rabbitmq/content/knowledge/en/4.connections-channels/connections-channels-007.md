# How Channel-Level Errors Differ from Connection-Level Errors

In RabbitMQ, a Java or Spring AMQP application connects to the broker to publish messages to an **exchange**, route them via **bindings** to **queues**, and then consume and acknowledge processing. Under the same umbrella of "RabbitMQ returned an error," the broker might close **a single AMQP channel** or **the entire AMQP connection**. These two cases differ sharply in blast radius, root causes, and recovery steps.

This lesson belongs to the **Connections and Channels** chapter for RabbitMQ asynchronous messaging systems. After this lesson, you will be able to recognize errors from `channel.close`, `connection.close`, or TCP/TLS drops; handle errors appropriately in the RabbitMQ Java Client and Spring AMQP; and evaluate impacts on publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, and cluster operations.

## 1. Connection and Channel Are Two Distinct Levels

In **AMQP 0-9-1**, a **connection** is a protocol session running over a network link, typically TCP or TLS. After authenticating and selecting a virtual host (*vhost*), the application can open multiple logical **channels** on the same connection. Each channel carries commands for publishing, consuming, declaring, and acking, along with its own state such as delivery tags and publisher confirm sequence numbers.

```mermaid
flowchart TB
    APP["Java / Spring AMQP Application"] --> TCP["TCP/TLS connection to RabbitMQ node"]
    TCP --> AMQP["AMQP connection: auth, vhost, heartbeat"]
    AMQP --> CH1["Channel 1: publish"]
    AMQP --> CH2["Channel 2: consume"]
    AMQP --> CH3["Channel 3: declare topology"]
    CH1 --> BROKER["Broker-side exchange / queue / delivery"]
    CH2 --> BROKER
    CH3 --> BROKER
```

| Characteristic | Connection | Channel |
| --- | --- | --- |
| Unit | AMQP session bound to a network socket | Logical stream *multiplexed* inside a connection |
| State | Authentication, vhost, heartbeat, protocol parameter negotiation | AMQP commands, consumers, delivery tags, channel publisher confirms |
| Cost | Relatively high: socket, TLS, authentication, and connection state | Lighter; still consumes broker and client resources |
| Protocol close command | `connection.close` / `connection.close-ok` | `channel.close` / `channel.close-ok` |
| When closed by error | All channels and consumers depending on the connection become unusable | Only that channel closes; other channels can continue if the connection is healthy |
| Reusability | Closed connection requires a new connection or client recovery mechanism | Closed channel requires creating a new channel after fixing the cause |

**Principle:** channels belong to a connection. When the connection drops, all its channels drop with it. When one channel fails, the connection usually stays alive and other channels do not automatically fail. However, repeated channel failures across many channels can still halt the application functionally.

For example, the same connection has channel A for publishing and channel B for consuming. A queue declaration error on A may close **only A**, while B keeps receiving messages. Conversely, losing TCP causes **both A and B to lose communication** with the broker.

## 2. Classifying Errors by Scope and Signal

### 2.1. Channel-Level Errors: Invalid AMQP Operations

RabbitMQ may send the **`channel.close`** method when a command on a channel violates a resource or protocol condition. The broker typically attaches a **reply code**, **reply text**, and details of the offending method. The client replies with `channel.close-ok`; that channel must no longer be used to publish or ack.

Common examples:

- **`404 NOT_FOUND`**: publishing to a nonexistent exchange, or `basic.consume` / `queue.declare-passive` targeting a nonexistent queue in the current vhost.
- **`406 PRECONDITION_FAILED`**: redeclaring a queue with properties inequivalent to the existing queue, such as differing `durable` flags; or sending `basic.ack` with an invalid delivery tag on that channel.
- **`403 ACCESS_REFUSED`**: performing an operation on a resource for which the user lacks the required permissions; close scope depends on the phase and method raising the error.

Example queue declaration error:

```text
Channel shutdown: 406 PRECONDITION_FAILED
inequivalent arg 'durable' for queue 'billing.jobs' in vhost '/'
```

Suppose `billing.jobs` already exists with `durable=true`, yet the client redeclares the same name with `durable=false`: the broker rejects the mismatch and **closes the issuing channel**. The broker does not silently convert an existing queue from durable to non-durable. After this error, the application must fix the declaration or migrate topology before opening a new channel; opening a new channel and resending the exact same invalid command will simply reproduce the error.

**Distinction:** publishing to an **existing exchange that has no matching binding** is normally an *unroutable message*, not a `404` missing-exchange error. With `mandatory=true`, the broker can send `basic.return`; if publisher confirms are enabled, confirms must still be handled separately. Do not infer "no queue received it" merely from the channel staying open or the publisher receiving a confirm.

### 2.2. Connection-Level Errors: Protocol Session or Transport Unusable

RabbitMQ may emit **`connection.close`** when a connection-scoped error occurs, such as handshake failures, session policy violations, or severe protocol breaches. A client can also lose a connection **without receiving `connection.close`**, e.g., TCP reset, broker process termination, network outage, or heartbeat timeout.

Situations to distinguish:

1. **Error during connection setup:** invalid credentials, unauthorized vhost, mismatched TLS settings, or protocol negotiation failure. The connection may never reach a fully open state. Exact error details depend on the handshake phase.
2. **Broker-initiated connection close:** `connection.close` may appear with a reply code and description. In a protocol-level close, both sides exchange `connection.close` and `connection.close-ok` while still reachable.
3. **Transport loss:** socket closes/times out or heartbeats stop arriving; an AMQP error code from the broker may not exist.
4. **Application-initiated close:** `connection.close()` in the client is a normal shutdown sequence and should not automatically be treated as a production incident.

```mermaid
flowchart TB
    C["AMQP connection"] --> A["Channel A: publisher"]
    C --> B["Channel B: consumer"]
    C --> D["Channel C: topology"]
    X["channel.close on A"] -.->|"Only A closes"| A
    Y["connection.close / TCP loss"] -->|"Entire session ends"| C
    style X stroke-dasharray: 5 5
```

On a RabbitMQ node, a **memory/disk alarm** can trigger publisher connection throttling (*connection.blocked*). This is **flow control**, not a closed connection. Likewise, slow clients, small `prefetch` values, or growing queue backlogs are performance signals, not sufficient grounds to conclude a channel/connection error.

### 2.3. Quick Comparison Across Scenarios

| Scenario | Common Error Level | Immediate Impact | First Action to Take |
| --- | --- | --- | --- |
| Publishing to a nonexistent exchange | Channel, usually `404 NOT_FOUND` | Issuing channel closes | Check exchange, vhost, declaration/deployment order |
| Redeclaring queue with inequivalent properties | Channel, usually `406 PRECONDITION_FAILED` | Declaring channel closes | Compare `durable`, `exclusive`, `autoDelete`, arguments/policies |
| Acking with a delivery tag not belonging to the channel or already acked | Channel, usually `406 PRECONDITION_FAILED` | Acking channel closes; delivery not safely acked | Review delivery tag management and consumer threading |
| Consumer exceeds broker-configured ack timeout | Channel, possibly `406 PRECONDITION_FAILED` | Consumer channel closes; unacked messages may requeue | Check processing duration, timeout, prefetch |
| Wrong password/vhost during handshake | Connection setup | Connection fails to open | Check credentials, vhost permissions, TLS, and logs |
| Broker restart or TCP reset | Connection/transport | All channels on the connection are lost | Check broker/network and reconnect mechanism |
| Broker sends `connection.blocked` due to alarm | **Not a close error** | Publishing may block; consuming/monitoring depends on state | Check memory/disk alarms and processing speed |
| Valid consumer `basic.nack(requeue=false)` | **Not a protocol error** | Delivery rejected; may go to DLX if configured | Monitor dead-lettering and application retries |

Note: this table describes **typical AMQP 0-9-1 behavior**, not an invariant rule that every occurrence of a given reply code always closes at the same level. Always inspect **the close method, the phase where the error occurred, and actual logs**.

## 3. Why Does the Broker Close Only One Channel in Many Cases?

AMQP multiplexing lets independent channels share one connection. An invalid method on channel A usually does not require tearing down channel B. This hierarchy isolates logic errors to a single publish/consume flow, avoids full TCP/TLS reconnect overhead, and lets the application react purposefully.

Nevertheless, **a channel is not a hard security boundary or an isolated transaction domain between services**. Channels on the same connection share the authenticated identity, vhost, and network link. If the vhost is wrong, the broker process crashes, or the network fails, all channels are affected together.

When designing applications, remember:

- **Queue/exchange resources belong to the vhost**, not the channel. A channel closing from a bad declaration does not automatically delete the queue.
- **Delivery tags are channel-scoped**. Acking on another channel or double-acking a tag can cause the broker to close the channel with `unknown delivery tag`.
- **Publisher confirm sequence numbers are also channel-scoped**. Do not mix confirm states across channels, especially when a channel is recreated.
- **Consumers are bound to the channel they subscribed on**. When the channel closes, that consumer is canceled; delivered-but-unacked messages typically become eligible for redelivery per queue rules when the broker handles the channel close.
- **Durable queues do not imply durable channels**. Classic/quorum queues govern message persistence and fault tolerance; channels remain transient communication sessions.

## 4. Impact on Publishing and Publisher Confirms

Publisher confirm tells you the broker processed the publish per the guarantee level of the relevant data path; it does not confirm that a consumer committed business logic.

When a **publisher channel closes** before the application observes all confirms, pending publishes become **uncertain**: some may have been received/persisted by the broker, others may not. Channel closure **neither proves all unconfirmed messages failed**, nor guarantees they succeeded.

When a **connection drops**, the same applies to every publisher channel on that connection. Even if the client automatically reconnects, reopening connections/channels **cannot automatically reconstruct the outcome of every in-flight publish**.

A reliable publisher strategy typically requires:

1. Generating a **stable ID** for each message or business event.
2. Tracking in-flight confirms per channel, handling **ack/nack/return** according to their semantics.
3. When a channel/connection drops before confirm, routing uncertain messages into a **controlled retry workflow** or outbox; avoid marking them "definitely sent" without proof.
4. Designing **idempotent** consumers, since retrying a message already accepted by the broker can produce duplicate deliveries.
5. Monitoring target queues, bindings/routing keys, permissions, and vhosts; when routing guarantees matter, enable and handle **mandatory returns** appropriately.

**Example:** Order Service publishes `order.created` and the connection drops right before the confirm callback runs. If it retries the same event, Billing Service may receive it twice. Use `eventId`/`orderId` to guarantee once-only business execution, such as recording processed IDs inside the database transaction. Never treat "the broker only returns one confirm" as end-to-end exactly-once delivery.

## 5. Impact on Consumer Acknowledgements, Retries, and Dead-Lettering

Deliveries sent to a consumer whose **ack has not yet been recorded by the broker** remain eligible for redelivery when the channel or connection closes. This matters for both classic queues and quorum queues, even though storage and delivery policies differ.

Suppose Billing Service reads a message, commits to the database, and then loses the connection **before `basic.ack` reaches the broker**. The broker has no evidence the message was processed, so it may redeliver it. This is expected *at-least-once* behavior, not a bug where "RabbitMQ duplicates messages randomly."

If a consumer uses manual acknowledgement:

- Call **`basic.ack(deliveryTag, false)`** after required results have been committed. The delivery tag must come from a delivery on the **same channel**.
- Use **`basic.nack`** or **`basic.reject`** to refuse a delivery when appropriate. `requeue=true` puts the message back for processing; doing so endlessly creates failure loops.
- With **`requeue=false`**, the message can be routed to a dead-letter exchange (DLX) **if proper dead-letter configuration and conditions exist**; without a valid target, the message may be dropped.
- If the broker already closed the channel, **do not retry ack/nack on that closed channel**. The application must re-establish the consumer/channel and let the broker handle redelivery based on message state.

`406 PRECONDITION_FAILED - unknown delivery tag` is usually a technical signal that ack logic is broken, such as using a tag from one consumer on another channel or acking the same tag twice. **Increasing retry counts or reconnecting will not fix that logic bug.**

In high-throughput systems, **prefetch** limits how many unacked deliveries a consumer holds. If processing exceeds the broker's acknowledgement timeout limit, RabbitMQ may close the consuming channel; in that case inspect handler duration, configured timeout, and task breakdown instead of blindly raising the timeout.

## 6. RabbitMQ Java Client Example: One Channel Fails, Connection Stays Alive

The following example uses the RabbitMQ Java Client (AMQP 0-9-1). It intentionally declares the same queue twice with different `durable` flags. The second declaration is rejected by the broker and **channel A** closes; **channel B** can still run `queueDeclarePassive` if the connection remains healthy.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.io.IOException;

public class ChannelErrorDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost"); // Replace with actual host and auth config.

        try (Connection connection = factory.newConnection()) {
            Channel channelA = connection.createChannel();
            Channel channelB = connection.createChannel();

            connection.addShutdownListener(signal ->
                    System.out.println("CONNECTION shutdown: " + signal.getReason()));
            channelA.addShutdownListener(signal ->
                    System.out.println("CHANNEL A shutdown: " + signal.getReason()));

            channelA.queueDeclare("demo.jobs", true, false, false, null);

            try {
                // Queue already exists with durable=true -> intentionally triggers 406.
                channelA.queueDeclare("demo.jobs", false, false, false, null);
            } catch (IOException expected) {
                System.out.println("Declare on A failed: " + expected);
            }

            System.out.println("Connection open: " + connection.isOpen());
            System.out.println("Channel A open: " + channelA.isOpen());
            System.out.println("Channel B open: " + channelB.isOpen());

            // Can still query the queue using B while the connection is healthy.
            channelB.queueDeclarePassive("demo.jobs");
        }
    }
}
```

Before running, prepare a reachable broker at `localhost:5672` with valid credentials/vhost and the RabbitMQ Java Client dependency. The sample uses queue name `demo.jobs`; **run only in a test environment**, because the declaration deliberately triggers `PRECONDITION_FAILED`. In production, fix the declaration config or plan a migration to change queue attributes; never delete a queue holding messages just to silence the error.

In the Java Client, `ShutdownSignalException` provides details on the close signal, including `getReason()` and `isHardError()`; `isHardError()` helps distinguish **connection-level (hard error)** shutdowns from **channel-level (soft error)** ones when a matching shutdown signal arrives. Still, a TCP failure can surface as `IOException`/shutdowns in several places; always inspect the root cause and distinguish application-initiated `close()` calls.

### After an Error, Can a New Channel Be Opened?

If the connection is still open and **the root cause has been fixed**, you can create a new channel via `connection.createChannel()` to continue. There is no API to "revive" the exact channel the broker already closed. If the connection itself closed, you must create a new connection or rely on the client's recovery mechanism.

In particular, **do not use the same Java Client `Channel` concurrently from multiple threads** without proper synchronization/guarantees. The Java Client advises against arbitrarily sharing channels across threads, especially during concurrent publishing; improper sharing causes interleaved frames, confirm errors, or unpredictable behavior. For consumers, ensure acks go out on the channel that delivered the message and never double-ack.

## 7. How Does Spring AMQP Handle Channel and Connection Errors?

In Spring AMQP, applications typically use **`CachingConnectionFactory`**, `RabbitTemplate`, and listener containers. The framework manages connections/channels so individual business calls do not open sockets manually. A failed channel may be evicted from the cache and replaced by a new channel, depending on management mechanics and settings. **That does not mean the framework automatically fixes broken topology, permissions, routing, or ACK logic.**

Topology declaration example:

```java
@Configuration
class MessagingConfig {
    @Bean
    TopicExchange ordersExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable("billing.jobs").build();
    }

    @Bean
    Binding orderBinding(Queue billingQueue, TopicExchange ordersExchange) {
        return BindingBuilder.bind(billingQueue)
                .to(ordersExchange)
                .with("orders.created");
    }
}
```

If another service previously declared `billing.jobs` with incompatible attributes, Spring's declaration calls can hit **`406 PRECONDITION_FAILED`**. Check existing definitions/policies and align configurations across services. Restarting the listener repeatedly will not make the broker alter the properties of an existing queue.

Manual ACK consumer example; notice the callback retrieves the exact delivery tag from the message and acks via **the receiving channel**:

```java
@Component
class BillingListener {
    private final BillingService billingService;

    BillingListener(BillingService billingService) {
        this.billingService = billingService;
    }

    @RabbitListener(queues = "billing.jobs", ackMode = "MANUAL")
    public void handle(org.springframework.amqp.core.Message message,
                       com.rabbitmq.client.Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            billingService.processIdempotently(message.getBody());
        } catch (BusinessProcessingException ex) {
            // requeue=false: routes to DLX if topology is configured appropriately.
            channel.basicNack(tag, false, false);
            return;
        }

        channel.basicAck(tag, false);
    }
}
```

`BillingService` and `BusinessProcessingException` are business components you define yourself. This pattern illustrates **intentionally sending processing failures to a DLX**; classify transient errors separately for proper retries. If `basicAck` throws because the channel or connection closed, **do not follow up with `basicNack` on the same closed channel**. Redelivery can occur, so business processing must remain idempotent. When using listener container automatic ack (`AcknowledgeMode.AUTO`), the container normally acks after the listener finishes successfully; Spring's `AUTO` is not equivalent to AMQP's `autoAck=true`.

### Connection Recovery Differs from Fixing Channel Errors

When the network drops, connections can be re-established and Spring listener containers re-create consumers. RabbitMQ Java Client also has automatic network recovery when suitably configured; when using Spring AMQP, follow the recovery model of **your Spring version** and avoid configuring two conflicting recovery mechanisms.

Do not treat **automatic recovery** as a fix for invalid AMQP commands like `404` missing exchange, `406` queue declare mismatch, or bad delivery-tag acks. Those errors require **fixing code, topology, permissions, or channel management**. In all cases, applications must still handle unconfirmed publishes and redeliveries after recovery.

## 8. Observing and Diagnosing on the Broker

To tell which level failed, read the **first close signal**, then inspect events occurring around that timestamp. Do not look only at a generic framework-layer "RabbitMQ connection lost" message.

With RabbitMQ CLI on a node where you have proper permissions, you can inspect:

```bash
# Node liveness and runtime status.
rabbitmq-diagnostics status

# Active connections; closed connections no longer appear in the list.
rabbitmqctl list_connections name state channels

# Active channels; closed channels also disappear from the list.
rabbitmqctl list_channels connection name number consumer_count

# Inspect topology and message readiness in the default vhost.
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_queues -p / name durable messages_ready messages_unacknowledged consumers

# If the incident involves node loss or failover.
rabbitmqctl cluster_status
```

CLI column names can vary across releases; consult the help output for your exact RabbitMQ version if a field is unsupported. Broker logs are typically the most helpful source for inspecting **reply codes, vhosts, queue/exchange names, accounts, channels/connections, and heartbeat messages**. The Management UI (if enabled) helps observe connections, channels, consumers, throughput, and resource alarms, though closed entities vanish from live lists; correlate with earlier logs.

### Reading Signals in Logs

| Signal | Reasonable Inference | Premature Conclusion to Avoid |
| --- | --- | --- |
| `channel.close`, `NOT_FOUND`, exchange/queue name | Check topology in the right vhost | A channel error does not mean TCP was lost |
| `channel.close`, `PRECONDITION_FAILED`, `inequivalent arg` | Resource already exists with different attributes | Broker will not automatically alter existing configuration |
| `unknown delivery tag` | ACK/NACK used an out-of-scope or duplicate tag | Do not retry ack on a new channel with the old tag |
| `connection.close` with reply code | Broker closed at connection scope | Not every queue is necessarily broken |
| `missed heartbeats`, socket reset, or I/O timeout | Network connection is no longer usable | Unknown whether the last publish failed or succeeded |
| `connection.blocked` / alarm | Broker is throttling due to resource pressure | Does not mean the connection has closed |

### When a Cluster Has Multiple Nodes

A client binds each connection to one specific RabbitMQ node, even behind a load balancer. When that node fails, **connections to the failed node drop**; reconnecting to another node does not guarantee every queue is available. Check queue type and data state: **quorum queues** require a majority of members available, whereas classic queues do not automatically have replicas on every node.

A `404` when a client switches nodes should not immediately be blamed on replication: it can also stem from a different vhost, undeclared resources, permissions, or startup ordering. Cluster health and channel errors are **two diagnostic layers that must be examined together**.

## 9. Incident Runbooks by Scenario

### A. Only One Channel Closed Due to `404` or `406`

1. Extract the **reply code**, resource name, vhost, failing method, and first stack trace.
2. Compare topology/arguments/permissions across code, Spring config, and the live broker. For `unknown delivery tag`, inspect the receive and ACK flow.
3. Fix the root cause: create the right exchange/queue, adjust bindings, align queue types, fix permissions, or ack on the proper channel.
4. Open a new channel / restart the affected component per framework rules, test a small publish/consume, and watch logs.
5. Reconcile unconfirmed publishes or unacked deliveries via retry + idempotency.

### B. Connection Closed or TCP Lost

1. Distinguish **application close**, **server-initiated close**, handshake error, and **network loss** via logs/timestamps.
2. Check host/port, DNS, firewall, TLS, credentials, vhost, heartbeat, broker health, and load balancers.
3. Use bounded reconnect/recovery with exponential backoff and jitter; do not open new connections in an uncontrolled tight loop.
4. Recreate consumers/channels/topology per client/framework responsibility; verify queue availability and permissions on the new node.
5. Reconcile unconfirmed publishes, potential redeliveries, and committed business state.

### C. No `close`, but Messages Are Delayed

Check `messages_ready`, `messages_unacknowledged`, publish/deliver/ack rates, prefetch, consumer count, memory/disk alarms, connection blocked state, and downstream latency. If messages are published without reaching queues, check `mandatory` returns and bindings. **Increased latency or backlog alone is not a channel/connection error.**

## 10. Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| "If one channel fails, every channel closes." | A channel error normally closes only that channel; a connection error affects all channels on that connection. |
| "Reconnecting fixes every `PRECONDITION_FAILED`." | Reconnecting does not alter existing queue attributes or improperly used delivery tags. |
| "A new channel can ACK deliveries from an old channel." | Delivery tags are channel-scoped; a new channel does not own old tags. |
| "Publisher connection loss means the last message never reached the broker." | The outcome of unconfirmed publishes is uncertain; retrying can produce duplicates. |
| "Publisher confirm success means the consumer finished." | Broker confirmation and consumer acknowledgement are two independent phases. |
| "`basic.nack` is a protocol error." | NACK is a valid delivery control method; only misusing tags causes errors. |
| "Quorum queues alone eliminate the need for client-side recovery." | Quorum provides data fault tolerance while majority holds; it does not keep TCP connections alive or eliminate retry/duplicate handling. |

## 11. Scenario-Based Self-Check

1. An application has one connection and three channels. One channel declares `orders.queue` with `durable=false` while the queue already exists with `durable=true`. Which channel is affected? What must you fix before opening a new channel?
2. A publisher receives a connection error callback right after `basic.publish`, before receiving a confirm. Can you conclude the broker did not persist the message? How do you prevent duplicates when resending?
3. A consumer finishes its database update and then ACKs using a delivery tag taken from another channel. How might the broker react? Why won't opening a new channel and resending the old tag fix the error?
4. In a three-node cluster, one node restarts and drops client TCP connections. Why must you check both connection recovery **and** quorum queue status?
5. The broker reports `connection.blocked` upon exceeding the memory watermark without sending `connection.close`. Should this be treated as a lost connection? Which metrics should you check?
6. Spring AMQP repeatedly logs `PRECONDITION_FAILED` when auto-declaring a queue. Will restarting the pod permanently fix it? Which client and broker settings should be inspected?

**Key takeaway:** A **channel error** is typically an AMQP operation failure scoped to one channel, requiring fixing the command, topology, or ACK logic and creating a new channel. A **connection error** terminates the protocol session and all associated channels, requiring investigation of transport, auth, broker health, and reconnect behavior. Both can leave unconfirmed publishes or unacked deliveries requiring reconciliation; therefore **publisher confirms, consumer acknowledgements, controlled retries, idempotency, and monitoring** are inseparable parts of reliable RabbitMQ operations.
