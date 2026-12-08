# Testing Failover with Replicas, Sentinel, and Cluster

Failover is not merely a replica switching roles to become primary. For a Java application, success also requires the client to discover the new write endpoint, operations to resume within budget, data to be reconciled, and unknown outcomes not to cause duplicate side effects.

A Redis replica, a Sentinel deployment, and a Redis Cluster each use different recovery mechanisms. Therefore, you cannot use the same "stop Redis and wait for PING" check to prove every model is fault-ready. This lesson builds a controlled testing approach that separates data loss from lost responses and measures recovery through the application's actual client path.

The concepts and illustrative commands align with Redis 7.2. When implementing tests, pin the actual server version, Java client, replication configuration, and failover thresholds your project must support.

## 1. Three Topologies Carry Three Different Responsibilities

| Topology | Primary Mechanism | What It Does Not Provide Automatically |
|---|---|---|
| Primary with replica | Copies data from primary | Does not elect and advertise a new primary like Sentinel/Cluster |
| Sentinel | Monitors Redis, orchestrates failover, and provides primary discovery | Does not shard keys by hash slot |
| Redis Cluster | Partitions slots, routes requests, and fails over within the cluster | Does not make multi-key transactions atomic across arbitrary slots |

A replication test can prove a replica receives data and resynchronizes after an interruption. If you want automatic promotion when a primary dies, you must test the orchestration system in use. Never fail a simple primary–replica setup merely because it lacks unconfigured automatic election.

Conversely, a replica still answering `PING` does not prove the system has a new primary or that the application can write again.

## 2. Define Pass Criteria Before Injecting Faults

Define at least four groups of criteria:

| Group | Questions to Answer |
|---|---|
| Role and topology | Who is the new primary, which replicas follow it, and which slots belong to which node? |
| Availability | How long do application writes stop, and when do they stabilize? |
| Data | What happened to acknowledged writes and unknown-outcome writes? |
| Application safety | Do retries cause duplicates, does the client keep writing to the old node, or is work abandoned? |

For example, a requirement might state: when a primary process dies, the system must resume writes through the application client within the defined budget, preserve the committed data tier, and never turn one operation ID into two side effects.

Time budgets must reflect configured thresholds and service requirements. A failover deadline shorter than configured failure-detection intervals guarantees failure without providing useful insight.

Also specify RPO (acceptable data loss) and RTO (required functional recovery time). Calling "failover succeeded" without stating both dimensions is too vague.

## 3. Test Topologies Must Include All Required Components

### 3.1. Primary–Replica

Use at least one primary and one replica. Verify replication before injecting faults and confirm resynchronization when the replica or link returns.

### 3.2. Sentinel

An illustrative topology includes one primary, two replicas, and three Sentinels. Sentinels must be able to observe and communicate as configured; placing all three inside a single shared failure domain does not test surviving loss of that domain.

```mermaid
flowchart LR
    A[Java Application with Sentinel Client] --> S[Three Sentinels]
    S --> P[Current Primary]
    S --> R1[Replica 1]
    S --> R2[Replica 2]
    P --> R1
    P --> R2
    A --> P
```

Quorum establishes agreement that the primary is down under Sentinel rules, while authorizing failover also depends on a Sentinel majority. Never interpret a low quorum as enabling election when only a single isolated Sentinel remains.

### 3.3. Cluster

A common topology for testing loss of a primary has three primaries and corresponding replicas—six Redis nodes in total. A primary-only Cluster without replicas cannot demonstrate replica promotion when a primary is lost.

Ensure full node-to-node connectivity, cluster bus access, and proper announced addresses. A single standalone Redis container cannot substitute for this topology.

## 4. Verify Announced Addresses Before Testing Failover

In containers, a client may reach a seed endpoint yet fail to reach the addresses returned by Sentinel or Cluster.

Key questions:

- Is Java running inside the same container network or on the host?
- Does Sentinel return a master address reachable by Java?
- Which hostname and port does Cluster advertise for each node?
- Are randomly mapped host ports reflected accurately along the client path?
- If TLS is enabled, do announced hostnames match certificate SANs?

Calling `getMappedPort` for one seed does not automatically fix every endpoint advertised by Cluster. You may run the test process inside the same network or configure client-supported address mapping, but verify every endpoint involved.

Do not inject faults if the baseline cannot write through the real application client. Otherwise, failover tests get mixed up with pre-existing network setup errors.

## 5. Baseline Conditions Before Every Fault Injection

Start a run only when:

1. Primary/replica roles match expectations.
2. Required replicas are connected and have received a baseline marker.
3. Sentinels see the master and the participants needed for election.
4. For Cluster, the cluster is stable and required slots are served.
5. The application reads and writes through its real client, serializers, and credentials.
6. No previous resync or failover remains unfinished.

