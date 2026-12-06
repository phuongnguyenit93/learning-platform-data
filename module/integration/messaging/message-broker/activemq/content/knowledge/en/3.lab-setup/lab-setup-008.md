# Stopping the Environment, Preserving Data, and Intentionally Resetting Labs

> **Chapter:** Lab Setup  
> **Scope:** Apache ActiveMQ Artemis and ActiveMQ Classic, practicing locally with Docker Compose or directly installed brokers.  
> **Goal:** Be able to pause a lab, restart while keeping necessary data, take consistent backups, delete selectively, or rebuild a clean environment without accidentally deleting messages.

While learning ActiveMQ, many issues are misdiagnosed as producer/consumer bugs: sending a message and restarting only to find an empty queue, seeing old messages on the next run, finding events from a previous exercise in the DLQ, or having a consumer receive an already-processed order again. Before changing Java code, distinguish whether you are **stopping a process**, **replacing a container**, **deleting broker resources**, or **deleting the data store**.

This guide establishes a repeatable, verifiable procedure for asynchronous systems: producers send events, the broker stores queues/topics, consumers acknowledge or roll back, and the broker can redeliver or move messages to a dead-letter queue (DLQ). At the end of each study session, you must **choose your data goal first**, and only then pick the command.

## 1. What Will You Be Able to Do After This Guide?

1. Explain the exact differences between `docker compose stop`, `down`, `down -v`, deleting a queue, deleting a volume, and recreating a container.
2. Set up an Artemis environment with a **named volume** and observe persistent messages surviving a broker restart.
3. Stop the broker in the right order, verify the process has exited, take a backup when data is no longer being written, and verify the backup.
4. Choose among three paths: **pause and preserve**, **reset a single exercise/queue**, or **reset the entire environment**.
5. Restore from a backup and recognize scenarios where data appears "lost," "left over," or "reappearing" after a restart.
6. Apply the same principles when using ActiveMQ Classic, noting KahaDB, durable subscriptions, redelivery, and DLQs.

## 2. Identifying What Must Be Preserved

In an asynchronous messaging lab, state does not live solely in source code:

| Component | Example | Survives container removal? |
|---|---|---|
| **Broker process** | Running Artemis/Classic JVM, sockets, connections | No. When the process stops, connections drop. |
| **In-memory state** | Connected consumers, non-persistent messages, caches | Not guaranteed to survive restarts. |
| **Persisted broker data** | Journal/store, bindings, queue data, durable subscriptions, paging state | Yes, if actually stored on preserved durable storage and broker recovery succeeds. |
| **Broker configuration** | Addresses/queues, routing types, security, dead-letter policies, `redelivery-delay` | Yes, if config files reside in persistent storage or are reapplied from external config management. |
| **Other application data** | Consumer database, output files, deduplication/idempotency tables | Follows that application's storage lifecycle; deleting the broker volume does not delete the database. |
| **Container images and environment definitions** | Docker images, `compose.yaml`, environment variables | Separate from broker data; having the image does not imply messages remain. |

A message **already received and successfully acknowledged by a consumer** is normally no longer in the queue to recover. A message sent `NON_PERSISTENT` is also not guaranteed to survive a broker shutdown. Even with `PERSISTENT`, you must consider which durability policy the broker used to accept/write the message, whether the transaction committed, whether TTL expired, whether the queue still exists, and whether the data store was preserved.

For **topics**, ask further: is the subscription durable, was it created before the producer published events, and is it shared? You cannot expect a topic to replay all historical events if the subscription did not exist beforehand.

### 2.1. Easily Confused Docker Commands

| Operation | Effect on container | Effect on named volume | When to use? |
|---|---|---|---|
| `docker compose stop` | Stops services, keeps container definitions | **Preserves** | Pause lab, create a safe stop point for backup |
| `docker compose start` | Starts existing containers | **Preserves** | Resume lab after `stop` |
| `docker compose down` | Stops and removes containers/networks of the Compose project | **Preserves named volumes by default** | Recreate containers while keeping data |
| `docker compose up -d --force-recreate` | Recreates containers | **Preserves named volumes** | Apply verified container/config changes |
| `docker compose down -v` | Removes containers/networks and associated Compose-scoped volumes | **Can delete lab data** | Only when intentionally deleting volumes after verifying scope |
| `docker volume rm <volume>` | Does not automatically remove containers using it | **Deletes the specified volume** if no longer in use | Reset one broker's data after stopping/removing its container |
| Broker UI: **Purge messages** | Keeps container | Keeps volume, yet **deletes messages in target queue** | Reset a single lab exercise |

