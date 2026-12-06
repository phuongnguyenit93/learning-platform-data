# Artemis Federation, Mirror, and Differences from HA Replication

## 1. Three Mechanisms That Connect Brokers Yet Serve Three Different Goals

Suppose an enterprise runs **broker A** in the North datacenter and **broker B** in the South datacenter. The Inventory service on B needs to process jobs sent to A; meanwhile operations wants a copy of data in a second region for disaster recovery. Those two needs are **not** one single problem.

In Apache ActiveMQ Artemis, three concepts must be separated:

- **Federation**: connects **independent** brokers to forward messages based on **demand** and **policies**. Queue federation focuses on sharing work across queues; address federation focuses on delivering messages to interested subscriptions on another broker.
- **AMQP Mirror**: connects independent brokers to **mirror specific resource and message events** over an AMQP link—such as queue creation, message sends, and ACKs—per feature/configuration. Mirroring typically supports broker data replication, workload migration, or controlled disaster recovery plans.
- **HA Replication**: a **primary** replicates required storage state to a **backup** within one high-availability pair so the backup can **activate and take over** when the primary stops serving. This is not two independent active brokers concurrently processing the same queue.

~~~mermaid
flowchart TB
    subgraph FED["Federation: independent brokers, demand-based routing"]
      FP["Producer"] --> FB["Broker B: queue orders.work"]
      FB -. "Federated consumer / demand" .-> FA["Broker A: queue orders.work"]
      FA --> FC["Inventory consumer on A"]
    end
    subgraph MIR["AMQP Mirror: mirrors operations"]
      MP["Producer"] --> MA["Broker A"]
      MA == "Mirror events via AMQP" ==> MB["Broker B"]
      MA --> MCA["Local clients A"]
      MB --> MCB["Remote clients / DR"]
    end
    subgraph HA["HA replication: primary + standby"]
      HP["Clients"] --> HPR["Primary (active)"]
      HPR == "Replicated broker state" ==> HB["Backup (passive)"]
      HB -. "Active only after failover" .-> HP
    end
~~~

The diagram shows **roles** only, without promising identical routing, latency, or automatic switchover across every configuration. In federation, read the "upstream" direction from **where configuration lives and where demand originates**, not solely from arrow directions in a diagram.

This lesson belongs to the **Multi-Broker Connections** chapter of module **INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ**. Its scope covers queue/topic forwarding, routing, consistency, acknowledgment, failover, reliable broker operations, and Java JMS verification. **Do not use the term "replication" loosely** to imply all three mechanisms share the same semantics.

## 2. Quick Decision Matrix: Demand, Copies, and Data Ownership

| Criterion | Artemis Federation | AMQP Mirror | HA Replication |
| --- | --- | --- | --- |
| Goal | Scale connectivity/consumption across brokers | Sync/replicate broker activity over a mirror link | High availability for one logical broker service |
| Model | Multiple **independent** brokers with policies | **Independent** brokers with an AMQP link | One **active primary** and backup receiving state copies |
| Message transfer trigger | **Demand and include/exclude policies** | **Source events + mirror config** | Broker state changes for replication |
| ANYCAST work queues | Can route work to consumers on another broker | Can mirror message state on target; not load-sharing by default | Backup **does not concurrently consume** primary's queue |
| Topic/MULTICAST | Address federation per subscriber demand | Mirrors data/operations per policy; must understand ACKs | Backup holds state for takeover |
| ACK | Consumer ACK ties to forwarded message | Can mirror acknowledgments when enabled | ACK/journal state stays consistent per HA protocol |
| Can target broker run independently? | Yes | Yes, under consistent operational policies | Backup is usually **passive** before failover |
| Link breaks | Remote demand unserved; backlog stays at ingress | Mirror lag/backlog or disconnect per policy/durability | Backup activation per HA/quorum/fencing |
| Auto-failover for JMS clients? | **Not automatic** via federation alone | **Not automatic** via mirror alone | Can pair with client failover when HA is configured properly |
| Business exactly-once guarantee? | No | No | No; still need idempotency for retries/UNKNOWN commits |

**Federation is not mirroring:** forwarding a message from queue B to consumer A does not create **two independent work copies**. **Mirror is not HA replication:** holding mirrored events on broker B does not automatically elect B primary over A, nor form an atomic commit transaction across both brokers. **HA replication is not active-active load balancing** on the same queue.

### Three Questions Before Choosing

1. **Do workers in another region need to pull jobs from the origin broker?** Evaluate **queue federation** first.
2. **Do topic subscriptions in another region need events when demand exists?** Evaluate **address federation**.
3. **Do you need a standby broker holding state to take over a failed primary?** Evaluate **HA replication**; if an independent DR copy in another region is also needed, evaluate **AMQP Mirror** with explicit cutover/reconciliation design.

Large architectures may combine mechanisms across layers, but **never enable federation + mirror on the same address flow without analyzing duplicates, ACKs, loops, and ownership**.

## 3. Federation: Which Broker Opens the Link, and Where Is Demand?

Artemis federation consists of **upstream/downstream federation definitions** and **address/queue policies**. In the clearest example, broker **A** has local consumers and wants to pull messages from broker **B**.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Inventory consumer on A
    participant A as Broker A (downstream consumer side)
    participant B as Broker B (upstream source)
    participant P as Producer sending to B

    C->>A: Consume orders.work
    A->>B: Federation link + policy-driven demand
    P->>B: Send OrderPaid E1 to orders.work
    B-->>A: Transfer E1 over federated consumer/link
    A-->>C: Dispatch E1
    C-->>A: Commit JMS ACK
    A-->>B: Complete transfer per protocol
~~~

Understand that **consumers on A** create the demand; A opens an upstream federation connection to B. When consumer A stops, demand can be withdrawn, halting transfer from B. That does not delete queue B or require copying all older messages to A.

### How Does Queue Federation Differ from Address Federation?

