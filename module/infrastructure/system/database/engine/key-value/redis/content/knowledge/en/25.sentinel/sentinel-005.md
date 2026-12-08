# Replica Selection and the Failover Process in Redis Sentinel

In a Redis system using the **primary–replica** model, the primary receives writes and asynchronously replicates data to replicas. When the primary becomes unreachable, who determines that it truly failed? Which replica is selected to become the new primary? How must a Java client writing to the old primary reconnect? And if Redis replicas are at different sync progress, how can choosing the wrong one lose writes already acknowledged by the old primary?

**Redis Sentinel** provides a **high availability** orchestration layer for Redis instances **not using Redis Cluster sharding**. Sentinel monitors the primary and replicas, jointly evaluates failures, elects a Sentinel to coordinate failover, selects an eligible replica, promotes that replica to the new primary, and reconfigures the remaining replicas. Sentinel also provides a discovery service for the current primary address to clients.

The focus of this lesson is two frequently misunderstood stages:

1. **Replica selection:** it is not simply "whichever replica has the largest offset." Sentinel must filter out ineligible replicas, then evaluate **`replica-priority`**, replication progress, and tie-breaking criteria.
2. **Failover process:** it is not merely renaming two Redis instances. It involves failure detection, objective confirmation via quorum, electing a leader with sufficient votes, promoting the replica, switching other replicas to the new primary, publishing configuration, and helping clients rediscover the right endpoint.

This lesson sits in the **Sentinel** chapter of the Redis module, connecting to data replication, replication backlog/PSYNC, persistence, Redis Cluster, Java client design, and performance diagnostics. Practical examples use an isolated lab; **never intentionally stop a production primary** to test failover.

> **Important limitation:** Sentinel improves availability, yet **does not turn asynchronous Redis replication into strongly consistent synchronous replication**, does not guarantee RPO = 0, does not create backups, and does not provide sharding. An old primary may continue accepting writes across a network partition; upon converging to the new topology, writes existing only on the old branch can be lost.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the roles of **Redis primary**, **Redis replica**, and **Sentinel process**.
2. Explain **SDOWN**, **ODOWN**, `down-after-milliseconds`, **quorum**, majority, and why sufficient quorum does not guarantee failover succeeds.
3. Describe **leader election** and how a Sentinel receives authority to coordinate a failover round.
4. State the conditions that disqualify a replica from promotion, including connection status and `replica-priority 0`.
5. Explain the selection order by **replica priority**, **replication offset**, and then **run ID** when earlier criteria tie.
6. Walk through selecting a replica, `REPLICAOF NO ONE`, awaiting promotion, reconfiguring other replicas, and updating master configuration.
7. Use `SENTINEL master`, `SENTINEL replicas`, `SENTINEL sentinels`, `SENTINEL CKQUORUM`, `SENTINEL get-master-addr-by-name`, and `INFO replication` for diagnostics.
8. Design Java Lettuce/Jedis connections supporting Sentinel discovery instead of hardcoding the primary IP.
9. Distinguish automatic failover from planned switchover, Redis Cluster failover, and post-incident data recovery.
10. Practice a lab with 1 primary + 2 replicas + 3 Sentinels, observe role changes, and verify data.
11. Recognize risks of **split-brain, stale reads, lost writes, repeated failovers, and duplicate client retries**.
12. Build configuration, security, metric, and HA acceptance testing checklists.

## 2. How Does Sentinel Manage Redis?

An example deployment:

```mermaid
flowchart TB
    Java["Java services / Sentinel-aware client"] -->|"Discover primary"| S1["Sentinel S1"]
    Java --> S2["Sentinel S2"]
    Java --> S3["Sentinel S3"]
    S1 --- S2
    S2 --- S3
    S1 --- S3
    Java -->|"Write data"| P["Redis primary A"]
    P -->|"Async replication"| R1["Redis replica B"]
    P -->|"Async replication"| R2["Redis replica C"]
    S1 -.-> P
    S2 -.-> P
    S3 -.-> P
    S1 -.-> R1
    S2 -.-> R2
```

In this topology:

- **Redis primary A:** currently accepts writes and emits the replication stream.
- **Redis replica B/C:** asynchronously receives data from the primary and can be selected for promotion.
- **Sentinel S1/S2/S3:** Redis processes running in **Sentinel mode**; each Sentinel monitors state, exchanges judgments, and participates in voting.
- **Sentinel-aware client:** queries Sentinel for the current primary, connects to the right Redis endpoint, and handles topology updates when the primary changes.

**The Sentinel process does not replace Redis data nodes.** It manages topology and detects failures; commands like `GET`, `SET`, `HSET` are still sent to Redis data instances, not through Sentinel as a data proxy.

### 2.1. Sentinel differs from Redis Cluster

| Criterion | Redis Sentinel | Redis Cluster |
| --- | --- | --- |
| Keyspace organization | One logical primary dataset with replicas | Keyspace split into hash slots |
| Primary goal | Monitor and fail over unsharded primary–replica | Sharding + replication/failover per slot |
| Primary discovery | `SENTINEL get-master-addr-by-name` | Client uses Cluster topology/slot mapping |
| Writable primaries | Typically one primary per master name | Multiple primaries, each owning a set of slots |
| Multi-key constraints | Per standalone Redis configuration | Same hash slot for many multi-key commands |
| Absolute protection against data loss? | No | No |
| Can Sentinel replace Cluster failover? | Should not be treated as a Cluster substitute | Cluster manages failover via its own protocol |

If an application only needs HA for an unsharded dataset, Sentinel fits well. If keyspace distribution across shards is needed, design for Redis Cluster and use a Cluster-aware client.

## 3. Core Terminology: SDOWN, ODOWN, Quorum, and Majority

Redis Sentinel must not promote a replica just because one Sentinel loses network connectivity to the primary. Multiple procedures require coordination among Sentinels.

### 3.1. SDOWN — Subjectively Down

An individual Sentinel marks an instance **SDOWN** when it fails to receive a valid monitoring response within the configured `down-after-milliseconds` window.

Example:

```ini
sentinel down-after-milliseconds mymaster 5000
```

A value of 5000 ms sets the threshold for one Sentinel to **independently judge** that the primary has been unresponsive long enough. This is not a timer promising "after exactly 5 seconds the system will have a new primary."

Real-world factors also include:

- Ongoing PING/hello probes and network connections.
- Whether Sentinel itself is overloaded/hung/experiencing scheduler delays.
- Whether the primary still answers elsewhere even though this Sentinel cannot reach it.
- Time for confirmation between Sentinels, leader election, and configuration propagation.

**SDOWN is one Sentinel's local observation, not proof that all clients have lost connectivity to the primary.**

### 3.2. ODOWN — Objectively Down

For a monitored primary, a Sentinel contacts peer Sentinels to determine whether enough opinions agree on **ODOWN**.

The `quorum` parameter is declared in `sentinel monitor`:

```ini
sentinel monitor mymaster 10.20.0.10 6379 2
```

The `2` means reaching a **quorum of two Sentinels** agreeing the primary has a problem under the ODOWN mechanism. It is not the replica count, Redis data-node count, or always sufficient votes for leader election.

### 3.3. Majority — Sentinel majority for failover authority

For a Sentinel to become **leader of a failover round**, it needs votes under the election mechanism, including a **majority of known Sentinels for that master**.

With **3 Sentinels**, majority is **2**. With **5 Sentinels**, majority is **3**. If only one Sentinel stays active in a group of three, it can mark SDOWN itself but normally **cannot complete an authorized failover**.

**Quorum and majority solve two different problems:**

- **Quorum:** confirms the ODOWN condition.
- **Majority:** grants authority to coordinate failover, limiting simultaneous competing leaders.

In practice, a failover round must satisfy all required conditions; reaching ODOWN does not guarantee a new primary if votes are insufficient or no replica qualifies.

## 4. Choosing Quorum and Sentinel Count

A common design places **3 Sentinels in 3 failure domains** watching the primary, with quorum 2.

| Known Sentinels | Example quorum | Majority needed for election | Case to remember |
| ---: | ---: | ---: | --- |
| 1 | 1 | 1 | Cannot survive a single Sentinel fault or lost observation path |
| 2 | 2 | 2 | Losing one Sentinel can block failover |
| 3 | 2 | 2 | Losing one Sentinel still allows failover |
| 5 | 3 | 3 | Can tolerate losing multiple Sentinels, higher management cost |

These setups illustrate common choices, not a sizing formula for every cluster.

### 4.1. Do not place all Sentinels in the same failure domain

Running three Sentinels on one VM gives a "count of 3" yet **zero independence if the VM dies**. Similarly, three containers on the same physical machine do not create three independent failure domains.

Production should distribute across VMs/hosts/zones matching HA strategy, with networking stable enough for Sentinels to probe each other and reach data nodes.

### 4.2. Low quorum does not replace majority

For instance, with 5 Sentinels and quorum 2, two Sentinels can reach ODOWN, but authorizing failover must still satisfy the majority of known Sentinels. Do not infer "with quorum 2, losing 3 Sentinels still allows promotion."

### 4.3. Choosing timeouts balances sensitivity and network noise

`down-after-milliseconds` too short makes Sentinel sensitive to network hiccups or CPU pauses; too long increases RTO. `failover-timeout` does not mean "after exactly N milliseconds the whole system has recovered," as it governs internal state/retry phases and failover pacing.

Validate thresholds against **real networking, node counts, reconnect times, and latencies**, rather than copying small lab numbers into production.

## 5. From SDOWN to ODOWN: Failure Detection Steps

Example when primary A stops responding:

```mermaid
sequenceDiagram
    participant A as Primary A
    participant S1 as Sentinel S1
    participant S2 as Sentinel S2
    participant S3 as Sentinel S3
    A--xS1: Unresponsive long enough
    S1->>S1: Mark SDOWN
    S1->>S2: Query primary A assessment
    S1->>S3: Query primary A assessment
    S2-->>S1: Agree primary has fault
    S3-->>S1: Own observation view
    S1->>S1: Quorum met => ODOWN
    Note over S1,S3: Next: leader election + replica selection
```

Distinguish two types of connectivity loss:

1. **Primary truly failed or stopped:** multiple Sentinels cannot reach it; ODOWN and failover can proceed if conditions are met.
2. **A single Sentinel lost connectivity:** that Sentinel may see SDOWN while a majority still sees the primary healthy; promotion should not start unconditionally.

Both detection and election operate over the network. No mechanism can always perfectly separate "node dead" from "node alive but unreachable" in every network partition.

## 6. Failover Leader Election Among Sentinels

After judging the primary ODOWN, Sentinels participate in **electing one Sentinel to coordinate the failover round**.

### 6.1. Epoch and votes

Redis Sentinel uses a **configuration epoch** to identify configuration generations/voting rounds. Each Sentinel supports only one eligible candidate per epoch per algorithm rules, preventing two leaders from validating conflicting configurations.

Conceptual workflow:

1. A Sentinel sees conditions met to initiate failover.
2. It requests votes in an epoch.
3. Other Sentinels evaluate the request and voting rules.
4. Only upon winning enough votes (notably **majority**) does a Sentinel gain authority to proceed with failover.
5. If votes fall short, failover does not proceed immediately; the system can retry per scheduling/retry mechanics.

**The elected leader is a Sentinel process, not a Redis replica.** Only after the leader is determined does it select a Redis replica to promote.

### 6.2. Why is a separate election required?

Suppose two Sentinels on opposite sides of a network partition both see the old primary down. If both could independently choose and promote replicas, the system could easily end up with **two primaries**. Majority election mitigates that risk within known Sentinels and valid quorum.

Still, election **does not hard-lock the old primary**: if the old primary still accepts client writes on an isolated network branch, writes can continue before it receives the new configuration. This must be addressed via read/write routing, guardrails, and application-level reconciliation.

## 7. Which Replica Is Eligible to Become the New Primary?

After a Sentinel is elected leader, it must select an eligible replica. The first step is not sorting by priority: it must **filter out replicas that should not or cannot be promoted**.

A replica can be disqualified or unsuitable if:

- The instance is unresponsive or considered down by Sentinel.
- Sentinel lacks sufficiently recent replica info or cannot confirm required state.
- The replica has been disconnected from the primary too long relative to freshness policies/limits enforced by Sentinel.
- The replica is in an untrusted replication state or fails to report valid info.
- **`replica-priority 0`**: the replica is configured **not to be selected for promotion**.

Exact selection also checks several internal fields and timestamps. Do not assume a replica "simply running a process" is guaranteed eligible for promotion.

### 7.1. Role of `replica-priority`

In the Redis replica config file:

```ini
replica-priority 100
```

Some versions/configs/logs still use the historical term `slave-priority`. Meaning of priority:

- **0:** never selected to become primary in Sentinel failover.
- **Smaller positive number:** preferred among eligible replicas.
- **Larger positive number:** lower priority.

For example, replica B priority 50 and C priority 100 means B **has precedence over** C if both are valid, even if C has a slightly higher offset.

**Do not confuse** this priority with `replica-announce-ip`, `replica-read-only`, `replica-priority` in Redis Cluster election, or `min-replicas-to-write` on the primary.

### 7.2. Replica with priority 0 still replicates data normally

`replica-priority 0` **does not disable replication**. The replica continues receiving data and can serve reads per policy, but is excluded from promotion candidates managed by Sentinel.

Suitable use case: a remote replica with high latency or dedicated to reporting/backup workflows that you do not want promoted when better replicas exist. However, if **all replicas have priority 0**, Sentinel may have no failover candidate left.

## 8. Selection Precedence: Priority, Offset, Run ID

