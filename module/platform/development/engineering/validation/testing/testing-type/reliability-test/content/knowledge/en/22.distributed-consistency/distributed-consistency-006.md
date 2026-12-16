# Split-Brain, Stale Leaders, and Operations from Unauthorized Components

## Lesson Scope

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module — reliability testing. It focuses on a class of distributed failures that can corrupt data even while the system continues answering requests: an old leader or a component that has lost coordination authority continues executing operations after the system has transferred authority to a new leader.

The goal is to build split-brain test scenarios, verify revocation and fencing mechanisms, measure SLI/SLO impact, and prove the system recovers properly within RTO/RPO. Tests must combine fault injection, failover, soak runs, and data consistency verification.

After this lesson, learners will be able to:

- Explain why electing a new leader alone is insufficient to prevent an old leader from writing data.
- Identify components that may continue using stale authority: leader processes, workers, consumers, schedulers, clients holding long-lived connections, or requests already sitting in queues.
- Design checks for epochs, terms, leases, quorums, and fencing tokens.
- Create fault injection scenarios to reproduce network partitions, paused processes, delayed messages, and failovers.
- Define invariants, SLIs/SLOs, and evidence required to verify recovery, RTO, and RPO.

## 1. How Does Split-Brain Occur?

In a distributed system, a leader is typically responsible for coordinating a group of operations: allocating resources, writing data, assigning work, updating state, or issuing commands to dependent services. The system may elect a new leader when the current leader becomes unreachable or stops responding.

The problem arises because losing connectivity does not mean the old process has stopped. A network partition can prevent two groups of nodes from seeing each other. The group with quorum elects a new leader, while the old leader continues running and still believes it holds authority. If both sides have a write path to storage or downstream systems, they can execute operations simultaneously.

That is split-brain: multiple components behaving as if they hold exclusive coordination authority over the same resource scope.

Example with a three-node cluster:

1. Initially, A is leader in term 41; B and C are followers.
2. The network between A and group B-C partitions. A keeps running and still reaches a data write endpoint.
3. B and C retain quorum and elect B as leader in term 42.
4. New clients send commands to B. Existing clients or running workers still send commands to A.
5. If storage accepts both sides without checking authority by term or fencing token, both leaders can write overlapping mutations.
6. When the network heals, A may send stale changes or attempt to sync its state onto the cluster.

Electing B in term 42 only proves group B-C chose a new leader. It does not automatically terminate A, close A's connections, cancel in-flight messages, or revoke permissions previously granted by storage.

| Component | What Can Happen After Failover | Risk |
|---|---|---|
| Old leader | Continues handling already-received requests or accepting traffic via old endpoints | Writes data with expired authority |
| Workers spawned by old leader | Keep running even after the leader was replaced | Background tasks mutate state or resources erroneously |
| Consumers | Reprocess held messages or delayed messages | Duplicate writes, out-of-order updates, or stale side effects |
| Clients holding long-lived connections | Send requests over open TCP sessions or cached addresses | Bypass updated service discovery |
| Schedulers/controllers | Issue commands based on stale state or expired leases | Two controllers manage the same resource simultaneously |
| Requests/retries in queues | Reach storage after authority changed | Stale operations execute late |

## 2. Distinguishing Authority, Availability, and Consistency

These three concepts are related but not interchangeable.

- **Authority:** which component is currently permitted to perform authoritative operations on a resource scope.
- **Availability:** whether the system can continue serving valid requests.
- **Consistency:** whether observed and persisted operations adhere to the committed consistency model.

A system may restore availability quickly while still accepting writes from an old leader, leading to inconsistent data. Conversely, a system may reject writes while authority is uncertain to protect data; this is a choice prioritizing safety over continuing to serve every request.

When designing tests, separate two categories of properties:

**Safety — what must never happen**

- Never have two valid authorities writing concurrently to the same resource scope.
- An operation carrying an old token must never overwrite state protected by a newer token.
- An expired-authority request must never produce new side effects in databases, queues, object stores, or external services.
- Successfully acknowledged state must not be lost after failover within committed durability bounds.
- A returning old node must never replace newer state with an outdated snapshot.

**Liveness — what must eventually happen**

- When an eligible group of nodes holds quorum and required dependencies work, the system can elect a leader and resume serving.
- The old component eventually recognizes it lost authority, stops accepting new work, and finishes or aborts in-flight work per policy.
- The old node can rejoin the cluster after syncing proper state and receiving new authorization.
- Failover and recovery times stay within defined operational targets.