| Aspect | Queue Federation | Address Federation |
| --- | --- | --- |
| Demand | Consumers on local queue matching policy | Local bindings/subscriptions on address matching policy |
| Goal | Share **work queues** across brokers | Deliver **address/MULTICAST** data to remote subscribers |
| Messages | Transfers/hands off queue work rather than emitting extra business copies per region by default | Multiple subscription queues can receive distributed copies |
| Policy fields | Queue + address match, consumer priority/hops as supported | Address match, hop control, divert bindings as supported |
| Caveat | Do not equate queue federation with queue mirroring | Do not equate multicast federation with durable subscriptions created after publish |

An Artemis **address** has routing type **ANYCAST/MULTICAST**; a **queue** holds messages for consumers. Federation policies select **matching addresses and queues**; they do not turn every queue on every broker into a synchronized replica.

## 4. Queue Federation Lab: Consume on A, Send Jobs to B

Assume A uses Artemis Core port **61616** and B uses **61626** on the same lab host; B opens a Core acceptor and A defines a **connector** pointing to B. Both brokers already define ANYCAST queue **orders.work**. Use **two genuinely separate broker instances** with distinct data directories, ports, and node IDs. Never boot two brokers against the same journal folder.

### 4.1. Broker B: Queue and Acceptor

Illustrative XML fragments to merge **into the right sections of `broker.xml`** (not complete files):

~~~xml
<!-- B: inside acceptors -->
<acceptor name="core-b">tcp://0.0.0.0:61626?protocols=CORE</acceptor>

<!-- B: inside addresses -->
<address name="orders.work">
  <anycast>
    <queue name="orders.work" durable="true"/>
  </anycast>
</address>
~~~

**B** is A's upstream source. When Artemis enables security, the federation user must be authenticated by broker B and authorized for the required consume/management operations per config. This example illustrates routing—never expose unauthenticated production brokers.

### 4.2. Broker A: Local Queue, Connector to B, and Queue Policy

~~~xml
<!-- A: inside connectors -->
<connector name="broker-b-core">tcp://broker-b.internal:61626</connector>

<!-- A: inside addresses -->
<address name="orders.work">
  <anycast>
    <queue name="orders.work" durable="true"/>
  </anycast>
</address>

<!-- A: inside federations -->
<federation name="orders-queue-fed">
  <upstream name="from-b">
    <static-connectors>
      <connector-ref>broker-b-core</connector-ref>
    </static-connectors>
    <policy ref="orders-work-policy"/>
  </upstream>

  <queue-policy name="orders-work-policy"
                include-federated="false"
                priority-adjustment="-1">
    <include address-match="orders.work" queue-match="orders.work"/>
  </queue-policy>
</federation>
~~~

**These blocks belong inside their proper XML parents**: connector in **connectors**, address in **addresses**, federation in **federations** per your Artemis release schema. They cannot be pasted directly under root `broker.xml` outside parent elements. Because federation element names and attributes can vary across Artemis releases, check the schema/capabilities of the **deployed release** and test broker startup in a lab before operations.

Explanation:

- **connector `broker-b-core`** is the path from A to B. In containers, the hostname must resolve to broker B—never use `localhost` across separate containers.
- **upstream `from-b`** means A connects back to source B to pull messages when demand exists.
- **policy** restricts address+queue by explicit name rather than opening all broker queues.
- **`include-federated=false`** avoids counting federated demand already created by federation as native demand per policy behavior; useful for reducing forwarding loops.
- **`priority-adjustment=-1`** adjusts federation consumer priority relative to local consumers per Artemis rules; helps keep links from hijacking local distribution unnecessarily, **not** message `JMSPriority`.

**Do not enable bidirectional federation on the same queue by default.** If both brokers pull from each other without hop/demand/origin controls, circular flows or distribution tug-of-war can form, especially when combined with clusters/bridges/mirrors.

### 4.3. Meaningful Queue Federation Test

1. Create a consumer on **broker A's `orders.work` queue** first and verify registration.
2. Wait for Artemis to reconcile federation and establish demand/upstream consumer on broker B (inspect broker management; do not assume link readiness from TCP open alone).
3. Send **OrderPaid E1** to **broker B's `orders.work` queue** via JMS.
4. Consumer on A should receive and ACK E1; inspect queues on B/A for actual message state.
5. Stop consumer A and send E2 to B; observe E2 staying in queue B without matching demand.
6. Restart consumer A and verify E2 is delivered once federation restores demand.

**Do not misread queue B dropping by one message and A receiving it as "mirroring created two copies"**; queue federation forwards work. And do not conclude a message not yet seen on A is "lost data" if demand/subscriptions are not established or policy does not match.

### 4.4. When Should Queue Federation Not Be Used?

If you need a **complete, independently replayable copy** in every region, queue federation does not satisfy that backup requirement. If two regions must trigger **two different side effects** from one event, use separate topic/multicast subscriptions per business boundary or address federation with explicit bindings, instead of turning a work queue into a broadcast via an unclear policy.


## 5. Address Federation: Serving Subscribers on Another Broker

Queue federation starts from a **work queue**. When `OrderPaid` events must be processed independently by Audit/Notification services across regions, **MULTICAST address federation** has a different goal: each matching queue/subscription keeps its own delivery copy of the event, while cross-broker flow is driven by **demand and policy**.

Suppose:

~~~text
Broker B:
  address orders.events (MULTICAST)
    queue b.local.audit

Broker A:
  address orders.events (MULTICAST)
    queue a.notification.events
      ↓ Notification consumer on A

Federation on A:
  upstream = B
  address-policy match orders.events
~~~

A producer publishes an event to the address/topic on B. If A has a matching binding/subscriber and federation established demand, the message can cross the link to A's subscriber queue. **Without demand on A** or if excluded by policy, broker B makes no promise to transfer historical messages to A.

### Illustrative XML on A

~~~xml
<!-- A: inside connectors -->
<connector name="broker-b-core">tcp://broker-b.internal:61626</connector>

<!-- A: inside addresses -->
<address name="orders.events">
  <multicast>
    <queue name="a.notification.events" durable="true"/>
  </multicast>
</address>

<!-- A: inside federations -->
<federation name="orders-address-fed">
  <upstream name="from-b-events">
    <static-connectors>
      <connector-ref>broker-b-core</connector-ref>
    </static-connectors>
    <policy ref="orders-events-policy"/>
  </upstream>
  <address-policy name="orders-events-policy" max-hops="1">
    <include address-match="orders.events"/>
  </address-policy>
