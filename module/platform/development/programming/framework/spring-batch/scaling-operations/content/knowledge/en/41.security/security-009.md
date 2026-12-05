# Network Policies Between Components in Spring Batch Scaling Operations

A Spring Batch cluster processes tens of millions of records using **remote partitioning**: the manager dispatches requests via RabbitMQ, multiple workers pick up partitions, read/write PostgreSQL, and update `JobRepository`. When scaling workers from 4 to 24 Pods, each Pod adds connections to the broker, database, DNS, and monitoring endpoints. If Kubernetes internal networking allows every Pod to talk to every Pod by default, a compromised workload in another namespace could attempt to reach the broker or database despite having no business reason to do so. Conversely, if a `default-deny` configuration omits a legitimate path, jobs can stall in `STARTED`, the manager misses replies, workers fail to connect to `JobRepository`, or restarts break.

The lesson **"Network Policies Between Components"** belongs to the **Security** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. Its goal is to design, deploy, and test **least-privilege network segmentation** for the manager, workers, message broker, JobRepository/business databases, and monitoring when using **multi-threaded steps, parallel steps, local/remote partitioning, and remote chunking**. It emphasizes both **connection security and business correctness**: blocking unnecessary access without losing data, breaking checkpoints, breaking retry/restart, or falsely reporting `COMPLETED`.

Examples use **Kubernetes `networking.k8s.io/v1 NetworkPolicy`**, RabbitMQ over **AMQPS TCP/5671**, PostgreSQL TCP/5432, Spring Batch 5.2.x, and Prometheus. All hostnames, labels, namespaces, and ports represent an **illustrative topology**; verify actual cluster settings before deploying. The YAML manifests below are **templates for learning and adaptation**, not copy-paste production policies.

## 1. Scope of NetworkPolicy

Standard Kubernetes `NetworkPolicy` is a resource describing **allowed Layer 4 connections** to/from Pods by:

- `podSelector`: selects Pods within the policy's namespace to which the policy applies.
- `policyTypes`: selects `Ingress`, `Egress`, or both directions.
- `ingress[].from` and `ports`: which sources/ports may reach the selected Pods.
- `egress[].to` and `ports`: which destinations/ports the selected Pods may initiate connections toward.
- `namespaceSelector`, `podSelector`, and `ipBlock`: selects peers by namespace, Pod labels, or CIDR.

Standard NetworkPolicy **does not** replace **authentication, authorization, TLS/mTLS, rate limiting, node-level firewalls, RBAC, or HTTP path controls**. It has no awareness of `JobExecutionId`, RabbitMQ queues/vhosts, permissions on `BATCH_*` tables, or business operation keys.

**Mandatory prerequisite:** the CNI/network plugin must **enforce Kubernetes NetworkPolicy**. The API server may accept YAML resources yet apply **zero traffic filtering** if the environment lacks network-policy enforcement. Verify the active plugin and test both **allowed and denied flows** on the cluster.

## 2. Trust Boundary Diagram for Distributed Spring Batch

```mermaid
flowchart LR
    subgraph Batch["Namespace batch-system"]
        M["Manager Pod"]
        W1["Worker Pod A"]
        W2["Worker Pod B"]
    end
    subgraph Msg["Namespace messaging"]
        Q[("RabbitMQ / AMQPS 5671")]
    end
    subgraph Data["Namespace data"]
        D[("PostgreSQL / 5432")]
    end
    subgraph Obs["Namespace observability"]
        P["Prometheus"]
    end
    subgraph Infra["Namespace kube-system"]
        DNS["CoreDNS / UDP+TCP 53"]
    end
    M -->|"Request publish / reply consume"| Q
    W1 -->|"Request consume / reply publish"| Q
    W2 -->|"Request consume / reply publish"| Q
    M -->|"JobRepository + business reads"| D
    W1 -->|"StepExecution / business writes"| D
    W2 -->|"StepExecution / business writes"| D
    M --> DNS
    W1 --> DNS
    W2 --> DNS
    P -->|"Metrics scrape"| M
    P -->|"Metrics scrape"| W1
    P -->|"Metrics scrape"| W2
```

Each arrow depicts **an application flow needed in this remote partitioning example**, not a claim that every Spring Batch topology has identical traffic.

Specifically:

- **Remote partitioning:** workers typically need access to the **shared JobRepository** to handle `StepExecution`, plus the worker step's business database/resources.
- **Remote chunking:** manager reads and sends `ChunkRequest`; workers process/write and send `ChunkResponse`. Workers may **not need a JobRepository connection** in specific setups. Open DB access for workers only if they actually use it.
- **Multi-threaded steps, parallel steps, and local partitioning within one JVM:** threads/flows **create no new internal network hops merely by running concurrently**; NetworkPolicy still governs Pod-to-DB, broker, and external API connections.

## 3. Build a Connection Matrix Before Writing YAML

| Source | Destination | Example Protocol/Port | Why Needed | If Blocked |
| --- | --- | --- | --- | --- |
| Manager | RabbitMQ | TCP/5671 | Publish requests, consume replies via AMQPS | Dispatch/reply fails |
| Worker | RabbitMQ | TCP/5671 | Consume requests, publish replies | Workers receive no work / cannot reply |
| Manager | PostgreSQL | TCP/5432 | JobRepository, job state, reader per topology | Launch/checkpoint/restart fails |
| Worker | PostgreSQL | TCP/5432 | Shared StepExecution and business writer | Commit/checkpoint fails |
| Manager/Worker | CoreDNS | UDP/53, TCP/53 | Resolve Service/broker/DB names | `UnknownHostException`, connect fails |
| Prometheus | Manager/Worker | TCP/8081 (illustrative) | Scrape dedicated, secured metrics port | Lost monitoring or no-data alerts |
| Prometheus | RabbitMQ metrics | TCP/15692 (if enabled) | Monitor ready/unacked/retries | Lost broker metrics |
| Manager/Worker | External API | TCP/443 and controlled target | Processor enrichment/callbacks if needed | Retry/backoff/HTTP failures |
| RabbitMQ node | RabbitMQ peers | Topology-dependent: Erlang clustering, discovery | When running a RabbitMQ cluster | Cluster loses quorum/replication |
| PostgreSQL node | DB peers/backup/monitoring | HA/backup-dependent | Replication, failover, backups | HA/recovery may break |

**Distinguish client-server traffic from peer-to-peer traffic.** RabbitMQ manager/workers use **outbound TCP connections to the broker**, without requiring the broker to initiate new TCP connections into worker Pods. With this pattern, **return traffic on allowed connections is handled by the CNI under NetworkPolicy semantics**; never open all inbound ports on workers just to receive AMQP ACKs/replies over an already-established client connection.

## 4. Choosing Topology and Isolation Levels

The illustrative setup uses four namespaces (plus `kube-system`):

```text
batch-system    -> manager, worker
messaging       -> RabbitMQ
data            -> PostgreSQL
observability   -> Prometheus
kube-system     -> CoreDNS (shared infrastructure)
```

Pod label conventions:

```yaml
# Describes labels required on Pod templates only, not a full Pod manifest.
batch-system:
  manager: {app: batch-manager}
  worker: {app: batch-worker}
messaging:
  broker: {app: batch-rabbitmq}
data:
  database: {app: batch-postgres}
observability:
  collector: {app: prometheus}
```

Use the automatic namespace label `kubernetes.io/metadata.name` when supported by your Kubernetes version, and verify:

```bash
kubectl get namespace batch-system messaging data observability \
  --show-labels
kubectl -n batch-system get pods --show-labels
kubectl -n messaging get pods --show-labels
kubectl -n data get pods --show-labels
```

**Labels are a network peer-selection mechanism, not cryptographic identity proof.** Permissions to create/edit Pod labels and namespaces must be locked down via RBAC/admission control. If an actor can create a Pod self-labeled `app: batch-manager` inside an allowed namespace, it will match the policy even if it is not the real manager.

## 5. Kubernetes Principles Frequently Misunderstood

1. A Pod **not selected by any NetworkPolicy in a given direction** remains **unisolated in that direction** under NetworkPolicy semantics; there is no built-in default deny.
2. `Ingress` and `Egress` are **two independent directions**. A connection Pod A → Pod B must be allowed by A's egress **and** B's ingress **when** both sides are isolated.
3. Multiple NetworkPolicies selecting the same Pod are **combined as an OR/union of allow rules**; there is no deny rule taking higher precedence over an allow in another policy.
4. `podSelector: {}` selects **every Pod** in the policy's namespace, not cluster-wide.
5. `policyTypes: [Ingress, Egress]` with no `ingress/egress` rules means **zero new application connections permitted** in either controlled direction, aside from platform/CNI exceptions.
6. `namespaceSelector` + `podSelector` **within the same peer item** form an **AND**; across two separate items they form an **OR**.
7. Traffic to/from the **host node running the Pod** has Kubernetes-specific exceptions; `hostNetwork`, CNI host endpoints, and SNAT can make isolation behave differently from pure Pod-to-Pod traffic.

**Never advertise NetworkPolicy as an absolute firewall against all node/host traffic, ICMP, hostNetwork, or CNI bypasses.** Test against your specific network plugin and cloud provider.

## 6. Default Deny: Starting with Both Ingress and Egress

The manifest below applies to **every Pod in namespace `batch-system`**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: batch-default-deny
  namespace: batch-system
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

This resource **isolates ingress/egress via NetworkPolicy**, yet **opens zero required connections**. Applying it to a running batch namespace without allow rules first will block broker/DB/DNS connections, failing active JobExecutions and triggering retry storms.

Follow a phased rollout:

1. Build the connection inventory and **prepare allow policies** first.
2. Test in an isolated/staging namespace, including **negative tests**.
3. Enable default deny for production workloads only after functional, monitoring, and recovery flows are verified.
4. Watch `Connection refused` vs. timeouts, DNS lookups, TLS handshakes, broker/DB reconnects, and JobRepository progress.

