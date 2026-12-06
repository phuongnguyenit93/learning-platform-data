# Evidence collection, isolation, and recovery verification workflow

When a Kafka incident occurs, the first step should not be restarting brokers, resetting offsets, or changing multiple configs at once. First define the impact, collect timestamped evidence, form hypotheses, test each hypothesis with data, and apply only tightly scoped changes. Afterward, prove recovery using metrics and end-to-end data checks.

This workflow applies to brokers, controllers/KRaft, topics/partitions, producers, consumer groups, Kafka Connect, Kafka Streams, and supporting components such as Schema Registry, DNS, TLS, and databases. The goal is enabling operations teams to answer four questions: what is happening, what is impacted, what evidence confirms the root cause, and what data proves the service has recovered.

## 1. Incident handling principles

A Kafka incident often spans multiple components and cascades rapidly. Producer retries amplify load; slow consumers grow lag; downstream timeouts hold consumer partitions longer; broker restarts trigger leader elections and rebalances; uncontrolled config edits widen the outage.

Follow these principles:

1. **Protect data first:** never delete topics, reset offsets, wipe log directories, or alter replication policies before understanding consequences.
2. **Capture state before changing:** save timestamps, metrics, logs, current configs, and cluster state.
3. **Separate symptoms from causes:** growing lag is a symptom; a hot key, slow database, or restarting consumer may be the root cause.
4. **One verifiable change at a time:** change small scopes, record before/after values, and define rollback criteria.
5. **Mitigate impact first, fix root later:** if downstream is collapsing, shed load to stabilize before deep-diving.
6. **Verify with data:** brokers online or consumer processes `RUNNING` do not prove the pipeline recovered.
7. **Maintain an audit trail:** every change command needs an operator, timestamp, rationale, and outcome.

No rigid checklist replaces the judgment of an incident commander. Prioritize preserving data, shrinking blast radius, and maintaining observability.

## 2. Incident investigation lifecycle

~~~mermaid
flowchart TD
    A["Alert / incident detected"] --> B["Confirm impact and severity"]
    B --> C["Capture initial snapshot"]
    C --> D["Build timeline and hypotheses"]
    D --> E["Test with metrics, logs, configs"]
    E --> F{"Sufficient evidence?"}
    F -- "Not yet" --> D
    F -- "Yes" --> G["Apply controlled mitigation"]
    G --> H["Monitor and verify recovery"]
    H --> I{"SLOs and data integrity met?"}
    I -- "Not yet" --> D
    I -- "Yes" --> J["Close incident, archive evidence"]
    J --> K["RCA and action items"]
~~~

### Phases

| Phase | Objective | Output |
|---|---|---|
| Detect | Identify alert or failure report | Incident ID, start timestamp |
| Triage | Define scope and impact level | Severity, affected services/topics/groups |
| Preserve | Save pre-change snapshot | Metrics, logs, configs, CLI outputs |
| Diagnose | Isolate via hypotheses | Root cause or ruled-out causes |
| Mitigate | Reduce impact safely | Change record, rollback plan |
| Recover | Restore pipeline | Health and business checks PASS |
| Close | Capture lessons learned | RCA, action owner, due date |

## 3. Confirming impact and severity

Do not start by reading thousands of log lines. First establish which users or business flows are impacted.

Record:

- Cluster, environment, region/AZ, and detection timestamp.
- Affected topics, partitions, producer applications, consumer groups, or connectors.
- Symptoms: produce failures, consume delays, timeouts, under-replicated partitions, unavailable partitions, rebalances, auth failures, or corrupt data.
- Count of affected producers/consumers/pipelines.
- Business impact: delayed events, failed requests, risk of lost/duplicate data, or stale downstream state.
- Severity relative to SLO/RTO/RPO and elapsed duration.

Illustrative internal classification:

| Level | Reference scenario | Response |
|---|---|---|
| SEV-1 | Widespread read/write outage, data loss risk, multiple business flows halted | Incident commander, Kafka team, and downstream owners engage together |
| SEV-2 | One critical pipeline stopped or severe SLA lag breach | Coordinate pipeline owners, regular status updates |
| SEV-3 | Subset of partitions/members failing with workaround and no major SLA breach | Service owner investigates per runbook |
| SEV-4 | Early warnings, isolated errors, or minor degradation | Log ticket, monitor, and resolve on schedule |

