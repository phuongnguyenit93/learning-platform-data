# Runbooks, Operational Permissions, and Post-Change Verification

Operating a Kafka cluster is more than running administrative commands. Every change can simultaneously impact availability, durability, ordering, consumer lag, and recoverability. Restarting brokers in the wrong order can cause partitions to lose ISR; reassigning too aggressively can saturate networks and disks; misconfiguring an ACL can block producers or expose data reads; mishandling the KRaft metadata quorum can prevent the cluster from electing a controller.

A runbook enables operators to execute changes in an auditable, repeatable sequence: define scope, authorize the right person, capture a baseline, assess blast radius, execute step by step, observe during execution, verify outcomes, and roll back or halt when anomalies appear. This lesson focuses on operating KRaft-enabled Kafka clusters, covering health checks, rolling restarts, topic/config/ACL changes, partition reassignment, broker/controller maintenance, and post-change procedures.

## 1. Operational Goals and Principles

An operational change is complete only when the system has returned to a stable state with verification evidence. A command returning exit code 0 is not enough to prove success; cluster, partition, consumer, and application health must all be checked afterward.

Core principles:

1. **Least privilege:** accounts hold only the permissions needed for the task and only for the required duration.
2. **Separation of duties:** requesters, approvers, and executors hold distinct roles for risky changes.
3. **One change at a time:** modify one broker, controller, or partition group at a time in a controlled manner.
4. **Baseline before change:** capture pre-change state for comparison.
5. **Observe before proceeding:** advance to the next step only after health gates pass.
6. **Rollback is a planned action:** define stop conditions, recovery steps, and rollback limits before executing.
7. **Audit everything:** record executor, timestamp, commands, results, approvals, and tickets.
8. **Protect metadata and data:** safeguard records, credentials, ACLs, KRaft metadata, and backups.

Do not run multiple risky operations concurrently just to shorten a maintenance window. Kafka provides replication, but replication does not replace disciplined maintenance planning.

## 2. Change Classification and Blast Radius

Classify changes by the number of affected resources, availability risk, data-loss risk, and recovery complexity.

| Level | Examples | Minimum controls |
|---|---|---|
| Low | Describe topic, inspect consumer group, read metrics | Read-only operator, record output |
| Medium | Add ACL for one service, adjust dynamic quota/config on one topic | Change ticket, peer review, snapshot old config, post-change checks |
| High | Increase partitions, reassignment, change retention/cleanup policy, rolling restart | Owner approval, impact assessment, maintenance window, baseline, rollback/forward plan |
| Very high | Change controller quorum, replace broker identity/storage, major version upgrade, metadata recovery | Senior approval, rehearsed runbook, backup/restore plan, dedicated operator, continuous monitoring |

Blast radius analysis must answer:

- Which topics, partitions, consumer groups, principals, and applications are affected?
- How many replicas will move or go temporarily offline?
- Could ISR drop below `min.insync.replicas`?
- Does the change alter partition mapping or key-based ordering?
- Does it affect controller quorum, broker registration, or the metadata log?
- Does it add load to disk, network, CPU, controllers, or KMS?
- If the operation stops midway, what state is the cluster in and what is the next step?

## 3. Roles and Operational Permissions

Never share a single admin account across all people and applications. Separate cluster administration privileges from application data read/write permissions.

| Role | Responsibility | Appropriate permissions |
|---|---|---|
| Requester / service owner | Defines goal, topics/groups, and requested timing | Does not self-grant cluster permissions |
| Change approver | Reviews risk, maintenance window, and rollback | Approves process; does not necessarily run commands |
| Kafka operator | Executes approved cluster operations | Admin/Alter scoped to target resources and time window |
| Security operator | Manages principals, credentials, ACLs, and certificates | Security admin permissions; no default payload read access |
| Application owner | Validates producers/consumers and business flows | Application permissions on owned topics/groups |
| Observer / auditor | Monitors and reviews evidence | Read-only metrics, metadata, and audit logs |
| Break-glass administrator | Handles severe incidents | Elevated time-bound access with emergency approval and full audit |

