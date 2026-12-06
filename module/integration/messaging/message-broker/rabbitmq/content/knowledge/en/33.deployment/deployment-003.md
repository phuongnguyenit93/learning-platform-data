# Deploying Containers with Persistent Volumes and Stable Node Identity in RabbitMQ

A RabbitMQ container can be deleted and recreated in seconds, yet broker data **must not vanish** with the container lifecycle when durable queues are used. An easily missed detail is that RabbitMQ stores data **keyed by Erlang node identity**: using the same Docker volume, a new container assigned a different hostname may boot as a **brand-new node**, making queues and messages look "lost" even though the old data still sits inside the volume under another directory.

Therefore, deploying RabbitMQ cannot just be `docker run rabbitmq`. You must design **persistent storage**, **stable node identity and DNS**, **Erlang cookie**, **networking and cluster membership**, **quorum queue placement**, **restart/upgrade lifecycle**, and **backup/restore procedures** together. This lesson belongs to the **Deployment** chapter of the RabbitMQ module, with examples covering Docker, Docker Compose, the Kubernetes RabbitMQ Cluster Operator, Java Client, and verification tests checking messages after container recreation.

**Scope:** Examples use RabbitMQ **4.4.1** (available November 2026) and the Docker Official Image `rabbitmq:4.4.1-management`. In production, pin an approved image digest, verify Erlang/OTP compatibility, and plan upgrades per release notes. The Docker Compose samples below are for **isolated labs**; on Kubernetes, prefer the **RabbitMQ Cluster Operator** rather than self-managing a StatefulSet lacking peer discovery, secrets, and rolling upgrade logic.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the differences between **container ID**, **hostname**, **RabbitMQ node name**, **cluster membership**, **service DNS**, and **volume/PVC**.
- Identify where RabbitMQ stores definitions, message stores, quorum queue logs, and the Erlang cookie; explain why `/var/lib/rabbitmq` must be mounted properly.
- Use Docker Compose to run a single-node broker with a **fixed hostname** and a **persistent named volume**.
- Verify that durable queues and persistent messages survive `docker compose down` followed by `up -d` **without deleting the volume**.
- Distinguish real data loss from a **changed node name causing RabbitMQ to use a new data directory**.
- Understand how to build a three-node cluster in a lab: **one volume per node**, distinct Erlang names, shared cookie, and resolvable internal DNS.
- Distinguish **container restart**, **container recreate**, **node replacement**, **snapshot restore**, and **cluster migration**.
- Read a `RabbitmqCluster` CRD with persistence, replicas, and resources; understand StatefulSet, PVC, headless Service, and Pod identity stability.
- Build health/readiness checks, graceful shutdown, backup/restore, and safe rolling-upgrade scenarios for quorum queues.
- Design security, storage/AZ placement, monitoring, capacity, and incident-drill checklists.

## 2. Mental Model: Three Things That Must Stay Stable

```mermaid
flowchart TB
    CLIENT["Java / Spring AMQP client"] -->|AMQP/TLS| SERVICE["Stable client endpoint<br/>DNS/LB/Service"]
    SERVICE --> POD["Container / Pod<br/>replaceable"]
    POD --> NODE["RabbitMQ Erlang node<br/>rabbit@rmq1 — logical identity"]
    NODE --> DISK[("Persistent volume/PVC<br/>/var/lib/rabbitmq")]
    DISK --> DATA["Node data directory<br/>mnesia/rabbit@rmq1"]
    NODE --> PEERS["Cluster peers<br/>rabbit@rmq2, rabbit@rmq3"]
```

A Spring Boot application only needs a stable **client endpoint** to connect to, such as `amqps://rabbitmq.internal:5671`. Internally, RabbitMQ nodes identify each other via **Erlang node names** like `rabbit@rmq1`; each node reads/writes its **own data directory** inside its own volume. These three identifiers can relate, yet they are **not synonymous**.

| Component | Example | Changeable on Recreate? | What Must Be Preserved |
| --- | --- | --- | --- |
| Docker container ID | `8e2a…` | **Yes** | Never use as RabbitMQ identity |
| Docker container name | `rabbitmq-lab` | Optional per management tool | Helpful operationally; does not dictate data path when node name is fixed |
| Container hostname | `rmq1` | **Should not change** when reusing old data | Must match/resolve inside the node network |
| RabbitMQ node name | `rabbit@rmq1` | **Never change arbitrarily** when reusing data | Identifies Erlang node, cluster membership, and data directory name |
| Persistent volume | `rmq1_data` | Keep when recreating the same node | Definitions, messages, metadata, cookie |
| Client-facing DNS/LB | `rabbitmq.internal` | Can point to another node | Applications keep connecting through an available endpoint |
| Erlang cookie | Cluster secret, never print value | Must be managed consistently across peers | Authenticates Erlang nodes to one another |

**Rule:** When **recreating the same node**, preserve the node name and attach the same old volume. When **adding a new node**, use a new node name and a new volume. When **replacing a permanently failed node**, follow a membership/replication/backup runbook—never simply point a new container at another node's volume.

## 3. What Does RabbitMQ Store in `/var/lib/rabbitmq`?

The Official Docker image uses `/var/lib/rabbitmq` as its default home/data root. A node's data directory typically looks like:

```text
/var/lib/rabbitmq/
├── .erlang.cookie             # Erlang distribution/CLI secret
└── mnesia/
    ├── rabbit@rmq1/           # DB + message stores for rabbit@rmq1
    │   ├── ...definitions...
    │   ├── ...classic queue message stores...
    │   ├── ...quorum queue Raft logs...
    │   └── ...stream data...
    └── rabbit@rmq1-plugins-expand/  # temporary unpacked plugins, version-dependent
```

**This is a conceptual layout**, not an exact snapshot of every subdirectory across all releases. Message store/metadata organization varies by queue type and RabbitMQ release. Check actual paths with:

```bash
# Run inside a running container:
rabbitmq-diagnostics status

# Check Erlang node name:
rabbitmq-diagnostics -q erlang_version
rabbitmqctl status
```

In `rabbitmq-diagnostics status` output look for **Node data directory**; in startup logs look for `node` and `database dir`. Never guess the data path when `RABBITMQ_MNESIA_DIR` or `RABBITMQ_MNESIA_BASE` is customized.

### 3.1. Why Does Changing Hostname Create the Illusion of "Data Loss"?

Suppose initially a container had:

```text
hostname = rmq1
RABBITMQ_NODENAME = rabbit@rmq1
node data dir = /var/lib/rabbitmq/mnesia/rabbit@rmq1
```

If a new container runs against the **same volume** yet the node name changes to `rabbit@rmq-random-8d92`, the default path becomes:

```text
/var/lib/rabbitmq/mnesia/rabbit@rmq-random-8d92
```

The broker can initialize a **new** schema/queue state under that path. The old `rabbit@rmq1` data remains in the other directory, yet is not automatically adopted as the new node's data. **Do not "fix" this by renaming the Mnesia folder or patching Raft files manually**—node identity ties into cluster metadata, quorum queue membership, and message stores.

Official RabbitMQ docs explicitly state that **renaming a node with quorum queues or streams during a data backup restore is unsupported**; normally, restoring disk data requires the **exact same node name**. See <https://www.rabbitmq.com/docs/backup> and <https://www.rabbitmq.com/docs/configure>.

### 3.2. A Persistent Volume Does Not Replace Message Durability

| Condition | Helps Retain Messages Across Restarts? | Limitations |
| --- | --- | --- |
| Named volume / PVC | **Yes**, preserves data bytes across container recreation | Does not guarantee queues/messages were marked durable |
| Durable classic queue + persistent message + publisher confirm | **Yes**, per queue and broker semantics | Permanent loss of that node/volume still loses data |
| 3-member quorum queue on 3 nodes/volumes | **Yes**, while suitable member majority survives | Losing majority or shared storage can halt the queue |
| Consumer manual acknowledgement | Preserves redelivery if consumer hasn't acked | Does not prevent duplicate delivery/double business side effects |
| Verified backup | Supports disaster recovery | Definitions backup **contains no** message payloads |
| Live running disk snapshot | **Should not be treated as a consistent backup** | May copy inconsistent message state |

**Do not confuse "persistent container" with "end-to-end exactly-once".** If a producer misses a confirm, the broker may still have stored the message; retrying can create a duplicate. If a consumer receives a message and the container restarts before ACK, the message may be redelivered. Applications must use publisher confirms, acknowledgements, retry/DLQ, and idempotency keyed by `eventId`.

## 4. Docker Compose: Single RabbitMQ Node with a Persistent Volume

The following is a **sample `compose.yaml`**, shown purely for learners to create inside their **own lab directory**. Workers must not create or edit any files outside their assigned Markdown/YAML pairs.

```yaml
name: rabbitmq-persistence-lab

services:
  rabbitmq:
    image: rabbitmq:4.4.1-management
    hostname: rmq-single
    container_name: rmq-single
    environment:
      RABBITMQ_NODENAME: rabbit@rmq-single
      RABBITMQ_DEFAULT_USER: lab_admin
      # Lab environment variable must be set before running.
      RABBITMQ_DEFAULT_PASS: "${RABBITMQ_LAB_PASSWORD:?set a lab password}"
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    volumes:
      - rabbitmq_data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 30s
      timeout: 10s
      retries: 5
      start_period: 40s
    stop_grace_period: 120s
    restart: unless-stopped

volumes:
  rabbitmq_data:
```

**Syntax note:** `${RABBITMQ_LAB_PASSWORD:?set a lab password}` is **Docker Compose interpolation**. Compose requires the environment variable to be set and aborts before container creation if missing. Never replace it with a hardcoded password in the file.

### 4.1. Key Settings Explained

| Setting | Why Needed |
| --- | --- |
| `rabbitmq:4.4.1-management` | Pin a tested specific version; do not use `latest` for automated benchmarks/upgrades |
| `hostname: rmq-single` | Keeps container internal hostname stable across recreation |
| `RABBITMQ_NODENAME: rabbit@rmq-single` | Explicit node name used for identity and Mnesia directory path |
| `rabbitmq_data:/var/lib/rabbitmq` | Preserves message stores, definitions, and cookie when container is replaced |
| Bind `127.0.0.1` for AMQP/UI | Limits access to the lab host; avoids exposing UI on all interfaces |
| Healthcheck `ping` | Verifies Erlang/RabbitMQ process responds to basic commands |
| `stop_grace_period` | Gives broker time for orderly shutdown, reducing SIGKILL risk |
| `restart: unless-stopped` | Automatically restarts after crashes/host reboots if policy permits |