After filtering out unsuitable replicas, Sentinel applies ranking criteria. A core order used by Redis Sentinel is:

1. **Lowest non-zero `replica-priority`** is preferred.
2. If priorities tie, **higher replication offset** is preferred—indicating more of the replication stream received within the same history.
3. If still tied, **run ID** in lexicographical order can serve as a deterministic tie-breaker.

```text
Replica eligibility filter
        |
        v
Lower priority (but > 0)
        |
        v  if priority ties
Higher offset
        |
        v  if both tie
Run ID tie-breaker
        |
        v
Promotion candidate
```

This is a **selection principle**, not a guarantee API for every edge case. A replica with a very high offset can still be disqualified if connection state fails checks.

### 8.1. Three-replica example

Suppose the primary fails and Sentinel sees:

| Replica | `replica-priority` | Applied offset | Status | Eligible for selection? |
| --- | ---: | ---: | --- | --- |
| B | 100 | 980,000 | Eligible | Yes |
| C | 50 | 965,000 | Eligible | **Highest precedence** by priority |
| D | 0 | 990,000 | Eligible but priority 0 | **No** |

**Conclusion:** C is preferred even though B has a higher offset and D has the highest offset. This can lose more data on failover if C lags behind B. Therefore, priority config must be chosen **together with RPO requirements**, not only by geographic location or CPU capacity.

If C becomes ineligible due to prolonged disconnection, B can become the best candidate. If B and C share equal priority, a higher offset normally decides.

### 8.2. Why is offset not the sole metric?

Offset reflects progress in the **replication stream**, not node health, free capacity, network capability toward clients, or suitability of failure domain. A node that is fresher in data yet has been disconnected long or set to priority 0 should still not be chosen.

Conversely, choosing a lower priority number regardless of offset can increase RPO. Balancing **least data loss** against **a new primary with good placement/capacity** is an architectural decision requiring testing.

### 8.3. Run ID is not a business preference

Run ID resolves ties when higher-precedence criteria match. Never design precedence around container renaming, hostnames, or predicting a "nicer" run ID.

## 9. Failover State Machine: From Leader to New Primary

After election and selection, the Sentinel leader coordinates the role-switch steps.

```mermaid
flowchart TD
    Failure["Primary A ODOWN"] --> Elect["Elect Sentinel leader<br/>with majority votes"]
    Elect --> Select["Select eligible replica B"]
    Select --> Promote["Instruct B: REPLICAOF NO ONE"]
    Promote --> Wait["Wait for B to report role=master"]
    Wait --> Reconf["Instruct C/D to follow B"]
    Reconf --> Publish["Update config epoch<br/>and publish switch-master"]
    Publish --> Clients["Clients rediscover primary B"]
    Publish --> Old["A returns<br/>configured to follow B"]
```

### 9.1. Select replica and send promotion request

The leader chooses the candidate and instructs it to stop replicating from the old primary, essentially corresponding to:

```redis
REPLICAOF NO ONE
```

This command is sent **to the selected Redis replica**, not a command Java applications should issue themselves to "elect a primary." Sentinel coordinates these steps, and **you should not manually intervene** in a running Sentinel system unless following a specific operational procedure.

### 9.2. Wait for the replica to become primary

The leader monitors the candidate's role until it becomes the new primary per the mechanism. Sending the promotion command and immediately assuming all clients can write skips essential observation and error-handling steps.

### 9.3. Reconfigure other replicas

Remaining replicas are instructed to follow the new primary, corresponding to:

```redis
REPLICAOF <new-primary-ip> <new-primary-port>
```

This may perform a partial resync or full sync depending on matching replication ID, offset, and backlog.

The `sentinel parallel-syncs` setting limits how many replicas are **reconfigured simultaneously** during Sentinel's failover phase:

```ini
sentinel parallel-syncs mymaster 1
```

A value of 1 limits concurrent pressure; increasing it can shorten total topology reconfiguration time while increasing replication load on the new primary.

### 9.4. Old primary returns

When A (the old primary) comes back online, Sentinel does not automatically make A primary again. It can be reconfigured as a **replica of the new primary B**, converging to the agreed topology.

**Data risk:** A may carry writes that B never received. When A is configured to follow B, A's divergent history may be overwritten during resync. Do not expect Redis to merge data between two primaries.

### 9.5. Clients receive the new configuration

Sentinel can publish events such as `+switch-master`, and Sentinel-aware clients can query the current primary address:

```bash
redis-cli -p 26379 SENTINEL get-master-addr-by-name mymaster
```

This is how **data endpoints** are discovered after failover. Never hardcode Redis A as the permanent primary.

## 10. Example Failover Timeline and Uncertainty Windows

An illustrative timeline (not an SLA):

```text
T0        Primary A disconnects
T0 + ?    S1 sees SDOWN after down-after-milliseconds
T0 + ?    Quorum confirms ODOWN
T0 + ?    A Sentinel wins election with majority
T0 + ?    Leader selects replica B
T0 + ?    B receives REPLICAOF NO ONE, becomes primary
T0 + ?    C and other replicas configured to follow B
T0 + ?    Client discovery updates endpoint B
T0 + ?    A returns and follows B
```

**Do not simply add `down-after-milliseconds + failover-timeout` to calculate exact RTO.** Waiting intervals also depend on heartbeats, networking, election, promotion, replica catch-up, client retries, and administrative limits.

### 10.1. Two views of RTO

- **Redis-side recovery:** a new primary exists accepting commands and topology has converged.
- **Application-side recovery:** Java clients updated endpoints, pools are clean, safe retries ran, HTTP endpoints work, and new requests succeed.

These two milestones can be separated in time. Seeing `+switch-master` in logs alone does not prove users are being served again.

### 10.2. Moments when transient errors can occur

- Clients still connect to A while A is unreachable.
- Clients connect to B too early before B finishes promotion.
- A replica has not yet switched config, so a replica-read API gets stale data.
- The address advertised by Sentinel is unreachable from app networks due to NAT/DNS.
- Retrying `INCR` or inventory deduction after a timeout duplicates side effects.
- Prolonged network partition causes two branches of data to diverge.

Design bounded retries, idempotency, and end-to-end metrics.

## 11. How Does Sentinel Discover and Report State?

The typical Sentinel port is **26379**, distinct from the default Redis data port 6379.

### 11.1. Discover the current primary

```bash
redis-cli -h sentinel-host -p 26379 \
  SENTINEL get-master-addr-by-name mymaster
```

The output typically contains the address and port of the current Redis primary known to Sentinel. This is not a guarantee the endpoint will remain available indefinitely: topology can change right after the client receives the reply.

### 11.2. Querying master, replicas, and Sentinels

```bash
redis-cli -h sentinel-host -p 26379 SENTINEL master mymaster
redis-cli -h sentinel-host -p 26379 SENTINEL replicas mymaster
redis-cli -h sentinel-host -p 26379 SENTINEL sentinels mymaster
redis-cli -h sentinel-host -p 26379 SENTINEL CKQUORUM mymaster
```