</federation>
~~~

Broker B must define MULTICAST address **orders.events** with matching acceptor/permissions. If a queue/subscription must hold backlog while consumers are offline, create the **durable queue/subscription** before producers publish; a **non-durable subscriber created after publish** does not automatically replay prior messages via federation.

**`max-hops`** bounds propagation of messages traversing address federation to curb loops in complex topologies. It is **not** JMS message TTL and **cannot replace** directional topology design, origin tracking, and policy selection. Many Artemis releases expose options like **`enable-divert-bindings`** and **`auto-delete`**; enable them only when you understand exact binding/demand behavior and schema.

### Do Not Test the Wrong Model

If a producer sends to ANYCAST queue **orders.work** while the policy targets MULTICAST address **orders.events**, do not expect subscriber A to receive anything. Verify **address, routing type, queue binding, policy match, and consumer demand** all align, rather than just checking that two brokers have a TCP connection.

**Note:** address federation can produce multiple distributed deliveries across subscriber queues per MULTICAST semantics, yet it is **not an HA journal replica**. It serves event consumption, not full primary/backup failover equivalence.

## 6. AMQP Mirror: Mirroring Events Across Independent Brokers

Artemis AMQP Mirror uses an **AMQP broker connection**, distinct from Core federation. A source broker captures operations on messages/addresses/queues and transmits mirror events to a target broker to update corresponding state on the target per enabled features and policies.

~~~mermaid
sequenceDiagram
    autonumber
    participant P as Producer
    participant A as Broker A (source)
    participant Q as Local state A
    participant L as AMQP mirror link
    participant B as Broker B (target)

    P->>A: Send E1 to orders.events
    A->>Q: Persist/route message per local transaction
    A->>L: Mirror record for operation
    L->>B: AMQP transfer
    B->>B: Apply message/resource operation
    Note over A,B: Not a single global JMS transaction
    opt Source message ACK mirrored per policy
        A->>L: Acknowledgement event
        L->>B: Mirror acknowledgement
    end
~~~

**Do not assume mirroring means both A and B retain every message forever.** If ACK mirroring is enabled and consumption on A updates B's state, messages may no longer sit as freely replayable backlog after ACK. Conversely, without ACK mirroring, the target can keep messages longer than the source. DR, audit, and recovery goals decide the right policy.

### How Does AMQP Mirror Differ from Queue Federation?

- **Federation** asks: "What demand does the peer broker need served?"
- **Mirror** asks: "Which operations/state should be mirrored to the peer broker?"
- Queue federation can **hand off work to a remote consumer**; mirror can **create matching state on the target broker**.
- Mirroring is a **source → target** configuration; adding the reverse direction requires explicit loop/duplicate prevention and ownership rules, never to be mistaken for strong active-active consistency.

### Broker B: AMQP Acceptor

On broker B, inside **acceptors**:

~~~xml
<acceptor name="amqp-for-mirror">tcp://0.0.0.0:5673?protocols=AMQP</acceptor>
~~~

Port **5673** is just a lab port to distinguish from default 5672. Broker B must run an Artemis release supporting AMQP mirror targets, accept connections from A, and authorize create/write/delete resource operations per policy. In production, use **TLS/mTLS** or controlled private networking—never expose an unprotected acceptor to the Internet.

### Broker A: AMQP Broker Connection and Mirror

Inside **broker-connections** of A's **`broker.xml`**, minimal example:

~~~xml
<broker-connections>
  <amqp-connection name="mirror-a-to-b"
                   uri="tcp://broker-b.internal:5673">
    <mirror/>
  </amqp-connection>
</broker-connections>
~~~

This snippet **must be merged into the proper `broker.xml` structure**; do not add a second **`broker-connections`** block if one already exists. The link needs authentication/authorization and TLS per environment. **Element names and mirror options must be verified against your Artemis release**; the broker must support AMQP Mirror, not just generic AMQP 1.0.

In supported releases, mirror accepts options controlling which operations are mirrored, for example:

~~~xml
<mirror>
  <message-acknowledgements>true</message-acknowledgements>
  <queue-creation>true</queue-creation>
  <queue-removal>true</queue-removal>
</mirror>
~~~

This **replaces the empty `mirror` element**; do not insert both into the same connection. Defaults and support for **address creation/removal, sync, and filters** vary across Artemis releases; do not guess or enable options from docs of a different version. Most importantly, decide whether to **mirror ACKs and deletions**, as that directly determines DR data state.

### Target State Is Not a Passive Backup

Mirror broker B may serve its own clients per operational policy; **it is not automatically elected an HA backup** of A. If A fails and you want to fail over DR to B, you need an **application endpoint switchover, old-writer fencing/shutdown, mirror lag assessment, and message reconciliation**. Blindly flipping DNS before verifying data convergence risks **lost or duplicated business events**.

## 7. Consistency and ACKs: What Happens When the Mirror Link Breaks?

Suppose a producer sends E1 to broker A while the mirror link to B is down:

~~~text
T0  Producer sends E1 to A
T1  A commits local message
T2  AMQP mirror link A→B is down
T3  Producer receives success from A
T4  B has not seen E1 yet
T5  Link recovers; mirror can forward backlog per state and policy
~~~

In **asynchronous mirror mode**, a local send ACK on A does not prove B received and persisted E1. In synchronous modes or options waiting for mirror confirmation where supported by release, producer latency/availability can depend on the remote link; still, **that does not turn two brokers into an XA transaction**.

| Question | Proof Needed Before Claiming Success |
| --- | --- |
| Producer received JMS commit success on A; is B durable yet? | Mirror sync mode, remote acknowledgment/persistence, and real broker metrics |
| Link breaks; where are mirrored messages held? | Mirror queue/backlog, journal durability, retention, and storage |
| A crashes before mirroring E1 to B? | Whether E1 was already in durable mirror backlog state |
| E1 ACKed on A; what is B's state? | Is mirror acknowledgements enabled? When did the ACK op reach B? |
| Queue deleted on A; does B still hold data? | Queue removal policy, retention/DR policy |
| Link recovers and operations resend? | Duplicate handling, idempotency, and ordering |
| Mirror B promoted from DR to active? | Cutover/fencing, write ownership, and reconciliation |

