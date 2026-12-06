# Reclaiming journals, pages, and unreferenced message data

> **Chapter:** Artemis Storage  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ — exploring ActiveMQ Classic and Artemis for asynchronous communication via queues/topics, routing, and JMS; Java producers/consumers, acknowledgments, transactions, redelivery, DLQs, security, and reliable broker operations.  
> **Scope:** Apache ActiveMQ **Artemis**, specifically the lifecycle of journal records, page files, and large-message files after messages are no longer referenced. Examples use Artemis 2.x, Java 17, and Jakarta JMS. ActiveMQ Classic KahaDB mechanisms and parameters **must not** be substituted for Artemis.

## 1. Queue is empty yet disk usage stays high: is this a leak?

An Artemis broker runs queue **orders.work**. During peak hours, millions of persistent messages arrive faster than consumers; the address enters paging and storage usage climbs. Once consumers catch up, queue message count drops to 0, yet the journal directory still has many files and the paging directory may not shrink immediately.

Three common wrong conclusions:

1. **ACK means immediate file deletion.** In reality, ACK/commit releases the broker's redelivery obligation at the **logical layer**. There is no 1-to-1 mapping of one message to one independent file that must be deleted immediately.
2. **An empty queue means the message has no remaining references.** With multicast or multiple subscriptions, a message may still be referenced by another queue; DLQs and expiry queues can also retain messages.
3. **Old journal/page files can be deleted to free space.** These files tie into recovery records, transactions, cursors, and references; manual deletion can lose messages or prevent broker recovery.

~~~mermaid
flowchart TD
    P["Persistent send"] --> R["Address routing"]
    R --> Q["One or more queue references"]
    Q --> A{"Have all references validly finished?"}
    A -->|No| K["Must retain required message/metadata"]
    A -->|Yes| L["Message is logically no longer live"]
    L --> J["Journal: reclaim, reuse, or compact"]
    L --> G["Paging: page cursor cleanup"]
    L --> M["Large-message: body cleanup"]
    J --> D["Physical file space may still be retained"]
    G --> D
    M --> D
~~~

**Core thesis:** distinguish three milestones: **message has zero references**, **data is eligible for reclamation/reuse**, and **disk blocks are actually returned to the filesystem**. These milestones do not necessarily happen at the same instant.

## 2. What types of data does Artemis store?

These directories usually belong to the broker instance and are defined in `broker.xml`; actual paths may differ on Docker, Kubernetes, Linux, or Windows.

| Region | Artemis configuration element | Role | Reclamation behavior |
|---|---|---|---|
| **Message journal** | `journal-directory` | Persistent message records, references, ACKs, transactions, and message metadata | Records become obsolete; files are reclaimed, compacted, or reused |
| **Bindings journal** | `bindings-directory` | Queues, bindings, and topology metadata | Does not vanish merely because message count is 0 |
| **Paging store** | `paging-directory` | Per-address page files when broker pages | Pages cleaned up once subscriptions/cursors no longer need messages on them |
| **Large-message store** | `large-messages-directory` | Separately stored large-message bodies | Handled by reference/message lifecycle and cleanup |
| **Other areas** | logs, snapshots, backups, PVCs, volumes | Data outside message ACK lifecycle | Requires separate retention/volume policies |

Do not judge broker disk usage from a single folder. **Bindings**, **journal**, **paging**, and **large messages** have distinct responsibilities.

### 2.1. Where do references live?

A message routes to one or more queues. With a **MULTICAST** address, two queues can both require message M1:

~~~text
                Address invoice.events
                        |
           +------------+------------+
           |                         |
     Queue accounting          Queue analytics
        reference M1              reference M1
           |                         |
       ACK succeeded        consumer offline, un-ACKed
           |                         |
     reference cleared       reference M1 still active
           +------------+------------+
                        |
             M1 cannot yet be considered
             completely unused
~~~

