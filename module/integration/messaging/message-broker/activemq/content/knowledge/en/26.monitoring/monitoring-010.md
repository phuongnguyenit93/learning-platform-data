# Distinguishing Broker Liveness, Broker Readiness, and Active Business Flows

> **Chapter:** Monitoring  
> **Scope:** Apache ActiveMQ Classic and ActiveMQ Artemis in Java/JMS systems; applies to bare-metal, containerized, or Kubernetes brokers. Focuses on separating **liveness**, **readiness**, and **business-flow progress** to configure probes, alerts, and recovery actions properly. Custom application endpoints/metrics described here **are not built-in defaults** of every ActiveMQ distribution.

A broker can have a running Java process, port **61616** open, and a console showing **UP**, while payment commands go completely unprocessed. Conversely, a broker in maintenance refusing **new connections** may still have a healthy process; immediately killing/restarting it only worsens journal recovery. When a worker receives zero messages because no new orders arrived, observing **processed rate = 0** does not prove the business flow is stalled.

Three questions must be answered using **three distinct signal groups**:

1. **Broker liveness:** are the broker process and core runtime still functioning well enough to keep running rather than requiring a restart?
2. **Broker readiness:** right now, can the broker serve a **defined traffic path** from authorized clients, through the right listener, credentials, destination, and resource limits?
3. **Business-flow progress:** are incoming messages actually progressing to **committed business outcomes** within acceptable latency, rather than sitting idle, retrying, hitting DLQs, or “false ACKing”?

**Never collapse all three signals into a single UP flag.** Each answers a different operational question and leads to different actions.

## 1. Definitions table: what to measure and who owns it?

| Level | Primary target | Evidence required | What to do on failure? |
|---|---|---|---|
| **Liveness** | Broker JVM/process | Process alive, essential runtime components free of unrecoverable faults; optional bounded local heartbeat | Investigate/crash recovery; restart **only if** fault is unrecoverable |
| **Readiness** | Broker service for a specific usage path | Connects to right endpoint, valid TLS/auth, broker in serving role, destination permitted, resource/admission limits allow requested action | Stop routing **new** connections; fix permissions/TLS/disk/role; avoid blind restarts |
| **Business progress** | Producer → broker → consumer → DB/API/outcome | Work exists to process; real outcomes committed; lag/age, retries, DLQs, and reconciliation stay within SLO | Locate bottleneck layer; recover consumer/downstream, replay/reconcile safely |

**Signal ownership differs too.** Liveness belongs to the runtime/broker operator. Readiness can vary by **producer, consumer, protocol, or queue**. Business progress requires instrumentation in **applications and business data stores**, and cannot be inferred from a broker socket alone.

### 1.1. The three signals are not strictly nested

~~~mermaid
flowchart TD
    JVM["Broker process / JVM"] --> LIVE{"Liveness?"}
    LIVE -->|No| RESTART["Investigate restart / crash recovery"]
    LIVE -->|Yes| READY{"Ready for workload?"}
    READY -->|No| DRAIN["Stop new connections / check dependencies"]
    READY -->|Yes| PATH["JMS path can accept traffic"]
    PATH --> FLOW{"Business outcome progressing?"}
    FLOW -->|Yes| OK["Flow meets target"]
    FLOW -->|No| INVEST["Investigate consumers, downstream, DB, retries, DLQ"]
~~~

This diagram shows a **common decision flow**, not an invariant that readiness automatically implies business progress. A broker can be **ready** with zero incoming work; a broker can report **readiness=false** while blocking new clients as existing consumers drain older messages. A business flow can fail even when both broker and connections are healthy.

### 1.2. Real-world symptom matrix

| Scenario | Broker alive? | Broker ready? | Business flow? | Interpretation |
|---|---|---|---|---|
| JVM stopped | **No** | No | Disrupted unless HA active | Process/node outage |
| TCP 61616 open yet JMS login fails | Likely **yes** | **No** for that principal | Likely stalled | TCP accept does not prove authentication |
| Broker A alive yet acting as passive/backup not serving this workload | **Yes** | **No** for primary data path | May run via active peer | Never restart a backup just for “not ready” |
| Broker accepts sends yet persistent store hits limit | Yes | **Likely no** for producer writes | May stall | Read/write readiness must weigh resources and transactions |
| Broker healthy, consumers stopped | Yes | Likely **yes** | **No**, if pending work breaches SLO | Processing-layer failure, not broker process |
| Consumer ACKs yet swallowed failed DB transaction | Yes | Yes | **Broken** | ACK does not prove business outcome |
| Queue empty because no new orders arrived | Yes | Yes | **Normal** | Processed rate = 0 is not stalled |
| DLQ climbing while sends still succeed | Yes | Yes for ingress | **Degraded** | Investigate poison messages / retries |
| Producer sending to wrong broker/queue | Yes | Yes on checked endpoint | Target flow **inactive** | Test the exact destination and business correlation |

### 1.3. Liveness and readiness can diverge on the same broker

An Artemis broker can run multiple **acceptors**: the Core/JMS listener may work while the AMQP acceptor fails. A Classic broker may have OpenWire running while Web Console/Jolokia is blocked. Always declare **broker ready** specifically for **which workload**, e.g.:

~~~text
orders-core-producer-readiness:
  broker = orders-live
  protocol = CORE
  destination = orders.commands.v1
  operation = authenticated persistent send
  max latency = 3 s
~~~

Producer readiness **does not substitute** for consumer readiness; Web Console readiness **is not** JMS data-plane readiness.

## 2. Liveness: beware of automated restart loops

Liveness should detect **unrecoverable** failures of the broker process or runtime. If liveness depends on DNS, a DB, an external service, or another broker, a brief dependency blip can trigger orchestrators to restart healthy brokers en masse.

### 2.1. Common liveness checks

- **Process status:** is the container/JVM still running? Container runtimes already detect main PID death, so probes need not needlessly mimic that.
- **Local progress/heartbeat** emitted by an internal broker component or properly designed sidecar: updating within deadline, threads/loops not deadlocked?
- **JVM GC, heap, deadlock/unresponsiveness:** do logs, thread dumps, GC pauses, and memory indicate the runtime stopped making progress?
- **TCP listener:** useful as a supplementary signal, though **an open socket checks only network/accept**, not healthy JMS processing.