`docker compose down -v` affects both named volumes **declared in Compose** and anonymous volumes attached to containers; volumes marked `external: true` are not deleted by Compose this way. Therefore, do not use it as a routine "exit lab" command. Anonymous volumes often do not reattach automatically when containers are recreated: data may remain on the host yet become invisible to the lab. **Named volumes** let you deliberately retain and identify data.

### 2.2. Pre-Shutdown Decision Tree

```mermaid
flowchart TD
    A["Ending or restarting the lab"] --> B{"Need to keep messages/broker state?"}
    B -->|"Yes"| C["Stop producers and consumers"]
    C --> D["Stop broker; verify it stopped"]
    D --> E{"Need a restore point?"}
    E -->|"Yes"| F["Back up volume while stopped"]
    E -->|"No"| G["Keep named volume as-is"]
    F --> G
    G --> H["Run start or up -d when resuming"]
    B -->|"No, only one exercise's data"| I["Stop related clients"]
    I --> J["Verify exact queue/subscription"]
    J --> K["Purge selectively and re-check"]
    B -->|"No, reset entire lab broker"| L["Back up if recovery might still be needed"]
    L --> M["Down; verify exact volume"]
    M --> N["Delete exact lab volume; up -d"]
```

**Operational principle:** destructive operations must have an explicit scope identified by real names (queue, subscription, or volume), with before/after counts; never run host-wide Docker cleanup commands as a lesson reset step.

## 3. Illustrative Environment: Artemis with Docker Compose

The template below uses one Artemis container, one volume holding the broker instance, and ports published only to the lab machine's loopback interface. Use Docker Engine and Docker Compose V2. For consistent results across sessions in real setups, **pin a tested image tag** instead of `latest`; in this lab `latest` keeps the example readable, though subsequent pulls may change versions.

Save the following as `compose.yaml` in **a separate lab directory managed by the learner**:

```yaml
services:
  artemis:
    image: apache/artemis:latest
    environment:
      ARTEMIS_USER: lab
      ARTEMIS_PASSWORD: ${ARTEMIS_PASSWORD:?Set ARTEMIS_PASSWORD before starting}
    ports:
      - "127.0.0.1:61616:61616"
      - "127.0.0.1:8161:8161"
    volumes:
      - broker-data:/var/lib/artemis-instance
    stop_grace_period: 90s
    restart: "no"

volumes:
  broker-data:
```

**Meaning of each setting:**

- `apache/artemis` is the **Artemis** broker, not ActiveMQ Classic; volume paths and environment variable examples belong to this image.
- `/var/lib/artemis-instance` is where the broker instance stores configuration and data in the packaging described above. If switching images or building your own, **re-verify the paths** and storage config files of the broker.
- `broker-data` is a **named volume**. With fixed project name `activemq-lab`, the Docker volume name is usually `activemq-lab_broker-data`.
- Port 61616 is the messaging endpoint and 8161 is for the management UI in this image setup. A port alone does not identify a single protocol, as an acceptor can accept multiple protocols depending on broker config.
- `${ARTEMIS_PASSWORD:?...}` requires the environment variable to be provided; never hardcode passwords in Git. Bind only `127.0.0.1` to restrict external network access in the lab.
- `restart: "no"` keeps lab sessions intentional; `stop_grace_period` gives the broker time for a clean shutdown.

Set the environment variable **in your active terminal session**. For Bash/WSL:

```bash
export ARTEMIS_PASSWORD='replace-with-a-local-lab-secret'
docker compose -p activemq-lab up -d
docker compose -p activemq-lab ps
docker compose -p activemq-lab logs --tail=100 artemis
```

For PowerShell:

```powershell
$env:ARTEMIS_PASSWORD = 'replace-with-a-local-lab-secret'
docker compose -p activemq-lab up -d
docker compose -p activemq-lab ps
docker compose -p activemq-lab logs --tail=100 artemis
```

