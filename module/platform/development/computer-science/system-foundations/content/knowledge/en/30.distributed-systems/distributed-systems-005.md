# Service Discovery, Node Identity, and Membership Changes

In a distributed system, a service can run across multiple machines or multiple containers. Instances can be newly created, restarted, migrated to another machine, scaled with load, or removed during new version rollouts. Clients need to know which addresses to send requests to; nodes in a cluster also need to know who is participating, who has authority to hold data or vote, and how to update the membership list when the cluster changes.

Two mechanisms often appear together:

- **Service discovery:** finding the currently available endpoints of a logical service so a client or proxy can route requests.
- **Membership (cluster membership):** managing the set of nodes participating in a cluster, their roles, and changes to that set of nodes.

They are related but not identical. An endpoint appearing in a service registry is not necessarily a voting member in a consensus cluster. Conversely, a node may be a member of a storage cluster without directly receiving HTTP traffic from clients. Separating these two layers allows the system to scale, replace nodes, and recover from failures safely.

## 1. Service, Instance, and Node

Before discovering a service, distinguish the logical name from where the program actually runs.

- **Service:** a logical capability that the system provides, such as `payment-service` or `inventory-service`.
- **Service instance:** a specific running process or workload providing that service.
- **Endpoint:** the address and port a client can connect to, typically including IP/hostname, port, and sometimes protocol or metadata.
- **Node:** a virtual machine, physical machine, container host, or infrastructure unit participating in a cluster.
- **Cluster:** a group of nodes collaborating to provide a function such as storage, processing, or coordination.

A service can have multiple instances:

~~~text
                  payment-service
                         |
          +--------------+--------------+
          |              |              |
       instance A     instance B     instance C
       10.0.1.12      10.0.2.18      10.0.3.21
       port 8080      port 8080      port 8080
~~~

Clients typically want to call the stable name `payment-service` rather than knowing every IP address in advance. Service discovery resolves the logical name into a list of usable endpoints.

### Why Should Addresses Not Be Hardcoded in Clients?

Instance addresses can change because:

- A container or virtual machine is recreated and receives a new IP.
- An instance fails or is stopped for maintenance.
- The system scales instances up or down according to load.
- A new version is deployed alongside the old version.
- Workloads are moved to another node or network zone.
- Routing configuration changes by region, tenant, or policy.

If a client hardcodes an instance's address, the configuration quickly becomes stale. Every infrastructure change forces updating and redeploying many clients. Discovery decouples the service name from actual network addresses.

## 2. How Does Service Discovery Work?

Service discovery answers the question: **which endpoints currently provide the service I need to call?**

A general flow:

1. A service instance starts up.
2. The instance registers its service name, endpoint, and metadata into a registry, or the infrastructure platform observes the workload automatically.
3. The registry or control plane checks instance health.
4. A client, load balancer, or proxy queries the endpoint list.
5. Requests are routed to an appropriate endpoint.
6. When an instance stops or is no longer ready, its endpoint is removed from the list eligible to receive traffic.

~~~mermaid
sequenceDiagram
    participant I as Service instance
    participant R as Service registry
    participant C as Client / proxy
    I->>R: Register service, endpoint, metadata
    loop Health checking
        I->>R: Heartbeat / lease renewal
        R->>I: Lease status or health check
    end
    C->>R: Look up service endpoints
    R-->>C: Valid endpoint list
    C->>I: Send request
    I-->>C: Response
~~~

A registry can be a standalone component, part of an orchestration platform, or implemented via DNS. There is no single approach suitable for all systems.

### What Does a Service Registry Store?

A registry record typically contains:

| Attribute | Meaning |
|---|---|
| Service name | Logical name, e.g., `payment-service`. |
| Instance ID | Identifier for a specific running instance. |
| Host/IP and port | Connection address for the instance. |
| Protocol | HTTP, gRPC, TCP, or another protocol. |
| Health/readiness | Whether the instance is eligible to receive requests. |
| Zone/region | Deployment location for locality routing or policy compliance. |
| Version | Software or API version. |
| Tags/metadata | Role, capacity, deployment group, or filtering attributes. |
| Lease/expiry | Time by which the registration must be renewed or expires. |

