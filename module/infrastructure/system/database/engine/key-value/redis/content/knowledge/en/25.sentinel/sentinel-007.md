# Timing Parameters, Failover Limits, and Anti-Flapping in Redis Sentinel

A Redis primary can suddenly lose connectivity due to a stopped process, host power loss, network partition, or simply heavy load. If every application keeps writing to the old primary's address, services may halt even when replicas hold most of the data. **Redis Sentinel** monitors the primary and replicas, detects outages, coordinates selecting a replica to promote, and publishes the new primary address to clients.

However, **faster failover is not always safer**. Too short a failure-detection threshold can turn a brief network blip into an unnecessary failover. Conversely, too long a threshold prolongs real outages. Right after switching, replicas must still be reconfigured and catch up; if the network stays unstable, another failover round can put the system into **flapping**.

This lesson belongs to the **Sentinel** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, connecting directly to Redis replication, RDB/AOF, TTL, Java clients, performance, and operations. The focus is on **`down-after-milliseconds`, `failover-timeout`, `parallel-syncs`**, the difference between **quorum** and **Sentinel majority**, anti-flapping measures, handling network partitions, and verifying switchover outcomes. Sentinel is not Redis Cluster: it provides **high availability for a primary–replica group**, without sharding data by hash slots.

**Learning objectives:**

1. Distinguish **SDOWN** (subjectively down) and **ODOWN** (objectively down) states when a primary loses contact.
2. Understand the separate roles of failure-detection threshold, quorum, majority, failover timeout, and parallel replica sync count.
3. Explain why these parameters are **tuning levers**, not fixed RTO guarantees or proof of zero data loss.
4. Design anti-flapping measures, prevent split-brain writes, and diagnose repeated failover incidents.
5. Inspect Sentinel via Redis CLI, read events, and configure Java clients to discover the new primary.
6. Practice failover in an isolated lab and build runbooks, test matrices, metrics, and alert thresholds.

## 1. What Does Redis Sentinel Do and Not Do?

A common deployment comprises one Redis primary, two Redis replicas, and three Sentinel processes in independent failure domains.

```mermaid
flowchart TD
    A["Java / Spring Boot client"] -->|"Discover name mymaster"| S1["Sentinel 1"]
    A --> S2["Sentinel 2"]
    A --> S3["Sentinel 3"]
    S1 <-->|"Exchange state"| S2
    S2 <-->|"Exchange state"| S3
    S1 <-->|"Exchange state"| S3
    A -->|"Read/write to current primary"| P["Redis primary"]
    P -->|"Asynchronous replication"| R1["Redis replica 1"]
    P -->|"Asynchronous replication"| R2["Redis replica 2"]
    S1 -.->|"Monitor"| P
    S2 -.->|"Monitor"| P
    S3 -.->|"Monitor"| P
    S1 -.->|"Monitor"| R1
    S2 -.->|"Monitor"| R2
```

Sentinel is responsible for:

- **Monitoring:** observing the availability of Redis primaries and replicas.
- **Notification:** emitting events when the state of a monitored master, replica, or Sentinel changes.
- **Automatic failover:** coordinating selection of an eligible replica and promoting it when the primary is determined unavailable.
- **Configuration discovery:** returning the current primary address by logical name, helping clients reconnect after switchover.

Sentinel **does not**:

- Automatically distribute data across hash slots like Redis Cluster.
- Turn asynchronous Redis replication into a strongly consistent consensus commit protocol.
- Guarantee every ACKed write survives all failover scenarios.
- Guarantee existing clients immediately know the primary changed.
- Automatically add idempotency, distributed transactions, or Pub/Sub replay.

### 1.1. Distinguishing the three roles

| Component | Example port | Responsibility |
| --- | --- | --- |
| Redis primary | `6379` | Accepts writes, provides replication stream |
| Redis replica | `6380` | Replicates data, eligible to be chosen for promotion |
| Sentinel process | `26379` | Monitors, votes, executes failover, and provides discovery |

Ports are illustrative only. A Sentinel does not become the Redis primary simply because it won a leader election; the **leader Sentinel coordinates the switch**, while a **Redis replica** is the node promoted to primary.

## 2. Why Are Multiple Independent Sentinels Needed?

A single Sentinel can detect lost connectivity, yet that Sentinel itself can misread state due to **its own** network fault. The goal of multiple Sentinels is to avoid failover decisions based on one isolated viewpoint and avoid making one management process a single point of failure.

Common practice is **at least three Sentinels**, placed on distinct machines/zones so a majority remains when one Sentinel fails. Adding Sentinels does not mean each Sentinel must run on a Redis server; they can be deployed separately to fit infrastructure design.

### 2.1. Three Sentinels on the same host do not provide real HA

In a lab, three Sentinels running on three ports on one laptop help demonstrate voting. Yet if the laptop powers off, all three Sentinels die. **This is only a functional lab**, not a model surviving host or availability zone failure.

### 2.2. How do Sentinels exchange information?

Sentinels use Redis connections and internal communication channels to discover peers, send monitoring info, and share state. Some discovery/hello info travels via Sentinel's internal Pub/Sub channel. That notification mechanism itself **does not create a durable event log**.

Do not judge Sentinel stability solely by low CPU: network latency, DNS, firewalls, system clocks, and Sentinel's ability to rewrite its config file also matter.

## 3. SDOWN and ODOWN: Two Levels of Failure Assessment

When a Sentinel receives no valid response from the primary long enough per the configured threshold, **that Sentinel** can mark the primary **SDOWN — Subjectively Down**. This is a **local judgment**.

To treat the primary as **ODOWN — Objectively Down**, Sentinel needs enough Sentinels judging the primary down according to the **quorum** set for that master. Once ODOWN and leader-election conditions are satisfied, Sentinels can coordinate automatic failover.

```mermaid
flowchart TD
    A["Primary stops replying as expected"] --> B["Sentinel A detects down-after-milliseconds exceeded"]
    B --> C["SDOWN from Sentinel A's view"]
    C --> D{"Enough Sentinels agree per quorum?"}
    D -->|"No"| E["Continue monitoring; ODOWN not reached"]
    D -->|"Yes"| F["ODOWN for monitored master"]
    F --> G{"Majority of Sentinels authorize leader?"}
    G -->|"No"| H["No valid automatic failover"]
    G -->|"Yes"| I["One leader coordinates failover"]
    I --> J["Select replica, promote, reconfigure"]
```

**Do not treat this diagram as a millisecond-accurate state machine** for every Redis version; it illustrates the separation between primary health assessment and authority to start failover.

### 3.1. SDOWN is not enough for failover

Suppose Sentinel A loses its network route to the primary while B and C still see the primary working:

