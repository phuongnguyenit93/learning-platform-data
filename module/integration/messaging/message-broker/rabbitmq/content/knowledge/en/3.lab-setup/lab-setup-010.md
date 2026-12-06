# Cleaning Up Lab Resources: Distinguishing Purge, Delete, and Deleting Volumes

**Chapter:** Lab Environment  
**Module:** RabbitMQ — asynchronous messaging fundamentals, exchanges, queues, bindings, routing, and hands-on send/receive with Java or Spring AMQP.

After a session practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, or quorum queues, RabbitMQ may still contain thousands of messages, test queues, stale bindings, or persisted data inside a Docker volume. Confusing **purge queue**, **delete queue**, and **delete volume** can lead to incomplete cleanup, thinking you reset when data remains, or wiping more than the lab's scope.

This lesson guides you through cleaning up by impact level using an isolated RabbitMQ environment. The focus is on **knowing which action removes messages, which removes logical resources, and which wipes storage for the entire lab broker**, while verifying each outcome yourself.

> **Scope:** Run delete commands only on a lab environment you own, after verifying queue names and the Docker Compose project. Delete operations have no universal undo button. Never run volume-deletion examples against a shared broker or one serving real workloads.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **message**, **queue**, **exchange**, **binding**, **virtual host (vhost)**, and **Docker volume**.
2. State the exact impact of `purge`, `delete queue`, `delete exchange`, `docker compose down`, and `docker compose down -v`.
3. Explain why **purge does not remove unacknowledged messages**, and why a queue can refill immediately after a purge.
4. Use the Management UI, `rabbitmqctl`, HTTP API, and AMQP 0.9.1 Java client to clean up a test queue.
5. Verify topology and remaining data after each action instead of trusting a "success" message alone.
6. Choose the right cleanup level for retry/DLQ, quorum queue, load-testing, security, and cluster labs.

## 2. What Resource Layers Exist in a RabbitMQ System?

In RabbitMQ, publishers send messages to an **exchange**, the exchange routes by **bindings** to **queues**, and consumers read from queues.

```mermaid
flowchart LR
    P["Java / Spring AMQP Publisher"] -->|"routing key"| E{"Exchange<br/>lab.cleanup.events"}
    E -->|"binding lab.alpha"| A[("Queue A<br/>lab.cleanup.alpha")]
    E -->|"binding lab.beta"| B[("Queue B<br/>lab.cleanup.beta")]
    A --> CA["Consumer A"]
    B --> CB["Consumer B"]
    S[("Broker state on volume<br/>metadata + persisted data")] -.-> E
    S -.-> A
    S -.-> B
```

Each object has its own scope:

| Object | Meaning | Can It Remain After Cleanup? |
|---|---|---|
| **Message** | Business data waiting in a queue or delivered to a consumer | Can be removed by purge if still Ready |
| **Queue** | Object receiving, storing, and delivering messages to consumers | Remains intact after purge |
| **Exchange** | Object responsible for routing messages | Remains intact after purge or delete queue |
| **Binding** | Link from an exchange to a queue or another exchange | Remains after purge; bindings targeting a deleted queue vanish when the queue is deleted |
| **Virtual host** | Namespace and permission boundary for topology | Not deleted by purge/delete queue |
| **Users, permissions, policies** | Access control and broker behavior settings | Not deleted by purge/delete queue |
| **Docker container** | Packaged running broker process | Can be replaced while named volume data stays intact |
| **Docker volume** | Storage outside the container's writable layer | Can retain queues/messages and broker metadata across container recreations |

Distinguish **durable** from **persistent**:

- A `durable` queue is declared to survive broker restarts; `durable` alone does not guarantee every message inside it is preserved.
- A `persistent` message can be stored durably with an appropriate queue and confirmation flow, though publisher confirms, queue type, storage, and failure modes still matter.
- **Purge** is an intentional deletion request. A durable queue holding persistent messages still loses Ready messages when purged.

When running RabbitMQ in Docker, broker data normally lives in `/var/lib/rabbitmq` inside the container. If that path is mounted to a **named volume**, replacing the container does not delete that data.

## 3. Quick Comparison of Cleanup Levels

