# Network Latency and Requirements of Supported Architectures

## Objectives and Scope

Keycloak can run across multiple instances, multiple availability zones, or in multi-cluster models. However, geographic distance and node count do not create HA by themselves. Architectures with synchronous operations require networks that are fast, stable, and compliant with the requirements of the deployed release.

This lesson is part of the **HA and Performance** chapter, helping you:

- Distinguish RTT, one-way latency, jitter, packet loss, and database commit time.
- Identify network paths affecting login, refresh, and incident recovery.
- Check topologies against published requirements rather than merely verifying connection success.
- Explain why small latencies can amplify into timeouts and large queues.
- Plan measurements, fault tests, and evidence-based architecture decisions.

Examples use Keycloak for a learning platform with multiple OIDC/SAML applications and external identity sources. Content focuses on shared security infrastructure, independent of application language/framework. Illustrative calculations are not product benchmarks or performance guarantees.

## 1. "Fast Network" Must Be Defined by Measurement

### 1.1. Distinct Metrics

| Metric | Meaning | Why Distinguish It? |
|---|---|---|
| One-way latency | Travel time from A to B | Accurate measurement requires clock sync / specialized tools |
| RTT | Round-trip time of an exchange | Not the entire request processing time |
| Jitter | Variance in latency | Short spikes can cause timeouts despite a low average |
| Packet loss | Packets dropped along the path | Causes retransmissions/waits and impacts tail latency |
| Bandwidth/throughput | Data transfer capacity over time | High bandwidth does not eliminate high RTT |
| Connection establishment | DNS, TCP, TLS, and setup steps | Critical during cold pools, reconnects, or failover |
| Database commit latency | Time to complete commit per DB mechanism | May include durable writes and replica waits, not just network transfer |
| Response time | Time the client observes for an operation | Includes network, queues, and processing across components |

A 10 Gbit/s link can still have high RTT. A network with low average ping can still suffer latency spikes, packet loss, or bugs that only appear with real payloads and protocols.

### 1.2. Measure by Distribution

Track p50, p95/p99, error rates, and spike durations rather than just a single average. Measure both at idle and under load, backups, rolling updates, or failover.

A rare spike can affect many users if it congests a shared dependency. Once requests enter a queue, the impact can linger long after the network path returns to normal.

### 1.3. Every Measurement Has Location and Scope

Always record:

```text
Source and destination, including zone/site
Protocol, port, and proxy/mesh paths
New connections or existing pooled connections
Payload and concurrent load
Time window and percentiles
Whether retries, timeouts, or errors were excluded from statistics
```

A result from an operator's laptop does not replace measurements from the Keycloak workload's network namespace.

## 2. Map Every Dependency Path in a Request

```mermaid
flowchart LR
    B[Browser / Application] --> E[Edge / Load balancer]
    E --> K1[Keycloak zone A]
    E --> K2[Keycloak zone B]
    K1 <-->|Cluster traffic if topology uses it| K2
    K1 --> D[Database writer]
    K2 --> D
    D -->|Replication per design| R[Database replica]
    K1 --> I[IdP / LDAP / SMTP]
    K2 --> I
```

Depending on the flow, a request may traverse some or many paths in the diagram.

| Path | Common Impact |
|---|---|
| Browser → edge/Keycloak | Page loads, forms, redirects, and user experience |
| Edge → instance | TLS, health checks, routing, and backend switching time |
| Instance → database | Reading/writing sessions, users, configuration, and transactions |
| Database → replica | Commit conditions/failover capability per configuration |
| Instance ↔ instance/cache | Distributed state, invalidation, and member detection |
| Instance → IdP/LDAP | External authentication, callbacks/backchannel, and queries |
| Instance → SMTP | Sending emails in required flows |
| Workload → DNS/secret source | Connection establishment, startup, and applying changes |

Do not apply a single network budget across all paths. Browser RTT can be much higher than RTT required for internal synchronous operations, yet still needs to meet its own experience goals.

