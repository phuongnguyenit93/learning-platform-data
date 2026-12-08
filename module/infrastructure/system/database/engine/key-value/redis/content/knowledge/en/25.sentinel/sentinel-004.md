# Distinguishing Subjective and Objective Down Judgments in Redis Sentinel

> **Chapter:** Sentinel  
> **Service:** `DATABASE_ENGINE_KEY_VALUE_REDIS`  
> **Focus:** Subjective failure judgment (*Subjectively Down — SDOWN*), objective failure judgment (*Objectively Down — ODOWN*), `down-after-milliseconds` configuration, `quorum`, leader election majority, failover conditions, network incidents, CLI inspection, and Java Jedis integration.

A Redis system has a primary storing Strings, Hashes, Sets, Sorted Sets, Streams, and TTL data alongside asynchronously replicated replicas. If Sentinel S1 cannot reach the primary for 30 seconds while Sentinels S2 and S3 still reach it normally, **is the primary really dead?** A network fault specific to S1 can produce a false judgment. If S1 immediately promotes a replica without asking anyone else, the system risks having two primaries on two sides of the network, diverging writes, or losing acknowledged writes.

Redis Sentinel intentionally separates three questions:

1. **SDOWN:** Does an **individual** Sentinel judge the instance down?
2. **ODOWN:** Have **enough Sentinels**, per the `quorum` threshold, agreed the **primary** is down?
3. **Failover authorization:** Has a Sentinel been elected leader by a **majority**, with conditions met to select a replica and perform the role switch?

```text
One Sentinel loses valid PING responses long enough
        |
        v
     SDOWN — that Sentinel's own judgment
        |
        | Do other Sentinels also report master SDOWN?
        | Configured quorum met?
        v
     ODOWN — primary assessed unavailable
        |
        | Majority authorizing leader election?
        | Suitable replica available?
        v
     Failover — attempt to promote replica to primary
        |
        v
     +switch-master — logical primary address changes
```

**Do not equate these states:** a `+sdown` does not mean ODOWN is reached, a `+odown` does not mean failover completed, and a `+switch-master` does not guarantee previously ACKed writes survived promotion because default Redis replication is asynchronous.

## 1. Learning Objectives

After this lesson, you will be able to:

- Accurately distinguish SDOWN, ODOWN, and the leader election phase.
- Explain how Sentinel monitors primaries, replicas, and peer Sentinels.
- Describe `PING` and `down-after-milliseconds` in forming SDOWN.
- State which PING responses Sentinel accepts as valid.
- Analyze quorum and majority using 3/5 Sentinel scenarios.
- Understand that ODOWN **applies only to the primary**, while replicas and other Sentinels can enter SDOWN.
- Read `+sdown`, `-sdown`, `+odown`, `-odown`, `+try-failover`, `+elected-leader`, and `+switch-master` events.
- Use `SENTINEL MASTER`, `SENTINEL SENTINELS`, `SENTINEL REPLICAS`, and `SENTINEL CKQUORUM` for diagnostics.
- Analyze process failures, overload, TLS/ACL, network partitions, and inter-Sentinel communication loss.
- Distinguish Sentinel quorum from replication ACKs or consensus data commits.
- Structure Java Jedis connections via Sentinel and handle timeouts around failover.
- Design metrics, runbooks, and safe labs without intentionally breaking shared clusters.

## 2. Redis Sentinel Is the Control Plane, Not Application Data Storage

Redis Sentinel monitors one or more **master sets**: each group consists of a primary and its replicas. Sentinel serves three main roles: health monitoring, automatic failover coordination, and publishing the current primary address to clients.

```mermaid
flowchart TB
  J["Java Jedis Sentinel-aware"] -->|Query current primary| S1["Sentinel S1"]
  J -->|SET/HSET/XADD| P[("Redis primary")]
  P -->|Async replication| R1[("Replica R1")]
  P -->|Async replication| R2[("Replica R2")]
  S1 -.PING/INFO.-> P
  S2["Sentinel S2"] -.PING/INFO.-> P
  S3["Sentinel S3"] -.PING/INFO.-> P
  S1 <-. Exchange .-> S2
  S2 <-. Exchange .-> S3
  S1 <-. Exchange .-> S3
```

Sentinel **does not** replace the primary for handling `GET`/`SET`/`XADD` and does not store a transactional copy of data in place of replicas. **Replicas**, not Sentinel, hold copies of Redis data.

With Redis Cluster using hash slots, failure detection and failover reside inside **Redis Cluster** with its own rules. This lesson covers **Sentinel + unsharded Redis replication**; do not directly apply Sentinel SDOWN/ODOWN to explain Cluster failover algorithms.

### 2.1. A master set has a logical name

Example configuration in a Sentinel file:

```conf
sentinel monitor mymaster 10.10.0.10 6379 2
```

- `mymaster` is the logical name of the Redis group.
- `10.10.0.10:6379` is the initial primary address monitored by Sentinel.
- `2` is the **quorum to confirm ODOWN**, not the replica count or PING retry count.

After failover, the primary address behind logical name `mymaster` can change. Applications should query Sentinel or use a Sentinel-aware client library instead of hardcoding the deployment-time primary IP.

## 3. Comparison Table: SDOWN vs. ODOWN

| Aspect | SDOWN — Subjectively Down | ODOWN — Objectively Down |
| --- | --- | --- |
| Nature | **Local** failure judgment by one Sentinel | Conclusion one Sentinel aggregates from **enough judgments** per quorum |
| Basis | No valid `PING` response across the threshold duration | Sentinel itself sees primary SDOWN and queries enough peers agreeing it is down |
| Target | Primary, replica, peer Sentinel | **Primary only** |
| Threshold | `down-after-milliseconds` | `quorum` per master set |
| Entry event | `+sdown` | `+odown` |
| Exit event | `-sdown` | `-odown` |
| Can occur at S1 alone? | Yes | With quorum=2, another Sentinel's judgment is required |
| Enough to promote replica? | No | Not enough; requires authorized leader and valid replica |
| When network is partitioned? | Can be one observer's wrong perspective | Can be a shared view of a group of observers, not proof the server is dead |
| Relation to data safety? | Only helps detect and classify state | Only a condition to consider failover, does not prove write durability |