| Action | Ready Messages | Unacked Messages | Queue | Related Exchange and Bindings | Config, Vhosts, Other Broker Data |
|---|---|---|---|---|---|
| **Purge queue A** | Deletes Ready messages currently in A | **Does not delete** deliveries awaiting ack | **Keeps A** | Kept | Kept |
| **Delete queue A** | Deletes A's data | Deliveries for A are no longer tracked by the queue; side effects already done by consumers are not undone | **Deletes A** | Bindings pointing to A are removed; exchange remains | Other queues and resources kept |
| **Delete exchange E** | Messages already in destination queues remain | Does not alter queue ack states | Keeps queues | **Deletes E** and its bindings | Other resources kept |
| **`docker compose stop`** | Not intentionally deleted | Not a message-delete command | Kept if container/storage remain | Kept | Container stopped; can be started again |
| **`docker compose down`** | Usually kept if stored in a preserved **named volume** | Delivery state interrupted; survival depends on durability | Metadata/data on volume kept | Metadata on volume kept | Removes Compose-managed containers/networks; **keeps named volumes** by default |
| **`docker compose down -v`** | Deleted along with broker data on removed volume | Cannot undo external business side effects | Deletes queue metadata stored on removed volume | Deletes topology/metadata stored on removed volume | **Deletes Compose-declared named volumes and anonymous container volumes**, excluding external volumes |

This impact table applies to a single-broker lab storing all RabbitMQ data on its own volume. Without a persistent volume, data in the container's writable layer can be lost as soon as the container is removed. With a **bind mount** or **external volume**, `down -v` does not automatically delete the corresponding host directory or external volume.

Selection rules:

- Want to **keep topology and empty a test backlog** → purge.
- Want to **remove a test queue and its bindings** → delete queue.
- Want to **remove an unused exchange** → delete exchange after checking dependent bindings.
- Want to **stop and later resume the environment with existing data** → `stop` or `down` with a named volume.
- Want to **reinitialize the lab broker from scratch**, including metadata and messages on the project volume → `down -v` after verifying the right Compose project and volume.

## 4. Purge: Removing Messages Still in the Ready State

A queue exposes these key states:

- **Ready:** messages sitting in the queue available for delivery to consumers.
- **Unacked:** messages delivered where the broker hasn't received an ack from the consumer yet; common with manual acknowledgement.
- **Total:** in standard metrics, the sum of Ready and Unacked, though inspecting each individually shows what is really happening.

For example, suppose queue `lab.cleanup.alpha` has 5 Ready and 2 Unacked:

```text
Before purge:
Ready   = 5
Unacked = 2
Total   = 7

Purge queue lab.cleanup.alpha

Immediately after purge (assuming no new publishes/requeues):
Ready   = 0
Unacked = 2
Total   = 2
```

### 4.1. Why Don't Unacked Messages Disappear?

Under AMQP 0.9.1 and RabbitMQ's HTTP API, purge removes **Ready** messages, not unacknowledged in-flight deliveries. After a purge:

1. If the consumer finishes and acks, the Unacked deliveries are confirmed and cleared normally.
2. If the consumer disconnects before acking, the broker **may requeue those deliveries** for redelivery. The queue appears to "grow new messages" right after you purged it.
3. If publishers keep running, new messages continue entering the queue immediately after the purge.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as Queue
    participant C as Consumer
    participant O as Learner

    P->>Q: Publish 5 messages
    Q->>C: Deliver 2 messages
    Note over Q,C: Ready = 3, Unacked = 2
    O->>Q: Purge
    Note over Q: Ready = 0
    Note over C: 2 deliveries still awaiting ack
    C--xQ: Disconnects before ack
    Note over Q: May requeue 2 deliveries
    P->>Q: Publish new message
    Note over Q: Ready can rise again
```

**Practical consequence:** for stable cleanup results, stop **only this lab's** publishers and consumers, inspect both `messages_ready` and `messages_unacknowledged`, resolve lingering deliveries, and only then purge. Pausing publishers while leaving consumers holding unacked messages is not enough.

### 4.2. Does Purge Send Messages to a DLQ?

**Not by default.** Purge is an explicit administrative deletion, not a standard dead-letter trigger such as reject/nack with `requeue=false`, message TTL expiration, queue length overflow, or exceeding a quorum queue's delivery limit.

Therefore, **do not use purge to simulate retries or dead-lettering**. To observe dead-letter behavior, publish a test message into a DLX-configured queue and have a consumer reject it with `requeue=false` or trigger the relevant TTL/delivery-limit condition. Deleting an entire queue likewise does not automatically move its messages to a DLQ.

### 4.3. When Should You Purge?

Purge fits when a load-testing lab generated a synthetic backlog and you want to reuse the queue, bindings, and consumer configuration for the next run. Purge is also handy when retrying a routing lab and clearing messages from an earlier attempt.

Never purge queues containing auditable events, pending orders, payment requests, unprocessed outbox/retry entries, or DLQs awaiting investigation. Purge has no rollback like `DELETE FROM ...` inside an application database transaction.

## 5. Delete Queue: Removing the Object and All Data Inside It

**Delete queue** removes the queue itself and the data it manages. Bindings targeting that queue are also removed. The exchange and other queues are untouched by this action.

Suppose exchange `lab.cleanup.events` routes to two queues:

```text
lab.cleanup.events
  ├─[lab.alpha]─> lab.cleanup.alpha
  └─[lab.beta]──> lab.cleanup.beta
