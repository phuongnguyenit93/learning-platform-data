# Connection, Message Size, and Resource Limits per Application

> **Chapter:** Security  
> **Scope:** ActiveMQ Classic (OpenWire) and Artemis (CORE). This lesson focuses on limiting **connections**, **payload/frame sizes**, **address/destination memory**, **consumer concurrency**, and enforcing per-application quotas. XML/Java numbers are lab examples and must be benchmarked against real broker/versions and traffic before production.

## 1. Threat Model: One Application Starving a Shared Broker

Suppose `billing-service` and `reporting-job` share a broker. `reporting-job` enters a tight reconnect loop spawning many connections, then publishes thousands of 4 MiB JSON messages while its consumers lag. Without limits, reporting's usage of connections, heap, journal, paging, and disk can prevent billing from sending or receiving.

```mermaid
flowchart LR
    A["Application\nmTLS / user"] --> B["Network ingress\nidentity + rate"]
    B --> C["Connector / acceptor\nconnection + handshake"]
    C --> D["Protocol decoder\nframe limit"]
    D --> E["Queue / address\nmemory + full policy"]
    E --> F["Storage / consumer\nbacklog + concurrency"]
```

| Goal | Enforcement Point | What **Not** to Confuse It With |
| --- | --- | --- |
| Limit concurrent sockets | Classic `maximumConnections` / Artemis `connectionsAllowed` | It is a **port/acceptor** limit, not automatically per-user |
| Prevent huge wire packets | `wireFormat.maxFrameSize` on OpenWire; protocol-specific limits | Frame size is not an absolute business payload size |
| Stop one address from exhausting resources | Classic `memoryLimit`/`producerFlowControl`; Artemis `max-size-bytes` + `address-full-policy` | Address memory is neither a disk quota nor a single-message max |
| Limit consumers | Queue `max-consumers` (Artemis); client listener concurrency | Consumers differ from connections and sessions |
| Per-application quota | Dedicated principal + ACL + ingress path or identity-bound gateway/rate limiter | ACLs check **permissions**, not messages/second |

**Security rule:** if two applications share credentials and can reach any port/destination, aggregate limits cannot be trusted as **per-application quotas**. Establish identity and ingress boundaries before setting thresholds.

## 2. Defining "An Application" by Identity and Destination

Test design:

| Component | Billing | Reporting |
| --- | --- | --- |
| Send principal/role | `billing-publisher` | `reporting-publisher` |
| Receive principal/role | `billing-worker` | `reporting-worker` |
| Queue | `app.billing.orders` | `app.reporting.events` |
| Network path | Billing ingress/restricted port | Reporting ingress/separate port |
| Monitoring | Billing backlog, rate, rejects | Reporting backlog, rate, rejects |

Configure **authentication**, map principals to roles, and enforce **authorization** for target prefixes. Naming separate queues alone does not prevent reporting from sending to billing if ACLs still grant write access.

Units of measurement must be exact:

- **Connection:** physical broker connection, capable of carrying multiple JMS sessions, producers, and consumers.
- **Session:** sequential processing/transaction scope, not a socket. One session is not meant for concurrent multi-threaded use.
- **Consumer:** client/queue consumer; one connection can create multiple consumers.
- **Payload bytes:** bytes after serialization/UTF-8 encoding. These differ from protocol frame and journal record bytes.
- **Address size:** resource accounting tracked by the broker for an address, not simply the sum of all message sizes on disk.

For example, with 4 replicas, each pooling up to 5 physical connections plus a separate listener connection: budget the **total** plus reconnect/admin headroom. Setting a connector cap of 10 and scaling 20 valid connections causes outages even with zero attacks.

## 3. ActiveMQ Classic: Transport Connection Limits and Wire Frame Limits

In `activemq.xml`, `<broker>` contains `transportConnectors`. Example for a billing OpenWire listener:

```xml
<transportConnectors>
    <transportConnector
        name="billing-openwire"
        uri="tcp://0.0.0.0:61626?maximumConnections=80&amp;wireFormat.maxFrameSize=1048576"/>
</transportConnectors>
```

