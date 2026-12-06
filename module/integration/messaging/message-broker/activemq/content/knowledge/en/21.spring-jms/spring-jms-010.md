# @SendTo, Request–Reply, and Propagating JMSCorrelationID

> **Chapter:** Spring JMS  
> **Scope:** Designing a request–reply call over Apache ActiveMQ Classic or ActiveMQ Artemis using `@JmsListener`, `@SendTo`, and `JmsTemplate`. This lesson focuses on **the reply destination (`JMSReplyTo`)**, **the correlation key (`JMSCorrelationID`)**, **how the requester awaits the right response**, timeouts, transactions, and failure modes. The lab uses **Spring Boot 3.3.5 / Spring JMS 6 / Java 17 / Jakarta JMS** connected to ActiveMQ Classic; these are illustrative API versions, **not recommendations for the latest release or production support**.

## 1. Problem: Send One Command, Wait for the Matching Response

A pricing service sends `CalculateQuote(orderId=O-42)` to queue `lab.rpc.requests`. Twenty replicas of the pricing service may handle requests while 100 requesters concurrently await results. When a worker finishes, it sends `QuoteReady` back to the destination specified by the requester.

In JMS, the broker does not automatically establish an **HTTP request/response** pair. These are two messages, typically traveling across **two destinations**:

```mermaid
sequenceDiagram
    participant A as Requester
    participant B as Broker
    participant W as @JmsListener worker
    A->>B: SEND request<br/>JMSReplyTo=reply destination<br/>JMSCorrelationID=req-42
    B->>W: Deliver request
    W->>W: Handle command
    W->>B: SEND reply<br/>JMSCorrelationID=req-42
    B-->>A: Deliver reply to JMSReplyTo
    A->>A: Verify correlation, decode result
```

Three common values:

| Attribute | Role | Who Sets / Reads It? |
|---|---|---|
| **`JMSReplyTo`** | `Destination` where the requester wants the response sent, either a shared queue or temporary queue | **Set by requester** on the request; chosen by worker/adapter as reply target |
| **`JMSCorrelationID`** | String/byte key matching **a reply to a logical request** | Requester sets by convention; **responder propagates/sets it back** per convention; requester matches on it |
| **`JMSMessageID`** | **Physical message** identifier managed by the JMS provider on send | Assigned by broker/provider; request and reply normally have **two different `JMSMessageID`s** |

**Key rule:** `JMSReplyTo` answers **"where should the response go?"**; `JMSCorrelationID` answers **"which request does this response belong to?"**. Never use the **response's** `JMSMessageID` as the request key, and never assume `@SendTo` performs correlation matching automatically.

### 1.1 Two Reply Destination Options

**Temporary reply destination:** each `JmsTemplate.sendAndReceive(...)` call typically creates a temporary queue on the connection, puts it into the request's `JMSReplyTo`, and waits there for the response. Because each request gets its own reply destination, no JMS selector is needed to separate responses for different concurrent requests.

**Shared reply queue:** the requester specifies a fixed queue, such as `lab.rpc.shared-replies`. Multiple requests/instances share one destination; consumers need **`JMSCorrelationID` plus a selector** or a dispatcher matching correlation IDs to waiting callers. This queue has an independent lifecycle and can hold late or orphaned replies.

| Criterion | Temporary Reply Queue | Shared Reply Queue |
|---|---|---|
| Separating requests | Each call has its own reply destination | Needs stable `JMSCorrelationID` and routing/selector rules |
| Coding simplicity | `JmsTemplate.sendAndReceive` | Manual request construction, selective consumer or dispatcher |
| Lifecycle | Tied to requester connection; unsuitable for receiving after requester dies | Queue can retain responses across restarts |
| Broker overhead | Creates/deletes temporary destinations and consumers per call | Avoids churn, but must manage pending requests, TTL, orphan replies |
| On timeout | Temporary reply destination may be deleted; late responses cannot reach the old requester | Late replies may linger in the shared queue |
| Multi-instance scaling | Easy for demos, but high concurrent RPC causes overhead | Needs proper selector/dispatcher, monitoring, and resource limits |

**Broker-based request–reply is still asynchronous messaging underneath.** Synchronous waiting reduces requester throughput, introduces timeouts, and holds connections longer. Do not replace HTTP/gRPC just because a broker is available when you need strict real-time RPC deadlines.

## 2. How Does `@SendTo` Work on a `@JmsListener`?