**Do not use application queue depth on B as the sole measure of mirror lag.** Messages may already be consumed/ACKed while mirror operation backlog is still crossing the link. Inspect **AMQP connection metrics, mirror-related resources, journal/disk, message add/ack counts, and `eventId` reconciliation**.

### Critical ACK Trap

Some teams expect a DR broker to be a "copy keeping every message ever sent." If the mirror propagates ACKs, B tracks A's consumed state and **no longer holds ACKed messages**. For immutable audit/replay of all events, use an **event log/outbox/audit topic or dedicated business store**, rather than a mirrored queue with ACK propagation whose policy you did not check.

### Mirror Does Not Replace Idempotent Consumers

If a producer hits a commit timeout and retries, **two business sends with the same `eventId`** can arise. Mirror can propagate both; even with broker duplicate detection or loop avoidance, never claim exactly-once for DB/HTTP side effects. Consumers in every region need a **stable `eventId`** and unique constraint/inbox if side effects must never duplicate.

## 8. HA Replication: Primary, Backup, Quorum, and Activation

Artemis HA replication is a design with **one active primary broker and one or more backups in an HA topology**, synchronizing required state so a backup can take over on failure. Normally the backup **does not concurrently serve consumers on the same logical queue** as an independent active broker.

~~~mermaid
sequenceDiagram
    participant C as JMS client
    participant P as Primary active
    participant R as Replication channel
    participant B as Backup standby
    C->>P: send E1 + commit
    P->>R: Replicate broker journal/state
    R->>B: Store standby state
    Note over B: Does not act as independent broker consuming same queue
    P--xC: Primary disconnects
    B->>B: HA/quorum/fencing permits activation
    B-->>C: Client reconnect/failover
    C->>B: Continue using logical broker after takeover
~~~

**Do not infer active-active from host count = 2.** A primary/backup pair aims for **availability and state continuity** of one logical broker. To prevent **split-brain** during network partitions, quorum/coordination/fencing matching your HA mode and release is essential, especially across network zones.

### What State Does HA Replication Copy?

The goal is preserving broker state for failover: journal/message persistence, durable queues/ACKs, and required storage per HA protocol. **Exactly what is replicated and when it counts as committed** depends on HA mode, journal synchronization, and Artemis version. Never state "every JMS send on primary is 100% present on backup" without verifying sync policies, timing, and quorum status.

### Illustrative `ha-policy` by Role

Inside `ha-policy` of the primary's `broker.xml` on Artemis releases using primary/backup replication structure:

~~~xml
<ha-policy>
  <replication>
    <primary>
      <check-for-active-server>true</check-for-active-server>
    </primary>
  </replication>
</ha-policy>
~~~

On the backup broker:

~~~xml
<ha-policy>
  <replication>
    <backup>
      <allow-failback>true</allow-failback>
    </backup>
  </replication>
</ha-policy>
~~~

**These two snippets go on two separate brokers**, replacing their respective existing **`ha-policy`**, never pasted together. They are **not sufficient alone to run an HA cluster**: you also need **cluster connections/discovery or static connectors, authentication, node identity, quorum/failover policies, journal directories, fencing/lock coordination**, and release-matching config. Never point two brokers at the same journal directory just while testing replication.

Primary/backup element names and XML structure have evolved in Artemis history (older versions used different names); verify the **exact version schema** first. Without proper quorum/fencing, a backup activating during a partition causes **split-brain**, which is worse than a brief outage.

### Backup Activation Is Not Mirror Promotion

When a primary dies, an HA protocol authorizes the backup to **activate** and take over service. With AMQP Mirror, B is an **independent broker**; moving apps to B is a **DR cutover** decision needing separate orchestration. Similarly, federation only creates message forwarding when demand exists—it never elects one broker as primary for another.


## 9. Java/JMS Lab: Proving Queue Federation Differs from Mirror

We will use **two independent brokers A and B**, **without HA replication enabled in the same test**, to verify two flows:

- **`queue-federation`**: producer sends to **B:`orders.work`**, consumer receives on **A:`orders.work`** via demand/policy.
- **`mirror`**: producer sends to **A:`orders.mirror.lab`**, consumer receives on **B:`orders.mirror.lab`** after operations mirror from A to B.

These two lab queues are **kept separate** so overlapping routing/mirror policies do not obscure which mechanism moved a message. For mirror, pre-create **ANYCAST queue `orders.mirror.lab`** on both A and B so the test isolates message propagation without relying on mirror queue auto-creation.

### 9.1. Environment and Queues

Artemis A listens Core on **127.0.0.1:61616**, Artemis B on **127.0.0.1:61626**; under Docker, adjust URLs and internal connectors per host-port mapping as in section 4. Broker B also exposes **AMQP 5673** for mirror; the Java JMS probe below uses **Core** on 61616/61626.

Additional queue for the mirror test, configured inside **`addresses`** of **both A and B**:

~~~xml
<address name="orders.mirror.lab">
  <anycast>
    <queue name="orders.mirror.lab" durable="true"/>
  </anycast>
</address>
~~~

**Do not simultaneously apply federation policy to `orders.mirror.lab`** in this test. If AMQP Mirror is configured to mirror queue creation, pre-creating the queue may interact with management operations: check logs and queue-creation options before running. For repeatable labs, initialize resources first and observe only message send/receive.

### 9.2. Maven

Use **JDK 17+**, Maven, and the Artemis Jakarta client. Illustrative POM:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>lab.messaging</groupId>
  <artifactId>artemis-multi-broker-probe</artifactId>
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

This is a reference dependency for API examples; choose a version compatible with your actual Artemis/Java environment. Never pull **ActiveMQ Classic `javax.jms` client** into source importing **`jakarta.jms`**.

### 9.3. Program `MultiBrokerProbe.java`

Create **`src/main/java/MultiBrokerProbe.java`** in your lab Maven project:

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.Objects;
import java.util.UUID;

