# Running Compatibility Tests, Shifting Traffic, and Defining Rollback Points

> **Chapter:** Broker Migration  
> **Scope:** Planning and executing cutover between two ActiveMQ environments, especially when migrating from ActiveMQ Classic to Artemis or vice versa. This lesson focuses on **contract-based compatibility testing**, rehearsals, controlled traffic shifting, post-cutover observability, and identifying when rollback remains safe. The two brokers' data stores do not share a directly interchangeable format.

## 1. Successful Migration Means Preserving Business Contracts

Changing a broker is not just swapping a hostname in client config. The system must preserve the behaviors that producers, consumers, and business workflows depend on:

- Messages arrive at the right logical destinations and the right consumer groups.
- Bodies, headers, and application properties retain exact types and values.
- Selectors continue picking the exact same subset of messages.
- Queues/topics, durable subscriptions, and routing preserve identical business meaning.
- Transactions, acknowledgments, redelivery, and DLQs neither drop nor duplicate side effects.
- Ordering per business key stays within committed contract bounds.
- Security, TLS, authorization, retries, and reconnects operate in the new environment.
- Backlogs, expired messages, scheduled deliveries, and poison messages are handled intentionally.

A migration can "connect cleanly" yet still break business behavior: selectors stop matching because property types changed; topic subscribers miss offline messages; new consumers ACK before DB commit; or messages route to DLQ due to altered redelivery policies.

**Completion is not the new broker opening its port.** Completion is when contracts are verified on the target broker, traffic has shifted, backlogs are reconciled, and operations has data-driven rollback decision gates.

~~~mermaid
flowchart LR
    A["Inventory + baseline"] --> B["Compatibility test"]
    B --> C["Migration rehearsal"]
    C --> D["Cutover gate"]
    D --> E["Canary / traffic switch"]
    E --> F{"Metrics + business checks pass?"}
    F -->|"Yes"| G["Stabilize + close rollback window"]
    F -->|"No, still at safe point"| R["Freeze target + rollback"]
    F -->|"No, new state created"| X["Reconcile / forward recovery"]
~~~

## 2. Defining Scope and Data Sources Before Testing

Before writing tests, build an inventory by **logical workload**, not just broker names:

| Group | What to Collect |
|---|---|
| Producer | Application, client version, protocol, destination, delivery mode, transaction, send timeout |
| Consumer | Application, concurrency, prefetch/consumer window, ACK mode, selector, retry behavior |
| Destination | Queue/topic, address/queue binding, routing type, durable subscription, DLQ, expiry |
| Message contract | Body format/schema, property names/types, correlation ID, group ID, priority, timestamp, TTL |
| Reliability | Persistent/non-persistent, transactions, redelivery count/delay, duplicate handling, idempotency |
| Security | TLS trust/key material, authentication mechanism, roles/permissions, certificate rotation |
| Operations | Monitoring, alert thresholds, backup/restore, capacity, disk, restart and failover procedures |
| Topology | Broker URLs, clusters/bridges/federation, DNS, load balancers, firewalls, and network paths |

Build a **destination map** from source to target. Example:

| Logical Workload | Source | Target | Contract |
|---|---|---|---|
| `billing.commands` | Classic Queue `billing.commands` | Artemis address + `ANYCAST` queue `billing.commands` | Competing consumers, transacted receive |
| `billing.events` | Classic Topic `billing.events` | Artemis `MULTICAST` address + subscriptions | Fan-out; offline subscribers require durable |
| `billing.retry` | Classic retry destination/policy | Artemis retry address or redelivery policy | Standardized delays and attempt limits |
| DLQ | `ActiveMQ.DLQ` or individual DLQs | Artemis `DLQ` / per-address DLQs | Operator browse, classify, redrive |

This is an illustrative map, not auto-generated config. Artemis addresses/queues and Classic physical destinations use different models. For every logical destination, record who creates it, routing type, send/receive permissions, and where expired/DLQ messages go.

### 2.1. Classifying Data by Transferability

- **Pending messages:** not yet ACKed by consumers; must be drained, bridged, or exported/replayed via a verified process.
- **In-flight deliveries:** dispatched but unACKed; require orderly consumer stop or transaction rollback so the broker returns them to pending.
- **Scheduled/delayed messages:** must check how the target broker models schedules and delivery timestamps.
- **Expired messages:** must not be resurrected during replay; preserve business expiration/deadlines.
- **DLQ/poison messages:** preserve error trails and decide explicitly whether to replay.
- **Durable topic subscription backlogs:** each subscription holds separate state; transfer and reconcile per subscriber identity.
- **Temporary destinations:** usually bound to a connection/session and cannot be treated like durable queues transferable as-is.
- **Open transactions:** must complete or roll back before cutover; transaction state cannot be cloned by changing endpoints.

