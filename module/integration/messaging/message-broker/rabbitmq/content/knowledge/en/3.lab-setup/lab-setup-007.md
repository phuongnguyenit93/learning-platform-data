# Mounting a Volume and Verifying RabbitMQ Data Persistence Across Restarts

## 1. Objectives and Context

In the **Lab Environment** chapter, you will run RabbitMQ using Docker Compose, mount a **volume** to the broker's data directory, and verify that a queue and its critical message survive after RabbitMQ restarts. This lays the groundwork before practicing publisher confirms, consumer acknowledgements, retries, dead-letter queues, quorum queues, and cluster operations.

After this lab, you will be able to:

- Explain why data stored inside a container's writable layer can be lost when the container is removed and recreated.
- Mount a Docker **named volume** to RabbitMQ's data directory `/var/lib/rabbitmq`.
- Declare a **durable queue**, send a **persistent message**, and wait for a **publisher confirm** using the Java client.
- Distinguish a **same-container restart** test from a **container recreation** test; verify both queue existence and message payload after each step.
- Identify scenarios where messages disappear due to ack, non-durable queues, non-persistent messages, deleted volumes, or changed node names.
- Understand the limits of volumes: local persistence does not replace backups, multi-node fault tolerance, or consumer idempotency.

**Scenario:** Order Service emits an `order.created` event. To simulate this, we store payload `lab-volume-check-001` in queue `lab.persistence.q` and **do not start any consumer yet**. After recreating the RabbitMQ container, the lab must read back this exact payload.

> Commands target a Docker environment on a personal machine with Docker Engine and Docker Compose V2 (`docker compose` syntax). Accounts, passwords, and ports used are strictly for labs on trusted machines. Never put sample configurations onto public servers.

## 2. Where Does RabbitMQ Store Data and What Needs to Persist?

A Docker container has its own writable filesystem layer. When **restarting that same container**, the writable layer usually remains intact. When **removing/recreating the container**, the old container's writable layer disappears. A Docker **volume** exists independently of the container lifecycle and can be reattached to a new container.

RabbitMQ stores node data in its data directory, which in standard official Docker images is **`/var/lib/rabbitmq`**. Mounting a volume at this path stores RabbitMQ's persistent data inside the volume, including metadata/topology and message content according to the broker's storage mechanism.

```mermaid
flowchart LR
    H["Docker host<br/>named volume rabbitmq_data"] <-->|"mount /var/lib/rabbitmq"| C["RabbitMQ container A<br/>node rabbit@rabbitmq-lab"]
    C -. "remove/recreate container" .-> N["RabbitMQ container B<br/>same node name"]
    H <-->|"remount same volume"| N
    N --> Q["Durable queue +<br/>persistent messages"]
```

A volume is **one condition** for keeping data, but not sufficient by itself. In RabbitMQ, other properties determine whether a message survives a restart.

| Protection Layer | Configuration / Action | Role |
| --- | --- | --- |
| Store data outside container lifecycle | Mount volume at `/var/lib/rabbitmq` | Preserves broker data when the container is replaced |
| Queue survives restart | `durable=true` | Broker retains queue definition across restarts |
| Message stored durably | Publish with `delivery_mode=2` (persistent) to an appropriate durable queue | Requests the broker to persist the message for recovery |
| Publisher knows broker took responsibility | Enable **publisher confirms** and wait for confirm | Reduces cases where the app assumes a publish succeeded when the broker hasn't durably accepted it |
| Consumer doesn't delete message too early | **Manual acknowledgement**, ack only after business work completes | Prevents removing messages from the queue before processing finishes |
| Node/machine fault tolerance | Appropriate replication (e.g., **quorum queues**), monitoring, backups | Protects against failures beyond a single container's lifecycle |

**Three easily confused points:**

1. **A durable queue does not make every message persistent.** With classic queues, sending a transient message does not carry the same recovery commitment as sending a persistent message.
2. **A persistent message cannot save a non-durable queue.** Both queue declaration and message properties must be checked.
3. **A message already acked by a consumer and removed by the broker will not reappear just because a volume is mounted.** This lab deliberately runs no consumer during verification.