Remember one sentence: **SDOWN = one Sentinel thinks it is unreachable; ODOWN = enough Sentinels agree the primary is unreachable.**

## 4. SDOWN Forms from PING and down-after-milliseconds

Redis Sentinel checks monitored instances with periodic probes. An instance reaches SDOWN from one Sentinel's perspective when that Sentinel **receives no valid PING response across the entire `down-after-milliseconds` interval**.

Example:

```conf
sentinel down-after-milliseconds mymaster 30000
```

`30000` is in **milliseconds = 30 seconds**. A single dropped network packet is not necessarily enough for SDOWN.

### 4.1. Which PING responses are valid?

According to Redis Sentinel documentation, accepted PING responses include:

- `+PONG`: Redis responds normally.
- `-LOADING`: Redis is loading data; this response is considered valid by Sentinel for liveness.
- `-MASTERDOWN`: a special error response also counted as valid for this PING check.

Other responses or **no response** are considered invalid for evaluation. Additionally, a **logical primary** reporting itself as a replica via `INFO` can be treated as down in the master-set context.

**Note:** `-LOADING` being valid for the PING check **does not mean** Redis is ready to serve every business request. Distinguish process liveness from data-service readiness.

### 4.2. The unresponsive period must be continuous

Suppose a 30-second threshold:

```text
t=0s   PONG
t=12s  PING gets no response
t=29s  PONG
t=40s  One request times out
t=55s  PONG

No continuous 30-second window without a valid response.
=> Insufficient evidence for SDOWN in this scenario.
```

If Redis returns a valid response every 29 seconds, SDOWN evaluation differs from complete silence exceeding 30 seconds. The threshold does not mean "after one slow 30-second GET, the primary is definitely dead."

### 4.3. Why can SDOWN happen while the primary is alive?

- One Sentinel loses network connectivity to Redis.
- Firewall, routing, or NAT blocks the PING path.
- Redis is CPU-overloaded, running a long Lua script, or has a blocked event loop.
- Sentinel lacks ACL permissions, hits TLS errors, or has a wrong password so checks fail.
- The host running Sentinel is paused or has unstable networking.
- The primary restarted/is loading data or returns invalid replies.
- A logical master unexpectedly reports its role as replica.

Therefore SDOWN is an **observation at one vantage point**, not physical proof that the Redis process stopped.

## 5. What Happens When Only One Sentinel Sees SDOWN?

Suppose S1, S2, S3 monitor primary P with quorum=2:

```text
S1 --X--> P  : no response for 30s -> S1 SDOWN
S2 -----> P  : receives PONG       -> S2 not SDOWN
S3 -----> P  : receives PONG       -> S3 not SDOWN

Sentinels seeing P down: 1
Required quorum: 2
=> Not ODOWN.
=> No failover triggered based solely on S1.
```

This is an important mechanism to **reduce false positives** caused by a single Sentinel's network fault. When S1 receives valid responses again, it can emit `-sdown`, meaning **S1 no longer considers P in SDOWN**.

`-sdown` does not mean Java services have recovered, every replica is caught up, or no writes were lost. It only means **clearing one observer's assessment**.

## 6. ODOWN Requires Quorum — Yet "Objective" Has Limits

ODOWN is formed when a Sentinel judges the **primary** as SDOWN and collects enough reports from Sentinels monitoring the same primary to meet at least `quorum`.

```text
S1: P down   \
S2: P down    +--> quorum 2 reached -> S1/S2 can mark P ODOWN
S3: P healthy/
```

Sentinels communicate over an internal protocol including the `SENTINEL is-master-down-by-addr` command to ask peer Sentinels whether they consider the primary down.

```text
SENTINEL is-master-down-by-addr <ip> <port> <epoch> <runid>
```

This is not an ordinary application health check; the internal command also participates in epoch-based voting. For observation, use `SENTINEL MASTER` and `SENTINEL CKQUORUM` instead of sending this RPC arbitrarily.

### 6.1. ODOWN is not proof the server is powered off

If S1/S2 sit on the side of a network partition that cannot see P while clients on P's side continue writing, S1/S2 can reach ODOWN quorum **even though P is still running**. The name "Objectively Down" means based on **multiple observations following a rule**, not someone checking the server's power plug.

### 6.2. ODOWN does not apply to replicas/Sentinels

Sentinel monitors replicas and peer Sentinels, but only the **primary** can be marked ODOWN. An SDOWN replica may be excluded from promotion candidates; there is no "replica ODOWN" state in Sentinel's mechanism.

### 6.3. ODOWN can be cleared

When peer assessments no longer suffice or P's state recovers, Sentinel can emit `-odown`. The event reflects the **evaluation state** at that moment and does not negate that an incident or a failover occurred.

## 7. Failure-Detection Quorum Differs from Failover-Authorization Majority

**Quorum** is the number of Sentinels that must agree the primary is down to reach ODOWN. **Majority** is the number of Sentinels needed to authorize one Sentinel as leader to execute failover.

```mermaid
flowchart TD
 A["Sentinel S1 gets no valid PING"] --> B["SDOWN on S1"]
 B --> C{"Sufficient judgments for quorum?"}
 C -->|No| D["Record SDOWN only and investigate"]
 C -->|Yes| E["Primary ODOWN"]
 E --> F{"Majority authorizes a leader?"}
 F -->|No| G["Not yet allowed to fail over"]
 F -->|Yes| H{"Eligible replica exists?"}
 H -->|No| I["Cannot complete failover yet"]
 H -->|Yes| J["Promote replica, update config"]
 J --> K["+switch-master"]
```

With `N` known Sentinels:

```text
majority = floor(N / 2) + 1

N = 3 -> majority = 2
N = 5 -> majority = 3
N = 7 -> majority = 4
```

During leader election, authorizations must satisfy **majority** and **be at least quorum**. The headcount condition can be summarized as:

```text
minimum authorizations = max(quorum, majority)
```

This is a rule of thumb for **vote thresholds**, not a replacement for all epoch/timeout logic and Sentinel state machines.

### 7.1. Why does ODOWN alone not automatically fail over?

ODOWN is only a conclusion about the primary. Redis also requires:
1. A Sentinel leader elected to avoid multiple nodes promoting different replicas.
2. Valid configuration version/epoch.
3. A healthy, eligible replica selected.
4. Successful role-switch commands and propagation of the new configuration.

An `+odown` state can exist **without `+switch-master` appearing** due to lacking majority, no suitable replica, or failover failures.

## 8. Arithmetic Exercises with 3 and 5 Sentinels

| N Sentinels | Quorum | Judgments needed for ODOWN | Minimum leader authorizations | Key takeaway |
| ---: | ---: | ---: | ---: | --- |
| 3 | 1 | 1 | 2 | One can mark ODOWN, **cannot fail over alone** |
| 3 | 2 | 2 | 2 | Common configuration |
| 3 | 3 | 3 | 3 | One unreachable member can block failover |
| 5 | 2 | 2 | 3 | Enough for ODOWN does not mean enough for majority |
| 5 | 3 | 3 | 3 | Quorum matches majority |
| 5 | 4 | 4 | 4 | Harder to fail over when multiple Sentinels are lost |
| 5 | 5 | 5 | 5 | Requires all members eligible |

This table is an exercise in **decision mechanics**; not every combination is a good production configuration.

### 8.1. Five Sentinels, quorum=2: S1/S2 isolated

```text
S1 sees P down.
S2 sees P down.
S1 and S2 can reach each other.
S3/S4/S5 are unreachable from S1/S2.

=> Quorum 2 can establish ODOWN at S1/S2.
=> Majority of 5 is 3, but only 2 Sentinels are present.
=> This group LACKS leader authorization.
=> Cannot fail over from the minority side.
```

### 8.2. Five Sentinels, quorum=4: three see down

```text
S1/S2/S3 all report SDOWN.
S4/S5 report P healthy or do not respond.
Quorum = 4, majority = 3.

=> Although three is a majority, quorum 4 is not reached.
=> Neither ODOWN nor failover occurs under this mechanism.
```

### 8.3. Three Sentinels, quorum=1: one is enough for ODOWN

`quorum=1` makes detection sensitive to a single observer's view, yet if **three Sentinels know each other**, leader election still requires majority=2. Thus setting quorum to 1 **is not a trick to bypass majority** when two Sentinels are lost.

## 9. Configuration Affecting Failure Judgment

Example for a Sentinel in an **isolated lab**:

```conf
port 26379
sentinel monitor mymaster 10.10.0.10 6379 2
sentinel down-after-milliseconds mymaster 30000
sentinel failover-timeout mymaster 180000
sentinel parallel-syncs mymaster 1
```

Each production Sentinel needs its own config/port/host and network path, and the config file must be writable (Sentinel updates the config when topology/epoch changes). The IPs above are illustrative only, not instructions to connect to a real instance.

| Parameter | Definition | Common misconception |
| --- | --- | --- |
| `sentinel monitor ... 2` | Quorum for master ODOWN evaluation | **Not** 2 replica ACKs |
| `down-after-milliseconds 30000` | Duration without valid PING before SDOWN | Does not guarantee promotion within 30 seconds |
| `failover-timeout 180000` | Coordinates/limits failover operations | Not the time to start SDOWN |
| `parallel-syncs 1` | Replicas reconfigured/synced in parallel after promotion | Does not create quorum |
| `replica-priority` on replica | Controls/orders candidate selection for promotion | Does not directly determine ODOWN |

Do not adjust thresholds immediately in production without measuring network jitter, p99, false-positive errors, and RTO/RPO targets. **Lowering `down-after-milliseconds` too much** can trigger down judgments during brief blips; **raising it too high** slows failure detection.

## 10. Example Timeline from +sdown to +switch-master

Given 3 Sentinels, quorum=2, `down-after-milliseconds=10000`, and a primary truly unresponsive:

```text
T0          Primary stops returning valid PINGs.
T0 + ~10s   S1 emits +sdown master mymaster ...
T0 + ~11s   S2 emits +sdown master mymaster ...
T0 + ...    S1/S2 exchange, at least two judgments -> +odown.
Next        A Sentinel attempts leader election -> +try-failover.
Next        2/3 majority reached -> +elected-leader.
Next        Selects replica, sends REPLICAOF NO ONE.
Finally     Sentinel observes new role and emits +switch-master.
```

The `~10s` and `~11s` markers are **illustrative only**, not an exact SLA. Reality also depends on PING frequency, network, peer RPCs, election, config epoch, and promotion/resync duration.

### 10.1. Three events have distinct meanings

- `+sdown`: **one observer** marked a failure.
- `+odown`: that observer reached **quorum** judging the primary failed.
- `+switch-master`: Sentinel learned the **new logical primary address** after configuration changed.

Do not automatically announce "failover succeeded" as soon as `+odown` appears in logs.

### 10.2. Events may not be synchronized across Sentinels

S1 having ODOWN while S3 still sees the primary normally can be a valid transient state in a distributed model. One Sentinel's log does not immediately represent all Sentinels.

## 11. Network Partitions and the Risk of Misjudgment

Diagram:

```text
Zone A                                 Zone B
------                                 ------
Primary P still alive                  Sentinel S1 cannot see P
Client A still writes to P             Sentinel S2 cannot see P
                                       Replica R may still be visible to S1/S2
Sentinel S3 can reach P                Links between sides are partitioned
```

If S1/S2 reach quorum and hold majority, they can elect a leader to promote R even though P is alive on the other side. Sentinel decides based on **reachability**, not by measuring P's power supply or disk.

### 11.1. Consequences for acknowledged writes

Default Redis replication is **asynchronous**. If the old primary keeps ACKing writes that the new replica has not received, when both sides reconnect the old primary may be demoted to a replica and synced from the new primary. **Writes residing only on the old primary can vanish.**

