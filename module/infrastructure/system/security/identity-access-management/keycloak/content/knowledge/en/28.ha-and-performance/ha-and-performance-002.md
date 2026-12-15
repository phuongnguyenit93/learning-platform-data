# Cluster Member Discovery and Internal Communication

Two instances running behind the same load balancer do not necessarily form a properly functioning cluster. Each instance must discover the appropriate members, open internal connections to them, and participate in the same state coordination model supported by the Keycloak version.

**Discovery** answers "which members can be found, and where." **Transport** answers "which path members use to communicate and whether they trust each other." A successful discovery mechanism does not prove that transport connectivity is working.

This lesson is part of the **HA and Performance** chapter, focusing on cluster formation, internal addressing, trust boundaries, and diagnosing erratic member joins/leaves. The content relates to operating Keycloak as a shared identity platform, independent of the language or framework of applications consuming tokens.

## 1. Network Flows to Distinguish

| Flow | Purpose | Typical Source/Destination |
|---|---|---|
| Protocol HTTP/HTTPS | Login, token, OIDC discovery, JWKS, logout | Client/proxy to application listener |
| Cluster discovery | Find candidate member addresses | Node to appropriate discovery source |
| Cluster transport | Exchange information between members | Node to node per supported mechanism |
| Database | Store/query data and potentially assist discovery | Node to database |
| Management/monitoring | Health, readiness, metrics | Orchestrator/monitoring to protected interface |

The OIDC discovery document is not a cluster discovery mechanism. The `.well-known/openid-configuration` endpoint helps applications find identity provider endpoints; it does not help nodes form a cluster.

Similarly, the token endpoint being reachable from the public load balancer does not prove nodes can communicate internally with one another.

## 2. Visualizing How a Node Joins a Cluster

A conceptual sequence:

```mermaid
sequenceDiagram
    participant N as New node
    participant D as Discovery source
    participant A as Existing member
    participant C as Cluster
    N->>D: Look up / register discovery info per supported mechanism
    D-->>N: Candidate addresses
    N->>A: Connect transport to member address
    Note over N,A: Check compatibility and secure connection
    A-->>N: Exchange membership info
    N->>C: Join view and coordinate required state
    Note over N,C: Readiness to serve also depends on database, cache, and startup
```

This is an explanatory model, not a packet-by-packet description of every discovery stack.

Stages can fail independently:

- Lookup finds no one, so the node runs as an unintended separate cluster.
- Addresses are found, but connections fail due to firewall rules or incorrect addresses.
- Connection opens, but trust/compatibility cannot be established.
- Members are visible, but preparation of required state has not completed.
- Joins and is repeatedly suspected of losing connectivity.

Therefore, "logs show another node's name" is not enough to conclude the cluster is healthy.

## 3. Discovery and Data Are Not the Same Function

A discovery source may store member addresses without storing all session/cache state. For example, database-based discovery does not mean all node-to-node exchanges are routed through that database.

Conversely, sharing a database does not automatically guarantee caches between instances operate according to the desired cluster model.

Separately determine:

1. Which data is persisted in the database.
2. Which caches/states need to be exchanged or invalidated between nodes.
3. Where members find each other.
4. Which path members use to communicate directly.
5. When a member is lost, which types of state can continue or need to be rebuilt.

Session storage, caching, and topology can vary by version/configuration. Do not generalize a characteristic of one cache to all data in Keycloak.

## 4. Choosing a Version-Supported Discovery Mechanism

Keycloak uses cache/cluster mechanisms corresponding to server configuration; in embedded cache models, components such as Infinispan and underlying transport participate in coordination. Operators need to understand the supported configuration surface without having to replace all internal mechanics manually.

Discovery approaches you may encounter:

| Approach | Information Source | Conditions to Verify |
|---|---|---|
| Via database | Discovery records/objects in the database | Permissions, schema, connectivity, cluster scope, and stale records |
| Via DNS or platform services | Names/records returning candidate addresses | Records, update propagation time, addresses/ports, and reachability |
| Via static configuration | Predefined address list | Node lifecycle, list updates, and topology |
| Other stack-supported mechanisms | Corresponding source | Support status for the version/platform |

Not every approach is available or recommended in every version. Defaults can change, so verify the effective configuration after upgrades.

### Configuration Intent Example