- A can report `SDOWN`.
- If quorum is 2, A's assessment alone is **insufficient** to establish `ODOWN`.
- Applications can still reach the primary from B/C's side.

This protects the system from isolated local observation faults, yet **does not eliminate all false positives** if multiple Sentinels suffer the same partition or network congestion.

### 3.2. ODOWN does not prove data is lost

ODOWN describes **reachability/status assessment of the primary** from Sentinels. A primary may still be running in another network partition accepting writes from clients still connected to it. This is the root of **split-brain** risk.

## 4. Quorum and Majority Are Two Separate Conditions

In the configuration directive:

```text
sentinel monitor mymaster 10.0.0.10 6379 2
```

The trailing `2` is the **quorum** for the monitored master named `mymaster`. It defines how many Sentinels must agree the master is down to form ODOWN.

However, for a Sentinel to be **authorized to coordinate failover**, it also needs **approval from a majority of known Sentinels**, not just quorum. In practice, failover must meet both **quorum** and **majority**.

### 4.1. Example with three Sentinels

| Configuration | ODOWN quorum | Authorization majority | Meaningful condition |
| --- | ---: | ---: | --- |
| 3 Sentinels, quorum `2` | 2 | 2 | Two Sentinels agree and majority can elect a leader |
| 3 Sentinels, quorum `1` | 1 | 2 | One Sentinel can judge ODOWN, **but cannot elect a leader alone when majority is lost** |
| 3 Sentinels, quorum `3` | 3 | 2 | Requires all three down judgments for ODOWN, easily reducing availability |
| 5 Sentinels, quorum `3` | 3 | 3 | Tolerates two Sentinels absent when other parts are healthy |

Do not choose quorum by the rule "bigger is always safer": too high increases the risk of **failing to fail over when the primary truly dies**, while too low makes ODOWN overly sensitive to network observation errors. Evaluate topology/failure domains and **Sentinel majority** together.

### 4.2. 2–1 partition example

Three Sentinels A, B, C, quorum 2. If A and B can still talk to each other while C is isolated:

- A/B's side can form a two-Sentinel majority.
- C alone cannot be authorized by a majority of Sentinels to fail over.
- ODOWN still depends on whether A/B observe the primary down past the threshold.

**Sentinel majority is a majority of Sentinel processes, not a majority of Redis replicas and not Java client count.**

## 5. down-after-milliseconds: Time Before Suspecting Primary Unhealthiness

Configuration:

```text
sentinel down-after-milliseconds mymaster 15000
```

Value is in **milliseconds**. For example, `15000` equals 15 seconds. This is the threshold for **one Sentinel** to consider an instance unresponsive and mark **SDOWN**, not a promise that "after exactly 15 seconds there will be a new primary."

In many Redis Sentinel configurations, the common default is **30000 ms**; operationally, inspect the **effective value** on each Sentinel rather than assuming every environment uses defaults.

### 5.1. What makes a Sentinel think a primary is unresponsive?

- Health-check requests receive no acceptable response within the interval.
- Connection drops or the network path partitions.
- Redis is blocked long enough that the event loop does not respond in time.
- Proxy, firewall, NAT, or DNS causes interruptions.
- Sentinel itself is overloaded/suffering unrelated host pauses or slow CPU scheduling; the Sentinel process does not run Java, yet host infrastructure can introduce delays.

**SDOWN reflects Sentinel's observation, not root-cause diagnosis.**

### 5.2. Choosing a threshold that is too short

Suppose the network occasionally jitters for 3–5 seconds. If configured:

```text
sentinel down-after-milliseconds mymaster 2000
```

several Sentinels can repeatedly report `+sdown` on brief slowdowns. When multiple Sentinels experience the issue, the chance of unnecessary ODOWN/failover rises.

**Consequences:** frequent reconnects, replicas switching roles, cache connection invalidations, rejected writes, and unreplicated data exposed to loss on role switches.

### 5.3. Choosing a threshold that is too long

If set to `120000` (two minutes), the primary may truly be dead yet the system waits longer before deciding. Total user-facing impact also includes leader election, replica promotion, reconfiguration, and client reconnection.

Do not treat `down-after-milliseconds` **alone** as the end-user RTO.

### 5.4. Thresholds across Sentinels should match

If A uses 5 seconds, B uses 30 seconds, and C uses 60 seconds:

- A marks SDOWN early.
- Quorum waits on when B/C agree.
- Latency and events become harder to interpret while debugging.

A more operable strategy is **centralized config management and drift checks** across Sentinels. Never assume calling `SENTINEL SET` on one node automatically updates the same tuning parameters across all peer Sentinels.

## 6. failover-timeout: Bounding a Failover Cycle and Retries

Configuration:

```text
sentinel failover-timeout mymaster 180000
```

`180000` corresponds to 180 seconds, common in Redis Sentinel defaults/examples. The directive name is easily misread: **this is not an SLA guaranteeing failover finishes within 180 seconds**.

`failover-timeout` participates in several aspects of failover management, including detecting a stalled switchover cycle, controlling when a new failover attempt can start after a previous one, and timing related to reconfiguring replicas. Exact usage can vary across Redis versions; do not treat one single number as the deadline for all application requests.

### 6.1. Detection time differs from failover time

Suppose:

```text
down-after-milliseconds = 15000 ms
failover-timeout        = 180000 ms
parallel-syncs          = 1
```

You must not add 15 + 180 and claim every failover takes **195 seconds**. Sentinel can elect a leader, choose a replica, and switch roles **faster** than `failover-timeout` under favorable conditions. Conversely, if no eligible replica exists, Sentinel majority is missing, or networking is severe, **no milestone guarantees recovery within 180 seconds**.

### 6.2. Effect on preventing repeated switchovers

When a failover attempt fails or does not complete, Sentinel's timing mechanism helps **avoid infinite immediate retries**. This is a control-plane anti-flapping layer, yet does not replace:

- Appropriate `down-after-milliseconds` configuration.
- Quorum/majority across independent failure domains.
- Healthy replicas eligible for promotion.
- Fixing root causes of packet loss, overload, DNS, or storage faults.
- Operational procedures during genuine split-brain.

### 6.3. Timeouts too low or too high

| Tuning | Risk |
| --- | --- |
| `failover-timeout` too low | Valid recovery cycles may be treated as stalled, increasing churn on slow replicas/networks |
| `failover-timeout` too high | After a failed attempt, retries/reconfiguration may be delayed unnecessarily |
| Raising `failover-timeout` alone to "fix" false positives | Does not fix overly sensitive down detection or unstable networking |
| Treating timeout as business RTO requirement | Wrong measurement model: RTO is end-to-end app observation |

## 7. parallel-syncs: Limiting Concurrent Replica Reconfiguration