Data surviving a restart also **does not** guarantee *exactly-once* business processing. Messages can be redelivered after connection failures or when a consumer finishes processing and crashes before acking. Later lessons address idempotency and redelivery.

## 3. Creating a Docker Compose File with a Named Volume

In a dedicated lab directory, create `compose.yaml` with:

```yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    hostname: rabbitmq-lab
    environment:
      RABBITMQ_NODENAME: rabbit@rabbitmq-lab
      RABBITMQ_DEFAULT_USER: labuser
      RABBITMQ_DEFAULT_PASS: labpass
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    volumes:
      - rabbitmq_data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 5s
      retries: 12

volumes:
  rabbitmq_data:
```

Key lines explained:

- `image: rabbitmq:4-management`: RabbitMQ major version 4 image with the Management UI. For long-term deployments, **pin a specific version or digest** so future runs do not unexpectedly change versions.
- `hostname: rabbitmq-lab` and `RABBITMQ_NODENAME`: keeps the **Erlang node name stable** across recreations. RabbitMQ data is tied to node identity; changing the node name can cause the broker to open a different data directory or fail to recover as expected.
- `ports`: AMQP on port `5672`, Management HTTP on port `15672`. Binding `127.0.0.1` restricts access from outside the lab machine.
- `rabbitmq_data:/var/lib/rabbitmq`: **the core of this lab**. This is a Docker-managed named volume; the actual Docker volume name is usually prefixed with the Compose project name.
- `healthcheck`: helps observe broker startup; `ping` checks that the Erlang node responds, though it does not replace publish/consume testing.
- `RABBITMQ_DEFAULT_USER` and `RABBITMQ_DEFAULT_PASS`: initialize the account when the broker boots **with an empty database**. If the volume already holds a database, changing environment variables does not automatically update existing users.

This lab uses a named volume because it avoids host file-ownership friction across Linux, macOS, and Docker Desktop compared to direct bind mounts. In real systems, protect credentials with proper secret management and enable TLS as required.

### Starting and Checking the Node

Run in the directory containing `compose.yaml`:

```bash
docker compose up -d
docker compose ps
docker compose exec rabbitmq rabbitmq-diagnostics -q ping
```

Once the broker is ready, open **http://localhost:15672** and log in with:

```text
Username: labuser
Password: labpass
Virtual host: /
```

In the Management UI, check **Overview** and **Queues and Streams**. Logging in successfully confirms the management interface is reachable; the next steps prove message persistence.

### Confirming the Volume Is Actually Mounted

```bash
docker compose exec rabbitmq sh -c 'test -d /var/lib/rabbitmq && echo "Data directory exists"'
docker volume ls
docker compose ps -q rabbitmq
```

`docker volume ls` displays existing volumes; Compose usually names the volume something like `<project-name>_rabbitmq_data`. You can get the container ID/name via `docker compose ps` and inspect `Mounts` with `docker inspect` to confirm the mount destination is `/var/lib/rabbitmq`.

**Note:** Merely seeing `/var/lib/rabbitmq` does not prove the right volume is mounted; inspect the `volumes` config and `Mounts` output. Never edit RabbitMQ data files directly inside the volume while the broker is running.

## 4. Creating a Durable Queue and Sending a Persistent Message

You could perform this through the Management UI, but using the **RabbitMQ Java client** verifies three exact operations: declaring a durable queue, publishing with persistent delivery mode, and waiting for a publisher confirm.

To run standalone, inside the **same directory containing `compose.yaml`**, create a subdirectory for a Java 17 Maven project:

```text
rabbitmq-volume-lab/
├── pom.xml
└── src/main/java/RabbitMqVolumeCheck.java
```

