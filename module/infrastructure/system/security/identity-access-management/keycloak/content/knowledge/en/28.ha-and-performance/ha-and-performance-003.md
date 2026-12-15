# Distributed Caching and Data Consistency

A Keycloak cluster has multiple instances serving logins, token issuance, and identity administration concurrently. Caching helps reduce database access and maintain necessary state for multi-step flows. However, having multiple copies of data raises a question: when one node modifies a user, permission, or session, how and when do other nodes learn about the change?

Within the **HA and Performance** chapter, this lesson explains Keycloak's cache types, invalidation mechanisms, data distribution, and the limitations to understand when evaluating consistency. The focus is on operating a centralized identity platform in general, without going into Java or Spring programming.

## 1. Learning Objectives and Scope

After this lesson, learners can:

- Distinguish persistent data, cached data, and transient flow state.
- Explain local, replicated, and distributed caches in a Keycloak cluster.
- Describe how nodes evict stale data after an update.
- Distinguish cache hit, eviction, expiration, and invalidation.
- Evaluate the impact of owners, topology, node loss, and network partitions.
- Verify consistency using real-world identity flows.

The lesson uses a single-cluster model with embedded Infinispan as the main example. Persistent sessions, stateless deployments, external caches, and multi-cluster setups can change where state is stored. Always verify the version, features, and actual architecture before applying statements about a specific cache.

Do not use a cache diagram from an older version to conclude that all sessions today exist only in RAM. Modes and defaults have evolved across version lines.

## 2. Data Sources and Caches Have Distinct Roles

Consider three groups:

| Group | Examples | Key Question |
|---|---|---|
| Persistent data | Realm, client, user, role, and data saved to the database | Can it be recovered from the database in its saved state? |
| Cached copy of persistent data | Entities or sessions kept in memory for fast reads | When the cache copy is lost, can it be reloaded from the source? |
| Transient flow state | Authentication session in the corresponding embedded model | If all copies are lost, must the user restart the flow? |

Losing a cache of persistent data typically causes a cache miss and a reload. A region holding transient state without an equivalent backing store can cause loss of in-progress work. Residing in memory together does not mean having the same impact when cleared.

```text
Shared database
    ├─ persistent realm / user / client / permission data
    └─ sessions when the corresponding persistent mode is used

Keycloak cluster
    ├─ local entity caches on each node
    ├─ invalidation notification channel
    └─ distributed caches for data per configured mode
```

Caching does not replace database backups. Having multiple copies in RAM also does not automatically create recovery history when data is accidentally deleted or validly overwritten system-wide.

## 3. Local, Replicated, and Distributed Caches

