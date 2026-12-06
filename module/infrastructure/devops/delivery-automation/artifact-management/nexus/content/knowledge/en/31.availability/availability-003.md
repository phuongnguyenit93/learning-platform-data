# Designing Load Balancing, Readiness Checks, and Shared Data

Nexus Repository is a critical infrastructure service in the build and release pipeline. Maven, npm, Docker, and CI/CD tools need access to the artifact repository to download dependencies, pull images, or publish new releases. When Nexus is unavailable, pipelines can stall even when source code and build machines are functioning normally. Therefore, availability design must examine the request path, individual node health, and accessibility of the data shared by the nodes.

In this lesson, **availability** means the ability to deliver the exact operations clients require within the committed timeframe. A node responding to HTTP may still be unable to handle publish operations; a multi-node cluster may still go offline if all nodes depend on the same failing PostgreSQL database or blob store.

After this lesson, learners will be able to:

- Distinguish a single-node deployment from a Nexus Repository High Availability (HA) cluster.
- Explain the roles of the load balancer, shared PostgreSQL, and shared blob storage.
- Select appropriate check endpoints for read and write traffic.
- Establish procedures to monitor, remove failed nodes from the pool, and verify recovery.
- Identify shared failure points that application-layer load balancing cannot resolve.

## 1. Defining Availability Objectives

Before choosing node counts or load-balancing algorithms, identify the operations the system must sustain:

| Usage flow | Nexus example | What must be sustained |
|---|---|---|
| Artifact download | Maven downloading dependencies, npm installing packages, Docker pulling images | Clients receive the right artifact within an acceptable time |
| Artifact publish | Maven deploy, npm publish, Docker push | Write requests complete and artifacts can be read back |
| Proxy/group access | CI fetching dependencies through a group repository containing proxy members | Cached artifacts remain servable; cache misses can reach upstream |
| Administration | REST API, admin UI, background tasks | Administrators can inspect status and perform required tasks |

Do not lump everything into a single "HTTP 200" metric. A system may still serve artifact downloads while stuck in read-only mode; it may also answer requests quickly for cached artifacts while unable to fetch new packages from upstream.

Define service level indicators (SLIs) from the client's perspective, such as download success rate, publish success rate, p95/p99 latency, and pipeline failure rate caused by Nexus unavailability. Then set service level objectives (SLOs) based on actual organizational requirements. Measure read and write flows separately because they have different availability conditions.

## 2. Selecting a Deployment Model

### 2.1. Single Node

A single-node deployment suits testing environments, small teams, or services that can tolerate post-incident recovery time. Configuration is simpler and involves fewer infrastructure components, but the application node becomes a single point of failure: when the host, JVM, or Nexus service stops, clients have no alternate endpoint.

Backups help restore data after an incident, but do not provide continuity while the node is down. If business requirements demand short downtime, evaluate an HA model along with the availability of the database, storage, load balancer, and network connectivity.

### 2.2. High Availability Cluster

Nexus Repository HA runs multiple active application nodes behind an application load balancer. The nodes access a single external PostgreSQL database and share blob storage. When a node stops serving, the load balancer can route new requests to healthy nodes.

HA is a feature requiring the appropriate Nexus Repository entitlement/license. The current feature matrix lists HA in Pro, Pro+, and Enterprise tiers; confirm your environment's edition and license entitlement before designing. Do not assume Community Edition can run an HA cluster.

Architectural overview:

```mermaid
flowchart TB
    C[Developers and CI/CD clients]
    LB[Application Load Balancer]
    subgraph APP[Nexus Repository cluster in the same data center]
        N1[Nexus node A]
        N2[Nexus node B]
        N3[Nexus node C]
    end
    DB[(External PostgreSQL)]
    BS[(Shared blob storage)]
    C --> LB
    LB --> N1
    LB --> N2
    LB --> N3
    N1 --> DB
    N2 --> DB
    N3 --> DB
    N1 --> BS
    N2 --> BS
    N3 --> BS
```

Each component has a distinct responsibility:

