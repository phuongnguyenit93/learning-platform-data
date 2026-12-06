# Resetting Offsets with Admin Tools: Preview Then Execute

## Objectives

Kafka stores committed offsets separately for each consumer group and each topic-partition. When you need to replay data, skip an old backlog, or recover a group after an incident, administrators can modify committed offsets using `kafka-consumer-groups.sh`.

Resetting offsets changes the starting read position of a consumer group. It does not delete records in the topic and does not automatically reprocess data. When consumers start again with the same `group.id`, they resume from the new offsets. Therefore, choosing the wrong offset can cause the application to re-read data and create duplicate side effects, or skip unprocessed data.

This lesson guides you through a safe workflow: stop consumers, inspect current state and offsets, run `--dry-run` to preview the plan, and only then run `--execute`. You will also learn how to export offsets to save a rollback plan.

After this lesson, you will be able to:

- Explain how an offset reset changes the committed position.
- Use `--dry-run` to preview new offsets per partition.
- Choose between `--to-earliest`, `--to-latest`, `--shift-by`, `--to-offset`, `--to-datetime`, or `--by-duration`.
- Scope the reset by topic or partition.
- Export and import offsets via CSV for backup and restoration.
- Verify results after `--execute` and avoid accidental data loss or duplicate processing.

## 1. What Does Resetting Offsets Affect?

Each consumer group stores one committed offset per topic-partition. This is the next position the consumer will read when the group resumes. For example:

| Topic-partition | Current committed offset | Meaning |
|---|---:|---|
| `orders-0` | 120 | Consumer will start from offset 120 |
| `orders-1` | 85 | Consumer will start from offset 85 |
| `orders-2` | 240 | Consumer will start from offset 240 |

If you reset `orders-0` from 120 back to 100, the consumer will re-read records from position 100 that remain retained in the log. If you reset from 120 forward to 150, the consumer skips the offset range before 150.

```mermaid
flowchart LR
    A[Current committed offset: 120] --> B[Admin runs --dry-run]
    B --> C[Review NEW-OFFSET: 100]
    C --> D[Admin confirms plan]
    D --> E[Run --execute]
    E --> F[New committed offset: 100]
    F --> G[Consumer restarts and reads from 100]
```

Resetting offsets only updates the group's position in Kafka metadata. Records remain in the topic according to current retention/compaction settings. Resetting to an older offset cannot recover records already deleted by retention or removed from the log by compaction.

## 2. Prerequisites Before Resetting

Kafka requires consumer instances of the group to be inactive when using `--reset-offsets`. The tool checks group state; a group with active members will not be reset by this procedure.

Before operating:

1. Confirm the exact cluster, environment, and `group.id`.
2. Stop all consumer instances of the group: services, containers, Kubernetes deployments, scheduled jobs, or manual processes.
3. Wait until the group has no active members. Verify state using `--describe --state` and members using `--describe --members`.
4. Record the current committed offsets, log start/end offsets, and lag.
5. Align on the business objective: replay from the start, replay a time range, skip backlog, or revert to a specific offset.
6. Export current offsets so you can restore them if the reset plan is incorrect.

Example group inspection commands:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe --group order-processor --state

bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe --group order-processor --members

bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe --group order-processor
```

The group normally needs to be in `Empty` or `Dead` state with no active members. If consumers are still running, stop the appropriate processes before proceeding; do not attempt to reset concurrently while consumers are reading/committing offsets.

If the cluster uses SASL/SSL, add `--command-config client.properties` to the commands. This file must contain the connection and authentication configuration used by `AdminClient`.

## 3. Basic Syntax: Preview First, Execute After

Command template:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --reset-offsets \
  --group order-processor \
  --topic commerce.orders.events.v1 \
  --to-earliest \
  --dry-run
```

`--dry-run` only computes and displays the plan without modifying committed offsets. This is the default mode in Kafka 4.1 when `--execute` is omitted, but you should specify `--dry-run` explicitly in commands to prevent misunderstanding when reading scripts or operational logs.