**Never put production passwords inside compose files.** Pass lab passwords from a controlled terminal or secret manager. Docker environment variables remain readable via `docker inspect` or host admin privileges, so production requires secret protection, Docker socket access control, and rotation.

### 4.2. Running the Lab

```bash
# Bash/Zsh: set a dummy lab-only secret in the shell session.
export RABBITMQ_LAB_PASSWORD='REPLACE_WITH_RANDOM_LAB_SECRET'

docker compose config
docker compose up -d
docker compose ps
docker compose logs rabbitmq

# Once broker starts up:
docker compose exec rabbitmq rabbitmq-diagnostics -q ping
docker compose exec rabbitmq rabbitmqctl cluster_status
```

On Windows PowerShell, the equivalent environment variable assignment is `$env:RABBITMQ_LAB_PASSWORD = "..."` before invoking `docker compose`; the `export` syntax above is for Bash/Zsh.

**Note:** `docker compose config` can **print the interpolated password**. Only run it in a secure terminal and never copy its output into public CI logs. For real environments, use Docker secrets or external secrets so credentials never appear in consoles/logs/backups.

### 4.3. Accessing Management UI

From the host running Compose, open `http://127.0.0.1:15672` and sign in with `lab_admin`. AMQP 0-9-1 listens on `127.0.0.1:5672`. This endpoint is for **local lab use only** and does not reflect production `amqps`/mTLS settings.

**Do not use `guest/guest` across hosts**: RabbitMQ restricts remote logins for `guest` by default. Create service-specific users in production with least-privilege vhost/exchange/queue permissions instead of giving administrator accounts to producers or consumers.

## 5. Restart, Recreate, and Deleting Volumes: What Actually Happens?

**A container is a process and filesystem layer that can be replaced**, whereas a **named volume** has an independent lifecycle. This is the single most important distinction when operating with Docker Compose.

| Operation | Container Preserved? | Named Volume Preserved? | Does Node Reuse Data with Same Node Name? |
| --- | --- | --- | --- |
| `docker compose restart rabbitmq` | Same container restarted | Yes | Usually yes |
| `docker compose stop rabbitmq` then `start` | Same container | Yes | Yes |
| `docker compose up -d --force-recreate rabbitmq` | Container replaced | Yes | **Yes**, if node name, volume, and version are compatible |
| `docker compose down` then `up -d` | Container removed and recreated | **Yes**, by default | **Yes**, if reattached to the exact same volume |
| `docker compose down -v` | Container removed | **No**; removes project volumes | **No**: data in deleted volumes is lost |
| `docker rm -f ...` when data was only in writable layer | Container removed | No volume to protect it | Data in writable layer may be lost |
| Changing `hostname` or `RABBITMQ_NODENAME`, keeping old volume | Likely a new container | Yes | **Not guaranteed**: changes node identity |
| Using a different volume with the same container name | Likely a new container | Old data stays in prior volume | Container appears as a fresh node |

**Project naming caveat:** Compose normally prefixes volumes with the project name and volume key, e.g., `rabbitmq-persistence-lab_rabbitmq_data`. Changing `name:`/project name or running Compose from another project directory can create **a brand-new volume** even though YAML still says `rabbitmq_data`. If using an external volume, actively manage its name and lifecycle.

### 5.1. Verifying the Exact Attached Volume

```bash
# Inside the lab directory containing compose.yaml:
docker compose ps
docker compose config --volumes
docker volume ls

# Inspect container mounts without printing secrets/environment:
docker inspect rmq-single --format '{{json .Mounts}}'
docker compose exec rabbitmq rabbitmq-diagnostics status
```

In real environments, verify `Mounts[].Destination` matches `/var/lib/rabbitmq` and `Mounts[].Name/Source` matches the intended volume. When using a **host directory bind mount**, verify host storage location, owner/permissions, mount propagation, and actual disk device; an empty bind mount directory can mask data that existed in the image layer.

### 5.2. Recreate Procedure Without Losing Messages

1. Confirm queue name, volume name, node name, and RabbitMQ version **before** replacing the container.
2. Use the Java publisher or Management UI to send a **persistent** message to a durable queue and wait for the publisher confirm.
3. Stop lab publishers/consumers so the message stays in the queue; record message ID and queue depth.
4. Run `docker compose down` **without `-v`**; verify the named volume still exists.
5. Run `docker compose up -d` with the **exact same** `hostname`, `RABBITMQ_NODENAME`, volume mapping, and image version.
6. Wait for broker readiness; check `rabbitmq-diagnostics status`, queues, and message count.
7. Use the Java consumer/Management UI to read the old message, verify `messageId` and body, then ACK once confirmed.

```bash
# Illustrates LAB commands; DO NOT run against production vhosts:
docker compose down            # without -v
docker volume ls               # project volume still present
docker compose up -d           # recreate container
docker compose exec rabbitmq rabbitmq-diagnostics -q ping
docker compose exec rabbitmq rabbitmqctl list_queues \
  name type durable messages_ready
```

**Never run** `docker compose down -v`, `docker volume rm`, `docker system prune --volumes`, or delete PVCs "to test cleanly" if data must be preserved. Clean up the lab only after confirming all messages are disposable; never copy destructive commands onto shared clusters.

## 6. Java Client: Sending a Confirmed Message and Checking After Recreate

The example uses `com.rabbitmq:amqp-client` (version compatible with RabbitMQ 4.4 and your JDK), Java 17+, connecting to the **localhost lab broker**. It uses the `lab_admin` account bootstrapped by Compose, whereas a real service must use **dedicated least-privilege** producer/consumer accounts.

### 6.1. Writing to a Durable Queue

**`WritePersistentMessage.java`**

```java
package example.rabbitmq.deployment;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public final class WritePersistentMessage {
    static ConnectionFactory labFactory() {
        String secret = System.getenv("RABBITMQ_LAB_PASSWORD");
        if (secret == null || secret.isBlank()) {
            throw new IllegalArgumentException(
                    "Set RABBITMQ_LAB_PASSWORD for lab");
        }
        ConnectionFactory f = new ConnectionFactory();
        f.setHost("127.0.0.1");
        f.setPort(5672);
        f.setUsername("lab_admin");
        f.setPassword(secret);
        return f;
    }

    public static void main(String[] args) throws Exception {
        try (Connection c = labFactory().newConnection("durability-writer");
             Channel ch = c.createChannel()) {

            ch.queueDeclare("lab.persist.events", true, false, false, null);
            ch.confirmSelect();

            String eventId = "durability-lab-001";
            byte[] bytes = "{\"eventId\":\"durability-lab-001\"}"
                    .getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .deliveryMode(2) // persistent
                            .contentType("application/json")
                            .messageId(eventId)
                            .build();

            // Default exchange routes to the queue matching routing key.
            ch.basicPublish("", "lab.persist.events", props, bytes);
            ch.waitForConfirmsOrDie(5_000);
            System.out.println("CONFIRMED " + eventId);
        }
    }
}
```

Because a durable queue is declared and a persistent message is broker-confirmed, the lab can test durability across a **clean shutdown and container recreate on the same volume**. **Do not extrapolate this to HA**: if the host/disk holding the volume fails permanently, a single-node queue can lose data.

### 6.2. Reading After Recreate

**`ReadAfterRecreate.java`** reuses `labFactory()` from the class above; if placed in a separate file, put both classes in the same package with matching method visibility:

```java
package example.rabbitmq.deployment;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;

public final class ReadAfterRecreate {
    public static void main(String[] args) throws Exception {
        try (Connection c = WritePersistentMessage
                    .labFactory().newConnection("durability-reader");
             Channel ch = c.createChannel()) {

            GetResponse delivery = ch.basicGet("lab.persist.events", false);
            if (delivery == null) {
                throw new IllegalStateException(
                        "Queue is empty: check volume, node name, routing");
            }

            String id = delivery.getProps().getMessageId();
            String json = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);
            if (!"durability-lab-001".equals(id)
                    || !json.contains("durability-lab-001")) {
                ch.basicNack(
                        delivery.getEnvelope().getDeliveryTag(), false, true);
                throw new IllegalStateException(
                        "Unexpected message: " + id);
            }
            ch.basicAck(delivery.getEnvelope().getDeliveryTag(), false);
            System.out.println("RETRIEVED " + id);
        }
    }
}
```

**Run the consumer once** after recreation: it will ACK and **remove the message from the queue**. Running it a second time and finding an empty queue is expected behavior, not data loss. When repeating the test, publish a new event ID before each run.

### 6.3. Distinguish Four Things When Testing Durability

| Property | Where Configured | Effect |
| --- | --- | --- |
| Container volume | Docker Compose mount | Retains data across container recreation |
| Durable queue | `queueDeclare(..., true, ...)` | Queue definition survives restart |
| Persistent message | `deliveryMode(2)` | Signals persistence per queue semantics |
| Publisher confirm | `confirmSelect()` + `waitForConfirmsOrDie()` | Publisher knows the broker accepted responsibility |

If you disable publisher confirms, the message may still sit in a network/client buffer when the application exits. If you use consumer auto-ack, the message may be deleted upon delivery before business processing completes. For a meaningful experiment, **keep all four conditions enabled**.

## 7. Volume Permissions, Secrets, and the Erlang Cookie

### 7.1. Filesystem Permissions

The RabbitMQ container process must have permission to read/write/create files in `/var/lib/rabbitmq`. Docker named volumes managed by the official image are typically simpler than host directory bind mounts. With bind mounts, host UID/GID, Linux user namespaces/rootless Docker, SELinux/AppArmor, NFS permissions, and storage drivers can stop the broker from starting.

**Never run `chmod -R 777` to fix errors**: that exposes the data directory—including the secret cookie and message payloads—to every user. Instead, check the UID/GID running the broker, configure mount ownership properly, and grant only required permissions. For NFS/network filesystems, verify locking/latency support and RabbitMQ guidance; never use a shared RWX volume for multiple nodes writing to the same data directory.

### 7.2. What Is the Cookie Used For?