- `maximumConnections=80` caps **connections to this connector**. It does **not** limit 80 connections per JMS username.
- `wireFormat.maxFrameSize=1048576` caps a single **OpenWire frame** at roughly 1 MiB, mitigating large-frame DoS. It does not apply uniformly to Artemis CORE, AMQP, or messages split across multiple frames.
- `&amp;` is the valid XML attribute escape for `&` in URIs.
- Prevent billing from bypassing `61626` to hit another connector on the same broker lacking equivalent caps.

**Rule:** a per-port cap becomes a per-application cap only if ingress/network policy ensures **only that application** uses that port with no bypass paths. For multi-tenant ports, use an identity-checking ingress/proxy or a broker extension enforcing quotas per authenticated principal.

### 3.1. Classic: Queue Limits and Backpressure

Inside `<destinationPolicy>` of `<broker>`:

```xml
<destinationPolicy>
    <policyMap>
        <policyEntries>
            <policyEntry
                queue="app.billing.>"
                memoryLimit="32mb"
                producerFlowControl="true"
                sendFailIfNoSpaceAfterTimeout="3000"/>
        </policyEntries>
    </policyMap>
</destinationPolicy>
```

`queue="app.billing.>"` uses Classic wildcard `>` to apply policies to queues under prefix `app.billing.`. Queue names must match the pattern. For topics, add a corresponding `topic="..."` policy.

- `memoryLimit="32mb"` tunes the destination's **cursor memory** limit. It is not a hard cap on message bodies or disk backlogs.
- `producerFlowControl="true"` applies backpressure when the destination or broker runs low on resources; `send` may block or error per policy.
- `sendFailIfNoSpaceAfterTimeout="3000"` (Classic 5.16+ per-destination policy) can fail `send` after roughly 3 seconds of insufficient space. It does **not** replace TCP connection timeouts, failover timeouts, or end-to-end deadlines.
- With async/non-persistent sends, producers might not see broker-side rejections immediately. Account for `producerWindowSize` or synchronous sends depending on Classic client and delivery guarantees.

Broker-wide limits are configured separately:

```xml
<systemUsage>
    <systemUsage>
        <memoryUsage>
            <memoryUsage limit="256 mb"/>
        </memoryUsage>
        <storeUsage>
            <storeUsage limit="20 gb"/>
        </storeUsage>
        <tempUsage>
            <tempUsage limit="5 gb"/>
        </tempUsage>
    </systemUsage>
</systemUsage>
```

`memoryUsage`/`storeUsage`/`tempUsage` are **broker-wide** budgets; they do not partition disk into per-principal quotas. When broker/volume resources exhaust, unrelated applications can still be impacted. Never disable `producerFlowControl` as a trick to stop blocked sends: that can shift pressure to store/temp disks.

### 3.2. Classic Authorization Alongside Partitioning

Snippet **inside `authorizationMap`** of Classic's authorization plugin:

```xml
<authorizationEntries>
    <authorizationEntry
        queue="app.billing.>"
        read="billing-worker"
        write="billing-publisher"
        admin="broker-admin"/>
    <authorizationEntry
        queue="app.reporting.>"
        read="reporting-worker"
        write="reporting-publisher"
        admin="broker-admin"/>
</authorizationEntries>
```

This assumes authentication is configured and maps usernames to these groups/roles. `write` prevents cross-app publishing, yet **does not** limit message rates or connection counts per principal. Transport and destination caps must be designed alongside ACLs.

## 4. Artemis: Acceptor Connection Caps, Handshakes, and Address Budgets

Artemis uses `acceptor`, not Classic `transportConnector`. Example `broker.xml`:

```xml
<acceptors>
    <acceptor name="billing-core">tcp://0.0.0.0:61626?protocols=CORE;connectionsAllowed=80;handshake-timeout=10</acceptor>
</acceptors>
```