- **Load balancer** provides a stable address for clients, checks nodes, and distributes requests to eligible nodes.
- **Nexus nodes** handle Maven, npm, Docker, and other repository formats. Nodes must run the same version and identical Nexus configuration per HA deployment requirements.
- **External PostgreSQL** stores metadata and management state that all nodes must see consistently. Nexus HA requires an external database; do not use embedded H2 as the database for an HA cluster.
- **Shared blob storage** holds artifact content. Every active node must access the same blob store with low latency.

Sonatype documentation requires at least two nodes for HA and recommends placing each node on a separate server so a hardware failure does not take out multiple nodes at once. HA nodes must be deployed within the same data center. Do not stretch an HA cluster across multiple data centers or regions, as database latency and data interactions can cause issues; multi-region distribution needs should be designed using appropriate federation or disaster recovery models.

HA only increases fault tolerance for components that are made redundant. If the load balancer, PostgreSQL, blob storage, or shared network connectivity remains a single point of failure, a multi-node cluster can still experience complete downtime.

## 3. Load Balancing Design

### 3.1. Request Flow

Clients should use a stable hostname, such as `nexus.example.internal`. DNS points the hostname to the load balancer; the load balancer forwards requests to ready Nexus nodes. This ensures Maven, npm, Docker, and CI/CD configurations do not need to change when a node undergoes maintenance or replacement.

You can use HAProxy, NGINX, Apache HTTP Server, or a cloud load-balancer service. The specific tool depends on the platform, but it must handle the following:

1. **Request distribution:** choose an algorithm such as round-robin or least-connections based on traffic characteristics. Round-robin works well when nodes have equal capacity and requests are relatively uniform; least-connections can help when artifact transfer times vary widely. Measure in practice rather than assuming one algorithm is always superior.
2. **Node probing:** send health probes directly to each node and stop routing new requests to nodes failing the check.
3. **Preserving HTTP semantics:** forward the exact method, path, headers, and required HTTPS information. If terminating TLS at the load balancer, configure proxy headers and the public URL so Nexus generates consistent URLs.
4. **Supporting large artifact transfers:** set timeouts, idle timeouts, and request size limits appropriate for Maven packages, npm tarballs, or Docker layers. Too short a timeout can break long uploads/downloads even when the node is healthy.
5. **Controlled node draining:** before stopping or upgrading a node, mark it to stop receiving new requests, wait for in-flight requests to finish within operational limits, and then stop the service.
6. **Redundancy for the load balancer itself:** if there is only a single load balancer without redundancy, it becomes the new single point of failure.

For Docker, carefully verify how hostnames, ports, and repositories map through the reverse proxy. Multiple Docker repositories may require external reverse proxy configuration per Nexus's Docker deployment guide; do not apply a single generic URL rewrite rule across all formats.

### 3.2. Example Load Balancer Health Check Configuration

The following HAProxy snippet illustrates how to check read readiness. Node addresses, ports, algorithm, check intervals, and node removal thresholds must be tuned to your environment:

```haproxy
backend nexus_read_nodes
    balance leastconn
    option httpchk GET /service/rest/v1/status
    http-check expect status 200
    server nexus01 10.20.0.11:8081 check inter 5s fall 3 rise 2
    server nexus02 10.20.0.12:8081 check inter 5s fall 3 rise 2
```

If this pool also receives publish requests and requires nodes to accept writes, probe `/service/rest/v1/status/writable` instead of `/service/rest/v1/status`. The check condition must match the pool's purpose: a read-only node may still serve artifact downloads, but is unsuitable for receiving publishes.

Do not copy the illustrative configuration straight into production without checking HAProxy version, TLS, proxy headers, timeouts, Docker routing, upload limits, and node drain behavior. Health checks should be tested directly against each node before enabling automated traffic shifting.

## 4. Readiness and Health Checks

Three concepts are frequently confused:

- **Liveness** answers whether the process is still running and able to continue executing. If liveness fails repeatedly, the platform may restart the process. Do not use transient database or blob storage errors as a trigger to automatically restart all nodes.
- **Readiness** answers whether a node should receive new requests. Readiness must reflect the type of traffic the node is assigned to handle, such as read-only or read-and-write.
- **Deep health/diagnostics** provide detailed system check information for administrators investigating root causes. A diagnostic warning does not always mean a node must be pulled from all traffic.

Nexus Repository provides the following Status APIs for self-hosted deployments:

| Endpoint | Meaning | Documented response codes | Usage |
|---|---|---|---|
| `GET /service/rest/v1/status` | Checks if the instance can serve read requests | `200` if able to serve reads; `503` if not | Readiness for artifact download traffic |
| `GET /service/rest/v1/status/writable` | Checks if the instance can serve both reads and writes, i.e., not in read-only mode | `200` if able to serve reads/writes; `503` if not | Readiness for artifact publish traffic |
| `GET /service/rest/v1/status/check` | Returns results of system status checks | Parse JSON payload to inspect each check | Diagnostics and detailed monitoring |

From Nexus Repository 3.81 onward, the system check endpoint is `/service/rest/v1/status/check`. Versions prior to 3.81 used `/service/metrics/healthcheck`; the older endpoint has been replaced in current documentation. Always verify APIs against the exact deployed version.

Example checks from a host with access to Nexus:

```bash
# Check read availability
curl -sS -o /dev/null -w '%{http_code}\n' \
  http://nexus01:8081/service/rest/v1/status

# Check read and write availability
curl -sS -o /dev/null -w '%{http_code}\n' \
  http://nexus01:8081/service/rest/v1/status/writable

# Retrieve system status check results for diagnostics
curl -sS \
  http://nexus01:8081/service/rest/v1/status/check
```

The first two commands are suited for checking HTTP status codes. The third command returns JSON data for each status check; inspect the `healthy` status, message, and details of each item rather than relying solely on whether the HTTP request connects.

**Critical limitation:** Sonatype explicitly notes that Status APIs only reflect Nexus's internal state. They require an accessible port and running Java, but do not replace hardware checks, do not verify external database connectivity, and do not confirm disk/blob storage accessibility. Therefore, your monitoring system needs separate probes for PostgreSQL, blob storage, disk capacity, filesystems, networking, DNS, and TLS.

In the Nexus UI, administrators can view Status/Status Checks and the status of each node in an HA cluster. Useful checks include Blob Stores Ready, Read-Only Detector, Transactions, File Descriptors, and Thread Deadlock Detector. UI status may take several minutes to update after an issue is resolved, so combine it with logs, metrics, and external probes.

Do not confuse **System Status Checks** with **Repository Health Check (RHC)**. RHC analyzes security risks of components in proxy repositories, such as vulnerabilities and license alerts; it is not an endpoint measuring a node's ability to serve requests.

## 5. Shared Data Design

In an HA cluster, nodes must observe the exact same artifact state. The two most important shared data groups are metadata in PostgreSQL and artifact content in blob storage.

### 5.1. Shared PostgreSQL

PostgreSQL stores metadata and management state so nodes know repositories, components, assets, and corresponding configurations. All Nexus nodes in the cluster connect to the same external PostgreSQL instance in a Sonatype-supported configuration.

The database must provide high performance and low-latency connectivity. As application node count grows, request and connection counts to the database can also rise; the database, connection pool, IOPS, and network can become bottlenecks. Therefore, adding Nexus nodes does not linearly scale overall system capacity.

PostgreSQL HA design must follow supported topologies. Do not assume Nexus supports active/active multi-primary PostgreSQL; documentation specifies that Nexus systems must not run on an active/active PostgreSQL cluster. Managed PostgreSQL services or primary/standby architectures with failover may be used according to Sonatype guidance and support matrices.

### 5.2. Shared Blob Storage

The blob store holds the actual bytes of artifacts, such as JARs, npm packages, Docker layers, and associated metadata files. In HA, blob storage must reside in a shared location accessible by all active nodes. Depending on the platform and version, options may be supported object storage or network storage.

Key design requirements:

- Every node must access the same blob store and the same artifact content.
- Network paths from nodes to storage must be stable, with latency and throughput matched to load.
- Permissions, credentials, encryption, and network policies must be consistent across nodes.
- Monitor read/write errors, latency, quotas, capacity, and storage availability.
- When migrating an existing blob store to a shared location, follow Sonatype procedures. Documentation requires switching the instance to read-only during migration to avoid corrupting database consistency while moving data.

Never create an independent blob store on each node and expect the load balancer to synchronize content automatically. If node A writes an artifact to A's local disk, a subsequent request routed to node B will not find the corresponding bytes. An HA cluster requires shared storage by design, not local copies without a supported synchronization mechanism.

