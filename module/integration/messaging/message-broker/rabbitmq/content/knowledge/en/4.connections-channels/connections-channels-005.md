# Connection Timeout, Handshake Timeout, and Operation Timeouts

A Java or Spring AMQP application sending messages through RabbitMQ can run into several situations that look similar at first glance: failing to open a connection to the broker, opening a socket where the handshake never completes, hanging while declaring a queue, a publisher waiting too long for confirmation, or a request/reply call receiving no response. **Each situation belongs to a different phase and a different type of timeout.** Increasing a single `timeout` parameter will not necessarily solve them all.

This lesson belongs to the **Connections and Channels** chapter of the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module. The goal is to distinguish **connection timeout**, **handshake timeout**, various **operation timeouts**, and related mechanisms such as AMQP heartbeat, publisher confirms, and consumer acknowledgements. From there, learners can configure, measure, and troubleshoot errors when building asynchronous messaging systems with RabbitMQ, the Java Client, or Spring AMQP.

## 1. Through What Stages Is a Connection Formed?

With AMQP 0-9-1, an application typically goes through the following steps before publishing or consuming:

1. **Resolve the broker address**, choose host/port, and establish a TCP connection.
2. **TLS handshake** if using AMQPS, verifying certificates and completing the encrypted session.
3. **AMQP 0-9-1 handshake**, including protocol identification, parameter negotiation, authentication, and opening a virtual host.
4. **Open a channel** on the existing connection.
5. **Perform operations**: declare exchanges/queues, bind, publish, receive messages, ack, wait for confirms, or receive request/reply responses.

~~~mermaid
sequenceDiagram
    participant A as Java / Spring AMQP
    participant B as RabbitMQ
    Note over A,B: Stage 1: TCP connect
    A->>B: TCP SYN / establish connection
    B-->>A: TCP established
    opt TLS enabled
        Note over A,B: Stage 2: TLS handshake
        A->>B: TLS ClientHello / key exchange
        B-->>A: TLS authenticated and encrypted
    end
    Note over A,B: Stage 3: AMQP handshake
    A->>B: Protocol header
    B-->>A: connection.start
    A->>B: connection.start-ok
    B-->>A: connection.tune
    A->>B: connection.tune-ok, connection.open
    B-->>A: connection.open-ok
    Note over A,B: Stages 4-5: Channel and business operations
    A->>B: channel.open
    B-->>A: channel.open-ok
    A->>B: exchange.declare / queue.declare
    B-->>A: declare-ok
    A->>B: basic.publish
    B-->>A: basic.ack (when publisher confirms enabled)
~~~

The diagram omits some protocol details. What matters is that **TCP being connected does not mean the AMQP connection is ready**: TLS, authentication, heartbeat negotiation, and vhost opening can still fail.

## 2. Timeout Comparison Table

| Type | When Does It Start? | What Is It Waiting For? | Configuration / API Example |
| --- | --- | --- | --- |
| **TCP connection timeout** | Client creates a socket to host/port | Completing the TCP connection step | Java `setConnectionTimeout(5000)`; Spring `spring.rabbitmq.connection-timeout: 5s` |
| **TLS handshake timeout** | TCP connected, client/broker using TLS | Completing the TLS handshake | Broker `ssl_handshake_timeout`, client-side TLS settings depending on library |
| **AMQP handshake timeout** | When performing AMQP protocol initialization | Authentication, negotiation, and opening the AMQP connection | Java `setHandshakeTimeout(10000)`; broker `handshake_timeout = 10000` |
| **Channel RPC timeout** | Client sends an AMQP method expecting a synchronous reply | Receiving `*-ok` or the matching RPC response | Java `setChannelRpcTimeout(15000)`; Spring `spring.rabbitmq.channel-rpc-timeout: 15s` |
| **Publisher confirm wait timeout** | Publisher enabled confirms and actively waits | Broker sending ack/nack for published messages | Java `waitForConfirmsOrDie(5000)` |
| **Request/reply timeout** | Application sends a request and waits for a reply message | Remote consumer processing and sending reply | Spring `spring.rabbitmq.template.reply-timeout: 5s` |
| **Channel cache checkout timeout** | Thread needs a channel from a cache that reached its limit | A free channel becoming available to borrow | Spring `spring.rabbitmq.cache.channel.checkout-timeout: 2s` |
| **Consumer delivery acknowledgement timeout** | Broker delivered a message to a consumer | Consumer acknowledging the delivery within the applicable limit | Broker `consumer_timeout`, depending on version/queue type |
| **Heartbeat timeout** | Connection opened and heartbeat negotiated | Detecting the peer is no longer exchanging traffic | Java `setRequestedHeartbeat(30)`; Spring `spring.rabbitmq.requested-heartbeat: 30s` |