`default-deny` is not a "final override policy": another allow-all policy can **reopen** all selected traffic because NetworkPolicies are **additive**. Audit **all NetworkPolicies selecting the same Pod**.

## 7. NetworkPolicy Does Not Do the Same Job as RBAC or TLS

| Layer | Tool | Boundary of Responsibility |
| --- | --- | --- |
| Kubernetes API authorization | RBAC, service accounts, admission | Who can create/edit Pods, Secrets, NetworkPolicies |
| Network L3/L4 | NetworkPolicy/CNI | Which Pods can establish TCP/UDP connections |
| Transport confidentiality | TLS/mTLS | Prevents eavesdropping/tampering in transit |
| Broker/database identity | RabbitMQ credentials/vhosts, PostgreSQL roles | Which resources a principal may read/write |
| Application authorization | Job launch/stop/restart APIs, service auth | Who may act on a `JobExecution` |
| Business correctness | Transactions, idempotency, audit, reconciliation | Whether network faults lose or duplicate work |

**Allowing the manager TCP/5671 to RabbitMQ in NetworkPolicy does not mean the manager can `consume` every queue.** The broker still needs separate users/vhosts/permissions. Similarly, TCP/5432 to PostgreSQL does not mean a DB role may `SELECT` every table or edit `BATCH_JOB_EXECUTION` arbitrarily.

## 8. CNI and Environment Checks Before Designing

Having the Kubernetes `NetworkPolicy` API available **does not guarantee** policies are enforced. Check:

- Does the active CNI support both ingress **and** egress policies?
- At which point relative to DNAT/SNAT is Pod-to-Pod/Pod-to-Service traffic evaluated?
- Does traffic pass through Service Mesh sidecars, eBPF, node-local DNS, or hostNetwork?
- Is another namespace/system policy opening or blocking traffic?
- Are any brokers/DBs **outside Kubernetes**, requiring egress CIDRs/hostnames instead of `podSelector`?
- Are there cloud node/ENI/broker LB/managed DB firewall or security group restrictions?

A successful `kubectl apply` only proves the API stored the resource; run **functional connectivity tests in both allowed and denied directions**, alongside CNI flow observability logs if available.

## 9. AMQP Client Ingress and Egress Are Two Separate Checks

Manager/workers open TCP sockets **to** the broker, e.g.:

```text
manager Pod (ephemeral TCP port 43xxx)
  ──── TCP/TLS ────> broker Pod TCP 5671

Worker Pod (ephemeral TCP port 51xxx)
  ──── TCP/TLS ────> broker Pod TCP 5671
```

If `batch-system` enforces default-deny egress, add allow egress from manager/workers → broker. If `messaging` enforces default-deny ingress, add allow ingress on broker ← manager/workers. For permitted connections, return traffic is normally allowed via stateful semantics; **never open all ingress on workers just to receive AMQP replies**, because replies arrive over the client connection already initiated to the broker.

When a topology uses **HTTP callbacks/webhooks from a broker or gateway to workers**, that is a **separate new connection** requiring its own ingress rule with TLS/auth. Never infer from "message replies" that brokers open reverse TCP connections back to workers.

## 10. Allowing the Manager to Reach the Right Broker and JobRepository

In this **remote partitioning example topology**, the manager needs AMQPS to the broker and PostgreSQL hosting JobRepository:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: batch-manager-egress
  namespace: batch-system
spec:
  podSelector:
    matchLabels:
      app: batch-manager
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: messaging
          podSelector:
            matchLabels:
              app: batch-rabbitmq
      ports:
        - protocol: TCP
          port: 5671
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: batch-postgres
      ports:
        - protocol: TCP
          port: 5432
```

In each `to` entry above, `namespaceSelector` and `podSelector` sit inside **the same peer object**, meaning **only Pods carrying that label inside that exact namespace** are matched. `ports` sits alongside `to`, applying to the peers in that rule.

**Never use two separate `to` items** for namespace and pod when your intent is to constrain both: that produces an OR, potentially opening access to **every Pod in the namespace** or **matching-label Pods in the current namespace**.

This policy grants only **egress** from the manager. If the broker or DB enforces ingress isolation, add matching ingress rules in those namespaces. If the manager also needs Kafka, Redis, object storage, Vault, external APIs, or a `JobRepository` on another DB, add **only actually used flows** after review instead of opening TCP/443 everywhere.

## 11. Allowing Workers to Reach the Right Broker and Database

Remote partitioning workers in this example need the AMQPS broker and shared PostgreSQL:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: batch-worker-egress
  namespace: batch-system
spec:
  podSelector:
    matchLabels:
      app: batch-worker
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: messaging
          podSelector:
            matchLabels:
              app: batch-rabbitmq
      ports:
        - protocol: TCP
          port: 5671
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: batch-postgres
      ports:
        - protocol: TCP
          port: 5432
```

Checkpoints for your real topology:

- Do workers **access `JobRepository`**? Remote partitioning usually does; remote chunking may not.
- Is the business database **the same PostgreSQL** as JobRepository? If separate, provision distinct targets and credentials.
- Does `ItemProcessor` call external HTTP/gRPC services? If so, add specific destinations/ports.
- Do workers call metadata services, cloud credential endpoints, or Vault? Account for each identity and egress path.
- Do workers connect to a **manager HTTP API**? Never open it if the protocol is solely broker request/reply.

Opening TCP/5432 grants **network reachability**, not table write permissions. Worker database principals must hold **least privilege**, avoiding owner/superuser roles.

## 12. Keeping DNS Working Under Default-Deny Egress

`default-deny` egress in `batch-system` can block DNS queries to CoreDNS. Symptoms include:

```text
java.net.UnknownHostException: rabbitmq.messaging.svc.cluster.local
org.postgresql.util.PSQLException: The connection attempt failed
Rabbit listener fails to reconnect after Pod restart
```

Example policy for manager and workers:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: batch-dns-egress
  namespace: batch-system
spec:
  podSelector:
    matchExpressions:
      - key: app
        operator: In
        values:
          - batch-manager
          - batch-worker
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

**This rule targets one common CoreDNS deployment pattern**; verify with `kubectl -n kube-system get pods --show-labels`. Clusters running **NodeLocal DNSCache, custom DNS, hostNetwork DNS, DNS-over-TLS/HTTPS, or kube-dns Services with different policy paths** may require different rules or CNI provisions. Never assume every cluster labels DNS `k8s-app=kube-dns` or sends all DNS directly to CoreDNS Pods.

If the CNI evaluates policies on Pod IPs after Service DNAT, selecting CoreDNS Pods works; if the cluster uses different NAT/Service behavior, **test real lookups**. Never replace the DNS rule with `to: [{}] ports: 53` without realizing it permits reaching **any DNS server** on port 53.

### 12.1. Successful DNS Resolution Does Not Prove Broker Access Is Allowed

`nslookup rabbitmq.messaging.svc.cluster.local` tests only name resolution. Once DNS returns an IP, verify **TCP/TLS/AMQP** to the broker, **PostgreSQL startup + TLS + auth** to the database, and the ACK/reply lifecycle. Check:

- Internal Service FQDNs.
- Broker/DB Pods or endpoints after rollouts/scaling.
- DNS retries when endpoints shift after node rescheduling.
- DNS cache TTLs and JVM connection pool reconnect behavior.

## 13. Default-Deny Ingress on the Broker Without Blocking Valid Clients

In namespace `messaging`, isolate **ingress** to prevent arbitrary Pods from opening AMQP connections. This example intentionally **leaves RabbitMQ egress unisolated yet** because broker clustering/peer discovery, DNS, and operators/backups have their own dependencies that must be inventoried first.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: messaging-default-deny-ingress
  namespace: messaging
spec:
  podSelector: {}
  policyTypes:
    - Ingress
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: rabbitmq-amqps-from-batch
  namespace: messaging
spec:
  podSelector:
    matchLabels:
      app: batch-rabbitmq
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: batch-system
          podSelector:
            matchExpressions:
              - key: app
                operator: In
                values:
                  - batch-manager
                  - batch-worker
      ports:
        - protocol: TCP
          port: 5671
```

Notes:

- `metadata.namespace: messaging` determines where the policy lives.
- `spec.podSelector: app=batch-rabbitmq` selects **target Pods**, not the Kubernetes Service.
- `from` restricts **source Pods** by labels, namespace, and port.
- Broker ingress opens for the two roles while **leaving off** management UI and cleartext AMQP TCP/5672.
- Clients must target the **actual TLS endpoint TCP/5671**. If RabbitMQ only listens on plaintext 5672, this policy blocks clients—which is why migration and testing come first.

**Never apply namespace-wide deny ingress to `messaging` when running HA RabbitMQ without first adding Erlang peer clustering and required health/operator/monitoring paths.** `default deny` blocks other Pods inside the same namespace too unless included in allow rules.

## 14. Protecting PostgreSQL Ingress in Namespace `data`

Select DB Pods via `app=batch-postgres`, allowing manager and workers from namespace `batch-system` on TCP/5432:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: data-default-deny-ingress
  namespace: data
spec:
  podSelector: {}
  policyTypes:
    - Ingress
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: postgres-from-batch
  namespace: data
spec:
  podSelector:
    matchLabels:
      app: batch-postgres
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: batch-system
          podSelector:
            matchExpressions:
              - key: app
                operator: In
                values:
                  - batch-manager
                  - batch-worker
      ports:
        - protocol: TCP
          port: 5432
```

**Scope is strictly an illustrative in-cluster database.** Production PostgreSQL may involve operators/Patroni, streaming replication, backups, metrics exporters, PgBouncer, standby nodes, or managed cloud DBs. `data-default-deny-ingress` targets **every Pod in namespace `data`**, causing outages if those paths are omitted. Production rollouts may opt for **per-Pod-group default deny**, or apply namespace-wide default deny only after completing a full connection inventory.