Severity must reflect organizational policy and real business impact. Never downgrade severity solely because brokers still respond to requests; the pipeline may still be losing data at the application layer.

## 4. Establishing a timeline and synchronizing clocks

A timeline is essential for separating correlation from causation. Collect timestamps in UTC or one unified timezone, noting the timezone of each source.

A minimal timeline should include:

| Time | Event | Evidence source |
|---|---|---|
| 09:02:10 | Consumer lag alert breached threshold | Monitoring |
| 09:04:30 | New consumer version deployed | CI/CD |
| 09:05:12 | Rebalance count climbed | Consumer metrics |
| 09:06:00 | Database p99 climbed | DB monitoring |
| 09:08:20 | Consumer throughput dropped | Consumer metrics |
| 09:15:00 | Rollback started | Change log |
| 09:18:40 | Handler latency returned to baseline | APM |

This example merely illustrates timeline formatting. In real investigations, preserve both the original log timestamp and collector ingestion timestamp if they differ.

### Checking system clocks

Clock skew makes logs across nodes appear out of order, complicating correlation across producers, brokers, and consumers. Check NTP/chrony or your platform's time-sync service:

~~~bash
timedatectl status
~~~

On Linux with chrony:

~~~bash
chronyc tracking
chronyc sources -v
~~~

Commands and permissions depend on OS. Never adjust system clocks on live running brokers as a routine troubleshooting step; stepping clocks affects TLS, token expirations, log correlation, and running processes.

## 5. Capturing an evidence snapshot before intervening

Create a restricted-access evidence directory tagged with incident ID and timestamp. Never place passwords, tokens, private keys, or sensitive payloads inside evidence files.

Snapshot checklist:

| Category | What to save |
|---|---|
| Cluster | Broker/controller IDs, versions, node status, quorum status |
| Topic | Partition count, replication factor, leader, replicas, ISR, configs |
| Consumer | Group state, committed offsets, log end offsets, lag, members, assignments |
| Producer | Error rate, retry rate, request latency, timeouts, buffer exhaustion |
| Broker | Request latency, request queues, network processors, disk, page cache, GC |
| Application | Release/version, config diff, CPU, heap, GC, thread pools, exceptions |
| Downstream | DB pool/queries/locks, HTTP status/latency, rate limits, queue depth |
| Security | Principal, auth mechanism, ACL decisions, certificate metadata |
| Change history | Deploys, config changes, scaling, maintenance, network/DNS changes |

The snapshot must allow before/after comparisons. Taking only a current dashboard screenshot without time-series context makes proving mitigation effectiveness very difficult.

### Recommended evidence structure

~~~text
INC-2026-0042/
  timeline.md
  impact.md
  commands/
    cluster-health.txt
    topic-describe.txt
    consumer-groups.txt
  metrics/
    broker-dashboard.png
    consumer-dashboard.png
    downstream-dashboard.png
  logs/
    broker-window-redacted.log
    consumer-window-redacted.log
  config/
    consumer-config-before-redacted.yaml
    deployment-version.txt
  changes/
    mitigation-001.md
  validation/
    recovery-checks.md
~~~

Directory names are examples only. Follow your organization's retention, data classification, and access-control policies for evidence.

### Data protection principles

- Redact credentials, `Authorization` headers, SASL passwords, tokens, private keys, and PII.
- Preserve timestamps, error codes, and permitted correlation IDs.
- Never alter original logs; when redacting, retain originals in secure storage and label redacted copies clearly.
- Record checksums for critical evidence files if forensic procedures require them.
- Never copy entire topic payloads onto personal machines for debugging.
- Restrict evidence read permissions and set retention expiry per policy.

## 6. Collecting cluster state

### Broker API and CLI

Capture broker metadata/versions and topic state. Example listing topics:

~~~bash
bin/kafka-topics.sh --bootstrap-server kafka.example.net:9092 --list
~~~