public final class MultiBrokerProbe {
    public static void main(String[] args) throws Exception {
        String mode = System.getenv().getOrDefault(
                "LAB_MODE", "queue-federation");
        String brokerA = System.getenv().getOrDefault(
                "BROKER_A", "tcp://127.0.0.1:61616");
        String brokerB = System.getenv().getOrDefault(
                "BROKER_B", "tcp://127.0.0.1:61626");
        String user = required("BROKER_USER");
        String password = required("BROKER_PASSWORD");
        String runId = UUID.randomUUID().toString();

        String sourceUrl;
        String targetUrl;
        String destination;

        if ("queue-federation".equals(mode)) {
            // A has consumer; A's federation pulls from B on demand.
            sourceUrl = brokerB;
            targetUrl = brokerA;
            destination = "orders.work";
        } else if ("mirror".equals(mode)) {
            // Mirror A -> B: send to A, receive mirrored message on B.
            sourceUrl = brokerA;
            targetUrl = brokerB;
            destination = "orders.mirror.lab";
        } else {
            throw new IllegalArgumentException(
                    "LAB_MODE must be queue-federation or mirror");
        }

        ActiveMQConnectionFactory sourceFactory =
                new ActiveMQConnectionFactory(sourceUrl);
        ActiveMQConnectionFactory targetFactory =
                new ActiveMQConnectionFactory(targetUrl);

        try (JMSContext sender = sourceFactory.createContext(
                     user, password, JMSContext.SESSION_TRANSACTED);
             JMSContext receiver = targetFactory.createContext(
                     user, password, JMSContext.SESSION_TRANSACTED)) {

            Queue targetQueue = receiver.createQueue(destination);

            // Create local consumer before send so queue federation
            // has a chance to register demand with upstream broker.
            JMSConsumer consumer = receiver.createConsumer(targetQueue);

            if ("queue-federation".equals(mode)) {
                System.out.println("Check federation demand on broker B.");
                // Sleep is for demo only; real readiness should check management.
                Thread.sleep(3_000L);
            }

            String eventId = "lab-" + runId;
            Queue sourceQueue = sender.createQueue(destination);

            TextMessage outbound = sender.createTextMessage(
                    "OrderPaid:" + eventId);
            outbound.setStringProperty("eventId", eventId);
            outbound.setStringProperty("labRun", runId);

            sender.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .setTimeToLive(0L)
                    .send(sourceQueue, outbound);
            sender.commit();

            Message received = consumer.receive(30_000L);
            if (received == null) {
                throw new IllegalStateException(
                        "No message. Inspect broker connection, policy,"
                        + " demand, mirror lag, queue routing and ACL.");
            }

            String observed = received.getStringProperty("eventId");
            if (!eventId.equals(observed)) {
                throw new IllegalStateException(
                        "Unexpected message eventId=" + observed
                        + "; clean the dedicated lab queue first");
            }

            System.out.printf(
                    "PASS mode=%s source=%s target=%s eventId=%s"
                    + " JMSMessageID=%s%n",
                    mode, sourceUrl, targetUrl,
                    observed, received.getJMSMessageID());

            receiver.commit();
        }
    }

    private static String required(String name) {
        return Objects.requireNonNull(
                System.getenv(name), "Missing env variable: " + name);
    }
}
~~~

**Notes on the test:**

- The consumer is created before sending to trigger **demand** in queue federation. **`Thread.sleep(3 seconds)`** is only for demo; if link handshake or discovery takes longer, the test can time out. In rigorous testing, wait for the **federated consumer to actually appear on B** via management rather than sleeping.
- The producer uses **PERSISTENT** and **SESSION_TRANSACTED**; it commits only with the **source broker**, not a joint A+B transaction.
- The consumer **commits JMS** after verifying **`eventId`**; if the app crashes before commit, the message can redeliver per policy and the business handler must be idempotent.
- The demo omits TLS/mTLS, HA, JMS selectors, consumer concurrency, and DB services; it only demonstrates routing across two brokers per configured policies.
- **Do not run both modes concurrently on the same address** or a queue with leftover backlog. An old message can mislead the test; use dedicated queues, inspect message counts, and clean up lab queues properly.
- If mirror B mirrors ACKs from A, do not create an extra consumer on A to "compare" while testing B; consumption/ACK on A can alter state on B before you receive it.

### 9.4. Running by Mode

PowerShell:

~~~powershell
$env:BROKER_A = "tcp://127.0.0.1:61616"
$env:BROKER_B = "tcp://127.0.0.1:61626"
$env:BROKER_USER = "artemis_app"
$env:BROKER_PASSWORD = "<your-jms-password>"

$env:LAB_MODE = "queue-federation"
mvn -q compile exec:java "-Dexec.mainClass=MultiBrokerProbe"

$env:LAB_MODE = "mirror"
mvn -q compile exec:java "-Dexec.mainClass=MultiBrokerProbe"
~~~

**Run only the mode matching the broker topology configured at that moment.** To test mirror, temporarily remove/disable overlapping federation policies and use the A→B AMQP connection; to test queue federation, no mirror is needed. Broker B may require separate credentials for federation/mirror links in addition to Java send/receive credentials; configure the security manager properly and never use default admin accounts in real environments.

Expected console lines:

~~~text
PASS mode=queue-federation source=tcp://...61626 target=tcp://...61616 eventId=lab-...
PASS mode=mirror source=tcp://...61616 target=tcp://...61626 eventId=lab-...
~~~

This is an **expected test outcome, not captured runtime output**. It confirms messages reach the right endpoints per mode in the lab; evaluating DR, ordering, ACK propagation, and catch-up requires the dedicated experiments below.


## 10. ACKs, Ordering, Redelivery, and Transactions Across Broker Boundaries

Each mode has a different **message ownership boundary**; thus interpreting ACKs or message counts must follow the data path.