The **Erlang cookie** is a shared secret used by RabbitMQ nodes and CLI tools to authenticate over Erlang distribution. Inside a cluster, **every node needs the same cookie**, while **each node has its own data directory**.

```text
Cluster A:
  rabbit@rmq1 -> /var/lib/rabbitmq (volume rmq1_data) -> cookie K
  rabbit@rmq2 -> /var/lib/rabbitmq (volume rmq2_data) -> cookie K
  rabbit@rmq3 -> /var/lib/rabbitmq (volume rmq3_data) -> cookie K

Forbidden:
  rabbit@rmq1 and rabbit@rmq2 -> same volume/data directory
```

The official Docker image can read `RABBITMQ_ERLANG_COOKIE` to create the cookie file at bootstrap. Treat the cookie like a **cluster internal login secret**—never print it to logs, Git, commits, or tickets. On Unix, the cookie file should be owner-readable/writable only (usually `0600`).

**The cookie does not replace AMQP usernames/passwords or mTLS.** It authenticates nodes/CLIs on Erlang distribution, not Java Clients publishing/consuming. Conversely, an admin AMQP user **cannot** be used as a cookie to join a node to a cluster.

### 7.3. Environment Variables and Bootstrap Credentials

`RABBITMQ_DEFAULT_USER`/`RABBITMQ_DEFAULT_PASS` apply when a **node initializes a brand-new database**. Do not expect editing the password in Compose and restarting a container against an existing volume to **rotate user passwords on a node with existing data**. For an existing database, use RabbitMQ user management/API/secret rotation procedures and verify vhost permissions and producer/consumer connections afterward.

Production should separate:

- **Erlang cookie**: secret shared between cluster nodes/CLI.
- **AMQP application credentials**: dedicated accounts per service with minimal `configure/write/read` permissions.
- **Management credentials**: for operators, never embedded in source code.
- **TLS/mTLS certificates**: protecting AMQP/inter-node/Management per listener and trust policy.
- **Backup encryption keys**: managed outside production volumes and recoverable.

`RABBITMQ_DEFAULT_PASS` and `RABBITMQ_ERLANG_COOKIE` appear as environment variables in lab examples for simplicity, **not as a standard production pattern**. With container orchestration, use Secrets/External Secrets, RBAC, rotation workflows, and audit where secrets could leak via specs, inspect, logs, or snapshots.

## 8. Docker Compose: Three-Node Cluster, **Three Independent Volumes**

One persistent volume keeps **one node's** data across container replacement. To tolerate losing **one node** using quorum queues, you need a multi-node cluster with **member replication**; you cannot simply mount the same volume into three containers.

The lab example creates three containers with fixed hostnames and Erlang node names, each mounting its **own volume**. The containers share a Docker Compose network and reach hostnames via service DNS. **Only after running the join commands** in the next section do they form **one RabbitMQ cluster**; starting three similar containers **does not automatically create a cluster**.

```yaml
name: rabbitmq-three-node-lab

services:
  rmq1:
    image: rabbitmq:4.4.1-management
    hostname: rmq1
    environment:
      RABBITMQ_NODENAME: rabbit@rmq1
      RABBITMQ_ERLANG_COOKIE: "${RABBITMQ_LAB_COOKIE:?set lab cluster cookie}"
      RABBITMQ_DEFAULT_USER: lab_admin
      RABBITMQ_DEFAULT_PASS: "${RABBITMQ_LAB_PASSWORD:?set lab password}"
    volumes:
      - rmq1_data:/var/lib/rabbitmq
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    stop_grace_period: 120s

  rmq2:
    image: rabbitmq:4.4.1-management
    hostname: rmq2
    environment:
      RABBITMQ_NODENAME: rabbit@rmq2
      RABBITMQ_ERLANG_COOKIE: "${RABBITMQ_LAB_COOKIE:?set lab cluster cookie}"
      RABBITMQ_DEFAULT_USER: lab_admin
      RABBITMQ_DEFAULT_PASS: "${RABBITMQ_LAB_PASSWORD:?set lab password}"
    volumes:
      - rmq2_data:/var/lib/rabbitmq
    stop_grace_period: 120s

  rmq3:
    image: rabbitmq:4.4.1-management
    hostname: rmq3
    environment:
      RABBITMQ_NODENAME: rabbit@rmq3
      RABBITMQ_ERLANG_COOKIE: "${RABBITMQ_LAB_COOKIE:?set lab cluster cookie}"
      RABBITMQ_DEFAULT_USER: lab_admin
      RABBITMQ_DEFAULT_PASS: "${RABBITMQ_LAB_PASSWORD:?set lab password}"
    volumes:
      - rmq3_data:/var/lib/rabbitmq
    stop_grace_period: 120s

volumes:
  rmq1_data:
  rmq2_data:
  rmq3_data:
```

**Environment limitation note:** Three containers on **one Docker host** have three separate data directories yet still **share the host, power, Docker daemon, and storage backend**. If that host fails, all three nodes can go down together; this setup is only for a **cluster formation and failover process lab** and does not prove resilience against a rack/AZ outage. Production requires truly separate hosts/AZs.

### 8.1. Bootstrapping with Lab Cookie and Password

```bash
# Generate two independent random values via a secret manager or
# approved random generator; do not reuse fixed examples.
export RABBITMQ_LAB_COOKIE='INSERT_RANDOM_ALPHANUMERIC_LAB_COOKIE'
export RABBITMQ_LAB_PASSWORD='INSERT_RANDOM_LAB_PASSWORD'

docker compose up -d
docker compose ps

# Verify each node starts:
docker compose exec rmq1 rabbitmq-diagnostics -q ping
docker compose exec rmq2 rabbitmq-diagnostics -q ping
docker compose exec rmq3 rabbitmq-diagnostics -q ping
```

Replace the placeholders with real lab secrets before running. Once bootstrapped and the cookie file exists inside the volume, **do not arbitrarily change `RABBITMQ_LAB_COOKIE`** on recreate; maintain the exact same secret. Changing the cookie while deleting volumes or resetting nodes simultaneously can prevent the cluster from reconnecting to existing data.

**Terminal security:** The `export` commands illustrate the mechanism. Never type production secrets into shell history, never expose `docker compose config` in public logs, and never print cookies for debugging. Production uses Secrets/secure vaults and controlled injection.

### 8.2. Joining Two **Fresh Nodes Containing No Business Data**

RabbitMQ 4.4 supports `rabbitmqctl join_cluster` while a node is running; starting from RabbitMQ 4.1, manual `stop_app` + `reset` before joining is no longer required. **Joining prepares/resets the joining node and discards its local data**, so **only run this on fresh/empty `rmq2`/`rmq3`**, never as a casual fix for an old node holding messages.

```bash
# Only on a brand-new LAB cluster before publishing data to rmq2/rmq3:
docker compose exec rmq2 rabbitmqctl join_cluster rabbit@rmq1
docker compose exec rmq3 rabbitmqctl join_cluster rabbit@rmq1

# Verify all three nodes belong to the SAME cluster:
docker compose exec rmq1 rabbitmqctl cluster_status
docker compose exec rmq2 rabbitmqctl cluster_status
docker compose exec rmq3 rabbitmqctl cluster_status
```

If `join_cluster` fails, **do not** blindly run `reset`/`force_reset`: check hostname DNS, Erlang cookie, internal ports 4369/25672, firewalls, feature compatibility, and broker logs. Official production documentation recommends **automated peer discovery**, not manual join commands on every rollout. <https://www.rabbitmq.com/docs/clustering>

### 8.3. Verify Nodes Do Not Share One Volume

```bash
docker compose exec rmq1 rabbitmq-diagnostics status
docker compose exec rmq2 rabbitmq-diagnostics status
docker compose exec rmq3 rabbitmq-diagnostics status

# Compare the three mounts; Source/Name MUST differ:
docker inspect rabbitmq-three-node-lab-rmq1-1 --format '{{json .Mounts}}'
docker inspect rabbitmq-three-node-lab-rmq2-1 --format '{{json .Mounts}}'
docker inspect rabbitmq-three-node-lab-rmq3-1 --format '{{json .Mounts}}'
```

Container names like `...-rmq1-1` are **typical Compose-generated names** and may differ across project names or Compose versions. Run `docker compose ps -q rmq1` or `docker compose ps` to get actual container IDs rather than assuming names. The goal is three distinct mounted volumes and three distinct Erlang nodenames.

### 8.4. Testing a Quorum Queue in the Lab Cluster

Use the Java Client to declare a quorum queue:

```java
import java.util.Map;

channel.queueDeclare(
    "lab.cluster.orders",
    true, false, false,
    Map.of(
        "x-queue-type", "quorum",
        "x-quorum-initial-group-size", 3));
```

Check members with:

```bash
docker compose exec rmq1 rabbitmq-queues \
  quorum_status --vhost / lab.cluster.orders
```

With three members on three distinct nodes, a quorum queue can keep operating when **one node is lost** (retaining a 2/3 majority), provided the remaining network and data are healthy and applications implement reconnect and publisher confirms. A single-copy classic queue is **not** replicated across the cluster merely because three nodes exist.

**Never pick a shared volume to "access messages on all three nodes".** Quorum queues replicate via Raft over the **network to each node's dedicated disk**, not a shared filesystem. Every node needs DNS reachability to the others, **never a shared data directory**.

## 9. Erlang Node Names, DNS, and Cookies in Containerized Clusters

In RabbitMQ, node names typically have the form:

```text
RABBITMQ_NODENAME = rabbit@rmq1
         prefix       hostname
```

The node name must be **unique** in the cluster and its hostname part must resolve properly from other nodes. A name like `rabbit@rmq1` is not automatically a client endpoint usable from a laptop: it is the Erlang node name on the **cluster's internal network**.

### 9.1. Shortnames and Longnames

| Setting | Example | Notes |
| --- | --- | --- |
| Shortnames (default) | `rabbit@rmq1` | Short hostname, suitable for Docker Compose labs |
| Longnames | `rabbit@rmq1.messaging.svc.cluster.local` | Requires `RABBITMQ_USE_LONGNAME=true` and consistent FQDN DNS |
| Mismatched | Node uses FQDN, CLI runs shortname | Can cause `nodedown` errors/CLI failing to connect |

Do not switch shortnames to longnames **directly over an existing volume** as if it were merely a display tweak. That **changes node identity**, impacting data recovery and cluster membership. RabbitMQ documentation does not treat switching short↔longnames as a simple restart operation.

