# Testing Failover, Recovery, and Post-Incident Verification with Redis Sentinel

A Redis system using a **primary** for writes and a **replica** for replication can run smoothly for months yet still fail right when the primary stops responding: Sentinel lacks quorum, the replica is ineligible for promotion, Java clings to the old IP, or the old primary comes back and accepts unintended writes. Therefore, **having three Sentinels and a replica** does not mean fault tolerance has been verified.

This lesson builds an **observable failover drill with pass/fail criteria**: preflight checks before fault injection; inducing a failure in an isolated Redis lab; observing Sentinel mark `SDOWN`, `ODOWN`, elect a leader, and announce the new primary; verifying data, write paths, and Java clients; reintegrating the old node as a replica; and finally measuring RTO/RPO and reconciling any potentially missing changes.

It belongs to the **Sentinel** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, where Redis serves caches, counters, data structures, transactions, replication, Java clients, and operational diagnostics. These principles apply to **Sentinel-coordinated Redis primary–replica**, **not Redis Cluster failover mechanisms**.

**Safety boundary:** commands that induce faults, stop containers, or alter topology in this lesson are **strictly for a self-owned lab environment**. Never run them in production, shared environments, or instances holding customer data. Illustrative content is guidance for learners to practice themselves, **not output executed during authoring**.

## 1. Distinguishing Failover, Recovery, Failback, and Post-Check

| Concept | Meaning | Verification question |
| --- | --- | --- |
| **Failure detection** | Recognizing the primary no longer responds reliably | Did Sentinel detect accurately? Were there false positives? |
| **Failover** | Sentinels coordinate promoting a replica to new primary | Are quorum, majority votes, and an eligible candidate present? |
| **Client recovery** | Application discovers new primary, reconnects, and resumes operations | Did Java drop old connections automatically? |
| **Node reintegration** | Old primary returns and is normally configured to follow new primary | Did old node stop accepting unauthorized writes? |
| **Failback** | Deliberately switching roles back to the old node if justified | Is it necessary? Who approves and checks data? |
| **Post-incident verification** | Verifying data, replication, availability, logs, and business effects | Were there lost writes, duplicates, or state divergence? |

**Failover and failback are not the same.** In Sentinel, once replica R is promoted to new primary, returning node P must normally become a **replica of R**, never automatically reclaiming primary just because its hostname contains the word `primary`.

A successful drill must verify both the **data plane** (GET/SET/INCR on real Redis) and the **control plane** (Sentinel topology assessment and advertisement), rather than just seeing `+switch-master` in logs.

## 2. Deployment Model and Sentinel Boundaries

```mermaid
flowchart TD
    A["Java client / worker"] -->|"Sentinel discovery"| S1["Sentinel S1"]
    S1 <-->|"HELLO / election"| S2["Sentinel S2"]
    S1 <-->|"HELLO / election"| S3["Sentinel S3"]
    A -->|"Write to discovered primary"| P["Redis P: initial primary"]
    P -->|"Async replication"| R["Redis R: initial replica"]
    S1 -.->|"Monitor"| P
    S1 -.->|"Monitor"| R
    S2 -.->|"Monitor"| P
    S3 -.->|"Monitor"| P
```

A minimal topology to **test role switching** consists of:

- 1 Redis primary P.
- 1 Redis replica R.
- 3 Redis Sentinels S1, S2, S3 monitoring the same group name (e.g., `learning-primary`), quorum 2.
- A test client acting as the Java application, querying Sentinel for the primary instead of pinning P's IP.

**Limitation:** Once R is promoted to primary, the topology has only **one active Redis data node** until P returns or a new replica joins. Successful failover **does not mean redundancy is restored**.

To evaluate production HA, Sentinels must live in **independent failure domains** (separate hosts/zones). Three Sentinel containers on one Docker host in this lab illustrate consensus mechanics, **and cannot test whole-host failure**.

## 3. Set RTO, RPO Targets and PASS Criteria Before Testing

A drill should not stop at "eventually Redis accepts writes again." Measure:

- **RTO (Recovery Time Objective):** maximum acceptable time until the application truly resumes normal operation.
- **RPO (Recovery Point Objective):** extent of previously acknowledged data the business can afford to lose.
- **Detection time:** from injecting the fault until Sentinel marks `SDOWN`.
- **Election/promotion time:** time until a replica is chosen, promoted, and the new endpoint published.
- **Client recovery time:** time until Java drops the old endpoint, refreshes topology, and completes a write on the new primary.

Example **purely as planning assumptions**, not default Redis SLAs:

| Criterion | Illustrative test threshold | How to prove |
| --- | --- | --- |
| Pre-incident discovery | 3 Sentinels know each other, `CKQUORUM` passes | Query multiple Sentinels |
| Pre-incident replica | Link up, no sync in progress, marker visible | `INFO replication`, `GET` |
| Detect primary down | Within observation window defined by test | `+sdown`/`+odown` timestamps |
| New primary exists | One Redis data node returns `ROLE master` | `ROLE` and `GET-MASTER-ADDR-BY-NAME` |
| Application RTO | E.g., no more than 30–60 seconds in lab | Fault time to first successful business command |
| RPO | No loss of markers confirmed on replica before stopping P | Compare marker readback |
| Old node on return | Becomes replica; no lingering dual primaries | `ROLE`, `INFO replication`, write routing |
| Post-check | No quorum alerts; replication active | `CKQUORUM`, offsets, health/metrics |