Describe topic:

~~~bash
bin/kafka-topics.sh --bootstrap-server kafka.example.net:9092 --describe --topic orders.events
~~~

Describe output reveals partitions, leaders, replicas, and ISR. Note that commands may need command configs supplying TLS/SASL client properties. Never pass credentials directly on the command line.

Inspect topic configs:

~~~bash
bin/kafka-configs.sh --bootstrap-server kafka.example.net:9092 --entity-type topics --entity-name orders.events --describe
~~~

Compare current configs against approved baselines. A deviation from baseline is not automatically the root cause; confirm whether the change happened prior to the incident start.

### Checking KRaft quorum

For KRaft clusters, record controller quorum status:

~~~bash
bin/kafka-metadata-quorum.sh --bootstrap-server kafka.example.net:9092 describe --status
~~~

Inspect voter/replication details per subcommands supported by your Kafka version:

~~~bash
bin/kafka-metadata-quorum.sh --bootstrap-server kafka.example.net:9092 describe --replication
~~~

CLI flags and output vary across Kafka versions. Record the version and follow docs for the deployed release. Never delete metadata logs or alter `cluster.id`/`node.id` to resolve quorum issues.

### Questions to answer

- Are any brokers/controllers disconnecting or restarting repeatedly?
- Does the metadata quorum have a leader and enough active voters?
- Are any partitions leaderless?
- Is ISR shrinking or are under-replicated partitions growing?
- Which brokers show abnormal disk/network/request queues?
- Do errors appear across multiple brokers simultaneously or on one node only?

## 7. Collecting topic, partition, and replication state

For affected topics, record:

- Partition count and replication factor.
- Leader, replica list, and ISR per partition.
- Under-replicated and offline partition counts.
- Topic-level configs: retention, cleanup policy, min ISR, max message bytes.
- Ingress bytes/records per partition.
- Leader/network/disk metrics on brokers holding those replicas.

If only one partition misbehaves, compare its leader and follower brokers against healthy partitions. If many partitions on the same broker slow down together, suspect node-level resources or networking.

Never run reassignments or preferred leader elections before capturing a snapshot. Reassignment adds network/disk load and can prevent an already overloaded broker from recovering.

### Inspecting specific partitions

~~~bash
bin/kafka-topics.sh --bootstrap-server kafka.example.net:9092 --describe --topic orders.events
~~~

Example interpretation:

~~~text
Topic: orders.events  Partition: 0  Leader: 2  Replicas: 1,2,3  Isr: 1,2,3
Topic: orders.events  Partition: 1  Leader: 3  Replicas: 2,3,1  Isr: 3,1
Topic: orders.events  Partition: 2  Leader: 1  Replicas: 3,1,2  Isr: 1,2,3
~~~

Partition 1 lacks replica 2 in ISR. Correlate broker 2 logs, disk, network, and replica fetch lag to find why; ISR alone does not explain why the follower dropped out.

## 8. Collecting consumer group state

Run describe before altering offsets:

~~~bash
bin/kafka-consumer-groups.sh --bootstrap-server kafka.example.net:9092 --describe --group orders-consumer
~~~

Capture members/assignments and group state if supported by your CLI version:

~~~bash
bin/kafka-consumer-groups.sh --bootstrap-server kafka.example.net:9092 --describe --group orders-consumer --members --verbose
~~~

~~~bash
bin/kafka-consumer-groups.sh --bootstrap-server kafka.example.net:9092 --describe --group orders-consumer --state
~~~

Cross-check:

- Is the consumer group `Stable`, `PreparingRebalance`, `CompletingRebalance`, or another state?
- Has member count changed over time?
- Which partitions have the highest lag?
- Are any partitions unassigned?
- Does `CURRENT-OFFSET` exist yet?
- Is `LOG-END-OFFSET` climbing due to producer spikes, or are consumers falling behind?
- Do commit latencies/failures coincide with lag growth?

Committed offsets prove commit progress, not full business processing. If the app commits prior to downstream completion, also collect queue depth, task completion, and business record counts.

## 9. Collecting logs and classifying errors