Metadata should be limited to routing and endpoint selection information. The registry should not become an arbitrary configuration store or a place for secrets.

## 3. Service Discovery Models

### Static Configuration

The list of addresses is declared in configuration:

~~~yaml
services:
  payment-service:
    endpoints:
      - host: 10.0.1.12
        port: 8080
      - host: 10.0.2.18
        port: 8080
~~~

The advantages are simplicity, clarity, and no need for a dynamic registry. The disadvantage is that the list must be updated whenever instances change; configurations can become stale or inconsistent across clients.

This model suits small systems, test environments, or node sets that rarely change. As instance count and change frequency grow, manual maintenance becomes difficult.

### DNS-Based Discovery

DNS can map a service name to IP addresses. A client queries a name such as `payment.internal.example` and receives one or more A/AAAA records. SRV records can provide additional port and service details.

Conceptual query example:

~~~text
payment.internal.example.  30  IN  A  10.0.1.12
payment.internal.example.  30  IN  A  10.0.2.18
~~~

TTL indicates the recommended cache duration for the record. Short TTLs help endpoint changes propagate faster but increase DNS query load. Long TTLs reduce DNS load, but clients may continue using old addresses longer.

DNS discovery is simple and widely integrated, though one must understand caching behavior in resolvers, runtimes, and applications. Some clients resolve DNS only once at startup; changing TTL does not automatically force those clients to re-resolve.

### Central Registry

Instances register into a shared store. Clients query the registry directly or receive updates from an agent.

A registry can support:

- Registering and deregistering instances.
- Heartbeats or leases.
- Health status.
- Filtering endpoints by tag, version, zone, or protocol.
- Watch/subscribe notifications for changes.
- Access control over who may register which service.

The registry becomes a critical control plane component. It must be deployed with fault tolerance, necessary state persistence, and restricted write permissions to prevent a rogue instance from corrupting the endpoint list.

### Client-Side Discovery

The client queries the registry, receives the endpoint list, and chooses where to send requests itself:

~~~mermaid
flowchart TD
    A["Client needs to call service"] --> B["Query registry"]
    B --> C["Receive endpoint list"]
    C --> D["Select endpoint by policy"]
    D --> E["Send request directly"]
    E --> F{"Request succeeded?"}
    F -->|Yes| G["Process response"]
    F -->|No| H["Mark temporary error / pick another endpoint"]
    H --> D
~~~

Advantages:

- Clients can apply load balancing based on latency, zone, or capacity.
- No intermediary proxy is needed for every request.
- Clients can cache endpoints to reduce registry queries.

Limitations:

- Every client type needs discovery libraries or logic.
- Stale caches may retain stopped endpoints.
- Retries, circuit breakers, timeouts, and load balancing must be implemented consistently across many clients.

### Server-Side Discovery

Clients send requests to a load balancer or proxy with a stable address. That component looks up endpoints and forwards requests:

~~~mermaid
flowchart LR
    C["Client"] --> L["Load balancer / proxy"]
    L --> R["Registry / control plane"]
    R --> L
    L --> A["Instance A"]
    L --> B["Instance B"]
    L --> D["Instance C"]
~~~

Advantages are simpler clients and centralized routing policies. Limitations are that the proxy/load balancer must scale and be fault-tolerant; it also adds a network hop and can become a bottleneck if poorly designed.

### Service Mesh and Sidecar

In some architectures, a sidecar proxy runs alongside each workload. The proxy receives endpoint configurations and routing policies from the control plane, then handles connections, load balancing, retries, timeouts, and telemetry.

A service mesh can standardize communication across many services, but increases operational components and complexity. Discovery still needs a reliable source of truth; a proxy cannot make a stale endpoint healthy.

## 4. Registration, Heartbeats, Health Checks, and Leases

A registry must determine whether an instance is alive and eligible to receive traffic. Seeing a registration entry alone is not enough to conclude an instance is healthy.

### Registration and Deregistration

An instance can register on startup and deregister before shutting down:

1. Initialize configuration and dependency connections.
2. Start the listener.
3. Complete startup checks.
4. Register or transition readiness to ready.
5. Serve requests while active.
6. On shutdown, stop accepting new requests.
7. Deregister or wait for lease expiration.
8. Complete in-flight requests and close the listener.