```

If you **delete `lab.cleanup.alpha`**:

```text
lab.cleanup.events
  └─[lab.beta]──> lab.cleanup.beta
```

Exchange `lab.cleanup.events` remains, and messages inside `lab.cleanup.beta` remain intact. Afterward, a publisher sending routing key `lab.alpha` may not route to any queue if no other matching binding exists.

Two situations often cause confusion:

- **Application auto-redeclares the queue:** Spring AMQP may auto-declare queues from beans/`RabbitAdmin` upon connecting, or a Java client may call `queueDeclare` on startup. You delete a queue, and moments later it reappears. An app recreated it; the delete did not fail.
- **Consumers mid-task:** deleting a queue does not undo emails already sent, database commits, or HTTP requests already fired by consumers. Before deleting an active queue, coordinate shutting down that lab's consumers and publishers.

RabbitMQ supports conditional queue deletion such as `if-unused` (no consumers) and `if-empty`. Read your tool's exact definition; for instance, `rabbitmqctl delete_queue --if-empty` checks that no **Ready** messages remain, so **do not treat this flag as guaranteeing Unacked deliveries are zero**. Inspect both `messages_unacknowledged` and `consumers` beforehand.

### 5.1. Delete Exchange Differs from Delete Queue

Deleting an exchange removes the routing point and its associated bindings, but **does not automatically delete** queues that previously received messages, and **does not delete** messages already sitting inside those queues.

When a lab topology is no longer needed, clean up in order:

1. Stop clients that auto-declare topology.
2. Verify the queues and exchanges belong strictly to the lab.
3. Delete the test queues you want removed.
4. Delete custom exchanges no longer used by anything.
5. Verify queues/exchanges from other lessons remain intact.

Never delete RabbitMQ's built-in `amq.*` exchanges or the unnamed default exchange `""`. System exchanges are not clutter to wipe for a tidy screen.

## 6. How Removing a Docker Container Differs from Deleting Volume Data

Example Docker Compose declaring a dedicated volume for RabbitMQ:

```yaml
name: rabbitmq-cleanup-lab

services:
  rabbitmq:
    image: rabbitmq:4.4.1-management
    container_name: rabbitmq-cleanup-lab
    hostname: rabbitmq-cleanup-lab
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    environment:
      RABBITMQ_DEFAULT_USER: labuser
      RABBITMQ_DEFAULT_PASS: labpass
    volumes:
      - rabbitmq_data:/var/lib/rabbitmq

volumes:
  rabbitmq_data:
```

Save this as `compose.yml` in **a dedicated lab directory**. The Compose project is explicitly named `rabbitmq-cleanup-lab`; Docker typically creates the named volume as `rabbitmq-cleanup-lab_rabbitmq_data`. Check the actual name with `docker volume ls` before running any delete commands.

### 6.1. Four Commands with Different Outcomes

| Command | Container | Compose Network | Named Volume `rabbitmq_data` | Persisted Messages/Metadata on Volume |
|---|---|---|---|---|
| `docker compose stop` | Stops, keeps container | Kept | Kept | Kept if persisted |
| `docker compose start` | Starts stopped container | Uses existing network | Kept | Reads previous state |
| `docker compose down` | Removes container | Removes project-managed network | **Kept** | Typically retained on next `up` |
| `docker compose down -v` | Removes container | Removes project-managed network | **Deletes project-managed volume** | **Loses data stored on the deleted volume** |

Running `docker compose up -d` after `down -v` creates a fresh volume and initializes a clean broker state. Custom queues, exchanges, vhosts, users, permissions, policies, and persistent messages from the old broker data will not return unless an application redeclares them or a backup is restored.

**Three exceptions to remember:**

- **Bind mount** like `./data:/var/lib/rabbitmq`: `down -v` does not delete the `./data` folder on the host.
- **External volume** marked `external: true`: Compose does not delete volumes it does not own.
- **No volume:** removing the container can destroy data in the writable layer; do not omit a volume if you want state to survive container replacement.

`docker volume prune` acts across the **entire Docker host** and can affect other projects. This lesson **does not use** that command. Likewise, never use `docker system prune --volumes` to "clean up one RabbitMQ lab."

### 6.2. Why Changing User/Password in Compose Still Uses the Old Account

`RABBITMQ_DEFAULT_USER` and `RABBITMQ_DEFAULT_PASS` are applied when broker state is initialized for the first time by the image. If the named volume already holds data and users, changing env vars and running `up -d` does not update existing users.

The proper choice is to use the RabbitMQ CLI/UI to update accounts on the running broker; for disposable labs, you may reset the volume after confirming no old data needs to be kept. Never reset a volume to "fix a password" in real environments without a data preservation/recovery plan.

## 7. Setting Up a Two-Queue Lab to Observe Deletion Scope

**Prerequisites:** Docker Engine/Desktop and Docker Compose plugin; host ports 5672 and 15672 free; environment safe to reset. If another lab already occupies those ports, change the **host port** or use another machine.

Run in the directory containing `compose.yml` from Section 6:

```shell
docker compose config
docker compose up -d
docker compose ps
docker exec rabbitmq-cleanup-lab rabbitmq-diagnostics -q ping
```

Open `http://127.0.0.1:15672` and sign in with `labuser` / `labpass`. These are illustrative credentials for a local learning machine; never use this password on shared networks or production.