A good test must check both safety and liveness. Measuring leader election time alone does not prove data is safe.

## 3. Term, Epoch, Lease, Quorum, and Fencing Tokens

### 3.1. Term or Epoch

A term/epoch is the generation number of coordination authority. Every time authority transfers to a new generation, this value must increase monotonically within the protected resource scope.

Example:

| Event | Leader | Term |
|---|---|---:|
| Stable cluster | A | 41 |
| A loses quorum, B elected | B | 42 |
| B encounters failure, C elected | C | 43 |
| A restarts and rejoins | C remains leader | 43 |

A cannot unilaterally set its term to 44 simply because its process restarted. Term values must come from a consistent coordination mechanism, such as a consensus log or a generation issuer with linearizable guarantees. Local counters, machine clocks, or values stored in process memory are insufficient as sources of authority.

### 3.2. Fencing Token

A fencing token is a monotonically increasing value tied to the authority to execute operations. Every important write or side-effecting request carries the token. The target resource remembers the highest accepted token and rejects requests with smaller tokens.

Suppose:

- A is issued token 41.
- After failover, B is issued token 42.
- Storage accepts B's operation with token 42.
- An old request from A arrives at storage with token 41.

Storage must reject A's request because 41 is smaller than the protected token 42. This rule works even if A has not received notice of losing authority, has not stopped its process, or still holds an active network connection to storage.

Fencing is only effective if **the destination executing the side effect validates the token**. Checking at the API gateway while letting workers write directly to the database using old credentials creates a bypass. Every critical write path must enforce the same protection mechanism.

One way to illustrate update logic at the data layer:

    BEGIN TRANSACTION;

    -- Lock the resource row so checking and updating are ordered.
    SELECT fencing_token
      FROM protected_resource
     WHERE resource_id = :resource_id
       FOR UPDATE;

    -- If the request's token is smaller than the stored token, reject.
    -- If the token is valid, update data and retain the highest token.
    UPDATE protected_resource
       SET value = :new_value,
           fencing_token = GREATEST(fencing_token, :request_token)
     WHERE resource_id = :resource_id
       AND fencing_token <= :request_token;

    -- If no rows were updated, return a stale authority error.
    COMMIT;

The snippet above illustrates the principle; actual implementations must ensure locking, token checking, writing business data, and updating the token happen in the same transaction or an equivalent atomic mechanism. If business data and tokens are written in two separate transactions, a failure between the two steps opens a vulnerability window.

Distinguish fencing from idempotency:

- Fencing stops an older generation of authority from continuing to act after a newer generation is accepted.
- Idempotency prevents a valid operation from being executed multiple times when a client retries.
- Deduplication detects that an operation ID has already been processed.
- Version checks or compare-and-swap protect updates based on data version.

A system may require all four mechanisms simultaneously.

### 3.3. Lease

A lease grants authority for a bounded duration. The leader must renew the lease before expiration; otherwise, another component may claim authority.

Leases bound how long an authority is considered valid, yet they do not guarantee an old process stops exactly when its lease expires. A process may experience a long pause, clock drift, lost renewal responses, or missed revocation notifications. When it resumes, it may issue commands under stale assumptions.

When testing leases, examine:

- Whether monotonic clocks or wall clocks are used.
- Maximum clock skew assumed across nodes.
- Renewal intervals and safety margins.
- Behavior when renewal responses are delayed or lost.
- Processes paused longer than the TTL that subsequently resume.
- Requests created before lease expiration that arrive at storage after new authority was granted.

Leases should pair with fencing tokens at the target resource. Leases govern the duration authority is granted; fencing protects resources from stale operations arriving late.

### 3.4. Quorum

Quorum enables a group of nodes with enough votes to decide on a leader under a consensus algorithm. In a three-node cluster, majority is two nodes. A minority of one node cannot unilaterally confirm new leadership if the protocol requires a majority.

However, quorum only protects paths that actually participate in the consensus protocol. If an independent storage layer still accepts writes from a minority node, or a worker holds unrevoked credentials, quorum will not block those side effects. Tests must verify authority where data or actions actually commit.

## 4. Operations from Components That Lost Authority

Do not test only new requests after failover. Many bugs appear in work that started before the authority transfer.

**In-flight requests:** A receives a command, begins computing, and pauses. B is elected and writes new state. A resumes and writes stale results. Verify storage rejects the stale token even though the request originated prior to failover.