- `protocols=CORE`: restricts this acceptor's protocol to CORE for Artemis native clients.
- `connectionsAllowed=80`: maximum 80 connections **on this acceptor**, not per username. `-1` means unlimited by this parameter.
- `handshake-timeout=10`: Netty acceptor handshake timeout **in seconds**, preventing unauthenticated connections from holding sockets open indefinitely.
- For billing to have its own quota, lock down ingress/ACLs/NetworkPolicy so billing cannot switch to an unrestricted shared listener.
- The sample URI uses plain TCP to focus on resource caps. Production requires TLS/mTLS and proper authentication; quotas **do not** replace encryption.

### 4.1. Artemis `address-settings`: FAIL, BLOCK, PAGE

Inside `<address-settings>` of `broker.xml`:

```xml
<address-settings>
    <address-setting match="app.billing.#">
        <max-size-bytes>67108864</max-size-bytes>
        <address-full-policy>FAIL</address-full-policy>
        <default-max-consumers>4</default-max-consumers>
        <auto-create-addresses>false</auto-create-addresses>
        <auto-create-queues>false</auto-create-queues>
    </address-setting>
</address-settings>
```

- `match="app.billing.#"` uses Artemis's default multi-segment wildcard `#`, **not** Classic's `>`.
- `max-size-bytes=67108864` (64 MiB) is the **address memory accounting** threshold before triggering `address-full-policy`; it is neither a single-message max size nor a hard disk cap.
- `address-full-policy=FAIL`: when the address fills per accounting, the broker rejects sends rather than accumulating unbounded backlogs. Clients must handle errors without infinite retries.
- `default-max-consumers=4`: maximum **4 consumers per queue** (unless overridden by queue `max-consumers`); not a connection limit.
- `auto-create-addresses/queues=false`: prevents uncontrolled growth from destination typos or clients spawning queues. Pre-provision addresses/queues before sending.

Example explicitly provisioned queue:

```xml
<addresses>
    <address name="app.billing.orders">
        <anycast>
            <queue name="app.billing.orders" durable="true"
                   max-consumers="4"/>
        </anycast>
    </address>
</addresses>
```

**Never copy `<acceptors>`, `<address-settings>`, or `<addresses>` blocks as duplicate elements** if the broker already defines those sections; merge them according to your instance schema.

| `address-full-policy` | When Address Hits Threshold | Trade-Off |
| --- | --- | --- |
| `FAIL` | Broker rejects sends; client sees errors | Keeps backlogs bounded, but producers need retry/backpressure |
| `BLOCK` | Producers block waiting for space | Keeps message flow smooth, risks holding threads too long |
| `PAGE` | Broker pages messages to disk | Does not cap total disk backlog; must monitor disk/IOPS |
| `DROP` | New messages may be dropped without matching errors | Only when business genuinely tolerates event loss |

Use `PAGE` for background work needing controlled backlog buffering; `FAIL` for channels preferring explicit feedback when quotas exhaust. Never use `DROP` for workflows requiring reliable message retention.

### 4.2. Artemis Authorization Separating Applications

Inside `<security-settings>`:

```xml
<security-settings>
    <security-setting match="app.billing.#">
        <permission type="send" roles="billing-publisher"/>
        <permission type="consume" roles="billing-worker"/>
        <permission type="createAddress" roles="broker-admin"/>
        <permission type="createDurableQueue" roles="broker-admin"/>
        <permission type="deleteAddress" roles="broker-admin"/>
        <permission type="deleteDurableQueue" roles="broker-admin"/>
    </security-setting>
</security-settings>
```

Roles must be assigned to users in the authentication mechanism; the snippet above **does not** create users. Reporting gets its own `security-setting` and roles. If billing and reporting both send to **one** address, they **share that address budget**; that is not yet a fair per-producer quota.

## 5. Message Size: Three Limits at Three Different Layers