If the accounting consumer finishes while the analytics consumer has not yet processed it, the broker must not lose the payload needed by analytics.

That is why reclamation troubleshooting must inspect **every queue/subscription bound to the address**, not just the queue the app team watches on a dashboard.

### 2.2. Cases where data cannot be freed yet

- **Dispatched message not yet ACKed**: the consumer might die, so the broker must stay capable of redelivery.
- **Uncommitted JMS transaction**: ACK is not final yet; rollback can make the message eligible for redelivery.
- **Prepared XA transaction**: the broker owns recovery obligations and cannot arbitrarily discard related records.
- **Offline durable subscription**: messages may remain waiting for the subscriber to return.
- **Messages moved to DLQ/expiry queue**: the message left its original queue but still holds a reference in the target queue.
- **Scheduled delivery or special states**: messages whose delivery time has not arrived must still be retained.
- **Page subscriptions/cursors**: the broker still needs pages to serve queues that have not finished reading them.

Specifically, **received** is not **acknowledged**. A consumer log showing a message was received does not prove journal/page space is eligible for reclamation.

## 3. Journal reclamation: logical records die, yet files do not necessarily vanish

### 3.1. The journal does not store one file per message

The Artemis journal writes records sequentially. Records represent message additions, reference additions, acknowledgments, transactions, and recovery state. When an ACK arrives, the broker is not forced to immediately truncate the message's bytes inside the journal file.

Conceptual example:

~~~text
File J1:
  ADD message M1
  ADD reference M1 -> queue A
  ADD reference M1 -> queue B
  ADD message M2
  ACK M1 on queue A
  ACK M2 on queue A
  ... subsequent records ...

At this moment:
  - Reference M1 -> queue B is still live.
  - Several other records are logically obsolete.
  - File J1 remains a valid physical file.
~~~

Artemis can use these records to rebuild state after a broker restart. **Deleting a file because it contains many old records can corrupt recovery.**

### 3.2. Reclaim, reuse, and compaction are three different things

| Mechanism | Meaning | Observed effect |
|---|---|---|
| **Reclaim journal file** | File holds no live records needing retention, so it can return to the available file set | Does not require immediate file deletion |
| **Reuse / journal file pool** | File is kept for new writes, avoiding constant file creation/deletion | Byte count in journal directory may stay steady after queues empty |
| **Compaction** | Consolidates live records out of sparsely populated files so other files can be freed/reused | Can incur I/O and does not run after every ACK |
| **Filesystem release** | Files are deleted/truncated or blocks are returned to OS/volume | Not in a 1:1 ratio with message ACKs |

**Potentially healthy sign:** after a load burst, the journal directory stays large yet remains flat across subsequent send/receive cycles. The broker is **reusing space** rather than returning all of it to the OS.

**Sign requiring investigation:** queues/backlogs are confirmed empty, yet journal, paging, or large-message directories grow unboundedly across comparable cycles. In that case, look for unreleased references, stuck transactions/cursors, or operational faults.

### 3.3. Configurations affecting the journal

The XML fragment below is for **Artemis `broker.xml`**, in a valid broker element position:

~~~xml
<journal-file-size>10485760</journal-file-size>
<journal-min-files>2</journal-min-files>
<journal-compact-min-files>10</journal-compact-min-files>
<journal-compact-percentage>30</journal-compact-percentage>
~~~

Explanation:

- **`journal-file-size`**: size of each journal file; e.g., 10 MiB. Never treat changing this parameter as a command to shrink a populated journal.
- **`journal-min-files`**: keeps a minimum number of journal files; therefore, the journal directory may never drop to 0 bytes.
- **`journal-compact-min-files`**: file-count threshold to consider compaction; it does not mean reaching N files deletes them immediately.
- **`journal-compact-percentage`**: a compactor criterion evaluating live-record density; a value of 30 does not mean ACKing 30% frees 30% of disk automatically.

These values are **illustrative only**, not production recommendations. Consider storage backend, file pool, workload, version, and active config before tuning.