Deregistering before stopping reduces new requests hitting a terminating instance. However, deregistration cannot instantly clear every cache in clients or proxies; draining still needs to handle in-flight requests and stale endpoints.

### Heartbeat

An instance can send periodic heartbeats to prove it can still reach the registry. If the registry misses heartbeats within a timeout, it may mark the instance as suspected or expire its lease.

Heartbeats do not prove full application functionality is working properly. A process can keep sending heartbeats while a dependent database has failed, thread pools are exhausted, or an endpoint cannot process requests.

### Liveness, Readiness, and Startup

Three health concepts typically serve different purposes:

- **Liveness:** is the process still alive and capable of recovering? If it fails repeatedly, the platform may restart the instance.
- **Readiness:** is the instance ready to accept requests? If not, remove it from traffic without necessarily restarting it.
- **Startup:** has the application finished initializing? This check prevents applying liveness too early during slow startups.

For example, a freshly started service loading a cache may not be ready yet, even though the process is alive. Using readiness failures to continuously restart the instance can trap the system in a startup loop.

Health checks should reflect their true purpose. A transient dependency outage should not fail liveness if restarting the process cannot fix that dependency; doing so can trigger restart loops.

### Leases and TTL

A **lease** is a right or registration valid for a bounded duration. The instance must renew before the lease expires. If the instance dies or loses connectivity, the lease eventually expires and the registry can remove the record.

Leases prevent records from persisting forever after an instance dies, though with a limitation: a slow or network-isolated instance may still be running after the registry has expired its lease. Thus, lease expiration does not prove the process stopped; it only states that the registry no longer has valid proof of time-bounded participation.

For tasks capable of writing data or holding leadership, leases should pair with an epoch/fencing token at the target resource so an old instance cannot continue writing after authority transfers.

### Heartbeat Interval and Timeout

If heartbeats are too frequent, the system adds network and registry load. If too sparse, failure detection slows down. Too short a timeout risks false positives during network slowness; too long a timeout leaves dead endpoints around too long.

Choose intervals and timeouts based on observed latency, network variability, startup times, cluster size, and recovery objectives. Backoff or jitter can be used to avoid all instances sending heartbeats simultaneously.

## 5. Service Identity and Node Identity

Service discovery needs stable service names, whereas membership needs precise identification of each member. The two types of identifiers serve different purposes.

### Service Name

Service name describes a logical function, such as `catalog-service`. This name outlives individual instances and can point to multiple endpoints. Clients generally depend on the service name rather than individual instance IDs.

### Instance ID

Instance ID identifies a specific running incarnation. When a container is deleted and recreated, the new instance should receive a new ID even though it serves the same service name. The ID can be a UUID or a platform-assigned identifier.

### Node ID

Node ID identifies a cluster member. In a storage or consensus cluster, this ID may appear in logs, replication configurations, partition metadata, or voting lists. Node IDs must have uniqueness rules within the cluster scope.

### Distinguishing Identifiers

| Identifier | Scope | Example | Lifecycle |
|---|---|---|---|
| Service name | Logical capability | `payment-service` | Usually long-lived and stable. |
| Instance ID | A single run | Container UUID | Usually changes when the instance is recreated. |
| Node ID | Cluster member | `storage-node-07` | Can remain stable across restarts if the node rejoins with proper identity. |
| Incarnation/epoch | Node generation or ownership | `epoch=18` | Increments when a node restarts or authority is reassigned per protocol. |
| Network address | Contact address | `10.0.2.18:8080` | Can change at any time. |

Do not use an IP address as a node ID if IPs can be reassigned. Nor should a hostname be treated as a secure identity if hostnames can collide or change. Identifiers need clear allocation and retention rules.

### Stable Identity and Startup Generation

A node may keep its Node ID across restarts while getting a new incarnation/epoch. This helps other members distinguish stale messages from a previous generation from new messages.

For example:

1. Node `N7` is running with incarnation 12.
2. The node loses power and restarts.
3. It rejoins with the same Node ID `N7` but incarnation 13.
4. Members receiving incarnation 13 will not allow old state messages from incarnation 12 to overwrite new state.

