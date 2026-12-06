# Mounting Data Volumes and Distinguishing Container Restarts from Creating a New Broker

> **Chapter: Lab Setup.** This lesson belongs to the **INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ** module, exploring Apache ActiveMQ Classic and Apache Artemis for asynchronous communication via queues, topics, routing, and JMS. The focus is managing the **lifecycle of a broker running in Docker**: which data lives inside the container, which lives in a volume, when you are restarting the same broker, when a new broker instance is created, and how to verify this yourself with JMS messages. Acknowledgment, transactions, redelivery, DLQs, security, and operations will be connected to recovery after restarts.

## 1. Learning Objectives

After completing this guide, you will be able to:

1. Explain the differences between a **Docker image**, **container**, **container writable layer**, **Docker named volume**, **bind mount**, and **broker instance**.
2. Predict queue/message states when running `docker restart`, `docker compose restart`, `docker compose up --force-recreate`, `docker compose down` followed by `up`, switching volumes, or intentionally deleting volumes.
3. Start an Artemis broker with Docker Compose, **mount the data and configuration directories properly** to a named volume, and verify the actual mounts.
4. Write a Java JMS producer/consumer to send persistent messages, browse the queue without consuming, test rollback/commit, and confirm recovery capability.
5. Distinguish data disappearing due to **replacing the broker** from data no longer present because **messages were acked, expired by TTL, purged/expired, or were never sent as persistent**.
6. List the requirements for a reliable environment: journal persistence, volume protection, file permissions, backups, redelivery/DLQs, preserving broker identity, and incident observability.

**Scenario:** An ordering application sends a `ProcessOrder` command to a queue. You stop Docker, start it again, and unexpectedly find the queue empty. Did ActiveMQ lose the messages? Possibly—or you may have created a new broker instance with an empty volume, a consumer may have already received/acked the messages, or the producer sent non-persistent messages. The lab below helps distinguish each possibility using concrete evidence.

## 2. Three Objects to Distinguish: Image, Container, and Broker Instance

A **Docker image** contains the ActiveMQ program, Java runtime, sample configuration files, and entrypoint. A **container** is a runtime environment instantiation based on an image: it has an ID, process, network namespace, and its own writable layer. A **broker instance** is the set of configuration and state that the broker process uses when running: address/queue configuration, journals, paging, unacknowledged messages, broker metadata, etc.

These three objects have distinct lifecycles:

```text
                  image apache/artemis:2.57.0-alpine
                               │
                       docker compose up
                               │
              ┌────────────────▼────────────────┐
              │ Container: broker               │
              │  • Java process                 │
              │  • own writable layer           │
              │  • mount point                  │
              │    /var/lib/artemis-instance ───────┐
              └─────────────────────────────────┘   │
                                                    ▼
                                        Docker named volume
                                        <project>_broker_instance
                                          ├── etc/
                                          ├── data/
                                          ├── log/
                                          └── ...
```

In the official Artemis image used in this guide, **`/var/lib/artemis-instance`** holds both configuration **and** broker data. When that directory is mounted to a named volume, a new container can reuse the old instance, provided it mounts **the exact same volume** and the broker version is compatible.

**Crucial distinctions:**

- **Restarting a container**: stops and starts **the same container ID**; the writable layer is not deleted. An experiment using only `docker restart` might show data intact **even without a volume mounted**. It does not prove you designed persistence correctly.
- **Recreating a container**: creates a new container ID and a new writable layer. Data outside volumes/bind mounts does not automatically carry over to the new container. If you mount **the same old volume** again, the broker can recover persisted state.
- **Creating a new broker instance**: the instance directory has never been initialized or is given an empty directory/volume. Artemis's entrypoint creates fresh configuration and data directories. A new container **does not mean** a new broker; an old container **does not guarantee** state still exists.
- **Changing the image version**: you can reuse an existing volume, but this is a broker upgrade operation requiring journal/config format compatibility checks and a rollback procedure. Do not assume every version can read the same data.

Container names (such as `broker`), hostnames, and ports `61616` or `8161` **are not the unique identity of a broker instance**. A new container with the same name and port mappings can still point to completely empty storage.

### 2.1. Where Does State Live?

With an **Artemis file journal**, an instance typically has:

| Part | Role | Why it relates to volumes |
|---|---|---|
| `etc/` | `broker.xml`, security configuration, runtime configuration | Replacing a container without keeping `etc/` may create a broker with different settings |
| `data/bindings/` | Queue/address definitions, bindings, and metadata | Helps the broker restore durable destination structures |
| `data/journal/` | Message journal, receive/delete/ack state, and related metadata | Preserves unprocessed persistent messages according to policy |
| `data/paging/` | Paged messages when data exceeds memory limits | Must not be overlooked if recovering large backlogs |
| `data/largemessages/` or configured path | Large message payloads stored outside the journal | Losing this path can leave journal records pointing to missing content |
| `log/`, `tmp/` | Instance logs and temporary objects | Useful for investigation, but does not replace business data |

These subpaths are **common values in an Artemis file-journal instance**, not immutable guarantees across all versions/configurations. Inspect your actual `broker.xml` because `bindings-directory`, `journal-directory`, `paging-directory`, and `large-messages-directory` can be customized; if they point **outside** the mount, mounting a single directory may not be enough.

**ActiveMQ Classic** typically uses **KahaDB** as its persistent message store in its data directory (commonly `/opt/apache-activemq/data` in the official Classic image) and reads configuration from `conf/activemq.xml`. Classic and Artemis have different storage formats: you cannot mount an Artemis journal volume directly into Classic or vice versa to "recover" messages.