### 3.4. When can a journal file not be reclaimed yet?

A file may still contain **live records**, even if many messages inside it were ACKed. The broker still needs those records for recovery. In that case, reclamation depends on the journal lifecycle/compaction rather than slicing bytes out of the middle of a file.

Conditions to check:

1. Do any queues or durable subscriptions still hold references?
2. Are there un-ACKed/delivering, scheduled, DLQ, or expiry-queue messages?
3. Are there uncommitted transactions or prepared XA transactions?
4. Is the journal retaining files for **reuse** or has the compactor not reached its threshold?
5. Are producers still writing new messages while you measure?

**Never run commands to delete journal files directly**, even when the broker is stopped. Follow backup/restore runbooks and version-appropriate official tools if real maintenance is needed.

## 4. Paging: page files persist based on progress across multiple queues

### 4.1. When does Artemis page?

With **`address-full-policy = PAGE`**, when an address meets its full condition per address settings, Artemis can move messages into page files instead of keeping the whole backlog in memory.

Example lab configuration placed in the existing **`address-settings`** section:

~~~xml
<address-setting match="lab.storage.jobs">
    <address-full-policy>PAGE</address-full-policy>
    <max-size-bytes>2097152</max-size-bytes>
    <page-size-bytes>1048576</page-size-bytes>
</address-setting>
~~~

This uses small thresholds to actively observe paging:

- **`max-size-bytes` = 2 MiB**: address size threshold per broker accounting; **not a hard disk quota**.
- **`page-size-bytes` = 1 MiB**: target size per page file; actual file size can be influenced by records and message sizes.
- **`PAGE`**: strategy when the address meets the configured condition.

If the address also matches other policies or wildcard rules, **merge the configuration** rather than creating duplicate rules and guessing which applies. Do not copy lab thresholds into production.

### 4.2. Why can a page not be deleted when only one queue has ACKed?

Page files are stored per **address**, whereas consumption progress is tracked via each queue's **page subscription/cursor**.

~~~text
                       Address A
                     Page P: M1..M100
                          |
               +----------+-----------+
               |                      |
          Queue fast              Queue slow
        ACKed all of P        still needs M60
               |                      |
          cursor past P        cursor still needs P
               +----------+-----------+
                          |
                  Page P still has data
                  needed for Queue slow
~~~

A page must become eligible for cleanup across **all related cursors/subscriptions**, not just the fast queue. Page deletion can occur in steps and lag behind the final ACK commit.

**Edge case example:** a page holds 1,000 messages; 999 are ACKed, yet one message is held by a durable subscription. The page file is not necessarily eligible for reclamation yet; there is no mechanism that deletes 99.9% of the file's bytes proportionally to ACKs.

### 4.3. Exiting paging state does not mean the page directory is empty

Distinguish:

- Whether the address **is currently paging new messages**.
- Whether **uncleaned page files** still exist.
- How many **ready/delivering** messages each queue has.
- Which pages each cursor has finished.
- Whether any queue holds **expired**, **DLQ**, or redelivery-pending messages.

An address can leave active paging mode once memory pressure drops while still having a **paged backlog**. Dashboards therefore need both **address/page metrics and queue metrics**, not just a single `isPaging` flag.

### 4.4. Why never delete page files manually?

Page files and page subscription/cursor states are tied to broker records. Deleting referenced files can cause read errors, message loss, or recovery failures.

Actions like deleting the entire paging, journal, or large-messages directory are **not cleanup fixes**. When messages must be purged per business policy, use the appropriate broker management API, confirm the exact queue/address, take backups, and conduct an impact analysis.

## 5. Large messages: body files have their own lifecycle

Some large messages are handled by Artemis's **large-message mechanism**, storing bodies separately in **`large-messages-directory`** while the journal keeps the data needed to manage messages/references. The large-message threshold relates to client/protocol/configuration, so never assume every message above one fixed size takes the exact same path in all environments.

