# Adjusting Offsets via the Admin API with Safe Operational Conditions

The Kafka Admin API allows administrative applications to read and modify committed offsets of a consumer group without starting a consumer to read data. In Java, `AdminClient` provides operations such as `listConsumerGroupOffsets()`, `describeConsumerGroups()`, and `alterConsumerGroupOffsets()`.

Changing offsets is an administrative operation that directly affects where consumers resume reading. Moving offsets backward can cause the application to reprocess events; moving offsets forward can cause the application to skip unprocessed events. Therefore, before calling the alteration API, you must stop consumers, confirm the group has no active members, validate target offsets, and save the initial state for verification or rollback.

This lesson explains how to read, plan, apply, and verify offset changes using the Java Admin API, along with operational conditions, common errors, and integration into administrative workflows.

## 1. What is a consumer group offset?

Kafka stores committed offsets per topic-partition and consumer group. A committed offset is the next position the group will read when resuming from that checkpoint.

For example, group `orders-service` committed offset 120 for partition 0 of topic `orders`. The next consumer in the group will resume from position 120. Offset 120 does not mean the last processed record was 120; with sequential reading, the previously processed record usually had offset 119.

A group can have different offsets across partitions:

| Topic | Partition | Committed offset |
|---|---:|---:|
| `orders` | 0 | 120 |
| `orders` | 1 | 98 |
| `orders` | 2 | 205 |

Adjusting an offset modifies the checkpoint Kafka stores for the group. It does not edit, delete, or move records inside the partition log.

## 2. When do offsets need to be adjusted?

Common administrative scenarios:

- **Replaying a range of data:** consumers misprocessed events due to an application bug and need to replay events from an earlier offset.
- **Skipping data already handled by another process:** a range of records was processed or reconciled externally, and operators want to advance the checkpoint to a new position.
- **Incident recovery:** a group needs to start from an identified checkpoint after data investigation.
- **Testing or drills:** creating a test group and adjusting offsets to observe replay behavior.
- **Synchronizing checkpoints with another system:** only when a well-defined procedure maps external state to Kafka offsets.

Do not alter offsets merely to zero out consumer lag. Lag is a signal to investigate; jumping offsets to the end of the log can hide unprocessed data and lose business side effects.

## 3. Safety preconditions before calling the Admin API

### 3.1. Stop consumers in the group

Before modifying offsets, stop all consumers participating in the target group. This includes:

- Application instances running in Kubernetes, VMs, containers, or hosts.
- Manually run consumers or consumers in test environments.
- Processes automatically restarted by a Deployment, systemd, supervisor, or job scheduler.
- Temporary consumers sharing the same group ID started by another operations team.

If you stop only one instance while an orchestrator restarts it or another instance remains running, the group can remain active and modifying offsets will be unsafe.

### 3.2. The group must be empty

`alterConsumerGroupOffsets()` requires the consumer group to have no active members. If the group still has members, the broker may reject the request with `GroupNotEmptyException`.

Use `describeConsumerGroups()` to check state. Proceed only when the group state is `EMPTY`. If the group is rebalancing, stable, or still has members, stop consumers and wait for the group to transition to `EMPTY`, then check again.

With static membership, a consumer can remain retained in the group for a period after its process disconnects. Do not rely on the process having stopped to conclude the group is empty; confirm the state via the broker.

### 3.3. Identify the exact topic, partition, and target offset

Before applying, know:

- Exact group ID.
- Target topic and partition(s).
- Current committed offset.
- Earliest retained offset (log start/beginning offset).
- Current end offset (log end offset).
- Target offset and the business justification for that value.

The target offset must fall within the valid range of the partition at application time. In principle, the read position can lie between the earliest retained offset and the log end offset. A target offset equal to the log end offset means consumers start at the end of the log as of the check time. Offsets older than log start may no longer be readable due to retention; offsets beyond log end are not valid positions for existing data.

Logs can change between checking and applying, especially if retention continues deleting segments. Therefore, check the offset range close to execution time and verify again after altering.