**Queued messages:** A published a message to a queue, but a consumer processes it after B assumes authority. Messages should carry operation IDs and generation info if tasks are authority-scoped. Consumers must check authority state or execute via a fenced sink.

**Delayed retries:** a client sends a request to A, times out, and retries through B. The first request may still execute. Use idempotency keys to avoid two side effects, alongside fencing so stale-generation requests do not write after newer generations.

**Stale connections:** DNS or service discovery updated, yet clients hold open TCP connections to A. Updating endpoints does not close existing connections. Servers and storage must still validate authority on every operation.

**Long-lived workers:** leader A was replaced, yet a worker spawned by A remains scheduled. Workers must validate authority right before side effects; for multi-step work, re-verify authority at critical write boundaries.

**External tasks:** A already sent a payment request, sent an email, provisioned cloud resources, or called a partner API. Never assume a database rollback undoes external side effects. Use idempotency keys, operation IDs, outbox/inbox, workflow states, and proper reconciliation. If partners support fencing or version conditions, enforce them on the partner side.

## 5. Defining Invariants Before Fault Injection

Before disrupting the network, explicitly write down the conditions the system must always hold. Invariants must be observable via logs, databases, or audit records; statements like "the system stayed stable" are insufficient for conclusions.

A commonly used set of invariants:

1. **Single authority per scope:** at any time, only one generation is accepted to write to a given resource or shard.
2. **Monotonic tokens:** newly issued tokens are strictly greater than prior tokens; tokens are never reused after restarts, restores, or rollbacks.
3. **Rejection of old tokens:** once a sink accepts a new token, every operation with a smaller token is rejected.
4. **No side effects after rejection:** stale requests must not update other tables, publish messages, emit events, or call dependent services.
5. **No loss of acknowledged writes:** successfully acknowledged writes persist across failovers per durability commitments.
6. **No resurrection of old state:** a rejoining old node must never overwrite newer logs, snapshots, or state.
7. **Safe retries:** retrying an operation ID produces no duplicate business outcomes.
8. **Controlled recovery:** an old node accepts work only after syncing and being granted valid authority.

Explicitly define token scope. A cluster-wide token is simple but can cause unnecessary contention; per-shard or per-resource tokens may fit better, provided tokens are never mixed across scopes. Always log resource ID, operation ID, leader ID, and token together for traceability.

## 6. Preparing the Test Environment

The test environment should mirror production topology while remaining reproducible and observable.

- A cluster of at least three nodes if leader election relies on majority; record current roles and terms.
- A target storage or service that actively validates fencing tokens.
- Clients capable of holding long-lived connections, retrying, and sending requests to stale endpoints.
- Workers or consumers capable of holding in-flight work across a failover event.
- Fault injection tools able to create pairwise partitions, drop packets, inject delays, reorder packets, or throttle bandwidth.
- Mechanisms to pause/resume processes or induce CPU starvation to simulate alive nodes missing heartbeats.
- Clocks and logs with synchronized timestamps sufficient to build timelines; if injecting clock skew, document the exact offset injected.
- Correlation IDs, operation IDs, leader IDs, terms, and fencing tokens appearing in logs or traces.
- Initial data snapshots and verification datasets to detect losses, duplicates, or overwrites.

Before running, record quorum config, lease TTL, heartbeat interval, election timeout, retry policy, durability mode, and relevant SLOs. Do not change multiple parameters simultaneously in a single run, as it obscures root causes.

Create reconcilable data: each write operation carries a unique ID, sequence number, or version; keep lists of sent, acknowledged, rejected, and finally observed operations. For operations that cannot be read back directly, use audit logs or event ledgers.

## 7. Test Scenario Matrix

| Scenario | Fault Injection | What to Verify |
|---|---|---|
| Partition leader from majority | Sever A from B-C while keeping A's path to storage | B is elected; storage rejects A's token after accepting B's token |
| Bidirectional partition | Split cluster into majority and minority groups | Minority never claims write authority; no two authorities accepted |
| Delayed heartbeats with live process | Delay/drop heartbeats or pause A then resume | A cannot write with old token after failover |
| Late-arriving requests | Hold old-token request at proxy and release after B writes | Stale request rejected; zero secondary side effects |
| Retry via new endpoint | Time out initial request, retry same operation ID via B | Single business outcome; responses create no ambiguous state |
| Old worker keeps running | Keep A's worker running across failover | Worker cannot commit after new token is accepted |
| New leader loses quorum rapidly | Trigger two consecutive failovers | Tokens increase monotonically; tokens from all prior generations rejected |
| Old node rejoins | Heal partition and let A resync | A adopts new state, never replays old writes or overwrites data |
| Storage restart/restore | Restart or restore storage snapshot per scenario | Fencing value does not regress; stale leader never accepted |
| Queue redelivery | Drop consumer ack so message redelivers | Deduplication/idempotency preserves outcome; fencing still enforced |
| External dependency failure | Time out partner API after receiving request | Workflow state reconcilable; retry creates no duplicate side effects |
| Soak run | Repeat partitions, failovers, heals, and retries over many cycles | No lease leaks, tokens never reset, data never drifts |

