# Detecting Slow Consumers, Rate Limiting, and Protecting Downstream Systems

## 1. A Slow Consumer Is a Symptom; Downstream Overload May Be the Cause

Suppose **Order Service** sends **OrderPaid** events to queue **orders.paid**, while the **Inventory Worker** consumer must call an inventory-reservation API before ACKing JMS. During peak hours, Order Service emits **120 messages/second**, whereas the Inventory API is safe up to **60 requests/second**. If workers blindly raise concurrency and call the API unboundedly, the system can suffer **HTTP 429s, timeouts, connection-pool exhaustion, or cascading failures**.

The right response is not always forcing consumers to run as fast as possible. You need to **measure rates, backlog, and message age**, then **cap throughput and in-flight concurrency** to match real downstream capacity. Controlled backlog growth is sometimes far safer than pushing overload onto a critical database or API.

~~~mermaid
flowchart LR
    P["Producer<br/>120 messages/s"] --> Q[("Artemis queue<br/>orders.paid")]
    Q --> C["JMS consumer<br/>bounded concurrency"]
    C --> L["Rate limiter<br/>global/per-instance"]
    L --> H["Inventory API<br/>60 requests/s"]
    H --> DB[("Inventory database")]
    H -->|2xx| A["Commit JMS<br/>after safe processing"]
    H -->|429, 503, timeout| R["Rollback + delayed retry<br/>or pause intake"]
    R --> Q
    Q --> M["Metrics<br/>backlog, age, in-flight"]
    H --> M
~~~

This lesson belongs to the **Flow Control** chapter in module **`INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ`**. Its focus is **detecting slow consumers**, **rate-limiting processing**, and **protecting downstream systems** when integrating via JMS with **ActiveMQ Classic** or **Artemis**. Concepts such as ACK, DLQ, and queues are mentioned only where they directly impact flow control.

### Three Control Loops to View Separately

| Control Loop | What Does It Limit? | Examples |
| --- | --- | --- |
| Broker → consumer | Bytes/messages dispatched yet unfinished; prefetch/client buffers | Artemis `consumerWindowSize`, Classic queue prefetch |
| Consumer → downstream | Requests/second, concurrent requests, and timeouts | 20 requests/s per instance, at most one active HTTP request |
| Producer → broker | Ability to admit more data when queue/backlog pressures resources | Artemis `address-full-policy`, Classic producer flow control |

Bounding one loop **does not automatically protect the other two**. For instance, lowering prefetch does not guarantee the Inventory API receives only 60 requests/s if 20 consumer replicas run concurrently.

## 2. Identifying Slow Consumers via Rates and Progress, Not Just Queue Size

Notation over an observation interval:

- **λ (lambda)**: rate of messages **enqueued/routed into the queue** (messages/s).
- **μ (mu)**: rate of messages **ACKed/completed** by the consumer group (messages/s).
- **B**: pending messages or backlog needing processing per metric definition.
- **I**: messages dispatched yet unACKed (**in-flight/delivering**).
- **W**: age of the oldest unprocessed message, or **end-to-end lag**.
- **C**: number of connected consumers.

When rates are fairly steady and TTL, purges, or DLQs do not alter counts:

\[
\Delta B \approx (\lambda - \mu) \times \Delta t
\]

Example with **λ = 120 msg/s**, **μ = 60 msg/s**:

~~~text
Backlog grows by nearly 60 messages/s.
After 60 seconds: grows by nearly 3,600 messages.
After 10 minutes: grows by nearly 36,000 messages.
~~~

A consumer handling **20 msg/s** is not slow if the queue receives only **5 msg/s**. Conversely, **100 msg/s** is still insufficient if ingress is **300 msg/s**. Diagnosis must compare **demand against capacity**.

If the backlog reaches **36,000 messages**, post-peak ingress drops to **40 msg/s**, and consumers sustain **100 msg/s**, the net drain rate is **60 msg/s**:

\[
T_{\text{drain}} \approx \frac{36000}{100 - 40}=600\text{ seconds}
\]

This formula is only an approximation: throughput, retries, TTL, message sizes, and downstream load vary over time. Specifically, when **μ ≤ λ**, the backlog **cannot drain on its own** while conditions remain unchanged.

### Do Not Confuse the Counters

| Signal | Safe to Conclude | Cannot Conclude Alone |
| --- | --- | --- |
| Queue message count/pending | How many messages remain unfinished per metric definition | Whether consumers are executing business logic properly |
| Delivering/in-flight | How many messages the broker delivered without ACKs | Whether all have reached handlers or are running HTTP calls |
| Enqueue rate | Rate at which producers generate work | Whether every job requires a downstream call |
| ACK/dequeue rate | Rate the broker sees messages completed | Whether side effects succeeded if consumers ACK prematurely |
| Consumer count | How many consumers are connected | Whether every consumer is actually making progress |
| Oldest message age | Latency of the oldest waiting item | That all messages experience the same delay |
| JMS redelivery count | Messages redelivered per policy | That downstream is definitely the fault source |
| HTTP latency, 429/5xx, pool saturation | Downstream shows overload signs | That the broker automatically throttles correspondingly |

On **Artemis**, read metrics from the web console/management, JMX, or broker exporter: **`message count`, `delivering count`, `consumer count`, `messages added`, `messages acknowledged`, `scheduled count`, `expired/DLQ`** per the fields exposed by your broker version. On **ActiveMQ Classic**, counters like **`QueueSize`, `InFlightCount`, `EnqueueCount`, `DequeueCount`, `ConsumerCount`** via JMX/web console have roughly analogous meanings, yet their names and counting scopes differ. Never combine the two metric sets directly without verifying definitions.

