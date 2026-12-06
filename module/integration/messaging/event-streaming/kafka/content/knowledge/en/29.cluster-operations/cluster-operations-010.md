# Deleting Topics, Deleting Groups, and Pre-Operation Verification Checks

Deleting a topic and deleting a consumer group are two distinct administrative operations, yet both can destroy the ability to replay data or resume from a previous position. Deleting a topic removes its data logs and topic metadata. Deleting a group removes its group metadata and committed offsets. Before running either command, verify the right cluster, exact resource, absence of active dependent workloads, and an appropriate recovery plan.

Do not confuse topic deletion with retention/compaction, and do not confuse group deletion with offset resets. Retention deletes old segments per policy; compaction retains the latest state per key; offset resets move a group's read position; deleting a group removes the group's committed progress. Choosing the wrong operation can lose data or cause consumers to unexpectedly replay or skip records.

## 1. Distinguishing Topics, Consumer Groups, and Offsets

Kafka stores records in topics divided into partitions. Consumer groups store reading progress as committed offsets per topic-partition. These resources are related but have independent lifecycles.

| Resource | What it stores | Effect of deletion |
|---|---|---|
| Topic | Partition logs, records, topic configuration, and metadata | Topic data is no longer served; cannot replay from the deleted topic |
| Consumer group | Group metadata, membership state, and committed offsets | Consumers lose committed progress; group may be recreated when clients with the same group ID reconnect |
| Committed offset | Position a consumer has acknowledged processing | Resetting or deleting offsets alters where consumers resume reading |
| Topic retention | Rules to retain/delete segments by time or size | Removes old data per policy; topic still exists |
| Log compaction | Retains latest record per key and tombstones per policy | Topic still exists; per-key history is compacted |

Topics store data; groups store consumption progress. Deleting a group does not delete records in topics. Deleting a topic is also not a proactive way to delete all existing groups.

## 2. Deleting a Topic Differs from Retention and Compaction

Kafka has several mechanisms that cause data to disappear:

| Mechanism | Scope | Topic still exists? | Can removed data be re-read? |
|---|---|---|---|
| Delete topic | Entire topic | No, after deletion completes | Not from that topic |
| Time-based retention | Old segments | Yes | No, once segments are deleted |
| Size-based retention | Old segments when size limit exceeded | Yes | No, once segments are deleted |
| Compaction | Older versions of keys | Yes | Full history not guaranteed |
| Tombstone | Removes key state in compacted topics after retention window | Yes | Prior state recovery not guaranteed |

Example:

~~~properties
cleanup.policy=delete
retention.ms=604800000
retention.bytes=-1
~~~

This configuration retains segments per retention policy; it does not delete the topic after seven days. Similarly, `cleanup.policy=compact` does not delete the topic, but compacts logs by key.

Choose retention/compaction when managing record lifecycles. Use topic deletion only when the resource/topic is no longer needed and all data has been handled per storage policy.

## 3. Deleting a Consumer Group Differs from Resetting Offsets

Deleting a group removes group metadata and the group's committed offsets. Resetting offsets only changes the read position of the group for one or more topic-partitions.

| Need | Appropriate operation |
|---|---|
| Permanently remove an unused group | Delete consumer group |
| Let consumers replay a topic from the beginning | Reset offsets to earliest |
| Skip backlog and read only new data | Reset offsets to latest |
| Move specific partitions to explicit positions | Reset offsets to specified offsets |
| Remove all topic data | Delete topic, after verifying dependencies and backups |
| Remove only old records per policy | Adjust retention or compaction accordingly |

If you only need to replay one topic, do not unnecessarily delete the entire group. A group may hold offsets for multiple topics; deleting the group wipes progress across all of them, not only the topic under investigation.

## 4. Topic Deletion Is a Destructive Operation

When a topic is deleted, Kafka removes topic metadata and associated partition logs. Once deletion completes, consumers can no longer read historical data from that topic. Recreating a topic with the same name creates a brand-new lifecycle and does not restore old logs.

Before deleting, answer:

- Does the topic hold data required for business, audit, or legal retention?
- Which producers are writing to the topic?
- Which consumer groups are reading the topic?
- Do Kafka Connect sources/sinks, Kafka Streams, MirrorMaker, or other pipelines reference the topic?
- Is the topic an internal topic or changelog/repartition topic?
- Is there a replica, archive, object storage export, or replayable source?
- Do ACLs, schema contracts, or dashboards/alerts depend on the topic?
- Is deletion covered by a ticket/change window and approved by the owner?

