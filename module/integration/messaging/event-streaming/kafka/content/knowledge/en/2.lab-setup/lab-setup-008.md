# Observing Consumer Groups and Offsets with Command-Line Tools

Kafka provides command-line tools to inspect active consumer groups, see which member owns each partition, and check which offset a consumer has committed. The most important command is `kafka-consumer-groups`. The `--describe` output lets you compare committed offsets with log end offsets to estimate consumer lag.

In this lab, you create a topic, run a console consumer with a group ID, send several events, and inspect group state and offsets from a terminal. The examples use a broker at `localhost:9092` and topic `orders`; substitute the broker address, topic name, and group ID for your environment.

## 1. Environment Preparation

You need:

- A running Kafka cluster reachable via a bootstrap server address.
- Kafka command-line tools compatible with your environment's version.
- Permissions to read metadata and consumer groups. Group inspection commands need access to brokers and the group coordinator; secured clusters may require a client config file.
- Three terminal windows to run the consumer, producer, and inspection commands.

The examples below use a single-broker local Kafka instance, so the topic's replication factor is 1. With multi-broker clusters, pick a replication factor that does not exceed the number of active brokers.

Script names by operating system:

| Operating System | Scripts |
|---|---|
| Linux/macOS | `bin/kafka-topics.sh`, `bin/kafka-console-producer.sh`, `bin/kafka-console-consumer.sh`, `bin/kafka-consumer-groups.sh` |
| Windows | `bin\windows\kafka-topics.bat`, `bin\windows\kafka-console-producer.bat`, `bin\windows\kafka-console-consumer.bat`, `bin\windows\kafka-consumer-groups.bat` |

Commands in the lab section use Linux/macOS script names for readability. On Windows PowerShell, run the corresponding script in `bin\windows`, for example:

```powershell
.\bin\windows\kafka-consumer-groups.bat --bootstrap-server localhost:9092 --list
```

If the cluster uses TLS or SASL, create a client configuration file per cluster administration guidance and pass `--command-config client.properties` to administrative commands. Never put passwords or secrets directly into terminal history or shared documentation.

## 2. Creating and Inspecting the Topic

Create a topic with three partitions to observe how the group distributes partitions:

```bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --topic orders --partitions 3 --replication-factor 1
```

Confirm the topic exists and inspect its partitions:

```bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 \
  --describe --topic orders
```

Output usually includes partition, leader, replica, and ISR details. In this lesson, the focus is that the topic has three partitions. Each partition is an independent log with its own offset sequence starting from the current log's offset; there is no single global offset across the entire topic.

If the topic already exists, do not recreate it. Use a separate test topic if you are unsure whether existing data can be used for this lab.

## 3. Starting a Consumer in a Group

Open the first terminal and start the console consumer:

```bash
bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 \
  --topic orders \
  --group orders-observer-lab \
  --consumer-property auto.offset.reset=earliest \
  --consumer-property enable.auto.commit=true \
  --consumer-property auto.commit.interval.ms=1000 \
  --property print.partition=true \
  --property print.offset=true
```

Parameter meanings:

- `--group orders-observer-lab`: the consumer joins the group with this ID. The group ID is the key Kafka uses to store and look up the consumer group's committed offsets.
- `auto.offset.reset=earliest`: if the group has no valid committed offset, the consumer starts from the earliest available offset. This setting does not rewind a group that already has committed offsets back to the start of the topic.
- `enable.auto.commit=true`: the Kafka client periodically commits read positions automatically.
- `auto.commit.interval.ms=1000`: sets the auto-commit interval to one second for this lab.
- `print.partition=true` and `print.offset=true`: prints the partition and offset of each record output by the console consumer.

Keep this terminal open. The consumer joins the group and receives partition assignments after group coordination completes. For a new group, offsets may not appear immediately in describe output until the client has read and committed.

> Auto commit is convenient for lab observation. For business applications, choose a commit strategy based on when processing finishes. Auto commit can record a read position before external side effects have been durably persisted.

## 4. Sending Events to the Topic

Open the second terminal and start the console producer:

```bash
bin/kafka-console-producer.sh --bootstrap-server localhost:9092 \
  --topic orders
```

Enter several lines, each representing one record:

```text
order-1001
order-1002
order-1003
order-1004
order-1005
order-1006
```

Watch the consumer terminal. Each line is printed with its partition and offset, for example:

```text
Partition:2    Offset:0    order-1001
Partition:0    Offset:0    order-1002
Partition:1    Offset:0    order-1003
```

