# Backing Up Configuration, Data, and Rehearsing Recovery

> **Chapter:** Operations  
> **Scope:** Apache ActiveMQ Classic and ActiveMQ Artemis. This guide focuses on data inventory, creating consistent copies of the message store, protecting configuration/secrets, and rehearsing restores with reconciliation. Examples use Linux, PostgreSQL, and Java/Jakarta JMS; adapt paths, service names, and versions to your actual environment.

## 1. Broker Backups Must Include Both Configuration and Message State

Backing up only **activemq.xml** or **broker.xml** cannot recover pending messages. Copying only the journal/store without compatible configuration, credentials, TLS material, and plugins can also prevent the broker from starting or clients from connecting.

A recoverable backup set must include:

1. **Broker configuration:** destinations/addresses, persistence adapter, acceptors/connectors, security, HA policy, limits, plugins, and logging.
2. **Persistent message store:** queue/topic state, transaction state, bindings, paging, and large messages depending on broker.
3. **External dependencies:** databases, shared filesystems, mounted volumes, and paths outside the instance directory.
4. **Security material:** certificates, truststores, keystores, JAAS/users/roles, and secret references.
5. **Runtime contract:** broker/client versions, Java version, plugins, protocols, service units, JVM options, and effective data paths.
6. **Backup evidence:** timestamp, checksums, manifest, consistency point, and archive verification results.

```mermaid
flowchart TB
    CFG["Broker configuration<br/>security / TLS / plugins"] --> BK["Backup set<br/>manifest + checksum"]
    STORE["Persistent store<br/>KahaDB / journal / paging"] --> BK
    DB["External database / shared storage"] --> BK
    SEC["Secret references<br/>certificates / keys"] --> BK
    BK --> OFF["Encrypted off-host<br/>immutable retention"]
    OFF --> REST["Restore to isolated environment"]
    REST --> VAL["Broker recovery + JMS probe<br/>eventId reconciliation"]
    VAL --> DR["Approved recovery / cutover"]
```

### 1.1. Backup Is Distinct From HA and Replication

| Mechanism | Purpose | What It Does Not Replace |
|---|---|---|
| **Backup/restore** | Recover from a saved point-in-time after corruption, accidental deletion, storage loss, or disaster | Does not shift traffic instantaneously |
| **HA primary/backup** | Maintain service when a node fails within the supported fault model | Not an independent historical copy; errors/accidental deletes can propagate to backup |
| **Replication** | Keep data on another node to support failover | Does not replace immutable backups |
| **Network of Brokers** | Forward messages across brokers with separate stores | Not a single cluster-wide store; each broker/store needs backup |

Backups must reside **outside the broker's failure domain**. If backups live on the same disk or under the same delete-capable account as the message store, they can vanish in the same incident or mistake.

### 1.2. RPO/RTO for Backups

- **Backup RPO:** acceptable data loss window between two recoverable backup points.
- **Restore RTO:** time from recovery decision until the broker and business flows meet operational criteria.
- **Backlog recovery time:** time to drain accumulated backlog after the broker returns; should be tracked as a separate SLO.

Scheduling backups every 15 minutes does not prove a 15-minute RPO. You must verify jobs succeed, copies leave the host, checksums validate, and restores work. RPO must be anchored to **the latest data point actually proven recoverable**.

## 2. Pinpointing the Exact Location of the Message Store

Never assume every broker stores data under the same directory. Before backing up, inventory effective paths from runtime configuration, including paths outside the installation directory.

### 2.1. ActiveMQ Classic with KahaDB

In **activemq.xml**, KahaDB configuration typically looks like:

```xml
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="orders-classic"
        persistent="true"
        useJmx="true">

  <persistenceAdapter>
    <kahaDB directory="${activemq.data}/kahadb"/>
  </persistenceAdapter>

  <!-- transportConnectors, destinations, policies, security... -->
</broker>
```

You must back up the **resolved value of `activemq.data`**, especially the **kahadb** directory. Properties may be overridden by environment variables, service wrappers, or JVM options; do not infer paths from where `activemq.xml` lives.

KahaDB uses a journal and associated metadata/index. The easiest method to control is a **clean broker stop**, waiting until the process completely exits before copying the entire persistence directory. Never copy a subset of actively written journal files while skipping others.

If Classic uses another persistence adapter, such as JDBC, back up the resource that adapter actually uses; do not back up a nonexistent `kahadb` directory and assume the message store is protected.