In production, RTO/RPO targets must be approved by **business and operations**. Redis replication is **asynchronous**, so RPO=0 is **not guaranteed automatically** merely by running Sentinel and replicas.

### Establishing accurate timeline milestones

```text
T0: last write acknowledged by the application
T1: start intentionally stopping the primary in the lab
T2: Sentinel logs +sdown
T3: Sentinel logs +odown
T4: +switch-master or promotion-complete event appears
T5: Java writes successfully on the new primary
T6: old node rejoins as a replica
```

Example calculation:

\[
RTO_{\text{app}} \approx T5-T1
\]

**Do not treat `T4-T1` as complete RTO** if Java still cannot read/write. Conversely, do not infer real latency by subtracting timestamps across two unsynchronized hosts. Across multiple hosts, synchronize clocks (NTP) or use monotonic clocks within a single process for elapsed durations.

## 4. Preflight: Topology Must Be Healthy Before Injecting Faults

Before starting the drill, verify all of these conditions:

1. S1, S2, S3 monitor **the same master name** and correct P endpoint.
2. `SENTINEL CKQUORUM learning-primary` passes from active Sentinels, not just one freshly booted node.
3. Each Sentinel has discovered peers; `SENTINEL SENTINELS` on S1 normally lists S2 and S3.
4. Primary sees replica R `online`; R reports `master_link_status:up`, not in full sync.
5. Test data already appears on R; `WAIT` **on the same connection** as the write can observe ACKs.
6. R is eligible as a candidate: reachable, not marked `s_down`, non-zero priority if applicable.
7. Java uses **Sentinel-aware discovery** or the test client can re-query the new primary.
8. Logs, metrics, system time, alerts, and backup locations are ready; an operator/abort mechanism exists to stop the drill.
9. Confirmed these are isolated lab resources with zero customer traffic and no Redis ports exposed to the Internet.

Status commands on Sentinel:

```redis
PING
SENTINEL MASTERS
SENTINEL MASTER learning-primary
SENTINEL REPLICAS learning-primary
SENTINEL SENTINELS learning-primary
SENTINEL CKQUORUM learning-primary
SENTINEL GET-MASTER-ADDR-BY-NAME learning-primary
INFO sentinel
```

On **Redis data nodes**, not the Sentinel port:

```redis
ROLE
INFO replication
INFO persistence
```

**Preflight fails → do not inject the fault.** If the replica is not synced or quorum is missing, stopping the primary creates an uninformative prolonged outage without validating desired HA behavior.

## 5. Accurately Understanding SDOWN, ODOWN, and Leader Election

Sentinel has two assessment levels:

- **SDOWN (Subjectively Down):** one Sentinel independently judges a node unresponsive within `down-after-milliseconds`.
- **ODOWN (Objectively Down):** one Sentinel gathers enough peer assessments judging the **primary** down per `quorum`.

ODOWN **does not mean** the role switch finished. Sentinels still need to elect a **leader for the failover epoch** and find an eligible replica.

```mermaid
flowchart TD
    A["P stops responding"] --> B["S1: SDOWN after timeout"]
    B --> C["S1 asks S2/S3 about P"]
    C --> D{"Quorum 2 reached?"}
    D -->|"No"| E["Not ODOWN; investigate network"]
    D -->|"Yes"| F["ODOWN"]
    F --> G{"Majority authorizes a leader?"}
    G -->|"No"| H["No failover; alert lacking election authority"]
    G -->|"Yes"| I{"Valid replica exists?"}
    I -->|"No"| J["Cannot promote"]
    I -->|"Yes"| K["Select R, promote, advertise new primary"]
```

With three Sentinels and quorum 2, usually **two Sentinels must agree** for ODOWN and a **two-of-three majority** must authorize a leader. With five Sentinels and quorum 2, two opinions suffice for ODOWN yet **lack a three-of-five majority** for a leader.

### Useful log events

```text
+sdown       : local Sentinel considers primary unresponsive
+odown       : ODOWN consensus reached
+try-failover: starting failover attempt
+elected-leader / +selected-slave / +promoted-slave: coordination steps
+switch-master: Sentinel recognizes new primary endpoint
-sdown / -odown: clears down judgments when conditions change
```

These are **common event names**; not every version prints all of them in identical order/format. Retries, multi-epoch leader elections, network fluctuations, or delayed event logs can occur. **Do not hardcode tests against one rigid log sequence** while ignoring real `ROLE` checks and business commands.

## 6. Selecting a Replica to Promote: Not the Node with the Nicest Name

When primary P fails, Sentinel selects a replica using criteria including **reachability**, replication status, disconnect duration, priority, and replication offset. Stale or unrefreshed replica metadata can disqualify a node from the candidate list.

| Metric | Source | Why it matters |
| --- | --- | --- |
| `slave-priority` / `replica-priority` | `INFO replication`, config | Value `0` prevents the replica from being promoted in failover |
| `master-link-status` | Replica / Sentinel metadata | Whether replica tracks upstream |
| `slave-repl-offset` | `SENTINEL REPLICAS` or `INFO replication` | Stream progress, helps rank candidates |
| `flags` containing `s_down`/`disconnected` | `SENTINEL REPLICAS` | Poorly connected nodes are unsuitable |
| Disconnect / sync duration | Replica stats | Reduces risk of picking an overly stale copy |