**Particularly easy-to-confuse units:** Java Client APIs `setConnectionTimeout`, `setHandshakeTimeout`, and `setChannelRpcTimeout` usually take **milliseconds**, whereas `setRequestedHeartbeat` takes **seconds**. Spring Boot supports `Duration` values like `5s`, `15s`, `30s`. Numbers in the table are **illustrative examples**, not a universally optimal configuration for every environment.

For Java Client 5.x, documented defaults include roughly **60 seconds** for TCP connect, **10 seconds** for AMQP handshake, and **10 minutes** for channel RPC. The RabbitMQ broker has its own handshake limit, commonly defaulting to **10 seconds**. Always verify the actual version before relying on defaults.

## 3. Connection Timeout: Limiting TCP Establishment Time

**Connection timeout** in the RabbitMQ Java Client primarily bounds the time to open a TCP socket to RabbitMQ. Common examples:

- Host unreachable over the network: may raise `SocketTimeoutException: connect timed out`.
- Port has no listening process: may raise `ConnectException: Connection refused`, usually failing immediately rather than waiting out the full timeout.
- Invalid or unresolvable DNS: may raise `UnknownHostException`; name resolution time may lie outside the specific bound of the TCP connect step.
- Firewall, NAT, proxy, or security group blocking traffic: symptoms depend on whether the network rejects or silently drops packets.

Java configuration example:

~~~java
ConnectionFactory factory = new ConnectionFactory();
factory.setHost("rabbitmq.internal");
factory.setPort(5672);
factory.setConnectionTimeout(5_000); // ms: max 5 seconds for TCP connect
~~~

With Spring Boot:

~~~yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5672
    connection-timeout: 5s
~~~

### How to Find the Root Cause Before Increasing Timeout

1. Check **hostname** and port **5672** (non-TLS AMQP) or the appropriate TLS listener, commonly **5671** if the broker follows that convention.
2. Check whether the domain name resolves to the right IP, especially in Kubernetes or Docker.
3. Test TCP connectivity from **the exact environment running the application** to the broker listener.
4. Inspect pods/containers, services, firewalls, network policies, load balancers, and RabbitMQ listener logs.
5. Measure actual connection times per environment; only raise the limit when network latency is legitimate and justified.

Example on Windows PowerShell:

~~~powershell
Test-NetConnection rabbitmq.internal -Port 5672
~~~

Example on Linux, if `nc` is available:

~~~bash
nc -vz -w 5 rabbitmq.internal 5672
~~~

Both commands only check **TCP reachability**, not user authentication, vhost access, or whether an AMQP handshake succeeds.

**Avoid setting infinite timeouts:** a broken network path can hold waiting threads indefinitely, exhausting worker pools or preventing the application from starting on time. Conversely, too low a timeout causes spurious failures under brief broker or network load.

## 4. Handshake Timeout: TCP Open but AMQP Not Yet Ready

After TCP is established and TLS (if used) has completed, client and broker must execute the **AMQP connection handshake**. Typical AMQP 0-9-1 steps include `connection.start`, `connection.start-ok`, `connection.tune`, `connection.tune-ok`, `connection.open`, and `connection.open-ok`.

During this process, both sides:

- Agree on parameters such as `channel-max`, `frame-max`, and heartbeat.
- Authenticate credentials using a mechanism accepted by the broker.
- Verify permission to open the **virtual host** requested by the client.

If the client sends/receives too slowly, one side stops responding, or a network layer interferes, the handshake can expire even though TCP connected.

### 4.1. Limit on the Java Client Side

~~~java
ConnectionFactory factory = new ConnectionFactory();
factory.setConnectionTimeout(5_000); // TCP connect: 5 seconds
factory.setHandshakeTimeout(10_000); // AMQP 0-9-1 handshake: 10 seconds
~~~

`setHandshakeTimeout` applies to the AMQP handshake phase; it **does not** limit `basic.publish` execution, publisher confirm waiting, or consumer message processing.

### 4.2. Limit on the RabbitMQ Broker Side