### 7.1. Declare Topology

In the **Management UI**:

1. Under **Exchanges**, create exchange `lab.cleanup.events`, type `direct`, `Durable=true`, `Auto-delete=false`.
2. Under **Queues and Streams**, create queue `lab.cleanup.alpha` (`Durable=true`) and queue `lab.cleanup.beta` (`Durable=true`). Use **classic** type for this lab and leave no consumers running during setup.
3. Back in exchange `lab.cleanup.events`, add bindings:
   - Destination queue `lab.cleanup.alpha`, routing key `lab.alpha`.
   - Destination queue `lab.cleanup.beta`, routing key `lab.beta`.
4. Open each queue page and record `Ready=0`, `Unacked=0`, `Consumers=0`.

We now have:

```mermaid
flowchart TB
  E["Direct exchange: lab.cleanup.events"]
  E -->|"lab.alpha"| A["Queue: lab.cleanup.alpha"]
  E -->|"lab.beta"| B["Queue: lab.cleanup.beta"]
```

### 7.2. Publish Sample Data

On the `lab.cleanup.events` exchange page, use **Publish message**:

- Publish three times with routing key `lab.alpha` and payloads `alpha-1`, `alpha-2`, `alpha-3`.
- Publish twice with routing key `lab.beta` and payloads `beta-1`, `beta-2`.
- Keep consumers stopped during this initial check.

Inspect via UI or CLI:

```shell
docker exec rabbitmq-cleanup-lab rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
```

Wait briefly for stats to update. In an isolated environment with no consumers, expect:

| Queue | Ready | Unacked | Consumers |
|---|---:|---:|---:|
| `lab.cleanup.alpha` | 3 | 0 | 0 |
| `lab.cleanup.beta` | 2 | 0 | 0 |

If the counts differ, check the exchange, bindings, routing keys, vhost, whether a consumer is connected, and whether messages actually routed. **Do not proceed with deletion steps** until you understand the baseline state.

## 8. Experiment 1 — Purge Only One Queue

We currently have three messages in `lab.cleanup.alpha` and two in `lab.cleanup.beta`.

In the Management UI, open **Queues and Streams → lab.cleanup.alpha**, find **Purge Messages**, and confirm. Button names/locations vary slightly across UI versions.

Equivalent via CLI (pick **one method** to perform a single purge):

```shell
docker exec rabbitmq-cleanup-lab rabbitmqctl purge_queue -p / lab.cleanup.alpha
```

Re-check:

```shell
docker exec rabbitmq-cleanup-lab rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
```

**Expected results:**

| Resource | Before Purge | After Purge |
|---|---|---|
| `lab.cleanup.alpha` | Exists, Ready=3 | **Still exists**, Ready=0 |
| `lab.cleanup.beta` | Exists, Ready=2 | **Still exists**, Ready=2 |
| `lab.cleanup.events` | Exists | **Still exists** |
| Both bindings | Exist | **Still exist** |
| Docker named volume | Exists | **Still exists** |

Publish one more message `alpha-4` to `lab.cleanup.events` with routing key `lab.alpha`. Because the binding was untouched, `lab.cleanup.alpha` again holds one Ready message. This directly proves that **purge clears existing Ready messages without stopping new messages from routing into the queue**.

> **Reading results note:** if a consumer holds Unacked messages or a publisher keeps sending, Ready can remain non-zero even after a purge. That is behavior to analyze, not necessarily a broken purge command.

## 9. Experiment 2 — Delete a Queue While Keeping the Exchange and Other Queues

At the end of Experiment 1, `lab.cleanup.alpha` still exists and may hold `alpha-4`. Verify no consumers are attached to the queue, then open it in the Management UI and click **Delete**.

Or via CLI:

```shell
docker exec rabbitmq-cleanup-lab rabbitmqctl delete_queue -p / lab.cleanup.alpha
```

Verify:

```shell
docker exec rabbitmq-cleanup-lab rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
docker exec rabbitmq-cleanup-lab rabbitmqctl list_exchanges -p / name type
```

**Expected results:**

