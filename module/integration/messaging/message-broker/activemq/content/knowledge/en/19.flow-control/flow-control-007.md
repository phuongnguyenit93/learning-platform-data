# Broker-Wide Limits, Address Limits, and Disk Capacity Thresholds

> **Chapter:** Flow Control  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — operating Apache ActiveMQ Artemis/Classic with Java/JMS.  
> **Direct Scope:** Three resource protection layers in **Artemis**: broker-wide limits, per-address limits, and disk thresholds. XML configurations in this lesson follow Artemis **2.57.0** documentation; verify schemas and capabilities against your running broker version, especially for `disk-full-policy` and `min-disk-free`.

## 1. One Broker Has Three Distinct Pressure Zones

Suppose two services send messages to Artemis simultaneously:

- `lab.flow.page`: a transactional stream that can accumulate short-term backlogs, needs to **retain messages**, and accepts paging at the address memory threshold.
- `lab.flow.fail`: a task stream that cannot wait long; when its address fills up, it must **return an error** so the application can apply backoff/circuit breaking.

Each service holds only a few MB of active messages, yet all addresses combined can retain more data than the broker allows; meanwhile, page files, journals, and large-message files can gradually fill the volume. You must distinguish:

1. **Broker-wide limits:** total **message memory/count** budget summed across all addresses, such as `global-max-size` and `global-max-messages`.
2. **Per-address limits:** **each address's** message memory/count thresholds, such as `max-size-bytes`, `max-size-messages`, and the `address-full-policy` rule.
3. **Disk thresholds:** safety limits on the **storage filesystem** monitored by the broker, such as `max-disk-usage` and `min-disk-free`; once exceeded, producer behavior depends on `disk-full-policy`.

**Dangerous misconceptions:** `global-max-size=64 MiB` is **not** a 64 MiB cap on journal/paging files; `max-size-bytes=2 MiB` does **not** limit a queue to 2 MiB of messages when the policy is `PAGE`; `max-disk-usage=85` does **not** cap heap memory at 85%.