Once you have reviewed the `NEW-OFFSET` table and confirmed the exact topics and partitions, re-run the same plan with `--execute`:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --reset-offsets \
  --group order-processor \
  --topic commerce.orders.events.v1 \
  --to-earliest \
  --execute
```

Do not pass `--dry-run` and `--execute` together. `--execute` is the step that actually writes the change to the group's committed offsets.

With a secured cluster:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server kafka.example.com:9093 \
  --command-config client.properties \
  --reset-offsets --group order-processor \
  --topic commerce.orders.events.v1 \
  --to-earliest --dry-run
```

The examples above use Bash on Linux/macOS. On Windows, use `bin\windows\kafka-consumer-groups.bat` with the same parameters. The reset command supports only one consumer group at a time.

## 4. Choosing Topic and Partition Scope

A reset requires an explicit scope:

| Option | Scope |
|---|---|
| `--topic topic-name` | Partitions of the specified topic |
| `--all-topics` | Topics for which the consumer group currently has assignments/offsets; not all topics on the cluster |
| `--topic topic-name:0,1` | Some versions support specifying particular partitions within a topic |

Example resetting only one topic:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --reset-offsets --group order-processor \
  --topic commerce.orders.events.v1 \
  --to-earliest --dry-run
```

Example resetting only partitions 0 and 2 of topic `orders` on a Kafka CLI supporting partition scope syntax:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --reset-offsets --group order-processor \
  --topic orders:0,2 \
  --to-latest --dry-run
```

For multiple topics, you can repeat the `--topic` option depending on CLI version support. Always check the preview output to confirm the exact partition set. If you want different offsets per partition, use `--from-file` instead of a single strategy across the whole scope.

## 5. Offset Reset Strategies

Only one strategy can be chosen per reset. Below are the common options of `kafka-consumer-groups.sh`.

### 5.1. `--to-earliest`: Read from the Start of Retained Log

Sets offsets to the earliest surviving position in each partition:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --reset-offsets --group order-processor \
  --topic orders --to-earliest --dry-run
```

`earliest` is not necessarily offset 0. If retention deleted older segments or compaction removed records, the earliest position can be greater than 0. The consumer will re-read the remaining data starting from the log start offset.

Choose this when you need to replay all data remaining in the topic. Check downstream side effects before executing because previously processed orders or transactions may be re-sent.

### 5.2. `--to-latest`: Skip the Current Backlog

Sets offsets to the log end offset of each partition:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --reset-offsets --group order-processor \
  --topic orders --to-latest --dry-run
```

When the consumer restarts, it reads records appended after the reset position. Records existing before the reset are skipped by this group.

Use this only when the business accepts discarding the old backlog, such as skipping test data or moving the group to process only new data. Do not use `latest` to "fix lag" if pending records still need to be processed.

### 5.3. `--shift-by`: Shift Relative to the Current Committed Offset

Positive values advance offsets forward; negative values move offsets backward:

```bash
# Replay roughly 100 offsets before the current position
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --reset-offsets --group order-processor \
  --topic orders --shift-by -100 --dry-run

# Skip the next 50 offsets
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --reset-offsets --group order-processor \
  --topic orders --shift-by 50 --dry-run
```

`shift-by` is calculated from each partition's current committed offset. If the result falls outside the valid offset range, Kafka clamps it to the available log bounds. Always inspect `NEW-OFFSET` because the offset may be clamped at log start or log end.

Offsets are not guaranteed to be contiguous, especially on compacted or transactional topics. Therefore, shifting `-100` moves back 100 offset units, not necessarily exactly 100 business records.

### 5.4. `--to-offset`: Set a Specific Offset

Sets all partitions in scope to the same numeric offset:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --reset-offsets --group order-processor \
  --topic orders --to-offset 5000 --dry-run