Never use a single total `messageCount` as your inventory. Separate pending, delivering, scheduled, expired, DLQ, and per-durable-subscription backlogs.

## 3. Setting Compatibility Contracts and the Test Matrix

### 3.1. Distinguishing Standard JMS from Provider Extensions

JMS defines portable APIs/semantics like Queues/Topics, message headers, properties, selectors, delivery modes, acknowledgments, and transacted sessions. Yet brokers also add provider extensions:

- ActiveMQ Classic has OpenWire, destination policies, virtual topics, individual DLQ strategies, advisory messages, network of brokers, and custom properties/commands.
- Artemis has Core protocol, address/routing types, paging, address settings, broker plugins, federation/clustering, and its own management attributes.
- AMQP/OpenWire/Core do not automatically behave identically just because all carry JMS messages.
- Client failover URIs, reconnects, redelivery policies, and JNDI factory names use provider-specific syntax.

Maintain two columns in test reports: **Portable JMS Contract** and **Provider-Specific Behavior**. Where applications rely on extensions, establish clear adapter/migration decisions rather than assuming matching config names exist on the target.

### 3.2. Minimum Test Matrix

| Group | Scenario | Assertion |
|---|---|---|
| Connect/security | TLS, credentials, authorization | Producers/consumers only use granted rights; certs validated |
| Destination | Queue, topic, routing type, FQQN/physical name | Messages reach the intended logical consumer group |
| Payload | Text/Bytes/Map/Object messages, schema version | Bodies and encoding read intact |
| Properties | String, numeric, boolean, correlation ID, reply-to | Names, types, and values preserved per approved mapping |
| Selector | `IS NULL`, `IN`, comparisons, mixed types | Exact same message subset selected |
| Transactions | Send commit/rollback, receive commit/rollback | Message visibility and redelivery match contract |
| Acknowledgment | `AUTO`, `CLIENT`, transacted | No premature ACKs or mis-scoped ACKs |
| Retry/DLQ | N failures, delays, poison messages | Attempt limits, DLQ routing, metadata, and operator flow |
| Ordering | Single consumer, multi-consumer, message groups | Per-key ordering meets requirements |
| Expiry/schedule | TTL, scheduled delivery, expiry queue | Deadlines and delivery timing accurate |
| Durability | Persistent queues, durable subscriptions, restarts | Backlogs recover per failure model |
| Scale/failover | Consumer reconnects, broker restarts, cluster routing | Zero lost or duplicated business effects |
| Performance | Throughput, p95/p99, backlog drain | Meets SLO under representative load |

Each test case must record `testRunId`, business ID, broker/client versions, destination, start/end timestamps, and ACK outcomes. Never use `JMSMessageID` as a business key since replay often generates new IDs.

### 3.3. Compare Results by Contract, Not Internal Provider Fields

Classic and Artemis may expose delivery counts or DLQ metadata under different provider-specific property names. Tests should not force both brokers to emit identical internal attribute names. Instead, normalize observations:

~~~text
logicalMessageId
destination
bodyHash
applicationProperties
correlationId
deliveryAttempt
redelivered
acknowledged
expired
deadLettered
businessEffectCount
~~~

Test adapters read provider metadata and map it into the test harness's canonical record. Compare only fields the application actually relies on. Record internal fields separately for diagnostics.

## 4. Building a Shared Compatibility Test Suite

A practical pattern is defining contract tests independent of concrete factories, then running the same scenario against two separately configured `ConnectionFactory` instances. API packages (`javax.jms` vs. `jakarta.jms`) follow the client library; never force one class to compile against both namespaces simultaneously.

The helper example below uses **Jakarta JMS** and works with the Artemis Jakarta client. If the Classic source still uses `javax.jms`, build a matching source set/adapter or upgrade the Classic client to a Jakarta-compatible version after checking the support matrix.

### 4.1. Sending, Selecting, and Verifying Properties

~~~java
import jakarta.jms.ConnectionFactory;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

import java.util.UUID;