Logs are most useful when filtered by time window and correlation ID. Never dump unfiltered logs onto responders; noise obscures signals and risks exposing data.

### Broker logs

Look for:

- `ERROR`, `FATAL`, exceptions, and stack traces.
- Leader elections, ISR shrinks/expands, replica fetcher failures.
- Request timeouts, network disconnects, auth/authorization errors.
- Disk errors, offline log directories, I/O exceptions.
- Controller/quorum elections, metadata replication lag.
- GC pauses, OOMs, process restarts, and shutdown reasons.

### Consumer logs

Look for:

- `CommitFailedException`, `RebalanceInProgressException`, `TimeoutException`.
- `RecordDeserializationException` and converter/schema errors.
- `DisconnectException`, `NotCoordinatorException`, `OffsetOutOfRangeException`.
- `max.poll.interval.ms` exceeded or heartbeat/session timeouts.
- Listener exceptions, exhausted retries, DLT publish failures.
- DB connection timeouts, deadlocks, HTTP 429/5xx, and circuit breakers.

### Producer logs

Look for:

- `TimeoutException`, `NotEnoughReplicasException`, `NotEnoughReplicasAfterAppendException`.
- `RecordTooLargeException`, serialization errors.
- Buffer exhaustion/`max.block.ms` timeouts.
- Authentication/authorization failures.
- Rising retry rates, rising request latency, or delivery callback failures.

Exact exception names and log formats vary across Kafka client and Spring Kafka versions. Classify using exception classes, error codes, and context (topic, partition, offset, client ID) rather than rigid grep strings alone.

## 10. Collecting metrics, traces, and effective configs

### Broker metrics

| Group | Data to collect | Meaning |
|---|---|---|
| Request | Request rate, request latency, queue time, handler idle | Is the broker overloaded with requests? |
| Network | Bytes in/out, network processor idle, connection count | Network congestion or connection churn? |
| Replication | Under-replicated partitions, ISR shrink/expand, replica lag | Are followers keeping up with leaders? |
| Storage | Disk usage, I/O latency, log flush, log directory errors | Is storage the bottleneck? |
| JVM | Heap, GC pauses, allocations, thread counts | JVM pauses or resource exhaustion? |
| Controller | Active controller/quorum health, metadata replication | Is the control plane stable? |

### Producer metrics

- Record send rate and byte rate.
- p50/p95/p99 request latency.
- Retry rate, error rate, record error rate.
- Buffer available bytes and buffer wait time.
- Compression ratio and batch size.
- In-flight requests and connection churn.

### Consumer metrics

- Records consumed rate and bytes consumed rate.
- Fetch latency, fetch rate, records per request.
- Records lag / lag max per partition.
- Commit rate, commit latency, and commit failures.
- Rebalance count/duration and assigned partitions.
- Poll intervals, processing duration, and listener errors.

### Application/downstream metrics

- Handler duration by event type.
- Queue depth and oldest queued task age.
- Executor active/queued/rejected counts.
- DB active/idle/pending connections, p95/p99 query times, lock waits.
- HTTP latency, 429, 5xx, timeouts, retries.
- Business throughput: events fully completed in target systems.

### Tracing and correlation

When using OpenTelemetry or a tracing framework, propagate trace/correlation IDs across producers, Kafka headers, consumers, and downstream calls. Kafka does not automatically propagate distributed trace contexts in all setups; applications must inject/extract headers explicitly.

Never use high-cardinality trace IDs as metric labels. Keep metric labels bounded (topic/group/partition or operation) and use traces for individual event/request debugging.

### Capturing effective configuration

Record:

- Broker properties and dynamic topic configs.
- Producer/consumer properties after Spring Boot binding.
- Listener container factories, error handlers, retry/backoff, and acknowledgement modes.
- Deployment image digests, redacted environment variables, and resource limits.
- Connector configs and worker configs if Connect is involved.
- Schema Registry compatibility/subject strategies for deserialization errors.

Diff runtime config against Git/IaC sources of truth to catch drift. Never inspect a repository YAML file and assume running pods match it.

## 11. Forming hypotheses and isolating causes