Observation commands to run:

```redis
ROLE
INFO replication
SENTINEL get-master-addr-by-name commerce-master
SENTINEL master commerce-master
SENTINEL replicas commerce-master
SENTINEL sentinels commerce-master
CLUSTER INFO
CLUSTER NODES
```

Send Sentinel commands to Sentinels and Cluster commands to Cluster nodes. Not every endpoint supports every command in that list.

A marker verified on a replica via an appropriate read path is useful baseline evidence. Never compare offsets across nodes while ignoring replication IDs and role changes; offsets must be interpreted within the right replication lineage.

## 6. Log Operations Outside the Faulted Redis

To measure data retention, do not overwrite a single `latest` key and inspect the final value. If intermediate writes were lost, the surviving final key hides them.

Use a dedicated key per operation:

```text
fo:{run-<id>|p07}:op:<operationId>
```

The value stores the operation ID, producer sequence number, and deterministic verification data. Any retry of the same operation must preserve the corresponding ID and content per contract.

Keep a test ledger outside the faulted Redis recording:

| Recorded Status | Meaning |
|---|---|
| Acknowledged success | Client received a success reply for the call |
| Explicit rejection | Received a non-execution reply per command contract |
| Unknown outcome | Timeout, disconnect, or missing reply preventing a conclusion |

For single-command operations like `SET` on a dedicated key, reconciliation is straightforward. For multi-command scripts or transactions, preserve per-step results and do not assume every error reply means zero side effects.

Never take the highest acknowledged sequence number and infer all earlier numbers succeeded. Concurrent requests can succeed or fail out of order.

Test-data TTLs must outlast the entire fault and reconciliation window, or be omitted by design. Keys expiring naturally during a test must not be counted as failover data loss.

## 7. Asynchronous Replication and the Limits of WAIT

A primary can reply success before an eligible replica receives that write. Therefore, a primary-acknowledged write has no automatic guarantee of existing on whichever new primary gets promoted.

Tests can classify writes as:

```text
primary-acknowledged
replication-confirmed per chosen policy
unknown-outcome
```

When using `WAIT`, recognize that it waits for replication acknowledgments of prior writes on the **same connection**. Issuing `SET` on connection A and `WAIT` on pooled connection B does not verify the write scope the test author expects.

Protocol example on a dedicated connection:

```redis
SET fo:{run-example|p07}:op:001 payload-001
WAIT 1 2000
```

Record the return count of `WAIT`. If fewer than the requested number of replicas acknowledge within the timeout, do not classify the operation as having met the replication policy.

`WAIT` does not turn Redis into a strongly consistent system and does not guarantee disk persistence. Which replicas acknowledged, which replica gets promoted, persistence settings, and crash windows all still matter.

Similarly, `min-replicas-to-write` and lag thresholds can reject writes when suitable replicas are missing, yet they are not proofs against all data loss or split-brain scenarios. Tests must verify real behavior and detection intervals under your configuration.

## 8. Choose Faults Based on What You Want to Prove

| Fault Type | What Gets Tested | What Is Not Proven by This Fault Alone |
|---|---|---|
| Graceful primary stop | Role transition after controlled shutdown | Sudden crash windows |
| Abrupt process kill | Reaction to immediate primary loss | Power loss and storage failure models |
| Cut network from client to primary | Client timeout/reconnect behavior | Whether Sentinel sees primary as down |
| Cut network from Sentinel to primary | Detection and election from Sentinel's view | Whether all clients share that network view |
| Cut replication link | Lag, RPO, and write-acceptance rules | Automatic failover while primary stays healthy |
| Multi-way network partition | Quorum, majorities, and divergent views | One simple fault standing in for every directional cut |

Partitions must specify which connections are blocked in each direction. Asymmetric (one-way) blocking behaves differently from symmetric blocking.

Never use a client losing connectivity to Redis as proof that Sentinel or Cluster considers the primary dead. Servers and monitors may still communicate normally.

All faults should run inside an isolated test topology with bounded duration and a restoration path. Modifying shared environment networks is never necessary for a valid test.

## 9. Primary–Replica Scenario: Resync and Lost Write Exposure

A baseline scenario:

1. Write a marker and verify the replica received it.
2. Stop the replica or sever replication.
3. Continue writing to the primary per configured policy.
4. Record which commands succeeded, were rejected, or stayed unknown.
5. Restore the replica and wait for catch-up via an observable condition.
6. Verify new markers and final roles.

A scenario exposing RPO limits:

```text
replication is severed
primary accepts a new write
primary dies before the replica receives that write
replica is promoted via a defined test procedure
reconcile operation IDs on the new primary
```

This scenario is valid only when configuration permits writes in that window. If missing-replica policy rejects writes, wait and verify rejection based on the configured lag window rather than assuming a network cut takes effect instantaneously on every write decision.