| Resource | After Deleting Queue A |
|---|---|
| `lab.cleanup.alpha` | **Gone from queue list** |
| Message `alpha-4` previously in A | Gone |
| Binding `lab.alpha` → A | Gone |
| `lab.cleanup.beta` and `beta-1`, `beta-2` | Still present |
| `lab.cleanup.events` | Still present |
| User `labuser`, vhost `/`, Docker volume | Still present |

If you continue publishing with routing key `lab.alpha` when no matching binding remains, RabbitMQ may route the message to no queue. With an AMQP 0.9.1 publisher, you can set the `mandatory` flag and handle returned messages to detect unroutable publishes; **publisher confirms alone do not prove successful routing**.

### 9.1. Variant: Conditional Deletion

While a queue still exists, RabbitMQ offers these flags:

```shell
docker exec rabbitmq-cleanup-lab rabbitmqctl delete_queue -p / lab.cleanup.beta --if-empty --if-unused
```

Run this **only after verifying** the queue is eligible for removal; in our experiment, `lab.cleanup.beta` still holds two Ready messages, so `--if-empty` fails. That is the **expected behavior**, not an error to bypass by blindly dropping the flags.

To continue observing, inspect the metrics, deliberately purge `lab.cleanup.beta` if clearing all test messages is your goal, and then run conditional deletion:

```shell
docker exec rabbitmq-cleanup-lab rabbitmqctl purge_queue -p / lab.cleanup.beta
docker exec rabbitmq-cleanup-lab rabbitmqctl delete_queue -p / lab.cleanup.beta --if-empty --if-unused
```

Remember: the CLI's `if-empty` checks for zero **Ready** messages and is no substitute for checking Unacked. Always check both consumers and Unacked before deleting.

### 9.2. When to Delete the Exchange?

Once the test queues are deleted, custom exchange `lab.cleanup.events` still exists. When no bindings or publishers rely on it anymore, remove it via **Management UI → Exchanges → lab.cleanup.events → Delete**.

The HTTP API also offers an exchange-deletion endpoint; this lesson prefers the UI so you can inspect bindings directly. Never delete exchanges shared across multiple lessons or applications.

## 10. Experiment 3 — Down Then Up: Named Volume Retains State

To see the effect clearly, **recreate** at least one queue and one message in the Management UI—for instance durable queue `lab.cleanup.persist` with payload `keep-me` sent through the default exchange using routing key `lab.cleanup.persist`.

Record the queue state and inspect the attached volume:

```shell
docker inspect rabbitmq-cleanup-lab --format "{{json .Mounts}}"
docker volume ls
```

Expect a volume named something like `rabbitmq-cleanup-lab_rabbitmq_data` mounted at `/var/lib/rabbitmq`. If you see a bind mount or different volume, adjust your expectations to match your actual setup.

Stop and remove the Compose container/network:

```shell
docker compose down
docker volume ls
```

Observe: the volume **remains**. Recreate the container:

```shell
docker compose up -d
docker exec rabbitmq-cleanup-lab rabbitmq-diagnostics -q ping
docker exec rabbitmq-cleanup-lab rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged
```

**Expected results:** durable queue `lab.cleanup.persist` and the persistent message stored in the volume remain, provided the broker received and persisted the message before stopping. When publishing via the UI, ensure persistent delivery mode and proper confirmation if rigorously testing durability; merely seeing the message in the UI before stopping is not a substitute for publisher confirm testing.

This demonstrates that **removing a container does not remove a named volume**. Also note that running Java/Spring apps can recreate topology on startup, so always verify no concurrent clients are running.

## 11. Experiment 4 — Down -v: Resetting the Lab Broker State

This is the widest-impact step. Run it only when certain **everything in RabbitMQ under this Compose project is disposable test data**.

Before executing, verify:

1. You are in the **exact directory** containing `compose.yml` with `name: rabbitmq-cleanup-lab`.
2. `docker compose config` shows the expected `rabbitmq` service and `rabbitmq_data` named volume.
3. `docker inspect rabbitmq-cleanup-lab --format "{{json .Mounts}}"` points to where the broker stores data.
4. `docker volume ls` shows the volume belonging to the right project.
5. No other lesson, container, or user shares that broker or volume.
6. You do not need to keep any queues, DLQs, test events, users, policies, or historical data.

Then, inside your **dedicated lab's** Compose directory, run:

```shell
docker compose down -v
docker volume ls
```

Observe: the Compose-managed `rabbitmq_data` volume is gone. Reinitialize:

```shell
docker compose up -d
docker exec rabbitmq-cleanup-lab rabbitmq-diagnostics -q ping
docker exec rabbitmq-cleanup-lab rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged
docker exec rabbitmq-cleanup-lab rabbitmqctl list_exchanges -p / name type
```

**Expected results:** the custom `lab.cleanup.*` queues and exchanges created earlier are gone. RabbitMQ still shows **system and default exchanges**; a "clean broker" does not mean an empty exchange list. The default lab user is initialized from the new Compose environment variables.

