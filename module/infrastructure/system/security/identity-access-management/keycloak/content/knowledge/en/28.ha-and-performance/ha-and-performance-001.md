# Multi-Instance Architecture and Load Balancing

Running multiple Keycloak instances reduces dependence on a single process or server, but it does not automatically create a high-availability system. Instances need to serve the same issuer identity, coordinate state according to a supported model, and have sufficiently reliable databases, networks, and dependencies.

The load balancer decides where requests are sent. The cluster and data layer decide whether that instance has enough information to process them correctly. Both groups of functions must be designed together.

This lesson opens the **HA and Performance** chapter, focusing on multi-instance architecture, traffic distribution, capacity limits, and verifying behavior under failure. The content applies to Keycloak as a centralized identity platform for OIDC/SAML applications, independent of the integrator's language or framework.

## 1. Which Behaviors Need to Be Available?

An identity system handles many types of traffic:

- New logins and MFA/required action steps.
- Exchanging an authorization code for tokens.
- Refresh tokens or client credentials.
- Discovery, JWKS, userinfo, and introspection depending on the integration.
- Logout and session notification mechanisms.
- Administration, account synchronization, and background jobs.

When Keycloak is temporarily unreachable, APIs that validate JWT access tokens locally can still serve tokens that remain accepted. Meanwhile, new users cannot log in or workloads cannot request new tokens.

Therefore, "the website still opens" is not sufficient to evaluate the HA of an identity system. SLOs and tests need to be defined for each critical behavior group.

| Behavior | What to Measure |
|---|---|
| New login | Success rate, completion time, and errors at each step |
| Token request | Success rate and latency at target load |
| Refresh | Success when switching nodes, after failover, and according to token policy |
| In-flight flows | Extent of progress loss when a node stops |
| Administration/automation | Ability to execute changes and audit accurately |
| Failover | Time to detect failure, shift traffic, and recover |

## 2. Single-Region Reference Architecture

```mermaid
flowchart TB
    CLIENT[Browsers, applications, APIs] --> DNS[Fixed public hostname]
    DNS --> LB[Redundant load balancer / reverse proxy]
    LB --> KC1[Keycloak instance 1]
    LB --> KC2[Keycloak instance 2]
    LB --> KC3[Keycloak instance 3]
    KC1 <--> CLUSTER[Cluster communication / Cache per supported model]
    KC2 <--> CLUSTER
    KC3 <--> CLUSTER
    KC1 --> DB[(Database with HA plan)]
    KC2 --> DB
    KC3 --> DB
    KC1 --> EXT[LDAP / IdP / SMTP / Key store if applicable]
    KC2 --> EXT
    KC3 --> EXT
    MON[Protected monitoring and probes] --> KC1
    MON --> KC2
    MON --> KC3
```

The model illustrates the responsibilities:

- The canonical hostname keeps the address and issuer stable.
- The load balancer routes traffic only to eligible instances.
- Instances run the same artifact and matching shared configuration.
- The database and cluster provide state according to the supported architecture.
- External dependencies and monitoring paths have separate plans.

A single database or single load balancer can still be a single point of failure even if Keycloak has many replicas.

## 3. Instances Must Serve the Same Authority

In a cluster serving the same realm, nodes need to agree on:

- Version/artifact and providers according to the supported deployment plan.
- Public hostname, scheme, port, and path prefix.
- Corresponding database/schema configuration.
- Cluster/cache options and discovery mechanism.
- Access to key providers/secret providers if located outside the database.
- Proxy header policies and network paths.

The issuer must not change to a node-specific hostname just because a request was routed to a different node.

Example of a canonical issuer:

```text
https://sso.example.com/realms/learning
```

Addresses such as `kc-1.internal` and `kc-2.internal` serve transport/infrastructure purposes; they do not automatically become different issuers for the same realm.

### Do Not Put Two Independent Systems Behind the Same Hostname and Call It a Cluster

If two instances use separate databases that are not synchronized under an appropriate model, a user created on one node may not exist on the other; keys and configuration can also differ.

Round-robin DNS or a load balancer does not automatically synchronize data. Two servers returning the same realm name can still be two systems with different state.

## 4. Multi-Instance Keycloak Is Not Completely Stateless

Some requests can be handled without information residing only on a single node, but the overall login system is still stateful.