- `SENTINEL master` shows what Sentinel currently thinks about the monitored primary.
- `SENTINEL replicas` shows replicas discovered by Sentinel, including status and priority/offset fields depending on version.
- `SENTINEL sentinels` shows peer Sentinels known to this node.
- `SENTINEL CKQUORUM` helps verify whether quorum/majority conditions for failover are currently met.

**Do not conclude the whole cluster is healthy from just one Sentinel** if the network is split. Query multiple Sentinels independently and cross-check `INFO replication` on Redis data nodes.

### 11.3. Common log events

| Sentinel event | General meaning |
| --- | --- |
| `+sdown` | One Sentinel marked subjective down |
| `-sdown` | Cleared subjective down state |
| `+odown` | Objective down condition met for primary |
| `+try-failover` | Attempting to initiate failover |
| `+elected-leader` | Sentinel elected as coordinator |
| `+selected-slave` | Replica selected for promotion |
| `+promoted-slave` | Replica observed as promoted |
| `+switch-master` | Switched master configuration to new primary |
| `+slave-reconf-*` | Replica reconfiguration steps |
| `-odown` | Ended objective down state |

Wording, detail level, and log timing can vary by version. A missing event does not by itself prove failover failed; inspect actual state rather than just grepping a single line.

## 12. Configuration Parameters Affecting Selection and Failover

Sentinel configuration example:

```ini
port 26379

sentinel monitor mymaster 10.20.0.10 6379 2
sentinel down-after-milliseconds mymaster 5000
sentinel failover-timeout mymaster 60000
sentinel parallel-syncs mymaster 1
```

Replica configuration example:

```ini
replicaof 10.20.0.10 6379
replica-priority 100
replica-read-only yes
```

| Parameter | Role | Common mistake |
| --- | --- | --- |
| `sentinel monitor ... quorum` | Defines logical primary and ODOWN threshold | Treating quorum as number of Redis replicas |
| `down-after-milliseconds` | Local SDOWN threshold | Treating as guaranteed failover duration |
| `failover-timeout` | Governs timeouts/scheduling of failover steps | Treating as maximum total RTO |
| `parallel-syncs` | Limits simultaneously reconfigured replicas | Setting too high when new primary is weak |
| `replica-priority` | Promotion preference; 0 disqualifies candidate | Thinking larger numbers have higher priority |
| `replicaof` | Configures replication relationship | Declaring an address unreachable in real environment |
| `replica-read-only` | Write-rejection policy on replica | Mistaking for leader consensus |
| `min-replicas-to-write` | Primary guardrail based on recent replicas | Mistaking for synchronous quorum commit |

### 12.1. Sentinel needs to rewrite its own configuration

Redis Sentinel maintains metadata, known Sentinels, and config generations; it can **rewrite the Sentinel config file** when state changes. Therefore the Sentinel config file must be in a location with proper write permissions; never mount a Sentinel-managed file read-only.

In containers/Kubernetes, plan for config writability, advertised DNS/IPs, appropriate persistence for Sentinel state, and restarts. A container with a locked config path can encounter runtime errors even if it starts initially.

### 12.2. NAT, Docker, and Kubernetes addresses

Sentinel uses addresses announced by instances and needed by clients. NAT, port mappings, and private container IPs can cause:

- Sentinel sees Redis via an internal IP, but Java clients outside containers cannot reach it.
- Replicas advertise a wrong address, causing Sentinel to track the wrong endpoint.
- Sentinels fail to fully discover peers due to unsuitable announce addresses.

Options such as `replica-announce-ip`, `replica-announce-port`, and Sentinel announce settings can help, yet require evaluating the **real topology**. The lab below puts all nodes on the same Docker network and operates via `docker exec` so host port mappings are not confused with service-discovery addresses.

## 13. Docker Lab: One Primary, Two Replicas, Three Sentinels

This lab uses Docker CLI and a compatible Redis image (e.g., `redis:7.4`). The goal is **observation and learning**, not a production template with auth/TLS, failure-domain separation, persistence, or durable storage.

**Prerequisites:** Docker available; any mapped host ports must be free. Commands below do not publish Redis to the Internet; all containers communicate over a dedicated Docker network. Do not run if containers with the same names already exist.

### Step 1. Create the network

```bash
docker network create redis-sentinel-lab
```

### Step 2. Start the Redis primary

```bash
docker run -d --name redis-primary-ha \
  --network redis-sentinel-lab \
  redis:7.4 redis-server --save "" --appendonly no
```

### Step 3. Create two Redis replicas

```bash
docker run -d --name redis-replica-b \
  --network redis-sentinel-lab \
  redis:7.4 redis-server \
  --replicaof redis-primary-ha 6379 \
  --replica-priority 100 \
  --save "" --appendonly no

docker run -d --name redis-replica-c \
  --network redis-sentinel-lab \
  redis:7.4 redis-server \
  --replicaof redis-primary-ha 6379 \
  --replica-priority 100 \
  --save "" --appendonly no
```

Both replicas replicate asynchronously from the primary by default. Because persistence is disabled in the lab, data may be lost if containers are deleted/recreated.

### Step 4. Create three Sentinels with writable configs

Each Sentinel process listens on port 26379 in its own container. Commands create config files **inside the lab containers**, without touching repository files:

```bash
docker run -d --name redis-sentinel-s1 \
  --network redis-sentinel-lab redis:7.4 sh -c \
  'printf "port 26379\nsentinel resolve-hostnames yes\nsentinel monitor mymaster redis-primary-ha 6379 2\nsentinel down-after-milliseconds mymaster 5000\nsentinel failover-timeout mymaster 60000\nsentinel parallel-syncs mymaster 1\n" > /tmp/sentinel.conf; exec redis-server /tmp/sentinel.conf --sentinel'

docker run -d --name redis-sentinel-s2 \
  --network redis-sentinel-lab redis:7.4 sh -c \
  'printf "port 26379\nsentinel resolve-hostnames yes\nsentinel monitor mymaster redis-primary-ha 6379 2\nsentinel down-after-milliseconds mymaster 5000\nsentinel failover-timeout mymaster 60000\nsentinel parallel-syncs mymaster 1\n" > /tmp/sentinel.conf; exec redis-server /tmp/sentinel.conf --sentinel'

docker run -d --name redis-sentinel-s3 \
  --network redis-sentinel-lab redis:7.4 sh -c \
  'printf "port 26379\nsentinel resolve-hostnames yes\nsentinel monitor mymaster redis-primary-ha 6379 2\nsentinel down-after-milliseconds mymaster 5000\nsentinel failover-timeout mymaster 60000\nsentinel parallel-syncs mymaster 1\n" > /tmp/sentinel.conf; exec redis-server /tmp/sentinel.conf --sentinel'
```

**Practice notes:**

