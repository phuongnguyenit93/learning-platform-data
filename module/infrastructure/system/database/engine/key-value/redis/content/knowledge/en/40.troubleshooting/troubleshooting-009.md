# Cluster Missing Slots, Loss of Majority, or Inter-Node Network Partitions

A Redis Cluster with enough running processes can still fail to serve data. Some slots may be unassigned; a node holding slots may be down; or primaries can no longer communicate with the required majority. Looking solely at running container counts or a single successful PING misses the conditions that govern availability.

This lesson builds a way to classify incidents, gather evidence from multiple nodes, and choose recovery paths based on topology and remaining data copies. The scope is Redis Open Source Cluster. With managed services, use the platform's operational and support mechanisms; do not assume every Redis Open Source admin command is exposed.

Node names, slot ranges, timestamps, and endpoints in examples are illustrative. The goal is understanding why a choice restores service or forfeits data recovery, rather than memorizing a command sequence to force Cluster green.

## 1. Three Conditions Commonly Lumped Together as "Missing Slots"

| Condition | Nature | First question |
|---|---|---|
| Unassigned slots | Topology lacks an owner for a slot range | Which node previously owned them, and where do metadata and data remain? |
| Owned slots whose owner cannot serve | Mapping exists, node failed or is unreachable | Is an eligible, reachable replica available to take over? |
| Loss of primary majority | Insufficient communication to sustain normal operation/elections | Which partition holds which primaries per known topology? |
| Only application cannot reach node | Cluster may still be healthy internally | Do client paths to advertised endpoints work? |
| Slots migrating in incomplete state | Source/target transitions or temporary multi-key errors | Is a reshard/migration active or interrupted? |

The first three rows can coexist. For example, losing an availability zone can break quorum while making both primary and replica of one shard unreachable.