~~~mermaid
flowchart TD
    P[JMS Producer] --> B[Artemis Broker]
    B --> G{Broker-wide: global-max-size / global-max-messages?}
    G --> A{Address: max-size-bytes / max-size-messages?}
    A -->|Below threshold| M[Retain message via normal routing]
    G -->|Threshold reached| F[Apply address's address-full-policy]
    A -->|Threshold reached| F
    F -->|PAGE| PG[Page messages to storage]
    F -->|BLOCK| BL[Backpressure to producer]
    F -->|FAIL| ER[Producer receives error]
    F -->|DROP| DR[Message discarded]
    PG --> D{Disk usage / free-space threshold?}
    M --> D
    D -->|Below threshold| OK[Continue writing / storing]
    D -->|Threshold reached| DP[Apply disk-full-policy]
    DP -->|BLOCK| BL
    DP -->|FAIL| ER
    DP -->|DROP| DR
~~~

This diagram is a decision model; the broker may evaluate conditions across different processing stages, already-granted credits may be in-flight, and protocols without backpressure support may receive errors or disconnects. Do not read the flowchart as a line-by-line sequence of internal code.

### Learning Objectives

After this lesson, you should be able to explain *where each setting lives*, *what unit it measures*, *whom the threshold affects*, *how to choose among PAGE/BLOCK/FAIL/DROP*, and *how to verify safely without filling a real disk*.

## 2. Reference Table of Key Thresholds

| Setting | Scope | Unit / Value | When Does It Take Effect? |
|---|---|---|---|
| `global-max-size` | **Broker-wide** | Bytes of message memory; size suffixes allowed per version | Total message memory across addresses reaches threshold → triggers the relevant address's `address-full-policy` |
| `global-max-messages` | **Broker-wide** | Message count; `-1` disables | Total tracked message count reaches threshold → triggers `address-full-policy` |
| `global-max-size-percent-of-jvm-max-memory` | **Broker-wide** | % of `-Xmx` | Calculates global memory limit when `global-max-size` is unset |
| `max-size-bytes` | **Per address** | Bytes of message memory; `-1` disables this threshold | Address reaches threshold → `address-full-policy` |
| `max-size-messages` | **Per address** | Message count; `-1` disables | Address reaches message count threshold → `address-full-policy` |
| `address-full-policy` | **Per address** | `PAGE`, `BLOCK`, `FAIL`, `DROP` | Defines behavior when address **or global** threshold hits the address |
| `page-size-bytes` | **Per address** | Size of **each page file** | Controls only how paging splits files, **not** total disk quota |
| `page-limit-bytes` / `page-limit-messages` | **Per address in paging** | Cap on paged volume where supported | Used with `page-full-policy` to limit data after paging begins |
| `max-disk-usage` | **Broker-wide** | Percentage of disk space used; `-1` disables | When disk scan shows usage percentage reaches threshold |
| `min-disk-free` | **Broker-wide** | Bytes of free space remaining; `-1` disables | When free space falls below required level; **takes precedence over** `max-disk-usage` if both are set |
| `disk-scan-period` | **Broker-wide** | Milliseconds | How often the broker scans disk usage |
| `disk-full-policy` | **Per address** per version support | `BLOCK`, `FAIL`, `DROP` | Behavior when the **broker-wide disk limit** is reached |

**Defaults to remember per 2.57.0 docs:** `global-max-size` defaults to roughly **50% of `-Xmx`**; `global-max-messages=-1`; `max-disk-usage=90` (percent); `min-disk-free=-1`; `disk-scan-period=5000 ms`; `disk-full-policy=BLOCK`. Defaults at **each address** also depend on `<address-setting match="#">` generated in your instance config—never guess solely from manual defaults.

### Two Rules on Units and Scope

**Rule 1 — Matching the same setting name does not pool the scope.** If you configure:

~~~xml
<address-setting match="orders.#">
    <max-size-bytes>10485760</max-size-bytes>
</address-setting>
~~~

then **each address** matching `orders.#` gets its own 10 MiB threshold, rather than one shared 10 MiB quota across *all* addresses under the wildcard. When you need a shared ceiling across multiple addresses, use global limits.

**Rule 2 — Message memory is not total heap.** `global-max-size` protects the broker-tracked **in-memory messages** budget; it does not cap total heap, threads, network buffers, client prefetch, or persistent disk data. The broker still needs an appropriate `-Xmx`, RSS/GC monitoring, and headroom for other subsystems.

## 3. Broker-Wide Limits: Preventing Multiple Addresses from Exhausting Memory Together

### 3.1. `global-max-size` and `global-max-messages`

Suppose a broker runs with `-Xmx=512 MiB`. Without setting `global-max-size`, the 50% default yields a message memory budget of roughly **256 MiB**. You can set explicit limits:

~~~xml
<!-- Place inside <core> of ARTEMIS_INSTANCE/etc/broker.xml -->
<global-max-size>67108864</global-max-size>     <!-- 64 MiB -->
<global-max-messages>50000</global-max-messages>
~~~

**XML note:** These two tags are **direct children of `<core>`**, not inside `<address-settings>`. Do not add a second `<core>` block to the existing file.

When both are enabled, whichever threshold is reached first triggers the full policy of the address receiving the message. For example:

- 45,000 tiny messages totaling 30 MiB: neither configured threshold is reached yet.
- 20,000 messages totaling over 64 MiB: `global-max-size` engages before hitting 50,000 messages.
- 50,000 small messages totaling under 64 MiB: the message-count threshold can engage first.

This is a conceptual model for reading config; how Artemis estimates per-message memory, multicast references, and in-flight credits means actual trigger points do not necessarily match `body.length × count`.

### 3.2. When the Broker Hits Global Limits, How Does Each Address React?

**Global limits do not carry a separate "global-full-policy" in the examples above.** When the shared threshold is reached, the broker applies the **`address-full-policy` of the relevant address**:

- Address A configured with `PAGE` → transitions to paging even though A itself has not reached `max-size-bytes`.
- Address B configured with `FAIL` → new sends can be rejected.
- Address C configured with `BLOCK` → producers experience backpressure.

Hence an address with `max-size-bytes=-1` does not automatically escape all restrictions: global thresholds can still trigger its address policy.

**Never use `global-max-size` to prevent disk exhaustion.** `PAGE` can still spill messages to page files on disk. Global memory limits protect memory; disk thresholds are a separate protection layer.

### 3.3. When Should You Set Explicit Values Instead of Defaults?

Set explicit values if:

- Multiple teams share one broker and you must stop address A/B from monopolizing total message memory.
- The system runs in containers with tight heap/GC budgets and needs predictable impact from `-Xmx` changes.
- You want fixed, measurable/traceable thresholds across upgrades and JVM tuning changes.

Trade-off: setting global limits too low can cause **many addresses to page/block/fail simultaneously**, even when plenty of disk space remains. Measure address memory usage, paging, latency, and throughput under peak load.

## 4. Per-Address Limits: PAGE, BLOCK, FAIL, or DROP?

`max-size-bytes` and `max-size-messages` are configured under `<address-settings>` and matched via wildcards. Both measure **one address's thresholds**, not a shared physical quota across all queues.

### 4.1. Policy Comparison

| `address-full-policy` | When Address / Global Threshold Is Hit | Are New Messages Retained? | Usually Best When |
|---|---|---|---|
| **PAGE** | Routes new messages through paging to limit memory | Can be **stored on storage**, if disk space and config allow | Work requires durable backlogs and tolerates I/O and higher latency |
| **BLOCK** | Throttles/stops granting credits or blocks producers per protocol | Stops admitting beyond policy until resources free up | Backpressure is preferred over unbounded backlog growth |
| **FAIL** | Rejects new messages and returns error to client | Rejected messages **are not stored** | Fail-fast is desired; app has retry budgets and idempotency |
| **DROP** | Discards new messages once threshold is reached | **No** | Only when dropping telemetry/messages is acceptable |

**Never use `DROP` for orders, payments, or mandatory tasks**, because clients may receive no error notification comparable to `FAIL`. With `FAIL`, errors can surface at `send()` or `commit()` depending on client and transaction; applications must handle uncertain states on network timeouts.

### 4.2. Example of Two Addresses with Different Policies

Place the following fragment **inside the existing `<address-settings>` section**:

~~~xml
<address-setting match="lab.flow.page">
    <max-size-bytes>2097152</max-size-bytes>
    <max-size-messages>10000</max-size-messages>
    <page-size-bytes>1048576</page-size-bytes>
    <address-full-policy>PAGE</address-full-policy>
    <disk-full-policy>BLOCK</disk-full-policy>
</address-setting>

<address-setting match="lab.flow.fail">
    <max-size-bytes>2097152</max-size-bytes>
    <max-size-messages>10000</max-size-messages>
    <address-full-policy>FAIL</address-full-policy>
    <disk-full-policy>BLOCK</disk-full-policy>
</address-setting>
~~~

Where:

- `2097152` bytes = **2 MiB** message-memory threshold **per address**.
- `10000` is an additional count threshold; whichever (bytes or count) hits first triggers the policy.
- `page-size-bytes=1048576` sets each page file to roughly **1 MiB**, **without** capping total page files at 1 MiB.
- The two addresses behave differently because `address-full-policy` differs, even though the broker global limit is a shared budget.
- `disk-full-policy=BLOCK` is the **policy for disk thresholds**, not the policy when the address reaches 2 MiB. This tag is supported in current Artemis docs; on older brokers, verify version support before copying into XML.

**Do not confuse thresholds with byte-exact hard caps.** Core producers hold credits/windows and in-flight messages, while AMQP credits count messages, so actual usage can briefly exceed the threshold before backpressure takes hold. Observe broker metrics instead of writing a test asserting "message #33 must fail" based solely on body size.

### 4.3. Multicast with Multiple Queues: One Slow Subscriber Affects Others

A multicast address can bind multiple subscription queues. Artemis tracks messages and queue references; if **one subscription is very slow**, its unACKed messages can retain data and force **the entire address** to page. Therefore:

- Address `max-size-bytes` **does not** give each subscription queue an independent quota.
- One slow subscriber can add paging I/O overhead for fast queues/consumers even when they carry no backlog.
- When isolating distinct resources and SLAs, consider separate addresses, subscription policies, or separate brokers—do not merely keep raising page size.

### 4.4. Bounding Paged Data Independently

When using `PAGE`, you can consider `page-limit-bytes`, `page-limit-messages`, and `page-full-policy` on supported versions:

~~~xml
<!-- Separate example; add only after verifying on your broker/version. -->
<address-setting match="lab.flow.page">
    <max-size-bytes>2097152</max-size-bytes>
    <page-size-bytes>1048576</page-size-bytes>
    <address-full-policy>PAGE</address-full-policy>
    <page-limit-bytes>10485760</page-limit-bytes>
    <page-full-policy>FAIL</page-full-policy>
</address-setting>
~~~

Per Artemis docs, `page-limit-bytes` relates to the number of page files converted via `page-size-bytes`; it is not simply "total size of all broker files cannot exceed 10 MiB." This is a **dedicated limit layer for paging**, not a replacement for broker-wide disk thresholds. In the main lab below, **page limits are disabled** so we can observe `PAGE` and `FAIL` cleanly.

## 5. Disk Capacity Thresholds: Do Not Treat PAGE as Infinite

### 5.1. `max-disk-usage` and `min-disk-free`

For persistent brokers using the filesystem, page files, message journals, bindings, and large messages all require storage. Artemis runs periodic scans to reduce the risk of filling the disk.

Place inside `<core>` of `broker.xml`:

~~~xml
<max-disk-usage>85</max-disk-usage>
<disk-scan-period>5000</disk-scan-period>
~~~

This configuration aims for the broker to engage protection around **85%** disk usage as monitored by the broker, checking roughly every **5 seconds**. These numbers are illustrative, not defaults or universal recommendations for every volume. On a 500 GiB filesystem, 85% is roughly 425 GiB used, leaving 75 GiB of theoretical headroom before hitting 100%.

Instead of a percentage, supported Artemis versions allow an **absolute free-space threshold**:

~~~xml
<!-- Pick one disk threshold strategy; use only on supported versions. -->
<min-disk-free>20GB</min-disk-free>
<disk-scan-period>5000</disk-scan-period>
~~~

**If both `max-disk-usage` and `min-disk-free` are configured, `min-disk-free` takes precedence** according to the current manual. Therefore, avoid configuring both and assuming the broker enforces whichever is stricter. Pick and verify one clear policy.

### 5.2. How Do Disk Thresholds Differ from Address Thresholds?

When `lab.flow.page` hits 2 MiB:

- With `address-full-policy=PAGE`, Artemis begins paging; storage keeps growing if producers outpace consumers.
- If overall disk usage hits `max-disk-usage` or `min-disk-free`, the **disk threshold** engages.
- With `disk-full-policy=BLOCK`, the broker blocks producers to protect storage **even though the address still uses PAGE**.

Similarly, `lab.flow.fail` can FAIL when reaching 2 MiB on the address; yet if the address has not hit its limit while the disk exceeds its threshold, it becomes subject to **`disk-full-policy=BLOCK`**. The two policies address **two distinct causes**.

**Recovery considerations:** When the disk policy triggers BLOCK, you must reduce message publishing, drain stored backlogs, expand volume capacity, or clean up resources **following a safe runbook**. Never manually delete page/journal files while the broker is running to "clear space," as doing so can corrupt durable state.

### 5.3. `disk-full-policy` and Protocol Capabilities

In current Artemis documentation, `disk-full-policy` is an **address-setting** with three options:

- `BLOCK` (default): applies backpressure to clients that support it.
- `FAIL`: rejects new messages; producers see errors.
- `DROP`: discards new messages; valid only for droppable data.

**Not all protocols support backpressure identically.** For STOMP clients—a protocol lacking Core/AMQP credit flow control—the broker may throw an error and close the connection rather than waiting indefinitely on the producer. Never write a runbook claiming every client will definitely "hang until disk space frees up." Always test your exact client/protocol/version.

### 5.4. When Periodic Disk Scanning Cannot Save Data

- `disk-scan-period` means **periodic** checks, not per-byte monitoring. A massive spike can fill the disk between two scans.
- Volumes can be consumed by **other processes**, snapshots, WALs, logs, or filesystem metadata; broker headroom must leave real margin.
- Journal/large-message/paging directories may sit on separate mounts; verify which filesystem the broker **actually monitors** for your config and version.
- Complete disk exhaustion can still cause shutdowns/storage errors. Disk thresholds are a proactive safeguard, **not** a guarantee that hardware/volumes can never fill up.

In production, set alerts **lower** than the hard threshold—for instance, alerting at 20% free while the broker blocks at 15% free (percentages illustrative). When using `min-disk-free`, alerts should track absolute free bytes and **disk growth rate** to forecast time to exhaustion.

## 6. Complete Lab Configuration Showing **Where** Settings Go

The snippets below are **fragments to merge into an existing `ARTEMIS_INSTANCE/etc/broker.xml`**. Do not overwrite the whole file; preserve root tags, namespaces, acceptors, security, journals, and other addresses. Only add missing elements or update matching ones without creating duplicate sections.

### 6.1. Broker-Level Parameters

Place directly inside `<core>`:

~~~xml
<global-max-size>67108864</global-max-size>
<global-max-messages>50000</global-max-messages>
<max-disk-usage>85</max-disk-usage>
<disk-scan-period>5000</disk-scan-period>
~~~

**Pre-test safety check:** Verify that the broker's filesystem is currently **below 85% usage**. If already above it, the disk policy may block immediately, preventing address FAIL/PAGE tests from reflecting address policy behavior. Never set a threshold lower than current disk usage on a host holding real data.

### 6.2. Creating Two Anycast Queues

Inside `<addresses>`:

~~~xml
<address name="lab.flow.page">
    <anycast>
        <queue name="lab.flow.page">
            <durable>true</durable>
        </queue>
    </anycast>
</address>

<address name="lab.flow.fail">
    <anycast>
        <queue name="lab.flow.fail">
            <durable>true</durable>
        </queue>
    </anycast>
</address>
~~~

Anycast ensures **each queue receives one copy of a message**, avoiding extra multicast subscriptions that complicate address memory/paging analysis. Without consumers running, queues can accumulate backlogs per policy.

### 6.3. Applying Two Distinct Policies

Inside `<address-settings>`:

~~~xml
<address-setting match="lab.flow.page">
    <max-size-bytes>2097152</max-size-bytes>
    <max-size-messages>10000</max-size-messages>
    <page-size-bytes>1048576</page-size-bytes>
    <address-full-policy>PAGE</address-full-policy>
    <disk-full-policy>BLOCK</disk-full-policy>
</address-setting>

<address-setting match="lab.flow.fail">
    <max-size-bytes>2097152</max-size-bytes>
    <max-size-messages>10000</max-size-messages>
    <address-full-policy>FAIL</address-full-policy>
    <disk-full-policy>BLOCK</disk-full-policy>
</address-setting>
~~~

If an older broker version does not support `disk-full-policy`, **never guess tag names**: check the reference manual for your exact release and use supported disk policies. These test configs are based on Artemis 2.57.0 documentation.

### 6.4. Access Permissions

If broker security is enabled, the producer account needs `send` and the consumer needs `consume` on both addresses. Example inside existing `<security-settings>`:

~~~xml
<security-setting match="lab.flow.#">
    <permission type="send" roles="flow-lab"/>
    <permission type="consume" roles="flow-lab"/>
</security-setting>
~~~

The role must be declared in your instance's authentication mechanism. In production, separate producer, consumer, and operator roles, and do not grant admin/create/delete queue permissions unnecessarily. After editing lab config, **restart the broker and inspect startup logs and management** to confirm settings loaded.

## 7. Hands-On Java/JMS: Building Backlogs and Observing PAGE vs. FAIL

### 7.1. Prerequisites

Example uses Java 17, `jakarta.jms.*`, and an Artemis Jakarta client compatible with the broker. This section verifies behavior through the **Artemis Core/JMS client**; do not assume ActiveMQ Classic supports identical XML config.

Minimal POM:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <artemis.version>2.57.0</artemis.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.apache.activemq</groupId>
        <artifactId>artemis-jakarta-client</artifactId>
        <version>${artemis.version}</version>
    </dependency>
</dependencies>
~~~

Pick matching client/JDK/broker versions and connection settings. The example uses `tcp://127.0.0.1:61616`; export `ARTEMIS_USER` and `ARTEMIS_PASSWORD` in your lab environment.

### 7.2. Send and Drain Program

The Java class supports two modes:

- `send page <runId> <count>` or `send fail <runId> <count>`: sends up to `count` messages of ~64 KiB body, each sent **persistently** and committed individually; logs each commit batch and stops if the broker rejects.
- `drain page <runId> <count>` or `drain fail <runId> <count>`: receives/commits messages matching `runId` one by one to shrink the backlog, helping the broker leave paging/blocking if other conditions allow.

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class FlowLimitsLab {
    private static final String URL = "tcp://127.0.0.1:61616";
    private static final String PAGE_QUEUE = "lab.flow.page";
    private static final String FAIL_QUEUE = "lab.flow.fail";

    public static void main(String[] args) throws Exception {
        if (args.length != 4 ||
                !("send".equals(args[0]) || "drain".equals(args[0])) ||
                !("page".equals(args[1]) || "fail".equals(args[1])) ||
                !args[2].matches("[A-Za-z0-9_-]{1,40}")) {
            usage();
            return;
        }

        int count = Integer.parseInt(args[3]);
        if (count < 1 || count > 256) {
            throw new IllegalArgumentException("count must be 1..256");
        }

        String user = env("ARTEMIS_USER");
        String password = env("ARTEMIS_PASSWORD");
        String queueName =
            "page".equals(args[1]) ? PAGE_QUEUE : FAIL_QUEUE;

        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory(URL);

        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            Queue queue = context.createQueue(queueName);

            if ("send".equals(args[0])) {
                send(context, queue, args[2], count);
            } else {
                drain(context, queue, args[2], count);
            }
        }
    }

    private static void send(
            JMSContext context, Queue queue, String runId, int count)
            throws Exception {

        String payload = "X".repeat(64 * 1024);
        var producer = context.createProducer()
            .setDeliveryMode(DeliveryMode.PERSISTENT);

        int committed = 0;
        for (int seq = 1; seq <= count; seq++) {
            try {
                TextMessage message = context.createTextMessage(payload);
                String eventId = runId + "-" + seq;

                message.setStringProperty("runId", runId);
                message.setStringProperty("eventId", eventId);
                message.setIntProperty("seq", seq);

                producer.send(queue, message);
                context.commit();
                committed++;

                if (seq % 10 == 0 || seq == count) {
                    System.out.printf("COMMITTED=%d runId=%s%n",
                        committed, runId);
                }
            } catch (Exception failure) {
                try {
                    context.rollback();
                } catch (RuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                System.err.printf(
                    "SEND_FAILED seq=%d committedBeforeError=%d: %s%n",
                    seq, committed, failure);
                return;
            }
        }
    }

    private static void drain(
            JMSContext context, Queue queue, String runId, int limit)
            throws Exception {

        // runId allows only letters/digits/_/- so embedding in JMS selector is safe.
        String selector = "runId = '" + runId + "'";
        JMSConsumer consumer = context.createConsumer(queue, selector);
        int done = 0;

        try {
            while (done < limit) {
                Message message = consumer.receive(1200);
                if (message == null) {
                    break;
                }

                try {
                    if (!(message instanceof TextMessage)) {
                        throw new IllegalArgumentException(
                            "Lab supports TextMessage only");
                    }
                    // Production: ACK only after idempotent business side effects;
                    // lab merely logs eventId.
                    System.out.println(
                        "RECEIVE " +
                        message.getStringProperty("eventId"));
                    context.commit();
                    done++;
                } catch (Exception failure) {
                    context.rollback();
                    throw failure;
                }
            }
            System.out.println("DRAIN_COMMITTED=" + done);
        } finally {
            consumer.close();
        }
    }

    private static String env(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing env: " + key);
        }
        return value;
    }

    private static void usage() {
        System.out.println(
            "FlowLimitsLab send|drain page|fail <runId> <1..256>");
    }
}
~~~