- Sentinel can rewrite `/tmp/sentinel.conf` after discovering topology; once the container is removed, that metadata is non-persistent.
- Docker hostname `redis-primary-ha` resolves within the same network; all three configs enable `sentinel resolve-hostnames yes` so Redis Sentinel 7.4 accepts hostnames. For older versions or other topologies, verify hostname support and advertised IP addresses.
- If NAT/port mapping occurs or Sentinel advertises a wrong IP, Sentinels may fail to see all peers. Do not jump to blaming failover logic before checking discovery.
- Three containers on the same Docker host **do not represent three real failure domains**.
- Never use `docker stop` on a production primary.

### Step 5. Verify Sentinel discovery

```bash
docker exec redis-sentinel-s1 redis-cli -p 26379 \
  SENTINEL get-master-addr-by-name mymaster

docker exec redis-sentinel-s1 redis-cli -p 26379 \
  SENTINEL CKQUORUM mymaster

docker exec redis-sentinel-s1 redis-cli -p 26379 \
  SENTINEL replicas mymaster

docker exec redis-primary-ha redis-cli INFO replication
docker exec redis-replica-b redis-cli INFO replication
docker exec redis-replica-c redis-cli INFO replication
```

Expected once topology stabilizes:

- Sentinel identifies the primary and replicas.
- `CKQUORUM` reports sufficient conditions if all three Sentinels discovered and communicate properly.
- The primary sees two connected replicas.
- Replicas B/C show `master_link_status:up`.

If `CKQUORUM` fails, **do not force a failover**; inspect Sentinel logs, hostnames, and advertised addresses.

## 14. Lab: Observe Replica Selection and Perform Controlled Failover

### 14.1. Prepare data and observe progress

```bash
docker exec redis-primary-ha redis-cli SET demo:sentinel:order:1001 pending
docker exec redis-primary-ha redis-cli HSET demo:sentinel:customer:42 name Linh tier gold

docker exec redis-replica-b redis-cli INFO replication
docker exec redis-replica-c redis-cli INFO replication

docker exec redis-replica-b redis-cli GET demo:sentinel:order:1001
docker exec redis-replica-c redis-cli GET demo:sentinel:order:1001
```

Verify B and C have caught up appropriately before simulating failure. Because replication is asynchronous, the first GET may miss if run too close to the primary write.

### 14.2. Adjust priority to observe selection (optional)

In your isolated lab, you can give C higher priority (lower number) than B:

```bash
docker exec redis-replica-b redis-cli CONFIG SET replica-priority 100
docker exec redis-replica-c redis-cli CONFIG SET replica-priority 50
```

Verify:

```bash
docker exec redis-replica-b redis-cli CONFIG GET replica-priority
docker exec redis-replica-c redis-cli CONFIG GET replica-priority

docker exec redis-sentinel-s1 redis-cli -p 26379 \
  SENTINEL replicas mymaster
```

**Reasonable expectation:** If B and C are both eligible and Sentinel metadata has refreshed, **C with priority 50** has precedence. This is not an absolute guarantee because eligibility, reporting lag, and live state determine the initial filter.

### 14.3. Stop the primary in the lab

```bash
docker stop redis-primary-ha
```

Then inspect Sentinel logs and status:

```bash
docker logs --tail 100 redis-sentinel-s1
docker logs --tail 100 redis-sentinel-s2
docker logs --tail 100 redis-sentinel-s3

docker exec redis-sentinel-s1 redis-cli -p 26379 \
  SENTINEL get-master-addr-by-name mymaster

docker exec redis-replica-b redis-cli INFO replication
docker exec redis-replica-c redis-cli INFO replication
```

Observations:

1. One or more Sentinels mark `+sdown`.
2. When quorum is reached, Sentinels may log `+odown`.
3. One Sentinel is elected leader.
4. An eligible replica is chosen and promoted.
5. Sentinels update the new primary address.
6. The remaining replica follows the new primary.

Do not expect every log line to appear instantaneously, in identical order across three independent logs, or on the exact same Sentinel.

### 14.4. Write to the new primary

After identifying **which container now has role=master** between B/C:

```text
If B is the new primary:
  docker exec redis-replica-b redis-cli SET demo:sentinel:order:1001 shipped

If C is the new primary:
  docker exec redis-replica-c redis-cli SET demo:sentinel:order:1001 shipped
```

In the CLI, run **only the matching command** after verifying roles. The snippets above are illustrative, not a shell script running both branches automatically.

Read from the remaining replica and compare `INFO replication` to observe catch-up. Reading too early may show stale data.

### 14.5. Restart the old primary and verify convergence

```bash
docker start redis-primary-ha
docker exec redis-primary-ha redis-cli INFO replication

docker exec redis-sentinel-s1 redis-cli -p 26379 \
  SENTINEL get-master-addr-by-name mymaster
```

**Expectation:** Sentinel can reconfigure A to follow the new primary, making A a replica. If A held data that B/C did not receive before failover, **do not assume Redis will auto-merge data**.

### 14.6. Clean up lab resources

Only when certain these are your own lab containers/network:

```bash
docker rm -f redis-sentinel-s1 redis-sentinel-s2 redis-sentinel-s3
docker rm -f redis-primary-ha redis-replica-b redis-replica-c
docker network rm redis-sentinel-lab
```

Never run commands deleting all Docker resources or `FLUSHALL` in shared environments.

## 15. How to Verify Which Replica the Leader Chose and Why

The lab should not stop at "there is a new primary." Collect data to explain the **selection decision**.

### 15.1. Before failover

Record for each replica:

```text
replica-priority
replica link status
replication offset
last I/O / down time
SDOWN flags per Sentinel
run ID
```

Operational reference commands:

```bash
docker exec redis-sentinel-s1 redis-cli -p 26379 SENTINEL replicas mymaster
docker exec redis-replica-b redis-cli INFO replication
docker exec redis-replica-c redis-cli INFO replication
```

### 15.2. During failover

Inspect Sentinel logs for election and selection events. If C had priority 50 yet B was promoted, **do not immediately assume Sentinel ranked wrong**: C may have been disqualified for unhealthiness, stale link, outdated reporting, or info reaching the leader at a different instant.

### 15.3. After failover

Verify:

- New address from `SENTINEL get-master-addr-by-name`.
- `INFO replication` on Redis B/C.
- Whether other replicas are following the new primary.
- Test write only on the new primary, reading back after catch-up.
- Offset/history after promotion and partial/full sync behavior when A returns.

**A single Redis instance reporting role=master does not prove the entire Sentinel topology has converged.** Compare discovery across Sentinels and actual application connections.

## 16. Data Loss: Sentinel Failover and Asynchronous Replication

Example:

```mermaid
sequenceDiagram
    participant Client as Java client
    participant A as Primary A
    participant B as Replica B
    participant S as Sentinel quorum
    Client->>A: INCR demo:sentinel:counter
    A-->>Client: 1 (returned success)
    Note over A,B: Replication bytes not yet at B
    A-xB: A fails / network partition
    S->>B: Promote B
    Client->>B: GET demo:sentinel:counter
    B-->>Client: Old value
```