A `CLUSTERDOWN` reply states the Cluster cannot serve requests under its current state. It does not isolate missing slots from network loss as the sole cause. See [CLUSTERDOWN error](https://redis.io/docs/latest/develop/reference/errors/common/clusterdown/).

Separate two outcomes:

- **Restoring routing:** slots have owners, and clients know where to connect and can reach them.
- **Restoring accurate data:** values, TTLs, and business effects still satisfy requirements.

Assigning a slot to an empty node can change the first outcome without restoring the second.

## 2. Quorum Is Counted by Primaries, Not Total Machines

### 2.1. Three Primaries and Three Replicas Example

Suppose the stable topology before the incident was:

~~~text
Primary A: slots 0–5460       Replica a
Primary B: slots 5461–10922   Replica b
Primary C: slots 10923–16383  Replica c
~~~

With three primaries serving slots in that topology, majority is two primaries. Three replicas do not add three extra primary votes in normal elections. Thus, "four out of six nodes alive" does not prove quorum remains.

In a simple model with N slot-serving primaries, the majority threshold is:

~~~text
majority = floor(N / 2) + 1
~~~

N follows the effective Cluster topology, not however many primaries a diagnostic machine happens to ping. Do not shrink the denominator during a network outage and conclude the remainder forms a majority.

Redis Cluster can survive certain failures while a primary majority persists and eligible replicas can replace unreachable primaries. That resilience does not mean surviving arbitrary network splits. See [Scale with Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/).

### 2.2. Scenarios Derived from the Model

| Failure | Remaining nodes seeing each other | What can happen |
|---|---|---|
| A stops, a reachable from B and C | B, C, and a have required links | a can be elected to replace A if eligible |
| Both A and a lost | B, C, b, c | Majority remains, yet no reachable copy exists for shard A |
| A and B lost, only C and replicas communicate | C, a, b, c | Many processes alive, yet lacks primary majority for normal elections |
| A and a on one side, B/C/b/c on the other | Two isolated groups | B/C side holds majority yet lacks A's replica on its side to recover shard A |
| Each primary isolated into its own group | Groups cannot communicate adequately | No group holds majority in a three-primary topology |

These are inferences in an illustrative topology before accounting for every setting or election detail. Replica eligibility, gossiped state, timeouts, new roles, and synced data must all be checked in practice.

A replica in the same failure domain as its primary protects against certain process crashes yet cannot survive losing the entire domain. Replica placement matters as much as replica count.

## 3. PFAIL, FAIL, and the Transition Window

Redis Cluster distinguishes local suspected failure PFAIL from confirmed FAIL propagated through inter-node reporting. State propagates over time; two nodes may not share the exact same view at a given instant.

A primary unable to reach a majority within the node-timeout mechanism stops accepting writes. Once failover occurs on the majority side, the old primary must converge to the new topology when connectivity returns. See the failure detection and availability sections in the [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).

Therefore, do not treat these observations as automatic contradictions:

~~~text
T0:       a client can still send writes to old primary
T0 + Δ1:  peer nodes begin marking suspected failure
T0 + Δ2:  minority side rejects writes
T0 + Δ3:  eligible replica on majority side is elected
T0 + Δ4:  clients refresh topology and switch connections
~~~

The Δ intervals are not fixed constants or SLAs. Network latency, load, detection timing, elections, sync, and client behavior all affect observed durations.

Lowering timeouts for "faster failover" can make the Cluster overly sensitive to congestion or brief pauses. Raising timeouts to "stop alerts" can lengthen outages. Adjust only after understanding latency distributions, RTO requirements, and incident causes; never use timeouts instead of fixing the network.

Read state-transition logs alongside deployment timelines, host restarts, network policies, and system resources. A node suffering CPU starvation or long pauses can look unreachable. Conversely, a Java client GC pause does not prove Redis nodes lost connectivity with each other.

## 4. Read CLUSTER INFO Without Equating Counters

Run read commands using an appropriately authorized diagnostic account:

~~~text
CLUSTER INFO
CLUSTER NODES
CLUSTER SHARDS
INFO replication
INFO persistence
~~~

CLUSTER SHARDS exists from Redis 7.0; older environments may need CLUSTER SLOTS. If a command is denied by ACL, record the observation limit rather than interpreting it as a quorum failure.

Key fields in CLUSTER INFO:

| Field | Meaning during classification |
|---|---|
| `cluster_state` | Whether the queried node deems the Cluster able to serve under current conditions |
| `cluster_slots_assigned` | Count of slots mapped to nodes |
| `cluster_slots_ok` | Count of slots mapped to nodes not marked FAIL/PFAIL |
| `cluster_slots_pfail` | Count of slots tied to nodes in suspected failure state |
| `cluster_slots_fail` | Count of slots tied to nodes in FAIL state |
| `cluster_known_nodes` | Total known nodes, including nodes that may not have finished joining |
| `cluster_size` | Number of primaries serving at least one slot |

CLUSTER INFO reflects the view of the queried node. `cluster_slots_assigned` equaling 16,384 does not prove slot owners are alive, hold quorum, or are reachable from applications. See [CLUSTER INFO](https://redis.io/docs/latest/commands/cluster-info/).

### Three Patterns to Practice Reading

~~~text
Pattern A:
cluster_slots_assigned < 16384
=> Unassigned slots exist in the queried view.

Pattern B:
cluster_slots_assigned = 16384
cluster_slots_fail > 0
=> Mappings exist, yet some slot owners are marked FAIL.

Pattern C:
cluster_state = fail
cluster_slots_assigned = 16384
=> Cannot conclude "nothing is missing";
   must inspect node health, quorum, and coverage policy.
~~~

Patterns guide reasoning and do not replace full output and logs. Specifically, never use `cluster_known_nodes` as the quorum denominator: it includes replicas and may include non-functional nodes.

When suspecting a partition, capture snapshots from at least all reachable sides. Record UTC timestamp, queried endpoint, and node ID. Outputs taken minutes apart may describe two different topologies.

## 5. Use Topology and Replication to Locate Remaining Copies

### 5.1. CLUSTER NODES: Who Knows Whom, Which Role, Which Slots?

Read node IDs, addresses, roles/flags, replica relationships, config epochs, link states, and slot lists. Special entries may show importing/migrating slots. The port after `@` in addresses is bus info, not the default port for GET/SET. See [CLUSTER NODES](https://redis.io/docs/latest/commands/cluster-nodes/).

Track by ID rather than hostname alone. A hostname/IP may point to a fresh container, while a differing node ID reveals the Cluster identity changed. Conversely, a node ID can stay identical across IP changes.

Example investigation table:

| Node ID | Pre-failure role | Slots | Related replica | Reachable from where? |
|---|---|---|---|---|
| id-A | Primary A | 0–5460 | id-a | Zone 1 network only |
| id-a | Replica A | Follows A | id-A | Zone 2 and reachable by app |
| id-B | Primary B | 5461–10922 | id-b | Zone 2 |
| id-C | Primary C | 10923–16383 | id-c | Zone 3 |

This table is an operational aid, not a substitute topology for Redis. After elections, update roles from fresh observations instead of calling `id-a` a replica just because of its old name.

### 5.2. CLUSTER SHARDS: Slot Ranges and Nodes per Shard

CLUSTER SHARDS returns slot ranges along with each shard's node list, roles, endpoints, ports, and health states. Use it to pinpoint affected shards and addresses clients are directed toward. See [CLUSTER SHARDS](https://redis.io/docs/latest/commands/cluster-shards/).

A snapshot showing a shard has both primary and replica does not prove network paths to both work from everywhere. Cross-check logs and tests from the right sources.

If a slot range vanishes from output, check pre-incident topology evidence in monitoring or operational backups. Never guess former owners from node names or evenly dividing numbers.

### 5.3. INFO replication: Are Copies Connected and What Data Do They Hold?

Read role, linked primary, replication link state, active syncs, and replication offsets in context of the right replication history. Never compare raw offsets across two independent shards to pick "the newest node in the Cluster".

INFO persistence shows data-loading states and RDB/AOF details. Fields and sections can vary by version; see [INFO](https://redis.io/docs/latest/commands/info/).

Redis uses asynchronous replication by default. A replica may lack writes acknowledged by its primary. An existing copy does not automatically guarantee zero RPO. See [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).

When choosing a recovery source, combine replication lineage, history IDs, comparable offsets, disconnect timestamps, persistence status, and business evidence. A single marker key only proves that marker survived, not all concurrent writes.

## 6. Inter-Node Partitions Differ from Client-to-Node Disconnects

There are at least three distinct path types to inspect:

~~~mermaid
flowchart LR
    APP[Java application] -->|Redis commands and TLS if enabled| A[Node A]
    APP -->|Redis commands and TLS if enabled| B[Node B]
    A <-->|Cluster bus| B
    R[Replica of A] -->|Replication over data endpoint| A
    A -->|Connections for migration when needed| B
~~~

### 6.1. Verification Matrix

| Source | Target | What to cross-check |
|---|---|---|
| Application | Every node endpoint client needs | DNS, TCP, TLS, AUTH, advertised addresses |
| Redis node | Cluster bus of peers needing contact | Routes, policies, bus port, Cluster TLS if enabled |
| Replica | Its primary | Port/TLS mode, replication auth, sync status |
| Migration source node | Target node | Command connection for data transfer and migration state |

The Cluster bus is a node-to-node protocol, not the port for application commands. The bus port typically defaults to command port plus 10,000, yet can be configured independently. Never deduce actual ports solely from defaults; inspect active config and output.

A `Test-NetConnection` from a laptop does not test the A-to-B flow on the node network. Conversely, nodes may converge completely while the application is blocked on one shard. These two cases involve different network owners and endpoints.

### 6.2. CLUSTER LINKS Helps Observe Peer Connections

Since Redis 7.0, CLUSTER LINKS lists TCP links to/from peers, including node ID, direction, creation timestamp, and send buffers. It helps detect links continuously recreating or buffers growing. See [CLUSTER LINKS](https://redis.io/docs/latest/commands/cluster-links/).

An existing link entry does not prove heartbeats flow cleanly; notably, creation time of an outbound link does not mean the connection finished establishing. Cross-check node states and logs on both ends.

If failures happen only one way or on a subset of hosts, check source-scoped policies, asymmetric routes, and IP changes. Never conclude "network is fine" from a single one-way TCP test from an admin box.

### 6.3. Changes Frequently Needing Review

- Firewall/security group/network policy rollouts blocking peer bus ports.
- Pods or VMs changing IPs while advertised endpoints still point to old addresses.
- NAT/port mapping mismatching advertised Cluster information.
- Certificates/CAs or inter-node TLS settings rolled out unevenly.
- Replication secrets diverging between primary and replica.
- Host resources or network limits causing repeated link drops.

These are hypotheses to test against exact timestamps and failing paths. Do not change everything at once or you lose the ability to tell which change resolved the issue.

## 7. Full Coverage and Reads-When-Down Do Not Replace Quorum

Two policies must be understood strictly by intent:

| Policy | What it may permit | What it does not create |
|---|---|---|
| `cluster-require-full-coverage = no` | Served portions may continue when part of keyspace is uncovered, if other conditions hold | New quorum, data copies for lost slots, or full business success |
| `cluster-allow-reads-when-down = yes` | May serve reads per slot ownership the node trusts while down | Normal writes, latest data, or converged topology |

Exact meanings and defaults must be verified against the active version. Descriptions above appear in the [official Redis 7.4 redis.conf](https://raw.githubusercontent.com/redis/redis/7.4/redis.conf).

If Redis caches data backed by another source of truth, partial serving can be a deliberate architectural choice. If Redis stores quota states, coordination locks, or exactly-once processing state, stale data or a missing shard can corrupt business logic.

Disabling full coverage is not a fix for losing majority. Even when some reads succeed via policy, describe it as a degraded mode with data caveats, never calling the Cluster fully recovered.

These policies should be decided and tested before incidents. During an incident, responders need to know current settings and which business outcomes remain acceptable.

## 8. Response Workflow: Preserve Recoverability Before Fixing Topology

### Step 1: Identify Business Impact

Determine whether Redis holds regenerable cache or data/state requiring preservation. Record failing features, command types, and shards/slots if identifiable.

For cache, fallbacks can shift heavy load onto databases. For coordination data, arbitrary fallbacks can permit duplicate side effects. Degraded modes must follow application contracts.

### Step 2: Halt Changes That Destroy Evidence

Pause resharding, rollouts, or self-healing automation capable of mutating topology during incident collection, per system procedures. Retain logs and state from all reachable nodes.

Do not mass-restart every node as a first troubleshooting step. If data resides only in memory or persistence lags, restarting can turn a communication failure into lost data copies. Nor should you delete Cluster metadata files to make a node "forget errors" before understanding its identity and slots.

### Step 3: Capture Multi-Side State

Collect:

~~~text
- UTC timestamp and check source
- Endpoint, node ID, role
- CLUSTER INFO
- CLUSTER NODES
- CLUSTER SHARDS or CLUSTER SLOTS per version
- CLUSTER LINKS if supported
- INFO replication, INFO persistence
- PFAIL/FAIL transition, election, sync, and TLS logs
- Deployment timeline, infra errors, and resource alerts
~~~

Use authorized accounts; omit passwords, private keys, or business payloads from shared records. Observations may still succeed even when some data commands fail, though support depends on node state and platform.

### Step 4: Diagram Before and After Topology

Mark slot-serving primaries, corresponding replicas, deployment domains, and connectivity paths. Highlight which side holds majority, which shards retain reachable copies, and which shards lack located data.

~~~text
Insufficient conclusion:
"4/6 nodes remain so the Cluster should work."

Verifiable conclusion:
"B/C still communicate, forming 2/3 primaries in pre-failure topology.
Replica a sits on the same side and holds A's data.
Must verify election conditions, logs, and post-failover roles."
~~~

### Step 5: Prefer Restoring Networks or Original Nodes When Appropriate

If copies and metadata remain intact, fixing networking/endpoints/secrets/TLS or bringing valid nodes back can let the Cluster converge without manual slot reassignment. Watch roles and epochs after links recover.

Do not assume the old primary must become primary again. If a new primary was elected, the old node must follow current topology. Pointing clients back to the old node merely because its data "looks fuller" creates divergent write histories requiring reconciliation.

### Step 6: If Data Recovery Is Needed, Pick Sources Intentionally

When both primary and all replicas of a shard are lost, no election can recreate lost bytes. Locate RDB/AOF files, backups, or authoritative business sources capable of reconstruction.

Restore into an isolated environment to check readability, keys, TTLs, and representative records. Backups of separate shards from different timestamps may not form a cross-shard consistent snapshot. Record the recovery point, potential loss window, and reconciliation plan.

Only then execute the plan to bring data and slot ownership into the target topology. Separate data recovery from making coverage counters look clean.

### Step 7: Verify and Ramp Traffic Under Control

Verify both topology and data before reopening full traffic. Watch replication catch-up, client errors, and reconnect/cache-miss load. If rolling back traffic gradually, pick observable scopes with rollback triggers per system runbook.

## 9. Topology-Mutation Tools Are Not Read-Only Checks

Distinguish observation from mutation clearly:

| Category | Examples | What to know |
|---|---|---|
| Observation | CLUSTER INFO/NODES/SHARDS/LINKS, INFO replication | Gathers evidence per permissions and version |
| Slot/topology change | ADDSLOTS/SETSLOT, MEET/FORGET, cluster fix tools | Alters who serves data and how nodes view peers |
| Role change | CLUSTER FAILOVER with respective modes | Carries differing conditions on old primary and quorum |
| Reset/rebuild | CLUSTER RESET, replacing metadata files, building new cluster | Can erase identity/topology and complicate recovery |

Do not run `redis-cli --cluster fix` as a harmless check. It is a repair tool; know what changes it will propose or execute, where slot data currently resides, and post-run verification criteria.

### FORCE vs. TAKEOVER

`CLUSTER FAILOVER` normally coordinates with the current primary. `FORCE` skips coordinating with the old primary yet still requires a primary majority to authorize. `TAKEOVER` bypasses that authorization too, belonging to special recovery paths once partitions are controlled and data consequences accepted.

Receiving OK upon requesting failover does not prove failover finished. Inspect roles and topology afterward. See [CLUSTER FAILOVER](https://redis.io/docs/latest/commands/cluster-failover/).

Never use TAKEOVER merely because "FORCE failed due to lost quorum" without deciding which data history wins and isolating the other side. When two sides both accepted writes, reconnecting the network does not mean Redis merges business side effects.

## 10. Acknowledged Writes Can Still Be Lost After Failover

A client receiving success from a primary may observe an ACK before replicas receive those changes. If that primary fails and a replica becomes primary, unpropagated writes may vanish from the served history.

This matters especially during partitions: one side may accept writes briefly before rejecting, while the other side elects a new primary. Do not interpret Cluster convergence to mean every write from every side survived.

`WAIT` can wait for a number of replicas to acknowledge prior writes on the same connection, yet does not turn Redis into a strongly consistent system or eliminate all data-loss risk. Check actual acknowledged replica counts and interactions with Cluster clients. See [WAIT](https://redis.io/docs/latest/commands/wait/).

For critical business flows, design reconciliation by ID and authoritative sources. For instance, quota deductions may require a durable ledger on an appropriately contracted system; a recovered Redis counter does not prove complete deduction history.

When reporting RPO, separate:

- Writes acknowledged to applications.
- Writes evidenced on surviving replicas or recovered persistence.
- Writes reconciled from the authoritative source.
- The undetermined portion.

Never declare "zero data loss" solely from `cluster_state:ok` or checking a handful of keys.

## 11. How Should Java Applications Behave During Incidents?

### 11.1. Classify Errors Instead of Infinite Retries

| Client-side symptom | Required behavior |
|---|---|
| Redirects during topology transitions | Let Cluster client handle within bounds, refresh topology |
| CLUSTERDOWN | Record dependency unavailable; bounded deadline retries if appropriate |
| Connect timeout to new node | Record target endpoint and distinguish from command timeout |
| Timeout after write may have been sent | Outcome uncertain; avoid assuming command did not run |
| Queue buildup or pool exhaustion | Bound queued load and protect application resources |

Raising command timeouts does not manufacture quorum. Creating a new client per request during Cluster outages also spikes connections and topology queries. Clients need clear lifecycles, properly modeled refresh, and per-endpoint/node telemetry where possible.

Retries require total time caps, attempt limits, and concurrency caps. When retrying side-effecting commands, idempotency contracts must match realistic failure scopes. A dedup key living solely in the shard that just lost data does not guarantee idempotency after disaster recovery.

### 11.2. Health Checks Must Reflect Serving Paths

PING to a seed can keep answering while operations on business slots are rejected or target nodes stay unreachable. Application readiness should reflect conditions needed for upcoming work at reasonable probe frequencies.

Process liveness and dependency readiness serve two distinct purposes. If every temporary Redis outage makes the platform restart all application instances, restarts can trigger reconnect storms without fixing Redis.

For cache, cap fallbacks to avoid overwhelming authoritative sources. For coordination locks, sessions, or message processing, decide explicitly which features pause or degrade when dependencies fail. Never apply a blanket "ignore Redis" strategy across all data classes.

### 11.3. Track by Slot/Shard and Time

Useful metrics include error rates by type, failing endpoints, reconnect/refresh duration, queued request count, and fallback rates. Avoid full keys as metric labels due to sensitivity and high cardinality.

Align on one timeline with node and network events. When error rates drop, verify whether the application truly recovered or merely saw reduced traffic, served fallbacks, or skipped a feature.

## 12. Three Incident Cases and How to Conclude

### Case A: Losing One Primary with Its Replica on the Quorum Side

A loses network connectivity. B/C stay connected; replica `a` sits on the B/C side. Track failure detection, election, and `a` becoming primary, followed by clients learning the new topology.

If this succeeds, reports must cite measured outage duration and verified data scope. Do not generalize that every single-zone loss yields the same outcome: replica placement decides eligibility.

### Case B: Majority Remains, Yet Both Primary and Replica of One Shard Are Lost

A and `a` share a domain and fail together. B/C keep quorum yet hold no reachable copy of A. With full coverage, inability to serve shard A can make the whole Cluster reject requests per policy.

Recovery requires bringing back a copy of A or restoring data from an appropriate source. Spinning up an empty node and assigning A's slot range only shifts ownership without proving A's data recovered.

### Case C: All Containers Running Yet Bus Port Blocked

After a policy rollout, command ports remain open to applications while bus communication between some nodes drops. Succeeding PINGs initially lead app teams to assume Redis is healthy, even as PFAIL/FAIL and CLUSTERDOWN surface.

Cross-check CLUSTER LINKS, CLUSTER NODES, and logs on both ends against the policy matrix. Fix the exact network rule, watch topology converge, then verify fixture keys across shards. Container status proves processes exist, not that Cluster operating conditions hold.

## 13. Recovery Verification Criteria

Only mark the incident resolved within verified scope when evidence covers these layers:

| Layer | Required evidence |
|---|---|
| Topology | Slot ranges mapped properly, primaries/replicas and node IDs consistent |
| Connectivity | Required peer/replication links stable |
| Client | Applications reach real endpoints and handle new topology |
| Data | Fixtures/business reconciliation, TTLs, and recovery points checked |
| Redundancy | Replicas synced or remaining protection gaps explicitly noted |
| Load | No unbounded queue, retry, or fallback growth |

The system may resume serving while still lacking full replica redundancy. Record that as degraded service recovery with remaining follow-up; do not conflate the two states.

A report template:

~~~text
Cause: new network policy blocked inter-zone bus traffic.
Impact: nodes lost contact; Cluster rejected partial traffic for measured window.
Change: corrected policy for designed node-to-node flows.
Verification: topology converged across inspected nodes;
              per-shard fixture reads/writes succeed from app network;
              replication stable.
Data: reconciled / pending reconciliation for writes in partition window.
Scope limits: specific tests and observation interval.
~~~

## 14. Practice and Self-Check Questions

In a well-planned lab, prepare fixture data, test timeboxes, and predefined recovery steps. Simulate individual failures independently to understand the evidence each produces:

1. Stop one primary while keeping its replica on the quorum side.
2. Make both primary and replica of one shard unreachable.
3. Block client paths to one shard while inter-node paths remain healthy.
4. Block a subset of inter-node bus paths, then compare with scenario 3.
5. Track application outcomes, node states, and timelines instead of container status alone.

You do not need to force TAKEOVER or wipe metadata to complete practice exercises. The goal is spotting which condition is missing and picking the right recovery path.

Answer yourself:

- Why are four live nodes in a three-primary/three-replica Cluster insufficient to conclude quorum remains?
- Does `cluster_slots_assigned` equaling 16,384 rule out lost serving slots or lost majority?
- How do you distinguish applications failing to reach nodes from nodes failing to reach each other?
- Why does disabling full coverage not recreate data of a lost shard?
- How do FORCE and TAKEOVER differ in authorization requirements?
- After a partition, why not force clients back to the old primary merely because it still holds data?
- What evidence is required before stating "zero data loss"?
- How does service-recovery RTO differ from full-redundancy recovery time?

A healthy serving Cluster simultaneously requires valid topology, necessary connectivity, data copies, and clients following right paths. When any condition breaks, recovery must fix that condition while preserving the ability to account for data post-incident.