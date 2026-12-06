# Building Request-Reply with Timeout and Late Reply Handling

> **Chapter:** Integrated Hands-On Practice  
> **Scope:** RabbitMQ AMQP 0-9-1, Java Client, Docker Compose, Maven, request–reply/RPC, `correlationId`, `replyTo`, timeouts, and late replies; extended to Direct Reply-To and Spring AMQP.  
> **Objective:** Run a standalone requester–responder lab tracking **valid requests, successful replies, business errors, timeouts, and late replies** without misattributing a reply to another request or treating an overdue result as a success.

**Safety scope:** Examples target RabbitMQ on a local developer machine. Never use the `lab` account, plaintext passwords, non-TLS AMQP, queue-deletion commands, or `docker compose down -v` against a production or shared broker. Data-mutating commands should only run against queues prefixed with `lab.rpc.` in a disposable environment.

## 1. Why Is Request–Reply Needed and What Are Its Limits?

RabbitMQ is designed for asynchronous message exchange. Nevertheless, applications sometimes need to send a request to another worker and wait for a **correlated result**:

- Checkout sends a shipping fee calculation request and needs the price before displaying the total.
- An API sends an order status lookup to a service that only exposes an AMQP endpoint.
- Backoffice dispatches a short computation task and needs the result to render a page.
- A service supports legacy RPC over a message broker and cannot yet migrate directly to HTTP/gRPC.

Request–reply does not turn RabbitMQ into a "free" synchronous function call. A request may already have **completed successfully** inside the responder even if the requester timed out, lost its connection, or closed its callback queue. If the requester retries using a different request ID, the responder could cause **duplicate side effects**.

Therefore, the lab must explicitly handle at least five outcomes:

| Requester-side status | What is known | What is **not** known |
| --- | --- | --- |
| `REPLY_OK` | Received a reply matching `correlationId` before the deadline | What happened in the DB if the responder replied before committing |
| `REPLY_ERROR` | Responder reported a business error via reply | It is not a RabbitMQ publisher NACK |
| `TIMEOUT` | No valid reply seen before the deadline | Responder might not have received it yet, is still processing, or **already committed** |
| `LATE_REPLY` | Reply arrived after the deadline and was identified as overdue | Must not flip the timeout outcome already reported to the caller into success |
| `UNKNOWN_REPLY` | Reply has a `correlationId` not belonging to any tracked call | May be stale/junk reply, an old call, or misconfiguration |

**Key principle:** A timeout ends the **caller's wait window**; it does not automatically cancel the request already placed in the queue. Likewise, the responder's request ACK does **not** mean the requester received the reply.

### 1.1. Lab Architecture

```mermaid
flowchart LR
    C["Java Requester"] -->|"requestId / correlationId"| Q[("lab.rpc.requests (quorum)")]
    Q -->|"basic.deliver"| W["Java Responder"]
    W -->|"replyTo + correlationId"| R[("Callback queue (exclusive, auto-delete)")]
    R -->|"basic.deliver"| C
    W -->|"publish failure/poison request"| X{{"lab.rpc.dlx"}}
    X --> F[("lab.rpc.failed")]
    C -. "deadline / pending states" .-> T["Timeout scheduler"]
    T -. "TIMEOUT; late replies ignored" .-> C
```

Each requester process creates **one shared callback queue** reused across multiple in-flight requests, rather than one queue per request. The worker publishes replies to the **default exchange** `""` using the routing key provided in the requester's `replyTo` property.

### 1.2. Which Fields Comprise the Request–Reply Protocol?

| Field | Request | Reply | Meaning |
| --- | --- | --- | --- |
| `messageId` | Stable ID of the event/request | May have its own ID | Supports auditing/idempotency |
| `correlationId` | Unique ID for **each RPC call attempt** | **Copied verbatim** from request | Matches reply to the right future/caller |
| `replyTo` | Requester's callback queue name | Usually unnecessary | Address where worker publishes reply |
| `type` | e.g., `rpc.request` | `OK` or `ERROR` | Classifies business outcome |
| `contentType` | `text/plain` in lab | `text/plain` | Payload decoding |
| `deliveryMode` | Persistent on durable request queue | Reply in non-durable temporary queue | Do not confuse request and reply durability |
| `expiration`/TTL | Can be used per policy | Must not replace caller deadline | Broker TTL does not cancel in-flight work |

**Every request must have a distinct `correlationId`.** Sharing one ID across two concurrent requests can cause the requester to mismatch responses even when the broker operates properly.

### 1.3. Three Flows to Prove

```mermaid
sequenceDiagram
    participant C as Requester
    participant Q as Request queue
    participant W as Responder
    participant R as Reply queue
    C->>Q: publish(fast, correlationId=A, replyTo=R)
    Q->>W: basic.deliver(A)
    W->>R: publish OK(A)
    W->>Q: basic.ack(A)
    R->>C: reply(A)
    C->>C: PENDING→REPLIED(A)
    C->>Q: publish(slow, correlationId=B, replyTo=R)
    Q->>W: basic.deliver(B)
    C->>C: Deadline: PENDING→TIMED_OUT(B)
    W->>W: Processing continues
    W->>R: publish OK(B) after deadline
    R->>C: reply(B) late
    C->>C: TIMED_OUT→preserved; log LATE_REPLY(B)
```

In the diagram, the responder's ACK is an ACK of the **request delivery**, not an ACK of the reply. The callback queue stays alive during the observation window so late replies can be seen and actively discarded.

## 2. Distinguishing Caller Clocks from Broker State

There are at least four kinds of time:

1. **Send deadline:** Includes network transit to the broker, waiting for publisher confirm, and connection failures.
2. **Reply deadline:** Measured from when the caller issues the request; the lab uses `1,500 ms`.
3. **Business processing deadline:** Time needed by the responder to finish work, e.g., 100 ms or 4 seconds.
4. **Queue TTL / message expiration:** Broker policy that drops requests still **sitting in the queue** past age; it cannot stop a worker already processing a delivered request.

A request that times out after 1.5 seconds may already have been delivered to a worker at 0.2 seconds and completed at 4 seconds. RabbitMQ does not "recall" that task simply because the caller stopped waiting.

### 2.1. Sample Timeline Table

| Time | `fast` | `error` | `slow` |
| --- | --- | --- | --- |
| T0 | Requester publishes | Requester publishes | Requester publishes |
| T0 + a few ms | Worker processes | Worker builds error reply | Worker begins ~4 s delay |
| Before T0+1.5 s | `REPLY_OK` | `REPLY_ERROR` | No reply yet |
| T0+1.5 s | Already finished | Already finished | `TIMEOUT` |
| Around T0+4 s | – | – | `LATE_REPLY` if requester still alive |
| Caller-visible final state | REPLIED | REPLIED (business error) | TIMED_OUT, **never changes to REPLIED** |

These values assume **no queue backlog**. If the responder is already slow from the start, even a `fast` request can time out. Always record actual timestamps in real reports.

## 3. Choosing a Callback Queue: Classic, Direct Reply-To, or Durable?

RabbitMQ supports three main approaches:

| Approach | Nature | When to choose |
| --- | --- | --- |
| **Server-named, exclusive, auto-delete callback queue** | Temporary queue created once per requester, reused across calls, consumes replies with manual ACK | Lab needs to **observe late replies** and inspect queue metrics while requester lives |
| **Direct Reply-To** | Pseudo queue `amq.rabbitmq.reply-to`, unbuffered/non-persistent; at-most-once | Many short-lived RPC clients that accept lost replies and retry client-side |
| **Named durable reply queue** | Real queue that survives requester restarts if non-exclusive/non-auto-delete | Longer reply retention needed, durable correlation state, and recovering consumers |

The main lab picks a **temporary callback queue** to observe `LATE_REPLY` easily. This is not a durable reply channel: when the requester disconnects, the exclusive queue disappears and delayed replies from the responder may hit mandatory return.

### 3.1. Easily Overlooked Constraints of Direct Reply-To

According to RabbitMQ Direct Reply-To documentation for AMQP 0-9-1:

- The requester consumes `amq.rabbitmq.reply-to` with `autoAck=true`/no-ack.
- The requester publishes the request **on the same connection and channel** used to consume that pseudo queue.
- Set `replyTo="amq.rabbitmq.reply-to"` on the request; the broker rewrites it into an opaque address for the responder.
- The responder publishes the reply to the **default exchange** with routing key equal to the received `replyTo`.
- Only one Direct Reply-To consumer per channel.
- Replies have **at-most-once** semantics, with no storage/buffering; if the requester disconnects, the reply can be lost.
- The pseudo queue does not appear in `rabbitmqctl list_queues` or the Management UI, unlike a real callback queue.
- With Direct Reply-To, `mandatory=true` on the responder does **not** prove the requester is still online: the broker may consider the reply routed and later drop it.

**Never replace the callback queue name in the sample code with `amq.rabbitmq.reply-to` while keeping `autoAck=false`**, as that violates the Direct Reply-To protocol. The lab code uses a **real queue** with two separate channels.

### 3.2. Is Request–Reply Suitable for Long-Running Work?

If a task takes minutes while an HTTP/RPC caller only waits a few seconds, it is usually better to:

1. Have the producer publish a command with a `jobId` and receive acceptance confirmation (if needed).
2. Have a worker run the job asynchronously and persist state to a database.
3. Have the client poll a status endpoint or subscribe to completion events.
4. Use workflows/cancellation/idempotency for long jobs instead of holding an RPC caller blocked indefinitely.

This lab intentionally makes `slow` ~4 seconds with a 1.5-second timeout to **demonstrate a limitation of RPC**, not to recommend a 1.5-second deadline for every application.

## 4. Preparing the Lab Environment

Use Java 17+, Maven 3.9+ or compatible, Docker Engine with Compose, and a terminal/IDE. Use a RabbitMQ Docker image with the Management plugin; pinned example versions for reproducibility:

- RabbitMQ image `rabbitmq:4.4.1-management`.
- Java AMQP client `com.rabbitmq:amqp-client:5.38.0`.
- SLF4J Simple `org.slf4j:slf4j-simple:2.0.17`.
- Maven Compiler plugin `3.14.1` and Shade plugin `3.6.1`.

These are **lab illustration versions**, not a claim that all production systems must use those exact versions. If your repository/plugin cache lacks those versions, use organization-approved versions and verify compatible Java APIs.

### 4.1. Sample Project Layout

```text
rabbitmq-rpc-timeout-lab/
├── compose.yaml
├── pom.xml
└── src/main/java/edu/lab/rabbitmq/RpcLab.java
```