### 3.4. Save old checkpoints and prepare a recovery plan

Before editing, export or record the original committed offsets per partition. Document:

- Execution timestamp and operator.
- Cluster/bootstrap endpoint and environment.
- Group ID, topic, and partition.
- Pre-change offset and target offset.
- Reason, ticket, or related business approval.
- How to restore if the outcome differs from expectations.

Saving the old checkpoint allows resetting offsets back if needed. However, if consumers already ran and produced side effects after the change, restoring old offsets can cause events to be reprocessed. Downstream systems still require idempotency.

## 4. Key APIs in AdminClient

| API | Purpose |
|---|---|
| `describeConsumerGroups(groupIds)` | Inspect group state and member information |
| `listConsumerGroupOffsets(groupId)` | Read committed offsets per partition |
| `alterConsumerGroupOffsets(groupId, offsets)` | Set new committed offsets for specified partitions |
| `listOffsets(offsetSpecs)` | Fetch beginning/end offsets to validate ranges |
| `deleteConsumerGroupOffsets(groupId, partitions)` | Delete committed offsets for specified partitions |

`alterConsumerGroupOffsets()` sets a specific read position. `deleteConsumerGroupOffsets()` removes the stored checkpoint; when consumers restart, subsequent behavior depends on `auto.offset.reset` if no valid offset remains. These two operations differ and should not be used interchangeably without care.

The Admin API has no `--dry-run` flag equivalent to the CLI offset reset command. Applications must implement their own preview step: read current state, check the group, calculate target offsets, display the plan, and require operator confirmation before calling the alteration API.

## 5. Preparing AdminClient in Java

The examples below use the Kafka Java client. The client library should be compatible with the running brokers.

```java
import java.util.Properties;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.AdminClientConfig;

public class KafkaAdminFactory {
    public static AdminClient create() {
        Properties props = new Properties();
        props.put(
            AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
            "localhost:9092"
        );
        props.put(
            AdminClientConfig.REQUEST_TIMEOUT_MS_CONFIG,
            "30000"
        );

        return AdminClient.create(props);
    }
}
```

In production, configure TLS/SASL security, truststores, or the authentication mechanism used by your organization. Do not hardcode passwords or secrets in source code. The administrative account needs permissions to read group/topic info and alter group offsets per cluster ACL/authorizer rules.

Close `AdminClient` after use to release connections and resources:

```java
try (AdminClient admin = KafkaAdminFactory.create()) {
    // Perform administrative operations here.
}
```

## 6. Reading group state and committed offsets

First, confirm the group is empty:

```java
import java.util.List;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.ConsumerGroupDescription;
import org.apache.kafka.common.GroupState;

public static ConsumerGroupDescription requireEmptyGroup(
        AdminClient admin,
        String groupId
) throws Exception {
    ConsumerGroupDescription description = admin
        .describeConsumerGroups(List.of(groupId))
        .describedGroups()
        .get(groupId)
        .get(30, TimeUnit.SECONDS);

    if (description.state() != GroupState.EMPTY) {
        throw new IllegalStateException(
            "Consumer group must be EMPTY before altering offsets. State: "
                + description.state()
        );
    }

    return description;
}
```

The `EMPTY` state indicates the group has no active consumer members at the moment the broker returned the result. If the group changes state or a new consumer joins after the check, stop that process and re-check immediately before altering.

Read committed offsets:

```java
import java.util.Map;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.consumer.OffsetAndMetadata;
import org.apache.kafka.common.TopicPartition;

public static Map<TopicPartition, OffsetAndMetadata> readGroupOffsets(
        AdminClient admin,
        String groupId
) throws Exception {
    return admin
        .listConsumerGroupOffsets(groupId)
        .partitionsToOffsetAndMetadata()
        .get(30, TimeUnit.SECONDS);
}
```

The result is a map keyed by topic-partition. If a partition has no committed offset yet, it may not appear in the map. Distinguish this case from an offset of 0.

Example displaying current checkpoints:

```java
Map<TopicPartition, OffsetAndMetadata> current =
    readGroupOffsets(admin, "orders-service");

current.forEach((partition, metadata) ->
    System.out.printf(
        "%s-%d -> offset %d%n",
        partition.topic(),
        partition.partition(),
        metadata.offset()
    )
);
```

Do not take one partition's offset and apply it to all partitions. Each partition has an independent log and checkpoint.

## 7. Checking beginning offset and end offset

You can use `AdminClient.listOffsets()` with `OffsetSpec.earliest()` and `OffsetSpec.latest()` to check partition bounds.

```java
import java.util.Map;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.OffsetSpec;
import org.apache.kafka.common.TopicPartition;

public static long readEarliestOffset(
        AdminClient admin,
        TopicPartition partition
) throws Exception {
    return admin.listOffsets(
        Map.of(partition, OffsetSpec.earliest())
    ).partitionResult(partition)
     .get(30, TimeUnit.SECONDS)
     .offset();
}

public static long readLatestOffset(
        AdminClient admin,
        TopicPartition partition
) throws Exception {
    return admin.listOffsets(
        Map.of(partition, OffsetSpec.latest())
    ).partitionResult(partition)
     .get(30, TimeUnit.SECONDS)
     .offset();
}
```

Example validating the target offset:

```java
long earliest = readEarliestOffset(admin, partition);
long latest = readLatestOffset(admin, partition);
long target = 120L;

if (target < earliest || target > latest) {
    throw new IllegalArgumentException(
        "Target offset is outside the current log range: "
            + earliest + " .. " + latest
    );
}
```

`latest` is the end of the log, i.e., the next position after existing offsets as interpreted by the API. If a consumer starts at this position, it does not re-read existing records prior to that position. For topics with transactions and consumers using `isolation.level=read_committed`, understand the difference between log end offset and last stable offset; verify bounds according to the application's isolation semantics.

With log compaction, not every offset number within the range still holds a record. A valid offset may point to a gap left by compaction; the consumer will read the next existing records.

## 8. Changing offsets with alterConsumerGroupOffsets

Example setting partition 0 of topic `orders` to offset 120:

```java
import java.util.Map;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.consumer.OffsetAndMetadata;
import org.apache.kafka.common.TopicPartition;

public static void setGroupOffset(
        AdminClient admin,
        String groupId,
        TopicPartition partition,
        long targetOffset
) throws Exception {
    Map<TopicPartition, OffsetAndMetadata> offsets = Map.of(
        partition,
        new OffsetAndMetadata(targetOffset)
    );

    admin.alterConsumerGroupOffsets(groupId, offsets)
         .all()
         .get(30, TimeUnit.SECONDS);
}
```

Invocation:

```java
TopicPartition partition = new TopicPartition("orders", 0);

try (AdminClient admin = KafkaAdminFactory.create()) {
    requireEmptyGroup(admin, "orders-service");

    long earliest = readEarliestOffset(admin, partition);
    long latest = readLatestOffset(admin, partition);
    long target = 120L;

    if (target < earliest || target > latest) {
        throw new IllegalArgumentException("Target offset is outside log range");
    }

    setGroupOffset(admin, "orders-service", partition, target);
}
```

This snippet is an illustrative example. In real workflows, read and save old offsets, show the plan to operators, check that the group is empty immediately before the operation, and verify results after the API completes. Do not invoke offset alterations from a consumer's record-processing thread; this is a separate administrative task.

If you need to modify multiple partitions, build a map containing the exact approved topic-partitions and target offsets. Do not use a single shared offset across all partitions unless there is a clear business justification.

## 9. Verifying after the change

After the API returns success, read the committed offsets once more:

```java
Map<TopicPartition, OffsetAndMetadata> after =
    readGroupOffsets(admin, "orders-service");

OffsetAndMetadata actual = after.get(partition);

if (actual == null || actual.offset() != target) {
    throw new IllegalStateException(
        "Offset verification failed for " + partition
    );
}
```