**Never assume the replica with the highest offset in one snapshot is guaranteed to be picked.** The algorithm also checks exclusion rules and priority; offsets sampled at different moments are hard to compare directly. With multiple replicas, capture criteria before and after the drill to explain why Sentinel picked a specific node.

If only one replica exists and it went down before P failed, Sentinel can mark P ODOWN yet **have zero promotion candidates**. That tests a different failure mode than stopping the primary while a replica is healthy.

## 7. Client Recovery Mechanics: Sentinel Is Not a Proxy

After `+switch-master`, Sentinel can return the new endpoint:

```redis
SENTINEL GET-MASTER-ADDR-BY-NAME learning-primary
```

Yet open TCP connections Java holds to old primary P **do not automatically migrate** to R. The driver must discover the new primary, discard failed connections, and open connections to the new endpoint.

```text
Java request -> P (old primary): SET k v
                         |
                    connection lost
                         |
             Redis Sentinel picks R as primary
                         |
Java queries Sentinel / driver updates pool
                         |
Java request -> R (new primary): SET k v
```

Details to verify:

1. Java does not permanently pin P's `host:port` as primary.
2. Multiple Sentinel endpoints exist to tolerate losing one Sentinel.
3. The driver uses the same logical master name configured in Sentinel.
4. Auth/TLS/DNS/ACL and routing work for **both Sentinels and data nodes**.
5. The connection pool evicts stale sockets instead of retaining invalid connections forever.
6. Timed-out requests are classified: **uncertain whether the command ran before the reply was lost**.
7. Retries use bounds, backoff, and business idempotency.

**For Java:** verify using an actual **write through the application's API/connection pool**, not just `redis-cli SET` on R. CLI succeeding while Java fails means the data plane is ready yet **client-side** recovery failed.

## 8. Reading and Writing After Failover: Three States to Distinguish

| State | Observation | Conclusion |
| --- | --- | --- |
| Sentinel advertises R as primary | `GET-MASTER-ADDR-BY-NAME` returns R | Control plane updated |
| Redis R is actually master | `ROLE` or `INFO replication` on R | Data node switched roles |
| Java writes/reads via discovery | Business API runs against new primary | Client recovery works; reconcile data next |

`PING` succeeding on R does not prove `SET` is writable: if R is still a read-only replica, writes return `READONLY`. Conversely, one manual `SET` directly to R does not prove Java updated its pool.

### Use meaningful markers

```redis
SET lab:sentinel:checkpoint:001 "before-failover"
SET lab:sentinel:workflow:phase "prepared"
```

After R is promoted:

```redis
GET lab:sentinel:checkpoint:001
SET lab:sentinel:workflow:phase "after-failover"
GET lab:sentinel:workflow:phase
```

Prefixing keys with `lab:sentinel:` avoids colliding with other data. Pre-incident markers should be read **on the replica before stopping P**; otherwise, a missing marker after failover blurs replica lag versus failover issues.

## 9. RPO and Loss of ACKed Writes: How to Measure Accurately?

Default Redis replication is **asynchronous**:

```text
T0: P receives INCR counter, returns 101 to Java
T1: P disconnects/crashes before R receives stream
T2: Sentinel promotes R
T3: R only has counter=100
```

**Sentinel can succeed in switching roles yet the application still loses a value acknowledged by the primary.** This must be tested and discussed whenever Redis holds non-reconstructible data.

### WAIT helps check ACKs but is not fsync

On **the same connection to P**:

```redis
SET lab:sentinel:checkpoint:001 "before-failover"
WAIT 1 2000
```

`WAIT 1 2000` waits up to 2,000 ms for at least **one replica ACK** of preceding writes on **this connection**. Returning `1` signals a replica reached that offset; however:

- `WAIT` **does not guarantee** replica data was `fsync`ed to disk.
- `WAIT` **does not turn replication into consensus** and does not eliminate all failover data-loss scenarios.
- With multiple replicas, the ACKing replica may differ from the one Sentinel later selects.
- If the client times out waiting for ACKs, check actual replies and data instead of assuming "replicated."

In a single-replica lab, **read markers directly from R before fault injection** to verify state rather than relying solely on `WAIT`.

### Measure data loss with business IDs, not just offsets

To test across many writes, assign sequential or business IDs:

```text
write id=evt-0001 -> Redis returns OK
write id=evt-0002 -> Redis returns OK
write id=evt-0003 -> Redis returns OK
... failover ...
read from new primary to see which IDs survived
```

To know precisely **how many acknowledged writes are absent after failover**, the list of successful writes must live in an independent, reliable store outside the Redis under test; relying solely on an in-Redis counter can lose the evidence too.

## 10. Rejoining the Old Primary: Preventing Dual Writers and Unintended Loss

When old node P returns after failover, a proper drill verifies:

1. Sentinel still recognizes **R as primary**.
2. P is configured to **follow R as a replica**, no longer serving writes as master.
3. P reports `master_link_status:up`, finishes syncing, and applies markers written **after** failover.
4. Java clients keep writing to primary R via Sentinel, **never reverting to P** just because P came back online.
5. No two independent endpoints accept app writes outside policy.

**Never assume the old node reclaims the primary role.** Switching back (failback) is an active topology change carrying disruption risk and requires its own data/sync verification plan.

### Split-brain risk in a network partition

If old P remains running in a partition unreachable by Sentinels, a client **pinning its IP** can keep sending writes to P while other clients write to new R. When connectivity heals, writes exclusive to P's old branch **may not be preserved** once P converts into a replica of R.