On Linux/macOS you can create the directories with:

```bash
mkdir -p rabbitmq-rpc-timeout-lab/src/main/java/edu/lab/rabbitmq
cd rabbitmq-rpc-timeout-lab
```

On PowerShell, create the same tree with `New-Item`. All code below is **instructional content for learners to copy**; authoring this lesson **does not create extra project files** outside the assigned Markdown/YAML files.

## 5. Docker Compose: Local Broker Not Exposed to the Internet

Create `compose.yaml`:

```yaml
services:
  rabbitmq:
    image: rabbitmq:4.4.1-management
    container_name: rabbitmq-rpc-timeout-lab
    hostname: rabbitmq-rpc-timeout-lab
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
      - "127.0.0.1:15692:15692"
    environment:
      RABBITMQ_DEFAULT_USER: lab
      RABBITMQ_DEFAULT_PASS: labpass
      RABBITMQ_DEFAULT_VHOST: "/"
    volumes:
      - rpc_lab_data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 5s
      retries: 12

volumes:
  rpc_lab_data:
```

This is a **single-node lab**: a quorum queue on one node has no node-level high availability. Port 5672 is non-TLS AMQP bound strictly to loopback. The `lab/labpass` credentials must never be used outside the lab; production requires AMQPS, Secrets, and least-privilege users.

Start it up:

```bash
docker compose up -d
docker compose ps
docker exec rabbitmq-rpc-timeout-lab rabbitmq-diagnostics -q ping
```

Open `http://127.0.0.1:15672` and log in with `lab / labpass`. If the container is not healthy yet, read `docker compose logs --tail=100 rabbitmq`. Never declare topology while the broker fails to boot or if port mappings collide with an important instance.

## 6. Maven Configuration

Create `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>edu.lab.rabbitmq</groupId>
  <artifactId>rabbitmq-rpc-timeout-lab</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>com.rabbitmq</groupId>
      <artifactId>amqp-client</artifactId>
      <version>5.38.0</version>
    </dependency>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-simple</artifactId>
      <version>2.0.17</version>
      <scope>runtime</scope>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.14.1</version>
      </plugin>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-shade-plugin</artifactId>
        <version>3.6.1</version>
        <executions>
          <execution>
            <phase>package</phase>
            <goals><goal>shade</goal></goals>
            <configuration>
              <transformers>
                <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                  <mainClass>edu.lab.rabbitmq.RpcLab</mainClass>
                </transformer>
              </transformers>
            </configuration>
          </execution>
        </executions>
      </plugin>
    </plugins>
  </build>
</project>
```

`maven-shade-plugin` builds an executable JAR launched with `java -jar`. Learners can pick different versions if required by security policy, though you should keep **one fixed version set during each lab run** so logs and results remain comparable.

## 7. Writing the Java Code: One Application, Three Modes

Create `src/main/java/edu/lab/rabbitmq/RpcLab.java`. This is **one complete Java class** without Spring, supporting:

- `setup`: declares the lab request quorum queue, direct DLX, and DLQ.
- `server`: runs the responder, handles `fast`, `error`, or `slow`, copies `correlationId` onto replies, and ACKs requests.
- `client`: declares an exclusive callback queue, sends **three requests with distinct IDs**, applies scheduler timeouts, and detects late replies via an atomic state machine.
- `status`: reads Ready count and consumer count via AMQP passive queue declare.

### 7.1. Complete Source Code

```java
package edu.lab.rabbitmq;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.Delivery;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicReference;

public final class RpcLab {
    private static final String REQUESTS = "lab.rpc.requests";
    private static final String DLX = "lab.rpc.dlx";
    private static final String FAILED = "lab.rpc.failed";
    private static final String FAILED_KEY = "rpc.failed";
    private static final long REPLY_TIMEOUT_MS = 1_500L;

    private RpcLab() {}

    private enum Phase {
        PENDING, REPLIED, TIMED_OUT, UNROUTABLE, SEND_UNCERTAIN
    }

    private record Reply(String type, String text) {}

    private static final class CallState {
        final String correlationId;
        final AtomicReference<Phase> phase =
                new AtomicReference<>(Phase.PENDING);
        final CompletableFuture<Reply> result =
                new CompletableFuture<>();

        CallState(String correlationId) {
            this.correlationId = correlationId;
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            usage();
            return;
        }

        ConnectionFactory factory = new ConnectionFactory();
        // Use secret/TLS in production; this URI is strictly for localhost.
        factory.setUri(System.getenv().getOrDefault(
                "AMQP_URI", "amqp://lab:labpass@127.0.0.1:5672/%2F"));
        factory.setRequestedHeartbeat(30);
        factory.setConnectionTimeout(5_000);

        // Plain Java Client. Do not combine in parallel with Spring recovery.
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);

        switch (args[0]) {
            case "setup" -> {
                try (Connection c = factory.newConnection("rpc-setup");
                     Channel ch = c.createChannel()) {
                    setup(ch);
                }
            }
            case "server" -> runServer(factory);
            case "client" -> runClient(factory);
            case "status" -> {
                try (Connection c = factory.newConnection("rpc-status");
                     Channel ch = c.createChannel()) {
                    status(ch);
                }
            }
            default -> usage();
        }
    }

    private static void setup(Channel ch) throws Exception {
        ch.exchangeDeclare(DLX, BuiltinExchangeType.DIRECT, true);

        ch.queueDeclare(
                FAILED, true, false, false,
                Map.of("x-queue-type", "quorum"));
        ch.queueBind(FAILED, DLX, FAILED_KEY);

        ch.queueDeclare(
                REQUESTS, true, false, false,
                Map.of(
                    "x-queue-type", "quorum",
                    "x-dead-letter-exchange", DLX,
                    "x-dead-letter-routing-key", FAILED_KEY));

        log("SETUP_OK", "-",
                "request queue=" + REQUESTS
                + ", failed queue=" + FAILED);
        log("NOTICE", "-",
                "single-node quorum in this lab does NOT provide HA");
    }

    private static void runServer(ConnectionFactory factory)
            throws Exception {
        try (Connection connection =
                     factory.newConnection("rpc-responder");
             Channel ch = connection.createChannel()) {

            ch.basicQos(1); // Sequential, making head-of-line blocking visible.
            ch.confirmSelect();

            // Replies sent to a vanished callback queue can trigger
            // mandatory return; server must still log and reconcile.
            ch.addReturnListener(
                (code, reason, exchange, routingKey, props, body) ->
                    log("REPLY_RETURNED",
                        props.getCorrelationId(),
                        "code=" + code + " reason=" + reason
                        + " callback=" + routingKey));

            DeliverCallback responder = (consumerTag, delivery) ->
                    handleRequest(ch, delivery);

            ch.basicConsume(
                REQUESTS, false,
                responder,
                consumerTag ->
                    log("SERVER_CANCELLED", "-",
                        "consumerTag=" + consumerTag));

            log("SERVER_STARTED", "-",
                    "prefetch=1; Ctrl+C to stop server");
            // Runs in interactive terminal; Ctrl+C stops it.
            new CountDownLatch(1).await();
        }
    }

    private static void handleRequest(
            Channel ch, Delivery delivery)
            throws java.io.IOException {
        long tag = delivery.getEnvelope().getDeliveryTag();
        AMQP.BasicProperties request = delivery.getProperties();
        String cid = request.getCorrelationId();
        String replyTo = request.getReplyTo();
        String body = new String(
                delivery.getBody(), StandardCharsets.UTF_8);

        log("REQUEST_RECEIVED", cid,
                "payload=" + body
                + " redelivered="
                + delivery.getEnvelope().isRedeliver());

        // Lab only accepts broker-named queues starting with "amq.gen-...".
        // Never publish to arbitrary replyTo values from untrusted sources.
        if (cid == null || cid.isBlank()
                || replyTo == null
                || !replyTo.startsWith("amq.gen-")) {
            log("INVALID_REQUEST", cid,
                    "missing/unsafe correlationId or replyTo");
            ch.basicNack(tag, false, false);
            return;
        }

        String type;
        String response;
        try {
            if ("slow".equals(body)) {
                log("BUSINESS_STARTED", cid, "sleeping 4000ms");
                Thread.sleep(4_000);
                type = "OK";
                response = "SLOW_COMPLETED";
            } else if ("error".equals(body)) {
                type = "ERROR";
                response = "INVALID_INPUT_SIMULATED";
            } else if ("fast".equals(body)) {
                type = "OK";
                response = "FAST_COMPLETED";
            } else {
                type = "ERROR";
                response = "UNKNOWN_COMMAND";
            }
            log("BUSINESS_FINISHED", cid, "result=" + response);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            ch.basicNack(tag, false, false); // Lab DLQ.
            return;
        }

        AMQP.BasicProperties replyProps =
                new AMQP.BasicProperties.Builder()
                    .correlationId(cid)
                    .type(type)
                    .contentType("text/plain")
                    .contentEncoding("utf-8")
                    .deliveryMode(1) // Callback queue is non-durable.
                    .build();

        // Publish and wait for confirm before ACKing request.
        // Confirm does not prove requester consumed the reply.
        try {
            ch.basicPublish(
                "", replyTo, true,
                replyProps,
                response.getBytes(StandardCharsets.UTF_8));
            ch.waitForConfirmsOrDie(5_000);
            log("REPLY_PUBLISH_CONFIRMED", cid,
                    "target=" + replyTo
                    + " (NOT proof of client reception)");
        } catch (Exception publishFailure) {
            log("REPLY_PUBLISH_FAILED", cid,
                    publishFailure.getClass().getSimpleName());
            // May cause redelivery/duplicate request. Lab only.
            // Do not requeue infinitely; send to DLQ for investigation.
            ch.basicNack(tag, false, false);
            return;
        }

        // Note: callback queue may already be gone, yet ACKing
        // the request can still be valid when work truly completed in lab.
        ch.basicAck(tag, false);
        log("REQUEST_ACKED", cid, "tag=" + tag);
    }

    private static void runClient(ConnectionFactory factory)
            throws Exception {

        ScheduledExecutorService scheduler =
                Executors.newSingleThreadScheduledExecutor(r -> {
                    Thread t = new Thread(r, "rpc-timeout-scheduler");
                    t.setDaemon(true);
                    return t;
                });

        ConcurrentMap<String, CallState> calls =
                new ConcurrentHashMap<>();

        try (Connection connection =
                     factory.newConnection("rpc-requester");
             Channel publishCh = connection.createChannel();
             Channel replyCh = connection.createChannel()) {

            // One real callback queue per requester process:
            // server-named, non-durable, exclusive, auto-delete.
            String callbackQueue = replyCh.queueDeclare(
                "", false, true, true, null).getQueue();
            log("CALLBACK_CREATED", "-",
                    "queue=" + callbackQueue);

            // Reply consumer on its own channel, manual ACK for
            // valid, late, and unknown responses alike.
            replyCh.basicConsume(
                callbackQueue, false,
                (consumerTag, delivery) ->
                    onReply(replyCh, calls, delivery),
                consumerTag ->
                    log("REPLY_CONSUMER_CANCELLED", "-",
                        "tag=" + consumerTag));

            publishCh.confirmSelect();
            publishCh.addReturnListener(
                (code, reason, exchange, routingKey, props, body) -> {
                    String cid = props.getCorrelationId();
                    CallState state = calls.get(cid);
                    if (state != null &&
                            state.phase.compareAndSet(
                                Phase.PENDING, Phase.UNROUTABLE)) {
                        state.result.completeExceptionally(
                            new IllegalStateException(
                                "request could not be routed"));
                    }
                    log("REQUEST_RETURNED", cid,
                        "code=" + code + " reason=" + reason);
                });

            // Each call gets an independent correlationId and timeout.
            sendCall(publishCh, scheduler, calls,
                    callbackQueue, "fast");
            sendCall(publishCh, scheduler, calls,
                    callbackQueue, "error");
            sendCall(publishCh, scheduler, calls,
                    callbackQueue, "slow");

            // IMPORTANT: keep requester alive past slow's deadline so the
            // late reply reaches the callback queue and gets logged.
            log("CLIENT_OBSERVING", "-",
                "keeping reply consumer open for 7 seconds");
            Thread.sleep(7_000);

            for (CallState state : calls.values()) {
                log("FINAL_STATE", state.correlationId,
                    state.phase.get().name());
            }
            log("CLIENT_EXIT", "-",
                "callback queue will disappear on disconnect");
        } finally {
            scheduler.shutdownNow();
        }
    }

    private static void sendCall(
            Channel publishCh,
            ScheduledExecutorService scheduler,
            ConcurrentMap<String, CallState> calls,
            String callbackQueue,
            String payload) throws Exception {

        String cid = UUID.randomUUID().toString();
        CallState state = new CallState(cid);
        calls.put(cid, state);

        state.result.whenComplete((reply, error) -> {
            if (error != null) {
                log("CALL_TERMINATED_WITH_ERROR", cid,
                    error.getClass().getSimpleName());
            } else {
                log("ERROR".equals(reply.type())
                        ? "REPLY_ERROR" : "REPLY_OK",
                    cid, "payload=" + reply.text());
            }
        });

        // Timeout and reply handler race via CAS PENDING -> final.
        scheduler.schedule(() -> {
            if (state.phase.compareAndSet(
                    Phase.PENDING, Phase.TIMED_OUT)) {
                log("TIMEOUT", cid,
                    "deadline=" + REPLY_TIMEOUT_MS + "ms");
                state.result.completeExceptionally(
                    new TimeoutException("reply deadline exceeded"));
            }
        }, REPLY_TIMEOUT_MS, TimeUnit.MILLISECONDS);

        AMQP.BasicProperties requestProps =
                new AMQP.BasicProperties.Builder()
                    .correlationId(cid)
                    .messageId(cid)
                    .replyTo(callbackQueue)
                    .contentType("text/plain")
                    .contentEncoding("utf-8")
                    .deliveryMode(2) // Request goes to durable quorum queue.
                    .build();

        log("REQUEST_SENT", cid,
            "payload=" + payload + " replyTo=" + callbackQueue);

        // Default exchange routes directly by request queue name.
        publishCh.basicPublish(
            "", REQUESTS, true, requestProps,
            payload.getBytes(StandardCharsets.UTF_8));

        try {
            publishCh.waitForConfirmsOrDie(5_000);
            log("REQUEST_CONFIRM_ACK", cid,
                "broker confirmed publish");
        } catch (Exception ex) {
            if (state.phase.compareAndSet(
                    Phase.PENDING, Phase.SEND_UNCERTAIN)) {
                state.result.completeExceptionally(ex);
            }
            log("REQUEST_PUBLISH_UNCERTAIN", cid,
                "retry requires stable business ID and outbox");
        }
    }

    private static void onReply(
            Channel replyCh,
            ConcurrentMap<String, CallState> calls,
            Delivery delivery) throws java.io.IOException {

        long tag = delivery.getEnvelope().getDeliveryTag();
        String cid = delivery.getProperties().getCorrelationId();
        String type = delivery.getProperties().getType();
        String payload = new String(
            delivery.getBody(), StandardCharsets.UTF_8);

        CallState state = calls.get(cid);
        if (state == null) {
            log("UNKNOWN_REPLY", cid, "payload=" + payload);
        } else if (state.phase.compareAndSet(
                Phase.PENDING, Phase.REPLIED)) {
            log("REPLY_MATCHED", cid, "type=" + type);
            state.result.complete(new Reply(type, payload));
        } else if (state.phase.get() == Phase.TIMED_OUT) {
            // DO NOT complete future again; DO NOT revive caller.
            log("LATE_REPLY", cid,
                "ignored after timeout; payload=" + payload);
        } else {
            log("DUPLICATE_OR_UNEXPECTED_REPLY", cid,
                "phase=" + state.phase.get());
        }

        // ACK late/unknown reply so callback queue does not accumulate them.
        // Does not affect request outcome or responder's ACK.
        replyCh.basicAck(tag, false);
    }

    private static void status(Channel ch) throws Exception {
        AMQP.Queue.DeclareOk request =
                ch.queueDeclarePassive(REQUESTS);
        AMQP.Queue.DeclareOk failed =
                ch.queueDeclarePassive(FAILED);
        log("REQUEST_QUEUE", "-",
            "ready=" + request.getMessageCount()
            + ", consumers=" + request.getConsumerCount());
        log("FAILED_QUEUE", "-",
            "ready=" + failed.getMessageCount());
        log("STATUS_NOTE", "-",
            "passive declare shows ready, not Unacked");
    }

    private static void log(
            String stage, String cid, String detail) {
        System.out.printf("%s | %-30s | cid=%s | %s%n",
            Instant.now(), stage, cid, detail);
    }

    private static void usage() {
        System.out.println("""
            Usage:
              java -jar target/rabbitmq-rpc-timeout-lab-1.0.0.jar setup
              java -jar target/rabbitmq-rpc-timeout-lab-1.0.0.jar server
              java -jar target/rabbitmq-rpc-timeout-lab-1.0.0.jar client
              java -jar target/rabbitmq-rpc-timeout-lab-1.0.0.jar status
            """);
    }
}
```

