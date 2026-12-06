# Heartbeat and Detecting Dead Connections

## Learning Objectives

After this lesson, you will be able to:

- Explain why a TCP/AMQP connection may have lost the ability to exchange data without the application or RabbitMQ knowing immediately.
- Describe **AMQP 0-9-1 heartbeat**, its sending cadence, how values are negotiated, and how dead connections are detected.
- Distinguish **heartbeat**, **TCP keepalive**, **connection timeout**, **publisher confirm**, and **consumer acknowledgement**.
- Configure heartbeat and connection recovery for **RabbitMQ Java Client** and **Spring Boot/Spring AMQP**.
- Identify false positives caused by network latency, JVM pauses, or overload; practice observing connections and choosing suitable thresholds.

## 1. The Problem: A Connection That "Looks Open" but Is No Longer Usable

Suppose an order processing service (*Order Service*) keeps a TCP connection to RabbitMQ to publish `order.created` events. The connection is established at 09:00, but at 09:05 a network failure occurs between the application and the broker: a router drops the route or a firewall drops packets without sending a socket-close signal.

In this situation:

1. The application may still hold a `Connection` object and assume it is usable.
2. RabbitMQ may still retain the connection state for some period of time.
3. Subsequent packets sent may block, hang, or only raise an error after the OS exhausts TCP retry timeouts.
4. The publisher must not assume an event reached the broker merely because the connection worked earlier.

This is an **undetected dead connection** (*stale/half-open connection*). In asynchronous messaging systems, detecting this situation early is critical: consumers cannot receive work, publishers can get stuck, and connection/channel resources can remain occupied.

**AMQP heartbeat** is a mechanism that sends periodic protocol-level signals so both sides have a basis for recognizing that the peer can no longer exchange data.

> Heartbeat only verifies the liveness of the **AMQP transport link** to a certain degree. It does not prove a user received a notification, a consumer completed business processing, or a database transaction committed.

## 2. Where Does Heartbeat Sit in RabbitMQ Architecture?

The AMQP 0-9-1 model typically runs multiple **channels** inside a single **connection**. The connection uses a TCP connection to RabbitMQ; channels are logical streams enabling the application to publish/consume without opening a TCP socket per operation.

```mermaid
flowchart LR
    subgraph APP["Java / Spring AMQP Application"]
        CH1["Channel 1: publish"]
        CH2["Channel 2: consume"]
        CON["AMQP Connection"]
        CH1 --> CON
        CH2 --> CON
    end
    CON <-->|"TCP + AMQP frames + heartbeat"| RMQ[("RabbitMQ node")]
```

**Heartbeat belongs to the connection, not individual channels.** Therefore:

- When there is no activity on channels, the client and broker still exchange heartbeats over the connection.
- If a connection is closed due to heartbeat timeout, all channels attached to it become unusable.
- A channel closed by an error such as declaring a queue with mismatched parameters **does not mean** the TCP connection is dead.
- A consumer running a slow task **does not necessarily** cause a heartbeat timeout if the client's I/O/heartbeat thread continues to be serviced normally.

Heartbeat belongs to **AMQP 0-9-1** discussed in this lesson. For AMQP 1.0 or the RabbitMQ Stream Protocol, connection checking, parameters, and client APIs may differ; do not blindly apply AMQP 0-9-1 configuration commands to every protocol.

## 3. How Does AMQP 0-9-1 Heartbeat Work?

### 3.1. Heartbeat Negotiation at Connection Setup

During the AMQP 0-9-1 handshake, the broker proposes a **heartbeat timeout** (in **seconds**) and the client sends its requested value. Both sides arrive at **one negotiated timeout threshold** for the connection.

With RabbitMQ's standard negotiation rules:

- If **both values are greater than 0**, the **smaller value** is chosen.
- If **one side is 0**, the **larger value** is chosen.
- Only when **both sides are 0** is heartbeat disabled.

Thus, setting `0` on the client side alone **does not guarantee heartbeat is disabled** if the broker still proposes a positive number.