```text
Network A: Sentinel majority + R (new primary) -> writes B
Network B: P (old primary) + IP-pinned client  -> writes A
Network heals -> must resolve diverging data and fencing
```

Therefore, real incidents require **fencing/route controls** to curb writes to the old primary, paired with `min-replicas-to-write` if suitable (only narrows risk, **not perfect fencing**). Never test network partitions in production without an approved procedure and reconciliation plan.

## 11. Prepare a Runbook and Safe Abort Points

| Phase | Action | Stop / abort condition |
| --- | --- | --- |
| Preparation | Verify Sentinel quorum, replicas, backups/markers | Lacking Sentinels or replica mid-sync |
| Pre-fault | Record t0, version markers, primary/replica states | Cannot read markers from R |
| Inject fault | Stop **only the lab P** | Command targets another/unowned environment |
| Monitor | Read Sentinel logs, `ROLE`, discovery | No leader/quorum; investigate before recovery |
| Verify | Write marker on R and test Java reconnect | R still READONLY or Java still hits P |
| Rejoin | Start old P, wait for it to become replica of R | P keeps reporting master / taking rogue writes |
| Post-check | Compare markers, offsets, alerts, RTO/RPO | Lost/duplicate writes require incident log and reconciliation |

In a real drill, define who has authority to **abort the test**, how logs and evidence (timeline) are preserved, how to restore normal topology, and how to block traffic to the old primary if split-brain appears. Never lower quorum or repeatedly force failover just to make status boards turn green.

## 12. Lab: Setting Up Redis Primary/Replica and Three Sentinels

This entire lab uses a **dedicated Docker network**, **publishes zero Redis/Sentinel ports to the host**, and **touches no production data**. Redis 7.4 is used as the example version; use the exact image/version available in your environment when reproducing.

### Step A — Create network, volumes, and two Redis data nodes

On a host with Docker and a POSIX/Bash shell:

```bash
docker pull redis:7.4
docker network create redis-sentinel-failover-lab-net
docker volume create redis-sentinel-failover-p-data
docker volume create redis-sentinel-failover-r-data

docker run --name redis-sentinel-failover-p --rm --network redis-sentinel-failover-lab-net -v redis-sentinel-failover-p-data:/data -d redis:7.4 redis-server --appendonly yes --appendfsync everysec --save "" --protected-mode no
docker run --name redis-sentinel-failover-r --rm --network redis-sentinel-failover-lab-net -v redis-sentinel-failover-r-data:/data -d redis:7.4 redis-server --replicaof redis-sentinel-failover-p 6379 --appendonly yes --appendfsync everysec --save "" --protected-mode no

docker exec redis-sentinel-failover-p redis-cli PING
docker exec redis-sentinel-failover-r redis-cli INFO replication
```

**Security note:** `--protected-mode no` in the example is solely so lab Redis containers talk over a **dedicated Docker network**, with **no published ports** and no unrelated workloads on that network. **Never use this setting on public Redis or untrusted networks.** Production needs ACL/auth, TLS, firewalls, and dedicated security settings.

The two named volumes preserve AOF across lab container removal/recreation. Volume data is not auto-deleted when `--rm` removes containers, allowing us to observe old P returning. Never share a single volume between P and R.

### Step B — Create three Sentinels with writable configs

Sentinel needs a writable config file to persist topology/epoch info. The three containers below create separate files in each container's `/tmp`; appropriate for a lab, not production persistence.

```bash
docker run --name redis-sentinel-failover-s1 --rm --network redis-sentinel-failover-lab-net -d redis:7.4 sh -c 'printf "%s\n" "port 26379" "protected-mode no" "sentinel resolve-hostnames yes" "sentinel monitor learning-primary redis-sentinel-failover-p 6379 2" "sentinel down-after-milliseconds learning-primary 8000" "sentinel failover-timeout learning-primary 60000" "sentinel parallel-syncs learning-primary 1" > /tmp/sentinel.conf; exec redis-server /tmp/sentinel.conf --sentinel'
docker run --name redis-sentinel-failover-s2 --rm --network redis-sentinel-failover-lab-net -d redis:7.4 sh -c 'printf "%s\n" "port 26379" "protected-mode no" "sentinel resolve-hostnames yes" "sentinel monitor learning-primary redis-sentinel-failover-p 6379 2" "sentinel down-after-milliseconds learning-primary 8000" "sentinel failover-timeout learning-primary 60000" "sentinel parallel-syncs learning-primary 1" > /tmp/sentinel.conf; exec redis-server /tmp/sentinel.conf --sentinel'
docker run --name redis-sentinel-failover-s3 --rm --network redis-sentinel-failover-lab-net -d redis:7.4 sh -c 'printf "%s\n" "port 26379" "protected-mode no" "sentinel resolve-hostnames yes" "sentinel monitor learning-primary redis-sentinel-failover-p 6379 2" "sentinel down-after-milliseconds learning-primary 8000" "sentinel failover-timeout learning-primary 60000" "sentinel parallel-syncs learning-primary 1" > /tmp/sentinel.conf; exec redis-server /tmp/sentinel.conf --sentinel'
```

`sentinel resolve-hostnames yes` lets Sentinel accept Docker hostnames on supported versions. If DNS/announced addresses are unreachable by peers, Sentinel may fail to achieve quorum even while running. Never replace container names with hostnames unresolvable inside the Docker network.

**Because all three Sentinels run on one host, this lab does not prove survivability against whole-host or zone loss.** It only simulates failover when the primary container stops.