Rules:

- Every service has its own principal; never share credentials across producers, consumers, and operators.
- Producers get only `WRITE`/`DESCRIBE` on required topics.
- Consumers get only `READ`/`DESCRIBE` on required topics and `READ` on required groups.
- DLT recovery principals get scoped permissions on DLTs; never grant read access to all topics by default.
- For idempotent producers when required by the authorizer, grant `IdempotentWrite` on the `Cluster` resource to that exact principal; never grant full cluster admin rights merely to enable idempotence.
- Operators use personal accounts with MFA/SSO at the admin access layer where supported.
- Credentials expire, rotate regularly, and are revoked when personnel or services no longer need them.
- Never place passwords on command lines, shell histories, tickets, or logs.
- Break-glass privileges must expire automatically and be reviewed after every use.

Kafka ACLs govern permissions by resource such as topic, group, cluster, and transactional ID. ACLs do not filter individual fields within a record. If a consumer has `READ` on a topic, assume it can read the entire key, value, and headers of records in that topic.

## 4. Change Management Workflow

Every change needs a record detailed enough for others to understand what will be done and how success is verified.

### 4.1. Change request

Specify:

- Ticket ID, requester, business owner, and approver.
- Cluster/environment, broker IDs, controller roles, topics, partitions, or principals involved.
- Current state and desired target state.
- Rationale and impact of not executing.
- Blast radius and durability/availability/security risks.
- Execution window, expected duration, and incident communication channel.
- Execution steps and inter-step health gates.
- Stop conditions, rollback, or forward recovery steps.
- Post-change verifier and required evidence.

### 4.2. Before execution

1. Confirm the exact cluster and environment.
2. Confirm the change ticket is approved.
3. Confirm no overlapping incidents or maintenance are active.
4. Capture the health baseline.
5. Back up relevant configs, topics, ACLs, and reassignment states.
6. Check disk, network, CPU headroom, and capacity to absorb added replicas.
7. Check replication factor, ISR, and `min.insync.replicas` of affected topics.
8. Confirm application owners know the schedule and expected behavior.
9. Prepare commands, JSON/properties files, and input file checksums.
10. Open monitoring dashboards and logs before starting.

### 4.3. During execution

- Follow the exact approved sequence.
- Record timestamps and outcomes for each step.
- Never advance to the next step if a health gate fails.
- Monitor offline partitions, under-replicated partitions, ISR shrinks, request latency, disk/network, and consumer lag.
- Stop if metrics breach thresholds or unexplained errors appear.
- Never tweak extra parameters outside the change request to patch a side error without evaluating blast radius.

### 4.4. After execution

- Run all post-change checks in Section 7.
- Compare against pre-change baseline.
- Verify producers/consumers and end-to-end business flows.
- Confirm no unexpected reassignments or background operations remain.
- Save outputs, metric snapshots, logs, ACL/config diffs, and completion time.
- Notify owners per internal procedure.
- Close the ticket or open follow-up items for remaining work.

## 5. Baseline Health Checks Before Any Change

The commands below illustrate Unix shell Kafka CLI usage. Use script extensions and paths matching your installation; on Windows, use the corresponding `.bat` files. Always pass a protected command config file when clusters require TLS/SASL.

Export environment variables in the operational shell:

~~~bash
export BS='kafka-1.example.internal:9093'
export ADMIN_CFG='/run/secrets/kafka-admin.properties'
~~~

Check broker API responsiveness:

~~~bash
kafka-broker-api-versions.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG"
~~~

Check KRaft metadata quorum:

~~~bash
kafka-metadata-quorum.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG" \
  describe --status

kafka-metadata-quorum.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG" \
  describe --replication
~~~

Check topic:

~~~bash
kafka-topics.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG" \
  --describe --topic orders.events
~~~

Check consumer group:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG" \
  --describe --group orders-service
