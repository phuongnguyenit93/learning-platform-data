# Preparing RabbitMQ for Production vs. Lab Environments

> **Chapter:** Deployment  
> **Scope:** Building RabbitMQ for asynchronous messaging systems with Java/Spring AMQP in production environments. This lesson compares lab environments with real-world production, moving from business requirements, architecture, security, durability, high-availability clusters, load limits, and observability to deployment, upgrades, backup, and recovery drills.

## 1. Scenario: Docker Compose Works Fine, but Production Is Not Like a Lab

On a developer's laptop, the team starts RabbitMQ with a single container, uses `guest/guest`, no TLS, no controlled volume, declares queues from the application, and only checks that a message was received. Then the order-processing system is deployed to serve real users.

In the first week, incidents begin appearing:

- The container is recreated and loses data because there is no persistent storage or the volume is replaced incorrectly.
- The producer calls `convertAndSend` without publisher confirms, so it has no idea whether the broker actually accepted a message.
- A consumer writes to the database successfully and then loses the ACK; the message is redelivered and causes a duplicate business side effect.
- The payment service stops responding, the backlog grows; disk space drops steadily until RabbitMQ raises an alarm.
- A node unexpectedly loses connectivity, yet the load balancer still sees the AMQP port open.
- There is no recovery documentation, no visibility into which queues have quorum, or whether the next node can safely be restarted.
- Passwords and admin accounts appear in configuration files committed to Git.
- The maintenance team performs an upgrade without testing rollback, version compatibility, and quorum availability.

**The fundamental difference:** a lab verifies *that functionality works when everything is normal*; production must handle *failures, load changes, disconnects, people/infrastructure changes, and data recovery*.

### Learning Objectives

After this lesson, you will be able to:

1. Establish a production-readiness checklist for a RabbitMQ deployment.
2. Distinguish a multi-node RabbitMQ cluster from quorum queue replication and backup/disaster recovery.
3. Choose VM/bare metal/Kubernetes Operator based on requirements, without confusing Docker Compose with HA.
4. Estimate CPU, RAM, disk, network, and file descriptors from throughput, backlog, and retention.
5. Design AMQPS/TLS, Erlang cookie, internal networking, vhosts, and least-privilege permissions.
6. Manage `rabbitmq.conf`, topology, policies, versions, and secrets through a reviewed process.
7. Prepare Java/Spring AMQP producers/consumers with confirms, returns, ACK, retry/DLQ, outbox, and idempotency.
8. Define monitoring, alerts, runbooks, backup/restore, upgrades, and fault-tolerance tests before go-live.
9. Evaluate concretely what is mandatory versus what requires workload benchmarking.
10. Write a deployment plan with clear acceptance criteria and operational ownership.

## 2. Where Do Lab and Production Differ?

| Aspect | Lab / Training | What Production Needs to Evaluate |
| --- | --- | --- |
| Goal | Learn exchanges, queues, bindings, ACK, routing | Meet SLOs, data safety, and recovery objectives |
| Data | Disposable test messages | Real events, often subject to retention/reconciliation rules |
| Broker | Single node/container | One or more nodes per failure model; HA queues designed explicitly |
| Storage | Ephemeral volume, local machine | Persistent disk/PVC, stable latency, sufficient capacity |
| Credentials | Example passwords | Secret manager, rotation, least privilege, and audit |
| Network | `localhost:5672` | Private networks, firewall, DNS, TLS, failover endpoints |
| Topology | App declares ad hoc | Versioned and owned queue/exchange/binding contracts |
| Reliability | "Sent one message" | Confirms, returns, ACK, retry/DLQ, idempotency, outbox |
| Load | A few messages | Peak, burst, backlog, quotas, and downstream capacity |
| Monitoring | Management UI for manual inspection | Prometheus, logs, tracing, alerting, business SLOs |
| Upgrades | Delete/recreate container | Rolling plan, version matrix, quorum safety, and rollback |
| Backup | Possibly unnecessary | Definitions backup, DR strategy, and restore drills |
| Process | One person running commands | IaC, change review, audit, runbooks, on-call, ownership |
| Testing | Happy path | Chaos/failover, reconnect, network partitions, load, data reconciliation |

Not every system needs three nodes; for example, a low-criticality internal notification queue may tolerate downtime. However, **a lower availability level must be decided by the SLO/failure model**, not defaulted to simply because a single node is easy to deploy.

## 3. Start from Business Requirements: SLI, SLO, RPO, RTO

Before choosing Docker or Kubernetes, write down explicitly:

- **Publish rate:** average, peak, and burst duration; measured in messages/s **and bytes/s**.
- **Latency budget:** how long may an event take from publish to business commit?
- **Durability:** may a confirmed message be lost if one node fails?
- **Duplication tolerance:** does the application handle idempotently when the broker redelivers?
- **RPO (Recovery Point Objective):** maximum acceptable data loss in a disaster?
- **RTO (Recovery Time Objective):** how long may the service be unavailable?
- **Retention:** how long must messages remain in queue/retry/DLQ to absorb bursts/outages?
- **Processing order:** is per-entity ordering required or can processing be parallelized?
- **Security and compliance:** TLS, access control, audit, sensitive data, and storage location.
- **Failure scope:** a container, a VM, an availability zone, an entire region, or IdP/DB.

Example initial target sheet **for discussion, not a standard SLA**:

```text
Service: orders-events
Peak: 800 logical events/s for 15 minutes
Average body: 4 KiB; p99 body size: 32 KiB
Processing SLO: 99.9% under 120 seconds
Data contract: confirmed events must survive one broker-node loss
Duplicates: allowed at transport, forbidden as duplicated business effect
RPO for site disaster: requires separately approved DR architecture
RTO for node failure: to be tested on staging under representative load
Expected interruption: downstream DB may be unavailable 30 minutes
```

**Do not infer RPO=0 merely from using quorum queues.** Quorum queues provide majority replication within the queue's member set, whereas regional disasters, operator mistakes, message TTL, publisher gaps, and external databases can still cause data loss or divergence.

### Every SLO Must Have a Way to Measure It

| SLO | Evidence Required |
| --- | --- |
| Producer publish accepted | Correlated publisher confirms and mandatory returns |
| Consumer processes on time | Business event ledger and end-to-end latency histogram |
| Broker survives one node failure | Quorum queue membership and fault tests |
| Recovery after restart | Node rejoin, online replicas, connection recovery, backlog drain |
| No double-charge | Idempotency keys, unique constraints, and data audit |
| No lost events during deployment | Reconciliation of logical event IDs between producer outbox and consumer state |

Do not set a goal of "99.99% RabbitMQ uptime" and assume every order is processed within SLA. **Broker health and business outcomes are two different layers.**

## 4. Choose a Deployment Model Instead of Copying Compose to Production

| Model | Useful When | Constraints to Address |
| --- | --- | --- |
| **Single Docker container** | Lab, local development, demo | Single failure domain, secrets/volumes often rudimentary |
| **Single VM/bare metal node** | Service tolerates planned downtime | Does not automatically survive node loss |
| **Multi-VM cluster** | Need control over storage/network/OS and HA | Self-managed clustering, patching, quorum/DR, monitoring |
| **Kubernetes + RabbitMQ Cluster Operator** | Organization already operates K8s proficiently | StorageClass, AZ placement, operator/version, and PDB must be right |
| **Managed RabbitMQ service** | Want to reduce broker operational burden | Verify SLA, queue types, quotas, backups, upgrade control |
| **Two independent clusters + Shovel/Federation** | Multi-site/region connectivity or migration | Not equivalent to a WAN-spanning quorum cluster; has duplicate window |

Docker is **not inherently bad**; RabbitMQ running in containers can still be production-grade when orchestration, storage, monitoring, and security are done properly. However, **a working `docker-compose.yml` file does not prove production readiness**.

### Typical Choices

- **Small team, non-critical workload:** consider a managed service or a stable single node if RTO/RPO allows.
- **Orders, payments, critical workflows:** consider a three-node cluster distributed across failure domains, quorum queues with replica placement, and application-level reliability.
- **Kubernetes:** prefer the official **RabbitMQ Cluster Operator** rather than hand-rolling a StatefulSet and managing cookies/peer discovery with untested scripts.
- **Cross-region:** prefer a two-cluster/DR replication design with explicit data contracts; a cluster stretched over a WAN has very different latency and partition risks compared to LAN/AZ placement.