**Another exception:** Artemis can also use a JDBC store instead of a file journal. In that case, message state resides in a database; a volume for the instance directory may still be needed to keep configuration, but message recovery depends on the DB, schema, connectivity, and DB backups.

### 2.2. Two Independent Axes: Docker Persistence and JMS Persistence

You must look **simultaneously** at container storage and message delivery semantics:

| Axis | Question | Example |
|---|---|---|
| Docker storage | "Do journal files survive after the container is removed?" | Named volume mounted directly to `/var/lib/artemis-instance` |
| Broker persistence | "Does the broker flush message state to store?" | Artemis `persistence-enabled=true`, appropriate journal sync |
| JMS delivery | "Did the producer request a durable message?" | `DeliveryMode.PERSISTENT` instead of `NON_PERSISTENT` |
| Destination/consumer | "Where is the message waiting, and has anyone processed/acked it?" | Durable queue; durable subscription for a topic if offline delivery is needed |
| TTL and policies | "Could the message expire, overflow backlog, be purged, or move to DLQ?" | Expiry, max delivery attempts, auto-delete queues, retention |

**Mounting a volume does not automatically turn `NON_PERSISTENT` messages into `PERSISTENT` ones.** Conversely, a producer sending `PERSISTENT` messages to a broker with a file journal that only writes to the container's writable layer will still lose recovery capability when the container is *removed* and replaced by a container without that state.

## 3. Decision Matrix: How Docker Commands Affect Data

This table assumes a single Artemis broker, persistent messages remaining in a queue, no consumer automatically acking, and a properly mounted named volume:

| Operation | Container ID | Named volume | Expectation for pending messages |
|---|---|---|---|
| `docker restart <container>` | Unchanged | Preserved | Remain after broker restarts |
| `docker stop` then `docker start` | Unchanged | Preserved | Remain |
| `docker compose restart broker` | Unchanged | Preserved | Remain |
| `docker compose up -d` when service exists | Usually unchanged if no recreate needed | Preserved | Remain |
| `docker compose up -d --force-recreate` | **Changed** | **Keeps old volume** | Remain |
| `docker compose down` then `docker compose up -d` | **Changed** | **Keeps named volume** | Remain |
| `docker compose down -v` then `up` | Changed | **Deletes Compose-managed named volumes** | **Data in deleted volume is lost** |
| Creating service with **a different empty named volume** | May change | Different volume | New broker; old queues/messages do not appear |
| Changing **Compose project name** when volume uses project prefix | Usually changes | Creates another volume | May appear as a fresh empty broker |
| Removing container **with no persistent mount** and recreating | Changed | No volume to reuse | Old writable layer discarded; data not preserved |
| Using a newer broker image mounting **the same volume** | Changed | Old | May recover if upgrade/compatibility is supported |

"Remain" results assume the broker persisted data successfully, messages were not consumed/acked, did not expire, and the storage system did not fail. **Same volume does not guarantee every message must still be there**.

> **Do not run `docker compose down -v`, `docker volume rm`, or delete bind-mount directories on an environment holding data you need.** Those are reset/deletion operations, not routine restarts. In this guide, commands with `-v` are analyzed to recognize risk; you do not need to run them to prove mounts work.

### 3.1. Named Volumes, Bind Mounts, and Anonymous Volumes

**Named volumes** are managed by Docker, e.g., `broker_instance:/var/lib/artemis-instance`, and are convenient for labs and many deployments. Data is independent of the container's writable layer and can be reattached by name to a new container. With Docker Compose, the actual name usually includes the project prefix, such as `artemis-volume-lab_broker_instance`.

**Bind mounts** map a host directory into the container:

```yaml
services:
  broker:
    volumes:
      - ./artemis-instance:/var/lib/artemis-instance
```

Bind mounts make files easy to see on the host and back up with host tools, but you must manage read/write permissions, Windows/Linux path differences, and host disk state. On Linux, the bind-mounted directory must be writable by the UID/GID running the broker; do not fix permission errors by running the broker as root by default.

**Anonymous volumes** have no explicit name. They can survive container deletion, yet are hard to reattach cleanly on recreation; a Docker image declaring `VOLUME` **does not replace** explicit named-volume design. Thus, seeing data survive one restart does not prove the next recreate will automatically reattach the anonymous volume.

**Additional distinction:** `docker compose down` preserves named volumes by default, whereas `docker compose down -v` removes Compose-managed volumes; changing the project name changes the named-volume prefix unless the volume sets a fixed `name` or is an `external` volume.

## 4. Main Lab: Creating Artemis with a Named Volume

This example uses Apache Artemis image **`apache/artemis:2.57.0-alpine`**, corresponding to a published release. Pinning a tag keeps lab results repeatable; in more tightly governed environments, you can pin an image digest and test upgrade procedures separately.

### 4.1. Prerequisites

- Docker Engine/Docker Desktop running with Docker Compose v2 (`docker compose version`).
- Ports `61616` (client messaging) and `8161` (web console) free on the machine.
- JDK 17 or later, Maven 3.9+ for the Java JMS portion. Either a Linux/macOS terminal or PowerShell with Docker Desktop works.
- Local personal-machine lab; do not expose broker ports to the Internet.

Create **an independent lab directory on your machine** and place the content below in `compose.yaml`. This is an **illustrative example** for the learner to run; the lesson does not require adding any configuration files to the current repository.