| Broker Proposed | Client Requested | Negotiated Timeout | Explanation |
|---:|---:|---:|---|
| 60 s | 20 s | 20 s | Both positive, take the smaller |
| 60 s | 90 s | 60 s | Both positive, take the smaller |
| 60 s | 0 s | 60 s | One side is 0, take the larger |
| 0 s | 20 s | 20 s | One side is 0, take the larger |
| 0 s | 0 s | 0 s | Heartbeat disabled |

In many RabbitMQ configurations, the broker proposes **60 seconds** by default. Actual defaults can still vary when administrators configure the broker or clients use custom policies, so always **verify the negotiated value** on the connection.

### 3.2. Sending Cadence and Timeout Detection

If the negotiated timeout is `T` seconds, both sides typically send a **heartbeat frame** roughly every `T / 2` seconds when there is no other AMQP traffic. **Any valid AMQP frame received** also indicates the connection is active; a separate heartbeat frame is not required if the peer is continuously publishing/consuming/acking.

When one side receives no frames long enough to exceed the threshold, it treats the connection as dead and closes it. A common practical explanation is that **two consecutive missed heartbeats** can lead to a timeout.

```mermaid
sequenceDiagram
    participant C as Java Client
    participant B as RabbitMQ
    Note over C,B: Timeout T = 20 seconds, heartbeat cadence approx. 10 seconds
    C->>B: AMQP heartbeat
    B->>C: AMQP heartbeat
    Note over C,B: Network failure: frames can no longer arrive
    C--xB: Heartbeat / frame lost
    B--xC: Heartbeat / frame lost
    Note over C,B: After approx. T without frames, each side can detect timeout
    Note over C,B: Connection closed; client performs recovery if configured
```

This is an idealized model to understand the mechanism. Actual detection timing **is not strictly equal to `T`**: it also depends on scheduling, CPU load, JVM/OS behavior, traffic on the connection, and client/broker implementation.

For example, with `T = 20 s` and an idle connection with no business traffic, heartbeats normally occur roughly every 10 seconds. If both beats fail to arrive, one side has grounds to consider the connection dead after roughly the timeout period.

### 3.3. Heartbeat Is Not a Promise of "Processing Complete"

| Mechanism | Question Answered | Does Not Prove |
|---|---|---|
| **AMQP heartbeat** | Has the AMQP link received frames from the peer recently? | Message was routed, consumer processed it |
| **Publisher confirm** | Has the broker acknowledged the publish at its boundary? | Consumer finished the business transaction |
| **Consumer ack** | Has the consumer acknowledged the delivery per processing policy? | All side effects in external systems completed without duplication |
| **TCP keepalive** | Does the TCP socket show signs of being dead at the OS layer? | AMQP or business logic completed |
| **Connection timeout** | Did opening a new connection exceed the configured wait time? | Connection will stay alive after opening |

These mechanisms complement one another. A system can have healthy heartbeats while consumers fail business logic, or an active connection while queues build a backlog due to slow processing.

## 4. How to Choose a Heartbeat Interval?

A short timeout detects connection loss earlier, but also increases the risk of **falsely marking** a connection as dead (*false positive*) during network latency, CPU overload, or long JVM pauses. A long timeout reduces false positives but keeps broken connections around longer.

| Negotiated Timeout | Characteristics | When to Consider |
|---|---|---|
| Very short, e.g., 1–4 s | Prone to false positives during jitter, GC pauses, or unstable networks | Usually unsuitable as a default |
| Around 5–20 s | Fairly fast detection; requires stable infrastructure and load | May fit many apps needing fast detection |
| Around 20–60 s | More tolerant of brief latency spikes | Reasonable if network/load is unpredictable or instant detection is unnecessary |
| 0 s when both sides agree | No AMQP heartbeat | Use only when an alternative exists and trade-offs are understood |