Keycloak uses Infinispan for distributed caching in the embedded model. Common groups include local caches for realms/users/authorization, the replicated `work` cache to broadcast invalidations, and distributed caches for corresponding states. [Keycloak — Configuring distributed caches](https://www.keycloak.org/server/caching).

| Type | Interpretation | Main Trade-off |
|---|---|---|
| Local | Each node keeps its own set of entries | Fast local reads; needs a way to know when source data changed |
| Replicated | Entries in that region are pushed to members via the cache mechanism | Multiple nodes hold the data; transfer cost depends on node count and writes |
| Distributed | Entries are assigned to a set of owners in the cluster | Shares memory; may require accessing another node |

The name "distributed cache" does not mean every node holds every entry. The name "local cache" also does not mean local data is allowed to stay stale forever: Keycloak needs an invalidation mechanism so nodes do not keep trusting old copies after an update.

### Cache Groups to Identify

| Group | General Role |
|---|---|
| `realms`, `users`, `authorization` | Reduces repeated reads of entities and related relationships |
| `keys` and related verification caches | Holds data such as external public keys per corresponding policy |
| `work` | Broadcasts short-lived invalidation messages between nodes |
| `authenticationSessions` | In-progress authentication state in models using this cache |
| `sessions`, `clientSessions`, offline session caches | Caches or stores holding sessions depending on features and version |
| `actionTokens`, login failure data | Role and storage location must be checked against mode/version |

Do not treat this list as a fixed contract for every deployment. Some data moves to the database in newer modes or versions; inventory the actual caches created and the recovery source for each group.

## 4. Local Caches Stay Consistent Through Invalidation

Suppose A and B both cache a client's configuration. When updated through a supported administrative path, Keycloak must notify relevant nodes to evict data that is no longer accurate.

Illustrative logical flow:

```text
1. Node A processes a client configuration change.
2. The change is saved via Keycloak/database transaction mechanism.
3. The invalidation mechanism notifies nodes that related data changed.
4. Node B evicts the invalidated cache copy.
5. The next read loads fresh data from the source.
```

This is a logical description, not a guarantee that the five steps are an atomic operation across all layers. In a single-cluster setup, Keycloak describes `work` as a replicated cache carrying invalidation messages; it is not a long-term store for all client or user data. [Keycloak — Invalidation of local caches](https://www.keycloak.org/server/caching#_invalidation_of_local_caches).

### Invalidation Differs from Entity Data Replication

A notice stating "this entry changed" allows nodes to discard the stale copy and reload it when needed. It does not necessarily push the entire new entity into every node's local cache immediately.

After invalidation works properly, the next request on B may be slower due to a cache miss. This can be normal behavior, not proof that B is outside the cluster.

### Do Not Edit the Database Directly as a Routine Update Path

A SQL statement modifying data can bypass Keycloak's validation, events, and invalidation. Other nodes may continue holding old entities, causing the system to behave differently per node.

Changes to realms, clients, users, or permissions should go through supported APIs/tools. Database operations for migration or recovery must follow specialized runbooks that control node and cache state.

## 5. "Consistency" Must Be Described by Data and Operation

Do not simply call the entire cluster "strongly consistent" or "eventually consistent" without specifying the data class, read/write path, and failure conditions.

More useful specific questions:

- After changing a role, what state do other nodes issue new tokens based on?
- After logout, how does a refresh request on another node behave?
- When the owner of an authentication session is lost, can the next authentication step continue?
- When the database is unavailable while some caches still hold data, which operations are rejected?
- When invalidation is delayed, how does the system detect and recover?

### A Database Does Not Replace Cache Communication

Two nodes connected to the same database without proper invalidation exchange can still read different cached copies. Conversely, a cluster view with all nodes does not prove every database query uses a data source with appropriate consistency.

If database infrastructure uses replicas or failover, database read/write guarantees are also part of the design. Do not arbitrarily add asynchronous replica read paths for identity data just because caching is already distributed.

### One Successful Operation Does Not Verify the Entire Path

The Admin API returning success on A proves that operation met the API's conditions at that moment. To evaluate cluster-wide behavior, you must test relevant read paths or behaviors on B/C and designed failure states.

Do not assume a universal TTL ensures all data "will be right after a few seconds." Invalidation, expiration, and persistence for each cache have distinct mechanisms.

## 6. Persistent Sessions and In-Progress Login State

In persistent sessions mode, corresponding user sessions and client sessions are stored in the database; session caches may retain data to reduce read trips. Losing a cache entry can result in a reload rather than automatic session loss. Current documentation also covers modes that do not cache persistent sessions, trading off memory, network, and database load. [Keycloak — User session caching](https://www.keycloak.org/server/caching#_user_session_caching).

This differs from an authentication session of an incomplete login flow in the embedded model. A user with an established SSO session and a user mid-way through entering an OTP do not necessarily experience the same impact when nodes restart.

| Scenario | What to Determine |
|---|---|
| Losing a session cache entry | Can it be reloaded from the persistent store? |
| Losing the node holding an authentication session | Is there a valid remaining owner/copy? |
| Full cluster restart | Which data lives in the database and which lives only in caches? |
| Changing session mode/feature | Are there migrations or behavioral changes requiring testing? |

Older volatile session modes kept sessions only in cache and behaved differently when the whole cluster stopped. Do not apply conclusions from that mode to persistent sessions, or vice versa.

With newer stateless/multi-cluster modes, more state can move to the database. Read architecture and migration guides rather than assuming toggling a flag keeps all load and failover characteristics intact. [Keycloak — Upgrading and session storage changes](https://www.keycloak.org/docs/latest/upgrading/).

## 7. Owners, Copies, and Failure Domains

A distributed cache assigns entries to one or more owners. Owners participate in holding/serving entries per the cache mechanism; requests hitting a node without a local copy may require network communication.

Conceptual example of a cache designed with two owners:

```text
Entry A → node 1 and node 3
Entry B → node 2 and node 4
Entry C → node 1 and node 4
```

Two owners here is purely illustrative, not the default for every Keycloak cache. In particular, caches of already-persisted data may distribute differently from caches holding transient state.

### Copies Must Span Meaningful Failure Domains

Two owners on two Pods on the same host can both be lost when that physical node fails. To increase fault tolerance, consider machine, rack, availability zone, or site according to supported models.

Keycloak supports topology information to help distribute data across failure domains; scheduling such as anti-affinity/topology spread also needs to align with the actual architecture. [Keycloak — Topology-aware distribution](https://www.keycloak.org/server/caching#_topology_aware_data_distribution).

Increasing owners typically raises memory and replica update costs. Decreasing owners can lower costs but alters fault tolerance for copies of cache-only data. Do not change owner counts from an old example without checking whether that cache has a durable source and whether the modification is supported.

### Rebalancing on Membership Changes

When nodes join or leave the cluster, data may move to new owners. That process consumes network, CPU, and memory; latency can rise temporarily even when user traffic stays constant.

Continuous scaling or restarting many nodes simultaneously can cause the cluster to spend significant effort on membership and state transfer. Allow the cluster to stabilize and measure this behavior in the rollout plan.

## 8. Sticky Sessions Optimize Access Paths

Session affinity helps direct related requests to a favorable node for state handling, reducing remote owner lookups and inter-node traffic. It can be especially useful for multi-step authentication sessions. [Keycloak — Sticky sessions](https://www.keycloak.org/server/reverseproxy#_enable_sticky_sessions).

Sticky sessions are not a persistence mechanism and do not replace replication. When the chosen node is lost, the load balancer must route requests based on backend health; continuity depends on where data still exists.

Also do not use affinity to mask a cluster split into unsynchronized groups. In that scenario, a user might think everything works simply because they keep hitting A, while B holds different data.

When verifying consistency, actively route through multiple nodes using controlled test mechanisms. Do not conclude the entire cluster is consistent from a single session pinned to the same instance.

## 9. Discovery, Transport, and Cluster Identity

Discovery helps nodes find members. Transport allows members to actually exchange data. Finding node names does not prove all bidirectional paths are working.

In current versions, Keycloak describes the default `jdbc-ping` stack using the database for discovery and TCP for communication. Distributed caching can be enabled via `cache=ispn`; `cache=local` is for development/testing and does not replace a production cluster. [Keycloak — Enabling distributed caching](https://www.keycloak.org/server/caching#_enable_distributed_caching).

Illustrative configuration snippet for versions supporting these options:

```properties
cache=ispn
cache-stack=jdbc-ping
```

This is not yet a complete cluster configuration. You must ensure proper database setup, bind/advertise addresses, DNS/routing, transport ports, and failure detection.

### Same Deployment vs. Independent Deployments

Nodes belonging to the same cluster need consistent cluster configuration. If two deployments meant to be separate discover each other, data and membership can cross unintended boundaries.

Conversely, simply setting different cluster names while sharing a database does not automatically create a safe two-cluster architecture. A supported inter-cluster invalidation mechanism is required; current Keycloak documentation specifies separate conditions for stateless and multi-cluster models.

Do not stretch a single-cluster across a WAN or multiple sites arbitrarily. Latency, partitions, database replication, and failover must belong to an evaluated HA architecture. [Keycloak — HA architectures](https://www.keycloak.org/high-availability/introduction).

## 10. Node Loss, Network Partition, and Recovery

| Incident | Impact to Evaluate |
|---|---|
| One node stops with graceful shutdown | Traffic draining, owner handoff, and data transfer per cluster mechanism |
| One node is killed abruptly | Failure detection, remaining copies, and in-flight requests |
| Loss of all owners for transient data | Related flows may need to restart |
| Loss of persistent data cache | Reloading from database, increased load and latency |
| Network split between nodes | Membership, timeouts, data reachability, and receiving invalidations |
| Database failure | Operations requiring durable reads/writes may fail even if caches hold entries |
| Recovery after partition | Verifying cluster state, source data, and consistent serving ability |

Do not treat cache hits as a way to run indefinitely when the database is down. Logins, refreshes, or administration may need transactions, state checks, or data writes; having a few copies in RAM does not prove the full flow is safe.

### Partitions Have No Single Universal Solution Across All Caches

Behavior during a partition depends on cache settings, data type, durable source, and version. Do not assume both sides can safely continue all operations and that data will magically merge accurately for permissions or single-use tokens.

The design must specify which side continues serving, when readiness changes, how the load balancer drains traffic, and how recovery is checked. Do not tweak partition handling to allow more operations just to make health checks green without assessing correctness.

For multi-cluster models, beyond caching, there are dedicated requirements for databases, clock synchronization, and failed-site detection. The v2 guide describes invalidation and membership mechanisms that rely on time; this is not the same communication path as a simple single-cluster. [Keycloak — Multi-cluster v2](https://www.keycloak.org/high-availability/multi-cluster-v2/introduction).

## 11. Eviction, Expiration, and Invalidation

| Mechanism | Reason Entry Leaves Cache | Does It Mean Source Data Is Deleted? |
|---|---|---|
| Eviction | Capacity limits or replacement policy | Usually no for data with a durable source |
| Expiration | Entry/cache time-to-live reached | Depends on data type and expiration semantics |
| Invalidation | Known that cached data is no longer trusted | Not necessarily; subsequent reads can load fresh data |
| Business deletion | User/admin actually deletes or revokes | Needs propagation per the resource's mechanism |

With a persistent session cache, eviction does not automatically mean logout if the session remains valid in the database. Conversely, do not arbitrarily add eviction to regions holding transient state just to save memory; losing state can break flows or alter security behavior.

Cache TTL is also not the SSO session, access token, or refresh token lifetime. An entry remaining in RAM does not make an expired token valid; an entry removed from RAM does not necessarily invalidate a token or session.

### Entry Count Does Not Equal User Count

One user can have multiple sessions; one session can have multiple client sessions. Entry size depends on fields and associated state. Therefore, do not equate the database user count directly to the entry count needed in every cache.

A rough memory estimate for an evenly distributed cache is:

```text
Total replica data bytes ≈ retained entries × average size × replica count

Average bytes per node ≈ total replica data bytes / node count
```

For an assumed example of 100,000 entries averaging 1 KB with two copies, raw data is around 200 MB before overhead. That figure excludes object/index overhead, metadata, transport, rebalancing, process memory, and other caches; nor is it a default Keycloak session cache metric.

For capacity-bounded caches, increasing cache size can reduce database reads at the cost of higher RAM. Shrinking caches increases misses and database load. Run representative load tests rather than just maximizing hit ratio.

## 12. Cache Consistency Differs from Application Token Revocation

Suppose an administrator removes a user's role. There are at least three distinct layers to separate:

```text
Role data changes in Keycloak
    → related entity caches and sessions/flows are handled
    → new tokens are issued according to updated state

Access token issued before the change
    → remains a JWT with old claims
    → API handles it according to its expiration and verification/revocation policy
```

Invalidating the user cache does not rewrite tokens an API has already received. If an API validates JWTs locally, it does not instantly know about every role change or logout in Keycloak just because cluster caching works well.

To evaluate permission revocation, test new tokens, refreshes, sessions, and old tokens at the API separately. Similarly, public key caching inside applications is a separate layer from Infinispan caches inside Keycloak.

Confusing these two layers leads to misdiagnosis: seeing old tokens still carry permissions and blaming broken inter-node invalidation, or seeing new tokens are correct and concluding all prior tokens are immediately invalidated.

## 13. Protecting and Observing Caches as Identity Components

Cluster traffic can carry identity data and session state. Restrict access to the right nodes, ports, and deployments. Do not expose cache transport to the Internet or allow unrelated workloads to join the cluster.

Current TCP stacks support protecting transport with TLS in their corresponding default configurations. When using a service mesh or custom certificates, verify the peer authentication model and avoid conflicts preventing nodes from connecting. [Keycloak — Securing transport stacks](https://www.keycloak.org/server/caching#_securing_transport_stacks).

Signals to observe include:

| Signal | What to Understand |
|---|---|
| Cluster membership/view | Are expected nodes present; is it changing constantly? |
| Remote operation latency/errors | Are owner communications or invalidations having issues? |
| Rebalance/state transfer | Is the cluster stable or continuously redistributing data? |
| Entry count, hit/miss, eviction | Is capacity appropriate for the workload? |
| Database activity | Do cache misses or restarts spike reads/writes and pool waits? |
| Per-node flow errors | Are there signs of configuration or data divergence across instances? |
| Memory and network | Is there resource pressure correlated with caching? |

Metric names and enablement capabilities must be checked against the version. Do not log tokens, credentials, or entire cache entries to prove synchronization; use test identifiers and non-sensitive states.

Do not flush all caches as a first reflex during an incident. Doing so can cause a database read spike, lose transient state, or mask network root causes. If cache manipulation is needed, determine the exact type, scope, impact, and recovery path.

## 14. Verifying Consistency Across Multiple Nodes

Use synthetic realms and users in a test environment. Ensure test requests can be routed in a controlled manner to specific nodes while preserving proper hostname and TLS context.

A test matrix should include:

| Scenario | Evidence to Collect |
|---|---|
| Read client/user on A and B to warm caches | Confirm both nodes participate in the test |
| Update attribute or role via supported admin path | Re-read state and new tokens on nodes match expectations |
| Revoke permission and check new/old tokens separately | Distinguish invalidation from JWT lifecycle outside Keycloak |
| Multi-step login then switch node | Authentication state continues per architectural capability |
| Kill a node holding state | Failover, transient errors, and state loss bounds measured |
| Restart all nodes with persistent sessions | Confirm stored sessions recover as designed |
| Slow/block transport in lab | Observe membership, timeouts, readiness, and traffic drain conditions |
| Shrink cache or force controlled cache misses | Database has sufficient capacity and system recovers |
| Add/remove nodes | Rebalancing completes without churn or prolonged errors |

Do not test partitions by blocking production networks without an operational plan. In the lab, maintain management paths and recovery capabilities so the test does not turn into an unrecoverable state.

Results should record timestamps, nodes, operations, expected/actual states, latency, and related logs/metrics. Testing once on a single node with sticky sessions does not prove cluster-wide consistency.

## 15. Decisions to Document in the Design

Before finalizing cache configuration, explicitly document:

- Version, features, session model, and HA architecture in use.
- Which data resides in the database, cache, or both.
- How invalidation propagates within the cluster and across clusters if applicable.
- Which caches have owners/copies, their recovery sources, and failure domains.
- Discovery, transport, addresses/ports, TLS, and network permissions.
- Supported entry/memory limits alongside database trade-offs.
- Role of sticky sessions and behavior upon node loss.
- Reactions to partitions, full cluster restarts, database failover, and rollouts.
- Test results and required alert thresholds.

Current Keycloak documentation favors supported cache options and places limits on customizing cache XML. Do not deeply modify default configurations just because an old guide once worked; verify the support scope of the running version. [Keycloak — Cache configuration defaults](https://www.keycloak.org/server/caching#_modifying_cache_configuration_defaults).

Distributed caching helps Keycloak serve quickly and share state, while correctness depends on coordinating database, invalidation, ownership, and networking. Understanding the data source of each cache and verifying behavior across multiple nodes enables operations teams to accurately evaluate both the performance and fault tolerance of the identity platform.