### 14.1. Managed Databases Outside Kubernetes

With AWS RDS, Cloud SQL, Azure Database, or external PostgreSQL, `namespaceSelector`/`podSelector` **cannot select the destination service**. Standard NetworkPolicy uses `ipBlock.cidr` for IPs/CIDRs; many managed endpoints have rotating IPs, NATs, load balancers, and DNS rotation:

- If the provider guarantees **stable CIDRs**, enforce managed CIDR allowlists alongside matching cloud firewalls/security groups.
- If FQDN-based policies are required, use a **CNI/egress gateway extension** with verified DNS/IP update behavior—**never** write `fqdn` inside standard Kubernetes NetworkPolicy.
- Verify whether NetworkPolicy sees **Pod IPs, Service IPs, or external IPs** after DNAT/SNAT; Kubernetes does not standardize every case.
- Never add `0.0.0.0/0` just to make the database connect "to be safe"; that defeats least privilege.

NetworkPolicy, DB firewalls, and authentication must all permit the legitimate connection. One layer configured right while another blocks still breaks the job.

## 15. Allowing Prometheus Scrapes Without Exposing Actuator Cluster-Wide

Suppose manager/worker Spring Boot Actuator uses **management port TCP/8081**, Prometheus lives in `observability`, and its Pod carries `app=prometheus`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: batch-metrics-ingress
  namespace: batch-system
spec:
  podSelector:
    matchExpressions:
      - key: app
        operator: In
        values:
          - batch-manager
          - batch-worker
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: observability
          podSelector:
            matchLabels:
              app: prometheus
      ports:
        - protocol: TCP
          port: 8081
```

This policy opens **all of TCP port 8081** to the selected Prometheus Pods, not solely `/actuator/prometheus`. **Standard NetworkPolicy does not filter HTTP paths.** You must:

- Restrict actual Actuator exposure strictly to needed endpoints (and require auth where appropriate).
- Never expose `/actuator/env`, `/heapdump`, `/configprops`, or `/shutdown` merely because the port is restricted.
- Verify `management.server.port`, scheme (HTTP/HTTPS), actual Pod port, and scrape TLS/auth.
- Ensure Prometheus has **egress** to these Pods if the monitoring namespace also isolates egress.

### 15.1. Allowing Prometheus to Scrape RabbitMQ Metrics Separately

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: rabbitmq-prometheus-ingress
  namespace: messaging
spec:
  podSelector:
    matchLabels:
      app: batch-rabbitmq
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: observability
          podSelector:
            matchLabels:
              app: prometheus
      ports:
        - protocol: TCP
          port: 15692
```

The RabbitMQ Prometheus plugin defaults to port **15692 when HTTP is enabled**, while TLS/custom port configs may differ. Opening the network port does not enable the plugin, authentication, or TLS. If the exporter runs in a separate Pod, select the **actual exporter Pod** rather than the broker Pod.

## 16. If Namespace `observability` Also Blocks Egress

An egress-isolated source must be granted outbound access even if the destination already allows ingress. Example Prometheus egress strictly to manager/worker metrics and broker metrics:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: prometheus-batch-scrape-egress
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app: prometheus
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: batch-system
          podSelector:
            matchExpressions:
              - key: app
                operator: In
                values:
                  - batch-manager
                  - batch-worker
      ports:
        - protocol: TCP
          port: 8081
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: messaging
          podSelector:
            matchLabels:
              app: batch-rabbitmq
      ports:
        - protocol: TCP
          port: 15692
```

This is **not a complete egress policy for Prometheus**. It may also need DNS, Kubernetes API service discovery, Alertmanager, remote-write storage, Thanos, object storage, and alert webhooks. If `observability` enforces default-deny egress, **add all required flows** before turning on deny. A failed metrics scrape must never trick operators into thinking all workers died and force-restarting a `JobExecution`.

## 17. Checking the Difference Between AND and OR in Peer Selectors

These two examples are **not equivalent**:

```yaml
# RIGHT when targeting only app=batch-worker inside namespace batch-system:
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: batch-system
    podSelector:
      matchLabels:
        app: batch-worker
```

```yaml
# DIFFERENT: two independent items (OR), broader than intended:
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: batch-system
  - podSelector:
      matchLabels:
        app: batch-worker
```

**Explanation:** In the second snippet, the standalone `namespaceSelector` allows **every Pod in `batch-system`**, while the standalone `podSelector` selects `app=batch-worker` Pods **in the namespace where the policy lives**. If the policy lives in `messaging`, the second item matches worker-labeled Pods inside `messaging`, not workers in `batch-system`.

Verify with `kubectl describe networkpolicy` and real positive/negative connection tests; valid YAML syntax does not guarantee security semantics match intent.

## 18. Default-Deny Must Account for Unlabeled or Relabeled Pods

During rollouts, a manager Deployment sometimes changes Pod labels between versions:

```yaml
# Old version
metadata:
  labels:
    app: batch-manager

# New version (illustrative drift example)
metadata:
  labels:
    app.kubernetes.io/name: invoice-manager
```

If NetworkPolicy still selects only `app=batch-manager` for egress, the new version **gets zero broker/DB connectivity** under namespace default deny. This is neither a DNS bug nor a RabbitMQ outage. Check:

- `spec.template.metadata.labels` in Deployments and actual running Pod labels.
- Whether Service selectors and NetworkPolicy selectors agree.
- Whether newly launched Job/CronJob Pods carry worker labels.
- Whether canary worker Pods have distinct names/labels yet still match properly.

Choose stable labels with clear ownership, such as `app.kubernetes.io/component=worker` or `app=batch-worker`, managed consistently via manifests/GitOps. **Never tie network privileges to labels tenants can arbitrarily self-assign** without admission/RBAC controls.

## 19. Remote Chunking: Do Manager and Workers Actually Need Direct Communication?

With **Spring Batch Integration remote chunking** over RabbitMQ:

```mermaid
sequenceDiagram
    participant M as Manager Pod
    participant Q as RabbitMQ Broker
    participant W as Worker Pod
    participant DB as Business DB
    M->>Q: Publish ChunkRequest
    Q-->>W: Deliver request over client connection
    W->>DB: Process/commit business chunk
    W->>Q: Publish ChunkResponse
    Q-->>M: Deliver response over client connection
```

Bidirectional **application messages** do not imply bidirectional **network-initiated TCP sockets between manager and workers**. In standard AMQP:

- Manager opens **outbound** TCP/TLS to the broker to publish requests and subscribe to replies.
- Workers open **outbound** TCP/TLS to the broker to consume requests and publish replies.
- Broker accepts **inbound** TCP from both.
- Neither `worker → manager TCP` nor `manager → worker TCP` is required.

If another application uses **direct gRPC/REST callbacks** or HTTP partition handlers, the connectivity matrix changes. Inspect actual **Spring Integration channel adapters/bindings** rather than inferring from `ChunkRequest`/`ChunkResponse` names that workers need open inbound ports.

### 19.1. How Does Blocking the Wrong Broker Path Affect Restarts?

Suppose NetworkPolicy blocks worker → RabbitMQ right after a worker commits a chunk. The worker cannot send `ChunkResponse`, so the manager may time out despite DB output already existing. If an operator treats reply timeout as proof of no commit and re-dispatches, a payment writer lacking idempotency could **double-write**.

Runbooks must inspect **broker request/reply state, manager pending correlations, business outputs, and `JobExecution`** before reassigning work. **A network-policy failure is a transport failure and must never silently become a business integrity failure.**

## 20. Remote Partitioning: Shared JobRepository Is a Critical Network Path

In remote partitioning, workers execute **child `StepExecution`s**, usually loading and updating state via a shared `JobRepository`. Valid flows:

```text
Manager:
  -> RabbitMQ AMQPS: StepExecutionRequest/replies
  -> Shared JobRepository: JobExecution, partition metadata

Worker:
  -> RabbitMQ AMQPS: receive StepExecutionRequest, send result
  -> Shared JobRepository: load/update child StepExecution
  -> Business DB/file/object storage: partition work
```

Blocking worker → JobRepository TCP/5432 mid-chunk causes:

- Workers fail to record metadata checkpoints or step statuses.
- Retries/reconnects spike while the business database may have committed partial work.
- Manager may see `STARTED`/errors and stall without knowing whether workers died.
- Subsequent restarts may replay input that lacked a saved checkpoint.

**Network reachability alone is not enough:** workers still need right DB credentials/permissions and transaction semantics. When multiple datasources exist, separate JobRepository rules from business DB rules; **avoid granting all workers access to every database in namespace `data`** out of convenience.

### 20.1. Remote Partitioning Can Use Repository Polling

A topology may use a reply channel or have the manager poll `JobRepository` to detect child step completion. Without a dedicated reply TCP path, no extra network rule is needed "for replies"; however, manager and workers still need the broker request path if dispatching via middleware.

Tests must verify **dispatch, completion reporting, and dead-worker detection** matching the exact `PartitionHandler`/`StepExecutionRequestHandler` deployed. Never copy policies from one reference diagram across every pattern blindly.

## 21. Multi-Threaded Steps, Parallel Steps, and Local Partitioning

Inside the same JVM/Pod:

- Chunks running on a `ThreadPoolTaskExecutor` in one process **need no TCP connections between threads**.
- Two parallel flows inside the same job JVM **need no separate Service/NetworkPolicy ingress** merely for running concurrently.
- Local partitioning via an executor creates additional `StepExecution`s and threads, not remote worker network identities.

However, concurrency can open **more outbound connections** to DBs/APIs/brokers:

```text
1 Pod × 8 active chunk threads
=> up to 8 (or more) concurrent DB/HTTP operations
=> 1 NetworkPolicy still selects the whole Pod, without distinguishing threads
```

**NetworkPolicy does not cap connection counts, requests per second, or chunk concurrency.** Use connection pools, bounded queues, rate limiting, retry budgets, and observability to prevent saturation. Network allow + TLS + valid credentials still do not stop overloaded workers from causing DB retry storms.

## 22. TLS for RabbitMQ: NetworkPolicy Does Not Encrypt AMQP

Per RabbitMQ networking docs, RabbitMQ supports non-TLS AMQP clients on TCP/5672 and TLS on TCP/5671 (when configured). The sample policies open only **5671**, assuming the broker **listens with TLS**. Verify:

- Manager/workers use a broker hostname matching the **server certificate's SAN**.
- Clients hold the right trust anchor/CA and enable **hostname verification**.
- The broker enforces TLS and blocks or disables plaintext listeners when unneeded.
- Cert renewals/rotations do not disconnect hundreds of workers simultaneously.
- RabbitMQ users/vhosts/permissions are role-scoped, never `guest/guest`.
- Credentials/CAs/client keys never leak into logs, metric labels, `ExecutionContext`, or unprotected message headers.

**Illustrative configuration snippet** (not a complete config for a specific Spring Boot version):

```yaml
# application.yml — add SSL trust/key material via an approved mechanism
spring:
  rabbitmq:
    host: rabbitmq.messaging.svc.cluster.local
    port: 5671
    ssl:
      enabled: true
      validate-server-certificate: true
      verify-hostname: true
    # username/password injected from Secret or workload identity;
    # never embed directly in YAML committed to Git.