| State Group | Examples | Implications in Multi-Instance |
|---|---|---|
| Persistent data | Realm, client, users, roles, credentials | Nodes must see accurate and compatible data |
| Configuration/user cache | Copies to reduce database access | Requires appropriate cache update/invalidation mechanism |
| Authentication flow state | Multi-step login progress | Switching or losing a node can impact it if state is not yet available |
| Online/offline sessions | State serving SSO and refresh per policy | How it is persisted/cached depends on version and operating mode |
| Other transient state | Short-lived data and coordination tasks | Need to understand limits during restart or network partition |

Do not blindly apply a session model from an older version to every newer version. How sessions are persisted or distributed depends on configuration and supported capabilities.

At the same time, do not infer that all state resides in the database and therefore instances can run with independent local caches without evaluating the cluster. Consistency and cache updates still play a role.

## 5. The Database Is Part of the Serving Path

Nodes of the same deployment need to use data sources according to a topology supported by Keycloak and the database system. Do not arbitrarily point one node to the primary database and another node to a lagging read replica and expect all authentication/write operations to behave identically.

Database HA needs to consider:

- The connection endpoint after failover and how clients find a valid primary.
- Acceptable data loss and replication lag.
- Behavior of in-flight transactions when the primary changes.
- Connection pools and eviction of broken connections.
- Recovery time, timeouts, and avoiding retry storms.
- Backup/PITR, because replication does not replace backups.

An accidental deletion or corrupted data can be replicated to a standby node. Continuity of operation and the ability to roll back to a point in time are two different goals.

### Total Pool Size Grows with Instance Count

If each node has a maximum pool size `P`, you must calculate the total for the maximum number of nodes in the deployment, including temporary surge nodes during rollout:

```text
Expected total connections = Max_node_count × P + operational connections and reserve margin
```

Adding replicas can overload the database if the pool size is left unchanged and the total is no longer appropriate. In that case, scaling out Keycloak can degrade service quality instead of improving it.

## 6. Cluster Discovery and Internal Communication

Nodes need to find each other using a cluster/discovery mechanism supported by the version and platform. Stack names, defaults, and discovery methods can change; do not copy old configurations just because they worked on another platform.

Verify that:

- Nodes are properly identified and join the right cluster.
- Staging is not accidentally merged with production.
- Cluster ports and network paths are open only to required members.
- Protection mechanisms for internal communication match the version/topology.
- Losing a network path or a node does not cause behavior outside designed bounds.
- Simultaneous startup does not cause a subset of nodes to operate as an unintended separate cluster.

Do not expose cluster ports through the public load balancer. Cluster communication, user HTTP traffic, and the management interface are distinct path groups.

### Network Partitions Must Be Tested Separately

A live process does not prove it still sees the database or cluster members properly. A network partition can cause timeouts, unavailable state, or consistency issues depending on the architecture.

Do not describe all partition scenarios with a blanket rule like "the load balancer will auto-heal." You need to understand the supported topology/cache/database and how probes/serving paths react when connectivity is lost.

## 7. Choosing a Load Balancing Policy

Algorithms such as round robin or least connections distribute requests based on information the load balancer knows. There is no single optimal algorithm for all workloads.

| Policy | Potential Benefits | Things to Watch Out For |
|---|---|---|
| Round robin | Simple, distributes evenly by request count | Requests have different costs; nodes may not have equal capacity |
| Least connections | Somewhat reflects the number of open connections | Connections do not always equate to actual tasks/cost |
| Weighted policies | Suitable for nodes with different capacities in the chosen model | Weights must be evidence-based and updated when conditions change |
| Affinity/sticky session | Reduces node switching for a sequence of interactions | Does not replace state replication/access and failover handling |

Do not measure only the request count per node. Observe CPU, memory, latency, database pool, and the types of requests each node processes.

### HTTP Keep-Alive and Connection Reuse

Proxies keeping backend connections open can improve efficiency, but timeout and connection count settings must align with the server. Existing connections to a draining node should not continue carrying traffic beyond plan.

If there are multiple layers of load balancers/proxies, look at the combined behavior rather than just the configuration of the outermost layer.

## 8. Affinity Is Useful, Not an HA Mechanism

In a multi-step login flow, routing related requests to the same node can reduce state exchange or processing overhead depending on the architecture/cache. Keycloak and the load balancer may support affinity via cookies or the version's corresponding mechanism.

Do not hardcode a cookie name/format from an old example without checking the actual deployment. Determine whether the load balancer uses a cookie it generates itself or routing information provided by Keycloak.

### What Conditions Must Affinity Meet?

- Do not allow arbitrary cookie data to specify a target outside the allowed backend pool.
- When a node is no longer available, requests are routed according to the fallback policy.
- Do not let affinity keep load on a node that has been removed from service.
- Do not use a long-lived mapping that causes excessive load skew.
- Cookie attributes and browser policies are compatible with the flow.

