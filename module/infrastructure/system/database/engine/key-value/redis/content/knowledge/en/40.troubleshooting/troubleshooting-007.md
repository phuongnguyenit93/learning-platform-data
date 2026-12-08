# MOVED, ASK, CROSSSLOT, and Cluster Misconfiguration

Redis Cluster distributes data across hash slots. An application may open TCP, authenticate, and receive PONG from a seed successfully yet still fail when reading a key residing on another shard. Therefore, Cluster diagnostics must inspect the routing protocol, key placement, and the addresses advertised by nodes.

The three messages in the title do not carry the same meaning. MOVED indicates the node currently serving the slot; ASK requests a one-time redirect during slot migration; CROSSSLOT rejects a request whose keys do not share the same slot. Retrying all three the same way obscures the cause and can amplify load.

This lesson focuses on Redis Open Source Cluster and clients speaking the corresponding Cluster protocol. Redis Software, proxies, or managed services may add different capabilities, so verify the actual product, version, and endpoint mode. Domain names, ports, accounts, and durations in examples are illustrative.

## 1. Quick Map: Which Message Needs Which Action?

| Message | Immediate issue | Action direction |
| --- | --- | --- |
| `MOVED <slot> <host>:<port>` | Sent to a node not serving that slot | Follow the redirect and update topology understanding |
| `ASK <slot> <host>:<port>` | Must try once at the target node receiving a migrating slot | Send ASKING then the command on the same connection to the target node |
| `CROSSSLOT ...` | Multi-key request violates the same-slot requirement | Fix key grouping, hash tags, or operation contract |
| `TRYAGAIN ...` | Some operations cannot yet be served during a transitional state | Inspect migration status and apply bounded retries |
| `CLUSTERDOWN ...` | Cluster cannot serve requests under its current state | Inspect slot coverage, nodes, and inter-node connectivity |
| Timeout after a redirect | Could not complete path to the target node | Check endpoint, network, TLS, AUTH, and deadline |