public final class MessagingContractProbe {
    public static void verifySelectorAndPayload(ConnectionFactory factory)
            throws Exception {
        String testId = UUID.randomUUID().toString();
        String queueName = "migration.contract";
        String selector = "migrationTestId = '" + testId
                + "' AND schemaVersion = 2";

        try (JMSContext producer = factory.createContext(
                JMSContext.SESSION_TRANSACTED)) {
            Queue queue = producer.createQueue(queueName);
            TextMessage message =
                    producer.createTextMessage("{\"orderId\":\"O-42\"}");
            message.setStringProperty("migrationTestId", testId);
            message.setIntProperty("schemaVersion", 2);
            message.setStringProperty("eventType", "OrderCreated");

            producer.createProducer().send(queue, message);
            producer.commit();
        }

        try (JMSContext consumerContext = factory.createContext(
                JMSContext.SESSION_TRANSACTED)) {
            Queue queue = consumerContext.createQueue(queueName);
            JMSConsumer consumer =
                    consumerContext.createConsumer(queue, selector);
            consumerContext.start();

            Message received = consumer.receive(5_000L);
            if (received == null) {
                throw new AssertionError(
                        "No matching message for " + testId);
            }
            if (!(received instanceof TextMessage text)) {
                throw new AssertionError("Expected TextMessage");
            }
            if (!testId.equals(
                    received.getStringProperty("migrationTestId"))) {
                throw new AssertionError("Wrong migration test ID");
            }
            if (received.getIntProperty("schemaVersion") != 2) {
                throw new AssertionError("Property type/value changed");
            }
            if (!"{\"orderId\":\"O-42\"}".equals(text.getText())) {
                throw new AssertionError("Body changed");
            }

            consumerContext.commit();
            consumer.close();
        }
    }
}
~~~

This is a **contract probe**, not exhaustive coverage for every behavior. The destination `migration.contract` must be provisioned/auto-created safely on both brokers. During parallel testing, isolate destination namespaces or use marker selectors as shown; clean up fixture messages/queues afterward. If source and target use different API namespaces, each client's adapter exposes the same contract method.

### 4.2. Testing Rollbacks and Redelivery

In a single scenario, verify:

1. Send a message with a unique business ID and commit.
2. Transacted consumer receives the message and rolls back.
3. A fresh consumer receives the same business ID again.
4. Verify redelivery flags/attempt metadata per provider.
5. Commit the final delivery.
6. Repeat with repeated failures past the retry limit to verify DLQ routing.

Both brokers do not need identical delivery-count header names; the contract must guarantee workable retry budgets and poison-message handling. If applications read provider-specific headers directly, tests must prove compatible mappings or refactor behind an adapter.

### 4.3. Testing Offline Topic Subscriptions

For event fan-out:

- Create a durable subscription with a fixed client ID and subscription name.
- Close the subscriber while keeping the subscription intact.
- Publish persistent events.
- Reconnect with the exact same identity.
- Verify the subscriber receives all events published while offline.
- Delete the subscription during teardown.

Separately test non-durable subscriptions to verify events are not retained for offline subscribers. Never extrapolate topic durability from queue tests.

## 5. Preparing Rehearsals: Target Environments Must Mirror Production

A rehearsal runs the migration against representative configurations and datasets. The target environment must pin:

- Broker image/version/digest.
- Client artifacts/versions and protocols.
- TLS/authentication/authorization.
- Destination definitions, routing, selectors, address settings, and DLQs.
- Persistence modes, journal/disk classes, and paging limits.
- Heap, memory, file descriptors, CPU, IOPS, and network limits.
- Monitoring/alerts, backup/restore, and operational access.

Use cloned datasets or fixture-generated message corpuses. **Never mount a source broker store directly onto a target broker** to test: Classic KahaDB and Artemis journals are incompatible formats; even within the same broker family, version-specific upgrade/restore steps apply.

### 5.1. Rehearsing with a Message Corpus

Build a stratified corpus covering:

- Standard small messages with typical properties.
- Large messages and binary payloads.
- Messages with missing/NULL selector properties and varied data types.
- Priority, TTL, scheduled deliveries.
- Messages with correlation IDs, reply-to, and group IDs.
- Persistent and non-persistent messages.
- Poison messages and already-redelivered messages.
- Queue backlogs and durable topic subscription backlogs.

Attach stable `migrationBatchId`/business IDs and save a manifest recording counts, body hashes, and expected destinations. On the target, verify received counts, hashes, properties, per-key ordering, and terminal states (ACK/DLQ/expired).

### 5.2. Measuring Baselines Before Changing Anything

During a representative load window, capture:

| Metric | Source Baseline | Target Rehearsal |
|---|---|---|
| Send success/error rate | Measured per workload | Compare same corpus/load |
| Receive/ACK throughput | Measured per consumer group | Compare same concurrency |
| p95/p99 send-to-ack latency | Per destination | Compare against SLO |
| Pending/oldest message age | Per queue/subscription | Backlog drain behavior |
| Redelivery/DLQ/expired | Per logical workload | No abnormal spikes |
| CPU/heap/direct memory | Per node | Sufficient headroom |
| Journal/paging disk I/O | Per node | Disk latency/capacity |
| Reconnect/auth failures | Per client | Within thresholds |

Compare identical load profiles, payloads, and consumer concurrency. Never compare an idle source against a target replaying a massive backlog.

## 6. Choosing a Traffic Shifting Method

No single strategy fits every workload. Choose based on ability to pause producers, backlog transfer options, and ordering requirements.

| Method | Best Fit | Main Risk |
|---|---|---|
| Stop-and-drain | Maintenance window available; queues can drain cleanly | Downtime scales with drain duration |
| Freeze + export/replay | Need reconciled backlog migration | Tooling must preserve metadata/idempotency; ordering may shift |
| Broker bridge/federation/network connector | Supported and well-tested interop between brokers | Header/ACK/transaction mapping, loops, bridge lag |
| Partition/tenant canary | Workloads separable cleanly by key/tenant | Requires single-owner enforcement per partition |
| Dual-publish/dual-write | Only when downstream is idempotent with reconciliation | Duplicates, ordering races, partial commits |

### 6.1. Stop-and-Drain Is the Easiest to Control

General flow:

1. Stop accepting new producer writes or switch producers into maintenance mode.
2. Wait for open producer transactions to commit/roll back.
3. Stop spawning new consumers; let active consumers finish in-progress messages.
4. Watch delivering/in-flight counts reach 0 or identify deliveries that will roll back.
5. Wait for source pending backlogs to hit 0 if full drain is contracted.
6. Reconcile DLQs, expiry, and durable subscriptions separately.
7. Point producer/consumer endpoints to target.
8. Start consumers first (or per rehearsed order), then producers.
9. Send canary markers and verify business effects/ACKs.
10. Gradually open remaining traffic.

If backlogs cannot drain within the maintenance window, choose export/replay or a bridge with thoroughly tested semantics. Never declare a zero-loss cutover merely because source queue counts dropped.

### 6.2. Bridges/Forwarding Are Not Store Clones

Broker bridges forward messages over supported protocols; they do not verbatim replicate transactions, queue metadata, subscription state, or provider extensions. Before relying on one, test:

- When does source ACK happen relative to target ACK?
- Does the target broker store persistent deliveries properly?
- How are headers/properties, expiration, priority, and group metadata mapped?
- Can a bridge reconnect resend already-forwarded yet unACKed messages?
- Can forwarding loops or bounce-backs to the source happen?
- Is per-key ordering preserved with parallel bridges/consumers?
- Who owns DLQ/poison behavior on source vs. target?

Retain source messages until the target confirms per the bridge contract; idempotency remains mandatory because crashes between brokers can produce duplicates.

### 6.3. Dual-Publish Demands Idempotent Design

Sending the same event to two brokers does not form an atomic transaction across independent systems. Failure modes include:

- Source accepts, target times out.
- Target accepts, producer loses the response.
- Both accept, only one ACKs.
- Old and new consumers both trigger side effects.
- The two streams complete out of order.

If dual-publish is unavoidable, use a transactional outbox with stable event IDs, per-target delivery state, bounded retries, and a consumer inbox/idempotency store. Never rely on `JMSMessageID` as a stable event ID across publishes/replays.

## 7. Cutover Gate: Prerequisites Before Flipping Endpoints

Never start cutover just because a rehearsal "mostly worked". Require sign-off on a checklist with named owners:

- [ ] Compatibility tests pass for every critical destination.
- [ ] Source and target versions/clients/protocols/configs are documented.
- [ ] Security/TLS/authorization tested with production-equivalent principals.
- [ ] Source backups have a successful restore rehearsal.
- [ ] Target persistence/volumes/monitoring/alerts are ready.
- [ ] Destination maps provisioned; queues/topics/routing/DLQs verified.
- [ ] Producer/consumer configs can switch endpoints rapidly and config rollback has been tested.
- [ ] Backlogs, delivering, scheduled, DLQ, expired, and durable subscriptions inventoried.
- [ ] Freeze/drain/export/replay plan has concrete timings and owners.
- [ ] Business IDs, duplicate detection, and reconciliation dashboards are live.
- [ ] Rollback triggers, decision owners, and rollback window deadline agreed.
- [ ] Zero test clients or probe consumers remain attached to production destinations.