Subsequent commands assume you are in **the exact directory containing `compose.yaml`** and pass the same `-p activemq-lab` flag. The project name is part of the resource identity: changing the project can create **a different volume** and create the illusion that messages vanished.

On Docker Desktop, open `http://localhost:8161` (or whichever console path the image exposes) and log in with `lab` and your configured password. Use the console to check queues, message counts, consumers, and DLQs; exact UI layout varies by Artemis version.

> **Lab-specific condition:** if another broker or service is already using 61616/8161, change the **host port** on the left side, such as `127.0.0.1:61626:61616`; host clients must then connect to `localhost:61626`. Do not change the container port on the right side unless you also change the broker listener.

## 4. Generating Verification Data Before Testing Stop

To provide evidence of "data preservation," send **a persistent message** to the lab queue and leave it unacknowledged by any consumer. After stopping and starting the broker, check queue depth or receive the message with a transacted consumer.

The Java example below uses the **Jakarta Messaging API** with the Artemis client. The Java project needs `org.apache.activemq:artemis-jakarta-client` at a version compatible with your chosen JDK and broker; select a concrete client version in your build. The broker must have queue `lab.recovery` or appropriate auto-create enabled.

```java
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.UUID;

public class RecoveryProbe {
    public static void main(String[] args) throws Exception {
        if (args.length != 1 ||
            (!"send".equals(args[0]) && !"receive".equals(args[0]))) {
            throw new IllegalArgumentException("Usage: send | receive");
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://localhost:61616");
        String user = System.getenv().getOrDefault("BROKER_USER", "lab");
        String password = System.getenv("ARTEMIS_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("ARTEMIS_PASSWORD is required");
        }

        ConnectionFactory factory = new ActiveMQConnectionFactory(url);

        if ("send".equals(args[0])) {
            String id = UUID.randomUUID().toString();
            try (JMSContext ctx = factory.createContext(user, password)) {
                Queue queue = ctx.createQueue("lab.recovery");
                TextMessage message = ctx.createTextMessage("checkpoint:" + id);
                message.setStringProperty("labId", id);
                ctx.createProducer()
                        .setDeliveryMode(DeliveryMode.PERSISTENT)
                        .send(queue, message);
                System.out.println("SENT=" + id);
            }
        } else {
            try (JMSContext ctx = factory.createContext(
                    user, password, JMSContext.SESSION_TRANSACTED)) {
                Queue queue = ctx.createQueue("lab.recovery");
                Message message = ctx.createConsumer(queue).receive(5_000L);
                if (message == null) {
                    System.out.println("QUEUE_EMPTY_OR_TIMEOUT");
                } else if (message instanceof TextMessage) {
                    System.out.println("RECEIVED=" +
                            ((TextMessage) message).getText());
                    // Commit only after verifying the message.
                    ctx.commit();
                } else {
                    ctx.rollback();
                    throw new IllegalStateException("Unexpected message type");
                }
            }
        }
    }
}
```

Perform step by step:

1. Run `RecoveryProbe send` and record `SENT=<id>`.
2. **Do not run** `RecoveryProbe receive` yet; open the broker console, find queue `lab.recovery`, and note the ready/held message count. If the queue is missing, check destination creation permissions and auto-create settings.
3. Record the timestamp, ID, and queue depth. Verifying exact content matters more than only checking counters.
4. Stop the broker per section 5, start it again, and run `RecoveryProbe receive`. Observe `RECEIVED=checkpoint:<id>` matching the sent ID; the program commits, so the message is acknowledged and no longer pending.

**Limitations of this test:** in the lab, one small persistent message and a named volume are enough to verify restart procedures. This result **does not** prove the system achieves exactly-once, does not replace power-loss/corruption/HA testing, and does not guarantee uncommitted or non-persistent messages survive all crash types.

## 5. Safe Shutdown Procedure Preserving Data

When stopping an environment where data must be preserved, operation order matters:

1. **Stop new message sources:** shut down producers, cron/event jobs, gateways, or test clients; avoid publishing messages while the broker is shutting down.
2. **Bring consumers to a stable state:** let in-flight tasks finish and ack/commit upon success. On processing failure, roll back or close the session per design so the broker manages redelivery. Never acknowledge an unfinished job just to empty a queue.
3. **Record an observation baseline:** note existing queues, message counts, delivering counts, DLQs, durable subscriptions, and test IDs. Check for open transactions or connected clients.
4. **Stop the broker gracefully:** instruct the container/supervisor to stop the process; do not force-kill immediately.
5. **Confirm the broker has truly exited:** only after the process has stopped should you copy journals/stores for a *cold backup*.