Sentinel improves availability but does not guarantee **zero acknowledged write loss**. Evaluate RPO, AOF/RDB, replica ACKs, idempotent apps, and an authoritative data source.

### 11.2. Placement matters more than merely counting three processes

Three Sentinels placed in the same VM/availability zone can suffer the same network fault together. Placing Sentinels across fault domains and network paths representative of clients and Redis nodes makes failure judgments more reliable.

## 12. A Replica SDOWN Differs from a Primary ODOWN

Sentinel can mark:
- Primary SDOWN and then primary ODOWN.
- Replica SDOWN.
- Peer Sentinel SDOWN.

Yet **there is no ODOWN for replicas/Sentinels**. Reason: switching primaries is needed only when the primary fails; losing a replica is a **capacity/HA redundancy** issue that affects candidate selection.

If replica R1 is SDOWN, the leader normally **will not select R1 to promote**. Remaining replicas must also satisfy eligibility criteria such as network reachability, disconnect duration, `replica-priority`, and replication offset.

### 12.1. ODOWN exists, yet no good replica is available

```text
Primary P: ODOWN.
Leader S2: elected by majority.
Replica R1: SDOWN.
Replica R2: too stale or disallowed from promotion.
=> No eligible promotion candidate.
=> Failover cannot complete despite reaching ODOWN/election.
```

Do not force-promote an ineligible replica manually just because an ODOWN status causes panic.

## 13. Epoch and Leader Election

Sentinel uses a **configuration epoch** to version master-set configurations after failover and prevent multiple Sentinels from creating competing configurations at the same version.

- Upon ODOWN, a Sentinel can propose executing a failover.
- Sentinels **vote** for a leader according to rules and epoch.
- The leader must be authorized by a **majority**, satisfying at least the corresponding quorum threshold.
- The leader selects a replica, coordinates role changes, and broadcasts the new configuration.
- Other Sentinels accept the configuration with the new epoch to learn the active primary.

### 13.1. Control-plane majority does not equal data-commit quorum

Leader election votes on **who gets to orchestrate switching the primary**, not **whether every replica fsynced write X**. A write can still be lost after failover even when epoch/leader election executed properly.

### 13.2. Why are there not multiple simultaneously valid leaders?

Voting/epoch and majority rules are designed so no two Sentinels hold authority to change configuration under the same epoch. However, propagating the new config to all nodes/clients can still lag, and state on both sides of a partition still has to converge.

## 14. Event Logs and Pub/Sub

Sentinel emits many event logs/notifications. Useful names include:

| Event | Read as | Does not prove |
| --- | --- | --- |
| `+sdown` | Instance considered down by this Sentinel | ODOWN or failover |
| `-sdown` | Sentinel no longer evaluates SDOWN | All clients have recovered |
| `+odown` | Quorum met to judge primary down | Leader elected |
| `-odown` | Down quorum no longer holds from current view | No incident happened |
| `+try-failover` | Sentinel starts a failover attempt | Failover will succeed |
| `+elected-leader` | Leader elected for epoch | Replica promoted |
| `+selected-slave` | A replica selected | Role switch finished |
| `+failover-end` | Failover process reached end state | All clients reconnected |
| `+switch-master` | Logical primary address changed | Zero data loss |
| `+sentinel` | Discovered another Sentinel | That peer is always reachable |
| `+tilt`/`-tilt` | Sentinel entered/exited TILT | Primary is dead |

Event names may retain legacy `slave` terminology in output even though docs use replica.

### 14.1. Observing events in the lab

On a Sentinel endpoint (not a Redis data node):

```bash
redis-cli -h 127.0.0.1 -p 26379 PSUBSCRIBE '+sdown' '-sdown' '+odown' '-odown' '+switch-master'
```

This is an **observation** step. No need to intentionally inject faults; seeing no events in a healthy cluster is normal.

Sentinel provides Pub/Sub events, **not a durable event stream**. A disconnected client can miss notifications, so re-read state via `SENTINEL MASTER`/`GET-MASTER-ADDR-BY-NAME`.

## 15. SENTINEL MASTER: State from One Perspective

Run on a Sentinel monitoring the group:

```redis
SENTINEL MASTER mymaster
```

An illustrative key-value response:

```text
name                     mymaster
ip                       10.10.0.10
port                     6379
flags                    master,s_down
last-ok-ping-reply       31000
down-after-milliseconds  30000
quorum                   2
num-slaves               2
num-other-sentinels      2
config-epoch             17
```

Meaning:

- `flags`: status evaluated by the **queried Sentinel**, which may include `s_down` or `o_down`.
- `last-ok-ping-reply`: time since last valid PING reply, typically **milliseconds**.
- `down-after-milliseconds`: SDOWN threshold, **milliseconds**.
- `quorum`: down judgments required for ODOWN.
- `num-other-sentinels`: peer Sentinels **discovered**, not necessarily all healthy.
- `config-epoch`: version info of the failover configuration.

Do not assume every RESP version returns fields in the same order; parse by field name and verify version.

### 15.1. Query all of S1, S2, and S3

```bash
redis-cli -p 26379 SENTINEL MASTER mymaster
redis-cli -p 26380 SENTINEL MASTER mymaster
redis-cli -p 26381 SENTINEL MASTER mymaster
```

Differences in `flags` or PING timings can indicate a network partition or different observation timestamps. Do not dismiss S1's observation just because S2 has not seen the fault yet.

## 16. SENTINEL CKQUORUM: Ability to Reach Quorum and Majority

Syntax:

```redis
SENTINEL CKQUORUM mymaster
```

On a group with enough reachable Sentinels, output may resemble:

```text
OK 3 usable Sentinels. Quorum and failover authorization can be reached
```

If insufficient:

```text
NOQUORUM <count> usable Sentinels. Not enough available Sentinels ...
```

This command checks whether the **control plane can reach quorum and majority to authorize a failover**.

**CKQUORUM does not confirm:**
- Whether the primary is down/ODOWN.
- Whether replicas hold the latest data.
- Whether a failover happened or will succeed.
- Whether Redis has safe AOF/backups.
- Whether clients are connected to the right primary.