~~~

Check topic configuration:

~~~bash
kafka-configs.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG" \
  --entity-type topics \
  --entity-name orders.events \
  --describe
~~~

Capture at minimum:

| Category | Baseline to save |
|---|---|
| Broker | Broker IDs, listeners, version, API status, and error logs |
| KRaft | Active controller, leader ID, voters, high watermark, and replication lag |
| Partition | Leaders, replicas, ISR, offline partitions, under-replicated partitions |
| Consumer | Group state, members, assignments, current offset, log end offset, lag |
| Storage | Disk usage per broker/log directory, data growth rate |
| Runtime | CPU, heap, GC pauses, network throughput, request handler idle |
| Application | Producer errors/retries, send latency, consumer processing latency and lag |

A cluster can respond to CLI commands yet remain unhealthy: ISR may be shrinking, consumer lag climbing, disks nearly full, or controller metadata replication lagging. Never check only whether broker processes are alive.

## 6. Health Gates: Conditions to Proceed

Set concrete thresholds aligned with cluster SLAs and baselines. Minimum criteria typically include:

- Zero offline partitions.
- Under-replicated partitions equal 0 or are explained and accepted in the change plan.
- ISR of affected partitions meets `min.insync.replicas`.
- Controller quorum has a leader and voter majority; metadata replication lag is not abnormally growing.
- No unplanned disconnected brokers or offline log directories.
- Disk headroom suffices for retention, segment rolling, reassignment, and recovery.
- Producer errors/retries and request latency remain within thresholds.
- Consumer lag is stable or decreasing, not growing unexpectedly.
- No new GC pause spikes, CPU throttling, or network saturation.

If a health gate fails, halt at the nearest safe point. Record current state before choosing rollback or forward recovery.

## 7. Shared Post-Change Checks

After every change, verify against the same criteria and compare with the baseline.

| Item | How to verify | Pass criteria |
|---|---|---|
| Broker availability | Broker API, logs, controller view | Expected brokers registered and responsive |
| KRaft quorum | Metadata quorum status/replication | Leader present, full voters, replication caught up |
| Partition health | Topic describe, JMX metrics | Zero offline partitions; stable ISR |
| Replica health | Under-replicated partitions, ISR | Replicas caught up and not shrinking |
| Producer | Send rate, error rate, retries, latency | No new errors; p95/p99 within thresholds |
| Consumer | Group describe, lag, processing rate | Group stable; lag matches plan |
| Storage | Disk usage, log directory errors | Adequate capacity and zero I/O errors |
| Security | ACL describe/list, auth logs | Principals hold exact intended permissions |
| Business flow | Controlled test event send/receive | Event reaches intended consumer and business confirms |
| Change record | Diffs, command outputs, metrics snapshot | Complete evidence and verifier recorded |

Never send test events containing real data or publish into production topics unless the change plan specifies how test data is isolated and cleaned up.

## 8. Runbook A: Rolling Restart of Brokers

Rolling restarts are commonly used for static config changes, JVM/OS patching, or version-compatible broker upgrades.

### Preconditions before starting

- Maintenance window approved and application owners notified.
- Cluster healthy, zero offline partitions, stable ISR.
- No other reassignment, rolling restart, or upgrade active.
- Replication factor and ISR verified for partitions on target brokers.
- Enough healthy brokers exist to continue serving replicas and requests.
- For combined broker/controller nodes in KRaft, assess quorum impact too; never mechanically apply a broker-only runbook.

If a topic has replication factor 1, partitions on the restarting broker have no replacement replica to keep serving. Either accept downtime in the change plan or raise replication factor beforehand in a separate verified change.

### Executing per broker