Minimal `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab.rabbitmq</groupId>
    <artifactId>rabbitmq-volume-lab</artifactId>
    <version>1.0-SNAPSHOT</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.25.0</version>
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
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Create `RabbitMqVolumeCheck` at `src/main/java/RabbitMqVolumeCheck.java`. It supports `publish` and `verify` modes; **`verify` only reads and requeues**, preserving the evidence for subsequent checks.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;

public class RabbitMqVolumeCheck {
    private static final String QUEUE = "lab.persistence.q";
    private static final String EXPECTED_PAYLOAD = "lab-volume-check-001";

    public static void main(String[] args) throws Exception {
        if (args.length != 1 ||
                (!"publish".equals(args[0]) && !"verify".equals(args[0]))) {
            throw new IllegalArgumentException("Usage: publish | verify");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");
        factory.setVirtualHost("/");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            if ("publish".equals(args[0])) {
                // Durable queue, non-exclusive, non-auto-delete.
                channel.queueDeclare(QUEUE, true, false, false, null);

                // Publisher confirm on the publishing channel.
                channel.confirmSelect();

                // Default exchange: routing key equals the queue name.
                channel.basicPublish(
                        "", QUEUE, MessageProperties.PERSISTENT_TEXT_PLAIN,
                        EXPECTED_PAYLOAD.getBytes(StandardCharsets.UTF_8));

                // Report success only after broker confirmation.
                channel.waitForConfirmsOrDie(10_000);
                System.out.println("Published and confirmed: " + EXPECTED_PAYLOAD);

            } else {
                // Deliberately DO NOT create the queue during verify.
                // If the queue is missing, passive declare will fail.
                channel.queueDeclarePassive(QUEUE);
                GetResponse delivery = channel.basicGet(QUEUE, false);
                if (delivery == null) {
                    throw new IllegalStateException("Queue exists but is empty");
                }

                long tag = delivery.getEnvelope().getDeliveryTag();
                try {
                    String payload = new String(
                            delivery.getBody(), StandardCharsets.UTF_8);
                    if (!EXPECTED_PAYLOAD.equals(payload)) {
                        throw new IllegalStateException(
                                "Unexpected payload: " + payload);
                    }
                    System.out.println("Verified persistent payload: " + payload);
                } finally {
                    // Requeue so subsequent checks still see the same message.
                    channel.basicNack(tag, false, true);
                }
            }
        }
    }
}
```

From the **directory containing `compose.yaml`**, invoke Maven with `-f` and run the program with `publish`:

```bash
mvn -q -f rabbitmq-volume-lab/pom.xml compile exec:java "-Dexec.mainClass=RabbitMqVolumeCheck" "-Dexec.args=publish"
```

You can also run `main()` from your IDE passing program argument `publish` or `verify`. If using a different package structure, adjust `exec.mainClass` to the fully qualified class name.

**Expected output:** `Published and confirmed: lab-volume-check-001`.

Technical mechanics in this example:

- `queueDeclare(..., true, ...)` requests a **durable** queue. If a queue with the same name already exists with different attributes, RabbitMQ may reject the declaration as incompatible; do not overwrite existing data by re-running blindly.
- `basicPublish("", QUEUE, ...)` publishes to the **default exchange**, using the queue name as the routing key. This still routes through an exchange rather than directly bypassing it.
- `MessageProperties.PERSISTENT_TEXT_PLAIN` sets `delivery_mode=2` on the message.
- `confirmSelect()` and `waitForConfirmsOrDie()` allow the publisher to detect if the broker failed to confirm within the timeout.
- `basicGet(QUEUE, false)` retrieves a message with **manual acknowledgement**. `basicNack(..., requeue=true)` puts the message back into the queue so tests can be repeated. Closing a channel without ack/nack also lets RabbitMQ redeliver unacked messages.
- The lab uses a **durable classic queue** by vhost default when nothing else is configured. If the vhost specifies a different default queue type, storage behavior may vary; do not change queue types over existing data mid-test.

> Run `publish` **once** on a fresh queue, because every subsequent run adds another identical message. If old data already exists, use a dedicated queue name for this test or record the existing count to avoid misleading results.

### Initial Verification Before Restart

Run:

```bash
docker compose exec rabbitmq rabbitmqctl list_queues name durable messages_ready messages_unacknowledged messages
```