## 5. True HA Lives in the Queue, Not Just the Node Count

```mermaid
flowchart TB
    subgraph CL["RabbitMQ cluster: 3 nodes / 3 failure domains"]
      A["Node A / AZ-A"]
      B["Node B / AZ-B"]
      C["Node C / AZ-C"]
      A <-->|Distribution| B
      B <-->|Distribution| C
      A <-->|Distribution| C
    end
    Q["orders.created.q / quorum queue"]
    Q --> RA["Replica on A"]
    Q --> RB["Replica on B"]
    Q --> RC["Replica on C"]
    P["Spring Boot publisher"] --> LB["Private AMQPS endpoint"]
    LB --> A
    LB --> B
    LB --> C
    CAPP["Spring Boot consumer"] --> LB
```

A RabbitMQ cluster shares metadata/topology, but **it does not automatically create three copies of every classic queue**. Quorum queues have members according to configuration/placement; you must **verify each specific queue**.

For a three-replica quorum queue:

```text
required_majority = floor(3 / 2) + 1 = 2

3/3 replicas online -> full redundancy
2/3 replicas online -> majority remains, reduced redundancy
1/3 replicas online -> no majority for normal commits
```

For real systems:

1. Each RabbitMQ node needs a **stable node name/DNS** and a compatible cookie.
2. Each node needs its **own data directory**, never sharing the same write mount path.
3. Placement anti-affinity/topology spread must place members across different failure domains.
4. Actual quorum queue members must be distributed; do not rely solely on having three pods in three AZs.
5. You must know which node is **quorum-critical** before maintenance.
6. You need **publisher confirms and consumer ACKs** for appropriate end-to-end guarantees.
7. You must recover the network/replicas when majority is lost instead of resetting/deleting data.
8. Quorum replication is **different from** site-level disaster recovery and backups.

### Do You Need Five Nodes?

A five-replica quorum queue requires a majority of three and can tolerate two replica failures, in exchange for higher replication, disk/network, and operational costs. Do not scale replica count arbitrarily with the number of application instances; majority group size must be based on the failure model and capacity.

## 6. Choose Queue Type, Durability, and Semantics Before Creating Topology

| Workload | Queue / Data Structure Consideration | What to Verify |
| --- | --- | --- |
| Critical work requiring node-failure tolerance | **Quorum queue** | Replicas, majority, confirms, delivery limits, DLQ |
| Simple work queue without same replication needs | Durable **classic queue** | Node loss can affect queue/data |
| Event log, replay, multiple subscribers | **RabbitMQ Streams** | Retention/offset/partitioning differ from queues |
| Ephemeral RPC | Reply queues/Direct Reply-to per contract | Timeout, correlation ID, transient response |
| Non-critical telemetry | Lighter semantics may be chosen | Data-loss budget must be approved |

**Do not treat "durable queue" as synonymous with "replicated queue".** Durable describes surviving a restart according to the respective queue/storage mechanism; replication/quorum is a separate decision.

In RabbitMQ 4.x, legacy classic mirrored queues are no longer an HA option to use. Do not copy an `ha-mode` policy from RabbitMQ 3.x documentation and treat it as modern queue replication.

### A Sample Spring Queue Declaration

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersQueueConfig {

    @Bean
    Queue ordersCreatedQueue() {
        return QueueBuilder
                .durable("orders.created.q")
                .quorum()
                .build();
    }
}
```

This configuration illustrates **queue type**; in production you may let a provisioner/Topology Operator own declarations. If the application only has `read/write` permissions without `configure`, do not let the app auto-declare topology and fail at startup.

**Do not change the queue type of an existing queue by editing `x-queue-type` in code**: RabbitMQ checks immutable arguments and may close the channel with `PRECONDITION_FAILED`. You need a migration/recreate following a data-safe procedure.

## 7. Storage: One Node, One Data Directory — Never Arbitrarily Delete a PVC

RabbitMQ 4.x relies on persistent storage for quorum queues, streams, and cluster metadata. As a rule:

- Each RabbitMQ node's data directory must be **independent**.
- PVCs/disks must survive process/pod restarts.
- Avoid `emptyDir` or ephemeral storage for quorum queues/streams.
- Do not use a shared filesystem mount for **multiple nodes writing to the same data directory**.
- Prefer SSD/NVMe or storage with stable I/O latency, especially for replicated logs.
- Monitor IOPS, write latency, throughput, disk free space, filesystem errors, and rebuild times.
- Capacity must cover backlog, retry/DLQ, compaction/reclamation, logs, and replica recovery.

RabbitMQ stores messages/data differently by queue type; disk space is **not necessarily reclaimed immediately** after each consumer ACK or message expiration. Do not size capacity like a buffer with zero metadata/replication overhead.

### Losing a PVC vs. Restarting a Pod

```text
Pod A restart, PVC A preserved:
  RabbitMQ A can start with the same identity and old data.

Pod A restart, data dir/PVC A lost:
  Replica may have to rebuild entirely from the leader.
  Cluster identity and queue membership must be handled properly.
  Increases risk of network/disk overload and unavailable data.
```

**Do not automatically delete a PVC to "fix" RabbitMQ failing to start.** First inspect storage, node name, cookie, Erlang/RabbitMQ version, and the recovery runbook.

## 8. Resource Sizing: CPU, RAM, Disk, Network, File Descriptors

Current RabbitMQ Production Deployment Guidelines cite a **recommended starting baseline** for production of roughly **4 CPU cores and 4 GiB RAM per node**, without colocating with disk/network-heavy workloads. This is **not sufficient sizing** for every workload; systems handling hundreds of thousands of messages/s, tens of thousands of queues, or Streams may require much more.

| Resource | Initial Estimate | Symptoms of Shortage |
| --- | --- | --- |
| CPU | Message/routing rate, queue leaders, TLS, scheduler utilization | Confirm latency rises, delivery throughput drops |
| RAM | Queue metadata, connection/channel buffers, unacked, Erlang memory | Memory alarm, paging, GC/latency |
| Disk | Backlog bytes, replicas, retention/DLQ, rebuild, headroom | Disk alarm, write failures, queue unavailable |
| Network | Publish bytes + inter-node replication + consume egress | Connection flaps, confirm lag, partitions |
| File descriptors | Connections, sockets, and queue handles | Cannot open files/sockets, connections rejected |
| Node count | Quorum/availability-zone failure model | Loss of majority if another node fails |
| DB/API capacity | Consumer business commits/s and retry behavior | Unacked grows, backlog age exceeds SLO |

RabbitMQ recommends **at least around 50,000 file descriptors** for the service user in production and monitoring actual usage. This is not a fixed threshold for all deployments; connection counts, queues, and OS limits determine the right value.

### Rough Byte-Based Estimation Formula

```text
λ = 800 messages/s at peak
avg_body = 4 KiB
avg_queue_destinations = 2

payload ingress ≈ 800 × 4096 = 3,276,800 B/s ≈ 3.125 MiB/s
logical queue-ingress payload ≈ 3.125 × 2 = 6.25 MiB/s

30 minutes without consumers:
  events waiting ≈ 800 × 1800 = 1,440,000
  logical payload backlog ≈ 1,440,000 × 4096 × 2
                          ≈ 10.99 GiB