It is **an important Sentinel health check**, not a replacement for full data-plane health checks.

### 16.1. NOQUORUM is not a reason to arbitrarily lower quorum

When seeing `NOQUORUM`, check peer discovery, inter-Sentinel networking, live process count, and master-set configuration. Lowering quorum so a single Sentinel can decide increases false-failover risk and still lacks majority. Any change requires HA/RPO review.

## 17. Essential Sentinel Inspection Commands

Run on the Sentinel endpoint:

```redis
PING
SENTINEL MASTER mymaster
SENTINEL MASTERS
SENTINEL SENTINELS mymaster
SENTINEL REPLICAS mymaster
SENTINEL CKQUORUM mymaster
SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
```

| Command | Effect | Pitfall |
| --- | --- | --- |
| `SENTINEL MASTER` | Master-set status per current Sentinel | Does not represent all observers |
| `SENTINEL MASTERS` | Master sets known by Sentinel | Does not mean all are healthy |
| `SENTINEL SENTINELS` | Peer Sentinels discovered by local Sentinel | Known does not equal reachable |
| `SENTINEL REPLICAS` | Replica list and flags | Having replicas does not mean a promotable replica exists |
| `SENTINEL CKQUORUM` | Checks ability to reach quorum/majority | Does not evaluate primary failure itself |
| `SENTINEL GET-MASTER-ADDR-BY-NAME` | Current logical primary address | Can change upon failover |

`SENTINEL FAILOVER` and `SENTINEL RESET` are **not** read-only diagnostic commands; they can affect roles/topology/metadata. Do not run them for lesson checks in production.

### 17.1. Remember to compare against Redis data nodes

A primary/replica also supports:

```redis
ROLE
INFO replication
PING
```

These commands run on the **Redis data node**, not Sentinel. Combine results from both layers to distinguish "Sentinel cannot see P" from "P is still serving on one side of the network."

## 18. Peer Discovery and Inter-Sentinel Communication

Sentinels automatically discover one another when monitoring the same master set, via messages on the internal `__sentinel__:hello` channel of Redis data nodes and direct Sentinel-to-Sentinel exchanges.

Therefore, for true quorum you need:
- Sentinel→primary/replica connectivity working properly.
- Sentinel↔Sentinel connectivity working properly.
- Advertised IP/ports reachable across zones/networks.
- Consistent master-set names and primary info.
- ACL/TLS and required permissions for monitoring/discovery.
- Sentinel config persisted and writable when topology changes.

A NAT misconfiguration, wrong `announce-ip`/`announce-port`, or firewall blocking peer-to-peer traffic can cause S1 to mark the primary SDOWN without being able to ask S2/S3 to reach ODOWN.

### 18.1. Why not just run all three Sentinels on one VM?

A process count of three does not equal tolerating three independent faults when VM, disk, switch, or power domain are shared. Only distributing Sentinels across distinct fault domains and testing network partitions per design makes HA meaningful.

## 19. False Positives from CPU, Lua, Disk, Host Pause, and Clock

A running Redis process with a long-running Lua script, heavy command, CPU overload, or host pause can respond slowly. If multiple Sentinels simultaneously see P fail to meet `down-after-milliseconds`, they can reach ODOWN and fail over even though the process did not crash.

Beyond network/CPU, Redis Sentinel has **TILT mode** when detecting abnormal system clock drift or severe process pauses. `+tilt`/`-tilt` events signal Sentinel must be cautious with time measurements; they do not mean the primary died.

### 19.1. What causes should be investigated?

- Redis `SLOWLOG` and latency metrics.
- CPU, RAM, disk I/O, fork/COW, AOF rewrite/RDB save, and network.
- TLS, ACL, authentication, and certificate rotation.
- Host time, NTP, VM suspensions.
- Sentinel logs, Redis logs, packet loss from **each Sentinel**.
- Heavy commands/scripts or data scans blocking the event loop.

**Never** run `DEBUG SLEEP` on a user-facing Redis instance to "test whether Sentinel triggers SDOWN." It can cause a real outage and trigger failover.

## 20. View Failures Over Time Instead of Concluding from One Flag

A sample incident timeline:

```text
10:00:00  Redis P is alive; firewall blocks path S1->P.
10:00:30  S1 +sdown P.
10:00:32  S2 and S3 still get PONG from P.
10:00:35  S1 queries peers; quorum not met.
10:00:50  Firewall recovers; S1 -sdown.
10:01:00  All Sentinels get PONG; no +odown.
```

If an operator inspects only S1 at 10:00:33, the primary looks `s_down`, yet a replica must not be manually promoted. If an operator inspects only at 10:01:00, the earlier interruption may be missed; event logs must be saved to reconstruct events.

### 20.1. Keep UTC timestamps during incidents

Logs from Sentinels, Redis data nodes, Java APIs, and load balancers should use synchronized, consistent timestamps. If clocks drift by tens of seconds, inferring the order SDOWN→ODOWN→switch-master easily goes wrong.

## 21. Sentinel Failover Does Not Eliminate Data Loss from Async Replication

A Redis primary can ACK before the chosen replica receives the write.

```text
t0 Primary P: stock=10; replica R: stock=10
t1 Java sends DECRBY stock 1 to P
t2 P returns 9 to Java; R still has stock=10
t3 S1/S2: P ODOWN
t4 R is promoted to primary
t5 Java reads stock=10 from new primary
```

This is **acknowledged write loss**, possible even when Sentinel performs quorum/election/promotion properly.

Reducing risk:
- `WAIT` after writes **on the same connection** to wait for replica offset ACKs.
- `WAITAOF` on Redis/versions with suitable AOF to wait for fsync.
- `min-replicas-to-write`/`min-replicas-max-lag` to reject writes when too few healthy replicas exist.
- AOF/RDB, backups, and restore drills.
- Business operation IDs, idempotency, and an authoritative transactional data source.