1. Pick one broker in the approved order.
2. Confirm partition leaders on that broker have healthy ISR replicas on other brokers.
3. To minimize leadership churn if needed, run planned preferred leader election and monitor load.
4. Stop the broker via the environment's standard service manager/orchestrator.
5. Wait for the broker process to exit cleanly; check logs to confirm shutdown completed.
6. Apply the approved change, such as package or config updates.
7. Start the broker and watch startup logs, registration, and network listeners.
8. Confirm the broker reappears, log directories are online, and replicas begin catching up.
9. Wait for under-replicated partitions to return to baseline and ISR to stabilize.
10. Advance to the next broker only after health gates pass.

### Stop signals

- Broker fails to re-register or crash-loops.
- Offline partitions appear.
- ISR drops unexpectedly or fails to recover.
- Controller quorum loses majority or has no leader.
- Disk/network/request latency breaches thresholds.
- Consumer lag climbs rapidly with no recovery trend.

Never restart the second broker just because the first broker opened its port. Wait for replica catch-up and cluster health gates to clear.

### Rollback

If a broker fails to start with the new package/config, restore the saved package or config file per OS procedure and restart that broker. Never delete log directories or format storage to troubleshoot normal startup errors. If errors involve metadata/version compatibility, stop and escalate; binary downgrades are not always safe after metadata upgrades.

## 9. Runbook B: KRaft Controller Quorum Maintenance

KRaft uses a metadata quorum to elect controllers and replicate the metadata log. Controller voters require majority to keep making progress. For `N` voters, majority is `floor(N/2) + 1`; available voters must always meet majority during maintenance.

Operational rules:

- Distinguish controller-only from combined broker/controller nodes.
- Verify voter set, current leader, and metadata replication before changes.
- Never stop multiple voters simultaneously if doing so breaks majority.
- With three voters, maintain only one voter at a time and wait for it to rejoin quorum before continuing.
- With two voters, losing one voter breaks majority; plan specially and never assume safe rolling restarts.
- Never alter voter membership or cluster identity by manually editing metadata files.
- Never run `kafka-storage.sh format` on storage containing existing metadata/logs as a troubleshooting step.

Check before and after each controller:

~~~bash
kafka-metadata-quorum.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG" \
  describe --status

kafka-metadata-quorum.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG" \
  describe --replication
~~~

Proceed only after leader, voter majority, and metadata replication stabilize. If the quorum loses majority, avoid touching remaining voters; switch to a rehearsed KRaft recovery runbook and escalate to cluster owners.

## 10. Runbook C: Modifying Topic Configuration

Topic configs affect retention, compaction, durability, record size, and throughput. Before changing, save current values and confirm whether the config is dynamic or requires a restart in your version.

Inspect configuration:

~~~bash
kafka-configs.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG" \
  --entity-type topics \
  --entity-name orders.events \
  --describe
~~~

Example changing retention:

~~~bash
kafka-configs.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG" \
  --entity-type topics \
  --entity-name orders.events \
  --alter --add-config retention.ms=604800000
~~~

Example changing min ISR:

~~~bash
kafka-configs.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG" \
  --entity-type topics \
  --entity-name orders.events \
  --alter --add-config min.insync.replicas=2
~~~

After changing:

1. Re-describe topic config and save the diff.
2. Check compatibility between producer `acks`/idempotence and min ISR.
3. Monitor ISR, produce errors, request latency, and disk growth.
4. For retention, watch storage over time; segment deletion is not instantaneous at config-change time.
5. For `cleanup.policy=compact` or `delete`, verify impact on semantics and consumers.

Roll back by restoring the old value or deleting the override to revert to defaults depending on how it was configured. Distinguish explicit topic overrides from broker defaults; never delete an override without recording the broker default value.

## 11. Runbook D: Increasing Topic Partitions

Increasing partitions can boost parallelism and throughput, yet changing partition count is a permanent change. Kafka does not support reducing partition counts via standard operations. When keys are hashed to select partitions, adding partitions can route existing keys to new partitions, impacting key-based ordering across the change boundary.

Before increasing:

- Check current consumer parallelism and downstream limits.
- Check partition key distribution, hot keys, and throughput goals.
- Confirm whether the topic requires strict key-level ordering.
- Assess impacts on state stores, Streams tasks, schemas, and connectors.
- Plan staged partition increases and verify consumer assignments.