### 5.3. Per-Node Local Data

Each node still maintains a local data directory for operational purposes, such as logs and temporary files depending on deployment method. Logs from each node should be collected per node for troubleshooting. Do not arbitrarily share the entire Nexus data directory across multiple nodes; share only the components required by the HA architecture and Sonatype documentation.

They can be distinguished as follows:

| Component | Scope | Purpose |
|---|---|---|
| PostgreSQL | Shared | Metadata and management state |
| Blob storage | Shared | Artifact content |
| Nexus configuration | Identical across all nodes | Ensures nodes share the same version and behavior |
| Logs, temporary files, and node-specific runtime data | Per node | Diagnostics and node operation |

### 5.4. Consistency and Backups

The database and blob storage are interdependent: metadata references artifact content. Backing up only the database or only the blob store can create an out-of-sync state upon recovery. Backup/restore plans must follow Sonatype consistency procedures, specifying order, recovery point, RPO, and RTO, while storing copies in a location independent of production infrastructure.

HA does not replace backups. HA maintains service when redundant components fail; backups recover from accidental deletion, data corruption, or disasters exceeding cluster scope. Rehearse restores regularly and verify both metadata searchability and downloading artifact bytes after recovery.

## 6. Monitoring and Incident Response

Monitoring must observe both end-to-end requests and each dependency. A useful operational dashboard should combine:

| Layer | Metrics or signals to track | Signs requiring investigation |
|---|---|---|
| Client and CI/CD | Download/publish success rate, errors by format, pipeline completion time | Multiple pipelines failing simultaneously or a single format affected |
| Load balancer | Healthy node count, request rate, active connections, latency, 4xx/5xx, timeouts | Nodes flapping in/out of the pool, rising request timeouts |
| Nexus node | CPU, heap, GC, threads, file descriptors, error logs, Status Checks | JVM overload, deadlock, rising transaction retries, read-only node |
| PostgreSQL | Connection usage, query latency, CPU, IOPS, locks, replication/failover state | All nodes slowing simultaneously or metadata write errors |
| Blob storage | Read/write latency, error rate, quota, capacity, network throughput | Downloads/uploads failing even though nodes report ready |
| Network | Packet loss, DNS, TLS certificates, bandwidth between nodes and dependencies | Intermittent failures or isolated to a single subnet/zone |

Set alerts based on SLO thresholds and traffic baselines. For example, alert when publish failure rate exceeds target over a time window, when zero healthy nodes remain, when PostgreSQL nears connection exhaustion, or when the blob store runs low on space. Never use a single CPU threshold to conclude Nexus has lost availability.

### 6.1. Failure-Scope Analysis

| Symptom | First checks | Remediation |
|---|---|---|
| One node returns `503`, others remain operational | Probe failing node directly, Nexus logs, CPU/heap, and node-to-DB/blob store connectivity | Drain failing node from pool; fix root cause, verify Status Checks before returning it to pool |
| All nodes slow or failing together | PostgreSQL, blob storage, shared network, and load balancer | Identify the bottlenecked shared dependency; adding application nodes will not fix a dependency failure |
| Downloads succeed but publishes fail | `/status/writable`, read-only mode, repository permissions, and PostgreSQL/blob store status | Verify write permissions and dependencies before restoring publish traffic |
| Proxy repository fails fetching new packages | Connectivity from Nexus to upstream, DNS, TLS, remote rate limits, and cache | Cached artifacts may still download; cache misses require working upstream or an alternate source |
| Docker pull/push fails through proxy | Hostname/port mapping, reverse proxy, TLS, timeouts, and request limits | Check per-repository Docker configuration and large layer transfer paths |
| Node healthy but artifacts unreadable | Blob Stores Ready, storage permissions, object/network storage, and related metadata | Investigate storage and consistency; do not merely restart nodes or tweak load balancer |

When a node fails, the safe action is usually to confirm it is genuinely failing, drain it from the pool, preserve logs and diagnostics, and then repair or replace it. Once the node restarts, verify version, configuration, PostgreSQL connectivity, blob store access, and Status Checks before admitting traffic. Avoid restarting all nodes simultaneously when the root cause may lie in a shared dependency.

## 7. Example: Keeping Pipelines Running When a Node Stops

