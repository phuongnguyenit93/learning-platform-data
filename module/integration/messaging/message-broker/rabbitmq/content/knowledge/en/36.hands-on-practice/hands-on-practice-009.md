# Quorum Queue Experiment on Leader Stop and Loss of Majority

## 1. Objective and Results to Prove

In RabbitMQ, a **quorum queue** uses the Raft consensus algorithm to replicate queue state across multiple nodes. Each queue has a **leader** that receives and coordinates state changes; **followers** store replicas. The leader can change after a failure. A 3-member quorum queue needs at least **2 active and reachable members** to continue confirming changes.

After this hands-on lab, you will be able to:

1. Set up a 3-node RabbitMQ cluster, declare a 3-member quorum queue, and identify the leader/followers.
2. Use a Java AMQP client to send persistent messages and wait for **publisher confirms**; use **manual consumer acknowledgement** to verify the data.
3. Intentionally stop the node holding the leader, observe a new leader being elected, and continue sending messages through a surviving node.
4. Stop one more node to lose majority, observe that new messages cannot receive a successful publisher confirm, then recover and reconcile the data.
5. Distinguish between **a cluster with one running node** and **a quorum queue with majority**, while also understanding the limits of container-stop tests compared to real network partitions.

> Scope: this is a **local lab** using Docker Compose, RabbitMQ 4.1, and Java 17+. The sample passwords and cookie are for lab use only. Do not run commands that stop nodes, delete volumes, or modify the cluster like this on production systems.

### Predictions Before Running

With `N = 3` members, the required majority is `floor(N / 2) + 1 = 2`.

| Scenario | Active queue members | Expectation for leader and writes |
| --- | ---: | --- |
| Normal | 3/3 | Leader exists; publisher receives confirm after commit to majority. |
| Stop one follower | 2/3 | Existing leader can continue operating; publish confirms still succeed. |
| Stop leader | 2/3 | Short interruption while electing a new leader; after election, publish confirms can continue. |
| Stop one more node | 1/3 | No majority; queue cannot commit new messages to confirm success. |
| Restart one node | 2/3 | Majority restored; leader elected/restored and processing resumes. |

**Key point:** messages that received a publisher confirm before a failure are protected according to quorum queue guarantees, provided a majority of members is not permanently lost. A message that has **not** received a confirm has an *uncertain* status from the publisher's perspective: do not assume with certainty that it was stored or lost.

## 2. Environment Setup and Diagram

You need Docker Engine/Docker Desktop with `docker compose`, Java JDK 17+, and Maven 3.9+; allocate at least around 4 GB of RAM for Docker. On Windows, run commands in **PowerShell**; on Linux/macOS run them in the terminal. Verify tools:

```bash
docker version
docker compose version
java -version
mvn -version
```

Create a separate lab directory, for example `quorum-failover-lab`, then create `compose.yaml` inside that directory. You do not need to touch RabbitMQ source code.

```yaml
services:
  rmq1:
    image: rabbitmq:4.1-management
    hostname: rmq1
    environment:
      RABBITMQ_NODENAME: rabbit@rmq1
      RABBITMQ_ERLANG_COOKIE: local-quorum-demo-cookie
      RABBITMQ_DEFAULT_USER: lab
      RABBITMQ_DEFAULT_PASS: lab123
    ports:
      - "5672:5672"
      - "15672:15672"
    volumes:
      - rmq1-data:/var/lib/rabbitmq

  rmq2:
    image: rabbitmq:4.1-management
    hostname: rmq2
    environment:
      RABBITMQ_NODENAME: rabbit@rmq2
      RABBITMQ_ERLANG_COOKIE: local-quorum-demo-cookie
      RABBITMQ_DEFAULT_USER: lab
      RABBITMQ_DEFAULT_PASS: lab123
    ports:
      - "5673:5672"
    volumes:
      - rmq2-data:/var/lib/rabbitmq

  rmq3:
    image: rabbitmq:4.1-management
    hostname: rmq3
    environment:
      RABBITMQ_NODENAME: rabbit@rmq3
      RABBITMQ_ERLANG_COOKIE: local-quorum-demo-cookie
      RABBITMQ_DEFAULT_USER: lab
      RABBITMQ_DEFAULT_PASS: lab123
    ports:
      - "5674:5672"
    volumes:
      - rmq3-data:/var/lib/rabbitmq

volumes:
  rmq1-data:
  rmq2-data:
  rmq3-data:
```