### Combining Warning Signals

A much more reliable composite signal is:

~~~text
Queue has significant backlog
AND oldest age rises continuously for 5 minutes
AND ACK rate < enqueue rate over the same window
AND consumer count > 0
~~~

Then classify the root cause: **slow downstream** (HTTP latency/429s rising), **hung consumer** (in-flight stays high with zero handler progress), **poison message** (repeated redelivery on the same `eventId`), or **raw capacity simply below demand**. If the queue is empty, a low ACK rate is not a slow-consumer symptom.

## 3. Distinguishing Bottleneck Types So You Do Not Treat the Wrong Disease

| Observed Pattern | Common Cause | Priority Mitigation |
| --- | --- | --- |
| Backlog grows, HTTP 429s rise | Pushing traffic past downstream quota | Lower rate limit and concurrency; honor `Retry-After` if provided |
| Backlog grows, HTTP p99 rises, connection pool exhausted | Slow downstream or lock contention | Reduce in-flight work, enforce timeouts, bulkheads, circuit breakers |
| Backlog grows, consumer count = 0 | No consumers running or connection failures | Restore consumers, credentials, or deployment |
| High delivering count yet ACK rate near 0 | Prefetch too large or handler stuck | Lower prefetch/window, inspect thread dumps and timeouts |
| One exact `eventId` rolls back repeatedly | Poison message or malformed data | Bounded retries, DLQ/quarantine; do not merely add replicas |
| Broker paging/disk grows rapidly | Producers outpace consumption long-term | Capacity plan, address policy, producer admission control |
| Consumer CPU 100%, downstream idle | Parsing/serialization/compute is bottleneck | Profile, optimize code, scale workers carefully |
| ACK rate steady at quota and downstream healthy | Rate limiter is protecting downstream properly | Evaluate backlog age and SLA before raising limits |

**"Slow consumer"** is an operational label, not necessarily a bug. A consumer deliberately throttled to **10 msg/s** to respect a downstream quota is **working by design**; the alert should fire when backlog breaches SLA, not merely because speed looks low.

### Average Rates Mask Microbursts

A downstream able to sustain **60 requests/s on average** can still collapse under a 500-request burst within a few milliseconds. Thus you need at least two controls:

- **Rate limit**: maximum calls **started** per time unit, with an explicit burst size.
- **Concurrency limit**: maximum simultaneous **in-flight** tasks/requests.

For instance, an API with p99 latency **400 ms** and quota **60 req/s**. By Little's Law, average concurrency at p99 as a conservative reference is roughly **60 × 0.4 = 24**, though p99 must not be treated as a true mean. Size your **bulkhead** from pool/DB capacity, load tests, and real headroom—for example, **at most 12 concurrent requests** when the target system needs strict protection.

## 4. Artemis: Slow-Consumer Alerts and Prefetch Limits Are Two Separate Things

Artemis provides **slow-consumer** options in **`address-settings`** to evaluate consumption speed and apply policies such as notifications or consumer actions where supported by your version.

Example **`broker.xml`** snippet inside existing **`address-settings`**:

~~~xml
<address-setting match="orders.paid">
    <slow-consumer-threshold>10</slow-consumer-threshold>
    <slow-consumer-check-period>10</slow-consumer-check-period>
    <slow-consumer-policy>NOTIFY</slow-consumer-policy>
</address-setting>
~~~

This is a **config snippet**, not a complete `broker.xml`. In Artemis versions supporting these properties, **`slow-consumer-threshold`** sets the consumption rate threshold (messages/s), **`slow-consumer-check-period`** is the check interval in seconds, and **`NOTIFY`** emits a management event/warning instead of forcibly disconnecting consumers. Always verify the XML schema and exact descriptions for your running release before applying.

**The 10 msg/s threshold cannot be read mechanically:** if only 2 msg/s arrive at the queue, a completely healthy consumer still cannot ACK 10 msg/s. Therefore combine **existing backlog, message age, and downstream capacity** rather than alerting from a single static threshold alone.

Some versions support **`KILL`**-style policies to disconnect slow consumers. This is a drastic measure: unACKed messages get redelivered, load shifts to other replicas, potentially creating reconnect loops. **Start with `NOTIFY`**, measure and isolate the issue before enabling automatic client kills; `KILL` never speeds up a slow downstream.

### Consumer Window: Reducing Pre-Buffered Messages on the Client

In the Artemis JMS client, **`consumerWindowSize`** is a **byte-based** limit on client-side consumer buffering/flow control, **not requests/second**. For example:

~~~java
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

// Window = 0: restricts client-side consumer buffering/prefetch,
// so broker delivers messages on demand.
factory.setConsumerWindowSize(0);
~~~

Lowering the window prevents the broker from pre-delivering a large batch of waiting messages to a client when downstream is slow. In return, throughput and latency can dip due to extra broker–client round trips. Never set **`-1`** (unbounded provider buffer) for consumers with tight memory or frequently slow downstreams.

**Window=0 is not a rate limiter.** With ten consumers receiving and ACKing rapidly, total requests/s can still exceed the Inventory API quota. You must enforce limits at the application layer, as demonstrated in Section 7.

### Queue Management Does Not Enforce Business Rate Limiting

Artemis scheduled/delivering/ACK metrics help detect backlogs. They do not know whether an Inventory API 429 is transient or whether the worker should pause reading from the queue. The application itself must **classify HTTP responses**, **throttle**, manage **JMS transactions**, and open **circuit breakers** when downstream degrades.

## 5. Classic: Message-Count Prefetch and Slow-Consumer Strategies