### 9.2. Ports to Keep in Mind

| Port (Default) | Purpose | Expose to Public Internet? |
| ---: | --- | --- |
| `5672` | Plaintext AMQP 0-9-1 client | No; lab can bind localhost |
| `5671` | TLS AMQP client when configured | No; restrict network to apps |
| `15672` | Management UI/API (HTTP if enabled) | **No**; authorized admins only |
| `4369` | Erlang Port Mapper Daemon (EPMD) | No; cluster nodes/CLI only |
| `25672` | Default Erlang distribution/inter-node traffic | No; cluster nodes only |
| `15692` | Prometheus exporter when plugin enabled | No; monitoring only |

On a Docker Compose bridge network, containers in the same project generally see each other via service names and communicate inter-node internally without publishing all ports to the host. Across multiple hosts, open the required internal paths and configure TLS/Erlang distribution, firewalls, and DNS per your actual network.

### 9.3. Diagnosing Name Resolution and Cookies

```bash
# On rmq1, test internal resolution of hostname rmq2:
docker compose exec rmq1 rabbitmq-diagnostics \
  resolve_hostname rmq2

# Inspect cookie FILE metadata WITHOUT printing the cookie value:
docker compose exec rmq1 rabbitmq-diagnostics \
  erlang_cookie_sources

# View cluster nodes and network partitions:
docker compose exec rmq1 rabbitmqctl cluster_status
```

If cookies differ, CLI or cluster join can fail even when the TCP port is open. If hostnames fail to resolve, nodes cannot communicate despite sharing the same cookie. **Separate three fault layers: DNS/TCP, Erlang cookie authentication, and RabbitMQ cluster membership.**

### 9.4. Peer Discovery: Brand-New Node vs. Returning Node

A **new blank node** with an uninitialized data directory can use a peer discovery backend (config-file, DNS, Kubernetes plugin, Consul, etc.) to locate and join the cluster. An **existing cluster member** that already has a database/cluster membership on its volume normally uses recorded peer metadata to rejoin; it does not rerun fresh peer discovery like a brand-new node by default.

This is why deleting a PVC to "start clean and rediscover" is a terrible way to fix cluster errors: deleting the PVC turns an existing node into a blank one, potentially destroying quorum member data and creating a **conflict between old cluster membership and the new node**. Before handling a missing node, determine whether it is a **temporary outage** or a **permanent replacement**.

RabbitMQ 4.1+ peer discovery docs also specify that on Kubernetes, the Pod with the lowest ordinal is typically chosen as the seed during **initial cluster formation**, yet that does not make Pod-0 a permanent single "master". Once the cluster forms, all nodes are peers; quorum queues have **independent leaders per queue**. <https://www.rabbitmq.com/docs/cluster-formation>

## 10. Kubernetes: Why Use the RabbitMQ Cluster Operator?

Creating a `Deployment replicas: 3` for RabbitMQ **is not enough**. Deployment Pod names do not guarantee stable identity like a StatefulSet; multiple replicas could attach the wrong PVCs or fail to form a cluster. RabbitMQ requires coordinated management of **node names, data volumes, Erlang cookie, hostname resolution, peer discovery, and maintenance ordering**.

The RabbitMQ **Cluster Operator** is the recommended deployment approach on Kubernetes. It creates and manages the necessary resources (StatefulSet, Services, Secrets/ConfigMaps, and PVCs) from a `RabbitmqCluster` custom resource, and handles cluster formation and Pod lifecycle.

### 10.1. Example `RabbitmqCluster` CRD with Persistence

Assume namespace `messaging` exists, a compatible RabbitMQ Cluster Operator is installed, and the Kubernetes cluster has a real StorageClass `fast-zonal`. Illustrative `rabbitmqcluster.yaml`:

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: RabbitmqCluster
metadata:
  name: orders-rmq
  namespace: messaging
spec:
  replicas: 3
  image: rabbitmq:4.4.1-management
  persistence:
    storageClassName: fast-zonal
    storage: 100Gi
  resources:
    requests:
      cpu: "1000m"
      memory: 2Gi
    limits:
      cpu: "2000m"
      memory: 4Gi
```

**This is a syntax example**, not a universal production resource recommendation. Choose images from the **Operator version's** compatibility matrix and pin an approved digest. `fast-zonal` is a **dummy StorageClass name**; replace it with an existing one and verify zone/volume binding. `100Gi`, `2Gi`, `4Gi` are illustrative and must be calculated from rate/payload/backlog/quorum replication/alarms and real workload.

Per Operator documentation, `spec.persistence.storageClassName` is optional if Kubernetes already has a default StorageClass; when **no default exists**, it must be specified explicitly so PVCs can provision. `spec.persistence.storage` defaults to `10Gi`, **which has no basis for production** without sizing calculations. `storage: 0` is supported for **non-persistent test environments**; never apply it to a broker holding data that must survive restarts.

### 10.2. Deploying and Inspecting Objects

```bash
# Run only on a LAB Kubernetes cluster with Cluster Operator installed.
kubectl apply -f rabbitmqcluster.yaml

kubectl get rabbitmqclusters -n messaging
kubectl describe rabbitmqcluster orders-rmq -n messaging
kubectl get pods -n messaging -o wide
kubectl get statefulsets -n messaging
kubectl get pvc -n messaging
kubectl get pv
kubectl get services -n messaging
```

**Post-deploy checklist:**

1. Are there **three RabbitMQ Pods** and is each Pod ready?
2. Are there **three separate PVCs** in `Bound` state? Are StorageClass and zones correct?
3. Did StatefulSet/Operator assign stable Pod names and proper peer discovery?
4. Does `rabbitmqctl cluster_status` inside a Pod show three **distinct RabbitMQ node names** in the same cluster?
5. Does a 3-member quorum queue actually have **members on all three nodes**?
6. Are NetworkPolicies correct for AMQP, Erlang distribution, DNS, and monitoring?
7. Does the cluster have a PodDisruptionBudget/rolling orchestration preventing **too many Pods from being voluntarily evicted at once**?

If Pods stay `Pending`, first inspect `kubectl describe pod` and PVC events, scheduler reasons, StorageClass, CPU/memory requests, and zone topology. Never delete PVCs to "force a Pod back up" without knowing where the data lives.

### 10.3. Do Not Override Operator-Managed Configuration

The Cluster Operator usually manages container entrypoints, nodenames, cookies, peer discovery, Service DNS, and lifecycle settings. **Do not inject `RABBITMQ_NODENAME` or arbitrarily mount `/var/lib/rabbitmq`** into the Operator's Pod template without explicit version-specific guidance. Extra settings should go through **supported CRD fields** rather than editing the StatefulSet directly only to have reconciliation overwrite them.

Image/version upgrades can involve on-disk metadata format changes, feature flags, and Erlang/OTP dependencies. Follow official Operator and RabbitMQ upgrade procedures rather than changing `spec.image` to an arbitrary version while the cluster is degraded.

## 11. How StatefulSet, Headless Service, and PVCs Create Stable Identity

Even when delegating management to the Cluster Operator, engineers must understand these Kubernetes concepts because they explain most recovery incidents.

```mermaid
flowchart TB
    subgraph K8S["Kubernetes namespace: messaging"]
      HS["Headless Service<br/>DNS per Pod"]
      STS["StatefulSet / Operator<br/>desired replicas = 3"]
      P0["Pod ordinal 0<br/>node rabbit@...-0"]
      P1["Pod ordinal 1<br/>node rabbit@...-1"]
      P2["Pod ordinal 2<br/>node rabbit@...-2"]
      V0[("PVC data-0<br/>dedicated PV")]
      V1[("PVC data-1<br/>dedicated PV")]
      V2[("PVC data-2<br/>dedicated PV")]
    end
    STS --> P0 & P1 & P2
    HS -. "stable Pod DNS" .-> P0 & P1 & P2
    P0 --> V0
    P1 --> V1
    P2 --> V2
```

### 11.1. Stable Pod Name Does Not Mean Static Pod UID/IP

StatefulSets assign stable Pod ordinals (e.g., `rmq-0`, `rmq-1`, `rmq-2`). When `rmq-1` is replaced, **Pod UID and IP typically change**, yet the name/ordinal and headless Service DNS record are reused. This lets the RabbitMQ node return with the same nodename and the same PVC.

**Hypothetical** FQDN example:

```text
rmq-1.rmq-headless.messaging.svc.cluster.local
```

If using FQDNs as Erlang nodenames, `RABBITMQ_USE_LONGNAME=true` must be configured consistently on both broker and CLI tools. **The actual headless Service name is generated by the Operator/manifest**; run `kubectl get svc` rather than copying an example FQDN and assuming it exists.

### 11.2. PVC vs. PV vs. Container Filesystem

| Object | Role | When Pod Is Replaced |
| --- | --- | --- |
| Pod/container writable layer | Temporary container data | May disappear |
| `volumeMounts` to PVC | Container access path to data | Remounted if PVC remains |
| PVC | Storage claim tied to Pod/node identity | Usually persists independently of Pod |
| PV | Actual provisioned volume | Depends on StorageClass/reclaim/retention policy |
| StorageClass | Provisioning method and topology/zone constraints | Affects Pod scheduling and mountability |
| VolumeSnapshot/backup | Controlled recovery copy | Useful only if consistent and restorable |

**Do not assume "deleting a StatefulSet keeps PVCs" in every configuration**: Kubernetes `persistentVolumeClaimRetentionPolicy`, StorageClass reclamation, and Operator lifecycle settings may keep or delete PVCs on scale/delete. Before destructive actions, check effective policies and take backups per procedure.

### 11.3. One Volume per RabbitMQ Node — Never Share RWX Data

Each RabbitMQ node needs its **own data directory**. Multiple Pods sharing one ReadWriteMany directory to "share queues" is a broken design that risks data/cluster corruption and creates a single point of failure. Quorum queues share data via the **Raft protocol among member replicas**, not by writing to the same directory.

With zonal block volumes, a Pod cannot remount the same PVC in a different AZ while its home AZ is down. Availability during an AZ outage therefore relies on **replicas already residing in the surviving AZs**, not on expecting Kubernetes to move a PV out of a failed AZ.

### 11.4. Scheduling Across Nodes/Racks/AZs

If single-host or AZ failure tolerance is required:

- Use scheduling/anti-affinity so RabbitMQ Pods do not land on the same physical host.
- Use topology spread on `topology.kubernetes.io/zone` to spread Pods across real AZs if infrastructure permits.
- Verify the StorageClass provisions PVCs in AZs compatible with Pod scheduling; consider `WaitForFirstConsumer` when supported by the cloud provisioner.
- Inspect actual quorum queue **member placement**; Pods may be spread across AZs while a quorum queue still places multiple members in the same AZ if placement is not zone-aware.
- In RabbitMQ 4.4, **node tags** and `quorum_queue.member_placement_tag`/policy `member-placement-tag` can enable AZ-aware quorum member placement, provided CRD/Operator support and node zone tags are verified.

Never treat three container Pods on one Docker host as an AZ-resilient cluster. Documentation must distinguish **logical topology** from **physical failure domains**.

## 12. When a Cluster Pod/Node Restarts: What Recovers from Where?

```mermaid
flowchart TD
    RESTART["RabbitMQ container/Pod restart"] --> DISK{"Old PVC/volume intact<br/>and mounted properly?"}
    DISK -->|"No"| NEW["Blank node / node-local state lost"]
    DISK -->|"Yes"| NAME{"Node name<br/>matches old name?"}
    NAME -->|"No"| WRONG["Identity mismatch<br/>may create new DB / fail rejoin"]
    NAME -->|"Yes"| COOKIE{"Cookie, image version,<br/>permissions valid?"}
    COOKIE -->|"No"| ERROR["Startup / CLI / cluster join fails"]
    COOKIE -->|"Yes"| PEER{"Can contact cluster peers?"}
    PEER -->|"Yes"| RECOVER["Rejoin existing cluster<br/>replay/catch-up replication"]
    PEER -->|"No"| WAIT["Wait/retry peer connectivity<br/>do not rush reset/delete PVC"]