In **rabbitmq.conf**, administrators can set:

~~~ini
# Limit for completing AMQP handshake, milliseconds
handshake_timeout = 10000

# Limit for broker-side TLS handshake, milliseconds
# Effective only when using a TLS listener.
ssl_handshake_timeout = 5000
~~~

These are **two distinct phases**: TLS handshake runs before AMQP handshake. Broker-side settings do not automatically alter client-side timeouts. If the broker allows 10 seconds while the client waits 30 seconds, the broker may still drop the handshake after its own limit. Conversely, if the client's limit is shorter, the client may give up first.

**Invalid credentials or missing vhost permissions** usually cause authentication/authorization errors and connection closure; do not automatically blame every post-TCP connection error on handshake timeout. Such errors often appear in broker logs as `ACCESS_REFUSED`, whereas handshake expiration produces messages corresponding to the negotiation phase.

### 4.3. When Should Handshake Timeout Be Increased?

Consider it only after confirming that valid clients **consistently fail to complete the handshake within the default limit** due to real resource or network constraints. Check CPU, scheduler, TLS, proxies, broker load, external auth backends, and timing differences across stages. Raising the limit unconditionally can mask issues by keeping half-open connections alive longer.

## 5. Channel RPC Timeout: Waiting for Synchronous AMQP Operation Replies

Once a connection opens successfully, the application creates a **channel**. One connection can contain multiple channels; channels share the TCP connection while keeping separate protocol states. Methods such as `queueDeclare`, `exchangeDeclare`, `queueBind`, and `channel.open` typically require the broker to send back a corresponding reply.

The Java Client provides **channel RPC continuation timeout** to bound how long it waits for responses to such operations:

~~~java
ConnectionFactory factory = new ConnectionFactory();
factory.setChannelRpcTimeout(15_000); // ms

try (Connection connection = factory.newConnection();
     Channel channel = connection.createChannel()) {
    channel.queueDeclare("demo.jobs", true, false, false, null);
    System.out.println("Queue declaration confirmed by broker");
}
~~~

When an RPC times out, the application **must not assume the broker definitely did not execute the operation**. The broker might have created the queue or binding while the reply arrived late, was lost due to a disconnect, or the client stopped waiting. Before retrying, inspect connection/channel state and the idempotency of the operation.

For Spring Boot:

~~~yaml
spring:
  rabbitmq:
    channel-rpc-timeout: 15s
~~~

**Important limitation:** `channel-rpc-timeout` **is not a timeout for every command on a channel**. For example, `basicPublish` primarily sends data asynchronously; there is no synchronous reply per publish command unless the application enables and tracks publisher confirms separately.

## 6. Publisher Confirm Timeout: Sent, but Broker Confirms Slowly

In systems sending critical messages, publishers typically enable **publisher confirms** to know the broker has taken responsibility for the message per confirm semantics. With the Java Client:

~~~java
channel.confirmSelect();
channel.basicPublish(
    "demo.events", "job.created",
    MessageProperties.PERSISTENT_TEXT_PLAIN,
    payload.getBytes(StandardCharsets.UTF_8)
);
channel.waitForConfirmsOrDie(5_000); // ms
~~~

**You must call `confirmSelect()` before waiting for confirms.** If 5 seconds elapse, the API may throw a timeout; that event only indicates **the client has not received confirmation in time**, not that RabbitMQ never received or stored the message. If the publisher immediately resends, the system can end up with **duplicate messages**.

To operate reliably:

1. Determine confirm timeouts based on observed latency, queue type (e.g., quorum queues), and load conditions.
2. Include a stable `eventId` or business key so consumers can process **idempotently**.
3. On nack, connection loss, or timeout, route into a **bounded retry workflow with backoff**; the previous publish outcome may be uncertain.
4. Use publisher returns/`mandatory` when you need to detect messages reaching an exchange with **no matching queue**. Publisher confirm **does not automatically guarantee routing** and **does not mean a consumer finished processing**.

If writing to a database before publishing, also consider **transactional outbox** or an equivalent reliability mechanism so events are not lost between database commit and publish.

## 7. Request/Reply Timeout: Waiting for a Business Result

When using RabbitMQ in a **request/reply** pattern, the publisher sends a request and waits for a **reply message** from the handler. This is an application-layer wait time, distinct from TCP connection, AMQP handshake, channel RPC, and publisher confirms.