**Why not keep sending until the disk fills up?** The lab enforces `count <= 256` and ~64 KiB bodies, bounding total payload per run. Real storage size includes metadata and journal/page overhead and can exceed body size. For `PAGE`, the aim is observing the **transition from memory to paging**, not testing disk thresholds by exhausting a disk.

**Why commit per message?** A huge JMS transaction complicates memory/paging measurements due to uncommitted data and transaction interactions. Sending/committing individually lets you observe thresholds step-by-step; real code can batch transactions per throughput/SLO requirements.

**Note on `commit()` errors:** If the connection drops right as the broker decides to commit, the producer cannot be sure whether the message was persisted. Retries should reuse the same stable `eventId`, and consumers must be idempotent. `committedBeforeError` counts only iterations where the client **received a successful commit response**.

## 8. Verification Sequence for Each Limit Layer

### 8.1. Case A — Address PAGE

1. Use an **isolated lab broker**, confirm disk usage is below `max-disk-usage`, and `lab.flow.page` is empty.
2. Run `FlowLimitsLab send page PAGE01 100` (via IDE or project Java runner).
3. Watch the broker console: `lab.flow.page` should transition to **paging** once message memory passes roughly 2 MiB; files in the paging directory should appear per page store mechanics.
4. Confirm the sender keeps committing messages while paging is active, provided disk/storage has room and no other limit triggers.
5. Run `FlowLimitsLab drain page PAGE01 100`, verify queue count drops; once all required references are ACKed, page files are gradually reclaimed by the broker over time.