### 2.2. ActiveMQ Classic with JDBC Persistence

Example adapter referencing a DataSource:

```xml
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="orders-classic"
        persistent="true">

  <persistenceAdapter>
    <jdbcPersistenceAdapter
        dataSource="#brokerDataSource"
        useDatabaseLock="true"
        createTablesOnStartup="false"/>
  </persistenceAdapter>
</broker>
```

The message store lives inside **the database pointed to by `brokerDataSource`**. Backups must capture the database/schema and recovery details:

- DB engine/version, database name/schema, encoding, and collation if applicable.
- Owners, roles, grants, and privileges required by the broker.
- DataSource/connection pool, JDBC driver, and secret references.
- Locking/failover mode and post-restore DB endpoint.

Do not copy individual broker tables without understanding transaction relationships and how the adapter manages them. Prefer consistent backup tools native to the database engine.

### 2.3. ActiveMQ Artemis: Back Up All Store Directories

Artemis commonly separates persistent data across multiple directories. Example fragment in **broker.xml**:

```xml
<configuration xmlns="urn:activemq"
               xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">

  <bindings-directory>data/bindings</bindings-directory>
  <journal-directory>data/journal</journal-directory>
  <paging-directory>data/paging</paging-directory>
  <large-messages-directory>data/large-messages</large-messages-directory>

  <!-- acceptors, addresses, security, ha-policy, address-settings... -->
</configuration>
```

These are components to inventory, not a full `broker.xml` meant to replace a running file. Paths may be relative to the broker instance or customized to absolute paths.

| Component | Role | Consequence If Omitted From Backup |
|---|---|---|
| **data/journal** | Message records and transaction journal | Loss of persistent messages/state |
| **data/bindings** | Address/queue/bindings metadata | Store may fail to reconstruct topology |
| **data/paging** | Messages paged to disk when addresses exceed limits | Missing messages sitting in page files |
| **data/large-messages** | Large payloads stored separately | Message metadata remains but bodies are incomplete |

**All four data groups must be backed up at the same consistency point.** Backing up journal at T1, paging at T2, and large-messages at T3 can produce a mismatched dataset.

Beyond data directories, save **broker.xml**, **bootstrap.xml**, security/management configs, logging, keystores/truststores, plugins, and service/JVM configuration. Do not omit custom paths declared in config.

### 2.4. Shared Store, Replication, and Network of Brokers

- **Shared-store HA:** primary and backup share one store. Back up the store via a consistent storage procedure; ensure only one writer is active and locks are released before offline copying.
- **Replicated HA:** each node has its own store. Snapshot the authoritative node at a defined point; never mix primary's journal with replica's bindings/paging from a different timestamp.
- **Network of Brokers:** each broker typically has its own store. Events may have forwarded to another broker; back up each store by ownership and reconcile using business `eventId`.

HA/replication does not replace immutable backups. Accidental queue deletion or corruption can replicate to peer nodes.

## 3. Configuration, Certificates, and Secrets Must Accompany Backups

### 3.1. Configuration Inventory

| Group | Classic | Artemis | Rationale |
|---|---|---|---|
| Broker core | `activemq.xml` | `broker.xml`, `bootstrap.xml` | Destinations, persistence, transports, limits |
| Security | JAAS, users/roles, authorization plugin | security settings, login/role config | Clients must authenticate/authorize properly |
| TLS | Keystore, truststore, certificate chain | Keystore, truststore, certificate chain | TLS endpoints must restore cleanly |
| Runtime | service unit, wrapper/JVM options, environment | service unit, JVM options, instance environment | Matching Java/options/paths |
| Extensions | broker plugins, interceptors, JDBC driver | broker plugins, protocol modules | Avoid missing classes at startup |
| Observability | log config, JMX/exporter config | log config, metrics/plugin config | Maintain diagnostics |
| External dependencies | DB endpoints, shared store, DNS | DB/shared storage, DNS, HA discovery | Connect to right dependencies |

Config referencing a keystore without the keystore in backup is not a recoverable backup. Conversely, never embed plaintext passwords inside an archive with broad access permissions.

### 3.2. Store Secrets by Reference

In the manifest, store **secret name/version/reference**, never the secret values themselves:

```yaml
backupId: orders-broker-2026-11-17T010000Z
broker:
  product: artemis
  version: "2.37.x"
  instance: orders-a
  persistenceMode: journal
  dataPaths:
    - data/bindings
    - data/journal
    - data/paging
    - data/large-messages
configuration:
  files:
    - etc/broker.xml
    - etc/bootstrap.xml
  secretReferences:
    - vault://messaging/orders-a/broker-user#version=12
    - vault://messaging/orders-a/tls-keystore-password#version=7
consistency:
  mode: clean-stop
  brokerStopped: true
  capturedAtUtc: "2026-11-17T01:00:00Z"
integrity:
  archiveSha256: "<sha256-from-backup-job>"
```

The manifest is an example. Secret access and key-encryption keys must be recoverable independently of the broker host.

### 3.3. Securing Backups

- Encrypt before transferring to off-host storage; manage encryption keys separately.
- Enforce least-privilege read/write access and audit who downloads, restores, or deletes backups.
- Where possible, enable immutable retention/object lock to protect against accidental deletion or ransomware.
- Never keep the sole backup on the broker host or in the same storage failure domain.
- Store checksums and manifests separately; verify checksums after upload and before restore.
- Enforce retention per legal/business requirements; periodically test reading older backups.
- Certificate private keys, database dumps, and message payloads may contain sensitive data; apply matching data classification.

## 4. Creating Consistent Backups

### 4.1. Offline Procedure

1. Announce the maintenance window and identify owner/backup point.
2. Block or pause producers per business contract; record accepted event IDs.
3. Wait for in-flight work to finish within allowed time; stop consumers cleanly if needed.
4. Perform a clean broker stop to flush stores and release locks.
5. Verify no processes remain writing to data directories or shared storage.
6. Copy all configuration and persistence paths at the same point in time.
7. Back up databases/shared storage with appropriate tools if external to the instance.
8. Generate manifest, checksum, and upload encrypted/off-host.
9. Verify archive readability and checksum match.
10. Restart the broker, verify JMS connectivity, and monitor backlog.

If shutdown occurs while unacked deliveries exist, messages may redeliver after recovery. Consumers must be idempotent if DB side effects committed prior to ACK.

### 4.2. Stop the Broker Before Copying Store Files

Systemd unit names vary by installation. Classic illustration:

```bash
BROKER_UNIT=activemq-classic

sudo systemctl stop "$BROKER_UNIT"
sudo systemctl status "$BROKER_UNIT" --no-pager

# Confirm the process has stopped and no other writer is
# accessing the persistence directory before copying.
```

For Artemis, substitute `BROKER_UNIT` with the actual instance service name. Some deployments run under containers/orchestrators instead of systemd; use the corresponding shutdown action and wait for the broker process to exit cleanly.

**Do not use `kill -9` as a normal backup procedure.** Forced termination can trigger journal recovery on startup; that is a separate fault test, not a clean-stop snapshot.

### 4.3. Archiving a Broker Instance

Suppose the instance directory lives under **/srv/activemq/orders-a**; data paths are relative inside the instance with no external volumes. GNU tar example:

```bash
BROKER_PARENT=/srv/activemq
INSTANCE_NAME=orders-a
BACKUP_ROOT=/srv/backup/activemq
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
ARCHIVE="$BACKUP_ROOT/${INSTANCE_NAME}-${STAMP}.tar.gz"

sudo mkdir -p "$BACKUP_ROOT"

sudo tar --xattrs --acls --numeric-owner \
  -czf "$ARCHIVE" \
  -C "$BROKER_PARENT" "$INSTANCE_NAME"

sudo tar -tzf "$ARCHIVE" >/dev/null
sudo sha256sum "$ARCHIVE" | awk '{print $1}' > "$ARCHIVE.sha256"
```

Flags `--xattrs`, `--acls`, and `--numeric-owner` apply to GNU tar; other OSes/backup tools have equivalent options. If journal, large-messages, or TLS files live outside the instance directory, this archive is incomplete: back those up as separate components linked to the same backup ID/consistency point.

Do not write the archive inside the directory being tarred. In the example, the archive in `/srv/backup` is separate from `/srv/activemq`.

### 4.4. Backing Up a JDBC Store with Database Tools

If Classic uses PostgreSQL as a JDBC store, take a custom-format dump after cleanly stopping the broker:

```bash
export PGHOST=db-broker.internal
export PGPORT=5432
export PGUSER=backup_operator
export PGDATABASE=activemq_store

pg_dump \
  --format=custom \
  --no-owner \
  --file=/srv/backup/activemq-store.dump \
  "$PGDATABASE"

pg_dumpall \
  --globals-only \
  --file=/srv/backup/postgres-globals.sql

sha256sum /srv/backup/activemq-store.dump \
  /srv/backup/postgres-globals.sql \
  > /srv/backup/postgres.sha256
```

The globals file may contain role metadata and password hashes; protect it as a secret. Dumping the database does not automatically back up broker config, TLS keys, or other business databases.

Restore into a fresh/isolated database to verify:

```bash
createdb \
  --host=db-restore.internal \
  --username=restore_operator \
  activemq_store_restore

pg_restore \
  --host=db-restore.internal \
  --username=restore_operator \
  --dbname=activemq_store_restore \
  --no-owner \
  /srv/backup/activemq-store.dump
```

This is a PostgreSQL example; other database engines require appropriate native tools. Restoring roles/owners/grants and lock permissions must be verified separately. Only repoint the broker's DataSource after the DB restore is verified and cutover is approved.

If the broker keeps writing during a dump, the DB dump is consistent at PostgreSQL's transaction snapshot yet won't necessarily align with broker config/file timestamps. For synchronized multi-component backups, **quiesce the broker or use coordinated snapshots** to establish a consistency point.

### 4.5. Online Snapshots Require Coordination

Copying store files while the broker writes can capture journal, paging, and metadata from different moments in time. If online backup is required:

- Use atomic storage snapshots across all involved volumes.
- Follow supported broker/storage procedures; pause or quiesce writes if needed.
- Record snapshot timestamp and broker/HA state.
- For JDBC, use database-native snapshots/backups; coordinate with config and other stores.
- Test restoring from that exact snapshot type.

**Do not manually copy live journal files with `cp`/`tar` and call it a consistent online backup.** Without a verified snapshot procedure, use clean-stop backups.

## 5. Restore Differences Between Classic and Artemis

| Topic | ActiveMQ Classic | ActiveMQ Artemis |
|---|---|---|
| Common file persistence | KahaDB directory/journal | Journal, bindings, paging, large messages |
| JDBC store | `jdbcPersistenceAdapter` and DataSource | JDBC persistence store if configured |
| Main config | `activemq.xml` and security/runtime files | `broker.xml`, `bootstrap.xml`, and instance files |
| Data paths | `activemq.data` or adapter directory | Directories configured in `broker.xml` |
| Shared-store HA | Shared KahaDB/file store or JDBC per config/version | Shared-store HA with shared directories |
| Replication HA | Depends on Classic deployment model | Primary/backup replication with separate stores |
| Network of Brokers | Each broker has its own store; messages forwarded on demand | Federation/clustering via Artemis mechanisms |

### 5.1. Classic KahaDB Restore

1. Fence the old instance; ensure no other broker opens the same KahaDB directory.
2. Extract the backup into the proper instance path, preserving ownership/permissions.
3. Verify `activemq.xml`, `brokerName`, `activemq.data`, and plugins.
4. If restoring to a new host, check Java, Classic version, and path permissions.
5. Start inside an isolated network; inspect logs for journal recovery and persistence adapter status.
6. Verify queues, message/event IDs, and JMS probes before opening traffic.

Never open the same KahaDB directory from two broker processes. When migrating hosts, the old writer must be stopped/fenced and storage must no longer be mounted writable on the old node.

### 5.2. Artemis Restore

Restore **the exact consistency set** of bindings, journal, paging, and large messages into the exact paths used by the broker instance. Keep configuration compatible with the backup's broker version; upgrading broker versions is a separate change and should be migration-tested on a clone first.

When the broker starts, inspect journal recovery, queue/address deployment, paging, and large-message loading. If message metadata survives while the large-message directory is missing, messages may be unreadable even though queues appear present.

### 5.3. JDBC/Shared-Store Restore

- Restore the database or shared storage to a defined point.
- Allow only one broker writer per lock/fencing policy.
- Restore DataSource/credentials and test DB connectivity before starting the broker.
- Never point both the old primary and restored broker at a writable shared store.
- Verify locks are released, schemas are compatible, and message store recovery finishes.

## 6. Restoring Into an Isolated Environment Before Resuming Service

Restoring directly onto the production network can allow a cloned broker to receive real traffic, consumers to reprocess old messages, network connectors to forward duplicates, or two brokers to share one identity/store.

### 6.1. Controlled Recovery Steps