Every hypothesis should have three elements: supporting evidence, falsifying evidence, and the next verification test.

Example:

| Hypothesis | Supporting evidence | Falsification test |
|---|---|---|
| Slow consumer code | Handler p99 climbed; CPU/GC/queue climbed | Compare profiling and downstream time |
| Database bottleneck | Pool pending, query p99/locks climbed | Run standalone DB health query; inspect DB resources |
| Hot partition | One partition lag spikes while others sit idle | Count keys/bytes per partition |
| Broker overload | Request queue/latency climbs across many clients | Compare broker-side vs client-side latency |
| Continuous rebalances | Member churn, rebalance metrics climb | Correlate restarts, poll intervals, heartbeats |
| Producer burst | Ingress rate climbed prior to lag | Compare producer rate with batch job schedules |
| Schema/deserialization error | Repeated deserialization exceptions per schema/event type | Decode sample record with expected schema |
| ACL/TLS error | Auth/authorization/handshake failures | Test with authorized principal/certificate |

Never treat two metrics rising simultaneously as proof of causation. Use the timeline to establish which occurred first, then run an isolated check where possible.

### Process of elimination

1. Pick a narrow scope: one topic, group, partition, or broker.
2. Compare against a healthy peer handling the same workload type.
3. Hold other variables constant while testing one change or measurement.
4. Compare over the exact same timeframe and units.
5. Record whether the hypothesis was confirmed or ruled out.
6. Widen scope only when evidence proves broader impact.

## 12. Distinguishing configuration, infrastructure, and application errors

| Layer | Symptoms | Priority evidence |
|---|---|---|
| Application | One specific release/consumer errors, handler exceptions, CPU/GC | Release diff, traces, stack traces, runtime config |
| Kafka client/config | Timeouts, poll violations, serializers, abnormal retries | Effective client config, client metrics, exceptions |
| Broker/cluster | Multiple clients fail together, offline partitions, shrinking ISR | Broker logs, topic describe, request/replication metrics |
| Network/DNS | Disconnects, node/AZ-scoped timeouts, TLS handshakes | DNS lookups, routes, connection metrics, certificates |
| Security | Authentication/authorization failures | Principal, mechanism, ACLs, certificate chain |
| Downstream | Consumers wait on DB/API, exhausted pools or quotas | DB/APM/API metrics, traces |
| Data contract | Schema incompatibilities, malformed records | Schema ID/subject/version, protected raw samples |

If independent applications fail against the same broker/AZ simultaneously, prioritize shared infrastructure. If only one consumer version breaks right after deploy, prioritize code/config diffs.

## 13. Selecting mitigations and controlling changes

Before applying a change, write a brief change record:

~~~text
Incident: INC-2026-0042
Hypothesis: Database connection pool saturation is slowing the consumer.
Evidence: Pool pending > 200, query p99 increased, Kafka fetch rate remains healthy.
Action: Reduce consumer concurrency from 12 to 6 for this workload.
Expected: DB pending falls and handler p99 improves; Kafka lag may temporarily grow.
Risk: Backlog grows while concurrency is reduced.
Rollback: Restore concurrency to 12 if DB recovers and processing remains under capacity.
Owner: on-call application engineer
Start time: 09:20 UTC
~~~

Scope changes by blast radius:

- Change one workload/consumer group first.
- Never restart the whole cluster when one specific broker or client is failing.
- Never alter partition counts, replication factors, and consumer configs all at once.
- Never disable authentication/authorization to "quick test" in production.
- Never delete logs, internal topics, or consumer offsets.
- Establish clear rollback triggers and assign someone to watch metrics post-change.

### Mitigation vs remediation

- **Mitigation** reduces immediate impact: lowering concurrency, temporary rate limiting, rolling back a release, pausing a workload, or rerouting traffic per runbook.
- **Remediation** fixes the root cause: optimizing queries, fixing hot keys, resizing capacity, fixing serializers, changing network routes, or adding monitoring.

Closing an incident after mitigation does not mean the root cause is fixed. Track remediation separately with dedicated action items, owners, and deadlines.