```

**This is a logical body budget**, excluding properties/headers, replication logs, queue storage metadata, retry/DLQ, disk reserve, TLS, and recovery transfers. If destination queues have three quorum replicas, total storage/network pressure increases significantly, though you should not use a fixed multiplier as an exact physical estimate.

### Sizing for Failure Scenarios

If the system must maintain throughput when losing a node/AZ, benchmark with **fewer resources available**, not only under normal conditions. Budget for:

- Peak incoming rate over a sufficiently long window.
- One missing node and queue leadership/replica transfers.
- Consumer DB outage causing backlog.
- Retry storms/poison messages needing limits.
- Recovery: draining backlog and replica catch-up happening simultaneously.
- TLS encryption/rotation, logging/monitoring overhead.

## 9. Memory and Disk Alarms: Lab Defaults May Not Be Enough

RabbitMQ uses **resource-driven alarms** to protect the broker. When memory or free disk space crosses a threshold, RabbitMQ can block/throttle publishers.

The default **`vm_memory_high_watermark.relative=0.6`** is a baseline reference to evaluate per the docs. Do not raise it to `0.95` to "avoid alarms" without accounting for OS page cache and container memory limits. RabbitMQ recommends a typical tuning range of 0.4–0.7 depending on measurements and infrastructure.

The default **`disk_free_limit` of around 50 MB** suits tutorials/local dev; production should use a much higher threshold. RabbitMQ suggests a free disk threshold at least on par with the memory watermark—for example, a 4 GB memory watermark → around `disk_free_limit.absolute=4GB` as a starting reference.

```ini
# rabbitmq.conf — illustrative snippet showing a production baseline.
# Do not copy values verbatim without measuring real capacity and memory.
vm_memory_high_watermark.relative = 0.6
disk_free_limit.absolute = 4GB
```

**Setting a free-disk threshold does not increase total disk capacity.** You must monitor fill rate, backlog age, DLQ size, and I/O loss risks. When a disk alarm triggers, do not purge/delete queues holding unreconciled data just to turn the dashboard green.

### File Descriptors on Linux

A systemd-based system can configure the service limit in an approved drop-in, for example:

```ini
# /etc/systemd/system/rabbitmq-server.service.d/limits.conf
[Service]
LimitNOFILE=65536
```

This is an **illustrative snippet**; it must be deployed via IaC with system privileges and the effective limit verified after service restart. Do not edit package-owned unit files directly when a drop-in can be used; do not assume a Kubernetes container inherits `LimitNOFILE` from the host's systemd in the same way.

## 10. Network: Separate AMQP, Cluster Distribution, Management, and Metrics

| Common Port | Role | Production Policy |
| --- | --- | --- |
| **5671/TCP** | AMQP over TLS | Allow authorized applications |
| **5672/TCP** | Plaintext AMQP | Disable if unneeded; if used, restrict to trusted network |
| **4369/TCP** | EPMD for Erlang distribution | Only allowed nodes/CLI hosts |
| **25672/TCP** | Default Erlang distribution port in common configs | Inter-node/admin network only; configurable |
| **15671/TCP** | Management HTTPS when enabled | Admin network and authentication |
| **15672/TCP** | Common Management HTTP | Never expose publicly |
| **15692/TCP** | Default Prometheus metrics plugin | Scraper/observability network |
| **5552/TCP** | RabbitMQ Stream protocol when enabled | Open only if Streams are used |

The distribution port is not fixed across all configurations, and the CLI may use a separate client distribution port. Firewalls/NetworkPolicies must be designed from the **running config**, not by treating this table as a universal law.

### Stable Node Names and DNS

A RabbitMQ node name looks like `rabbit@rmq1.internal` or an FQDN in long-name mode. Once a cluster holds data, changing hostname/node name can affect metadata/membership/restore.

Check before deployment:

1. Forward/reverse DNS matches the chosen node names.
2. All peers can resolve node names and connect to EPMD/distribution.
3. Load balancers serve client connections only—**they do not replace Erlang distribution clustering**.
4. Do not let network policies block inter-node TCP after a rolling update.
5. Obtain TLS certificates whose SAN matches the DNS name clients use.
6. Restrict management/metrics/distribution ports to avoid unnecessary exposure.

### Load Balancers Do Not Verify the Entire Message Flow

A TCP connect to 5671/5672 only proves the listener is reachable; **it does not prove a quorum queue has majority** or that consumer business logic can process messages. Liveness/readiness must be separated from cluster-level monitoring and synthetic end-to-end tests.

## 11. TLS/AMQPS Before Connecting Real Applications

A production configuration should define:

- CA/trust chain and certificate SAN matching the hostname.
- Expiration, rotation, and certificate rollback plan.
- Whether to use **server-only TLS** or require **mutual TLS** (mTLS)?
- Whether clients perform hostname verification?
- Which separate TLS mechanisms are used by AMQP, Management API, and inter-node distribution?
- Who owns private keys and has read permissions on the corresponding files?
- Are plaintext ports still allowed inside the private network?

Example RabbitMQ **server authentication** TLS config:

```ini
# /etc/rabbitmq/rabbitmq.conf — illustrative example, paths provisioned by secret agent.
listeners.tcp = none
listeners.ssl.default = 5671

ssl_options.cacertfile = /etc/rabbitmq/tls/ca.pem
ssl_options.certfile   = /etc/rabbitmq/tls/server.pem
ssl_options.keyfile    = /etc/rabbitmq/tls/server-key.pem
ssl_options.verify     = verify_peer
ssl_options.fail_if_no_peer_cert = false
```

Here `fail_if_no_peer_cert=false` means **clients are not required to present a certificate**; AMQP user authentication still happens via the configured mechanism. If policy mandates mTLS, design client certificate authentication, `fail_if_no_peer_cert=true`, and appropriate peer identity verification—do not just flip one flag and consider it complete.

**AMQPS does not automatically enable TLS between RabbitMQ nodes.** If Erlang distribution encryption is required, configure `inet_tls` separately for inter-node and CLI traffic according to your Erlang/RabbitMQ version guide.

## 12. Users, Virtual Hosts, and Permissions: Do Not Use `guest`

RabbitMQ ships with `guest/guest` for getting started; this user is restricted to local loopback by default. **Do not enable remote access for `guest`**, and do not use an administrator account for every producer/consumer.

### Vhosts and Roles

| Identity | Vhost | Typical Minimum Permissions |
| --- | --- | --- |
| `orders-publisher` | `orders` | Write on designated exchange, no admin rights |
| `orders-consumer` | `orders` | Read on queue, configure only if declaring is its responsibility |
| `topology-provisioner` | `orders` | Scoped configure permissions, driven by pipeline |
| `monitoring-reader` | As needed | Permissions to view corresponding metrics/Management API |
| `platform-admin` | Management/CLI scope | Separate admin rights, MFA/secret rotation |

Vhosts provide **soft/logical isolation**, not CPU/RAM/disk isolation or a hard security boundary. Two mutually untrusted groups may need **separate clusters**.

### Example Permission Patterns

```bash
# Illustrative example after users/vhost are securely provisioned.
# Regex order: configure, write, read.
rabbitmqctl set_permissions -p orders orders-publisher \
  '^$' '^orders[.]events$' '^$'

rabbitmqctl set_permissions -p orders orders-consumer \
  '^$' '^$' '^orders[.]created[.]q$'
```

If a consumer needs to publish to a retry exchange or declare topology, permissions must be added **intentionally**, never granting `.*` to everything. With Spring Boot auto-declarations, a read/write-only user can hit `ACCESS_REFUSED` when attempting to auto-declare queues/bindings; either move topology ownership to a provisioner or grant appropriate scoped configure permissions.

**Do not put passwords inline in `rabbitmqctl add_user <user> <password>` in shell history/logs.** Use a secret manager and secure identity provisioning tools; also be careful with JSON definition exports since they may contain password hashes.

## 13. The Erlang Cookie Is a Cluster Secret, Not an AMQP Password

Every RabbitMQ node and many CLI tools use the **Erlang cookie** to authenticate over Erlang distribution.

```mermaid
flowchart LR
    APP[Spring Boot client] -->|AMQPS user/cert/OAuth| RMQ1[rabbit@rmq1]
    RMQ1 <-->|Erlang cookie + distribution| RMQ2[rabbit@rmq2]
    RMQ2 <-->|Erlang cookie + distribution| RMQ3[rabbit@rmq3]
    CLI[Admin rabbitmqctl] -->|Erlang distribution + cookie| RMQ1
```

Mandatory rules:

1. One cluster shares the same cookie; independent clusters use different cookies.
2. Provision before startup from a secret manager/operator.
3. File owned by the service user with minimal read permissions, typically `0600` on Linux.
4. CLI identity requires the matching cookie and node name; never paste the raw cookie into a ticket.
5. Rotation must follow a coordinated runbook; never change one node arbitrarily and split the cluster.
6. The cookie does not replace TLS and does not grant vhost/queue permissions.
7. Never expose EPMD/distribution ports to the Internet.

**Do not put the Erlang cookie into Spring Boot `application.yml`.** Java/Spring AMQP clients need AMQP credentials and do not participate in Erlang distribution.

## 14. Manage Secrets and Configuration as a Lifecycle Product

Production must have a **source of truth** for:

- RabbitMQ image/package version and Erlang compatibility matrix.
- `rabbitmq.conf`/environment flags and plugin enablement.
- DNS/node names, cluster formation/peer discovery, distribution port.
- Topology definitions: users, vhosts, queues, exchanges, bindings, policies.
- TLS certificates/private keys and CA trust bundles.
- Erlang cookie, service passwords/OAuth client credentials.
- Runtime limits, resource requests/limits, and storage sizes.
- Monitoring/alerts, dashboards, runbooks, and ownership.

### Separating Code, Config, and Secrets

```text
Source repository (versioned):
  rabbitmq.conf template
  sanitized topology definitions
  provisioning code / Kubernetes CRD
  dashboard / alert rules / runbook references