## 13. Lab Preflight: Must Pass Before Stopping Primary

After nodes and peer discovery have time to converge, run from the host:

```bash
docker exec redis-sentinel-failover-s1 redis-cli -p 26379 PING
docker exec redis-sentinel-failover-s2 redis-cli -p 26379 PING
docker exec redis-sentinel-failover-s3 redis-cli -p 26379 PING

docker exec redis-sentinel-failover-s1 redis-cli -p 26379 SENTINEL MASTER learning-primary
docker exec redis-sentinel-failover-s1 redis-cli -p 26379 SENTINEL REPLICAS learning-primary
docker exec redis-sentinel-failover-s1 redis-cli -p 26379 SENTINEL SENTINELS learning-primary
docker exec redis-sentinel-failover-s1 redis-cli -p 26379 SENTINEL CKQUORUM learning-primary
docker exec redis-sentinel-failover-s2 redis-cli -p 26379 SENTINEL CKQUORUM learning-primary
docker exec redis-sentinel-failover-s3 redis-cli -p 26379 SENTINEL CKQUORUM learning-primary

docker exec redis-sentinel-failover-p redis-cli ROLE
docker exec redis-sentinel-failover-r redis-cli ROLE
docker exec redis-sentinel-failover-r redis-cli INFO replication
```

**Conditions to proceed:**

- `CKQUORUM` reports sufficient quorum and majority for failover.
- S1's `SENTINEL SENTINELS` sees S2/S3 (typically two peers).
- `SENTINEL REPLICAS` knows R and R is not `s_down`.
- P returns `ROLE master`; R returns `ROLE slave` with `master_link_status:up` and `master_sync_in_progress:0`.

If any critical condition fails, **stop here** and inspect logs, DNS, `protected-mode`, ports, or config files. Never stop P "to see if Sentinel fixes itself" when initial topology is unhealthy.

### Write checkpoints with WAIT on the same connection

Open **one interactive CLI session** to P:

```bash
docker exec -it redis-sentinel-failover-p redis-cli
```

Inside that session:

```redis
SET lab:sentinel:checkpoint:001 "before-failover"
SET lab:sentinel:workflow:phase "prepared"
WAIT 1 2000
GET lab:sentinel:checkpoint:001
```

`WAIT` should return **1** once the sole replica ACKs; if it returns `0`, **do not proceed with the failover test**. Exit the session with `exit`. Read on R:

```bash
docker exec redis-sentinel-failover-r redis-cli GET lab:sentinel:checkpoint:001
docker exec redis-sentinel-failover-r redis-cli GET lab:sentinel:workflow:phase
```

R must return `before-failover` and `prepared`. This establishes the baseline to detect lost markers after failover. **WAIT does not prove fsync**, even though AOF is enabled in the lab.

## 14. Lab Fault Injection: Stopping Primary and Observing Failover

**Only after preflight passes, and on the exact lab container**, record timestamp T1 (in your logs/test harness) and stop P:

```bash
docker stop redis-sentinel-failover-p
```

`docker stop` sends a graceful shutdown; with `--rm`, the container is removed on stop while the **named volume persists**. This simulates **process/node unavailable**, not a complete measurement of abrupt power loss: Redis may flush data on a clean shutdown.

Observe each Sentinel:

```bash
docker exec redis-sentinel-failover-s1 redis-cli -p 26379 SENTINEL MASTER learning-primary
docker exec redis-sentinel-failover-s2 redis-cli -p 26379 SENTINEL MASTER learning-primary
docker exec redis-sentinel-failover-s3 redis-cli -p 26379 SENTINEL MASTER learning-primary
docker exec redis-sentinel-failover-s1 redis-cli -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME learning-primary
docker exec redis-sentinel-failover-s1 redis-cli -p 26379 SENTINEL CKQUORUM learning-primary
docker exec redis-sentinel-failover-r redis-cli ROLE
docker exec redis-sentinel-failover-r redis-cli INFO replication
```

Inspect logs via Docker:

```bash
docker logs --tail 100 redis-sentinel-failover-s1
docker logs --tail 100 redis-sentinel-failover-s2
docker logs --tail 100 redis-sentinel-failover-s3
```

**Expected once failover converges** (no exact timing guarantee):

1. Sentinels may log `+sdown`, `+odown`, and election/promotion events.
2. One Sentinel is authorized leader for the epoch; R is selected and promoted.
3. `SENTINEL GET-MASTER-ADDR-BY-NAME learning-primary` stops returning old P's endpoint and returns new R's endpoint.
4. `ROLE` on R is `master`, and writes on R no longer return `READONLY`.
5. Pre-fault markers present on R remain readable.

### Verify the data plane

Only **after R is master**:

```bash
docker exec redis-sentinel-failover-r redis-cli GET lab:sentinel:checkpoint:001
docker exec redis-sentinel-failover-r redis-cli SET lab:sentinel:workflow:phase after-failover
docker exec redis-sentinel-failover-r redis-cli GET lab:sentinel:workflow:phase
docker exec redis-sentinel-failover-r redis-cli INCR lab:sentinel:postfailover:writes
```

Expected outcome: marker `before-failover` survives, phase is `after-failover`, and the counter increments from nil to **1**. Never run `SET` on R while it still reports `slave`/`READONLY` and misinterpret the failure.

## 15. Lab Recovery: Returning Old Primary as a Replica

After failover, node R is now primary. Restart **container P with its previously created named volume**:

```bash
docker run --name redis-sentinel-failover-p --rm --network redis-sentinel-failover-lab-net -v redis-sentinel-failover-p-data:/data -d redis:7.4 redis-server --appendonly yes --appendfsync everysec --save "" --protected-mode no
```

**Warning:** Because container name `P` is reused, right at startup P can temporarily boot with its prior state and report `role:master` before Sentinel reconfigures it. Do not let apps connect directly to P or send writes during this window. Production drills require fencing/route controls before reintroducing the old node to serving networks.

Check convergence repeatedly:

```bash
docker exec redis-sentinel-failover-s1 redis-cli -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME learning-primary
docker exec redis-sentinel-failover-s1 redis-cli -p 26379 SENTINEL REPLICAS learning-primary
docker exec redis-sentinel-failover-p redis-cli ROLE
docker exec redis-sentinel-failover-p redis-cli INFO replication
docker exec redis-sentinel-failover-r redis-cli ROLE
```

**Passing criteria:**

- Sentinel still recognizes R as primary.
- R still reports `master`.
- P reports `slave`/replica, upstream points to R, link is up, and any full sync completes.
- `GET lab:sentinel:workflow:phase` on P eventually returns `after-failover`, proving P received post-promotion writes.

```bash
docker exec redis-sentinel-failover-p redis-cli GET lab:sentinel:workflow:phase
docker exec redis-sentinel-failover-r redis-cli GET lab:sentinel:workflow:phase
```

If P keeps reporting master for an abnormal duration, **halt traffic to P, preserve logs, and investigate Sentinel reconfiguration**, never assuming "P came back so use P as primary." Specifically, once P becomes a replica of R, writes/data that existed solely on old P and **were never transferred to R** may disappear from the current topology.

### Do not auto-fail back

Once P becomes a replica, **do not** demote R back to a replica of P just to restore original naming. If switching back is truly required, follow a dedicated change workflow: verify data freshness, quorum, candidates, client routing, rollback capability, and write-loss risk.

## 16. Cleaning Up the Lab and Preserving Evidence

After recording check results, reconciling markers, and saving required logs/timestamps, you may delete lab keys **on current primary R**:

```bash
docker exec redis-sentinel-failover-r redis-cli UNLINK lab:sentinel:checkpoint:001 lab:sentinel:workflow:phase lab:sentinel:postfailover:writes
```

Stop only the containers created for this lesson:

```bash
docker stop redis-sentinel-failover-s3
docker stop redis-sentinel-failover-s2
docker stop redis-sentinel-failover-s1
docker stop redis-sentinel-failover-p
docker stop redis-sentinel-failover-r
docker network rm redis-sentinel-failover-lab-net
```

**Both named volumes still exist** (`--rm` removes only containers). Never delete volumes holding evidence needing investigation. Once you confirm these are your lab volumes and data is no longer needed, you can delete **those two lab volume names** per your Docker hygiene workflow. Never run `FLUSHALL` or delete another system's volumes.

If unexpected failures occurred mid-test (R failed to promote, P failed to rejoin, Sentinel split-brain), **hold off cleanup**: keep logs and state for analysis before tearing down safely.

## 17. Java: Testing the Real Application Instead of Only redis-cli

Jedis, Lettuce, and Spring Data Redis configure Sentinel differently by version. With Jedis, a common pattern is `JedisSentinelPool` connecting to multiple Sentinels with a logical master name:

```java
import java.util.Set;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisSentinelPool;

public class SentinelFailoverSmokeTest {
    public static void main(String[] args) {
        Set<String> sentinels = Set.of(
            "sentinel-a.internal:26379",
            "sentinel-b.internal:26379",
            "sentinel-c.internal:26379"
        );
        // Endpoints are internal examples, not directly usable Docker hostnames.
        try (JedisSentinelPool pool =
                 new JedisSentinelPool("learning-primary", sentinels)) {
            try (Jedis jedis = pool.getResource()) {
                String key = "lab:sentinel:java:readiness";
                jedis.set(key, "ok");
                System.out.println(jedis.get(key));
            }
        }
    }
}
```

This is a **guiding example**, not a complete automated failover test: constructors/auth/TLS/timeouts vary by Jedis version, and hostnames must work within your application network. A program writing once after creating the pool **does not verify role switching**; keep the client running **before, during, and after** fault injection.

### Designing a continuous test scenario

A Java harness using a Sentinel-aware driver should:

1. Generate an immutable ID per test request.
2. Periodically write a marker or run a heartbeat check on the pool-discovered primary.
3. Log **timestamp, request ID, actual endpoint, outcome/exception**, without logging secrets.
4. During fault injection, keep testing on a bounded cadence, recording timeouts/READONLY/connection refused.
5. When Sentinel switches primaries, verify the pool reconnects and writes succeed.
6. Reconcile requests marked successful against actual data after failover.
7. Separate **missing reply** from **explicit Redis rejection**.

Pseudocode example for reporting logic:

```java
// Pseudocode: not an API that compiles verbatim.
for (Request request : plannedRequests) {
    try {
        RedisEndpoint endpoint = sentinelAwarePool.currentMasterEndpoint();
        WriteResult result = writeIdempotently(endpoint, request.id(), request.payload());
        audit.record(request.id(), endpoint, result, monotonicNow());
    } catch (TimeoutException unknown) {
        audit.recordUnknown(request.id(), unknown);
        // Do not blindly retry INCR/XADD: the command may have executed.
    } catch (ReadOnlyException wrongRole) {
        sentinelAwarePool.refreshTopology();
        audit.recordRoleChange(request.id());
    }
}
```