Example:

~~~bash
kafka-topics.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG" \
  --alter --topic orders.events \
  --partitions 24
~~~

The new partition count must exceed the current count. Afterward, describe the topic, inspect partition leaders/replicas, consumer group assignments, and lag. Do not assume adding partitions automatically increases throughput if the bottleneck is a downstream database or a hot key.

Rollback does not mean shrinking partitions back down. If the design proves unsuitable, the typical path is creating a new topic with the desired partition count and migrating producers/consumers carefully.

## 12. Runbook E: Partition Reassignment

Reassignment moves replicas across brokers to balance disk usage, replace brokers, or alter topology. This operation can generate heavy disk/network I/O and affect latency and ISR if run too fast.

### Preparing the reassignment file

Example JSON for one partition:

~~~json
{
  "version": 1,
  "partitions": [
    {
      "topic": "orders.events",
      "partition": 0,
      "replicas": [2, 3, 4]
    }
  ]
}
~~~

Verify file syntax, broker IDs, replica placement, rack awareness, and disk capacity before executing. Each partition needs the intended replication factor and must avoid placing all replicas in the same failure domain.

### Execute and verify

~~~bash
kafka-reassign-partitions.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG" \
  --reassignment-json-file reassignment.json \
  --execute
~~~

Monitor progress:

~~~bash
kafka-reassign-partitions.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG" \
  --reassignment-json-file reassignment.json \
  --verify
~~~

Consider it complete only when `--verify` reports reassignment finished and `kafka-topics --describe` shows target replicas/ISR. Monitor disk/network and request latency throughout.

Never run cluster-wide reassignment at maximum speed without capacity evaluation. Split into small batches and tune replication throttles per your version/tooling. If canceling or altering an active reassignment is needed, use supported procedures and CLIs for your exact Kafka version; never manually edit ZooKeeper/KRaft metadata.

## 13. Runbook F: Preferred Leader Election

After broker restarts or reassignments, leaders may not sit on their preferred replicas. Preferred leader election transfers leadership back to preferred replicas when eligible.

Example running across all partitions:

~~~bash
kafka-leader-election.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG" \
  --election-type preferred \
  --all-topic-partitions
~~~

You can scope to specific topics/partitions using CLI options. Before running, inspect replica ISR and broker load; election causes leadership movement and shifts request distribution. Afterward, describe topics and check leaders, ISR, request rates, network, and consumer latency.

Preferred leader election does not replace reassignment. It shifts leaders within existing replica sets without moving replicas to other brokers.

## 14. Runbook G: Modifying ACLs

Before adding or removing ACLs, verify the exact post-authentication principal, resource, operation, and host restrictions. Save the current ACL list for rollback.

List ACLs:

~~~bash
kafka-acls.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG" \
  --list
~~~

Grant `WRITE` to a producer on one topic:

~~~bash
kafka-acls.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG" \
  --add \
  --allow-principal User:orders-producer \
  --operation Write \
  --operation Describe \
  --topic orders.events
~~~

Grant `READ` to a consumer and group:

~~~bash
kafka-acls.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG" \
  --add \
  --allow-principal User:orders-consumer \
  --operation Read \
  --operation Describe \
  --topic orders.events

kafka-acls.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG" \
  --add \
  --allow-principal User:orders-consumer \
  --operation Read \
  --group orders-service
~~~

After modifying:

1. List ACLs and compare against the change request.
2. Test authentication using the exact application principal.
3. Have the producer send an approved test record.
4. Have the consumer subscribe/poll with the right group.
5. Verify other principals did not gain extra permissions.
6. Inspect authorization failures in client/broker logs.

Roll back by removing the exact added ACL or restoring the saved ACL snapshot. Never delete broad wildcard ACLs when revoking only a single principal or resource.

## 15. Runbook H: Adding or Decommissioning Brokers