**Phenomenon:** primary A returned write success to the client, yet replica B had not received that command. If B is promoted, the change may be absent on the new primary.

This is a real risk of asynchronous replication.

### 16.1. `WAIT` can reduce risk without creating an absolute guarantee

```redis
SET demo:sentinel:important v2
WAIT 1 1000
```

Both commands must be sent **on the same client connection** so `WAIT` tracks prior write progress per Redis semantics. `WAIT 1 1000` waits up to roughly 1000 ms for at least one replica to acknowledge replication progress, returning the **count of ACKing replicas**.

Limitations:

- `WAIT` does not automatically roll back `SET` if it returns 0.
- Replica ACK does not mean durable fsync to disk.
- Failover may still choose a different replica from the one that ACKed.
- You cannot conclude RPO = 0 across every failure mode.

### 16.2. `min-replicas-to-write` is a guardrail, not consensus

Primary configuration can require enough fresh replicas to continue accepting writes:

```ini
min-replicas-to-write 1
min-replicas-max-lag 10
```

If insufficient replicas meet the condition, the primary can reject writes. This mechanism can shorten the time an isolated primary keeps accepting writes, yet **does not wait for synchronous quorum per command**.

Trade-off: the system can reject writes while the primary is still running if replicas are lost; this choice between data risk and availability must be explicit in the SLA.

### 16.3. Why are replica reads even trickier after failover?

Right after promotion, other replicas may be switching primaries, loading RDB snapshots, or lagging. A replica-read API can return stale data even after the write path recovers.

Define policies:

- Requests needing **read-your-writes**: read from primary or use versioning/appropriate guarantees.
- Requests merely displaying stats: may tolerate stale replicas within a bounded window.
- When topology changes: temporarily distrust unverified read paths, restoring them after health checks.

## 17. Split-Brain: Two Primary Branches Can Coexist Temporarily

Suppose primary A is network-partitioned from the Sentinel majority yet still connected to one group of applications. The rest of the system has quorum/majority to promote B.

```text
             Partition
                |
Apps X ->  A (old primary)  ||  Sentinel majority -> promote B
                            ||
Apps Y -----------------------------> B (new primary)
```

For a period, two groups of applications can write to **two different nodes**. Sentinel cannot directly lock or kill process A on a network partition it cannot reach.

After network recovery, A is typically reconfigured to become a replica of B. Writes made to A that B never received can disappear from the new history.

### 17.1. Mitigating split-brain risk

- Deploy Sentinels across proper failure domains so single network faults do not easily trigger wrong conclusions.
- Use a Sentinel-aware client and **do not pin the old primary IP**.
- Apply `min-replicas-to-write` and `min-replicas-max-lag` where suitable.
- Use business idempotency/transaction IDs to detect duplicate or missing writes.
- Design a durable source of truth if losing some writes is unacceptable.
- Monitor epochs, promotion events, network partitions, and primary states from multiple angles.

Never claim Redis Sentinel guarantees **strict serializability** or fencing tokens for all clients; use appropriate mechanisms if the system demands such strong properties.

## 18. Java Lettuce: Discovering Primary Through Sentinel

A Java application should use a client supporting **Sentinel master discovery**, rather than querying Sentinel once at startup and keeping one IP forever.

Example with Lettuce/Java 17:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.time.Duration;