Never delete Kafka or platform internal topics just because their names start with an underscore. Topics like `__consumer_offsets`, `__transaction_state`, Connect config/offset/status topics, and Kafka Streams changelog/repartition topics serve critical operational and recovery roles.

## 5. Verifying the Right Cluster Before Running Commands

Running a delete command against the wrong bootstrap server can destroy resources in staging or production unintentionally. Never rely on shell variable names or your current terminal tab to assume which cluster you are targeting.

Verification checklist:

1. Cross-check bootstrap servers against the approved inventory/environment.
2. Check the security protocol and `command-config` file in use.
3. Confirm responding brokers belong to the intended cluster using cluster identifiers in operational procedures.
4. Check the authenticated principal and its ACL permissions.
5. Re-read the exact resource name from the ticket/manifest character by character.
6. Avoid wildcards, regexes, or unreviewed auto-generated lists.
7. Run describe/list commands first and save outputs as preflight evidence.

Example checking broker endpoints:

~~~bash
kafka-broker-api-versions.sh \
  --bootstrap-server kafka-prod-1:9092 \
  --command-config admin.properties
~~~

This checks broker connectivity and API versions; by itself it does not prove an endpoint is production or staging. Cross-check endpoint/cluster identity against an authoritative configuration source.

### No dry-run for topic/group deletion

`kafka-topics --delete` and `kafka-consumer-groups --delete` lack a universal dry-run mode comparable to `reset-offsets --dry-run`. Describe/list commands serve as verification steps, not deletion simulations. Run delete only after preflight and approval are complete.

## 6. Preflight for Topics

Before deleting a topic, capture its state:

~~~bash
# Check topic existence and partitions/leaders/replicas/ISR
kafka-topics.sh \
  --bootstrap-server kafka-prod-1:9092 \
  --command-config admin.properties \
  --describe \
  --topic orders.events

# Check topic configuration and overrides
kafka-configs.sh \
  --bootstrap-server kafka-prod-1:9092 \
  --command-config admin.properties \
  --entity-type topics \
  --entity-name orders.events \
  --describe \
  --all

# List topics to cross-check exact name
kafka-topics.sh \
  --bootstrap-server kafka-prod-1:9092 \
  --command-config admin.properties \
  --list
~~~

Record exact topic name, partition count, replication factor, leader/replica/ISR per partition, `cleanup.policy`, `retention.ms`, `retention.bytes`, `min.insync.replicas`, and key overrides. Also record recent throughput, last write timestamp, ACLs, and dependent producers/consumers/connectors/Streams apps.

A topic with no new records for a few hours is not necessarily abandoned. It may be a long-term archive topic, seasonal topic, or topic awaiting replay.

## 7. Finding Consumer Groups Using a Topic

List groups:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-prod-1:9092 \
  --command-config admin.properties \
  --list
~~~

Describe a specific group:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-prod-1:9092 \
  --command-config admin.properties \
  --describe \
  --group payments-service
~~~

Output shows topic-partition, committed offset, log end offset, lag, and consumer ID/host depending on group state. To inspect membership:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-prod-1:9092 \
  --command-config admin.properties \
  --describe \
  --group payments-service \
  --members \
  --verbose
~~~

One group may subscribe to multiple topics. When deleting a topic, assess the impact on the entire application and subscriptions; when deleting a group, remember committed offsets for all topics the group reads will be lost.

No single list-groups command proves a topic has no consumers across all pipelines. Cross-check consumer groups, Kafka Connect, Kafka Streams, MirrorMaker, service configs, and organizational telemetry.

## 8. Confirming a Consumer Group Is Stopped

An active consumer group typically has state `Stable` and active members. To delete a group safely, first stop every consumer instance using that group ID and confirm the group has no active members.

Check state:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-prod-1:9092 \
  --command-config admin.properties \
  --describe \
  --group payments-service \
  --state
~~~

Check members:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-prod-1:9092 \
  --command-config admin.properties \
  --describe \
  --group payments-service \
  --members \
  --verbose
~~~

Proceed only when the group is `Empty` with zero active members per broker state. `Dead` or nonexistent groups differ from `Empty`; verify the output and group ID before deciding.

### Why must consumers be stopped first?