```mermaid
flowchart TD
    A["Choose restore point"] --> B["Fence old broker and storage writer"]
    B --> C["Verify manifest + checksum"]
    C --> D["Restore config and data to isolated host"]
    D --> E["Restore DB/shared store if used"]
    E --> F["Start broker in isolated network"]
    F --> G["Check logs, topology, queues and security"]
    G --> H["JMS probe + eventId reconciliation"]
    H --> I{"Recovery criteria PASS?"}
    I -->|"No"| J["Stop, preserve evidence, retry another point"]
    I -->|"Yes"| K["Approve endpoint cutover"]
    K --> L["Resume producers/consumers gradually"]
```

### 6.2. Verify Checksums and Extract the Restore

Extract into a dedicated restore directory after verifying the archive and checksum. The sidecar in the section 4.3 backup example stores only the SHA-256 value so it can be checked after moving the archive to another host:

```bash
set -eu
ARCHIVE=/srv/backup/activemq/orders-a-20261117T010000Z.tar.gz
RESTORE_PARENT=/srv/restore/activemq
EXPECTED_SHA=$(cat "$ARCHIVE.sha256")
ACTUAL_SHA=$(sha256sum "$ARCHIVE" | awk '{print $1}')

test "$EXPECTED_SHA" = "$ACTUAL_SHA"
sudo mkdir -p "$RESTORE_PARENT"
tar -tzf "$ARCHIVE" >/dev/null
sudo tar --xattrs --acls --numeric-owner -xzf "$ARCHIVE" -C "$RESTORE_PARENT"

# Adjust service account/group per actual broker instance.
sudo chown -R activemq:activemq "$RESTORE_PARENT/orders-a"
```

Archive names and service accounts above are examples. If encrypted, decrypt into an appropriately restricted temporary location after retrieving the key from the secret manager; never record keys in command history. After extraction, verify external paths and separate mounts before starting the broker.

### 6.3. Fencing and Network Isolation

Before starting the restored instance:

- Confirm the old broker process is stopped or fenced from storage/network.
- For shared stores, verify no other writer holds/opens the store.
- For replication/HA, identify the authoritative node; do not promote a stale replica simply because it boots.
- Isolate network connectors, cluster discovery, and outbound bridges during restore testing until topology is verified.
- Use dedicated endpoints/DNS/ports; prevent production producers from auto-connecting to the clone.
- If `brokerName`, node ID, connector URI, or cluster identity must change on a clone, follow product guidelines; never manually edit persistent identity inside the store.

Restore tests must use an **independent copy** or ensure the old writer is fenced. Never run a clone sharing a writable store with the live broker.

### 6.4. Checking Configuration and Security

- Matching broker/client protocols and ports.
- Destination/address/queue policies, auto-create, dead-letter, and expiry settings.
- Users/roles, authorization, TLS certificate chain, hostname/SAN, and truststore.
- Plugins/JDBC drivers/classpath.
- File ownership, directory permissions, disk capacity, and mount options.
- DNS/service endpoints and outbound connectors post-cutover.
- Metrics/logging/alerts functioning on the recovery host.

Never disable security just to pass a smoke test and forget to re-enable it.

## 7. Reconciling Data After Restore

A broker starting cleanly does not prove a backup is complete. Verify **structure**, **message content**, and **business state**.

### 7.1. Structural Verification

| Check | Classic | Artemis |
|---|---|---|
| Broker process/acceptors | Startup logs, transport connectors, JMX | Startup logs, acceptors, management |
| Destinations | Queues/topics present per config/store | Addresses/queues/bindings present |
| Persistence | KahaDB/JDBC recovery free of fatal errors | Journal/bindings/paging recovery |
| DLQ | DLQ queues properly configured | Dead-letter-address and target queues |
| Security | Authentication/authorization tests | Authentication/role/address permissions |
| TLS | Client handshake and hostname verification | Client handshake and trust chain |

Do not compare total `QueueSize` alone: messages may have been in-flight before shutdown, redelivered after restart, or expired by policy. Use business `eventId` and known marker sets.

### 7.2. Saving Markers to Verify Backups

Before taking a backup in staging, send persistent messages with IDs recorded in an external manifest/ledger:

```text
backupRunId = restore-drill-2026-11-17
expectedEventIds:
  - order-event-10021
  - order-event-10022
  - order-event-10023
queue: orders.pending
deliveryMode: PERSISTENT
producerCommit: confirmed
```