In a version supporting the corresponding stack, configuration can select distributed caching and database-based discovery, such as:

```text
KC_CACHE=ispn
KC_CACHE_STACK=jdbc-ping
```

The example only illustrates choosing a cache/stack within a supported scope; it is not a complete cluster configuration. You must verify the stack exists in the version/image, database permissions, transport addresses, protection mechanisms, and network paths.

Do not reuse a stack name from an old guide while ignoring support status or changed defaults. If custom configuration is required, manage it as a versioned artifact and test it thoroughly.

## 5. Database-Based Discovery: Understand the Scope Properly

A database-based discovery mechanism can be convenient when nodes already have access to the same data source. However, check further:

- Which schema/namespace holds the discovery records.
- Which identity creates, reads, writes, and cleans up records.
- Whether necessary startup/migration permissions are included in the workflow.
- Whether recorded addresses are actually reachable from other nodes.
- How records of dead nodes are handled.
- Whether the discovery scope is accidentally shared between two environments.

A permission error on discovery objects should not be fixed by granting superuser to every node. Identify the exact permissions and workflow required by the stack.

### Record Existence Does Not Equal a Live Member

An old address may still be returned by lookup even though the process has stopped. Discovery supplies candidates; membership/failure detection must determine live operational status via its own mechanism.

Do not use row count in a discovery table as the sole measure of healthy members. Also do not bulk-delete records to "refresh the cluster" without understanding live nodes and how the stack manages them.

### Database Failure Affects More Than Discovery

Even if an existing cluster already knows member addresses, Keycloak may still need the database for many serving operations. Do not infer that "since joining is done, losing the discovery database temporarily has no impact" on the entire system.

Impact on new nodes, running nodes, and individual flows must be tested against the actual topology.

## 6. Discovery via DNS or Platform Mechanisms

When discovery relies on DNS/platform services, verify the returned results are addresses suitable for individual members, not just the address of a shared load balancer.

A node typically needs to identify and contact specific peers. If all addresses resolve to a random load-balanced endpoint, a connection to "node B" might actually hit node C or loop back to node A.

Verify:

- The record type/query mechanism the stack actually uses.
- How ports are supplied when needed.
- Update timing when pods/hosts are created or deleted.
- IPv4/IPv6 addresses and corresponding reachability.
- Platform network policies.
- Namespace scope and environment isolation.

Do not assume successful DNS resolution means transport is working. DNS only returns name/address data; firewalls, bind addresses, and certificates can still cause connections to fail.

## 7. Bind Address and Advertised Address

This is one of the most common failure sources in container, NAT, and multi-interface environments.

### Bind Address

The address/interface the process listens on. A process binding only to loopback can pass self-checks while remaining unreachable to other nodes.

### Advertised Address

The address a node announces for peers to use when connecting. That address must make sense from the perspective of other members.

| Scenario | Risk |
|---|---|
| Advertising loopback | Each peer connects to itself instead of the target node |
| Advertising a host address unroutable from other pods | Discovery sees the node, but transport fails |
| Advertising a stale IP after container recreation | Peers try an endpoint that is no longer valid |
| Advertising a shared public load balancer | Fails to maintain node-to-node relationships as designed |
| Selecting the wrong management interface | Connectivity works only from part of the network |
| IPv6 advertised while policy only allows IPv4 | Inconsistent behavior across connection paths |

Bind/advertise option names and usage must be checked against the version/stack. Do not add a self-invented environment variable and assume Keycloak will understand it.

### Reachability Matrix

With three nodes, you must check required paths per topology, not just A to B:

```text
A -> B, A -> C
B -> A, B -> C
C -> A, C -> B
```

A unidirectional policy can create subtle failures when nodes start in a different order. Test in the exact network context where the process actually runs, not just from an administrator's laptop.

## 8. Isolate Clusters Properly by Environment and Trust Domain

Staging and production must not accidentally discover and join the same cluster. Different realms also do not automatically create separate discovery namespaces if they share the same deployment.

Isolation layers that may need coordination:

- Appropriate database/schema or discovery scope.
- Cluster name/identifier according to supported configuration capabilities.
- Platform namespaces, DNS, and services.
- Network policies allowing only the right member group to communicate.
- Transport identities/certificates or authentication mechanisms.
- Environment-specific artifacts and deployment configurations.

Do not rely on a display label like `environment=prod` if the stack does not use that label to restrict membership.