All containers listen for AMQP on internal port `5672`. Your local machine accesses them via `localhost:5672`, `localhost:5673`, and `localhost:5674`, respectively. The management UI opens at `http://localhost:15672` with `lab/lab123` while `rmq1` is running.

```mermaid
flowchart LR
    P["Java publisher / consumer"] --> A["rmq1 · host 5672"]
    P --> B["rmq2 · host 5673"]
    P --> C["rmq3 · host 5674"]
    A <-->|"Raft: log replication"| B
    B <-->|"Raft: log replication"| C
    A <-->|"Raft: log replication"| C
```

Docker Compose creates an internal network so nodes communicate by hostnames `rmq1`, `rmq2`, and `rmq3`. The three nodes share **the same Erlang cookie**, while keeping **separate data/volumes**. Running containers side by side does **not** automatically mean they belong to the same RabbitMQ cluster.

### Start and Form the Cluster

```bash
docker compose up -d
docker compose ps
docker compose exec -T rmq1 rabbitmq-diagnostics -q ping
docker compose exec -T rmq2 rabbitmq-diagnostics -q ping
docker compose exec -T rmq3 rabbitmq-diagnostics -q ping
```

Proceed to the next step only when all three `ping` commands succeed. On first startup, nodes may take longer to become ready; if `ping` fails, check `docker compose logs --tail 80 rmq1` or the log of the corresponding node and try again.

On **fresh nodes with no data to preserve**, join `rmq2` and `rmq3` to `rmq1`'s cluster:

```bash
docker compose exec -T rmq2 rabbitmqctl join_cluster rabbit@rmq1
docker compose exec -T rmq3 rabbitmqctl join_cluster rabbit@rmq1
docker compose exec -T rmq1 rabbitmqctl cluster_status
```

In RabbitMQ 4.1, `join_cluster` automatically prepares the joining node; the old `stop_app/reset/start_app` sequence is unnecessary. **Note:** `join_cluster` wipes local data on the joining node, so only use it when initially building a fresh lab. The `cluster_status` output must show `rabbit@rmq1`, `rabbit@rmq2`, and `rabbit@rmq3` under **Running Nodes**. If you see only one node, stop here and fix the cluster before declaring the quorum queue.

## 3. Build a Java Publisher with Confirms and Consumer with Ack

In the lab directory, create `pom.xml` and `src/main/java/lab/QuorumLab.java`. The program uses the raw RabbitMQ Java Client so learners observe broker acknowledgements directly; in principle, Spring AMQP must also enable publisher confirms and consumer acknowledgements accordingly.

`pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab.rabbitmq</groupId>
    <artifactId>quorum-failover-lab</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.38.0</version>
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

`src/main/java/lab/QuorumLab.java`:

```java
package lab;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