If the group still has members, the broker may reject group deletion. If consumers are only partially stopped or a deployment auto-restarts, the group can transition back to `Stable` immediately after preflight. Coordinate with the workload owner, scale deployments to 0 or stop services per runbook, and re-verify right before deletion.

For Kafka Streams, `application.id` ties into both the consumer group and internal topics. Never delete the group or internal topics while the Streams application is running or still needs state recovery.

## 9. Verifying Permissions and Broker Configuration

Deleting topics and groups requires appropriate permissions. With Kafka ACLs, confirm the principal holds `DELETE` on the corresponding resource plus any administrative permissions required by the authorizer/version.

Example listing topic ACLs:

~~~bash
kafka-acls.sh \
  --bootstrap-server kafka-prod-1:9092 \
  --command-config admin.properties \
  --list \
  --topic orders.events
~~~

Checking ACLs for a GROUP resource:

~~~bash
kafka-acls.sh \
  --bootstrap-server kafka-prod-1:9092 \
  --command-config admin.properties \
  --list \
  --group payments-service
~~~

Check the effective broker configuration `delete.topic.enable`. For broker ID 1, for example:

~~~bash
kafka-configs.sh \
  --bootstrap-server kafka-prod-1:9092 \
  --command-config admin.properties \
  --entity-type brokers \
  --entity-name 1 \
  --describe \
  --all
~~~

If brokers disallow topic deletion, delete requests may be rejected or topics may not be removed as expected. Check effective broker configs across relevant brokers using the cluster/version's config mechanism, not just stale config files in a repository.

For group deletion, confirm `DELETE` permission on the `GROUP` resource and verify the CLI principal matches the principal approved for the operation.

Never grant `ALL` or `super.users` just to bypass an authorization error. If permissions are missing, halt and request proper authorization through established procedures.

## 10. Deleting a Topic via Kafka CLI

Once preflight, approvals, and producer/consumer verification are complete, run:

~~~bash
kafka-topics.sh \
  --bootstrap-server kafka-prod-1:9092 \
  --command-config admin.properties \
  --delete \
  --topic orders.events
~~~

This submits a request to delete the exact topic `orders.events`. Never run this against internal topics or topics without owner confirmation.

### Deleting multiple topics

If multiple topics must be deleted, list each exact name in the change record and verify each separately. Do not pass wildcards like `orders.*` expecting the Kafka CLI to expand them. The Kafka CLI expects explicit topic names.

Never loop deletions over an unreviewed input file. A list-generation bug can wipe out topics en masse.

### Topic deletion may not finish immediately

Topic deletion is cluster-coordinated, and log segment cleanup on brokers can happen asynchronously. Meanwhile, the topic may still appear in metadata or the CLI may report it marked for deletion. Do not immediately recreate a topic with the same name; wait until deletion finishes and metadata stabilizes.

If the topic fails to disappear, check `delete.topic.enable`, broker/controller health and metadata quorum, whether brokers holding replicas are online, authorization, and broker logs. Never delete log directories directly on the filesystem instead of using the Kafka delete API; manual filesystem actions leave metadata and replica states inconsistent.

## 11. Deleting a Consumer Group via Kafka CLI

Once all consumer members have stopped and the group is confirmed `Empty`:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-prod-1:9092 \
  --command-config admin.properties \
  --delete \
  --group payments-service
~~~

This deletes group metadata and committed offsets for `payments-service`. It does not delete records in topics the group consumed.

If the group has active members, the broker may reject the request. Do not repeatedly retry delete while deployments keep restarting consumers. Stop the workload, confirm `Empty` state, and only then re-run.

### What happens if consumers start again?

If a new consumer connects with the same group ID, the group may be recreated. Because committed offsets were deleted, consumers apply `auto.offset.reset` when no valid offset exists:

| `auto.offset.reset` | Behavior when no valid committed offset exists |
|---|---|
| `earliest` | Starts from the earliest retained offset |
| `latest` | Starts from the end of the log when offsets are resolved |
| `none` | Throws an error if no valid offset exists |

`auto.offset.reset` never overrides existing valid committed offsets. After group deletion, however, consumers can restart according to this setting. Deleting a group can therefore cause consumers to reprocess a huge backlog or skip older data depending on configuration.

## 12. Deleting a Group Does Not Delete Topic Data

Committed offsets are stored in the internal `__consumer_offsets` topic. Kafka manages group metadata and offset records internally. Deleting a group removes the group and its committed progress; records in business topics remain per retention/compaction policies.