The ledger must be stored **outside the broker store** so it is not lost alongside the backup. Never inject markers into production queues without an owner and cleanup plan.

### 7.3. Java/Jakarta JMS: Non-Consuming Marker Browse

The following JUnit test points `ConnectionFactory` at the **isolated restored broker**. Queue `orders.pending` must exist; `QueueBrowser` inspects only a bounded number of messages and does not ACK/consume them.

```java
import java.util.Enumeration;
import java.util.Set;
import java.util.HashSet;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.QueueBrowser;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
class RestoredBrokerDataIT {

    @Autowired
    ConnectionFactory connectionFactory;

    @Test
    void restoredStoreContainsExpectedMarkers() throws Exception {
        Set<String> expected = Set.of(
            "order-event-10021",
            "order-event-10022",
            "order-event-10023"
        );

        try (JMSContext context =
                 connectionFactory.createContext(
                     JMSContext.AUTO_ACKNOWLEDGE)) {
            Queue queue = context.createQueue("orders.pending");
            context.start();

            QueueBrowser browser = context.createBrowser(queue);
            try {
                Enumeration<?> messages = browser.getEnumeration();
                Set<String> found = new HashSet<>();
                int inspected = 0;
                int maxToInspect = 10_000;

                while (messages.hasMoreElements()
                        && inspected < maxToInspect
                        && !found.containsAll(expected)) {
                    Message message = (Message) messages.nextElement();
                    inspected++;

                    String eventId =
                        message.getStringProperty("eventId");
                    if (eventId != null && expected.contains(eventId)) {
                        found.add(eventId);
                    }
                }

                Set<String> missing = new HashSet<>(expected);
                missing.removeAll(found);
                assertTrue(missing.isEmpty(),
                    "Missing restored event IDs: " + missing);
            } finally {
                browser.close();
            }
        }
    }
}
```

This is an illustrative test for Jakarta Messaging 2.x/3.x. If a Classic app uses older `javax.jms` clients, update all imports/dependencies to the compatible namespace; never mix both APIs on the same classpath. `QueueBrowser` does not delete messages, though scanning huge queues consumes resources; use a small marker queue or cap the inspection count.

If a destination does not support browsing or broker policy disallows it, use another broker-supported reconciliation procedure. Never consume/ACK production messages merely to verify a backup.

### 7.4. Send/Receive Smoke Test on the Restored Broker

After checking markers, send a canary to a dedicated queue to confirm the producer/consumer path:

```java
import java.util.UUID;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class RestoredBrokerSmokeIT {

    @Autowired
    ConnectionFactory connectionFactory;

    @Test
    void restoredBrokerAcceptsAndDeliversCanary() throws Exception {
        try (JMSContext context =
                 connectionFactory.createContext(
                     JMSContext.SESSION_TRANSACTED)) {
            Queue queue = context.createQueue("ops.recovery.probe");
            String probeId = "restore-probe-" + UUID.randomUUID();

            context.createProducer()
                .setDeliveryMode(DeliveryMode.PERSISTENT)
                .send(queue, probeId);
            context.commit();

            context.start();
            Message received =
                context.createConsumer(queue).receive(5_000L);

            assertNotNull(received);
            assertEquals(probeId, received.getBody(String.class));
            context.commit();
        }
    }
}
```

Queue `ops.recovery.probe` needs to be provisioned or auto-created in the test environment. The canary proves the broker accepts and delivers persistent messages along the client path; **it does not prove** historical backup messages survived. That is why separate marker reconciliation is needed.

### 7.5. Reconciling with the Business Database

Broker backups and business databases may be captured at different consistency points. If the app committed DB writes before JMS ACK, restoring may redeliver; if the broker backup is older than the DB, events may be reprocessed.

- Compare producer-confirmed event IDs against recoverable markers/ledgers.
- Check consumer inbox/idempotency tables before replaying.
- Identify side effects already committed while JMS ACK did not complete.
- Never replay an entire queue without knowing which events were already processed.
- If DB and broker require a shared consistency point, design coordinated backups or outbox/inbox reconciliation.

## 8. Periodic Recovery Drills

A meaningful drill tests end-to-end from **backup artifact** to **business success**, not just running an extraction command.

### 8.1. Restore Drill Scenario