**No-go** if evidence is missing for message inventory, target persistence, security, or source restore capability. Delaying a cutover is far cheaper than untangling lost or duplicated business transactions afterward.

## 8. Executing Cutover with a Single Write Stream

### 8.1. Before the Cutover Hour

- Confirm change window, decision owner, and incident communication channels.
- Disable unplanned auto-scaling/redeploys that could respawn old source consumers.
- Confirm source backups, target health, secrets/certificates, and endpoint configs are staged.
- Verify every producer/consumer instance picked up the intended config version.
- Record baseline queue counts, delivering counts, oldest age, DLQ, expired, consumer counts, and business outbox/inbox watermarks.
- Prepare source **fencing**: stop producers/consumers or revoke send/receive rights post-drain; never just flip DNS while stale clients hold open connections.

### 8.2. Freeze, Drain, and Switch Endpoints

Sample stop-and-drain timeline:

| Phase | Action | Gate to Advance |
|---|---|---|
| T-30 min | Check backups, config hashes, destination maps, alerts | Owners confirm READY |
| T-10 min | Stop producers from accepting new requests; outbox keeps holding events | Zero new producer writes hitting source |
| T-8 min | Wait for open send transactions to commit/roll back | No producer transactions in unknown state |
| T-5 min | Stop source consumers from taking new work; wait for in-flight completion | Delivering count reaches 0 or controlled rollback done |
| T-0 | Reconcile pending/DLQ/scheduled/expiry; drain/export per runbook | Source inventory matches manifest |
| T+ | Switch connection factory/endpoints to target; start target consumers | Target consumers registered and ready |
| T+5 | Open canary producers; send marker batch | Target ACKs and business effects accurate |
| T+10 | Ramp traffic gradually while gates hold | Zero rollback triggers fired |
| T+N | Open full traffic; continue monitoring | Stabilization window completes |

Timings are illustrative; rehearsals must establish real durations based on backlog and SLA.

**Single-writer rule:** at any given time, each logical partition/tenant/destination has only one side permitted to receive business producer writes. If both source and target ingest the same events, dedicated dual-publish/outbox and idempotency mechanisms are mandatory. Never point client failover URIs across two independent brokers assuming it acts as load balancing.

### 8.3. Startup Order for Consumers and Producers

For queue workloads, typically:

1. Target broker already has destinations, security, persistence, and consumers.
2. Target consumers connect while holding off non-canary traffic.
3. Switch canary partition producers to target.
4. Verify sends, receives, DB effects, and ACKs.
5. Shift subsequent partitions one by one.
6. Re-enable source consumers only if rollback is declared and target traffic is fenced.

For topics, provision durable subscriptions on the target **before** publishing events subscribers must receive. Opening producers before durable subscriptions exist creates an unrecoverable gap for offline subscribers.

### 8.4. Canary by Tenant or Partition

Pick an isolated slice, such as `tenant-042` or partition `accountHash mod N`. Keep all messages for the same business key on the same broker throughout the canary to avoid breaking ordering.

Ramp traffic in steps—e.g., 1% → 5% → 25% → 50% → 100%—only while:

- Send/receive/auth errors show no abnormal increase.
- p95/p99 latency stays below approved thresholds.
- Oldest message age and backlog drain remain within SLO.
- DLQ/redelivery/expired counts do not grow unexpectedly.
- Zero duplicate business IDs or ordering violations occur.
- Consumer counts, delivering counts, and ACK throughput match expected worker counts.

Percentages are illustrative. If workloads cannot be partitioned safely, use stop-and-drain instead of random per-message canaries.

## 9. Post-Cutover Observability: Tie Metrics to Business IDs

### 9.1. Minimum Dashboard

| Layer | Metrics | Signals to Investigate |
|---|---|---|
| Client | Connect/reconnect failures, auth failures | Clients still hitting source or invalid credentials |
| Producer | Send errors, timeouts, commit failures, p95/p99 | Slow broker, unknown transaction outcomes |
| Queue | Pending, delivering, oldest message age | Backlog stalled or messages stuck in-flight |
| Consumer | Receive/ACK rates, handler errors, processing latency | Consumers idle or ACKing prematurely |
| Reliability | Redeliveries, delivery attempts, DLQs, expired | Policy mismatch vs. source or poison-message spike |
| Business | Unique IDs, duplicate effects, missing IDs, per-key sequences | Messages arrived but business state is wrong |
| Runtime | Heap, direct memory, CPU, disk latency, journal/paging | Target under-provisioned or slow storage |
| Topology | Cluster/bridge lag, connection states, route counts | Unstable forwarding or misconfigured topology |