**Classes/methods in the pseudocode are placeholders.** Never drop a homemade API into a project assuming the SDK provides it. When building real tests, verify library version, exception contracts, discovery refresh timing, and thread safety.

## 18. Handling Writes with Unknown Outcomes and Idempotency

Common incident:

```text
Java -> P: INCR course:42:views
P executes INCR
TCP path drops before Java receives reply
Java sees timeout
Sentinel promotes R
Java retries INCR on R
```

If the first command replicated to R, retrying **increments the counter twice**. If it did not replicate, retrying recovers a lost update. From a timeout alone, Java **cannot distinguish the two cases**.

Mitigations:

- Attach a **stable request/event ID** and store dedup state where workflow allows.
- If check-and-write in Redis is needed, use Lua/Functions with business IDs and co-located keys (if using Cluster), noting scripts **do not roll back** on errors after side effects.
- For workflows backed by a primary database, use an outbox/ledger or durable event store and reconcile Redis.
- Set retry limits, exponential backoff + jitter, timeouts, and per-command-type retry policies.
- On `READONLY` or stale endpoints, refresh discovery; still determine the initial request's impact.

**Never equate** "Sentinel automatically switched primaries" with "all Java requests executed exactly-once."

## 19. Additional Scenarios Required in the Test Suite

The lab above tests **primary process unavailable** while replicas and Sentinels are healthy. A practical HA test program needs a broader matrix:

| Scenario | Verification goal | Risk / points to observe |
| --- | --- | --- |
| Controlled primary stop | Sentinel detects and promotes replica | `SDOWN/ODOWN`, RTO, client reconnect |
| Abrupt primary crash in isolated test env | Evaluate loss of unfsynced/unreplicated writes | RPO, crash consistency, evidence |
| Network loss P–Sentinel while P stays alive | Split-brain and fencing behavior | Client pinning P, quorum, dual write branches |
| Losing only one Sentinel | Remaining quorum/majority intact? | `CKQUORUM`, peer discovery |
| Losing Sentinel majority | Cannot safely authorize failover | Failover blocked even when primary fails |
| Replica down before primary fails | No eligible candidate | ODOWN yet no promotion |
| Replica too stale or `replica-priority 0` | Candidate selection rules | `SENTINEL REPLICAS`, rejection logs |
| Sentinel misconfigured DNS/NAT | Endpoint discovery unusable | Advertised IP/port from Java's view |
| Java pool holding old endpoint | Client recovery incomplete | READONLY/timeouts, topology refresh |
| Old P returns | Demotion and sync from new R | Role, offset, post-failover markers |
| Stale reads on newly promoted/other replicas | RPO/read-after-write contract | Per-node queries, versioning |
| AOF/disk failure after failover | Durability of new primary | `INFO persistence`, backups, alerts |

Never run every fault simultaneously. Each scenario needs its own baseline, isolated scope, abort point, and data evaluation. Split-brain/crash tests must run on disposable, rebuildable lab infrastructure.

### One critical requirement: repeat the tests

One passing run is not enough to infer long-term reliability. Repeat under low and realistic load, tracking p95/p99 RTO, incomplete failover rate, unknown requests, and missing/duplicate data. Never turn this into an automated job breaking production.

## 20. Post-Check: Inspecting the System After Apparent Recovery

Post-checks must go beyond "Redis returns PONG." Inspect **four layers**:

### 20.1. Sentinel / control plane

```redis
SENTINEL MASTER learning-primary
SENTINEL REPLICAS learning-primary
SENTINEL SENTINELS learning-primary
SENTINEL CKQUORUM learning-primary
SENTINEL GET-MASTER-ADDR-BY-NAME learning-primary
```

- Sentinels retain quorum and majority to handle the next incident.
- All agree on primary R after convergence.
- No unexplained `s_down`/`o_down` or recurring `+switch-master` loops.
- `config-epoch`/logs show no unresolved split-brain.

### 20.2. Redis data plane

On R:

```redis
ROLE
INFO replication
INFO persistence
GET lab:sentinel:checkpoint:001
GET lab:sentinel:workflow:phase
```

On P after rejoin:

```redis
ROLE
INFO replication
GET lab:sentinel:workflow:phase
```

- **One primary used by clients**, other nodes acting as valid replicas.
- Replication link up, offset gap catching up within defined thresholds.
- Any full synchronization completed.
- Pre/post-failover markers match expectations.
- AOF and volumes healthy; **failover does not replace backups**.

### 20.3. Java / application plane

- Request failure rates, error types, and timeouts returned to acceptable baselines.
- Sentinel-aware pool connects to the right endpoint, holding no write paths to old P.
- Requests reported successful produced intended side effects; `UNKNOWN` requests reconciled.
- No double `INCR`/duplicate `XADD` from retries.
- If using local caches, post-failover invalidation/reconnect left no stale values masquerading as fresh.

### 20.4. Organization and future fault tolerance

- Timeline T1–T6, RTO, and downtime contributors documented.
- Observed RPO and **unprovable** bounds documented; never claim "zero data loss" just because one marker survived.
- At least one replica active again; redundancy no longer degraded.
- Backups and restore plan, snapshot data, and disk/AOF capacity verified.
- Alerts closed with evidence rather than silencing monitors just to show green.