```

`--to-offset` is useful when a target offset has been identified from logs, an incident, or a replay plan. The value is applied to every partition in scope; if each partition needs a different offset, create a CSV and use `--from-file`.

Consumer position is the next offset to read. If a partition has no record at the exact requested offset due to gaps, the consumer will read the next record with a valid offset. Verify that the target offset falls within current log start/end bounds.

### 5.5. `--to-datetime`: Rewind to a Specific Point in Time

Selects offsets corresponding to a timestamp:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --reset-offsets --group order-processor \
  --topic orders \
  --to-datetime 2026-11-20T09:00:00.000 \
  --dry-run
```

The format per Kafka documentation is `YYYY-MM-DDThh:mm:ss.sss`. Kafka looks up offsets by record timestamp, so results depend on the timestamp type and the timestamps written to records by producers/brokers. If the topic uses `CreateTime`, timestamps may be supplied by producers; if it uses `LogAppendTime`, timestamps reflect broker append time.

For a valid timestamp, Kafka looks up the first record position whose timestamp is greater than or equal to the requested time. The timestamp string in the CLI syntax does not carry a separate timezone offset suffix. Align the timezone across operators, the machine running the CLI, and data timestamps; review the preview output before executing. Do not assume this offset always matches the business occurrence time if the payload contains its own `occurredAt` field.

### 5.6. `--by-duration`: Rewind by a Duration from Now

Selects the position corresponding to the current time minus a duration:

```bash
# Start re-reading roughly the last 2 hours
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --reset-offsets --group order-processor \
  --topic orders --by-duration PT2H --dry-run
```

Durations use ISO-8601 format, for example:

| Duration | Meaning |
|---|---|
| `PT15M` | 15 minutes |
| `PT2H` | 2 hours |
| `P1D` | 1 day |
| `P2DT3H` | 2 days 3 hours |

This duration is measured backward from the command execution time, not a fixed calendar interval. When an absolute point in time is needed, use `--to-datetime`.

### 5.7. `--to-current`: Keep Existing Committed Offsets

`--to-current` selects the group's current committed offsets. For partitions without a committed offset, the tool uses the log end offset as the starting point. This option is useful when exporting/backing up current positions or building a consistent offset plan for a scope.

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --reset-offsets --group order-processor \
  --all-topics --to-current --dry-run
```

If the goal is backup, add `--export` and redirect output to a file as shown in Section 7. Do not confuse `--to-current` with `--to-latest`: partitions that already have a committed offset retain their current position instead of jumping to the end of the log.

## 6. Reading Dry-Run Output

The preview typically displays the group, topic, partition, and new offset:

```text
GROUP            TOPIC   PARTITION  NEW-OFFSET
order-processor  orders  0          100
order-processor  orders  1          85
order-processor  orders  2          240
```

Before executing, verify:

- Correct `GROUP` and correct cluster/environment.
- Correct `TOPIC` and all intended partitions.
- `NEW-OFFSET` matches the target for each partition.
- Offsets do not fall outside retained data bounds.
- Replay/skip impact is approved by the business owner.
- Consumer instances remain stopped and no automation is restarting them automatically.

If the output is wrong, adjust the scope or strategy and re-run `--dry-run`. Do not proceed to `--execute` merely because the preview command ran without errors.

## 7. Exporting Current Offsets and Using CSV

Exporting allows you to save an offset plan to CSV. This is a straightforward way to snapshot committed offsets before a reset and prepare a rollback.

### 7.1. Export Current Offsets

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --reset-offsets --group order-processor \
  --all-topics --to-current --dry-run --export \
  > order-processor-before-reset.csv
```

For a single group, the CSV file has columns in the order `topic,partition,offset`, for example:

```csv
orders,0,120
orders,1,85
orders,2,240
payments,0,90
```

The exported file does not need a header row. Keep this file alongside the ticket/change record and do not overwrite it until the reset is complete.

### 7.2. Preview Reset from File

`--from-file` takes per-topic-partition offsets from the CSV, so `--topic` or `--all-topics` is not needed:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --reset-offsets --group order-processor \
  --from-file order-processor-reset-plan.csv \
  --dry-run