| Limit | Example | What It Protects | What It Is Not |
| --- | --- | --- | --- |
| **Encoded payload** | UTF-8 JSON ≤ 256 KiB | Application contracts and resources | Enforcement against clients that can reach the broker directly |
| **Protocol frame** | Classic `wireFormat.maxFrameSize=1048576` | OpenWire parser/transport | Absolute JMS body cap across all protocols and framing |
| **Address memory** | Artemis `max-size-bytes=67108864` | Backpressure/paging/fail threshold per address | Single-message max size or hard disk quota |

Real messages also include headers, properties, encodings, and framing overhead. A 262,144-byte JSON string will not consume exactly 262,144 bytes on the wire. `String.length()` counts UTF-16 code units, **not** UTF-8 byte length when Vietnamese text, emojis, or non-ASCII characters appear.

In Artemis, parameters like `amqpMaxFrameSize` limit AMQP frames (when using AMQP); `amqpMinLargeMessageSize` or large-message thresholds switch body handling modes rather than acting as a max message byte cap. To enforce a hard decoded size cap across **all clients**, use a trusted ingress/protocol-aware proxy or broker plugin/interceptor checking identity and decoded payload size before acceptance.

## 6. Java Spring JMS Code: Limiting Payloads and Concurrent Sends

Example Spring Boot 3.x / Java 17+, with a `JmsTemplate` connected using the right protocol to `app.billing.orders`. This is a **client-side guard** so cooperative apps don't self-inflict overload; it cannot block another client connecting directly to the broker.

### 6.1. Publisher with Byte Budget and Bounded Concurrency

```java
package demo.billing;

import java.nio.charset.StandardCharsets;
import java.util.Objects;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

import org.springframework.jms.core.JmsTemplate;
import org.springframework.stereotype.Service;

@Service
public final class BillingEventPublisher {
    private static final String DESTINATION = "app.billing.orders";
    private static final int MAX_BODY_BYTES = 256 * 1024;
    private static final Semaphore IN_FLIGHT = new Semaphore(8, true);

    private final JmsTemplate template;

    public BillingEventPublisher(JmsTemplate template) {
        this.template = template;
    }

    public void publish(String eventId, String json) {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(json, "json");

        int bytes = json.getBytes(StandardCharsets.UTF_8).length;
        if (bytes > MAX_BODY_BYTES) {
            throw new IllegalArgumentException(
                    "JSON too large: " + bytes + " bytes");
        }

        boolean acquired;
        try {
            acquired = IN_FLIGHT.tryAcquire(250, TimeUnit.MILLISECONDS);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new RejectedExecutionException(
                    "Interrupted while waiting for send budget",
                    interrupted);
        }

        if (!acquired) {
            throw new RejectedExecutionException(
                    "Too many concurrent JMS sends");
        }

        try {
            template.convertAndSend(DESTINATION, json, message -> {
                message.setStringProperty("eventId", eventId);
                message.setStringProperty(
                        "eventType", "OrderCreated");
                message.setStringProperty(
                        "contentType", "application/json");
                return message;
            });
        } finally {
            IN_FLIGHT.release();
        }
    }
}
```

**Reading the contract accurately:**

- `MAX_BODY_BYTES` bounds **UTF-8 JSON body bytes**, excluding metadata or total wire frames.
- `IN_FLIGHT=8` caps **8 concurrent calls inside one JVM**; it is neither 8 JMS connections nor 8 messages/second.
- `tryAcquire(250 ms)` only bounds waiting for a permit; an executing `send` can still block longer if the broker is in `BLOCK` mode or failing over.
- `finally` guarantees permit release; broker errors are not swallowed. Oversized payloads fail **before** sending.
- Multiple replicas each holding 8 permits allow total concurrency above 8. For application-wide quotas, use a **distributed** rate/concurrency limiter or divide budgets per replica and control total scale.

To rate-limit **messages/second** rather than concurrency, use a token bucket at the gateway/ingress or an app library keyed by authenticated identity. Never tight-loop retries when the broker returns resource errors.

### 6.2. Consumer Concurrency Is Not Connection Cap