Configuration:

```text
sentinel parallel-syncs mymaster 1
```

`parallel-syncs` limits **how many replicas can be instructed simultaneously to start replicating from the new primary** after failover. A smaller value limits how many replicas resync/redirect at once, though it can lengthen how long it takes the **entire replication group** to settle.

### 7.1. Example with four replicas

```text
Before failover:
    Primary P -> R1, R2, R3, R4

After R1 is promoted:
    New primary R1 -> R2, R3, R4, and P when P returns
```

With `parallel-syncs 1`, Sentinel tries to **reconfigure replicas one at a time** instead of switching all replicas simultaneously. Larger values reconfigure more replicas concurrently, which can speed up convergence yet create network/CPU/I/O spikes or reduce replicas available for read traffic during transition.

**Do not misunderstand:** `parallel-syncs` is not "the number of concurrent failovers allowed" and not "the number of replicas `WAIT` must get ACKs from." Those concepts are completely separate.

### 7.2. Trade-off between read availability and convergence speed

| Value | Characteristic | When to consider |
| --- | --- | --- |
| `1` | Sequential reconfiguration coordination, easier load control | Few replicas, need steady read service during switch |
| `2` or higher | Multiple replicas switch upstream concurrently | Many replicas, sufficient network/IO capacity, need faster convergence |
| Near total replica count | Can cause load spikes when all sync with new primary | Requires load testing and resource limits |

In practice, a replica nearly caught up may resync quickly; a lagging replica needing full synchronization takes longer. `parallel-syncs` does not guarantee every replica comes back online in a fixed interval.

## 8. Failover Sequence and the Role of Each Parameter

An automatic failover typically passes through these conceptual phases:

1. **Monitoring:** Sentinel probes liveness of primary and replicas.
2. **SDOWN:** Individual Sentinel gets no valid reply long enough per `down-after-milliseconds`.
3. **ODOWN:** Enough Sentinels agree per quorum.
4. **Leader election/authorization:** One Sentinel receives majority authorization to coordinate failover.
5. **Replica selection:** Evaluates available, eligible replicas for promotion.
6. **Promotion:** Instructs chosen replica to stop replicating the old primary and become the new primary.
7. **Publish new master:** Updates monitored master state and emits `+switch-master` when switch is recorded.
8. **Reconfiguration:** Instructs remaining replicas to replicate from the new primary, paced by `parallel-syncs`.
9. **Stabilization and ongoing monitoring:** Tracks roles, replication lag, client reconnects, and post-failover consistency.

```mermaid
sequenceDiagram
    participant P as Old Redis primary
    participant S1 as Sentinel leader
    participant S2 as Peer Sentinel
    participant R1 as Candidate replica
    participant R2 as Remaining replica
    P-xS1: Connection lost past threshold
    S1->>S2: Exchange down judgments
    Note over S1,S2: ODOWN + majority authorization
    S1->>R1: Request to become primary
    R1-->>S1: New role confirmed
    S1-->>S2: Announce new primary
    S1->>R2: REPLICAOF new primary
    R2->>R1: Replication sync
    Note over R1,R2: Reconfiguration bounded by parallel-syncs
```

**Core point:** `down-after-milliseconds` affects **when down is suspected**, quorum/majority govern **authority to switch**, `failover-timeout` governs **failover lifecycle/retry cadence**, and `parallel-syncs` governs **post-promotion replica reconfiguration**.

## 9. Real RTO: Measure the Entire Recovery Path

**RTO (Recovery Time Objective)** is the service recovery time target. With Sentinel, how long a Java app is impacted typically depends on:

```text
T_detect + T_agreement + T_election
       + T_promotion + T_route_update + T_client_reconnect
       + T_data_or_application_ready
```

This is an **analytical expression**, not an internal Redis timing formula or upper bound.

### 9.1. Hypothetical time budget example

Suppose a team targets 30-second application recovery and **assumes** these phases:

| Component | Hypothetical budget |
| --- | ---: |
| Detect connection loss | 12 seconds |
| Reach quorum and elect leader | 3 seconds |
| Select/promote replica | 4 seconds |
| Client reconnect + route update | 6 seconds |
| Health checks, resubscribe, resync | 5 seconds |
| **Total budget** | **30 seconds** |

This is a **planning exercise**, not a measured figure or Redis guarantee. Phases can overlap or run much longer. Verify with controlled failover drills on a **production-like topology** under varied conditions.

### 9.2. Why does the same config yield different RTOs?

- One time a healthy replica promotes immediately; another time a replica is mid-full-resync.
- Client DNS/connection pools cache old addresses.
- Infrastructure put three Sentinels in one failure domain.
- A network partition causes disagreement on primary health.
- Large datasets make replicas or apps take longer to become ready.
- Missing Sentinel majority or no eligible replica.

## 10. What Is Flapping?

**Flapping** is a state where the system repeatedly alternates between healthy and unhealthy, or switches primaries multiple times within a short span due to unstable signals.

```text
Network jitter
  -> Sentinel A marks SDOWN
  -> primary replies again
  -> SDOWN cleared
  -> network drops again
  -> new SDOWN
```

If disruptions are wide enough to reach ODOWN and leader-election conditions, flapping can trigger repeated failovers, hurting:

- The write path and application traffic capacity.
- Java connections and queued pending requests.
- Replication speed, RPO, tail latency, and stale-read rates.
- Operators' ability to pinpoint true root causes amid event floods.

### 10.1. Distinguish two types of flapping

| Type | Description | Remedy |
| --- | --- | --- |
| **Observation-state flapping** | Repeated `+sdown`/`-sdown` without failover | Investigate network/load, tune thresholds sensibly |
| **Role/failover flapping** | Multiple `+switch-master` or failover attempts in a short span | Check majority/quorum, replicas, failover-timeout, network partitions, and config drift |

**Do not label every SDOWN event a failover.** Inspect the event sequence, primary IDs, and actual role-switch timestamps.

## 11. Anti-Flapping Layers and Their Limits

An anti-flapping strategy typically combines multiple layers:

1. **Sensible down threshold:** `down-after-milliseconds` large enough relative to jitter/RTT and tolerable load bursts.
2. **Multiple independent observers:** three or five Sentinels across distinct failure domains.
3. **Quorum + majority:** never promote from a single local judgment.
4. **Failover pacing:** `failover-timeout` helps avoid rapid retry loops.
5. **Healthy replicas:** low replication lag, never force-promoting stale/under-resourced replicas.
6. **Bounded reconfiguration:** tune `parallel-syncs` balancing convergence speed and load.
7. **Proper connection paths:** clients discover the new primary automatically, never writing to hardcoded addresses.
8. **Monitoring and ops runbooks:** catch recurring events and fix root causes before blindly tweaking timers.