**Starting point for labs:** configure the client to request around **20 seconds**, and observe the negotiated timeout and application behavior. Actual operational values must be tested under production-like load and network latency; there is no single universal optimum.

If the broker or application frequently experiences pauses longer than the timeout, consider improving system health, increasing the timeout, and fixing the root cause of pauses before aggressively lowering the threshold.

## 5. Hands-On: Configuring Heartbeat with RabbitMQ Java Client

The following example uses **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`) in a lab environment with RabbitMQ running at `localhost:5672`, vhost `rabbitmq_lab`, user `lab_student`. You must provide the password via the `RABBITMQ_PASSWORD` environment variable.

### 5.1. Opening a Connection with Heartbeat and Automatic Recovery

```java
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.Recoverable;
import com.rabbitmq.client.RecoveryListener;

public class HeartbeatLab {
    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("RABBITMQ_PASSWORD is not set");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);

        // Wait time when ESTABLISHING the TCP connection (milliseconds).
        factory.setConnectionTimeout(10_000);
        // Heartbeat interval REQUESTED by the client (seconds).
        factory.setRequestedHeartbeat(20);
        // Java Client reconnects automatically on eligible connection errors.
        factory.setAutomaticRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5_000);

        try (Connection connection = factory.newConnection("heartbeat-lab")) {
            connection.addShutdownListener(cause ->
                    System.out.println("Connection shutdown: " + cause));

            if (connection instanceof Recoverable recoverable) {
                recoverable.addRecoveryListener(new RecoveryListener() {
                    @Override
                    public void handleRecoveryStarted(Recoverable r) {
                        System.out.println("Starting connection recovery");
                    }

                    @Override
                    public void handleRecovery(Recoverable r) {
                        System.out.println("Connection recovered");
                    }
                });
            }

            System.out.println("Connection open; keeping idle for 120 seconds");
            // No messages sent: heartbeats can still be exchanged.
            Thread.sleep(120_000);
        }
    }
}
```

**Reading configuration units accurately:**

- `setRequestedHeartbeat(20)` uses **seconds**; 20 is the client's request, while the effective value depends on negotiation with the broker.
- `setConnectionTimeout(10_000)` uses **milliseconds** for connection establishment; it does not replace heartbeat on an existing connection.
- `setNetworkRecoveryInterval(5_000)` uses **milliseconds** to space out reconnection attempts during automatic recovery.
- `setAutomaticRecoveryEnabled(true)` enables **RabbitMQ Java Client** connection recovery. Reconnecting does not mean the application has recovered all business state or in-flight operations.

The code uses `instanceof` pattern matching suitable for modern JDKs (e.g., JDK 17+). For older Java versions, cast after a standard `instanceof` check.

**Crucial note:** automatic recovery does not turn an interrupted publish into a successful one. If the connection drops while a publisher is sending a message and awaiting confirm, the message state may be **unknown**. Applications need controlled retries, message IDs/idempotency, or a transactional outbox when synchronizing with data transactions; never assume "once recovered, the previous message was definitely sent."

### 5.2. Observing the Connection on the Broker

If using a RabbitMQ container named `rabbitmq-lab` in the lab environment, open another terminal while the Java program is waiting:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_connections name state timeout channels
```

Useful columns typically include:

- `name`: connection identifier at the broker.
- `state`: connection state.
- `timeout`: negotiated heartbeat threshold (seconds), if the column is supported by your broker version.
- `channels`: number of channels open on that connection.

You can also open **RabbitMQ Management UI** (typically `http://localhost:15672` if configured and plugin enabled) and navigate to Connections to inspect it. If the connection is missing, verify whether the program is running, connecting to the right node/vhost, or has already closed due to an error or wait completion.

> `rabbitmqctl list_connections` observes the state **currently known by the broker**. It does not prove the client-to-broker link is healthy every millisecond or that the application is processing business logic successfully.

### 5.3. Controlled Disconnection Experiments

In an **isolated lab environment**, you can perform two experiments:

1. **Explicit broker shutdown:** while `HeartbeatLab` is running, stop the lab container and start it again. The client will receive a socket/connection-close error or detect lost contact and attempt recovery per configuration.
2. **Silent connection loss:** use a dedicated lab network simulation tool to drop packets between client and broker **without sending FIN/RST**. Observe how long no frames arrive before one side detects a heartbeat timeout.

Example for the first experiment, **only on a lab RabbitMQ container you control**:

```powershell
docker stop rabbitmq-lab
docker start rabbitmq-lab
```

The commands above **do not isolate heartbeat behavior alone**: stopping the broker can close/break the socket explicitly, causing the client to report an error before the heartbeat timeout expires. The second experiment is what accurately simulates a "silent loss"; a test network environment is needed to avoid affecting other applications.

Before running stop commands, verify the lab broker is not serving users or critical services. Never use a production broker for disruptive testing.

## 6. Configuring Heartbeat for Spring Boot and Spring AMQP

In a Spring Boot application using `spring-boot-starter-amqp`, request a heartbeat in `application.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
    requested-heartbeat: 20s
    connection-timeout: 10s
```

`requested-heartbeat` is the duration proposed by the client (e.g., `20s`); broker and client still negotiate the actual threshold used. `connection-timeout` limits how long opening a connection may take, which is completely different from the heartbeat check interval.

In Spring AMQP, `CachingConnectionFactory` and listener/container components have their own connection management and consumer re-creation mechanisms. When Spring AMQP manages the connection lifecycle, **let Spring handle recovery through its own mechanism**; avoid arbitrarily enabling Java Client recovery on top of the same connection if it leads to two management layers competing to recover.

### 6.1. What Happens with `@RabbitListener`?