Spring AMQP supports `RabbitTemplate.convertSendAndReceive(...)`. Configuration:

~~~yaml
spring:
  rabbitmq:
    template:
      reply-timeout: 5s
~~~

Example:

~~~java
Object reply = rabbitTemplate.convertSendAndReceive(
    "rpc.requests", "pricing.calculate", request
);
if (reply == null) {
    // Reply not received within timeout;
    // cannot conclude the consumer did not execute.
    throw new IllegalStateException("Pricing request timed out");
}
~~~

In Spring AMQP's standard path, reply expiration can return `null` (under other conditions it may throw an exception). **The receiver may still be processing**, and a late reply may be discarded. Therefore, request/reply over a broker does not turn the system into a synchronous transaction capable of remotely canceling work on timeout.

When tasks take significant time, consider **returning a job ID immediately + asynchronous result notification**, instead of blocking HTTP requests waiting on long replies. If retrying a request, include an idempotency key to prevent double business execution.

## 8. Consumer Acknowledgement Timeout and Message Processing Time

Consumers receive messages from a queue and then ack or nack them. Processing duration can be affected by databases, external HTTP APIs, and CPU. A broker-enforced limit on how long a consumer may leave a delivery unacked is another distinct timeout type.

In `rabbitmq.conf`, the common setting name is:

~~~ini
# Example 30-minute limit, in milliseconds
consumer_timeout = 1800000
~~~

**Behavior depends on RabbitMQ version and queue type.** In RabbitMQ 4.2 and earlier, delivery acknowledgement timeout was documented for supported consumers/queues; the broker could close the channel with `PRECONDITION_FAILED` and return unacked deliveries to the queue. **Starting with RabbitMQ 4.3, official documentation restricts this mechanism to quorum queues**; for AMQP 0-9-1, the consumer may be canceled or the channel closed depending on client capabilities and configuration, and deliveries are redelivered. Always check your exact broker version before relying on this mechanism.

This is **not** a timer that cancels an active Java method. If a database or API call hangs, a broker timeout can reclaim the delivery for redelivery while the old task is still running. Therefore:

- Set explicit timeouts on HTTP clients, databases, and dependencies called by consumers.
- Choose appropriate prefetch values to avoid holding too many unacked deliveries.
- Ack **after** successful processing according to manual ack or an appropriate listener container mode.
- Use idempotency to tolerate redelivery; apply bounded retries and a DLQ for failing messages.
- For genuinely long-running jobs, consider breaking work into smaller pieces or persisting job state rather than merely raising `consumer_timeout`.

**Do not confuse this with publisher confirm:** confirms are sent by the broker to the publisher, whereas acknowledgements are sent by the consumer to the broker after receiving a delivery.

## 9. Heartbeat Does Not Replace Connection and Operation Timeouts

**AMQP heartbeat** is negotiated during connection establishment to detect unresponsive peers or broken transport paths. With RabbitMQ Java Client:

~~~java
factory.setRequestedHeartbeat(30); // seconds, not milliseconds
~~~

In Spring Boot:

~~~yaml
spring:
  rabbitmq:
    requested-heartbeat: 30s
~~~

Heartbeat is negotiated between both sides, so the effective interval may differ from what the client requested. When a connection is idle, heartbeat frames keep traffic flowing; this also detects dead connections caused by network drops or proxies.

| Symptom | Does Heartbeat Directly Solve It? |
| --- | --- |
| Broker cannot open TCP socket initially | **No**; use connection timeout and network diagnostics |
| AMQP handshake does not complete | **No**; use handshake timeout and check auth/protocol |
| `queueDeclare` waits too long for a reply | **No**; use channel RPC timeout |
| Consumer stays connected but processes one message for 15 minutes | **No**; heartbeat does not bound business processing time |
| Connection silently drops after opening | **Can detect** via missed heartbeats, combined with TCP/network recovery |
| Publisher waits too long for confirm | **No**; requires a separate confirm timeout |

Too low a heartbeat value can produce **false positives** during GC pauses, CPU scheduler starvation, network congestion, or broker flow control. RabbitMQ advises against arbitrarily lowering it to a few seconds or disabling heartbeat. A heartbeat timeout around **5–20 seconds** suits many environments, but still requires verification under real load and network stability.

## 10. Complete Example with RabbitMQ Java Client