Adding a broker does not automatically redistribute existing topic replicas. Planned reassignment is required to utilize the new broker.

General addition workflow:

1. Provision host/storage/network per capacity plan.
2. Verify unique broker ID and configure listeners/advertised listeners.
3. In KRaft, use the existing cluster ID and supported storage provisioning workflow; never accidentally format directories holding existing data.
4. Start the broker and verify registration, APIs, log directories, and metrics.
5. Plan reassignments respecting racks/failure domains and disk headroom.
6. Execute in batches, throttle if needed, and verify.
7. Confirm replica distribution and broker load afterward.

Decommissioning a broker:

1. Identify the target broker and all partition replicas residing on it.
2. Confirm destination brokers have enough disk/network capacity.
3. Create reassignments to move replicas off the broker.
4. Monitor ISR and `--verify` until no retained replicas remain on the broker.
5. Verify topics, consumers, and cluster health.
6. Stop the broker only after zero needed replicas/roles remain and the change plan permits.
7. Revoke credentials, DNS, monitoring targets, and host resources per infrastructure procedures.

Never delete log directories before confirming the broker is out of topology and needed data has healthy replicas elsewhere.

## 16. Runbook I: Changing Broker Configuration

Broker configs can be dynamic or static. Dynamic configs can apply without restarts, while static configs typically require restarting brokers; scope and updatability depend on the config key and Kafka version.

Describe broker config:

~~~bash
kafka-configs.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG" \
  --entity-type brokers \
  --entity-name 1 \
  --describe
~~~

Example setting a dynamic broker config (use only when supported dynamically in your running version):

~~~bash
kafka-configs.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG" \
  --entity-type brokers \
  --entity-default \
  --alter --add-config num.io.threads=16
~~~

This example uses `--entity-default` for a cluster-wide update mode. If a config is per-broker dynamic, use `--entity-name` with the broker ID instead of `--entity-default`. Run only when documentation for your exact Kafka version confirms the property supports dynamic updates and the target scope. After altering, re-describe the config, confirm effective values per precedence rules, and monitor request handler idle/CPU. For static configs, save the old file, edit on the target node, execute a rolling restart per Runbook A, and verify each broker.

Never copy another broker's config file verbatim when listeners, node IDs, log directories, process roles, or advertised addresses differ.

## 17. Runbook J: Handling Near-Full Disks

Disk pressure can halt segment writes, slow replica fetches, fail reassignments, or render brokers inoperable.

Sequence:

1. Identify which filesystem/log directory is nearly full and which brokers/partitions consume space.
2. Compare growth rate against retention, segment size, and current throughput.
3. Check whether partition reassignments, replica recovery, log cleaner, or snapshots add I/O.
4. Identify topics with abnormal retention/compaction or sudden producer bursts.
5. Expand capacity or relocate replicas as planned if needed.
6. Adjust retention only after confirming replay, compliance, and downstream requirements.
7. Monitor freed space over time and confirm broker health.

Never manually delete log segment files inside broker-managed log directories. Never delete checkpoints, metadata logs, or snapshots to free space. Use topic retention/configs and supported storage migration workflows.

## 18. Runbook K: Rotating Security Principals or Credentials

Credential rotation should use an overlap window so producers/consumers switch to new credentials before old credentials are revoked.

General workflow:

1. Create new principals/credentials or update credentials per chosen mechanism.
2. Grant minimal matching ACLs to the new principal.
3. Update the secret provider for a canary instance.
4. Verify TLS/SASL handshake, producer sends, and consumer polls.
5. Roll out new credentials to remaining instances in waves.
6. Monitor authentication/authorization failures.
7. Revoke old credentials after confirming no clients still use them.
8. Save audit records and confirm no old secrets remain in configs/logs.

Do not rotate all principals and certificates simultaneously without a way to isolate which component is failing. For mTLS, verify trust chains, SANs/hostnames, expiry dates, and both client and broker truststores.