| Step | Action | PASS Evidence |
|---|---|---|
| 1. Choose restore point | Pick backup ID and fault scenario | Manifest, RPO scope, and owner confirmed |
| 2. Check integrity | Verify checksum, decrypt, list archive | Archive readable, checksum matches |
| 3. Prepare isolation | Dedicated host/network/storage | No connections to production producers/consumers |
| 4. Restore config/store | Restore instance, database, or volume | All files/paths present, owner and permissions right |
| 5. Start broker | Boot compatible version | Process ready, journal/store recovery complete |
| 6. Verify structure | Destinations, queues, bindings, DLQ, security | Structure matches manifest |
| 7. Verify data | Browse markers/event IDs | No confirmed markers missing within backup scope |
| 8. JMS smoke test | Send/receive canary | Persistent send/receive succeeds |
| 9. Business reconciliation | Compare DB/inbox/outbox | No duplicate or dropped side effects |
| 10. Measure timing | Record `t0`, `t1`, and intermediate milestones | Observed RTO/RPO computed |
| 11. Tear down | Stop clone, keep evidence, clean test resources | No stray clone connected to production |
| 12. Update runbook | Log gaps and remediation items | Clear owners, deadlines, and follow-ups |

### 8.2. Measuring Actual RTO

Record UTC timestamps:

```text
t0 = incident declared / recovery decision
t1 = backup artifact available and verified
t2 = data/config restore complete
t3 = broker process ready
t4 = JMS client connected
t5 = first business transaction committed
t6 = backlog age returned to agreed SLO

Restore RTO = t5 - t0
Backlog recovery time = t6 - t5
```

If the goal says "API accepts payments again," `t5` must measure an end-to-end test transaction committed to the DB, not stop at `t3` broker process running.

### 8.3. Measuring Actual RPO

Compare the **set of event IDs confirmed before the backup/incident** against the recoverable set:

```text
confirmedBeforeBackup = {E1001, E1002, E1003, E1004}
foundAfterRestore     = {E1001, E1002, E1003}

missingConfirmed = confirmedBeforeBackup - foundAfterRestore
lostConfirmedCount = size(missingConfirmed)
```

If `lostConfirmedCount > 0`, the backup point does not meet RPO=0 under this contract. If a producer commit had an UNKNOWN outcome, classify it separately; do not lump it into confirmed or automatically assume data loss.

For very large queues, never browse an entire production queue solely for measurement. Use controlled ledgers/markers, snapshot/database evidence, or proper reconciliation tooling.

### 8.4. Reference Drill Schedule

| Frequency | Activity |
|---|---|
| Every backup job | Check exit code, archive size, checksum, and off-host upload |
| Weekly | Restore latest backup to isolated environment, verify startup and markers |
| Monthly | End-to-end broker + DB/store restore drill, measure RTO/RPO |
| Quarterly | Verify older backups, credential/certificate recovery, and backup store permissions |
| After major changes | Re-drill after changing broker version, persistence adapter, paths, HA topology, or encryption keys |

Actual frequency depends on RPO/RTO, data churn rate, retention, and audit needs. Regular backup schedules without ever testing restores **do not prove recoverability**.

## 9. Common Restore Failures

| Symptom | Cause | Resolution |
|---|---|---|
| Broker cannot open store | Wrong path, owner/permissions, missing files | Compare manifest against persistence config and file inventory |
| Artemis queues exist but bodies fail | Missing large-messages or non-simultaneous snapshot | Restore exact consistency set, check journal/paging/large-message |
| Classic KahaDB reports journal recovery error | Inconsistent live store copy or wrong version/path | Use clean-stop/valid snapshot backup, check version and logs |
| JDBC broker fails to start | Wrong DB/schema/roles/locks/DataSource | Restore DB separately, verify grants/driver/locks pre-start |
| Two brokers contend for store | Old writer not fenced or wrong shared-store ownership | Stop/fence old writer, verify lock before starting |
| Cloned broker forwards production messages | Network connectors/discovery left enabled | Isolate network, disable outbound paths in restore tests |
| Clients fail to connect post-restore | Different hostname/port/certificate/user/role | Check endpoints, SAN, truststore, and credentials |
| Message count differs from backup manifest | In-flight redelivery, expiry, DLQ, or different snapshot point | Reconcile event IDs and policies, not queue count alone |
| Consumers double-process post-restore | DB committed prior to ACK or non-idempotent replay | Reconcile inbox/business keys and replay cleanly |
| Checksum matches yet broker fails | Archive intact but contents/config incompatible | Test restore on matching broker version/plugins |
| Cannot decrypt backup | Missing encryption key/secret version | Recover key via secret management |
| Restore exceeds RTO | Large copy, slow DNS/credentials/DB, lack of automation | Time each step, optimize transfers, and standardize runbook |

