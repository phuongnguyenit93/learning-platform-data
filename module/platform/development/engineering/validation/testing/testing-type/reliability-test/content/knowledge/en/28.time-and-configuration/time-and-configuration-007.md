# Leases, Heartbeats, and Determining Active Component Membership

In a distributed system, one node cannot directly observe the internal state of another node. It can only observe signals such as heartbeats, health check responses, lease ownership, or network communication outcomes. When signals disappear, the observing node cannot know for certain whether the peer crashed, paused, became overloaded, or is merely separated by a network partition. Decisions to evict a node from a cluster, elect a new leader, or transfer write ownership therefore always involve time, latency, and signal reliability.

Heartbeats and leases are two mechanisms commonly used to manage liveness and ownership in a cluster. A heartbeat indicates that a component can still send periodic signals. A lease grants permission to use a resource for a bounded duration or epoch. They assist failure detection and leader election, but neither automatically proves a node is dead nor prevents an old node from continuing to write after losing ownership.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, focusing on SLIs/SLOs, long-running tests, fault injection, failover, and post-incident recovery. Under the Time and Configuration chapter, the content focuses on how heartbeats and leases coordinate with timeouts, clocks, quorums, and fencing to determine which components remain eligible to operate; and how to build tests for missed heartbeats, clock skew, network partitions, process pauses, lease renewals, and safe ownership handoff.

## 1. Heartbeats and Leases Solve Two Different Questions

A **heartbeat** is a periodic signal between a component and a coordinator or among cluster peers. It tells the receiver the last time that component was still reachable. Heartbeats typically carry metadata such as node ID, status, sequence, role, version, or progress indicators.

A **lease** is a time-bounded or epoch-bounded permission to use a resource granted by an authoritative coordinator. The owner must renew before the lease expires. Without valid renewal, usage rights end according to defined semantics; a new owner may be granted the subsequent lease.

| Mechanism | Primary question | Signal/condition | Does not automatically prove |
|---|---|---|---|
| Heartbeat | Has the component sent a signal recently? | Periodic messages and receive timestamps | Process is still handling business requests properly |
| Health check | Does the component pass a specific check? | Probes and contract-defined responses | Every dependency and capability is healthy |
| Lease | Which component currently owns resource rights? | Grant, expiry/epoch, and renewal | Previous owner has completely stopped executing |
| Quorum | Which group has enough members to decide per rules? | Majority or configured threshold | Every node outside the quorum is dead |
| Fencing | Are operations from an old owner blocked? | Monotonically increasing token/epoch checked at write target | Data has already been fully reconciled |

Heartbeats are usually inputs to a failure detector. Leases are usually ownership-control mechanisms. A system may use heartbeats to detect silence, then use quorum/leases to decide a new leader. Whenever ownership affects data writes, fencing is required at the actual resource receiving operations.

## 2. How Heartbeats Work

A node sends periodic heartbeats to a coordinator, peer, or membership service. The receiver records the arrival timestamp and updates observed state. If no heartbeat arrives within a defined interval, the receiver can mark the node as suspect, and later unhealthy or unavailable per policy.

Fields typically included in a heartbeat:

- `node_id`: stable identifier of the component.
- `incarnation` or `boot_id`: distinguishes the current startup from older processes.
- `sequence`: monotonically increasing number to detect stale or duplicate messages.
- `sent_at`: send timestamp for diagnostics, not necessarily the sole basis for timeouts.
- `role`/`epoch`: membership/leader role and generation observed by the node.
- `health_summary`: local state published per contract.
- `progress`: progress indicators such as log position or applied index when applicable.

Heartbeats should be lightweight, rate-bounded, and avoid heavy queries on the sending path. If a heartbeat must wait on a database or an overloaded dependency, it may stop right when the node could still serve partial requests. Conversely, an independent heartbeat may keep succeeding even when the business request path is broken.

### 2.1. Interval, Timeout, and Failure Threshold

Fundamental parameters:

- **Heartbeat interval:** expected spacing between transmissions.
- **Heartbeat timeout:** maximum wait before treating a signal as stale.
- **Miss threshold:** consecutive missed heartbeats before transitioning state.
- **Suspect period:** additional verification phase before evicting a node.
- **Renewal interval:** cadence at which an owner requests lease renewal.
- **Lease duration:** validity span of a lease after a successful grant or renewal.
- **Grace period:** allowance for slow processing or recovery before further action.