Yet **WAIT/WAITAOF do not turn Redis into a strongly consistent database or guarantee absolute zero loss**; the ACKing replica may not be the one promoted, and network partitions or hardware failures can still pose risks.

## 22. Java Jedis: Use Sentinel-Aware Connections Instead of Fixed IPs

Example using `JedisSentinelPool` in a **lab**:

```java
import java.util.HashSet;
import java.util.Set;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisSentinelPool;

public final class SentinelClientDemo {
    public static void main(String[] args) {
        Set<String> sentinels = new HashSet<>();
        sentinels.add("127.0.0.1:26379");
        sentinels.add("127.0.0.1:26380");
        sentinels.add("127.0.0.1:26381");

        try (JedisSentinelPool pool =
                     new JedisSentinelPool("mymaster", sentinels)) {
            try (Jedis jedis = pool.getResource()) {
                jedis.set("lab:sentinel:004:demo", "v1");
                System.out.println(jedis.get("lab:sentinel:004:demo"));
            }
        }
    }
}
```

The `mymaster` setting must match the name in Sentinel. Client creation, TLS/ACL, auth, pooling, reconnection, and class names may differ across Jedis versions; the snippet uses the traditional API for illustration and should be verified against your actual dependency before running.

### 22.1. When the primary changes address

A client pinned to `10.10.0.10:6379` may receive `READONLY` or time out when the old node becomes a replica. A Sentinel-aware pool/client can follow the new primary, but:
- In-flight requests can fail.
- An executed write can lose its response.
- Do not blindly retry side-effecting `INCR`/`DECRBY`/`XADD`.
- Use `operationId` to look up status and perform idempotent retries.
- Check consistency/read-after-write contracts and Redis persistence.

### 22.2. Do not let the application promote on a single +sdown

Switching primaries just upon hearing `+sdown` bypasses quorum/majority and can cause split-brain. Use Sentinel's official topology mechanism and client libraries rather than writing "if S1 sees down, send REPLICAOF NO ONE to R1."

## 23. Monitoring: Measure HA Conditions, Not Just Sentinel Count

| Metric/event | Source | Question answered |
| --- | --- | --- |
| `+sdown`/`-sdown` per observer | Logs/events of each Sentinel | Who lost sight of the instance and when? |
| `+odown`/`-odown` | Logs/events | Has quorum been reached? |
| `+try-failover`/`+elected-leader` | Events | How is leader election proceeding? |
| `+switch-master` | Events | How far has the logical primary switch progressed? |
| `flags`, `quorum`, `down-after-milliseconds` | `SENTINEL MASTER` | Local state and policy |
| `num-other-sentinels` | `SENTINEL MASTER` | Were enough peers discovered? |
| `SENTINEL CKQUORUM` | Sentinel | Can quorum and majority be reached? |
| `last-ok-ping-reply` | `SENTINEL MASTER` | How long since the last valid PING reply? |
| Replica link/offset | `INFO replication` | Are replicas keeping up with the primary? |
| Role | `ROLE` | Is the node primary or replica? |
| Java `READONLY`/timeouts/reconnects | Application | Is failover impacting requests? |
| Network/CPU/TILT | Host/Sentinel logs | Are there false SDOWN triggers? |
| AOF/RDB backup status | Persistence metrics | Does data safety meet RPO? |

**Do not evaluate solely via `num-other-sentinels=2`**: knowing two peers does not mean both peers are always reachable or share the same primary judgment.

### 23.1. Vary alerts by severity

- One Sentinel repeatedly emitting `+sdown`/`-sdown`: check network/CPU flapping.
- `+odown` occurs: higher urgency, monitor election/replicas.
- `CKQUORUM=NOQUORUM`: lost ability to gather enough votes to fail over when needed.
- `+switch-master` occurs: verify app reconnects, read/write routing, data loss, and replica resync.
- Primary ODOWN without failover: check majority, leader, and replica candidates.

## 24. Safe Diagnostic Runbook

When receiving `+sdown` or `+odown`:

1. Record **which Sentinel** emitted the event, master-set name, IP/port, and timestamp.
2. From that Sentinel, run `SENTINEL MASTER mymaster` to view `flags`, `last-ok-ping-reply`, and quorum.
3. From other Sentinels, query the **same master set** to compare perspectives.
4. Run `SENTINEL CKQUORUM mymaster` from multiple Sentinels when possible.
5. Check `SENTINEL SENTINELS mymaster` and peer-to-peer connectivity.
6. Check primary/replicas with `PING`, `ROLE`, `INFO replication` over appropriate network paths.
7. Inspect CPU, I/O, TLS/ACL, firewall, routing/NAT, and logs.
8. If ODOWN, monitor `+try-failover`/`+elected-leader` and replica selection.
9. If `+switch-master` occurred, verify Java reconnects, replica skew, business invariants, and unknown-outcome writes.
10. Only execute role changes or forced failover if **approved by the operational runbook**.

Never run `SENTINEL FAILOVER`, `SENTINEL RESET`, `REPLICAOF`, `DEBUG SLEEP`, kill processes, or block networking in production as "diagnostic experiments."

### 24.1. When +odown appears without +switch-master

Possible causes:
- Quorum met, yet **majority lacking** to elect a leader.
- All replicas SDOWN or disqualified by priority/lag.
- Leader election failed/timed out.
- Unable to send promotion command or new role not confirmed.
- Network partition preventing Sentinels from reaching a unified view.

Do not increase retry attempts by repeatedly forcing manual failovers.

## 25. Observation Lab in a Test Environment

**Prerequisites:** Redis Open Source with three lab Sentinels monitoring a test primary/replica. All commands are aimed at **observation**, not causing real failover. Assume Sentinels on ports `26379`, `26380`, `26381` and master set `mymaster`; substitute your actual lab addresses if different.

### 25.1. Check Sentinel endpoints

```bash
redis-cli -h 127.0.0.1 -p 26379 PING
redis-cli -h 127.0.0.1 -p 26380 PING
redis-cli -h 127.0.0.1 -p 26381 PING
```