For each scenario, pre-define:

- Starting conditions and initial state.
- Which component receives the fault, for how long, and in which direction.
- Which operation IDs and tokens are used per request.
- Expected outcomes and corresponding invariants.
- Which logs, metrics, traces, and data records prove the outcome.
- Stop conditions to prevent damaging the environment or spilling outside scope.

## 8. Detailed Scenario: Old Leader Still Reaches Storage

This is the foundational scenario proving fencing is enforced at the data commit boundary.

**Initial State**

- Cluster A, B, C has quorum.
- A is leader with term/token 41.
- Storage currently records fencing token 41.
- Client X and worker W maintain open connections to A.
- Test dataset starts at version 100.

**Execution**

1. Send several valid operations through A. Record operation IDs, tokens, and acknowledged writes.
2. Use a network proxy to isolate A from B and C, while keeping A's path to storage open. Do not kill A.
3. Wait for B-C to elect B as leader with token 42. Verify the new term is recorded.
4. Send a new operation through B so storage accepts token 42.
5. Have client X continue sending requests over its stale connection to A.
6. Resume worker W or release previously proxy-held requests. These operations still carry token 41.
7. Inspect storage responses, audit logs, business tables, queues, and all related side effects.
8. Heal the partition. Let A rejoin the cluster, sync the latest state, and attempt an operation before A receives new authority.
9. Run data reconciliation and inspect token history.

**Expected Outcomes**

- B is accepted as the new authority per the quorum protocol.
- Once storage accepts token 42, all token-41 requests are rejected at the sink.
- Stale requests produce no business updates, events, or secondary side effects.
- Retries of an operation ID create no duplicate results.
- A cannot continue writing merely because it is still running or connected to storage.
- After rejoining, A operates strictly as a follower until granted a valid token.
- Final data satisfies invariants and no acknowledged writes are lost beyond published RPO bounds.

If a token-41 request reaches storage before token-42's operation, storage may accept it depending on commit order. What must be proven is that once token 42 is accepted, token 41 can never commit afterward. Do not judge failure solely from client send timestamps; reconcile commit order at the sink.

**Failure Conditions**

- Both A and B have writes accepted by storage after token 42 was recorded.
- Storage enforces authority on one API path while another write path bypasses fencing.
- Tokens reset or regress after restarts, restores, or leader elections.
- Stale requests error out at the API yet still emit events or update another table.
- A returns and syncs stale data overwriting newer data.
- Operation ID retries create two business transactions.

## 9. Measuring SLIs/SLOs for Split-Brain and Failover

SLIs must reflect outcomes observed at the target resource, not merely self-reported control-plane status. A leader can consider itself leader; that does not prove storage accepts only one authority.

| SLI | Measurement | Meaning |
|---|---|---|
| Concurrent accepted authorities | Count distinct tokens/leaders with overlapping commits on the same resource | Detects actual split-brain |
| Accepted stale write rate | Committed old-token requests / total stale requests attempted | Safety target is typically 0 |
| Correct stale rejection rate | Properly rejected old-token requests / total stale requests | Measures fencing coverage |
| Failover duration | From fault injection until system serves stably within SLO | Measures liveness |
| Old node recovery time | From partition heal until node syncs and is eligible to participate | Measures rejoin capability |
| Post-reconciliation data divergence | Number of mismatched invariants or records post-recovery | Measures integrity |
| Acknowledged write loss | Operations ACKed yet missing after recovery | Measures durability and RPO |
| Duplicate side effects | Operation IDs creating unexpected multiple outcomes | Measures idempotency effectiveness |
| Replication lag | Delay or version gap between leader and replicas | Explains recovery windows |

Example SLO target definitions (exact values must come from system commitments):