If a namespace option does not exist in the expected form, use an actually supported isolation method; do not invent an ineffective configuration key.

## 9. Securing Internal Communication

Cluster transport can carry information necessary for consistency and operations. An unauthorized member or an intercepted internal path can affect the entire cluster.

Evaluate simultaneously:

1. Who is allowed to open connections to the transport listener?
2. By what mechanism do nodes identify trusted peers?
3. How is data protected in transit?
4. What are the lifecycle and rotation processes for credentials/certificates?
5. Does the policy remain valid during scaling or failover?

Versions may provide corresponding transport protection/encryption mechanisms. Verify the effective status rather than assuming the word "internal" or "default TLS" solves every requirement.

### Network and Encryption Complement Each Other

Network policies restrict which sources can reach the endpoint. TLS/peer authentication protects a connection-layer relationship per the chosen mechanism. The two layers complement each other; a compromised workload on the same network is still a scenario to account for.

If using a service mesh or another encryption layer, verify it supports the cluster's protocol/connection type properly. Do not route binary transport through a configuration that only understands HTTP and expect it to behave like application traffic.

### Key Types Must Not Be Mixed

| Material | Purpose |
|---|---|
| Realm signing key | Signs tokens/assertions per identity configuration |
| Public TLS certificate | Authenticates HTTPS endpoint for clients/proxies |
| Transport credential/certificate | Protects node-to-node relationships per cluster mechanism |
| Database credential | Authenticates nodes to the database system |

Transport rotation does not automatically replace realm signing keys. Reusing the same private key for multiple purposes also widens the blast radius of an incident; keep separation according to supported design.

## 10. Membership View and Stability

The membership view is how members see the set of nodes currently belonging to the cluster per the transport mechanism. During join/leave phases, nodes may observe changes over a period; evaluate convergence against expected operational bounds.

Signals to monitor:

- Expected member count versus observed member count.
- Whether node ID/address changes match the deployment lifecycle.
- Frequency of joins, leaves, or suspected peer loss.
- Transport connection/authentication errors.
- Convergence time after scale-out, restart, or node loss.
- Related state recovery/transfer work per cache topology.

### Membership Churn

Nodes repeatedly joining and leaving can be caused by:

- Flaky network, packet loss, or inconsistent policies.
- Throttled CPU, long process pauses, or resource exhaustion.
- Overly sensitive probes/restarts.
- Incorrect advertised addresses or changes not updated promptly by discovery.
- Timeouts mismatched to the network/resource profile.
- Inconsistent certificates or peer configurations.

Do not increase timeouts indefinitely as a universal fix. Find why peers stop responding and assess the impact on real failure detection time.

## 11. Network Partition Differs from a Dead Node

When a node dies cleanly, remaining members need to remove it and handle state per topology. When the network splits, each side may remain running while unable to reach the other side or the database.

The impact depends on cache policy, membership, database, and how Keycloak uses state. Do not promise that every partition allows both sides to continue serving safely.

Determine:

- Which side is allowed to continue serving per the supported architecture.
- How readiness reacts when required conditions are missing.
- Whether clients get errors or which steps they must retry.
- How nodes converge when the network recovers.
- Whether manual intervention or restarts are needed under the chosen procedure.

The load balancer only helps if it observes the right state. A still-succeeding TCP health check does not prove a node in a partitioned segment can complete login/token flows.

Do not disable security checks to keep returning successful responses during a partition.

## 12. Cluster Verification Procedure Before Taking Traffic

### Step 1: Verify Inputs

Compare image digest, version, cache/stack configuration, database/discovery namespace, bind/advertise settings, and protection mechanisms across nodes.

Do not print entire configurations containing secrets into logs. Inventories need non-sensitive values and appropriate credential references.

### Step 2: Intentional Startup Sequence

Test the first node, then add new nodes; also test multiple nodes starting close together within allowed limits. Observe membership and readiness state, not just that the process is alive.

### Step 3: Verify Node-to-Node Paths

Confirm advertised addresses match reachable addresses. Check connectivity in required directions and peer authentication under the active mechanism.

### Step 4: Verify Functional Coordination

Run a representative set of operations while requests are routed to different nodes: multi-step logins, permitted configuration changes, and related flows/sessions. Verify updates are not stuck in stale caches beyond design limits.