Never reconcile across migration using raw broker enqueue/dequeue counters when provider metric definitions differ. Use business ID manifests and application states to confirm which messages were sent, received, committed, and completed.

### 9.2. Alert Thresholds Derived from Baseline

**Illustrative** thresholds—replace with your system's SLOs and normal variance:

- Send/receive error rate > 0.5% over 5 minutes or noticeably higher than source baseline.
- p95 send-to-ACK > 2x baseline over 10 minutes.
- Oldest message age exceeds destination SLO.
- Sudden DLQ/expiry spike or any critical business event landing in DLQ.
- Duplicate business effects > 0.
- Per-key ordering violations > 0 where ordering is a mandatory contract.
- Target disk/heap exceeds capacity limits; sustained journal write latency.
- Bridge lag not shrinking or source pending backlog failing to drain on schedule.

Do not treat these figures as ActiveMQ defaults. Lock thresholds prior to the change window so responders never debate measurement rules mid-incident.

### 9.3. Canary Markers and Reconciliation

Each canary batch carries a manifest:

~~~text
migrationId: MIG-2026-11-17-A
partition: tenant-042
expectedMessages: 500
businessIds: [evt-0001 ... evt-0500]
expectedDestination: billing.commands
bodyHashAlgorithm: SHA-256
~~~

Reconcile:

- Did every ID in the manifest reach its expected terminal state?
- Did canary consumers pick up any ID outside the manifest?
- Do body hashes and critical properties match?
- Was any ID processed on both source and target?
- Are any business effects missing or duplicated in the DB?
- Do any IDs in DLQ/expiry need operator review?

Under high throughput, avoid logging full payloads; use controlled IDs/hashes/metadata and store reconciliation outputs with proper retention and audit controls.

## 10. Defining Rollback Points Before Traffic Shifts

Rollback must be defined **before** cutover. Endpoints can revert quickly, but messages and business side effects already created on the target do not automatically move back to the source.

### 10.1. Three Rollback States

| State | What Happened | Appropriate Action |
|---|---|---|
| **R0 — Pre-target writes** | Producers still write only to source; target received zero business messages | Revert configs to source, verify client reconnects; simplest rollback |
| **R1 — Target received, zero business processing** | Target holds pending messages but no consumer committed side effects | Freeze target, inventory, export/replay back to source per manifest; then switch endpoints |
| **R2 — Target committed business work** | Target consumers committed DB/API side effects or emitted downstream events | Never just flip endpoints. Reconcile business IDs, fence consumers, deduplicate/compensate, or forward-recover |

**Simple endpoint rollback ends the moment the target begins creating non-atomically reversible business side effects.** If the target merely accepted messages without processing them, you can still revert via a reconciled export/replay workflow; never abandon messages inside the target while turning source consumers back on and calling it done.

### 10.2. Rollback Decision Boundaries

Establish clear checkpoints:

- **Checkpoint A — before producer switch:** source is sole owner; config rollback is clean.
- **Checkpoint B — target accepted canary without business commits:** can freeze, move pending messages back to source, and roll back if replay tooling was rehearsed.
- **Checkpoint C — target consumers committed business effects:** reconciliation mandatory; decide rollback vs. forward recovery from DB/outbox/inbox states rather than broker queue depths alone.
- **Checkpoint D — full traffic open and stabilization window elapsed:** rollback window closes; subsequent issues follow incident/DR runbooks.

Define who signs off each checkpoint, which metrics must be captured, and when the source is fenced. Keeping the source process running while blocking writes/consumes aids diagnostics; never allow source and target to process the same partition concurrently.

### 10.3. Non-Negotiable Rules

- One partition has one broker owner at any moment.
- Freeze producers before moving pending messages.
- Wait for or roll back in-flight transactions before exporting.
- Preserve stable business IDs on replay.
- Never resurrect expired messages if their business deadline has passed.
- Never treat broker queue counts as proof that business transactions committed.
- Retain source data and backups throughout the entire rollback window.

## 11. Rollback Runbooks by State

### 11.1. Rollback at R0: Target Received No Messages

1. Halt producer rollout/canary.
2. Restore saved source endpoint/config versions.
3. Restart/reconnect clients per actual deployment workflow; confirm zero connections remain on target.
4. Reopen source consumers and producers.
5. Send a fresh canary marker; verify business effects and ACKs.
6. Preserve the target for investigation; do not delete volumes or logs.

### 11.2. Rollback at R1: Target Holds Pending Yet Unprocessed Messages