If all three return `PONG`, you can only conclude the three Sentinel endpoints are answering; **it does not prove the primary is healthy or quorum peer connectivity works**.

### 25.2. Read master state across three observers

```bash
redis-cli -p 26379 SENTINEL MASTER mymaster
redis-cli -p 26380 SENTINEL MASTER mymaster
redis-cli -p 26381 SENTINEL MASTER mymaster
```

Build a comparison table: `flags`, `last-ok-ping-reply`, `down-after-milliseconds`, `quorum`, `num-other-sentinels`, and `config-epoch`. Include timestamps when reading.

### 25.3. Check reachable quorum and majority

```bash
redis-cli -p 26379 SENTINEL CKQUORUM mymaster
redis-cli -p 26380 SENTINEL CKQUORUM mymaster
redis-cli -p 26381 SENTINEL CKQUORUM mymaster
```

Expected in a healthy lab: the command reports enough usable Sentinels to reach quorum and majority. If `NOQUORUM`, record the error and inspect peer connectivity; **do not** shut down services or lower quorum just to "experiment."

### 25.4. Inspect peers, replicas, and logical primary

```bash
redis-cli -p 26379 SENTINEL SENTINELS mymaster
redis-cli -p 26379 SENTINEL REPLICAS mymaster
redis-cli -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
```

Cross-check the primary address returned by Sentinel against `ROLE`/`INFO replication` on the data node; never assume the Redis primary is always at `127.0.0.1:6379`.

### 25.5. Listen for events without inducing faults

```bash
redis-cli -p 26379 PSUBSCRIBE '+sdown' '-sdown' '+odown' '-odown' '+switch-master'
```

Seeing no new events in a healthy lab is normal. Observing a real failure event requires a separate approved drill on isolated infrastructure; this lesson does not ask you to run `DEBUG SLEEP` or kill the primary.

### 25.6. Clean up data

Read-only commands create no keys, so **no deletion is needed**. If you ran the Jedis example and wrote a lab key, only on the test primary:

```redis
UNLINK lab:sentinel:004:demo
```

Do not run `FLUSHDB`/`FLUSHALL`, delete Sentinel configs, or change roles for cleanup.

## 26. Case Exercises

**Scenario A — One Sentinel cannot see the primary:** Three Sentinels, quorum=2; S1 SDOWN, S2/S3 see P up. Conclusion: **not ODOWN** and no failover from S1 alone.

**Scenario B — Two Sentinels see down together:** Three Sentinels, quorum=2; S1/S2 SDOWN and can communicate with each other. Can reach **ODOWN**. If majority 2/3 and a good replica exist, failover **can** proceed; P is not necessarily physically dead.

**Scenario C — Five Sentinels split on network:** Quorum=2; S1/S2 SDOWN and can only reach each other. Can reach ODOWN, **lacks 3/5 majority**, no valid leader authorization.

**Scenario D — High quorum:** Five Sentinels, quorum=4; three see P down. **Not ODOWN** because four judgments are needed, even though three is a majority.

**Scenario E — ODOWN exists but all replicas are down:** Leader election allowed, yet no suitable replica; **failover cannot complete** until an eligible candidate exists.

**Scenario F — SDOWN cleared:** S1 `+sdown` then `-sdown`, no `+odown`. That could be a temporary disconnect, not proof of promotion.

**Scenario G — CKQUORUM OK, no replicas:** Control plane has quorum and majority, yet **data plane has no promotion candidate**, so HA cannot be declared complete.

**Scenario H — Failover succeeded, writes vanished:** New replica lacked ACKed writes from old primary due to async replication. Sentinel may have operated properly; RPO policy, backups, and idempotency are needed.

## 27. Mistakes to Avoid

| Mistake | Consequence | Correction |
| --- | --- | --- |
| Treating `+sdown` as primary dead | Wrong failover intervention | SDOWN is only a local observation |
| Treating `+odown` as promotion complete | Reporting recovery prematurely | Track majority, replica, and switch-master |
| Treating Sentinel quorum as two replica ACKs | Confusing HA with durability | Quorum counts Sentinels judging down |
| Setting quorum 1 to bypass missing majority | Minority still lacks failover authority | Restore peers/majority properly |
| Thinking replicas have ODOWN | Wrong state machine | Only the primary has ODOWN |
| Reading one Sentinel and generalizing to all | Missing network partitions | Compare observers and timestamps |
| Thinking `CKQUORUM OK` means primary healthy | Flawed health check | Inspect data nodes and roles |
| Thinking `num-other-sentinels` means healthy peers | Missing unreachable peers | Combine CKQUORUM and networking |
| Thinking down-after is exact primary-switch time | Wrong RTO estimate | Include quorum/election/promotion |
| Assuming `-LOADING` is always an invalid PING | Misclassifying SDOWN | Sentinel accepts LOADING for PING |
| Packing 3 Sentinels on one VM | Single fault hits all | Separate fault domains |
| Using manual failover as routine test command | Outage/data divergence | Execute only per approved runbook |
| Java pinned to old primary IP | READONLY/timeouts after failover | Sentinel-aware client |
| Retrying `INCR` after any timeout | Potential double count | Idempotency/reconciliation |
| Thinking Sentinel guarantees zero write loss | Risk of losing ACKed writes | Understand async replication and RPO |
| Using Sentinel for Redis Cluster HA | Wrong model | Redis Cluster has its own failover |

## 28. Self-Check Questions

**Q1.** Is SDOWN the judgment of one or multiple Sentinels? Is quorum required for SDOWN to appear?

**Q2.** Why is ODOWN called objective yet does not prove the primary is physically powered off?

**Q3.** Does ODOWN apply to primaries, replicas, and peer Sentinels, or only one type?

**Q4.** What does `down-after-milliseconds=30000` measure? Does a valid PING every 29 seconds trigger SDOWN?

**Q5.** Name two PING responses other than `PONG` that Sentinel still considers valid.

**Q6.** Three Sentinels, quorum=2, one Sentinel marks P SDOWN. Can failover start immediately?