```java
package demo.billing;

import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
public class BillingEventConsumer {
    @JmsListener(
        destination = "app.billing.orders",
        concurrency = "2-4")
    public void handle(String json) {
        // Validate JSON, idempotency, transaction per contract.
    }
}
```

`concurrency="2-4"` sets consumer count for **this listener on one instance**. Across 3 replicas, total consumers can reach 12. If the Artemis queue has `max-consumers=4`, consumers beyond the cap are rejected by the broker; that is a fleet-wide configuration issue, not a JSON body error.

### 6.3. Spring Boot Config Connecting to the Right Port

Artemis native CORE with `spring-boot-starter-artemis`:

```yaml
spring:
  artemis:
    mode: native
    broker-url: tcp://broker-billing:61626
    user: ${BILLING_JMS_USER}
    password: ${BILLING_JMS_PASSWORD}
```

Classic OpenWire with `spring-boot-starter-activemq`:

```yaml
spring:
  activemq:
    broker-url: tcp://broker-billing:61626
    user: ${BILLING_JMS_USER}
    password: ${BILLING_JMS_PASSWORD}
```

Hosts/ports here are examples only. Pick **one** starter matching your broker and listener, and keep secrets outside source code. Client properties **do not** enforce broker-side limits on their own.

## 7. What Actually Constitutes a *Per-Application* Quota?

| Sample Budget | Where Applied | Real Scope |
| --- | --- | --- |
| 80 connections | Dedicated billing connector/acceptor | **Per port**; becomes per-app only if bypasses are impossible |
| JSON ≤ 256 KiB | Publisher + trusted ingress validation | App-local if broker remains open to untrusted clients |
| 8 concurrent sends | Publisher semaphore | Single JVM; does not aggregate across pods |
| 4 consumers | Artemis queue `max-consumers` | **Per queue** |
| 64 MiB then FAIL | Artemis address policy | **Per address**, not per username |
| 32 MiB cursor memory | Classic destination policy | **Per destination**, beneath broker-wide memory |
| 1,000 messages/sec for billing | Gateway/rate limiter or identity-aware broker extension | Per-app only when bound to authenticated principal |

A reliable quota design typically combines:

1. **Dedicated principals and ACLs:** billing cannot write reporting queues; apps cannot create arbitrary queues.
2. **Identity-bound ingress:** ports/NetworkPolicy/LBs or broker extensions preserve identity and prevent bypassing to shared ports.
3. **Connection admission:** cap physical connections; size capacity for replicas plus failover bursts.
4. **Payload validation:** apps check byte/JSON schemas; trusted ingress re-validates untrusted clients.
5. **Backpressure:** address/destination full policies paired with retry budgets, outboxes, and backlog monitoring.
6. **Rate/quotas:** token buckets per principal centrally, or per-replica budgets aggregated with headroom controls.
7. **Observability/auditing:** metrics by destination, principal, ingress, error category, message size, and connection count.
8. **Stronger isolation when needed:** separate broker instances when differing SLAs/reliability cannot share a JVM or disk.

**Address-level limits cannot isolate applications sending to the same address**; a noisy app can push the other into `FAIL`. Fair per-principal enforcement requires per-principal quotas at ingress or an extension.

## 8. Behavior at Limits and Retry Strategies

| Situation | Client Observation | Recommended Handling |
| --- | --- | --- |
| Connection cap | Connect refused, timeout, or handshake error | Pool/reuse connections, backoff with jitter |
| OpenWire frame exceeds cap | Decoder/transport rejects, may close socket | Do not retry the same oversized frame; fix payload |
| Address `FAIL` | Send/commit fails with resource error | Backpressure/bounded retry; keep `eventId` stable |
| Address `BLOCK` | `send` stalls despite live TCP | Deadlines, circuit breakers, shed upstream load |
| Address `PAGE` | Page files grow, backlog/disk rises | Disk alerts, capacity planning, retention limits |
| Global store/temp disk full | Broker blocks or errors per policy | Throttle ingress, resolve storage; never disable protections |
| Consumer cap | New listeners fail to create consumers | Sum consumer counts across all replicas |