Sticky sessions do not replicate data. If a node holds information not yet available elsewhere and is lost, the load balancer does not recreate that information on its own.

Distinguish between the ability to continue serving users and guaranteeing that no in-flight login step ever needs to be restarted. The level of guarantee depends on the state type, configuration, and verified failure scenarios.

## 9. TLS, Hostnames, and Proxy Headers Must Be Consistent

Nodes need to understand the public URL accurately even when backends use a different address. A common design is HTTPS at the edge, followed by backend connections according to the chosen network/TLS policy.

Maintain:

- Fixed hostname/issuer for the same authority.
- Proxy overwriting forwarded headers with controlled data.
- Backends not accepting direct requests from outside the designed sources.
- Properly validated TLS to the edge and, when required, to the backend.
- Node-independent scheme/port/prefix in discovery, redirects, and tokens.

Do not use a separate hostname per backend in the public hostname configuration "for stickiness." Internal routing and public identity are two separate responsibilities.

Administrative paths should have their own access policy. Having multiple nodes behind a public edge is not a reason to expose the Admin Console, Admin REST API, or health/metrics to the Internet.

## 10. Health, Readiness, and Liveness

### Readiness

Readiness indicates whether an instance is ready to receive the type of traffic the system expects to send it. The load balancer/orchestrator uses it to make serving decisions.

Check the actual endpoints and conditions provided by the version. A check that merely verifies the process accepts TCP may be too weak relative to the ability to handle logins/tokens.

### Liveness

Liveness helps determine whether the process needs to be restarted in appropriate situations. If every database dependency error immediately fails liveness, a database incident can trigger mass restarts and slow down recovery.

### Startup

Build/runtime, dependency connections, and server initialization take time. The startup probe or allowed startup time must be sufficient based on evidence, not just picked from a development environment number.

| Check | Primary Decision | What Does Misconfiguration Usually Cause? |
|---|---|---|
| Startup | Should the instance be given more time to start? | Server killed before it is ready |
| Readiness | Should traffic be routed to it? | Sending requests to a node unable to serve, or removing a node too early |
| Liveness | Does the process need a restart? | Restart storm when a shared dependency fails |

If health is served on a dedicated management interface, network/probe configuration must target that interface. Do not route the management port to the Internet just to make load balancer checks easier.

## 11. Draining and Controlled Shutdown

Stopping an instance is a sequence of actions, not just killing a process:

1. Mark the node not to receive new traffic using the deployment mechanism.
2. Allow the load balancer to update backend status.
3. Allow in-flight requests to complete within an appropriate limit.
4. Stop the process using the supported graceful shutdown mechanism.
5. Confirm the node leaves the cluster and resources are released.

Drain duration, termination grace period, and timeouts must be tuned to actual flows and load. A login flow spanning multiple requests over time does not mean keeping every connection open forever; affinity and state need a transition path when a node stops.

### Retries Can Break Semantics

Do not configure automatic retries for all token requests at the proxy. Authorization codes are typically single-use; refresh tokens may be subject to rotation and usage constraints. If a response is lost after the server has processed it, resending is not always equivalent to the first attempt.

Distinguish connection failures before processing from cases where it is unknown whether the operation completed. Use retry policies aligned with the method/protocol and client behavior, avoiding turning a node failure into repeated requests.

## 12. Capacity Headroom When Losing a Node

Having three replicas does not mean the system can survive losing one replica at every load level. The remaining ones must have enough capacity under the target latency/error rate conditions.

A planning model:

```text
(N - F) × C_node × U >= L_peak
```

Where:

- `N`: number of available nodes before the incident.
- `F`: number of simultaneous node losses to tolerate.
- `C_node`: measured capacity of a single node in a representative scenario.
- `U`: target utilization factor to maintain headroom.
- `L_peak`: peak load to serve in the same measurement unit.

For example, a representative measurement shows each node handles 200 request units/second within chosen quality limits. Using a factor of 0.6, three nodes, and tolerating one node loss:

```text
(3 - 1) × 200 × 0.6 = 240 request units/second
```

If the target peak load is 220 in the same profile, the calculation has headroom. This is only an initial estimate: database, cache, network, and external providers can prevent the cluster from scaling linearly as assumed.

Do not use a JWKS-only load test to extrapolate login capacity with password/MFA. Request types, credential hashing costs, and external dependencies vary widely.

### Protecting Failure Domains

Placing all replicas on the same host or in the same failure domain diminishes redundancy value. Design placement/anti-affinity and zone distribution according to platform capabilities while checking shared dependencies.