This is illustrative output; the chosen partition depends on the partitioner and producer batching state. Do not assume records will be split evenly across the three partitions. Offsets increase independently within each partition, so multiple partitions can each have a record at offset 0.

## 5. Listing Consumer Groups

Open the third terminal. List groups known to the cluster:

```bash
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 --list
```

If the consumer has joined the group, you will see `orders-observer-lab` in the list. Some groups appear only after metadata or offsets have been stored, depending on group state and Kafka version.

This command lists group IDs only. To view partitions, offsets, and lag, use `--describe`.

## 6. Inspecting Committed Offsets and Consumer Lag

Run:

```bash
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --describe --group orders-observer-lab
```

Illustrative output:

```text
GROUP               TOPIC   PARTITION  CURRENT-OFFSET  LOG-END-OFFSET  LAG
orders-observer-lab orders  0          2               5               3
orders-observer-lab orders  1          3               3               0
orders-observer-lab orders  2          1               4               3
```

Key columns:

| Column | Meaning |
|---|---|
| `GROUP` | Consumer group ID |
| `TOPIC` | Topic the group is reading |
| `PARTITION` | Specific partition of the topic |
| `CURRENT-OFFSET` | Committed offset of the group, i.e., the position from which reading resumes |
| `LOG-END-OFFSET` | End position of the log at query time, i.e., the next offset after currently available log data |
| `LAG` | Difference between log end offset and committed offset |

In the example, partition 0 has committed offset 2 and log end offset 5, so lag is 3. The consumer group has committed position 2 and is roughly three offsets behind the end of the log. Partition 1 has lag 0 at query time. Partition 2 has lag 3.

The committed offset is the next position to read, not the offset of the last processed record. For example, a committed offset of 5 normally means the consumer will resume at offset 5; with sequential reads, the previously processed record was offset 4.

If `CURRENT-OFFSET` or `LAG` displays a dash (`-`), the group has no committed offset for that partition yet or the broker has no offset value to report. Verify whether the consumer has read records and committed. `auto.offset.reset` only decides where to start when no valid offset exists; that setting itself does not commit offsets.

Lag is a useful delta metric for tracking progress, though it does not always equal the exact number of records the application can immediately process. Log compaction, uncommitted transactions, isolation levels, and log changes during the query can affect interpretation. During production investigations, correlate lag with processing throughput, processing latency, and application metrics.

## 7. Inspecting Group State

While the console consumer is still running, check group state:

```bash
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --describe --group orders-observer-lab --state
```

Output typically shows the coordinator, assignment strategy, state, and member count. Exact column names may vary by Kafka version and group protocol.

Common group states:

| State | Meaning |
|---|---|
| `Stable` | Group is stable and members have received assignments |
| `PreparingRebalance` | Group is preparing to redistribute partitions |
| `CompletingRebalance` | Group is completing the rebalance |
| `Empty` | No active consumers remain in the group; committed offsets may still be retained |
| `Dead` | Group metadata has been removed |
| `Unknown` | Broker or tool could not determine a specific state |

Brief rebalance states can be normal when consumers join or leave a group. If a group repeatedly transitions and fails to stabilize, check consumer restarts, heartbeats, processing duration, timeouts, and connection errors.

Stop the console consumer with Ctrl+C and rerun `--state`. The group normally transitions to `Empty` once the broker detects the member has left. Committed offsets can remain stored for the next run to resume.

## 8. Inspecting Members and Partition Assignments

While the consumer is running, run:

```bash
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --describe --group orders-observer-lab --members --verbose
```

This command shows members, client IDs, hosts, assigned partition counts, and detailed assignments. One consumer can own multiple partitions. Within a single group, each partition is assigned to at most one consumer at a time; other groups can still read the same partitions independently.

To observe load sharing:

1. Keep the first consumer running.
2. Open another terminal and launch a second console consumer with the same topic and same group ID.
3. Rerun `--members --verbose`.
4. Observe the member count and the partition list assigned to each member.
5. Stop one consumer and observe the group rebalance and new assignments.

Example command for the second consumer:

```bash
bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 \
  --topic orders \
  --group orders-observer-lab \
  --consumer-property auto.offset.reset=earliest \
  --consumer-property enable.auto.commit=true \
  --consumer-property auto.commit.interval.ms=1000 \
  --property print.partition=true \
  --property print.offset=true
```

Both consumers must use the same group ID to share partitions. If they use different group IDs, they form two independent groups, each with its own read position.

If the number of consumers exceeds the number of partitions, some consumers receive zero partitions. Adding consumers beyond the partition count does not increase read parallelism for that topic within the group.