**Key point to prove:** `max-size-bytes=2 MiB` is a **memory/paging** threshold, not a 2 MiB ceiling on total unconsumed messages. Never delete page files manually; file count and reclamation cadence depend on config, batching, and broker speed.

### 8.2. Case B — Address FAIL

1. Start with an empty `lab.flow.fail` queue.
2. Run `FlowLimitsLab send fail FAIL01 100`.
3. Once the address hits its 2 MiB threshold (or 64 MiB global if other load contributes), the producer can see an error at `send()`/`commit()`; the program logs `SEND_FAILED` and stops sending for this run.
4. Check how many **successfully committed** messages sit in the queue; receive/drain them with `FlowLimitsLab drain fail FAIL01 100`.
5. If no error occurs within 100 messages, verify that the threshold/policy is active, payloads actually have size, and no consumer is draining; raise `count` up to **256** in a resource-controlled lab.

Do not expect the error on **message #33 specifically**: dividing 2 MiB / 64 KiB ignores overhead, memory estimation, batching, and credits. With other client protocols, exception types or failure timing may differ.

### 8.3. Case C — Global Limit

To verify global limits independently, do not test only two addresses each capped at 2 MiB: they will page/fail **before** total message memory reaches 64 MiB.

An isolated test requires:

1. Creating a **separate lab environment** or adding addresses with high individual limits (never modify production queues).
2. Setting `global-max-size` low **yet appropriate for heap/test load**, such as 8 MiB, while the `PAGE` address has `max-size-bytes` larger than that.
3. Sending messages across addresses and watching **aggregate address memory usage** trigger address policies even though no individual address is full.
4. Verifying that addresses set to `FAIL`, `BLOCK`, or `PAGE` react according to **their own policies** when the global threshold triggers.