```yaml
name: artemis-volume-lab

services:
  broker:
    image: apache/artemis:2.57.0-alpine
    ports:
      - "127.0.0.1:61616:61616"
      - "127.0.0.1:8161:8161"
    environment:
      ARTEMIS_USER: labuser
      ARTEMIS_PASSWORD: ${ARTEMIS_PASSWORD:?Set ARTEMIS_PASSWORD in your shell}
      ANONYMOUS_LOGIN: "false"
    volumes:
      - broker_instance:/var/lib/artemis-instance
    stop_grace_period: 30s
    restart: unless-stopped

volumes:
  broker_instance:
```

Explanation of each point related to the objectives:

- `image` is the **broker program**; `volume` is the **instance state**, not a new part of the image.
- `broker_instance:/var/lib/artemis-instance` keeps both `etc` and `data` for Artemis, enabling container recreation while reusing the same instance.
- `ARTEMIS_USER` and `ARTEMIS_PASSWORD` are **initialization** settings for a new instance. If the instance already exists inside the volume, **changing environment variables does not automatically overwrite credentials in the old config**. Subsequent account changes must use proper broker administration procedures.
- Binding ports to `127.0.0.1` serves only host loopback in the lab. Do not treat this configuration as sufficient security for production.
- `stop_grace_period` gives the broker time to shut down cleanly when stopped; it does not replace durability/backups.
- `restart: unless-stopped` is a container auto-restart policy where applicable; it does not govern volume creation or attachment.

**Secret warning:** Choose a password **only for lab use** and never commit it to Git. Production requires proper secret storage, TLS, private networking, per-destination roles/permissions, and credential management.

### 4.2. Setting Environment Variables and Starting Up

In **PowerShell**, inside the directory containing `compose.yaml`:

```powershell
$env:ARTEMIS_PASSWORD = 'lab-only-change-this-password'
$env:BROKER_USER = 'labuser'
$env:BROKER_PASSWORD = $env:ARTEMIS_PASSWORD

docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail 80 broker
```

In **Bash/zsh**:

```bash
export ARTEMIS_PASSWORD='lab-only-change-this-password'
export BROKER_USER='labuser'
export BROKER_PASSWORD="$ARTEMIS_PASSWORD"

docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail 80 broker
```

`docker compose config` validates syntax and variable interpolation. Note that this command can **print passwords** in the `environment` output; never paste that output into tickets, screenshots, or public logs. If you open a new shell for later steps, re-export the required environment variables; PowerShell variables from one terminal do not carry over to a new terminal.

If the broker starts cleanly, the management UI is at `http://127.0.0.1:8161` and JMS clients connect to `tcp://127.0.0.1:61616`. Username is `labuser` with the password you set. The web console and network listener belong to the same broker but serve different roles; the web page working **does not by itself prove** the journal is mounted properly.

### 4.3. Verifying the Mount Actually Exists

```bash
docker compose ps
docker compose ps -q broker

# Inspect actual mounts on the current container:
docker inspect --format '{{json .Mounts}}' artemis-volume-lab-broker-1

# List Docker-managed volumes:
docker volume ls

# With the project and key in compose.yaml, typically:
docker volume inspect artemis-volume-lab_broker_instance
```

The generated container name may vary by Compose/project/version; if `artemis-volume-lab-broker-1` does not exist, take the actual name from `docker compose ps`. An alternative less dependent on container naming is `docker compose exec broker sh -c 'ls -la /var/lib/artemis-instance'`.

In `docker inspect`, check **`Type=volume`**, **`Destination=/var/lib/artemis-instance`**, the actual volume name, and that the mount **is not read-only**. `docker volume inspect` shows the `Mountpoint` on the Docker host. With Docker Desktop, this is typically a path inside the Docker-managed VM/WSL; never edit journal files directly while the broker is using them.

Inspect the internal structure:

```bash
docker compose exec broker sh -c 'ls -la /var/lib/artemis-instance'
docker compose exec broker sh -c 'ls -la /var/lib/artemis-instance/data'
docker compose exec broker sh -c 'ls -la /var/lib/artemis-instance/etc'
```

You will normally see `etc` and `data` created during the initial bootstrap. With a file journal, preallocated journal files may exist even when the queue holds no messages; **large file sizes are not proof of pending messages**. Use the console or JMS to inspect actual messages.

## 5. Java/JMS Practice: Sending and Observing Unacknowledged Messages

The goal of this experiment is to send a **PERSISTENT** message to a queue with no consumer running continuously, then use **`QueueBrowser`** to inspect queue state before and after Docker operations. `QueueBrowser` inspects messages without consuming/acknowledging them, making experiment results easier to control.

### 5.1. Maven Dependency Matching Artemis 2.57.0

Create `pom.xml` in an independent Maven lab project with minimal content:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>demo.activemq</groupId>
  <artifactId>broker-volume-probe</artifactId>
  <version>1.0-SNAPSHOT</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.apache.artemis</groupId>
      <artifactId>artemis-jakarta-client</artifactId>
      <version>2.57.0</version>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.14.1</version>
      </plugin>
      <plugin>
        <groupId>org.codehaus.mojo</groupId>
        <artifactId>exec-maven-plugin</artifactId>
        <version>3.5.1</version>
      </plugin>
    </plugins>
  </build>
</project>
```

Starting from Artemis 2.57, the Maven group ID used in current documentation is `org.apache.artemis`; the `artemis-jakarta-client` artifact uses the `jakarta.jms` API. When using older Classic/JMS clients, different Maven coordinates and namespaces may be needed; **do not mix `javax.jms` and `jakarta.jms` arbitrarily**.

### 5.2. One Reusable Program for Every Test Round

Create `src/main/java/demo/BrokerVolumeProbe.java`:

```java
package demo;