A lost write under asynchronous replication can demonstrate a known configuration boundary rather than a client bug. If business requirements cannot tolerate that loss, test results should drive design or SLA changes—not removing the assertion.

## 10. Sentinel Scenario: Measuring from Fault to Steady Writes

A Sentinel run can follow this sequence:

1. Verify baseline state and master address from Sentinel.
2. Run workload through the application's real Sentinel client.
3. Record fault start timestamp using the coordinator's monotonic clock.
4. Kill the old primary process or apply the specified partition.
5. Observe Sentinel detecting down state and electing a new primary.
6. Verify the new primary's role and that the client automatically discovers it.
7. Wait for a sustained streak of successful reads/writes meeting criteria.
8. Reconcile acknowledged and unknown operations.
9. Restore the old node and verify it rejoins the current topology rather than reclaiming primary unexpectedly.

Do not manually update application configuration to the new replica's address mid-test if the goal is testing automatic discovery. Doing so only tests server promotion while bypassing the client behavior you need to verify.

Likewise, do not test using only a brand-new connection opened after the incident. Real applications hold long-lived connections and pools; reconnect paths for those existing resources must be exercised.

Once the old node returns, verify its role and replication direction. Never assume the original address must become master again simply because it started as primary.

## 11. Cluster Scenario: Identify the Affected Shard

Before injecting faults, use a test keyspace with controlled tags and verify actual slot placement:

```redis
CLUSTER KEYSLOT fo:{run-example|p07}:op:001
CLUSTER NODES
```

Keys sharing the same hash tag in the example map to the same slot, helpful when targeting a single shard. Distinct tags do not guarantee distinct primaries; inspect actual distribution.

A test sequence can include:

1. Run workload across the target slot and several control slots.
2. Identify the primary owning the target slot and its replica.
3. Disconnect or kill the target primary.
4. Observe the cluster and replica promotion when election conditions hold.
5. Keep the application Cluster client running so it handles errors and refreshes topology.
6. Verify the target slot has a serving owner and new writes stabilize.
7. Reconcile data per protected slot or shard.
8. Restore the old node and wait for topology stability before another run.

Losing both the primary and replica of a shard creates different expectations than losing only the primary. Slots may become unserviceable; full-coverage settings and cluster-down options dictate command rejection scope. Document those settings as test inputs.

Never treat a `PING` to another node as recovery for a broken slot. What matters is reading and writing keys in that slot through the Cluster client.

## 12. Distinguish Recovery Milestones

A helpful timeline:

```text
tFault        fault injected
tDetected     orchestrator observes failure per test criteria
tPromoted     new primary's role verified
tClient       application client executes operations against right topology
tSteady       sustained operations meet steady-state criteria
```

Application downtime should normally be measured up to `tSteady`, not merely until a log line announces promotion. One brief successful write followed by more errors does not prove the system has caught up.

You may require a streak of consecutive successes within a window, or error rates and latency returning below chosen thresholds. Exact values depend on SLOs and test load.

Intervals within the same Java process can use `System.nanoTime()`. If computing intervals from logs across machines, account for clock skew; never subtract timestamps from unsynchronized clocks as exact measurements.

Application retry paths contribute to recovery duration. Overly sparse retries inflate RTO; aggressive retries can trigger connection storms and worsen outages. Keep and record real retry settings in tests.

## 13. Reconciling Data After Failover

Once topology stabilizes, read from the authoritative primary or a read path with well-defined semantics. Never read from a potentially lagging replica and jump to the conclusion that data was lost.

For each operation ID:

| Test Ledger | Post-Recovery Data | Initial Conclusion |
|---|---|---|
| Acknowledged success | Matching payload | Write survived in this observation |
| Acknowledged success | Missing | Write lost within test scope or cause requiring investigation |
| Unknown outcome | Present | Server applied it even though client lacked success confirmation |
| Unknown outcome | Missing | Not found post-recovery; do not extrapolate that it never ran at any point |
| Explicit rejection | Data exists for operation | Check other attempts, hidden retries, and status definitions |

Distinguish data loss from TTL expiration, other tests' cleanup, overwrites on the same key, or reading the wrong endpoint. Per-operation keys and deterministic payloads minimize such confusion.

If the workload uses `INCR`, list appends, or non-idempotent scripts, checking key existence is insufficient. Reconcile exact side-effect counts. A timed-out and retried request might lose no keys while still incrementing twice.

## 14. Unknown Outcomes Require Idempotency and Reconciliation

Failover can strike at any stage:

```mermaid
sequenceDiagram
    participant A as Java Application
    participant P as Old Primary
    participant R as Replica or New Primary
    A->>P: Write operation with operation ID
    P->>P: Apply mutation
    P--xA: Response lost
    Note over P,R: Failover and replication state determine surviving data
    A->>R: Look up or retry with same operation ID
    R-->>A: Result per idempotency policy
```