With Compose:

```bash
docker compose -p activemq-lab stop -t 90 artemis
docker compose -p activemq-lab ps -a
```

`ps -a` should show the broker service in **Exited/Stopped** state, no longer running. Ninety seconds is an example; if the broker is still flushing/paging or the lab system is under heavy load, monitor logs and adjust the timeout. Once the timeout expires, Docker may force-stop the process, which is not equivalent to a clean shutdown.

To resume studying while keeping the same container and volume:

```bash
docker compose -p activemq-lab start artemis
docker compose -p activemq-lab ps
docker compose -p activemq-lab logs --tail=100 artemis
```

If you want to **remove and recreate the container** while preserving the named volume:

```bash
docker compose -p activemq-lab down
docker compose -p activemq-lab up -d
```

Do not add `-v`. Successful recovery requires the image to still point to the right instance directory, file permissions to be valid, and the broker version to be compatible with the saved data format.

### 5.1. What If a Consumer Stops with an Uncommitted Transaction?

Suppose a consumer reads `OrderCreated(O-1001)`, deducts inventory in the database, and has not yet committed the JMS session. After the broker or consumer restarts, the message **may be redelivered**, because the broker has no proof the receive transaction completed. The consumer must be **idempotent** on a business key such as `orderId`, or use a clearly designed inbox/outbox/distributed transaction flow. Stopping the broker gracefully **does not** automatically make separate JMS and database transactions atomic.

Conversely, if the consumer already committed JMS, a restart should not cause the message to reappear in the queue. If after restart you see the message in a DLQ or another queue, check redelivery, move/copy operations, routing, and ID matching before concluding "the broker duplicated the message."

## 6. Backing Up Broker Data While Stopped (*Cold Backup*)

To give a study session a rollback point, take a backup **before any delete operation**. In this example, back up the entire contents of Artemis's named volume rather than cherry-picking journal files. This reduces the risk of missing bindings, paging data, large messages, and associated instance configs.

### 6.1. Confirming the Exact Volume

```bash
docker compose -p activemq-lab config --volumes
docker volume ls --filter label=com.docker.compose.project=activemq-lab
docker volume inspect activemq-lab_broker-data
```

In this lab setup, `broker-data` is the logical name in Compose, while `activemq-lab_broker-data` is the actual Docker-managed volume name. If `name:`, `external: true`, or a different project name is used, the actual name **may differ**; stop here and verify with `docker volume inspect` before proceeding. Never delete or back up a volume just because its name "looks similar."

### 6.2. Freezing Writes and Exporting a Tar Archive

The commands below use **Bash on Linux/macOS/WSL**, run from the directory containing `compose.yaml`. The `backup` directory is on the host; ensure sufficient disk space and give each backup file a **unique checkpoint name** to avoid overwriting prior backups.

```bash
# Verify the broker is stopped before running.
docker compose -p activemq-lab ps -a

mkdir -p backup
docker run --rm \
  --mount type=volume,source=activemq-lab_broker-data,target=/data,readonly \
  --mount type=bind,source="$(pwd)/backup",target=/backup \
  alpine:3.20 \
  sh -c 'cd /data && tar -czf /backup/artemis-before-reset-01.tar.gz .'

# Ensure the archive opens cleanly and record its checksum.
tar -tzf backup/artemis-before-reset-01.tar.gz > /dev/null
sha256sum backup/artemis-before-reset-01.tar.gz
```

In PowerShell, you can create the directory with `New-Item -ItemType Directory -Force backup` and pass its absolute path in `--mount type=bind,source=...,target=/backup`. To verify checksums on Windows:

```powershell
Get-FileHash .\backup\artemis-before-reset-01.tar.gz -Algorithm SHA256
```

**Why back up while the broker is stopped?** Copying data files directly while the journal is mutating can capture files from different points in time, creating an inconsistent snapshot. For local labs, cold backups are simpler and more reliable; production systems needing online backups must use vendor-supported backup mechanisms with tested recovery.