import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSProducer;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.QueueBrowser;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.Enumeration;

public final class BrokerVolumeProbe {
    private static final String QUEUE_NAME = "lab.persistence.queue";

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            usage();
            return;
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = required("BROKER_USER");
        String password = required("BROKER_PASSWORD");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url, user, password);

        switch (args[0]) {
            case "send" -> {
                if (args.length != 3) {
                    usage();
                    return;
                }
                send(factory, args[1], args[2]);
            }
            case "browse" -> browse(factory);
            case "receive-commit" -> receive(factory, true);
            case "receive-rollback" -> receive(factory, false);
            default -> usage();
        }
    }

    private static void send(ActiveMQConnectionFactory factory,
                             String delivery, String probeId) throws Exception {
        boolean persistent = switch (delivery) {
            case "persistent" -> true;
            case "nonpersistent" -> false;
            default -> throw new IllegalArgumentException(
                    "Use persistent or nonpersistent");
        };

        // Producer sends inside a JMS transaction and commits explicitly.
        try (JMSContext context =
                     factory.createContext(Session.SESSION_TRANSACTED)) {
            Queue queue = context.createQueue(QUEUE_NAME);
            TextMessage message = context.createTextMessage(
                    "probe=" + probeId + ";delivery=" + delivery);
            message.setStringProperty("probeId", probeId);

            JMSProducer producer = context.createProducer()
                    .setDeliveryMode(persistent
                            ? DeliveryMode.PERSISTENT
                            : DeliveryMode.NON_PERSISTENT)
                    .setTimeToLive(0L); // Do not set a producer-side TTL.
            producer.send(queue, message);
            context.commit();

            System.out.println("SENT " + probeId
                    + " JMSMessageID=" + message.getJMSMessageID());
        }
    }

    private static void browse(ActiveMQConnectionFactory factory)
            throws Exception {
        try (JMSContext context =
                     factory.createContext(Session.AUTO_ACKNOWLEDGE)) {
            Queue queue = context.createQueue(QUEUE_NAME);
            QueueBrowser browser = context.createBrowser(queue);
            int seen = 0;
            try {
                Enumeration<?> items = browser.getEnumeration();
                while (items.hasMoreElements()) {
                    Message message = (Message) items.nextElement();
                    String text = message instanceof TextMessage
                            ? ((TextMessage) message).getText()
                            : "<not text>";
                    System.out.println("QUEUED " + text
                            + " id=" + message.getJMSMessageID());
                    seen++;
                }
            } finally {
                browser.close();
            }
            System.out.println("BROWSED count=" + seen);
        }
    }

    private static void receive(ActiveMQConnectionFactory factory,
                                boolean commit) throws Exception {
        try (JMSContext context =
                     factory.createContext(Session.SESSION_TRANSACTED)) {
            Queue queue = context.createQueue(QUEUE_NAME);
            Message message = context.createConsumer(queue).receive(5000L);
            if (message == null) {
                System.out.println("QUEUE_EMPTY");
                context.rollback();
                return;
            }

            String text = message instanceof TextMessage
                    ? ((TextMessage) message).getText()
                    : "<not text>";
            System.out.println("RECEIVED " + text
                    + " redelivered=" + message.getJMSRedelivered());

            if (commit) {
                context.commit();
                System.out.println("COMMITTED: message was acknowledged");
            } else {
                context.rollback();
                System.out.println("ROLLED_BACK: message may redeliver");
            }
        }
    }

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing environment variable " + name);
        }
        return value;
    }

    private static void usage() {
        System.out.println("Usage:");
        System.out.println("  send persistent|nonpersistent PROBE-ID");
        System.out.println("  browse");
        System.out.println("  receive-commit");
        System.out.println("  receive-rollback");
    }
}
```

**Notes on the nature of this experiment:**

- `send persistent` uses `DeliveryMode.PERSISTENT` and `context.commit()` to finalize the **JMS send transaction**. That alone does not prove the broker placed files on the desired volume; we need a recreate test.
- `browse` invokes `QueueBrowser` and does not acknowledge. Pending messages can therefore survive across restarts.
- `receive-commit` actually receives and commits the consumption transaction: the message is acknowledged/removed from the queue per JMS semantics and **is not expected to reappear after restart**.
- `receive-rollback` receives and rolls back: the broker may redeliver, potentially after a delay depending on redelivery configuration.
- This code does not run a background consumer, execute business logic, or replace idempotency. It is solely a **durability probe**.

### 5.3. Sending and Browsing the Queue Before Restart

From the Maven lab directory, with `BROKER_USER` and `BROKER_PASSWORD` set:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.BrokerVolumeProbe' '-Dexec.args=send persistent P-001'

mvn -q compile exec:java '-Dexec.mainClass=demo.BrokerVolumeProbe' '-Dexec.args=browse'
```

Expected output: `SENT P-001` and `BROWSED count=1` with payload `probe=P-001;delivery=persistent`. Do not run `receive-commit` before the restart experiment if you want to prove the message remains queued. The broker may auto-create queue `lab.persistence.queue` thanks to `auto-create-queues` in the default lab configuration; in environments where auto-create is locked down, pre-create a **durable/anycast** queue via the appropriate management tool.

When reusing an existing queue containing multiple messages, `BROWSED count` may exceed 1. Use a unique `probeId` for each round to trace messages and record the ID in your notes; you do not need to delete the queue to repeat the exercise.

## 6. Experiment A — Restarting the Same Container