public final class QuorumLab {
    private static final String QUEUE = "lab.quorum.orders";

    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            throw new IllegalArgumentException(
                "Usage: init|send|drain <host-port> [message-id]");
        }

        String action = args[0];
        int port = Integer.parseInt(args[1]);
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("127.0.0.1");
        factory.setPort(port);
        factory.setUsername("lab");
        factory.setPassword("lab123");
        factory.setConnectionTimeout(3_000);
        factory.setHandshakeTimeout(5_000);
        factory.setChannelRpcTimeout(5_000);
        factory.setRequestedHeartbeat(10);
        // Each run is an independent measurement; disable auto-reconnect.
        factory.setAutomaticRecoveryEnabled(false);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            switch (action) {
                case "init" -> {
                    Map<String, Object> options = Map.of(
                        "x-queue-type", "quorum",
                        "x-quorum-initial-group-size", 3);
                    channel.queueDeclare(QUEUE, true, false, false, options);
                    channel.confirmSelect();
                    for (int i = 1; i <= 3; i++) {
                        publishAndConfirm(channel, "before-0" + i);
                    }
                }
                case "send" -> {
                    if (args.length != 3) {
                        throw new IllegalArgumentException("send requires message-id");
                    }
                    channel.confirmSelect();
                    publishAndConfirm(channel, args[2]);
                }
                case "drain" -> {
                    int count = 0;
                    GetResponse delivery;
                    while ((delivery = channel.basicGet(QUEUE, false)) != null) {
                        String id = delivery.getProps().getMessageId();
                        String body = new String(
                            delivery.getBody(), StandardCharsets.UTF_8);
                        System.out.println("RECEIVED id=" + id + " body=" + body);
                        // Ack only after processing/recording the data.
                        channel.basicAck(delivery.getEnvelope().getDeliveryTag(), false);
                        count++;
                    }
                    System.out.println("DRAINED count=" + count);
                }
                default -> throw new IllegalArgumentException("Invalid action: " + action);
            }
        }
    }

    private static void publishAndConfirm(Channel channel, String id) throws Exception {
        AtomicBoolean returned = new AtomicBoolean(false);
        channel.addReturnListener((replyCode, replyText, exchange, routingKey,
                                   properties, body) -> {
            returned.set(true);
            System.err.println("BASIC.RETURN " + replyCode + " " + replyText);
        });

        AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
            .messageId(id)
            .deliveryMode(2) // persistent message
            .contentType("text/plain")
            .build();
        byte[] body = ("order=" + id).getBytes(StandardCharsets.UTF_8);

        // Default exchange routes by queue name; mandatory reports unroutable errors.
        channel.basicPublish("", QUEUE, true, properties, body);
        // 7-second deadline: when quorum is lost, timeout/nack/error is the expected observation.
        channel.waitForConfirmsOrDie(7_000);
        if (returned.get()) {
            throw new IllegalStateException("Message was not routed: " + id);
        }
        System.out.println("CONFIRMED id=" + id);
    }
}
```

The program has three actions: `init` declares the queue and sends three initial messages; `send` sends a user-specified ID; `drain` reads remaining messages from the queue and calls `basicAck` **after** printing/recording the result. With `send`, `basicPublish` only dispatches the request; **only the `CONFIRMED` line after `waitForConfirmsOrDie` succeeds** proves the publisher received confirmation. `mandatory=true` combined with `BASIC.RETURN` detects unroutable messages.

Compile and run the baseline while **all three nodes are alive**:

```bash
mvn -q -DskipTests package
mvn -q exec:java -Dexec.mainClass=lab.QuorumLab -Dexec.args="init 5672"
docker compose exec -T rmq1 rabbitmq-queues quorum_status --vhost / lab.quorum.orders
docker compose exec -T rmq1 rabbitmqctl list_queues name type messages_ready messages_unacknowledged
```

Expected output: three `CONFIRMED id=before-01/02/03` lines, queue `lab.quorum.orders` has type `quorum`, three members, and one leader. `messages_ready` is normally `3` because no consumer has consumed them yet; statistic metrics may have brief update lag. Record the **actual leader** from `quorum_status` rather than guessing from container names. With the default `client-local` policy and the queue created via `rmq1`, the initial leader is usually `rabbit@rmq1`.

If the leader is not on `rmq1`, recreate a clean lab environment or **adjust the node name and connection port** in the leader-stop steps to match the actual `quorum_status` output. Never claim to have tested a leader failure if the stopped node was actually only a follower.

## 4. Experiment A — Stop Leader, Majority Still Intact

**Preconditions:** 3-node cluster running, `quorum_status` shows the queue has 3 members and leader is `rabbit@rmq1`. If the leader is on another node, replace `rmq1` with that node and pick an AMQP port belonging to a **surviving node**.

1. Record the `quorum_status` output, start timestamp, and the three `CONFIRMED` IDs.
2. Stop the container holding the leader (`rmq1` in this example). This simulates a **node failure**, not a pure network partition.
3. Wait for the surviving members to detect the lost leader and elect a new one; inspect `quorum_status` from a surviving node.
4. Send a new message through a surviving node and wait for publisher confirm.

```bash
docker compose stop rmq1
docker compose ps
docker compose exec -T rmq2 rabbitmq-queues quorum_status --vhost / lab.quorum.orders
mvn -q exec:java -Dexec.mainClass=lab.QuorumLab -Dexec.args="send 5673 after-leader-stop-01"
docker compose exec -T rmq2 rabbitmqctl list_queues name type messages_ready messages_unacknowledged
```

**Expected observations:** `rabbit@rmq2` or `rabbit@rmq3` becomes the leader; the remaining surviving node is a follower. After leader election completes, `send 5673 ...` prints `CONFIRMED id=after-leader-stop-01`. The brief interruption during leader election may cause a temporary request failure or timeout; retry **with a new ID** after verifying the leader has stabilized. Clients directly connected to `rmq1:5672` get disconnected and must reconnect to a surviving node; quorum queues do not automatically repair client TCP connections.

Now **recover the old leader** to restore the 3/3 baseline for the next experiment:

```bash
docker compose start rmq1
docker compose exec -T rmq2 rabbitmqctl cluster_status
docker compose exec -T rmq2 rabbitmq-queues quorum_status --vhost / lab.quorum.orders
```

Wait until `quorum_status` indicates all three members are back online. The returning member catches up on missing log entries; the leader **does not have to** move back to `rmq1`. Never assume a restarted old node automatically becomes leader again.

## 5. Experiment B — Lose Majority (2/3 Members Down)

**Preconditions:** all three queue members are back online. We intentionally keep `rmq3` running and stop **both** `rmq1` and `rmq2`. Thus the queue has only `1/3` members: although the remaining node can accept TCP/AMQP connections, it **has no authority to commit new messages on its own**.

```bash
docker compose stop rmq1 rmq2
docker compose ps
docker compose logs --tail 60 rmq3
mvn -q exec:java -Dexec.mainClass=lab.QuorumLab -Dexec.args="send 5674 while-minority-01"
```

For this `send` command, **the correct result is no successful confirmation**. Depending on timing and connection state, the application may receive `basic.nack`, timeout waiting for confirm, a channel/connection error, or a broker-unavailable notice. **Never treat a successful TCP connect, `basicPublish` returning, or container status `Up` as proof that a message was committed.** With the code's 7-second timeout, you can observe an error; timing out is not sufficient to conclude the message was definitely discarded.

Do not delete the queue or run `forget_cluster_node`, `force_boot`, `reset`, or alter quorum membership to "fix" the loss of majority. Those actions alter the consensus problem or risk data loss. This experiment only requires **recovering a previous member**:

```bash
docker compose start rmq2
docker compose exec -T rmq2 rabbitmq-queues quorum_status --vhost / lab.quorum.orders
mvn -q exec:java -Dexec.mainClass=lab.QuorumLab -Dexec.args="send 5673 after-majority-restore-01"
docker compose start rmq1
docker compose exec -T rmq2 rabbitmq-queues quorum_status --vhost / lab.quorum.orders
```

Give the restarted nodes time for leader election/Raft catch-up; if administrative commands time out immediately after `start`, re-check once the node is ready. At `2/3`, the expected result is `CONFIRMED id=after-majority-restore-01`; once `rmq1` returns, all `3/3` members are online.

### Read and Reconcile Messages After Recovery

Read only after quorum has stabilized. Use a running node (for example, `rmq2` on host port `5673`):

```bash
mvn -q exec:java -Dexec.mainClass=lab.QuorumLab -Dexec.args="drain 5673"
docker compose exec -T rmq2 rabbitmqctl list_queues name type messages_ready messages_unacknowledged
```

IDs **that must be found**, provided their corresponding publish calls printed `CONFIRMED` and no other consumer processed them:

```text
before-01
before-02
before-03
after-leader-stop-01
after-majority-restore-01
```

`while-minority-01` is the **unconfirmed** case: whether it appears or not after recovery is **not** a verification of confirmed-message durability. In real production systems, producers must persist publish state, use a message ID/idempotency key, and design safe retries because if a connection drops, an unconfirmed message might still have been persisted. Calling consumer `basicAck` after processing prevents data loss from premature acks; idempotent design is necessary because deliveries can repeat.

## 6. Observation Sheet and Passing Criteria

Record actual observed values instead of copying expected outcomes:

| Checkpoint | Running nodes | Leader from `quorum_status` | Publisher confirm | Related messages |
| --- | --- | --- | --- | --- |
| T0 — before fault | `rmq1, rmq2, rmq3` | `_____` | Succeeded | `before-01..03` |
| T1 — leader stopped | `rmq2, rmq3` | `_____` | Succeeded after re-election | `after-leader-stop-01` |
| T2 — 3/3 restored | `rmq1, rmq2, rmq3` | `_____` | None sent | Membership verification |
| T3 — majority lost | `rmq3` | No leader with quorum | No successful confirm | `while-minority-01` |
| T4 — 2/3 restored | `rmq2, rmq3` | `_____` | Succeeded after stabilization | `after-majority-restore-01` |
| T5 — 3/3 restored | `rmq1, rmq2, rmq3` | `_____` | Reconciled during `drain` | Confirmed IDs |

A lab passes when all of the following evidence is present: (a) the cluster had 3 nodes and the queue was type `quorum` with 3 members; (b) there is evidence of a **leader change** after the leader node stopped; (c) during the 2/3 phase, the application received a successful publisher confirm; (d) during the 1/3 phase, no successful write confirm was received; (e) after recovery, all confirmed messages remain readable via manual ack. Save screenshots or copy console logs containing node names, timestamps, IDs, and outcomes—not just message counts.

### Result Analysis: Self-Check Questions

1. Why can stopping **one** node in a 3-member group still elect a leader, whereas stopping **two** cannot? Write out the majority calculation.
2. If the stopped node is a follower, must a new leader always be elected? Why or why not?
3. Why is completing `basicPublish()` without a publisher confirm insufficient proof that data is safe?
4. After the old leader restarts, why can it remain a follower?
5. If a producer retries when the outcome of an earlier publish is unknown, what must the consumer guard against?
6. Which result in the lab simulates a **node power loss**, and why does it not replace **network partition** testing?

## 7. Common Errors and Troubleshooting

| Symptom | Common cause | Verification / handling in lab |
| --- | --- | --- |
| `join_cluster` fails, `cluster_status` shows only 1 node | Nodes not ready yet, wrong hostname/cookie, or stale volume | Check `rabbitmq-diagnostics -q ping`, hostnames, matching Erlang cookie, and `docker compose logs`; recreate volumes only in a disposable lab. |
| `queueDeclare` does not create 3 members | Cluster does not yet have 3 nodes or queue arguments are wrong | Check `cluster_status` before `init`; inspect `quorum_status`, type `quorum`, and group size 3. |
| After stopping `rmq1`, publisher cannot connect | Still connecting to port `5672` of the stopped node | Switch to `5673` or `5674`; inspect the actual leader before evaluating failover. |
| Sending immediately after leader stop times out | Leader election has not finished yet | Check leader state from a surviving node, then retry with a **new ID**; record the interruption duration. |
| `while-minority-01` does not time out with one uniform error type | Channel or node may reject or hang RPC before the confirm stage | Record the exact error type and timestamp; the criterion is **no successful publisher confirm**. |
| After recovery, message count differs from expectations | Unconfirmed publish, another consumer, or prior `drain` ran | Reconcile by `messageId` against the **confirmed** list rather than inferring from `messages_ready` alone. |

### Cleanup

Once you have saved your evidence, stop the lab environment:

```bash
docker compose down
```

This command preserves named volumes for further inspection. **Only when you intentionally want to delete all test data**, run:

```bash
docker compose down -v
```

## 8. Extending the Experiment

Once you master the two main scenarios, repeat Experiment A with a **follower** (leader stays unchanged), or create a **5-member** quorum queue and calculate the `3/5` threshold: two nodes can stop, while stopping a third loses majority. An advanced step is simulating a network partition with controlled network tooling; in that case, identify **which side holds majority**, because an `Up` node does not mean its quorum queue has authority to commit.

In real operations, additionally measure leader election duration, publisher confirm latency, reconnect counts, unacked deliveries, and redelivery rates. Client design should reconnect across multiple broker addresses or an appropriate load-balanced endpoint, use publisher confirms, manual acknowledgements, and idempotent message processing.

### Reference Documentation

- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): membership, majority, leader election, data safety, publisher confirms.
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): `join_cluster`, node naming, and shared Erlang cookie requirement.
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): behavior when a leader disappears and effects of connectivity loss.
- [rabbitmq-queues CLI](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8): `quorum_status` and quorum queue administrative commands.
- [RabbitMQ Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `confirmSelect`, `waitForConfirmsOrDie`, `basicGet`, `basicAck`.