```

### 12.1. Data Exists, Yet the Pod Won't Run?

A PV with data **does not guarantee the broker starts**: volume permissions might be wrong, disk corrupted, image incompatible, node name altered, cookie mismatched, DNS/ports blocked, or cluster peers down. Kubernetes `Running` status also **does not prove quorum queues have quorum**.

Inspection steps:

```bash
kubectl get pods,pvc -n messaging -o wide
kubectl describe pod POD_NAME -n messaging
kubectl logs POD_NAME -n messaging
kubectl get events -n messaging --sort-by=.metadata.creationTimestamp
```

Once the Pod runs well enough for RabbitMQ CLI:

```bash
kubectl exec -n messaging POD_NAME -- rabbitmq-diagnostics status
kubectl exec -n messaging POD_NAME -- rabbitmqctl cluster_status
```

Replace `POD_NAME` with the actual name. Never run `kubectl delete pvc` or `rabbitmqctl reset` to fix a permission/hostname error before evaluating **what message/cluster data is still recoverable**.

### 12.2. Quorum Queues and Failure Budget

| Quorum Queue Members | Majority Required | Maximum Tolerable Loss |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

A cluster with three RabbitMQ Pods **does not mean every queue has three members**. Quorum queue group size is a **per-queue** setting and must be checked via `rabbitmq-queues quorum_status`. When one member goes down, the broker can continue if the remaining two are healthy; when two members go down, a three-member queue **loses majority**.

Quorum queues retain committed messages on the other members and replay/catch up when the old member returns. However, **adding a blank container** does not automatically add a new member or replace a lost queue member. Monitor membership and use member management/reconciliation procedures per RabbitMQ version and runbook.

### 12.3. Classic Queues and Single-Node Durability

RabbitMQ 4.x classic queues do not have legacy classic mirrored queues. A classic queue on node A can persist on volume A, yet **it has no automatic copy on B/C**. A cluster with three nodes and three PVCs can still lose **classic queue messages** if node A/volume A fails permanently.

Depending on requirements:

- Durable queue accepting **single-node failure data risk**: a classic queue may fit.
- Queue needing **node-failure tolerance**: consider a quorum queue with independent member placement and publisher confirms.
- Large logs/stream replay: consider RabbitMQ Streams with suitable replication/retention rather than misusing classic/quorum queues as streams.

For every queue type, volume persistence **never creates backups** or guarantees infinite retention. Quorum replication also does not protect against accidental queue deletion, abused admin rights, or apps publishing with wrong routing keys.

## 13. Startup, Readiness, Liveness, and Graceful Shutdown

A container having a running process does not mean RabbitMQ is ready for messages. Booting from a volume with large backlog/queue metadata takes time; waiting on peers or quorum elections can also keep AMQP clients unable to operate.

### 13.1. Distinguishing Health Checks

| Check Level | Command or Test | What It Confirms | What It Does Not Prove |
| --- | --- | --- | --- |
| Process/Erlang VM | `rabbitmq-diagnostics -q ping` | Erlang runtime/CLI responds | Queue has quorum, AMQP usable |
| RabbitMQ application | `rabbitmq-diagnostics -q check_running` | RabbitMQ app is running, not stopped/paused | Zero resource alarms |
| Local alarms | `rabbitmq-diagnostics -q check_local_alarms` | Node has no local memory/disk alarm | All cluster peers/queues are healthy |
| Node TCP listener | `rabbitmq-diagnostics listeners` | Listener port is open | Credentials and routing work |
| Cluster view | `rabbitmqctl cluster_status` | Running nodes/peers and partitions from this node's view | Every individual queue has majority |
| Quorum queue | `rabbitmq-queues quorum_status --vhost ... ...` | Leader/members of one specific queue | Application processed messages |
| End-to-end synthetic publish | Java publisher confirm + consumer check | Test business path receives/runs | Does not guarantee all real events succeeded |

### 13.2. Liveness Should Be **Lightweight** to Avoid Restart Loops

In Kubernetes, liveness restarts a container when it cannot recover on its own. If liveness uses overly strict checks, a node experiencing a memory/disk alarm or waiting on a cluster peer may get restarted repeatedly, **making quorum issues worse**.

Design guidance:

- **Startup probe:** give the broker enough time to boot from PVC, recover schema, and wait for peers when needed.
- **Liveness:** check that the VM/process responds with generous timeouts/thresholds; never kill the process immediately because a queue temporarily lacks quorum.
- **Readiness:** check that the RabbitMQ app is running and ready to serve; optionally check local alarms/AMQP port connectivity depending on traffic policy.
- **Cluster/queue availability:** use independent monitoring and alerts; do not turn every cluster warning into a **per-node** liveness failure.

RabbitMQ recommends progressively scoped health checks; heavy checks cause false positives under load. Do not use the legacy `rabbitmq-diagnostics node_health_check` command as a primary health check: documentation treats it as deprecated and potentially a no-op.

### 13.3. Graceful Shutdown

When a container receives SIGTERM, the broker needs time to close connections/channels, finish in-flight work where possible, update cluster state, and stop the Erlang runtime. If `terminationGracePeriodSeconds` or Compose `stop_grace_period` is too short, the runtime can receive SIGKILL before shutting down cleanly.

**Kubernetes example:** `terminationGracePeriodSeconds: 120` is only a lab value; large data/replication and heavy I/O require tuned observation-based budgets. It also does not mean all queues drain within 120 seconds.

When maintaining a clustered RabbitMQ node, check:

```bash
# On the node to be stopped: returns non-zero if the node is
# quorum-critical for any queue/stream or component needing majority.
rabbitmq-diagnostics check_if_node_is_quorum_critical

# If using official upgrade tooling and runbooks:
rabbitmq-upgrade await_online_quorum_plus_one
```

`check_if_node_is_quorum_critical` is only a pre-maintenance check, not runtime monitoring: failures can occur after the check runs. The Kubernetes Operator typically integrates `await_online_quorum_plus_one` into its preStop hook; **do not replace that hook without understanding the built-in mechanism**.

### 13.4. Java/Spring AMQP Clients Must Know How to Reconnect

Even when a quorum queue retains 2/3, applications connected directly to the stopped node see TCP connections close and channels fail. Java Client supports automatic connection/topology recovery; Spring AMQP's `CachingConnectionFactory` and listener containers manage connection recovery per configuration.

However, **pending publisher confirms** at disconnect become **UNKNOWN**. Never assume the message is definitely lost and discard the event ID; retry with an idempotent consumer/outbox. Unacked consumer deliveries may be redelivered when the channel closes, so handlers must prevent duplicate processing.

## 14. Rolling Upgrades Without Breaking Volumes or Quorum

In Docker/Kubernetes, upgrading versions looks like **swapping a container image**, yet RabbitMQ also updates disk schemas, feature flags, and inter-node compatibility. Pulling and replacing images across all production nodes at once **is not** a safe rolling upgrade procedure.

### 14.1. Pre-Upgrade Checklist

1. Verify a **supported upgrade path** from source to target RabbitMQ version; check release notes, feature flags, and Erlang/OTP compatibility. For instance, RabbitMQ 4.1.x cannot be assumed to roll directly to 4.4.x; current docs require following supported upgrade paths.
2. Verify image digest, storage format, plugins, and that no config keys were removed.
3. Export definitions and prepare a **backup/recovery plan** suited to your queue types; rehearse restores.
4. Verify all nodes are healthy with zero disk/memory alarms, partitions, or quorum queues missing members/quorum.
5. Verify **client reconnect/publisher confirm retries** were tested in staging.
6. Define maintenance window, on-call coverage, rollback boundaries, and SLO/RTO/RPO.
7. Run `check_if_node_is_quorum_critical` precheck for each node before stopping it.

### 14.2. General Rolling Procedure

```mermaid
flowchart TD
    BASE["All cluster members healthy"] --> SAFE{"Node N not quorum-critical?"}
    SAFE -->|"No"| STOP["Halt rollout, recover member/cluster"]
    SAFE -->|"Yes"| DRAIN["Quorum-safe drain / stop N"]
    DRAIN --> RECREATE["Recreate N with approved image<br/>keep nodename + PVC/volume N"]
    RECREATE --> READY{"N restarted, rejoined,<br/>members caught up?"}
    READY -->|"No"| HOLD["Do not advance to next node<br/>investigate/recover"]
    READY -->|"Yes"| CHECK["Verify confirms, alarms,<br/>queue health, app traffic"]
    CHECK --> NEXT{"More nodes to upgrade?"}
    NEXT -->|"Yes"| SAFE
    NEXT -->|"No"| DONE["Post-upgrade checks & leader balancing"]