Never set `global-max-size` near zero on a real broker serving clients. Doing so triggers policies early across all addresses, causing unintended service disruption.

### 8.4. Case D — Disk Threshold, Without Filling a Real Disk

**Never test by writing junk files until the filesystem runs out of space.** That can corrupt journals and impact other brokers and host services.

A safer plan:

1. Use an **isolated Artemis instance on a test volume with an explicit quota**, holding no real data.
2. Measure actual disk used/free and confirm which mount the broker monitors.
3. Set `max-disk-usage` or `min-disk-free` relative to the test volume so the threshold is reached **before physical disk exhaustion**, then reload/restart per verified procedure.
4. Run a bounded producer; observe broker disk-limit warnings and client **BLOCK/FAIL** per version/protocol policy.
5. Lower usage via **valid message consumption/ACKs, broker-managed cleanup, or expanding the volume**—never delete journal/page files manually.
6. Confirm the producer recovers once resources are freed and metrics fall below the threshold.

If no isolated volume exists, **inspect configuration and metrics only**—never try to trigger disk-full on a shared laptop/workstation. With `BLOCK`, clients can stall indefinitely; always enforce operational timeouts/termination procedures and never let producers hang forever in CI pipelines.

### Expected Outcome Table

| Trigger | Setting Under Test | Expected Reaction to Record |
|---|---|---|
| Address `lab.flow.page` exceeds memory threshold | `max-size-bytes` + `PAGE` | Begins paging; producer can keep committing while storage suffices |
| Address `lab.flow.fail` exceeds memory threshold | `max-size-bytes` + `FAIL` | Producer receives error; rejected messages are not stored |
| Total message memory/count hits global threshold | `global-max-*` | Each address applies its own `address-full-policy` |
| Disk usage/free-space crosses threshold | `max-disk-usage` / `min-disk-free` | Applies `disk-full-policy`; does not automatically enable PAGE |
| Consumers ACK backlog and free resources | Below active thresholds | Broker can stop paging/blocking as state updates; timing depends on resource release |