**Anti-pattern:** defining liveness as “send a message to a second broker and wait for a DB update.” A DB outage would force broker A to restart even though process A is completely healthy, creating restart loops and prolonging journal recovery.

### 2.2. Why is an open TCP port insufficient?

~~~text
TCP connection to :61616 = success
       |
       +-- JVM acceptor open, yet auth rejects
       +-- Broker still finishing recovery/activation
       +-- Store full, persistent sends blocked
       +-- Target queue missing, role lacks send
       +-- Consumer/downstream DB down
~~~

TCP probes are useful as a **shallow check**, never as “business readiness” without JMS handshakes and routing checks. Likewise, a successful **curl /console** proves only that the web plane responds, not that Core/OpenWire acceptors can commit messages.

### 2.3. Restart is not the first remedy for every failure

Never auto-restart a broker solely because:

- Queue backlog grew due to slow consumers.
- DLQ grew due to malformed schemas.
- A broker is not live because it is the HA standby.
- Disk reached a watermark triggering producer backpressure.
- Temporary DNS/network loss hit a downstream service.
- JMX/Jolokia monitoring endpoint failed while messaging works normally.

In those cases, restarting hurts recovery time, triggers redeliveries, and risks duplicates. **Liveness failures must reflect restart-worthy process faults**, not events requiring business/operational investigation.

## 3. Readiness: define a concrete serving contract

Readiness answers: **should new workload be routed to this endpoint right now?** On a broker, bind it to a concrete data path, such as **producer persistent Core sends to `orders.commands.v1`**.

### 3.1. Readiness layers with different levels of confidence

| Check | What it proves | What it does NOT prove |
|---|---|---|
| **TCP connect** | Port/socket accepts connections at transport layer | JMS auth, TLS identity, queue send |
| **TLS handshake + broker authentication** | Protocol path and principal are valid | Destination permissions; persistent send commit |
| **JMS connection/session + browse test destination** | Broker executes basic JMS ops and matching browse permission | Send/consume rights on real queues, storage headroom, business outcome |
| **Persistent send/commit to dedicated probe queue** | Ingress and send transactions succeed on broker | Business consumers running; real queues properly routed/ACL'd |
| **Send + receive/commit on dedicated probe queue** | Internal JMS path can ingest and deliver messages | Real business flow processed |
| **End-to-end synthetic command via business handler** | Test flow reached observed outcome | Every real data type/context is error-free |

**Pick a probe strong enough for the goal** without blindly running full end-to-end synthetics every 5 seconds. Active probes generate messages and load; use dedicated queues, TTLs, rate limits, and auditing.

### 3.2. HA active/backup: ready by role

In Artemis or Classic HA topologies, a **backup/passive** broker can have a live process maintaining replication/recovery state while **not serving new workload** like the live/active node. When designing readiness:

- Separate node **role/activation state** from JVM health.
- A backup node **must not be restarted continuously** simply because data-plane readiness=false.
- Verify **service endpoints/client HA URIs** and load balancer routing direct traffic to the current live node.
- Do not assume all nodes in a cluster are interchangeable for every queue/address.

**Conclusion:** readiness is a contract between **a workload and a traffic endpoint**, not an absolute label across every node in an HA cluster.

### 3.3. Readiness under storage and flow control

A broker may authenticate JMS connections and browse queues fine while **persistent sends** block due to `storeUsage`, disk full, journal pressure, or `address-full-policy`. If the critical workload is persistent producers, connect+browse readiness must be labeled **shallow readiness**; pair it with storage/admission metrics or a send transaction on a probe queue for deeper checks.

Conversely, if a broker applies temporary backpressure while consumers continue **draining the backlog**, the right response may be **throttling ingress** rather than killing the broker. Distinguish:

- **Ready to read/drain:** consumers can receive/ACK.
- **Ready to accept new persistent writes:** producers can commit sends within SLO.
- **Ready for management:** operators can read JMX/Jolokia.

Never lump all three into a restart trigger.

## 4. Classic and Artemis: where to gather real facts

Both products provide **JMX management**, though MBean/attribute names and semantics differ. Never copy a Classic ObjectName to Artemis and conclude metrics vanished.

### 4.1. ActiveMQ Classic via JMX/console

Common Classic destination MBean attributes:

| Classic-style metric/MBean | Operational meaning |
|---|---|
| **QueueSize** | Messages currently managed by the queue at read time per version semantics |
| **EnqueueCount** | Cumulative queue entries per counters |
| **DequeueCount** | Cumulative queue exits/completions per counters |
| **InFlightCount** | Dispatched messages not yet ACKed |
| **ConsumerCount** | Consumers currently attached to the queue |
| **MemoryPercentUsage** | Destination memory usage pressure, not total backlog bytes |
| **Broker MemoryPercentUsage, StorePercentUsage, TempPercentUsage** | Whether memory/store/temp are nearing policy limits |
| **Network bridge/connector state** | Whether broker-to-broker links are connected/forwarding per topology |

Example ObjectName pattern (substitute broker name and escape destination if needed):

~~~text
org.apache.activemq:type=Broker,brokerName=<name>,
  destinationType=Queue,destinationName=<queue-name>
~~~

**`QueueSize = 0` does not prove all business work succeeded.** Messages may have expired, moved to DLQ, forwarded to another broker, or been ACKed prematurely before DB commit. `EnqueueCount` and `DequeueCount` are counters, not immutable business transactions across restarts or queue changes; understand resets and measurement windows for your version.

### 4.2. ActiveMQ Artemis via management

Artemis exposes queue/address/broker management through **JMX**, console/Hawtio/Jolokia, or management APIs depending on configuration. Useful signals:

| Artemis signal | Interpretation |
|---|---|
| **Queue message count** | Per-queue backlog |
| **Delivering count** | Messages currently delivering to consumers, not yet finalized by broker |
| **Consumer count** | Whether consumers are connected to the queue |
| **Messages added / acknowledged** | Ingress/egress counters; names/semantics may vary by version |
| **Scheduled/redelivery/DLQ counts** | Pending due to delay/retries or failures, not business success |
| **Address paging / disk usage / journal status** | Backpressure, storage risk, or recovery |
| **Broker activation/HA role** | Whether this node currently serves matching traffic |
| **Connection count / acceptor state** | Data-plane connectivity, does not prove business outcome |