## 9. Tracking Offsets Across Consumer Stop and Restart

Perform this experiment to see the difference between committed offsets and log end offsets:

1. While the consumer is running, send a few more records from the producer.
2. Wait for the consumer to print the records and wait longer than the configured auto-commit interval.
3. Stop the consumer with Ctrl+C.
4. Run `--describe --group orders-observer-lab` to record committed offsets and lag.
5. Restart the consumer with the same group ID.
6. Observe that the consumer resumes from the committed position rather than automatically re-reading the whole topic.

If a consumer restarts before an appropriate commit occurs, some records may be re-read. This is why applications must understand commit timing and design idempotent processing logic.

Try changing the group ID to `orders-observer-second` and running a new consumer. Since the new group has no committed offsets yet, `auto.offset.reset=earliest` lets it read from the earliest available offset. Two groups can read the same data without affecting each other's committed offsets.

## 10. Previewing Offset Resets

The Kafka CLI can propose new offset positions for a group. This is an administrative operation that can cause consumers to re-read or skip data. First, stop all consumers belonging to the target group; the reset command requires the group to have no active members.

Preview resetting topic offsets to the start of the log:

```bash
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --group orders-observer-lab \
  --topic orders \
  --reset-offsets --to-earliest --dry-run
```

`--dry-run` only previews the proposed offsets without applying changes. Carefully verify the output per partition and confirm the target topic/group before executing. Only if you intentionally want consumers to replay data from the beginning of the log, rerun the command with `--execute`:

```bash
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --group orders-observer-lab \
  --topic orders \
  --reset-offsets --to-earliest --execute
```

After the reset, when consumers in the group restart, they can read records starting from the new positions. `to-earliest` refers to the earliest currently retained log position, not necessarily offset 0 if older data has been deleted by retention. Do not run `--execute` on production groups just to experiment; resetting offsets can trigger reprocessing or skip data depending on the new position.

Common reset options:

| Option | New Position |
|---|---|
| `--to-earliest` | Earliest still-retained offset |
| `--to-latest` | End of the log at reset time |
| `--to-offset N` | Specific offset N |
| `--shift-by N` | Shifts current position by N |
| `--to-datetime YYYY-MM-DDTHH:mm:SS.sss` | Offset corresponding to the specified timestamp |
| `--by-duration PT1H` | Shifts position backward by an ISO-8601 duration |

Always start with `--dry-run`, inspect every partition, and only then consider `--execute`.

## 11. Common Diagnostic Scenarios

| Observation | Possible Cause | What to Check |
|---|---|---|
| Group does not appear in `--list` | Consumer has not joined yet, group has no metadata yet, or pointing at the wrong cluster | Bootstrap server, group ID, consumer process state |
| `CURRENT-OFFSET` is `-` | No committed offset for the partition | Whether the consumer has read records, auto commit is enabled, or commits are failing |
| Lag grows continuously | Producer writes faster than consumer processes, or consumer is blocked | In/out rates, processing time, partition count, external service call errors |
| State repeatedly rebalances | Consumer restarts, disconnects, or fails to poll in time | Consumer logs, heartbeats, `max.poll.interval.ms`, `session.timeout.ms` |
| Some consumers have 0 partitions | More consumers than partitions, or uneven current assignment | Partition count and `--members --verbose` output |
| Consumer re-reads data on restart | Previous run did not commit corresponding offsets | Commit timing, auto commit, commit failures, and idempotency |
| Consumer does not replay from start despite `earliest` | Group already has valid committed offsets | Group ID, current offsets; reset offsets only when intended |

To inspect all groups and offsets in the cluster, you can use:

```bash
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --describe --all-groups
```

This command is useful for cluster-wide checks, though on large clusters it can return extensive output. Filter by group ID when investigating a specific application. On secured clusters, add `--command-config client.properties` to the corresponding admin commands.

## 12. Completing the Lab

You are done when you can perform and explain the following:

- List groups with `--list`.
- Inspect committed offsets, log end offsets, and lag with `--describe --group`.
- Distinguish committed offsets from the offset of a record just printed.
- Check group state with `--state`.
- Inspect consumer members and partition assignments with `--members --verbose`.
- Explain why a new group can start at earliest while a group with existing offsets resumes from its committed offsets.
- Use `--reset-offsets --dry-run` to preview changes and understand the effect of `--execute`.

These inspection commands are the first step in operating Kafka. When lag rises or groups rebalance abnormally, combine CLI outputs with application logs, consumer metrics, and actual processing times to pinpoint the root cause.