~~~text
Message metadata / queue references
            |
            +---- Journal / queue lifecycle
            |
            +---- Large-message body file
                         |
              any reference still needs data?
                |                  |
               Yes                 No
                |                  |
            Keep retained      Eligible for cleanup
~~~

With multicast, two queues can reference the same message. When queue A ACKs while queue B is offline, the broker still needs the body to deliver to B. Only when no retaining references remain and storage conditions conclude does the body become eligible for cleanup.

**Existing large files are not automatically a leak.** Messages may still be live or cleanup may still be pending. Conversely, seeing no files does not prove all metadata/transactions are clean without checking broker state.

### 5.1. Comparing symptoms by directory

| Symptom | Likely conditions to inspect |
|---|---|
| Journal directory does not shrink after ACK | File reuse/pool, interleaved live records, compaction thresholds |
| Paging directory still has many files | Not all queues ACKed, offline durable subscriptions, unreleased page cursors |
| Large-message directory still has body files | Live message/references or pending cleanup |
| Bindings directory has files | Queue/binding metadata is stored separately, not tied 1:1 to message count |
| `df` reports full while `du` is small | Unlinked files still open by a process, snapshot/volume accounting, or checking wrong path/volume |

## 6. Runnable lab: trigger paging then drain via JMS transactions

Lab goal: **separate the moment backlog grows/ACK completes from when files are reused/cleaned up**. Use an already-started Artemis broker; do not recreate the environment and never touch production queues.

### 6.1. Queue and paging policy

Fragment inside **`addresses`** of Artemis `broker.xml`:

~~~xml
<address name="lab.storage.jobs">
    <anycast>
        <queue name="lab.storage.jobs" durable="true"/>
    </anycast>
</address>
~~~

Fragment inside **`address-settings`**:

~~~xml
<address-setting match="lab.storage.jobs">
    <address-full-policy>PAGE</address-full-policy>
    <max-size-bytes>2097152</max-size-bytes>
    <page-size-bytes>1048576</page-size-bytes>
</address-setting>
~~~

If the queue or rule already exists, **do not add duplicates**. Reload/apply configuration per broker procedures. Lab user needs send/consume permissions. Ensure no other consumers are attached to the queue before starting.

### 6.2. Maven

Project layout:

~~~text
artemis-storage-lab/
├── pom.xml
└── src/main/java/lab/StorageLifecycleLab.java
~~~

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>lab</groupId>
  <artifactId>artemis-storage-lab</artifactId>
  <version>1.0.0</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.apache.activemq</groupId>
      <artifactId>artemis-jakarta-client</artifactId>
      <version>2.40.0</version>
    </dependency>
    <dependency>
      <groupId>jakarta.jms</groupId>
      <artifactId>jakarta.jms-api</artifactId>
      <version>3.1.0</version>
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
        <version>3.5.0</version>
      </plugin>
    </plugins>
  </build>
</project>
~~~

### 6.3. Batched Java producer and consumer

Create **`src/main/java/lab/StorageLifecycleLab.java`**:

~~~java
package lab;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class StorageLifecycleLab {
    private static final String QUEUE = "lab.storage.jobs";
    private static final int COUNT = 150;
    private static final int BODY_CHARS = 32 * 1024;

    private StorageLifecycleLab() {}

    public static void main(String[] args) throws Exception {
        if (args.length != 1
                || (!"send".equals(args[0]) && !"drain".equals(args[0]))) {
            throw new IllegalArgumentException("Run in send or drain mode");
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = requiredEnv("BROKER_USER");
        String pass = requiredEnv("BROKER_PASSWORD");
        ConnectionFactory factory = new ActiveMQConnectionFactory(url);

        try (JMSContext context = factory.createContext(
                user, pass, JMSContext.SESSION_TRANSACTED)) {
            Queue queue = context.createQueue(QUEUE);
            if ("send".equals(args[0])) {
                sendBatch(context, queue);
            } else {
                drainQueue(context, queue);
            }
        }
    }

    private static void sendBatch(JMSContext context, Queue queue)
            throws Exception {
        String body = "x".repeat(BODY_CHARS);

        for (int i = 1; i <= COUNT; i++) {
            TextMessage msg = context.createTextMessage(body);
            msg.setIntProperty("labSequence", i);

            context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .setTimeToLive(0)
                    .send(queue, msg);

            if (i % 10 == 0) {
                context.commit();
                System.out.println("SEND_COMMITTED through=" + i);
            }
        }

        if (COUNT % 10 != 0) {
            context.commit();
        }
    }

    private static void drainQueue(JMSContext context, Queue queue)
            throws Exception {
        JMSConsumer consumer = context.createConsumer(queue);
        int received = 0;

        while (received < COUNT) {
            Message msg = consumer.receive(5000);
            if (msg == null) {
                System.out.println("RECEIVE_TIMEOUT count=" + received);
                break;
            }

            int seq = msg.getIntProperty("labSequence");
            received++;
            if (received % 10 == 0) {
                context.commit();
                System.out.println("ACK_COMMITTED count=" + received
                        + " lastSequence=" + seq);
            }
        }

        if (received % 10 != 0) {
            context.commit();
        }

        System.out.println("DRAIN_FINISHED received=" + received);
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing env var " + key);
        }
        return value;
    }
}
~~~

**Reading the example accurately:**

- Each message has roughly **32 KiB ASCII body**, totaling 150 messages or about **4.7 MiB body** plus overhead. The 2 MiB address threshold makes paging likely; actual page file count depends on broker runtime behavior.
- Producer sends **persistent** messages and commits JMS every 10 messages. Sending inside a transaction is incomplete until commit.
- Consumer uses **`SESSION_TRANSACTED`** and commits ACKs every 10 messages. If the process dies mid-batch, uncommitted messages can redeliver.
- The code does **not** touch a business database; ACK logs reflect only the JMS transaction.
- One **`drain`** run processes at most 150 messages. Do not run **`send`** multiple times and expect one drain to clear all seeded data.
- Payloads may be compressed/serialized depending on client/provider; confirm paging via **metrics and page files** rather than raw body math alone.

### 6.4. Acceptance phases

Set PowerShell environment variables matching the lab broker:

~~~powershell
$env:BROKER_URL = "tcp://127.0.0.1:61616"
$env:BROKER_USER = "lab"
$env:BROKER_PASSWORD = "mat-khau-lab"
mvn -q -DskipTests package
~~~

**Phase A — before sending:** ensure the lab queue is empty with no other consumers; record queue message count, delivering count, address size, paging status, page count, and sizes of all storage areas.

**Phase B — build backlog:**

~~~powershell
mvn -q exec:java "-Dexec.mainClass=lab.StorageLifecycleLab" "-Dexec.args=send"
~~~

Verify the producer prints **`SEND_COMMITTED`** in batches and queue backlog grows. With `PAGE` applied, the broker can create page files once the address exceeds the lab threshold.

**Phase C — drain and ACK:**

~~~powershell
mvn -q exec:java "-Dexec.mainClass=lab.StorageLifecycleLab" "-Dexec.args=drain"
~~~

Expect **`ACK_COMMITTED count=150`**, followed by **`DRAIN_FINISHED received=150`** if all messages were still pending and untouched by other clients. Queue count can drop to 0.

**Phase D — re-measure:** compare page count, journal directory, paging directory, large-message directory, and filesystem space across multiple timestamps. Do not expect the journal folder to drop to 0 bytes. If page cleanup has not occurred immediately, check related queues/cursors and wait for valid cleanup rather than deleting files manually.

**Phase E — uncommitted receive:** in an isolated lab, simulate consumer death before a commit; verify redelivery and that un-ACKed data remains preserved by the broker.