After seeing `P-001` in the queue:

```bash
docker compose ps -q broker
docker compose restart broker
docker compose ps -q broker
docker compose logs --tail 50 broker
```

Run again:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.BrokerVolumeProbe' '-Dexec.args=browse'
```

`P-001` should still appear during browsing, because the broker reads back its persisted state.

**However, this is not yet a complete volume test.** `restart` keeps the same container and its writable layer. A container created **without a named volume** that writes its journal into the writable layer can still pass this test. That is why **Experiment B** is required.

**If the message is gone:** check whether a consumer acked it, whether the message had TTL/expiry, whether it was actually sent persistent, and whether broker logs show journal errors. Do not immediately blame `restart` for creating a new broker.

## 7. Experiment B — Forcing a New Container While Keeping the Same Volume

Record the current ID via `docker compose ps -q broker`. Then run:

```bash
docker compose up -d --force-recreate broker
docker compose ps -q broker
docker compose logs --tail 50 broker
```

Read again:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.BrokerVolumeProbe' '-Dexec.args=browse'
```

**Key observations:**

1. The Container ID **changes** because it was recreated.
2. `docker volume inspect artemis-volume-lab_broker_instance` still points to **the same named volume**.
3. `P-001` still appears in the browse output.
4. The previous instance's configuration (including the credentials initialized on first startup) is still in use.

This is a much stronger test because it shows the data **does not depend on the old container's writable layer**. If the new container fails to start due to volume write-permission errors, the broker may not have recovered at all; inspect logs and fix permissions before evaluating the result.

You can also use `docker compose down` followed by `docker compose up -d` to test another lifecycle path. `down` removes the project's containers and networks, but **preserves named volumes by default**. In this lab, `P-001` must still appear after starting up again, provided all other persistence conditions hold.

## 8. Experiment C — Creating a New Broker with a Different Volume

This experiment proves what **"new broker"** actually means. Simply point the same image to **a different empty volume**: Artemis must bootstrap a distinct instance. You do not need to delete the previous volume to observe the difference.

With the existing Compose file, run while `artemis-volume-lab` is **stopped** to avoid port conflicts:

```bash
docker compose down

# -p overrides the Compose project name.
# The new project uses a named volume with a different prefix:
docker compose -p artemis-fresh-lab up -d
docker compose -p artemis-fresh-lab ps
docker volume ls
```

Because the declared volume key is `broker_instance` while the project name changed, Docker Compose creates a new `artemis-fresh-lab_broker_instance` volume. The `environment` settings are used to bootstrap this new instance, as long as the initial volume is truly empty.

Now run:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.BrokerVolumeProbe' '-Dexec.args=browse'
```

Expected output: `P-001` **does not appear** in the new broker. Even queue `lab.persistence.queue` may not exist until the JMS client creates/auto-creates it. **This does not prove the old data was deleted**: it remains in the previous project's `artemis-volume-lab_broker_instance` volume.

Switch back to the old broker:

```bash
docker compose -p artemis-fresh-lab down
docker compose up -d
mvn -q compile exec:java '-Dexec.mainClass=demo.BrokerVolumeProbe' '-Dexec.args=browse'
```

Provided the old state is intact and no other actor consumed it, `P-001` reappears because Compose attaches the old volume. Both runs launched containers with the same image, ports, and initial username, **yet they were two different broker instances**. The difference lies in **the attached volume**, not in the `restart` command or port number.

> **Why use a project name instead of deleting the volume?** Changing the project creates a separate volume namespace, allowing comparison of two instances without deleting old data. For a valid experiment, the old and new projects must not run simultaneously on the same two host ports.

## 9. Experiment D — Receiving, Rolling Back, Committing, and Checking After Restart

Reuse the old broker holding `P-001`. Try receiving the message and **rolling back**:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.BrokerVolumeProbe' '-Dexec.args=receive-rollback'
mvn -q compile exec:java '-Dexec.mainClass=demo.BrokerVolumeProbe' '-Dexec.args=browse'
```

Result: the message typically remains in the queue or is scheduled for redelivery; if a redelivery delay is configured, it may not be immediately available to consumers. `JMSRedelivered` may indicate the message has been redelivered. Repeating too many times can push the message past `max-delivery-attempts` into the DLQ, so perform this only once in the lab.

Next:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.BrokerVolumeProbe' '-Dexec.args=receive-commit'
mvn -q compile exec:java '-Dexec.mainClass=demo.BrokerVolumeProbe' '-Dexec.args=browse'

docker compose restart broker

mvn -q compile exec:java '-Dexec.mainClass=demo.BrokerVolumeProbe' '-Dexec.args=browse'
```

Once `P-001` has been received and committed by the consumer, **having no `P-001` left in the queue** is the expected behavior of a reliable broker. The volume must persist **both message enqueue records and acknowledgment/deletion state**. "Volume exists yet no message appears after restart" is **not by itself a sign of data loss**.

### 9.1. `NON_PERSISTENT` as a Control Experiment

Send another message:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.BrokerVolumeProbe' '-Dexec.args=send nonpersistent NP-001'
```

Do not use `NP-001` to verify recovery guarantees. By JMS semantics, `NON_PERSISTENT` does not require the broker to preserve messages across crashes or restarts; a message may occasionally survive clean stop/start cycles, but that is **not a durability guarantee**. The value of this experiment is separating **volume** setup from **delivery mode** and broker policies.

### 9.2. What Happens with Topics and Durable Subscriptions?