Expect `lab.persistence.q` to appear with `durable=true` and `messages_ready=1` (when no consumer is reading from the queue). In the Management UI, open **Queues and Streams → lab.persistence.q** and cross-check the **Ready** count.

Then run the program in `verify` mode to verify the **payload content**, not just the count:

```bash
mvn -q -f rabbitmq-volume-lab/pom.xml compile exec:java "-Dexec.mainClass=RabbitMqVolumeCheck" "-Dexec.args=verify"
```

Expected output: `Verified persistent payload: lab-volume-check-001`. The program returns the message to the queue with `basicNack`, keeping it available for the restart test next. This is the **baseline checkpoint**; if this step fails, do not proceed to evaluate persistence yet.

## 5. Test A: Restarting the Same Container

```bash
docker compose restart rabbitmq
docker compose ps
docker compose exec rabbitmq rabbitmq-diagnostics -q ping
```

Wait until the node responds, then run again:

```bash
docker compose exec rabbitmq rabbitmqctl list_queues name durable messages_ready messages_unacknowledged messages
mvn -q -f rabbitmq-volume-lab/pom.xml compile exec:java "-Dexec.mainClass=RabbitMqVolumeCheck" "-Dexec.args=verify"
```

**Pass** when the queue remains durable and the program prints the exact payload `lab-volume-check-001`.

**Limitation of Test A:** `docker compose restart` stops and starts the **same existing container**, keeping its writable layer intact. Therefore, testing only a restart **is not enough to prove the named volume** protects data when the container is replaced. Test B is required.

## 6. Test B: Removing/Recreating the Container While Keeping the Volume

To prove data lives independently of the container lifecycle, run:

```bash
docker compose up -d --force-recreate rabbitmq
docker compose ps
docker compose exec rabbitmq rabbitmq-diagnostics -q ping
```

Depending on node startup timing, `rabbitmq-diagnostics` may need to be retried once the broker is ready. **Do not delete the volume**, and always run from the same Compose project/configuration directory.

Once the new container is ready, run:

```bash
docker compose exec rabbitmq rabbitmqctl list_queues name durable messages_ready messages_unacknowledged messages
mvn -q -f rabbitmq-volume-lab/pom.xml compile exec:java "-Dexec.mainClass=RabbitMqVolumeCheck" "-Dexec.args=verify"
```

If both the queue and payload survive, the verification succeeds. The old container was replaced, yet the volume remained attached to `/var/lib/rabbitmq`.

You can run an equivalent test with `docker compose down` followed by `docker compose up -d` (without `-v`). In Docker Compose, `down` removes project containers/networks by default while keeping **named volumes**; `up` then reattaches the volume as long as the Compose project name and volume name remain unchanged.

### Results Table

| Checkpoint | Queue `lab.persistence.q` | Expected `messages_ready` | Payload on `verify` |
| --- | --- | --- | --- |
| After initial `publish` | Exists, durable | 1 | `lab-volume-check-001` |
| After `docker compose restart` | Exists, durable | 1 | `lab-volume-check-001` |
| After `up --force-recreate` | Exists, durable | 1 | `lab-volume-check-001` |

The **Ready** count may fluctuate briefly while `verify` fetches and requeues the message. Measure after the program exits and with **no competing consumers**. If old messages exist or `publish` ran multiple times, Ready may exceed 1; evaluate based on a fresh test queue with a single publish.

## 7. Distinguishing Restart, Recreate, and Deleting Volumes

| Operation | Container | Named Volume | Proves Volume-Backed Persistence? |
| --- | --- | --- | --- |
| `docker compose restart rabbitmq` | Reuses old container | Still mounted | **Insufficient**: writable layer remains intact |
| `docker compose up -d --force-recreate rabbitmq` | Creates new container | Reattaches old volume | **Yes**, if queue/payload survive recreate |
| `docker compose down` then `up -d` | Old container removed, new created | Named volume kept by default | **Yes**, if using the same project and volume |
| `docker compose down -v` | Container removed | **Project volume also deleted** | No; data may be lost |
| Renaming Compose project/volume | Creates container under a different project name | May create a **new empty volume** | No; can look like data loss even though old volume still exists |
| Changing `hostname`/`RABBITMQ_NODENAME` after data exists | Node identity changes | Volume may remain | Risks failing to recover the old node's data properly |