1. **Fence target:** stop target producers and consumers; wait for in-flight to reach 0 or roll back uncommitted sessions.
2. Capture target inventory: pending, delivering, scheduled, expired, DLQs, and durable subscriptions.
3. Export/replay pending messages via rehearsed tooling, preserving stable business IDs, bodies, critical properties, expiration, and ordering keys.
4. Load into source while source consumers remain paused.
5. Reconcile the source manifest post-replay; verify zero missing/duplicated IDs.
6. Switch endpoints back to source, start consumers, and only then start producers.
7. Monitor duplicate/idempotency metrics and oldest message age.

Never copy journal/KahaDB files from target back to source. Move messages via supported bridge/export/import/replay, or restore a broker-family/version-matched snapshot if that path was explicitly designed.

### 11.3. Rollback at R2: Target Already Created Business Effects

1. Stop new producers and fence target consumers to halt further side effects.
2. Capture target pending/delivering/DLQs alongside business outbox/inbox/processed ledgers.
3. Reconcile every stable business ID: unreceived, in-progress, DB committed, downstream emitted, ACKed.
4. Pick a path:
   - **Forward recovery:** fix the target issue and continue processing on target; often lower risk once target owns state.
   - **Compensating action:** reverse business actions via audited compensating transactions if business rules permit.
   - **Controlled reverse migration:** replay unfinished IDs back to source, deduplicate processed IDs, and preserve per-key order.
5. Open source consumers only after single-owner-per-partition and reconciliation pass.
6. Verify downstream consumers will not reprocess older copies.

Never run purge operations just to zero out queue counts. Never wipe target data while reconciliation or recovery may still depend on it.

## 12. Prerequisites Making Rollback Feasible

- Stable business IDs exist before publish and stay immutable across retries/replays.
- Consumer inbox/idempotency keys block duplicate side effects.
- Transactional outboxes or delivery ledgers track producer events requiring replay.
- Pending, in-flight, scheduled, DLQ, and durable subscription backlogs can be inventoried.
- A supported message transfer path exists, tested to preserve bodies/properties/expiration.
- Source/target fencing mechanisms prevent two consumer groups from owning one partition simultaneously.
- Sent/received/ACKed/DB-committed manifests exist for reconciliation.
- Source store and backups stay intact across the rollback window.
- Named decision owners and time limits exist for R0/R1/R2 states.

Without stable business IDs or a way to distinguish already-committed business effects, rolling back past R2 risks duplicates or lost transactions. In that case, keep the system frozen and execute controlled reconciliation before reopening traffic.

## 13. Versioned Endpoint Config Example for Fast Rollback

Never hand-edit individual Pods during a change window. Put endpoints into versioned configuration, roll out uniformly, and retain before/after revisions:

~~~yaml
# application-messaging.yaml — example app-consumed config
messaging:
  broker:
    url: tcp://artemis-target.internal:61616
    client-id: billing-worker
    connect-timeout: 5000
    reconnect:
      enabled: true
  destinations:
    commands: billing.commands
    events: billing.events
~~~

Pre-migration source config pointed to the Classic endpoint. Changing the endpoint alone does not alter destination semantics or client libraries; client artifacts and destination adapters must deploy together. Reverting to Classic `javax.jms` may require rolling back an application release, not merely editing a URL.

A release record should track:

~~~text
migrationId: MIG-2026-11-17-A
sourceBroker: classic-prod-a
sourceConfigVersion: billing-messaging-v41
targetBroker: artemis-prod-a
targetConfigVersion: billing-messaging-v42
clientArtifact: artemis-jakarta-client:<approved-version>
trafficOwner: tenant-042
rollbackState: R1
decisionOwner: on-call-messaging-lead
~~~

Values are examples. Never record passwords, tokens, private keys, or credential-bearing connection strings in release records.

## 14. Rehearsing Rollback: Test the Return Path Too

A migration rehearsal testing only forward cutover is incomplete. Execute at least:

1. **R0:** target has received zero messages; revert endpoints to source and verify client reconnects.
2. **R1:** target holds pending messages; freeze, export/replay, reconcile business IDs, and revert to source.
3. **R2:** target committed partial business effects; run reconciliation/inbox deduplication proving zero duplicate side effects.
4. **Bridge failure:** drop connectivity between forwarding and ACK; verify duplicate/retry handling.
5. **Stale client config:** leave some instances on old config; verify fencing prevents split source/target ownership.
6. **Offline topics:** durable subscriber backlogs on source/target; verify subscriber identity and zero lost events.
7. **Expiry/DLQ:** near-TTL and poison messages; verify replay never revives expired messages unexpectedly.
8. **Ordering:** identical business keys across canary/replay; verify per-contract sequencing.