### 6.5. Read-only measurement command in Docker

If your lab image actually uses data path **`/var/lib/artemis-instance/data`**, you can run on the host:

~~~powershell
docker exec amq-lab sh -c 'du -sh /var/lib/artemis-instance/data/journal /var/lib/artemis-instance/data/paging /var/lib/artemis-instance/data/largemessages /var/lib/artemis-instance/data/bindings'
~~~

**You must confirm actual paths from `broker.xml`/runtime configuration**, as images, volumes, and instances vary. The command only measures folder usage; it does not capture full PVC blocks or backups/snapshots. Combine file counts, queue/management metrics, and timestamps to understand trends.

**Never** run commands that directly delete journal/page/large-message files, even if timestamps look old or queue count is 0.

## 7. Three layers of metrics to monitor separately

### 7.1. Message and queue state

- Per-queue **message count**, delivering/in-flight count, and consumer count.
- Address size, paging state, page count, and page subscription/cursor state where supported by management APIs.
- Offline durable subscriptions, DLQs, and expiry queues.
- Uncommitted/unrolled-back transactions, prepared XA, and scheduled messages.
- Enqueue/dequeue/ACK counters: distinguish **historical counters** from currently pending messages.

### 7.2. Storage file state

- Journal size and count of active/reusable files.
- Per-address page files and page cleanup after cursors advance.
- Large-message files and payload types holding references.
- Storage errors, journal errors, and paging cleanup warnings.
- I/O latency, disk pressure, and percentage of free volume space.

### 7.3. Filesystem/volume state

- **`du`** typically reflects sizes of visible files under a path.
- **`df`** reflects block usage across the whole filesystem; it can differ from `du` due to unlinked open file descriptors, snapshots, reserved blocks, overlay filesystems, or paths sitting on different volumes.
- PVC/disk quotas and backups/logs can consume space outside the broker data directory.

Example: queue hits 0 and page directory shrinks, yet `df` stays nearly full due to the journal pool, snapshots, or growing logs. That is not evidence of failed page cleanup.

## 8. Diagnostic runbook when disk usage does not drop

### Step 1 — identify exact storage paths

Check runtime config for **`journal-directory`**, **`bindings-directory`**, **`paging-directory`**, and **`large-messages-directory`**; in Docker/Kubernetes verify exact mounts/PVCs. Do not compare host data against a different directory inside a container.

### Step 2 — prove the backlog is truly gone

Inspect **every queue bound to the same address**, including offline durable subscriptions; check delivering, scheduled, redeliveries, DLQs/expiry, and uncommitted transactions. Never treat one queue count of 0 as the truth for the entire address.

### Step 3 — identify which *region* consumes disk

| Growing region | Priority investigation |
|---|---|
| **Journal** | Live records, `min-files`/pool, compaction thresholds, prepared transactions, new write rate |
| **Paging** | Slow subscriptions, paged backlog, cursors not past pages, page cleanup errors |
| **Large messages** | Large-message references, body file cleanup, messages remaining on other queues |
| **Bindings** | Queue/topology metadata, journal file reuse; not tied directly to each ACK |
| **Outside broker data** | Snapshots, logs, heap dumps, filesystem block accounting |

### Step 4 — sample metrics across multiple timestamps

Seeing 20 journal files once when the queue is empty does not prove a leak. Run several equivalent send/drain cycles and measure bytes per directory. If usage **stabilizes** and reuses space, that may be normal; if it climbs continuously even with zero remaining references, collect logs/metrics to investigate.

### Step 5 — change config only after knowing the root cause

Adjusting compaction thresholds, page size, or address limits can impact I/O/latency and recovery. Test changes in a lab broker with fault injection, and document SLOs, backups, and rollout plan. Never shrink `journal-min-files` excessively just to make `du` numbers look smaller.

### Step 6 — use official management APIs if data must be deleted