Do not infer that a single request-switching test proves every data type is replicated. Select tests according to the version's state model.

### Step 5: Test Leave/Failure

Drain and stop a node cleanly, then test abrupt node loss in an appropriate environment. Observe detection time, convergence, flow impact, and the ability of a replacement node to join.

### Step 6: Test Scaling/Recovery

Recreate a node with a new address, confirm discovery does not leave it in an invalid state, and ensure it does not accidentally form a separate cluster. Cover the zones or failure domains the system commits to supporting.

## 13. Diagnostic Table

| Symptom | Investigation Direction |
|---|---|
| Each node only sees itself | Discovery not working, mismatched cluster scope, or nodes cannot reach each other |
| Discovery returns peers, but join fails | Advertised address, port, firewall, TLS/authentication, or compatibility |
| Only some nodes see each other | Source-based policies, routes, IPv4/IPv6, DNS, or inconsistent configuration |
| Joins and leaves repeatedly | Resources, network, probes, timeouts, and certificates/identity |
| After restart, new node is not seen | Stale records/DNS, changed address, or discovery update permissions |
| Sees members from outside the environment | Improper namespace/network/identity isolation |
| Membership is right, but flows still fail | Database, cache topology, application configuration, or external dependencies |
| Fails only after upgrade | Changed stack/defaults/artifact/configuration, unsupported mixed versions |
| TCP works, but transport fails | Insufficient to prove protocol and authentication; inspect relevant handshake logs |

Avoid packet captures or full debug logging before evaluating what data may be exposed. If deep diagnostics are needed, use limited scope/duration and protect the output as sensitive operational data.

## 14. Workarounds to Avoid

### Routinely Deleting All Discovery or Cache Data

Can cause running nodes to lose coordination conditions or mask the root cause. Follow procedures suited to the state and stack rather than running a bulk SQL delete as a default fix.

### Opening All Ports Between All Workloads

This can make join errors disappear while drastically expanding the attack surface. Identify exact required sources, destinations, ports, and protocols.

### Using the Public Load Balancer as a Shared Advertised Address

It can invalidate peer identification and send internal traffic along inappropriate paths. Discovery and transport require proper topology, not just any reachable URL.

### Enabling Affinity Only to Hide a Broken Cluster

Affinity can keep requests on a single node so coordination bugs stay hidden during normal operation. When a node is lost, the system can still fail. Node switching and state handling must be verified.

### Disabling Transport Protection to Fix Certificate Errors

Fix the relevant identity, trust, time, and access permissions. Do not turn a configuration error into a path for untrusted peers to join.

### Stretching a Cluster Over WAN Without Evaluation

Latency and partitions differ from intra-region networks. Multi-site requires a supported topology and a dedicated data/cache plan, not just adding remote peer addresses to the configuration.

## 15. Example for Three Instances in a Learning Platform

A cluster has three nodes A, B, and C. They use the same artifact, the same data, and a version-supported database discovery mechanism.

When B starts, it reads A and C's addresses but fails to join stably. Inspection shows B advertises a host address unroutable from other containers. Public logins through B can still open the page, so initial HTTP tests miss the transport failure.

The team fixes the address configuration per the supported mechanism, verifies connectivity directions, and retests join/leave. Afterward, they test multi-step logins while requests switch nodes and during single-node loss in the test scope.

During a network policy change, C repeatedly leaves and rejoins. The cause is that only one direction of transport traffic was permitted. Increasing timeouts does not fix the topology; fixing the policy stabilizes membership.

Key lessons are separating HTTP evidence from cluster evidence, and separating address discovery from proper peer communication.

## 16. Completion Criteria

A discovery/internal communication setup ready for load requires evidence that:

- A mechanism supported by the version and platform was selected.
- Each node finds the right member set, without mixing environments.
- Bind/advertise and ports allow peers to reach the right node.
- Transport has appropriate source restrictions and trust relationships.
- Membership is stable, with measured convergence bounds after join/leave.
- Representative flows work across node switches and node failures per targets.
- Partitions, resource starvation, and dependency failures are not masked by overly weak health checks.
- Upgrades, rotations, and recoveries do not cause unintended topology changes.

A healthy cluster requires both an accurate member list and accurate internal communication paths. Discovery, transport, state, and security controls must be verified as distinct yet interconnected parts of the same architecture.