**Q7.** Five Sentinels, quorum=2, S1/S2 reach ODOWN but can only talk to each other. What condition is missing?

**Q8.** Five Sentinels, quorum=4, three Sentinels mark P SDOWN. Is ODOWN reached?

**Q9.** At which phase do quorum and majority differ?

**Q10.** What can prevent failover after ODOWN has been reached?

**Q11.** What condition does `SENTINEL CKQUORUM` check? Does it prove the primary is failing?

**Q12.** How do `SENTINEL MASTER` and `SENTINEL SENTINELS` differ in what they show?

**Q13.** Why is `num-other-sentinels=2` not proof that two peer Sentinels are healthy?

**Q14.** If `+sdown` is followed by `-sdown` without `+odown`, how should you interpret it?

**Q15.** Should an SDOWN replica be chosen by the leader for promotion?

**Q16.** Redis Sentinel improves availability, but does it guarantee zero loss of primary-ACKed writes?

**Q17.** Why does `WAIT` not replace business idempotency or backups?

**Q18.** What should a Jedis client do when a primary is changed by Sentinel?

**Q19.** Should you call `SENTINEL FAILOVER` just to inspect current state?

**Q20.** When Sentinel enters TILT, what kind of fault should you check?

### Suggested Answers

1. A single Sentinel individually; no quorum required.
2. Based solely on observations from enough Sentinels; a network partition can hide a live primary.
3. ODOWN is **primary only**.
4. Continuous interval without valid PINGs; receiving one early enough avoids SDOWN.
5. `-LOADING`, `-MASTERDOWN`.
6. No, quorum not met.
7. Lacks 3/5 majority to authorize a leader.
8. Not yet, quorum 4 is required.
9. Quorum is for ODOWN; majority/epoch is for electing a failover leader.
10. Lacking majority, no good replica, promotion error/timeout.
11. Ability to achieve quorum/majority, not primary status.
12. Logical primary state versus list of peer Sentinels.
13. Those are known peers, which may be disconnected.
14. One observer lost and regained connectivity; does not prove failover occurred.
15. No, an SDOWN replica is unsuitable for promotion.
16. No, replication is asynchronous.
17. The ACKing replica may not be promoted; failover/timeout/rollbacks outside Redis still exist.
18. Use a Sentinel-aware connection, refresh topology, and handle unknown outcomes.
19. No, that is an intrusive role-changing command.
20. Clock/host pause/time discontinuity and Redis/Sentinel logs.

## 29. Pre-Production Checklist for Sentinel

| Item | Condition to verify | Evidence |
| --- | --- | --- |
| Sentinel count | Majority survives faults in failure model | Topology diagram |
| Placement | Distributed across fault domains, no shared VM/network | Placement review |
| Quorum | Fits Sentinel count and desired sensitivity | `SENTINEL MASTER` |
| Down detection | Threshold balances false positives and RTO | Staging failover test |
| Peer discovery | Correctly knows peer Sentinels | `SENTINEL SENTINELS` |
| Quorum health | Can achieve quorum and majority | `SENTINEL CKQUORUM` |
| Replica candidates | Non-SDOWN, promotable replica exists | `SENTINEL REPLICAS` |
| TLS/ACL | Sentinel↔Redis and Sentinel↔Sentinel have proper rights | Security/network test |
| Event monitoring | Collect +sdown/+odown/+switch-master from all observers | Centralized logs |
| Client | Java reconnects per logical primary | Jedis Sentinel integration test |
| Durability | Write-loss risk of async replication accepted | RPO, AOF/RDB, recovery |
| Idempotency | No duplicate effects on timeout/failover | OperationId tests |
| Backups | Independent copies, restorable | Restore drill |
| TILT/clock | Host time stable and alerted | NTP/time sync metrics |
| Runbook | Manual intervention has clear ownership | SRE approval |
| Validation | Rehearsed staging partition, lag, and failover | Test records |

## References

- [Redis Sentinel — HA, SDOWN/ODOWN, quorum, election, and events](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)
- [Redis Sentinel commands and operations](https://redis.io/docs/latest/management/sentinel/)
- [Redis SENTINEL CKQUORUM — check quorum and majority](https://redis.io/docs/latest/commands/sentinel-ckquorum/)
- [Redis SENTINEL MASTER](https://redis.io/docs/latest/commands/sentinel-master/)
- [Redis SENTINEL SENTINELS](https://redis.io/docs/latest/commands/sentinel-sentinels/)
- [Redis SENTINEL REPLICAS](https://redis.io/docs/latest/commands/sentinel-replicas/)
- [Redis SENTINEL GET-MASTER-ADDR-BY-NAME](https://redis.io/docs/latest/commands/sentinel-get-master-addr-by-name/)
- [Redis SENTINEL IS-MASTER-DOWN-BY-ADDR](https://redis.io/docs/latest/commands/sentinel-is-master-down-by-addr/)
- [Redis replication — async replication and data-loss risks](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis WAIT — replica ACK without strong consistency](https://redis.io/docs/latest/commands/wait/)
- [Redis WAITAOF — fsync confirmation](https://redis.io/docs/latest/commands/waitaof/)
- [Redis Cluster specification — separate failover](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis Jedis — Java connections and clients](https://redis.io/docs/latest/develop/clients/jedis/)
- [Redis Pub/Sub — notifications without replay](https://redis.io/docs/latest/develop/pubsub/)
- [Redis server errors — NOQUORUM and other errors](https://redis.io/docs/latest/develop/reference/errors/all/redis/)

**Key takeaway:** **SDOWN** is each Sentinel's **local** judgment when it receives no valid PING within `down-after-milliseconds`. **ODOWN** is the judgment that the **primary** is down according to enough Sentinels configured in `quorum`. **Failover** additionally requires **a majority authorizing a leader**, selecting a suitable replica, and completing the role change. "Objective" means enough observers share the assessment—**not a guarantee the physical primary is powered off**. Sentinel improves availability but **does not eliminate the risk of losing acknowledged writes** under asynchronous replication; applications still need RPO planning, persistence, backups, idempotent retries, and multi-perspective observability.