**Backups are more than just a tar file:** record the running image tag/digest, `compose.yaml`, project name, mount paths, any broker configs outside the volume, security/credential setup, and client versions. Store passwords/secrets in an appropriate secret vault; never include credentials in guides or commit them to Git.

Being able to list a tar archive's contents **does not** equate to being able to restore the broker. A valid backup must also be **test-restored** into an isolated lab environment, verifying messages, destinations, transaction state, security, and recovery logs.

## 7. Resetting the Lab According to Selected Scope

There are three reset levels. Picking the right level prevents "fixing one exercise while breaking another."

### 7.1. Level A — Restarting Programs While Keeping Broker Data

Use when you want to retry consumer code, change JVM flags, or observe redelivery **without** deleting backlog:

1. Stop only the Java producer/consumer.
2. Check whether the last transaction committed or rolled back; note a sample message ID.
3. Re-run the application **without** purging the queue or recreating the volume.
4. If the message arrives again, inspect acknowledgment, redelivery count, and idempotency.

In Level A, there is no need to stop the broker. Restarting the application is not the same as restarting the broker and does not guarantee resetting a message's delivery count.

### 7.2. Level B — Clearing Data in One Queue/Subscription While Keeping the Broker

Use when `lab.recovery` has stale messages skewing results, while you need to preserve queues from other exercises or retain user, address, and policy configurations.

**Controlled steps:**

1. Stop producers/consumers **using the target queue**; otherwise, the queue may receive new messages during the purge.
2. In the broker console, verify the exact **address, queue name, routing type**, ready/delivering counts, and sample IDs; do not rely solely on a display name.
3. If you might need the data before deletion, take an appropriate backup/snapshot or export messages via a supported management tool.
4. Use **Purge/Remove messages** on the **exact queue**; strictly distinguish this from **Delete queue/address**, since deleting the resource removes bindings/subscriptions.
5. Check message count and delivering count after purging; if a consumer still holds unacknowledged messages, close or roll back that client and re-check.
6. Log the action: which queue was purged, by whom, when, before/after counts, and how to regenerate test data.

Exact button names, admin commands, and APIs differ across Classic/Artemis versions. If the lab needs to automate draining a queue, you can use **a dedicated consumer** in a transaction to receive and commit each message; however, this is **consuming and acknowledging**, not a backup:

```java
// USE ONLY IN LABS AFTER VERIFYING THE RIGHT QUEUE; variables already declared.
try (JMSContext ctx = factory.createContext(
        user, password, JMSContext.SESSION_TRANSACTED)) {
    Queue queue = ctx.createQueue("lab.recovery");
    var consumer = ctx.createConsumer(queue);
    int removed = 0;

    for (Message message = consumer.receiveNoWait();
            message != null;
            message = consumer.receiveNoWait()) {
        // Commit only after confirming this is test data meant to be removed.
        ctx.commit();
        removed++;
    }
    System.out.println("REMOVED=" + removed);
}
```

The snippet above **intentionally removes** messages by committing after receive. Run it only when no other producer/consumer is active, with proper queue permissions, and after verifying scope. For large queues, prefer broker-supported management/purge operations; if using a consumer, handle batching, mid-run failures, and auditing.

**For topics:** a durable subscription's queue may store its own retained messages. Deleting an entire topic/address to "clean up" one subscriber can disrupt other subscribers. Identify subscription ID, client ID, shared/durable semantics, and broker-specific subscription queues before deleting.

**For DLQs:** purging the original queue **does not** clean the DLQ; conversely, purging the DLQ destroys failure evidence. Treat the DLQ as a separate data source requiring its own decision: retain for investigation, selectively replay, or intentionally delete test messages.

### 7.3. Level C — Resetting the Entire Lab Broker to a Clean State

Use when starting over from a completely fresh broker instance: clearing journal/store data, dynamically persisted queues/subscriptions, DLQs, old messages, and lab state accumulated in the volume. **This destroys data stored in the example's named volume.** Perform this only on the exact named lab project and after saving a backup if recovery might still be needed.

**Exact sequence for the example Compose setup:**