Spring Messaging's `@SendTo` declares a **default reply destination** when a listener method returns a value. For example:

```java
import org.springframework.jms.annotation.JmsListener;
import org.springframework.messaging.handler.annotation.SendTo;

@JmsListener(destination = "lab.rpc.requests")
@SendTo("lab.rpc.default-replies")
public String handle(String request) {
    return "result:" + request;
}
```

When the Spring JMS listener adapter receives a request:

1. Converts the JMS message into method arguments via converters/resolvers.
2. Invokes the method; a **non-`null` return value** is eligible to become a JMS reply.
3. Selects the reply destination: **`JMSReplyTo` on the request if present**; otherwise falls back to the destination in `@SendTo` (or the configured default reply destination).
4. Converts the return value to a JMS message and sends it to that destination, using the listener's configured session/transaction.

Therefore `@SendTo("lab.rpc.default-replies")` **does not force every reply into that queue**. If the requester passed `JMSReplyTo=temp-queue-123`, the adapter sends to **that temporary queue**. `@SendTo` is only a **fallback**. If the request omits `JMSReplyTo`, returning a value with `@SendTo` still has a valid target. If both are absent, the adapter may fail to resolve a reply destination and raise an error; error/redelivery behavior depends on the listener container.

### 2.1 Choosing the Right Annotations and Message Converter

- `@JmsListener`: `org.springframework.jms.annotation.JmsListener`.
- `@SendTo`: `org.springframework.messaging.handler.annotation.SendTo`, **not** a JMS API method.
- With Spring Boot 3 / Spring 6, the JMS API is **`jakarta.jms.*`**. Spring Boot 2 / Spring 5 uses `javax.jms.*`; never mix both namespaces in the same client/wiring.
- Returning `String` with the default converter normally creates a **JMS `TextMessage`**. For custom DTOs, configure a safe JSON/text converter; defaulting to `Serializable` objects can produce `ObjectMessage`, which should be avoided across untrusted boundaries.
- Returning `void` or `null` means no automatic reply message is sent. For multiple replies or streaming, build an explicit producer/adapter instead of trying to force a single return value into a stream.

### 2.2 Does Spring Automatically Propagate `JMSCorrelationID`?

**In Spring JMS listener adapter's automatic reply path**, the response is typically post-processed as follows:

1. If the request has **`JMSCorrelationID`**, copy **that same value** onto the response.
2. If the request **lacks `JMSCorrelationID`**, the adapter can use the **request's `JMSMessageID`** as the response's correlation ID per Spring's request–reply convention.

That is **Spring JMS adapter behavior**, **not a guarantee that the JMS provider copies headers when application code sends replies manually**. If you replace `@SendTo` with manual reply code or integrate with another framework, **explicitly verify and set correlation per contract**. Never rely on fallback to the request's `JMSMessageID` as a substitute for a **business request ID stable across retries**.

```text
Request:
  JMSMessageID      = ID:broker:101
  JMSCorrelationID  = req-e8f4
  JMSReplyTo        = temporary-queue-A

Automatic reply from listener:
  JMSMessageID      = ID:broker:102     (NEW physical ID)
  JMSCorrelationID  = req-e8f4          (used to match request)
  Destination       = temporary-queue-A
```

**Note:** `JMSMessageID` is assigned by the JMS provider according to its own format; the values above are illustrative, not guaranteed formatting across all brokers.

## 3. Flow A — Requester Using `JmsTemplate.sendAndReceive`

Spring `JmsTemplate` provides a synchronous method to send a request and await a reply. With a destination name and `MessageCreator`:

```java
Message reply = jmsTemplate.sendAndReceive(
        "lab.rpc.requests",
        session -> {
            TextMessage request = session.createTextMessage("quote:O-42");
            request.setJMSCorrelationID("req-123");
            return request;
        });
```

In this snippet `Message` and `TextMessage` come from **`jakarta.jms`** on Spring Boot 3. `JmsTemplate` prepares a temporary reply destination and sets `JMSReplyTo` on the request during `sendAndReceive`; the developer **does not manually assign a fixed reply queue**.

**Key points to remember:**