A client timeout does not prove the command never ran. Tests must verify the application does not mint a fresh business operation ID just because it is retrying an unknown outcome.

If side effects live outside Redis, a deduplication marker inside Redis can itself be lost or rolled back across failover histories. Check the consistency boundary with the target system: unique constraints, target API idempotency keys, or status records inside the same target transaction typically play a decisive role.

For Streams, `XADD`, group state, pending lists, and `XACK` replicate through Redis mechanics. Losing recent acknowledgments can cause redeliveries; losing source entries may require replaying from upstream. Consumer tests must check final business outcomes, not just message counts read after reconnect.

## 15. Network Partitions and Split-View Risks

A partition test can leave a client able to reach the old primary while Sentinel or a Cluster majority sees the other side. Components do not instantaneously share the same view of which primary is valid.

Observe:

- Can clients on each side still write?
- Do those writes survive once the network heals?
- When does the old primary stop accepting writes or get reconfigured?
- Do quorum/majority rules behave as configured?
- Does the application treat a reply from the stale node as final without reconciliation?

Sentinel does not automatically make all writes strongly consistent. Replica-count write guards can narrow some windows, yet they do not replace fencing or destination-side guarantees when business logic demands strict exclusive write authority.

A partition test may intentionally prove the system refuses service during a split to protect chosen guarantees. Never grade tests solely by successful command counts; in certain partitions, rejection is the correct behavior.

## 16. Java Test Orchestration Structure

A topology test should separate helper roles:

```text
topology observer  -> reads roles, slots, and replication state
application probe  -> operates through the application's real client
fault controller   -> injects and reverts the specified fault
operation ledger   -> stores per-attempt outcomes outside the faulted Redis
assertion phase    -> measures timings, reconciles data, and checks invariants
```

Structural pseudocode:

```java
verifyBaseline();
startApplicationWorkload();

long faultStarted = System.nanoTime();
try (FaultHandle fault = faultController.apply(faultPlan)) {
    awaitTopologyChangeWithin(topologyDeadline);
    awaitStableApplicationWritesWithin(applicationDeadline);

    recordRecoveryDuration(System.nanoTime() - faultStarted);
    reconcileOperationLedger();
} finally {
    stopWorkloadAndCollectOutstandingOutcomes();
    restoreAndVerifyTopology();
}
```

These helpers are test-harness abstractions, not built-in Redis APIs. `FaultHandle.close()` can only revert faults supported by the controller; killed processes may need explicit restarts. Cleanup must run even when assertions fail.

Use bounded observation conditions rather than fixed sleeps followed by a single check. When a polling loop issues write probes, record those operation IDs in the ledger as well, since failed probe attempts can leave unknown outcomes.

After stopping the workload, collect or classify all in-flight futures before final reconciliation. Excluding slow requests from the ledger skews both data-loss and latency metrics.

## 17. Reporting a Verifiable Test Run

A report should capture:

| Section | Content |
|---|---|
| Baseline | Versions, topology, key quorum/timeout/replication settings |
| Fault | Target node or link, direction, timestamp, and duration |
| Server observations | Roles, master/replicas, or slot owners before and after |
| Client observations | Timeouts, reconnects, redirects, retries, and connection counts |
| Availability | Outage duration and time to steady state |
| Data | Counts of acknowledged, unknown, surviving, missing, and duplicate writes |
| Post-recovery | Old node rejoining, resync, and final topology |
| Limitations | Untested conditions or differences from production environments |

Do not report merely "Sentinel elected a new master". If the application clung to the old endpoint or operations were lost beyond commitments, the end-to-end test failed.

Likewise, never report "zero data loss in one run" as a universal guarantee. Results depend on the exact fault window, replication lag, and configuration used.

## 18. Scenarios to Include in the Test Matrix

1. Replica disconnects and resyncs without a primary change.
2. Primary process dies when replicas are caught up.
3. Primary dies while replication lags or is deliberately severed.
4. Sentinel with sufficient majority for election versus insufficient majority.
5. Client loses path to primary while orchestrator still sees the server as healthy.
6. Partition giving client and orchestrator diverging views.
7. Cluster loses a primary that has a promotable replica.
8. Cluster loses both a slot owner and its replica under stated coverage config.
9. Old node rejoins while workload continues.
10. Write loses reply and retries with the same operation ID.
11. Long-lived clients, pools, and blocking readers recover within deadline.
12. TTLs, Streams pending entries, or deduplication markers play a role in final business outcomes.

A complete failover test links server roles, client behavior, recovery timing, and data evidence. By distinguishing replication, Sentinel, and Cluster clearly, Java applications can be evaluated against concrete guarantees rather than merely checking whether a new node answers `PING`.