### 11.1. Sentinel does not auto-fail back when the old primary returns

After successful failover, when the old Redis primary returns, Sentinel normally **reconfigures it as a replica of the new primary**. Coming back online **does not automatically trigger another switch back to the original primary**.

This behavior prevents simple ping-pong between two nodes. If operations wants to move primary back for capacity/location reasons, use a separate **planned switchover/failover procedure**, never expecting Sentinel to reverse itself immediately.

### 11.2. Anti-flapping does not eliminate all split-brain

When a network partition separates the Sentinel majority from the old primary, Sentinels can promote a new replica. The old primary **may still reply to some clients in its partition** and accept writes if write-blocking constraints are absent.

No Sentinel parameter turns the entire Redis deployment into distributed consensus with strong fencing tokens like a consensus-commit DB.

## 12. TILT Mode and System Clocks

Sentinel has a protective mechanism called **TILT mode** when time looks unreliable or the event loop stalls abnormally. Examples:

- System clock jumps backward or forward suddenly.
- Host suspend/resume or severe overload pauses execution long enough.
- Measured intervals appear inconsistent with normal operation.

In protective state, Sentinel temporarily **restricts failover decisions** until timing observations stabilize. The goal is preventing a clock glitch or scheduler freeze from triggering a false failover.

### 12.1. Is TILT a Redis data-server failure?

Not necessarily. The primary may be healthy while the host running Sentinel has clock/CPU issues. When seeing TILT-related events, inspect:

- NTP/chrony and clock skew.
- Suspend/resume, VM pauses, CPU throttling, host overload.
- Network timeouts and system scheduling.
- Sentinel logs, SDOWN/ODOWN timestamps before/after TILT.

**Never "solve" this by setting `down-after-milliseconds` very low** when Sentinel has unstable timing; that can raise false positives.

## 13. Which Replica Is Selected for Promotion?

Sentinel does not pick the replica with the prettiest hostname or lowest port. Selection evaluates **eligibility**, including:

- Is the replica online, sufficiently up to date, and in good replication health?
- Has the replica been disconnected from the primary too long relative to relevant thresholds?
- Does `replica-priority` allow it to be promoted?
- Among eligible candidates, how do replication offset and priority/tie-break criteria apply?

```text
replica-priority 100
```

On a Redis replica, setting `replica-priority 0` keeps it **from being chosen for automatic promotion** by Sentinel. This is useful for slow read replicas, backup nodes, or nodes unsuitable to serve as primary.

### 13.1. Having replicas does not guarantee failover works

Suppose a group has two replicas, but:

- R1 lost its replication link for too long.
- R2 has `replica-priority 0`.

Even if Sentinel reaches ODOWN and elects a leader, **no eligible candidate may be found** to promote. Raising `failover-timeout` will not conjure a valid candidate.

### 13.2. Priority is not a zero-data-loss guarantee

A higher-priority (lower number) replica can be less up to date than another replica or freshly out of sync during the incident. Coordinate policies across replica health, geographic placement, data/lag, and failover drills. Do not treat `replica-priority` as a durability certificate.

## 14. Split-Brain, Asynchronous Replication, and Write-Loss Risk

Suppose primary P has two replicas R1/R2 and three Sentinels. P is isolated from the Sentinel majority while some Java clients still reach P:

```mermaid
flowchart LR
    A["Old client"] -->|"SET x 1"| P["Old primary P — isolated"]
    S["Sentinel majority"] -->|"Promote"| N["New primary R1"]
    B["Updated client"] -->|"SET x 2"| N
    P -.- X["Two data branches may diverge"]
    N -.- X
```

When the partition heals, Sentinel can reconfigure P as a replica of the new primary. Writes existing only on P's branch that never replicated to the new primary **can be lost during convergence**.

### 14.1. min-replicas-to-write narrows risk under certain conditions

On the **Redis primary**, these settings:

```text
min-replicas-to-write 1
min-replicas-max-lag 10
```

cause the primary to **reject writes** when fewer than the required number of replicas appear reasonably caught up within the lag threshold.

Key distinctions:

- This configures the **Redis data server**, not `sentinel monitor`.
- It limits some scenarios where an isolated primary keeps accepting writes.
- It **does not** force every individual write to be ACKed by a replica before returning OK.
- If the primary keeps at least one replica in its partition, the condition may stay met even though the Sentinel majority sits in another partition.
- Setting the threshold high can reduce availability when a replica fails.

### 14.2. Do WAIT and WAITAOF help?

`WAIT numreplicas timeout` waits for `numreplicas` replicas to ACK the **replication offset** of preceding writes on **the same client connection**. It does not guarantee fsync or that failover will pick the ACKing replica.

`WAITAOF` (on Redis versions supporting and properly configured for it, generally Redis 7.2+) can wait for local/replica **AOF fsync** milestones. Still, it **does not create a consensus system or exactly-once semantics**.

If the system needs durable commits and strong consistency across partitions/failovers, evaluate databases/message brokers providing those guarantees and design a clear business source of truth. Sentinel primarily solves **availability**, not cross-node transactions.

## 15. Toward Which Goals Should the Three Core Parameters Be Tuned?

| Sentinel parameter | Unit | Main effect | What to avoid |
| --- | --- | --- | --- |
| `down-after-milliseconds` | Milliseconds | SDOWN sensitivity | Too low causes false positives; too high slows detection |
| `failover-timeout` | Milliseconds | Timing/rules for failover phases and retries | Treating it as absolute RTO |
| `parallel-syncs` | Replica count | Replicas reconfigured simultaneously | Confusing with quorum or replication ACKs |
| `quorum` in `sentinel monitor` | Sentinel count | ODOWN agreement threshold | Confusing with leader election majority |

### 15.1. Illustrative configuration sample

```conf
port 26379
bind 127.0.0.1

sentinel monitor mymaster 127.0.0.1 6380 2
sentinel down-after-milliseconds mymaster 15000
sentinel failover-timeout mymaster 180000
sentinel parallel-syncs mymaster 1
```

This is a **single-host lab template**, not a production config. In production, use Redis/Sentinel addresses genuinely reachable by nodes, clients, and monitoring; enable auth/TLS/firewalls and place Sentinels across independent failure domains.

### 15.2. These values are not universal optimal presets

Workloads vary in cross-zone RTT, heavy AOF batches, replica read traffic, VM pauses, or service mesh overhead. Use **real system measurements** to pick thresholds rather than copying `15000/180000/1` into every cluster.

## 16. Reading and Changing Sentinel Configuration Within Scope

On the **Sentinel** port, common commands:

```bash
redis-cli -p 26379 SENTINEL MASTER mymaster
redis-cli -p 26379 SENTINEL REPLICAS mymaster
redis-cli -p 26379 SENTINEL SENTINELS mymaster
redis-cli -p 26379 SENTINEL CKQUORUM mymaster
redis-cli -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
```

`SENTINEL MASTER mymaster` can display parameters like `down-after-milliseconds`, `failover-timeout`, `parallel-syncs`, status flags, and monitored address. Field names and visibility depend on version.

### 16.1. SENTINEL SET modifies parameters per monitored master

Example:

```text
SENTINEL SET mymaster down-after-milliseconds 15000
SENTINEL SET mymaster failover-timeout 180000
SENTINEL SET mymaster parallel-syncs 1
```

`SENTINEL SET` is sent to **one Sentinel process** and updates the monitored master config on that process per supported API. **Never assume** calling it on Sentinel A automatically updates identical tuning parameters on every other Sentinel.

Proper operational workflow:

1. Read effective configuration on **all** Sentinels.
2. Propose changes, documenting rationale and target reduction in false positives/RTO.
3. Apply sequentially via configuration management tools or authorized APIs.
4. Re-verify every Sentinel and ensure configs are durably persisted.
5. Observe event rates, latency, RTO, and replica reconfiguration afterward.

### 16.2. Sentinel must be able to write its configuration

Sentinel updates its config file to remember topology/epochs/required state changes. The Sentinel config file must be **writable per the deployment mechanism**.

Running with a read-only file or unsuitable volume can cause Sentinel errors saving state or starting up, depending on version and environment. On Kubernetes/managed Redis, use official platform config methods; avoid ad-hoc edits to files managed by Sentinel.

### 16.3. Do not confuse Redis CONFIG SET with Sentinel SET

`CONFIG SET min-replicas-to-write ...` (where allowed) affects the **Redis data server**. `SENTINEL SET mymaster down-after-milliseconds ...` affects **Sentinel's monitoring parameters**. These are two distinct control planes.

## 17. CKQUORUM and Observation Commands

Key command:

```text
SENTINEL CKQUORUM mymaster
```

It checks whether Sentinel currently meets **quorum and majority** conditions to execute failover. This is a point-in-time status check **when queried**, not insurance that the network will stay healthy five minutes later.

### 17.1. Observing a three-Sentinel group

```bash
redis-cli -p 26379 SENTINEL CKQUORUM mymaster
redis-cli -p 26380 SENTINEL CKQUORUM mymaster
redis-cli -p 26381 SENTINEL CKQUORUM mymaster
```

If all Sentinels see a valid group, results usually report sufficient conditions. If one Sentinel is isolated, results can differ across processes; that is proof **network views diverge**, not an excuse to take the happiest result and assume the whole system is fine.

### 17.2. Distinguish Sentinel port and Redis data port

```bash
# Coordination group status.
redis-cli -p 26379 INFO sentinel

# Replication status of a Redis data server.
redis-cli -p 6380 INFO replication
```

Sentinel reporting quorum OK does not prove Redis replicas caught up. Conversely, `INFO replication` showing two online replicas does not prove Sentinels hold majority to fail over automatically.

### 17.3. Fetching the current primary address

```bash
redis-cli -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
```

Returns the primary address/port that **this** Sentinel currently believes is active. Right after failover, views may take time to converge. Applications should use a Sentinel-aware client rather than building "query once at startup and cache IP forever" logic.

## 18. Sentinel Events: Distinguish Alerts from Actual Switchovers

Sentinel emits events/states with common names such as:

```text
+sdown
-sdown
+odown
-odown
+try-failover
+elected-leader
+selected-slave
+promoted-slave
+switch-master
+slave-reconf-sent
+failover-end
```

Exact event names and ordering vary by cause and version; not every event above has to appear in every incident.

| Event | Operational meaning |
| --- | --- |
| `+sdown` | One Sentinel begins considering an instance subjectively down |
| `-sdown` | SDOWN judgment was cleared |
| `+odown` | Monitored master met objectively down conditions |
| `+try-failover` | Starting a failover attempt |
| `+elected-leader` | Coordinating Sentinel authorized under election rules |
| `+promoted-slave` | Candidate replica promoted |
| `+switch-master` | Monitored primary switched to another node |
| `+failover-end` | A failover cycle recorded as finished |

### 18.1. Do not use +sdown to mark failover completion

If a dashboard measures RTO from `+sdown` to `-sdown`, it can be completely wrong because SDOWN can recover **without failover**. To measure role-switch time, correlate:

- When clients begin failing.
- When Sentinel detects down and ODOWN.
- When the new primary becomes ready.
- When clients reconnect and business requests succeed.

### 18.2. Notifications are not a durable event log

Sentinel events help monitoring, yet Pub/Sub notifications do not guarantee replay after an observer disconnects. To analyze flapping history, your logging/metrics pipeline must **store events durably** under operational control.

## 19. Java Spring Data Redis: Clients Must Discover the New Primary

In a Java application, **never hardcode the Redis primary IP** if you intend to leverage Sentinel failover. Instead, configure:

- Monitored master name, e.g., `mymaster`.
- List of multiple Sentinel endpoints.
- Connection and command timeouts.
- Required authentication/TLS for **Sentinels** and **Redis data servers**.
- Retry/idempotency strategies when a write has an uncertain outcome.

### 19.1. Example LettuceConnectionFactory configuration

```java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisSentinelConfiguration;
import org.springframework.data.redis.connection.lettuce.LettuceClientConfiguration;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;

@Configuration
public class RedisSentinelClientConfig {
    @Bean
    public LettuceConnectionFactory redisConnectionFactory() {
        RedisSentinelConfiguration sentinel = new RedisSentinelConfiguration()
            .master("mymaster")
            .sentinel("127.0.0.1", 26379)
            .sentinel("127.0.0.1", 26380)
            .sentinel("127.0.0.1", 26381);

        LettuceClientConfiguration lettuce = LettuceClientConfiguration.builder()
            .commandTimeout(Duration.ofSeconds(2))
            .build();

        return new LettuceConnectionFactory(sentinel, lettuce);
    }
}
```

**Scope:** ports and addresses above are for a single-machine lab. Examples using Spring Data Redis/Lettuce APIs must be verified against your actual dependencies; authentication/TLS, reconnect, topology refresh, and pool settings are not fully implemented here.

In production:

1. Use multiple genuinely independent Sentinel endpoints.
2. Configure separate **Sentinel authentication** and **Redis authentication** if required.
3. If TLS is enabled, verify both Sentinel and data connections.
4. Add health indicators/readiness and track when clients pick up the new master address.
5. Never assume failover is safe merely because the Java bean initializes cleanly.

### 19.2. Illustrative application.yml example