Some protocols increment a local incarnation counter on the node; other systems use terms, generations, or epochs issued by a control plane. Exact mechanisms depend on the protocol.

### Reused IDs and Fencing

If a Node ID is assigned to a new machine while the old machine is still running due to a network partition, two processes may both believe they are that node. This is dangerous for write authority or voting.

A fencing token is a monotonically increasing generation number. The target resource accepts operations only from the current token or newer tokens. When authority transfers from an old node to a new node, operations with the old token are rejected.

Fencing is effective only if the storage or target service validates the token. Simply emitting an epoch in metadata without checking it at write time does not stop an old node from continuing to mutate state.

## 6. Failure Detection Is Not Proof a Node Is Dead

In a distributed system, an unresponsive node might:

- Have crashed or lost power.
- Be hung or overloaded.
- Experience a long pause due to garbage collection or scheduler delays.
- Have lost network paths to some nodes while still communicating with others.
- Be blocked by a firewall or routing rule.
- Be processing slower than the timeout.

Another node cannot rely solely on a timeout to know the exact cause. In an asynchronous network model, latency has no known bound; a slow node can appear indistinguishable from a dead node.

### Failure Detectors

A failure detector uses heartbeats, timeouts, probes, or response-time statistics to make a judgment. The output is typically **suspect** or **unreachable**, not necessarily physical proof that the node stopped.

Some systems use a phi accrual failure detector: instead of a binary alive/dead output, it computes a suspicion score based on the heartbeat latency distribution. The application chooses thresholds based on sensitivity to false positives and false negatives.

### False Positives and False Negatives

- **False positive:** a live node is marked failed. The system may remove the node from traffic, transfer authority, or create unnecessary replicas.
- **False negative:** a failed node is still treated as healthy. Requests keep going to a broken endpoint or the cluster waits too long.

Short timeouts reduce detection time but increase the risk of false positives. Long timeouts reduce false failure reports but slow recovery. This is a trade-off that must be measured using operational data.

### Suspect Before Removal

A membership protocol may transition nodes through states:

~~~mermaid
stateDiagram-v2
    [*] --> JOINING
    JOINING --> ALIVE: verify join
    ALIVE --> SUSPECT: probe / heartbeat timeout
    SUSPECT --> ALIVE: node responds, increment incarnation
    SUSPECT --> DEAD: suspicion timeout expired
    DEAD --> LEFT: confirm leave / remove
    ALIVE --> LEFT: graceful leave
    LEFT --> [*]
~~~

The `SUSPECT` state gives nodes time to gather more evidence before changing membership. A suspected node can broadcast a refutation message with a higher incarnation to assert its live state.

Not every protocol uses these exact state names. This is a conceptual model distinguishing active nodes, suspected nodes, nodes confirmed no longer participating, and coordinated leaves.

## 7. Gossip and Decentralized Membership

A central registry is easy to query, but can become a critical dependency. In large clusters, nodes can exchange membership directly via gossip.

### Gossip Dissemination

Each node periodically selects a few peers and sends state information. Peers receive new information and propagate it onward. Over multiple rounds, nodes converge toward a similar membership view.

~~~mermaid
flowchart LR
    A["Node A"] --> B["Node B"]
    A --> C["Node C"]
    B --> D["Node D"]
    C --> D
    D --> E["Node E"]
    E --> A
~~~

Gossip characteristics:

- No single node needs to send every update to the entire cluster.
- Information spreads gradually, not necessarily simultaneously to all nodes.
- Can tolerate some failed nodes or links.
- Dissemination overhead typically scales with rounds and metadata size rather than immediately broadcasting every change to every node.

In return, nodes may temporarily hold different membership views. Applications must not assume every node has seen the same change at the exact same moment.

### SWIM Conceptually

SWIM (Scalable Weakly-consistent Infection-style Process Group Membership Protocol) is a family of membership protocols using probes and gossip:

1. A node picks a peer to ping directly.
2. If no response arrives, it asks several other peers to ping on its behalf (indirect probe).
3. If still unreachable, the node marks the peer as suspect.
4. After a suspicion window, the peer may be marked failed/dead.
5. Membership updates are disseminated via gossip.
6. A suspected node can refute using a higher incarnation number.