Verification must be performed for every modified partition. If a multi-partition operation fails on one entry, do not assume the entire request rolled back. Re-read all partitions in scope to see which ones changed and which did not, and proceed based on the actual state.

After verification:

1. Save the new offset result along with the execution timestamp.
2. Confirm the group is still empty while wrapping up the operation.
3. Restart consumers via a controlled deployment workflow.
4. Monitor the first records read, consumer lag, offset errors, and side effects in target systems.
5. Reconcile results against the approved operational goal.

The new offset only changes the group's read position. It does not prove prior records were processed or that skipped records have no business value.

## 10. Example administrative workflow with preview

Because the Admin API provides no built-in dry-run mode, you can design a two-phase workflow:

**Phase 1 — Preview**

- Receive group ID, partition list, and target offsets.
- Check group state.
- Read current committed offsets.
- Read beginning/end offsets for each partition.
- Validate target offsets within valid bounds.
- Display the planned before/after table and reason for change.
- Record old checkpoints.
- Wait for operator confirmation of the exact cluster, group, and partitions.

Preview example:

| Partition | Current offset | Target offset | Change |
|---|---:|---:|---|
| `orders-0` | 150 | 120 | Re-read from an earlier position |
| `orders-1` | 98 | 98 | Keep unchanged |
| `orders-2` | 205 | 220 | Skip ahead to a new position |

**Phase 2 — Apply**

- Stop or keep stopped all consumers in the group.
- Check that the group is still `EMPTY`.
- Re-check offset ranges.
- Call `alterConsumerGroupOffsets()` for approved partitions.
- Re-read offsets and compare against target values.
- Store an audit record.
- Allow consumer deployment to restart under operational controls.

A preview is only a plan based on state read at that moment. If retention, assignments, or group state change before applying, generate a new preview or halt the operation to re-evaluate.

## 11. What are the consequences of moving offsets backward vs. forward?

| Direction | Example | Consequence |
|---|---|---|
| Move backward | 150 down to 120 | Consumers can re-read records from offset 120 onward |
| Move forward | 150 up to 180 | Consumers skip records from 150 up to before 180 |
| Set to end offset | 150 up to 220 when latest is 220 | Consumers wait for new data after the current end of log |
| Set to earliest | Move to current beginning offset | Consumers re-read from the earliest retained data |

### 11.1. Moving backward: reprocessing events

Moving offsets backward is commonly used when replay is needed. However, an event may already have produced side effects previously, such as charging payment, sending email, or updating order status. If consumers re-read and execute side effects again, the system may suffer duplicate effects.

You need stable event IDs, idempotency keys, unique constraints, or an inbox table to detect already-processed events. If replaying to fix data bugs, identify the record scope and deduplication strategy before changing offsets.

### 11.2. Moving forward: skipping events

Moving offsets forward can skip records the application has never processed. Only perform this after reconciling data or receiving a business decision accepting the skip of that record range.

Record the skipped offset range, affected partitions, reason, and approver. For critical data, archive exports or keep a way to retrieve skipped records for auditing.

## 12. Error handling and race conditions

| Error / situation | Possible cause | Resolution |
|---|---|---|
| `GroupNotEmptyException` | Group still has consumer members or active participants | Stop all consumers, wait for group to become `EMPTY`, then retry |
| `GroupIdNotFoundException` or group not described as expected | Wrong group ID, group has no metadata yet, or wrong cluster | Check bootstrap servers and group ID; verify version behavior |
| `TopicAuthorizationException` | Missing permission to read topic metadata/offsets | Check ACLs and principal permissions |
| `GroupAuthorizationException` | Missing permission to describe or alter the group | Grant appropriate group admin permissions per policy |
| `TimeoutException` | Slow broker/coordinator, disconnect, or request did not finish within deadline | Check cluster health; re-read offsets before deciding to retry |
| Target offset out of range | Offset less than log start or greater than log end | Re-read beginning/end offsets and pick a valid position |
| Inconsistent multi-partition result | Some partitions succeeded while others failed or state changed | Re-read all partitions and plan remediation for remaining ones |
| Consumer restarted before apply | Deployment or operator started the group again | Stop consumers and verify group is `EMPTY` right before altering |