- Configure a finite **`receiveTimeout`**. Without a reasonable timeout, the caller can block indefinitely if the worker fails or the reply is lost. In `JmsTemplate`, a `null` response usually means timeout expired—**not proof the worker never processed it**.
- Even if the caller sets `JMSCorrelationID`, verify the response carries the expected value. With a dedicated temporary destination, a correlation selector is **usually unnecessary to separate replies**, yet **validating correlation remains valuable** to confirm the contract.
- Temporary queues depend on the client connection staying open. If the requester times out and closes its connection, the worker may finish processing yet **fail to deliver the reply to the deleted destination**.
- `sendAndReceive` only coordinates messaging; it **does not guarantee business exactly-once** when callers retry after timeouts.

```mermaid
sequenceDiagram
    participant R as Requester/JmsTemplate
    participant B as Broker
    participant W as @JmsListener + @SendTo
    R->>B: Create temporary reply queue T
    R->>B: SEND request (JMSReplyTo=T, correlation=C)
    B-->>W: Deliver request
    W->>W: Compute result
    W->>B: Reply to T (correlation=C)
    B-->>R: Receive reply from T
    R->>R: Match C and process result
    Note over R: Close consumer/temp destination when call ends
```

## 4. Lab: Spring Boot 3 + ActiveMQ Classic

This lab runs **one Spring Boot process** hosting both the listener and an initial request runner on startup. Putting both roles in one JVM is solely for hands-on practice; production splits them into separate services with **the exact same JMS contract**.

**Prerequisites:**

- JDK 17, Maven, an **ActiveMQ Classic broker** exposing OpenWire at `tcp://127.0.0.1:61616` with permission to create **temporary queues**.
- Spring Boot **3.3.5** (illustrative API milestone); Spring JMS 6 uses **`jakarta.jms`**. In a Boot 2 app, switch to matching `javax.jms` libraries/imports instead of copying this lab verbatim.
- Lab queues `lab.rpc.requests` and `lab.rpc.default-replies`; use only in a lab environment.

### 4.1 `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.3.5</version>
        <relativePath/>
    </parent>
    <groupId>lab</groupId>
    <artifactId>jms-reply-demo</artifactId>
    <version>0.0.1-SNAPSHOT</version>
    <properties>
        <java.version>17</java.version>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-activemq</artifactId>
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

Boot dependency management selects Spring JMS and the matching **Jakarta-compatible** Classic client. Do not add `javax.jms-api` or `javax`-based Classic clients to the same app. If using Artemis, swap the **starter**, client, and endpoint configuration to match your Artemis broker; the Jakarta JMS method syntax remains the same, yet do not expect a different provider client to speak OpenWire.

### 4.2 `application.yml`

Create `src/main/resources/application.yml`:

```yaml
spring:
  activemq:
    broker-url: tcp://127.0.0.1:61616
  jms:
    pub-sub-domain: false
```

The example assumes the lab broker is reachable from the host running the app. If authentication is enabled, set `spring.activemq.user`/`spring.activemq.password` via environment variables or secret management—never commit real credentials to the repository. Queues may need to be pre-created depending on broker security/destination policy.

### 4.3 Responder with `@JmsListener` and `@SendTo`

Create `src/main/java/lab/rpc/RpcResponder.java`:

```java
package lab.rpc;

import org.springframework.jms.annotation.JmsListener;
import org.springframework.messaging.handler.annotation.SendTo;
import org.springframework.stereotype.Component;

@Component
public class RpcResponder {
    @JmsListener(
            destination = "lab.rpc.requests",
            containerFactory = "jmsListenerContainerFactory")
    @SendTo("lab.rpc.default-replies")
    public String handle(String command) {
        if (!command.startsWith("quote:")) {
            throw new IllegalArgumentException("Unsupported request");
        }
        String orderId = command.substring("quote:".length());
        if (!orderId.matches("[A-Za-z0-9-]{1,64}")) {
            throw new IllegalArgumentException("Invalid orderId");
        }
        return "quote-ok:" + orderId;
    }
}
```

Returning `String` lets Spring's converter produce a `TextMessage`. `@SendTo` declares the default reply queue. When a request includes `JMSReplyTo` set by `JmsTemplate.sendAndReceive`, **that dynamic destination takes precedence**. For invalid commands, the handler throws an exception: no success reply is sent; whether the request is redelivered, routed to DLQ, or dropped depends on transaction and broker policy.

### 4.4 ApplicationRunner Performing Round-Trip and Verifying Correlation

Create `src/main/java/lab/rpc/RpcApplication.java`:

```java
package lab.rpc;

import java.util.UUID;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.Message;
import jakarta.jms.TextMessage;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.autoconfigure.jms.DefaultJmsListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.jms.annotation.EnableJms;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;
import org.springframework.jms.core.JmsTemplate;

@SpringBootApplication
@EnableJms
public class RpcApplication {
    public static void main(String[] args) {
        SpringApplication.run(RpcApplication.class, args);
    }

    @Bean
    DefaultJmsListenerContainerFactory jmsListenerContainerFactory(
            ConnectionFactory connectionFactory,
            DefaultJmsListenerContainerFactoryConfigurer configurer) {
        DefaultJmsListenerContainerFactory factory =
                new DefaultJmsListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setSessionTransacted(true);
        return factory;
    }

    @Bean
    ApplicationRunner requestOnce(JmsTemplate jmsTemplate) {
        return args -> {
            // Wait at most 5 seconds rather than forever if no response arrives.
            jmsTemplate.setReceiveTimeout(5_000L);

            String correlationId = "req-" + UUID.randomUUID();
            Message response = jmsTemplate.sendAndReceive(
                    "lab.rpc.requests",
                    session -> {
                        TextMessage request = session.createTextMessage(
                                "quote:O-42");
                        request.setJMSCorrelationID(correlationId);
                        // Do not manually set JMSReplyTo:
                        // sendAndReceive creates a temporary reply queue.
                        return request;
                    });

            if (response == null) {
                throw new IllegalStateException(
                        "Request timed out; business outcome is unknown");
            }
            if (!correlationId.equals(response.getJMSCorrelationID())) {
                throw new IllegalStateException(
                        "Unexpected JMSCorrelationID on response");
            }
            if (!(response instanceof TextMessage textResponse)) {
                throw new IllegalStateException(
                        "Expected TextMessage response");
            }
            System.out.println("CORRELATION VERIFIED: " + correlationId);
            System.out.println("REPLY: " + textResponse.getText());
        };
    }
}
```

Run from the project directory:

```bash
mvn clean package
mvn spring-boot:run
```

**Expected output** (with broker running and permissions valid):

```text
CORRELATION VERIFIED: req-<UUID>
REPLY: quote-ok:O-42
```

`<UUID>` above is an **output placeholder**, not a literal ID. `ApplicationRunner` sends one request at startup; because the app hosts a listener, it stays running after printing the result. Press Ctrl+C to stop the lab.

**Transaction boundary:** `factory.setSessionTransacted(true)` creates a local JMS transaction for the listener. In automatic reply handling, request consumption and reply sending executed by the listener adapter on that session can commit/roll back together via the container. That **does not turn** external database/HTTP calls into part of the JMS transaction. The requester's `JmsTemplate` has its own lifetime and session; receiving a matching reply does not imply the business effect happened only once.

**Timing note:** depending on the environment, the listener may finish starting slightly later or the broker may be slow. If the demo times out too soon, increase the timeout in the **lab**, and inspect queues, listener container logs, and temporary-destination permissions. Never treat a timeout as proof that the responder rolled back.

## 5. Flow B — Shared Reply Queue and JMS Selector by Correlation

Sometimes a fixed reply queue is required: polyglot clients, stateless workers, temporary-destination policy restrictions, or needing replies to survive requester restarts. In that case **you are responsible for correlation**.

### 5.1 Sending to a Shared Queue and Filtering the Matching Response

Example service calling **the same responder from Section 4** (keeping `@SendTo` fallback):

```java
package lab.rpc;

import java.util.UUID;
import jakarta.jms.Message;
import jakarta.jms.TextMessage;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.stereotype.Service;

@Service
public class SharedReplyGateway {
    private final JmsTemplate jmsTemplate;

    public SharedReplyGateway(JmsTemplate jmsTemplate) {
        this.jmsTemplate = jmsTemplate;
    }

    public String request(String command) throws Exception {
        String correlationId = "req-" + UUID.randomUUID();
        String replyQueue = "lab.rpc.shared-replies";

        jmsTemplate.send("lab.rpc.requests", session -> {
            TextMessage request = session.createTextMessage(command);
            request.setJMSCorrelationID(correlationId);
            request.setJMSReplyTo(session.createQueue(replyQueue));
            return request;
        });

        // Correlation ID is generated from UUID by code, not arbitrary input.
        String selector = "JMSCorrelationID = '" + correlationId + "'";
        Message response = jmsTemplate.receiveSelected(replyQueue, selector);

        if (response == null) {
            throw new IllegalStateException(
                    "Timed out waiting for correlation=" + correlationId);
        }
        if (!correlationId.equals(response.getJMSCorrelationID())) {
            throw new IllegalStateException("Mismatched response");
        }
        if (!(response instanceof TextMessage text)) {
            throw new IllegalStateException("Unexpected response type");
        }
        return text.getText();
    }
}
```