For topics, a `PERSISTENT` producer is only one requirement; a **standard (non-durable) subscriber** that is offline can miss events. To retain backlog across downtime, you must create a durable subscription per the JMS contract, preserve the subscription identity (`clientID`/subscription name, or shared durable subscription depending on API and topology), and confirm the broker persists the corresponding subscription queue. Volumes keep that state across container recreation; volumes do not turn a non-durable subscriber into a durable one.

## 10. Experiment E — Recognizing Volume-Deletion Commands and Broker "Reset" Mechanisms

The commands below **differ in how much they delete**:

```bash
docker compose stop                 # Only stops the service
docker compose start                # Starts the existing container
docker compose down                 # Removes containers and default network
docker compose down -v              # Also deletes Compose-managed volumes
```

**`docker compose down -v` can destroy the entire lab journal/data.** Run it only if you **intentionally want to reset**, know the exact project/volume names, have no data worth keeping, and have proper backups. This lesson does not require running this command.

Similarly, avoid running `docker volume rm` or bulk cleanup commands like `docker volume prune` on a machine holding important data without inspecting every affected volume first. Docker cannot automatically restore messages once a named volume is deleted without an external backup.

**One common source of confusion:** running `docker run --rm` with the Artemis image **without specifying a named volume**. When the container exits, Docker may remove both the container and any attached anonymous volume under `--rm`. The next run bootstraps a fresh instance. The image name did not change, yet the state is different.

**Another case:** using Compose after changing working directories or `COMPOSE_PROJECT_NAME`; if the Compose project name changes and the volume does not have a fixed `name`, the broker receives a different volume. Gather evidence from **`docker inspect` Mounts and `docker volume inspect`**, not by guessing from container names.

## 11. Artemis Persistence Configuration: Even the Right Volume Needs the Broker Writing Properly

For a file journal, related settings can be inspected in `/var/lib/artemis-instance/etc/broker.xml`. Example fragment **placed inside `<core>` of the existing configuration**, not a standalone XML file:

```xml
<persistence-enabled>true</persistence-enabled>

<!-- Settings to evaluate based on durability vs. performance requirements. -->
<journal-datasync>true</journal-datasync>
<journal-sync-transactional>true</journal-sync-transactional>
<journal-sync-non-transactional>true</journal-sync-non-transactional>
```

Meaning:

- `persistence-enabled=true`: the broker enables durable state storage; setting `false` disables journal persistence required for this guide.
- `journal-datasync` and `journal-sync-*` control write synchronization behavior; changing them to "speed things up" can trade off durability during power loss or host crashes. Choose settings according to the actual release documentation and operational requirements.
- `bindings-directory`, `journal-directory`, `paging-directory`, and `large-messages-directory` are configurable. If changed to absolute paths outside `/var/lib/artemis-instance`, you must design corresponding mounts.
- With the default journal, files can be preallocated. Do not estimate pending message counts from `data/journal` directory size; use management tools, JMS, or metrics.

**Never edit journal files directly or copy partial journal files while the broker is writing.** Data spans multiple coordinated file sets and state metadata. Backups and restores must be designed for consistency.

### 11.1. Configuration Is Also Part of the Broker Instance

The Artemis image has a bootstrap mechanism: when the instance volume is empty, the entrypoint creates the instance and files like `broker.xml` and user/role configs. When mounting an existing volume, the broker uses the existing instance. Therefore:

- Changing `ARTEMIS_USER` or `ARTEMIS_PASSWORD` in Compose after the first run may **not change** the old broker's accounts.
- Upgrading the image from version A to B **does not mean** defaults from image B automatically overwrite `broker.xml` inside the volume.
- On some Artemis images, an `etc-override` directory is supported for supplying custom configuration files; understand when the entrypoint copies files and how that affects existing instances before deploying.
- To create a truly fresh instance, specify **another** empty storage volume or run a controlled reset procedure; a simple `restart` does not "refresh" initial bootstrap configuration.

This is why **managing broker state and managing configuration** must go hand in hand. In operations, track image digests, active configs, schema/client versions, volume names, broker users, and migration history.

## 12. ActiveMQ Classic: Same Principle, Different Directories and Store Format

Artemis and Classic are both message brokers in the ActiveMQ ecosystem, yet their implementations differ. With the official Classic image `apache/activemq` and default data at `/opt/apache-activemq/data`, you can use a named volume as follows (a **separate Compose project**—do not run simultaneously with Artemis if sharing host ports):

```yaml
name: classic-volume-lab

services:
  classic:
    image: apache/activemq:latest
    ports:
      - "127.0.0.1:61616:61616"
      - "127.0.0.1:8161:8161"
    volumes:
      - classic_data:/opt/apache-activemq/data

volumes:
  classic_data:
```

This example focuses on mounts. **Before using in real systems**, pin the image tag/digest, verify the `ACTIVEMQ_DATA` path of the chosen image, configure authentication/authorization, and confirm the actual store (KahaDB vs. JDBC). Classic images may bootstrap and lay out config paths differently from Artemis; do not infer directory structure from container names.

Key differences worth remembering:

| Aspect | ActiveMQ Artemis | ActiveMQ Classic |
|---|---|---|
| Example image | `apache/artemis:2.57.0-alpine` | `apache/activemq:latest` |
| Example mount | `/var/lib/artemis-instance` | `/opt/apache-activemq/data` |
| Default disk storage | Journal, bindings, paging, large messages | Typically KahaDB and related data |
| Broker config | Usually `etc/broker.xml` inside instance | Usually `conf/activemq.xml` |
| Routing | Address + anycast/multicast + queues | JMS queues/topics and Classic destination mechanisms |
| Moving store between products | Cannot copy journal directly to swap engines | Cannot read Artemis journals directly |