### 7.2. How the Java Class Separates Responsibilities

**`setup`** only initializes the lab topology; `server` and `client` do not redeclare queues automatically so missing-setup errors are clearly visible. `lab.rpc.requests` is a durable quorum queue for requests, while the callback queue is a **temporary exclusive classic queue** created when the client runs.

**`server`** consumes requests with `autoAck=false`, processes the payload, publishes the reply, waits for confirm, and only then ACKs the request. For an expected business error (`error`), the responder **returns a reply with `type=ERROR` and ACKs the request**, rather than NACKing infinitely. For malformed metadata or failed reply publishing, the sample routes the request to the DLQ for investigation; production must classify transient vs. permanent errors and apply explicit bounded retries.

**`client`** opens two channels on one connection: one to publish requests and one to consume the callback queue. Callbacks ACK replies on their own channel; never pass `deliveryTag` across channels. Per-call state lives in a `ConcurrentHashMap` and uses `AtomicReference.compareAndSet`, ensuring a timeout and a reply cannot both win and transition `PENDING` into two conflicting outcomes.

### 7.3. Why Retain `CallState` After `TIMEOUT`?

If you immediately remove `correlationId` from every map on timeout, a late reply looks indistinguishable from "where did this even come from?". In the lab, `TIMED_OUT` state stays until the client exits after seven seconds; when the late reply arrives, the callback logs `LATE_REPLY` and ACKs the reply without **altering the already timed-out future**.

In production, **never retain `CallState` forever**: enforce TTL cleanup, cap pending calls, track late/unknown metrics, and bound state/tombstone retention by time. If the caller restarts, the in-memory map vanishes; later still, replies may be logged as unknown or vanish with the callback queue.

### 7.4. Two Points Not to Misinterpret in the Lab Code

- `waitForConfirmsOrDie(5_000)` confirms the broker accepted the publish, **not** that the RPC partner finished processing. A callback queue disappearing between publish and delivery can still lose a reply.
- There is a narrow race window around publish confirm vs. timeout: if confirm arrives after the caller deadline, the caller can receive `TIMEOUT` before `REQUEST_CONFIRM_ACK` logs. That is consistent with strict deadline enforcement; never try to "fix" it by treating an RPC as successful after timeout.

**Important limitation:** To stay readable, the lab omits database/outbox persistence, canceling running work, metric registries, state TTL jobs, advanced schema validation, and true HA. It is an educational program demonstrating protocol and deadline semantics, not a production-ready RPC gateway.

## 8. Build, Create Topology, and Start the Responder

Open three terminals in `rabbitmq-rpc-timeout-lab`. First build the executable JAR and set up the topology:

```bash
mvn -q -DskipTests package

java -jar target/rabbitmq-rpc-timeout-lab-1.0.0.jar setup
java -jar target/rabbitmq-rpc-timeout-lab-1.0.0.jar status
```

Expected:

```text
... | SETUP_OK       | cid=- | request queue=lab.rpc.requests, failed queue=lab.rpc.failed
... | NOTICE         | cid=- | single-node quorum in this lab does NOT provide HA
... | REQUEST_QUEUE  | cid=- | ready=0, consumers=0
... | FAILED_QUEUE   | cid=- | ready=0
```

In the Management UI, verify:

- Both `lab.rpc.requests` and `lab.rpc.failed` are quorum queues.
- `lab.rpc.dlx` is a direct exchange bound via `rpc.failed` to `lab.rpc.failed`.
- The request queue has matching `x-dead-letter-exchange` and `x-dead-letter-routing-key`.
- Both sit in vhost `/`.
- No stale unconsumed requests remain before running measurements.

**Terminal A:** Start the responder and keep it running:

```bash
java -jar target/rabbitmq-rpc-timeout-lab-1.0.0.jar server
```

Example:

```text
... | SERVER_STARTED | cid=- | prefetch=1; Ctrl+C to stop server
```

At this point, `status` should show `consumers=1` on the request queue. The callback queue **does not exist yet** because the requester has not started.