The goal is scaling failure detection and membership distribution without requiring every node to ping every other node in each period.

SWIM does not itself provide consensus for all data decisions. A membership view spread by gossip may suffice for routing or monitoring, but is not sufficient on its own to decide who has authority to commit a new consensus configuration.

### Incarnation Numbers and State Updates

Suppose node A receives a message saying node B is suspect at incarnation 8. If B is alive, it can emit a refutation message with incarnation 9. Nodes receiving the higher incarnation prefer the newer state per protocol rules.

Generation numbers help handle late or replayed messages. Using only timestamps from machines with unsynchronized clocks can misorder state comparisons due to clock skew. Protocol-controlled sequence numbers or epochs are generally more reliable.

### Tombstones and Member Removal

When a member is removed, the system may retain a tombstone or `LEFT/DEAD` state record for a window of time to prevent old gossip from resurrecting the node. Deleting all information immediately allows stale messages to trick another member into restoring an outdated record.

Tombstone retention must cover the dissemination and synchronization window. Afterward, records can be compacted or purged according to protocol rules.

## 8. Membership View and Consensus Configuration

A membership view is the list of nodes a component currently knows about. By contrast, a **consensus configuration** is the set of nodes recognized by the consensus protocol to vote and decide log ordering.

The two lists can differ:

- A registry may contain every HTTP instance serving traffic.
- Gossip membership may contain peers exchanging status.
- Consensus configuration contains only nodes permitted to participate in quorum.
- Storage topology may contain nodes storing replicas or shards with specific roles.

Never automatically add every endpoint in a registry to a quorum. Changing consensus membership must follow the cluster's reconfiguration protocol.

### Quorum and Majority

In a majority-quorum consensus cluster, decisions require enough votes from a majority of members in the active configuration. With N members, the majority is:

\[
quorum = \lfloor N/2 \rfloor + 1
\]

Examples:

| Members | Minimum Votes |
|---:|---:|
| 1 | 1 |
| 3 | 2 |
| 4 | 3 |
| 5 | 3 |
| 6 | 4 |

A 3-node cluster generally tolerates 1 node failure while keeping a majority; a 5-node cluster generally tolerates 2 node failures. This is the calculation for a majority quorum in a stable configuration; it does not replace analysis of network failures, transitional configurations, or correlated failures within the same failure domain.

### Why Must Adding or Removing Nodes Be Coordinated?

Suppose the old cluster has nodes A, B, C and the new cluster has B, C, D. If some nodes use the old quorum while others use the new quorum, two groups could both believe they hold enough authority to decide. Reconfiguration must guarantee overlapping transitional configurations according to consensus rules.

### Joint Consensus in Raft

A common reconfiguration approach in Raft is **joint consensus**:

1. The cluster starts from the old configuration `C_old`.
2. Record a transitional configuration containing both `C_old` and `C_new`.
3. During the joint phase, decisions require majorities from both the old and new configurations per protocol rules.
4. Once the transitional configuration is committed, record the new configuration `C_new`.
5. Once the new configuration is committed, the cluster operates under the new membership.

~~~mermaid
flowchart TD
    A["Old configuration C_old"] --> B["Commit joint configuration"]
    B --> C["Joint: require quorums of C_old and C_new"]
    C --> D["Commit new configuration C_new"]
    D --> E["Operate under C_new"]
~~~

Reconfiguration details depend on the Raft implementation and consensus protocol. Never manually edit node lists in config files or registries and assume all nodes will synchronize safely on their own.

## 9. Membership Changes in a Cluster

Membership changes can include:

- **Scale out:** adding nodes to increase capacity or fault tolerance.
- **Scale in:** removing nodes to reduce resource usage.
- **Replacement:** replacing a failed node with a new node.
- **Rolling upgrade:** replacing software versions node by node in waves.
- **Rebalance:** moving data or shards between nodes.
- **Role change:** transitioning roles among leader, follower, voter, learner, or replica.

### Adding a New Node

A general workflow:

1. Provision infrastructure and new node identity.
2. Authenticate the node with the control plane or cluster bootstrap.
3. Assign an initial role, potentially learner/non-voting member.
4. Synchronize necessary configuration and data.
5. Verify the node has caught up and is healthy.
6. Execute reconfiguration so the node becomes a full member if required by the protocol.
7. Update service discovery and allow appropriate traffic.

Do not admit a node into the voting quorum before it has synchronized enough state. A fresh node lacking necessary logs or data can alter quorum size without increasing actual service resilience.

### Removing a Node

1. Mark the node not to accept new work.
2. Migrate data, shards, or replicas to other nodes if needed.
3. Wait for in-flight requests, jobs, and replication to finish or transfer.
4. Execute consensus configuration change if the node is a voter.
5. Verify the new quorum remains operational.
6. Deregister endpoints and revoke node permissions/credentials.
7. Decommission infrastructure once no roles remain.

If the node is the leader, transfer leadership or let the protocol elect a new leader safely. Do not shut down the leader before understanding the impact on quorum and ongoing reconfiguration.

### Learner and Voter

Some protocols allow adding nodes in a learner or non-voting member role. This node receives logs or data to catch up without participating in votes. Once catch-up conditions are met, the control plane can promote it to voter.

Separating these two steps reduces the risk of an unsynchronized new node disrupting quorum. Role names and promotion conditions vary by system.

### Rebalancing Data

Adding or removing storage nodes may require moving partitions, shards, or replicas. This consumes bandwidth, CPU, and I/O; running too aggressively can degrade live traffic.

A rebalance strategy should:

- Throttle data transfer rates.
- Maintain the replication factor or minimum copy count during migration.
- Track progress and errors per partition.
- Support resuming or rolling back a move if a node fails.
- Delete old copies only after new copies are verified.
- Avoid moving too many shards simultaneously and overloading network and disk.

Membership changes and data placement are related but distinct steps. Adding a node to a cluster does not automatically mean data has been evenly distributed onto that node.

## 10. Updating Service Discovery During Deployments and Shutdown

A rolling update may run old and new versions simultaneously. Discovery and routing must handle the transition phase:

1. Start the new instance.
2. Wait for startup to complete.
3. Run readiness checks.
4. Add the new endpoint to the registry or update routing.
5. Shift traffic gradually according to policy.
6. Mark the old instance not to receive new requests.
7. Drain in-flight requests and finish background jobs safely.
8. Deregister the old instance.
9. Stop the old process.

### Connection Draining

Removing an endpoint from a list does not immediately close open connections. Proxies may hold connection pools, HTTP keep-alive connections, or active streams. Instances need a drain window and a reasonable shutdown deadline.

Stopping the listener immediately can abort in-flight requests. Waiting forever can hang deployments on a stalled request. Deadlines, timeouts, and controlled work cancellation are needed.

### Stale Endpoints

Clients may keep old endpoint lists in cache. When a request hits a stopped endpoint:

- Use bounded timeouts.
- Mark the endpoint temporarily unhealthy and refresh discovery.
- Retry against another endpoint if the operation is safe to retry.
- Apply circuit breakers to avoid repeatedly calling failing endpoints.
- Do not retry infinitely or retry in lockstep without backoff.

For write operations, retries can cause duplicate side effects if the server processed the request but the response was lost. Idempotency keys or clear retry contracts are required; discovery does not solve this on its own.

## 11. Example: Service Registration and Routing

A service record can be represented conceptually as:

~~~json
{
  "service": "catalog-service",
  "instance_id": "inst-7f2a",
  "node_id": "node-12",
  "endpoint": {
    "scheme": "https",
    "host": "10.0.4.12",
    "port": 8443
  },
  "zone": "zone-b",
  "version": "v3",
  "readiness": "READY",
  "incarnation": 9,
  "lease_seconds": 30
}
~~~

This is an illustrative data example, not a mandatory schema for any specific registry.

A client calling catalog can:

1. Look up `catalog-service`.
2. Filter endpoints with appropriate readiness.
3. Prefer endpoints in the same zone if policy allows.
4. Select an endpoint using round-robin, weighted round-robin, least-connections, or latency-aware policy.
5. Send the request with a timeout.
6. On connection error, refresh endpoints and try another endpoint per retry policy.