```yaml
spring:
  data:
    redis:
      sentinel:
        master: mymaster
        nodes:
          - 127.0.0.1:26379
          - 127.0.0.1:26380
          - 127.0.0.1:26381
      timeout: 2s
```

This structure follows **modern Spring Boot** configuration; in older Spring Boot lines, prefix/property names may differ. Never commit hardcoded passwords in YAML to Git; use a secret manager or environment variables with proper permissions.

### 19.3. Auto-reconnect does not guarantee exactly-once

Example Java call:

```text
INCR processed:orders
<network disconnect before Java receives reply>
<Sentinel failover>
<Lettuce reconnects to new primary>
```

Java **cannot know for sure** whether `INCR` ran on the old primary, replicated, or exists on the new primary. Never blindly retry side-effecting commands just because the client discovered a new endpoint.

You need:

- Operation IDs/idempotency.
- Separating `CONFIRMED_SUCCESS`, `CONFIRMED_FAILURE`, and `UNKNOWN` states.
- Reconciliation against a source of truth.
- Backoff and bounds on in-flight requests.

This is a **consistency and network uncertainty** issue that cannot be fixed by adjusting Sentinel timers.

## 20. Failover Impact on Redis Streams, TTL, and Pub/Sub

Sentinel switches **primary/replica roles**, yet data and connections follow their own rules:

### 20.1. Redis Streams

If an `XADD` was processed on the old primary without replicating to the new primary before failover, the entry may be **missing** in the new dataset. If Java lost the reply and retries `XADD *`, it can create another entry or business duplicate. Consumer groups also need recovery handling for pending/ACKed items and idempotency.

### 20.2. TTL and caching

TTL relies on expiration timestamps and metadata replicated/persisted per Redis mechanics. Failover does not "reset" TTLs as brand new. However, the promoted replica may hold slightly different freshness than the old primary if replication lagged.

Never treat a simple cache key as proof an entire business transaction committed durably.

### 20.3. Pub/Sub and client-side caching

`SUBSCRIBE`/`SSUBSCRIBE` connections and Redis client-side tracking are tied to a connection/node. When endpoints change or connections drop:

- Subscribers must reconnect and resubscribe.
- Pub/Sub messages during the outage window can be **lost**, with no replay backlog.
- Client L1 caches may miss invalidations; if coherence matters, invalidate/flush affected caches and restore tracking.

Thus application RTO does not stop when Sentinel emits `+switch-master`; it includes **restoring connections and client-state correctness**.

## 21. Isolated Lab: Three Sentinels, One Primary, and Two Replicas

**Practice only on a test machine** with ports you own. This lesson describes steps for learners to run when authorized; it does not ask you to create config files or run Redis inside the authored module workspace.

### 21.1. Start three Redis data processes

On a host with a compatible Redis installed, you can use three ports:

```bash
# Run in three separate terminals/processes in the lab environment.
redis-server --port 6380 --bind 127.0.0.1 --protected-mode yes --save "" --appendonly no
redis-server --port 6381 --bind 127.0.0.1 --protected-mode yes --replicaof 127.0.0.1 6380 --save "" --appendonly no
redis-server --port 6382 --bind 127.0.0.1 --protected-mode yes --replicaof 127.0.0.1 6380 --save "" --appendonly no
```

`--save ""` and `--appendonly no` **disable persistence in the lab** to focus on failover logic. Therefore **do not use this lab to verify durability across power loss**. Real Redis requires config files/paths with proper permissions and isolation; never expose these ports to the Internet.

Verify:

```bash
redis-cli -p 6380 INFO replication
redis-cli -p 6381 INFO replication
redis-cli -p 6382 INFO replication
```

Before continuing, confirm 6380 is primary and 6381/6382 are caught up via replication.

### 21.2. Three separate Sentinel config files in the lab

Create **three config files in a writable lab directory** (not inside the lesson module files). Each file looks similar to:

```conf
# sentinel-1.conf
port 26379
bind 127.0.0.1
sentinel monitor mymaster 127.0.0.1 6380 2
sentinel down-after-milliseconds mymaster 12000
sentinel failover-timeout mymaster 180000
sentinel parallel-syncs mymaster 1
```

```conf
# sentinel-2.conf
port 26380
bind 127.0.0.1
sentinel monitor mymaster 127.0.0.1 6380 2
sentinel down-after-milliseconds mymaster 12000
sentinel failover-timeout mymaster 180000
sentinel parallel-syncs mymaster 1
```

```conf
# sentinel-3.conf
port 26381
bind 127.0.0.1
sentinel monitor mymaster 127.0.0.1 6380 2
sentinel down-after-milliseconds mymaster 12000
sentinel failover-timeout mymaster 180000
sentinel parallel-syncs mymaster 1
```

Files must have **write permission** so Sentinel can update topology/metadata. Ensure each instance has its own file and two processes never write to the same config file.

Start in three terminals:

```bash
redis-server sentinel-1.conf --sentinel
redis-server sentinel-2.conf --sentinel
redis-server sentinel-3.conf --sentinel
```

Three Sentinels on one machine only simulate voting/quorum. Production requires separating failure domains, protecting with ACL/TLS, and configuring real networking.

### 21.3. Observe quorum and primary

```bash
redis-cli -p 26379 SENTINEL CKQUORUM mymaster
redis-cli -p 26379 SENTINEL MASTER mymaster
redis-cli -p 26379 SENTINEL REPLICAS mymaster
redis-cli -p 26379 SENTINEL SENTINELS mymaster
redis-cli -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
```

Sentinels need time to discover each other via network/hello. If CKQUORUM does not succeed immediately right after startup, first check ports, configs, discovery, and logs; never drop quorum to 1 just to force the test to pass.

### 21.4. Create data and simulate primary shutdown

```bash
redis-cli -p 6380 SET lab:sentinel:007:state before-failover
redis-cli -p 6380 INCR lab:sentinel:007:counter
redis-cli -p 6380 SHUTDOWN NOSAVE
```

**Warning:** `SHUTDOWN NOSAVE` is strictly for **a lab Redis primary holding no critical data**. Never run this command on a production primary.

Inspect Sentinel:

```bash
redis-cli -p 26379 SENTINEL MASTER mymaster
redis-cli -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
redis-cli -p 26380 SENTINEL MASTER mymaster
redis-cli -p 26381 SENTINEL MASTER mymaster
```

Wait until the lab system picks a new primary, without assuming it **must** be 6381 or 6382: Sentinel picks an eligible replica. Results are meaningful only after quorum/majority and a good candidate exist.

### 21.5. Read data on the new primary

When `GET-MASTER-ADDR-BY-NAME` returns the new port, connect Redis CLI to **that exact port**:

```text
GET lab:sentinel:007:state
GET lab:sentinel:007:counter
INFO replication
```

Note that whether data exists on the promoted replica depends on replication progress before failover. With lab persistence disabled, there is no guarantee data survives restarts/power loss.

### 21.6. Bring the old node back

After failover, you can restart Redis on port 6380 **in the lab** with appropriate config. Sentinel can detect its return and instruct it to **replicate from the new primary**.

Observe:

```bash
redis-cli -p 26379 SENTINEL REPLICAS mymaster
redis-cli -p 6380 INFO replication
```

Seeing node 6380 reconfigured as a replica is the desired behavior so it does not reclaim the old primary role. **Do not force `REPLICAOF NO ONE` on the old node just to test again** while Sentinel is coordinating; that creates divergence and false diagnostics.

### 21.7. End the lab safely

Stop only the lab Redis/Sentinel processes and clean up config files in the lab directory **after confirming no process is still using them**. Never run `FLUSHALL` or delete any production Redis files/volumes.

## 22. Test Matrix for Parameter Changes and Anti-Flapping

When tuning configs in staging, test at least these scenarios:

| Scenario | What to observe | Desired outcome |
| --- | --- | --- |
| Normal primary | `CKQUORUM`, events | No unexpected SDOWN/ODOWN |
| Brief network blip shorter than threshold | `+sdown`/`-sdown`, client errors | No false failover |
| Real primary shutdown | ODOWN, election, promotion | Failover proceeds when conditions are met |
| One Sentinel lost | Majorities and topology | Three-Sentinel group with two left can still function |
| Two Sentinels lost | Election authorization | No majority to fail over |
| Candidate replica heavily lagged | Selection/events | Does not promote ineligible replica |
| Replica with `replica-priority 0` | Candidate selection | Never auto-promotes that replica |
| Old primary recovers | `INFO replication` | Reconfigured into a replica |
| One replica syncs slowly | `parallel-syncs`, lag, read availability | Does not cause uncontrolled overload |
| Many concurrent reconnects | Java errors, connection count | Backoff/rate limits prevent storm |
| Network partition | Roles, split-brain risk | Identify guarantee limits; never claim zero data loss |
| Sentinel restart | Config persistence, discovery | Relearns topology accurately without losing state |

### 22.1. Measure at least four timestamps

1. When the **first Java request** detects the primary is lost.
2. When **ODOWN** and failover authorization are formed.
3. When the **new primary** is ready to accept writes.
4. When **Java requests succeed again** after reconnect/retry.

Do not declare RTO met from `+switch-master` alone. If the app loses 20 extra seconds to connection pools/DNS, users still endure downtime.

## 23. Symptom-Based Monitoring and Alerting

Information groups to monitor:

| Source | Suggested metric/event | Signal |
| --- | --- | --- |
| Sentinel | `+sdown`/`-sdown` per master | Detect recurring brief failures |
| Sentinel | `+odown`, `+try-failover` | Switchover attempts |
| Sentinel | `+switch-master` | Role actually changed |
| Sentinel | CKQUORUM fail | Insufficient conditions for failover |
| Redis data server | Replication link/lag/offset | Candidate replica not keeping up |
| Redis persistence | AOF/RDB errors, loading duration | Slow recovery or data loss |
| Host/network | Packet loss, RTT, CPU throttling, clock drift | Root cause of false positives/TILT |
| Java client | Connect errors, reconnect latency, UNKNOWN writes | Application impact |
| Business | Readiness/reconciliation pending | Service not yet fully recovered |

### 23.1. Practical alerting design

You do not necessarily need to page on-call on a single Sentinel's isolated `+sdown` lasting a few hundred milliseconds. Classify levels:

- **Warning:** repeated SDOWN or rising latency/lag.
- **Critical:** sustained ODOWN, CKQUORUM fail, or primary unable to serve writes.
- **Incident:** multiple `+switch-master` within a short window, data divergence detected, or application RTO exceeding SLO.

Exact thresholds must come from environment statistics rather than treating every illustrative number in this lesson as a mandatory threshold.

### 23.2. Never log sensitive data

Log monitored master name, node/zone IDs, event type, elapsed time, and replication lag. Never log Redis/Sentinel passwords, user tokens, personal payloads, or full URLs containing credentials. Sentinel events and outputs may include internal IP addresses; handle per operational security policy.

## 24. Runbook When Failover Is Slow or Repeating

**Step 1 — Verify impact:** Is the Redis primary truly unresponsive, or is only a client/proxy failing? Identify endpoints, roles, fault timestamp, and Java service behavior.

**Step 2 — Inspect all Sentinels:** Run `SENTINEL MASTER` and `CKQUORUM` on multiple Sentinels; check SDOWN/ODOWN, leader election, and config drift.

**Step 3 — Check network/host:** RTT, packet loss, firewalls, DNS, CPU, VM pauses, clock/NTP, and TILT events.

**Step 4 — Check replication:** `INFO replication` on primary/replicas, offsets/lag, online status, and `replica-priority`. Determine whether an eligible candidate exists.

**Step 5 — Evaluate tuning:** Do `down-after-milliseconds`, `failover-timeout`, and `parallel-syncs` fit actual network/CPU/replica counts?

**Step 6 — Check old primary:** Is it still receiving writes in another partition? Is there split-brain/data divergence risk? Do not manually switch roles without understanding Sentinel's state.

**Step 7 — Check clients:** Are Lettuce/Jedis Sentinel-aware, using the right master name, timeouts, and authentication; is there a reconnect storm or stale DNS?

**Step 8 — Reconcile data:** Do UNKNOWN-outcome operations, pending Redis Streams, DB transactions, or cache keys differ across state versions?

**Step 9 — Recover per runbook:** Prefer reversible actions, avoid repeated manual failovers; if changing configs, apply under control and monitor.

**Step 10 — Postmortem:** Separate detection, failover authorization, promotion, replica sync, and client reconnect failures; update SLAs/RTO and chaos tests.

### 24.1. Cases where changing timers is not enough

| Symptom | Possible cause | Why tuning timers is insufficient |
| --- | --- | --- |
| `CKQUORUM` fails | Missing Sentinel majority or firewall | Lowering down-after cannot create majority |
| ODOWN without promotion | No suitable replica | Lower failover-timeout does not create a replica |
| Primary switched yet Java errors persist | Client hardcoded IP, no reconnect | Sentinel timers already finished their job |
| `+sdown` repeating across all nodes | Packet loss, CPU/host overload | Must fix infrastructure, not just raise thresholds |
| Old primary accepts parallel writes | Partition and lack of write fencing | Sentinel does not provide strict consensus |
| Fast failover yet updates lost | Async replication / durability | Good RTO does not prove RPO = 0 |
| Multiple replicas sync slowly | Network/IO and parallel-syncs | Raising parallel-syncs may worsen overload |