### 8.1. "Server Running" Means More Than a Running Java Process

Verify the responder actually registered a consumer in the UI/CLI and did not hit exceptions due to wrong vhost or `ACCESS_REFUSED`. Only one responder subscription exists with `prefetch=1`; requests run sequentially so the next section's results are easy to correlate.

### 8.2. Avoid Re-Applying Topology with Different Arguments

If `setup` reports `PRECONDITION_FAILED - inequivalent arg`, a queue with the same name was already declared with a different type. On a disposable lab broker, inventory the queue and recreate the clean environment per the cleanup section; on a shared broker, **never delete queues just to clear the error**. Queue type and several optional arguments are immutable once created.

## 9. Requester Demo: `OK`, `ERROR`, `TIMEOUT`, and `LATE_REPLY`

**Terminal B:** Once the responder is running with zero backlog:

```bash
java -jar target/rabbitmq-rpc-timeout-lab-1.0.0.jar client
```

The program sends three requests—`fast`, `error`, and `slow`—with distinct `correlationId` values, all sharing one callback queue. The client stays connected for seven seconds to capture the late reply.

### 9.1. Requester-Side Logs (Abbreviated)

```text
... | CALLBACK_CREATED             | cid=-     | queue=amq.gen-...
... | REQUEST_SENT                 | cid=id-A  | payload=fast ...
... | REQUEST_CONFIRM_ACK          | cid=id-A  | broker confirmed publish
... | REQUEST_SENT                 | cid=id-B  | payload=error ...
... | REQUEST_CONFIRM_ACK          | cid=id-B  | broker confirmed publish
... | REQUEST_SENT                 | cid=id-C  | payload=slow ...
... | REQUEST_CONFIRM_ACK          | cid=id-C  | broker confirmed publish
... | REPLY_MATCHED                | cid=id-A  | type=OK
... | REPLY_OK                     | cid=id-A  | payload=FAST_COMPLETED
... | REPLY_MATCHED                | cid=id-B  | type=ERROR
... | REPLY_ERROR                  | cid=id-B  | payload=INVALID_INPUT_SIMULATED
... | TIMEOUT                      | cid=id-C  | deadline=1500ms
... | CALL_TERMINATED_WITH_ERROR   | cid=id-C  | TimeoutException
... | LATE_REPLY                   | cid=id-C  | ignored after timeout; payload=SLOW_COMPLETED
... | FINAL_STATE                  | cid=id-A  | REPLIED
... | FINAL_STATE                  | cid=id-B  | REPLIED
... | FINAL_STATE                  | cid=id-C  | TIMED_OUT
```

Log lines may interleave because the callback thread and timeout scheduler run separately. `id-A/B/C` are **explanatory labels**; actual IDs are distinct UUIDs. If the system is heavily loaded, `fast` and `error` might also time out; inspect timestamps and queue depth rather than forcing expected output to match.

**Terminal A** shows representative lines like:

```text
... | REQUEST_RECEIVED          | cid=id-A | payload=fast ...
... | BUSINESS_FINISHED         | cid=id-A | result=FAST_COMPLETED
... | REPLY_PUBLISH_CONFIRMED   | cid=id-A | target=amq.gen-...
... | REQUEST_ACKED            | cid=id-A | tag=1

... | REQUEST_RECEIVED          | cid=id-B | payload=error ...
... | BUSINESS_FINISHED         | cid=id-B | result=INVALID_INPUT_SIMULATED
... | REPLY_PUBLISH_CONFIRMED   | cid=id-B | target=amq.gen-...
... | REQUEST_ACKED            | cid=id-B | tag=2

... | REQUEST_RECEIVED          | cid=id-C | payload=slow ...
... | BUSINESS_STARTED          | cid=id-C | sleeping 4000ms
... | BUSINESS_FINISHED         | cid=id-C | result=SLOW_COMPLETED
... | REPLY_PUBLISH_CONFIRMED   | cid=id-C | target=amq.gen-...
... | REQUEST_ACKED            | cid=id-C | tag=3
```

### 9.2. Why Does `ERROR` Still Show `FINAL_STATE=REPLIED`?

`REPLIED` is the **RPC transport status**: the requester received a reply with a matching `correlationId` within the deadline. The body and `type=ERROR` communicate that the **business outcome failed**. Real applications should separate at least:

- `transportStatus = REPLIED / TIMED_OUT / PUBLISH_UNCERTAIN / UNROUTABLE`.
- `businessStatus = OK / VALIDATION_ERROR / NOT_FOUND / RETRYABLE_ERROR`.
- `businessRequestId` or `operationId` for idempotency checks.

Never NACK requests endlessly just because business validation returned an expected error. The lab responder emits an error reply and ACKs the request, avoiding a poison loop.

### 9.3. Timeouts Do Not Remove Requests from RabbitMQ

When the client logs `TIMEOUT` for `slow`:

1. The timeout scheduler transitions `PENDING → TIMED_OUT`.
2. `CompletableFuture` completes exceptionally.
3. The responder is still sleeping/processing `slow`.
4. The responder finishes, publishes `SLOW_COMPLETED`, and ACKs the request.
5. Since the callback queue is still alive, the requester receives and logs `LATE_REPLY`.
6. State is already `TIMED_OUT`; the callback **never** changes it back to `REPLIED`.

This is the central goal of the lab: never let a callback thread "quietly" revive a call that the caller already handled along the timeout branch, especially since the caller may already have retried or shown an error to the user.

### 9.4. Publisher Confirm Is Not an RPC Reply

When the requester receives `REQUEST_CONFIRM_ACK`, RabbitMQ has processed publishing the request to the queue per broker confirmation semantics. It does not prove the server received or finished computing it. An answer only arrives when a reply callback matches `correlationId`, and business success must be determined from the reply payload / business data store.

## 10. Race Condition: Reply Arriving Right Around Timeout

Two threads may execute nearly simultaneously:

```mermaid
flowchart TD
    P["State=PENDING"] --> R{"Who wins CAS first?"}
    R -->|"Reply callback"| OK["CAS PENDING→REPLIED"]
    R -->|"Timeout scheduler"| TO["CAS PENDING→TIMED_OUT"]
    OK --> U["Complete future(reply); timer cannot alter state"]
    TO --> L["completeExceptionally(timeout); subsequent reply is only LATE_REPLY"]
```

**CAS** (`compareAndSet`) enforces atomic state transitions. For any `CallState`, only **one side** wins the transition out of `PENDING`. The losing side cannot complete the future with a contradicting outcome.

| Actual execution order | Final state | Caller observes |
| --- | --- | --- |
| Reply CAS before timeout CAS | `REPLIED` | Valid reply |
| Timeout CAS before reply CAS | `TIMED_OUT` | Timeout; late reply ignored |
| Reply with unknown CID | No state in map | Logs unknown; ACKs to discard |
| Second reply with same CID | `REPLIED` preserved | Logs duplicate/unexpected |
| Request hits mandatory return | `UNROUTABLE` if CAS wins | Routing error; no indefinite wait |
| Request confirm fails | `SEND_UNCERTAIN` if CAS wins | Needs outbox/idempotency before retry |

**Important:** "Reply arrived before the wall-clock deadline" and "reply callback executed before the timeout scheduler" are not always identical due to thread scheduling or GC pauses. The lab uses **first successful CAS** for a consistent single-process decision. Production code can also compare against a monotonic deadline (`System.nanoTime`) and a reply acceptance policy rather than relying solely on scheduler ordering.

### 10.1. Never Hold Locks Around Blocking Calls Inside Callbacks

A response callback should never:

- Block on another `CompletableFuture.get()` that needs the same callback thread to complete.
- Run heavy DB transactions while the reply consumer still has queued messages.
- Lock a global map while waiting for a RabbitMQ publisher confirm.
- Call `basicAck` on a different channel or reuse stale delivery tags after reconnect.

In this sample, the callback only looks up state, executes CAS, logs, and ACKs on the reply channel. Subsequent business work should run on a separate bounded executor with proper trace correlation.

### 10.2. Why Deleting from the Pending Map Immediately on `TIMEOUT` Hurts Observability

If you immediately call `pending.remove(cid)`, any late reply gets logged as unknown, losing the ability to distinguish:

- A worker finishing **after the deadline**, usually due to a slow dependency.
- A malicious or malformed reply with a never-sent ID.
- A duplicate reply from redelivery/retry.
- Unacked messages lingering in an old callback queue.

The lab retains the `TIMED_OUT` tombstone briefly. Production systems should keep **bounded tombstones** (by TTL/size), never grow memory indefinitely, and never place CIDs into Prometheus labels.

## 11. No-Responder Scenario: Timeout and Reply After Client Exits

Stop the responder in Terminal A using `Ctrl+C` **before running the client**. Running `status` shows `consumers=0`:

```bash
java -jar target/rabbitmq-rpc-timeout-lab-1.0.0.jar status
java -jar target/rabbitmq-rpc-timeout-lab-1.0.0.jar client
```

The client publishes three requests to the quorum queue and gets publisher confirms, yet with **no worker** available all calls hit `TIMEOUT` after the deadline. After seven seconds the client closes its connection and the exclusive callback queue is deleted.

Now start the responder:

```bash
java -jar target/rabbitmq-rpc-timeout-lab-1.0.0.jar server
```

The responder receives the Ready requests, processes them, and publishes replies toward the **vanished callback queue name**. Because reply publishes set `mandatory=true`, the broker sends `basic.return NO_ROUTE`; the server's `REPLY_RETURNED` log proves the callback queue is no longer routable.

**What does this prove?**

- Timeout does not remove durable requests from the request queue.
- Requests can still execute **after the client returned an error or exited**.
- Exclusive reply queues do not preserve messages across client disconnects.
- Publisher confirm ACK on a reply publish **does not prove** the requester received it (especially with Direct Reply-To).
- If requests carry side effects, the server needs a dedup/status ledger rather than deciding whether to rerun based on reply delivery.

**Practice tip:** This test leaves requests in the queue for the responder to process afterward. When rerunning `fast/error/slow` for clean timing tests, wait for the queue to drain and verify `status`, or reset **only the disposable lab** per the cleanup section.

## 12. Late, Duplicate, and Unknown Replies: Distinct Handling

All three carry a `correlationId` (or fail to match one), yet have different operational meanings.

### 12.1. Late Reply for a Known Request

`CallState.phase=TIMED_OUT` and a reply arrives with that same ID:

- Log `LATE_REPLY` with overdue duration, requestId, responder name, and latency (no PII payload).
- ACK the reply when using a real callback queue with manual ACK so Unacked messages do not accumulate.
- **Never complete the future again** or trigger business callbacks that already timed out.
- If the server already committed a business side effect, route an event to reconciliation workflows.
- Never treat ACKing a late reply as proof of an "on-time RPC success".

### 12.2. Duplicate Reply After Call Already Succeeded

`CallState.phase=REPLIED`, yet another reply arrives with the same `correlationId`:

- Log `DUPLICATE_OR_UNEXPECTED_REPLY`, ACK/discard on the callback queue.
- Never invoke the business handler twice.
- Investigate root cause: server published reply then crashed **before ACKing request**, causing request redelivery and a second reply; or a client/retry bug.
- Persist one accepted result per business requestId/operationId rather than trusting reply counts.

### 12.3. Unknown Reply

The ID is absent from the state map:

- May be a reply for an old call whose tombstone already expired.
- May be an injected message, stripped/mutated correlationId, or responder misrouting.
- Never "guess" the caller from payload body, routingKey, arrival order, or timestamp.
- ACK/discard on the **lab callback queue**, while incrementing an unknown-reply metric and investigating spikes.
- Never dump full sensitive payloads to stdout or Prometheus.

### 12.4. Risk Window When Responses Arrive Very Late

With an exclusive callback queue, once the client exits the queue disappears, leaving **nowhere to deliver late replies**. With a **named durable reply queue**, late replies can accumulate over hours and require:

- Idempotent consumers + deduplication by ID.
- Appropriate TTL and dead-letter/retention policies.
- Persistent correlation state or an orphan-review workflow.
- ACLs preventing unauthorized services from injecting fake replies.
- Replay/cutover semantics for new consumer versions.

Never switch from a temporary callback queue to a durable one merely "to fix timeouts" without designing persistent caller correlation state and garbage collection.

## 13. Request ACKs, Publisher Confirms, and Retry Consequences

Request–reply involves **multiple independent acknowledgements**:

| Step | Emitter | Meaning |
| --- | --- | --- |
| Request publisher confirm | Broker → Requester | Broker accepted the request publish |
| Request consumer ACK | Responder → Broker | Responder acknowledged request delivery |
| Reply publisher confirm | Broker → Responder | Broker accepted the reply publish |
| Reply consumer ACK (real queue) | Requester → Broker | Requester acknowledged reply delivery |
| Business completion | Service DB/ledger | Side effect committed under the business contract |

**Never infer one ACK from another.** The responder intentionally waits for reply confirm before ACKing the request, yet a crash window still exists:

```mermaid
sequenceDiagram
    participant Q as Request queue
    participant W as Responder
    participant R as Reply queue
    Q->>W: deliver(req-101)
    W->>W: Commit business side effect
    W->>R: publish reply(req-101)
    R-->>W: Publisher confirm ACK
    Note over W,Q: Responder crashes before ACKing request
    Q->>W: Redeliver req-101 after restart
    W->>R: May publish reply a second time
    Note over R: Requester must detect duplicate
```

If the side effect is **charging a credit card**, you must not charge again when the request redelivers. Use an immutable `businessRequestId` and an idempotency key in the DB/payment API. A retry's `correlationId` may be new on a new requester attempt, while **`businessRequestId` must remain constant**.

### 13.1. Retries Require Two Distinct IDs

Example:

```text
Business operation: businessRequestId = order-2026-0007
RPC attempt 1:      correlationId = rpc-a1  -> TIMEOUT
RPC attempt 2:      correlationId = rpc-a2  -> REPLY_OK

Responder may receive BOTH attempts.
Idempotency ledger must apply businessRequestId at most once.
Attempt 1's reply must not falsely resolve attempt 2 as success.
```

`correlationId` **matches a reply to one attempt**; it does not replace a business idempotency key. The lab code reuses `correlationId` as `messageId` because each call is a pure string transformation with no side effects. In production, separate the two fields.

### 13.2. Request TTL Is Not a Cancellation Token

Expiration/TTL drops overdue requests that are still waiting in a queue. However, a request already delivered to a responder and mid-execution will **not** cancel simply because TTL elapsed. Broker `consumer acknowledgement timeout` is likewise not a safe mechanism for rolling back DB transactions.

If cancellation is required, build an explicit **cancellation protocol**:

1. Requester emits a cancel command with `businessRequestId` and revision/epoch.
2. Responder checks cancellation/lease state before committing side effects.
3. Resolve commit-vs-cancel races via transactions or state machines.
4. Requester records `CANCELLED` only upon real confirmation, not merely upon sending cancel.

For long workflows, a job ID + status endpoint is usually far better than blocking RPC.

## 14. Experimental Comparison with Direct Reply-To

The main lab uses a real callback queue so late replies are observable. For workloads with very large numbers of RPC clients, RabbitMQ also provides **Direct Reply-To**.

### 14.1. Minimal AMQP 0-9-1 Flow

In Direct Reply-To, the requester must consume the pseudo queue with **no-ack** and publish requests on the **same channel/connection**:

```java
// PSEUDOCODE illustrating protocol constraints; does NOT replace
// RpcLab.java in Section 7.
try (Connection conn = factory.newConnection();
     Channel channel = conn.createChannel()) {

    String cid = java.util.UUID.randomUUID().toString();

    // Direct Reply-To requires autoAck=true on the pseudo queue.
    channel.basicConsume(
        "amq.rabbitmq.reply-to",
        true,
        (tag, delivery) -> {
            String replyCid =
                delivery.getProperties().getCorrelationId();
            if (cid.equals(replyCid)) {
                System.out.println("Reply matched: " + replyCid);
            }
        },
        tag -> {});

    AMQP.BasicProperties props =
        new AMQP.BasicProperties.Builder()
            .replyTo("amq.rabbitmq.reply-to")
            .correlationId(cid)
            .build();

    // MUST publish request on the SAME channel as basicConsume.
    channel.basicPublish(
        "", "lab.rpc.requests", props,
        "fast".getBytes(java.nio.charset.StandardCharsets.UTF_8));

    Thread.sleep(1_000); // Demo wait only; not real deadline management.
}
```

The snippet above does not implement timeouts or retries; it illustrates the **protocol differences**. Real applications require proper callbacks and lifecycle management. With Direct Reply-To, never declare an actual queue named `amq.rabbitmq.reply-to`; it is a pseudo queue implemented by RabbitMQ.

### 14.2. How Direct Reply-To Handles Late Replies

- If the requester stays connected and has not canceled its consumer, a late reply can still arrive; the application must still match `correlationId` and deadlines.
- If the requester disconnects or cannot receive, the reply can be **dropped** because Direct Reply-To **does not buffer or persist**.
- `mandatory=true` when replying to an opaque `amq.rabbitmq.reply-to.*` address **does not reliably detect a departed requester**; the broker considers the pseudo address routed at routing time.
- There is no real queue to inspect `Ready`/`Unacked` in the UI.
- When replies are lost, the requester must decide safe retries using a business operation ID rather than assuming the server did not execute the work.

### 14.3. Why Not Use Direct Reply-To Everywhere?

| Requirement | Direct Reply-To | Real named callback queue |
| --- | --- | --- |
| Zero per-requester queue metadata | Good | Requires a real queue |
| Many clients connecting/disconnecting rapidly | Suitable | Higher queue metadata overhead |
| Buffer replies across disconnects | **No** | Possible with durable/non-exclusive design |
| Measure reply backlog in Management UI | **No** | Yes |
| Consumer manual ACK for replies | **No**; requires no-ack | Yes |
| At-least-once replies | **No** | Achievable on durable queues with confirms/ACKs/recovery |
| Very high RPC reply rate to one requester | Can drop if receiver falls behind | Real queue buffers; capacity must be measured |
| Observe late replies while client lives | Yes, while connected | Yes |

**Conclusion:** Direct Reply-To is a **performance/metadata trade-off** with at-most-once semantics, not a safe substitute for a durable reply queue when lost replies are unacceptable.

## 15. Building Request–Reply with Spring AMQP

Spring AMQP includes `RabbitTemplate.convertSendAndReceive(...)` and `@RabbitListener`. The framework generally defaults to **Direct Reply-To** when RabbitMQ supports it and no fixed reply queue is configured.

### 15.1. Sample Spring Boot Configuration

This is a **separate Spring Boot application**, not part of the plain Java JAR above. It requires `spring-boot-starter-amqp` and an Application class/Spring context supplied by your project.

```yaml
spring:
  rabbitmq:
    host: 127.0.0.1
    port: 5672
    virtual-host: /
    username: lab
    password: LAB_ONLY_FROM_SECRET
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 1
        concurrency: 1
```

Sample passwords must never be used in production. Real deployments require TLS, secrets management, and least-privilege accounts; never use `lab` on a shared broker.

Configure timeout on `RabbitTemplate`:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RpcConfiguration {
    @Bean
    RabbitTemplate rpcTemplate(ConnectionFactory cf) {
        RabbitTemplate template = new RabbitTemplate(cf);
        template.setReplyTimeout(1_500); // ms, lab example.
        template.setMandatory(true);
        return template;
    }
}
```

**Version note:** For synchronous `RabbitTemplate`, current Spring AMQP docs note a default `replyTimeout` of **5 seconds**, and `convertSendAndReceive` returns `null` when expired. For `AsyncRabbitTemplate`, timeouts complete the future with `AmqpReplyTimeoutException`; they are **different APIs**, so do not confuse their behavior.

### 15.2. Synchronous Requester with `RabbitTemplate`

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ShippingRpcClient {
    private final RabbitTemplate rpcTemplate;

    public ShippingRpcClient(RabbitTemplate rpcTemplate) {
        this.rpcTemplate = rpcTemplate;
    }

    public String ask(String command) {
        Object reply = rpcTemplate.convertSendAndReceive(
            "", "lab.rpc.requests", command);

        if (reply == null) {
            // UNKNOWN outcome: server may have finished processing.
            throw new IllegalStateException(
                "RPC timed out; investigate/reconcile business request");
        }

        return reply.toString();
    }
}
```

In Spring, the template manages `replyTo`/correlation for each call. When no fixed reply queue is set and the broker supports it, Direct Reply-To is normally used; never manually declare `amq.rabbitmq.reply-to`.

**A `null` return is never grounds to issue a new shipping charge or payment command with a new ID.** Callers must preserve a stable business operation ID on retry or switch to a status-query workflow.