Artemis uses **address/queue routing**: one address can bind multiple queues. Measuring an **overall address** does not replace checking the **target queue/subscription**; especially with `MULTICAST`, one slow subscription can hold a backlog while sibling subscriptions stay caught up.

### 4.3. Web Console and Jolokia are not default health endpoints

Some Classic/Artemis distributions bundle Jolokia under the web console; URL paths, authentication, and permissions vary by version. **Do not assume every broker exposes `/health/live` or `/health/ready` over HTTP on port 8161.** Such endpoints can be **custom-built** via sidecars/exporters/agents, distinct from the admin Web Console.

Keep JMX/Jolokia inside management networks with TLS and narrow permissions. For metric scraping, use read-only identities; never grant purge/move permissions just for monitoring. Jolokia scrape/credential errors signal **observability degraded** while the data plane may remain healthy.

## 5. Designing a health matrix for a Java/JMS flow

Suppose **orders-api** sends commands to Artemis **orders.commands.v1**, a worker processes them and writes **payment_results** in PostgreSQL; on exhausted retries, messages go to the DLQ. A proper health matrix classifies:

| Component | Liveness | Readiness | Business progress |
|---|---|---|---|
| **Orders Broker** | JVM/process and service threads | Core auth, queue, persistent send, storage headroom | Cannot itself prove `payment_results` committed |
| **Orders API producer** | App process | Accepts requests/commits outbox or sends JMS per contract | Publish/acceptance rate and order outcomes |
| **Payment worker** | Worker process/threads | Consumes queue, healthy DB/API dependencies | `paymentAttemptId` reaching verified `SUCCEEDED`/`FAILED` |
| **PostgreSQL** | DB process | Connections/transactions healthy | Records/payment states reaching business goals |
| **DLQ** | Not a process | Admin queue present per topology | DLQ count/age is a **failure signal**, not healthy throughput |

### 5.1. Why is `consumerCount > 0` insufficient?

A consumer can remain connected to the broker while:

- Blocked indefinitely on an HTTP API with no timeout.
- Retrying the same poison message in an endless rollback loop.
- Receiving and ACKing messages before committing to the DB.
- Deadlocked, thread-pool exhausted, or rate-limited.
- Reporting `consumerCount=1` yet processing 0 messages/minute while backlog climbs.

Measure **completion rate, duration, oldest unfinished age, retries/DLQ, and side-effect state**, not just connection counts.

### 5.2. Broker ready yet business stalled

~~~mermaid
flowchart LR
    P["Orders API<br/>send success"] --> B["Broker<br/>JMS ready"]
    B --> Q["Queue pending ↑"]
    Q --> C["Worker connected<br/>ConsumerCount=1"]
    C --> D["Downstream DB/API<br/>timeout"]
    D -. "No business commit" .-> O["Outcome stalled"]
~~~

The right fix is investigating the **worker/downstream** and retry/backoff logic—not restarting a healthy broker simply because the “payment processed” panel dropped to 0.

## 6. Java/JMS readiness probe: non-destructive read

The example below uses the **`javax.jms` (JMS 2.x) generation Artemis JMS client**. For Spring Boot 3/Jakarta Messaging, switch dependencies/imports consistently to **`jakarta.jms`** and the Artemis Jakarta client. For Classic, use the matching **ActiveMQ Classic JMS client**; never assume the Artemis client constructor connects to Classic OpenWire.

**Goal:** verify the broker accepts an **authenticated JMS connection** and a **`QueueBrowser`** creation on a dedicated probe queue **`ops.readiness`**. This is **shallow JMS readiness** and neither sends nor consumes business messages.

### 6.1. `BrokerReadiness.java`

~~~java
package com.example.monitoring;

import javax.jms.JMSContext;
import javax.jms.Queue;
import javax.jms.QueueBrowser;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class BrokerReadiness {
    public static void main(String[] args) {
        try {
            String url = required("MQ_URL");
            String user = required("MQ_USER");
            String password = required("MQ_PASSWORD");
            String queueName = required("MQ_PROBE_QUEUE");

            ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

            try (JMSContext ctx =
                    factory.createContext(user, password)) {

                Queue queue = ctx.createQueue(queueName);

                // Browser does not remove/ACK messages in the queue.
                // Having browse rights without send rights is possible.
                QueueBrowser browser = ctx.createBrowser(queue);
                try {
                    // Do not call receive(), do not iterate bodies.
                    // Creating the browser tests a JMS path
                    // and permissions per provider/broker policy.
                    System.out.println("JMS_READINESS_OK");
                } finally {
                    browser.close();
                }
            }
        } catch (Exception failure) {
            System.err.println(
                "JMS_READINESS_FAIL: "
                + failure.getClass().getSimpleName());
            System.exit(2);
        }
    }

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.trim().isBlank()) {
            throw new IllegalArgumentException(
                "Missing environment variable: " + name);
        }
        return value;
    }
}
~~~

**Conditions for meaningful results:**

- **`ops.readiness`** must be pre-provisioned on the target broker with the routing the probe is allowed to inspect. If auto-creation is enabled, calling **`createQueue/createBrowser`** may interact with auto-create depending on config, hiding missing-queue issues. Verify provisioning separately via management or disable auto-create in labs.
- The probe account needs **browse permission only on the test queue**, not broker-wide admin rights and not access to sensitive payloads.
- **`JMSContext`** closes on exit; never leak connections/sessions from `kube exec` probes.
- Configure **Artemis client connect/call timeouts per version** along with an external probe timeout. A hanging call must never let readiness probes pile up processes.
- **Passing does not prove persistent send**, business consumers, or downstream DB/API health.
- On Java 11+, **`String.isBlank()`** works; on Java 8, use **`trim().isEmpty()`**.

**Expected outcome:** exit **0** when creating the JMS context and browser on the probe queue succeeds; exit **2** on caught failures. Skipping body iteration intentionally keeps the probe lightweight and avoids touching queued payloads.

### 6.2. Readiness must never use administrator credentials

