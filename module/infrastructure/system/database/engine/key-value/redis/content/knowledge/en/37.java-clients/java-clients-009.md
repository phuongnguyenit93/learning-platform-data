# Separating Replica Read Connections and Controlling Stale Data

## Objectives and Scenario

In the **Java and Clients** chapter, this lesson explains how to offload part of Redis reads to replicas while keeping a clear contract on stale data. The goal is not just configuring "read replica," but also determining which requests may read stale data, which must go to the primary, and what the application does when required freshness is not met.

Typical scenario:

```text
User changes name from An to Binh.
Primary accepts write and returns success.
Next request reads from a replica that has not yet received the write.
The UI displays An again.
```

Redis replication is asynchronous by default. A write acknowledged by the primary does not mean every replica is immediately ready to return the new value. See [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).

After this lesson, you can:

- Classify read requests by staleness tolerance.
- Separate connections by routing policy in Java.
- Understand Lettuce's `ReadFrom` options accurately.
- Use data versions and fallback paths to enforce an explicit read contract.
- Evaluate replica misses, multi-tier caching, failover, WAIT, and lag metrics.

Examples use Java 17 or higher and Lettuce 7.9.0.RELEASE as the API baseline. Check your actual client version, topology, and Redis service when applying.

## 1. Replicas Share Read Load While Introducing Extra State to Consider

### 1.1. Replication Timeline

```text
T0 primary has version 10, replica has version 10
T1 application writes version 11 to primary
T2 primary returns write success
T3 GET request to replica -> may still return version 10
T4 replica receives and applies change -> now has version 11
```

Lag between milestones varies with load, network, synchronization state, and node health. No fixed post-write sleep duration is always enough for every read.

```mermaid
flowchart LR
    W[Java writes data] --> P[Primary]
    P -->|async replication| R1[Replica 1]
    P -->|async replication| R2[Replica 2]
    C[Reads needing fresh data] --> P
    E[Reads tolerating stale data] --> R1
    E --> R2
```

### 1.2. Different Consistency Requirements

| Requirement | Meaning |
|---|---|
| Stale-tolerant read | May return an earlier state per application contract |
| Read-your-writes | After an accepted write, reads must not regress before that write |
| Monotonic reads | A reader that has seen version 12 must not revert to version 10 |
| Bounded staleness | Quantitative requirement on lag or minimum version |
| Read-for-write decision | Read state must be checked alongside appropriate update conditions |

`ReadFrom.REPLICA_PREFERRED` is a node-selection rule, not a way to automatically satisfy every requirement in the table. Reading from different replicas across requests can create the appearance of data moving backward.

### 1.3. What Are the Limits of Primary Reads?

Reading the current primary avoids replica replication lag during normal operation. However, do not jump to "the system can never lose a confirmed write": failover, network partitions, and persistence settings still need separate analysis. Asynchronous replication can leave a data-loss window after an incident. See [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).

Also never confuse "latest in Redis" with "latest in the source database." If Redis is a cache updated lazily from another source, the Redis primary can still hold an older copy than the source of truth.

## 2. Classify Reads Before Configuring the Client

| Read Pattern | Policy Typically Considered | Rationale |
|---|---|---|
| Suggestion lists or approximate stats | Replica if staleness is acceptable | Does not directly decide a critical invariant |
| Viewing just-updated data | Primary or read with `minimumVersion` | Prevents UI from reverting to pre-write state |
| Checking recently revoked permissions | Authoritative source per contract | Stale data could permit an action no longer valid |
| Checking a lock before acquiring it | Atomic operation on primary | A replica GET does not prove the lock is free |
| Incrementing counters, taking jobs, writing state | Appropriate write/coordination path on primary | Not pure reads for load offloading |
| Reconciling an unknown-outcome write | Store holding authoritative evidence | A replica lacking a marker does not prove the write never ran |
| Reporting missing and creating negative cache | Needs separate confirmation policy | Replica may not yet have received key creation |

These rows are reasoning guides, not universal defaults. Document the impact of returning stale data, allowable time windows, and correction paths.

A method name like `findById` does not express semantics well enough. You may need clearer application APIs:

```text
findForDisplay(id)              // stale read allowed per contract
findAfterWrite(id, minVersion)  // never return below known version
loadForDecision(id)             // uses authoritative source and update conditions
```

Naming and return types help callers recognize trade-offs instead of silently sending every GET to replicas.

## 3. Lettuce `ReadFrom`: Node Selection, Not Business Freshness Measurement