With Classic, mounting only `data` means customized configurations outside that mount may **not be preserved** across recreate. Thus, distinguish between preserving the **message store** and preserving **custom configuration**. If using a JDBC store, ensure both the DB and related config are protected.

## 13. Diagnosing "Messages Lost After Restart"

Do not guess the cause simply by seeing an empty queue. Work systematically:

| Observed symptom | Hypothesis | Safe way to verify |
|---|---|---|
| Message gone after `restart` | Consumer already acked, TTL/expiry, DLQ, or broker failure | Browse/management, consumer logs, `JMSMessageID`/`probeId`, expiry/DLQ |
| Queue gone after `--force-recreate` | Wrong mount or different volume | `docker inspect` Mounts, `docker volume inspect`, project name |
| Volume has files but queue is empty | Messages were acked; journal files are preallocated | JMS QueueBrowser, queue metrics; do not rely on `du -sh` |
| Changed password in Compose but login with new password fails | Existing instance ignored bootstrap vars | Inspect security config of the active instance; manage credentials properly |
| Started new container with same name but queue is empty | New container uses an empty instance | Compare volume name/mount point, config, and instance metadata |
| Broker fails to start with bind mount | UID/GID or SELinux/file permissions | Broker logs, mount owner/mode, host policies |
| Queue message remains, large message body errors | Mount excludes large-message store | Check large-messages path, journal/paging config, backups |
| Offline topic subscriber missed event | Non-durable subscriber or different subscription identity | Check durable subscription, client ID, retention, routing |
| Message moved to another queue after multiple deliveries | Redelivery/DLQ policy | Check delivery count, DLQ, consumer error logs |
| Same volume, broker reports journal/version error | File corruption, lock, or incompatible upgrade | Stop broker, preserve a copy of state, read logs and migration docs |
| Two brokers sharing storage improperly | Lock contention, state corruption, or startup failure | Check topology/HA mode, mounts, stop second broker |

### 13.1. Minimal Diagnostic Workflow

1. **Prove the right service:** `docker compose ps`, image/version, hostname, and client endpoint; avoid sending to a different broker in the same environment.
2. **Prove the right volume:** `docker inspect` Mounts shows the expected `Destination` and the right volume name or host path.
3. **Prove the message was sent durably:** sender reported commit, `JMSDeliveryMode=PERSISTENT`, broker persistence enabled, and transaction not rolled back.
4. **Prove the message was not processed/removed:** stop background consumers, run `QueueBrowser`; check TTL/expiry, DLQ, auto-delete queues, and broker metrics.
5. **Prove recovery:** follow broker logs at startup for permission/journal errors, and wait until the broker is actually ready before browsing.
6. **Prove the broker did not change:** compare project name, volume identity, and instance settings; do not compare container names alone.

**Business example:** Order Service sends `ProcessOrder` with `DeliveryMode.PERSISTENT` to a queue with an active consumer. If the consumer receives, writes to the DB, and commits JMS, an empty queue after restart **is expected**. If the consumer crashes before the JMS commit, the message may reappear after restart. Therefore, the business handler must use an `orderId`/`commandId` to prevent duplicates; volumes do not solve idempotency.

## 14. True Volume Reliability and Operational Limits

Named volumes only solve **data lifecycle relative to containers**. They do not inherently provide high availability, backups, replication, or protection against host/volume failure.

### 14.1. Backups and Recovery

- Backups must be **consistent** across journal, bindings, paging, large messages, and config. Avoid copying files arbitrarily while the broker is actively writing. Use supported backup/snapshot methods or quiesce the broker before taking an appropriate copy.
- Practice **restoring into an isolated environment** and verify with JMS browsing or metrics; a backup that "has files" yet fails to start the broker is inadequate.
- If using a **JDBC store**, back up and restore the database using appropriate DB procedures alongside the necessary broker config.
- Never attach the same file journal volume to **two active brokers** simultaneously without a supported, properly configured, and formally tested HA/shared-store locking architecture.
- Monitor free space, inodes, journal/paging growth, I/O latency, permissions, and filesystem health; a full disk can block producers or crash the broker even if the volume is never deleted.

### 14.2. Cases Where Durability Fails Even Though the Volume Survives

- **Not persistent:** producer sent `NON_PERSISTENT` or server set `persistence-enabled=false`.
- **Consumer already acked:** work completed and the broker removed the message from the queue.
- **Expiry/purge:** message TTL expired, queue was purged, subscription was non-durable, or auto-delete queue/address policies applied.
- **Data stored outside the mount:** journal placed in another path, or only `logs`/`data` mounted while forgetting configuration or the large-message store.
- **Instance changed:** project name changed, new volume, different bind path, or image bootstrapped on an empty directory.
- **Lack of host-level durability guarantees:** journal sync settings, volume drivers, filesystems, cloud disks, and hardware all have distinct failure modes.

### 14.3. Security in Lab and Production

- Restrict ports to `127.0.0.1` in labs; production should place brokers on private networks and enforce TLS for relevant connections.
- Enforce authentication and authorization for queues/topics, management consoles, and JMX/Jolokia; grant each service only the permissions it needs rather than sharing an admin account across all producers/consumers.
- Never store plaintext production secrets in Compose files, source code, `docker compose config` output, or unencrypted backups.
- Protect volume access: journals may contain message payloads, operational metadata, business-sensitive data, and security configurations.
- For DLQs, ensure sensitive data is governed with the same controls as primary data; failed messages can linger for long periods.