```bash
# 1. Stop producers/consumers first; then stop the broker.
docker compose -p activemq-lab stop -t 90 artemis
docker compose -p activemq-lab ps -a

# 2. Remove containers of the right Compose project, KEEPING the volume.
docker compose -p activemq-lab down

# 3. Verify the volume name; delete only when certain it belongs to this lab.
docker volume inspect activemq-lab_broker-data
docker volume rm activemq-lab_broker-data

# 4. Recreate the instance and a clean named volume.
docker compose -p activemq-lab up -d
docker compose -p activemq-lab ps
docker compose -p activemq-lab logs --tail=100 artemis
```

Key point: `down` alone preserves the named volume; it is `docker volume rm activemq-lab_broker-data` that deletes the broker's persistent data in this example. Deleting **one verified volume** is easier to control than `down -v` when a Compose project has multiple services/volumes. If the volume reports "in use," stop and find the container still holding it; never run bulk prune commands to force deletion.

After recreating, check the queue/address list and message counts. If the broker auto-creates queues or bootstraps pre-declared configs, some destinations may reappear right away. A **"clean instance" does not necessarily have an empty destination list**: startup configuration can recreate resources.

You must also decide about application data: consumer databases, deduplication tables, event files, and caches may still exist. Resetting the broker while keeping the database is an **intentional scenario** for testing idempotency; resetting everything is a separate scenario outside this broker volume.

## 8. Restoring a Saved Checkpoint

Restoring is not the same as "restarting the container." You must place **broker data from the backup** back into the volume actually mounted by the Artemis container. Perform this in an isolated lab environment or when all writers are stopped; use **the exact same image/tag that created the backup**, unless following a tested migration plan.

The procedure below assumes `backup/artemis-before-reset-01.tar.gz` created in section 6, the same project name and volume path, and permission to **replace all existing broker data**:

```bash
# 1. Stop and remove container so the broker is not writing data.
docker compose -p activemq-lab stop -t 90 artemis
docker compose -p activemq-lab down

# 2. Replace the current lab volume with an empty volume.
docker volume inspect activemq-lab_broker-data
docker volume rm activemq-lab_broker-data

# 3. Create container (WITHOUT STARTING) so Compose initializes volume metadata.
docker compose -p activemq-lab create artemis

# 4. Extract backup into the volume while the broker is stopped.
docker run --rm \
  --mount type=volume,source=activemq-lab_broker-data,target=/data \
  --mount type=bind,source="$(pwd)/backup",target=/backup,readonly \
  alpine:3.20 \
  sh -c 'cd /data && tar -xzf /backup/artemis-before-reset-01.tar.gz'

# 5. Start the broker with the restored data.
docker compose -p activemq-lab up -d
docker compose -p activemq-lab logs --tail=100 artemis
```

**Before restoring:** verify checksums and archives; avoid extracting files of unknown origin. This operation **replaces** current data: if messages generated after the backup still need to be kept, back them up under a different name before deleting the volume. After restoring, verify data ownership/permissions, confirm the broker starts without journal errors, queues/addresses appear properly, test message IDs are readable, and security credentials still work.

Do not treat a successful startup alone as sufficient. Re-run `RecoveryProbe receive` or compare message IDs/queue depth against the checkpoint to prove **the data is usable**, not merely present on the volume.

### 8.1. Notes on Passwords, Images, and Versions

An existing broker instance may store user/role configurations inside the volume. Changing `ARTEMIS_PASSWORD` in your shell and restarting **does not automatically update** credentials initialized inside the instance. When restoring, use the security configuration from the matching version/init method and test the actual account; do not accidentally reset passwords by deleting volumes.

Do not use a snapshot from a newer broker version to "downgrade" to an older version without compatibility guidance. To upgrade, test on **an independent copy**, retain the original, and record versions/formats so you have a fallback path.

## 9. When Using ActiveMQ Classic or Direct Host Installation

The principles "clean stop → identify storage → consistent backup → scope-restricted deletion → verified recovery" still apply, yet **data paths and management tools differ from Artemis**.

| Aspect | ActiveMQ Artemis | ActiveMQ Classic |
|---|---|---|
| Typical data store | Artemis journal/bindings/paging/large-messages, depending on `broker.xml` and instance directory | Typically **KahaDB** persistence adapter in the data directory; paths vary by broker config |
| Places to inspect | `broker.xml`, journal/paging settings, and volume/container mounts | `activemq.xml`, persistence adapter, data directory, and mounts |
| Routing objects | Addresses, queues, anycast/multicast, JMS queue/topic mapping | Queues, topics, and Classic's own broker/durable subscription settings |
| Management commands | CLI/console/JMX/management operations depending on Artemis version | CLI/console/JMX depending on Classic version |
| Safe deletion | Purge exact queue or reset exact **instance volume** | Purge exact destination or reset exact **data store** after shutdown |