Probes execute frequently and logs may be collected centrally. Assign a narrow principal for **`ops.readiness`**. If you need to test producer **send capability** instead of browse, use a **separate probe queue** with dedicated send/browse/consume rights rather than granting admin privileges to the running probe.

**Never attach an `AUTO_ACKNOWLEDGE` consumer to a business queue just to check readiness.** A single successful receive will steal a production message.

### 6.3. Do not confuse broker readiness with TCP status

Example:

~~~text
tcp://broker:61616   → connect success
JMS auth             → fails due to expired credential
QueueBrowser         → cannot run

Conclusion:
  TCP reachable = TRUE
  JMS readiness for specific principal/queue = FALSE
  Broker JVM may still be alive
~~~

When a dashboard only checks **tcpSocket UP**, label it **transport reachability**, not **broker fully ready**.

## 7. K8s probes: right signal, right automated consequence

Kubernetes provides **`startupProbe`**, **`livenessProbe`**, and **`readinessProbe`**, with different consequences:

- **`startupProbe`** grants the process time for startup/journal recovery before enabling the other probes.
- Repeated **`livenessProbe`** failures cause kubelet to **restart the container**.
- **`readinessProbe`** failures mark the Pod **NotReady**, stopping Services from routing new connections to that Pod when applicable; it **does not kill the broker**.

`Readiness=false` **does not always sever existing TCP/JMS connections**. Clients use long-lived connections, prefetch, and failover URIs; test how they behave when a Pod turns NotReady. In StatefulSets/HA, standby readiness differs from live nodes and must reflect role.

### 7.1. Kubernetes Pod/container fragment example

~~~yaml
# Container spec fragment only, NOT a complete Deployment.
# Container image must include JRE, probe JAR/dependencies, and MQ_* env vars.
ports:
  - name: core
    containerPort: 61616

startupProbe:
  tcpSocket:
    port: core
  periodSeconds: 5
  failureThreshold: 60

livenessProbe:
  tcpSocket:
    port: core
  periodSeconds: 30
  timeoutSeconds: 2
  failureThreshold: 5