The example below uses the AMQP 0-9-1 Java Client. It assumes the broker already has virtual host **/lab** and a user permitted to declare topology. All timeouts are set explicitly for visibility; **do not copy these values as a production standard**.

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public class RabbitTimeoutDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("/lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        factory.setConnectionTimeout(5_000);     // TCP connect: 5s
        factory.setHandshakeTimeout(10_000);     // AMQP handshake: 10s
        factory.setChannelRpcTimeout(15_000);    // Declare/bind RPC: 15s
        factory.setRequestedHeartbeat(30);       // Heartbeat: 30s

        try (Connection connection = factory.newConnection("timeout-demo");
             Channel channel = connection.createChannel()) {

            // Declare/bind commands wait for synchronous AMQP replies.
            channel.exchangeDeclare("lab.events", "direct", true);
            channel.queueDeclare("lab.jobs", true, false, false, null);
            channel.queueBind("lab.jobs", "lab.events", "jobs.created");

            // Publisher confirm is a separate mechanism.
            channel.confirmSelect();
            byte[] body = "JOB-2026-001".getBytes(StandardCharsets.UTF_8);
            channel.basicPublish(
                "lab.events", "jobs.created",
                MessageProperties.PERSISTENT_TEXT_PLAIN, body
            );
            channel.waitForConfirmsOrDie(5_000); // 5s waiting for confirm

            System.out.println("Broker confirmed publication");
        }
    }
}
~~~

You must supply the **RABBITMQ_USER** and **RABBITMQ_PASSWORD** environment variables to the Java process. The example creates a single connection and channel, closing them with `try-with-resources`. In continuously running applications, **reuse connections**, manage channel lifecycles sensibly or use Spring AMQP's connection/channel cache rather than opening a TCP connection per message.

### Reading Results Properly

| Outcome | Meaning |
| --- | --- |
| Timeout in `newConnection()` before TCP | Could not establish the TCP path within the allowed time |
| Timeout in `newConnection()` during AMQP handshake | TCP/TLS may have succeeded, but the AMQP connection did not finish opening |
| Timeout on `exchangeDeclare` or `queueBind` | Channel RPC did not receive a reply in time |
| Timeout on `waitForConfirmsOrDie` | Publisher confirm not seen in time; publish status may be unknown |
| Printed `Broker confirmed publication` | Broker confirmed; does not mean a consumer processed it successfully |

The Java Client also provides automatic connection recovery in supported versions. Recovery helps rebuild connections/topology in certain scenarios, **without automatically turning an unconfirmed publish into an exactly-once operation**. Initial connection creation errors must be handled via application retry strategies or startup mechanisms.

## 11. Spring Boot / Spring AMQP Configuration

With `spring-boot-starter-amqp`, an example `application.yml`:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}

    connection-timeout: 5s
    channel-rpc-timeout: 15s
    requested-heartbeat: 30s

    # Enable publisher confirms/returns for flows requiring outcome tracking.
    publisher-confirm-type: correlated
    publisher-returns: true

    template:
      reply-timeout: 5s
      mandatory: true

    cache:
      channel:
        size: 20
        checkout-timeout: 2s
~~~

Both username/password placeholders must be supplied via environment variables or real secrets; never hardcode sensitive information into committed files.

In this example:

- **connection-timeout** bounds TCP connection establishment.
- **channel-rpc-timeout** bounds wait time for RPC replies on a channel.
- **requested-heartbeat** sets the requested heartbeat value for negotiation.
- **publisher-confirm-type** enables correlated publisher confirms; the application must still use `CorrelationData`/callbacks or futures per its API to observe outcomes.
- **publisher-returns** and **template.mandatory** help detect unroutable messages; the application must still handle return callbacks/states appropriately.
- **template.reply-timeout** applies to request/reply operations like `convertSendAndReceive`, **not as a general timeout for `convertAndSend`**.
- **cache.channel.checkout-timeout** is the time **waiting to borrow a channel inside the application** when the cache has reached its configured limit, not waiting for RabbitMQ to reply.

**Java client handshake timeout** may need configuration via a customizer or customizing the native `com.rabbitmq.client.ConnectionFactory` in Spring Boot, depending on autoconfiguration version. Do not confuse it with `spring.rabbitmq.connection-timeout`; if there is no direct property in your Boot version, inspect how to customize the connection factory accordingly.

### 11.1. Distinguishing Local Channel Checkout from Channel RPC