**ActiveMQ Classic** uses a different prefetch mechanism than Artemis. With Classic JMS client 5.x, you can lower **`queuePrefetch`** (measured in **message count**, not bytes):

~~~java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.ActiveMQPrefetchPolicy;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
ActiveMQPrefetchPolicy prefetch = factory.getPrefetchPolicy();
prefetch.setQueuePrefetch(1);
~~~

A value of **`1`** minimizes unprocessed messages held on the client, helping when processing is slow and work must balance across workers, though it can lower throughput due to more round trips. Measure before and after changing; never leave a large default prefetch with handlers taking multiple seconds without checking in-flight levels.

Classic also provides **slow consumer strategies** on destination policies (such as **`AbortSlowConsumerStrategy`** in supported releases). Configure and test this separately on Classic brokers; it is **not** Artemis's **`slow-consumer-threshold`/`slow-consumer-policy`** pair. An auto-abort strategy can trigger redelivery and churn, so enable it only under control with progress charts, root-cause clarity, and a rollback plan.

Classic **`producer flow control`** is a separate topic: it blocks producers when the broker runs out of allocatable resources. Do not confuse broker-side producer throttling with limiting consumer HTTP requests/s.

### Parameter Lookup Table to Avoid Mixing Up the Two Brokers

| Purpose | Artemis | Classic |
| --- | --- | --- |
| Reduce client-side consumer message buffer | **`consumerWindowSize`**, typically in bytes | **`queuePrefetch`**, counted in messages |
| Detect slow consumers | **`slow-consumer-\*`** on `address-settings` when release supports | Slow consumer strategy / destination policy |
| Protect API/DB rate | **Application rate limiter + bounded concurrency** | **Application rate limiter + bounded concurrency** |
| Pressure producers when address/store is full | **`max-size-bytes`/`address-full-policy`** | **`producerFlowControl`/`systemUsage`** |
| Handle failing messages | Broker redelivery/DLQ policy | `RedeliveryPolicy` / Dead Letter Strategy |
| Assess health | Queue/consumer/delivering/ACK + downstream metrics | JMX queue/in-flight/enqueue/dequeue + downstream metrics |

Never copy one broker's config directly into the other. Choose the matching Artemis Jakarta client or Classic `javax` client for your version and namespace.

## 6. Designing Rate Limiters Around Real Downstream Quotas

A **60 HTTP requests/second** ceiling does not automatically enforce itself across JMS consumers. The application must actively budget it.

If you run **6 replicas** of Inventory Worker and want **20% headroom** for other callers:

~~~text
Downstream quota = 60 requests/s
Budget for JMS workers = 60 × 0.8 = 48 requests/s
6 replicas × 8 requests/s = 48 requests/s
~~~

This is a **preliminary average-based cap**. If replicas autoscale from 6 to 10, a local **8 req/s/replica** cap produces **80 req/s**, breaching the quota. Therefore know whether your system needs a **local quota** or a **cluster-global quota**.

| Limiting Model | Implementation | When Appropriate | Risk |
| --- | --- | --- | --- |
| Per-instance fixed rate | Pacer or token bucket inside each JVM | Fixed replica count, ample quota headroom | Autoscaling multiplies total rate |
| Dynamic per-instance quota | Controller divides quota by healthy replica count | Autoscaling clusters with dynamic config | Unsynchronized replica changes can briefly overshoot quota |
| Cluster-global token bucket | Shared Redis/gateway/service issues permits | Target API has a strict cluster-wide quota | Rate-limiter store can become a bottleneck |
| Downstream admission control | Target API returns **429/503** with `Retry-After` | Essential last line of defense | Consumers still must back off; 429 is not success |

**Never substitute `JMSPriority`, prefetch, or `address-full-policy` for HTTP rate limiting.** Those regulate entirely different pipeline stages.

### Rate Limit vs. Concurrency Limit

- **Rate limit**: maximum calls **initiated** per time window.
- **Concurrency limit**: maximum calls **in-flight** at any instant.
- **Timeout**: maximum wait time accepted for an HTTP/DB operation.
- **Circuit breaker**: pauses API calls when error rate/latency exceeds a window threshold.
- **Retry budget**: caps retry attempts and cost to prevent retry storms.

A client rate-limited to **20 req/s** with a **120-second** request timeout can still pile up hundreds of in-flight requests if concurrency is unbounded. Conversely, capping concurrency at 5 when each HTTP call takes 20 ms still generates **250 req/s**, exceeding quota.

### Acquire Permits Before Receiving Messages Whenever Possible

For synchronous JMS consumers:

~~~text
wait for permit + capacity
    ↓
receive message
    ↓
call downstream with timeout and idempotency key
    ↓
DB/API confirms success
    ↓
commit JMS (ACK)
~~~

Prefer **waiting for a permit before `receive()`** instead of receiving and holding unACKed messages inside the JVM for a long time. Still, remember Artemis buffers client-side per **`consumerWindowSize`** and Classic uses prefetch; even before calling `receive`, messages can already sit on the client. Lowering window/prefetch shrinks unintended in-flight exposure.

With an asynchronous **`MessageListener`**, the broker can dispatch up to prefetch while the app waits for slots. Never feed listener callbacks into an **unbounded `ExecutorService` queue**; use a **bounded executor/semaphore** and pause intake before memory fills.

## 7. Artemis Java/JMS: Protecting an HTTP API with a Pacer, Timeouts, and Transactions

This lab uses **Jakarta Messaging** with Artemis. Each instance runs **one synchronous consumer**, giving at most **one in-flight HTTP request**. A pacer limits each instance to **8 initiated requests/second**; across 6 replicas, the theoretical total budget is **48 requests/s** before retries and other callers.