readinessProbe:
  exec:
    command:
      - java
      - -cp
      - /opt/probes/*
      - com.example.monitoring.BrokerReadiness
  periodSeconds: 30
  timeoutSeconds: 8
  failureThreshold: 3
  successThreshold: 2
~~~

This is a **bounded lab baseline**. TCP liveness **detects only an unreachable port**, missing certain thread deadlocks; it can also restart a broker if a listener closes briefly during recovery. In production, substitute a verified **local broker progress signal** if available, avoiding restarts driven by external dependencies. Never assume ActiveMQ provides built-in HTTP **`/live`** or **`/ready`** endpoints.

**Exec readiness requires the Java class and JMS client libraries to be packaged** inside the image; missing files cause kubelet exec errors, not broker faults. Set probe timeouts longer than typical JVM startup plus internal JMS timeouts, yet keep them bounded; avoid spawning fresh JVMs too frequently across hundreds of Pods. At scale, prefer a long-running local health endpoint/sidecar with explicit rate limiting.

### 7.2. Never use a synthetic business test as liveness

If readiness **sends and receives a message on a dedicated queue**, marking NotReady under storage failures makes sense for producers. Using that same check for **liveness**, however, can trigger restart storms right when the broker is recovering or under store pressure. An end-to-end synthetic hitting a real database/API **must never** trigger automated broker kills.

### 7.3. NetworkPolicy and management endpoints

JMS health probes should use internal broker paths with least-privilege credentials. **Never expose console/JMX/Jolokia publicly** just so kubelet or load balancers can run health checks. For custom exporters/HTTP endpoints, bind private/management interfaces, require authentication, and enforce NetworkPolicies restricting approved callers.

## 8. Synthetic JMS: separating data-plane smoke tests from business-flow tests

To prove broker **send+receive+ACK/commit** end-to-end, use a dedicated **`ops.synthetic.loopback`** queue. This is a **data-plane** test—stronger than browse, yet **still not proving payment/order business handlers are running**.

### 8.1. Why must probes be isolated?

- Every check creates a real message. Using a business queue risks unintended side effects.
- Concurrent probes need distinct **`probeId`** values so they do not consume each other's messages.
- TTL/cadence must bound backlog, DLQ accumulation, and storage overhead.
- Probe payloads should be tiny and free of PII or credentials.
- Probes use transactions for both send and receive so uncommitted sends never report success.

### 8.2. `ArtemisSyntheticLoopback.java`

~~~java
package com.example.monitoring;

import java.util.UUID;
import javax.jms.DeliveryMode;
import javax.jms.JMSConsumer;
import javax.jms.JMSContext;
import javax.jms.Message;
import javax.jms.Queue;
import javax.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ArtemisSyntheticLoopback {
    public static void main(String[] args) throws Exception {
        String url = required("MQ_URL");
        String user = required("MQ_USER");
        String password = required("MQ_PASSWORD");

        String probeId = UUID.randomUUID().toString();
        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory(url);

        try (JMSContext ctx = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            Queue queue = ctx.createQueue("ops.synthetic.loopback");
            String selector = "probeId = '" + probeId + "'";
            JMSConsumer consumer = ctx.createConsumer(queue, selector);

            try {
                TextMessage testMessage =
                    ctx.createTextMessage("synthetic-test");
                testMessage.setStringProperty("probeId", probeId);

                ctx.createProducer()
                   .setDeliveryMode(DeliveryMode.PERSISTENT)
                   .setTimeToLive(30000L)
                   .send(queue, testMessage);

                // Send transaction must commit before receive.
                ctx.commit();

                Message received = consumer.receive(5000L);
                if (received == null
                        || !probeId.equals(
                            received.getStringProperty("probeId"))) {
                    ctx.rollback();
                    throw new IllegalStateException(
                        "Synthetic loopback did not complete");
                }

                ctx.commit();
                System.out.println(
                    "SYNTHETIC_JMS_OK probeId=" + probeId);
            } catch (Exception failure) {
                ctx.rollback();
                throw failure;
            } finally {
                consumer.close();
            }
        }
    }

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.trim().isBlank()) {
            throw new IllegalArgumentException(
                "Missing environment variable: " + name);
        }
        return value;
    }
}
~~~

**A PASS result** proves one round-trip on **`ops.synthetic.loopback`** succeeded within the timeout; it **involves no business workers**, skips real queues/addresses, does not check the DB, and does not guarantee latency for all JMS clients.

**Operational notes:**

- Pre-provision the test queue on the right broker with dedicated sender/consumer rights; avoid accidental auto-creation.
- The test account must lack permission to send to payment queues or DLQs.
- The 30-second TTL limits buildup if consumers/probes fail; verify expiry policies so expired probe messages do not pollute business DLQs.
- A **committed JMS send** followed by a failed receive does not remove the message from the queue; selectors and TTL contain impact, though cleanup/metrics still matter.
- A probe failing right after send commit leaves a test message behind; never reuse `probeId` as a business ID.
- Do not run this every second across thousands of Pods. Run it as a **scoped synthetic per broker/route** with budgeted cadence and cost.
- When receive commit fails with an uncertain result, report probe inconclusive/fail and inspect the queue; never claim the message was ACKed.


## 9. Business progress: measure business outcomes, not just JMS ACKs

The deepest signal lives not inside the broker, but in **business state transitions**. Example order-and-payment flow:

~~~mermaid
flowchart LR
    REQ["Order request"] --> OB["Outbox / command accepted"]
    OB --> Q["JMS order/payment queue"]
    Q --> W["Payment worker"]
    W --> DB["Payment result committed"]
    DB --> DONE["Order marked terminal"]
    W --> RETRY["Retry / DLQ / reconcile"]
    RETRY -. "Not yet success" .-> DONE
~~~

A successful producer send confirms **ingress** into the broker under send rules; a consumer ACK confirms broker-level message completion. Yet business SLOs care whether the **order/payment reached a terminal state**. Measure at checkpoints keyed by **business ID** and **authoritative terminal states**.

### 9.1. Minimal metric set per flow

Four recommended metric groups, illustrated for **`order-to-payment`**. These names are **custom application metrics**, not built-in MBean or Prometheus metrics from Classic/Artemis.

| Proposed metric | Type | Recording rule | Meaning |
|---|---|---|---|
| **`business_flow_accepted_total`** | Counter | After durable acceptance of work, e.g., DB outbox commit | Logical work items entered the pipeline |
| **`business_flow_terminal_total`** | Counter, labeled `outcome` | After durable write of terminal state `SUCCEEDED`/`DECLINED`/`CANCELED` | Work items that actually finished |
| **`business_flow_oldest_unfinished_age_seconds`** | Gauge | Maximum age of accepted items lacking a terminal outcome | Whether real work is stuck too long |
| **`business_flow_inflight_count`** | Gauge | Business IDs accepted yet non-terminal per durable store | Domain-level backlog size |
| **`business_flow_completion_latency_seconds`** | Histogram | From `accepted_at` to `terminal_at` per business ID | End-to-end p95/p99 for SLOs |
| **`business_flow_duplicate_suppressed_total`** | Counter | Consumer skipped duplicate delivery via inbox/unique constraint | Retry/redelivery indicator |
| **`business_flow_reconciliation_pending_count`** | Gauge | External side effects with unresolved outcomes | Catches “unknown” states masked by ACKs |
| **`business_flow_dlq_total`** | Counter | When messages hit DLQ or cases appear in broker management | Error paths occurring |

**Counting rule:** if the same **`paymentAttemptId`** is delivered three times yet commits one terminal outcome, **`business_flow_terminal_total`** increments **once** for that logical operation. **`messages_received_total`** may increment three times; the two metrics must have distinct names and semantics.

### 9.2. Source of truth is committed data

Example using a domain table:

~~~sql
CREATE TABLE payment_attempts (
    payment_attempt_id TEXT PRIMARY KEY,
    accepted_at TIMESTAMPTZ NOT NULL,
    terminal_at TIMESTAMPTZ,
    status TEXT NOT NULL,
    CHECK (status IN (
        'PENDING', 'PROCESSING',
        'SUCCEEDED', 'DECLINED', 'CANCELED', 'UNKNOWN'
    ))
);

CREATE INDEX payment_attempts_unfinished
    ON payment_attempts (accepted_at)
    WHERE terminal_at IS NULL;
~~~

Query to inspect business backlog (PostgreSQL):

~~~sql
SELECT
    COUNT(*) AS unfinished_count,
    COALESCE(
        EXTRACT(EPOCH FROM now() - MIN(accepted_at)),
        0
    ) AS oldest_unfinished_age_seconds
FROM payment_attempts
WHERE terminal_at IS NULL;
~~~

This table/query reflects a **domain contract**: adapt if **`UNKNOWN`** or **`CANCELED`** carry different semantics in your system. Do not assign `terminal_at` to `UNKNOWN` if a payment provider still needs reconciliation. On large tables, querying every few seconds adds DB load; prefer controlled aggregates/indexes/caches/exporters and sensible scrape intervals.

### 9.3. Increment completion counters after durable commits

~~~text
Consumer receives commandId=pay-105
  → check inbox/idempotency
  → execute authorized processing
  → DB transaction writes terminal result
  → DB COMMIT succeeds
  → record business terminal metric
  → JMS receive transaction COMMIT/ACK
~~~

A failure window exists between **DB commit** and **JMS ACK**. Crashing right after DB commit triggers redelivery. Consumers using **inboxes/unique keys** prevent duplicate effects. In-memory counters can be lost on process crashes; therefore, **dashboard metrics must never replace the database in reconciliation**. When SLOs need exact counts, aggregate from terminal rows/events with stable IDs or duplicate-safe metric pipelines.

### 9.4. Zero throughput with no work is normal

A worker processing zero messages for 20 minutes can be completely healthy when **`accepted_total` is flat**, **`inflight_count=0`**, and **`oldest_unfinished_age_seconds=0`**. Never write a standalone rule:

~~~text
processed_per_second == 0  ⇒  error
~~~

Use instead:

~~~text
Pending work exceeds SLO
AND
no terminal outcome progress over a reasonable window
⇒
suspect business flow stalled
~~~

For scheduled workflows, expected progress may stem from an **expected schedule** rather than a pending queue. For instance, “nightly report sent before 07:00” requires a deadline metric and job completion state; do not assume a broker queue alone tells you work is due.

## 10. Prometheus/SLO: conditional alerts to avoid false alarms

Metrics in section 9 are **custom metrics** defined by your app/exporter with a stable **`flow`** label. The PromQL expressions below are **templates to adapt to your actual metrics system**, and will not work until those exact metric names and labels are emitted.

### 10.1. Alerting when a business flow truly stalls

~~~yaml
groups:
  - name: business-messaging
    rules:
      - alert: PaymentFlowStalled
        expr: |
          (
            business_flow_oldest_unfinished_age_seconds{
              flow="order-to-payment"
            } > 300
          )
          and on(flow)
          (
            increase(business_flow_terminal_total{
              flow="order-to-payment",outcome="committed"
            }[10m]) == 0
          )
        for: 5m
        labels:
          severity: critical
          service: payments
        annotations:
          summary: "Payment flow has work older than 5 minutes with no progress"
          description: "Check consumers, DB/API, retries, DLQ, and commits."
~~~

**Exact explanation:**

- **`oldest_unfinished_age_seconds > 300`** ensures work older than 5 minutes exists; idle queues/processes do not trigger it.
- **`increase(terminal_total[10m]) == 0`** confirms zero matching terminal outcomes over 10 minutes.
- **`for: 5m`** requires persistence to suppress brief jitter.
- **`on(flow)`** joins both series by `flow`; with multiple tenants/regions, include meaningful dimensions or aggregate explicitly to avoid mismatches.
- Label **`outcome="committed"`** is an example convention; production must specify which terminal outcomes count as progress. If **`DECLINED`** is a valid payment result, include it as a terminal outcome rather than dropping it from progress metrics.

**Important:** export counters **even when zero** so PromQL does not stay silent on missing series. If metrics go missing, maintain a dedicated alert for **telemetry missing/exporter down**; never interpret “no series” as success.

If your **`business_flow_terminal_total`** has no `outcome` label and counts all terminal states, drop the outcome filter. If multiple outcomes exist, **`sum by(flow)`** over valid outcomes before checking `increase`; never copy the rule blindly onto a different data model.

### 10.2. Tracking ingress, terminal throughput, and backlog age

~~~promql
# Logical work acceptance rate (not JMS delivery attempts).
sum by (flow) (
  rate(business_flow_accepted_total[5m])
)

# Logical work completion rate.
sum by (flow) (
  rate(business_flow_terminal_total[5m])
)

# Oldest unfinished work item.
max by (flow) (
  business_flow_oldest_unfinished_age_seconds
)

# Work items awaiting terminal result.
sum by (flow) (
  business_flow_inflight_count
)
~~~

**Never subtract two counters assuming the result equals exact pending items**, because counters reset on process restarts, deliveries duplicate, cancellations/expirations occur, or scrapes drop. Compute the inflight gauge from an agreed **domain state**, not merely raw JMS queue depth.

### 10.3. Broker readiness and telemetry health are separate alerts

Common Prometheus signals that must be named properly:

- **`up == 0`** for a scrape target means only that **Prometheus failed to scrape the target**. If the exporter/Jolokia breaks while the data plane is healthy, that is a telemetry outage, not broker liveness.
- A **readiness gauge** should reflect a specific contract: **`broker_ready_for_orders_persistent_send`** instead of vague **`broker_up`**.
- **Queue pending age** and **DLQ ingress rate** are broker/domain signals, not triggers for liveness restarts.
- **`business_flow_oldest_unfinished_age_seconds`** exceeding SLO requires opening a business-flow incident even while `broker_ready` stays 1.

Example tiered alert suite:

| Alert | Expected cause | Initial action |
|---|---|---|
| **BrokerProcessDead** | JVM/container dead | Check restart/crash recovery and HA |
| **BrokerJmsNotReady** | Auth/TLS/queue, role, admission, or storage | Stop routing new traffic and investigate |
| **BrokerStoreNearFull** | Backlog or disk growth | Throttle ingress, recover consumers, capacity plan |
| **BusinessFlowStalled** | Work past SLO with zero outcome progress | Investigate end-to-end worker/DB/API |
| **BusinessDLQGrowing** | Prolonged retry failures, poison messages | Analyze root cause; avoid bulk replay |
| **MonitoringScrapeMissing** | Exporter/Jolokia/ACL/network scrape error | Restore observability separately |
| **SyntheticLoopbackFailed** | JMS send/receive probe failed | Check probe queue and broker data plane |

Do not mark every alert `severity=critical`. A scrape outage can be a warning, whereas **stalled business side effects** with backlog older than SLO are critical.

### 10.4. Pick SLOs from business needs, not arbitrary round broker numbers

Example definition:

~~~text
SLI: elapsed time from paymentAttemptId accepted_at
     to terminal_at of a durable business outcome.

SLO: 99% of payment attempts complete within 120 seconds
     over a rolling 7 days, excluding states explicitly
     requiring investigation per domain contract.

Immediate incident signal:
     oldest unfinished > 300 seconds
     with zero completions over 10 minutes.

Trend signals:
     rising p95/p99 end-to-end latency,
     sustained ingress > terminal throughput,
     rising DLQ/reconciliation pending.
~~~

**SLI/SLO and alerts** serve different roles. An SLO may tolerate a small tail of slow requests, while an alert on oldest age lets ops intervene early. Choose windows **matched to business deadlines and traffic patterns**; never hardcode “5 minutes” across deliveries, notifications, and payments alike.

## 11. Synthetic business flow: measuring across producer, broker, and consumer

The **JMS loopback** in section 8 checks only a probe queue. If your goal is “a test order traverses the system and records an outcome,” you need a **synthetic business transaction** running along the real processing path **without causing real-world side effects**.

### 11.1. Safe model

~~~mermaid
sequenceDiagram
    participant S as Synthetic runner
    participant P as Producer/outbox
    participant M as Broker
    participant W as Real business worker
    participant D as Isolated test datastore
    S->>P: TestOrder(syntheticId)
    P->>M: Publish command synthetic=true
    M->>W: Deliver via real route
    W->>D: Write test outcome, no real charge
    D-->>S: Terminal outcome by syntheticId
    S->>S: PASS if matching ID, status, and deadline
~~~

**Critical condition:** merely setting **`synthetic=true`** in a payload **does not make it safe** if downstream consumers still call external APIs. You need test accounts/sandbox providers, idempotency, and guards around every external side effect. Never let a synthetic command send real emails, charge real money, or ship real inventory.

### 11.2. Defining pass/fail

A synthetic passes only when:

1. Runner records **`syntheticId`** and start timestamp, submitting the test item via the real ingress path.
2. Producer/outbox publish commits or the durable source accepts the job.
3. The real business consumer receives/validates/handles the message.
4. The test outcome **commits to the authoritative observable store** with the matching `syntheticId`.
5. The outcome meets the **deadline**, e.g., 20 seconds in sandbox or a safe production-synthetic threshold.
6. No duplicate side effects, DLQ routing, or invalid results were ignored to force a PASS.

On FAIL, record the **last successful stage**, correlation ID, broker/queue name, timeouts, and retry attempts; never endlessly retry with a **new `syntheticId`** so dashboards falsely report continuous progress.

### 11.3. Test commands do not replace business instrumentation

A synthetic running every 5 minutes can still PASS while another production schema version fails 100% of real messages. Combine:

- **Synthetics** to prove one canonical E2E path works.
- **Real traffic metrics** to catch stalled segments/tenants/schemas.
- **DLQ/expiry/reconciliation** to watch error branches.
- **Business state** to verify outcomes rather than just JMS ACKs.

Synthetics are **supplementary evidence**, not certification that every real message succeeded.

## 12. Multiple brokers, queues, or tenants: per-path health

A multi-broker topology might look like:

~~~text
Orders Classic A
    → network bridge (store-and-forward)
    → Orders Classic B
    → Consumer
    → Database

Payments Artemis
    → Billing worker
    → Payment provider
~~~

Never put up a single **ALL BROKERS UP** badge and assume both order and payment flows are healthy.

### 12.1. Dependency-based health graph

| Component | Reasonable signal | When failing |
|---|---|---|
| **Classic A liveness** | JVM process/heartbeat | May need broker restart/recovery |
| **Classic A readiness** | OpenWire auth + send route + store headroom | New producers must throttle/reroute |
| **Classic A→B bridge health** | Bridge connected, demand present, forward rate | Check connectors, remote consumers, TTLs |
| **Classic B readiness** | JMS consume path for workers | Reflects only path B, not DB outcomes |
| **Orders business progress** | `orderId` terminal outcome, backlog age | Investigate bridge/consumer/DB by stage |
| **Artemis Payments readiness** | Core/TLS/auth, address/queue, persistent send | Payments ingress failure |
| **Payments business progress** | `paymentAttemptId` terminal outcome and reconciliations | Worker/API/DB or idempotency failure |

**A connected network bridge does not prove demand exists.** Classic demand forwarding holds pending messages on A when B has no consumers; that may be intended policy or a business-progress outage depending on expectations.

### 12.2. App-wide readiness can differ by broker

A Java app using both **`ordersConnectionFactory`** and **`billingConnectionFactory`** might still serve read-only Orders APIs while Billing is down. Making app readiness = “both Orders and Billing must be UP” causes orchestrators to pull healthy instances out of Services, taking down unaffected Orders features.

Design readiness around each **endpoint/workload's critical path**, or split Deployments/Services when dependencies differ. On a single-node StatefulSet broker, `readiness=false` leaves the Service with zero endpoints, so client retries/HA behavior must be planned ahead rather than “removing traffic” blindly.

## 13. Diagnostic runbook: from symptom to fault layer

### 13.1. Case A — Process alive, JMS readiness failing

1. Verify **JVM/process liveness** and broker role (live/backup/recovery).
2. Check the **exact listener/port/protocol**, DNS, TLS handshakes, and credentials.
3. Verify which queue and principal the probe uses; did browse permissions change?
4. Check broker **journal/paging/store/temp usage**, free disk, and flow control.
5. If recovering, check startup duration and `startupProbe` grace period.
6. Verify queue topology/auto-create; never “fix” by granting admin wildcards.
7. Restart only with evidence that the process cannot recover; if the fault is TLS/ACL/disk, fix that layer directly.

**Never** let a probe with a misconfigured password restart every broker Pod.

### 13.2. Case B — Readiness PASSES yet business progress FAILS

1. Does real work exist? Check **`accepted_total`**, **`inflight_count`**, and **`oldest_unfinished_age`**.
2. Verify exact destination/queue/subscription names on the right broker.
3. Read **pending, delivering/inflight, `consumerCount`, enqueue/dequeue**.
4. Inspect worker thread pools, processing latency, timeouts, DB locks, and external APIs.
5. Determine whether consumers **ACK before** or **after business commit**.
6. Inspect retries/redeliveries and DLQs; classify poison messages/schemas.
7. Reconcile by business ID and confirm terminal outcomes before declaring recovery.
8. Leave the broker running if it operates normally; fix consumers/downstream or flow control.

**Classic pattern:** broker UP, `QueueSize=50,000`, `consumerCount=2`, yet **`terminal_total` flat** and oldest age past deadline. The bottleneck is almost certainly the processing pipeline, not the network to the broker.

### 13.3. Case C — Business metrics show “no data”

Distinguish three states:

- **No traffic expected:** zero accepted tasks, `inflight=0`; processed rate=0 is valid.
- **Telemetry missing:** Prometheus stopped scraping the exporter or metric series vanished; never assume business is healthy.
- **Flow stalled:** unfinished work exists, age is rising, and terminal outcomes stay flat.

Alert separately on **metric availability**; never backfill missing metrics with 0 on dashboards and declare the flow either stalled or healthy.

### 13.4. Case D — Broker NotReady while consumers are draining

A broker blocking writes due to storage pressure while consumers keep ACKing backlog can make Kubernetes `readiness=false` stop new producer writes—which **can be healthy protective behavior**. Restarting the broker immediately wastes the drain window and triggers redeliveries.

Check:

- Is the readiness failure scoped to the **producer write path** or the read path too?
- Are consumers reducing `QueueSize`/oldest age?
- Is storage headroom recovering as ACKs advance?
- Do clients have a safe alternate HA path?
- Do producers need rate limits or does disk need expansion?

The right call may be **throttle ingress, let consumers drain, and monitor recovery**.

## 14. Lab exercises with acceptance criteria

### Lab A — TCP port UP, JMS auth failing

1. Start an Artemis or Classic sandbox; confirm the TCP protocol listener is open.
2. Verify connectivity with a TCP probe.
3. Supply bad probe credentials to **`BrokerReadiness`**.
4. Observe TCP still UP while Java readiness FAILS.
5. Restore minimal valid credentials and verify PASS.

**Pass:** explain why transport reachability differs from authenticated JMS readiness, and why brokers must not restart on bad secrets.

### Lab B — Broker process alive, consumers stopped

1. Producer sends test commands with stable **business IDs**.
2. Stop consumers while keeping the broker running.
3. Observe JMS probe PASS while queue pending/oldest age grow.
4. Observe **business terminal outcomes** stay flat.
5. Restart consumers and reconcile terminal outcomes and backlog age.

**Pass:** demonstrate business progress failure despite healthy broker liveness and readiness.

### Lab C — Zero traffic for 30 minutes

1. Stop the test producer and drain all backlog.
2. Verify **`unfinished_count=0`**.
3. Keep consumers running with processed rate=0.
4. Verify **`PaymentFlowStalled`** does not fire.
5. Intentionally create an overdue work item and confirm the rule fires only when both old work and zero progress hold simultaneously.

**Pass:** distinguish normal idle time from stalled work.

### Lab D — Synthetic loopback bypasses business workers

1. Provision **`ops.synthetic.loopback`**.
2. Run **`ArtemisSyntheticLoopback`** and observe PASS.
3. Stop the real payment worker.
4. Re-run loopback; it still PASSES.
5. Read `business_flow` metrics and verify backlog/domain outcomes are stalled.

**Pass:** demonstrate synthetic JMS data-plane PASS **does not** prove business E2E PASS.

### Lab E — Uncommitted transactions and false ACKs

1. In sandbox, write a test consumer that receives messages while its DB transaction intentionally rolls back.
2. Compare two versions: (a) consumer ACKs/returns before DB commit; (b) executes transaction/idempotency properly before JMS ACK.
3. Observe in (a) that the queue shrinks with zero terminal results.
4. Observe in (b) retries/redeliveries and one accurate terminal result per business ID.
5. Document failure windows and authoritative outcome sources.

**Pass:** never treat `DequeueCount` as the sole metric of business success.

### Lab F — HA standby is not a dead broker

1. In a supported HA sandbox topology, start a backup-role node.
2. Confirm JVM/process is alive while not serving the live data plane per contract.
3. Check role-aware readiness; ensure liveness does not loop-restart the backup.
4. Perform a controlled failover and watch the activated node become ready.
5. Inspect redeliveries and pending messages after failover.

**Pass:** separate process liveness from **serving-role** readiness.

### Lab G — Store pressure triggers producer backpressure

1. Use a sandbox broker with an intentionally small quota, **without filling real host disk**.
2. Send persistent messages under rate limits while throttling consumer throughput.
3. Observe store/page usage, send latency, or policy blocking.
4. Keep consumers draining and watch `QueueSize`/oldest age drop.
5. Throttle ingress or restore quota rather than restarting/purging first.

**Pass:** producer readiness can degrade from storage pressure while liveness stays healthy.

### Lab H — Exporter down while broker keeps serving

1. Run a Classic/Artemis broker with active JMS producer/consumer traffic.
2. Stop the exporter/Jolokia scrape or rotate read-only monitoring credentials in sandbox.
3. Observe **Prometheus `up=0`** while the JMS data path still PASSES.
4. Restore the exporter; ensure the alert classifies as **monitoring degraded**, not business down.
5. Confirm management endpoints were not exposed publicly to “fix scraping.”

**Pass:** separate observability failures from liveness, readiness, and business outcomes.

## 15. Pre-production health check readiness checklist

- [ ] Separate definitions exist for **liveness**, **workload-scoped readiness**, and **business progress**.
- [ ] Liveness does not depend on DB/API/peer brokers to prevent restart cascades.
- [ ] TCP listener checks are labeled reachability, never end-to-end success.
- [ ] Readiness verifies protocol, credentials, role, destination, and persistent write capability where needed.
- [ ] Passive/backup HA nodes do not restart endlessly just for not holding the live role.
- [ ] Console/Jolokia HTTP responses are never assumed to prove JMS data-plane readiness.
- [ ] Probe credentials hold least-privilege rights, no admin wildcards, and never consume business queues.
- [ ] Synthetic JMS uses dedicated queues, unique probe IDs, and controlled TTLs/cadences/cleanup.
- [ ] Synthetic business probes traverse real handlers safely without real side effects.
- [ ] Business-ID metrics exist for post-commit terminal outcomes and oldest unfinished age.
- [ ] Processed rate = 0 alerts only when work exists per contract and breaches SLO.
- [ ] Separate **telemetry missing/exporter down** alert exists instead of silently failing or assuming health.
- [ ] Broker queue metrics, DLQs, retries, `consumerCount`, inflight, storage, and business metrics are correlated.
- [ ] K8s `readiness=false` is not confused with killing Pods; liveness includes restart budgets and startup grace.
- [ ] Long-lived JMS connections, routing/HA, and Service endpoint changes have been fault-tested.
- [ ] Dedicated runbooks cover dead processes, data-plane not ready, stalled business flows, and scrape failures.
- [ ] SLOs measure business **`accepted_at` to `terminal_at`**, not just JMS ACKs.
- [ ] Tested idle, backlog, bad credentials, storage pressure, consumer down, and failover scenarios in sandbox.

**Conclusion:** An **alive** broker means the process has not hit a fault requiring a restart; a **ready** broker means a specific JMS path can serve clients under its active role and resource limits; an **active business flow** is proven only when business IDs reach **durably recorded terminal outcomes within SLO**. On ActiveMQ Classic and Artemis, combine **JVM/process signals, JMS probes, broker management metrics, and application outcome metrics**, and never let a single TCP/JMX check or ACK count stand in for all three. Separating these three levels ensures the right response: **restart when the runtime cannot recover, shed/reroute traffic when the broker is not ready, and investigate consumers/downstream systems when business work stalls**.