```

**Setting `ssl.enabled` neither supplies CAs/client certs automatically nor proves hostname validation works across every Boot/AMQP client version.** Integration-test actual TLS handshakes, truststores/PEMs, SANs, protocol/cipher policies, certificate rotations, and client auth requirements. Never "fix" SSL handshake failures by disabling certificate verification.

## 23. TLS and DB Permissions for JobRepository / Business Databases

Illustrative PostgreSQL JDBC URL:

```text
jdbc:postgresql://pg-primary.data.svc.cluster.local:5432/batchdb?sslmode=verify-full
```

For connections to succeed:

1. PostgreSQL server has TLS enabled with a certificate matching its DNS hostname.
2. JDBC driver trusts the CA and **verify-full** validates SAN/hostname.
3. Pods mount the right root certificate in driver trust/config.
4. `pg_hba.conf`, DB firewall, and roles allow the valid client principal.
5. Manager/worker egress and database ingress NetworkPolicies both allow TCP/5432.
6. Pool/`JobRepository` connections also handle reconnect/restart safely.

**Never store DB usernames/passwords or secret-bearing JDBC URLs in `JobParameters`, `ExecutionContext`, or HTTP diagnostics.** Those values surface in JobRepository, logs, or admin pages; use Kubernetes Secrets/secret managers and secure injection.

### 23.1. Network Segmentation Does Not Replace DB Privilege Segmentation

For instance, the manager may need to create Job/Step metadata while a remote partitioning worker updates child `StepExecution`s. `BATCH_*` table grants must match **actual repository DAO behavior** and transaction contracts rather than guessing workers need only `SELECT`. Each business DB writer should use a least-privilege role scoped to exact tables/procedures, avoiding runtime superuser/DDL privileges.

## 24. ServiceAccounts, RBAC, and Pod Labels Must Be Part of the Threat Model

A Pod needing only broker/DB connectivity typically **needs zero** Kubernetes API permissions. Use role-specific ServiceAccounts and:

- Set `automountServiceAccountToken: false` if the component does not call the API.
- If Kubernetes API access is truly needed, grant minimal RBAC verbs/resources.
- Restrict creating/editing `NetworkPolicy` or modifying critical labels/security contexts to operators/deploy controllers.
- Prevent tenants from arbitrarily creating a Pod in `batch-system` labeled `app=batch-manager` to inherit manager network access.
- Protect Kubernetes Secrets, image pull credentials, workload identities, and admission controls.
- Restrict `kubectl exec` and `pods/ephemeralcontainers` on workloads holding DB/broker access.

Illustrative Pod template fragment:

```yaml
spec:
  template:
    metadata:
      labels:
        app: batch-worker
    spec:
      serviceAccountName: batch-worker
      automountServiceAccountToken: false
      containers:
        - name: worker
          image: example.invalid/batch-worker:REPLACE_ME
```

This is strictly an **illustrative Pod template fragment**, not a complete Deployment manifest; replace the container image with a signed/controlled image from a real registry. `automountServiceAccountToken=false` does not replace Cloud IAM/secret permissions, and must be omitted if the worker is designed to call the Kubernetes API.

## 25. Secret Rotation, CA Rotation, and DNS Endpoint Changes

For multi-hour Spring Batch jobs, the following can change mid-run:

- RabbitMQ client credentials/passwords or TLS CAs.
- PostgreSQL certificates/hostnames.
- Broker cluster leaders, queue mirror/quorum members, or Pod IPs.
- DB primary during failover/replication.
- CNI rules/Service endpoints during scaling or node drains.

NetworkPolicies based on **Pod labels/namespaces** adapt better than hardcoded Pod IPs; however, DNS names and TLS hostname validation must still match current endpoints. Build a runbook:

1. Rotate certificates/credentials with an appropriate overlap window.
2. Verify new connections succeed before revoking old material.
3. Monitor broker reconnects, JDBC pool resets, and job chunk failures.
4. Check `JobRepository`/business DB transaction outcomes on connection drops.
5. Restart/reassign workers only after verifying liveness, ownership/fencing, and idempotency.

**Never put secrets inside queue payloads so "workers can reconnect easily."** Use a dedicated secret delivery mechanism and verify log sanitization.

## 26. External HTTP APIs: Standard NetworkPolicy Does Not Filter FQDNs

A worker `ItemProcessor` may call an external API:

```text
https://partner-api.example.com/v1/enrich
```

Vanilla `NetworkPolicy` has no standard field like:

```yaml
# INVALID for networking.k8s.io/v1 NetworkPolicy:
# egress:
#   - to:
#       - fqdn: partner-api.example.com
```

If the partner supplies **stable IPs/CIDRs**, open TCP/443 to those IPs via `ipBlock`, combined with DNS/TLS and firewalls. If IPs rotate behind a CDN, use:

- A CNI supporting FQDN egress policies with tested DNS/IP refresh behavior/latency; or
- A fixed egress proxy/gateway allowing workers only to the proxy, while the proxy enforces HTTP host/TLS allowlists; or
- Cloud-managed private endpoints/service networks with security group controls.

**Never treat HTTPS/TCP 443 to every IP as least privilege.** When multiple endpoints are required, maintain an approved inventory of destinations and owners, and use an egress gateway to centralize auditing and controls.

### 26.1. SNAT/DNAT and Service IPs Can Make `ipBlock` Rules Unpredictable

Kubernetes documentation notes that `ipBlock` matching can vary depending on **when NAT executes relative to NetworkPolicy evaluation** across CNIs, clouds, and Services. Traffic to a `ClusterIP` Service backed by external IPs does not behave identically everywhere. Never debug by "adding `0.0.0.0/0` and forgetting it":

1. Test direct Pod/endpoint IPs and Service DNS separately.
2. Inspect CNI flow logs, conntrack, or egress gateway paths if available.
3. Verify the actual post-NAT destination and where the CNI enforces rules.
4. Adjust topology, egress gateways, or cloud firewalls rather than dropping all egress restrictions.

## 27. Broker HA and PostgreSQL HA Need Dedicated Policies

The examples treat RabbitMQ and PostgreSQL as **single target Pod groups**, whereas HA deployments require internal paths:

| HA Component | Network Paths Beyond Client Ports | Purpose |
| --- | --- | --- |
| RabbitMQ cluster | Peer discovery `epmd` TCP/4369, Erlang distribution TCP/25672 by default (verify actual) | Broker nodes sync state |
| RabbitMQ operators | Kubernetes API/metrics/health per controller | Reconciliation, lifecycle |
| PostgreSQL replication | Streaming replication, operator health/backup endpoints | Primary/standby replication |
| PgBouncer | Client→proxy and proxy→DB (two separate policies) | Connection pooling |
| Prometheus/alerts | Broker/DB exporters, Alertmanager/remote-write | Monitoring and alerting |
| Backup/restore | Backup agent→DB/object storage | Recovery / RPO-RTO |

A `default-deny-ingress` applied across `messaging`/`data` allowing only manager/workers will **break HA paths**. Inventory traffic from the Helm chart/Operator docs **of your exact deployment**, rather than guessing default ports when container configs vary. Note that RabbitMQ clustering ports differ from AMQP client ports and may use separate TLS.

### 27.1. Isolate Broker/Database Egress as a Separate Phase

Do not blindly block broker/DB egress under "default-deny all" before verifying:

- DNS/peer discovery and any client callbacks.
- Replication, leader election, and quorum traffic.
- Cloud control plane, metadata/object storage, backups, and KMS.
- Health checks, metrics, alerting, and certificate renewals.

After inventorying, add **explicit egress allows for those processes** before enabling deny. Leaving broker/DB egress out of the initial example is a **phased rollout choice**, not a claim that their egress needs no protection.

## 28. Kubernetes NetworkPolicy Selects Pods, Not Services

A `rabbitmq.messaging.svc.cluster.local` Service can back multiple Pod endpoints:

```text
RabbitMQ Service ClusterIP
  -> Pod broker-0 (app=batch-rabbitmq)
  -> Pod broker-1 (app=batch-rabbitmq)
  -> Pod broker-2 (app=batch-rabbitmq)