public final class SentinelRedisExample {
    public static void main(String[] args) {
        RedisURI uri = RedisURI.Builder
                .sentinel("sentinel1.internal", 26379, "mymaster")
                .withSentinel("sentinel2.internal", 26379)
                .withSentinel("sentinel3.internal", 26379)
                .withTimeout(Duration.ofSeconds(3))
                .build();

        RedisClient client = RedisClient.create(uri);

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String key = "demo:sentinel:java:counter";
            Long updated = redis.incr(key);

            System.out.println("Counter = " + updated);
            System.out.println("Redis key = " + redis.get(key));
        } finally {
            client.shutdown();
        }
    }
}
```

**Notes:**

- `sentinel1.internal`, `sentinel2.internal`, `sentinel3.internal` are **illustrative hostnames**; replace them with endpoints reachable from the Java service.
- `mymaster` is the **logical master name** used in `sentinel monitor`, not a Redis hostname.
- Depending on the Lettuce version, builder/connection/reconnection APIs vary; test against your project's real dependency.
- This example demonstrates discovery and a single operation, **not a complete HA application**. It includes no idempotency or business retry logic.
- Sentinel discovery and reconnect do not make `INCR` **exactly-once**. If the client times out after sending a command, the value may already have incremented.
- The client must ensure the new Redis node is ready to serve and never retain stale invalid connections after a role switch.

### 18.1. Do not auto-retry every write on network errors

Scenario:

```text
Java sends INCR to A
A executes, but response is lost
Sentinel promotes B
Java reconnects and retries INCR
```

The application **cannot be certain** whether the initial write executed and replicated to B. Retrying can duplicate effects or lose effects depending on which data branch survives.

For order updates, reward points, or inventory, use a **business operation ID** and durable processing state for reconciliation. Never deduce that "client auto-reconnect" equals "every write runs once."

### 18.2. Read routing when replicas exist

Some clients support reading from replicas or read-preference policies, yet require testing:

- After failover, which replicas follow the new primary?
- Is any replica doing a full sync or lagging?
- Does the API need read-your-writes or accept eventual consistency?
- Does the driver reroute when an old endpoint is demoted?

Do not open connections to replicas using fixed IP lists without topology management and treat that as equivalent to Sentinel discovery.

## 19. Security: Sentinel Must Also Be Protected

Sentinel controls who becomes the primary, making its management port a sensitive asset.

### 19.1. Core requirements

1. Expose Sentinel/Redis ports only to trusted networks.
2. Configure authentication between Sentinel and Redis data nodes matching Redis ACLs and company policy.
3. Use TLS when network design and Redis deployment require it.
4. Do not embed passwords in source code or commit config files containing secrets.
5. Protect permissions to run administrative Sentinel commands or Redis `REPLICAOF`.
6. Check `announce-ip`/hostnames so unreachable internal endpoints or unintended public endpoints are not advertised.
7. Monitor Sentinel configuration changes, promotions, and unexpected connections.
8. Have a secret rotation plan that does not disrupt monitoring/replication.

### 19.2. Authentication and ACLs

Redis can use an ACL user for Sentinel when monitoring the primary and controlling replicas. Depending on version:

```ini
sentinel auth-user mymaster sentinel-svc
sentinel auth-pass mymaster <secret-from-secret-manager>
```

This is a **configuration pattern**, not a complete ACL set. Sentinel also communicates with peer Sentinels and admin tools; required permissions and secret injection must be verified for your exact version/deployment.

**Never** keep sample secrets in repos or paste real passwords into logs. In managed Redis environments, configuration operations may need to go through provider APIs.

## 20. Observing the Failover Process: Metrics and Logs

A good HA dashboard looks across **Sentinel**, **Redis data nodes**, and **Java applications**.

| Group | Metric / signal | What to verify |
| --- | --- | --- |
| Sentinel connectivity | Online/known Sentinel count | Is majority available? |
| Failure detection | SDOWN/ODOWN, down duration | Real outage or network hiccup? |
| Leader election | Epoch, leader, retry count | Was a leader elected? |
| Candidate selection | Priority, offset, eligibility | Which replica was selected and why? |
| Promotion | `+selected-slave`, `+promoted-slave` | Did promotion actually happen? |
| Topology | `+switch-master`, primary address | Which endpoint are clients using? |
| Replication | `INFO replication`, link/offset/backlog | Have other replicas caught up? |
| Resources | Redis CPU, memory, RDB sync/network | Did failover overload nodes? |
| Client recovery | Connection errors, reconnect count/time | Real application RTO? |
| User impact | p95/p99 HTTP latency, error rate | How long were users impacted? |
| Correctness | Operation IDs, stale reads, audit/reconciliation | Were any writes lost or duplicated? |

### 20.1. Essential diagnostic commands

```bash
redis-cli -h sentinel-host -p 26379 SENTINEL master mymaster
redis-cli -h sentinel-host -p 26379 SENTINEL replicas mymaster
redis-cli -h sentinel-host -p 26379 SENTINEL sentinels mymaster
redis-cli -h sentinel-host -p 26379 SENTINEL CKQUORUM mymaster
redis-cli -h redis-primary-host INFO replication
redis-cli -h redis-replica-host INFO replication
redis-cli -h redis-node-host ROLE
redis-cli -h redis-node-host INFO memory
redis-cli -h redis-node-host SLOWLOG GET 10
```

Do not run commands assuming the Redis primary is still at the old address during failover. Query Sentinel for the logical primary address first, then inspect the right nodes.

### 20.2. Necessary alerts

- Lacking quorum or majority after deployment.
- ODOWN occurs yet **no eligible replica candidate** exists.
- Promoted replica has replication lag above the business threshold.
- Multiple failover cycles in a short window.
- New primary is up yet Java requests keep failing persistently.
- A group of applications still sends writes to the old primary.
- Remaining replicas repeatedly perform full syncs due to insufficient backlog or history mismatch.
- Primary lacks sufficiently fresh replicas and `min-replicas-to-write` starts blocking writes.
- RPO/RTO exceeds agreed thresholds.

## 21. Common Errors and Remedies

| Symptom | Possible cause | Action |
| --- | --- | --- |
| Sentinel shows `SDOWN` but no failover | Local judgment only, not yet ODOWN | Check quorum and inter-Sentinel network |
| `ODOWN` occurs without promotion | Lacking majority/election or no eligible replica | `CKQUORUM`, election logs, `SENTINEL replicas` |
| Replica with largest offset not chosen | Different priority or disqualified as stale/down | Compare priority, eligibility, and leader logs |
| All replicas have `replica-priority 0` | No promotion candidates | Set positive priority on at least one suitable replica |
| Failover done yet client writes to A | Hardcoded address or stale connections | Use Sentinel-aware client and reconnect/rediscover |
| Sentinel returns unreachable IP | NAT, Docker hostname, or wrong announce | Adjust address announce and network reachability |
| One Sentinel sees down while peers see healthy | Network partition at that Sentinel | Compare SDOWN vs. ODOWN; do not manually promote |
| Quorum 2 of 5 Sentinels with only 2 online | Insufficient majority to elect leader | Check election conditions, not just quorum |
| After failover Redis B lacks recent write | Async replication lag | Analyze RPO, WAIT, and business reconciliation |
| Other replicas transfer large RDB after promotion | Replication history no longer compatible | Check replid/offset/backlog and sync resources |
| Application retry increments counter twice | Timeout obscured whether command executed | Idempotency operation ID, reconciliation |
| Repeated failovers on flapping primary | Threshold too sensitive or unstable network | Check down-after, timeouts, infrastructure |
| Sentinel cannot rewrite config | Read-only filesystem/permissions | Provide writable config path per policy |
| Sentinels fail to discover all peers | Wrong announce-IP, hostname, port, ACL | Compare logs across all three Sentinels, verify discovery |
| Old primary returns with divergent writes | Split-brain while A was isolated | Reconcile data; do not expect auto-merge |
| Client queries only one dead Sentinel | Missing multiple discovery endpoints | Configure multiple Sentinel addresses |
| Replica hangs on disk/RAM during resync | Full sync needs resources | Monitor RDB, COW, memory, network |
| HA "succeeded" yet HTTP p99 remains high | Reconnect/backoff/stale cache | Measure Java and end-to-end recovery |

## 22. Case Study: Replica Selection and RPO in Failover

A system has one primary, three replicas, and three Sentinels with quorum 2. Data is an order counter. When the primary stops responding, Sentinel observes these hypothetical figures:

| Node | Priority | Offset | Availability | Notes |
| --- | ---: | ---: | --- | --- |
| B | 100 | 12,500,000 | Eligible | Same datacenter as most clients |
| C | 50 | 12,480,000 | Eligible | Preferred new primary by policy |
| D | 0 | 12,520,000 | Eligible | Read-only replica, promotion forbidden |

### 22.1. Who has precedence?

**C** has priority 50, lower than B (100), giving it precedence in ranking order; D despite having the highest offset cannot be promoted because priority is 0.

### 22.2. Can choosing C lose extra data?

**Potentially.** If C lacks command bytes that B received, some updates may be missing on the new primary. How much **real business data** was lost must be reconciled via replication history and version/operation IDs; offset differences cannot be converted directly into "20,000 lost orders."

### 22.3. What if C fails while Sentinel prepares to promote it?

Sentinel may have to reselect a candidate or retry another failover depending on algorithm/timeouts and state. B becomes the best choice only when C is no longer selectable or the workflow advances accordingly.

### 22.4. Should B be set to priority 50 to favor data progress instead?

Priority typically reflects **static promotion goals** (location, capacity, organizational constraints). Fresher offsets change dynamically over time. To reduce RPO, do not simply change priorities every time you inspect offsets; improve replica freshness, networking, persistence, write policies, monitoring, and apply suitable election/replica eligibility.

### 22.5. Design lesson

Replica selection has no single universal criterion for every app. Coordinate **ability to operate as primary**, **data freshness**, **failure domains**, and **RPO/RTO**. Measure both what Sentinel decides and its impact on the application.

## 23. Self-Check Exercises with Answers

**Q1.** Among three Sentinels, only S1 sees primary A down; S2/S3 stay connected. Will failover definitely start?

**Answer:** No. S1 can mark SDOWN, but ODOWN quorum may not be met, and a single Sentinel lacks majority votes.

**Q2.** `sentinel monitor` quorum is 2. Must there be exactly two Redis replicas?

**Answer:** No. Quorum refers to the **number of Sentinels agreeing** the primary is down, not the replica count.

**Q3.** A group of 5 Sentinels has quorum 2, and two Sentinels are active. Is failover guaranteed?

**Answer:** No. Majority of five is three, so two Sentinels alone typically lack election authority even though they meet the ODOWN quorum threshold.

**Q4.** Replica B has priority 100, offset 950,000; C has priority 50, offset 900,000; both are eligible. Which is preferred?

**Answer:** C is preferred due to lower priority before comparing offsets. If priorities tie, higher offset normally decides next.

**Q5.** Does `replica-priority 0` stop a replica from receiving data?

**Answer:** No. It prevents the replica from being promoted in Sentinel failover; it does not turn off replication.

**Q6.** If replica B has the largest offset yet lost contact with the primary for too long, will Sentinel definitely choose B?

**Answer:** No. Sentinel filters eligibility/freshness before ranking.

**Q7.** Sentinel logged `+switch-master`; can we conclude the Java API has completely recovered?

**Answer:** No. Check discovery, reconnects, Redis role, request success, p95/p99, and data state.

**Q8.** Primary A returns OK for a `SET`; immediately after, A dies and replica B is promoted. Can that write be lost?

**Answer:** Yes. Asynchronous replication can leave B without the command. `WAIT` helps reduce risk under some conditions but does not guarantee RPO 0 across all failures.

**Q9.** Why does old A not automatically become primary again upon recovery?

**Answer:** Sentinel already adopted a new topology. A can be reconfigured as a replica of the new primary to avoid keeping two primary branches, though data exclusive to A may not merge.

**Q10.** Can you send `INCR` directly to `SENTINEL get-master-addr-by-name`?

**Answer:** No. Sentinel returns the **primary address**; the client must connect to that Redis data node and send data commands there.

**Q11.** In the Docker lab, all Redis and Sentinels run on one host. Does that achieve multi-zone production HA?

**Answer:** No. The host is a single point of failure. The lab only demonstrates mechanisms; it does not replace failure domains and durability strategy.

**Q12.** Why does `failover-timeout 60000` not mean application RTO is exactly 60 seconds?

**Answer:** Failover has multiple phases and clients must still reconnect; timeout is an algorithm parameter, not a guaranteed total duration.

**Q13.** A client times out after sending `INCR` to A. After failover, should it blindly retry on B?

**Answer:** No. The initial command's outcome is uncertain; idempotency/reconciliation is required.

**Q14.** A replica has been promoted to the new primary. Do other replicas automatically keep their prior history intact?

**Answer:** Not by default. They must be reconfigured to the new primary; PSYNC can be partial if history/offset/backlog match, otherwise a full sync is required.

## 24. Production Deployment Checklist

Before deploying Redis Sentinel for a Java service:

1. **Roles:** understood Sentinel manages HA, does not shard keyspace, and does not replace backups.
2. **Topology:** enough independent Sentinels (usually 3 or 5) with matching counts/configurations.
3. **Quorum/majority:** verified `CKQUORUM` and behavior when losing one Sentinel or one network zone?
4. **SDOWN/ODOWN:** `down-after-milliseconds` measured against real networking, avoiding promotions from brief jitter.
5. **Election:** understood the leader is a Sentinel and requires majority, not simply the highest-offset replica promoting itself?
6. **Replica selection:** every replica has `replica-priority` defined for placement/RPO goals?
7. **Eligibility:** verified link/offset/last I/O/freshness and the case of no eligible replica?
8. **Failover:** tested stopping the primary in staging, observing `+switch-master` and replica reconfiguration?
9. **Old primary:** tested bringing the old primary back and verifying it does not keep acting as an unauthorized primary?
10. **Persistence:** RDB/AOF and independent backups meet RPO/RTO; Sentinel is not assumed to protect every write.
11. **Consistency:** identified which APIs need read-your-writes, `WAIT` mechanics, and limits?
12. **Split-brain:** configured `min-replicas-to-write` guardrail where suitable and business reconciliation?
13. **Client:** Java uses Sentinel-aware endpoints, never hardcoding old primaries or fixed pools.
14. **Retries:** non-idempotent commands use operation IDs and handle uncertain outcomes?
15. **Addressing:** Sentinel/replica announce addresses work in NAT/VM/Kubernetes deployments?
16. **Security:** ACL, TLS, credentials/secrets, and Sentinel/Redis admin permissions locked down.
17. **Resources:** new primary has enough RAM/CPU/network; replica full syncs do not exhaust headroom?
18. **Synchronization:** monitoring replication offset/backlog and catch-up time for remaining replicas.
19. **Observability:** measuring Sentinel election/promotion and end-to-end Java/application recovery.
20. **Drills:** simulated failure domains, losing one Sentinel, network cuts, and no-candidate scenarios.
21. **Configuration management:** Sentinel configs are writable with proper permissions and retained across restarts.
22. **Rollback/recovery:** runbooks exist for failed failovers, avoiding ad-hoc manual `REPLICAOF NO ONE`.

## 25. Key Takeaways

- **Sentinel failover has multiple phases:** detect `SDOWN` → reach `ODOWN` via quorum → elect majority leader → select replica → promote → reconfigure replicas → publish new primary.
- **Quorum differs from majority.** Enough votes to declare the primary down does not grant authority to run failover.
- **Replica selection filters eligibility first:** unhealthy, stale, or `replica-priority 0` replicas are not valid candidates.
- **Among eligible replicas**, lower priority wins; ties break by higher offset, then run ID.
- **Higher offset does not create an RPO 0 guarantee.** Sentinel still uses asynchronous replication, and a primary that returned OK can die before a replica receives the write.
- **The leader is a Sentinel**, while the **new primary is a promoted Redis replica**; the two roles are distinct.
- **`REPLICAOF NO ONE`** is the Redis-side promotion step; applications should not run it themselves in place of Sentinel during normal failover.
- **When the old primary returns, it typically becomes a replica**; Redis does not merge divergent write histories caused by split-brain.
- **Clients need Sentinel discovery and reconnects**, never pinning a single fixed primary IP across failover.
- **`WAIT` and `min-replicas-to-write` help, yet do not turn failover into absolute strong consistency**.
- **Measure HA from the application perspective:** a new primary in Sentinel logs is not enough; check request success, p99, stale-read rates, and reconciliation.

Effective Sentinel design is not about "promoting fastest at any cost." It requires **selecting a replica that is both eligible and fits data/placement priorities**, avoiding decisions by a single Sentinel, converging the whole topology onto one clear primary, and **helping applications converge safely** when networking, replication, and write outcomes may not be completely uniform.

### Redis References

- [Redis Sentinel high availability](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)
- [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis WAIT](https://redis.io/docs/latest/commands/wait/)
- [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