### Endpoint Selection

| Policy | How It Works | Considerations |
|---|---|---|
| Round robin | Cycles through endpoints sequentially. | Simple; ignores capacity or latency. |
| Weighted round robin | Higher-weight endpoints receive more requests. | Weights must be updated when capacity changes. |
| Least connections | Prefers endpoints with fewer open connections. | Requires sufficiently accurate connection counts. |
| Latency-aware | Prefers endpoints with lower latency. | Can oscillate if measured over short windows and reacted to too quickly. |
| Locality-aware | Prefers zones/regions close to client or data. | Needs fallback when the local zone has no healthy endpoints. |

No single load-balancing algorithm is best for every workload. Short, uniform requests may work well with round robin; long-running or uneven-cost requests may benefit from least-connections or load-aware signals.

## 12. Identity and Registry Security

Service discovery is part of the control plane and can influence where sensitive data is sent. If an attacker can register rogue endpoints or tamper with metadata, clients may be redirected to malicious services.

Protection principles:

- Only authenticated workloads or nodes may register.
- Enforce authorization by service name, tenant, and role.
- Use TLS to protect registry connections and control channels.
- Use mTLS or workload identities for service-to-service authentication where appropriate.
- Do not use IP addresses or hostnames as sole proof of identity.
- Protect keys/certificates and establish issuance, revocation, and rotation processes.
- Audit log node additions/removals, role changes, and endpoint updates.
- Restrict who can modify consensus configuration.
- Validate metadata inputs; forbid arbitrary endpoints pointing into sensitive internal networks.

A node's identity must be decoupled from its network address. A node may change IPs while remaining the same member; an IP address may be reused by a different workload. Certificates or credentials bound to workload identity help authenticate principals, while cluster authorization checks remain necessary.

### Bootstrap Trust

When a new node lacks credentials, the system needs a secure bootstrap process to issue its initial identity. For example, the control plane issues a one-time token or verifies through trusted infrastructure, then issues short-lived certificates. Avoid sharing one long-lived secret across all nodes when individual identities can be issued.

When removing a node, revoke or invalidate its credentials per policy. Simply deleting a registry entry does not prevent an old node from calling other services if its credentials remain valid.

## 13. Common Failure Scenarios

### Registry Unreachable

Clients may continue using cached endpoints for a bounded period if policy permits. However, new endpoints will not be discovered and old endpoints may become invalid. Registries should be deployed fault-tolerantly; clients need timeouts, bounded caches, and explicit fallback policies.

### Instance Dead Before Lease/TTL Expires

A failed endpoint can remain in the registry until health checks or leases detect it. Clients may encounter connection errors. Too long a TTL slows detection; too short a TTL risks wrongly evicting instances during network slowness.

### Network Partition

Two groups of nodes cannot communicate and form diverging membership views. Gossip can converge once the network recovers, but temporary membership views must not grant exclusive write authority without consensus or fencing.

### Old Node Returns After Removal

A node may retain stale state or logs. Upon rejoining, it must verify incarnation/epoch, synchronize data, and follow catch-up procedures. Never automatically restore an old node as a voter or leader solely because hostname and Node ID match.

### Two Nodes Using the Same Node ID

Duplicate identifiers can corrupt logs, membership, and data ownership. The registry or control plane needs uniqueness constraints, credential verification, and rejection of a new node if the identity is already held by another active principal without a replacement workflow.

### Changing Quorum Too Early

Adding un-caught-up nodes or removing multiple voters simultaneously can cost the cluster its majority. Changes must proceed step by step per protocol, verifying state and preserving quorum throughout.

### Stale DNS Cache or Client Cache

Clients may keep calling old IPs after DNS or the registry updates. Bounding caches, supporting refresh, and handling connection failures are necessary. TTL is only part of the policy; runtimes and client libraries may maintain separate caches.

## 14. Observability and Membership Operations

Operating discovery and membership requires monitoring both service status and cluster state.

Useful metrics and events:

- Registered endpoints by service, zone, and version.
- Count of `READY`, `NOT_READY`, `SUSPECT`, and `DEAD` instances.
- Age of latest heartbeat and failed lease renewal counts.
- Time from instance startup to readiness success.
- Requests hitting stale endpoints and connection error rates.
- Discovery cache hit/miss rates.
- Membership update propagation latency.
- False suspicion counts (nodes marked suspect and then recovering).
- Leader elections, quorum losses, and reconfigurations.
- Catch-up and rebalance progress per node.
- Tombstone ages and unconverged membership records.

Logs should include service name, instance ID, node ID, incarnation/epoch, zone, version, and correlation ID. Never log credentials, bootstrap tokens, or private keys.

Alerts to watch for:

- Multiple endpoints of the same service losing readiness simultaneously.
- Sudden drop in registered endpoints in the registry.
- Rising heartbeat timeouts within a zone.
- Nodes flapping between `ALIVE` and `SUSPECT`.
- Membership views failing to converge within expected windows.
- Quorum approaching minimum thresholds.
- Prolonged rebalances or rising replication lag.
- Old nodes still sending requests after removal.

## 15. Checklist for Handling a Membership Change

When replacing a node in a storage cluster, use this checklist:

1. **Identify role:** is the node a service endpoint, replica, learner, voter, or leader?
2. **Check cluster health:** is current quorum healthy? Are any nodes failing or catching up?
3. **Provision new identity:** create appropriate Node ID/Instance ID and dedicated credentials.
4. **Join:** authenticate the node, add it to membership per protocol, and assign initial role.
5. **Synchronize:** let the new node receive required configuration, logs, data, or shards.
6. **Verify:** check readiness, replication lag, catch-up, and serving capability.
7. **Promote:** transition to voter or full role only when criteria are met.
8. **Drain old node:** stop accepting new work, transfer in-flight requests and data.
9. **Reconfigure:** remove the old node from consensus configuration using the proper procedure.
10. **Revoke:** deregister, revoke credentials, and release infrastructure after verification.
11. **Monitor:** inspect quorum, error rates, latency, and replication after the change.

Not every stateless service needs a consensus membership process. A group of stateless HTTP instances may only need readiness checks, a registry, and load balancing. For storage or consensus clusters, membership changes affect quorum and data, requiring stricter procedures.

## 16. Self-Check

1. How do service name, instance ID, and Node ID differ?
2. Why is an IP address not always a suitable node identifier?
3. What question does service discovery answer? What question does membership answer?
4. How does client-side discovery differ from server-side discovery?
5. What are the trade-offs between short and long DNS TTLs?
6. Does a heartbeat prove an instance is ready to accept requests?
7. Distinguish liveness, readiness, and startup checks.
8. Why does a timeout not prove a node is dead?
9. What consequences can false positives cause when a healthy node is marked failed?
10. How does gossip disseminate membership? Why can nodes temporarily hold different views?
11. How do incarnation numbers handle stale messages?
12. Why is a membership view not automatically a consensus configuration?
13. How many votes does a majority quorum need in a 5-node cluster?
14. How does joint consensus make Raft configuration changes safe?
15. Why do new nodes usually need to catch up before becoming voters?
16. What problem does connection draining solve during scale-in or rolling updates?
17. Why are fencing tokens needed when an old node can keep running after a network partition?
18. When the registry is unreachable, under what conditions can clients use cached endpoints?

If you can explain how service names map to endpoints, how nodes are identified across restarts, how failures are detected in unreliable networks, and how quorums change according to protocol, you have the foundation needed to operate membership and service discovery in distributed systems.

## Conclusion

Service discovery decouples logical service names from dynamic endpoints, helping clients and proxies locate suitable instances as systems scale, deploy, or recover. Registries, DNS, client-side discovery, server-side discovery, and service meshes are different implementation approaches, each with trade-offs in caching, latency, fault tolerance, and complexity.

Membership manages cluster-participating nodes and their roles. Node identities must be separated from instance IDs and network addresses; incarnation, epoch, and fencing distinguish old generations from new ownership. Heartbeats and timeouts yield only failure suspicions, while gossip helps membership converge over time. For consensus clusters, changing voters must follow coordinated reconfiguration protocols that preserve quorum and synchronize data. In operations, combine readiness, draining, catch-up, identity security, and observability to change membership without disrupting or splitting the cluster.