```

`podSelector` in NetworkPolicy matches **Pod labels**, not `Service.metadata.labels`. If Deployment/StatefulSet Pods lack `app=batch-rabbitmq` as assumed in the sample manifest, the policy selects **0 Pods** or misses the intended endpoints.

Before deploying:

```bash
kubectl -n messaging get service rabbitmq -o wide
kubectl -n messaging get endpointslice \
  -l kubernetes.io/service-name=rabbitmq -o wide
kubectl -n messaging get pods --show-labels
kubectl -n messaging describe networkpolicy rabbitmq-amqps-from-batch
```

These commands are **illustrative**—run only if Services/namespaces match real names and the caller is authorized. `EndpointSlice` checks Service targets without replacing TLS/AMQP protocol tests. A Kubernetes Service `port` can differ from `targetPort`; match NetworkPolicy ports against **the actual destination port processed on the datapath** per your CNI.

### 28.1. Named Ports and Service Port Translation

`NetworkPolicyPort` accepts numeric ports or names; a named port in a policy resolves to **the target Pod's container port name** under Kubernetes semantics. If a Service exposes `5671` forwarding to container port `5673`, writing an ingress policy for TCP/5671 without checking the Pod's target port can fail.

Inspect `Service.spec.ports[].port/targetPort` and `Pod.spec.containers[].ports[]`, then test on the real CNI. Where sidecars or proxies translate ports, choose policy ports after measuring the actual flow; never assume `amqps` implies a specific port number.

## 29. When to Combine Policies vs. Split Policies

The example splits policies by purpose:

- `batch-default-deny`: directional isolation.
- `batch-manager-egress`: manager outbound rules.
- `batch-worker-egress`: worker outbound rules.
- `batch-dns-egress`: shared DNS infrastructure.
- `rabbitmq-amqps-from-batch`: broker inbound.
- `postgres-from-batch`: database inbound.
- `batch-metrics-ingress`: monitoring.

Benefits include **per-permission code review**, adding/removing rules by workflow, and avoiding giant multi-hundred-line YAML files. However, because policies are **additive**:

```text
allow A: batch-worker -> broker:5671
allow B: batch-worker -> any:443
--------------------------------
effective egress = broker:5671 OR any:443
```

An allow-all rule in another policy **is never "overridden" by default-deny**. During audits, list **every policy selecting the same Pods**, not just the file you edited.

### 29.1. Namespace-Wide Default Deny May Be Too Broad in One Step

If a namespace currently mixes managers, workers, debug agents, exporters, operators, and init jobs, `podSelector: {}` matches all of them. A lower-risk migration path:

1. Create a dedicated namespace for new batch workloads or a canary using stable labels.
2. Apply allow and deny policies there and verify via integration tests.
3. Migrate workloads one by one while monitoring `JobExecution`/business outcomes.
4. Apply namespace-wide default deny to the legacy production namespace only after completing a **full connection inventory**.

Never attach a temporary allow-all rule and forget to delete it; it quietly nullifies hardening while dashboards still show a `default-deny` resource "present."

## 30. Manifest Validation Does Not Replace Network Testing

Illustrative commands for a **reviewed policy file** run by an operator (creates no new files here):

```bash
# Validate syntax and schema with the API server; does not apply policy.
kubectl apply --dry-run=server -f reviewed-network-policies.yaml

# Inspect existing policies in the same namespaces beforehand.
kubectl -n batch-system get networkpolicies
kubectl -n messaging get networkpolicies
kubectl -n data get networkpolicies

# After deploying to staging:
kubectl -n batch-system describe networkpolicy batch-manager-egress
kubectl -n batch-system describe networkpolicy batch-worker-egress
kubectl -n messaging describe networkpolicy rabbitmq-amqps-from-batch
kubectl -n data describe networkpolicy postgres-from-batch
```

**Never push to production just because dry-run succeeded.** The API server only checks manifest acceptance; it does not prove the plugin enforces policies, selectors match real Pod labels, or broker TLS works. `-f reviewed-network-policies.yaml` assumes operators store manifests under GitOps; the filename is illustrative.

### 30.1. Testing Changes Without Disrupting Running Jobs

For active jobs, a NetworkPolicy update affects **new connections** and, depending on the CNI, may affect established connections. A job holding live pooled connections might "seem fine" until the DB or RabbitMQ reconnects, failing only afterward. Tests must **close and reopen client connections** controllably in staging rather than just pinging from a Pod holding an old socket.

## 31. Positive Tests: Proving Every Permitted Flow Works

In a staging environment with the **same CNI, labels, and policy stack**, test from Pods carrying the exact roles:

| Test | Source | Destination | Evidence |
| --- | --- | --- | --- |
| DNS | Manager | CoreDNS | Resolves broker/DB FQDN |
| AMQPS TLS | Manager | RabbitMQ:5671 | Handshake + auth + publish/consume |
| AMQPS TLS | Worker | RabbitMQ:5671 | Handshake + auth + consume/publish |
| JobRepository | Manager | PostgreSQL:5432 | `JobExplorer`/launch/checkpoint succeed |
| JobRepository | Worker | PostgreSQL:5432 | Child `StepExecution` load/update succeed |
| Business write | Worker | Business DB | Commits chunks and output matches |
| Metrics | Prometheus | Manager/Worker:8081 | Scrape succeeds on right endpoint |
| Broker metrics | Prometheus | RabbitMQ:15692 | Broker exporter scrape succeeds |
| Restart | New worker after crash | Broker/DB | Reconnects and replays cleanly |

Diagnostic commands if a test image includes tools:

```bash
# DNS. Never place secrets on the command line.
getent hosts rabbitmq.messaging.svc.cluster.local
getent hosts pg-primary.data.svc.cluster.local

# TCP connect is only the first layer; does not prove auth.
nc -vz -w 3 rabbitmq.messaging.svc.cluster.local 5671
nc -vz -w 3 pg-primary.data.svc.cluster.local 5432

# TLS certificate check from a client holding proper CA/trust material.
openssl s_client \
  -connect rabbitmq.messaging.svc.cluster.local:5671 \
  -servername rabbitmq.messaging.svc.cluster.local \
  -verify_return_error