Multi-zone distribution does not automatically eliminate all issues. Latency, database/cache topology, and behavior on zone loss must fall within a supported model.

## 13. Multiple Geographic Regions Require Dedicated Architecture

Do not stretch a cluster with intra-region network assumptions across distant regions simply by opening more ports and adding backends to a load balancer.

WAN latency and network partitions can impact:

- Cache/cluster exchanges.
- Database transactions and replication.
- Session and configuration consistency.
- Failure detection and failover decisions.
- Data loss levels and recovery time.

Multi-site, active/passive, or active/active models must be designed according to the supported capabilities of the version, the database/cache system, and RPO/RTO requirements. A single hostname does not prove two regions have compatible state to serve simultaneously.

Before expanding across multiple regions, you generally need to prove the single-region architecture works well, has backup/restore, and has well-understood failure limits for each component.

## 14. External Dependencies Can Determine Availability

A federated login may require an external identity provider; a federated account may require LDAP; registration/verification may require email; token signing may depend on an external key store by design.

Adding Keycloak replicas does not automatically increase the capacity or availability of those dependencies.

Map them by flow:

| Flow | Notable Dependencies to Verify |
|---|---|
| Local login | Database, credential provider, cluster per configuration |
| LDAP login | LDAP, DNS, network, and how the provider handles errors |
| Login via IdP | IdP endpoints/keys, callbacks, external network |
| Sending account action links | SMTP/email service and processing time |
| Signing with external provider | Key availability, quota, latency, and permissions |
| Background sync | Database, source provider, and schedule/jobs |

Design timeouts, concurrency limits, and error handling so a slow dependency does not exhaust resources across all nodes. Do not open access or bypass authentication steps just to maintain an availability number.

## 15. Failure Testing Matrix

| Scenario | Required Evidence |
|---|---|
| Stop a node under no load | Node removed from LB, remaining cluster operational |
| Stop a node during active login/token requests | Error rate and recovery time within chosen targets |
| Drain before rollout | No new traffic beyond expected window; in-flight requests handled appropriately |
| Loss of cluster path | Clear behavior matching topology, probes, and support limits |
| Database failover | New connections recover, pool does not retain stale errors, data matches targets |
| Slow LDAP/IdP | Does not exhaust resources beyond designed limits |
| Loss of a zone | Remaining capacity, database/cache, and network paths still meet targets |
| Scale up replicas | Does not exceed pool/quota, and new nodes have correct issuer/configuration |
| Rollout of new artifact | Versions coordinated along a supported upgrade path |
| Failover to standby region | Issuer, keys, data, and revocation policies follow plan |

Execute within authorized testing scope with appropriate data and credentials. Do not just send requests to the root page; cover new logins, in-flight flows, refreshes, machine-to-machine, and necessary administration.

## 16. Example for a Learning Platform

A platform experiences peak hours at the start of class sessions. The architecture consists of three Keycloak instances, a fixed public hostname, a redundant load balancer, and a database with a tested failover mechanism.

Operational design:

- All nodes use the same image digest and public issuer.
- Cluster/discovery and internal networking are configured for the chosen platform.
- Affinity is used via a verified mechanism to reduce node switching, but failover does not depend on the old node remaining present.
- Connection pools are sized to account for temporary surge replicas during rollouts.
- Readiness controls traffic intake; liveness does not trigger a restart storm on transient database errors.
- Administration and management interfaces have separate protected paths.

During node-stop testing, token requests continued working, but some in-flight logins had to repeat the appropriate step. The team documented the impact per flow type rather than claiming "zero session loss" for all scenarios.

During database failover testing, the team discovered that nodes retried simultaneously in a burst and recovered slowly. They adjusted timeouts, retries, and pools based on evidence. Adding nodes beforehand did not resolve this bottleneck.

## 17. Architecture Completion Criteria

A multi-instance and load-balancing architecture has sufficient operational basis when there is evidence that:

- Nodes serve the same issuer and state according to a supported topology.
- Database, edge, and critical dependencies have separate availability/recovery plans.
- Cluster/discovery is protected and functions properly among members.
- Load-balancing/affinity policies handle unavailable backends properly.
- Probes, draining, and shutdown have been tested during rollouts.
- Remaining capacity meets the target load profile upon losing the chosen failure domain.
- Token flows, in-flight logins, and session types are evaluated separately.
- Multi-zone/multi-region setups do not exceed verified assumptions.

Multiple instances add redundancy capacity. True availability comes from coordinating routing, state, data, capacity, and failure-handling procedures across the entire identity path.