## 9. Combining Policies in Production

A practical production design usually has **three rings of defense**:

~~~text
Layer 1: Address
  PAGE for orders requiring backlog retention
  FAIL/BLOCK for streams needing backpressure
  Never use DROP for data that cannot be lost

Layer 2: Global message memory
  global-max-size and/or global-max-messages
  Prevents multiple addresses from exhausting total memory budget together

Layer 3: Disk safety
  max-disk-usage or min-disk-free
  per-address disk-full-policy
  Early alerts + volume quotas + controlled autoscaling/runbooks
~~~

### 9.1. Backlogs Can Grow While Memory Stays Flat

Suppose producers emit 500 messages/s and consumers ACK 300 messages/s with 4 KiB average payloads. Backlog grows by **~200 messages/s**, or **0.78 MiB/s of payload**; after 10 minutes that is **~469 MiB of payload**, excluding metadata/page/journal overhead.

With `PAGE` active, the broker keeps memory flat near the address threshold while disk keeps growing. If you watch only heap usage, you can miss an impending disk exhaustion. Always track **queue age, backlog count, and disk growth rate** together.

### 9.2. Prioritize Alerting by "Time to Exhaustion"

An alert checking only "disk below 85%" can fire too late when ingress spikes. Add:

- **Current disk used/free** alongside the active broker threshold.
- **Storage growth rate** over time to forecast remaining runway.
- **Paging active** state and page-file count/bytes, especially on addresses with multiple multicast subscriptions.
- **Producer send/commit latency** p95/p99, error counts, and time spent in BLOCK.
- **Queue oldest-message age**, ready/delivering counts, and enqueue/dequeue/ACK rates.
- **Global address-memory usage** vs. `global-max-size` and total message count vs. `global-max-messages`.
- **Pressure sources**: broken down by address, queue, tenant, and producer type.