```

**Never stop two nodes of a three-member quorum concurrently** if service availability must continue during the upgrade. Replace one node, wait for member sync and SLO confirmation, then proceed to the next node. If your cluster has queues with varying member sets, prechecks must cover the **actual queues hosted on that node**.

### 14.3. Quorum Queue Leaders and Post-Rollout Load

Stopping a node shifts leaders to other members; surviving nodes bear extra confirm/disk/network load. When the node returns, replication catch-up adds disk/network traffic. Once all members are healthy, leaders can be rebalanced using version-supported tools, though **leader rebalancing does not change AZ member placement**.

Monitor:

- Published/confirmed rates, p95/p99 publisher confirm latency.
- Consumer deliveries/acks, redelivery rate, and DLQ.
- Quorum queue leader/member state, replication catch-up.
- Disk free space, filesystem latency, memory/CPU, inter-node network.
- Connection recovery errors and in-flight `UNKNOWN` publisher confirms.

### 14.4. Do Not Assume Image Rollback Is Always Safe

RabbitMQ can upgrade on-disk metadata and feature flags after an upgrade. **Downgrading by reverting the image tag** may be unsupported even when the volume is intact. If an upgrade fails, follow RabbitMQ's supported rollback/recovery path or restore a compatible backup; never force an older RabbitMQ version onto a newly upgraded data format.

**Stop condition:** If a node fails to rejoin, a quorum-critical precheck fails, a disk alarm appears, or publisher confirm failures spike abnormally, **halt the rolling rollout**. Never push forward just because Kubernetes shows 2/3 Pods `Running` without checking queue majority and business flows.

## 15. Backup, Restore, and Disaster Recovery: Persistence Is Not Backup

A named volume survives container recreation, yet it is still lost if the host disk dies, data corrupts, a cloud volume is deleted, an admin deletes a queue, or someone runs `down -v` by mistake. Therefore separate:

1. **Replicated high availability** for temporary node failures: quorum queues/streams across nodes.
2. **Backup/restore** for data loss/human error or point-in-time recovery.
3. **Disaster recovery** for AZ/region/shared-dependency outages with defined RPO/RTO.

### 15.1. Definitions Backup vs. Message Backup

**Definitions** include vhosts, users, permissions, exchanges, queues, bindings, policies, and many runtime parameters. Exporting definitions **does not include queue message payloads**.

Lab broker example:

```bash
# Generate definitions JSON inside the running RabbitMQ container.
docker compose exec rabbitmq \
  rabbitmqctl export_definitions /tmp/lab-definitions.json

# Copy out to a backup management directory on the LAB host.
docker compose cp rabbitmq:/tmp/lab-definitions.json ./lab-definitions.json
```

This example assumes a single-node Compose service named `rabbitmq`; in the three-node Compose lab use `rmq1`/`rmq2`/`rmq3` as appropriate. Definitions files can contain **password hashes and sensitive config**, requiring encryption/access control/retention; never push them casually to Git or public artifact stores.

To import definitions into a **prepared recovery environment**, RabbitMQ supports `rabbitmqctl import_definitions /path/to/file.json` or the Management HTTP API. Never import into a live production cluster without a plan for resource conflicts/permissions; importing definitions does not recreate message payloads.

### 15.2. Message Store Backups Need a Consistent State

To back up a **node data directory** (including messages), RabbitMQ documentation recommends **stopping the node** before copying manually; copying a live directory while queues are actively writing can yield an inconsistent snapshot. For replicated queues, you need a **cluster-consistent backup plan** rather than snapping each node at random times and stitching them together.

**No copy command run against a live Docker volume automatically produces a consistent backup.** Crash-consistent snapshots, coordinated quiescence, storage-level snapshots, or disaster recovery tools must be evaluated per queue type and supported restore method.

### 15.3. When Restoring a Node from Backup

All of the following must align simultaneously:

| Condition | Why Required |
| --- | --- |
| Node name matches original backed-up node | Metadata and node data dir are keyed by node name |
| Compatible RabbitMQ/Erlang version | Not every on-disk format is readable by older versions |
| Definitions + message backups consistent | Message store missing definitions may fail to load properly |
| Erlang cookie accessible, matching cluster context | CLI/peer authentication at startup |
| Correct storage permissions | Broker can read/write Mnesia/message store |
| Cluster membership/quorum recovery plan | Avoids forming a split cluster contradicting old metadata |
| Hostname/DNS routing working | Node peers can find one another |

When restoring from a data backup, RabbitMQ recommends using the **exact old node name**. For quorum queues and streams, **node renaming is unsupported** during restore. This is a major difference from stateless services where Pod/container names can change freely.

### 15.4. Verify Restores with Data, Not Just `Pod Running`

Rehearse restores in an isolated test environment:

1. Confirm the Pod/container starts with the expected node name and mounted backup volume.
2. Check definitions: exchanges, queues, bindings, users/vhosts/permissions.
3. Check queue messages contain the saved **`eventId`s** within RPO.
4. Publish new messages with confirms, consume with manual ack, and observe redelivery.
5. Verify quorum queue leaders/member health if restoring a cluster.
6. Measure restore duration and time until applications resume serving—that is your observed RTO.

**Never use real sensitive data** in exercises; use non-PII event fixtures. Never consider a backup "good" just because a file exists if you have never run a restore drill.

## 16. Monitoring Specific to Containers and Persistent Storage

To catch changed node identities, mis-mounted PVCs, full disks, or lost quorum early, dashboards must combine RabbitMQ, Kubernetes/Docker, and storage metrics.

| Metric Group | What to Track | Abnormal Signal |
| --- | --- | --- |
| Node identity | Unexpected changes to node names and cluster membership | Old node disappears, a new `rabbit@random-host` appears |
| Container/Pod | Restart count, `OOMKilled`, exit codes, `Pending`/`CrashLoopBackOff` | Repeated restarts or unready node |
| Volume/PVC | Claim/PV binding, mount errors, available inodes/bytes, disk latency | PVC `Pending`/`Lost`, disk alarm, permission denied |
| RabbitMQ data | Queue names/types, ready/unacked counts, queue depth | Old queues empty/missing after recreate, rising backlog |
| Cluster | Running nodes, partitions, quorum/stream members | A queue loses majority even though Pods are `Running` |
| Broker resources | Memory/disk alarms, CPU, network, file descriptors | Publishers blocked, rising confirm latency |
| Publish | Publisher confirms, returns/NACKs, timeouts/`UNKNOWN`, p99 | Uncertain message states or misrouting |
| Consume | Ack/redelivery/DLQ/handler errors | Consumers disconnected, duplicate processing |
| Secrets | Cookie/cert expiry, access failures | CLI reports cookie mismatch, AMQP TLS fails |
| Upgrade | Version skew, feature flags, rolling progress | Node fails to join, leader churn, pending catch-up |

### 16.1. Quick Inspection Commands

```bash
# Inside a RabbitMQ node:
rabbitmqctl cluster_status
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
rabbitmqctl list_queues -p / name type messages_ready messages_unacknowledged

# Container host (Docker lab):
docker compose ps
docker compose logs --tail=100 rabbitmq
docker volume ls