The consumer reads from queue **`orders.paid`**, extracts **`eventId`** and the **`TextMessage` body**, sends an HTTP POST to the Inventory API with an **`Idempotency-Key`** header, and **commits JMS only after the API confirms 2xx**. On 429/5xx/timeouts, the consumer rolls back so the broker redelivers per policy, and sleeps for a brief cooldown before continuing.

### 7.1. Configuration Prerequisites

- Artemis broker with **ANYCAST queue `orders.paid`** created and consume permissions granted (or auto-create enabled in lab).
- Inventory API at **`INVENTORY_URL`**, accepting JSON POSTs and **implementing idempotency on `Idempotency-Key`**. The API must return 2xx **only when the operation is durably persisted** or a duplicate ID has already completed.
- JDK 17+, Maven, and an Artemis Jakarta client dependency matching your broker. Reference version **`2.42.0`** should be pinned to match your real deployment.
- Test against a lab broker and endpoint—never point at a production API, because the experiment intentionally triggers timeouts and rollbacks.

Minimal POM:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab.messaging</groupId>
    <artifactId>artemis-guarded-consumer</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>2.42.0</version>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.3.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

### 7.2. Program `GuardedInventoryConsumer.java`

~~~java
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSRuntimeException;
import jakarta.jms.Message;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.TimeUnit;

public final class GuardedInventoryConsumer {
    private static final int MAX_REQUESTS_PER_SECOND = 8;

    public static void main(String[] args) throws Exception {
        String brokerUrl = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String brokerUser = Objects.requireNonNull(
                System.getenv("BROKER_USER"), "Missing BROKER_USER");
        String brokerPassword = Objects.requireNonNull(
                System.getenv("BROKER_PASSWORD"),
                "Missing BROKER_PASSWORD");
        URI inventoryUrl = URI.create(Objects.requireNonNull(
                System.getenv("INVENTORY_URL"), "Missing INVENTORY_URL"));

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);

        // Reduce client-side pre-buffered messages when downstream is slow.
        factory.setConsumerWindowSize(0);

        HttpClient http = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();
        Pacer pacer = new Pacer(MAX_REQUESTS_PER_SECOND);

        try (JMSContext jms = factory.createContext(
                brokerUser, brokerPassword,
                JMSContext.SESSION_TRANSACTED)) {

            JMSConsumer consumer =
                    jms.createConsumer(jms.createQueue("orders.paid"));

            while (!Thread.currentThread().isInterrupted()) {
                // Wait for slot BEFORE receive: avoid holding many unacked messages.
                pacer.awaitSlot();

                Message message;
                try {
                    message = consumer.receive(1000L);
                } catch (JMSRuntimeException connectionFailure) {
                    System.err.println("JMS receive failed; reconnect: "
                            + connectionFailure.getMessage());
                    break;
                }

                if (message == null) {
                    continue;
                }

                try {
                    if (!(message instanceof TextMessage)) {
                        throw new IllegalArgumentException(
                                "Expected TextMessage");
                    }

                    String eventId = message.getStringProperty("eventId");
                    if (eventId == null || eventId.isBlank()) {
                        throw new IllegalArgumentException(
                                "Missing eventId");
                    }
                    String json = ((TextMessage) message).getText();

                    HttpRequest request = HttpRequest.newBuilder(inventoryUrl)
                            .timeout(Duration.ofSeconds(5))
                            .header("Content-Type", "application/json")
                            .header("Idempotency-Key", eventId)
                            .POST(HttpRequest.BodyPublishers.ofString(json))
                            .build();

                    HttpResponse<Void> response = http.send(
                            request, HttpResponse.BodyHandlers.discarding());

                    int code = response.statusCode();
                    if (code >= 200 && code < 300) {
                        // API contract: 2xx means durable side effect.
                        jms.commit();
                        System.out.println("ACK eventId=" + eventId);
                    } else {
                        System.err.println("Downstream HTTP " + code
                                + " eventId=" + eventId);
                        jms.rollback();  // Never ACK an error as success.

                        // Cooldown before receiving another message.
                        // Retry-After should be parsed/enforced per contract.
                        TimeUnit.MILLISECONDS.sleep(
                                code == 429 ? 2_000L : 1_000L);
                    }
                } catch (JMSRuntimeException jmsFailure) {
                    // Including errors during JMS commit: ACK outcome may be UNKNOWN.
                    System.err.println("JMS transaction uncertain: "
                            + jmsFailure.getMessage());
                    break; // Close context; recreate session in supervisor layer.
                } catch (IOException downstreamFailure) {
                    System.err.println("HTTP I/O: "
                            + downstreamFailure.getMessage());
                    try {
                        jms.rollback();
                    } catch (JMSRuntimeException rollbackFailure) {
                        break;
                    }
                    TimeUnit.MILLISECONDS.sleep(1_000L);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    try {
                        jms.rollback();
                    } catch (JMSRuntimeException ignored) {
                        // Failing session will close; message may be redelivered.
                    }
                    break;
                } catch (Exception invalidMessage) {
                    // Invalid payload or property: do not silently ACK.
                    System.err.println("Invalid message: "
                            + invalidMessage.getMessage());
                    try {
                        jms.rollback();
                    } catch (JMSRuntimeException rollbackFailure) {
                        break;
                    }
                    TimeUnit.MILLISECONDS.sleep(1_000L);
                    // Needs max-delivery-attempts + DLQ for permanent failures.
                }
            }
        }
    }

    // Burst-free single-JVM pacer using a monotonic clock.
    // Not a shared limiter across replicas.
    private static final class Pacer {
        private final long intervalNanos;
        private long nextNanos = System.nanoTime();

        Pacer(int requestsPerSecond) {
            if (requestsPerSecond <= 0) {
                throw new IllegalArgumentException("requestsPerSecond");
            }
            intervalNanos =
                    1_000_000_000L / requestsPerSecond;
        }

        void awaitSlot() throws InterruptedException {
            long now = System.nanoTime();
            long waitNanos = nextNanos - now;
            if (waitNanos > 0) {
                TimeUnit.NANOSECONDS.sleep(waitNanos);
            }
            nextNanos = Math.max(System.nanoTime(), nextNanos)
                    + intervalNanos;
        }
    }
}
~~~