Suppose an application uses:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrderEventListener {
    @RabbitListener(queues = "lab.hello")
    public void consume(String body) {
        // Execute business logic; do not assume exactly-once delivery.
        System.out.println("Received: " + body);
    }
}
```

If the connection drops and the listener container recreates the consumer, deliveries not acknowledged before connection loss **may be redelivered**. Therefore, a listener must handle duplicate messages and persist business changes idempotently. Retry configuration, manual acknowledgement, dead-lettering, and prefetch are separate concerns, but must be considered alongside connection drops.

The example above only illustrates where the consumer runs; a real application also needs to declare the `lab.hello` queue, handle errors, configure acknowledgements, and test consistency.

### 6.2. Heartbeat Does Not Replace Health Checks

A connection may still receive heartbeats while the application fails to process messages because:

- The consumer thread pool is blocked.
- The database or a dependent service is slow.
- The queue has accumulated too many pending messages.
- A logic bug causes the consumer to retry endlessly.

Thus, application health checks should include signals such as **listener status**, ready/unacked counts, consume/ack rates, and processing duration, depending on operational goals. Checking only "is the connection open" is insufficient to declare the business processing pipeline healthy.

## 7. Heartbeat vs. TCP Keepalive: How Do They Differ?

**TCP keepalive** is an OS-level mechanism that sends probes on a TCP socket when there is no traffic for a period of time. It can help detect dead connections, but typically has long default thresholds that vary across operating systems.

**AMQP heartbeat** runs at the AMQP protocol layer, has thresholds negotiated in seconds between client and broker, and is understood directly by messaging components.

| Criterion | AMQP Heartbeat | TCP Keepalive |
|---|---|---|
| Operating layer | AMQP application protocol | TCP/OS transport |
| Configured by | RabbitMQ and AMQP client | Operating system, socket options, and environment |
| Detection method | No AMQP frames received within threshold | TCP receives no response to configured probes |
| Typical duration | Can be tens of seconds | OS-dependent; defaults can be long |
| Observability | RabbitMQ/client logs and negotiated timeout | OS tools, network diagnostics |
| Role | Detects loss of AMQP connection reachability | Complements at TCP layer; does not replace AMQP checks |

In production systems, **both heartbeat and TCP keepalive** can be used. You should also consider idle timeouts enforced by firewalls, proxies, or load balancers: a network device may tear down a silent connection if no traffic appears for too long.

**Connection timeout** is yet another setting: it limits the wait time when establishing a new connection, not the monitoring interval of an active connection.

## 8. Why Do Heartbeat Timeouts Happen Even When the Network Looks Healthy?

A connection closed due to heartbeat timeout does not necessarily mean a physical cable was cut. Common causes include:

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Heartbeat timeout occurs under high CPU load | Client or broker is not scheduled in time | CPU, thread scheduling, system load |
| Occurs only during long application pauses | JVM stop-the-world GC pause or suspended process | GC logs, JVM metrics, pause durations |
| Occurs only across different networks/zones | Packet loss, latency spikes, firewall/NAT/proxy | Network metrics, TCP retransmissions, intermediate devices |
| Connection drops after a fixed idle period | Load balancer/firewall idle timeout | Timeout settings and network path |
| Broker closes connection when client is unresponsive | Client failed to send/receive frames for too long | RabbitMQ logs, client runtime, negotiated timeout |
| App sends fine but consumer is slow | Backlog, prefetch, slow business logic | Queue ready/unacked, consume/ack rate, latency |
| Duplicates appear after reconnect | In-flight publish outcome unknown, or consumer redelivery | Publisher confirms, message IDs, idempotency |

**Do not rush to disable heartbeat when false positives appear.** Instead, measure actual pauses in the application/broker, investigate network errors, re-evaluate threshold T, and review recovery policies.

### A Common Pitfall: Slow Consumer Processing

A consumer receives a message requiring a 90-second external service call while the heartbeat is 20 seconds. If the client maintains its I/O and heartbeat loop, the connection **will not necessarily** die just because the handler runs long. However, if the entire process or I/O loop is blocked for 90 seconds, heartbeats cannot be sent/read on time and the connection will close.

Therefore, when designing consumers, avoid blocking library I/O threads, minimize JVM pauses, and review executor/thread pool configuration. Beyond heartbeat, also evaluate **consumer acknowledgement timeout** (if configured on the broker) as a separate mechanism so you do not confuse it with heartbeat timeout.

## 9. Heartbeat, Connection Recovery, and Message Reliability

Detecting a lost connection is only the **first step** of a recovery flow:

```mermaid
flowchart TD
    A["Connection active"] --> B{"AMQP frame arrived within time T?"}
    B -->|Yes| A
    B -->|No| C["Heartbeat timeout or transport error"]
    C --> D["Connection/Channel no longer usable"]
    D --> E["Client reconnects with backoff"]
    E --> F["Recover consumers/topology appropriately"]
    F --> G["Check and reprocess uncertain operations"]
    G --> A