- Accept zero stale writes once the sink has recorded a newer token.
- Zero cases of two authorities accepted by storage for one resource.
- p95 failover duration below the agreed operational threshold.
- All acknowledged writes satisfy the durability contract post-recovery.
- Zero diverged records after reconciliation for mandatory invariants.

Do not pick arbitrary time thresholds or percentages just to make tests look passing. Take thresholds from active SLOs, classify the environment, and state clearly if formal targets do not yet exist. A run can meet availability SLOs while failing safety; both categories must be reported separately.

## 10. Verifying RTO and RPO

RTO and RPO measure two distinct aspects:

- **RTO (Recovery Time Objective):** maximum permissible time to restore the service to defined operational criteria.
- **RPO (Recovery Point Objective):** maximum permissible data loss, usually expressed in time or the last transaction position that must survive recovery.

For leader failover testing:

**Measuring RTO**

1. Record the timestamp when fault injection begins.
2. Log timestamps for fault detection, election start, new leader confirmation, and first valid request served.
3. End RTO measurement only once mandatory SLIs return within SLO thresholds, not merely when a health endpoint returns 200.
4. Repeat multiple times and report p50, p95, p99, or percentiles required by operational procedures.
5. Compare results against target RTO and clearly document which intervals are included in scope.

**Measuring RPO**

1. Attach operation IDs and sequence numbers to each write.
2. Track sent, acknowledged, pending, and rejected operations separately.
3. After failover and recovery, read data via the standard access path and reconcile against the ledger.
4. Identify the last acknowledged operation before the incident and check whether it still exists.
5. Distinguish unacknowledged operations from acknowledged ones. A timed-out request may have committed; query by operation ID to establish its outcome rather than assuming data loss.
6. Report data loss intervals or missing sequence numbers per the system's RPO definition.

RTO should not stop at the moment a new leader is elected if the service still rejects valid writes, replication is unsafe, or data remains unreconciled. Nor should RPO rely solely on the latest snapshot if the system has transaction logs or durability confirmations at another layer.

## 11. Soak Runs and Multi-Cycle Testing

A single successful failover is insufficient to prove reliability. Bugs can accumulate across cycles: leaked leases, lingering workers, reused tokens, queues holding messages too long, or replicas recovering out of order.

Design soak runs with controlled cycles:

1. Run representative background workload for normal operations.
2. Inject a bounded fault, such as partitioning the leader or delaying heartbeats.
3. Wait for failover and verify fencing.
4. Heal the fault and let the old node resync.
5. Reconcile data, operation IDs, and side effects.
6. Wait for the system to stabilize per defined criteria before starting the next cycle.
7. Repeat with variations in duration, fault location, and target nodes.

During the run, monitor:

- Whether terms/epochs and fencing tokens increase monotonically across all cycles.
- Residual stale workers, connections, leases, and consumer sessions.
- Whether queue backlogs grow across successive failovers.
- Whether replication lag returns to normal levels.
- Whether the stale-request rejection rate shifts over time.
- Whether duplicate, missing, or unreconcilable data records accumulate.
- Whether CPU, memory, file descriptors, and connection pools leak after each recovery.

Set safe bounds for fault injection frequency, load, and partition duration. If an invariant is violated, halt the scenario, preserve evidence, and retain state for investigation; do not continue blindly and erase root-cause clues.

## 12. Evidence and Post-Recovery Reconciliation

Declaring "recovered" must rest on multiple layers of evidence:

**Control plane**

- Election history, terms, leader IDs, and quorums.
- Lease grants, renewals, expirations, and revocations.
- When the old node was marked stale and when it was permitted to rejoin.

**Data plane**

- Fencing tokens stored at the sink.
- Accepted or rejected requests with resource ID, operation ID, and token.
- Commit logs, data versions, and transaction outcomes.
- Request traces flowing through gateways, workers, queues, and storage.

**Business layer**

- Ledger of sent operation IDs and final states.
- Checks of balances, quantities, order statuses, or relevant business invariants.
- List of external side effects and partner reconciliation outcomes.
- Evidence that idempotency/deduplication prevented duplicate processing.

**Recovery**

- Snapshots/versions before and after failover.
- Replication lag before putting the old node back into service.
- Stale-write test results after healing the partition.
- RTO, RPO, and SLIs returning within SLO.

When divergence is found, classify it accurately: lost writes, duplicate writes, stale overwrites, out-of-order writes, duplicate side effects, or unknown outcomes from timeouts. Each requires a different remediation. Never rely solely on a total record count comparison to declare data healthy; two records may coexist while business state is already corrupted.