## 21. Troubleshooting: Why Did the Drill Fail?

| Symptom | Common cause | Verification & fix |
| --- | --- | --- |
| P stopped yet Sentinel does not `SDOWN` | Wrong endpoint, timer not reached, delayed logs | `SENTINEL MASTER`, `down-after-milliseconds`, S1/S2/S3 logs |
| `SDOWN` without `ODOWN` | Missing peer opinions/quorum or peer network | `SENTINEL SENTINELS`, `CKQUORUM` |
| `ODOWN` without failover | Leader not elected, no eligible replica | Election logs, `SENTINEL REPLICAS`, priority/link |
| Sentinel emitted `+switch-master` yet R is `READONLY` | Role unconverged or querying wrong node | `ROLE` directly on R, check actual endpoint |
| CLI writes to R fine yet Java errors | Pool/driver did not refresh primary | Sentinel discovery and Java reconnect logs |
| Java gets unroutable Docker IP endpoint | Wrong NAT/announce hostname | Test connectivity from **Java's perspective** |
| Pre-failover marker disappeared | Replica lacked write or data failure | Baseline read on R, replication offset, logs/AOF |
| Counter incremented twice | Non-idempotent retry after timeout | Request ID, audit log, dedup/reconciliation |
| Old P returns reporting `master` | Not yet reconfigured by Sentinel, wrong discovery | Isolate P from clients, check Sentinel/logs |
| P became replica yet lacks new writes | Sync incomplete, link down | `INFO replication` and GET again after online |
| Fast failover yet high Java RTO | DNS TTL, pool holding stale sockets, backoff | Measure control-plane vs. client recovery separately |
| Two Sentinels return different primaries | Unconverged view or network partition | Epoch, per-Sentinel topology, logs |
| `CKQUORUM` passes yet no replicas remain | Sentinels have votes, **data redundancy degraded** | `SENTINEL REPLICAS`, `INFO replication` |
| Lab fails to start due to protected mode | Redis/Sentinel containers block remote peers | Isolated lab only: valid network config; prod needs ACL/TLS |
| Cleanup fails after pause | Paused container ignores normal stop | Unpause **only the lab container** then stop |

**Never fix failures by dropping quorum to 1, disabling security, or forcing a node to primary just to pass a test.** "Forcing green" can turn a diagnosable issue into real split-brain or data loss.

## 22. Self-Check Questions and Scenarios

1. If a Sentinel test sees `+switch-master` in logs, is that enough to conclude the app recovered? Which other layers must be checked?
2. How does `SDOWN` differ from `ODOWN`? Why separate quorum from leader-election majority?
3. Why is a replica with `master_link_status:up` not automatically an eligible failover candidate?
4. Why must the lab read checkpoints on **R before stopping P**?
5. Does `WAIT 1 2000` on the write connection guarantee checkpoints were fsynced on the replica?
6. What happens if only one replica exists and it lost connectivity before P stopped?
7. Why does `GET-MASTER-ADDR-BY-NAME` changing endpoints not fix Java's existing TCP connections automatically?
8. In RTO measurements, why use the timestamp when Java completes a successful business command instead of `+switch-master` alone?
9. If Java times out on `INCR` before failover and retries afterward, what wrong outcomes can occur?
10. Should old node P automatically become primary again simply because its Docker name contains `p`?
11. Why can P briefly report `master` when restarted, and why must it be isolated from clients during that window?
12. How can a network partition cause both old P and new R to accept writes on two network sides?
13. Does `min-replicas-to-write` prevent all split-brain? Why are fencing and client coordination still necessary?
14. Right after R promotes, can the system tolerate another Redis data-node failure yet? Why or why not?
15. How do request IDs and an independent audit log measure RPO more accurately than a bare Redis counter?
16. If Sentinel quorum is healthy yet Java keeps using the old endpoint, is the fault in the control plane or application/client recovery?
17. After rejoin, which `INFO replication` fields confirm P has caught up to R?
18. Does running `docker stop` once and seeing data survive prove the system survives sudden power loss?
19. Which scenarios in the test matrix require an isolated lab rather than running on user-facing environments?
20. When a drill fails midway, why should you not delete volumes/logs before analyzing?

**Key takeaway:** Redis Sentinel drills must follow a disciplined cycle: **baseline → controlled fault injection → observe SDOWN/ODOWN/leader → verify new primary → verify Java reconnect → return old node as replica → reconcile data and RTO/RPO**. Quorum/majority, replication ACKs, and AOF status answer separate questions. Sentinel can promote a replica to primary, yet **does not sync all ACKed writes, fix all Java connections, roll back retries, or prevent split-brain on the old primary**. A system has truly recovered only when **write paths, data, clients, replication, quorum, and monitoring** are all verified with evidence.

### Official References

- [Redis Sentinel — monitoring, SDOWN/ODOWN, failover, and client discovery](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/).
- [Redis replication — asynchronous replication and partial resync](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).
- [SENTINEL CKQUORUM — check quorum and majority](https://redis.io/docs/latest/commands/sentinel-ckquorum/).
- [SENTINEL GET-MASTER-ADDR-BY-NAME — locate primary](https://redis.io/docs/latest/commands/sentinel-get-master-addr-by-name/).
- [ROLE — check Redis data-node role](https://redis.io/docs/latest/commands/role/).
- [WAIT — replica acknowledgment, not fsync](https://redis.io/docs/latest/commands/wait/).
- [Redis persistence — AOF/RDB, data durability](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).