**Scope of This Example:**

- Each JVM runs **one synchronous consumer**, giving **maximum HTTP concurrency of 1** per JVM. Across multiple JVMs, total concurrency equals the total number of consumers calling the API.
- The **Pacer** caps starts at roughly **8 per second per instance**, with no burst bucket. Actual rate can be lower when HTTP calls are slow. It does not enforce a cluster-global quota.
- **`consumerWindowSize=0`** limits broker pre-buffering only; it does not limit HTTP requests/s.
- The API must honor a stable **`Idempotency-Key`**. If the API completes processing yet the HTTP response drops, the consumer rolls back and the message can be redelivered; the API must return an idempotent result instead of applying the effect twice.
- A failed JMS commit can have an **UNKNOWN outcome**, so rollback is not guaranteed. Recreate the JMS session, and let `eventId` keep redeliveries safe.
- **HTTP 4xx** from bad payloads requires **quarantine or bounded retry/DLQ**, not infinite hot rollbacks. The demo rolls back and sleeps to avoid false ACKs, while DLQ policy lives on the broker.
- When downstream returns **429** with **`Retry-After`**, production code must parse it per contract (either delay seconds or HTTP-date) and adapt rates/cooldowns instead of hardcoding two seconds.
- HTTP 2xx implies completion only if **the downstream contract guarantees durable side effects**. For APIs returning **202 Accepted** for async background work, use callbacks/tracking or a dedicated outbox; never assume 202 means final completion.
- This snippet does **not** implement distributed rate limiting, dynamic rate adaptation, circuit breaking, or cluster-wide graceful drain. Those are next-stage operational layers, not something a single `while` loop replaces.

### 7.3. Running in a Test Environment

~~~powershell
$env:BROKER_URL = "tcp://127.0.0.1:61617"
$env:BROKER_USER = "artemis_app"
$env:BROKER_PASSWORD = "<your-artemis-password>"
$env:INVENTORY_URL = "http://127.0.0.1:8088/reservations"

mvn -q compile exec:java "-Dexec.mainClass=GuardedInventoryConsumer"
~~~

**`INVENTORY_URL` must point to a lab API you control**; the example URL does not mean a service is already listening on port 8088. If Artemis publishes on 61616 or Java runs inside the same Docker network, update `BROKER_URL` accordingly. Passwords shown are placeholders; never commit real secrets to repositories or logs. Docker Compose `.env` files are not automatically loaded into Maven's PowerShell environment.

### 7.4. Slow HTTP and 429 Experiments

Configure the lab API in several modes using your team's mock server:

| Mock API Mode | Behavior | JMS / HTTP Result to Observe |
| --- | --- | --- |
| Healthy | Returns 200 after ~50 ms | Messages commit; API requests/s stay within per-instance limit |
| Slow | Returns 200 after 600–900 ms | JVM HTTP in-flight stays 1; ACK rate drops, backlog/age may grow |
| Overloaded | Returns 429 past quota with `Retry-After` | Consumer rolls back, no false ACK; broker redelivers after cooldown |
| Transient failure | Returns 503 a few times then 200 | No lost events; message redelivered and succeeds after recovery |
| Accepted async | Returns 202 before applying business logic | Must redefine processing contract; never use the snippet above as-is to ACK |

If the mock API lacks idempotency, **do not** test with data causing real side effects: a dropped HTTP response can apply the action twice on JMS redelivery.

## 8. When Downstream Overloads: Cooldown, Backoff, and Circuit Breakers

**HTTP 429 Too Many Requests** signals downstream does not want current load. **503 Service Unavailable**, timeouts, or connection-pool exhaustion signal degraded capacity. Consumers must cut **new request volume** rather than just retrying messages faster.

~~~mermaid
stateDiagram-v2
    [*] --> NORMAL
    NORMAL --> THROTTLED: HTTP 429 or rising latency
    THROTTLED --> NORMAL: stabilizes again
    NORMAL --> OPEN: excessive 5xx/timeouts
    THROTTLED --> OPEN: downstream continues failing
    OPEN --> HALF_OPEN: cooldown expires
    HALF_OPEN --> NORMAL: probe succeeds
    HALF_OPEN --> OPEN: probe fails
~~~

- **NORMAL:** acquire permit and slot before receiving; commit JMS after downstream success.
- **THROTTLED:** lower rate, wait `Retry-After`/cooldown with jitter, do not open more concurrency. Roll back a 429'd message so the broker delays redelivery.
- **OPEN:** stop pulling **new work** from the queue temporarily, stop hammering the API, and avoid holding unbounded unACKed messages in RAM.
- **HALF_OPEN:** allow only a few probe requests with short timeouts, gradually ramping quota back up if healthy.

An illustrative **AIMD**-style adjustment rule:

~~~text
Initial global rate = 40 requests/s
If 429 exceeds threshold:
    rate = max(5, floor(rate * 0.5))
    cooldown = Retry-After + jitter
If 60 seconds without 429 and p95 is stable:
    rate = min(target, rate + 2 requests/s)