### 15.3. Auto-Replying Spring AMQP Responder

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ShippingRpcResponder {
    @RabbitListener(queues = "lab.rpc.requests")
    public String reply(String command) {
        return switch (command) {
            case "fast" -> "FAST_COMPLETED";
            case "slow" -> {
                try {
                    Thread.sleep(4_000);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException("Interrupted", e);
                }
                yield "SLOW_COMPLETED";
            }
            case "error" -> "INVALID_INPUT_SIMULATED";
            default -> "UNKNOWN_COMMAND";
        };
    }
}
```

When a listener method returns a value, Spring AMQP reads the request's reply metadata to send a response following the request–reply pattern. If a request lacks `replyTo` when a reply is expected, the framework may throw an error; validate contracts accordingly.

**Spring `AcknowledgeMode.AUTO` is not AMQP `autoAck=true`.** It means the container ACKs requests after successful listener execution per container configuration; actual reply timing, transaction boundaries, and exception behavior must be tested on your specific version.

### 15.4. Late Replies in Spring AMQP

Per Spring AMQP documentation:

- `RabbitTemplate` manages correlation and timeouts for synchronous `sendAndReceive`/`convertSendAndReceive` calls.
- With Direct Reply-To, Spring uses `DirectReplyToMessageListenerContainer` (recent versions) to reuse consumers rather than creating a fresh consumer per call.
- Replies arriving after timeout are **not routed to a different caller**; the framework handles/logs unmatched or late replies.
- You can configure a `replyErrorHandler` to observe failed reply deliveries such as late replies or missing correlation headers where supported; the exception carries the failed message.
- When using a **fixed reply queue** with a DLX, Spring can reject late replies and route them to dead-letter storage if topology is configured properly.
- Do not spin up an extra reply listener container for Direct Reply-To when the framework already manages it.

**Key distinction:** In the raw Java code of Section 7, we wrote `CallState` and deadlines by hand. With Spring AMQP, the framework provides correlation/timeout plumbing, yet it **does not provide business idempotency** nor cancel responder tasks on caller timeout.

### 15.5. When Does `AsyncRabbitTemplate` Fit?

`AsyncRabbitTemplate` returns a future so the app does not block threads waiting for replies, which helps when many RPCs are pending or parallel composition is needed. However:

- Enforce bounded in-flight counts and backpressure.
- Handle timeouts explicitly without leaking pending futures forever.
- Connection loss or Direct Reply-To can still lose replies.
- After future timeout, the responder may still keep running.
- Callers still need idempotency/reconciliation to retry business work.

Never slap `CompletableFuture.orTimeout` onto a call without understanding whether the underlying callback/framework still receives late replies; timing out a future **does not** roll back downstream transactions.

## 16. Durable Replies, Idempotency, and Production Requirements

If RPC outcomes must remain queryable after a requester restart, the `exclusive+autoDelete` pattern is insufficient. A durable solution typically needs:

### 16.1. Server-Side Operation Ledger

Conceptual schema example:

```sql
CREATE TABLE rpc_operations (
    business_request_id VARCHAR(100) PRIMARY KEY,
    state VARCHAR(24) NOT NULL,
    result_payload TEXT,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE requester_outbox (
    business_request_id VARCHAR(100) NOT NULL,
    attempt_id VARCHAR(100) NOT NULL PRIMARY KEY,
    payload TEXT NOT NULL,
    status VARCHAR(24) NOT NULL
);
```

When a request arrives:

1. Validate schema, auth, and `businessRequestId`.
2. Transactionally claim the operation key. If already `COMPLETED`, **return the stored result** for the current attempt without re-running side effects.
3. If the operation is `RUNNING`, return an in-progress status or instruct the caller to query status; never run two workers concurrently.
4. When committing the business effect, update the ledger/result in the same transaction.
5. Publish the reply with the **current attempt's `correlationId`**.
6. If the reply is lost, the requester can send a new attempt with the **old `businessRequestId`** or query status.
7. Never discard the result store merely because the RPC caller timed out.

This protects against the failure mode where a worker completes the work and crashes before sending/ACKing the reply, causing RabbitMQ to redeliver the request.

### 16.2. Requirements for a Durable Reply Queue

| Concern | Required design |
| --- | --- |
| Requester restart | Named durable reply queue and recovering consumer |
| Replies lingering after caller vanishes | Retention/TTL, orphan review, or suitable DLQ |
| Duplicate reply | Deduplicate by attempt ID/business ID and terminal state |
| Ordering across multiple replies | Explicit ordering design if business needs it; RPC has no default global order |
| Cross-team security | Vhost permissions, reply routing allowlist, TLS, never trust arbitrary `replyTo` |
| Broker/cluster node loss | Quorum/durability, publisher confirms, `N-1` capacity |
| End-to-end exactly-once | Idempotency/DB transaction/ledger, never broker ACK alone |
| Timeouts and retries | Exponential backoff, jitter, retry budget, circuit breaker |
| Reply publish failure | Outbox/retry or retained result + status query |
| Observability | Pending, timeout, late, unknown, duplicate, p95/p99, and business success |

Never accept user-supplied `replyTo` values from a public API without validation. A responder with broad publish permissions can be abused as a **confused deputy**, forwarding sensitive data to an attacker-chosen queue. The lab code restricts `replyTo` to `amq.gen-` prefixes; production should enforce strict auth/vhost policies and valid reply addresses rather than relying on prefix checks alone.

### 16.3. When Should You Abandon Synchronous Request–Reply?

If tasks take a long time or coordinate multiple services, prefer **asynchronous command + event notification**:

```mermaid
flowchart LR
    API["API receives request"] --> DB[("DB operation ledger")]
    DB --> OUT[("Outbox")]
    OUT --> Q[("RabbitMQ command queue")]
    Q --> W["Worker"]
    W --> DB
    W --> EVT[("Completion event")]
    EVT --> UI["UI polls/subscribes job status"]
```

The caller receives `202 Accepted` and an `operationId` (over HTTP) and checks status asynchronously. That is usually a far more reliable contract than holding an RPC thread blocked on long work, especially when cancellation, replay, and clear RPO/RTO matter.

## 17. Measuring RPC with the Right Observability Signals

For request–reply, measuring only `queue Ready` is not enough: calls can time out with an empty queue because a worker is busy processing or the callback queue vanished.

### 17.1. Necessary Metrics

| Suggested metric | Type | Meaning |
| --- | --- | --- |
| `rpc_calls_started_total{service,method}` | Counter | Total new calls started |
| `rpc_calls_replied_total{result}` | Counter | Timely replies, distinguishing OK vs. ERROR |
| `rpc_calls_timeout_total` | Counter | Caller deadlines expired |
| `rpc_replies_late_total` | Counter | Replies arriving after deadline |
| `rpc_replies_unknown_total` | Counter | CIDs absent from state/tombstone map |
| `rpc_replies_duplicate_total` | Counter | Duplicate replies for already-terminal calls |
| `rpc_requests_returned_total` | Counter | Unroutable mandatory requests |
| `rpc_reply_publish_returned_total` | Counter | Responder replies to vanished callback queues |
| `rpc_calls_inflight` | Gauge | Non-terminal calls, excluding tombstones |
| `rpc_pending_tombstones` | Gauge | Terminal CIDs retained briefly to catch late replies |
| `rpc_reply_latency_seconds` | Histogram | Request-to-timely-reply duration |
| `rpc_responder_processing_seconds` | Histogram | Worker processing time |
| `rpc_business_completed_total` | Counter | Business operations truly completed |

**Never place `correlationId`, `messageId`, or `businessRequestId` in Prometheus labels**, as that causes cardinality explosions. Put IDs in logs/traces with proper sampling and redaction.

### 17.2. Read-Only RabbitMQ CLI and Management API

```bash
docker exec rabbitmq-rpc-timeout-lab \
  rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers

docker exec rabbitmq-rpc-timeout-lab \
  rabbitmqctl list_connections name user vhost state peer_host
```

Or via Management HTTP API (loopback lab only):

```bash
curl --fail --silent --show-error \
  --user lab:labpass \
  'http://127.0.0.1:15672/api/queues/%2F/lab.rpc.requests'

curl --fail --silent --show-error \
  --user lab:labpass \
  'http://127.0.0.1:15672/api/queues/%2F/lab.rpc.failed'
```

The default `/` vhost is URL-encoded as `%2F`. `GET` on queue metadata is read-only; **`POST /api/queues/.../get` consumes messages**, so never use it "just to peek" at production data.

Useful fields: `messages_ready`, `messages_unacknowledged`, `consumers`, `message_stats.publish`, `deliver_get`, `ack`, `redeliver`, and `arguments`. Statistics can lag due to sampling intervals or omit fields until activity occurs.

### 17.3. Prometheus When the Plugin Is Enabled

```bash
docker exec rabbitmq-rpc-timeout-lab \
  rabbitmq-plugins enable rabbitmq_prometheus

curl --fail --silent --show-error \
  'http://127.0.0.1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_delivery_metrics&vhost=%2F'
```

PromQL examples:

```promql
rabbitmq_detailed_queue_messages_ready{
  vhost="/", queue="lab.rpc.requests"
}
```

```promql
rabbitmq_detailed_queue_messages_unacked{
  vhost="/", queue="lab.rpc.requests"
}
```

```promql
rate(
  rabbitmq_detailed_queue_messages_acked_total{
    vhost="/", queue="lab.rpc.requests"
  }[5m]
)
```

These are **queue-level** metrics and cannot alone prove whether requesters received all replies. Pair them with application metrics for `TIMEOUT`, `LATE_REPLY`, `UNKNOWN_REPLY`, and `businessCompleted`.

Direct Reply-To also emits broker metrics for `rabbit_volatile_queue`, such as `rabbitmq_global_messages_delivered_total`; it does **not** appear as a regular queue in the Management UI. Verify exact metric families and labels for your RabbitMQ release before building dashboards.

### 17.4. Behavior-Based Alerting

Example investigation triggers (thresholds must reflect real SLOs):

- `rpc_calls_timeout_total` ratio exceeds 2% of total calls over 5 minutes.
- P99 responder processing time exceeds the reply deadline.
- `rpc_calls_inflight` climbs steadily while response throughput drops.
- `rpc_replies_late_total` spikes, showing workers routinely finish past the deadline.
- `rpc_requests_returned_total > 0` on queues that must never drop messages.
- `rpc_reply_publish_returned_total` rises after a deployment or reconnect storm.
- High request queue `Unacked`, downstream DB/API saturation, or long GC pauses.

**A single timeout does not prove the queue is overloaded.** Correlate ingress rate, consumer count, processing latency, callback state, and network health.

## 18. Request–Reply Troubleshooting Table

| Symptom | Likely cause | Investigation and remediation |
| --- | --- | --- |
| `java -jar` complains no main manifest | Maven Shade failed to package | Check `pom.xml`, run `mvn -q -DskipTests package` |
| `Connection refused` on 5672 | RabbitMQ container not running or wrong host port | Check `docker compose ps`, container logs, port mapping |
| `ACCESS_REFUSED` | Wrong user, vhost, or permissions | Check `AMQP_URI`, Management login, ACLs |
| `NOT_FOUND - no queue` | `setup` not run, wrong vhost, or queue deleted | `list_queues`, confirm right lab container |
| `PRECONDITION_FAILED inequivalent arg` | Queue already exists with different type/arguments | Never delete blindly; inspect queue type and arguments |
| Requests receive confirm ACK but all time out | Responder not subscribed or processing too slowly | Check `status` consumers, request queue Ready/Unacked, server logs |
| Even `fast` times out | Server blocked behind an earlier `slow` request or broker lag | `prefetch=1`, head-of-line blocking, processing latency |
| `REQUEST_RETURNED` | Request queue missing or unroutable | Set up queue and verify vhost and mandatory flag |
| `REPLY_RETURNED` | Callback queue auto-deleted or `replyTo` unroutable | Compare requester lifetime, callback queue name, server delay |
| `REPLY_PUBLISH_CONFIRMED` yet requester never received it | Confirm only covers broker publish; requester may have disconnected | Check caller state, callback consumer, timeout, returned messages |
| `LATE_REPLY` | Responder finished past deadline | Never re-complete future; check SLO/worker p99 |
| `UNKNOWN_REPLY` | Wrong/missing CID, tombstone cleaned up, or injected message | Trace IDs, auth, and reply routing |
| `DUPLICATE_OR_UNEXPECTED_REPLY` | Redelivered request triggered repeat reply or retry bug | Idempotency, request ACK/confirm ordering |
| `REPLY_ERROR` | Server returned validation/business logic error | Distinguish business error from RabbitMQ publisher NACK |
| `SEND_UNCERTAIN` | Confirm timeout, connection drop, or broker NACK | Outbox, stable business ID, bounded retries |
| `lab.rpc.failed` Ready rises | Invalid request or reply publish failure got NACKed | Inspect dead-letter reason, DLX/binding, replay runbook |
| Callback queue gone after client exits | Exclusive/auto-delete cleaned up by design | Keep client alive to inspect or use durable reply strategy |
| Direct Reply-To missing in UI | Pseudo queue has no queue metadata | Rely on app metrics + RabbitMQ volatile queue metrics |
| Direct Reply-To consumer fails | Manual ACK used, wrong channel, or not subscribed | Follow no-ack and same-channel requirements |
| Callback queue has lingering `Unacked` | Reply callback failed to ACK or threw channel exception | Inspect callback thread, ACK on reply channel |
| Client RAM grows over time | Unbounded `CallState`/tombstones or uncapped pending calls | TTL bounded cache, concurrency limit, metrics |
| `rabbitmqctl list_queues` hides vhost queues | Querying a different vhost | Pass `-p /` and use `%2F` in Management URLs |
| RPC loses track after client restart | In-memory correlation state and callback queue vanished | Durable operation ledger or status query |
| Retries double-charge | New request ID generated instead of business idempotency key | Keep fixed business ID; deduplicate in DB/payment API |
| DLX target has no messages | Wrong dead-letter topology/policy or unavailable target | Verify routes, queue args, broker logs, and DLX guarantees |

### 18.1. "Quick Fixes" That Make Incidents Worse

Never enable `autoAck=true` on a request consumer "to clear Unacked" if at-least-once processing is required; never set `replyTimeout=0` or infinity without an outer deadline; never raise prefetch when the responder suffers DB deadlocks; never retry infinitely on every timeout; and never resolve late replies by matching them to the newest waiting future.

When reply routing breaks, **never run `rabbitmqctl reset`, purge queues, or delete PVCs**. None of those fix the `replyTo`/`correlationId` root cause, and they destroy data.

### 18.2. Separating Broker Failures from Business Errors

| Source | Example | How caller handles it |
| --- | --- | --- |
| Business response | `type=ERROR, INVALID_INPUT` | Show error; do not auto-retry permanent errors |
| Request publish return | `NO_ROUTE` | Fix topology/config; retry once routing is restored |
| Publisher confirm timeout | Unclear if broker accepted request | Retry with immutable business ID |
| Reply timeout | Request may be running or committed | Query operation status, reconcile, bounded retry |
| Reply publisher return | Callback queue vanished | Retain result on responder; do not assume business failure |
| Request consumer ACK/NACK | Broker knows request delivery status | Does not prove reply delivery or business DB state |
| Network partition | Queue/connection/reply disrupted | Quorum checks, client recovery, idempotency |

Never infer root cause from a `TimeoutException` alone: timeout is a **caller-side symptom** that usually requires checking queue Ready/Unacked, responder latency, connections, and reply queues.

## 19. Eight Integrated Practice Exercises

> **Scope:** Execute only on an isolated Docker/RabbitMQ lab you own. Do not delete queues/volumes, break broker quorum, or trigger real external side effects to test timeouts/duplicates. Each exercise must capture concrete logs, states, and verification steps.

### Exercise A — Create Topology and Prove Callback Queue Exists Only While Client Lives

1. Run `docker compose up -d` and confirm the container is healthy.
2. Build with Maven and run `setup`.
3. Open Management UI and note the request queue type, DLX, failed queue, and vhost.
4. Run responder and requester, and locate the `amq.gen-...` callback queue while the requester is alive.
5. After the requester exits, verify the exclusive callback queue disappears.
6. Explain why the callback queue is excluded from `setup` topology.

**Pass:** Screenshots/logs of callback queue lifecycle distinguishing temporary queues from durable queues.

### Exercise B — Correlate Three Replies to the Right `correlationId`

1. Start the responder first.
2. Run `client` and record all three `correlationId` values from `REQUEST_SENT`.
3. Follow `REPLY_MATCHED` or `TIMEOUT` per ID.
4. Confirm `FAST_COMPLETED` matches `fast`'s ID, not `error`'s ID.
5. Confirm `type=ERROR` for `error` is not mistaken for a RabbitMQ publisher NACK.
6. Explain why reply arrival order cannot be used for matching.

**Pass:** Each reply matches by ID; response A is never misassigned to request B.

### Exercise C — Prove Late Replies Do Not Flip Timeout State

1. Keep `REPLY_TIMEOUT_MS=1_500` and `slow` delay at 4,000 ms.
2. Run `client` with the server ready and an empty queue.
3. Record the `TIMEOUT` timestamp for `slow`.
4. Record the `LATE_REPLY` timestamp for the same CID roughly 4 seconds later.
5. Verify `FINAL_STATE=TIMED_OUT` despite the `SLOW_COMPLETED` payload.
6. Describe what business side effects could already have occurred after caller timeout.

**Pass:** Evidence that terminal state cannot be reversed by a late reply.

### Exercise D — Responder Absent, Requester Exits, Reply Cannot Return

1. Ensure the lab queue is empty and stop the responder.
2. Run `client`: observe request confirms and timeouts.
3. Wait for the requester to exit and the callback queue to auto-delete.
4. Start the responder afterward.
5. Observe `REQUEST_RECEIVED` and `REPLY_RETURNED` when mandatory routing to the old callback fails.
6. Verify the request queue drains/ACKs even though no requester receives the reply.
7. Explain why an old callback queue is not a durable result store.

**Pass:** Clear proof that timeout does not cancel work and ephemeral reply queues do not guarantee delivery.

### Exercise E — Probe the Race Near the Deadline

1. On a **lab copy**, vary `slow` delay around the deadline, e.g., 1,400 ms, 1,500 ms, and 1,600 ms.
2. Run each value multiple times and save logs.
3. Observe runs where the reply CAS wins and runs where the timeout CAS wins.
4. Verify each CID enters **exactly one terminal phase**, never both `REPLIED` and `TIMED_OUT`.
5. Explain scheduler limits under GC pauses and how CAS ordering differs from wall-clock deadlines.
6. Never use `Thread.sleep` in production RPC to simulate business latency.

**Pass:** Explanation of atomic state transitions and absence of double caller completion.

### Exercise F — Duplicate Reply or Wrong CID

1. On an **isolated test copy**, publish a second reply for the same CID right after the server's first reply.
2. Verify the requester logs `DUPLICATE_OR_UNEXPECTED_REPLY` without invoking business logic twice.
3. Send a reply with a fresh CID absent from the map and observe `UNKNOWN_REPLY`.
4. Verify both replies are ACKed on the lab callback queue so Unacked does not grow.
5. Explain why injected replies must be blocked with auth/ACLs in production.

**Pass:** Unknown replies are never matched to the latest waiting request.

### Exercise G — Compare Callback Queue Against Direct Reply-To

1. Review AMQP 0-9-1 Direct Reply-To requirements: `autoAck=true`, same channel/connection, pseudo queue.
2. Run an adapted lab snippet, **never reusing the manual-ACK reply queue handler**.
3. Verify `amq.rabbitmq.reply-to` does not appear as a real queue in the UI.
4. Disconnect the requester before the responder answers; observe that the reply can be lost.
5. Contrast mandatory return on a real callback queue with the limits of checking requester presence in Direct Reply-To.
6. Identify when a durable reply queue or status-query workflow is preferable.

**Pass:** Never claim Direct Reply-To provides at-least-once replies.

### Exercise H — Build a Dashboard and Production Design

1. Extract `rpc_calls_started`, `REPLY_OK`, `REPLY_ERROR`, `TIMEOUT`, `LATE_REPLY`, and `REQUEST_RETURNED` counts from logs.
2. Inspect request queue Ready/Unacked/consumers via Management UI/CLI.
3. Tabulate p95/p99 latency for responder and reply times (noting small sample sizes are illustrative, not statistically rigorous).
4. Pick a realistic SLO and propose timeout/retry budgets.
5. Diagram a constant `businessRequestId` alongside distinct `correlationId` values across retries.
6. Design an inbox/operation ledger, outbox, idempotency, DLQ, secrets/TLS, and cancellation protocol.
7. Specify criteria for switching RPC to an async `jobId`/event pattern.

**Pass:** Report clearly separates protocol success, caller success, and business success.

## 20. Acceptance Criteria and Report Template

### 20.1. Test Matrix

| ID | Scenario | PASS evidence | Initial status |
| --- | --- | --- | --- |
| TC-01 | Docker RabbitMQ healthy | `rabbitmq-diagnostics -q ping` PASS | PENDING |
| TC-02 | `setup` | Request queue, DLX, failed queue present correctly | PENDING |
| TC-03 | Server ready | Queue `consumers=1`, no channel errors | PENDING |
| TC-04 | Callback queue | `amq.gen-...` appears while client lives, vanishes on exit | PENDING |
| TC-05 | `fast` | Matching CID, `REPLY_OK` before deadline | PENDING |
| TC-06 | `error` | Matching CID, `REPLY_ERROR` (not timeout) | PENDING |
| TC-07 | `slow` | `TIMEOUT` followed by `LATE_REPLY` with same CID | PENDING |
| TC-08 | Terminal CAS | `FINAL_STATE=TIMED_OUT` despite late reply | PENDING |
| TC-09 | Request confirm | `REQUEST_CONFIRM_ACK` distinct from reply outcome | PENDING |
| TC-10 | Responder ACK | `REQUEST_ACKED` after reply publish confirm | PENDING |
| TC-11 | No responder | Requests remain Ready; client times out | PENDING |
| TC-12 | Callback queue vanished | Responder logs `REPLY_RETURNED` when handling later | PENDING |
| TC-13 | Duplicate reply | Caller not completed twice; duplicate logged | PENDING |
| TC-14 | Unknown CID | Unknown logged; reply never misattributed | PENDING |
| TC-15 | Direct Reply-To | Correctly captures no-ack/same-channel/at-most-once rules | PENDING |
| TC-16 | Cleanup | Containers/volumes outside lab untouched | PENDING |

**PENDING is not PASS.** Code and sample output in the lesson have not yet run in the learner's environment. Always record real logs and before/after states rather than marking PASS solely from expected examples.

### 20.2. Lab Report Template

```text
LAB REPORT — RabbitMQ Request/Reply, Timeout & Late Reply

Date/time/timezone:
Operator:
Java / Maven / RabbitMQ / AMQP Client versions:
Docker image digest:
Vhost / request queue / callback queue:
Reply deadline:
Responder delays:

TC-01..TC-16:
  PASS / FAIL / PENDING + evidence ID

CorrelationIds:
  fast:   ...
  error:  ...
  slow:   ...

Timeline:
  request.sent timestamp / confirm timestamp
  reply matched timestamp / timeout timestamp
  late reply timestamp / final state

Counters:
  started:
  replied OK:
  replied ERROR:
  timed out:
  late replies:
  unknown:
  duplicate:
  returned requests:
  returned replies:

Business result:
  Side effects recorded?
  Idempotency tested?
  Uncertain outcomes reconciled?

Notes:
  Queue Ready / Unacked / Consumers
  Evidence screenshots/logs
  Cleanup completed safely
  Production gaps and owner
```

### 20.3. Definition of Done

A learner passes when they can prove **on the same CID**:

- The requester published and the broker confirmed receipt of the request.
- The responder processed the request and ACKed the request.
- The reply may arrive before or after the caller deadline.
- If the reply arrives on time, the caller receives **one** valid outcome.
- If the timeout wins, a late reply **does not** alter the caller's reported status.
- If the callback queue vanishes, the responder may still finish work without delivering the reply.
- On retry, the caller preserves **`businessRequestId`** while assigning a **fresh `correlationId` for the new attempt**, creating no duplicate side effects.

## 21. Operations Checklist and Safe Cleanup

### 21.1. Reliable Request–Reply Implementation Checklist

- [ ] Durable request queue and persistent messages if business needs restart survival.
- [ ] Single clear owner for queues/exchanges/bindings; avoid conflicting multi-service auto-declarations.
- [ ] Every request attempt has a unique correlation ID.
- [ ] Responder copies correlation ID and replies only to a valid `replyTo`.
- [ ] Never trust untrusted `replyTo` addresses without validation/ACLs.
- [ ] Finite timeout and bounded in-flight pending calls configured.
- [ ] Timeout and reply transition state atomically; terminal outcomes never change.
- [ ] Late/unknown/duplicate replies are detected, logged, and handled per policy.
- [ ] Ephemeral vs. durable reply queue chosen based on reply-loss tolerance.
- [ ] If using Direct Reply-To, enforce no-ack and same-channel/connection; understand at-most-once limits.
- [ ] Publisher confirms/returns handled independently of consumer ACKs.
- [ ] Never treat a publish confirm as proof the responder committed.
- [ ] Stable business request ID across retries; server idempotent on that ID.
- [ ] Result/status ledger maintained when business side effects matter.
- [ ] Bounded retries, backoff, jitter, circuit breakers, and DLQs in place.
- [ ] Never enable `autoAck` on the **request consumer** if dropping unprocessed requests is unacceptable.
- [ ] Avoid synchronized retry storms when downstream slows down; apply backpressure.
- [ ] Metrics tracked for caller timeouts, late, unknown, reply publish returns, and p95/p99 SLOs.
- [ ] AMQPS/TLS, vhost permissions, secrets management, and data redaction applied in production.
- [ ] Consider switching to async job/status flows when tasks run long.
- [ ] Clear rollback, incident/DR, and queue cleanup documentation exists.

### 21.2. Stopping the Lab While Preserving Volumes

Stop the Java requester/responder in their terminals, then run:

```bash
docker compose down
```

This removes Compose containers and networks while **preserving named volumes by default**. When running `docker compose up -d` again, persistent request queues/messages from earlier runs may remain. Always verify `status` before starting a new demo.

### 21.3. Resetting All Disposable Lab Data

Only once you are certain the current directory is `rabbitmq-rpc-timeout-lab` and holds no important data:

```bash
# DESTRUCTIVE — strictly inside an inventoried disposable lab project.
docker compose down -v
```

`-v` deletes the named volume containing this Compose project's RabbitMQ message store and topology. **Never** run this against shared Docker Compose projects or production. Never run `rabbitmqctl reset` or `purge_queue` as routine log cleanup.

### 21.4. What This Single-Node Lab Does Not Prove

This lab does not test:

- Three-node cluster HA, quorum replica synchronization, or node failover.
- TLS/AMQPS, per-vhost permissions, or secret rotation.
- Durable cross-restart reply retention on a named non-exclusive queue.
- End-to-end exactly-once business effects with a real DB or payment API.
- Transactional outbox/operation ledgers, result retention, and replay.
- Production performance across thousands of requesters/correlations.
- Network partitions or publisher confirms under disk/memory alarms.
- Queue/stream delivery semantics outside AMQP 0-9-1.
- Consistent cancellation protocols across multiple services.

These are separate advanced topics and must not be inferred simply from three `fast/error/slow` calls.

## 22. Self-Check Questions and Reference Documentation

### 22.1. Questions

1. What roles participate in RabbitMQ request–reply?
2. Why is RPC over a message broker still asynchronous at the transport layer?
3. Is `replyTo` set on the request or on the reply?
4. What does `correlationId` correlate?
5. Why can replies not be matched reliably by message order alone?
6. Should you create a new callback queue for **every** request?
7. How do `exclusive` and `autoDelete` affect a callback queue?
8. After the requester disconnects, does the lab callback queue still keep replies?
9. Why can a responder keep running after the caller times out?
10. Does `TIMEOUT` prove the responder has not committed its business transaction?
11. Why must a slow reply be ignored once the deadline has already won?
12. What race do CAS transitions `PENDING→REPLIED` and `PENDING→TIMED_OUT` guard against?
13. If timeout wins before the reply arrives, what state should the future enter?
14. If the reply wins before the timer fires, may the timer later flip state to timed out?
15. Why keep `TIMED_OUT` tombstones for a bounded period?
16. Why must you not keep pending calls or tombstones unbounded in RAM?
17. How should a reply carrying a never-sent CID be handled?
18. What does a second reply with the same CID after success indicate?
19. Is `REPLY_ERROR` a business error or a RabbitMQ `basic.nack`?
20. Does `REQUEST_CONFIRM_ACK` mean the responder finished processing?
21. Does the responder ACKing a request mean the requester received the reply?
22. Does a reply publish confirm ACK prove the callback consumer received the reply?
23. Why does the lab responder publish the reply before ACKing the request?
24. If the responder crashes after publishing the reply but before ACKing the request, what happens?
25. If a requester times out and retries, why must it preserve `businessRequestId`?
26. Why should the new retry attempt use a new `correlationId`?
27. When is Direct Reply-To preferable to a real callback queue?
28. With Direct Reply-To, which ack mode must the requester use?
29. In AMQP 0-9-1 Direct Reply-To, on which channel must requests be published?
30. Why does Direct Reply-To not appear as a real queue in Management UI?
31. Does Direct Reply-To buffer replies if the requester disconnects?
32. Why is mandatory return insufficient to confirm requester presence under Direct Reply-To?
33. When is a durable reply queue needed?
34. How does Spring `RabbitTemplate.convertSendAndReceive` behave on timeout?
35. How do `RabbitTemplate` and `AsyncRabbitTemplate` differ in timeout return behavior?
36. What Spring configuration hook can observe late replies?
37. How does `@RabbitListener` returning a `String` use `replyTo`?
38. Why does Spring `AUTO` differ from AMQP no-ack?
39. Why can request TTL fail to cancel an active task?
40. When should RPC be replaced by an async `jobId`/status endpoint?
41. Why does ACKing a late reply on the callback queue not turn the caller call into success?
42. Which metrics help detect when responder p99 exceeds the reply deadline?
43. Why should `correlationId` never be a Prometheus label?
44. Does `Ready=0` on the request queue prove all RPC calls completed?
45. When is it actually acceptable to run `docker compose down -v`?

### 22.2. Official Documentation

- [RabbitMQ — RPC Tutorial, Java](https://www.rabbitmq.com/tutorials/tutorial-six-java)
- [RabbitMQ — Direct Reply-To](https://www.rabbitmq.com/docs/direct-reply-to)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Exchanges and Default Exchange](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Management HTTP API](https://www.rabbitmq.com/docs/http-api-reference)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — RabbitMQ CLI Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [RabbitMQ — Docker Images](https://hub.docker.com/_/rabbitmq)
- [RabbitMQ — AMQP Java Client API Javadoc](https://rabbitmq.github.io/rabbitmq-java-client/api/current/)
- [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html)
- [Spring AMQP — Listener and Reply Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring Boot — AMQP Messaging](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Apache Maven — Getting Started](https://maven.apache.org/guides/getting-started/)
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)

**Conclusion:** Reliable request–reply requires more than sending a request and waiting for a response. It requires exact `correlationId` matching, a finite deadline, a single terminal state, clear handling of late/duplicate/unknown replies, and business idempotency on retry. **Timeout is not cancellation; publisher confirm is not business receipt; Direct Reply-To is not a durable reply queue.**