| Scenario | Federation | AMQP Mirror | HA Replication |
| --- | --- | --- | --- |
| Producer commits on origin broker | Message confirmed by origin broker per JMS | Message confirmed by source broker; target may lag | Primary confirms per HA/journal protocol |
| Consumer processes in another region | Demand/link moves message between brokers; ACK completes per forwarding protocol | Consumer can read mirrored copy/state on independent broker per policy | After backup activation, clients read from the takeover broker |
| Consumer rolls back | Message can redeliver via federation or source broker depending on timing | ACK/op replication vs. local delivery must be evaluated separately | Redelivery after failover per persisted ACK state |
| Network drops right at ACK commit | Outcome may be unknown; idempotency required | Local and remote mirror state can diverge temporarily | Commit outcome on primary/backup must be treated as UNKNOWN on response loss |
| Message ordering | May change across brokers/consumers/demand | Link/op lag and multiple writers affect order | Broker state preserved for failover; no business completion order promise |
| DB/HTTP exactly-once | No | No | No |

### 10.1. `eventId` Is the Business Key; `JMSMessageID` Is a Transport Trace

An application emits **`OrderPaid`** with **`eventId=payment-ORD-812-v1`**. If the producer times out after commit and retries, two JMS messages can carry **different `JMSMessageID`s** with the same `eventId`. Across federation or mirror, deduplicating solely by `JMSMessageID` misses business duplicates.

Example PostgreSQL consumer inbox schema:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Within the **same DB transaction**: insert the inbox marker if new, apply side effects, commit; then ACK/commit JMS. On redelivery where the marker already exists, skip the side effect. Separate **`consumer_name`** so Inventory and Audit can each process the same event independently.

### 10.2. Queue Federation Does Not Mean Two-Phase Commit

A federated consumer pulling messages from broker B to A must handle link errors, lost ACKs, and remote/local transactions sitting in separate scopes. **Never assume** a local `JMS Session.commit` on A means a distributed transaction across both brokers and the DB committed atomically. Verify durability and release-specific protocol redelivery rules.

If bank-grade constraints demand "one transaction must commit simultaneously across DB and two brokers," neither federation nor mirror provides XA/2PC automatically. Evaluate outbox/inbox patterns or supported transaction coordinators alongside reconciliation.

### 10.3. Ordering and Message Grouping

With multiple brokers, multiple consumers, and links of varying latency, **source enqueue order is not necessarily business completion order** in all regions. **`JMSXGroupID`** can keep a work sequence on one consumer within broker/grouping policy scope, but does not guarantee global order across federation/mirror or failovers.

Use **`aggregateId` + `sequenceVersion`**:

~~~json
{
  "eventId": "payment-ORD-812-v3",
  "aggregateId": "ORD-812",
  "sequence": 3,
  "eventType": "OrderPaid"
}
~~~

Consumers compare versions in the DB and handle duplicates/out-of-order arrivals intentionally. In particular, never scale up workers after an incident and assume "same queue guarantees every `OrderPaid` processes sequentially" without explicit grouping/state rules.

## 11. Mirror DR Cutover vs. HA Failover: RPO, RTO, and Fencing

Terminology:

- **RPO**: maximum acceptable data/unconverged-event loss at switchover time, measured in time or event count.
- **RTO**: maximum time until service resumes after a failure.
- **Fencing**: mechanism preventing an old broker/writer from accepting further writes once the target becomes source of truth, avoiding split conflicting writes.
- **Catch-up**: mirror link draining pending operations/messages so target state converges toward source per policy.

### Mirror DR: Requires an Explicit Procedure

~~~mermaid
flowchart TD
    DETECT["Detect broker A cannot serve"] --> STOP["Block old writers or fence A"]
    STOP --> CHECK["Reconcile B: mirror lag, event IDs, queue/resource state"]
    CHECK --> DEC{"Is B eligible to activate for apps?"}
    DEC -->|Not yet| FIX["Recover mirror/reconcile/backup per RPO"]
    DEC -->|Yes| SWITCH["Switch JMS endpoints / discovery to B"]
    SWITCH --> VERIFY["Canary send/consume, ACK, authorization"]
    VERIFY --> OPERATE["B becomes serving source per runbook"]
    OPERATE --> REVERSE["Controlled resync and failback plan"]
~~~

If **A is unreachable due to a partition**, A may still be accepting writes on the other side of the network. Flipping DNS or restarting A/B without fencing lets **both brokers accept writes**, causing diverging state. Bidirectional mirroring does not resolve conflicts like a strong multi-master database.

Minimum DR runbook:

1. Lock old writers or confirm fencing via infrastructure controls.
2. Assess **mirror link last-seen, backlog/lag, journal health**, and convergence of critical events.
3. If RPO is missed, consider waiting for source recovery or running controlled outbox/replay to backfill gaps.
4. Switch application `JMS ConnectionFactory` endpoints per tested strategy; initialize new connections/sessions safely with respect to UNKNOWN commit outcomes.
5. Test send/consume with a fresh `eventId`, verifying destination permissions and idempotent consumers.
6. When A recovers, **do not let A resume accepting writes as before** without a reconciliation strategy and clear mirror direction.
7. Fail back only after reconciling, converging data, and lifting writer fencing in order.

### HA Replication: Activation Governed by HA Protocol

In a properly configured HA pair, the HA protocol can authorize the backup to **activate** when the primary drops. Clients can reconnect/failover per matching topology/connectors. Still, **HA does not exempt applications from handling UNKNOWN commit outcomes**, and actual RPO/RTO depend on journal sync, quorum, detection timeouts, fencing, client retries, and infrastructure.

**Two machines do not automatically form safe quorum.** If primary and backup lose sight of each other during a partition, both might assume the peer died if misconfigured. Evaluate voting nodes, distributed lock managers, or split-brain guards appropriate for your **replication mode and Artemis version**.

### Queue Federation Is Not DR Cutover

With federation, A and B are independent from the outset; consumer A pulling from B is a **routing decision**. When B dies, federation does not turn A into a complete replica of every queue/state on B. Recovering untransferred backlog requires a separate persistence/DR source. Each queue holds only messages routed by demand and committed successfully.

## 12. Security and Operating Multiple Broker Links

### 12.1. Secure Every Link, Not Just JMS Clients

| Connection Path | What Must Be Secured |
| --- | --- |
| Java producer/consumer → broker A/B | TLS/mTLS where appropriate, CA/SAN, send/consume roles, credential rotation |
| Federation A ↔ B | Federated consumer authentication/authorization, TLS, verified broker names |
| AMQP Mirror A → B | AMQP broker connection authentication, TLS server identity, permissions to create/write/ACK needed resources |
| HA replication/cluster link | TLS/cluster authentication, node identity, quorum/locks, network isolation |
| Broker management API/JMX | RBAC, mTLS, never public, audit purge/delete/activate actions |