If network loss/timeouts strike during `commit`, the send outcome may be **unknown**: the broker may have committed without the client receiving the response. Retries must carry a stable business `eventId` with idempotent consumers; never infer from a timeout exception that the broker didn't receive the message. Conversely, oversized-payload rejections are **non-retryable** for unchanged data.

## 9. Per-Application Metrics and Alerts

| Metric / Signal | Grouping Keys | What Does It Alert On? |
| --- | --- | --- |
| Active connections / max | Port/acceptor + source/identity if available | Leaks, reconnect storms, approaching cap |
| Auth failures / handshake timeouts | Principal/port/source | Wrong credentials, abuse, or protocol mismatch |
| Send errors and block duration | App + destination | Exhausted quotas, flow control, broker pressure |
| Payload size p50/p95/p99 | App + event type | Abnormal payload growth, schema drift |
| Queue depth, enqueue/dequeue rate | Destination | Backlog growing faster than consumer drain |
| Address size, paging, disk | Address, volume, broker | Near-full state, I/O pressure, expiry |
| Consumer count | Queue + app/replica | Exceeding concurrency/limits |
| Retry/timeout/duplicate rate | Principal + event type | Retry storms or unknown outcomes |

Exact metric names vary between Classic/Artemis and across releases. Monitor **both broker and application**: a queue metric alone cannot identify which identity is consuming resources if multiple producers share it. Log error codes, principal, `eventId`, and byte count; **never log full message bodies or credentials** to "debug limits."

## 10. Hands-On Verification That Limits Take Effect

**Prerequisites:** a lab Classic broker and a lab Artemis broker, queue `app.billing.orders`, config edit rights, management metrics access, and a JVM test client. Never stress-test in production.

### Lab A — Connection Cap Is Not Per-User

1. Classic: set `maximumConnections=3` on a test connector; Artemis: `connectionsAllowed=3` on a test acceptor.
2. Open **3 physical connections** and keep them open; 3 sessions on 1 connection do not count as 3.
3. Attempt a fourth connection; observe broker rejection. Close one connection and retry.
4. Connect with two different usernames on the same port: total connections share the same cap.
5. If another acceptor/connector exists on the broker, connect from an authorized lab client to see why a port cap **is not a per-app quota** if ingress allows bypasses.

**PASS:** cap enforces on physical connections of that exact connector/acceptor regardless of username.

### Lab B — Frame Cap vs. JSON Byte Cap

1. Classic test: set `wireFormat.maxFrameSize=1048576`, send a small message first to confirm protocol works.
2. Increase payload enough for the frame to exceed the cap; record decoder/transport errors. Never infer frame size from `String.length()`.
3. Send a 256 KiB JSON and a 256 KiB + 1 byte JSON via `BillingEventPublisher`; verify oversized bodies fail **before `convertAndSend`**.
4. Use a test client without the validator to prove client-side caps cannot protect an open broker port.
5. On Artemis, enforce limits at the actual protocol/gateway rather than treating `max-size-bytes` as max message size.

### Lab C — Address/Destination Pressure

1. Artemis: queue with no consumers, small `max-size-bytes`, and `FAIL`. Send persistent messages until the broker rejects; record address metrics.
2. Switch to `PAGE` on the **test broker**; observe paging and disk growth—never claim disk is strictly quota-isolated.
3. Classic: low `memoryLimit` and `producerFlowControl=true`; measure block/exception timing as backlog builds.
4. Log in with reporting's principal and try sending to billing; must be rejected by ACL.
5. Intentionally drain the test backlog and confirm producers recover.

### Lab D — Scaling and Consumer Limits

1. Artemis: set queue `max-consumers=2`; open 2 consumers and attempt a third.
2. Run listener concurrency `2-4` across 2 pods: potential total exceeds cap; observe scaling errors.
3. Adjust total concurrency and connection budgets sensibly rather than blindly raising caps.