Secret manager (protected):
  Erlang cookie
  application passwords / client keys
  server private keys / cert rotation material
  sensitive Management credentials

Runtime (deployed):
  pinned RabbitMQ + Erlang compatible versions
  secrets injected via controlled workflow
  volume/PVC, node identity, network policies
```

Do not commit `guest/guest`, raw OAuth tokens, passwords, cookies, or TLS private keys to Git. Do not copy secrets from staging to production for convenience.

### Do Not Use Mutable Image Tags as a Version Source

For example, `rabbitmq:management` or `rabbitmq:latest` can change contents over time. In production, use the **exact tested version/digest**, and check Erlang compatibility and support policies (EOL/security patches) before upgrading. **Do not assign an unverified version tag on your own.**

## 15. Baseline Configuration: A Small but Intentional Example

Example **illustrative** `rabbitmq.conf` for a node in a production cluster:

```ini
# RabbitMQ version/config keys must be checked against the pinned release.
# TLS listener
listeners.tcp = none
listeners.ssl.default = 5671
ssl_options.cacertfile = /etc/rabbitmq/tls/ca.pem
ssl_options.certfile = /etc/rabbitmq/tls/server.pem
ssl_options.keyfile = /etc/rabbitmq/tls/server-key.pem
ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = false

# Guardrails: example only; must be sized for the actual host/container.
vm_memory_high_watermark.relative = 0.6
disk_free_limit.absolute = 4GB

# Do not configure users/passwords/cookies directly here.
# Topology and user permissions are managed by deployment/provisioner.
```

This is **not a complete cluster deployment**. It still lacks node identity, peer discovery, TLS/secret lifecycle, management/metrics plugins, load balancer, storage mounts, vhosts/users, policies, and release-specific settings.

### Lab Defaults to Evaluate Before Production

| Lab Default / Assumption | Go-Live Decision Needed |
| --- | --- |
| `guest/guest` | Delete/disable default user, create service accounts |
| `localhost:5672` | Internal/DNS endpoint, TLS, and firewall |
| Auto-generated cookie | Securely provisioned shared secret |
| Auto-created queue | Explicit topology contract and queue type |
| Default disk alarm ~50 MB | Production threshold sized to capacity |
| Single node | Is node loss acceptable; if not, cluster + quorum |
| No monitoring | Prometheus, logs, alerts, and SLOs |
| Unbounded backlog | TTL/overflow/DLX per contract |
| One-time manual install | IaC, repeatable deployment, and change review |
| No backup | Definitions backup, DR tests, data recovery plan |

Do not change **all defaults** just "to look like production": defaults like the memory watermark are often sensible. The goal is to **understand defaults and measure trade-offs**.

## 16. Topology as Code: Exchanges, Queues, Bindings, and Policies

Topology is a **communication contract** between producers and consumers, so it should be managed via versioned definitions/provisioning rather than manual clicks in the Management UI on every deployment.

```mermaid
flowchart LR
    CI[Reviewed config / definitions] --> PROV[Topology provisioner]
    PROV --> X{orders.events direct exchange}
    X -->|routing=orders.created| Q[(orders.created.q / quorum)]
    Q --> CON[Order consumer]
    Q -->|reject / dead-letter policy| DLX{orders.dlx}
    DLX --> DLQ[(orders.created.dlq)]
```

A provisioning pipeline needs to:

1. Create vhost `orders`.
2. Create service identities and appropriate permissions.
3. Declare exchanges with exact type/durable settings.
4. Declare queues with exact durability/queue type and immutable arguments.
5. Declare bindings/routing keys accurately.
6. Apply policies for TTL, dead-lettering, and resource limits per design.
7. Verify permissions, queue types, and idempotent apply.
8. Prohibit manual drift or audit exceptions.

### Using Definitions Import to Recreate an Environment

RabbitMQ supports exporting/importing definitions containing **metadata** such as users, vhosts, exchanges, queues, bindings, and policies. Example:

```bash
# Example for running in an authorized environment, DO NOT execute in this lesson.
rabbitmqctl export_definitions /secure/backup/rabbitmq-definitions.json

# Import only after reviewing cluster/version and credentials.
rabbitmqctl import_definitions /secure/backup/rabbitmq-definitions.json
```

**Warning:** definitions files may contain **password hashes** and sensitive data; never publish them publicly. **Exporting definitions does not back up messages.** Import is not an arbitrary overwrite mechanism for existing queues of a different type, so idempotence/compatibility must be tested.

## 17. TTL, DLX, Queue Length, and Retry Policies Must Have Owners

In a lab, a queue with no consumer sits forever so learners have time to open the UI and inspect messages. In production, you cannot allow unbounded backlogs or infinite retries on schema errors.

Questions to define upfront:

- What message TTL is required? What should happen when TTL expires?
- Max-length/max-length-bytes, overflow policy, and impact on publisher confirms?
- Which DLX/DLQ is needed for failed messages, what is its retention, and who owns handling it?
- How many retry attempts, what backoff, and how are permanent vs. transient failures separated?
- Do quorum queue delivery limits and poison-message behavior match the version?
- Does quorum queue dead-lettering require at-least-once guarantees per a specific policy?
- Is DLQ monitored and covered by reconciliation reports?
- Are operators allowed to replay the DLQ, and how are duplicates prevented?

An **illustrative** DLX policy via CLI:

```bash
# Apply only to queues matching the prefix in vhost orders.
rabbitmqctl set_policy -p orders orders-dead-letter \
  '^orders[.]created[.]q$' \
  '{"dead-letter-exchange":"orders.dlx"}' \
  --apply-to queues
```

This policy only **assigns the DLX**; it does not create the DLQ exchange/queue/bindings, nor set TTL/retry budgets or handle loops. Those other resources must be provisioned and thoroughly tested. For critical messages, understand **dead-letter transfer guarantees** by queue type/policy/version; do not assume every DLX config is lossless.

## 18. Java/Spring AMQP Producer: Successful Publish Needs Proof

In labs, many examples stop at:

```java
rabbitTemplate.convertAndSend(
        "orders.events",
        "orders.created",
        event);
```

In production, the method returning **does not by itself prove** that the broker durably accepted the message or routed it into the desired queue.

You need:

- Destination queue with contract-compliant topology/durability/replication.
- Message persistence when queue type/semantics require it.
- **Publisher confirms** (correlated) to know ACK/NACK.
- **Mandatory returns** if unroutable publishes must be detected.
- Timeouts + **`IN_DOUBT`** state, never declaring a message definitely lost.
- Producer retries with bounded backoff/connection recovery.
- **Transactional outbox** when eliminating any gap between database COMMIT and publish is required.
- Stable business event ID preserved across retries, with an idempotent consumer.

```mermaid
sequenceDiagram
    participant DB as Business Database
    participant O as Transactional Outbox
    participant P as Publisher Dispatcher
    participant R as RabbitMQ Quorum Queue
    participant C as Consumer
    DB->>O: Commit order + outbox event in one DB transaction
    O->>P: Pending eventId=evt-42
    P->>R: basic.publish persistent evt-42
    R-->>P: Publisher confirm ACK
    P->>O: Mark event sent
    R->>C: Deliver evt-42
    C->>DB: Idempotent business COMMIT
    C-->>R: Consumer ACK
```

If the dispatcher receives a confirm but crashes before marking the outbox entry as sent, the same event may be published again. **An outbox protects against loss during publish gaps, not exactly-once delivery**; the consumer must still be idempotent.

### Sample Publish Outcome Classification

```java
package com.example.orders.messaging;