## 14. Verifying recovery layer by layer

Never rely solely on process status or broker `RUNNING` state to declare recovery. Verify from infrastructure up to business outcomes:

### Cluster

- Broker/controller health stable.
- Metadata quorum healthy on KRaft clusters.
- Zero unplanned offline partitions.
- Under-replicated partitions/ISR back at baseline.
- Disk, network, and request latencies steady.

### Topic and producer

- Topic metadata/leaders/ISR accurate.
- Producer send success rate back at baseline.
- Retries, timeouts, and buffer waits dropped.
- Canary records land on expected partitions.

### Consumer

- Group stable with valid member count and assignments.
- Lag growth stopped; backlog draining at expected catch-up rate.
- Abnormal commit failures and rebalances ceased.
- Listener handler duration and error rates back at baseline.

### Downstream and data

- Database/API no longer saturated.
- Internal queues draining and oldest task age on target.
- Canary events appear downstream.
- Event counts, business keys, versions/sequences, and final states reconciled.
- Duplicates/missing items remain within delivery policy and handled as designed.

### Security and contracts

- Client authentication/TLS handshakes succeed.
- Least-privilege ACLs intact without temporary super-user grants.
- Schema IDs/subjects/versions resolve properly.
- Connect tasks and Streams applications healthy if in the pipeline.

## 15. Verifying consumer catch-up and data integrity

After remediation, re-capture the exact same snapshot metrics as before:

- Lag per partition across timestamps.
- Ingress and processed/commit rates.
- Group members/assignments and rebalance counts.
- Handler/downstream p95/p99.
- Business output counts or checkpoints.

While lag is shrinking, estimate catch-up time as:

\[
T_{catchup} \approx \frac{Lag}{ConsumerRate - IngressRate}
\]

Apply this only when consumer rate exceeds ingress rate and workload is fairly steady. If one hot partition keeps growing, falling total lag can mask that partition; always check per partition.

### Canary events

A canary event should carry:

- Unique event ID.
- Correlation ID.
- Creation timestamp.
- Representative business key.
- Known schema/version.

Trace the canary across producer acknowledgement, topic partition/offset, consumer processing, and downstream storage. Never emit canary data that triggers real customer side effects like payments or notifications; use test tenants or safe payloads.

### Data reconciliation

Depending on the pipeline, use one or more methods:

- Count events per time window at source and sink.
- Compare sequence/version numbers per business key.
- Match database CDC checkpoints/LSNs against source log positions.
- Inspect DLTs and retry topics.
- Check for duplicates by event ID/idempotency key.
- Reconcile output state/changelogs against input history.

Never conclude zero data loss solely because consumer group lag returned to `0`. Offsets could have been reset or committed prematurely; verify business invariants.

## 16. When is an incident considered resolved?

Close an incident only when agreed criteria are satisfied:

| Criterion | Completion condition |
|---|---|
| Service health | Brokers, controllers, and clients stable across an observation window |
| Error rate | Produce/consume/handler errors back at baseline |
| Lag | Lag stopped growing and catch-up meets target |
| Replication | ISR/under-replicated partitions match expected state |
| Downstream | DB/API latency, pools, and queues back within normal bounds |
| Data integrity | Canary and business reconciliation PASS |
| Security | No temporary bypasses or exposed credentials remain |
| Ownership | Owners, follow-ups, and action items recorded |

The observation window must fit the workload. For hourly batch workloads, a few green minutes are insufficient to prove the incident is over.

## 17. RCA documentation template

~~~markdown
# Incident review: INC-2026-0042

## Impact
- Service/topic/group:
- Start/end time (UTC):
- Customer/business impact:
- SLO/RPO/RTO impact:

## Detection
- Alert or report:
- Time to detect:
- Time to acknowledge:

## Timeline
| Time (UTC) | Event | Evidence |
|---|---|---|

## Root cause
- Trigger:
- Contributing factors:
- Why existing safeguards did not prevent impact:

## Mitigation
- Actions and owners:
- Rollback performed:
- Recovery evidence:

## Data integrity
- Duplicate/missing assessment:
- Reconciliation result:

## Follow-up
| Action | Owner | Due date | Verification |
|---|---|---|---|
~~~

RCAs focus on system conditions and process gaps rather than blaming individuals. Separate the immediate trigger, contributing factors, and why alerts/guardrails missed early detection.

## 18. Common investigation mistakes

| Mistake | Consequence | Right approach |
|---|---|---|
| Restarting immediately upon error | Destroys state and evidence, prolongs rebalances/recovery | Snapshot first, restart per runbook |
| Reading logs without metrics | Misses trends and blast radius | Combine logs, metrics, traces, and change timeline |
| Changing multiple configs at once | Unclear which edit helped | One hypothesis, one verifiable change |
| Resetting offsets to clear lag | Skips or replays data | Assess business impact and dry-run |
| Treating broker online as recovered | Pipeline may still fail at schema/downstream | End-to-end canary and reconciliation |
| Omitting timestamps/timezones | Broken timeline, wrong causal conclusions | Standardize UTC and check clock skew |
| Archiving logs/configs with secrets | Creates secondary security incident | Redact and restrict evidence access |
| Closing incident as soon as metrics turn green | Periodic recurrences | Observe across a sufficient window |
| Skipping action item assignment | Root cause recurs | Assign owner, due date, and verification criteria |

## 19. Quick investigation checklist

### Triage

- [ ] Identify incident ID, severity, owner, and start timestamp.
- [ ] Identify affected cluster/topic/partition/group/application.
- [ ] Record business impact, SLO, RPO/RTO.
- [ ] Normalize timestamps/timezones.

### Evidence

- [ ] Snapshot cluster/quorum/broker health.
- [ ] Capture topic metadata, leader, replicas, ISR, and configs.
- [ ] Capture consumer group state, members, assignments, offsets, and lag.
- [ ] Align producer/consumer/broker metrics over the same timeframe.
- [ ] Collect filtered/redacted broker, client, and downstream logs.
- [ ] Collect release, config, scaling, network, and security change history.
- [ ] Store evidence in an access-controlled location.

### Diagnosis and mitigation

- [ ] Form hypotheses with supporting evidence and falsification tests.
- [ ] Separate application, broker, network, security, and downstream layers.
- [ ] Document expected outcomes, risks, and rollback in change records.
- [ ] Never reset offsets or delete data without approval.
- [ ] Monitor metrics after each change.

### Recovery and closure

- [ ] Brokers/controllers/topics/ISR stable.
- [ ] Producer and consumer error rates back at baseline.
- [ ] Lag and catch-up times meet targets.
- [ ] Downstream systems and internal queues recovered.
- [ ] End-to-end canary PASS.
- [ ] Business data reconciliation PASS.
- [ ] RCA and action items assigned with owners/due dates.

## 20. Self-check exercises

1. Why capture metrics/logs/configs before restarting brokers or consumers?
2. Which timestamps and timezones must a solid timeline record?
3. How do you distinguish consumer-caused lag from downstream database/API lag?
4. Which details must be gathered from `kafka-topics.sh --describe`?
5. When KRaft quorum is abnormal, what evidence should you collect before intervening?
6. Why does a committed offset not prove business processing finished?
7. How do you test a hot-partition hypothesis with data?
8. What fields belong in a change record?
9. Why is `RUNNING` or zero lag insufficient to close an incident?
10. Through which checkpoints should a canary event be traced?
11. How do you check for duplicates/missing events after a consumer catches up?
12. How should an RCA separate trigger, contributing factors, and failed safeguards?

## Conclusion

Effective Kafka investigation starts by confirming impact, normalizing a timeline, and capturing a snapshot before making changes. Next, gather evidence across cluster, topics/partitions, producers, consumer groups, applications, networking, security, and downstream systems. Every hypothesis requires tests to confirm or eliminate it; every mitigation requires expected outcomes, risks, and rollback criteria.

Recovery is confirmed only once the cluster stabilizes, producers/consumers operate normally, lag drains, downstream recovers, and data passes end-to-end checks. Preserve evidence, timelines, and RCAs with concrete action owners so future incidents are detected earlier and handled systematically.