### 9.3. What to Do When Producers Are Blocked?

1. **Never** blindly raise memory/global/disk thresholds just to silence alarms.
2. Identify which layer is blocking: address full, global message memory, or disk threshold.
3. If caused by slow consumers: inspect downstream DB/API, consumer count, prefetch, retries/DLQs, and queue age.
4. If caused by disk growth: prioritize legitimate consumption, add storage capacity, or throttle producers; never delete journal/paging files manually.
5. If caused by misbehaving producers/tenants: block at the source and investigate auth/routing.
6. If apps must fail fast instead of hanging, configure `FAIL` **intentionally** on appropriate streams and ensure producers capture/log errors with retry budgets and idempotency.

### 9.4. Client Timeouts and Retries

When a Core/AMQP producer experiences backpressure, `send` or `commit` calls may wait depending on client/provider and confirmation mode. In the application:

- Set an **overall timeout** on send operations using connection/send/transaction timeouts supported by your provider.
- When retrying after a timeout, preserve a **stable `eventId`** for the same business message; the prior send may already have committed on the broker without the client knowing.
- Use circuit breakers/rate limiters when the broker hits thresholds, avoiding hot-loop retries from thousands of producers.
- Distinguish **policy `FAIL`** from socket/TLS/auth errors so the app takes the right action.
- Measure success by **confirmed send/commit outcomes**, not just method invocation counts.

Never let an application silently drop payment commands because of `DROP`; for critical messages, choose observable, end-to-end verifiable delivery and confirmation paths.

## 10. Common Errors and Diagnostic Table

| Symptom | Likely Cause | How to Verify |
|---|---|---|
| Producer blocked even though its own queue has very few messages | Global limit reached, or disk limit reached | Check global memory/count, disk usage/free, and address policy |
| Queue holds over 2 MiB despite `max-size-bytes=2 MiB` | Address is in `PAGE` mode (not a hard disk quota); overhead/in-flight credits also apply | Check paging state and total queue message count |
| Raised `page-size-bytes` yet disk still fills up | Page size only sizes individual files | Check backlog, page-file count, storage growth, and disk threshold |
| One slow topic subscriber slows everyone down | Multicast address retains references and pages due to the slow subscription | Monitor individual queues/subscriptions and address memory/paging |
| `FAIL` policy set yet producer does not error immediately | Async send/transaction/client ack mode; or config not loaded | Check `send/commit` outcome, client logs, and active broker settings |
| `max-disk-usage=85` yet broker blocks at another level | `min-disk-free` is also set and takes precedence; different mount/scan | Read running broker config, disk scan, and data paths |
| STOMP disconnects when disk is full instead of waiting | Protocol lacks the same credit flow control mechanism | Check broker logs, client protocol, and `disk-full-policy` |
| Raised `global-max-size` yet errors persist | Address or disk limit is triggering, not global | Check which layer actually triggered |
| Changing `address-full-policy` shows no effect | Duplicate config / different wildcard match, reload not applied | Inspect console/JMX address settings, startup logs, and config reload |
| Process crashes when disk runs out | Safety threshold misconfigured, large burst between scans, or another mount filled | Check disk metrics/scan period, journal I/O errors, backup/restore plan |
| Client resends and consumer sees duplicates | Uncertain commit outcome, producer retry | Enforce stable `eventId`, idempotent consumers, and auditing |
| Page files do not vanish immediately after ACKs | Page files may still hold references; cleanup/depage runs periodically | Check all queues/subscriptions, cursors, and broker metrics |