If continuous 5xx/timeouts:
    circuit OPEN, pause new receives
~~~

These numbers are examples only. When an API has a **cluster-wide quota**, replicas must share a rate limiter/controller; each replica independently raising its rate does not keep the aggregate rate safe.

### `Retry-After`, ACKs, and Duplicate Side Effects

HTTP **`Retry-After`** can be either **delay seconds** or an **HTTP-date**, not always an integer. Production clients must parse both properly and cap wait times reasonably. If Artemis already enforces **`redelivery-delay`**, avoid piling on arbitrary extra delays that push the backlog past SLA.

**Never ACK on 429/503 just to empty the queue.** If downstream did not process the event, ACKing loses work. If the API succeeded yet the HTTP response was lost, JMS rolls back and redelivers: downstream must deduplicate via a stable **`Idempotency-Key`**. Never skip or replay side effects blindly just because `JMSRedelivered=true`.

## 9. Artemis: Redelivery Backoff and DLQ to Prevent Hot Loops

Illustrative **`address-settings`** snippet in `broker.xml` for lab queue **`orders.paid`**. Properties must be **merged into the single matching `address-setting`**; never create two blocks with the same `match` expecting certainty about which takes effect.

~~~xml
<address-setting match="orders.paid">
    <slow-consumer-threshold>10</slow-consumer-threshold>
    <slow-consumer-check-period>10</slow-consumer-check-period>
    <slow-consumer-policy>NOTIFY</slow-consumer-policy>
    <redelivery-delay>2000</redelivery-delay>
    <redelivery-multiplier>2.0</redelivery-multiplier>
    <max-redelivery-delay>30000</max-redelivery-delay>
    <max-delivery-attempts>5</max-delivery-attempts>
    <dead-letter-address>DLQ</dead-letter-address>
</address-setting>
~~~

- **`redelivery-delay`**: initial delay before redelivering, avoiding tight retry loops.
- **`redelivery-multiplier`** and **`max-redelivery-delay`**: exponential growth and upper cap for backoff.
- **`max-delivery-attempts`**: caps redelivery attempts for poison messages.
- **`dead-letter-address`**: where the broker moves messages exceeding attempts per policy; requires the DLQ address/queue and proper permissions.
- **`slow-consumer-policy=NOTIFY`**: alerts on slow consumption; does **not** throttle HTTP.

This is an illustrative XML snippet; verify schema and support on your Artemis version. Never change production settings without checking impacts on other queues and existing DLQs.

### Permanent Errors Differ from Mass 429 Outages

A message missing **`eventId`** or carrying corrupt JSON will fail on every attempt. Use **DLQ/quarantine, error classification, and alerting by `eventId`**. Conversely, if downstream goes down for 30 minutes and thousands of valid messages hit 503, letting every single one burn through **`max-delivery-attempts`** into the DLQ is usually wrong. Instead, **open the circuit and pause intake**, keeping the backlog durable until downstream recovers.

**`redelivery-delay` is not a global rate limit.** If a thousand distinct messages are dispatched and rolled back, delaying each message by two seconds does not keep aggregate requests/s below quota. Rate limiting must be enforced **before calling downstream**, ideally before receiving or accepting more in-flight messages.

## 10. When the Queue Grows Rapidly: Backpressure at the Broker and Producer

If consumers are rate-limited while producers do not slow down, the broker must hold the backlog. Artemis provides **`address-full-policy`** to decide how resource pressure is handled.

Example XML snippet in **`address-settings`** for the lab queue:

~~~xml
<address-setting match="orders.paid">
    <max-size-bytes>268435456</max-size-bytes>
    <address-full-policy>BLOCK</address-full-policy>
</address-setting>
~~~

**This is an alternative snippet illustrating resource policy**, not a second block to paste alongside the Section 9 redelivery block for the same match. In deployment, **merge attributes into one valid `address-setting`**, check wildcard inheritance, and verify in broker console/JMX. **`max-size-bytes`** controls address resource thresholds for flow control, **not an absolute disk quota** for total persistent backlog.

Common choices:

| Policy | Behavior When Threshold Is Exceeded | Trade-off |
| --- | --- | --- |
| **PAGE** | Pages to relieve address memory pressure | Disk can grow rapidly; throughput/latency incur I/O |
| **BLOCK** | Applies backpressure by blocking/delaying producers | Upstream requests can hang without timeouts and admission control |
| **FAIL** | Rejects sends when out of policy capacity | Producers need outboxes/retries and clear error handling |
| **DROP** | Discards messages per policy | Only for droppable data; **never use for OrderPaid** |

**PAGE does not cure slow consumers**—it changes how the backlog is stored. Monitor disk usage, paging rates, journals, and drain time; if disk fills as well, the broker can still stop operating normally. **BLOCK** protects the broker by pushing pressure onto producers; it requires producer timeouts, bounded thread pools, and deadlock-free design where producers and consumers never contend on the same held resource.

### Sustained Ingress Above Capacity Is Unsustainable

Suppose the Inventory API quota is **60 req/s** and six workers are capped at **8 req/s per replica** to leave 20% headroom, giving **48 req/s** target throughput when healthy.

If upstream emits **120 msg/s** continuously for 10 minutes:

\[
B_{\text{growth}} \approx (120-48)\times600 = 43\,200\text{ messages}
\]

After the peak, upstream drops to **30 msg/s** while consumers maintain **48 req/s**, yielding a net drain rate of **18 msg/s**:

\[
T_{\text{drain}} \approx 43\,200/(48-30) = 2\,400\text{ seconds} = 40\text{ minutes}
\]