Suppose an organization runs two Nexus nodes in the same data center, one external PostgreSQL database, and one shared blob store. CI/CD accesses `nexus.example.internal` through a load balancer. Pipelines read dependencies from a group repository and publish new builds to a hosted repository.

Operational flow:

1. The load balancer probes each node using the appropriate endpoint. Because pipelines both download and publish, pool readiness must reflect both read and write capability.
2. Node A stops abruptly. Load balancer probes fail past the configured threshold, and Node A is removed from the pool.
3. New requests are routed to Node B. Because Node B uses the same PostgreSQL and blob storage, it can access shared metadata and artifacts.
4. Pipelines continue if Node B and shared dependencies have sufficient capacity. Some in-flight requests through Node A may fail and require client retries per policy.
5. Administrators inspect Node A's logs, root cause of the stop, and database/storage status. After remediation, Node A is restarted and checked directly before being returned to the pool.

If the shared PostgreSQL or blob storage fails, both nodes can lose the ability to serve simultaneously. The load balancer cannot synthesize metadata or artifacts on behalf of that dependency. This is why an HA architecture must provide redundancy and monitoring at every layer, and why database and storage failure scenarios must be rehearsed separately in a test environment.

## 8. Hands-On HA Verification

Perform this exercise in a staging environment configured similarly to production. Never simulate failures by stopping the database or deleting data in production.

### Step 1: Record Baseline

- Call `/service/rest/v1/status` and `/service/rest/v1/status/writable` directly on each node.
- Call `/service/rest/v1/status/check` and save the JSON output.
- Download a representative Maven artifact, npm package, and Docker image via the load balancer hostname.
- Publish a test artifact to a hosted repository, then download it again and verify its checksum.
- Record latency, success rate, and the status of each node.

### Step 2: Test Node Failover

- Drain Node A from the pool following operational procedures.
- Stop Node A in staging.
- Repeat download and publish operations through the shared hostname.
- Confirm new requests are served by the remaining node and newly published data remains readable.
- Start Node A, verify status, and return it to the pool after readiness conditions pass.

### Step 3: Test Dependencies and Recovery

- In a separate test, simulate a PostgreSQL or blob storage connectivity failure using a method safe for staging.
- Observe the difference between Nexus probes, dependency probes, and dashboard alerts.
- Confirm the system does not trigger mass restarts of all nodes when a shared dependency fails.
- Perform a backup restore drill and verify artifacts are downloadable after recovery.

### Completion Criteria

- Clients use a single stable hostname and require no configuration changes when a node is drained.
- The load balancer stops sending new requests to nodes failing readiness checks.
- Read and write flows are checked against separate conditions.
- PostgreSQL and blob storage have independent health monitoring.
- Artifacts re-download with matching checksums after node failover or a restore drill.
- Operations documents detection time, recovery time, potential data loss, and follow-up improvements.

## 9. Design Principles to Remember

- Define availability requirements separately for artifact downloads and artifact publishes.
- Nexus HA requires the appropriate license, a load balancer, at least two nodes, external PostgreSQL, and shared blob storage per Sonatype documentation.
- Nodes must have uniform versions/configurations and low-latency connectivity to the database and storage.
- Use `/status` for read readiness, `/status/writable` for read/write readiness; use `/status/check` for detailed diagnostics.
- Status APIs do not replace monitoring for PostgreSQL, blob storage, filesystems, and networking.
- Load balancing only distributes requests; it cannot fix shared points of failure or inconsistent data.
- HA and backups serve two different goals. Both failover tests and restore tests are required.

## References

- [Sonatype: High Availability Deployment](https://help.sonatype.com/en/high-availability-deployment.html)
- [Sonatype: Requirements for High Availability](https://help.sonatype.com/en/system-requirements-for-high-availability-deployments.html)
- [Sonatype: Status API](https://help.sonatype.com/en/status-api.html)
- [Sonatype: Status Checks](https://help.sonatype.com/en/status-checks.html)
- [Sonatype: Validating Your HA Deployment](https://help.sonatype.com/en/validating-your-ha-deployment.html)
- [Sonatype: Resiliency and High Availability](https://help.sonatype.com/en/resiliency-and-high-availability.html)
- [Sonatype: Repository Health Check](https://help.sonatype.com/en/repository-health-check.html)