### Lab E — Failures and Recovery

1. Trigger `FAIL` cleanly; clients must apply backpressure rather than spin-retrying.
2. Restore consumers to drain the backlog; measure recovery time.
3. Send an oversized payload; classify it as non-retryable.
4. Restart the test broker while clients reconnect; measure peak connections and verify exponential backoff/jitter.
5. Verify ACLs/ingress block bypassing quotas via another username or port.

## 11. Dangerous Misconceptions

| Misconception | Reality |
| --- | --- |
| `maximumConnections` sets a quota per Classic username | It caps the **`transportConnector`** |
| `connectionsAllowed` applies per Artemis principal | It caps the **`acceptor`** |
| `max-size-bytes` is max message bytes | It is an **address memory resource budget** |
| `memoryLimit` is a Classic queue hard disk quota | It is a **cursor memory limit** |
| `wireFormat.maxFrameSize` limits every JMS provider | It applies to OpenWire frames |
| `Semaphore(8)` means max 8 connections cluster-wide | It only bounds in-flight calls in one JVM |
| `producerFlowControl=false` stops the broker from "hanging" | It can push congestion to disk and worsen outages |
| Having ACLs limits bytes/second | ACLs govern permissions only |
| `PAGE` sets a total disk quota | Paging keeps growing on disk if backlogs don't drain |
| `FAIL` with infinite retries is safe | Retry storms can prevent recovery |

## 12. Production Checklist

- [ ] Distinct app identities and groups/roles; stable queue/address namespacing.
- [ ] Send/consume/create ACLs scoped strictly to actual needs.
- [ ] Connection caps set on the right connectors/acceptors with no bypass ports.
- [ ] Connection budgets sized across replicas, pools, listeners, and failover headroom.
- [ ] Encoded payload byte caps enforced, plus server-side enforcement for untrusted clients.
- [ ] Message bodies, wire frames, and address resource accounting kept conceptually distinct.
- [ ] Classic: `memoryLimit` + `producerFlowControl` + `systemUsage` benchmarked.
- [ ] Artemis: `max-size-bytes` + `address-full-policy` + `max-consumers`/auto-create policies tuned.
- [ ] Deliberate choice of `FAIL`, `BLOCK`, or `PAGE` aligned with SLOs and data-loss tolerance.
- [ ] Rate/concurrency budgets, bounded retries, jitter, and idempotent `eventId`s in place.
- [ ] Dashboards tracking connection counts, rejected sends, queue age, paging/disk, and latency.
- [ ] Tested cap exhaustion, oversized messages, ACL denials, and multi-replica scaling.
- [ ] Accepted that apps sharing a JVM/disk share a failure domain; separate broker instances if SLAs demand it.

## References

- [ActiveMQ Classic — Configure Version 5 Brokers](https://activemq.apache.org/components/classic/documentation/configure-version-5-brokers): `maximumConnections` and `wireFormat.maxFrameSize`.
- [ActiveMQ Classic — Configuring Wire Formats](https://activemq.apache.org/components/classic/documentation/configuring-wire-formats): OpenWire frame protection.
- [ActiveMQ Classic — Per Destination Policies](https://activemq.apache.org/components/classic/documentation/per-destination-policies): `memoryLimit`, `producerFlowControl`, and send timeout policies.
- [ActiveMQ Classic — Producer Flow Control](https://activemq.apache.org/components/classic/documentation/producer-flow-control): backpressure and `systemUsage`.
- [ActiveMQ Artemis — Configuring the Transport](https://artemis.apache.org/components/artemis/documentation/latest/configuring-transports.html): `connectionsAllowed`, `handshake-timeout`, `protocols`.
- [ActiveMQ Artemis — Address Settings](https://artemis.apache.org/components/artemis/documentation/latest/address-settings.html): `max-size-bytes`, `address-full-policy`, `default-max-consumers`.
- [ActiveMQ Artemis — Security](https://artemis.apache.org/components/artemis/documentation/latest/security.html): identity and address-level ACLs.