Purging/deleting queues or expiring messages may be valid per retention rules, but it is a **destructive operation**. Require scope, approvals, and backups; verify impact on other queues/subscriptions. Never substitute file deletion inside data directories.

### Step 7 — verify acceptance

After intervention, confirm together: queue counts, delivering, DLQs/expiry, page metrics, journal file stability, volume free space, and a persistent send/consume + broker restart test (if part of the test plan). The goal is **correct recovery without message loss**, not merely lowering disk numbers.

## 9. Five scenarios that commonly cause confusion

**Scenario A — fast queue is empty yet page files remain.**  
A MULTICAST address has a fast queue and a slow queue. Fast ACKed everything; slow still has messages. Page files may still be needed by slow. Checking fast alone is insufficient.

**Scenario B — DLQ grows after retries.**  
Messages left the original queue but now sit in the DLQ. That **transfers storage responsibility**, rather than necessarily freeing payloads from storage.

**Scenario C — queue is empty yet journal directory stays constant.**  
The journal maintains a file pool/`min-files` and retains records/files for reuse. Watch the trend rather than demanding a 0-byte folder.

**Scenario D — received, but transaction has not committed.**  
Consumer received messages and crashed before JMS commit. The broker can redeliver; the data must still be retained.

**Scenario E — no longer paging, yet page files remain.**  
The address eased off and stopped writing new pages, but queue/page cursors have not finished consuming older pages. Do not delete pages based solely on the `isPaging` flag.

## 10. Self-check exercises

1. **Journal lifecycle:** Why do journal files remain after ACKing 150 messages? Distinguish live/dead records, `min-files`, reuse, and compaction.
2. **Multiple queues:** A message routes to two subscriptions. One ACKs; the other is offline. Can the message be treated as unreferenced? Sketch the remaining references.
3. **Paging:** A page holds 1,000 messages, 999 ACKed. Why might the page file still be kept?
4. **Transactions:** A consumer received 20 messages without committing. What happens if the broker or consumer crashes?
5. **Large messages:** Large body files remain on disk after queue A empties. Which queues/transactions must you check before suspecting broken cleanup?
6. **`du`/`df` discrepancy:** If page files disappeared yet the filesystem remains full, what causes could exist besides live messages?
7. **Operational safety:** Why must you never delete journal/page files manually even when the broker is stopped?
8. **Real measurement:** Run one send/drain cycle and measure 3 times after ACK. What evidences stable file reuse, versus suspicious unbounded growth?

## 11. Operational checklist

- [ ] Identified the exact data directory and volume of the Artemis instance.
- [ ] Understood the difference between logical ACK and physical file cleanup.
- [ ] Checked every queue/subscription on the address, including offline durable subscriptions.
- [ ] Checked delivering, scheduled, transactions/rollbacks, and prepared XA if applicable.
- [ ] Checked DLQs and expiry queues; did not treat them as vanished data.
- [ ] Checked journal `min-files`/pool/compaction thresholds.
- [ ] Checked page subscriptions/cursors and pages with remaining references.
- [ ] Distinguished large-message files from journal and page files.
- [ ] Cross-checked `du`, `df`, snapshots, and PVC quotas.
- [ ] Tested send/drain on a lab queue with persistent messages and transactions.
- [ ] Never directly deleted journal/page/large-message files to free disk.
- [ ] Configured alerts on disk headroom, oldest message age, page growth, and storage errors.

## 12. Conclusion

**Data reclamation in Artemis is governed first by references and commit state, not by seeing an ACK and immediately deleting files.** The journal reuses files and compacts conditionally; paging cleans up pages only once all involved queues/cursors no longer need the data; large-message bodies have their own lifecycle.

When queues are empty yet disk stays large, distinguish **live references, legitimately retained file pools, incomplete page cursors, and filesystem accounting**. Reliability does not come from forcing data folders empty, but from ensuring **messages that must stay are never lost, obsolete data is safely reclaimed or reused, and storage does not grow out of control**.