Suppose Spring has `cache.channel.size: 20` and a positive `checkout-timeout: 2s`. When all 20 cached channels are checked out and none are free, a thread waiting for a channel can time out after 2 seconds **before sending any AMQP command**. Increasing `channel-rpc-timeout` will not fix this root cause.

Conversely, if a channel was borrowed successfully but the broker fails to reply to `queue.declare`, investigate channel RPC, connection health, broker load, or permissions. Inspect connection/channel counts, cache utilization, and stack traces before altering settings.

## 12. Designing Timeouts Around a Business Time Budget

An HTTP request may require a response within 2 seconds, while a request/reply flow over RabbitMQ waits 30 seconds. If the HTTP request blocks directly on that result, the design exceeds the API's budget.

For a synchronous flow with total deadline `B`, allocate the budget across the steps that must be waited on:

\[
B \ge T_{\mathrm{connect}} + T_{\mathrm{handshake}} + T_{\mathrm{operation}} + T_{\mathrm{retry/backoff}} + T_{\mathrm{overhead}}
\]

This is a **sequential-path budget model**, not a claim that every message interaction incurs all three timeouts: when connections are reused, connect/handshake usually do not sit on the message path. Parallel operations also have total timings different from simple addition.

For example, if an API must respond in 3 seconds while an RPC task takes 8 seconds, raising `reply-timeout` to 15 seconds only makes threads wait longer. Switch to **returning a job ID immediately → background processing → notifying upon completion**.

When choosing timeouts:

1. Measure **p50/p95/p99** latency of each stage, including under broker load and node failover.
2. Derive limits from business requirements: APIs need fast responses, whereas background jobs can tolerate higher latency.
3. Account for retry counts, exponential backoff, jitter, and recovery time in the total budget.
4. Set limits on every dependency called by consumers; an HTTP/SQL call with no timeout can hold an unacked delivery for a very long time.
5. Design idempotency around timeouts to handle **uncertain outcomes**.
6. Track timeouts by root-cause category; increase a timeout only when data shows legitimate work routinely finishes later.

### Scenario Requiring Special Attention: Retry After Timeout

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    participant C as Consumer
    P->>R: Publish eventId=E-001
    R->>C: Deliver E-001
    Note over P,R: Confirm delayed or connection lost
    P--xR: Confirm wait timed out
    P->>R: Retry E-001
    R->>C: May deliver E-001 again
    Note over C: Use eventId/idempotency to prevent duplicate side effects
~~~

**A timeout only defines how long the caller is willing to wait; it does not automatically cancel work on the broker or consumer.** Therefore, retrying without deduplication can create duplicate orders, payments, or notifications.

## 13. Diagnosing Timeouts with Logs and Metrics

| Observed Symptom | Check First | Remediation Approach |
| --- | --- | --- |
| `Connect timed out` | DNS, route, firewall, port/listener, connection load | Fix network path, measure actual TCP connect times |
| `Connection refused` | Broker/listener not running or wrong port | Check host/port and listener |
| `UnknownHostException` | DNS, service discovery | Check hostname and DNS records |
| `SSLHandshakeException` | CA, certificate, hostname, TLS version | Debug TLS independently of AMQP |
| AMQP `handshake timeout` | Broker handshake logs, broker load, auth backend | Identify which side closed and which phase stalled |
| `ACCESS_REFUSED` | User/password, vhost, configure/write/read permissions | Fix credentials/permissions in the right scope |
| `channel RPC timeout` | Declare/bind methods, channel state, broker logs | Check RPC reply, permissions, and load |
| `publisher confirm timeout` | Unconfirmed messages, disk alarm, replication, network | Investigate broker and handle retries idempotently |
| Request/reply returns `null` | Reply queue, correlation, consumer latency, `reply-timeout` | Check reply path and business deadline |
| `AmqpTimeoutException` borrowing channel | Spring channel cache and `checkout-timeout` | Check channel leaks, concurrency, and cache limits |
| Consumer delivery timeout | Unacked deliveries, job duration, version/queue type | Check long handlers, prefetch, ack, and redelivery |
| Connection lost due to heartbeat | GC pauses, blocked event loop, network, proxy, broker flow control | Check negotiated heartbeat and silence duration |

Useful administrative commands when you have broker privileges:

~~~bash
# Check which AMQP/TLS listeners the broker has open.
rabbitmq-diagnostics listeners

# Inspect active connections/channels and operational state.
rabbitmqctl list_connections name user vhost state channels
rabbitmqctl list_channels connection number consumer_count messages_unacknowledged