## 13. Common Design and Testing Mistakes

- **Only killing the old leader:** misses cases where the old process keeps running after a network partition or pause. Test both partitions and pause/resume.
- **Only testing election:** electing a new leader does not prove storage rejects the old leader. Send stale requests directly to the sink.
- **Only testing the API gateway:** workers, consumers, or stale connections may take other paths. Enumerate every path that creates side effects.
- **Using timestamps as tokens:** clocks can skew or step backward after restores. Use generations issued by a consistent mechanism.
- **Believing lease expiration stops the process:** processes can keep executing. Protect resources with fencing.
- **Storing tokens where they can roll back independently:** restoring old snapshots can regress tokens. Protect monotonicity across recovery.
- **Testing only new requests:** in-flight requests, delayed messages, and retries are harder-to-reproduce bug sources.
- **Ignoring external side effects:** database rollbacks do not undo emails, payments, or partner APIs.
- **Lacking operation IDs:** makes it hard to distinguish valid retries from duplicate processing.
- **Evaluating RTO via health checks:** health endpoints can report healthy while write paths remain unsafe or fail SLOs.
- **Not saving timelines:** missing timestamps, tokens, and correlation IDs make commit ordering impossible to determine.
- **Running multiple simultaneous faults without hypotheses:** makes root cause attribution and reproduction difficult.

## 14. Execution Checklist

Before running:

- [ ] Identify resources or shards to protect.
- [ ] Write verifiable safety and liveness invariants.
- [ ] Identify the source issuing terms/epochs and fencing tokens.
- [ ] Verify every side-effecting sink enforces authority checks.
- [ ] Prepare operation IDs, ledgers, and reconciliation datasets.
- [ ] Record quorum, lease, timeout, retry, and durability policies.
- [ ] Choose SLIs/SLOs, RTO/RPO, and stop thresholds.

During the run:

- [ ] Record leader ID, term, and token on every operation.
- [ ] Induce partition or pause without terminating the old leader.
- [ ] Elect new leader and submit valid operations.
- [ ] Replay requests, workers, and messages from the old generation.
- [ ] Verify stale rejection at the sink and all related side effects.
- [ ] Record timelines, metrics, traces, and commit outcomes.

After the run:

- [ ] Heal the partition and verify old node rejoin behavior.
- [ ] Verify tokens neither regressed nor were reused.
- [ ] Reconcile operation IDs, data, and side effects.
- [ ] Calculate RTO/RPO per defined criteria.
- [ ] Compare SLIs against SLOs and archive evidence.
- [ ] Document limitations, reproducible bugs, and corrective actions.

## 15. Result Report Template

A test report can use the following structure:

| Field | Content to Record |
|---|---|
| Test ID | Unique identifier for the run |
| Objective | Invariants or SLOs being verified |
| Topology | Nodes, quorum, initial leader, and storage |
| Configuration | Election timeout, lease TTL, retries, durability |
| Fault injection | Fault type, target nodes, start/end times |
| Token timeline | Leader ID, term, and fencing token over time |
| Operations | Operation IDs, sent/ack/commit/reject status |
| Safety results | Stale writes, dual authority, duplicate side effects, divergence |
| Liveness results | Election, failover, and rejoin durations |
| RTO/RPO | Measured values, targets, and calculation method |
| Evidence | Logs, traces, metrics, commit records, ledgers |
| Conclusion | PASS/FAIL per invariant and SLO |
| Limitations | Unsimulated conditions or missing evidence |

Do not collapse all criteria into a single PASS label. For example, failover might meet RTO while still accepting stale writes; that case must be reported as meeting timing targets while failing safety.

## Conclusion

Split-brain is an authority bug that can persist even after a system elects a new leader. Stale leaders, workers, connected clients, consumers, or queued requests can all continue executing operations with outdated authority. Reliability testing must therefore track authority all the way to where data commits or side effects occur.

Combine quorums and election protocols with monotonically increasing terms/epochs, sink-enforced fencing tokens, idempotent retries, and controlled rejoin procedures. Fault injection must keep the old leader alive, create delayed requests, test stale workers, and repeat across multiple cycles. Final evidence must demonstrate stale operations are rejected, acknowledged data is preserved, returning nodes do not overwrite newer state, and the service recovers within published SLI/SLO and RTO/RPO bounds.