## 10. Backup and Restore Acceptance Checklist

### Before Backup

- [ ] Persistence adapter and **actual data paths** identified.
- [ ] Config, plugins, JDBC drivers, TLS, and security files inventoried.
- [ ] Classic KahaDB/JDBC vs. Artemis journal/JDBC distinguished.
- [ ] Shared-store/replication and authoritative node identified.
- [ ] Consistency point chosen; broker clean-stopped or snapshotted via supported procedure.
- [ ] No other writers accessing store during offline copy.
- [ ] Database/shared storage backed up at same point or covered by reconciliation plan.
- [ ] Archive, manifest, checksum, and secret references generated.
- [ ] Copy encrypted and stored off-host/immutably.
- [ ] Owner and retention policy defined.

### After Restore

- [ ] Old broker fenced; clone on isolated network.
- [ ] Checksum and archive integrity verified.
- [ ] Broker/client/plugin versions and config compatible.
- [ ] Owner, permissions, mount paths, and secret references correct.
- [ ] Store/journal/paging/large-message recovery completed.
- [ ] Queues/addresses, DLQs, security, and TLS verified.
- [ ] Markers/event IDs reconciled; not just comparing queue depth.
- [ ] JMS persistent send/receive probe passes.
- [ ] Business DB/inbox/outbox reconciled before replay.
- [ ] Observed RTO/RPO recorded and compared to targets.
- [ ] Cutover approved; test clone stopped and cleaned up safely.

## 11. Practice Exercises

1. Classic uses KahaDB at a custom path outside the install directory. Why can archiving the entire install directory still miss the message store?
2. An Artemis restore has journal and bindings but lacks paging or large-messages. Which message types can be affected?
3. A broker uses a PostgreSQL JDBC store. Why must you back up the database using database-native tools instead of just tarring the broker directory?
4. A backup is immediately replicated to another region. Why does that still not protect against accidental queue deletion?
5. You need to restore a clone for verification while the old primary remains live. How must fencing and network isolation be implemented?
6. A producer received commit confirmation, consumer DB committed, yet JMS ACK was uncertain at backup time. What can happen post-restore and what reconciliation is needed?
7. An archive has a valid checksum yet the broker fails to start due to plugin/Java version mismatch. What additional metadata should the manifest store?
8. Design a restore drill measuring `t0` through business commit `t5`, and explain why an open broker port is not business RTO.
9. With shared-store HA, why must you never simultaneously start two broker processes opening the same store?
10. Propose a retention/drill schedule for a payment system requiring RPO=0 against single broker host loss, while accepting a looser RPO for telemetry.

## 12. References

- [ActiveMQ Classic — KahaDB](https://activemq.apache.org/components/classic/documentation/kahadb): KahaDB structure and persistence adapter.
- [ActiveMQ Classic — JDBC Persistence](https://activemq.apache.org/components/classic/documentation/jdbc-support): JDBC store configuration and database persistence.
- [ActiveMQ Classic — High Availability](https://activemq.apache.org/components/classic/documentation/high-availability): shared-store and HA models.
- [ActiveMQ Artemis — Persistence](https://artemis.apache.org/components/artemis/documentation/latest/persistence.html): journal, bindings, paging, and large messages.
- [ActiveMQ Artemis — High Availability](https://artemis.apache.org/components/artemis/documentation/latest/ha.html): shared-store and primary/backup replication.
- [PostgreSQL — pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html): logical backups and custom archives.
- [PostgreSQL — pg_restore](https://www.postgresql.org/docs/current/app-pgrestore.html): restoring archives into a database.
- [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/): persistent delivery, `QueueBrowser`, and transaction semantics.

> **Remember:** A broker backup must be a **consistent dataset** covering configuration, persistent store, and external dependencies; Classic KahaDB/JDBC and Artemis journal/bindings/paging/large-messages have different backup scopes. Clean-stop or use coordinated snapshots, protect archives/secrets off-host, restore into an isolated environment, verify markers by `eventId`, run JMS probes, and measure RTO/RPO up to business execution. **A backup only has recovery value once successfully restored and reconciled.**