If input stays above capacity indefinitely, no infinite number of replicas, paging, or DLQs can clear the backlog while preserving all work. The only real choices are **scaling downstream capacity**, **enforcing quotas/admission control at the source**, or **changing SLAs/shedding load per approved business policy**.

### Classic: Producer Flow Control Serves the Same Purpose, Different Configuration

ActiveMQ Classic uses **`producerFlowControl`** and **`systemUsage`** resource limits. When configured in destination policies, producers can block if the broker lacks allocatable capacity. Test memory/store/temp limits and producer wait times separately. Never copy Artemis **`address-full-policy`** XML into Classic.

## 11. Runbook: Investigating a Slow Consumer Without Knocking Downstream Over Further

When queue age or ACK rate alerts fire, follow this order:

1. **Verify the exact queue and broker**: which destination and endpoint is the consumer reading—is Artemis confused with Classic or the wrong tenant?
2. **Compare measurement windows**: enqueue rate, ACK rate, backlog/oldest age, delivering/in-flight, consumer count, HTTP p95/p99, and 429/503 counts.
3. **Classify the cause**: offline consumer, hung handler, poison message, downstream quota exhausted, consumer CPU maxed, or upstream spike.
4. **Protect downstream first**: lower rate and concurrency, enforce timeouts, open circuit breakers if needed; avoid mass restarts that trigger simultaneous redeliveries.
5. **Prevent data loss**: check transaction/ACK ordering after side effects, idempotency, DLQ/expiry, and producer outboxes.
6. **Protect broker/upstream**: monitor paging/disk, configure BLOCK/FAIL/PAGE appropriately, apply admission control, or signal degraded mode upstream.
7. **Recover gradually**: step rates back up slowly; scale replicas only if downstream has headroom or a true global limiter exists.
8. **Close the incident** once queue age returns within SLA, 429/5xx drop, in-flight stabilizes, and DLQ stops growing abnormally.

### Two Harmful Feedback Loops to Avoid

**Retry storm:** consumer rolls back immediately after a 429, broker redelivers immediately, downstream returns 429 again. Use cooldowns/circuit breakers and controlled redelivery backoff.

**Autoscaling storm:** autoscaler sees backlog rising and multiplies workers while Inventory API is already saturated, driving HTTP latency up, ACK rates down, and backlog even higher. Scale based on **backlog + downstream headroom + distributed quota**, not queue depth alone.

### Sample Alerts

| Alert | Illustrative Threshold | What to Check |
| --- | --- | --- |
| Oldest message age rising | Above 60 seconds continuously for 5 minutes | Processing SLO at risk of breach |
| In-flight not dropping | ACK rate near 0 for 2 minutes | Hung handlers, timeouts, prefetch |
| HTTP 429 rate | Above 1% of requests over 3 minutes | Limiter too high or downstream quota lowered |
| HTTP p99 latency | Above 2 seconds over 5 minutes | Downstream saturation |
| DLQ growth | Continuous growth by `eventType` | Poison messages or overly strict policy |
| Paging/disk pressure | Approaching broker reserve margin | Throttle ingress or expand storage |

**These are illustrative thresholds, not production defaults.** Tune them to your SLOs, message sizes, topology, service capacity, retry patterns, and load profile. Never alert that a consumer is "slow" simply because ACK rate is below a fixed number when the queue actually has no work.

## 12. Reproducing a Slow Consumer with Controlled Test Load

To test rate limiting, enqueue **100 messages** with **distinct `eventId`s** onto a lab queue. Have the mock Inventory API return 200 after 50 ms and log request timestamps; then switch the mock to slow/429 mode. Tests must use **dedicated lab accounts and endpoints**, never production queues or Inventory APIs.

### 12.1. Producer Generating 100 Messages

With the same Artemis Jakarta client dependency from Section 7, create **`src/main/java/QueueLoadProducer.java`**:

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.Objects;
import java.util.UUID;

public final class QueueLoadProducer {
    public static void main(String[] args) throws Exception {
        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = Objects.requireNonNull(
                System.getenv("BROKER_USER"), "Missing BROKER_USER");
        String password = Objects.requireNonNull(
                System.getenv("BROKER_PASSWORD"),
                "Missing BROKER_PASSWORD");

        String runId = UUID.randomUUID().toString();
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        try (JMSContext jms = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            Queue queue = jms.createQueue("orders.paid");

            for (int i = 1; i <= 100; i++) {
                String id = runId + "-" + i;
                String payload = "{\"eventId\":\"" + id
                        + "\",\"orderId\":\"ORD-" + i + "\"}";
                TextMessage message = jms.createTextMessage(payload);
                message.setStringProperty("eventId", id);
                message.setStringProperty("eventType", "OrderPaid");

                jms.createProducer()
                        .setDeliveryMode(DeliveryMode.PERSISTENT)
                        .send(queue, message);
            }
            jms.commit();
        }

        System.out.println("Enqueued 100 events; runId=" + runId);
    }
}
~~~

Run the producer in the demo Maven project:

~~~powershell
$env:BROKER_URL = "tcp://127.0.0.1:61617"
$env:BROKER_USER = "artemis_app"
$env:BROKER_PASSWORD = "<your-artemis-password>"

mvn -q compile exec:java "-Dexec.mainClass=QueueLoadProducer"
~~~

Each message has a **stable `eventId` within a run**; if retrying after an UNKNOWN commit outcome, reload the prior run's `eventId`s from durable storage rather than generating a new `runId`. This producer is for lab load only and does **not** implement an outbox.

### 12.2. Observable Test Scenarios

