# Quorum, Majority, and Failover Decision Conditions in Redis Sentinel

## 1. The Problem: Three Sentinels, Only Two See the Primary

Suppose a Java application uses Redis to store login sessions, counters, course caches, and several states requiring high availability. Redis is deployed as **one primary and two replicas**, monitored by **three Sentinel processes** placed on different hosts/failure zones.

~~~text
        +------------------------+
        | Java application       |
        | Sentinel-aware client  |
        +-----------+------------+
                    |
       query current primary via Sentinel
                    |
      +-------------+-------------+
      |             |             |
  Sentinel S1   Sentinel S2   Sentinel S3
      |             |             |
      +-------------+-------------+
                    |
            Redis primary P
             /            \
        replica R1       replica R2
~~~

Eventually, a network partition occurs: S1 and S2 can no longer reach P; S3 can still access P. S1 and S2 may jointly conclude P is unavailable from their vantage point. Yet **is that enough to promote R1 to the new primary?** The answer depends on several conditions: configured `quorum`, known Sentinels, leader votes in each epoch, inter-Sentinel connectivity, and the presence of an eligible replica.

If you only remember "quorum = 2 means two Sentinels can switch the primary on their own," your design will easily fail when scaling to five Sentinels or encountering a network partition.

This lesson belongs to the **Sentinel** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` service. It connects directly to replication, persistence, Redis Cluster, Java connection management, String/Hash/Set/Sorted Set/Streams data, and write-loss risks during failover.

### Learning Objectives

After this lesson, you will be able to:

1. Describe Sentinel's role and the difference between **data primary/replicas** and **monitoring Sentinels**.
2. Explain `SDOWN` (subjectively down) and `ODOWN` (objectively down).
3. Distinguish **failure-detection quorum** from **majority to elect the failover coordinator**.
4. Calculate minimum votes for 1, 2, 3, and 5 Sentinel examples.
5. Understand why `CKQUORUM` reporting OK still does not guarantee failover will succeed.
6. Describe epochs, leader votes, and replica selection/promotion steps.
7. Analyze network partitions, Sentinel loss, replica loss, and consistency limits during failover.
8. Configure/plan a Sentinel group, inspect with redis-cli, and integrate Java/Jedis.
9. Design a controlled lab with monitoring metrics and acceptance criteria.
10. Know when Sentinel cannot replace synchronous replication or durable transactions.

## 2. What Problems Does Sentinel Solve?

Redis Sentinel is a monitoring and **high availability** coordination system for a Redis primary–replica model. A Sentinel group can provide:

- **Monitoring:** checks primaries, replicas, and peer Sentinels.
- **Notification:** emits state events for observability.
- **Automatic failover:** coordinates selecting a replica as the new primary when conditions allow.
- **Configuration provider:** lets clients look up the current primary address via a logical service name.

Sentinel **does not**:

- Act as a node storing application data copies in place of Redis replicas.
- Persist every write via a majority-commit protocol like a consensus database.
- Shard data like Redis Cluster.
- Guarantee every write previously acknowledged by the primary survives failover.
- Execute transactions across Redis and SQL/other databases.
- Recover a primary if **no eligible replica** exists to promote.

### 2.1. Distinguishing the two node sets

| Node set | Role | Participates in Sentinel leader election? | Holds Redis data? |
|---|---|---|---|
| Redis primary | Handles most write operations | Not a Sentinel voter | Yes |
| Redis replica | Replicates data from primary | Not a Sentinel voter | Yes |
| Sentinel S1 | Monitors, votes/coordinates | Yes | Does not hold application dataset |
| Sentinel S2 | Monitors, votes/coordinates | Yes | Does not hold application dataset |
| Sentinel S3 | Monitors, votes/coordinates | Yes | Does not hold application dataset |

**Three Redis data nodes do not equal three Sentinel votes.** Likewise, three Sentinels do not mean a write has been acknowledged by three data copies.

### 2.2. Monitored master name

Sentinel manages a primary by a logical name, such as `mymaster` or `redis-course-master`. This is **a name used in configuration and discovery**, not a Redis key in the dataset.

Example:

~~~text
sentinel monitor mymaster 10.0.10.11 6379 2
~~~

In this line:

- `mymaster`: monitored service name.
- `10.0.10.11` and `6379`: initial primary address.
- `2`: the **ODOWN detection quorum** for that configuration.

The trailing number is **not** the replica count, primary count, running Sentinel count, or always sufficient votes for leader election.

## 3. Two Levels of Failure Assessment: SDOWN and ODOWN

### 3.1. SDOWN — one Sentinel locally judges a node unavailable

`SDOWN` (*subjectively down*) is a Sentinel's **local** judgment about a Redis node or another Sentinel. It is based on observing responsiveness/reachability over a sufficient duration per the `down-after-milliseconds` configuration and Redis Sentinel detection logic.

Example:

~~~text
S1 does not receive a valid response from primary P
→ after configured down-after threshold
→ S1 marks P as SDOWN

S2 can still reach P
→ S2 does not yet mark P as SDOWN
~~~

Two Sentinels can hold different assessments at the same time due to network partitions, packet loss, scheduling, timeouts, or system load.

**SDOWN is not objective proof that the Redis primary process has died.** It may still be running and accepting writes from clients on another side of the network.

### 3.2. ODOWN — enough Sentinels agree the primary is down

`ODOWN` (*objectively down*) for a primary is established when a Sentinel observes that **enough Sentinels agree the primary is unavailable per the configured quorum**. Collecting assessments uses Sentinel-to-Sentinel communication, such as querying master-down status over the Sentinel protocol.

With quorum 2:

~~~text
S1: P SDOWN
S2: P SDOWN
S3: P not SDOWN

Two Sentinels agree → ODOWN can be reached from the group holding that view
~~~

ODOWN is a **condition identifying that the master needs failover**, and does not automatically mean a replica has been promoted. Redis Sentinel still needs an authorized coordinator and an eligible replica.

### 3.3. Rule of thumb

~~~mermaid
flowchart TD
    A["One Sentinel sees primary unresponsive"] --> B["SDOWN: local judgment"]
    B --> C{"Enough down judgments for quorum?"}
    C -- "No" --> D["ODOWN not yet established"]
    C -- "Yes" --> E["ODOWN: failure confirmed by group"]
    E --> F{"Leader authorized by majority?"}
    F -- "No" --> G["No automatic failover"]
    F -- "Yes" --> H{"Promotable replica available?"}
    H -- "No" --> I["Failover does not complete"]
    H -- "Yes" --> J["Promote and update configuration"]
~~~

### 3.4. Only the primary uses ODOWN to trigger failover

Sentinel also monitors replicas and peer Sentinels, but the `ODOWN` confirmation concept that triggers failover **applies to the monitored primary**. Do not assume every replica SDOWN triggers a new primary election.

For example: R1 is unreachable, P is healthy, R2 keeps syncing. Sentinel logs/monitors R1, and **does not** switch the primary just because one replica lost connectivity.

## 4. Quorum: Threshold to Accept a Failure Assessment

Suppose the Sentinel group is configured as:

~~~text
sentinel monitor mymaster 10.0.10.11 6379 2
~~~

Quorum `Q=2` means two Sentinels must agree on the primary's unavailability to satisfy the ODOWN condition under Redis's mechanism.

### 4.1. Quorum is not "how many machines can be lost"

This is a common confusion:

> "Quorum is 2, so the system can tolerate losing 2 Sentinels."

**False.** Quorum is the threshold of down assessments, not the definition of allowed failures.

The number of reachable Sentinels, the number of discovered/known Sentinels, and the **majority needed for leader election** determine whether failover can be authorized.

### 4.2. Trade-offs of low vs. high quorum

| Quorum | Relative advantage | Risk / trade-off |
|---|---|---|
| Low, e.g., 1/3 | Easy to reach ODOWN | A single Sentinel misreading network state can establish down; still requires leader majority to fail over |
| Balanced, e.g., 2/3 | Two observations agree before ODOWN | When only one Sentinel sees the fault, ODOWN is not reached |
| High, e.g., 4/5 | Requires many observers to agree on down | When some Sentinels are isolated, failover may not start |
| Equal to total, e.g., 5/5 | Confirms down only when all five agree | Losing one Sentinel or its assessment can block quorum |

Choose quorum not merely to "fail over fastest," but according to topology and the risk of false failover versus downtime.

### 4.3. Quorum is configured **per logical primary**

A single Sentinel can monitor multiple logical primaries with separate `sentinel monitor` directives. Quorum is set **per monitored master name**, not as a global number across all Redis data nodes.

If `course-master` has quorum 2 and `report-master` has quorum 3, do not mix votes between those two master groups. Each configuration maintains its own state and failover epoch.

## 5. Majority: Condition to Authorize a Failover Leader

### 5.1. Majority formula

Suppose `N` Sentinels are **known** by the system in the group monitoring a primary; the majority vote count is:

\[
M(N) = \left\lfloor\frac{N}{2}\right\rfloor+1.
\]

Examples:

| Known Sentinels N | M for majority |
|---:|---:|
| 1 | 1 |
| 2 | 2 |
| 3 | 2 |
| 4 | 3 |
| 5 | 3 |
| 6 | 4 |
| 7 | 4 |

This is the majority of the **Sentinel voter set**, **not** the number of live Redis replicas.

### 5.2. Quorum for ODOWN; majority to elect a leader

For automatic failover to proceed, distinguish two gates:

1. **Failure detection:** sufficient primary-down judgments per quorum `Q`.
2. **Authorization:** a candidate Sentinel leader must be elected by a **majority** of known Sentinels in the relevant epoch, preventing multiple nodes from coordinating conflicting failovers.

If the required quorum exceeds the majority, enough opinions are still needed to reach ODOWN quorum. From a minimum-capacity viewpoint, the count condition can be summarized as **satisfying both `Q` and `M`**; `max(Q, M)` is a useful headcount check, **not** a shortcut bypassing leader election, timeouts, or replica state.

### 5.3. Scenarios with three and five Sentinels

| N | Q | ODOWN reached when | Majority needed for authorization | Conclusion |
|---:|---:|---:|---:|---|
| 3 | 1 | 1 down judgment | 2 leader votes | Sensitive detection, still requires majority vote |
| 3 | 2 | 2 down judgments | 2 leader votes | Common HA configuration |
| 3 | 3 | 3 down judgments | 2 leader votes | Requires all to agree on ODOWN, easily loses liveness |
| 5 | 2 | 2 down judgments | 3 leader votes | **ODOWN insufficient for failover** when only 2 Sentinels are present |
| 5 | 3 | 3 down judgments | 3 leader votes | Quorum and majority share the same threshold |
| 5 | 4 | 4 down judgments | 3 leader votes | Even with 3 leader votes, 4 down judgments are still required |
| 5 | 5 | 5 down judgments | 3 leader votes | Losing one member can prevent ODOWN |

**Important example:** five Sentinels, `Q=2`. When only two Sentinels observe the primary missing and can communicate only with each other, two Sentinels can suffice for `ODOWN` **but lack the three-vote majority to authorize a failover**. Redis will not substitute quorum 2 for majority 3.

### 5.4. Why is an odd number of Sentinels usually chosen?

Under majority voting, three Sentinels have majority 2; four Sentinels have majority 3. Adding a fourth Sentinel may not improve election fault tolerance compared to three Sentinels placed across proper failure domains.

However, odd counts are just a simple design rule. **Independent failure distribution** is what matters: placing all three Sentinels on the same host or a single switch provides no survivability against losing that host/switch.

### 5.5. Understand "known Sentinels"

Sentinels can **automatically discover peer Sentinels** monitoring the same master via communication, typically using the `__sentinel__:hello` channel. The list of known nodes is dynamic state, not simply the number of `sentinel monitor` lines in one machine's file.

When a Sentinel becomes unreachable, it is not immediately removed from the known voter set of the remaining Sentinels. Therefore, never compute majority from the count **currently shown online on a dashboard** and conclude "only one Sentinel left, so majority is now 1."

In a real incident, check discovery state and Sentinel lists on **multiple nodes**, since nodes may see an inconsistent picture during a network fault window.

## 6. Failover Decision Is a Multi-Condition Process

### 6.1. Viewing the chain of conditions

~~~mermaid
flowchart TD
    A["Primary shows signs of unresponsiveness"] --> B["Local Sentinel marks SDOWN"]
    B --> C{"Quorum judges primary down?"}
    C -- "No" --> C1["Continue monitoring, no ODOWN"]
    C -- "Yes" --> D["ODOWN"]
    D --> E["Open leader election round by epoch"]
    E --> F{"Candidate wins majority votes?"}
    F -- "No" --> F1["Wait/retry another epoch per mechanism"]
    F -- "Yes" --> G["Leader authorized"]
    G --> H{"Replica meets selection criteria?"}
    H -- "No" --> H1["Failover fails/waits, no new primary"]
    H -- "Yes" --> I["Instruct replica to switch to primary"]
    I --> J{"Promotion confirmed successful?"}
    J -- "No" --> J1["Timeout/continue failover mechanism"]
    J -- "Yes" --> K["Reconfigure remaining replicas"]
    K --> L["Publish new config by epoch"]
    L --> M["Clients discover new primary"]
~~~

This is a conceptual diagram and does not detail every internal state machine or every retry/timeout case.

### 6.2. Leader election by configuration epoch

Redis Sentinel uses an **epoch/term** mechanism to manage election rounds and new failover configurations:

- Sentinels can nominate/authorize one Sentinel to coordinate a failover in an epoch.
- Leader votes are tied to an epoch to limit multiple candidates from simultaneously winning coordination authority.
- A majority-authorized Sentinel leader coordinates replica selection, promotion, and configuration broadcast.
- After failover, the new primary configuration carries a **configuration epoch** to distinguish newer configurations from older ones during Sentinel exchanges.

Epoch is **not** a version number for all Redis data writes and does not turn Redis replication into a majority-consensus log.

### 6.3. Elected leader ≠ successful replica promotion

Even when quorum and leader election succeed, failover also depends on:

- At least one suitable replica not marked down or excluded.
- The replica being fresh enough, in an acceptable replication state, and not configured out of selection.
- The Sentinel leader being able to send the promotion command and receive confirmation within timeout.
- The Redis replica being able to assume the primary role without infrastructure/ACL errors.
- Other replicas being reconfigured to follow the new primary.
- Clients switching addresses/connections properly and handling old connections safely.

Thus, `CKQUORUM` returning OK only confirms part of the conditions at check time and **does not prove every subsequent failover step will succeed**.

## 7. Which Replica Is Chosen as the New Primary?

Once failover is authorized, Sentinel looks through available replicas to choose a candidate. Not every replica is suitable.

### 7.1. Selection factors

Sentinel may evaluate:

- Whether the replica is still responsive with a usable connection state.
- Duration of disconnection from the primary, lag, or replication state.
- `replica-priority`: a value of 0 means **do not select that replica for promotion**.
- Replication offset: relative up-to-dateness of the replica.
- Other ordering/tie-breaker criteria based on replica info and implementation.

In many Redis versions, replicas with a lower **positive numerical** priority are preferred when other conditions are met; at equal priority, a replica with a higher offset is generally preferred. However, final selection still follows the specific Redis algorithm and version.

### 7.2. Candidate table example

| Replica | replica-priority | Status | Remarks |
|---|---:|---|---|
| R1 | 100 | Connected, low lag | Potentially eligible |
| R2 | 0 | Connected | **Not chosen for promotion** due to priority 0 |
| R3 | 50 | Disconnected long | Good priority but may be disqualified by state |
| R4 | 200 | Connected, low lag | Candidate if conditions are met |

You cannot conclude R3 definitely wins just because 50 is less than 100. Sentinel checks eligibility first, then ranks promotable candidates.

### 7.3. Without a suitable replica, failover cannot complete

Suppose all three Sentinels are alive and elect a leader successfully, but:

- No replica is configured; or
- All replicas are offline/ineligible; or
- All replicas have `replica-priority 0`.

Then Redis Sentinel **cannot conjure a new data copy out of thin air** to serve clients. Quorum/majority cannot substitute for a replica holding real state.

### 7.4. Write loss due to asynchronous replication

Redis replication is normally **asynchronous**. Example:

~~~text
T0  Client → primary P: INCR counter   → P returns "101"
T1  P loses power before write reaches R1/R2
T2  Sentinel detects, reaches ODOWN, and elects leader
T3  R1 is promoted as new primary
T4  Client reads counter on R1 → may see "100"
~~~

This can still happen even if:

- Three or five Sentinels exist.
- Both quorum and majority are met.
- Promotion succeeds from an HA standpoint.

Therefore **Sentinel quorum is an observation/coordination quorum**, not confirmation that a data write was durably saved by a majority of replicas.

You must combine RDB/AOF persistence, replication strategy, backups, latency awareness, reconciliation, and an authoritative data source. Mechanisms such as `WAIT` or `min-replicas-to-write`/`min-replicas-max-lag` can reduce certain risk windows as configured, but **do not create absolute consistency guarantees across every failure**.


## 8. Network Partition Scenarios: Why ODOWN Occurs Without Failover?

### 8.1. Five Sentinels, quorum 2, 2–3 partition

Suppose five Sentinels have discovered each other and monitor the same `mymaster`:

~~~text
                       Network partition
       +--------------------------------+     +----------------------+
       | Zone A                         |  X  | Zone B               |
       | S1, S2                         |  X  | S3, S4, S5           |
       | Cannot reach primary P         |  X  | May still see P      |
       +--------------------------------+     +----------------------+

Config: N=5; Q=2; majority=3
~~~

**Zone A (S1, S2):**

- If both see P unresponsive long enough, this side can reach **ODOWN** under quorum 2.
- Yet S1/S2 can reach only two votes, **short of the majority of 3** out of five known Sentinels.
- Zone A cannot unilaterally proceed with a majority-authorized failover merely because it has two down judgments.

**Zone B (S3, S4, S5):**

- This side can reach a majority of three Sentinels.
- Yet if they still see P healthy, there is **no reason to reach ODOWN** and promote a replica.
- If they also genuinely lose P, they still need down quorum and the leader election and replica selection steps.

These are two **conceptually independent conditions**: seeing the primary down is not enough votes to elect a leader; having enough voters to elect a leader is not enough to judge the primary down.

### 8.2. Three Sentinels, quorum 2, 2–1 partition

~~~text
S1 ---- S2       |       S3 ---- P
  both see P down |        sees P up
                  |
                partition
~~~

If S1/S2 have quorum 2, reach majority 2, and have an eligible replica, they **can coordinate a failover**. Meanwhile, P on S3's side may still be running and even accepting writes from some clients if not blocked.

This is why **Sentinel HA does not mean perfect fencing against the old primary**. After a partition, there may be a period when clients on two sides see different primaries. Redis/Sentinel has mechanisms to adjust configuration when the network recovers, but cannot guarantee every client operation on the old primary will be reconciled without data loss.

For sensitive data, consider:

- Using a Sentinel-aware client that always resolves the current primary address and refreshes connections after failover.
- Controlling old connection lifetimes and bounded retries.
- Configuring `min-replicas-to-write` and `min-replicas-max-lag` appropriately to reduce the chance of an isolated primary continuing to accept writes (without eliminating the window completely).
- Having idempotency/reconciliation against an authoritative source.
- Placing Sentinels across fault domains and designing networks to avoid asymmetric partitions.

### 8.3. What can a single Sentinel's misobservation lead to?

With `N=3`, `Q=1`, just one Sentinel losing connectivity to the primary can create an ODOWN judgment. However, for a leader to start automatic failover, a majority of the known Sentinel group is still required. If other Sentinels still view the primary as healthy, election state and behavior depend on actual votes and assessments; **do not assume quorum 1 will always immediately switch the primary**.

A low quorum makes the system more sensitive to local observation errors, so it should be chosen via fault-injection testing rather than simply wanting fast detection.

### 8.4. What if quorum is set higher than majority?

With `N=5, Q=4`:

- A group of three Sentinels can reach each other to elect a majority.
- Yet if only three Sentinels judge the primary down, **that is short of Q=4 to establish ODOWN**.
- Therefore, failover does not automatically start from just three nodes, even though three is a majority.

This illustrates: **majority does not override the quorum requirement**.

## 9. Sentinel Configuration and Related Thresholds

### 9.1. Lab example with three independent Sentinels

Suppose the Redis primary is at `10.0.10.11:6379` and two other replicas are configured to follow it. Three Sentinel processes have corresponding configs on **three different hosts/fault domains**, with the same master name and quorum threshold:

~~~text
# sentinel.conf on host S1
port 26379
sentinel monitor mymaster 10.0.10.11 6379 2
sentinel down-after-milliseconds mymaster 10000
sentinel failover-timeout mymaster 180000
sentinel parallel-syncs mymaster 1
~~~

~~~text
# sentinel.conf on host S2
port 26379
sentinel monitor mymaster 10.0.10.11 6379 2
sentinel down-after-milliseconds mymaster 10000
sentinel failover-timeout mymaster 180000
sentinel parallel-syncs mymaster 1
~~~

~~~text
# sentinel.conf on host S3
port 26379
sentinel monitor mymaster 10.0.10.11 6379 2
sentinel down-after-milliseconds mymaster 10000
sentinel failover-timeout mymaster 180000
sentinel parallel-syncs mymaster 1
~~~

These blocks are **configuration examples**, omitting ACL/TLS, authentication, protected mode, bind/network routing, or replication config on Redis data nodes. Do not copy them verbatim into production.

Directives:

| Directive | Purpose | Should not be misunderstood as |
|---|---|---|
| `sentinel monitor mymaster host port 2` | Monitors initial primary and sets quorum 2 | Two mandatory replicas, or two votes enough for leader |
| `down-after-milliseconds ... 10000` | Threshold for local unresponsive-node detection | Guarantee failover completes in exactly 10 seconds |
| `failover-timeout ... 180000` | Timeout parameter for failover phases/retries | A single deadline guaranteeing the entire task |
| `parallel-syncs ... 1` | Replicas reconfigured concurrently to the new primary in the relevant phase | Number of agreeing Sentinels or required replicas |
| `port 26379` | Redis Sentinel service port | Data primary port (commonly 6379) |

### 9.2. Sentinel must be able to rewrite its configuration

Redis Sentinel **requires write access to the Sentinel configuration file** for metadata/configuration updates it manages, such as topology, epochs, and the new primary after failover. A read-only sentinel.conf or non-writable volume configuration can cause Sentinel to behave unexpectedly across restarts.

In production, verify:

- The service user has write permission to the config path without overly permissive modes.
- The file sits on an appropriate volume and container recreation does not wipe critical metadata.
- Backup/config management does not continuously overwrite the updated config with an old primary copy.
- Sentinel members can discover each other and record new epochs/configs.
- Restart mechanisms preserve version/role and do not spin up multiple Sentinels sharing the same identity.

Do not simply deploy an immutable config file and assume Sentinel will maintain adjustments permanently.

### 9.3. Redis Sentinel needs connectivity and permissions

Beyond Sentinel seeing the primary, you need:

- Sentinel ↔ Redis primary/replicas reachable over the appropriate network.
- Sentinel ↔ Sentinel exchanging information, discovering each other, and establishing quorum/leader.
- Redis replicas configured properly for replication and eligible for promotion.
- Appropriate ACL/authentication permissions for Sentinel to manage Redis in the running Redis version.
- When TLS is used, endpoint names/certificates and ports configured consistently.
- With NAT/containers, addresses advertised by nodes reachable by other nodes.

A Sentinel instance may report running, yet if network/ACL blocks communication with other Sentinels, **that does not mean the group will reach majority**.

### 9.4. Be careful with sensitive parameters

`down-after-milliseconds` too low easily produces SDOWN from pauses/packet loss. Too high delays incident detection. `failover-timeout` too low on slow networks can cause unstable retries; too high can unnecessarily delay recovery.

Do not pick values by guesswork. Measure Redis/server latency, network jitter, failover rehearsals, and SLAs. Numbers in examples are starting points for testing, **not universal optimal settings**.

## 10. Commands to Observe Quorum, Majority, and Discovery

### 10.1. Connect to Sentinel on the right port

In a lab with three Sentinels:

~~~bash
redis-cli -h 10.0.20.11 -p 26379
~~~

Here `26379` is the Sentinel port. `SENTINEL ...` commands run on a connection to **Sentinel**, not the normal Redis primary port `6379`.

When TLS/auth is enabled, supply the environment's required flags and permissions. Never record secrets in command logs, tickets, or training docs.

### 10.2. SENTINEL CKQUORUM

~~~redis
SENTINEL CKQUORUM mymaster
~~~

This command checks whether the queried Sentinel currently has state/information allowing it to reach **quorum** and **majority failover authorization capability** under the Sentinel model at that instant.

A successful response may resemble:

~~~text
+OK ... usable Sentinels. Quorum and failover authorization can be reached
~~~

Conversely, an error response may indicate missing quorum or majority. **Do not assume the Sentinel count listed in the output matches all expected Sentinels from your architecture diagram**: inspect discovery and deployment inventory.

Specifically, `CKQUORUM` succeeding **does not** mean:

- The primary is down.
- ODOWN has been established.
- An eligible replica exists to promote.
- A failover has completed.
- Redis data is durable on replicas.
- Java clients have switched connections to a new primary.

CKQUORUM is a check of **decision-making capacity under current conditions**, not a simulation of an actual failover.

### 10.3. Inspecting primary and Sentinel lists

~~~redis
SENTINEL MASTERS
SENTINEL MASTER mymaster
SENTINEL SENTINELS mymaster
SENTINEL REPLICAS mymaster
SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
INFO sentinel
~~~

Commands serve distinct purposes:

| Command | Main content |
|---|---|
| `SENTINEL MASTERS` | Logical primaries monitored by Sentinel |
| `SENTINEL MASTER mymaster` | Status and config of one primary, possibly including flags, quorum, epoch |
| `SENTINEL SENTINELS mymaster` | Peer Sentinels known by this node |
| `SENTINEL REPLICAS mymaster` | Replicas discovered by Sentinel |
| `SENTINEL GET-MASTER-ADDR-BY-NAME mymaster` | Current primary address known by the queried Sentinel |
| `INFO sentinel` | Sentinel summary per server capability |
| `SENTINEL CKQUORUM mymaster` | Checks ability to reach quorum and failover authorization |

The legacy command name `SENTINEL SLAVES` may appear in older docs/logs; prefer the syntax supported by your actual version.

### 10.4. Reading flags and knowing when to be skeptical

A `SENTINEL MASTER mymaster` record may contain statuses/flags like `master`, `s_down`, `o_down` along with attributes for down-after, configuration epoch, and replica/Sentinel counts depending on version.

How to read:

- `s_down`: the queried Sentinel **itself sees** the primary down.
- `o_down`: the queried Sentinel has established down **by quorum**.
- `master` with a new address: primary config currently known by that Sentinel.
- `quorum`: configured threshold, not total election votes.
- `num-other-sentinels` or similar field: discovery data; cross-check every node.

Sentinels may temporarily return different primary addresses right after failover or partition. Inspect config epochs, propagation, and client behavior rather than jumping to conclusions from one node returning an old address.

### 10.5. Why not test SENTINEL FAILOVER in production?

~~~text
SENTINEL FAILOVER mymaster
~~~

This is an **intervention command** requesting a manual failover, not a status-reading command. Its behavior is defined separately and may not follow the same automatic ODOWN confirmation flow being studied.

Do not run it just to "see if there is enough quorum," especially in production. Use `SENTINEL CKQUORUM`, read commands, logs, and labs. Real failover tests belong only in staging with a runbook and proper approval.

## 11. From Failure Assessment to Failover Completion

### 11.1. Conceptual phases

A typical failover workflow passes through:

1. Sentinel detects primary unresponsive → local `SDOWN`.
2. Monitoring Sentinels exchange assessments → may establish `ODOWN` by quorum.
3. Sentinels open an epoch and elect a majority-authorized leader.
4. Leader chooses an eligible replica.
5. Requests the replica stop replicating from the old primary and become the new primary.
6. Waits for promotion confirmation.
7. Reconfigures remaining replicas to follow the new primary, respecting `parallel-syncs` and network capacity.
8. Publishes/propagates the new primary address and configuration epoch.
9. Clients reconnect or refresh master discovery, routing traffic to the new primary.

Each phase has its own timeouts and failure modes. Do not assume the entire process occurs atomically with respect to client requests.

### 11.2. Useful logs/events during investigation

When logging is enabled per Sentinel config, you may see meaningful event labels:

~~~text
+sdown
+odown
+new-epoch
+try-failover
+elected-leader
+selected-slave
+promoted-slave
+switch-master
-sdown
-odown
~~~

Exact event names and `slave`/`replica` terminology can vary by version. These are **illustrative keywords**, not logs from an executed failover. Some events may not appear in every incident.

How to analyze the timeline:

| Milestone | Questions to ask |
|---|---|
| `+sdown` | Which Sentinel saw the primary down, and after how long? |
| `+odown` | Which quorum and which Sentinels agreed? |
| `+new-epoch` | Was an epoch opened; were there overlaps/races? |
| `+elected-leader` | Which Sentinel received majority authorization? |
| `+selected-slave` | Which replica was chosen and why? |
| `+promoted-slave` | Was promotion confirmed? |
| `+switch-master` | Which address did the primary config switch to? |
| `-sdown` / `-odown` | When were the down judgments cleared? |

A `+odown` log without `+switch-master` is not necessarily a bug; there could be insufficient leader majority, no suitable replica, timeouts, or ACL/network errors.

### 11.3. Configuration epoch and stale info

Redis Sentinels exchange configuration by epoch. During a partition/failover, a node may hold stale primary info for a period of time. Upon receiving a valid newer configuration, Sentinel can update its own configuration.

However, clients may still hold an **old TCP connection to the old primary**. Even when Sentinel returns the new address, it does not guarantee old requests are seamlessly transferred, and clients may see timeouts, MOVED (not a Sentinel mechanism), READONLY, or unknown outcomes.

You must use a Sentinel-aware Redis client and a connection failover policy instead of hardcoding the initial primary's `IP:6379`.

## 12. "Enough Votes" Yet Failover Still Unusable

### 12.1. No promotable replica

N=3, Q=2, leader election succeeds, but both replicas are offline: **no promotion target**. You must recover at least one replica or follow a recovery plan per runbook.

### 12.2. Replica ineligible due to priority/staleness

The replica is online, yet `replica-priority 0` or disconnected from the primary too long: it can be excluded from selection. Distinguish election failures from replica eligibility failures.

### 12.3. ACL allows observation but blocks promotion commands

Sentinel may still PING/INFO Redis while lacking the permissions required to change roles/config during failover. Then ODOWN/leader success does not equal promotion success. ACL configuration, authentication, and replica control capability must be tested.

### 12.4. Failover completes but clients do not reconnect

`+switch-master` indicates configuration was changed by Sentinel. If the application retains the old primary endpoint, write errors or state divergence can persist. Refresh discovery, invalidate/replace pool connections, and monitor request errors.

### 12.5. Promoted replica lacks the latest writes

If the previous primary ACKed an unreplicated write, the new replica can hold older data. Availability failover succeeded, yet data correctness may require reconciliation against an event log/database.

### 12.6. Network partitions again after election

A successful leader election does not keep the network intact throughout promotion/reconfiguration. If the leader or target replica loses connectivity, timeouts/the failover state machine may need to retry according to Sentinel policy.

### 12.7. Summary across three success layers

| Layer | Question | Verification condition |
|---|---|---|
| **Decision** | Authorized to start failover? | ODOWN by quorum + majority leader |
| **Control plane** | New primary exists and config propagated? | Valid replica, promotion, reconfigure, config epoch |
| **Data/application** | Clients working and data accurate? | Discovery/reconnect, replication/persistence, invariants |

Do not call `CKQUORUM PASS` an `END_TO_END_FAILOVER_PASS`.

## 13. Designing Placement and Failure Domains for a Sentinel Group

### 13.1. Three Sentinels must sit in three truly distinct failure domains

An illustrative deployment might look like:

~~~text
Host/AZ A              Host/AZ B               Host/AZ C
Sentinel S1            Sentinel S2             Sentinel S3
Redis P                Redis R1                Redis R2
       \                  |                   /
        \-------- network & replication ------/
~~~

This is an illustrative layout, not a rigid rule tying one Sentinel to each Redis server. Sentinels can run separately if needed; the key is that **a single host/AZ failure does not simultaneously eliminate a majority of voters**.

If all three Sentinels run on one VM, losing that VM eliminates all votes. If placed on three hosts sharing one power domain, a power outage still takes down the whole group. Quorum/majority only matters when physical topology matches failure-domain assumptions.

### 13.2. Should you use three or five Sentinels?

| Criterion | Three Sentinels | Five Sentinels |
|---|---|---|
| Majority | 2 | 3 |
| Maximum voters lost while keeping majority? | 1 | 2 |
| Common quorum for testing | 2 | 2 or 3, depending on risk |
| Network, ACL, monitoring complexity | Lower | Higher |
| Fault tolerance when placed in proper failure domains | Suitable for many systems | Suitable for higher fault-tolerance needs |
| Risk if all on one host | Very high | Still very high |

The "tolerate losing one/two Sentinels" figure is **majority voting capacity** with a stable voter set, not a promise that failover always succeeds regardless of replicas and networking.

### 13.3. Do not confuse Sentinel quorum with Redis Cluster quorum

Redis Cluster uses its own mechanisms for hash-slot ownership, master/replica promotion, and operating when a majority of masters are lost. Redis Sentinel manages **one or more unsharded primary–replica groups under Sentinel**.

Do not take Sentinel voting rules and apply them directly to Redis Cluster slot migration, and do not run Sentinel to manage Redis Cluster as a replacement for Cluster's native failover mechanisms.

### 13.4. Monitor asymmetric failures as well

Cases include:

- Sentinel sees primary down while clients still reach the primary.
- Clients see Redis down while Sentinels can still reach it.
- Primary is alive, replicas lose replication, and there is no promotion candidate.
- Sentinels reach each other but cannot reach Redis data nodes.
- A subset of Sentinels has not discovered all peers or holds stale config.

Measure **from multiple vantage points**, never letting a single monitoring machine stand in for full system observability.


## 14. Java Client: Sentinel-Aware Discovery and Failover Handling

### 14.1. Why is hardcoding the primary address an HA design flaw?

If a Java service always uses:

~~~java
// Unsuitable if primary can change via Sentinel failover.
Jedis jedis = new Jedis("10.0.10.11", 6379);
~~~

then after Sentinel promotes R1 as the new primary, the application may continue connecting to the old P address. If P has become a replica, writes can be rejected; if P is partitioned and still accepts writes, the client may write to the old branch and cause inconsistency.

Instead of assuming a fixed primary IP, the application needs a **Sentinel-aware client** configured with the **logical master name** and the set of Sentinel endpoints.

### 14.2. Example using JedisSentinelPool

A common Jedis API style:

~~~java
import java.util.Set;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisSentinelPool;

public final class SentinelClientDemo {
    public static void main(String[] args) {
        String masterName = "mymaster";
        Set<String> sentinelAddresses = Set.of(
            "10.0.20.11:26379",
            "10.0.20.12:26379",
            "10.0.20.13:26379"
        );

        JedisSentinelPool pool =
            new JedisSentinelPool(masterName, sentinelAddresses);

        try {
            // Each business turn borrows an appropriate resource from the pool.
            try (Jedis jedis = pool.getResource()) {
                String current = jedis.get("app:lab:course:redis101");
                System.out.println("Current value = " + current);
            }
        } finally {
            pool.close();
        }
    }
}
~~~

This is a conceptual example on the Jedis API featuring `JedisSentinelPool`; exact constructors/configs may vary by Jedis version, TLS, ACL, and Redis topology. Real environments require connection pool settings, timeouts, usernames/passwords, and proper certificates, **without embedding secrets in source code**.

A Sentinel-aware pool can discover the new primary and switch connection targets, yet **does not guarantee in-flight requests during failover are safely replayed automatically**. You must still handle connection failures and business operation semantics.

### 14.3. Do not retry non-idempotent writes blindly

Example:

~~~text
Client sends INCR order:counter to P
P increments counter, but TCP reply is lost
Sentinel detects fault and R1 is promoted
Client does not know whether INCR was applied/replicated
~~~

Calling `INCR` again on R1 can increment twice if R1 already received the prior write; skipping the retry can drop an event if R1 did not. **You cannot decide exactly-once from a timeout exception alone**.

If every event must be processed once, use a `requestId`/idempotency record, a transaction at an authoritative source, or a business protocol supporting reconciliation. Sentinel quorum and majority do not provide message-level acknowledgments per write command.

### 14.4. Client discovery is an ongoing lifecycle

Clients should:

1. Contact an available Sentinel endpoint.
2. Query the master name with `SENTINEL GET-MASTER-ADDR-BY-NAME` or the library's equivalent API.
3. Connect to the primary currently known by Sentinel.
4. Refresh info/pools upon failover or topology-change notifications.
5. Handle transient errors, perform bounded retries, and re-evaluate business outcomes.

Do not hardcode a single Sentinel, because losing that endpoint can prevent the app from locating the new primary even when the group retains majority. Also never let the app connect directly to every Redis replica and treat all of them as writable.

### 14.5. Primary presence differs from data freshness

If querying the new primary address succeeds, that is only **discovery**. A read on the new primary may return an older value than a write previously ACKed by the old primary but not yet replicated.

When an API requires "read-your-writes" or critical transactions, define retry/reconciliation capabilities and handle state regression after failover. Do not blindly route sensitive workflows to replica reads without evaluating staleness.

## 15. Metrics and Alerts to Monitor

### 15.1. Monitor both control plane and data plane

| Layer | Metric / command | What to detect |
|---|---|---|
| Sentinel reachability | TCP/health to each Sentinel | Isolated voter |
| Quorum/majority | `SENTINEL CKQUORUM mymaster` | Inability to authorize failover |
| Discovery | `SENTINEL SENTINELS mymaster` | Missing peers or inconsistent config |
| Primary status | `SENTINEL MASTER mymaster` | `s_down`, `o_down`, epoch, stale address |
| Replica status | `SENTINEL REPLICAS mymaster` | No eligible candidates |
| Failover log/events | `+odown`, `+elected-leader`, `+switch-master` | Stalled election/transition phase |
| Redis replication | `INFO replication` on data nodes | Lag, disconnects, unexpected role |
| Redis persistence | `INFO persistence` | RDB/AOF failures or missed RPO |
| Application | Pool errors, reconnects, retries, p95/p99 | App failing to follow new primary |
| Data correctness | Counter/Set/Stream invariants | Lost/duplicate writes after failover |

### 15.2. Majority-loss alert differs from primary-down alert

Have at least three separate alerts:

- **Primary down/ODOWN:** Sentinel group confirmed a primary failure.
- **Sentinel group lacks quorum or majority:** may be unable to coordinate automatic failover when needed.
- **No eligible replica:** can elect a leader yet cannot produce a new primary.

Collapsing all three into a single "Sentinel unhealthy" metric makes root cause analysis difficult. Similarly, application write errors can happen because the pool still points to the old primary, even after Sentinel reported `+switch-master`.

### 15.3. Check from multiple Sentinels

A read-only checklist on lab Sentinel nodes:

~~~redis
SENTINEL CKQUORUM mymaster
SENTINEL MASTER mymaster
SENTINEL SENTINELS mymaster
SENTINEL REPLICAS mymaster
SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
~~~

Compare:

1. Number of known peers and which addresses are actually reachable.
2. Whether configured quorum matches across every node.
3. `s_down`/`o_down` statuses.
4. Whether epoch and primary address have converged.
5. Whether the replica list still has promotable candidates.
6. After failover, whether Redis nodes have the right roles/replication links.

Do not rely on a single pre-incident `CKQUORUM` check to prove the network still meets conditions later.

### 15.4. Latency and failover duration

An HA target should measure:

- **Time to SDOWN:** from unreachability until local node detection.
- **Time to ODOWN:** until observations satisfy quorum.
- **Time to leader authorization:** from ODOWN until a leader wins majority.
- **Time to promote:** until the new primary answers in its new role.
- **Time to client recovery:** until the Java application reads/writes successfully again.
- **Potential data loss:** writes potentially lost due to asynchronous replication.

Total application downtime can be **longer** than the time Sentinel takes to switch primaries. Test pool reconnects, TLS/auth, DNS/networking, and application timeouts.

## 16. Security and Operational Boundaries

### 16.1. Open only necessary ports and permissions

In examples, Sentinel uses port `26379` and Redis data nodes use `6379`. These two ports are **defaults/conventions**, not mandatory in every environment.

Required measures:

- Network segmentation for Sentinel ↔ Sentinel, Sentinel ↔ Redis data nodes, and client ↔ Sentinel.
- ACL/authentication for Sentinel commands and replication management commands per Redis version.
- TLS when required by the environment, verifying certificates and hostnames.
- Restrict intervention commands like `SENTINEL FAILOVER`, `SENTINEL SET`, or config resets for runtime accounts.
- Log and audit changes to quorum, timeouts, and master configuration.
- Do not include credentials in lesson content, commits, or logs.

If a service has permission to query the master address but cannot inspect detailed Sentinel lists, that may be intentional least-privilege design. Do not elevate permissions merely for convenience.

### 16.2. Sentinel configuration is state that requires management

Sentinel can rewrite its configuration file when topology/epoch changes. Container deployments with read-only root filesystems or read-only config files must be designed carefully so Sentinel does not lose the ability to persist required state.

Do not overwrite a Sentinel-updated configuration file with a stale copy pointing to a failed primary, especially when restarting multiple instances at once.

### 16.3. DNS, NAT, and advertised addresses

Sentinel can fail to discover or communicate with peers because:

- IP/port advertised by Redis or Sentinel is unreachable from other hosts.
- NAT/container mappings mismatch internal/external ports.
- Firewalls allow clients to the primary yet block Sentinel↔Sentinel.
- Unstable DNS or hostnames incompatible with how that Redis version resolves them.
- Cluster manager changes IPs on restart without updating the system.

Opening port `26379` only to the application is not enough for Sentinel voters to talk to each other. Verify **bidirectional network paths** across failure domains.

### 16.4. Do not use manual failover as a quorum test

`SENTINEL FAILOVER mymaster` is a control command, **not a vote-count query**. It has different semantics from automatic failover after ODOWN and can switch the active primary.

To study quorum/majority, favor read-only commands, controlled simulations, and event observation. Only run manual failover in a lab when required by the exercise plan, authorized, and backed by suitable snapshots/backups.

## 17. Common Diagnostic Scenarios

| Symptom | Possible cause | Initial handling |
|---|---|---|
| Sentinel reports `s_down` but not `o_down` | Insufficient down judgments for quorum | Check peer visibility, down-after, network |
| `+odown` without `+elected-leader` | Insufficient majority or election failed/timed out | `CKQUORUM`, voter list, epoch logs |
| `CKQUORUM` fails while P is alive | Sentinel group lacks quorum/majority, not necessarily a Redis data failure | Restore Sentinel connectivity |
| Leader exists but no replica selected | Replicas offline, stale, or `replica-priority 0` | `SENTINEL REPLICAS`, `INFO replication` |
| Eligible replica exists yet promotion times out | Network/ACL/Redis error or unstable target node | Check promotion logs, permissions, and load |
| `+switch-master` yet Java write errors continue | Pool/connections not switched to new primary | Refresh discovery, inspect app timeouts |
| Each Sentinel reports a different primary | Config epochs unconverged, partition/lag | Compare epochs, peer connectivity |
| Quorum 2/5 fails to fail over with 2 live nodes | 2 is short of majority 3 | Restore at least one eligible voter |
| Quorum 4/5 with 3 Sentinels agreeing down | Short of Q4 even with majority | Review quorum against SLA |
| Old P still accepts writes after failover | Network partition, old primary unfenced | Check min-replicas-to-write, clients, reconcile |
| Counter drops after failover | Writes not replicated to new primary | Analyze RPO/replication lag |
| One Sentinel does not see peers | Firewall, bind/announce IP, discovery, or ACL | Check bidirectional network and config |
| Sentinel restarts and forgets new primary | Config unwritable / stale config rolled back | Verify config persistence and epoch |
| Redis replica in another cluster slot | Confusing Sentinel with Redis Cluster | Design HA vs. sharding properly |
| Very slow failover | Timeout/promotion/replication/client reconnect | Measure each phase instead of total downtime |
| Retry doubles a counter | Client timed out and retried non-idempotent op | Idempotency key and reconciliation |

## 18. Practice Exercises

**Scope:** run only on lab/staging Redis; never stop a production primary or alter quorum on live serving systems. Use test data and appropriate snapshots/backups before fault injection.

### Exercise 1 — Distinguish data nodes and voters

Draw 1 primary, 2 replicas, and 3 Sentinels. Mark which nodes hold data, which vote for leader, and which can be promoted.

**Requirement:** explain why 2 data replicas do not count as 2 Sentinel votes, and why `WAIT` is not equivalent to `SENTINEL CKQUORUM`.

### Exercise 2 — Calculate majority

Compute majority for `N=1,2,3,4,5,7` using `floor(N/2)+1`.

**Requirement:** determine how many voters must remain reachable if 1 or 2 Sentinels are lost, and explain why N=4 needs 3 votes while N=3 only needs 2.

### Exercise 3 — Three Sentinels and quorum 2

~~~text
N=3, Q=2
S1: P SDOWN
S2: P SDOWN
S3: P reachable
~~~

**Requirement:** explain the ODOWN condition, leader election, and the scenario where S1/S2 lose connectivity to S3. Under what condition can two Sentinels authorize failover? When is there still no replica to promote?

### Exercise 4 — Five Sentinels, quorum 2, and 2–3 partition

~~~text
Partition A: S1, S2 see P down, cannot reach S3–S5
Partition B: S3, S4, S5 can still communicate
N=5, Q=2
~~~

**Requirement:** explain why A can satisfy ODOWN yet lack majority 3. If B sees the primary healthy, should it fail over?

### Exercise 5 — Quorum higher than majority

~~~text
N=5, Q=4
Only S1,S2,S3 see P down; S4,S5 still see P.
~~~

**Requirement:** why are three Sentinels a majority yet insufficient for ODOWN? What changes when S4 also judges P down?

### Exercise 6 — Check CKQUORUM and discovery

On each lab Sentinel with read access:

~~~redis
SENTINEL CKQUORUM mymaster
SENTINEL MASTER mymaster
SENTINEL SENTINELS mymaster
SENTINEL REPLICAS mymaster
~~~

**Requirement:** cross-check quorum, peer count, flags, and replica status. Does `CKQUORUM` returning OK prove Redis just performed a failover?

### Exercise 7 — The replica-priority 0 trap

Suppose both replicas have `replica-priority 0`.

**Requirement:** describe the outcome even when N=3 Q=2, ODOWN, and election all succeed. Why cannot Sentinel promote a node based solely on vote majority?

### Exercise 8 — Observe failover in staging

Use a lab Sentinel group and backed-up Redis primary/replicas. Following an authorized runbook, simulate the primary becoming unreachable; observe `+sdown`, `+odown`, `+elected-leader`, `+switch-master` logs and Redis node roles.

**Requirement:** measure time to SDOWN, ODOWN, promotion, and time to client recovery. Do not conclude based solely on `+switch-master` timing.

### Exercise 9 — Java/JedisSentinelPool

Use the `SentinelClientDemo` example with three lab Sentinel endpoints.

**Requirement:** how can the application continue borrowing resources after failover? Why must a timed-out `INCR` not be retried blindly? Plan requestId/reconciliation.

### Exercise 10 — Write-loss scenario

Primary ACKs `INCR counter` but has not replicated it to the promoted replica.

**Requirement:** describe state before and after failover, RPO meaning, and why successful quorum/majority does not guarantee the counter retains the latest value.

### Exercise 11 — Stale configuration

A Sentinel restarts from an old config file pointing to a replaced primary.

**Requirement:** list metrics/conditions to verify: config epoch, discovery, config write permission, and re-convergence capability. Why must you never overwrite every `sentinel.conf` with an old copy?

### Exercise 12 — Designing alerts

Design separate alerts for (a) primary SDOWN/ODOWN, (b) CKQUORUM fail, (c) no eligible replica, (d) client write failure after switch-master, (e) replication lag, and (f) data invariant mismatch.

**Requirement:** name the responder for each and the risk of having only one "Redis down" alert.

## 19. Self-Check Questions

1. Is Sentinel a data node, Redis Cluster, or control plane for primary–replica?
2. How many Sentinel voters exist if there is one primary, two replicas, and three Sentinels?
3. Whose local judgment is `SDOWN`, and can it be wrong under a network partition?
4. Under what threshold is `ODOWN` established for a primary?
5. What is quorum in `sentinel monitor mymaster host port 2`?
6. Does quorum 2 mean you can lose two Sentinels and still fail over?
7. How is majority calculated for N=3 and N=5?
8. Why does Q=2 with N=5 not mean two Sentinels have authority to elect a leader?
9. If Q=4 with N=5 and only three Sentinels see the primary down, is ODOWN reached?
10. Should a group of three Sentinels holding majority fail over if they do not see the primary down?
11. What does `SENTINEL CKQUORUM mymaster` check, and what does it **not** prove?
12. Why can `SENTINEL SENTINELS mymaster` on one node differ from another node?
13. What problem does configuration epoch solve in failover coordination?
14. Does an elected leader automatically guarantee promotion succeeds?
15. How does `replica-priority 0` affect choosing a new primary?
16. Which factors disqualify a replica from the candidate list?
17. Why might a replica with a higher replication offset still not be chosen?
18. Does Sentinel failover guarantee every primary-ACKed write survives promotion?
19. What risk does asynchronous Redis replication create during failover?
20. How can the old primary still accept writes during a partition?
21. Why should a Java client not hardcode the Redis primary address?
22. What does `JedisSentinelPool` help with, and what does it not guarantee regarding exactly-once?
23. Is `SENTINEL FAILOVER` a read-only quorum check command?
24. Does `down-after-milliseconds` guarantee total failover duration?
25. Is `parallel-syncs` the required vote count?
26. Why should Sentinels be distributed across independent failure domains?
27. How do Sentinel and Redis Cluster differ regarding sharding?
28. What causes can produce `+odown` without `+switch-master`?
29. After failover, why measure client recovery time and reconcile data?
30. State the three key conditions: failure detection, leader authorization, and successful promotion.

## 20. Summary: Quorum Is Neither Majority Nor a Data Guarantee

| Question to answer | Related component/mechanism | Conclusion |
|---|---|---|
| One Sentinel sees primary down? | `SDOWN`, `down-after-milliseconds` | Local judgment |
| Enough Sentinels agree primary is down? | **Quorum Q**, `ODOWN` | Failure detection condition |
| Who is allowed to coordinate? | **Majority** of known Sentinels, leader election, epoch | Authorization condition |
| Can a new primary be created? | Replica eligibility, promotion, timeouts | Completion condition |
| Client knows new primary? | Sentinel discovery, client reconnect | Application-side condition |
| Data is complete and durable? | Redis replication, RDB/AOF, backups, business invariants | **Cannot be inferred from quorum** |
| Test checking election capability? | `SENTINEL CKQUORUM` | Useful, but does not prove failover |
| Test verifying final outcome? | Lab fault injection + app/data validation | End-to-end assessment |

**Key takeaway:** In Redis Sentinel, **quorum** is the threshold of Sentinels agreeing the primary is down to establish `ODOWN`; **majority** is the condition to elect a leader authorized to execute failover. Both must align, yet **neither replaces an eligible replica** or network/ACL access for promotion. After switching primaries, clients must still discover the new address and the app must verify data; **Sentinel quorum is not a write-acknowledgment quorum and does not guarantee zero data loss**. Check `CKQUORUM`, peer discovery, replica health, config epoch, client recovery, and post-failover reconciliation—do not merely count running Sentinels.