Measure time spent per step, IDs moved, duplicates caught, manual interventions needed, and achieved RTO. If rollback misses RTO, revise the strategy or shrink the cutover blast radius.

## 15. Decision Logs and Post-Cutover Reports

Record at each checkpoint:

~~~text
migrationId:
timestamp:
sourceConfigVersion:
targetConfigVersion:
trafficPercent:
sourcePending / sourceDelivering:
targetPending / targetDelivering:
sourceDLQ / targetDLQ:
oldestMessageAge:
sendErrorRate:
receiveAckRate:
p95 / p99 latency:
duplicateBusinessIds:
missingBusinessIds:
orderingViolations:
decision: CONTINUE | HOLD | ROLLBACK | FORWARD_RECOVERY
decisionOwner:
evidenceLink:
~~~

After the stabilization window:

- Confirm zero legacy producers/consumers and zero unclassified backlogs remain on source.
- Retain source data/backups per retention and audit policy; never delete immediately post-cutover.
- Lock target SLOs, alerts, capacity limits, and backup/restore runbooks.
- Update service discovery, credential rotation, and access policies.
- Document any Classic extensions still relied upon or accepted Artemis-specific behaviors.
- Formally close the rollback window with an audited decision; subsequent events follow DR/incident processes.

## 16. Common Migration Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Testing only connect/send | Breaks selector, transaction, DLQ, or durable subscription semantics | Run contract matrix on both brokers |
| Copying KahaDB into Artemis journal | Incompatible stores; target cannot read | Verified export/replay or bridges |
| Letting both brokers accept writes to one queue | Duplicates and ordering races | Single-writer per partition |
| Using `JMSMessageID` as migration key | ID changes on replay | Stable business ID/outbox |
| Starting target consumers before target subscriptions exist | Offline subscribers can lose events | Provision durable subscriptions before producers |
| Watching queue counts only | Misses in-flight, DLQ, expired, or business duplicates | ID manifests + delivery/ACK + DB reconciliation |
| Flipping endpoints after target committed side effects | Source may reprocess same business events | R2 reconciliation/forward recovery |
| Skipping source backups | Unable to recover pre-cutover state | Backups and restore rehearsals |
| Untested bridge crash windows | Forwarded before source ACK resolved, creating duplicates | Test bridge reconnects and idempotency |
| Switching DNS while legacy client connections stay alive | Both brokers process traffic | Explicit client rollouts/fencing, inspect connection inventories |

## 17. Migration Sign-Off Checklist

- [ ] Destination maps and message contracts reviewed?
- [ ] Compatibility decisions made for clients/protocols/provider extensions?
- [ ] Test corpus covers headers, properties, selectors, transactions, DLQs, TTL, ordering, and durable subscriptions?
- [ ] Rehearsals ran with production-like versions/configs/capacities?
- [ ] Baseline SLOs and rollback thresholds locked prior to change window?
- [ ] Source backups restore-tested?
- [ ] Pending, in-flight, scheduled, expired, DLQ, and durable subscription backlogs inventoried?
- [ ] Single-writer/fencing per partition verified?
- [ ] Canary confirmed both broker ACKs and business effects?
- [ ] Stable business IDs, inbox/outbox, and reconciliation active?
- [ ] R0/R1/R2 rollbacks rehearsed, including replay and R2 compensation/forward recovery?
- [ ] Decision owners, checkpoints, rollback window, and RTO documented?
- [ ] Source data retained until migration receives formal sign-off?

## 18. Conclusion

Shifting traffic between ActiveMQ Classic and Artemis must be governed by **contract tests, rehearsals, inventories, and business reconciliation**. The JMS API preserves part of portable semantics, yet protocol, address/routing, durable subscription, redelivery, DLQ, and management behaviors still differ across providers. Never copy stores across broker families; drain, bridge, or export/replay through verified mechanisms.

The most critical rollback boundary is when the target begins committing business side effects. Prior to that, you can freeze the target, move pending messages back to the source, and revert endpoints per manifest. Afterward, flipping a URL is insufficient: you must reconcile stable business IDs, deduplicate, compensate, or forward-recover. Every partition needs one clear owner, every message needs a stable business ID, and every cutover decision must rest on metrics and evidence.

A migration should only be considered stable once the target handles contracts accurately under real load, backlogs and side effects reconcile, the source is fenced, backup/restore is ready, and the rollback window is closed with an audited sign-off.