## 25. Common Misconceptions

| Wrong claim | Accurate understanding |
| --- | --- |
| "down-after=15000 guarantees failover finishes in 15 seconds." | It is only the local SDOWN evaluation threshold |
| "One Sentinel SDOWN is enough to promote a replica." | Requires ODOWN quorum and majority failover authorization |
| "Quorum=1 means one Sentinel decides alone even with three Sentinels." | Leader election still requires Sentinel majority |
| "Quorum is the number of live Redis replicas required." | Quorum counts **Sentinels agreeing on ODOWN** |
| "failover-timeout is absolute RTO." | It governs failover lifecycle/retries, not an end-to-end SLA |
| "parallel-syncs=2 means two Sentinels vote." | It limits concurrently reconfigured replicas |
| "parallel-syncs=1 means only one Redis replica is allowed." | Multiple replicas are fine; they are coordinated in batches |
| "Three Sentinels on one host give HA like three zones." | One shared failure domain remains a SPOF |
| "Old primary returning automatically becomes primary again." | After failover it is usually reconfigured as a replica |
| "Sentinel is Redis Cluster with hash slots." | Sentinel does not shard keyspaces |
| "ODOWN means the primary process definitely crashed." | Could be a network partition |
| "CKQUORUM passing today guarantees failover tomorrow." | Reflects status only at query time |
| "No +sdown means no outage." | Clients/proxies can fail before Sentinel reaches threshold |
| "+sdown means failover happened." | SDOWN can clear without switching primary |
| "TILT is a corrupted Redis key or replica." | TILT relates to Sentinel's time-observation safety |
| "Setting replica-priority 0 promotes the replica faster." | Priority 0 prevents the replica from being selected |
| "Sentinel ACK guarantees fsync." | Sentinel mainly coordinates HA, not client fsync |
| "Adding WAIT guarantees zero write loss across all failovers." | WAIT does not create absolute consensus/durability |
| "Clients hardcoding the old IP automatically follow the new master." | Requires Sentinel-aware discovery/reconnect |
| "Raising timeouts infinitely always stabilizes things." | Can prolong downtime and mask real failures |
| "Repeated manual FAILOVER fixes flapping." | Can worsen churn and data loss |
| "SENTINEL SET on one process syncs all nodes automatically." | Must inspect/update each Sentinel via centralized management |
| "+switch-master means the app has definitely recovered." | Java reconnect/readiness may still lag |
| "Every failover wipes the entire Redis dataset." | Surviving data depends on replication/persistence/lag |
| "Sentinel eliminates write split-brain." | Does not provide strong fencing/commit consensus |

## 26. Review Questions and Design Scenarios

1. How do Redis Sentinel and Redis Cluster differ in purpose and data distribution?
2. How does a deployment with three Sentinels on one host differ from three Sentinels across three availability zones?
3. Distinguish SDOWN and ODOWN, with an example of one Sentinel having a local network fault.
4. What does `down-after-milliseconds 15000` measure, and what does it not prove?
5. With three Sentinels and quorum 1, can one isolated Sentinel validly fail over alone? Why or why not?
6. How do quorum and majority differ in their roles during failover?
7. Why can setting quorum too high reduce availability?
8. Does `failover-timeout 180000` guarantee RTO of exactly 180 seconds?
9. If `failover-timeout` is too low in a system with slow replicas, what kind of issue can increase?
10. Does `parallel-syncs 1` affect candidate replica selection or primarily post-promotion replica coordination?
11. When can raising `parallel-syncs` speed convergence, and when does it introduce risk?
12. List at least five phases in Sentinel's automatic failover workflow.
13. Why should `+sdown` and `+switch-master` not be used interchangeably to measure outage?
14. Sentinel sees network jitter causing repeated `+sdown`/`-sdown` without ODOWN. What should you measure before editing configs?
15. When the old primary returns after failover, why does it typically become a replica instead of reclaiming its role?
16. What kind of mistake does TILT mode help avoid? What should be checked on the host?
17. What does `replica-priority 0` mean for candidate promotion?
18. If both replicas are ineligible for promotion, does lowering `failover-timeout` help produce a new primary?
19. Describe split-brain when an old primary still accepts writes in one partition while a replica is promoted in another.
20. What do `min-replicas-to-write` and `min-replicas-max-lag` help with, and do they create zero RPO?
21. Why do `WAIT` and `WAITAOF` not turn Sentinel into a distributed transaction?
22. `SENTINEL CKQUORUM mymaster` returns OK on one node; what else should you check?
23. Why check `down-after`/`failover-timeout` configs across **all** Sentinels?
24. A Sentinel has a read-only config file: what risks arise when topology changes?
25. With Spring Data Redis/Lettuce, what component lets clients locate the new master by logical name?
26. If a client times out after `INCR` right during failover, should it auto-retry? How do you design idempotency?
27. Why do Pub/Sub subscribers and Redis client tracking need separate recovery after failover?
28. A `+switch-master` completes fast, yet the Java API stays down for 45 seconds. Where should RTO be measured?
29. Name metrics distinguishing network jitter, missing quorum, lagging replicas, and client reconnect storms.
30. Design a lab test: stop the primary, measure SDOWN/ODOWN, leader election, promotion, and read/write readiness.
31. Compare two hypothetical configs: A with down-after 2s/failover-timeout 20s; B with down-after 15s/failover-timeout 180s. What latency/false-positive metrics must be measured to decide?
32. After failover, a Redis Streams worker re-receives an event already written to the DB before the crash. Does Sentinel guarantee exactly-once? What must be added?
33. Which alerts would you build to separate an isolated SDOWN from continuous role flapping?
34. Propose a runbook when CKQUORUM fails even though both Redis replicas are online.
35. For an ordering application requiring very small RPO and RTO under 30 seconds, explain Sentinel's limits and supplementary data-protection architecture.

**Key takeaway:** Redis Sentinel detects an unhealthy primary per **`down-after-milliseconds`**, forms **SDOWN/ODOWN** from observations and **quorum**, yet automatic failover still requires a **Sentinel majority** authorizing a leader. `failover-timeout` governs failover lifecycle and retry cadence, **not** an RTO promise; `parallel-syncs` limits concurrently reconfigured replicas, **not** votes or ACK counts. Preventing flapping requires consistent configs, Sentinels across independent failure domains, healthy replicas, TILT monitoring, and fixing underlying network/CPU/clock issues. After switching, the old primary is typically demoted to a replica; Java clients must discover the new primary, reconnect, and reconcile uncertain operations. **Sentinel increases availability, without guaranteeing zero data loss, strict consistency, or exactly-once semantics.**