```

**Never run these inside production Pods by installing ad-hoc tools.** Use an ephemeral debug Pod/test image with matching permissions, verifying the right namespace, labels, and applied policies. A successful `nc` proves only TCP reachability; it does not prove AMQP auth, DB transactions, authorization, or application TLS hostname validation.

### 31.1. Tests Must Run Under the Exact Network Identity

A debug Pod lacking `app=batch-worker` will **not receive worker-scoped egress allows**. Its failure **does not prove** real workers are blocked. Conversely, testing via Pods carrying privileged labels underscores the threat model: Pod labels must be guarded by admission/RBAC so ordinary users cannot spawn spoofed Pods.

## 32. Negative Tests: Proving Unneeded Paths Are Blocked

Include at least these cases:

1. A Pod **outside `batch-system`** cannot connect to RabbitMQ TCP/5671 unless another policy explicitly allows it.
2. An `app=batch-worker` Pod can reach AMQPS only, never RabbitMQ management UI TCP/15672/15671 if unpermitted.
3. Manager cannot reach unlisted database admin endpoints.
4. Workers cannot connect to arbitrary external HTTPS hosts lacking explicit egress policies.
5. Non-Prometheus Pods cannot scrape manager Actuator TCP/8081.
6. Another Pod in `messaging` with a different role cannot access AMQPS merely for being "in the same namespace."
7. A Pod with a matching label in the wrong namespace cannot match a peer requiring both namespace AND pod label.
8. Across Pod creation, restarts, and relabeling, denies remain intact with zero rollout windows dropping protection.

**Definition of a passing negative test:** network connections **cannot establish or pass protocol traffic** within the test timeout. An HTTP 403 or broker "authentication failed" proves only application-layer rejection; **TCP already reached the target**, so it is **not proof of a NetworkPolicy deny**. Likewise, a TLS truststore error is not proof that network traffic was blocked.

### 32.1. Audit All Other Allow-All Policies

Because policies are additive, an `allow-all-egress` on workers or `allow-all-ingress` on the broker from another chart causes negative tests to fail even when your new manifest has valid syntax. Audit all selected policies and source/destination namespaces. You cannot write a standard `deny` policy to "outrank" another allow-all; fix or remove the offending allow rule itself.

## 33. Distinguishing DNS, TCP, TLS, Authentication, and Authorization Errors

When a worker fails to connect to the broker:

| Symptom | Suspected Layer | How to Check |
| --- | --- | --- |
| `UnknownHostException` | DNS rule / Service / CoreDNS | Resolve from the exact Pod; inspect coredns logs |
| TCP connect timeout | NetworkPolicy / CNI / firewall / routing | Destination IP/port and flow logs |
| TCP connection refused | Missing listener / wrong port / active reject | Broker listeners, Service targetPort |
| TLS handshake/cert verify failure | CA / SAN / cipher / cert expiry | TLS client logs, cert chain/rotation |
| AMQP `ACCESS_REFUSED` | RabbitMQ user / vhost / permissions | Broker auth/authorization logs |
| JDBC `permission denied` | PostgreSQL role / SQL privileges | DB logs, role grants |
| Connection succeeds, job stays `STARTED` | Reply routing / JobRepository / job logic | Chunk/reply correlation, StepExecution |
| Old connections work; reconnect fails | Policy rollout / TLS / DNS after rotation | Fresh connection test and network logs |

**Never "fix NetworkPolicy" by opening all ports when the real bug is a TLS SAN mismatch or DB role.** Conversely, stop resetting database passwords wholesale while the CNI is dropping SYNs. Each layer needs its own diagnostics and owner.

## 34. Kubernetes API, Probes, Webhooks, and Sidecars

Several network paths cannot be inferred solely from business components:

- **Kubelet liveness/readiness/startup probes:** typically originate from the node; standard Kubernetes NetworkPolicy includes exceptions for node→Pod probe traffic. CNI host policies can differ, so test them directly.
- **Kubernetes API:** apps do not automatically need the API just because they run in Pods. If the manager uses a Kubernetes Job launcher or dynamic client, include egress to the API server and ServiceAccount RBAC.
- **Mutating/validating admission webhooks:** API server→webhook Pod traffic stays separate from batch client paths; never grant broker access to webhooks.
- **Service mesh sidecars:** Envoy/Linkerd proxies add connections to control planes, cert issuers, and DNS while intercepting traffic; IP/port policies can interact with proxy interception.
- **Node-local agents:** log/metrics collectors sometimes use hostNetwork, host ports, or node-level scraping; review CNI/NetworkPolicy exceptions.
- **Init containers:** may need DNS/DB access for migrations or config fetching before the main worker starts. Separate high-privilege, short-lived migration/admin Jobs rather than granting runtime workers DDL rights.

Never open manager/worker ingress to all of `kube-system` just because a probe failed: node/kubelet traffic, system Pods, and monitoring follow distinct paths that must be verified individually.

## 35. Threat Analysis: Assuming One Worker Is Compromised

A worker Pod parsing untrusted input or running a vulnerable library can become a **lateral movement** pivot inside the cluster. NetworkPolicy is one layer limiting blast radius:

| Target a Compromised Worker Wants | Network Control | Mandatory Non-Network Control |
| --- | --- | --- |
| Job manager API/admin port | Block worker→manager unless strictly needed | App auth, RBAC for launch/stop/restart |
| Other RabbitMQ queues/vhosts | Open only the needed broker TLS port | Per-principal/per-vhost broker permissions |
| Out-of-scope JobRepository or business DB | Open only the exact needed DB Pod/endpoint | DB roles, least privilege, auditing |
| Secret manager/KMS | Dedicated egress per workload identity | Principal policies, key rotation |
| Kubernetes API | Leave closed if worker doesn't use it | Minimal ServiceAccount and RBAC |
| External internet / C2 | Never open broad `0.0.0.0/0:443` | Egress proxy/allowlist, detection |
| Peer workers in namespace | No peer-to-peer allow ingress unless needed | Pod security, process isolation |
| Other workers' metrics/Actuator | Allow only legitimate monitoring scrapers | Endpoint exposure/auth |

**Key limitation:** if a valid worker is permitted to reach the DB and its credential holds write rights to sensitive tables, NetworkPolicy **cannot stop that worker from writing bad data**. Input validation, scoped DB grants, and business idempotency are still required. Likewise, TLS **does not** stop an authenticated worker from calling the wrong API; that belongs to authorization.

### 35.1. Manager and Worker Roles Need Not Hold Identical Permissions

In the example, both access PostgreSQL. Production can split them further:

- `JobRepository`: dedicated database/role for metadata.
- `business-read`: manager reader permitted to read snapshots.
- `business-write`: worker writer permitted to write result tables.
- `operations-admin`: independent service account/role for migrations and JobOperator/admin tasks.

In remote chunking where workers never touch JobRepository, **remove worker egress to JobRepository**. If the manager never writes the business DB, strip write grants from its DB roles. **Minimize permissions from the runtime call graph**, not from application names.

## 36. Separating Security Policy, Reliability Policy, and Backpressure

A cascading failure scenario:

```text
NetworkPolicy denies PostgreSQL 5432
-> 24 workers fail to open DB connections
-> Spring Retry continuously retries connecting
-> RabbitMQ unacked/backlog grows
-> manager misses replies
-> operator mistakes this for under-provisioning and scales to 48 Pods
-> increases reconnect load and prolongs the incident
```

Coordinated layers:

- **NetworkPolicy:** opens only paths that should connect.
- **Authentication/TLS:** verifies legitimate principals without MITM.
- **Retry/backoff:** distinguishes transient faults (DB failover) from persistent config denies; bounds attempts with jitter.
- **Backpressure:** caps pending requests/queues; stops dispatching infinitely when workers cannot commit.
- **JobRepository:** persists metadata/checkpoints; recovers the right `JobInstance`.
- **Idempotency:** if commits occurred while ACKs/replies failed, replays remain safe.
- **Observability:** correlates network-deny charts, DB connection errors, broker ready/unacked counts, and `StepExecution` progress.

**Never retry a NetworkPolicy configuration block forever.** A deterministic network deny **will not heal by waiting 100ms**—it only burns resources and stretches SLA breaches. Fail fast, alert the right owner, and trigger recovery policies.

## 37. Rolling Out Policies Without Interrupting Active JobExecutions

**Phase 1 — Inventory:** gather connection tuples from network telemetry, broker connection logs, DB `pg_stat_activity`, app configs, and Services/EndpointSlices. Include infrequent paths like secret rotation, startup migrations, certificate issuers, JobOperator, and retries.

**Phase 2 — Review:** track manifests in GitOps, verify selectors, CIDRs, protocols/ports, namespace labels, and Service targetPorts; confirm CNI enforcement on the cluster. Keep deny and allow policies separate so reviewers clearly see why each path exists.

**Phase 3 — Staging:** deploy an equivalent topology with NetworkPolicies and execute **positive + negative tests**, plus restart and DB/broker failover drills.

**Phase 4 — Canary:** apply to an isolated namespace or independent new workload. Never migrate half the workers of a single `JobInstance` onto incompatible policies without versioning/ownership guards; avoid two versions causing duplicate side effects.

**Phase 5 — Production:** apply during a controlled change window, watching connection resets, health checks, metrics scrapes, `JobRepository` progress, and RabbitMQ ready/unacked/replies. Never promise "zero downtime" if the CNI's handling of established sockets during policy updates is untested.

**Phase 6 — Verification/Rollback:** if a missing allow rule causes an outage, roll back to the reviewed manifest version. **Never blindly delete all NetworkPolicies** leaving the cluster wide open; use an audited, time-bounded break-glass allow rule for the exact missing path when urgent.

### 37.1. Rollout Gate Table

| Acceptance Gate | Pass Criteria |
| --- | --- |
| Manifest/schema | Server-side dry-run passes; selectors/ports accurate |
| CNI | Negative tests actually drop traffic; positive tests pass |
| TLS/auth | Broker/DB handshakes and authorization succeed |
| Batch behavior | Manager launches, workers write, replies correlate, checkpoints persist |
| Restart | Worker/manager crashes and replays lose or duplicate zero output |
| Observability | Prometheus/Broker metrics, logging, and alerts work |
| HA | RabbitMQ/PostgreSQL failover and backup paths work |
| Rollback | Prior manifest version, owners, permissions, and tested playbook ready |

## 38. Failure Injection: 22 Test Cases for NetworkPolicy

**Run strictly in isolated staging/lab environments** with sandboxed brokers/DBs and a `JobRepository` separate from production. Prepare a fixed input snapshot and exact expected business operation counts before each run.

| # | Scenario | Technical Observation | Business Criterion |
| --- | --- | --- | --- |
| 1 | Manager→RabbitMQ allow TCP/5671 | AMQPS/TLS/auth, queue publish | Chunk requests received |
| 2 | Worker→RabbitMQ allow TCP/5671 | Consumer ready/ACK/replies | Worker processes cleanly |
| 3 | Manager→PostgreSQL allow 5432 | JobRepository connection | Launches/checkpoints succeed |
| 4 | Worker→PostgreSQL allow 5432 | DB transaction/StepExecution | Output and state match |
| 5 | DNS egress UDP/53 | Service FQDN lookup | No job loss due to DNS |
| 6 | DNS fallback TCP/53 | Large/TC DNS responses | Lookups still succeed |
| 7 | Intentionally block manager→broker | TCP timeouts, bounded retries | Dispatch never marked complete |
| 8 | Block worker→DB mid-chunk | Rollbacks/DB pool/metadata | No missing or duplicate output |
| 9 | Block manager→DB at job start | JobRepository failures | No fake `COMPLETED` created |
| 10 | Block worker→RabbitMQ after DB commit | Reply/ACK timeout, redelivery | Idempotent replay |
| 11 | Block Prometheus→worker:8081 | `up`/missing-metrics alert | Never treat no-data as healthy |
| 12 | Unauthorized Pod→broker:5671 | TCP deny at CNI | Broker unreachable |
| 13 | Worker→broker admin port 15672 | Negative TCP test | UI/API unreachable |
| 14 | Unauthorized Pod→DB 5432 | Negative TCP test | DB unreachable |
| 15 | Spoof Pod in wrong namespace with `app=batch-worker` | Peer selector AND | Broker unreachable |
| 16 | Another policy grants allow-all ingress | Negative tests deliberately fail | Over-permissive rule caught |
| 17 | Scale workers from 4→16 Pods | Labels/ingress/egress/DB pool | Zero new Pods left isolated |
| 18 | Rotate broker TLS cert | TLS hostname/CA/reconnect | Zero lost chunks/replies |
| 19 | RabbitMQ failover / peer traffic | Cluster health + AMQPS | Durable work preserved |
| 20 | PostgreSQL primary failover | New DNS/endpoints/DB retry | Clean restart/commit |
| 21 | Restart manager while replies pending | JobRepository + broker state | No blind duplicate reassignment |
| 22 | Node drain and Pod reschedule | New Pod IP, labels/selectors | Policy holds; zero drift |

### 38.1. Result Matrix Template to Record

| Run | Role/Source | Destination | Expected Allow/Deny | Observed TCP/TLS/Auth | Job State | Business Reconciliation |
| --- | --- | --- | --- | --- | --- | --- |
| A | manager | broker:5671 | Allow | Measured | Measured | PASS/FAIL |
| B | worker | postgres:5432 | Allow | Measured | Measured | PASS/FAIL |
| C | unauthorized Pod | broker:5671 | Deny | Measured | N/A | PASS/FAIL |
| D | worker | broker admin:15672 | Deny | Measured | N/A | PASS/FAIL |
| E | worker after crash | broker/DB | Allow after restart | Measured | Measured | PASS/FAIL |

**Never fabricate numbers or `PASS` results.** Record the manifest git SHA, CNI/plugin version, namespaces/pod labels, timestamps, broker/PostgreSQL topology, `JobExecutionId`, input snapshot, and expected output for reproducibility.

## 39. Metrics and Traces for Investigation

Not every CNI names its counter `networkpolicy_denied_total`. Verdict names and granularity vary across **Calico, Cilium, Antrea, cloud CNIs**, and observability configs. Collect:

| Source | What to Inspect | Watch Out For |
| --- | --- | --- |
| CNI flow logs | Source/dest Pod, policy verdict, TCP SYN drops | Event names and host-traffic visibility vary by plugin |
| Kubernetes Events | Pod/network/controller errors | Not every deny emits an Event |
| RabbitMQ connections | Auth, TLS, reconnects, connection churn | Insufficient alone to prove NetworkPolicy deny |
| PostgreSQL | Connection attempts, auth, role errors | Traffic blocked before reaching DB leaves no DB log |
| Spring Batch JobRepository | Job/StepExecution progress, rollbacks/retries | Metadata is not a per-second heartbeat |
| Spring Boot/Micrometer | Connection pool pending, retries, chunk time, errors | Never put job IDs in high-cardinality labels |
| Prometheus | `up`, scrape failures, broker ready/unacked, worker throughput | Missing metrics are not zero |

Correlate flow logs with `JobExecutionId` through **application structured logs/traces** (where trace context exists), rather than attaching `invoiceId`/`messageId` as Prometheus labels. A single denied flow can simultaneously trigger:

```text
worker connection failures ↑
Hikari/Rabbit reconnect attempts ↑
RabbitMQ messages_ready/unacked ↑
committed items/s ↓
manager pending replies ↑
```

These are **multi-layer symptoms**; never alert solely on raw network deny rates since some blocked traffic is **intentional** during negative security tests.

## 40. Runbook: Spring Batch Hangs After Applying NetworkPolicy

**Scenario:** 15 minutes after enabling `batch-default-deny`, manager `JobExecution` remains `STARTED`, workers stop updating `StepExecution`, the RabbitMQ request queue grows, and the database shows zero new committed rows.

### Step 1 — Scope the Change

Record the policy deployment timestamp, manifest version/Git commit, CNI version, namespace, Pod labels, `JobInstance/JobExecutionId`, worker replicas, and broker/DB endpoints. Never simultaneously alter chunk size, retry limit, worker count, and broker prefetch; that masks the root cause.

### Step 2 — Check the Connection Matrix by Direction

Ask in order:

1. Can the manager **resolve** broker/DB DNS?
2. Can the manager **establish** TCP/TLS to broker:5671 and DB:5432?
3. Can workers resolve and open TCP/TLS to their respective targets?
4. Do broker/database ingress rules **allow the exact source namespace + Pod labels**?
5. Is another policy or CNI-specific control opening or blocking traffic?
6. Do Prometheus/exporters still report metrics?
7. Are RabbitMQ/DB healthy, or is an unrelated outage occurring?

**Remember:** when both worker egress and DB ingress are isolated, a valid connection must pass **both**. Never inspect only the source policy and declare the port open.

### Step 3 — Check DNS Before Debugging TLS/Auth

If names fail to resolve, check CoreDNS/NodeLocal DNS paths, UDP/TCP 53, and Pod `/etc/resolv.conf`. Only once DNS succeeds do TCP connect tests make sense. **Never test TLS before DNS works and lump everything under "RabbitMQ down."**

### Step 4 — Classify Post-TCP Failures

- **Timeout/drop:** inspect CNI flow verdicts, NetworkPolicies, Service endpoints, and cloud firewalls.
- **Connection refused/reset:** check broker/DB listeners, targetPorts, and CNI policies that actively reject.
- **TLS handshake failure:** verify cert/CA/SAN without disabling hostname verification.
- **Authentication/authorization failure:** check RabbitMQ vhost permissions or PostgreSQL roles.
- **Connections succeed yet business makes no progress:** inspect chunk processing, DB locks, JobRepository, and reply correlation.

### Step 5 — Curb Retry Amplification

If a network deny forces continuous worker reconnects, pause/throttle new dispatches at a **safe boundary**, preserve work intent in durable sources, bound retries with backoff/jitter, and cap broker pending/unacked counts. Never scale up worker replicas massively when the root cause is a policy deny; that only multiplies connection attempts.

### Step 6 — Restore the Exact Missing Allow Path

Add/fix only the verified missing **`namespaceSelector`, `podSelector`, protocol, port, or egress gateway**. In emergencies, apply a **monitored, time-bounded, approved break-glass allow** and revoke it afterward; avoid unaudited `allow-all-ingress/egress`. If rolling back, restore a known-good version and re-run **negative tests** so protection is not quietly dropped.

### Step 7 — Reconcile JobRepository, Business DB, and Broker

Check `StepExecution` status/`ExecutionContext`, broker ready/unacked/replies, and committed business operations. A worker may have **finished committing yet failed to return its reply** because broker egress was blocked. Never treat a timeout as an unconditional instruction to resend payments. If a worker/manager crash left an orphaned `STARTED` execution, follow runbooks to verify the old owner stopped / is fenced before recovering metadata safely; **never manually `UPDATE` `BATCH_*` tables to force completion**.

### Step 8 — Verify Recovery and Close the Incident

- Manager/workers establish fresh broker and DB connections cleanly, not just surviving old sockets.
- Chunk/reply processing and `JobRepository` advance.
- Broker backlog drains or clears per plan.
- Missing business keys = 0; duplicate committed external effects = 0.
- Alerts, metrics scrapes, and certificate/credential health return to normal.
- Unauthorized paths remain blocked; security posture is not left permanently relaxed.

## 41. Common Mistakes When Writing NetworkPolicies

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Creating a NetworkPolicy means the CNI enforces it automatically." | Zero enforcement | Verify plugin and run negative tests |
| "Having default-deny blocks 100% of all traffic." | Node/host/CNI exceptions and other allow rules apply | Understand scope, test empirically |
| "A deny policy overrides an allow policy." | Allows union additively; allow-all stays active | Audit all selected policies |
| "Only broker ingress is needed, not client egress." | Egress-isolated clients still fail to connect | Open both sides when isolated |
| "Workers receive broker replies so open all worker ingress." | Opens lateral movement needlessly | Use outbound AMQP client sockets; open ingress only for true callbacks |
| "`namespaceSelector` and `podSelector` always AND together." | Two separate peer entries create OR | Put both inside one peer object |
| "`podSelector: {}` selects the whole cluster." | Selects only the policy's namespace | Understand namespace scoping |
| "Allowing the whole `batch-system` namespace is granular enough." | Any Pod in that namespace gains access | Add `podSelector` and RBAC/admission |
| "Service labels match Pod labels." | Policy misses actual endpoints | Check Pod templates and EndpointSlices |
| "Hardcode broker/DB Pod IPs." | IPs change across rollouts | Use selectors and Service DNS |
| "Every cluster labels CoreDNS `k8s-app=kube-dns`." | DNS rule selects wrong target | Verify real DNS infrastructure |
| "DNS uses only UDP/53." | Large queries need TCP fallback | Allow both UDP and TCP per resolver |
| "Denying egress won't hurt broker/DB HA." | Replication, backups, and discovery break | Inventory peer and HA flows |
| "Port 5671 is ready even before enabling RabbitMQ TLS." | Broker isn't listening on TLS | Configure TLS and test handshakes |
| "Opening TCP/5671 means broker queue permissions are secure." | Users may hold overly broad vhost rights | Separate broker authorization/credentials |
| "Opening TCP/5432 means the DB role is safe." | DB principal may be overly privileged | Enforce least-privilege DB roles |
| "Opening the metrics port exposes only `/actuator/prometheus`." | NetworkPolicy does not filter HTTP paths | Restrict Actuator and require auth |
| "TCP connect success means TLS + auth work." | Handshakes or auth can still fail | Test TCP, TLS, and app permissions |
| "HTTP 403 proves NetworkPolicy denied it." | TCP reached the application | Negative tests must confirm network drops |
| "Standard NetworkPolicy supports FQDN egress." | `fqdn` is invalid in v1 | Use CNI extensions or egress gateways |
| "`ipBlock` always sees Pod/Service IPs pre-NAT." | CNIs/clouds handle NAT order differently | Test the real datapath |
| "Blocking worker→JobRepository just causes harmless timeouts." | Checkpoint and restart drift | Test metadata + business consistency |
| "Blocked reply means the worker never committed." | Commit-before-reply can occur | Reconcile and enforce idempotency |
| "Missing metrics mean all workers died." | Scrape network path may be blocked | Check `up` alerts and CNI |
| "NetworkPolicy stops retry storms." | L4 does not rate-limit attempts/s | Use bounded retries, rate limits, backpressure |
| "A Pod with many threads needs many NetworkPolicies." | NetworkPolicy selects Pods, not threads | Model process-level egress |
| "Positive tests alone are enough." | Broad allow-all policies stay hidden | Run positive + negative tests |
| "Dry-run pass proves policies enforce properly." | API only validates YAML | Run real tests on the CNI |
| "Roll out default-deny in prod first and patch later." | Running jobs suffer outages | Use staging/canary, allow before deny |
| "Use a temporary allow-all without a deadline." | Security posture degrades permanently | Enforce break-glass TTL, audit, rollback |
| "Secrets in JobParameters are handy for restarts." | Secrets leak into JobRepository/logs | Use secret managers/workload identity |
| "Pod labels need no protection since they're just metadata." | Attackers spoof roles to match policies | Enforce RBAC/admission/namespace isolation |

## 42. Self-Check Questions

**Question 1.** If a cluster lacks a CNI supporting NetworkPolicy, does creating a `kind: NetworkPolicy` resource block Pod traffic?

**Answer:** Not under pure Kubernetes NetworkPolicy API semantics; the API resource can exist yet requires an enforcing network plugin. Real testing is mandatory.

**Question 2.** Workers have egress allowed on TCP/5432 to the database, yet the database namespace has default-deny ingress. Will connections definitely succeed?

**Answer:** No. When both sides isolate their respective directions, source egress **and** destination ingress must both allow the flow.

**Question 3.** Does `batch-default-deny` block traffic permitted by another `allow-all-egress` selecting the same Pod?

**Answer:** No. NetworkPolicies combine additively as a union of allows; you must remove or narrow the allow-all to restrict traffic.

**Question 4.** Which Pods does `podSelector: {}` in namespace `data` select?

**Answer:** Every Pod inside namespace `data` itself, not every Pod across the cluster.

**Question 5.** Inside one peer entry, are `namespaceSelector=messaging` and `podSelector=app=batch-rabbitmq` AND or OR?

**Answer:** AND. Only Pods with that label inside the selected namespace match. Two separate peer entries are OR.

**Question 6.** Why must both manager and workers have outbound TCP to RabbitMQ without opening all inbound ingress on workers?

**Answer:** With AMQP client connections, each side opens a socket to the broker; the broker delivers messages over those existing connections. Reply messages are not direct broker→worker TCP callbacks.

**Question 7.** A remote partitioning worker is blocked from JobRepository TCP/5432 after its business writer committed some records. What is the main risk?

**Answer:** Child `StepExecution`/checkpoints fail to update, stalling the job or causing replays on restart; reconcile metadata with business outputs and ensure idempotency.

**Question 8.** Why doesn't a remote chunking worker automatically need JobRepository access?

**Answer:** Workers may only process `ChunkRequest` and emit `ChunkResponse` over middleware; DB access must reflect the actual implementation rather than blindly copying the remote partitioning matrix.

**Question 9.** Does opening TCP/5671 in NetworkPolicy prove RabbitMQ TLS, hostnames, and permissions are properly configured?

**Answer:** No. It only permits L4 connectivity. You still need TLS handshakes/CA/SAN, client authentication, and RabbitMQ vhost/queue permissions.

**Question 10.** After applying default-deny egress, the broker hostname fails to resolve. Should you debug the broker port first or DNS?

**Answer:** Check Pod DNS/resolver and UDP/TCP 53 egress first; only once the name resolves should you test broker TCP/TLS.

**Question 11.** Can you block HTTP egress to `partner-api.example.com` using an `fqdn` field in `networking.k8s.io/v1`?

**Answer:** No. Vanilla NetworkPolicy lacks an FQDN peer field; use CNI extensions, stable CIDRs, or an egress gateway with proper controls.

**Question 12.** Why can Pod IP-based `ipBlock` rules behave differently when reaching a Service via DNAT?

**Answer:** The ordering of NetworkPolicy evaluation relative to NAT varies across CNIs, clouds, and Services; test the actual datapath and observe packet/flow verdicts.

**Question 13.** Once Prometheus scrapes are open on TCP/8081, does NetworkPolicy automatically block `/actuator/heapdump` on that same port?

**Answer:** No. L4 NetworkPolicy does not distinguish HTTP paths; restrict Actuator exposure, authentication, and service configs separately.

**Question 14.** A negative test to RabbitMQ returns an AMQP authentication error. Does that prove NetworkPolicy blocked the connection?

**Answer:** No. The connection reached the broker; that is an application-layer rejection. Network deny tests must verify packets are dropped/rejected on the datapath.

**Question 15.** A worker uses 16 chunk threads; does it need 16 separate allow rules to PostgreSQL?

**Answer:** No. NetworkPolicy selects Pods and target endpoints/ports, not threads. Concurrency limits are enforced by executors, JDBC pools, and rate limits.

**Question 16.** A worker times out sending its reply after committing to the business DB. Should the manager immediately re-dispatch just because lag is high?

**Answer:** No. Check worker, metadata, broker, and committed output state first; any replay requires stable business idempotency/fencing to prevent double writes.

**Question 17.** Why should you avoid applying namespace-wide ingress default-deny to `messaging` before checking RabbitMQ cluster ports?

**Answer:** Cluster peer discovery, Erlang distribution, operators, and metrics may need inbound ports beyond TCP/5671; missing them breaks quorum or cluster recovery.

**Question 18.** What proves a NetworkPolicy change succeeded for distributed batch?

**Answer:** The CNI enforces both allow and deny paths; TLS/auth work; JobRepository, checkpoints, worker replies, metrics, and HA are healthy; retry/restart works and business outputs are complete with zero duplicate committed side effects.

## 43. Checklist Before Applying NetworkPolicies to Spring Batch

- [ ] Verified the CNI/network plugin enforces **both ingress and egress NetworkPolicies**.
- [ ] Built connection inventory covering manager, workers, broker, JobRepository, DBs, DNS, metrics, HA/backups, and external APIs.
- [ ] Distinguished topology: local threads/flows, remote chunking, or remote partitioning.
- [ ] Actual Pod/namespace labels match `podSelector`/`namespaceSelector`/Service EndpointSlices.
- [ ] Default-deny rolled out in phases, never breaking connectivity before allow rules exist.
- [ ] Granted only required source egress and destination ingress, accounting for additive policies.
- [ ] Zero leftover `allow-all-egress/ingress` rules undermining least privilege.
- [ ] DNS UDP/TCP 53 matches CoreDNS/NodeLocal DNS paths; Service FQDNs resolve.
- [ ] RabbitMQ AMQPS TCP/5671 and PostgreSQL TCP/5432 match actual ports, not guesses from docs.
- [ ] RabbitMQ clustering, PostgreSQL replication, and operator/backup ports inventoried.
- [ ] Metrics ingress restricted to exact Prometheus agent/pods; Actuator exposure/auth secured separately.
- [ ] External APIs use controlled CIDRs, private endpoints, or egress gateways—never blind `0.0.0.0/0:443`.
- [ ] Tested TLS truststores/hostname validation, cert/credential rotation, and broker/DB authorizations.
- [ ] Workers/manager use ServiceAccounts, RBAC, and Pod labels guarded by admission controls.
- [ ] Executed server-side dry-run, inspected all selected NetworkPolicies, and verified CNI enforcement.
- [ ] Passed positive tests for broker, DB, DNS, metrics, and restarts.
- [ ] Passed negative tests for unauthorized Pods, management ports, and disallowed egress.
- [ ] Tested reconnects after Pod restarts/cert rotation and policy faults mid-chunk.
- [ ] Bounded retries/backpressure on network denies to prevent storms or lost work.
- [ ] Dashboards monitor CNI verdicts (if supported), broker ready/unacked, JDBC pools, JobRepository progress, and `up`.
- [ ] Runbooks clearly separate DNS, TCP, TLS, authentication, authorization, and business failures.
- [ ] Secure manifest rollback and audited, time-bounded break-glass procedures ready.
- [ ] Reconciled business outputs, replay/idempotency, and `JobExecution` state after failure injection.

## 44. References

- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): ingress/egress isolation, additive allows, Pod/Namespace selectors, default deny, and implementation limits.
- [Kubernetes — NetworkPolicy API v1](https://kubernetes.io/docs/reference/kubernetes-api/networking/network-policy-v1/): `NetworkPolicy`, `NetworkPolicyPeer`, `NetworkPolicyPort`, and `policyTypes` schemas.
- [Kubernetes — Namespace Labels](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/): namespace semantics and `kubernetes.io/metadata.name`.
- [Kubernetes — NetworkPolicy Walkthrough](https://kubernetes.io/docs/tasks/administer-cluster/declare-network-policy/): how to configure and test Pod-to-Pod connectivity.
- [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/): `Service`, endpoints, and traffic routing.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): controlling permissions to create/edit Pods, policies, and service accounts.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded steps, parallel flows, remote chunking, and partitioning.
- [Spring Batch 5.2 — Spring Batch Integration: Remote Chunking](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/sub-elements.html): `ChunkRequest`/`ChunkResponse` and manager/workers.
- [Spring Batch 5.2 — Spring Batch Integration: Remote Partitioning](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/sub-elements.html): `StepExecutionRequest`, shared repository, and worker execution.
- [Spring Batch 5.2 — Advanced Metadata Usage](https://docs.spring.io/spring-batch/reference/5.2/job/advanced-meta-data.html): `JobExplorer`, `JobOperator`, and lifecycle recovery.
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking): AMQP TLS/non-TLS ports, Erlang clustering, metrics/management ports.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): TLS transport, trust/certificate verification, and client configuration.
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): metrics endpoint and default TCP/15692.
- [RabbitMQ — Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): ACK/redelivery and message delivery boundaries.
- [PostgreSQL — SSL Support](https://www.postgresql.org/docs/current/ssl-tcp.html): TLS connections and server certificates.
- [PostgreSQL — Client Verification](https://www.postgresql.org/docs/current/libpq-ssl.html): `verify-full` and trust/hostname semantics.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposing and securing management endpoints.

**Remember:** Designing **Network Policies between components** in Spring Batch must start from **each topology's actual connection flows**, not a blindly copied port list. Combine **default-deny + exact Pod/namespace/port allows**, verify **both egress and ingress directions**, intentionally allow DNS and monitoring, secure brokers/databases with **TLS and application permissions**, account for HA/sidecars/external APIs, and verify with **both positive and negative tests on the real CNI**. When a policy blocks a flow mid-job, investigate and reconcile **JobRepository, broker replies, and business outcomes** before retrying or reassigning—because **strong network isolation must never come at the cost of lost data or duplicate side effects**.