# Kubernetes:
kubectl get pods,pvc -n messaging -o wide
kubectl get events -n messaging --sort-by=.metadata.creationTimestamp
```

Never place raw Erlang cookies, passwords, full environments, or message bodies into public dashboards/logs. In Prometheus, restrict dynamic labels (container ID, Pod UID, eventId) to prevent unbounded time-series cardinality; controlled node, cluster, and queue names make safe labels when bounded.

## 17. Troubleshooting: Volume Intact, Yet RabbitMQ Sees No Data

When a container is recreated and the Management UI displays **0 queues**, the first assumption must **not** be "RabbitMQ lost the data." You may be looking at a **different volume**, **different node name**, **different vhost**, or a node that has not rejoined the cluster yet. Classify from evidence before running destructive commands.

### 17.1. Symptom and Investigation Table

| Symptom | Likely Cause | Non-Destructive Verification |
| --- | --- | --- |
| Blank UI after recreate | New Compose project/volume | `docker inspect ... Mounts`, `docker volume ls`, `docker compose config --volumes` |
| Volume has bytes yet queue list is empty | `RABBITMQ_NODENAME` changed | Check startup log `node` and `database dir`, compare directory names in inventory/backups |
| Container crash-loops with `Permission denied` | Invalid mount UID/GID/SELinux | Read logs, inspect owner/mode/labels and mount source |
| CLI reports `nodedown` | Node name/DNS/cookie mismatch | `rabbitmq-diagnostics erlang_cookie_sources`, `resolve_hostname`, distribution ports |
| Node A runs, cluster misses B | Network partition or B not rejoined | `cluster_status`, Erlang distribution logs, DNS/4369/25672 |
| New Pod stuck `Pending` | PVC unbound, AZ affinity, or insufficient CPU/memory | `kubectl describe pod`, PVC events, StorageClass |
| Pod `Running`, quorum queue unavailable | Missing majority, leader/member fault | `rabbitmq-queues quorum_status`, cluster logs |
| Right volume attached, broker fails on upgrade | Disk format/feature flags/unsupported version | Check upgrade path and target image Erlang compatibility |
| Queue exists, messages gone | Consumer ACKed, TTL/DLX/overflow, wrong routing | Consumer logs/acks, policies, message counts, event IDs |
| Java Client throws `NOT_FOUND` | Wrong vhost/exchange/queue or fresh broker | Compare URI, topology definitions, node name/cluster |
| Message sent ok, missing after restart | Non-durable queue/transient publish or missing confirm | Check durable flag, `deliveryMode`, publisher confirms |
| Two nodes share one volume, cryptic startup errors | Concurrent writes to shared data dir | Mounts must be separate; check/diagnose corruption |
| Only one RabbitMQ Pod always rescheduled | Zonal storage cannot move across AZs | Node/pod/PVC zone affinity, quorum placement |
| Changed `RABBITMQ_DEFAULT_PASS`, login still uses old password | Existing DB already had the user | Manage user on broker; do not reset DB |
| `docker compose down -v` ran accidentally | Named volume deleted | Stop making changes, check backups/provider snapshots, do not write new data |

### 17.2. Non-Destructive Procedure for "Missing Data"

1. **Freeze destructive actions:** Do not run `reset`, `force_reset`, `forget_cluster_node`, `docker volume rm`, `docker compose down -v`, or `kubectl delete pvc`.
2. **Compare identity:** Before/after node name, `hostname`, `RABBITMQ_NODENAME`, `RABBITMQ_USE_LONGNAME`, image version.
3. **Compare mounts:** Volume/PVC Name, Source, Destination, StorageClass/PV, size, read/write permissions.
4. **Read broker startup logs:** Did it create a fresh DB or try to open the old one? Any schema/mnesia/cookie errors?
5. **Check cluster membership:** If queues are clustered, are nodes/peers in the same cluster or split into separate clusters?
6. **Check vhost and topology:** `/` is not `orders` or `perf_lab`; is the UI filtering the wrong vhost?
7. **Check message lifecycle:** Did a consumer ACK, TTL expire, DLX trigger, max-length overflow, or policy delete messages?
8. **Create a preservation copy** if deep investigation is needed. Backups must follow consistency rules; do not alter metadata before knowing the cause.
9. **Approved recovery:** Choose restore/rejoin/reroute for the specific case; verify event IDs afterward.

### 17.3. Do Not Manipulate Mnesia Directories Directly

If you see:

```text
/var/lib/rabbitmq/mnesia/rabbit@old-host
/var/lib/rabbitmq/mnesia/rabbit@new-host
```

**Do not rename `rabbit@old-host` to `rabbit@new-host`** to "change hostname." RabbitMQ tracks internal links across node IDs, replica/member log metadata, and filenames; it is not a simple key-value folder. Use the **same old node name on restore** or perform documented node replacement via cluster/quorum membership.

### 17.4. Right Data Dir, Different Queue Behaviour

A broker can boot on the right data dir while the user changed **vhost**, permissions, or queue type/declare arguments. For example, Java code changing `queueDeclare("orders", durable=true, arguments=null)` to a quorum queue while a classic queue already exists will fail with `PRECONDITION_FAILED`—**that is not a lost volume**. Moving classic to quorum requires a separate topology and message migration strategy; queue types cannot be changed in place by modifying declarations.

### 17.5. Commands You Must Never Run Automatically Without Analysis

| Command / Action | Risk |
| --- | --- |
| `docker compose down -v` / `docker volume rm` | Deletes data volume |
| `kubectl delete pvc` | May delete underlying PV depending on reclaim policy |
| `rabbitmqctl reset` / `force_reset` | Wipes node state/definitions/membership |
| `rabbitmqctl forget_cluster_node` | Removes node from cluster metadata, impacting quorum/membership |
| `rabbitmqctl join_cluster` on an existing node with data | Join may reset the node, discarding local data |
| Manually editing Mnesia/metadata/erlang cookie files | Cluster may lose ability to rejoin |
| Copying live data dir via plain filesystem commands | Inconsistent backup |
| Sudden image downgrade against an upgraded volume | May fail to read on-disk format |
| Cloning one old volume across multiple RabbitMQ nodes | Duplicate node names/cluster identity, diverging metadata |

**Operational principle:** Before any operation that could lose messages, verify **quorum fault budget, backup availability, exact node identity, and data copy plan**. If information is missing, stop and investigate—never try repeated resets.

## 18. Two Sample Runbooks: Recreating a Node vs. Replacing a Permanently Failed Node

### 18.1. Runbook A — Recreating the **Same Node** with a Healthy Data Volume

Applies when upgrading to a compatible patch image or replacing a broken container/process while its data directory remains intact.

1. Record `rabbitmqctl status`, `cluster_status`, queue/quorum member lists, and mounts beforehand.
2. Verify the exact **old node name**, cookie, service DNS, and volume/PVC to reuse.
3. If clustered, verify the node is **not quorum-critical** and peers are healthy.
4. Gracefully stop the node via the orchestrator without deleting the volume.
5. Recreate with the approved image/config, **preserving volume mapping and node name**.
6. Monitor startup logs, readiness, cluster rejoin, and quorum catch-up; halt rolling updates until recovered.
7. Verify persistent publish + confirm, consumer manual ack, message IDs, and latency/error rates.
8. Log timestamp, new version/digest, and outcome.

In a single-node lab this can be demonstrated with `docker compose down`/`up -d` without `-v`; in production clusters, use orchestrator/Operator-managed rolling operations—never take the whole cluster down at once.

### 18.2. Runbook B — Node/PV Permanently Lost

Applies when the volume is unrecoverable and the node is confirmed never returning—**never use this** for a temporary disconnect.

1. Assess data surviving on peers; for quorum queues, check active majority and member placement.
2. Classify affected queues: single-replica classic queues may lose data; quorum queues can retain committed logs if majority holds.
3. Choose either **restoring data from backup** or **removing/re-adding/reconciling membership** for a new node per version docs. Do not assume one approach fits all queues.
4. If removing the old node from membership, follow a quorum-safe runbook with operator approval. Never run `forget_cluster_node` unconditionally.
5. Provision the new node name/volume per procedure; if restoring a **full node data backup**, keep the original node name per restore rules. If creating a **clean new node**, understand the membership identity difference.
6. Verify queue replica counts/placement, replication catch-up, message safety, publishing, and consuming.
7. Audit data loss within the RPO window; reconcile publisher-confirmed event IDs and DLQ.
8. Update PVC/node DNS/cookie/backup inventory and schedule recovery tests.

**Core distinction:** Runbook A **preserves one node's identity and data**; Runbook B either **creates a new identity and reconfigures membership**, or restores the same identity from backup. Never mix the two models without knowing the actual node/volume state.

## 19. Guided Hands-On Labs

**Environment:** Local Docker/Compose lab or test Kubernetes cluster with RabbitMQ Cluster Operator, Java 17+, RabbitMQ Java Client, and access to logs/volumes/PVCs. All messages use **dummy payloads**—never run against production. Learners should only proceed when knowing **how to stop**, **how to recover**, and **which volumes are safe to delete afterward**.

### Lab A — Persistence Across Single-Node Container Recreation

1. Create the section 4 Compose lab with hostname `rmq-single`, nodename `rabbit@rmq-single`, and volume `rabbitmq_data`.
2. Run `WritePersistentMessage`; verify log `CONFIRMED durability-lab-001`.
3. Check UI/CLI that queue `lab.persist.events` has one ready message; record mounts and node name.
4. Run `docker compose down` **without `-v`**, then `docker compose up -d`.
5. Verify node name/data directory and volume mount **did not change**.
6. Run `ReadAfterRecreate` and verify `RETRIEVED durability-lab-001`.
7. Document why the message survived and what would happen without the volume.

**Pass when:** Container ID changed while node name and volume data stayed intact; the confirmed durable message is read after recreation.

### Lab B — Proving Node Identity Ties to the Data Directory

Use only a **backed-up lab copy**, never alter original unbacked-up data:

1. Record `database dir` under `rabbit@rmq-single` and published message count.
2. Stop the broker and create a **new, separate** lab with a different hostname/nodename; use a blank volume or disposable cloned volume.
3. Observe the new node creating a directory under the new nodename without automatically seeing old messages.
4. If testing against a cloned volume to observe behavior, do so strictly in isolation—**never** rename Mnesia folders to "recover data."
5. Restore the original lab with original nodename/volume and confirm data remains intact.

**Pass when:** You can distinguish "RabbitMQ reading a different node data directory" from "physical volume deleted", and explain why node renaming is not a simple restore step.

### Lab C — Three-Node Cluster, Three Volumes

1. Use the three-node Compose setup in section 8. Each node has its own `RABBITMQ_NODENAME`/`hostname` and a separate named volume.
2. Use one **lab** Erlang cookie; join the **fresh, empty** nodes to `rabbit@rmq1`.
3. Verify `cluster_status` on all three nodes sees the same three Erlang nodenames.
4. Create quorum queue `lab.cluster.orders` with 3 members. Use `quorum_status` to check leader/followers.
5. Publish persistent messages with publisher confirms; record confirmed IDs.
6. Stop **one follower** via Docker Compose lab; test publisher reconnecting to a live node and confirm queue keeps majority.
7. Restart the follower; wait for sync before trying to stop a leader.

**Pass when:** No two nodes share a volume; losing one member keeps queue majority, and after restart the member returns with its data/identity intact. Note that one Docker host does not provide three physical failure domains.

### Lab D — Pod Replaced While PVC Reattaches to the Right Ordinal

1. Deploy a three-replica `RabbitmqCluster` in a Kubernetes lab with a suitable StorageClass.
2. Record Pods, Pod UIDs, PVC/PV names, and zone placement.
3. Declare a 3-member quorum queue and publish persistent events with confirms.
4. Perform **one** Operator-safe Pod restart without deleting the PVC.
5. Verify Pod ordinal/name remains stable while UID may change; old PVC remounts and RabbitMQ rejoins the cluster.
6. Verify `quorum_status`, event IDs, consumer acknowledgements, and disk metrics.
7. Compare with **`PVC Pending`** caused by StorageClass/zone constraints to understand scheduling limits (no need to intentionally corrupt a PV).

**Pass when:** Pod lifetime and volume lifetime are clearly distinguished; evidence confirms node identity/PVC survived Pod recreation.

### Lab E — Diagnosing Cookie/DNS Mismatches **Without Resetting the Node**

1. Choose a completely isolated test cluster backed up with dummy data.
2. Confirm normal node CLI/peer connectivity.
3. In a **separate test setup**, simulate a cookie mismatch or hostname resolution failure and observe join/connection errors.
4. Use `erlang_cookie_sources`, `resolve_hostname`, logs, and `cluster_status` to isolate the error.
5. Restore the valid secret/DNS and verify node rejoin; **do not use `reset`/`force_reset`** as trial-and-error.

**Pass when:** You accurately explain why TCP can succeed while Erlang auth fails, without printing the cookie value in your report.

### Lab F — Definitions Backup vs. Message Data

1. On the single-node Compose lab, declare an exchange/queue/binding and publish persistent messages.
2. Export definitions to JSON; verify queue names, vhosts, and permissions appear **without message payloads**.
3. In a separate restore lab, import definitions and prove topology recreates while **old messages do not automatically return**.
4. Draft a **stopped-node data volume** backup plan preserving node name for message-store recovery; never call copying a live directory a valid backup.
5. Execute a restore drill recording readable event IDs and elapsed time until the broker resumes service.

**Pass when:** You clearly separate JSON definitions backup from data backup and never claim RPO=0 from a definitions file alone.

### Lab G — Rolling Upgrade Rehearsal

1. Pick two RabbitMQ versions with a **documented supported upgrade path** and pre-pinned image digests in the lab.
2. Verify 3-node cluster, quorum member health, zero alarms, and publisher confirms.
3. Before stopping each node, run `check_if_node_is_quorum_critical`; halt if it fails.
4. Perform a rolling upgrade **one node at a time**, keeping node name/PVC and waiting for rejoin/catch-up.
5. Check publisher confirms/`UNKNOWN`, consumer redelivery, and queue health at each step.
6. Record rollback limits: simple image downgrade may be unsupported if disk formats/feature flags changed.

**Pass when:** Checkpoints are logged and rollout can stop if a node fails to recover, rather than relying solely on Pod/container `Running`.

### 19.1. Sample Results Matrix

| Scenario | Container/Pod Changes? | Node Name Kept? | Volume/PVC Kept? | Data/Queue Preserved? | Conclusion |
| --- | :---: | :---: | :---: | --- | --- |
| Stop/start | Not recreated | Yes | Yes | Check event IDs | Data stable |
| Recreate with same identity | Yes | Yes | Yes | Check event IDs | Persistence works |
| Recreate with empty volume | Yes | Maybe | No | Old data not expected | Volume is necessary |
| Change node name on cloned volume | Yes | No | Yes | Looks like blank node | Identity mismatch |
| One quorum follower down | Pod/container temp lost | Peers keep names | Other volumes intact | Yes if 2/3 remain | HA via replication |
| Two quorum members down | Two processes lost | Unchanged | Depends on volumes | Queue lacks quorum | Never force-recover |

**Note:** "Yes/No" cells are **expectations to prove**, not pre-executed results. Learners fill in real measurements, node names, volume names, timestamps, publish confirms, message counts, and logs.

## 20. Production Deployment Checklist

| Item | Acceptance Criterion |
| --- | --- |
| Image | RabbitMQ version/digest pinned; Erlang/OTP/Operator compatibility verified |
| Node identity | `RABBITMQ_NODENAME` stable, hostname/DNS resolvable, short/longnames consistent |
| Data root | `/var/lib/rabbitmq` properly mounted; effective Mnesia path verified |
| Volumes | **One dedicated volume/PVC** per node; zero shared data directories |
| Storage class | PV meets workload performance, capacity, and zone placement |
| Volume retention | Compose/StatefulSet/Operator/PV reclaim behavior on restart/delete understood |
| Permissions | Container runtime user can read/write; never world-writable chmod |
| Cookie | Durable secret identical across peers; never printed/committed |
| AMQP credentials | Least-privilege service users; bootstrap password not treated as rotation |
| Networking | Stable client DNS/LB, inter-node DNS/ports allowed, appropriate TLS protection |
| Cluster formation | Operator/procedure-supported peer discovery; never manually join nodes holding data |
| Queue durability | Durable queues, persistent publishes, publisher confirms, consumer acks, and idempotency |
| Quorum | Membership/group size/placement meet fault budget for node/AZ loss |
| Health | Startup/liveness/readiness separated; no restart loops |
| Shutdown | Grace period and quorum-critical prechecks before stopping a node |
| Upgrade | Supported upgrade path, one node at a time, wait for replication catch-up, stop conditions |
| Backup | Suitable definitions + message data strategy; restore keeps node name; rehearsed |
| Monitoring | Nodes/Pods, PVC/disk, queues/quorum, publisher confirms, application metrics |
| Capacity | Disk/network/CPU/RAM headroom for backlog, quorum replication, and node failure |
| Change management | Owner, rollback/recovery runbooks, audit trail, never auto-delete PVCs/volumes |

**Operational conclusion:** A production-grade container deployment proves far more than `docker compose up -d` starting cleanly: it must prove **data survives container recreation**, the cluster maintains **quorum when a node fails**, messages are **confirmed/acked properly**, and operators can **restore data using the exact node identity**.

## 21. Self-Check Questions

1. How do RabbitMQ container ID, Docker hostname, Erlang node name, and Service DNS name differ?
2. Why does RabbitMQ typically store data under a path suffixed with `rabbit@hostname`?
3. If you recreate a container keeping the volume yet change `RABBITMQ_NODENAME`, why can queues look lost?
4. With RabbitMQ 4.x quorum queues/streams, can you arbitrarily rename a node when restoring a data backup?
5. Why should you mount all of `/var/lib/rabbitmq` rather than guessing one subdirectory?
6. What data besides message stores can reside inside `/var/lib/rabbitmq`?
7. How does a Docker named volume differ from a container's writable layer?
8. How do `docker compose down` and `docker compose down -v` differ regarding data?
9. Why can changing a Docker Compose project name mount **a different volume** even though YAML still says `rabbitmq_data`?
10. Which settings must remain unchanged when recreating the **same RabbitMQ node**?
11. Are a durable queue and persistent message enough to prove the broker accepted a publish?
12. Which moments do publisher confirms and consumer manual acks protect?
13. Is a classic queue in a three-node cluster automatically replicated across all three volumes?
14. How many active members does a three-member quorum queue need to continue?
15. Do three Docker containers on the same host truly survive an AZ failure?
16. Why can't two RabbitMQ nodes share one RWX filesystem data directory?
17. What does the Erlang cookie authenticate? How does it differ from AMQP username/password and TLS client certificates?
18. If two nodes have different cookies yet TCP is open, can cluster join fail?
19. Does `RABBITMQ_DEFAULT_PASS` change an existing user's password when the volume already has a database?
20. Does RabbitMQ 4.4 `join_cluster` require manual `stop_app`/`reset`? Why shouldn't you run it carelessly on a node with data?
21. What DNS requirement must an Erlang node's hostname meet for peers to communicate?
22. When using FQDNs for node names, why must `RABBITMQ_USE_LONGNAME` match across broker and CLI?
23. How does peer discovery differ from an existing node **rejoining** the cluster after restart?
24. What does a StatefulSet provide for Pod ordinal/DNS, and what can still change when a Pod is recreated?
25. How do PVC, PV, StorageClass, and container filesystem lifecycles differ?
26. Why might a zonal PV fail to move to another AZ during an AZ outage?
27. Why should you not force the RabbitMQ Operator to use custom nodenames/PVCs by directly editing the StatefulSet?
28. What does healthcheck `ping` prove? Does it prove a quorum queue has a leader?
29. Why can using memory/disk alarms as strict **liveness** checks worsen a cluster incident?
30. When should `check_if_node_is_quorum_critical` be run?
31. Why is a RabbitMQ rolling upgrade not just swapping all container images simultaneously?
32. If an upgrade changed on-disk formats, can you safely roll back by pulling the old image over the upgraded volume?
33. Does `rabbitmqctl export_definitions` save queue message payloads?
34. Why can manually backing up the data directory while RabbitMQ is still writing messages be inconsistent?
35. Why does restoring quorum queues/streams from disk backup require the exact **node name**?
36. When the UI looks empty after recreation, which five pieces of evidence should you check **before running reset**?
37. What is the difference between **recreating a node on its old volume** and **replacing a node whose volume was permanently lost**?
38. Why is seeing RabbitMQ Pods `Running` insufficient to declare the service ready and data safe?
39. Can a confirmed message still arrive twice at a consumer after a reconnect? Why?
40. What **restore drill** evidence must a production-ready backup have?

## References

- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): Erlang node names, DNS, Erlang cookie, cluster formation/join, data and node lifecycle.
- [RabbitMQ — Cluster Formation and Peer Discovery](https://www.rabbitmq.com/docs/cluster-formation): seed discovery, Kubernetes plugin, blank node vs. existing member rejoin.
- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure): `RABBITMQ_NODENAME`, `RABBITMQ_USE_LONGNAME`, `RABBITMQ_MNESIA_DIR`, and config locations.
- [RabbitMQ — File and Directory Locations](https://www.rabbitmq.com/docs/relocate): Mnesia/message store, config/feature flags, filesystem permissions.
- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup): definitions vs. messages, stopped-node data backup, and exact node-name requirements.
- [RabbitMQ — Schema Definition Export and Import](https://www.rabbitmq.com/docs/definitions): `export_definitions`, `import_definitions`, and sensitive data in definitions.
- [RabbitMQ — Upgrading RabbitMQ](https://www.rabbitmq.com/docs/upgrade): supported upgrade paths, quorum-critical checks, rolling upgrades, and maintenance.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): liveness, readiness, alarms, health checks, and limitations of single-node checks.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft replication, queue membership, majority, and data safety.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher confirm and consumer ack semantics.
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): node sizing, persistent storage, permissions, failure domains.
- [RabbitMQ — Using the Cluster Kubernetes Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator): `RabbitmqCluster`, `persistence.storageClassName`, `persistence.storage`, replicas, and resources.
- [RabbitMQ — Troubleshooting the Cluster Operator](https://www.rabbitmq.com/kubernetes/operator/troubleshooting-operator): PVC/StorageClass/Pod scheduling and resource states.
- [Docker Official Image — RabbitMQ](https://hub.docker.com/_/rabbitmq): image tags, running containers, management variant.
- [Docker Library — RabbitMQ README](https://github.com/docker-library/docs/blob/master/rabbitmq/README.md): hostname-bound node names and Docker data paths.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named volumes, lifecycle, persistence, and bind mounts.
- [Docker Compose — Volumes](https://docs.docker.com/reference/compose-file/volumes/): Compose volume declarations and persistence.
- [Kubernetes — StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): stable Pod identity, ordinals, persistent storage.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PVC/PV, reclaim policy, StorageClass, and binding.
- [Kubernetes — Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/): spreading Pods across hosts/AZs.

**Takeaway:** In containerized RabbitMQ, **node name is part of the data's identity**. To recreate without "losing queues," preserve the **same Erlang nodename, exact volume/PVC, cookie, and compatibility conditions**. For HA, use **one volume per node and quorum replication across failure domains**; never share a data directory. To survive operational errors or disasters, you need **consistent backups, identity-preserving restores, sensible health checks, safe rolling upgrades, and recovery drills**—a named volume alone is not enough.
