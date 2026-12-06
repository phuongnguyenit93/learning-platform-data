# Tools to inspect, export/import, and recover data when the broker is offline

> **Chapter:** Artemis Storage  
> **Scope:** Apache ActiveMQ Artemis using the **file journal** (unlike ActiveMQ Classic's KahaDB). This lesson focuses on the `artemis data` CLI to inspect, export, import, compact, and attempt recovery of data, plus procedures to avoid further data corruption while the broker is stopped.

## 1. Distinguishing three tasks: inspecting, moving data, and salvaging data

An Artemis broker fails to start after a disk incident, or unprocessed messages must be moved to an isolated environment. Operators often say "restore journal" loosely, yet there are **three distinct goals**:

- **Inspect:** read existing structures/records to see what messages and metadata remain, without intentionally altering original data.
- **Logical export/import:** extract message data into an intermediate XML format and feed it into a target broker. This is not a byte-for-byte copy of an entire instance.
- **Forensic recovery:** attempt to reconstruct messages from remaining journal records, **including already-ACKed or rolled-back records** if they have not been overwritten. Output may contain duplicate, already-processed, or incomplete messages.

In the Artemis CLI, actual subcommand names are **`data print`, `data exp`, `data imp`, `data compact`, `data recover`**; **not** `data export` or `data import`.

| Command | Purpose | Required broker state |
| --- | --- | --- |
| `artemis data print` | Read/report journal records | **Offline**: source broker must be stopped |
| `artemis data exp` | Export message data to journal-independent XML | **Offline**: source broker must be stopped |
| `artemis data imp` | Read XML and send data to a target broker | **Online**: target broker must be **running** |
| `artemis data compact` | Compact the journal using maintenance tooling | **Offline**; can mutate source files |
| `artemis data recover` | Attempt to salvage messages into a **new output journal** | **Offline**; execute on a snapshot/copy |
| `artemis data encode` / `decode` | Represent/recreate internal journal format | Low-level engineering tools; **not** a substitute for `exp`/`imp` |

**Key point of "when the broker is offline":** **journal reading, export, compact, and recover** run while the source broker is stopped. By contrast, **`imp` must connect to a running target broker**. Never try to use `imp` as a tool to copy files into a stopped broker.

## 2. Data components that must be preserved together

Artemis uses multiple logically linked storage regions:

```text
BROKER_INSTANCE/
├── etc/
│   ├── broker.xml             # addresses, queues, persistence, security...
│   └── ...                    # instance-related configurations
└── data/
    ├── bindings/              # bindings journal: queue/address metadata
    ├── journal/               # message journal and transaction records
    ├── paging/                # page files when addresses page
    └── large-messages/        # bodies of large messages
```

Each path above can be customized and placed on different volumes in `broker.xml`; **do not** assume every instance uses the exact illustrative layout.

Example properties defining file-store locations (excerpt inside `<core>`, not a complete `broker.xml`):

```xml
<bindings-directory>data/bindings</bindings-directory>
<journal-directory>data/journal</journal-directory>
<paging-directory>data/paging</paging-directory>
<large-messages-directory>data/large-messages</large-messages-directory>
```

### Why copying only `journal/` can break results?

- **Bindings** hold queue/address bindings and identifying metadata. If missing or version-mismatched, journal messages may remain while the broker cannot rebuild the proper target queues.
- **Message journal** holds message/transaction records and durable state per config.
- **Paging** may hold messages paged out of memory; reading only the message journal does not prove the backlog is complete.
- **Large-message directory** holds body data for large messages; having journal headers without body files is still an **incomplete** restore.
- **Configuration** governs storage paths and how the server interprets them. Restoring into the wrong broker instance, wrong paths, or HA setup can cause issues even if data bytes were copied cleanly.

Therefore, a **physical backup/restore** must preserve **one consistent set of state** across the entire store, volumes, and required config. Logical XML export covers only what the export tool supports; never treat it as a full backup capable of restoring all metadata, security, topology, or HA state.

## 3. Mandatory preflight before running offline data tools

### 3.1. Ensure the source broker is genuinely stopped

Evidence-preservation procedure when a broker is suspected of corruption:

1. **Stop ingress/producers** or divert traffic per HA runbook; identify the exact instance, node, and volume under investigation.
2. **Stop the source broker cleanly** if still running. Verify services/processes and sockets; do not rely solely on the web console being unreachable.
3. Ensure **no second Artemis process** is writing to the same journal and no HA peer has mounted the same volume. Never allow two writers on the same file-store.
4. Create a **consistent, immutable snapshot/backup** of bindings, journal, paging, large-messages, and related config files. If they span multiple volumes, coordinate the snapshot; uncoordinated snapshots can be inconsistent.
5. Run **read-only** inspection tools on a copy first; run mutating or recovery attempts on a **second copy**.
6. Record hashes, sizes, instance name, Artemis version, stop timestamp, source/target paths, and operator. Never delete "strange files" in the journal to try booting.

**Do not pass `--f` to bypass the running-broker protection check** merely because an operation was refused. The CLI provides that flag for certain tasks, but running concurrently against a live broker can yield untrustworthy snapshots or corrupt data.

Illustrative Linux example after **verifying the broker is stopped**:

```bash
# Example paths only; do not run without verifying volumes/HA.
export ARTEMIS_INSTANCE=/srv/artemis/instance-a

# Back up all data and configuration as one consistent file set.
mkdir -p /safe-backups/artemis-a-20261117
cp -a "$ARTEMIS_INSTANCE/data" /safe-backups/artemis-a-20261117/
cp -a "$ARTEMIS_INSTANCE/etc"  /safe-backups/artemis-a-20261117/
```

`cp -a` after shutdown fits a **single-host file store** example. If data resides on separate volumes or the broker uses a **JDBC store**, use the corresponding snapshot or database backup method; copying the `data` folder is not a JDBC backup.

### 3.2. Run the CLI from the **broker instance**, not the distribution

The commands below run from the `bin/artemis` script of an instance created via `artemis create`. For example:

```bash
"$ARTEMIS_INSTANCE/bin/artemis" help data
"$ARTEMIS_INSTANCE/bin/artemis" help data print
"$ARTEMIS_INSTANCE/bin/artemis" help data exp
"$ARTEMIS_INSTANCE/bin/artemis" help data imp
"$ARTEMIS_INSTANCE/bin/artemis" help data recover
```

On Windows/PowerShell, the instance script is typically:

```powershell
$env:ARTEMIS_INSTANCE = 'C:\brokers\artemis-a'
& "$env:ARTEMIS_INSTANCE\bin\artemis.cmd" help data
& "$env:ARTEMIS_INSTANCE\bin\artemis.cmd" data print --safe
```

Use an **Artemis CLI version compatible with the source journal** and check exact syntax with the instance's `help data <subcommand>`. Examples in this lesson use CLI commands supported by modern Artemis documentation; options may differ on older versions.

## 4. Inspecting the journal offline with `data print`

Run `print` while the **source broker is stopped**, preferably on a copy/snapshot. If paths are omitted, the CLI reads locations from the broker instance config:

```bash
# Does not mutate journal; avoids exposing sensitive payloads.
"$ARTEMIS_INSTANCE/bin/artemis" data print --safe
```

`--safe` is useful to inspect **data structure** without leaking message payloads into logs/terminals. For deeper analysis in an isolated, authorized environment, you can add:

```bash
"$ARTEMIS_INSTANCE/bin/artemis" data print --safe --verbose

# Example pointing to paths of a prepared snapshot:
"$ARTEMIS_INSTANCE/bin/artemis" data print --safe \
  --bindings /forensics/copy/data/bindings \
  --journal /forensics/copy/data/journal \
  --paging /forensics/copy/data/paging \
  --large-messages /forensics/copy/data/large-messages
```

In PowerShell, options are similar using Windows paths. `--bindings`, `--journal`, `--paging`, and `--large-messages` **override default paths** for that single invocation; never edit paths in production `broker.xml` just to investigate.

### What can and cannot be concluded?

| Observation from `print` | Valid conclusion | Must **not** be inferred |
| --- | --- | --- |
| Add-message record present | Journal once recorded the message | Message is still in the **current** queue or un-ACKed |
| ACK/delete/transaction record present | State-changing activity occurred | Can replay that record directly without resolving relationships |
| Incomplete transaction record present | Needs recovery/commit-state inspection | Transaction definitely committed or rolled back |
| Printed records without immediate error | Tool could read those records | **Entire** storage has zero corruption |
| Expected content not seen | Must check paths, paging, large messages, compaction | Message never existed |

`data print` is a **structure/record inspection tool**, not a live JMS queue query, does not perform business replay, and does not replace verifying broker startup in a restore environment.

**The `--reclaimed` option** can attempt to read additional records from reclaimed journal files. It is meant for forensics and **does not** guarantee recovering overwritten data; results can include stale records no longer valid in the current queue state. Printing internal messages can expose sensitive data, so restrict output and access.

## 5. Offline XML export: `data exp`

When you need a **logical export** of message data from a source file store:

```bash
# Source stopped, run from the corresponding instance.
"$ARTEMIS_INSTANCE/bin/artemis" data exp \
  --output /safe-backups/artemis-a-20261117/messages.xml
```

`exp` creates an XML file in an **Artemis-supported proprietary format**, largely independent of binary journal layout for feeding into `imp`. It is not JSON, CSV, an SQL dump, or a physical archive of the whole broker directory.

### 5.1. Exporting a single queue — check version

In **Artemis 2.55.0 and later**, `data exp` supports the repeatable `--queue` option to select queues to export:

```bash
"$ARTEMIS_INSTANCE/bin/artemis" data exp \
  --queue orders.pending \
  --output /safe-backups/artemis-a-20261117/orders-pending.xml
```

Queue filtering was added in Artemis 2.55.0; on older releases, do not assume `--queue` exists. Check with `help data exp`. Some messages may relate to multiple queues/subscriptions; always validate results on the target instance rather than assuming one queue export matches the entire broker.

### 5.2. Limitations of export

- Export reflects **data the tool could read and emit**, not proof that all damaged records/structures were saved.
- XML can contain **payloads, properties, and sensitive data**. Store in a protected directory with encryption and retention rules; never paste into chat/unnecessary logs.
- XML files can grow **very large** with heavy backlogs or large messages; estimate disk space and processing time.
- Export does not replace a consistent snapshot of **bindings + journal + paging + large messages + config** for full in-place restoration.
- Never export from a journal while the source broker continues writing; data can be inconsistent and the tool guards against concurrent access.

**When to use:** use `exp` when you want to **move logical message data** to another broker or obtain an easier-to-inspect representation than raw journals. If you need an exact rollback of an instance after an incident, a **consistent physical snapshot** remains the safer starting point.

## 6. XML import: `data imp` requires an **online target** broker

The easiest mistake to make: `data imp` **does not write directly to an offline journal directory**. It reads the XML produced by `data exp` and **ingests data over a network connection to a running target broker**.

Safe workflow:

1. Keep the **source broker offline/snapshotted** without mutating original data.
2. Create an **isolated target** Artemis instance configured with addresses/queues, security, paging/storage, and capacity matching recovery goals.
3. Start the **target broker** and verify the listener is reachable from where the CLI runs.
4. Run `imp` with the verified XML file using an account with only the required permissions.
5. Verify queue counts, sample `eventId`/bodies, durable subscriptions, TTLs, and consumer receive/commit behavior.
6. Cut over production traffic only after acceptance. If re-importing into a queue that already has data, have a **deduplication** plan.

Example (lab data):

```bash
# TARGET broker running at 127.0.0.1:61616.
# Do not hardcode secrets in scripts/repos; CLI args may appear in process lists.
"$ARTEMIS_INSTANCE/bin/artemis" data imp \
  --input /safe-backups/artemis-a-20261117/messages.xml \
  --host 127.0.0.1 \
  --port 61616 \
  --user "$IMPORT_USER" \
  --password "$IMPORT_PASSWORD"
```

Options `--input`, `--host`, `--port`, `--user`, and `--password` belong to **`imp`**, not `exp`. The CLI also has `--transaction`, `--sort`, and `--legacy-prefixes` for specific cases; do not enable them blindly without understanding their effects on transactions, ordering, and legacy destination names.

**Security warning:** Environment variables avoid hardcoding passwords in files, yet expanding them into `--password` can still expose values via process listings or shell history. With real data, use temporary credentials, isolated hosts, approved secret-handling practices, and revoke credentials after migration.

### Is import a "1:1 restore"?

**Not automatically.** When imported into a running broker, messages pass through the import code path; new IDs/metadata or state differences relative to the source journal can arise depending on tools/versions. Specifically verify:

- Queues, messages, and subscriptions actually recreated vs. requiring pre-declaration.
- Business ordering, selectors, TTL/expiration, scheduled delivery, and message groups.
- Already-processed/ACKed messages cannot be assumed absent across all leftover journal records.
- Duplicates if importing into populated destinations or running import multiple times.
- Handling partial import interruption: never assume re-running import is **idempotent**.

**Prefer a clean target broker snapshotted before import** so rollback is trivial: discard the test target instance and restart from the immutable XML source.

## 7. `data recover`: salvaging messages from the journal, not a full backup restore

When a journal holds old or potentially deleted records not yet overwritten, Artemis provides:

```bash
# Source OFFLINE; run on a backed-up copy.
# TARGET must be a NEW output directory, never the source journal directory.
"$ARTEMIS_INSTANCE/bin/artemis" data recover \
  --journal /forensics/copy/data/journal \
  --bindings /forensics/copy/data/bindings \
  --paging /forensics/copy/data/paging \
  --large-messages /forensics/copy/data/large-messages \
  --target /forensics/output/recovered-journal
```

`recover` tries to build a **new output journal** containing messages extractable from the remaining journal. By design, messages already **ACKed** or **rolled back** can also be reconstructed if their records have not been reclaimed/overwritten.

This creates a massive difference between:

- **Point-in-time consistent restore:** only messages still pending when the snapshot was taken.
- **Forensic recovery:** scavenging every readable record possible, including messages that were supposed to be **finished**.

Therefore, **never** drop `recovered-journal` straight into production and turn consumers on. First open it on an **isolated instance**, inspect payloads, message IDs, duplicates, and business state against the database/outbox. Some records may lack full bodies if large-message files or paging files were lost.

### The `--reclaimed` option

```bash
"$ARTEMIS_INSTANCE/bin/artemis" data recover \
  --journal /forensics/copy/data/journal \
  --target /forensics/output/recovered-with-reclaimed \
  --reclaimed
```

`--reclaimed` attempts to salvage extra data from reclaimed journal files, **without** guaranteeing full recovery. If blocks were overwritten, no tool can reconstruct lost bytes. `--target` must be separate; never write output into an active journal.

### Recovery is forensics, not HA

`recover` does not replace:

- Properly designed broker replication / shared-store HA.
- Consistent snapshots and periodic restore drills.
- Transactional outbox and consumer idempotency.
- Operational contracts for physically failing storage.

Collect incident evidence and back up raw state **before attempting recovery**. On genuinely failing filesystems or disks, prolonged read/write passes on the failing device can worsen damage; consider imaging/copying via specialized procedures and working on the copy.

## 8. `data compact`: journal maintenance while the broker is stopped

`compact` is an offline **journal compaction** tool, distinct from `recover`:

```bash
# Run ONLY on a test copy or after taking a verified backup.
"$ARTEMIS_INSTANCE/bin/artemis" data compact
```

Characteristics to know:

- Runs while the broker is **stopped**, against the matching journal and bindings files.
- **Mutates files in the store**; it is **not** read-only like `print`.
- Can compact the journal and drop unneeded records within a valid structure, but **does not** repair corruption or "undelete" messages.
- Do not compact prior to forensic recovery on original data: rewriting the journal can destroy the chance to read older records.
- Never compact a journal in use by a cluster or live broker.

When investigating/salvaging, the sound sequence is **raw snapshot → `print`/`exp` on copy → `recover` test on separate copy → verify → consider `compact` on a third copy**.

## 9. `encode`/`decode` and historical journal retention

Artemis also has `data encode` and `data decode` to represent/recreate the **internal journal format**. They serve low-level diagnostics/conversions; never substitute them for `data exp`/`data imp` when migrating **message data between brokers**. A text encoding does not carry the same semantics as a logical XML export.

If a system needs to investigate **already-cleaned records**, Artemis supports configuring **journal retention** to keep copies of journal files over time:

```xml
<!-- Fragment inside core config; evaluate disk capacity and version. -->
<journal-retention-directory unit="DAYS"
                             period="7"
                             storage-limit="5G">history</journal-retention-directory>
```

Retention **differs from backup**: it stores historical journal files within time/size caps, without automatically retaining all bindings, paging, large-message bodies, broker configs, and everything required for a consistent restore. When enabling history retention, monitor `history` disk usage; quota/retention can prune old files, while a full disk can halt the broker due to critical I/O errors.

For forensics, point `--journal` at a **copy** of the retention directory and run `data print` or `data recover`; never mutate history files directly while the production broker runs.

## 10. Goal-driven recovery workflow

```mermaid
flowchart TD
    I["Broker incident / data migration needed"] --> S["Isolate instance, stop writers,\ntake consistent snapshot"]
    S --> Q{"Goal?"}
    Q -->|"Diagnose"| P["data print --safe\non copy"]
    Q -->|"Migrate logical messages"| E["data exp --output XML\nsource offline"]
    E --> M["Create clean target broker,\nstart target"]
    M --> N["data imp --input XML\ntarget online"]
    Q -->|"Salvage old/deleted records"| R["data recover --target NEW\non copy"]
    R --> V["Restore into isolated lab,\nreconcile business IDs"]
    Q -->|"Compact valid store"| C["Back up first,\ndata compact while offline"]
    P --> T["Evaluate results"]
    N --> T
    V --> T
    C --> T
    T --> O["Verify JMS + broker metrics + business DB\nbefore reopening production"]
```

### Decision matrix

| Situation | Preferred | Avoid |
| --- | --- | --- |
| Cleanly stopped broker, migrating backlog | `data exp` → clean target broker → `data imp` | Copying fragmented journal files from one volume |
| Broker won't start, needs diagnosis | Snapshot → `data print --safe` and logs/errors | Deleting journal/paging files to "retry" |
| Suspected old records remain in journal | Snapshot → `data recover --target` | Putting recovered journal into prod without reconciliation |
| Healthy broker needing journal maintenance | Backup → offline `data compact` per runbook | Compacting while broker writes |
| Need exact point-in-time state preservation | Restore **consistent physical snapshot** on isolated instance | Treating XML export as full physical backup |
| Broker uses JDBC persistence | Appropriate DB backup/recovery plan; CLI has `--jdbc` options requiring config | Treating `data/journal` as the sole data source |

## 11. Java JMS verification example **after import**, without draining the queue

A common mistake is running a test consumer to verify and accidentally **ACKing and removing messages** from the salvaged backlog. Start by only **browsing** on the isolated target broker; perform controlled consume tests afterward on a copy.

Example with Artemis 2.50+ using Jakarta Messaging, Java 17+, Maven:

```xml
<dependency>
    <groupId>org.apache.artemis</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.57.0</version>
</dependency>
```

File `RestoreBrowseCheck.java`:

```java
import java.util.Enumeration;

import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.QueueBrowser;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class RestoreBrowseCheck {
    public static void main(String[] args) throws Exception {
        String url = required("ARTEMIS_URL");
        String user = required("ARTEMIS_USER");
        String password = required("ARTEMIS_PASSWORD");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        try (JMSContext context = factory.createContext(user, password)) {
            Queue queue = context.createQueue("orders.pending");
            QueueBrowser browser = context.createBrowser(queue);

            int samples = 0;
            try {
                Enumeration<?> messages = browser.getEnumeration();
                while (messages.hasMoreElements() && samples < 20) {
                    Message message = (Message) messages.nextElement();
                    System.out.println("eventId="
                            + message.getStringProperty("eventId")
                            + ", JMSMessageID=" + message.getJMSMessageID()
                            + ", expiration=" + message.getJMSExpiration());
                    samples++;
                }
            } finally {
                browser.close(); // Do not consume or ACK.
            }

            System.out.println("Browsed sample count=" + samples);
        }
    }

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing env: " + name);
        }
        return value;
    }
}
```

**Verification:** reconcile `eventId`s from sampled messages against manifests/outbox sources; check queue counts, bindings, expected durable subscriptions, and business state. `QueueBrowser` may provide only a **sample snapshot/view** depending on provider and paging level; "browsing 20 messages" **does not** prove millions of messages are all intact. Never use `receive()` to count because it alters queue state if ACKed.

## 12. Lab: testing export/import and recovery on test brokers

**Prerequisites:** two test Artemis instances A and B with separate data directories; queue `orders.pending` exists with persistent messages carrying property `eventId`; host has enough disk for snapshots and XML exports.

### Lab A — Offline export / online import

1. On A, send 100 persistent messages with distinct `eventId`s, commit, then stop producers.
2. Record queue count and expected event ID list; cleanly stop **A** and take a consistent snapshot.
3. Run `A/bin/artemis data print --safe`, then `data exp --output /safe/messages.xml`.
4. Create B with **empty storage separate from A**, configure queues/addresses and permissions, then **start B**.
5. From CLI, run `data imp --input /safe/messages.xml --host ... --port ...` against **online B**.
6. Run `QueueBrowser` on B to sample IDs; reconcile message count, schema, properties, and begin controlled consume tests on a copy.

**PASS:** B receives the expected messages per verification data with no unplanned duplicates. **Do not** require `JMSMessageID` to match journal A byte-for-byte.

### Lab B — File-store diagnostics

1. Stop A and snapshot again before any test.
2. Run `data print --safe` on the copy, explicitly passing `--bindings --journal --paging --large-messages`.
3. Compare journal records against the backlog recorded by queue metrics prior to shutdown; explain why "add message" record counts cannot directly equal queue depth.
4. Omit the **copy's** `large-messages/` or `paging/` in an isolated test to observe recovery limitations, then restore the intact snapshot. **Never** delete original files.

### Lab C — Forensic recover and compact

1. On test A, send/ACK several messages, stop the broker, and take a snapshot.
2. On a **copy**, run `data recover --target /forensics/recovered-journal`, never writing to the original journal directory.
3. Compare extracted event IDs, identifying which messages were previously ACKed and the duplicate-replay risk.
4. On **another copy**, run `data compact`, comparing journal size and the test broker's ability to read it after restore; do not expect compact to "salvage" deleted messages.
5. Document a restore checklist and response plan for corrupted records; never enable production consumers on a recovered store before reconciling.

## 13. Common errors and misconceptions

| Symptom / action | Issue | Correct action |
| --- | --- | --- |
| `artemis data export` reports unknown subcommand | Actual CLI command is `exp` | Use `data exp --output ...` |
| `artemis data import` does not exist | Actual CLI command is `imp` | Use `data imp --input ...` |
| `data imp` fails with connection refused when broker is off | Import **requires an online target broker** | Start the **target** instance; never import into an offline data directory |
| `data print` refused because broker is running | Safeguard against concurrent access | Stop the source broker; do not abuse `--f` |
| Export file is tiny or missing expected queue | Wrong instance/path, queue already ACKed, paging/large messages, version | Verify bindings/journal/paging/large paths and source data |
| After restore queues exist but large messages are missing | Missing `large-messages` or paging files | Use a complete snapshot; reconcile bodies/metadata |
| Recover finds already-processed messages | `recover` can salvage ACK/rollback records | Reconcile `eventId`s and business DB before replaying |
| Re-running import increases message count | Import is not idempotent by default | Use a clean/snapshotted target broker and check dedup |
| Compacting erased old records before forensics | Compact mutates the journal | Run forensics before compaction; always keep originals |
| Data folder has only journal while broker uses JDBC | Wrong persistence type | Identify JDBC store and consistent DB backups |
| Restoring broker into cluster causes node conflicts | Duplicate state/node identity or HA topology | Test on an isolated instance; follow HA/replication runbooks |
| XML export contains personal data | Logical dump holds payloads/properties | Encrypt, enforce ACLs, and set retention |

## 14. Safe execution checklist

- [ ] Identified **exact Artemis instance/version, file journal vs. JDBC store**, all storage paths/volumes, and HA topology.
- [ ] **Stopped the source broker** and verified no writers still touch the journal.
- [ ] Captured a consistent, immutable snapshot of **bindings, journal, paging, large-messages, and config** with checksums/manifest.
- [ ] Executed offline commands on a **copy** first; avoided `--f` to bypass server-running warnings.
- [ ] Distinguished `data print` (inspect), `exp` (XML export), `recover` (salvage), and `compact` (offline mutation).
- [ ] Remembered `data imp` connects to a **running target broker**, not editing an offline journal.
- [ ] Verified `--queue` is used only when supported by the export version (Artemis 2.55.0+).
- [ ] Never dropped a recovered journal straight into production; reconciled event IDs and ACKed/rolled-back messages.
- [ ] Protected payloads/credentials in XML files, CLI logs, and backups.
- [ ] Verified readability on an isolated instance: queue counts, controlled browse/consume, message bodies, and durable subscriptions.
- [ ] Prepared rollback plans, redrive rate limits, idempotency, and monitoring before reopening traffic.
- [ ] Did not confuse Artemis data tools with ActiveMQ Classic's KahaDB/MultiKahaDB.

## References

- [Apache ActiveMQ Artemis — Data Tools](https://artemis.apache.org/components/artemis/documentation/latest/data-tools.html): command names and options `print`/`exp`/`imp`/`recover`/`compact`.
- [Apache ActiveMQ Artemis — Command Line Interface](https://artemis.apache.org/components/artemis/documentation/latest/using-cli.html): broker instance scripts and command help.
- [Apache ActiveMQ Artemis — Persistence](https://artemis.apache.org/components/artemis/documentation/latest/persistence.html): bindings journal, message journal, paging, large messages.
- [Apache ActiveMQ Artemis — Data Retention](https://artemis.apache.org/components/artemis/documentation/latest/data-retention.html): retaining copies of journal files for historical investigation.
- [Apache ActiveMQ Artemis — Version History](https://artemis.apache.org/components/artemis/documentation/latest/versions.html): `exp --queue` since 2.55.0.