Key takeaways:

- `down -v` removes **all volumes scoped to the Compose project per Compose rules**; there is no "delete just one queue" option.
- If a Compose file defines multiple services with separate volumes, `down -v` may also delete data from **the other services** in the project. Keeping the RabbitMQ lab in an isolated project limits the blast radius.
- It does not delete external volumes or host bind-mount folders.
- Once a volume is removed there is no "undo"; recovery is only possible from pre-existing backups via a proper restore procedure.

## 12. Equivalent Operations via HTTP API and Java

Beyond the Management UI and CLI, RabbitMQ exposes a management HTTP API for queue operations.

### 12.1. HTTP API: Distinguishing Two DELETE Paths

In this lab, the default `/` vhost must be URL-encoded as `%2F`.

**Read queue state before deleting**:

```shell
curl -u labuser:labpass \
  "http://127.0.0.1:15672/api/queues/%2F/lab.cleanup.alpha"
```

**Purge a queue**, keeping the queue and topology:

```shell
curl -u labuser:labpass -X DELETE \
  "http://127.0.0.1:15672/api/queues/%2F/lab.cleanup.alpha/contents"
```

**Delete the queue itself**:

```shell
curl -u labuser:labpass -X DELETE \
  "http://127.0.0.1:15672/api/queues/%2F/lab.cleanup.alpha"
```

**Conditionally delete a queue** (only when no Ready messages and no consumers exist, per API-supported conditions):

```shell
curl -u labuser:labpass -X DELETE \
  "http://127.0.0.1:15672/api/queues/%2F/lab.cleanup.alpha?if-empty=true&if-unused=true"
```

The `curl` commands above use Bash-style line continuation (Linux, macOS, Git Bash, WSL). In Windows PowerShell, use `curl.exe` on a **single line**; in PowerShell 5.x, `curl` may be aliased to `Invoke-WebRequest`, so `-u`/`-X` will not behave like GNU curl.

The HTTP API requires the Management plugin enabled and proper permissions. Never call DELETE endpoints on live environments just to "see if they work." Run GET first to verify queue name and vhost, then run GET/list queues afterward.

**Recognizing paths:**

| HTTP Method and Endpoint | Meaning |
|---|---|
| `GET /api/queues/%2F/lab.cleanup.alpha` | Inspect a queue's state |
| `DELETE /api/queues/%2F/lab.cleanup.alpha/contents` | **Purge Ready messages** in the queue |
| `DELETE /api/queues/%2F/lab.cleanup.alpha` | **Delete the queue** |
| `DELETE /api/exchanges/%2F/lab.cleanup.events` | **Delete the exchange** |
| `DELETE /api/queues/%2F/lab.cleanup.alpha?if-empty=true&if-unused=true` | Conditionally delete the queue |

This is why you cannot interpret a "DELETE" HTTP call from the HTTP method alone: you must read the **endpoint/resource path** and query parameters.

### 12.2. AMQP 0.9.1 Java Client

With the `com.rabbitmq:amqp-client` dependency and a `Channel` connected to the right vhost, the corresponding operations are:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;

public class LabCleanupOperations {
    public static void purgeLabQueue(Channel channel) throws Exception {
        AMQP.Queue.PurgeOk result =
                channel.queuePurge("lab.cleanup.alpha");

        System.out.println(
                "Messages purged: " + result.getMessageCount());
    }