### 9.1. When the Broker Runs as a Host Service or Script

General procedure:

1. Identify the exact **running instance**, PID/service name, ports, and loaded config file.
2. Stop producers/consumers and finish or roll back open transactions.
3. Stop via the right process supervisor (e.g., systemd/service manager, distribution-installed service script); wait for the process to actually exit.
4. Identify every persistence directory actually used in `broker.xml` or `activemq.xml`. **Do not guess paths from another version's documentation.**
5. Back up both storage and related configurations along with the broker version; verify the backup before modifying or deleting.
6. Start via the supervisor, inspect recovery logs, and verify messages/subscriptions.

With Classic, a distribution install might use `bin/activemq stop`, whereas an OS-managed service may require the supervisor command instead. With Artemis, service script names depend on how the instance was created and the platform; never use Classic commands to control Artemis.

**Never selectively delete** a single KahaDB file, a single journal segment, or only the bindings/paging directory just to clear messages. Store components are interdependent and may carry metadata/transactions needed for recovery. To reset an entire local instance, do so after stopping and backing up, then delete **the exact verified data directory** per broker documentation; to reset just one queue, use the management API/console.

### 9.2. How Do Docker Bind Mounts Differ from Named Volumes?

If Compose uses a bind mount like `./broker-data:/var/lib/artemis-instance`, data resides in the host directory `./broker-data`. `docker compose down -v` **does not automatically delete bind-mount contents**, yet deleting the host directory or running external cleanup scripts can still lose data. Relative paths also depend on where Compose resolves the file; running Compose from another directory or switching files can inadvertently point to a different data directory.

With named volumes, Docker manages physical storage locations; use `docker volume inspect` and volume commands instead of digging into Docker Desktop's internal directories. In both cases, copy store data as a cold backup only after the broker stops, or use a supported consistent snapshot mechanism.

## 10. Test Scenarios After Stop, Reset, and Recovery

Every scenario needs **initial conditions, actions, expected outcomes, and evidence**. Use a dedicated queue `lab.recovery` and message IDs to avoid interfering with other exercises.

| Scenario | Preparation | Action | Expected outcome |
|---|---|---|---|
| **Stop and reopen** | Send 1 persistent message, do not consume | `stop` → `start` | Still receives the message with the recorded ID |
| **Recreate container keeping data** | Same | `down` → `up -d`, no `-v` | Message remains if storage/config are compatible |
| **Consume with commit** | 1 message present | Consumer receives and calls `commit()`; restart broker | Acknowledged message is no longer pending |
| **Consumer rollback** | 1 message present | Consumer receives then calls `rollback()` | Message can be redelivered per policy; may not appear immediately |
| **Selective purge** | Lab queue has data; another queue has data | Purge only `lab.recovery` | Lab queue is empty; other queues and DLQ are unaffected |
| **Full reset** | Data and backup present | `down` → delete exact volume → `up -d` | Broker rebuilt from config/image; old volume data gone |
| **Restore checkpoint** | Pre-reset archive exists | Stop, create empty volume, extract backup, start | Messages and queue state match checkpoint (aside from snapshot/transaction timing differences) |
| **Durable topic subscription** | Durable subscriber created before going offline | Send while offline, restart broker | Matching subscription can receive events upon return, per retention/config |

### 10.1. Minimal Tracking Log Template

Record after finishing each lab session, even when working solo:

```text
Lab ID: artemis-recovery-01
Broker: Artemis (record image tag/digest)
Compose project: activemq-lab
Volume: activemq-lab_broker-data
Destination: lab.recovery
Message ID / business key: <actual-value>
Ready / delivering / DLQ before: <actual-counts>
Action: stop | restart | selective-purge | full-reset | restore
Backup: backup/artemis-before-reset-01.tar.gz (SHA-256: ...)
Ready / delivering / DLQ after: <actual-counts>
Receive result: <ID matched/mismatched>
```