**Data-loss warning:** Never run `docker compose down -v`, `docker volume rm`, or volume-pruning commands while intending to preserve lab data. When resetting from scratch, identify the exact volume first and accept wiping test data.

To inspect Docker volumes, run `docker volume ls` and `docker volume inspect <volume-name>` to confirm before performing cleanup.

## 8. Bonus Experiment: Why Mounting a Volume Alone Is Not Enough

Create a **non-durable** queue named `lab.transient.q` via the Management UI, publish a message, and confirm it sits in the queue. After restarting/recreating the broker, a non-durable queue normally vanishes. This serves as a control experiment against `lab.persistence.q`.

Alternatively, create a **durable queue** but publish a message with `delivery_mode=1` (transient). Messages may still survive under certain operational conditions, yet **must never be relied upon as a persistence guarantee**. To test persistence meaningfully, combine **volume + durable queue + persistent message + publisher confirm**.

With **quorum queues**, durability and replication also involve quorum/Raft mechanics. Mounting a volume on a node remains necessary, though it does not replace a multi-node cluster, majority quorum, and backup/recovery strategies. This lab uses a **single-broker** setup suited for learning persistence across the container lifecycle; it does not demonstrate high availability or recovery from total disk/host loss.

## 9. Common Troubleshooting

### 9.1. Queue Disappears After Recreate

Check sequentially:

1. In `compose.yaml`, is the volume mounted **specifically** to `/var/lib/rabbitmq`?
2. Did the new container reattach the **same named volume**? Did you accidentally run from a different Compose project or rename the volume?
3. Did `hostname` and `RABBITMQ_NODENAME` stay identical across both runs?
4. Was the queue originally created with `durable=true`?
5. Was any volume cleanup or `down -v` executed?

Do not "patch over" a missing queue by recreating it during verification: creating a new queue masks a failed persistence setup. In our Java code, `verify` calls **`queueDeclarePassive`** specifically to prevent that.

### 9.2. Queue Remains, Yet `messages_ready=0`

- Check whether a consumer already received and acked the message. Properly processed and acked messages **should disappear** from the queue.
- Check `messages_unacknowledged`; a message may be awaiting consumer ack rather than sitting in Ready.
- Verify the publish used `delivery_mode=2`, a durable queue, and received a publisher confirm.
- Check whether the queue has TTL, max-length, auto-delete, dead-letter policies, or other settings removing/expiring messages.
- Verify routing key and exchange: API-level publish success does not guarantee a message routed to the queue. This lab uses the default exchange with the queue name as routing key.
- Ensure you are not running `verify` concurrently or publishing multiple times and comparing against wrong expectations.

### 9.3. Container Fails to Start After Mounting Volume

Inspect:

```bash
docker compose ps
docker compose logs rabbitmq
```

Common causes:

- Insufficient write permissions on `/var/lib/rabbitmq`, especially when using a host **bind mount**.
- The volume holds data from a different node name; the broker will not automatically rename node identity to reuse old data verbatim.
- The data directory comes from an incompatible RabbitMQ version relative to the new image; follow a supported upgrade path.
- Memory or disk exhaustion causing broker alarms.
- The broker partially started while AMQP/Management services aren't ready yet; check logs and health before retrying publishes.

### 9.4. Changing User/Password in Compose Does Not Allow Login

`RABBITMQ_DEFAULT_USER` and `RABBITMQ_DEFAULT_PASS` normally apply only during initial bootstrap on an empty database. Once the volume contains data, accounts are stored inside the broker; editing env vars does not update existing accounts. Manage users/permissions via RabbitMQ admin tools rather than deleting volumes to change passwords.

### 9.5. Wanting to View RabbitMQ Files on the Host

With a **named volume**, Docker manages the physical storage path; never edit broker data files directly. If you need a **bind mount** to control the storage path, you can change the service's `volumes` block:

```yaml
    volumes:
      - ./rabbitmq-data:/var/lib/rabbitmq
```