## 11. Self-Check Exercises

1. A broker has 20 addresses; each has `max-size-bytes=10MiB` via a wildcard. Are all addresses capped at 10 MiB **combined**? Which setting caps the whole broker?
2. When `global-max-size` reaches its threshold while Address A has not hit its own `max-size-bytes`, does A's `address-full-policy=FAIL` still apply?
3. Why can `PAGE` protect heap yet still lead to a full disk? Which configuration layer guards against that risk?
4. Between `max-disk-usage=85` and `min-disk-free=20GB`, which takes precedence when both are present in current Artemis?
5. Does `page-size-bytes=1MiB` cap a queue at a maximum of 1 MiB of data?
6. For a payment-command queue, should you use `DROP` or `FAIL/BLOCK/PAGE` when the address fills? What do producer and consumer need?
7. If the broker is in `PAGE` mode and one multicast subscriber stops ACKing, why can other subscribers suffer higher latency?
8. Core and STOMP producers both share `disk-full-policy=BLOCK`. Can we assume both will be blocked via the exact same credit mechanism?
9. Why shouldn't a `FAIL` test assert "the 33rd message must throw an exception" even though 2 MiB / 64 KiB is roughly 32?
10. If a broker restarts after operations accidentally deleted a page file, can that be considered a safe way to free disk? State the risks and alternatives.

**Reference Answers:** (1) No; each address gets 10 MiB—use `global-max-size`/`global-max-messages`; (2) Yes, the broker applies the address policy when global limits are full; (3) paging writes files—you need disk thresholds and backlog controls; (4) `min-disk-free`; (5) No, that is individual page file size; (6) avoid `DROP`, design ACK/retry/idempotency; (7) slow subscription references retain data and force the address to page; (8) no, protocols differ in flow-control capabilities; (9) overhead, credits, and memory accounting shift the boundary; (10) no, it can corrupt broker data—consume legitimately, expand volumes, and manage via broker tools.

## 12. Deployment Checklist and Official References

Before considering limits validated, verify every item:

- [ ] Broker/version and client protocol documented; XML matches the version's schema.
- [ ] `global-max-size`/`global-max-messages` placed at the **`<core>` level** with total usage monitoring.
- [ ] `max-size-bytes`/`max-size-messages` and `address-full-policy` placed in **`address-setting`**; wildcards verified per address.
- [ ] If using `PAGE`, disk/page files are monitored with dedicated storage limits/protections.
- [ ] `max-disk-usage` or `min-disk-free` sized with sufficient headroom and precedence understood; `disk-scan-period` matches storage growth speed.
- [ ] `disk-full-policy` chosen appropriately per address and protocol; `DROP` never used for mandatory data.
- [ ] Metrics exist for send/commit latency, backpressure, queue age, paging, and disk headroom; alerts fire **before** hard thresholds.
- [ ] Runbooks exist for BLOCK/FAIL without manual deletion of journal/page files.
- [ ] Load and failure-mode tests run on an **isolated instance** without filling production volumes.
- [ ] Producers use stable `eventId`s and consumers are idempotent on retries after ambiguous commits.

**Official Reference Docs (Artemis 2.57.0/latest at time of writing):**

- [Artemis — Paging](https://artemis.apache.org/components/artemis/documentation/latest/paging.html): address/global thresholds, policies, and disk controls.
- [Artemis — Flow Control](https://artemis.apache.org/components/artemis/documentation/latest/flow-control.html): Core/AMQP producer credits, `BLOCK`, and overshoot bounds.
- [Artemis — Address Settings](https://artemis.apache.org/components/artemis/documentation/latest/address-settings.html): `address-full-policy`, `disk-full-policy`, and wildcards.
- [Artemis — Configuration Reference](https://artemis.apache.org/components/artemis/documentation/latest/configuration-index.html): `global-max-size`, `global-max-messages`, `max-disk-usage`, `min-disk-free`, `disk-scan-period`.
- [Artemis — Configuration Reload](https://artemis.apache.org/components/artemis/documentation/latest/config-reload.html): check which settings support live reload instead of assuming every XML edit applies immediately.

**Conclusion:** Three separate questions must always be answered when throttling Artemis traffic: **(1) Does the whole broker still have message memory/count budget? (2) Does this address apply PAGE, BLOCK, FAIL, or DROP when full? (3) Does the volume still have enough free space for journals/paging to continue?** `global-max-*` protects aggregate message memory, `max-size-*` and `address-full-policy` govern individual addresses, and `max-disk-usage`/`min-disk-free` with `disk-full-policy` protect storage. Only when you measure all three layers and client behavior does your configuration become operationally sound.