Example:

~~~text
Topic: orders.events
  Partition 0: records 0..5000
  Partition 1: records 0..4200

Group: orders-analytics
  orders.events-0 committed offset = 4900
  orders.events-1 committed offset = 4100

Delete group orders-analytics
  -> group's committed offsets are deleted
  -> orders.events keeps records per retention
  -> group may be recreated when consumers connect
~~~

Never delete `__consumer_offsets` to delete a single group. It is a shared internal topic across groups; deleting it impacts consumption progress cluster-wide.

## 13. When You Only Want to Reset Offsets

If the goal is replaying data while preserving the group, use `--reset-offsets`. Start with `--dry-run`:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-prod-1:9092 \
  --command-config admin.properties \
  --group payments-service \
  --topic orders.events \
  --reset-offsets \
  --to-earliest \
  --dry-run
~~~

Inspect output per partition carefully. Once scope is verified and approved, re-run with `--execute`:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-prod-1:9092 \
  --command-config admin.properties \
  --group payments-service \
  --topic orders.events \
  --reset-offsets \
  --to-earliest \
  --execute
~~~

Offset reset requires the group to have no active consumers per CLI/broker rules. Stop consumers first, verify state, dry-run, review results, and only then execute.

Other options include `--to-latest`, `--to-offset`, `--to-datetime`, or `--shift-by`; verify `--help` for your Kafka release and inspect every partition carefully. `--shift-by` can produce out-of-range offsets if unchecked.

## 14. Deleting Topics and Groups with AdminClient

The Kafka Admin API lets administrative applications delete topics and groups. Use a dedicated administrative service account, finite timeouts, and log requests/results.

### Delete topic

~~~java
Properties props = new Properties();
props.put(
    AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
    "kafka-prod-1:9092,kafka-prod-2:9092"
);
props.put(
    "security.protocol",
    "SASL_SSL"
);
// Add SASL/TLS credentials via secret manager or config provider.

String topicName = "orders.events";

try (AdminClient admin = AdminClient.create(props)) {
    DeleteTopicsOptions options =
        new DeleteTopicsOptions().timeoutMs(30_000);

    DeleteTopicsResult result =
        admin.deleteTopics(List.of(topicName), options);

    result.topicNameValues()
        .get(topicName)
        .get(35, TimeUnit.SECONDS);
}
~~~

This is an API example; import `AdminClient`, `AdminClientConfig`, `DeleteTopicsOptions`, `DeleteTopicsResult`, `List`, `Properties`, and `TimeUnit`. Never hard-code credentials in source code. Future completion indicates API request success; still verify metadata/topic lists and log cleanup on the cluster.

### Delete consumer group

~~~java
try (AdminClient admin = AdminClient.create(props)) {
    DeleteConsumerGroupsResult result =
        admin.deleteConsumerGroups(
            List.of("payments-service")
        );

    result.deletedGroups()
        .get("payments-service")
        .get(30, TimeUnit.SECONDS);
}
~~~

The group must satisfy broker deletion requirements, notably zero active members. Catch and classify exceptions such as active group, authorization failure, timeout, or coordinator unavailable. Never retry indefinitely when preflight conditions are unmet.

### Why verify after Admin API calls?

The Admin API returns per-resource results. Afterward, administrative applications should still list topics/groups to confirm removal, describe resources if any remain, check broker/controller logs if deletion is pending, and record timestamps, principals, clusters, and outcomes in audit/change records.

Never rely solely on a method returning without post-verification.

## 15. Race Conditions During Deletion

Deletion runs concurrently with producers, consumers, and controllers. Common race conditions:

| Race | Consequence | Prevention |
|---|---|---|
| Producers keep writing while topic is deleted | Produce errors; topic may be auto-recreated if enabled | Stop producers and disable/control auto topic creation per policy |
| Consumers auto-reconnect during group deletion | Group recreated or deletion rejected | Stop all instances and disable autoscaling first |
| Topic recreated before deletion completes | Metadata conflicts or mixing old/new topics | Wait until deletion completes before recreating |
| Deployment rollback starts old group | Group metadata reappears | Update deployment/config and confirm no workloads remain |
| Script targets wrong bootstrap server | Deletes resource on wrong cluster | Verify cluster identity and review commands |
| Two operators run delete concurrently | Unclear outcome, messy audit | Enforce change locks/ownership with one operator |