A timeout does not prove the request failed. The broker may have applied the change while the response did not reach the client. Upon timeout, re-read committed offsets before resending the request. If the offset already equals the target value, the operation may have succeeded; if not, check group state and preconditions before deciding to retry.

The Admin API returns results asynchronously. For multiple partitions, track per-partition results or use aggregate results and then read back actual state. Do not assume a multi-partition request is atomic like a transaction spanning all partitions.

## 13. Deleting committed offsets vs. setting offsets

`deleteConsumerGroupOffsets(groupId, partitions)` deletes committed offsets for the specified partitions. The group must also be empty before this operation. When consumers restart, with no valid offset present, they apply `auto.offset.reset` such as `earliest` or `latest`.

Example:

```java
admin.deleteConsumerGroupOffsets(
    "orders-service",
    java.util.Set.of(new TopicPartition("orders", 0))
).all().get(30, TimeUnit.SECONDS);
```

This operation does not mean setting the offset to 0. If the current log start is 500, `auto.offset.reset=earliest` will start from the earliest surviving offset, not offset 0. If configured as `latest`, consumers start at the end of the log per client semantics.

Delete offsets only when the intent is to clear stored checkpoints and let clients apply their reset policy. If you know the exact position to read from, `alterConsumerGroupOffsets()` expresses intent more explicitly.

## 14. Integrating into Spring applications

In Spring Boot applications, you can create an administrative bean based on `AdminClient` or use the Kafka Admin management mechanism appropriate for your Spring Kafka version. An offset-management task should run in a dedicated service/job with caller authentication, audit logging, and precondition checks before applying.

Example client configuration in Spring Boot:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    admin:
      fail-fast: true
```

This configuration illustrates declaring the brokers for Spring's Kafka Admin component; it does not automatically provide a safe offset-reset workflow. The administrative service must still inspect the group, current offsets, and offset ranges, and verify after changes.

Do not invoke offset alterations every time the application starts up. A recurring startup task would repeatedly overwrite checkpoints created by consumers. Trigger it only upon explicit, controlled administrative requests.

## 15. Pre- and post-apply checklist

**Before altering**

- [ ] Correct cluster and bootstrap endpoint.
- [ ] Correct group ID.
- [ ] All consumers in the group stopped.
- [ ] Group state is `EMPTY`.
- [ ] Current committed offsets saved per partition.
- [ ] Beginning/end offsets and target offsets determined.
- [ ] Replay or data-skipping impact evaluated.
- [ ] Operational justification and approval recorded.

**After altering**

- [ ] API completed or state verified after timeout.
- [ ] Committed offsets re-read for every partition.
- [ ] Actual offsets match the plan.
- [ ] Audit record and new checkpoints saved.
- [ ] Consumers restarted in a controlled manner.
- [ ] Lag, processing errors, and side effects monitored after restart.

## 16. Key takeaways

- `alterConsumerGroupOffsets()` modifies committed offsets per topic-partition of a consumer group.
- The group must be in `EMPTY` state; stopping processes is not enough—confirm with the broker that no active members remain.
- The Admin API has no built-in dry-run. Build a preview, save old offsets, and confirm before applying.
- Validate target offsets against current log bounds; retention can shift the beginning offset.
- Moving offsets backward can trigger replay and duplicate side effects; moving forward can skip unprocessed events.
- Timeouts or partial failures must be verified by re-reading committed offsets before retrying.
- `deleteConsumerGroupOffsets()` clears checkpoints so clients apply `auto.offset.reset`; it is not the same as setting a specific offset value.

Adjusting offsets via the Admin API is an administrative operation on consumer group checkpoints. A safe workflow requires stopping consumers, confirming the group is empty, saving previous state, previewing the change scope, and verifying every partition after applying.