```

Verify `NEW-OFFSET` for every line before executing:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --reset-offsets --group order-processor \
  --from-file order-processor-reset-plan.csv \
  --execute
```

For one group, the CSV uses three columns `topic,partition,offset`. If creating the file manually, do not add a header and do not change column order. Using a file exported directly from the Kafka CLI helps avoid formatting errors.

## 8. Executing and Verifying After Reset

Once the preview is approved, run the exact same scope and strategy with `--execute`. For example, replaying the last two hours of data:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --reset-offsets --group order-processor \
  --topic orders --by-duration PT2H --execute
```

After the command finishes:

1. Run `--describe --group order-processor` to read the new committed offsets.
2. Compare `CURRENT-OFFSET` against `NEW-OFFSET` from the preview.
3. Confirm the group still has no unintended consumers.
4. Restart consumers with the correct `group.id`.
5. Monitor application logs, consumer lag, processing rate, and downstream errors.
6. Verify that records are replayed or skipped as planned by the business.

Verification example:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe --group order-processor
```

Resetting offsets does not duplicate records and does not roll back side effects that already happened. If a consumer previously sent emails, created invoices, or updated a database, replay may repeat those actions. Use event IDs, unique constraints, inbox/dedup, or idempotency keys in downstream systems.

## 9. Rollback When a Reset Goes Wrong

If you exported offsets before making changes, you can restore the original positions using `--from-file`:

```bash
# Preview rollback
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --reset-offsets --group order-processor \
  --from-file order-processor-before-reset.csv \
  --dry-run

# Execute rollback after confirming preview
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --reset-offsets --group order-processor \
  --from-file order-processor-before-reset.csv \
  --execute
```

Rollback only restores committed offsets. It does not undo records already processed by the consumer during the replay window and does not delete duplicate side effects written to databases or external systems. Those side effects must be remediated through separate business procedures.

## 10. Common Misconceptions and Risks

| Misconception/Risk | Accurate Understanding |
|---|---|
| Resetting offsets deletes records in the topic | Resetting only alters the group's committed position; retention/compaction still manages data |
| `earliest` is always offset 0 | It is the surviving log start offset; older data may have been deleted by retention |
| `latest` is a fast, safe way to reduce lag | It skips the current backlog for the group; use only when the business accepts dropping data |
| `shift-by -100` replays exactly 100 events | It shifts back 100 offset units; offsets are not guaranteed contiguous |
| `to-datetime` is always business time | It relies on Kafka record timestamp metadata, which may differ from `occurredAt` in payload |
| `auto.offset.reset` will overwrite the newly reset offset | Once a valid committed offset exists, `auto.offset.reset` is not used to replace it |
| Running reset while consumers are active | The tool requires the group to be inactive; stop all instances before resetting |
| Successful preview means offsets changed | `--dry-run` does not persist changes; `--execute` must be used |
| CSV rollback also reverts business state | CSV only restores committed offsets and does not reverse downstream side effects |

### 10.1. Resetting Offsets for Kafka Streams

Kafka Streams manages input offsets, internal topics, and local state stores under `application.id`. Resetting only consumer group offsets can desynchronize input positions from existing state stores or changelogs. When you need to reset an entire Kafka Streams application, use `kafka-streams-application-reset` per Kafka Streams documentation, while properly handling local state directories and internal topics. Do not treat `kafka-consumer-groups.sh --reset-offsets` as a complete reset tool for a Streams application.

## 11. Offset Administration Runbook

An auditable, reviewable change process:

1. **Define objective:** document group, topic/partitions, target offsets, and reason for replay/skip.
2. **Stop consumers:** scale deployment to 0 or stop services/jobs; confirm zero active members.
3. **Capture baseline:** record group state, committed offsets, log start/end offsets, and lag.
4. **Backup:** export current offsets to CSV, naming the file with environment and timestamp.
5. **Preview:** run `--dry-run`; verify every partition and change scope.
6. **Review:** confirm replay/skip impact with data and downstream owners.
7. **Execute:** run the exact previewed command with `--execute`.
8. **Verify:** describe the group, compare committed offsets, and start consumers.
9. **Monitor:** observe lag, duplicates, business errors, and catch-up rate.
10. **Rollback/escalate:** if positions are wrong, use the CSV backup to restore offsets; address any side effects separately if they occurred.