# Monitor pending queues and unacked deliveries.
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
~~~

In Docker, run commands via `docker exec <container> ...`; in Kubernetes, use your organization's authorized pod access mechanism. CLI commands depend on permissions and RabbitMQ version.

When investigating, log/trace at least **broker name, vhost, connection name, operation type, start time, elapsed time, exception class, and correlation ID or eventId**. Never log passwords, tokens, or message bodies containing sensitive data.

### Purposeful Lab Testing

In an isolated lab environment:

- Test a nonexistent hostname or non-listening port to distinguish DNS, refused, and connect timeout errors.
- Test a wrong account or vhost to observe auth/authorization failures instead of confusing them with timeouts.
- Pause a consumer's reply handling to test `reply-timeout` and observe late replies.
- Introduce **controlled** broker or network slowness to observe publisher confirm timeouts and uncertain publish states.
- Use a slow consumer listener to inspect backlog, `messages_unacknowledged`, and version/queue-specific ack timeout behavior.

Do not run network fault injection, node shutdowns, or resource deletion on production clusters without approved operational procedures and scope.

## 14. Common Misconceptions

**"Just increasing connection timeout fixes all slowness errors."** False: TCP connect limits do not adjust AMQP handshake, channel RPC, publisher confirm, or reply wait times.

**"TCP connected means RabbitMQ has accepted the application."** False: TLS, authentication, AMQP negotiation, and vhost authorization may not have completed yet.

**"Publisher confirm timeout means the message was definitely lost."** False: timeout means the outcome was not received in time; the broker may already have processed it. Proper retries and idempotent consumers are needed.

**"A 30-second heartbeat will cancel a consumer processing for more than 30 seconds."** False: heartbeat monitors connection health, not message processing deadlines.

**"Having a channel RPC timeout means `basicPublish` automatically waits for ack."** False: publishing and confirming are separate mechanisms.

**"When reply timeout expires, the consumer stops working."** False: the receiver may keep processing and send a late reply.

**"Consumer ack timeout behaves identically across all RabbitMQ versions."** False: behavior and applicable queue types change across versions, notably starting in RabbitMQ 4.3.

## 15. Self-Assessment Questions

1. A client reports `connect timed out`. Is there evidence that the AMQP handshake even started? Which component would you inspect first?
2. TCP connects to the broker successfully, but `connection.open-ok` never arrives. Which timeout category does this belong to, and how can both sides configure it independently?
3. `channel.queueDeclare` times out after 15 seconds. Can you conclude the queue was not created? Why or why not?
4. A publisher does not receive a confirm within 5 seconds and resends. What might the consumer observe? What design helps reduce duplicate side effects?
5. `RabbitTemplate.convertSendAndReceive` returns `null` due to timeout. Does that prove the consumer task has not finished?
6. A consumer holds a message for 10 minutes while heartbeat is 30 seconds. Must heartbeat interrupt processing? What conditions govern ack timeout?
7. When threads wait to borrow a channel from Spring AMQP's cache, does increasing `channel-rpc-timeout` help?
8. Propose a way to measure and budget deadlines when an HTTP API has a 2-second limit while background processing may take 30 seconds.

## 16. References

- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking): connections, TCP, TLS, and handshake timeout.
- [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits): node/connection limits and default values.
- [RabbitMQ — Heartbeats](https://www.rabbitmq.com/docs/heartbeats): negotiation and dead-connection detection.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): delivery acknowledgement timeout and version differences.
- [RabbitMQ Java Client — ConnectionFactory API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/ConnectionFactory.html): client API for connection/handshake/channel RPC timeouts.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.*` properties.
- [Spring AMQP — Request/Reply](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html): reply timeout.

### Key Takeaway

**Connection timeout** bounds creating the TCP socket; **handshake timeout** bounds completing the AMQP handshake once a suitable network connection is established; and **operation timeouts** depend on the specific work being awaited, such as channel RPC, publisher confirm, request/reply, or checking out a channel from cache. **Heartbeat** detects dead connections and **consumer acknowledgement timeout** governs unconfirmed deliveries per broker version/queue type; neither replaces business deadlines. Reliable RabbitMQ systems observe the exact failing phase, choose timeouts around a time budget, and combine publisher confirms, consumer acknowledgements, bounded retries, dead-lettering, idempotency, load limiting, security, and cluster operations.