## 19. Rollback, Forward Recovery, and Points of No Return

Not every change has a simple rollback.

| Change | Possible rollback | Notes |
|---|---|---|
| Dynamic topic config | Restore old value or delete override | Must record effective/default values beforehand |
| ACL | Delete new ACL or restore snapshot | Be careful not to delete unrelated permissions |
| Dynamic broker config | Restore previous value | Check precedence and version |
| Rolling restart/package | Restore package/config if metadata compatibility allows | Never downgrade carelessly after metadata upgrades |
| Partition reassignment | Can create a new reassignment back to old topology | Copied data still consumes I/O; inspect current state first |
| Increase partition count | No standard shrink-partition operation | May require a new topic and migration |
| Lower retention | Cannot recover deleted records | Treat as a potentially lossy change |
| Cleanup policy/compaction | Hard to reverse once old data is compacted/deleted | Assess semantics and backups |
| KRaft voter/metadata recovery | Depends on quorum and metadata state | Use only specialized rehearsed runbooks |

Rollback does not always mean instantly reversing one command. For example, if a reassignment is midway, inspect how far replicas have moved before creating a new plan. If retention already deleted data, restoring retention does not bring records back.

## 20. Incident Response and Escalation Workflow

When an operational change causes errors:

1. Halt subsequent change steps.
2. Record timestamp, last command run, affected brokers/topics/partitions, and outputs.
3. Assess impact: offline partitions, ISR, producer errors, consumer lag, controller quorum, disk/network.
4. Prioritize restoring availability and durability per incident runbooks.
5. Never delete logs, format storage, change cluster IDs, or manually edit metadata out of desperation.
6. Engage KRaft/cluster owners if quorum or metadata logs look abnormal.
7. Engage security operators if credential/ACL exposure or misconfiguration is suspected.
8. Post-recovery, collect timeline, metrics, logs, and changes for a postmortem.

Escalate immediately when:

- Offline partitions appear or ISR drops below min ISR.
- KRaft quorum loses majority or leadership becomes unstable.
- A broker fails to start after storage/metadata changes.
- Signs of data loss, log corruption, or disk I/O errors appear.
- Widespread authentication/authorization failures occur.
- Consumer lag rises continuously beyond recovery windows.
- State of an active reassignment or background operation is unclear.

## 21. Sample Runbook Template for New Changes

~~~text
CHANGE ID:
CLUSTER / ENVIRONMENT:
REQUESTER:
APPROVER:
OPERATOR:
APPLICATION OWNER:

PURPOSE:
RESOURCES AFFECTED:
CURRENT STATE:
TARGET STATE:
BLAST RADIUS:
RISK LEVEL:
MAINTENANCE WINDOW:

PRE-CHECKS:
1.
2.
3.

EXECUTION:
1. Command/action:
   Expected result:
   Health gate:
2. Command/action:
   Expected result:
   Health gate:

STOP CONDITIONS:
1.
2.

ROLLBACK / FORWARD RECOVERY:
1.
2.

POST-CHECKS:
1. Broker and KRaft health:
2. Partition and ISR:
3. Producer and consumer:
4. Disk/network/runtime:
5. ACL/config diff:
6. Business validation:

EVIDENCE:
METRICS SNAPSHOT:
LOG REFERENCES:
RESULT:
VERIFIER:
COMPLETED AT:
FOLLOW-UP:
~~~

Adapt this template to each operation. Never use the exact same condensed checklist for an ACL edit, a partition reassignment, and controller quorum maintenance, as their blast radii differ greatly.

## 22. Lab: Rehearsing Safe Changes on a Test Cluster

Goal: verify health baselines, change topic config, add ACLs, run a small reassignment, and complete post-change checks without affecting production.

### Step 1: create a change record

Record the lab cluster, topic, principals, operator, approver, goal, and rollback. Define stop thresholds upfront.

### Step 2: collect baseline

Run broker API versions, metadata quorum status/replication, topic describe, consumer group describe, and topic config describe. Save outputs and metrics.