import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmedOrderPublisher {

    private final RabbitTemplate template;

    public ConfirmedOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public enum Result {
        CONFIRMED_ROUTED, NACKED, RETURNED, IN_DOUBT
    }

    public Result send(String eventId, byte[] payload)
            throws InterruptedException {
        CorrelationData attempt =
                new CorrelationData(eventId + ":" + UUID.randomUUID());

        try {
            template.convertAndSend(
                    "orders.events",
                    "orders.created",
                    payload,
                    message -> {
                        message.getMessageProperties().setMessageId(eventId);
                        return message;
                    },
                    attempt);

            CorrelationData.Confirm confirmation =
                    attempt.getFuture().get(5, TimeUnit.SECONDS);

            if (!confirmation.isAck()) {
                return Result.NACKED;
            }
            if (attempt.getReturned() != null) {
                return Result.RETURNED;
            }
            return Result.CONFIRMED_ROUTED;
        } catch (TimeoutException
                 | java.util.concurrent.ExecutionException
                 | org.springframework.amqp.AmqpException failure) {
            return Result.IN_DOUBT;
        }
    }
}
```

This snippet illustrates confirm/return ordering and is **not a production-ready outbox**. Under high load, prefer async confirms and bounded in-flight messages rather than blocking synchronously per message. `IN_DOUBT` must be stored/reconciled in a ledger; interruption must also be handled by the caller according to lifecycle and not treated as a definite publish failure. `messageId` is the stable business ID, not a per-attempt ID.

## 19. Java/Spring AMQP Consumer: ACK After Processing, Not Before

The broker can redeliver a delivery if a consumer disconnects before ACK or if the consumer NACKs/requeues. A publisher-confirmed message **does not guarantee the consumer executes business logic only once**.

```java
package com.example.orders.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventListener {

    private final OrderService service;

    public OrderEventListener(OrderService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.created.q")
    public void handle(OrderCreatedEvent event) {
        // service.processOnce(event) commits transaction and uses
        // unique eventId to avoid duplicated business side effects.
        service.processOnce(event);
        // Spring AcknowledgeMode.AUTO:
        // container ACKs after synchronous method success.
    }
}
```

`OrderService` and `OrderCreatedEvent` are application components to be implemented; this snippet does not compile standalone. `processOnce` should handle the idempotency key and business data in a single transaction. For side effects to a payment API, you need a downstream idempotency key or an outbox/saga.

### Two Different Definitions of AUTO

| Mechanism | When Does the Broker Consider a Delivery ACKed? |
| --- | --- |
| AMQP `autoAck=true` / Spring `AcknowledgeMode.NONE` | Broker ACKs immediately upon delivery without waiting for business processing |
| Spring `AcknowledgeMode.AUTO` | Container ACKs after the synchronous listener completes successfully |
| Spring `AcknowledgeMode.MANUAL` | Code explicitly sends `basicAck`/`basicNack` |

**Do not hand work off to an executor and return** if the AUTO container will ACK before the asynchronous task commits. Use an async-aware listener/acknowledgement design or await completion properly.

### Retry and DLQ

- Transient DB/HTTP errors: bounded retries with backoff, avoiding tight requeue loops.
- Permanent validation errors: reject/dead-letter with monitoring.
- Poison messages: delivery limit or bounded retries with DLQ; never swallow exceptions and ACK.
- Consumer crash after DB COMMIT before ACK: redelivery, requiring unique event IDs.
- DLQ replay: must be idempotent and have an owner/runbook.

## 20. Spring Boot Connection Baseline for Real Environments

```yaml
spring:
  rabbitmq:
    addresses: rmq1.internal:5671,rmq2.internal:5671,rmq3.internal:5671
    virtual-host: orders
    username: orders_service
    password: ${RABBITMQ_ORDERS_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
    requested-heartbeat: 60s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      type: simple
      simple:
        concurrency: 3
        max-concurrency: 9
        prefetch: 20
        acknowledge-mode: auto
        default-requeue-rejected: false
```

This is an illustrative **Spring Boot 3.x/4.x style** configuration; verify exact keys and semantics for your **actual application version**. Password comes from a secret store/injected environment; if using a private CA, the Java truststore must trust the certificate chain and the hostname must match. Never enable `trust-all` or disable hostname verification in production.

### Limitations of the Above Configuration

- Three addresses give the client multiple broker endpoints; **they do not guarantee a quorum queue has majority**.
- `publisher-confirm-type=correlated` enables the confirm mechanism, yet the application **must still handle callbacks/futures**.
- `publisher-returns=true` and `mandatory=true` require application handling; a confirm ACK does not prove the consumer committed.
- `concurrency/max-concurrency` applies to the Simple listener container and requires measuring actual consumer counts; it does not increase DB capacity.
- `prefetch=20` is a starting point for benchmarking, not a universal value for all payloads.
- `default-requeue-rejected=false` requires DLX/DLQ to be configured; otherwise failed deliveries may be dropped.
- When specific SSL/TLS/mTLS policies apply, configure the corresponding additional certificates/credentials.

## 21. Limits and Quotas Protect the Broker from Misbehaving Applications

In production, an application can continuously create connections/channels/queues due to a bug or retry storm. RabbitMQ supports configurable limits across multiple layers:

- Max connections/channels per connection/user/vhost or version-appropriate limits.
- Max queues per vhost to prevent queue leaks.
- Message size limit and queue length/bytes limit.
- Consumer prefetch and application in-flight limit.
- Disk free/memory alarms.
- TLS handshake/authentication rate and connection churn management.
- Limits for streams/consumers if using other protocols.

**Do not set quotas randomly and treat them as throughput boosters.** Quotas are guardrails; when a threshold is hit, metrics/alerts must tell you the application hit a limit before it turns into an outage.

A multi-tenant system needs:

1. Vhost per domain with explicit permissions.
2. Per-tenant limits where supported.
3. Evaluation of splitting clusters if tenants are untrusted or have noisy-neighbor workloads.
4. Tracking of top users/queues/connections.
5. Lifecycle policies for temporary queues.
6. Controls preventing one app's credentials from reading another team's data.

## 22. Observability: A Green Broker Does Not Mean Orders Are Succeeding

Production needs visibility across **three layers**:

1. **Infrastructure:** CPU, RAM, disk free, disk IOPS/latency, network, container OOMs, fd limits.
2. **RabbitMQ:** cluster membership/partitions, queue leaders/online quorum replicas, alarms, ready/unacked, producer confirms, consumer deliveries/ACKs, DLQ, connections/channels, flow control.
3. **Application/business:** confirmed event IDs, processing latency p95/p99, unique commits, retry attempts, idempotency hits, downstream errors, and oldest pending event age.

```mermaid
flowchart LR
    R1[Node A metrics] --> PROM[(Prometheus)]
    R2[Node B metrics] --> PROM
    R3[Node C metrics] --> PROM
    APP[Spring Boot / Micrometer] --> PROM
    PROBE[Synthetic publish-to-commit test] --> PROM
    PROM --> DASH[Grafana dashboards]
    PROM --> ALERT[Alertmanager / on-call]
```

RabbitMQ's `rabbitmq_prometheus` plugin typically exposes metrics on port `15692`. Scrape all relevant nodes and choose aggregated vs. detailed/per-object metrics according to scale; do not poll the Management API for every queue every second on large clusters.

### Operationally Meaningful Sample Alerts

| Alert | Suggested Condition | Action |
| --- | --- | --- |
| Node metrics target down | `up=0` sustained | Distinguish exporter/network/node |
| Critical quorum queue lost majority | Queue-specific, not just TCP | Protect remaining replicas, recover node/network |
| Disk free near watermark | Free space and trend approaching alarm | Reduce backlog/adjust capacity safely |
| Sustained memory alarm | Broker flow control | Investigate producers/consumers/resources |
| No consumers with backlog | `consumers=0` + `ready>0` + `for` | Check Spring listener deployment |
| Pending age exceeds SLO | Business ledger oldest event age | Investigate throughput, downstream, DLQ |
| Confirm timeouts/returns | Rate/outcome exceeds threshold | Check routing, quorum, outbox |
| DLQ growth | Failed event IDs/age rising | Classify errors, replay with dedup |
| Reduced replica redundancy | 2/3 instead of 3/3 online | Postpone next maintenance |

**An alert is a conditional invitation to investigate**, not a trigger to restart a node immediately. When 2/3 replicas retain majority, restarting one more member can cause the queue to lose quorum.

## 23. Health Probes: Keep Them Lightweight, Keep Monitoring Deep

Kubernetes probes and production monitoring answer two different questions:

- **Readiness/liveness/startup:** should the orchestrator route traffic to the pod or restart the process?
- **Monitoring/SLO:** are the cluster/queues/workflows serving correctly and safely preserving data?

RabbitMQ Cluster Operator lifecycle/probe defaults vary across operator and RabbitMQ versions. For example, recent operator releases include a **startup probe** based on the HTTP endpoint `/api/health/checks/reached-target-cluster-size` when the RabbitMQ version supports it. **Do not force a probe pattern from an old guide onto every version.**

Durable principles:

1. Prefer tested, operator-supported defaults.
2. Do not turn `node-is-quorum-critical` into liveness: a critical node should not be restarted.
3. Do not require all quorum queues healthy in readiness so the first pod cannot start peer nodes.
4. TCP readiness can suffice for simple routing, but **it is insufficient to conclude the workflow is healthy**.
5. Cluster/quorum health and synthetic E2E should be measured **separately** in monitoring.
6. Distinguish exporter failures from AMQP data-plane failures.
7. Test probes during failover/rolling upgrades before production.

## 24. Kubernetes Production: Use the Operator and Control Storage/Placement

An **illustrative** `RabbitmqCluster` custom resource:

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: RabbitmqCluster
metadata:
  name: orders-rmq
spec:
  replicas: 3
  resources:
    requests:
      cpu: "4"
      memory: "4Gi"
    limits:
      cpu: "6"
      memory: "8Gi"
  persistence:
    storage: "100Gi"
```

This is **not a complete production manifest**. It omits StorageClass, scheduling, topology spread, TLS, secrets, NetworkPolicy, monitoring, PodDisruptionBudget, retention, backups, and organizational policies. The CRD structure must be verified against the **actual installed Operator version**.

### Kubernetes Checklist

- Stable stateful pod identity; DNS/peer discovery working.
- Each replica has its own PVC and a StorageClass providing suitable latency/durability.
- Spread across AZs, node pools, and anti-affinity per the failure model.
- PodDisruptionBudget and upgrade strategy preserve quorum.
- Resource requests/limits have sufficient headroom; monitor OOMKilled and scheduler evictions.
- RBAC/Secrets/NetworkPolicy restrict permissions and connectivity.
- Operator manages cookies/certs/configs in a tested way; avoid hand-editing operator-owned resources.
- Service endpoints for applications are clear; readiness/probes do not cause startup deadlocks.
- Metrics scraped from **every pod** with alerts for missing targets.
- Backup/DR do not rely on Kubernetes rescheduling pods.
- PVC reclaim/retention policy reviewed; never delete a CR/PVC without a recovery plan.

### A Common Incident

After a pod is rescheduled, the PVC is recreated empty and the node rejoins as a blank member instead of recovering old data. If quorum is at 2/3, the operator may try to resynchronize large logs; if another node restarts simultaneously, majority can be lost. Always verify storage/identity/placement **before** attempting chaos restarts.

## 25. VM or Bare Metal: The Operating System Is Part of the System

VM operations teams must handle what Kubernetes/managed services may abstract away:

| Layer | What Must Be Done |
| --- | --- |
| OS/kernel | Patch management, time sync, non-root service user |
| Systemd | Controlled restart policy, `LimitNOFILE`, log rotation |
| Storage | Dedicated persistent filesystem/mount, fsync, SMART/IOPS |
| Networking | Stable DNS, static addresses or node names, firewall |
| Erlang/OTP | RabbitMQ-compatible version, distribution cookie |
| RabbitMQ | `rabbitmq.conf`, enabled plugins, cluster formation |
| Monitoring | Exporter, logs, metrics, health, alerts |
| Deployment | IaC/Ansible/Terraform, canary/staged rollout |
| Security | OS access, certificates/secret rotation, backup ACLs |
| DR | Recovery runbook, replacement host, node identity restore |

Avoid colocating RabbitMQ with databases or storage-intensive services whenever possible; they compete for disk latency and RAM cache. Budget separately for peak, failover, and node rebuilds.

## 26. Repeatable Deployment Order

```mermaid
flowchart TD
    REQ[Requirements: SLO/RPO/RTO/load] --> DESIGN[Architecture/queue types/failure domains]
    DESIGN --> INFRA[CPU/RAM/disk/network/DNS/TLS/secrets]
    INFRA --> BROKER[Pin versions + deploy RabbitMQ nodes]
    BROKER --> CLUSTER[Form cluster; verify members and quorum]
    CLUSTER --> TOPO[Apply reviewed definitions/policies]
    TOPO --> APP[Deploy Spring publishers/consumers]
    APP --> OBS[Metrics, alerts, logs, synthetic checks]
    OBS --> TEST[Load + fault + reconciliation tests]
    TEST --> GATE{Go-live gate passed?}
    GATE -->|No| FIX[Fix gap, retest] --> TEST
    GATE -->|Yes| PROD[Progressive traffic cutover]
```

A deployment runbook must state **who executes it**, **what access is required**, **evidence after each step**, **appropriate rollback actions**, and **stop conditions on failure**.

### Phase 1 — Design Review

- Approve SLOs and data-loss/duplicate model.
- Choose 1/3/5 nodes, quorum replica counts, and queue types.
- Size capacity for peak, backlog, retention, and site-loss.
- Prepare network diagram, DNS, TLS/secret provisioning.
- Review topology/permissions, version compatibility, DR contract.
- Define on-call rotation and log/metrics retention.

### Phase 2 — Provision Infrastructure and Secrets

- Allocate dedicated node disks/PVCs, anti-affinity/AZ spread.
- Issue CA/certs, app users, and Erlang cookie from secret manager.
- Pin RabbitMQ/Erlang/operator versions.
- Configure ports/firewall, cluster formation, resource limits.
- Verify OS/container effective file descriptor limits.
- Never expose Management/distribution ports to the Internet.

### Phase 3 — Start Up and Verify Cluster

```bash
# Read-only diagnostics on an authorized node/identity.
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics -q status
rabbitmq-diagnostics -q listeners
rabbitmq-diagnostics -q alarms
rabbitmqctl cluster_status
```

CLI commands use the cookie/Erlang distribution; if CLI fails, do not assume AMQP clients are failing. For quorum queues, verify membership/leaders **after topology is created**.

### Phase 4 — Apply Topology and Applications

- Import definitions/provision queues/exchanges/bindings/policies.
- Validate queue types/durability and binding routing.
- Validate user permissions/AMQPS from a test client.
- Deploy producers with confirms/returns/outbox.
- Deploy consumers with ACK-after-commit, retry/DLQ/idempotency.
- Run a message round-trip test and reconcile business IDs.

### Phase 5 — Measure, Rehearse, and Cut Over

- Benchmark full peak, burst, and backlog drain.
- Test single-node loss, reconnect, quorum leader election.
- Test DB outage, consumer kill, retry/DLQ, publisher timeout.
- Verify metrics/alerts, on-call readiness, and runbooks.
- Execute progressive traffic cutover with rollback and reconciliation.

## 27. Upgrading RabbitMQ Is Not Rebuilding a Lab Image

In a lab, you might just `docker pull` and rerun. In production, RabbitMQ/Erlang upgrades affect:

- Compatibility matrix of RabbitMQ/Erlang/clients/plugins/operator.
- Mixed-version cluster capability during rolling upgrades under **specific support rules**.
- Queue/metadata migrations and feature flags.
- Quorum queue leader changes, reconnects, and confirm timeouts.
- Cluster partition handling and startup sequence.
- Downgrade/rollback limitations once data is migrated.
- TLS/plugin/config changes and removed settings.
- Changed defaults (e.g., queue durability/limits/probe behavior across releases).

### Minimum Upgrade Procedure

1. Select a **supported and compatible** target version.
2. Read official release notes/breaking changes and test with production configuration on staging.
3. Back up definitions and prepare the DR/rollback decision tree.
4. Verify all quorum queues have full redundancy and the node being stopped is not quorum-critical.
5. Shed load if needed; monitor publisher confirms/ACKs and app reconnections.
6. Upgrade one node at a time in supported order, waiting for cluster/quorum stabilization between steps.
7. Check feature flags/version support per release documentation.
8. Verify queue leaders/replicas, resource alarms, endpoints, metrics, and business SLOs.
9. If it fails, follow a **valid recovery plan** for that version; never assume data can be arbitrarily downgraded.
10. Record changelog and post-upgrade results.

**Never upgrade multiple nodes simultaneously** when a queue only has 2/3 members online, as that can cause loss of majority.

## 28. Backup and DR: Definitions Are Not the Message Store

RabbitMQ has **two critical data groups**:

| Type | Includes | How to Protect |
| --- | --- | --- |
| **Definitions** | Users, vhosts, exchanges, queues, bindings, policies, runtime parameters | Export JSON, sanitize/protect secrets, versioned provisioning |
| **Message store** | Messages in classic/quorum/stream storage | In-cluster queue replication, storage/DR strategy, and restore drills |

RabbitMQ docs warn **against arbitrarily copying the message store of a running node**; backups may be inconsistent. Backing up disk state requires following supported quiesce/stop procedures and node-identity requirements; for quorum queues/streams, restoring raw data also imposes node-name and cluster-membership constraints.

### Backing Up Definitions

```bash
# Write file to a separate, access-controlled backup location.
rabbitmqctl export_definitions /secure/backup/orders-definitions.json
```

**This file may contain password hashes** and must be handled as sensitive data. It can help rebuild topology, **but it does not restore unprocessed messages** if you only have the JSON definitions.

### DR Must Be Defined Independently of HA

- **Intra-cluster HA:** retains majority when one node fails across failure domains.
- **Backup/restore:** creates and restores protected data copies per procedure.
- **Cross-region/site DR:** another cluster or appropriate replication/migration strategy.
- **Application data safety:** transactional outbox, event ledger, idempotency, replays.

A three-node cluster in one region can survive a VM failure, **but not necessarily** a whole-region outage. If RPO/RTO requires surviving a site-level outage, you need a separate DR architecture and measured drills.

## 29. Load Testing and Fault Injection: Proof Before Go-Live

| Test | How to Execute in **Lab/Staging** | What to Prove |
| --- | --- | --- |
| Peak publish | Generate traffic at target size/distribution | Confirm latency/throughput within SLO |
| Backlog burst | Pause consumers for a bounded window | Disk headroom, alarms, drain time |
| Large message | Send p99 payloads, verify guards | No broker OOM, proper message limits |
| Consumer crash before ACK | Kill listener after delivery | Redelivery and idempotent business effect |
| Consumer crash after DB commit before ACK | Hook/barrier test | No double-charge |
| Publisher confirm timeout | Break network mid-publish | Outbox + `IN_DOUBT`/retry same event ID |
| Unroutable publish | Test bad binding with mandatory | Returned message received and alerted |
| Quorum leader failure | Stop one node | Leader failover and majority availability |
| Loss of two replicas | Stop on test cluster | Data protected; no commits without majority |
| Disk alarm | Constrain lab resources safely | Alert/flow control, no data loss via purge |
| Memory pressure | Load per budget | Correct alarm and backpressure |
| Network partition | Isolate one node in lab | Recovery/quorum semantics, no blind resets |
| Credential rotation | Rotate app secret/cert | Reconnect, zero/controlled downtime |
| Operator reschedule | Move pod, keep PVC | Identity and data preserved |
| Upgrade/rollback | Test supported path | Cluster/quorum/clients recovered |
| DR restore | Stand up recovery cluster | Real RTO/RPO and event reconciliation |

**Do not run chaos tests on production or shared clusters** just because a checklist asks for them. Every destructive test must be authorized with a defined fault scope and recovery plan.

### Key Test Criteria

Do not just count remaining queue messages. Track **producer event IDs**, confirm results, consumer committed IDs, duplicate IDs, retry/DLQ, and business latency. When a confirm times out, the message may have been written by the broker; the correct initial status is **unknown/in-doubt**, not definitely lost.

## 30. Monitoring Is Not Just a Health Endpoint

```mermaid
flowchart TB
    L[AMQP TCP port open] --> N[Node runtime reachable]
    N --> CL[Cluster membership]
    CL --> QQ[Queue quorum / replicas healthy]
    QQ --> P[Publisher confirm + routing]
    P --> C[Consumer ACK after business commit]
    C --> SLO[End-to-end SLO met]
```

The diagram shows **evidence layers to observe**, not an absolute logical implication. A TCP port can be open while a queue lacks quorum; the Management API can fail while AMQP keeps running; the business database can fail even when the broker is completely healthy.

### Minimal Health Checks

```bash
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics -q check_running
rabbitmq-diagnostics -q check_local_alarms
rabbitmqctl cluster_status

# For an important provisioned quorum queue:
rabbitmq-queues quorum_status -p orders orders.created.q
```

Deep checks like `check_if_node_is_quorum_critical` serve maintenance-safety evaluation, **not liveness probes that restart nodes**.

Add a **synthetic end-to-end test** using a dedicated queue: publish a unique event, receive confirm, consume, commit test state, ACK, and measure latency. Never inject probe side effects into business queues containing real orders.

## 31. Runbook: Broker Is Running, but Publishing Is Slow

Scenario: Java publishers receive many confirm timeouts while RabbitMQ Management UI still opens.

### Step 1 — Isolate the Failure Layer

- Do TCP/TLS/AMQP logins pass?
- Does the target quorum queue have an online leader and majority?
- Does the node have a memory/disk alarm or flow control?
- Are destination exchanges/bindings correct, or are there mandatory returns?
- Are publisher confirm futures/callbacks backed up in an application thread pool?
- Was there a recent deployment, cert change, or network policy change?

### Step 2 — Inspect Evidence

```bash
rabbitmq-diagnostics -q alarms
rabbitmqctl cluster_status
rabbitmq-queues quorum_status -p orders orders.created.q
```

Compare publish/confirm p99 metrics, disk I/O, network, and node memory. If quorum is lost, **do not restart the remaining nodes holding majority**. Under disk pressure, do not purge queues containing unreconciled events.

### Step 3 — Recover

Restore network/queue members, add disk capacity, or throttle load per diagnosis. Keep `IN_DOUBT` attempts in the producer outbox, retry with the same event ID, and keep consumers idempotent. Only conclude recovery when the business ledger and SLO recover.

## 32. Runbook: Consumers Cannot Keep Up and DLQ Is Growing

Scenario: `orders.created.q` ready count rises, consumers=12, yet ACK rate does not increase.

### Check

1. `messages_ready`, `messages_unacknowledged`, and consumer capacity.
2. Actual prefetch/concurrency (not just YAML) and active consumer status.
3. Business processing p95/p99, DB pool wait, downstream HTTP errors.
4. Redelivery/requeue/DLQ rates; schema errors.
5. Node/quorum leader, disk/memory alarms.
6. Data in retry queues, DLQ, and business ledger.

### Actions

- If the app is not subscribed: fix deployment/permissions/topology.
- If the DB is bottlenecked: optimize DB, cap concurrency, apply backpressure rather than infinitely scaling workers.
- If permanent errors: bounded retry + DLQ, fix schema before replay.
- If headroom exists: step up consumers/prefetch incrementally and re-measure.
- Reconcile unique business event IDs, not just falling ready counts.

### What to Strictly Avoid

- Switching to `autoAck=true` to make queue depth drop quickly.
- Swallowing exceptions in the listener and returning success.
- Purging the DLQ to turn dashboards green.
- Infinitely requeuing poison messages.
- Simultaneously restarting broker nodes holding quorum.

## 33. Go-Live Checklist: Nothing Skipped

An example checklist items can be checked off once the team has **concrete evidence**:

### A. Architecture and Data

- [ ] SLO/RPO/RTO, failure model, and owners approved.
- [ ] Queue types, replicas/placement, and event schema/TTL/retry/DLQ documented.
- [ ] Every critical queue has leader/majority and data safety tested on single-node loss.
- [ ] Strategy in place to prevent duplicate business effects.
- [ ] Estimates documented for storage/backlog/retention/peak and failover headroom.

### B. Infrastructure and Security

- [ ] RabbitMQ/Erlang/operator/client versions pinned and compatibility verified.
- [ ] Each node has its own durable data directory/PVC, tested across restarts/reschedules.
- [ ] CPU/RAM/disk/network/file descriptors sized and monitored.
- [ ] Erlang cookie securely provisioned and identical across the cluster.
- [ ] AMQPS/TLS certificates/CA/hostname verification working.
- [ ] `guest` unused; service identities follow least privilege.
- [ ] Management/metrics/distribution ports network-restricted.
- [ ] Secret rotation and certificate expiry alerts prepared.

### C. Reliability and Applications

- [ ] Producer uses publisher confirms, mandatory returns, and handles `IN_DOUBT`.
- [ ] Outbox or equivalent handles transaction/publish gap.
- [ ] Consumer ACKs properly after business commit.
- [ ] Idempotency key/unique constraint tested under redelivery.
- [ ] Retries bounded, DLQ properly routed, with processing runbook.
- [ ] Topology as code; production apps do not auto-create out-of-scope resources.
- [ ] Consumer concurrency/prefetch benchmarked against downstream capacity.

### D. Operations

- [ ] Prometheus scrapes all nodes; Grafana dashboards cover queue/cluster/app layers.
- [ ] Alerts have owners, thresholds/`for` durations, and runbooks.
- [ ] Protected definitions backups and DR/restore drills in place.
- [ ] Load/chaos tests executed in representative staging.
- [ ] Rolling upgrade/rollback plan based on supported compatibility.
- [ ] On-call/escalation and incident communication plan established.
- [ ] Traffic cutover/canary/rollback plan with event reconciliation.
- [ ] Team verified application business SLOs after failover.

**A checkmark ✓ only counts when backed by evidence**: dashboard link, test run ID, secret-redacted command output, change request, and approver.

## 34. Sample Deployment Acceptance Table

| Criterion | Required Evidence | Owner | PASS When |
| --- | --- | --- | --- |
| End-to-end TLS | Hostname + CA + cert expiry connection test | Security/Platform | Client does not bypass verification |
| Persistent storage | Pod restart + PVC state | Platform | Data/identity preserved |
| Quorum HA | Kill follower/leader test | Platform | SLO met within fault model |
| Publisher reliability | Confirm/return/in-doubt test | App team | Never marked succeeded prematurely |
| Consumer idempotency | Kill after DB COMMIT before ACK | App team | Single business effect |
| Topology | Export/inspect queue type/bindings/policies | App + Platform | Matches contract |
| Limits | Load/burst/backlog test | SRE | No OOM, alarms/headroom present |
| Monitoring | Node loss, no-consumers, DLQ scenarios | SRE/On-call | Accurate alerts, usable runbooks |
| DR | Restore drill and measured timing | Platform/DBA | RTO/RPO met |
| Cutover | Event ledger reconciliation | Product/App team | No unexplained logical IDs |

Do not mark "DR PASS" solely on a definitions JSON export. Until messages/business state have been verified, data recovery has not been tested.

## 35. Lab Exercise: Moving a Lab RabbitMQ to Production-Like Staging

**Context:** the team has a single-container RabbitMQ and a Spring Boot publisher/consumer using queue `orders.created.q`. The goal is not to build "real production" on a laptop, but to produce the architecture, configuration, test plan, and evidence for staging with a realistic failure model.

### Part A — Lab Inventory

1. Record container image, RabbitMQ/Erlang version, and node name.
2. Record existing queues/exchanges/bindings; identify queue types and durable flags.
3. Document message path and ACK semantics.
4. Identify current application credentials, ports, and TLS setup.
5. Inspect current volume/data directory.
6. Describe what is lost when the container is deleted and recreated.

### Part B — Production Target Design

1. Set a processing SLO of 99.9% of events under a concrete deadline.
2. Choose three nodes across three failure domains, with three-replica quorum queues if business requires it.
3. Estimate peak, payload bytes, and backlog for a 30-minute consumer outage.
4. Design storage, cookie, TLS, NetworkPolicy/firewall, and account permissions.
5. Write the topology/policy contract and DLQ retention.
6. Choose VM or Operator; record versions and owners.

### Part C — Reliability Code

1. Spring publisher uses correlated confirms and mandatory returns.
2. Producer stores event ID/outbox before publishing.
3. Spring consumer ACKs after transaction commit and enforces idempotency.
4. Bounded retries and DLQ; test bad schema and DB outage.
5. Measure business latency and outcome metrics.
6. Eliminate default `guest` or hardcoded credentials.

### Part D — Fault Injection on Staging

1. Stop one node; verify cluster/quorum online status.
2. Stop consumer, send a small burst, measure backlog and disk headroom.
3. Kill consumer after business COMMIT before ACK; verify deduplication.
4. Disconnect producer around confirm; handle `IN_DOUBT`.
5. Trigger an unroutable publish on a test exchange; measure mandatory return.
6. Test node restart/reschedule preserving volume.
7. Test app secret rotation/certificate replacement per runbook.
8. Run a separate restore drill with definitions and data strategy.

### Part E — Summary

- Capture cluster/quorum health, publisher confirms/returns, and queue state.
- Save business latency histogram and drain time.
- Prove zero double business effects across duplicate cases.
- Document root causes for any failed tests and corrective actions.
- Create a go-live gate with owners/runbooks and outstanding risks.
- Only admit live traffic once failure scenarios pass within SLO.

### Passing Criteria

The exercise is complete when the team proves the **production-like environment exhibits operational behavior distinct from the lab**: clear secrets/resources/data protection, verified failover/quorum, reliable producer/consumer, and tested monitoring and recovery—not just a Management UI screenshot.

## 36. Self-Check Questions

1. Why does a working Docker container not equal production-ready?
2. How does an RPO target differ from an RTO target?
3. Do three broker nodes guarantee every queue is replicated three times?
4. How does a durable classic queue differ from a quorum queue in node-failure tolerance?
5. What majority does a three-replica quorum queue require?
6. When a quorum queue has 2/3 members online, why must you be careful before a rolling restart?
7. Why does each RabbitMQ node need its own data directory?
8. Why can `emptyDir` make quorum recovery expensive or dangerous?
9. What resources require sizing besides CPU and RAM?
10. Is the lab default disk free threshold suitable for production?
11. Why can setting the memory high watermark too high degrade performance?
12. How does the file descriptor limit relate to connections/channels/queues?
13. Which ports should only be open to RabbitMQ peers?
14. Does AMQPS TLS automatically encrypt inter-node Erlang distribution?
15. Does the Erlang cookie relate to the Spring Boot username/password?
16. Why should remote login never be opened for `guest`?
17. Does a vhost physically isolate CPU/disk between tenants?
18. When an app lacks `configure` permissions yet Spring auto-declares a queue, what can happen?
19. Does `queue durable=true` automatically create multiple replicas?
20. Why can't you change `x-queue-type` on an existing queue via code?
21. Do exported definitions contain message payloads?
22. Is backing up the raw message store of a running node safe?
23. What gap does a transactional outbox close, and why is idempotency still needed?
24. Does a publisher confirm timeout mean the message definitely did not reach the broker?
25. What do mandatory returns detect that confirm ACK alone does not?
26. How does Spring `AcknowledgeMode.AUTO` differ from AMQP `autoAck=true`?
27. Why does `queue ready=0` not guarantee business events were committed?
28. When the DLQ grows, why should you not purge it to clear alerts?
29. Why is checking only the AMQP TCP port insufficient to assess quorum?
30. Should operator probes require all queues healthy for a pod to be Ready?
31. Which steps in rolling upgrades protect quorum?
32. Why is site-level DR different from single-cluster HA?
33. What metrics besides messages/s should a load test include?
34. After losing a node, why must producer events and consumer commits be reconciled?
35. Which artifacts constitute responsible go-live evidence?

## 37. Key Takeaways

**Production RabbitMQ is not a lab with three extra containers.** Real environments must start from **SLO/RPO/RTO and the failure model**, then design proper queue types, quorum replica placement, durable storage, resources, networking, TLS, secrets, permissions, and topology governance. **Cluster membership, quorum queue replication, backup/restore, and DR are four distinct concepts.**

To protect messages, **producers** need confirms/returns and an outbox for publish gaps; **consumers** need ACK after business commit, bounded retry/DLQ, and idempotency. Both still must handle reconnects, timeouts, and duplicates. Never treat a `convertAndSend` return, an open AMQP TCP port, or a three-node `cluster_status` as proof that business transactions completed.

To go live safely, you need **metrics + alerts + runbooks + load/fault tests + restore drills**. Default settings are only starting points; sizing and policies must be measured on real workloads and versions. When an incident happens, **protect data/quorum first**—do not purge queues, delete PVCs, reset nodes, or restart everything concurrently just to turn a dashboard green. Close out by **reconciling logical event IDs and business SLOs**, not just seeing the broker come back up.

## Official References

- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist)
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues)
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ — Authentication and Authorization](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl)
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking)
- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure)
- [RabbitMQ — Configurable Limits](https://www.rabbitmq.com/docs/limits)
- [RabbitMQ — Schema Definition Export and Import](https://www.rabbitmq.com/docs/definitions)
- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — RabbitMQ Cluster Kubernetes Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator)
- [RabbitMQ — Upgrading](https://www.rabbitmq.com/docs/upgrade)
- [Spring Boot — AMQP (RabbitMQ)](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