If brokers enable auto topic creation, producers can accidentally recreate a topic right after deletion. Manage `auto.create.topics.enable` and provisioning workflows to prevent unintended topics.

## 16. Internal Topics and Resources Not to Delete Arbitrarily

Some topics are not ordinary business data:

| Internal topic/resource | Role | Risk if deleted |
|---|---|---|
| `__consumer_offsets` | Stores consumer group offsets/metadata | Broadly disrupts many groups across the cluster |
| `__transaction_state` | Stores transaction coordinator state | Severely disrupts transaction processing/recovery |
| Kafka Connect config topic | Stores connector configurations | Loses cluster connector configs |
| Kafka Connect offset topic | Stores source connector offsets | Connectors may re-snapshot/re-read or resume from wrong position |
| Kafka Connect status topic | Stores connector/task statuses | Loses operational state |
| Kafka Streams changelog topic | Restores state stores | State recovery can fail or require full rebuild |
| Kafka Streams repartition topic | Repartitions records by key | Topology may process incorrectly or fail recovery |

Never delete internal topics to clean up clutter or fix a broken consumer group. Use Admin APIs/CLIs and dedicated Kafka Connect/Streams/platform runbooks when resetting applications.

## 17. Recovery and Rollback Capabilities

Topic deletion has no direct undo. Once deletion completes, recreating the same name creates an empty resource. Recoverability depends on copies or alternate data sources:

- Mirror cluster or topic replicas in another system.
- Exported archives/object storage.
- Replayable database/outbox/source of truth.
- Snapshots or backups with tested restores.
- Downstream event stores with independent copies.

Before deleting a critical topic, prove restore/replay feasibility and estimate recovery time. Never treat replication factor as a backup; replicas protect availability within a cluster, not against valid delete commands applied by the controller to all replicas.

Group deletion can usually be recovered by recreating the group and resetting offsets as planned, though old committed offsets do not return automatically. To preserve progress, export/record offsets beforehand:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-prod-1:9092 \
  --command-config admin.properties \
  --describe \
  --group payments-service
~~~

Save output containing topic, partition, and current offset into the change record. If recovery is needed, recreate the group and reset to recorded offsets after verifying the log start offset still exists.

## 18. Safe Topic Deletion Runbook

~~~mermaid
flowchart TD
    A[Receive topic deletion request] --> B[Verify cluster and topic name]
    B --> C[Describe topic/config/ACLs]
    C --> D[Identify dependent producers, consumers, and connectors]
    D --> E{Owner confirmed and backup/replay ready?}
    E -->|No| X[Stop, clarify first]
    E -->|Yes| F[Stop read/write workloads]
    F --> G[Check delete.topic.enable and ACLs]
    G --> H[Review exact delete command]
    H --> I[Delete topic]
    I --> J[Verify topic is gone]
    J --> K[Audit and notify owner]
~~~

Steps:

1. Receive ticket/change specifying topic name, cluster, owner, rationale, and timing.
2. Verify endpoint/cluster identity and administrative principal.
3. Describe topic, configs, partitions, RF, ISR, and ACLs.
4. Identify all producer/consumer/Connect/Streams/MirrorMaker dependencies.
5. Confirm retention/legal hold, backup, and replay plan.
6. Stop producers, consumers, and related pipelines per runbook.
7. Check `delete.topic.enable` and `DELETE` ACL.
8. Review command with explicit topic name; no wildcards.
9. Execute delete once.
10. List/describe repeatedly until topic disappears and metadata stabilizes.
11. Check producer/consumer errors, connector/Streams status, and alerts.
12. Save before/after outputs, executor, and timestamp in the change record.

## 19. Safe Consumer Group Deletion Runbook

~~~mermaid
flowchart TD
    A[Receive group deletion request] --> B[Verify cluster and group ID]
    B --> C[Describe offsets, topics, and state]
    C --> D[List active members]
    D --> E{Group Empty and owner confirmed?}
    E -->|No| X[Stop or halt workloads first]
    E -->|Yes| F[Save offsets if recovery needed]
    F --> G[Check DELETE ACL]
    G --> H[Delete group]
    H --> I[Verify group is gone]
    I --> J[Check consumers do not recreate it]
~~~

Steps:

1. Verify exact cluster and group ID.
2. Describe group, committed offsets, topic subscriptions, and state.
3. List members/hosts/client IDs.
4. Identify any service/deployment/autoscaler that might recreate the group.
5. Stop all consumer instances and confirm group is `Empty`.
6. Export offsets if recovery might be needed.
7. Verify `DELETE` ACL on the group.
8. Execute group deletion.
9. List/describe again to confirm the group is deleted.
10. Monitor to detect unintended group recreation.
11. If consumers are re-enabled, verify `auto.offset.reset` and replay plan.

## 20. Lab Exercise

Create topic `lab.orders`, a producer, and consumer group `lab.orders-reader` on a test cluster:

1. Produce several records into the topic.
2. Consume part of the records using group `lab.orders-reader`.
3. Describe the topic to record partitions/replicas/configs.
4. Describe the group to record committed offsets and lag.
5. Reset offsets with `--dry-run`; compare output before executing.
6. Stop the consumer and confirm the group is `Empty` with an empty member list.
7. Delete the group in the lab; verify the topic and records remain intact.
8. Restart the consumer with the same group ID and `auto.offset.reset=earliest`; observe replay.
9. Recreate the group with `auto.offset.reset=latest`; observe the different starting offset.
10. Stop producers/consumers and delete the topic in the lab.
11. List topics to confirm deletion completed.
12. Recreate the topic with the same name and verify it is a new topic with zero old records.

Never run lab exercises on production clusters or shared team clusters.

## 21. Pre- and Post-Operation Checklists

### Before deleting a topic

- [ ] Cluster identity and bootstrap servers verified.
- [ ] Topic name matched character-for-character against ticket/owner.
- [ ] Topic is not an internal topic.
- [ ] Partitions, RF, ISR, and topic configs inspected.
- [ ] Producer, consumer, connector, Streams, and MirrorMaker dependencies identified.
- [ ] Retention/legal hold and backup/replay verified.
- [ ] Workloads stopped or properly coordinated.
- [ ] `delete.topic.enable` and `DELETE` ACL verified.
- [ ] Exact delete command reviewed.

### Before deleting a group

- [ ] Cluster and group ID verified.
- [ ] Offsets and topic-partition list recorded.
- [ ] Owner/deployment/autoscaler identified.
- [ ] All members stopped; group state is `Empty`.
- [ ] Offsets saved if recovery may be needed.
- [ ] `auto.offset.reset` behavior understood if consumers restart.
- [ ] `DELETE` ACL verified.

### After deletion

- [ ] List/describe confirms resource is gone.
- [ ] No producer/consumer unintentionally recreates the resource.
- [ ] Downstream services/connectors/Streams show no new errors.
- [ ] Alerts and dashboards checked.
- [ ] Before/after outputs and executor recorded in the change record.

## 22. Common Misconceptions

- **Topic deletion is like retention:** deletion removes the entire topic; retention only removes old segments per policy.
- **Compaction deletes topics:** compaction only compacts logs by key; the topic remains.
- **Deleting a group deletes records:** group deletion removes metadata/offsets; topic records remain.
- **Deleting a topic deletes all consumer groups:** topics and groups are independent resources; inspect/handle groups according to their own goals.
- **Offset reset requires deleting the group:** offsets can be reset on an existing group after stopping consumers.
- **Empty group means no one uses it anymore:** deployments can restart and recreate the group; confirm with the owner and check autoscalers.
- **After deleting a group, consumers automatically read from the beginning:** starting position depends on `auto.offset.reset` and remaining log start offsets.
- **CLI delete has dry-run:** topic/group delete commands have no universal dry-run; describe/list is the preflight step.
- **Delete command returning means all files are immediately cleaned:** deletion and physical cleanup can be asynchronous; verify afterward.
- **Replication is backup:** topic deletion applies across all cluster replicas; independent archives/replicas are needed for recovery.
- **You can delete `__consumer_offsets` to reset one group:** it is a shared internal topic and must never be treated as a single group.
- **Recreating a topic with the same name restores data:** the new topic contains none of the deleted logs.

Deleting topics and deleting consumer groups are distinct operations, yet both require preflight checks, owner confirmation, and post-operation verification. Topic deletion affects data logs; group deletion affects membership metadata and committed offsets. When your goal is only replay, consider resetting offsets; when managing data lifecycles, examine retention/compaction. Execute deletion only after verifying the right cluster/resource, dependencies, backup/replay options, workload state, and administrative permissions.