```

During reconnection:

1. **Publisher:** a publish may have been received by the broker before the publisher received the confirm. Retrying can produce duplicate messages; use `messageId`/`eventId` and idempotency. If events must stay tightly coupled with a database transaction, consider a **transactional outbox**.
2. **Consumer:** a delivery that was processed but not acked before connection loss may be redelivered. Ack only after business processing completes per policy, and design against duplicate side effects.
3. **Topology:** some clients/frameworks can recover exchange, queue, binding, or consumer declarations; the extent depends on client, configuration, and resource type. Do not assume temporary queues or session state survive outages.
4. **Quorum queues and durability:** govern how queues store/replicate messages against failures; they **do not replace** heartbeat. Heartbeat also does not prove messages are durably stored.
5. **Backpressure and load limits:** during mass reconnects, many producers/consumers can create load spikes. Use retry schedules with appropriate delays/backoff and bound concurrent connections, channels, and consumers.

In distributed systems, detecting a lost connection cannot instantly distinguish "the peer crashed" from "the network is temporarily unable to deliver." Treat a heartbeat timeout as a signal of **prolonged loss of communication**, not an absolute health check of the remote process.

## 10. Troubleshooting Guide by Symptom

### Case A — Java Client Reports Connection Closed Due to Missed Heartbeats

Check sequentially:

1. Determine the **negotiated timeout** in Connection details or `rabbitmqctl list_connections` while the connection is still open.
2. Correlate failure timestamps on both client and broker; inspect both sides, because either client or broker may detect the timeout first.
3. Check CPU, GC pauses, thread starvation, and connection/channel counts on both sides.
4. Check packet loss, network jitter, NAT, and proxy/firewall idle timeouts.
5. If the threshold is too close to normal latency spikes, increase the timeout reasonably and re-measure; keep verified recovery mechanisms intact.

### Case B — Java Client Still Sees the Connection Object, but Publish Hangs or Fails

Inspect sockets, network path, and publisher confirm signals. During incidents, **do not infer message delivery status solely from `isOpen()`**. A connection object whose state has not yet updated may not immediately reflect a dead network; conversely, the broker may have received the message before the client saw the error.

### Case C — Duplicate or Missing Messages After Reconnection

Heartbeat is usually just the **trigger that detects lost communication**. Investigate publisher confirms, in-flight publish states, consumer acknowledgements, retries, dead-lettering, and consumer idempotency. When suspecting lost messages, inspect publisher logs, broker state, and business state together rather than checking only heartbeat.

### Case D — Need Fast Detection Without False Positives

Test values per environment, such as `20s` then `15s` once real metrics show sufficient stability. Monitor reconnect rates, publish errors, GC pauses, RTT/packet loss, and broker load over a meaningful window. The trade-off between detection latency and false positive rate should be driven by observation, not simply setting T as low as possible.

## 11. Self-Check Questions

**Question 1.** The broker proposes 60 seconds, and the Java Client requests 20 seconds. What is the final timeout?

**Answer:** 20 seconds, because both are positive so the smaller value is chosen.

**Question 2.** The client sets heartbeat to `0`, and the broker proposes `60`. Is heartbeat disabled?

**Answer:** No, under RabbitMQ's standard negotiation rules; the final value is 60 seconds. To disable it, both sides must agree on 0—and that is not a recommended configuration for normal systems.

**Question 3.** Does a 20-second timeout mean the broker sends a heartbeat strictly once every 20 seconds?

**Answer:** No. The heartbeat cadence is typically around `T/2`, i.e., 10 seconds when there is no other AMQP traffic; regular AMQP frames also count as activity.

**Question 4.** Will a consumer taking 60 seconds to process a request necessarily lose its connection when the heartbeat is 20 seconds?

**Answer:** Not necessarily. If the client's I/O/heartbeat thread keeps running, the connection can remain healthy. If the JVM or I/O is blocked for a long time, a heartbeat timeout can occur.

**Question 5.** Why might a publisher need to resend a message after reconnecting while still needing duplicate prevention?

**Answer:** The connection may drop after the broker received the message but before the publisher received the confirm. Resending in that uncertain state can publish the message twice.

**Question 6.** Can AMQP heartbeat replace TCP keepalive, publisher confirms, and consumer acks?

**Answer:** No. These mechanisms operate at different layers and serve different purposes; heartbeat monitors AMQP link reachability, whereas confirms/acks govern delivery lifecycle.

## 12. Summary

**AMQP 0-9-1 heartbeat** helps RabbitMQ and clients detect unreachable connections, especially when the TCP socket has not yet reported an explicit error. Both sides negotiate a **heartbeat timeout T** upon connecting; when idle, they typically send heartbeats roughly every **T/2** seconds and consider the connection dead if no AMQP frames arrive for long enough.

Configure heartbeat to match your real network and load, monitor the negotiated timeout, add TCP keepalive where helpful, and **design connection recovery** for Java Client/Spring AMQP. More importantly, heartbeat **does not guarantee message processing**: reliable RabbitMQ systems still require publisher confirms, consumer acknowledgements, retry/dead-lettering, deduplication, load limiting, security, and operational monitoring.