A valid mTLS handshake on a broker link **does not automatically grant JMS permissions** to create/delete queues. In Artemis, security settings must explicitly permit the mirror/federation operations used—never grant broker-wide admin rights just to "fix a connection error."

### 12.2. Metrics to Watch per Mechanism

| Mechanism | Useful Metrics | Do Not Infer From |
| --- | --- | --- |
| Queue federation | Upstream link status, remote consumer/demand, per-queue add/ACK, backlog age | TCP connected means demand exists |
| Address federation | Local bindings/subscriptions, included addresses, forwarded count/hops if exposed, delivery lag | Topic queue on source holding messages means remote subscriber has a full copy |
| AMQP Mirror | Broker connection state, operation lag/backlog, mirror queues/storage, send/ACK/resource ops | Queue depth=0 on B means mirror is in sync |
| HA replication | Backup sync/activation state, journal replication health, quorum/fencing, client reconnect time | Backup process alive means backup is synced and safe to activate |
| All mechanisms | `eventId` traces, message age, DLQ, disk/paging, TLS health, retry rate | Producer commit succeeded means all consumers processed it |

You can pull queue/message/connection stats from the broker console, Artemis management/JMX, and exporters depending on release. **Metric names are not uniform across versions**, and some mirror/federation metrics appear under connection-specific management objects. Build dashboards around metrics actually exposed by your broker version, not assumed names.

### 12.3. Capacity and Failure Domains

Mirroring adds **I/O and network** per send/ACK/queue operation; federation adds **remote consumers and forwarding traffic** on demand; HA replication needs sufficient **bandwidth and low latency** to keep backups synced. Never place a slow WAN link in between and assume local broker throughput stays unchanged.

Plan capacity for:

- **Network bandwidth** across payload bytes, queue fan-out, compression/TLS, and resends.
- **Journal/disk** for mirror backlog, paging, replication, and retention.
- **Quorum/witness independence** so network partitions do not cause split-brain.
- **Resource ACLs** for queue create/remove and mirror operations.
- **SLOs** for replay/failover time, backlog age, DLQ, and producer-to-final-consumer latency.
- **Operational ownership**: which team issues certificates, rotates credentials, restores mirror links, and approves DR cutovers.

### 12.4. Distinguishing Bridge, Cluster Connection, and Federation

Artemis also provides **Core bridges** and **cluster connections**:

- **Core bridge** forwards messages from a fixed source queue to a target forwarding address per config; not inherently demand-driven federation.
- **Cluster connection** lets an Artemis cluster discover nodes/routing/distribution per policy; not primary/backup HA.
- **Federation** establishes policy/demand-driven inter-broker routing and can connect independent brokers/clusters.
- **AMQP Mirror** mirrors operations/state, fitting controlled replication better than demand-based consumer sharing.
- **HA replication** protects broker state for backup activation; not a business routing rule.

Never pick a mechanism simply because it "can connect two machines." Choose by **ownership, desired queue semantics, RPO/RTO, and failure modes**.


## 13. Fault-Injection Lab Suite to Distinguish All Three Mechanisms

Run these only on **two or more dedicated lab brokers** with backups and clean test-data reset procedures. Tag every message with **`eventId`**, recording timestamps, broker ingress/egress, and ACK status. When simulating network cuts, use controlled lab firewalls/proxies only—never cut real production links.

### Experiment A — Queue Federation Loses Consumer Demand

**Setup:** A has a queue policy pulling **`orders.work`** from B; consumer A is created first so demand appears.

1. Send E1 to B; verify consumer A receives and ACKs it.
2. Close consumer A, wait for federation to withdraw demand, and send E2 to B.
3. Observe E2 in source queue B; do not expect A to hold an unconditional copy.
4. Restart consumer A; verify link/demand and E2 delivery.
5. Reconcile `eventId` E1/E2, ACK counts, and DLQ.

**Pass:** federation provides demand-based work sharing; it does not turn queue A into a durable full replica of B.

### Experiment B — Address Federation with Two Subscribers

**Setup:** B has MULTICAST address **`orders.events`**; A has durable queue **`a.notification.events`** and a local consumer; B has a local audit queue.

1. Wait for address federation policy/demand on A to establish.
2. Publish E3 on B.
3. Verify local Audit B and Notification A both receive via matching queue bindings.
4. Stop subscription A, inspect lifecycle/retention of A's queue, and publish E4.
5. Create a brand-new **non-durable subscription** after E4 and confirm no replay is promised without a pre-existing binding.

**Pass:** understands relationships between demand, MULTICAST, and queue subscriptions; does not mistake address federation for journal replication.

### Experiment C — AMQP Mirror Link Breaks

**Setup:** mirror A→B connected, persistent messages on **`orders.mirror.lab`**; operation lag/backlog metrics visible.

1. Send E5 while the mirror link is up; verify B receives after propagation.
2. Cut **only the mirror link** A→B while keeping both brokers A and B running.
3. Send E6 on A. Observe A's local send/commit outcome while B temporarily lacks E6.
4. Restore the link. Wait for mirror reconnect/catch-up and verify B's state by `eventId`.
5. Repeat with broker A crashing before/after mirror operations are durably recorded; document non-convergent cases and RPO limits of the chosen config.

**Pass:** draws conclusions about durability/catch-up only after checking mirror mode, mirror queue journal, and ACK state; never equates JMS success on A with durability on B.

### Experiment D — Mirror ACK Propagation

**Setup:** mirror A→B with **`message-acknowledgements`** verified on your broker version.

1. Send E7 and verify it appears on broker B.
2. Consume and ACK E7 on A using a separate consumer per lab topology.
3. Observe E7's state on B after the ACK operation crosses the link.
4. Flip the ACK policy in a separate trial after resetting data.
5. Compare replayability on B. Never rely solely on queue message counts; record `eventId` and operation timelines.

**Pass:** recognizes a mirror holds **mutable state**, not an immutable event archive when ACKs are mirrored.