## 3. Supported Architecture Requirements Have Specific Scopes

### 3.1. Use Documentation for the Exact Release and Topology

The starting point is [Keycloak's High Availability overview](https://www.keycloak.org/high-availability/introduction). Architecture names, feature flags, support status, and blueprints can change by version.

When finalizing a design, document:

- Keycloak distribution and release.
- Single-cluster or specific multi-cluster model.
- Session/state storage approach and relevant cache components.
- Database engine/version and replication.
- Transparent networking, load balancer, and clock synchronization requirements.
- Load/failure scopes covered by documentation or deployment evidence.

Do not take a preview announcement or community experiment as proof that every similar configuration is production-supported.

### 3.2. Single-Cluster Guide Threshold Example

The building blocks guide for single-cluster deployments states inter-zone links need low latency to serve synchronous database replication and clustering. The documentation recommends RTT **under 5 ms** and requires **under 10 ms**, along with a reliable network. See [Building blocks single-cluster deployments](https://www.keycloak.org/high-availability/single-cluster/building-blocks).

This is a prerequisite for the described architecture, not a promise that 9 ms RTT will keep every request under a specific duration. Load, interaction count, processing capacity, and spikes still need evaluation.

Do not interpret "under 10 ms" as "10 ms average is enough," nor turn it into a mandatory limit for every global Internet user.

### 3.3. Multi-Cluster v2 Database Requirement Example

The current multi-cluster v2 guide specifies an HA database with synchronous replication, low read/write/commit latency, and clock synchronization. Specifically, commit latency is recommended **under 5 ms**, required **under 10 ms**. See [Multi-cluster deployments (v2)](https://www.keycloak.org/high-availability/multi-cluster-v2/introduction).

Do not substitute ping for commit measurement. Low network RTT can still coexist with slow commits due to storage, replication, or database load. Also do not infer that because two clusters need no direct connection to each other, a synchronous database can span any arbitrary WAN.

Before applying, confirm your release/distribution supports the exact model, feature status, and all accompanying conditions. Requirements from v1, v2, and single-cluster must not be mixed into an improvised configuration.

### 3.4. Availability Zone, Site, and Region Do Not Replace Measurement

Two zones in the same region can be good candidates, yet zone names do not prove RTT, packet loss, or commit latency targets are met. Two "nearby" datacenters may also traverse detours, firewalls, or tunnels that add latency.

Conversely, documentation permitting an equivalent topology means you need to prove equivalent characteristics, not just rename system labels.

## 4. Why Latency Gets Amplified

### 4.1. Sequential Interactions Add to the Critical Path

Simple model:

```text
Request time
≈ local processing
+ resource/queue wait
+ sum of remote operations executing sequentially on the critical path
```

For each remote operation, time may include both network and target-system processing. Steps running in parallel must not be summed as if always sequential.

Learning example: an operation has 4 sequential database interactions where the RTT portion per interaction increases from 2 ms to 20 ms. The network portion alone increases by nearly:

```text
4 × (20 - 2) = 72 ms
```

This figure excludes queues, SQL processing, commits, cluster traffic, or IdP calls. It does not claim every Keycloak login always makes 4 database calls.

### 4.2. Synchronous Commits Bring Inter-Database Networking Into Requests

When commits must wait on replica conditions, replication network and processing time can sit on the critical path. Placing Keycloak close to the primary does not eliminate the impact of a distant replica.

If using spans/metrics measuring DB call duration that already includes server-side commit time, do not add full replication latency a second time. Define measurement boundaries to avoid double counting.

Do not disable synchronous replication just to make benchmarks look prettier if the architecture and RPO require it. That is a change to the consistency/durability model and must be re-evaluated as an architectural decision.

### 4.3. Latency Holds Resources Longer

When a request waits on DB/cache/IdP, it may hold connections, worker slots, or active state longer. At the same arrival rate, the number of in-flight requests grows, causing subsequent requests to wait.

For example, if 100 requests/second sees average residence time rise from 0.1 to 0.4 seconds in a simple steady state, average concurrent requests can jump from roughly 10 to roughly 40. This is a conceptual queuing model, not a complete Keycloak sizing rule.

Increasing pools or thread counts does not erase network wait times. It may simply cause more requests to pile up waiting on an already slow dependency.

## 5. Jitter, Packet Loss, and Asymmetric Networks

### 5.1. Spikes Matter Even With Low Average RTT

A link with a 2 ms p50 that regularly spikes to hundreds of milliseconds can trigger cascading timeouts. Following timeouts, synchronized reconnects/retries can overload the database and remaining nodes.

Track spike duration, frequency, concurrency, and impact on logins/refreshes. A 5-minute average chart can hide brief bursts completely.

### 5.2. Packet Loss Is More Than Reduced Throughput

Packet loss causes retransmissions and waits at the transport layer, heavily impacting tail latency. With TLS, MTU mismatches, or misconfigured tunnels, small handshakes may succeed while large requests/payloads hang.

Do not conclude the network is healthy merely because TCP connect succeeds. Test real payloads, connections, and topology load. Do not turn off TLS to dodge an MTU or certificate issue.

### 5.3. Bidirectional Paths and Asymmetric Routes

A→B performing well does not prove B→A follows the same path. Sidecars, firewalls, NAT, or policies can create differences by direction, port, and connection type.

In clusters requiring inter-member communication, test the exact paths demanded by clustering/failure detection. Successful database discovery does not prove node-to-node transport works properly.

### 5.4. Clock Synchronization Differs from Network Latency

Drifted clocks can affect token timestamps, timeouts, and architecture timestamp mechanisms. Low ping does not prove clock skew is small.

Maintain time synchronization per topology guidance. Do not inflate clock skew tolerance in token verifiers to a large value to mask clock or network errors; that widens the credential acceptance window.

## 6. Match Topology to Real Network Paths

### 6.1. Single-Cluster Needs Transparent Networking by Design

If instances belong to the same cluster, they need appropriate discovery, transport, and reachability. A Kubernetes cluster, VPC, or VPN does not guarantee all of those properties automatically.

Evaluate firewalls, NAT, advertised addresses, DNS, MTU, and paths between failure domains. Use supported clustering configurations rather than extending timeouts indefinitely to force a cluster across a network outside its assumptions.

### 6.2. Multi-Cluster Has Distinct Requirements

Multi-cluster models can address certain infrastructure/network boundaries, yet they do not remove consistency and latency requirements of shared datastores/replication.

An architecture omitting external cache components may shift more state and load onto the database. Re-evaluate connection pools, CPU/IOPS, and commit latency per the relevant guide rather than erasing one hop from a diagram and keeping old sizing.

### 6.3. Spanning Regions Is Not a Natural Extension of Multi-Zone

If RTT between locations exceeds architectural limits, do not label the system "HA per blueprint" just because it boots. Re-select failure domains, database placement, or a different architecture with explicit support scope and RPO/RTO targets.

Serving "global users" and running "one globally synchronous consistent cluster" are two separate problems. You can serve distant users via a stable endpoint while synchronous components sit within a compliant network. Still measure login experience and external dependencies.

Do not swap in asynchronous replication while keeping zero-data-loss or instant permission revocation claims. Replication lag can affect configuration, sessions, and access decisions.

### 6.4. Do Not Place DB and Caches Based on Isolated Convenience

A low-cost database option in a remote zone can make every operation more expensive. An intermediate proxy may aid operations while adding timeouts, TLS, and a new failure domain.

Evaluate the total request and recovery path rather than optimizing single components without seeing interactions. Record where primary/writer, replicas, and Keycloak nodes actually run, not just logical endpoint names.

## 7. Measure Across Multiple Evidence Layers

### 7.1. Measure Underlying Network

Network tools can help measure RTT, packet loss, and routing paths. However, ICMP may be handled differently from database or cluster traffic; a good ping result is a signal, not architectural certification.

Measure per zone/site pair and relevant protocol. Cover actual paths through firewalls, service meshes, proxies, and VPNs. Run long enough to catch periodic load rather than just a few packets when idle.

### 7.2. Measure the Actual Database

Monitor read/write/commit latency, replication, connection counts, locks, and storage under representative load. If failover exists, measure from the moment the writer changes until nodes open new connections and flows recover.

An existing pooled connection can mask DNS/TLS/setup latency. Test warm pools, cold starts, and reconnects. Do not use a single cheap query to represent all Keycloak transactions.

### 7.3. Measure Keycloak Flows

| Flow | Why Test Separately? |
|---|---|
| New local login | Involves credential cost and state creation |
| LDAP/IdP login | Adds external dependencies and hops |
| SSO to another client | Different path from entering a new password |
| Refresh | High frequency, sensitive to pools and retries |
| Offline refresh | Different lifecycle and state |
| Logout/revocation | Must inspect effect across relevant clients/APIs |
| Admin/profile updates | Writes data, triggers invalidation, potentially different transactions |
| Cold cache/new node | Increases durable source reads and state transfer per mode |

Keep load mix, data, and configuration representative. Do not turn off MFA, TLS, or token checks just for faster numbers and still call it a production benchmark.

### 7.4. Measure End-to-End and Server-Side Separately

User latency may include multiple redirects and human input time. Server response time excludes many of those parts. Conversely, total flow duration does not pinpoint whether the bottleneck is in the DB or the IdP.

Correlate metrics across edge, nodes, DB, and dependencies using safe correlation IDs. Do not record full tokens, cookies, authorization codes, or credentials in traces.

## 8. Controlled Network Fault Testing

### 8.1. Scenarios to Distinguish

| Scenario | Verification Question |
|---|---|
| Steady RTT increase on one path | How do latency/throughput shift; are they still within architectural limits? |
| Repeated brief jitter | Do p99, queues, and retries amplify? |
| Low but sustained packet loss | Are there timeouts/reconnects or false member evictions? |
| Complete connectivity loss to one node | How fast do load balancer and cluster recover? |
| Partial isolation of one zone | Which components can still read/write; is there inconsistent state? |
| Slow database replication | How are commit latency and requests impacted? |
| Slow IdP/LDAP | Are only related flows affected or the entire workload dragged down? |
| Node recovery/cold cache | Is there a reconnect storm or DB load spike? |

Scope must be authorized, preferring test environments and bounded load. Document stop criteria, network restore capabilities, and observers. Do not arbitrarily partition production just because multiple instances exist.

### 8.2. Preserve Security Properties During Tests

During network faults, the system must not fall back to lower-environment issuers, skip certificate validation, accept unverified tokens, or drop state/nonce to let flows "pass."

If a dependency is unreachable, rejection/recovery behavior must match design. "Got a successful response" is not success if authentication checks were bypassed.

### 8.3. Observe After the Fault Clears

After removing fault injection, measure queue drain time, pool stabilization, cluster/state return to operation, and flow completion by users. Do not stop measuring as soon as pings return to normal.

A brief fault can leave behind retry waves, unready nodes, or protocol states needing restarts. Evaluate recovery as part of the SLO.

## 9. Timeouts and Retries Do Not Replace Topology Requirements

### 9.1. Increasing Timeouts Only Changes How Long You Wait

Timeouts too low can reject valid requests during fluctuations. Timeouts too high hold resources longer and delay failure detection. Choose based on measured distributions and end-to-end goals rather than inflating indefinitely to mask a network failing the guide.

There are multiple layers: connect timeout, read/socket timeout, transaction timeout, queue wait, proxy timeout, and client-side timeout. If they conflict, clients may give up while the server keeps working.

### 9.2. Retries Can Amplify Incidents

A request traversing multiple layers with retries can trigger far more dependency calls than intended. Enforce finite attempts, backoff/jitter, and an overall budget.

Do not unconditionally retry authorization code exchanges, rotated refreshes, or mutating operations when it is unknown whether the previous attempt completed. A lost response does not prove the server did not process it.

### 9.3. Protect Queues and Capacity

Keep queues bounded and fail fast per supported configuration. Load shedding aids recovery when resources are insufficient, yet it does not turn a topology exceeding RTT requirements into a supported one.

Similarly, adding instances cannot fix slow database commits. It can create more connections and put higher load on the datastore. Find the true critical path before scaling.

## 10. Evidence-Based Decision Making

### 10.1. Acceptance Matrix

| Item | Required Evidence |
|---|---|
| Release/topology | Version-accurate guide and support scope |
| Inter-failure-domain network | RTT/percentiles/loss/routes and stability tests |
| Database | Commit/read/write latency, replication, and failover |
| Cluster connectivity | Discovery, transport, membership, and recovery per architecture |
| End-to-end | Login/refresh/SSO/IdP meeting goals under representative load |
| Failure | Failure scenarios, measured RTO/RPO, and limits |
| Security | TLS, issuer, state/nonce/permissions remain enforced |
| Capacity | Headroom on node/zone loss and during reconnect/cold cache |
| Observability | Metrics/traces/alerts identify latency sources |

Do not convert a functional check into support certification. "Created a realm and logged in" is one small step in this matrix.

### 10.2. Record Re-Evaluation Triggers

Re-evaluate when:

- Moving zones/regions or changing network providers.
- Adding proxies, meshes, tunnels, or TLS inspection.
- Changing database/replication topology or failover endpoints.
- Upgrading Keycloak, changing state/cache modes, or enabling different features.
- Significantly increasing load, client count, or synchronization traffic.
- Seeing tail latency/retries/queues worsen even if averages have not moved.

Do not rely on benchmark results from months ago when network paths and architecture have changed.

## 11. Scenario Exercise

A team places two Keycloak clusters in two different locations. They measure an 8 ms average ping, conclude they met the "under 10 ms" requirement, and use a database with a replica even farther away. Post-deployment observations:

- Network p99 has 120 ms spikes.
- Database commits are routinely 18 ms.
- IdP logins add major latency.
- Upon losing one node, reconnects grow queues and multiple clients retry simultaneously.

**Task:** explain why concluding the architecture passes lacks basis and what should be done next.

**Analysis approach:**

1. Identify the exact release/topology and measurements required by the guide; average ping on a single path does not cover all conditions.
2. Measure distributions and sustained reliability. 120 ms spikes can impact tail latency/failure detection despite an 8 ms average.
3. 18 ms commit latency cannot be substituted by an 8 ms ping when the architecture has explicit commit requirements.
4. The IdP is another dependency; meeting internal budgets alone is not enough for end-to-end login.
5. Reconnects/queues/retries must be tested in failure scenarios with remaining capacity, not only when healthy.
6. Remediation may involve relocating network/database components, picking a suitable topology, fixing load distribution bugs, and tuning retries/queues based on evidence. Do not just raise timeouts while keeping HA claims unchanged.

Network path record template:

```text
Referenced release and topology:
Source/destination and failure domains:
Communication purpose, protocol, and intermediate layers:
Guide requirements applicable to this path:
RTT p50/p95/p99, loss, jitter, and measurement duration:
Read/write/commit latency if DB-related:
Load and testing methodology:
Spike/partition/recovery results:
Impact on login/refresh/SSO and security checks:
Remaining exceptions, owner, and resolution deadline:
```

Network latency in HA is a verifiable architectural condition, not just a convenience parameter. Match the exact scope of requirements, measure the entire dependency path, and test both during failures and during recovery to know how well the system maintains continuity and authentication correctness.