For example, a node sends a heartbeat every 2 seconds and the coordinator marks it suspect after 6 seconds of silence. Actual detection time depends on when the fault occurred relative to the last heartbeat, transit latency, processing queues, and timeout calculation. Never assume detection time is always exactly 6 seconds without measuring the actual timeline.

### 2.2. Suspect State Before Unavailable

A state model might include:

1. `HEALTHY`: heartbeats arrive steadily and the node meets baseline conditions.
2. `SUSPECT`: heartbeats are delayed or observational errors occur; insufficient evidence yet to evict.
3. `UNHEALTHY`: probes or additional signals confirm the node fails contract requirements.
4. `UNAVAILABLE`: node is removed from membership or excluded from receiving work.
5. `RECOVERING`: node reconnected, not yet eligible to resume serving.
6. `HEALTHY`: node passes readiness checks and rejoins per policy.

Separating `SUSPECT` from `UNAVAILABLE` reduces false positives during jitter or network congestion. However, a long suspect period slows failover. Evaluate the trade-off against availability targets and the cost of wrongful eviction.

## 3. Why a Missing Heartbeat Does Not Mean a Node Is Dead

In distributed systems, the receiver only observes that a heartbeat has not arrived. Many causes produce the exact same symptom:

- Process crashed or host shut down.
- Process paused by runtime, GC, debugger, or snapshot.
- CPU starvation prevented the heartbeat thread from being scheduled.
- Network partition, packet loss, routing change, or firewall drop.
- Coordinator overloaded, heartbeat queue delayed, or coordinator scheduler paused.
- Node is alive but stalled on I/O or lock contention.
- Heartbeat messages delayed, duplicated, or delivered out of order.
- Clock on the node or coordinator adjusted.

Therefore, a timeout is a decision based on thresholds and environmental assumptions, not absolute proof of physical state. A node may be viewed as unavailable by side A while still alive and serving requests on side B. If both sides believe they hold control over a resource, split-brain can emerge.

### 3.1. False Positives and False Negatives

- **False positive:** a node still capable of serving is flagged as failed. Consequences include lost capacity, wrongful replica eviction, unnecessary leader elections, or traffic shifts overloading remaining nodes.
- **False negative:** a node has failed or stopped functioning yet is still treated as healthy. Requests keep routing to the broken node, extending outages.

Short timeouts shrink detection latency but raise false-positive risk during network or runtime jitter. Long timeouts reduce transient false alarms but prolong real fault detection. No universal value fits all workloads; measure latency distributions under representative load, GC, network impairment, and host pauses.

### 3.2. Failure Detectors and Their Limits

A failure detector infers node state from observed signals, typically using heartbeat timeouts, probes, or peer gossip. It can favor fast detection, low false positives, or stability under uncertain networks, yet cannot simultaneously guarantee every property under arbitrary asynchronous conditions.

Hence, systems should separate:

- **Observation:** which signals arrived or went missing?
- **Suspicion:** confidence level that the node is unresponsive?
- **Decision:** which actions are allowed based on suspicion and quorum?
- **Enforcement:** does the operation target actually reject the deposed node?

Merely flipping status on a dashboard without enforcing write permissions or routing does not protect resources.

## 4. Leases: Bounded Ownership Rights

A lease grants an owner permission to perform an action within a defined scope and timeframe. Examples:

- A worker owns processing of a queue partition for an interval.
- A node holds leadership of a shard.
- A scheduler owns execution of a recurring task so multiple instances do not run it simultaneously.
- A process holds write permission on a shared resource.

Leases must be granted by a consistent authority, such as a consensus-backed coordinator or storage supporting compare-and-set/transactions. If each node uses its local wall clock to decide lease validity, clock skew can lead multiple nodes to believe they are the owner.

### 4.1. Grant and Renewal

A lease typically includes:

- Protected resource/key.
- Owner identity and incarnation.
- Lease duration or expiry according to the authority.
- Lease ID/epoch/fencing token.
- Renewal deadline and grant status.

The owner must renew before expiration. Renewal succeeds only when the authority confirms current ownership remains valid. If renewal times out, the client must not assume the lease still holds; follow defined semantics and stop privileged operations when ownership cannot be proven.

### 4.2. Lease Duration and Renewal Interval

Lease duration must be long enough to absorb normal delays, yet not so long that stale rights linger after the owner loses contact. Renewal interval is normally shorter than lease duration to leave room for retries before expiration.