### Step 3: change topic config

Set a lab-appropriate `retention.ms`. Re-describe and save the diff. Roll back by restoring the old value or deleting the added override.

### Step 4: modify ACLs

Create test producer/consumer principals and grant permissions on the exact topic/group. Verify the authorized producer sends, the consumer reads, and unauthorized principals are denied. Revoke lab ACLs afterward.

### Step 5: reassign one partition

Pick a partition with healthy replicas, write a small reassignment JSON, execute, and verify. Monitor ISR, disk/network, and leader.

### Step 6: post-change checks

Verify broker availability, KRaft quorum, offline/under-replicated partitions, ISR, consumer lag, producer errors, and disk. Compare against baseline.

### Step 7: close the change

Archive command outputs, metrics snapshots, ACL/config diffs, verification results, and lessons learned. Confirm all lab configs have returned to their intended state.

## 23. Operational Checklists Before, During, and After Changes

### Before change

- Right cluster, environment, and resources verified.
- Owner, requester, approver, and operator assigned.
- Change ticket, objective, blast radius, and maintenance window ready.
- Baselines saved for brokers, KRaft, partitions, ISR, consumer lag, and disk.
- Current configs/ACLs/reassignments recorded.
- Capacity and active operations checked.
- Commands, input files, rollback/forward plan, and stop conditions ready.

### During change

- Execute step by step across nodes/resources under control.
- Check health gates after every step.
- Monitor offline partitions, under-replicated partitions, ISR, quorum, and lag.
- Monitor CPU, GC, disk, network, and request latency.
- Stop when unexpected errors appear.
- Record timestamps, commands, and results.

### After change

- Brokers and controller quorum stable.
- Zero unplanned offline partitions.
- ISR and replica placement meet targets.
- Reassignments completed or in a clearly understood state.
- Producers/consumers and business flows operating normally.
- ACL/config diffs match the change request.
- Disk, network, CPU, GC, and latency within acceptable thresholds.
- Evidence, verifier, and ticket closure/follow-up recorded.

## 24. Takeaways

| Component | Principle |
|---|---|
| Runbook | Include pre-checks, execution, health gates, rollback, and post-checks |
| RBAC/ACL | Least privilege, dedicated principals, audits, and expiration |
| Rolling restart | One broker at a time; wait for ISR recovery |
| KRaft quorum | Preserve voter majority; never maintain multiple voters simultaneously |
| Topic config | Record old values and distinguish overrides from defaults |
| Partition count | Increasing partitions is permanent, with no standard shrink operation |
| Reassignment | Batch, monitor capacity, and verify |
| ACL change | Verify exact principal/resource/operation, then test with clients |
| Storage | Never delete segment or metadata files manually |
| Post-change | Compare against baseline and verify both cluster and business flows |
| Rollback | Know which changes are reversible and which cause data loss |

Safe Kafka operations follow a controlled, evidence-backed process. Assign role-appropriate permissions, capture baselines before acting, proceed step by step through health gates, protect KRaft quorum and ISR, and re-verify producers, consumers, and business flows afterward. Whenever continuation criteria fail, stop and switch to the prepared recovery plan.

## 25. References

- Apache Kafka – [Operations](https://kafka.apache.org/42/operations/basic-kafka-operations/)
- Apache Kafka – [KRaft](https://kafka.apache.org/42/operations/kraft/)
- Apache Kafka – [Kafka CLI Tools](https://kafka.apache.org/42/operations/basic-kafka-operations/)
- Apache Kafka – [Topic Configs](https://kafka.apache.org/42/configuration/topic-configs/)
- Apache Kafka – [Broker Configs](https://kafka.apache.org/42/configuration/broker-configs/)
- Apache Kafka – [Authorization and ACLs](https://kafka.apache.org/42/security/authorization-and-acls/)
- Apache Kafka – [Monitoring](https://kafka.apache.org/42/operations/monitoring/)