| Scenario | Setup | What to Verify |
| --- | --- | --- |
| A. Healthy target | Mock API 200/50ms, consumer 8 req/s | Within one instance, initiated requests/second do not exceed the intended limiter; queue drains steadily |
| B. Slow target | Mock 200 after 700ms | HTTP in-flight ≤ 1; consumer ACK rate drops, backlog/age may grow |
| C. Target rejects | Mock returns 429 with `Retry-After` | No false ACK; rollback/cooldown, message remains eligible for redelivery |
| D. Transient error | Mock returns 503 a few times then 200 | Message succeeds after recovery; downstream idempotency keeps side effects once |
| E. Unresponsive target | Mock holds connection past 5s timeout | HTTP call times out, JMS rolls back, worker never hangs indefinitely |
| F. Bad payload | Send message missing `eventId` | Bounded retry/DLQ or quarantine; no hot loop |
| G. Multiple replicas | Run 3/6/10 instances on same lab queue | Compare total RPS and distinguish per-instance vs. global quotas |

When the mock is intentionally slow or returns 429, **a well-behaved consumer will let the backlog grow**. PASS criteria are not simply "queue drops to 0," but **downstream stays within capacity**, messages remain safely stored, retries do not explode, and the backlog drains within SLO once downstream recovers.

Capture metric snapshots over the **same time window**: messages added/ACKed, pending/delivering, oldest age, HTTP requests/s, p95/p99, 429/503 counts, and idempotency hits. Never compare a cumulative broker counter against a single-second RPS reading.

### 12.3. Scenarios to Avoid Automating Recklessly

If the Inventory API **does not support `Idempotency-Key`**, an HTTP timeout after the server commits can cause redelivery to apply the side effect twice. Before testing network loss against real data, add unique constraints/idempotency in the target service or use a stateless mock.

To test autoscaling, hold the total quota fixed and observe 429 rates as replicas scale up. The test is valid only when the mock or API enforces an explicit quota and measures actual incoming requests.

## 13. Flow Control Design Bugs Commonly Overlooked

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Scaling to 10 replicas while downstream returns 429 | Total requests jump, overloading downstream further | Share a global quota, open circuits, or scale downstream first |
| Lowering only Artemis `consumerWindowSize` | Shrinks client buffer without capping requests/s | Add app-level rate limiter/concurrency controls |
| Lowering Classic `queuePrefetch` thinking it limits API rate | Prefetch counts messages, not request rate | Add a separate rate limiter |
| Receiving a message then sleeping long before calling API | Holds messages in-flight/unACKed, skewing distribution | Acquire permits before `receive` whenever possible |
| ACKing before API/DB durably confirms | Cannot safely retry if downstream fails | Commit JMS only after business outcome is guaranteed |
| Rolling back immediately on 429 with zero delay | Retry storm hammering the API | Cooldown + broker redelivery backoff |
| Retrying 503 until attempt limit during long outages | Valid messages flood the DLQ en masse | Circuit breaker / pause intake, recover in controlled steps |
| Limiting to 8 per replica without checking replica count | Global quota breached on autoscale | Distributed limiter or dynamic quota division |
| Setting 120s HTTP timeout with infinite concurrency | In-flight explodes, exhausting sockets/threads/pools | Tight timeouts + bulkheads + bounded queues |
| Using `PAGE` without disk monitoring | Converts memory pressure into disk exhaustion | Monitor paging/disk and upstream admission |
| Using `DROP` for order data | Irrecoverable business message loss | `BLOCK`/`FAIL` with outbox, or bounded `PAGE` |
| Auto-killing slow consumers without investigation | Redelivery/reconnect churn without fixing downstream | `NOTIFY` first, triage via metrics |
| Ignoring oldest-message age | Small queue can still hide a message stuck for ages | Alert on age/lag and `eventId` |
| Skipping idempotency on HTTP timeouts | API may have executed even though client saw no response | `Idempotency-Key`, inbox table, and reconciliation |

## 14. Pre-Production Consumer Checklist

| Question | What Must Be Proven |
| --- | --- |
| Do you know the real downstream quota? | Requests/sec, burst cap, max concurrency, 429/`Retry-After` rules |
| Are per-instance vs. global limits separated? | When replicas scale, aggregate requests stay within budget |
| Is intake controlled? | Permits/capacity checked before `receive`, no unbounded internal buffers |
| Are prefetch/window settings tuned? | Artemis byte window or Classic message prefetch measured and adjusted |
| Is ACK timing sound? | Only after DB/API side effects complete per contract |
| What if HTTP times out after server commit? | `eventId`/`Idempotency-Key` prevents duplicate side effects |
| What if downstream stays down for long? | Circuit OPEN, no hot retries, durable backlog and alerts |
| What if a message is permanently invalid? | Bounded retries, DLQ/quarantine, and controlled replay |
| What if producers outpace consumers long-term? | Backpressure/paging/`FAIL` and capacity plans, never hiding backlogs |
| Can you truly spot a slow consumer? | Correlate enqueue, ACK, oldest age, in-flight, and downstream latency/429s |
| Before scaling or raising limits? | Load tests prove downstream has headroom |
| Across Classic and Artemis? | Config matches exact provider/release; never mix window/prefetch or XML policies |

**Conclusion:** Detecting slow consumers requires **measuring progress relative to incoming workload and downstream health**, not merely staring at queue depth or low ACK numbers. Consumer rate limits and concurrency caps directly protect APIs/DBs; prefetch/windows curb client-side in-flight exposure; redelivery backoff/DLQs tame retries; broker address policies and producer admission controls safeguard the system under sustained backlog growth. On both ActiveMQ Artemis and Classic, the right goal is **keeping data safe and letting the entire pipeline recover under control**, rather than slamming an overloaded downstream with as many requests as possible.