Bind mounts work well when backing up or inspecting files in controlled setups, but are prone to directory ownership and file-sharing quirks across Linux and Docker Desktop. Pick **one** mounting method for a given data directory and ensure the RabbitMQ process user has write permissions. Never copy or delete live data files as a substitute for consistent backup procedures.

## 10. Connection to Messaging System Reliability

An asynchronous messaging system built with RabbitMQ relies on multiple coordinated protection layers:

```mermaid
flowchart TD
    P["Publisher"] -->|"Persistent publish"| B["RabbitMQ broker<br/>data volume"]
    B -->|"Publisher confirm"| P
    B -->|"Deliver message"| C["Consumer"]
    C -->|"Business commit"| DB[("Database")]
    C -->|"Ack after commit"| B
    B -. "Errors to handle" .-> D["Retry / Dead-letter"]
    B -. "Increase fault tolerance" .-> Q["Quorum queue / cluster"]
```

- **Volume** protects node data from container removal/recreation as long as the same volume exists and is mounted properly.
- **Durable queues** and **persistent messages** specify what data should survive restarts.
- **Publisher confirms** tell the publisher the broker took responsibility for the publish, not that a consumer completed business processing.
- **Consumer acknowledgements** govern when the broker removes a message from the queue. If a consumer finishes work and crashes before acking, redelivery can occur; consumers must support **idempotency**.
- **Retries and dead-lettering** handle failing messages while avoiding infinite requeue loops.
- **Quorum queues**, cluster monitoring, and backups improve resilience against node/host failures; a single volume on one host cannot survive total disk loss.
- **Load limiting** (prefetch, consumer concurrency, producer rate, disk alarms) prevents backlogs from filling up the volume. **Security** (permissions, TLS, secret management) protects data and endpoints.

**Operational imperative:** A volume is not a backup. Accidental volume deletion, disk failure, or data corruption can destroy data. Production environments need tested backup/restore schedules, appropriate storage, and monitoring for disk usage, Ready/Unacked counts, ack rates, publisher confirms, and resource alarms.

## 11. Self-Check Questions

**Q1.** You only run `docker compose restart` and observe the message is still there. Can you conclude the volume is working properly?

**Answer:** No. Restart keeps the old container; you need a container-recreation test preserving the named volume, then verify both queue and payload.

**Q2.** A queue is declared `durable=true`, yet the publisher sends transient messages. Is that enough to promise messages survive restarts?

**Answer:** No. You need persistent messages and publisher confirms alongside a durable queue and properly configured storage.

**Q3.** After a consumer processes a message successfully and sends an ack, should the message still remain in the queue after a restart?

**Answer:** No. Ack tells the broker delivery processing succeeded and the message may be removed. Persistence verification must use an unacked/undeleted message.

**Q4.** After `docker compose down` followed by `up -d`, the queue vanishes. What are the first two categories of causes to check?

**Answer:** (1) The volume was removed or not reattached properly; (2) the queue/message was not configured as durable/persistent. Also check the Compose project name and Erlang node name.

**Q5.** Why does `verify` call `queueDeclarePassive` instead of `queueDeclare`?

**Answer:** So it does not silently recreate the queue during verification. If the queue disappeared after a restart, the test must clearly fail.

**Q6.** In Compose, which command can delete the project's named volume and destroy lab evidence?

**Answer:** `docker compose down -v`. Only run it when you intentionally want to wipe all lab data and have confirmed the scope of impact.

## Lab Summary

This lab passes only when the **same durable queue and same persistent payload** are verified before restart, after restart, and after container recreation while the new container reattaches the exact same Docker volume. Record at least the three checkpoints in the results table in section 6.

Once you grasp the distinction between the container lifecycle, RabbitMQ durability, and publisher/consumer confirmations, you are ready to implement upcoming lessons on **publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations** in a verifiable way.

### References

- [RabbitMQ — Persistence Configuration](https://www.rabbitmq.com/docs/persistence-conf)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Docker — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Compose — `down` command](https://docs.docker.com/reference/cli/docker/compose/down/)