### Experiment E — HA Primary Lost, Backup Activates

**Setup:** HA replication pair with quorum/fencing and client failover configured/verified separately.

1. Send persistent E8 and confirm JMS commit.
2. Verify the backup reports **in sync and ready** per release-specific HA metrics.
3. Stop the primary cleanly/controlled without deleting the journal.
4. Observe the backup **activate**, clients reconnect, and E8 consumed per ACK state.
5. Verify no two brokers simultaneously advertise as primary for the same logical broker.
6. Bring the old primary back only per **controlled failback policy**, checking journals/node identities.

**Pass:** clean failover without split-brain, beyond merely proving the backup JVM process is alive.

### Experiment F — Network Partition and UNKNOWN Commit Outcome

**Setup:** stable `eventId` and an inbox table per business consumer. Place a network fault blocker right on the commit response path at the JMS client or proxy.

1. Producer sends `eventId` E9 with persistent delivery.
2. Inject the fault right at commit; record producer outcome as **CONFIRMED or UNKNOWN**.
3. If UNKNOWN, retry the **same `eventId`** using a fresh JMS session and outbox.
4. Consumers on A/B insert inbox and side effect in the same DB transaction.
5. Confirm each `consumerName` has **one side-effect row**, even if the JMS message delivered multiple times.

**Pass:** business correctness **does not depend** on broker dedup or perfect link recovery. A random TCP cut does not prove whether the broker committed before response loss; trace/reconcile and test both committed and uncommitted branches.

### Failure Summary Table

| Injected Fault | Federation | AMQP Mirror | HA Replication |
| --- | --- | --- | --- |
| Link lost between brokers | Remote demand unserved; pending stays in source queue | Operation propagation stalls/delays, lag grows | HA protocol evaluates fault/quorum; backup activates per policy |
| Source broker down | Unforwarded source messages may be unavailable | Target holds only mirrored state; must reconcile | Backup can take over if sync/fencing succeeded |
| Remote consumer stops | Demand may be withdrawn | Mirror can still propagate messages per config | Does not swap primary/backup roles |
| Target disk full | Link/forwarding fails or stalls | Mirror backlog/remote apply fails; RPO risk | Replication availability impacted; requires HA handling |
| DNS/TLS trust failure | Upstream link fails to establish | AMQP broker connection fails | Cluster/replication/client reconnects may fail |
| Duplicate send from producer | Consumer must be idempotent | Mirror can propagate duplicate sends | HA failover does not eliminate business duplicates |

## 14. Architecture Selection Checklist and Acceptance Criteria

### Choosing the Right Model

| Specific Need | Evaluate First | Questions Still Requiring Answers |
| --- | --- | --- |
| Workers on broker A process backlog on broker B | **Queue federation** | Are demand, policy match, fair distribution, and ACK safety met? |
| Multi-region Notifications/Audit need MULTICAST events | **Address federation** | Do subscriber queues exist before publish and stay durable? |
| Mirror broker B's data/ops from A for DR | **AMQP Mirror** | ACK/resource replication, mirror lag, RPO, and cutover/fencing? |
| Keep one logical broker running when primary dies | **HA replication** | Backup synced, quorum, lock/fencing, and client failover? |
| Forward one queue along a fixed pipeline | **Core bridge** | Is dynamic demand needed, or is fixed forwarding enough? |
| Load-balance inside one Artemis cluster | **Cluster connection/distribution** | Do node topology and routing policies fit? |
| Immutable audit/replay of all events | **Separate event log/outbox/audit store** | Retention, replay keys, privacy, and schema evolution? |

### Minimum Pre-Production Requirements

| Question | Mandatory Evidence |
| --- | --- |
| Does each broker have distinct state/journal/node identity? | No shared data path across two independent instances |
| Is federation upstream direction correct? | Measured remote demand/consumers and message delivery |
| Queue vs. address federation distinguished? | ANYCAST work queue or MULTICAST subscriptions match topology |
| Does policy bound scope? | Tested include/exclude/hops and origin controls, not wide-open broker access |
| Does mirror have right ACK/resource semantics? | Tested message send/ACK/queue create/delete and release-specific options |
| Is mirror lag monitored? | RPO, operation backlog, and `eventId` reconciliation tracked |
| Does HA have real redundancy? | Verified backup sync/activation/quorum/fencing |
| HA not mistaken for active-active? | Before failover, backup does not accept normal consumers like primary |
| Is UNKNOWN commit outcome handled? | Outbox, stable `eventId`, inbox/idempotency |
| Are failover URI/TLS checked? | Correct Artemis client, CA/SAN per endpoint, never copied Classic failover URIs |
| What happens on link drop/disk full? | Backpressure, retries, alerts, storage headroom |
| What if DR cutover sees two writers? | Fencing and write-ownership coordination runbook |
| Post-recovery verification? | Canary send/consume, backlog age, DLQ, and side-effect reconciliation |
| Allowed to delete/rotate resources? | Clear ACLs, audits, resource ownership across brokers A/B |
| Know lab limits? | Runtime not executed in this guide; verify broker release/schema before deploying |

### Three Counter-Examples to Remember

- **"We have federation, so broker B is A's backup"**: false. Federation handles **demand-based routing**, without guaranteeing full retention of A's journal/state.
- **"We have mirror, so if A breaks B automatically becomes primary"**: false. Mirror does not replace HA election; DR cutover needs **writer fencing, RPO checks, and client switchover**.
- **"HA replication backs up both queues so consumers on A and B read concurrently"**: false. A backup belongs to one logical broker, primarily ready to **take over**, not serving as an independent active load-sharing broker.

**Conclusion:** In Artemis, **federation** solves inter-broker message routing across independent brokers based on **demand/policies**; **AMQP Mirror** solves mirroring **message/resource/ACK operations** per config, with lag, ownership, and divergence risks to manage; and **HA replication** synchronizes state for **primary–backup failover** per HA protocol/quorum. No mechanism automatically guarantees exactly-once business side effects. When choosing a topology, map out **message ownership, where ACKs take effect, failure domains, RPO/RTO, and primary/writer authority**, then prove it with fault injection and `eventId` reconciliation before going live.