**To avoid infinite waits**, the `JmsTemplate` used by this service must have a finite `receiveTimeout` (configured at startup in the lab, or on a dedicated bean). In production apps, set timeout in shared dependency configuration rather than calling setters on a shared bean from concurrent requests.

Because `request.setJMSReplyTo(session.createQueue(replyQueue))` is set, the Spring JMS adapter **sends the response to `lab.rpc.shared-replies`**, not `lab.rpc.default-replies` from `@SendTo`. `JMSCorrelationID` is echoed from the request. The consumer uses a `JMS selector` to receive only messages matching the generated UUID correlation ID.

**About selectors:** any value interpolated into a JMS selector expression must be escaped/validated if derived from external input. This example intentionally constructs the ID from a UUID under application control, avoiding single-quote injection. In real systems, if an ID arrives from another system, enforce an allowlist format or escape properly before constructing selectors. Selectors filter messages—they are **not an authentication or access-control mechanism**.

### 5.2 Why Not Use an Unfiltered Consumer on a Shared Queue?

Suppose there are 2 requesters and 2 replies:

```text
Requester A: correlation=req-A, waiting on shared-replies
Requester B: correlation=req-B, waiting on shared-replies
Reply for B arrives before reply for A.
```

If A simply calls `receive("lab.rpc.shared-replies")`, the broker can hand **B's reply** to A. Checking correlation **after receiving** does not give the message back to B once ACKed. Use a **selector at consumer creation** or a **single dispatcher** that receives and routes by correlation ID to waiting promises/futures.

```mermaid
flowchart LR
    Q[("shared-replies")] --> A["Consumer A<br/>selector: correlation=req-A"]
    Q --> B["Consumer B<br/>selector: correlation=req-B"]
    A --> CA["Caller A"]
    B --> CB["Caller B"]
```

In the `receiveSelected` example, each call typically creates and closes a consumer, incurring broker overhead. Under high concurrency, a **long-lived reply listener** paired with a concurrent map `correlationId → pending future` scales better, provided you handle:

- Thread-safe registration **before** publishing the request so a fast reply never arrives before the map entry exists.
- Timeouts and future cancellation to prevent memory leaks.
- Late replies arriving after timeout or process restart (orphan replies).
- Bounding pending requests, reply TTL, and queue retention/DLQ.
- Multiple replicas: an in-JVM map does not work if replies can land on a different instance. Use per-instance partitioned reply queues, consistent routing, or a shared state/dispatcher per contract.

**Never use a shared reply queue expecting a selector on the reply's `JMSMessageID` to match the request's `JMSMessageID`**: the two messages have distinct physical IDs.

## 6. When Sending a Response Manually: Which Headers Must Be Set?

`@SendTo` works for simple request–reply: one message in, one return value out. When a handler sends a response **manually** via `JmsTemplate` or a JMS producer (e.g., after a workflow completes), never assume the framework copies `JMSReplyTo`/`JMSCorrelationID` for you.

JMS API snippet showing **one request and one reply on the same session**:

```java
// Applies when directly managing JMS Message/Session.
Destination replyTo = incomingRequest.getJMSReplyTo();
if (replyTo == null) {
    throw new IllegalArgumentException("Missing JMSReplyTo");
}

String correlation = incomingRequest.getJMSCorrelationID();
if (correlation == null || correlation.isBlank()) {
    // Follow a convention agreed upon with the requester.
    correlation = incomingRequest.getJMSMessageID();
}
if (correlation == null) {
    throw new IllegalStateException("No correlation identifier");
}

MessageProducer replyProducer = session.createProducer(replyTo);
try {
    TextMessage reply = session.createTextMessage("quote-ok:O-42");
    reply.setJMSCorrelationID(correlation);
    replyProducer.send(reply);
} finally {
    replyProducer.close();
}
```

Here `incomingRequest` and `session` come from the enclosing JMS handler; the snippet illustrates **choosing the reply destination and setting correlation**. It is **not** a complete Spring listener method. If the session is transacted, commit/rollback belongs to the session owner; if the framework/adapter is already configured to send an automatic reply, **never both return a value and send manually**, which would emit **two responses** for one request.