Do not reset multiple groups simultaneously in a single command. The Kafka CLI resets one consumer group at a time; document a separate plan and CSV per group.

## 12. Hands-On Practice and Self-Check

### Lab A — Reset to Earliest with Dry-Run

1. Create topic `offset-reset-lab` with two partitions and send several records.
2. Run consumer group `offset-reset-demo`, process part of the data, and commit offsets.
3. Stop all consumer instances.
4. Run `--describe --state`, `--members`, and `--describe` to record the baseline.
5. Export current offsets using `--to-current --dry-run --export`.
6. Run reset `--to-earliest --dry-run`; note `NEW-OFFSET` for each partition.
7. Only after inspection, re-run the command with `--execute`.
8. Describe the group again and confirm committed offsets changed.
9. Start the consumer and observe the data being re-read.

### Lab B — Replay a Time Range

1. Produce timestamped records continuously for several minutes.
2. Stop the consumer group.
3. Use `--to-datetime` to preview offsets from a specific mark.
4. Compare with `--by-duration PT2M`.
5. Pick one plan, execute, and verify committed offsets.
6. Explain why results can differ if the topic uses `LogAppendTime` instead of `CreateTime`.

### Lab C — Restore Offsets from CSV

1. Export current group offsets.
2. Create a test CSV with different offsets for two partitions.
3. Run `--from-file --dry-run` and check each partition.
4. Execute the plan in the lab.
5. Use the original backup CSV to preview and then roll back.
6. Confirm committed offsets returned to pre-experiment values.

### Self-Check Questions

1. Why must a consumer group be inactive before resetting offsets?
2. How does `--dry-run` differ from `--execute`?
3. Does `--all-topics` apply to every topic on the cluster or only topics the group is using?
4. Does `--to-earliest` guarantee starting from offset 0?
5. What effect does `--to-latest` have on an existing backlog?
6. Does `--shift-by -100` always replay exactly 100 records?
7. Which Kafka record timestamp does `--to-datetime` depend on?
8. When should `--from-file` be used instead of `--to-offset`?
9. What column order does CSV export use for a single group?
10. Does an offset rollback undo side effects that already occurred during replay?
11. Why is a standard offset reset insufficient to reset a Kafka Streams application?

## Conclusion

Offset reset is an administrative operation on a consumer group's committed positions. A safe workflow requires stopping consumers, recording current state, exporting offsets, previewing with `--dry-run`, verifying every partition, and only then executing with `--execute`. Choose the strategy based on the replay or skip objective, verify committed offsets afterward, and monitor downstream to catch duplicates or skipped data. CSV backups help restore read positions, but do not replace business-level rollback mechanisms.

## References

- [Apache Kafka 4.1 — Basic Kafka Operations: Managing Consumer Groups and Resetting Offsets](https://kafka.apache.org/41/operations/basic-kafka-operations/)
- [Apache Kafka — ConsumerGroupCommandOptions source](https://apache.googlesource.com/kafka/+/34d365fd8a8e387e2650e3d9e492403d6bca9064/tools/src/main/java/org/apache/kafka/tools/consumer/group/ConsumerGroupCommandOptions.java)
- [Apache Kafka — ConsumerGroupCommand implementation and CSV reset plan](https://apache.googlesource.com/kafka/+/b6183a41342c765daec9c88f9d2723a221131960/tools/src/main/java/org/apache/kafka/tools/consumer/group/ConsumerGroupCommand.java)
- [Apache Kafka 4.1 — Consumer configuration: auto.offset.reset](https://kafka.apache.org/41/configuration/consumer-configs/)