Do not just write "ran successfully": the details above distinguish whether a message is in the original queue, acknowledged, expired, moved to the DLQ, currently delivering, or sitting on a different volume.

## 11. Troubleshooting Common Issues

### 11.1. Queue Is Empty After Restart

Check in order:

1. Did the client send `PERSISTENT` and did the producer transaction commit? Did a consumer acknowledge it before shutdown?
2. Did message TTL/expiration or cleanup policies expire it?
3. Did `docker compose -p ...` use **the exact same project**? Do `docker volume ls`/`inspect` show the right named volume mounted to the broker?
4. Did the broker read the right journal/store or initialize a new instance at another path? Did the image, file permissions, or persistence config change?
5. Are queue/address/routing type right? Was the message moved to a DLQ, expiry address, or another subscription queue?

Do not rush to restore a backup or delete more data before confirming the root cause, as doing so can destroy evidence.

### 11.2. Stop Hangs or Journal Errors on Startup

Inspect `docker compose ... logs`, process status, and flushing progress; avoid jumping straight to `docker kill` while the broker is still shutting down normally. If it was force-killed, the broker may need to run recovery on startup; let recovery finish and check logs, disk full, permissions, mounts, and image/version before touching data. **Never delete journal segments** to "clear an error."

### 11.3. Data Lost After `down -v`

Immediately check mount types and the list of remaining volumes. If the named volume was truly deleted, Docker cannot recover data from the image. Restore from an independent backup if available. If only the project name changed, the old volume may still exist while the new container attached a different volume; verify via `docker volume ls` and `inspect` before concluding data is lost.

### 11.4. Sent Successfully, Yet Message Not Visible or Count Increases Again

A queue with an active consumer may move messages into **delivering/in-flight** state, so checking only the **ready** count is insufficient. A still-running producer can cause the queue to refill after a purge. A consumer rolling back repeatedly can increment the delivery count and eventually move the message to the DLQ. When debugging, stop unrelated clients and compare **message ID, ready, delivering, consumer count, DLQ, and logs** over the same time window.

### 11.5. Login Fails or Broker Fails to Start After Restore

Verify whether the backup included configs/security, file ownership/permissions, image version, and recall that environment variables apply only during initial instance creation. If restoring from a different broker/version, do not delete data to experiment blindly; create an isolated lab with the image matching the backup and inspect results there.

## 12. End-of-Session Checklist

- [ ] Defined the **goal**: keep data, purge one exercise, or full reset.
- [ ] Stopped producers; consumers have no ambiguous in-flight business transactions.
- [ ] Recorded queues/addresses, message IDs, ready/delivering, DLQ, and durable subscriptions to keep.
- [ ] Verified the right project/container/volume or data directory for the lab environment.
- [ ] If checkpointing, stopped the broker, took a backup, verified archive/checksum, and recorded versions/configs.
- [ ] Executed delete commands only after confirming scope; never used `down -v` as a casual exit step.
- [ ] Restarted, inspected recovery logs, verified data, and matched message IDs against expected results.
- [ ] Distinguished broker outcomes from consumer database/idempotency state.

## 13. Self-Check Exercises

**Scenario 1:** You sent `OrderCreated` in persistent mode with no consumer running. You ran `docker compose down` followed by `up -d` with **the same project and the same named volume**, yet the queue is empty. State at least four things to check **before** concluding the broker lost the message.

**Scenario 2:** Three exercises use queues `lab.orders`, `lab.payments`, and `lab.recovery`. Only `lab.recovery` needs to be redone from scratch. Choose the reset level, state which metrics to capture before/after, and explain why deleting the whole volume is the wrong scope.

**Scenario 3:** A consumer finished processing an order in the database, then the JVM crashed before committing JMS. After restart, the order is delivered again. Explain why volume snapshots/`stop` cannot eliminate this case and propose an idempotency key.

**Scenario 4:** A learner has a volume backup archive without recording the image version, mount path, or initial password. Outline a safe test-restore plan and the evidence needed before trusting the backup.

**Completion criteria:** the learner can execute the full cycle **send persistent message → record ID → stop broker → back up → start and verify → selective purge or intentional full reset → restore and verify**, and explain why acknowledgment, redelivery, DLQs, and application data are separate states that must be managed independently.