### 14.4. Essential Observability

| Metric / Evidence | Helps answer |
|---|---|
| Container ID, image digest, Compose project | Was it a restart or recreate? Did the image change? |
| Volume name and mount destination | Is the new container reading the same instance? |
| Broker version, startup/recovery logs | Were there journal recovery, lock, or permission errors? |
| Queue message count / delivering count | How many messages are waiting vs. currently dispatched to consumers? |
| Persistent send/commit, producer errors | Did the sender actually finalize the send? |
| ACK/rollback/redelivery counts | Was the message legitimately removed or awaiting retry? |
| DLQ and expiry address metrics | Were messages moved due to errors or timeouts? |
| Disk/volume capacity and I/O | Is the broker at risk of failing to write its journal? |

## 15. Self-Verification Exercises

**Exercise 1 — Prove restart is insufficient to test volumes.** Explain why the container ID stays the same after `docker compose restart`. By what mechanism can a broker without a named volume—using only its writable layer—still pass this test?

**Suggested answer:** `restart` only restarts the process inside the old container; the writable layer remains intact. A decisive test must include `--force-recreate` or `down` followed by `up`, alongside verifying volume IDs and `QueueBrowser`.

**Exercise 2 — Two brokers, same port, same image.** Project A sends `P-001`, while Project B uses a different project name and volume and sees an empty queue. Can you conclude Project A lost data?

**Suggested answer:** No. Switch back to Project A, remount volume A, and browse. Using the same host port sequentially does not mean two brokers share state.

**Exercise 3 — State all conditions for `P-001` to survive recreate.**

**Suggested answer:** Sender sends `PERSISTENT` and commits; broker has persistence enabled and writes the journal cleanly; the right volume containing full state is reattached; the message was not acked/expired/purged/moved to DLQ; broker/version/config supports recovery; and no other consumer consumed it during the test.

**Exercise 4 — Why is `receive-commit` leaving the queue empty across a restart a good sign?**

**Suggested answer:** ACK/commit is durable consumption state; the broker must remember completed messages to avoid erroneous redelivery. Having no message left is the correct outcome after successful processing.

**Exercise 5 — The old password still works after changing `ARTEMIS_PASSWORD` in Compose, even with a new container ID. Explain.**

**Suggested answer:** The environment variable initializes the instance on first creation; the old volume retains existing account configuration files. Recreating the container does not recreate the instance. Update credentials using the broker's management mechanism rather than deleting the volume to "fix a password."

**Exercise 6 — A team wants to share one journal volume between two running brokers to boost throughput. Is this valid?**

**Suggested answer:** No for standalone setups: concurrent access to one journal causes lock contention, startup failures, or data corruption. Use a cluster, replication, or shared-store HA architecture supported by the broker, with proper failover and fencing.

### 15.1. Lab Completion Checklist

- [ ] Compose declares a named volume pointing to **`/var/lib/artemis-instance`**.
- [ ] `docker inspect` confirms the expected `Type=volume` and `Destination`.
- [ ] Sent `P-001` in `PERSISTENT` mode, committed successfully, and verified via browse.
- [ ] `P-001` remains visible after `docker compose restart broker`.
- [ ] `--force-recreate` changes the container ID while keeping the same volume, and `P-001` remains visible.
- [ ] Using a different project name creates a new volume without `P-001`; switching back to the old volume restores visibility.
- [ ] `receive-rollback` preserves the message for redelivery; `receive-commit` removes the message from the queue per semantics.
- [ ] Can distinguish messages disappearing due to ACK/TTL/expiry/DLQ from volume/broker replacement.
- [ ] Understands destructive reset commands and backup/restore procedures before taking action.

## 16. Core Summary

**Volumes preserve broker state across container lifecycles, but do not by themselves guarantee correct delivery/processing in every scenario.** Distinguish the entities using three practical questions:

1. **Was the container recreated or only the process restarted?** Check container IDs and `restart`/`recreate` behavior.
2. **Is the broker reusing the exact same prior state?** Check volume name, mount destination, instance configuration, and journal traces.
3. **Is there a valid reason a message is no longer in the queue?** Check delivery mode, JMS transaction/ack, consumers, TTL/expiry, redelivery/DLQ, and broker persistence.

A capable operator can **prove** all three answers using `docker inspect`, `docker volume inspect`, broker logs, and JMS `QueueBrowser`. Once you can do that, you will never confuse **"creating a new container"** with **"creating a new broker"**, and you will know how to preserve critical backlogs when redeploying an ActiveMQ broker.

## 17. Official References

- [Apache Artemis — Docker: official image, environment, instance mapping](https://artemis.apache.org/components/artemis/documentation/latest/docker.html).
- [Apache Artemis — Using the Server: instance `etc`/`data`](https://artemis.apache.org/components/artemis/documentation/latest/using-server.html).
- [Apache Artemis — Persistence: journal, bindings, paging, JDBC store](https://artemis.apache.org/components/artemis/documentation/latest/persistence.html).
- [Apache Artemis — Address Settings: auto-create and auto-delete queues](https://artemis.apache.org/components/artemis/documentation/latest/address-settings.html).
- [Apache Artemis — Client Classpath: Maven Jakarta client](https://artemis.apache.org/components/artemis/documentation/latest/client-classpath.html).
- [Apache ActiveMQ Classic — Official Docker Image](https://activemq.apache.org/components/classic/documentation/docker-image).
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/) and [Docker Compose — `down`](https://docs.docker.com/reference/cli/docker/compose/down/).