| Setting | Core Meaning |
|---|---|
| `ReadFrom.UPSTREAM` | Read only from primary/upstream |
| `ReadFrom.UPSTREAM_PREFERRED` | Prefer primary, may read replica if primary unavailable |
| `ReadFrom.REPLICA` | Select only replicas for reads per client mechanics |
| `ReadFrom.REPLICA_PREFERRED` | Prefer replicas, fall back to primary if no replica available |
| `ReadFrom.ANY` | May choose primary or replica |
| `ReadFrom.LOWEST_LATENCY` | Choose by topology mechanism's latency measurement, not data version |

Reference definitions at [Lettuce ReadFrom](https://raw.githubusercontent.com/redis/lettuce/7.9.0.RELEASE/src/main/java/io/lettuce/core/ReadFrom.java).

### Inferences You Must Not Add to Option Names

- `REPLICA_PREFERRED` does not mean "use replica only if lag is under 100 ms."
- `UPSTREAM_PREFERRED` does not mean reading only primary in every situation.
- `LOWEST_LATENCY` does not mean freshest; latency measurements and applied data version are two different quantities.
- `REPLICA` is not a permission check forbidding write methods in the application.

With the Master/Replica API, non-read operations are still dispatched along the corresponding primary path. Check how the client classifies commands, especially for scripts or custom commands. See [Lettuce High-Availability and Sharding](https://redis.github.io/lettuce/ha-sharding/).

Do not configure writable replicas as a shortcut around `READONLY` errors. Read-only replicas protect against accidental writes, but do not replace ACLs and network security. See [Read-only replicas](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).

## 4. Separating Connections by Read Contract

### 4.1. Why Not Switch Policy Per Request?

A pattern prone to race conditions:

```java
sharedConnection.setReadFrom(ReadFrom.UPSTREAM);
String fresh = sharedConnection.sync().get(key);
sharedConnection.setReadFrom(ReadFrom.REPLICA_PREFERRED);
```

Another request can use the connection between steps. The fact that a connection can be shared across threads does not turn per-request policy changes into an isolated scope.

Create separate logical connections with policies set at initialization:

```text
primaryConnection  -> UPSTREAM, serving writes and reads needing freshness
replicaConnection  -> REPLICA_PREFERRED or REPLICA, serving stale-tolerant reads
```

Keep policies stable during operation. If an operational change is needed, perform it via controlled configuration rather than tying it to an arbitrary request.

### 4.2. Sentinel Example with Two Connections

Maven dependency:

```xml
<dependency>
    <groupId>io.lettuce</groupId>
    <artifactId>lettuce-core</artifactId>
    <version>7.9.0.RELEASE</version>
</dependency>
```

The example requires a test environment already running Sentinel and a monitored primary named `mymaster`. Local unauthenticated addresses are for illustration only:

```java
import io.lettuce.core.ReadFrom;
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.codec.StringCodec;
import io.lettuce.core.masterreplica.MasterReplica;
import io.lettuce.core.masterreplica.StatefulRedisMasterReplicaConnection;

import java.time.Duration;
import java.util.Map;

public final class ReplicaRoutingDemo {
    public static void main(String[] args) {
        RedisURI sentinel = RedisURI.Builder
            .sentinel("127.0.0.1", 26379, "mymaster")
            .withTimeout(Duration.ofSeconds(2))
            .build();

        RedisClient client = RedisClient.create();
        try (
            StatefulRedisMasterReplicaConnection<String, String> primary =
                MasterReplica.connect(client, StringCodec.UTF8, sentinel);
            StatefulRedisMasterReplicaConnection<String, String> replicas =
                MasterReplica.connect(client, StringCodec.UTF8, sentinel)
        ) {
            primary.setReadFrom(ReadFrom.UPSTREAM);
            replicas.setReadFrom(ReadFrom.REPLICA_PREFERRED);

            String key = "demo:{profile}:42";
            primary.sync().hset(key, Map.of(
                "version", "12",
                "payload", "name=Binh"
            ));

            Map<String, String> current = primary.sync().hgetall(key);
            Map<String, String> possiblyOlder = replicas.sync().hgetall(key);

            System.out.println("primary: " + current);
            System.out.println("replica policy: " + possiblyOlder);
        } finally {
            client.shutdown();
        }
    }
}
```

Both results may look identical when replication has caught up. The lesson does not require observing staleness on every run. To observe differences, you need an environment simulating controlled lag.

How MasterReplica connects and tracks failover is documented in [Lettuce Connect](https://redis.io/docs/latest/develop/clients/lettuce/connect/) and [MasterReplica API](https://raw.githubusercontent.com/redis/lettuce/7.9.0.RELEASE/src/main/java/io/lettuce/core/masterreplica/MasterReplica.java).

In real systems, configure multiple Sentinel endpoints, Redis/Sentinel authentication, TLS, and timeouts per environment. Sentinels and data nodes can have different credentials; do not assume one password always applies to both.

### 4.3. One Logical Connection Does Not Always Equal One Socket

A Master/Replica connection can manage multiple underlying node connections. Two logical connections separating policies can create extra sockets and resources across the topology. Account for Java instances, node counts, connection limits, and startup time.

A pool/group of replica-reading connections does not automatically guarantee even distribution across every replica in desired proportions. Measure actual client routing and workload.

## 5. Topology Determines Routing and Recovery

### 5.1. Standalone with Replicas Differs from Sentinel

When using MasterReplica with a standalone endpoint for topology discovery, do not infer the client has the full change-detection and tracking mechanisms of Sentinel. Topology modes differ in refresh capability.

Sentinel-managed MasterReplica has mechanisms to receive primary changes from Sentinel. Static setups or standalone discovery need separate evaluation when nodes switch roles. See [MasterReplica topology discovery](https://raw.githubusercontent.com/redis/lettuce/7.9.0.RELEASE/src/main/java/io/lettuce/core/masterreplica/MasterReplica.java).

If you just open two clients to two fixed IPs and name the variables `primary`/`replica`, after failover the variable names may no longer reflect actual roles. Do not rely on code variable names to determine topology.

### 5.2. Redis Cluster Uses the Appropriate Client and Connection

With Cluster, use `RedisClusterClient` and cluster-aware connections. Read policy is set on the corresponding cluster connection; the same read-path separation principle applies:

```java
StatefulRedisClusterConnection<String, String> primaryReads =
    clusterClient.connect();
StatefulRedisClusterConnection<String, String> replicaReads =
    clusterClient.connect();

primaryReads.setReadFrom(ReadFrom.UPSTREAM);
replicaReads.setReadFrom(ReadFrom.REPLICA_PREFERRED);
```

This snippet illustrates initialization and must sit inside a complete resource lifecycle. Both connections and the client must be closed by their owner.

Replicas belong to individual shards; multi-key reads also depend on slots and how the client distributes commands. There is no single global primary for all keys in Cluster. `READONLY` lets a connection to a Cluster replica read potentially stale data; cluster-aware clients manage the protocol accordingly. See [READONLY](https://redis.io/docs/latest/commands/readonly/) and [Lettuce HA/Sharding](https://redis.github.io/lettuce/ha-sharding/).

Node addresses announced by topology must be reachable from the JVM. A reachable bootstrap endpoint does not prove every discovered primary/replica address works across NAT, DNS, or TLS.

## 6. Controlling Read-Your-Writes and Backward-Moving Data

### 6.1. Simple Approach: Primary Path After Writes

After a successful write, a session can read from the primary path for related operations. This avoids lagging replicas during normal operation.

However, "read primary for 2 seconds then switch back to replicas" is only a heuristic without evidence that replicas have caught up. An incident can make lag exceed two seconds. State this as a probabilistic optimization, not a hard guarantee.

You can return the accepted state directly in the write response so the UI does not have to re-read immediately. That does not replace checks for subsequent requests or other devices.

### 6.2. Carrying `minimumVersion` in Context

If a version source is authoritative and never reuses versions, after writing version 12 the caller carries a requirement:

```text
read object profile-42 with minimum version 12
```

The read path tries a replica. If a lower version or missing data is seen, fall back to the primary within budget. If the primary also cannot satisfy it, report contract failure rather than silently returning version 10.

Minimum version is usually scoped per object. Do not compare order A's version with order B's. If data can be reset/rebuilt, add an epoch or versioned namespace to avoid comparing incompatible histories.

### 6.3. Read Payload and Version from the Same State

Do not read the version from the primary and the payload from a replica and stitch them into "version 12 payload." Two commands on two nodes can describe two different states.

For example, store a small Hash with `version` and `payload`, where writers update related fields in a single `HSET` or suitable atomic mechanism. Readers fetch one snapshot with a single `HGETALL`. Only use this for bounded-size structures; `HGETALL` scales with field count. See [HGETALL](https://redis.io/docs/latest/commands/hgetall/).

Version updates must also be controlled. Two writers must not read a version and both write the next version without CAS, scripts, transactions, or an authoritative source mechanism.

## 7. Example of Minimum-Version Reading

The Java snippet below illustrates a service supplied with two fixed-policy sync interfaces. It only falls back when the replica is missing data or below version; connection errors propagate for operational layers or another policy to decide, rather than being masked as cache misses.

```java
import io.lettuce.core.api.sync.RedisCommands;

import java.util.Map;

public final class VersionedProfileReader {
    private final RedisCommands<String, String> primary;
    private final RedisCommands<String, String> replicas;

    public record Snapshot(long version, String payload) {}

    public VersionedProfileReader(
            RedisCommands<String, String> primary,
            RedisCommands<String, String> replicas) {
        this.primary = primary;
        this.replicas = replicas;
    }

    public Snapshot readAtLeast(String key, long minimumVersion) {
        if (minimumVersion < 0) {
            throw new IllegalArgumentException("Negative minimum version");
        }

        Snapshot candidate = decode(replicas.hgetall(key));
        if (candidate != null && candidate.version() >= minimumVersion) {
            return candidate;
        }

        Snapshot current = decode(primary.hgetall(key));
        if (current == null || current.version() < minimumVersion) {
            throw new IllegalStateException("Required version unavailable");
        }
        return current;
    }

    private static Snapshot decode(Map<String, String> fields) {
        if (fields.isEmpty()) {
            return null;
        }
        String versionText = fields.get("version");
        String payload = fields.get("payload");
        if (versionText == null || payload == null) {
            throw new IllegalStateException("Invalid snapshot envelope");
        }
        long version = Long.parseLong(versionText);
        if (version < 0) {
            throw new IllegalStateException("Invalid snapshot version");
        }
        return new Snapshot(version, payload);
    }
}
```

Conditions for this pattern to be meaningful:

- Writers and readers share the same version, payload, and namespace contract.
- Versions reflect authoritative business state, not arbitrary timestamps.
- Fields needing consistency are updated as a single state.
- Callers distinguish "freshness not met" from a valid non-existent outcome.
- Total deadline covers both the replica attempt and fallback, rather than giving each an independent full budget.

The example does not catch all exceptions and retry infinitely. If you want to fall back when a replica hits a transient error, add error classification, count attempts, and bound primary load. Never treat schema errors or `WRONGTYPE` as ordinary stale-data signals.

The pattern guards a known version threshold; it does not prove no newer version exists at the source. If the caller does not know a minimum version, a different contract for allowed return freshness is needed.

## 8. Replica Misses, TTL, and Multi-Tier Caching

### 8.1. Missing on a Replica Does Not Mean Non-Existent

```text
Primary just created profile-43
Replica has not yet received the creation
GET replica -> missing
Application returns 404 and negative-caches for 5 minutes
```

A brief lag spike can be turned into a prolonged display error. For accuracy-sensitive flows, confirm misses on the primary or authoritative source before concluding absence and writing negative caches.

Conversely, if the contract allows temporary misses, you can choose to return a missing result, provided this is documented as a deliberate trade-off. Never let the data-access layer make that decision on behalf of business logic.

### 8.2. TTL Is Not a Freshness Measure

TTL describes key lifetime under Redis semantics. A value with 60 seconds of TTL left does not prove it holds the latest change from the primary or source database.

`updatedAt` inside a payload does not measure replication lag on its own either. An object unchanged for days has an old timestamp while still being current data. A recent replica heartbeat also does not prove every request is routed to a node that has applied the needed version.

### 8.3. L1 Caches Can Amplify Stale Data

Java applications often have local in-JVM caches. Reading a stale copy from a replica and storing it in L1 with a long TTL can expose users to staleness greater than the original replication lag.

Another scenario:

```text
JVM A starts reading version 10 from replica
Primary already has version 11; invalidation message is processed
Delayed version 10 response arrives and gets inserted into L1
```

You need appropriate mechanisms such as version checks on cache put, invalidation generations, or re-syncing from the authoritative source. Merely adding Pub/Sub invalidation does not eliminate all races or missed messages during reconnects.

### 8.4. Do Not Overwrite Newer Data with Stale Data

Reading version 10 from a replica, editing one field, and writing the whole object back to the primary can lose changes from version 11. Use CAS/version checks or appropriate business-level updates at write time.

Decisions like granting permissions, acquiring locks, or checking inventory should not follow `GET replica -> decide -> SET primary` when invariants require atomic protection.

## 9. What `WAIT` Helps With and What It Does Not

On the same physical connection to the primary, you can write and wait for replica acknowledgment using:

```text
SET demo:{freshness}:name Binh
WAIT 1 500
```

`WAIT 1 500` waits per command semantics for one replica to acknowledge prior writes on that connection, up to 500 ms. It does not roll back `SET` if the acknowledgment count is not met. See [WAIT](https://redis.io/docs/latest/commands/wait/).

Do not infer from that result that every subsequent replica GET is fresh:

- Multiple replicas may exist while only one acknowledged.
- The `ReadFrom` path may pick a different replica.
- Topology may change between write, `WAIT`, and read.
- A logical connection or pool does not automatically prove steps used the exact physical connection required by the command.
- Failover and persistence still carry their own limits.

`WAIT` does not turn Redis replication into strong consistency across all cases. If read-your-writes is required, primary reads or version checks must still be designed properly. If stricter data guarantees are required, evaluate the full storage model and supported failure modes.

## 10. Measuring Lag and Freshness Without Over-Inferring

### 10.1. Operational Information

On appropriate data endpoints:

```text
INFO replication
ROLE
```

`INFO replication` helps inspect roles, links, sync progress, and replication offsets by version. `ROLE` shows role and corresponding replication details. See [INFO](https://redis.io/docs/latest/commands/info/) and [ROLE](https://redis.io/docs/latest/commands/role/).

Metrics to watch include:

- Whether the replica is connected to the primary and in sync.
- Offset gap within the same replication history and shard.
- Update timestamp or age per monitoring mechanisms.
- Latency, errors, and actual request counts to each node.
- Primary/replica role-change counts and client topology-update durations.

Offsets are positions in the replication stream, not milliseconds. Do not compare offsets across incompatible histories or shards and interpret them as staleness duration. A link being up or having recent I/O does not prove a specific key has reached `minimumVersion`.

### 10.2. Measuring from the Application's Perspective

You can create probes with versions/timestamps on a dedicated monitoring namespace and measure when read paths observe changes. Account for clock skew and never use a probe as proof that every key stays fresh within the same bound.

More importantly, measure actual outcomes:

| Metric | Meaning |
|---|---|
| Reads below `minimumVersion` | Replica has not reached the required known level |
| Rate of replica misses confirmed present on primary | False negatives from the replica path |
| Fallback rate and fallback latency | Cost of the freshness contract |
| Counts failing freshness even after fallback | Outage, failover, missing data, or broken version contract |
| Reads by actual route | Is primary load truly reduced? |
| User-observed data age | Combined effect of replication and cache tiers |

Do not measure GET latency alone: a fast reply that violates the freshness contract is still a failure.

### 10.3. Bounding Fallback So the Primary Is Not Overloaded

If all replicas lag or fail simultaneously, all traffic can shift to the primary. Plan capacity headroom, concurrency limits, circuit breakers, or graceful degradation policies for eligible reads.

For requests strictly requiring `minimumVersion`, when capacity to guarantee it is unavailable, return a meaningful error per contract rather than silently returning a stale copy. For requests only displaying approximate stats, a different policy can apply. Classifying at the business layer enables this distinction.

## 11. Testing in a Private Environment

### Experiment A: Reading Immediately After Writing

Write ascending versions sequentially and read via two different connection policies. Record route, written version, and observed version. When replication is fast, both paths may match in a short test; that is not yet proof of zero staleness under all conditions.

### Experiment B: Delayed or Disrupted Replication

Use network simulation tools or a test environment capable of controlling links. Never alter a production system's topology just to induce lag.

Verify: whether replicas still serve data per configuration, whether the app detects lower versions, whether fallback triggers, and whether total deadlines hold. `replica-serve-stale-data` policy must be understood in terms of link/sync state; it is not a per-key staleness SLA.

### Experiment C: False Misses and L1 Cache

Create a new key while a replica is lagging. Verify the application does not populate a long-lived negative cache from an unconfirmed miss on accuracy-sensitive flows. Test a stale response arriving after invalidation and observe version checks on L1 insertion.

### Experiment D: Failover

In an authorized test cluster, switch primaries and verify client topology updates. Observe in-flight requests, writes confirmed before the incident, and version thresholds required by readers.

If the new primary no longer has the known version, the reader must report contract failure; "reading primary" must not be used to hide that loss.

### Experiment E: Fallback Load

Simulate all reads falling back and measure CPU/latency/queues on both the primary and JVMs. Define policy for when the primary lacks headroom before enabling replica routing for high traffic.

## 12. Read Policy Profile to Complete

For each operation group, record:

```text
Read purpose:
Authoritative source:
Allowed staleness level:
ReadFrom and topology used:
Whether read-your-writes or monotonic reads are required:
How minimumVersion is generated and propagated:
How replica misses, errors, and lower versions are handled:
Fallback budget and primary load limit:
L1/negative cache policy:
Freshness metrics, alerts, and fault tests performed:
```

Separating connections creates clear routing paths. Read correctness comes from data contracts, version evidence, fallback policies, and recovery capability when topology changes. These pieces must be designed together before treating replicas as a configuration-only optimization.