    public static void deleteLabQueue(Channel channel) throws Exception {
        AMQP.Queue.DeleteOk result =
                channel.queueDelete("lab.cleanup.alpha");

        System.out.println(
                "Messages affected by delete: " + result.getMessageCount());
    }
}
```

These are **two alternative operations** for learning the difference—do not run them back-to-back if you want to observe purge leaving the queue intact. The Java client needs an active connection and sufficient permissions. Deleting a queue via the Java API does not delete the Docker volume or broker either.

In Spring AMQP, `RabbitAdmin` offers `purgeQueue(...)` and `deleteQueue(...)`; the operations are analogous, though you should verify parameters, reply wait modes, and project deployment policies. Never put cleanup calls inside `@PostConstruct` or production startup hooks: a routine restart could accidentally wipe data.

## 13. Situations That Commonly Mislead Observations

### 13.1. Ready Keeps Rising Right After Purge

Common causes are a publisher still sending, a consumer returning Unacked deliveries to the queue, or an app republishing retries. Stop lab traffic sources, wait for state to settle, and inspect `Ready`, `Unacked`, and `Consumers`.

### 13.2. Queue Reappears Right After Delete

Check whether application startup calls `queueDeclare` or Spring `RabbitAdmin` auto-declares it. If so, the application recreated the queue. To verify a truly empty deletion, stop topology-declaring apps first.

### 13.3. Messages Remain After `docker compose down`

That is the **expected behavior** when the broker uses a named volume holding durable metadata and persistent messages. `down` removes containers/networks; it keeps named volumes by default.

### 13.4. Messages Remain After `docker compose down -v`

Check whether you ran in the **right Compose project**, whether the broker mounts an **external volume or bind mount**, or whether an app restarted and republished/redeclared afterward. Never blindly delete extra unknown volumes; inspect mounts and the actual project first.

### 13.5. Deleting One Queue Does Not Reduce Another Queue's Count

A single message can be routed to multiple queues via bindings. Each queue tracks its own deliveries; deleting queue A does not remove copies routed to queue B.

### 13.6. Trying to "Clear a DLQ" by Purging

Purging a DLQ means **discarding failed messages awaiting investigation**. Before deleting, confirm root causes are fixed, any messages needing replay have been captured, and no audit evidence is needed. Purging a DLQ holding strictly synthetic test data may be fine; for business DLQs, follow triage and audit procedures.

### 13.7. Expecting Purge to Free Disk Space Immediately

Broker disk usage does not necessarily drop byte-for-byte immediately after purging. Storage engines, segment logs, compaction, checkpoints, snapshots, and queue types govern when space is reclaimed. With **quorum queues** in particular, unacked deliveries and log segments can defer disk reclamation. Monitor disk usage over time and never run `down -v` to "free disk" on a cluster holding data you need.

## 14. Cleaning Up Labs with Retries, Dead-Lettering, Quorum Queues, and Clusters

Choose cleanup order based on dependencies and required evidence.

| Lab Type | What to Check Before Cleaning Up | Appropriate Approach |
|---|---|---|
| **Exchanges / bindings / routing** | Do other queues share the exchange? | Delete only lab queues and exchanges after confirming no dependencies remain |
| **Publisher confirms** | Any unconfirmed or unroutable publishes? | Wait or capture confirm/return results; clear test messages afterward |
| **Consumer acks** | Any Unacked deliveries held by a paused consumer? | Disconnect that test consumer and check redelivery before purging |
| **Retries / DLQ** | Does the DLQ still hold data for debugging/replay? | Preserve needed evidence; purge only disposable test messages |
| **Quorum queues** | Replicas/leader, log segments, unacked messages? | Use supported queue purge/delete; do not judge by instant disk drop |
| **Load limiting / flow control** | Is a producer still pumping traffic? | Stop publishing, let queues drain, then purge or delete |
| **TLS, users, permissions** | Would wiping config break other lessons? | Modify/delete only lab users or policies; do not reset a shared volume |
| **Multi-node clusters** | Is data spread across multiple nodes/volumes? | Use cluster admin and backup/restore workflows; wiping one node's volume is not a cluster-wide delete |

**Especially for quorum queues:** purge and delete are supported operations, yet logically clearing messages does not immediately delete all log segment files. In a cluster, deleting a single node's local volume is not how you delete a distributed queue and can break node/cluster behavior. Reserve `down -v` strictly for an **isolated single-node lab** whose volume contents are disposable.

## 15. Safe Cleanup Routine for Every Study Session

Before running any delete operation, walk through six questions:

1. **What is the target?** Note the exact `vhost`, queue/exchange, Compose project, and container/volume.
2. **What cleanup level is intended?** Ready messages only, the queue, just the exchange, or the whole lab broker?
3. **Who is connected?** Could a publisher or consumer recreate messages/queues right after deletion?
4. **Is any data still needed?** DLQs, retries, outbox, graded test messages, or logs to analyze?
5. **Are any resources shared?** Could an exchange, vhost, Compose project, or volume serve another lesson?
6. **Do you have verification criteria?** Do you know the expected pre/post state for `Ready`, `Unacked`, queue/exchange lists, and volumes?

Cleanup workflow for a simple lab:

```mermaid
flowchart TD
    A["Verify lab resources<br/>and stop related producers/consumers"] --> B{"Cleanup goal?"}
    B -->|"Delete Ready messages only"| C["Purge queue"]
    B -->|"Remove queue and bindings"| D["Delete queue"]
    B -->|"Remove dedicated exchange"| E["Delete exchange<br/>after checking dependencies"]
    B -->|"Reset lab broker"| F{"Confirmed isolated<br/>Compose project/volume?"}
    F -->|"Yes"| G["docker compose down -v"]
    F -->|"Unsure"| H["Stop; inspect mounts and project"]
    C --> I["Re-read Ready / Unacked"]
    D --> J["Verify queues and bindings"]
    E --> K["Verify remaining exchanges and queues"]
    G --> L["docker compose up -d;<br/>verify fresh state"]
```

### Read-Only Commands to Run Before and After

```shell
# Check queues in the default vhost:
docker exec rabbitmq-cleanup-lab rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers

# Check exchanges:
docker exec rabbitmq-cleanup-lab rabbitmqctl list_exchanges -p / name type

# Check bindings:
docker exec rabbitmq-cleanup-lab rabbitmqctl list_bindings -p /

# Check volumes mounted into the container:
docker inspect rabbitmq-cleanup-lab --format "{{json .Mounts}}"

# Verify existing volumes on the Docker host:
docker volume ls
```

Management UI metrics refresh periodically. Re-read multiple times if necessary and distinguish **the cleanup command completing** from **producers/consumers creating new state**.

## 16. Practice Exercises

### Exercise 1 — Predicting State

Given queue `q.orders` with 10 Ready messages, 3 Unacked, and 1 running consumer:

1. If you purge right now, which messages are removed? Is the consumer canceled?
2. If the consumer disconnects after the purge, why might Ready increase again?
3. If you delete the queue instead of purging, how do its bindings and source exchange change?
4. If the setup uses `down` with a named volume, are durable queues preserved?
5. If you run `down -v` on a volume declared `external: true`, is that volume's data automatically deleted?

**Self-check hints:** purge affects Ready messages; Unacked messages follow the ack/redelivery lifecycle. Deleting a queue removes the queue and its bindings without deleting the exchange. Named volumes preserve data across `down`; external volumes are not removed by `down -v`.

### Exercise 2 — Choosing the Right Cleanup Level

| Requirement | Appropriate Action |
|---|---|
| Clear 50,000 load-test messages while keeping the queue and topology to retest | **Purge** the test queue after stopping publish/consume flows |
| Remove queue `lab.temp.email` and all of its messages | **Delete queue** after verifying nothing else shares it |
| Remove exchange `lab.tmp.events` while other queues still hold messages | **Delete exchange** once no publishers or bindings depend on it; other queues remain intact |
| Shut down the lab for the day and resume tomorrow with existing data | **Stop** or **Down** keeping the named volume |
| Reinitialize a single-node broker in a dedicated Compose project from scratch | **Down -v** after verifying the exact volume and confirming data is disposable |
| Inspect failed messages sitting in a DLQ | **Do not purge before triage/replay** |

### Exercise 3 — Writing a Verification Report

After finishing the four experiments, record:

```text
Compose project: rabbitmq-cleanup-lab
Broker container: rabbitmq-cleanup-lab
Vhost: /

Before purge:
  alpha Ready=3, Unacked=0
  beta  Ready=2, Unacked=0

After purging alpha:
  alpha still exists? ...
  alpha Ready/Unacked: ...
  beta still holds 2 messages? ...

After deleting alpha:
  alpha still exists? ...
  binding lab.alpha still exists? ...
  exchange lab.cleanup.events still exists? ...
  beta still exists? ...

After compose down / up:
  named volume still exists? ...
  durable queue/persistent message still exists? ...

After compose down -v / up:
  old volume still exists? ...
  previously created queues/exchanges still exist? ...
  did any app auto-redeclare them? ...
```

A thorough report does not stop at "ran command"; it compares **before and after state** against the cleanup objective.

## 17. Takeaways and References

- **Purge queue:** deletes **Ready** messages in the queue while keeping the queue, exchange, and bindings; does not delete Unacked deliveries awaiting ack.
- **Delete queue:** deletes the queue, its messages, and its bindings; does not delete exchanges, other queues, or Docker volumes.
- **Delete exchange:** deletes the routing point and its bindings; messages already routed into queues stay there.
- **Compose down:** stops and removes project containers/networks; **keeps named volumes by default**. Whether data recovers depends on storage and message durability.
- **Compose down -v:** removes volumes scoped to the Compose project per Compose rules; wipes all lab RabbitMQ state stored on those volumes. No general rollback exists.
- **A cleanup is only operationally complete once verified:** Ready, Unacked, queues, bindings, exchanges, and volumes must all match the intended goal.

Official documentation for further reading:

1. [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): lifecycle, properties, and queue types.
2. [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): distinguishing `DELETE /api/queues/{vhost}/{name}/contents` and `DELETE /api/queues/{vhost}/{name}`.
3. [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `purge_queue`, `delete_queue`, `list_queues`.
4. [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management): UI for managing topology and messages.
5. [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): what actually triggers dead-lettering.
6. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): purging/deleting quorum queues and log-based storage.
7. [Docker — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): container, network, and volume removal policies.
8. [Docker — Compose Quickstart](https://docs.docker.com/compose/gettingstarted/): example showing named volumes persisting across `down` and removed by `down -v`.

Cleanup operations belong to **resource lifecycle management**, not business error handling. Mastering each command's exact scope ensures your upcoming RabbitMQ labs on routing, publisher confirms, acknowledgements, retries, dead-lettering, quorum queues, security, and cluster operations yield reliable test results.