Illustrative example: 30-second lease duration, 10-second renewal interval. If one renewal fails, the client can retry within the remaining time per retry budget. However, it must not continue writing once the lease has definitely expired or when active ownership cannot be confirmed.

Values must account for:

- Network latency and jitter between owner and authority.
- Process/VM pause durations and scheduling delays.
- Renewal processing time at the authority.
- Clock uncertainty if APIs use absolute expiry.
- Time needed to safely halt running tasks.
- Impact if the owner loses rights mid-transaction.

### 4.3. Lease Expiration Does Not Automatically Halt an Old Process

A lease changes ownership only at the authority. A paused process may be unaware its lease expired. Upon resuming, it can continue executing old code and send write requests. Thus, lease expiration alone cannot stop a stale owner from causing damage.

The resource receiving operations must check a fencing token or epoch. Once a new owner receives a higher token, the resource rejects all operations carrying older tokens, even if the old process keeps running. This is essential to prevent split-brain and stale writes.

## 5. Fencing Tokens, Epochs, and Write Protection

A fencing token is a monotonically increasing or ordered value issued by the authority whenever ownership changes. The protected resource stores the highest token accepted so far. Any operation carrying a lower token is rejected.

Example:

1. Worker A receives lease with token 41.
2. A pauses; lease expires.
3. Worker B receives new lease with token 42.
4. B writes data with token 42; resource records latest token 42.
5. A resumes and sends a write with token 41.
6. Resource rejects A's write because token 41 is stale.

Token checks must not sit solely in the client. Enforcement must occur at the resource actually protecting the data or at an unbypassable layer. If A has an alternate write path that skips fencing checks, protection remains incomplete.

### 5.1. Epochs and Leader Terms

Epochs or terms distinguish ownership generations. Whenever a new leader is elected, the term increments. Messages, log entries, or requests from older terms can be ignored or rejected. Exact mechanics vary by system, but old nodes must be blocked from overwriting new state after being deposed.

### 5.2. Idempotency Does Not Replace Fencing

Idempotency keys prevent executing the same logical operation twice during retries. Fencing prevents a deposed owner from continuing to write. The two mechanisms solve different problems and often must be used together.

A stale owner can submit a brand-new operation ID carrying an old token; idempotency will not stop it from mutating the resource. Conversely, fencing does not by itself deduplicate two retries of the same operation. Safe writes require both valid ownership and proper deduplication semantics.

## 6. How Heartbeats and Leases Coordinate in Leader Election

In leader-based clusters, heartbeats let nodes monitor the presence of the leader or peers. When a leader stays silent long enough, nodes can start an election. Still, the new leader may perform privileged operations only after quorum/consensus rules and fencing confirm authority.

A general flow:

1. Followers receive leader heartbeats carrying term/epoch.
2. Missed heartbeats cross threshold; followers mark leader suspect.
3. If eligible, nodes initiate an election per protocol.
4. A candidate gathers enough votes/quorum in a new term.
5. Candidate acquires leadership lease or authority from the cluster.
6. New fencing/epoch is enforced at write-receiving resources.
7. Traffic and new requests route to the new leader.
8. Returning old nodes must sync and acknowledge the new term before rejoining.

Never bypass quorum just because leader heartbeats stopped. If a network partition splits a cluster into two groups, the minority group without quorum must stop privileged operations per design. If both groups independently elect leaders without fencing, data histories can diverge.

### 6.1. Quorum and Majority

In a cluster with \(N\) voting members, a majority is typically:

\[
Quorum = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

For example, a 3-node cluster needs 2 votes; a 5-node cluster needs 3 votes. Majority prevents two disjoint groups from both holding decision power in a simple partition, provided membership and protocols are designed correctly.

Quorum does not mean members outside the majority are dead. A node in the minority partition may still be alive and serving stale clients. Therefore, control routing and write enforcement at the resource, and handle clients unable to reach the quorum side.

### 6.2. Membership Changes

Adding or removing cluster nodes changes the member set and can shift quorum. Never compute majorities from an unsynchronized, locally updated node list. Membership changes need an ordered protocol or procedure recording configuration epochs/versions, ensuring partitions cannot use two different memberships to self-authorize.

## 7. Time, Clock Skew, and Lease Safety

Leases can be expressed as absolute expiries or durations from grant time. Implementation choice drives clock requirements.

- If the authority decides expiry and every renewal is confirmed by the authority, clients should rely on grant/renewal outcomes and protocol safety rules rather than computing rights from arbitrary wall clocks.
- If clients receive absolute expiry timestamps, account for clock uncertainty and never rely on untrusted local time to extend ownership.
- Within a single process, measuring remaining time with a monotonic clock prevents wall-clock steps from stretching or shrinking timeouts.
- Across process restarts, the monotonic clock domain may reset; never persist raw monotonic timestamps as shared expiries across processes.

### 7.1. Fast or Slow Clocks

If owner A has a slow clock, it may think a lease lasts longer than the authority allows. If owner B has a fast clock, it may believe its lease expired early. If two nodes decide expiry independently using their own clocks, both may believe they own the resource.

Mitigations:

- Use a consistent authority to grant and renew leases.
- Apply safety margins accounting for clock uncertainty and network delay.
- Stop operations before ownership could expire under conservative bounds.
- Enforce fencing tokens at the write target.
- Log offsets, drift, and clock sources for incident analysis.
- Test forward/backward clock steps and process pauses in controlled environments.

### 7.2. Pause/Resume and Lease Expiry While Stopped

A VM or process can pause longer than the lease duration. While paused, the node sends no heartbeats or renewals. The coordinator grants a new lease to another node. When the old node resumes, process timers may restart and old code resumes.

Testing must verify the old node re-checks ownership before any sensitive action upon resuming and that the resource rejects old tokens. Checking only logs saying the client "received SIGSTOP" or timed out heartbeats does not prove data is protected.

## 8. Designing Stable Heartbeats

Heartbeats must balance fast detection against overhead and sensitivity.

### 8.1. Heartbeat Interval and Timeout by Workload

Measure heartbeat latency distributions under normal load, high load, GC pauses, network jitter, and busy coordinators. Choose timeouts from observed distributions and detection goals rather than an arbitrary multiple of the interval.

If the interval is too short:

- Control-plane traffic and processing cost increase.
- Higher chance many nodes time out together when the coordinator or network saturates.
- Telemetry noise increases, obscuring real faults.

If the interval is too long:

- Crash detection slows down.
- Old leaders remain treated as active longer.
- Failover RTO targets may be missed.

### 8.2. Jitter and Transmission Synchronization

If all nodes send heartbeats on the exact same tick, they create bursts at the coordinator. Adding small jitter to send times spreads load. However, jitter must be factored into timeouts so nodes do not send too late relative to safety limits.

### 8.3. Bidirectional Heartbeats and Active Probes

A heartbeat proves only one-way delivery along the chosen path. When bidirectional reachability or specific capabilities must be assessed, combine ping/ack, active health checks, or request probes. Do not bloat heartbeats by executing full business paths every tick.

### 8.4. Versions and Incarnations

After a restart, a node may reuse its node ID while messages from the old process still linger in the network. Incarnation/boot IDs and sequences let receivers distinguish messages from different runs, preventing stale heartbeats from marking a replaced node active.

## 9. Designing Safe Leases

A lease needs clear rules for granting, renewal, expiration, revocation, and enforcement at execution sites.

### 9.1. Conditions to Define

- Who is the lease-granting authority?
- Which resource is protected and what is the scope of rights?
- What are the lease duration and renewal interval?
- When renewal times out, what is the owner permitted to do?
- Can the authority grant a new lease before the old owner's rights expire per semantics?
- How do tokens/epochs increment and who enforces them?
- When the authority is unavailable, does the system fail closed or use a fallback mode?
- How must a returning old node rejoin and reconcile?

### 9.2. Do Not Treat a Lock Key as a Complete Lease

A Redis or database key with a TTL can serve as a building block for a distributed lock, but setting an expiring key alone does not make a safe lease. You need an owner token, atomic acquire, owner-verified renewal, conditional release, and fencing at the write target.

If client A pauses, the key expires, B acquires the lock, and A resumes and unconditionally deletes the key, A deletes B's lock. If A keeps writing without resource fencing, both corrupt data.

### 9.3. Lease Loss Procedure

When renewal cannot be confirmed:

1. Transition owner to `LEASE_UNCERTAIN`.
2. Stop starting new work requiring ownership.
3. Halt or safely finish in-flight operations per protocol.
4. Never assume the lease stays valid simply because no revoke notice arrived.
5. Upon reconnecting, query the authority for the current owner/epoch.
6. If ownership was lost, cancel or reconcile unfinished work and rejoin per procedure.

Exact behavior depends on lease semantics. One system may allow reads while halting writes; another may need to stop an entire partition worker.

## 10. Failure Modes to Test

| Failure mode | Symptom | Primary risk |
|---|---|---|
| Process crash | Heartbeats stop abruptly | Slow detection or delayed leader election |
| Network partition | One node group loses sight of another | Both sides assume peers are down |
| Packet loss/jitter | Heartbeats arrive late or drop sporadically | False positives and flapping |
| CPU starvation | Heartbeat thread fails to schedule | Logically healthy node flagged suspect |
| Long GC/runtime pause | Process temporarily stops sending heartbeats | Lease expires while process is still alive |
| Coordinator overload | Heartbeats queued or processed slowly | Many nodes flagged failed at once |
| Clock step/skew | Expiry times interpreted differently | Overlapping leases or rights held too long |
| Renewal response lost | Authority renewed lease, owner missed ACK | Owner uncertain of current rights |
| Stale owner resumes | Old process continues after losing lease | Stale writes and split-brain |
| Membership config mismatch | Nodes hold different member sets | Inconsistent quorum/leader decisions |
| Authority unavailable | Cannot grant/renew leases | Reduced availability or ambiguous ownership |

## 11. Designing Heartbeat and Lease Tests

Every test requires a hypothesis, baseline, fault profile, measurements, and stop criteria. Use a dedicated test cluster with isolated data; never partition or pause nodes in shared environments without explicit scope and guardrails.

### 11.1. Baseline

Before fault injection:

- Record membership, node IDs, incarnations, leader term, and quorum configuration.
- Record heartbeat interval, timeout, miss threshold, and latency distribution.
- Record lease duration, renewal interval, current owner ID, and fencing token.
- Verify both authority and write target are healthy.
- Run marked read/write operations to verify outcomes.
- Enable telemetry for heartbeat age, renewal outcomes, state transitions, and rejected stale tokens.

### 11.2. Heartbeat Lost While Node Is Still Alive

Block only the heartbeat path between node and coordinator while keeping business paths under controlled test observation. Observe suspect/unavailable transitions, leader election, and routing. Then confirm the isolated node cannot continue writing once deposed.

This scenario tests a vital assumption: lost heartbeats do not equal process death. If the node still receives client writes over another path, fencing must block stale writes.

### 11.3. Process Pause Longer Than Lease

Pause the owner node longer than the lease duration. Meanwhile, let another node acquire a new lease and write using the new fencing token. Resume the old node and attempt operations with the old token.

Pass criteria: the resource rejects stale operations; data versions do not regress; only the valid owner proceeds. Measure time from pause to detection, lease expiry, new grant, and stale write rejection.

### 11.4. Network Partition and Quorum

Split the test cluster into a quorum side and a minority side. Verify the quorum side continues per protocol; the minority side cannot self-grant new write authority. Inspect clients on each side, routing, leader term, lease, and fencing.

After healing the network, old nodes must sync membership/terms, reconcile logs, and rejoin only after passing readiness. Never accept two independent write histories without a defined merge/recovery protocol.

### 11.5. Renewal Timeout and Lost Responses

Inject latency or drop renewal responses. The authority may have processed the renewal while the client missed the ACK; the client must follow semantics to enter an uncertain state and halt sensitive actions until rights are confirmed. Verify renewal retries are idempotent and do not create overlapping leases.

### 11.6. Coordinator Overload

Increase node count or heartbeat frequency in the test environment to stress coordinator queues, CPU, and latency. Observe whether multiple nodes turn suspect simultaneously due to coordinator overload. Verify backpressure, jitter, rate limits, and alerting.

### 11.7. Clock Skew and Clock Jumps

Use clock abstractions or isolated environments to make one node's clock run fast/slow, step forward/backward, or slew. Verify expiry decisions, renewal safety, timeouts, and fencing. Measure both wall-clock offsets and monotonic durations.

## 12. Scenario and Evidence Matrix

| Scenario | What to verify | Evidence |
|---|---|---|
| Heartbeat jitter | Timeouts do not overreact to brief delays | Send/receive timestamps, heartbeat age, suspect transitions |
| Process crash | Node detected and evicted on time | Crash time, last heartbeat, detector decision, membership update |
| Heartbeat path blocked | Distinguish signal loss from node death | Network rules, app traffic, state transitions, and write results |
| CPU/GC pause | Node does not retain rights beyond lease | Pause duration, renewal failures, lease state, fencing rejections |
| Lease renewal response lost | Owner handles uncertain state safely | Request/response IDs, authority logs, owner behavior, and epochs |
| Lease expired | Old owner's operations rejected | Expiry/grant records, old/new tokens, and resource rejections |
| Network partition | Only quorum group holds authority | Partition topology, votes, terms, leases, and write acceptance |
| Coordinator overload | No mass false positives | Coordinator queue/latency, missed heartbeats, and node states |
| Clock skew | Expiry decisions remain safe | Offsets, clock sources, expiry decisions, and fencing |
| Old node returns | Rejoin causes no split-brain | Incarnations, terms, log catch-up, and membership state |
| Authority unavailable | Fail-closed/fallback follows contract | Renewal errors, denied operations, availability, and alerts |
| Membership change | Quorum computed on consistent config | Config versions, joint membership/election logs, and quorums |

## 13. Metrics and SLIs/SLOs to Monitor

| Category | Metric/event | Meaning |
|---|---|---|
| Heartbeat | Interval, age, missed count, receive latency, sequence gaps | Are signals arriving steadily and in order? |
| Detection | Suspect duration, detection time, false positives/negatives | Are state decisions fast and accurate? |
| Lease | Grants, renew success/failure, remaining time, expiry, owner | Is ownership renewed and transferred properly? |
| Fencing | Current token/epoch, stale token rejections | Does the resource block old owners? |
| Quorum | Available voters, term, election duration, membership version | Which group holds decision authority? |
| Workload | Write successes, rejected writes, operation latency, duplicates | Are users impacted or data corrupted? |
| Recovery | Rejoin time, catch-up duration, stable state | Do recovered nodes rejoin safely? |
| Coordinator | CPU, queue depth, request latency, timeouts | Is the control plane becoming a bottleneck? |

SLIs can include fraction of nodes detected within bounds, leader election time, renewal success rate, stale write rejection rate, capability availability, and post-partition recovery time. SLOs must be defined by capability and cluster scope; never set a single "heartbeat success" SLO because healthy heartbeats do not guarantee business data and requests are correct.

### 13.1. Detection Time and Failover Time

Can be measured as:

\[
T_{detection} = t_{suspect/unavailable} - t_{fault}
\]

\[
T_{lease\_transfer} = t_{new\_grant} - t_{old\_owner\_loss}
\]

\[
T_{service\_recovery} = t_{user\_journey\_success} - t_{first\_impact}
\]

These three intervals are distinct. Granting a lease to a new leader does not mean routing has switched; routing switching does not mean user journeys are succeeding yet.

### 13.2. Observing Current Ownership

Dashboards should display owner, epoch/fencing token, authority lease expiry, last renewal time, and enforcement status at the resource. Avoid displaying only a client-side `leader=true` boolean, as that may reflect a stale belief of an old process.

## 14. Example: Worker Processing a Queue Partition via Lease

Suppose a queue has partition `orders-17`. A worker receives a lease to process the partition and commit results to a database. Lease duration is 30 seconds, renewal interval is 10 seconds. The authority issues monotonically increasing fencing tokens.

### 14.1. Normal Operation

Worker A obtains lease token 104, sends heartbeats, and renews on time. Each batch writes token 104 alongside partition version. The resource accepts operations if the token is not lower than the current token.

### 14.2. Worker A Pauses

A pauses for 40 seconds. Heartbeats and renewals stop. The authority receives no valid renewal and issues a new lease to worker B with token 105. B resumes processing the partition from the valid offset.

### 14.3. Worker A Resumes

A resumes and attempts to commit its buffered batch. The database/resource sees token 104 is lower than token 105 and rejects it. A re-reads owner/epoch, stops processing, marks the batch unresolved, and rejoins per procedure. B continues processing; idempotency/deduplication ensures messages committed prior to the pause do not create duplicate side effects.

### 14.4. Evidence to Verify

- Pause/resume timestamps and last heartbeat.
- Renewal requests/responses and authority lease expiration timestamp.
- Lease grant to B and fencing token 105.
- Rejected write attempt by A with token 104.
- Partition offsets/sequences before and after handoff.
- No two workers committed the same message.
- Queue lag and user-facing operation completion return to baseline.

## 15. Heartbeat and Lease Evaluation Process

1. **Identify resource and rights:** specify nodes, partitions, leaders, or locks to protect; identify which operations require a lease.
2. **Describe authority:** quorum, membership, lease grant/renewal, epochs, and where fencing is enforced.
3. **Define timing:** heartbeat interval/timeout, suspect threshold, lease duration, renewal interval, and grace period.
4. **Measure baseline:** heartbeat latency/age, renewals, owner, fencing token, workload, and user SLIs.
5. **Prepare markers:** operation IDs, partition offsets, versions, and an independent data oracle.
6. **Inject single faults:** crashes, packet loss, partitions, process pauses, clock skew, or coordinator overload.
7. **Observe decisions:** suspect/unavailable, quorum/election, lease transfer, and routing.
8. **Test stale owner:** resume the old node and submit operations with the old token; verify resource rejection.
9. **Recover and rejoin:** sync terms/membership, catch up logs, and verify data.
10. **Evaluate SLIs/SLOs:** detection time, lease transfer, user recovery, false positives, and data correctness.
11. **Archive evidence:** timelines, logs, metrics, tokens, config versions, and reconciliation results.

Overall flow:

```mermaid
flowchart TD
    A[Define resource and ownership rights] --> B[Configure heartbeats, leases, and quorum]
    B --> C[Measure baseline and record fencing token]
    C --> D[Inject crash, partition, pause, or clock fault]
    D --> E[Observe heartbeats and failure detector]
    E --> F[Quorum/election and grant new lease]
    F --> G[Enforce fencing at resource]
    G --> H[Resume old node and test stale operation]
    H --> I[Rejoin, reconcile data, and measure recovery]
    I --> J[Report SLIs/SLOs and evidence]
```

## 16. Common Mistakes

- **Treating missed heartbeats as node death:** network partitions or process pauses produce identical symptoms.
- **Using heartbeats as business health checks:** control signals can stay green while request paths fail.
- **Timeouts too short:** triggers false positives, flapping, and unnecessary failovers.
- **Timeouts too long:** prolongs detection and recovery time.
- **Using local clocks to decide leases:** clock skew can create dual owners.
- **Assuming lease expiry stops old processes:** processes can resume and continue running old code.
- **No fencing at the resource:** stale owners can still write after a new lease is granted.
- **Unconditional lock release:** an old owner can delete the new owner's lease.
- **Ignoring ambiguous renewal responses:** clients assume the lease remains valid after a timeout.
- **Electing leaders without quorum:** two partitions can produce two write histories.
- **Unversioned membership:** nodes compute quorums over different member sets.
- **Substituting idempotency for fencing:** deduplication does not stop an unauthorized old owner from writing.
- **Skipping returning-node checks:** rejoining can inject stale data or old terms into the cluster.
- **Trusting only client ownership dashboards:** a client's leader boolean may already be stale.

## 17. Completion Criteria and Reporting

A reviewable heartbeat/lease test must record:

1. Protected resource, ownership scope, and capabilities.
2. Heartbeat interval, timeout, miss threshold, suspect period, and timestamp source.
3. Lease authority, duration, renewal interval, owner identity, expiry semantics, and fallback.
4. Quorum/membership configuration, version, leader term, and election rules.
5. Fencing token/epoch and the actual resource enforcing the token.
6. Baseline heartbeat latency, renewal success, workload, and user-facing SLIs.
7. Fault profile: crash, partition, packet loss, pause/resume, clock skew, or coordinator overload.
8. Timeline of detection, lease expiry/transfer, election, routing, and user recovery.
9. Proof that stale owners are rejected with zero split-brain or duplicate side effects.
10. Rejoin, catch-up, reconciliation, data integrity, and queue/backlog outcomes.
11. False positives/negatives, telemetry limits, clock uncertainty, and unverified assumptions.
12. Remediation actions, owners, and rerun conditions.

Never conclude a node is dead simply because heartbeats stopped, and never conclude a resource is safe simply because a lease expired. Prove the authority transferred rights consistently, the resource rejected operations with old tokens, returning nodes were fenced, and post-recovery data reconciled. Testing only heartbeats without verifying stale-write rejection at the resource does not prove split-brain prevention.

Heartbeats signal reachability; leases represent bounded ownership; quorum decides which group holds coordination authority; fencing protects resources from old owners. By measuring each milestone and testing process pauses, network partitions, clock skew, renewal timeouts, and node resumes, teams can prove active-component decisions from evidence and keep data safe during failover.