Redis classifies these errors in the [server errors documentation](https://redis.io/docs/latest/develop/reference/errors/all/redis/). This table is the investigation starting point; a single incident can span multiple layers. For example, MOVED is handled properly, yet the target address is unroutable, so the final error the application sees is a connect timeout.

Distinguish **redirects handled internally by the client** from **errors escaping to the application**. A few redirects during topology changes can be normal operation. If errors keep escaping outward, the client has exhausted its configured limits or is using the wrong connection type.

## 2. Slot, Shard, and Hash Tag Are Three Different Concepts

### 2.1. Same Node Does Not Guarantee Same Slot

A key maps to one of 16,384 slots, numbered 0 to 16,383. For keys without a valid hash tag, the slot is computed from CRC16 of the key bytes modulo 16,384. One primary serves many slots; a shard consists of a primary along with its replicas.

Therefore, two keys currently on the same primary can still belong to two different slots. The requirement for many commands in Redis Open Source Cluster is the same slot, not merely the same machine. If a design relies on "they happen to be on the same node right now", the next resharding can expose the flawed assumption.

Use the slot-calculation-only command to check:

~~~text
CLUSTER KEYSLOT "customer:101:profile"
CLUSTER KEYSLOT "customer:101:cart"
CLUSTER KEYSLOT "customer:{101}:profile"
CLUSTER KEYSLOT "customer:{101}:cart"
~~~

`CLUSTER KEYSLOT` computes the slot of the provided key string without requiring the key to exist. The two keys with tag `101` on the last two lines yield the same result. Do not guess the result of the first two lines based merely on sharing a prefix. See [CLUSTER KEYSLOT](https://redis.io/docs/latest/commands/cluster-keyslot/).

### 2.2. Which Part of the Key Does a Hash Tag Select?

The simple form to use is a pair of curly braces enclosing a non-empty identifier:

~~~text
checkout:{order-7001}:state
checkout:{order-7001}:items
checkout:{order-7001}:dedup
~~~

All three keys share the same tag portion and are placed in the same slot. Per the hash tag rule, Redis examines the first opening brace and the next closing brace; if the content in between is empty or no valid pair exists, it hashes the entire key. Therefore, do not design names containing nested braces or empty tags expecting the client to infer intent. Full rules reside in the [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).

A hash tag is a data-partitioning choice. It does not create a transaction, set a TTL automatically, or turn consecutive Java calls into an atomic operation.

A single global tag for the whole system, such as `{all}`, can eliminate CROSSSLOT for a group of commands while pushing most data and load into one slot. It is better to choose the smallest scope needing atomic coordination, such as one order. If one order or tenant carries massive load, still evaluate hot-slot risk.

### 2.3. Inspect the Key Bytes Actually Sent

Redis hashes key bytes, not Java variable names. Prefixes added by cache managers, codecs, serializers, Unicode normalization, or differing key builders between two services can produce unexpected keys.

When diagnosing, cross-check the key builder and actual byte format. If a serializer turns keys into binary data or encodes the entire string, seeing `{101}` in Java object logs does not prove Redis sees that same byte sequence.

A key builder should explicitly specify how identifiers are encoded and how braces are handled. For instance, if a user-supplied order ID could contain `{` or `}`, normalize/encode it per contract before assembling the tag. Do not alter the key-generation algorithm across releases without a data compatibility plan.

## 3. MOVED: Fix the Routing Path, Not the Key

### 3.1. Interpreting the Response

An illustrative response:

~~~text
MOVED 12000 node-c.cache.example.internal:6379
~~~

It reports that slot 12000 is served by another node. This is not a message that data was lost, the key was renamed, or the application must move the value itself. A Cluster client resends the command to the right destination and updates its slot map. See [MOVED error](https://redis.io/docs/latest/develop/reference/errors/common/moved/).

"Update" does not mean the mapping lasts forever. Slots can change owners again after failover or resharding. The client must maintain topology via the library's mechanism instead of saving a static map at application startup.

### 3.2. Use redis-cli to Spot Clients Without Cluster Mode Enabled

Example with a TLS endpoint:

~~~powershell
redis-cli -h seed.cache.example.internal -p 6379 --tls --cacert C:\redis-certs\ca.pem --user checkout-cache --askpass GET "checkout:{order-7001}:state"
~~~

If the seed does not serve that slot, a CLI without Cluster mode enabled may print MOVED. Try redirect-following mode:

~~~powershell
redis-cli -c -h seed.cache.example.internal -p 6379 --tls --cacert C:\redis-certs\ca.pem --user checkout-cache --askpass GET "checkout:{order-7001}:state"
~~~

The `-c` option enables Cluster mode. TLS and auth options must match the environment; plain TCP deployments omit the corresponding TLS flags. Use a password prompt to avoid placing secrets in shared URIs or command lines. See [Redis CLI](https://redis.io/docs/latest/develop/tools/cli/).

If no value exists, GET can return nil even when routing is right. That only states the key holds no value at that target and time; it does not prove business data completeness.

### 3.3. When MOVED Becomes an Abnormal Symptom

Investigate when encountering any of these situations:

- Every request returns MOVED out to the application: check whether a standalone client is used against Cluster.
- A Cluster client still redirects repeatedly then fails: check stale topology, continuous churn, or invalid advertised addresses.
- Redirects end in DNS/TCP/TLS/AUTH errors: read the target endpoint and diagnose the path to that node.
- Some key types fail while others succeed: cross-check slots and shards rather than just application API endpoints.

Do not create a direct connection to the node mentioned in logs and hardcode that node into long-term config. That might make one key work today while stripping the ability to handle topology changes.

## 4. ASK: One-Time Redirect Keeping the Exact Connection Context

### 4.1. Why Is ASKING Needed?

In the slot-migration protocol using ASK, the source node remains the slot owner in the map yet a key may need to be accessed at the target node. An ASK response directs the client to the target node for this single request. It does not require replacing the entire slot mapping like MOVED. See [ASK error](https://redis.io/docs/latest/develop/reference/errors/common/ask/).

Conceptual flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Source node
    participant B as Target node
    C->>A: GET key in migrating slot
    A-->>C: ASK slot endpoint-B
    C->>B: ASKING
    B-->>C: OK
    C->>B: GET key
    B-->>C: Result
~~~

ASKING prepares state for the very next command on that exact connection. If the target node receives the command without the required context, it may return MOVED back to the source node. See [ASKING](https://redis.io/docs/latest/commands/asking/).

Faulty pool-handling example:

~~~text
connection-1 -> ASKING
connection-2 -> GET key
~~~

These two lines do not form a valid ASK follow-up. If another thread slips a command onto the same connection after ASKING, that interleaved command can consume the one-time context. This is why a Cluster client handling the protocol should be used rather than piecing it together via separate calls.

### 4.2. ASK Does Not Mean Resharding Is Broken

Correlate when ASK appears with the version's resharding schedule and slot-migration mechanism. Not every deployment or slot-migration method produces the same error pattern, yet once ASK is received, it must be handled per its semantics.

If ASK escapes to the application during a planned change, check client type, permissions for required protocol commands, target endpoint, and redirect limits. If it persists beyond the change window, operators must inspect actual migration status. Do not manually run slot-ownership commands just to silence messages.

Nor should you send ASKING before every command as a precaution. It serves a specific protocol step and does not replace topology refresh or key design.

## 5. CROSSSLOT: A Data Boundary, Not a Network Error

### 5.1. A Healthy Connection Can Still Receive CROSSSLOT

Consider a raw request sent to a node:

~~~text
MGET "customer:101:profile" "customer:102:profile"
~~~

First use CLUSTER KEYSLOT to confirm the two keys occupy different slots. If they differ, the raw MGET request is invalid in Redis Open Source Cluster. Adding `-c`, raising timeouts, or sending to another primary does not change the keys' slots. See [CROSSSLOT error](https://redis.io/docs/latest/develop/reference/errors/common/crossslot/).

Even if both slots are currently served by one primary, command constraints still apply. Current physical placement does not substitute for the slot contract.

### 5.2. Choose a Fix Based on Business Requirements

| Requirement | Appropriate design | Trade-off |
| --- | --- | --- |
| Two keys require one atomic command | Share a hash tag per entity | Bounds load and data to that entity's slot |
| Read multiple independent keys | Group by slot or batch separately, then merge | No single atomic snapshot across the whole set |
| Write multiple keys independently | Split operations and model partial results | Must handle partial failures and retries |
| Atomic updates across differently partitioned entities | Redesign data boundaries or coordinate at another layer | Cannot be achieved with a few Redis retries |
| Only need multiple fields of one object | Can use a single Hash key | Must review TTL, size, and access pattern |

Example of two state and deduplication keys for the same order:

~~~text
checkout:{order-7001}:state
checkout:{order-7001}:dedup
~~~

If logic genuinely needs to update both keys together, a shared tag enables placing operations in one slot. Afterward, still pick an appropriate command, transaction, or script to achieve the desired atomicity.

Switching from untagged keys to tagged keys also changes key identity. Existing data, TTLs, secondary indexes, and old readers require a migration plan. Changing the key builder and deploying immediately can trigger mass cache misses or split datasets.

### 5.3. Transactions, Scripts, and Streams Also Have Keys to Check

Do not look solely for MGET/MSET calls. When a transaction or script touches multiple keys in Cluster, inspect all involved keys and the same-slot requirement. Scripts must declare keys via the API rather than assembling a key from another slot dynamically to bypass routing checks.

Commands like RENAME, Set/Sorted Set operations, or XREAD/XREADGROUP across multiple streams also carry constraints to verify. Sharing the same datatype does not automatically place them in the same slot. Redis distinguishes behavior by command and product mode in [Multi-key operations](https://redis.io/docs/latest/develop/using-commands/multi-key-operations/).

Example of two streams tagged by warehouse:

~~~text
warehouse:{wh-12}:received
warehouse:{wh-12}:shipped
~~~

This naming supports coordination within one warehouse, yet reading across multiple warehouses in one command can cross slot boundaries again. Pick boundaries matching actual operations rather than scattering tags by habit.

### 5.4. Watch Out for Clients Silently Splitting Commands

Some high-level APIs can make multi-slot MGET appear to succeed. For instance, Lettuce's advanced Cluster API splits supported commands including MGET and MSET, then merges results. That is a client feature; it does not turn a native Redis command into a cross-shard atomic operation. See [Lettuce High-Availability and Sharding](https://redis.github.io/lettuce/ha-sharding/).

Therefore, know the exact API being called:

~~~text
Native MGET to one node:
    one Redis request, subject to slot constraint

MGET via a splitting API:
    multiple requests by slot, results merged by client
~~~

Both approaches may yield identical values during low churn, yet behave differently under concurrent updates or a single-shard failure. With split writes, some groups may have succeeded before another group errors.

Do not verify server constraints using an API that silently splits commands. When you need to observe native CROSSSLOT in a lab, use `redis-cli` directly and confirm key slots.

## 6. Read Topology: Three Commands Answer Three Questions

Connect using an appropriately authorized diagnostic account. If admin commands are denied by ACL, that does not by itself prove Cluster is broken. Do not grant full permissions to application accounts just to run investigation commands.

~~~text
CLUSTER INFO
CLUSTER SHARDS
CLUSTER NODES
~~~

### 6.1. CLUSTER INFO: How Healthy Does the Node See the Cluster?

Inspect these fields:

| Field | Use during investigation |
| --- | --- |
| `cluster_state` | Cluster state per the queried node |
| `cluster_slots_assigned` | How many slots are assigned |
| `cluster_slots_ok` | How many slots map to nodes not in FAIL/PFAIL state |
| `cluster_slots_pfail`, `cluster_slots_fail` | Slot count linked to suspected-failed or failed nodes |
| `cluster_known_nodes` | Number of nodes known to the queried node |
| `cluster_size` | Number of primaries serving at least one slot |

This is an observation from one node. When suspecting a partition or unconverged topology, compare across several relevant nodes with timestamps. State ok does not prove the network from the application to every node works. See [CLUSTER INFO](https://redis.io/docs/latest/commands/cluster-info/).

### 6.2. CLUSTER SHARDS: Which Slots and Which Endpoints?

Available since Redis 7.0, CLUSTER SHARDS returns slot-range-to-shard mappings and node lists. Cross-check ID, role, endpoint, hostname/IP, port, or tls-port from the returned data. The endpoint field has special rules when null or unknown; parsers must not assume every case is a regular hostname. See [CLUSTER SHARDS](https://redis.io/docs/latest/commands/cluster-shards/).

On older versions or tools, you may encounter CLUSTER SLOTS. It also supplies slot/node mappings in a different format; since Redis 7, documentation recommends CLUSTER SHARDS for new development. See [CLUSTER SLOTS](https://redis.io/docs/latest/commands/cluster-slots/).

Do not alter port numbers by a "TLS is usually 6380" rule of thumb when reading output. Take the exact deployed endpoint port and matching connection mode. Wrong ports can drop connections after redirect even while seeds remain fine.

### 6.3. CLUSTER NODES: Node View and Migration States

CLUSTER NODES is a text format containing IDs, addresses, flags, primary relations, link states, and slots. It also represents migrating/importing slots in corresponding states. Addresses may include the bus port after an `@` symbol; never use that port for Redis commands. See [CLUSTER NODES](https://redis.io/docs/latest/commands/cluster-nodes/).

When recording results, keep the timestamp, queried node, and server version. Do not blend snapshots taken minutes apart into a single topology and conclude contradictions. During failover, temporary differences belong on a timeline.

## 7. Cluster Misconfiguration: Common Root-Cause Groups

### 7.1. Mixing Up Client Type or Endpoint Type

Models to keep distinct:

| Endpoint model | How the client must behave |
| --- | --- |
| Standalone Redis | Single data endpoint, no slot partitioning |
| Primary/replica via Sentinel | Query Sentinel to find primary, no 16,384-slot routing |
| Redis Open Source Cluster | Seeds, topology discovery, slot routing, and redirect handling |
| Managed product proxy | Follow the proxy's contract; do not guess from the word "cluster" |

A list of hosts in config does not automatically turn a client into a Cluster client. Conversely, using `RedisClusterClient` against a standalone Redis can fail when the client issues Cluster commands. Check effective config and the instantiated connection factory or client type.

A TCP load balancer randomly spreading requests/connections across nodes is not slot-aware. It can bounce every request through MOVED and break per-node endpoint assumptions. Use vendor-supported endpoints or design direct paths to nodes per the Cluster protocol.

### 7.2. Seed Reachable, Advertised Address Unreachable

Example:

~~~text
Application -> redis-seed.example.internal:17000   : succeeds
Topology    -> 172.20.0.11:6379                    : application lacks route
MOVED       -> 172.20.0.12:6379                    : connect timeout
~~~

Success on the first line does not resolve the next two lines. From the application runtime, test DNS, TCP, TLS, and AUTH to the actual target endpoint. Pay close attention to Docker, Kubernetes, NAT, and port mapping.

Options such as `cluster-announce-ip`, `cluster-announce-port`, `cluster-announce-tls-port`, and `cluster-announce-bus-port` govern advertised node info. Hostnames and preferred endpoint types may also participate. TLS semantics depend on configuration and version; consult the [official Redis 7.4 redis.conf](https://raw.githubusercontent.com/redis/redis/7.4/redis.conf) when using that branch.

These are not universal values to copy across every environment. An advertised address must satisfy all required deployment paths. If only the application sees public endpoints while nodes need another internal path, use consistent networking or supported mapping. Do not change one node's IP and assume all flows are fixed.

### 7.3. Confusing Command Port and Cluster Bus

Clients send GET/SET to the Redis command port. The cluster bus is the inter-node channel for state gossip, failure detection, and internal operations. By default, the bus port is usually the data port plus 10,000, though it can be configured separately. Command ports are also used between nodes during operations like migration. See [Redis Cluster ports](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/).

Two types of network checks therefore differ:

~~~text
Application -> Redis command endpoints to use
Redis nodes -> peer nodes via ports required by Cluster
~~~

Applications do not need to speak the Redis protocol on the bus port. Conversely, opening only the command port for applications does not guarantee nodes can communicate well enough to keep the Cluster healthy.

### 7.4. Inconsistent TLS and ACLs Across Nodes

A client might trust the seed's certificate yet distrust another node's CA, or another node might advertise an IP absent from its SAN. Likewise, skewed secrets or ACLs across nodes can cause AUTH/NOPERM to appear only after a redirect.

Cross-check target hostname, port, CA, username, and secret version on each failing path. Do not disable hostname verification to work around a wrong advertised address. Fixing the endpoint/certificate or proper mapping preserves identity verification.

Permissions for topology-discovery commands must also match the client in use. If a client upgrade issues extra initialization commands, inspect ACL denial logs by exact command. Do not equate every connection setup error with a wrong password.

### 7.5. Legacy Settings Unsuitable After Migrating from Standalone

Redis Cluster uses only database 0; configuring `SELECT` for another database is a sign to review when migrating from standalone. Also inspect key namespaces, multi-key commands, scripts, and transaction logic before shifting traffic.

If you change only the hostname while retaining old client types and data assumptions, a few single GETs may pass in small tests while real traffic exposes CROSSSLOT or unhandled redirects.

## 8. Lettuce Cluster Configuration Example in Java

The following snippet illustrates a client with multiple seeds, TLS, username/password, and topology refresh. It reads one key to test the routing path; it does not initialize or modify the Cluster.

~~~java
import io.lettuce.core.RedisURI;
import io.lettuce.core.SocketOptions;
import io.lettuce.core.SslOptions;
import io.lettuce.core.cluster.ClusterClientOptions;
import io.lettuce.core.cluster.ClusterTopologyRefreshOptions;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;

import java.io.File;
import java.time.Duration;
import java.util.List;
import java.util.Objects;

public final class ClusterReadProbe {
    private static String required(String name) {
        return Objects.requireNonNull(
                System.getenv(name), "Missing setting: " + name);
    }

    private static RedisURI seed(String host, int port,
                                 String user, String password) {
        return RedisURI.Builder.redis(host, port)
                .withSsl(true)
                .withAuthentication(user, password.toCharArray())
                .withTimeout(Duration.ofSeconds(2))
                .build();
    }

    public static void main(String[] args) {
        String user = required("REDIS_USERNAME");
        String password = required("REDIS_PASSWORD");
        int port = Integer.parseInt(required("REDIS_PORT"));

        List<RedisURI> seeds = List.of(
                seed(required("REDIS_SEED_A"), port, user, password),
                seed(required("REDIS_SEED_B"), port, user, password));

        ClusterTopologyRefreshOptions refresh =
                ClusterTopologyRefreshOptions.builder()
                        .enablePeriodicRefresh(Duration.ofSeconds(30))
                        .enableAllAdaptiveRefreshTriggers()
                        .build();

        ClusterClientOptions options = ClusterClientOptions.builder()
                .topologyRefreshOptions(refresh)
                .socketOptions(SocketOptions.builder()
                        .connectTimeout(Duration.ofSeconds(2))
                        .build())
                .sslOptions(SslOptions.builder()
                        .jdkSslProvider()
                        .trustManager(new File(required("REDIS_CA_PEM")))
                        .handshakeTimeout(Duration.ofSeconds(3))
                        .build())
                .maxRedirects(5)
                .build();

        RedisClusterClient client = RedisClusterClient.create(seeds);
        client.setOptions(options);
        try (StatefulRedisClusterConnection<String, String> connection =
                     client.connect()) {
            String value = connection.sync()
                    .get("checkout:{order-7001}:state");
            System.out.println("Probe key exists: " + (value != null));
        } finally {
            client.shutdown();
        }
    }
}
~~~

Seeds are discovery starting points, not an exhaustive list of every node to hardcode. Multiple seeds reduce reliance on a single bootstrap address. Exact API and TLS requirements must match the chosen dependency; note the example uses `RedisClusterClient`, not standalone `RedisClient`.

Periodic refresh and adaptive refresh address two different needs: polling on an interval and reacting to events like redirects or prolonged reconnects. Triggers include rate limiting; setting refresh intervals too aggressively can increase topology query load. See [Lettuce Cluster client options](https://github.com/redis/lettuce/wiki/Client-Options).

The numbers 30 seconds, 2 seconds, 3 seconds, and 5 redirects are illustrative parameters. Tune them to Cluster scale, failover duration, deadlines, and load behavior. Raising `maxRedirects` only allows more attempts; it does not fix unreachable addresses, non-converging slot maps, or CROSSSLOT.

In long-running services, the client is normally managed by application lifecycle rather than created per request. Ensure secret providers and CA material are supplied consistently for connections to discovered nodes. If the environment uses mTLS, add client key material per the provisioned configuration.

With Spring Data Redis, verify the connection factory is built from Cluster config instead of standalone or Sentinel, and check property namespaces for your Spring Boot version. Do not copy property names from another version and verify solely with one PING.

## 9. TRYAGAIN, CLUSTERDOWN, and Timeouts Are Not Fixed Like CROSSSLOT

### TRYAGAIN During Slot Migration

A multi-key operation sharing a slot can still fail temporarily while involved keys are transitioning between source and target. TRYAGAIN errors belong in migration context. Bounded retries, backoff, and deadlines can fit transient causes; they do not fix a set of keys in different slots. See [TRYAGAIN error](https://redis.io/docs/latest/develop/reference/errors/common/tryagain/).

Never guarantee that "adding a hash tag means everything always succeeds". Tags satisfy logical placement; availability still depends on Cluster state and connectivity.

### CLUSTERDOWN

If Cluster lacks working nodes for needed slots or fails operational conditions, inspect slot coverage, primaries/replicas, and inter-node connectivity. Switching to another seed does not restore orphaned slots. See [CLUSTERDOWN error](https://redis.io/docs/latest/develop/reference/errors/common/clusterdown/).

Do not disable coverage requirements or force slot-ownership changes as a quick test before knowing where data lives. Those are operational mutations with consequences, distinct from read-only diagnosis.

### Timeout After a Write Command

A valid redirect and losing a response after execution are two separate events. If a client times out when a write command may have reached the target node, do not assume the command definitely did not run. Resending INCR or side-effecting operations can duplicate outcomes.

Distinguish protocol retries handled by the library from business retries added by the application. Bound total duration and attempt count at the request level; stacked retry layers can accumulate well past the original deadline.

## 10. Evidence-Based Diagnostic Workflow

### Step 1: Record the Exact Event

Collect UTC timestamp, instance, server/client versions, endpoint type, command, and root error. For sensitive keys, record the prefix group and slot or an authorized identifier instead of logging full keys/values.

~~~text
Instance: checkout-04
Client: Lettuce, Cluster config
Command: GET
Slot: 12000
Seed: seed.cache.example.internal:6379
Redirect: node-c.cache.example.internal:6379
Final error: connect timeout to node-c
Change marker: new network rollout at 04:10 UTC
~~~

This record aims the investigation toward the `node-c` path. Logging merely "Redis timeout" loses the single most important clue.

### Step 2: Split Into Three Branches

~~~mermaid
flowchart TD
    A[Redis error or post-redirect error] --> B{CROSSSLOT?}
    B -->|Yes| C[Compute slots for all keys and review operation contract]
    B -->|No| D{MOVED or ASK?}
    D -->|Yes| E[Check Cluster client and target endpoint]
    D -->|No| F[Check Cluster state and root cause]
    E --> G[DNS TCP TLS AUTH to target node]
    C --> H[Hash tag or split operations with clear semantics]
    G --> I[Cross-check topology and advertised addresses]
~~~

### Step 3: Read State and Topology

Fetch `CLUSTER INFO`, `CLUSTER SHARDS` or `CLUSTER SLOTS`, then `CLUSTER NODES` per version and permissions. Cross-check which node the client called, the target slot, and the returned node. During failover/resharding, anchor snapshots onto a timeline.

### Step 4: Test the Path from the Failing Runtime

Do not use a laptop on a VPN as a proxy for a pod lacking the same routes. Test the exact post-redirect endpoint, including hostname, port, and TLS mode. If the application reads from replicas, test the actual replicas selected.

### Step 5: Fix Based on Identified Evidence

| Evidence | Appropriate change |
| --- | --- |
| Standalone client receives MOVED from Cluster | Use the right Cluster client/factory model |
| Redirect target is an unreachable address | Fix networking or advertised endpoint/mapping per design |
| TLS fails on only one node | Fix endpoint identity, certificate, or CA on that path |
| CROSSSLOT with two keys in different slots | Fix key boundaries or split requests handling partial results |
| Refresh not running as configured | Verify options are set before connection creation and check effective config |
| CLUSTERDOWN with missing coverage | Address Cluster health per operational runbook |

### Step 6: Verify Across All Required Paths

Test representative keys across relevant shards, multi-key operations, and new connections. If the root cause involved failover or resharding, run verification covering that event in a suitable test environment.

One PONG after fixing is insufficient to prove routing errors are gone. Likewise, GET returning nil only confirms the read path and absence of a value; use known fixtures if proving data accuracy.

## 11. Three Scenarios to Practice Reasoning

### Scenario A: Enabling -c Still Times Out

CLI without Cluster mode receives MOVED. Enabling `-c` makes it follow the redirect, yet it times out against an internal container address. Both results complement each other: the protocol layer pointed to the right next hop, while the network path to that address fails from where CLI runs.

Inspect advertised endpoints and network design rather than concluding "`-c` had no effect". After fixing, retest the same key from the application network and test a key belonging to another shard.

### Scenario B: Java MGET Works, Two-Key Script Fails with CROSSSLOT

Java calls the advanced Cluster API capable of splitting MGET by slot, so read results get merged. A script requiring two keys to work in a single slot fails.

What needs fixing is the assumption about atomic boundaries, not script timeouts. If both keys belong to one entity needing joint updates, design a tag per entity and plan data migration. If they are independent, preserve partitioning and handle partial outcomes cleanly in the application.

### Scenario C: After Resharding, Errors Disappear on App Restart Then Return

Restarting makes the client reload topology, so symptoms vanish briefly. That points toward inspecting refresh mechanisms, new node endpoints, and effective client configuration. It does not prove a scheduled restart cadence is needed.

Correlate redirects, topology age, refresh logs, and failing endpoints. If the client keeps receiving a topology containing the same unreachable address, more frequent refreshes only re-learn unusable data.

## 12. Practice with Clear Pass Criteria

Use a dedicated test Cluster with fixture keys and appropriate accounts. You do not need to force resharding or alter production settings to learn how to read messages.

1. Compute slots for several keys sharing a prefix and several sharing a tag; explain the outcomes.
2. Send GET via `redis-cli` without `-c` to a node not holding the slot, then retry with `-c`.
3. Issue a multi-key request confirmed to span different slots via CLI; record the raw CROSSSLOT.
4. Design two keys for an order sharing a tag, then describe the operation needing atomicity and how to execute it.
5. Compare the server-returned topology with endpoints the application can actually connect to.
6. If the lab includes a planned reshard, observe redirects and transient errors on a timeline without assuming a single specific message must appear on every version.

For each exercise, record "proven" and "not proven". For example: following a redirect and getting a fixture successfully proves the path to that shard works; it does not prove all shards, replicas, or failovers work.

Self-check questions:

- Why can two keys on the same primary still trigger CROSSSLOT?
- Upon receiving ASK, why not update the slot map the same way as MOVED?
- What goes wrong if ASKING and the subsequent command are borrowed from two different connections?
- Why is a single reachable seed not enough for Redis Cluster?
- How does client-split MGET differ from native MGET regarding atomicity and partial failures?
- Does raising `maxRedirects` fix an unroutable container endpoint?
- What must you check before switching from old keys to keys with hash tags?

Accurate diagnosis begins by separating data-placement errors from path errors. MOVED and ASK require a protocol-aware client; CROSSSLOT requires operations respecting slot boundaries; network, TLS, and topology settings must let clients reach every node the protocol points to.