### 6.1 Two Common Integration Conventions

| Convention | Request | Reply | Pros / Cons |
|---|---|---|---|
| **Caller-generated Correlation ID** | Requester sets `JMSCorrelationID=C` before send | Responder sets `JMSCorrelationID=C` | Stable across retries if keeping the same business request ID; easy to map |
| **Message-ID correlation** | Requester reads `JMSMessageID=M` after send | Responder sets `JMSCorrelationID=M` | Relies on broker-assigned ID; harder to keep stable when resending requests |

Some adapters (including Spring JMS's automatic reply path) fall back to the second convention **when the request lacks a correlation ID**. That does not make the second convention mandatory across all providers/services. In polyglot/multi-broker systems, **document the convention explicitly in the integration contract and test with real messages**.

**Do not reuse a business `eventId` as a single attempt identifier without defining retry behavior:** when retrying the same logical event, keep the same business ID for deduplication while giving each **attempt** its own ID if needed to route replies. You can carry `businessRequestId` in the payload alongside an attempt-scoped `JMSCorrelationID`. Whichever split you choose for dedupe vs. retry routing, keep it consistent.

## 7. Timeouts, Duplicates, and Transactions: Request–Reply Is Not Exactly-Once

### 7.1 Three Failure Windows Worth Remembering

| Failure Point | What Requester Sees | What Broker / Responder May Have Done | Required Design |
|---|---|---|---|
| Before broker accepts request | Send/connection error | Request may not exist yet | Retry with backoff; handle unknown outcome |
| Broker delivered and worker **committed DB**, then reply was lost | Timeout | Business action may already be complete | Business request ID + idempotency; never retry as a brand-new business action |
| Responder sends reply after requester timed out and deleted temp queue | Timeout or missed reply | Worker finished; reply send may fail | Status query / reconciliation endpoint, deadlines, orphan/reply-failure monitoring |

```mermaid
sequenceDiagram
    participant R as Requester
    participant B as Broker
    participant W as Responder
    participant D as Database
    R->>B: SEND request id=E1
    B->>W: Deliver E1
    W->>D: COMMIT business work E1
    Note over R: Timeout, temporary reply queue closed
    W--xB: Late reply / invalid reply target
    R->>B: Retry E1
    B->>W: Deliver E1 again
    W->>D: Dedupe E1, skip repeating side effect
    W->>B: Reply with processed status
```

**Timeout does not cancel an already-sent request.** Seeing `null` or an exception from `sendAndReceive` is **insufficient** to conclude the DB never committed. Retries must carry a stable `businessRequestId`; the receiver saves a unique marker inside the same DB transaction as business changes and can reconstruct the response on duplicate deliveries.

### 7.2 Scope of the JMS Transaction

With `DefaultJmsListenerContainerFactory.setSessionTransacted(true)`, the Spring listener container uses a local JMS transaction to acknowledge the message after processing. A `@JmsListener` sending a reply via the adapter can participate in that same JMS session depending on provider/container implementation.

However:

- JMS transactions **do not automatically cover JDBC** or REST/HTTP calls. DB commit before JMS commit still leaves a duplicate window.
- Sending a reply through **a different `JmsTemplate`** may acquire a different connection/session and not share the incoming receive transaction.
- If the handler throws an exception, the container rolls back and the request may redeliver per policy; the requester may time out even while retries remain pending.
- If a reply is sent again after DB already committed, the requester must tolerate **duplicate replies** or replies arriving after completion.
- True broker+DB atomicity requires real XA/JTA with its operational and recovery overhead; never treat `@SendTo` as a distributed transaction shortcut.

**Pragmatic operational pattern:** make handlers idempotent by business request ID, persist the result durably, treat sending the response as retryable, and let callers query status if a response is lost.

### 7.3 Deadlines, TTL, and Retry Policy

Waiting 5 seconds on a request does not expire the message on the broker after 5 seconds. **Receive timeout** only caps how long the caller waits. To skip expired work, include an **expiration/deadline in the payload** and have the responder check it before executing.

When setting JMS message TTL, remember:

- TTL does not abort an already-running handler or roll back a database.
- Messages expiring before a worker receives them may be discarded or routed per expiry/DLQ policy.
- Replies on a shared queue can linger after callers are gone unless TTL/retention is configured.
- Distinguish **business deadline**, caller reply timeout, and broker TTL: three different clocks.

Avoid simultaneous retries with short fixed timeouts causing **retry storms**. Enforce concurrency caps, circuit breakers, and exponential backoff; log elapsed/timeout/retry metrics keyed by `businessRequestId`. Never log payloads containing tokens or sensitive data.

## 8. Common Pitfalls When Using `@SendTo`

| Symptom | Check First | Why It Happens |
|---|---|---|
| Listener returns `String` yet caller times out | `JMSReplyTo` on request, temp queue permissions, listener logs, and broker reply destination | Reply may go to the wrong target or fail to send |
| Reply appears on `lab.rpc.default-replies` while caller waits on temp queue | Caller actually used `convertAndSend` instead of `sendAndReceive` or omitted `JMSReplyTo` | `@SendTo` acts as fallback |
| Reply lacks expected `JMSCorrelationID` | Request headers, client API/adapter, and actual response path | Manual reply code omitted correlation copy, or used a different convention |
| Two concurrent callers receive each other's replies | Shared queue consumer lacks selector or dispatcher bug | Queues do not inherently bind responses to callers |
| App receives reply yet cast fails | Reply is `BytesMessage`/custom converter rather than `TextMessage` | Mismatched message converter/contract |
| Requester times out while business work ran | DB committed before reply reached caller | No shared transaction spanning wait time |
| Consumer processes twice on requester retry | Two physical messages for one logical event | Missing business idempotency |
| `@SendTo` method returns null or void | No return value to convert into a JMS reply | Must return a result or send manually |
| `No reply destination` or reply send failure | Request lacked `JMSReplyTo` and no default destination existed, or target invalid | Missing reply routing contract |
| Message stuck in DLQ/retries | Handler threw exception or reply send failed in transaction | Check redelivery policy, `sessionTransacted`, and DLQ |
| Exhausted temporary destinations / consumer resources | Excessive concurrent RPC creating/destroying connections and consumers | Reduce concurrency; consider reply dispatcher / shared queue |

### 8.1 No Reply Does Not Mean No ACK

A `void` `@JmsListener` can consume/ACK a request without sending any reply. Conversely, a handler returning a value whose reply send fails can cause **the entire JMS transaction** to roll back if the listener container is transacted. Exact outcomes depend on container, transaction boundaries, and failure point; measure **request dequeue, reply enqueue, redelivery, and DB commit** together rather than watching a single counter.

### 8.2 Security of the Reply Destination

`JMSReplyTo` is supplied by the requester. In multi-tenant systems or with untrusted clients:

- Restrict permissions to create temporary destinations, send/consume on reply queues, and read the primary request queue.
- Never accept an arbitrary reply destination from a user and send sensitive payloads there without verifying authorization.
- Never treat correlation ID as a secret or proof of identity; it is a **matching key** visible in headers and monitoring.
- Bound message sizes, lifetimes, outstanding requests, and reply queue retention.
- Broker TLS/credentials and per-destination ACLs remain mandatory even when using `@SendTo`.

## 9. Request–Reply Test Matrix

| ID | Setup | Verification |
|---|---|---|
| R1 | `sendAndReceive` with custom correlation ID, handler has `@SendTo` | Reply goes to temporary destination; `JMSCorrelationID` matches |
| R2 | Send request without `JMSReplyTo`, handler has `@SendTo` | Reply goes to the default reply queue |
| R3 | Send request with `JMSReplyTo=shared-replies` | Reply goes to shared queue, not `@SendTo` fallback |
| R4 | Two requests with different correlation IDs, replies arrive out of order | Selector/dispatcher matches each caller accurately |
| R5 | Reply handler returns `null` | No reply emitted; caller times out per config |
| R6 | Handler throws exception before returning | Observe rollback/redelivery/DLQ; no success response received |
| R7 | Caller times out before handler finishes | Work may still complete; test idempotent retry with same business ID |
| R8 | Requester disconnects after creating temp queue | Reply cannot be delivered / has no listener; inspect broker logs |
| R9 | Worker commits DB then crashes before sending reply | Retrying request must not duplicate side effects |
| R10 | Send response manually without setting correlation | Test catches mismatch; fix contract |
| R11 | Shared reply queue accumulates expired orphan replies | Verify queue TTL/retention and cleanup work |
| R12 | Classic vs. Artemis with identical Jakarta JMS code | Verify starter/client/acceptor/authorization and re-run tests |

During testing, use **isolated lab queues**, and log request ID, correlation ID, request JMSMessageID, response JMSMessageID, `JMSReplyTo`, timestamps, and transaction outcomes. Do not judge correctness from log line order across processes if clocks are unsynchronized. A PASS must verify **right destination, right correlation, right business outcome**—not merely seeing a "REPLY" line.

## 10. When to Use `@SendTo` and When Not To

| Need | Suitable Approach | Trade-Offs to Accept |
|---|---|---|
| Demo or low-traffic RPC where caller waits synchronously | `JmsTemplate.sendAndReceive` + value-returning `@JmsListener` + `@SendTo` fallback | Temporary destination per call, finite timeout |
| Fixed reply routing across multiple systems | Shared reply queue + `JMSCorrelationID` + selector/dispatcher | Must handle orphan replies, concurrency, routing |
| Handler returns one result after brief processing | `@SendTo` + return value | Returning `null` or throwing produces no success reply |
| Handler runs multi-minute/hour workflows | Command + event/status queue, durable correlation or status query | Never block request threads for extended periods |
| Financial / points / payment side effects | Request–reply + idempotency/DB transaction | Must handle late or duplicate replies safely |
| Multi-broker, polyglot, multi-protocol | Explicit reply destination/correlation contract + protocol adapters | Never assume all providers echo correlation like Spring |
| Structured error responses rather than timeouts | Return standardized reply payload carrying status/error codes | Distinguish business rejections from infrastructure exceptions |

### Self-Check Questions

1. Does `@SendTo("fallback")` always force responses into `fallback` when the requester already set `JMSReplyTo`?
2. Why does the response's `JMSMessageID` differ from the request's `JMSMessageID`? Which attribute correlates them?
3. With `sendAndReceive` using a temporary queue, is a per-request selector on a shared queue needed? Why should you still verify correlation?
4. If a caller only uses `jmsTemplate.convertAndSend` without setting `JMSReplyTo`, where does a `@SendTo` listener send the response?
5. What risk arises if two instances both call `receive("shared-replies")` without a selector, even if each checks correlation after receiving?
6. A handler committed to the database, yet the reply timed out. Why isn't it safe for the requester to retry with a brand-new business ID?
7. Does a JMS transaction on the listener automatically include a PostgreSQL transaction in the same commit?
8. Explain the difference between caller receive timeout, JMS message TTL, and business deadline.
9. If Spring's JMS adapter is replaced with raw `MessageProducer` code, which headers must you manage manually to preserve reply routing?
10. Why is `JMSCorrelationID` not an authentication mechanism and never safe to use as tenant authorization?

### Acceptance Checklist

- [ ] Caller and responder follow the **same `JMSCorrelationID` convention**, tested for both echo and mismatch.
- [ ] Requests include `JMSReplyTo` for dynamic replies; `@SendTo` is treated purely as fallback.
- [ ] `JmsTemplate` has a finite receive timeout, with timeout handling and unknown-outcome awareness.
- [ ] Shared reply queues use safe selectors or dispatchers under concurrency.
- [ ] Late replies, orphan replies, duplicate replies, and requester restarts are all handled.
- [ ] Handlers enforce a separate business ID / idempotency key rather than using `JMSMessageID` as a unique business key.
- [ ] Return types and message converters are aligned, avoiding accidental untrusted `ObjectMessage`.
- [ ] JMS and DB transaction boundaries are separated; retry/redelivery/DLQ and reply-send failures are tested.
- [ ] Reply destinations, temporary queues, and shared reply queues are protected by ACLs/TLS/quotas.
- [ ] Smoke tests ran against the **exact Classic or Artemis client/version**, without inferring compatibility from Jakarta JMS API alone.

**Conclusion:** `@SendTo` in Spring JMS specifies a **default reply destination** for value-returning `@JmsListener` methods; `JMSReplyTo` on the request, if present, takes **priority as the dynamic destination**. `JMSCorrelationID` matches responses to requests, whereas `JMSMessageID` identifies each physical message. `JmsTemplate.sendAndReceive` simplifies the temporary reply-queue pattern; shared queues require selectors/dispatchers and orphan-reply management. Finally, **receiving a reply with matching correlation does not mean business side effects occurred exactly once**: timeouts, retries, and crashes still demand stable business IDs, idempotency, and clear transaction boundaries.
