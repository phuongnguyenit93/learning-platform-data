# Deploying on Kubernetes with the RabbitMQ Cluster Operator

## Learning Objectives

RabbitMQ often holds order events, notifications, background jobs, or messages exchanged across multiple systems. When deploying to Kubernetes, creating a `Deployment` with three replicas **does not automatically form a safe RabbitMQ cluster**: each broker needs a stable node identity, peer discovery, persistent storage, inter-node communication, and a recovery plan. The **RabbitMQ Cluster Operator** lets you declare that desired state as a Kubernetes Custom Resource, then creates and maintains the underlying resources automatically.

This lesson belongs to the **Deployment** chapter of module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. It connects to exchanges, queues, bindings/routing, publisher confirms, consumer acknowledgements, retries/DLX, quorum queues, security, load limits, and cluster operations. After finishing, you will be able to:

1. Distinguish the **RabbitMQ Cluster Operator** from the **Messaging Topology Operator**, Helm charts, and plain Kubernetes StatefulSets.
2. Install the Cluster Operator, declare a `RabbitmqCluster`, and inspect the generated Pods, Services, StatefulSet, Secrets, and PVCs.
3. Plan odd `replicas`, StorageClasses, CPU/RAM, anti-affinity, failure domains, PodDisruptionBudgets, and rolling maintenance.
4. Connect Spring Boot/Java Client apps via Kubernetes Services, and understand admin Secrets vs. least-privilege app accounts.
5. Enable AMQPS/TLS, secure inter-node traffic, and restrict access with NetworkPolicies.
6. Declare exchanges/queues/bindings via the Messaging Topology Operator or your chosen topology management flow.
7. Observe `status.quorumStatus`, RabbitMQ Prometheus metrics, Pod health, disk/memory alarms, and leader/member health.
8. Distinguish **operator reconciliation**, **RabbitMQ rolling upgrades**, and **cluster scaling** from quorum queue membership.
9. Practice Pod restarts, single-node drains, producer reconnects, and consumer redeliveries without assuming exactly-once.
10. Build recovery runbooks and production checklists, avoiding PVC-deletion/`reset` actions that can destroy data.

> **Scope:** Current RabbitMQ Cluster Operator, Kubernetes, and RabbitMQ AMQP 0-9-1. Examples are meant only for lab clusters with admin access; resource specs, versions, and StorageClasses must be verified against your real environment. Official installation docs maintain an **operator/Kubernetes/RabbitMQ version compatibility matrix**; check it before applying, especially when using TLS, startup probes, or version upgrades.

## 1. Why a Multi-Replica Kubernetes Deployment Is Not Enough

A RabbitMQ broker is not a stateless HTTP server. Running `kubectl scale deployment rabbitmq --replicas=3` without configuring peer discovery and stable storage can spin up **three independent RabbitMQ brokers**, not a cluster. Deleted Pods can return with blank volumes, losing held messages or metadata.

Reliable workloads normally need:

- **Stable node names:** StatefulSet assigns ordered Pod names like `orders-rmq-server-0`, `orders-rmq-server-1`, `orders-rmq-server-2`.
- **Peer discovery:** RabbitMQ nodes discover and join the same cluster via Kubernetes DNS and proper RBAC/permissions.
- **Erlang cookie:** nodes in one cluster need consistent inter-node auth credentials managed securely in a Secret.
- **Persistent Volume Claims:** persist messages, queue state, and metadata per node.
- **Client Service:** apps connect to RabbitMQ without hardcoding Pod IPs.
- **Safe startup/shutdown:** nodes need enough time to rejoin, and queue leaders/quorum must be monitored.
- **Spread across nodes/AZs:** avoid putting all three replicas on one host/rack/availability zone.
- **Monitoring, backups, and runbooks:** `Pod Running` does not prove quorum or publisher confirms are working.

The **Cluster Operator** generates most of these Kubernetes resources from one `RabbitmqCluster` CR and continuously **reconciles desired state** toward actual state.

## 2. RabbitMQ Cluster Operator Architecture

```mermaid
flowchart TB
    DEV["GitOps / kubectl apply<br/>RabbitmqCluster YAML"] --> API["Kubernetes API<br/>RabbitmqCluster CRD"]
    API --> OP["RabbitMQ Cluster Operator<br/>Deployment in rabbitmq-system"]
    OP -->|"reconcile"| SS["StatefulSet<br/>orders-rmq-server"]
    OP --> SVC["Client Service: orders-rmq"]
    OP --> HEAD["Headless Service: orders-rmq-nodes"]
    OP --> SEC["Secrets + Config + ServiceAccount"]
    SS --> P0["Pod server-0 + PVC-0"]
    SS --> P1["Pod server-1 + PVC-1"]
    SS --> P2["Pod server-2 + PVC-2"]
    HEAD -. "peer discovery / node DNS" .-> P0
    HEAD -.-> P1
    HEAD -.-> P2
    APP["Spring Boot / Java Client"] -->|"AMQP(S) via Service"| SVC
    SVC --> P0
    SVC --> P1
    SVC --> P2
```

### Roles of Each Resource

| Resource | Created/Managed by Operator? | Purpose |
| --- | --- | --- |
| `CustomResourceDefinition rabbitmqclusters.rabbitmq.com` | During Operator install | Defines the `RabbitmqCluster` API |
| `RabbitmqCluster` | Created by user/GitOps | Declares **desired state**: nodes, image, storage, TLS, resources, etc. |
| `StatefulSet` | Yes | Ensures stable Pod identity and ordered rollouts |
| `Service`, `Headless Service` | Yes | Client endpoint and DNS peer discovery |
| `PersistentVolumeClaim` | Yes, via StatefulSet template | Persists node data, unlike ephemeral container filesystems |
| `Secret`, `ConfigMap`, `ServiceAccount` | Yes | Credentials/configs/cluster internals, permissions, and identity |
| `PodDisruptionBudget` | May be declared separately | Limits **voluntary disruptions**; does not protect against all node failures |
| `ServiceMonitor/PodMonitor` | Optional with Prometheus Operator | Scrapes RabbitMQ/operator metrics |

**Important naming note:** The Cluster Operator only manages the **broker cluster**. It **does not automatically create** exchange `orders.events`, queue `orders.billing.q`, and binding `orders.created` from a `RabbitmqCluster` CR. To manage internal RabbitMQ objects through Kubernetes APIs, use the **RabbitMQ Messaging Topology Operator** (a second, separately installed operator), or IaC/definitions/apps with an explicit ownership contract.

### Cluster Operator vs. Messaging Topology Operator

| Question | Cluster Operator | Messaging Topology Operator |
| --- | --- | --- |
| Creates RabbitMQ Pods/StatefulSet/PVCs? | **Yes** | No |
| Manages broker image, CPU, memory, TLS? | **Yes** | No |
| Creates exchanges/queues/bindings? | Not directly via `RabbitmqCluster` | **Yes**, via `Exchange`, `Queue`, `Binding` CRs |
| Creates vhosts/users/permissions/policies? | Not its primary topology workflow | **Yes**, via corresponding CRs |
| Can they be used independently? | Can use Cluster Operator alone | Topology Operator talks to RabbitMQ via Management API (even brokers outside Cluster Operator) |
| Reconciliation scope | Kubernetes broker resources | RabbitMQ messaging topology |

## 3. Environment Preparation and Compatibility Matrix

### 3.1. Prerequisites

Before starting:

1. A real **Kubernetes cluster** (kind/minikube/managed Kubernetes) and `kubectl` configured to the right context.
2. RBAC permissions to create namespaces, CRDs, ClusterRoles/RoleBindings, and install the Operator; in restricted clusters, platform admins pre-install it.
3. **At least three worker nodes** if placing three RabbitMQ Pods on separate nodes; single-node labs suffice for API testing, not proving HA.
4. A StorageClass that binds/persists PVCs across Pod lifecycles with adequate IOPS, capacity, and infrastructure replication.
5. CNI/DNS supporting inter-node peer discovery and NetworkPolicies if needed.
6. Verify version compatibility across **Cluster Operator**, RabbitMQ server image, Kubernetes, and cert-manager. Newer install guides specify different prerequisites than older quickstarts; **never assume old tutorial prerequisites apply to all new versions**.
7. Pick namespace `messaging` for the RabbitMQ instance; the Operator defaults to `rabbitmq-system`.
8. Plan TLS/secrets and network routing. Never expose management/metrics publicly.

Recent RabbitMQ Cluster Operator versions may require **cert-manager**. For example, current official install docs list cert-manager as a prerequisite starting from **Cluster Operator 2.20+** alongside matching Kubernetes versions. **Check exact release notes** before picking an Operator version rather than copying `latest` to production. <https://www.rabbitmq.com/kubernetes/operator/install-operator>

### 3.2. Checking Context and StorageClass Before Deploying

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get storageclass
kubectl auth can-i create customresourcedefinitions
kubectl auth can-i create rabbitmqclusters.rabbitmq.com \
  --namespace messaging
```

If `kubectl auth can-i ...` returns `no`, ask platform admins for role-scoped RBAC; avoid using `cluster-admin` for routine CI workflows. Choose a StorageClass that preserves PVCs across Pod recreation. If no default StorageClass exists, you must explicitly set `spec.persistence.storageClassName` in `RabbitmqCluster`.

### 3.3. Lab vs. Production Differences

| Aspect | Minimum Lab | Production Requirements |
| --- | --- | --- |
| Operator version | Recent release for testing | **Pin version**, review changelog/CRD compatibility |
| RabbitMQ image | Operator default may work | **Pin supported image tag/digest** with planned upgrades |
| Replicas | 1 to learn CRDs; 3 to test quorum | 3 or 5, spread across failure domains |
| Storage | Default lab local-path/PVC | Durable volumes, sufficient IOPS, verified backups and reclaim policy |
| TLS | Plaintext ok in isolated lab network | AMQPS/mTLS/network segmentation |
| Credentials | Generated Secret for bootstrap | App-specific users/vhosts, rotation, secret store |
| Exposure | ClusterIP or loopback port-forward | Internal networking, never expose management publicly |
| Monitoring | `kubectl`/Management | Prometheus/Grafana/alerts/runbooks |

## 4. Installing the RabbitMQ Cluster Operator

Official install uses the release manifest:

```bash
# Run in a lab cluster with permission to install CRDs/RBAC.
kubectl apply -f \
  'https://github.com/rabbitmq/cluster-operator/releases/latest/download/cluster-operator.yml'

# Verify CRD and Operator Deployment.
kubectl get crd rabbitmqclusters.rabbitmq.com
kubectl -n rabbitmq-system get deployments,pods
kubectl -n rabbitmq-system rollout status \
  deployment/rabbitmq-cluster-operator
```

**Production:** replace `latest` with the manifest URL of an **approved pinned release** or an internal checksum-verified artifact managed via GitOps/IaC. `latest` can change between deployments and trigger unintended Operator upgrades or rolling restarts.

Afterward, Kubernetes recognizes the resource:

```bash
kubectl api-resources | grep rabbitmq
kubectl explain rabbitmqcluster.spec
```

If the CRD is missing, `kubectl apply -f rabbitmqcluster.yaml` fails with "no matches for kind RabbitmqCluster." Installing the Operator only installs CRDs/RBAC/controller; **no RabbitMQ broker instance exists** until you create a `RabbitmqCluster`.

### How Does Operator Reconciliation Work?

```mermaid
sequenceDiagram
    autonumber
    participant Git as GitOps / kubectl
    participant API as K8s API
    participant OP as Cluster Operator
    participant SS as StatefulSet controller
    participant RMQ as RabbitMQ Pods
    Git->>API: Apply RabbitmqCluster spec
    API-->>OP: Watch event / reconcile request
    OP->>API: Create Services, Secrets, StatefulSet, PVC template
    API-->>SS: Desired replicas, image, volumes
    SS->>RMQ: Start stable named Pods
    RMQ-->>OP: Status / readiness / node health
    OP->>API: Update RabbitmqCluster status
    Note over OP: Whenever spec changes or drift occurs,<br/>operator reconciles again
```

**Do not** edit the generated StatefulSet via `kubectl edit statefulset` for persistent config changes: Operator reconciliation will overwrite them. Desired changes belong in `RabbitmqCluster.spec` or the Operator's supported `spec.override` mechanism (used carefully).

## 5. Declaring a Three-Node `RabbitmqCluster`, PVCs, and Resources

Save the sample below as `rabbitmqcluster.yaml` in your **own lab repo**. This guide **does not execute** commands against any live cluster.

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: RabbitmqCluster
metadata:
  name: orders-rmq
  namespace: messaging
  labels:
    team: platform
    environment: lab
spec:
  replicas: 3
  service:
    type: ClusterIP
  persistence:
    # Omitting storageClassName uses the default StorageClass.
    # If the cluster has no default, storageClassName must be set.
    storage: 20Gi
  resources:
    requests:
      cpu: "1"
      memory: 2Gi
    limits:
      cpu: "2"
      memory: 2Gi
  rabbitmq:
    additionalConfig: |
      # Appended after operator defaults.
      consumer_timeout = 1800000
```

**Key fields explained:**

| Field | Role | Notes |
| --- | --- | --- |
| `apiVersion: rabbitmq.com/v1beta1` | CRD API version | Must match installed Operator API |
| `kind: RabbitmqCluster` | Declares broker cluster | Not a `Deployment` |
| `metadata.namespace` | Where Pods, Services, Secrets, PVCs live | Namespace must exist |
| `spec.replicas: 3` | Three RabbitMQ nodes | Does not automatically mean every quorum queue has 3 members |
| `spec.service.type: ClusterIP` | Internal client endpoint | Not publicly exposed by default |
| `spec.persistence.storage` | PVC size **per node** | Not total cluster capacity |
| `spec.resources.requests` | Minimum scheduler reservation | Leave memory headroom for Erlang/RabbitMQ |
| `spec.resources.limits` | Container resource cap | Tight memory limits risk OOM |
| `spec.rabbitmq.additionalConfig` | Appended RabbitMQ config | Avoid overriding operator-generated settings |

Apply commands:

```bash
kubectl create namespace messaging
kubectl apply -f rabbitmqcluster.yaml

kubectl -n messaging get rabbitmqcluster
kubectl -n messaging get statefulsets,pods,services,pvc
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
```

If the namespace already exists, `kubectl create namespace` returns `AlreadyExists`; that is not a RabbitMQ error. In GitOps, manage Namespaces declaratively. Pods are typically named `orders-rmq-server-0` through `orders-rmq-server-2`, client Service `orders-rmq`, and headless Service `orders-rmq-nodes`.

### Why Are Odd Replica Counts Needed?

For Raft quorum queues:

\[
\operatorname{majority}(N)=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

| Queue Members | Majority | Failed Members Tolerated While Retaining Majority |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |

With three replicas spread across three nodes/AZs, one member can fail while a 3-member quorum queue commits using 2/3. Yet **having a 3-node cluster does not guarantee every quorum queue was created with 3 replicas**. Inspect each queue's membership and placement individually. In RabbitMQ 4.3+, Khepri metadata also maintains majority across cluster members; **metadata quorum and queue quorum do not always share the exact same member set**.

## 6. Verifying the Cluster Actually Works, Not Just `Pods Running`

```bash
# Kubernetes resource states.
kubectl -n messaging get pods -o wide
kubectl -n messaging get sts,svc,pvc
kubectl -n messaging describe rabbitmqcluster orders-rmq

# Logs for RabbitMQ node 0 and the operator.
kubectl -n messaging logs orders-rmq-server-0 --tail=100
kubectl -n rabbitmq-system logs \
  deployment/rabbitmq-cluster-operator --tail=100

# Run RabbitMQ diagnostics inside a node Pod.
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics cluster_status
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics status

# Is storage bound properly?
kubectl -n messaging get pvc -o wide
```

**Why are these checks distinct?**

- `Pod READY 1/1` reflects configured Kubernetes probes; **it does not prove** producers get confirms and consumers finish business commits.
- `rabbitmq-diagnostics cluster_status` checks node membership and running nodes from one node's perspective. During partitions, inspect **multiple nodes** if needed.
- `pvc Bound` confirms volume attachment, **not** sufficient disk IOPS or valid backups.
- `rabbitmq-diagnostics status` and logs reveal Erlang nodenames, configs, alarms, and boot failures.
- `RabbitmqCluster` status reflects operator reconciliation conditions, yet operator health does not replace checking queue leaders/members/quorum.

### Services Have Distinct Purposes

```text
orders-rmq.messaging.svc.cluster.local
  -> Client Service (ClusterIP), for AMQP/Management/Metrics

orders-rmq-nodes.messaging.svc.cluster.local
  -> Headless Service supporting node identities/peer discovery

orders-rmq-server-0.orders-rmq-nodes.messaging.svc.cluster.local
  -> DNS for one specific RabbitMQ Pod
```

Normal applications should connect via the **client Service**, never hardcoding `orders-rmq-server-0`'s IP. Direct Pod DNS is occasionally useful when debugging leaders/members or networking. A Kubernetes Service provides **TCP routing**, not broker-aware failover or a guarantee of queue quorum majority.

### Checking `quorumStatus` Before Maintenance

Current Cluster Operator releases expose `status.quorumStatus` to help assess quorum health, especially prior to rolling restarts/upgrades:

```bash
kubectl -n messaging get rabbitmqcluster orders-rmq \
  -o jsonpath='{.status.quorumStatus}'
```

For Operator versions supporting this field, official docs list typical values:

| `quorumStatus` Value | Operational Interpretation |
| --- | --- |
| `ok` | No quorum-critical node detected on last check; still verify app/queue SLOs |
| `ok (1 unavailable)` | One node unreachable during collection; investigate before maintenance even if no critical node flagged |
| `quorum-critical: orders-rmq-server-0` | Named node must not be stopped as it would break queue/stream quorum |
| `unavailable` | Could not check nodes or cluster not ready; never treat as safe for maintenance |

This field updates on **reconciliation loops**, not millisecond-by-millisecond in real time; direct queue membership changes via CLI/API may lag behind. Exact values/formatting depend on Operator version. Read the matching "Quorum Status Monitoring" docs before automating against it. **Never assume an empty field or `ok (N unavailable)` means completely healthy.** For critical queues, check directly:

```bash
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-queues quorum_status -p / orders.billing.q
```

The second command applies only once `orders.billing.q` exists in the matching vhost with proper CLI access.

## 7. Connecting Kubernetes Applications to RabbitMQ

### 7.1. Service DNS, AMQP, and Credentials

For `RabbitmqCluster` `orders-rmq` in namespace `messaging`, clients inside the same Kubernetes cluster can use:

```text
Host: orders-rmq.messaging.svc.cluster.local
AMQP port: 5672 when TLS is disabled
AMQPS port: 5671 when TLS is enabled
Management UI/API: 15672 (if HTTP listener enabled)
Metrics: 15692 (if corresponding plugin/config enabled)
```

The Operator creates a default admin `Secret` named `<INSTANCE>-default-user`. For instance, `orders-rmq-default-user` holds `username` and `password` keys, discoverable via CR status:

```bash
kubectl -n messaging get rabbitmqcluster orders-rmq \
  -o jsonpath='{.status.defaultUser.secretReference.name}'

kubectl -n messaging get secret orders-rmq-default-user
```

**Never print passwords in shared terminals, CI logs, tickets, or screenshots.** Kubernetes Secrets are usually **base64-encoded**, not encrypted end-to-end by default. Production clusters require encryption at rest, RBAC, a secret store, and rotation.

### 7.2. Accessing Management UI in a Lab

```bash
# Open a tunnel bound to loopback only on the workstation running kubectl.
kubectl -n messaging port-forward \
  service/orders-rmq 15672:15672 \
  --address 127.0.0.1
```

Then open `http://127.0.0.1:15672` and sign in using the safely retrieved bootstrap admin credentials. Port-forwarding is for **authorized lab/debugging only**, not public access. If TLS is enabled and the non-TLS management listener is disabled, forward the actual HTTPS port per Service/config rather than probing a disabled HTTP port.

### 7.3. Application Accounts vs. Admin Accounts

Do not reuse `orders-rmq-default-user` for Order Service or Billing Service because its privileges are far too broad. Production model:

- `orders_pub`: **write** permission on allowed orders exchanges only, no cluster/vhost admin.
- `billing_consumer`: **read** on billing queue, plus limited configure only if the app truly owns declarations.
- Vhosts like `/orders` to isolate environments/domains.
- Credentials stored in Kubernetes Secrets/external secret managers and injected per ServiceAccount.
- Queues/exchanges/bindings managed centrally by **Topology Operator or IaC**, so runtime apps may need zero `configure` rights.
- RabbitMQ permissions are **`configure/write/read` regexes** per resource; test exact patterns against real AMQP operations.

Example Spring Boot config running in-cluster (non-TLS lab app; app user and permissions must be created beforehand):

```yaml
spring:
  rabbitmq:
    host: orders-rmq.messaging.svc.cluster.local
    port: 5672
    username: ${RABBITMQ_APP_USERNAME}
    password: ${RABBITMQ_APP_PASSWORD}
    virtual-host: /orders
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
```

When switching to TLS, configure Spring Boot SSL per your version, CA truststore, and **hostname verification**; typically keep host `orders-rmq.messaging.svc.cluster.local` and port `5671`. Never just change the port and disable certificate validation. Java Client recovery/reconnect **does not automatically replay in-flight messages exactly once**; producers need outbox/confirm correlation and consumers need idempotency.

### 7.4. Example Kubernetes Deployment Referencing an App Secret

Assuming platform admins provisioned Kubernetes Secret `orders-rmq-app-credentials` containing `username` and `password` keys for the **application account**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-worker
  namespace: messaging
spec:
  replicas: 2
  selector:
    matchLabels:
      app: billing-worker
  template:
    metadata:
      labels:
        app: billing-worker
    spec:
      containers:
        - name: billing
          image: registry.example.internal/billing-worker:1.0.0
          env:
            - name: SPRING_RABBITMQ_HOST
              value: orders-rmq.messaging.svc.cluster.local
            - name: SPRING_RABBITMQ_PORT
              value: "5672"
            - name: SPRING_RABBITMQ_VIRTUAL_HOST
              value: /orders
            - name: SPRING_RABBITMQ_USERNAME
              valueFrom:
                secretKeyRef:
                  name: orders-rmq-app-credentials
                  key: username
            - name: SPRING_RABBITMQ_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-rmq-app-credentials
                  key: password
```

`registry.example.internal/billing-worker:1.0.0` is a **placeholder image**, not a real published image. Both Secret and image must exist before applying, alongside real business handlers, retries/ACKs, and app liveness/readiness probes. In a different namespace, the Secret normally must live in the **Pod's own namespace**; `secretKeyRef` cannot directly reference a Secret inside namespace `messaging` from another namespace.

## 8. Securing TLS, Cookies, and Inter-Node Traffic

### 8.1. Enabling Client-Server TLS

For clients to connect over TLS, create a `tls-secret` in the **same namespace** holding `tls.crt` and `tls.key`; the certificate's Subject Alternative Names must match the DNS names clients use.

```bash
# Lab example only, using a validly issued PEM cert.
kubectl -n messaging create secret tls orders-rmq-tls \
  --cert=server.pem --key=server-key.pem
```

This snippet is **added inside `spec`** of the existing `RabbitmqCluster`, not applied as a separate CR:

```yaml
spec:
  tls:
    secretName: orders-rmq-tls
    disableNonTLSListeners: true
```

**Important:** setting `spec.tls.secretName` alone usually **does not disable** non-TLS listeners. `disableNonTLSListeners: true` explicitly stops accepting non-TLS clients. Once enabled, clients must connect over AMQPS/TLS and trust the CA; migrate clients beforehand to prevent an outage. Whether Management/API ports switch to HTTPS must be checked against your exact Operator/RabbitMQ versions. <https://www.rabbitmq.com/kubernetes/operator/using-operator>

### 8.2. TLS SANs Must Match Kubernetes DNS

For `orders-rmq` in namespace `messaging` with cluster domain `cluster.local`, needed SANs typically include:

```text
orders-rmq.messaging.svc.cluster.local
*.orders-rmq-nodes.messaging.svc.cluster.local

If not using a wildcard:
orders-rmq-server-0.orders-rmq-nodes.messaging.svc.cluster.local
orders-rmq-server-1.orders-rmq-nodes.messaging.svc.cluster.local
orders-rmq-server-2.orders-rmq-nodes.messaging.svc.cluster.local
```

If exposing via NodePort/LoadBalancer, SANs must include the **actual hostname/IP** clients verify against. Never use `trustAll` or `verify_none` in production to bypass hostname mismatches.

### 8.3. mTLS for Clients and Inter-Node Traffic

If RabbitMQ must **verify client certificates**:

- Create a CA Secret holding key `ca.crt`.
- Point `spec.tls.caSecretName` to that Secret.
- Require peer certificates with `ssl_options.fail_if_no_peer_cert = true` in `additionalConfig` alongside a proper verify policy.
- Check user authentication/authorization, as mTLS encryption/cert verification does not automatically replace all RabbitMQ ACLs.

On Operator versions supporting **automated inter-node mTLS**, you can set `spec.tls.interNode.enabled: true` and `issuerRef` pointing to a suitable cert-manager Issuer/ClusterIssuer. That feature also requires the **cert-manager CSI driver** and a **CA-capable issuer**; per current docs, SelfSigned/ACME Issuers do not provide a CA chain usable for inter-node verification. **Never flip just one field in production** without installing dependencies and testing Pod join/scaling in a lab.

### 8.4. Cluster Internal Traffic Differs from AMQP Ports

RabbitMQ peer discovery and Erlang distribution need **Pod ↔ Pod** traffic. Common ports include Erlang Port Mapper Daemon (EPMD, `4369`), Erlang distribution (`25672` in typical configs), and other cluster ports used by server/node plugins. Overly strict Kubernetes NetworkPolicies can let AMQP clients reach `5672` on one Pod while the RabbitMQ cluster **cannot join or partitions**.

Production NetworkPolicies should therefore separate:

1. **Intra-cluster traffic:** between RabbitMQ Pods on exact ports from `rabbitmq-diagnostics listeners`/operator config.
2. **Application ingress:** only authorized namespaces/Pods reaching AMQP(S) `5671/5672`.
3. **Management/metrics:** admin/monitoring namespaces only.
4. **Required egress:** DNS, Kubernetes API/peer discovery, certificate/secret systems if used by Operator/Pods.

Never copy an untested "deny all" policy. Verify Pod-to-Pod connectivity and `cluster_status` after applying.

## 9. Messaging Topology Operator: Declaring Exchanges, Queues, and Bindings via CRs

The Cluster Operator makes the **broker serviceable**; applications still need topology. When using the Messaging Topology Operator, install it per its own guide and verify CRDs `exchanges.rabbitmq.com`, `queues.rabbitmq.com`, and `bindings.rabbitmq.com` exist:

```bash
kubectl get crd exchanges.rabbitmq.com
kubectl get crd queues.rabbitmq.com
kubectl get crd bindings.rabbitmq.com
```

**If not installed**, CRD checks fail and applying `Exchange/Queue/Binding` fails—do not mistake that for a Cluster Operator bug. Install the Topology Operator using a **version-pinned** official release manifest rather than inventing CRDs by hand.

### 9.1. Three CRs for a Simple Flow

Topology Operator resources reside in the same `messaging` namespace as `RabbitmqCluster` and reference `orders-rmq`. Lab example in default vhost `/`:

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Exchange
metadata:
  name: orders-events
  namespace: messaging
spec:
  name: orders.events
  type: topic
  durable: true
  rabbitmqClusterReference:
    name: orders-rmq
---
apiVersion: rabbitmq.com/v1beta1
kind: Queue
metadata:
  name: orders-billing
  namespace: messaging
spec:
  name: orders.billing.q
  durable: true
  autoDelete: false
  rabbitmqClusterReference:
    name: orders-rmq
---
apiVersion: rabbitmq.com/v1beta1
kind: Binding
metadata:
  name: orders-created-to-billing
  namespace: messaging
spec:
  source: orders.events
  destination: orders.billing.q
  destinationType: queue
  routingKey: orders.created
  rabbitmqClusterReference:
    name: orders-rmq
```

**Queue type warning:** the `Queue` example above does not specify `quorum`; it uses the vhost/cluster default queue type—**do not assume you got a quorum queue**. In production, set `type: quorum` explicitly per API/version and inspect actual queue types, or declare via Spring AMQP `QueueBuilder.durable(...).quorum()`/supported operator arguments per contract. Queue type and several arguments are **immutable** after creation; you cannot switch classic→quorum by redeclaring the same name.

### 9.2. Cross-Checking Real Topology

```bash
kubectl -n messaging get exchanges,queues,bindings
kubectl -n messaging describe exchange orders-events
kubectl -n messaging describe queue orders-billing
kubectl -n messaging describe binding orders-created-to-billing

kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmqctl list_queues -p / name type messages consumers
```

`RabbitmqCluster` and topology CRDs share group `rabbitmq.com/v1beta1` yet **are managed by separate controllers**. If the Topology Operator hits errors talking to Management API, RabbitMQ Pods can still show `Running`. Inspect status conditions/events and logs of the **Topology Operator**, not just `rabbitmq-cluster-operator`.

### 9.3. Separate Vhosts/Users/Permissions, Avoid Default Admin

Production should declare `Vhost`, `User`, and `Permission` CRs with least privilege and keep credentials out of plaintext Git manifests. In current Topology Operator versions, Secrets referenced by CRs may require label `rabbitmq.com/topology-operator: "true"`; cross-namespace topology also requires explicit annotations/allowlists. **Read your Topology Operator version's docs** before configuring.

If a Spring Boot app auto-declares queues/exchanges via `RabbitAdmin`, choose **one ownership model**: either platform/GitOps owns topology, or the app declares it under strict control. Two sources declaring conflicting queue types/arguments trigger `PRECONDITION_FAILED` on the channel, especially across classic/quorum or durable/autoDelete mismatches.

## 10. High Availability: Anti-Affinity, Availability Zones, and PodDisruptionBudget

### 10.1. Three Pods on One Node Are Not Three Failure Domains

Without constraints, the Kubernetes scheduler may pack multiple Pods onto one worker node. If that host fails, multiple RabbitMQ replicas die together, stripping quorum even with `replicas: 3`.

```mermaid
flowchart LR
    subgraph BAD["Avoid: all three Pods on one host"]
      HOST["worker-1"] --> A["rabbit-0"]
      HOST --> B["rabbit-1"]
      HOST --> C["rabbit-2"]
    end
    subgraph GOOD["Recommended: three independent failure domains"]
      Z1["zone-a / worker-1"] --> P0["rabbit-0"]
      Z2["zone-b / worker-2"] --> P1["rabbit-1"]
      Z3["zone-c / worker-3"] --> P2["rabbit-2"]
    end
```

**Placement is an availability decision.** If an AZ hosting two RabbitMQ Pods fails, a three-member queue across those three Pods loses 2/3 and stops committing. Surviving any single-AZ outage requires spreading members so no single AZ holds a majority of any queue's members.

### 10.2. Example Anti-Affinity in `RabbitmqCluster` Spec

Add inside `spec` of CR `orders-rmq`:

```yaml
spec:
  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector:
            matchLabels:
              app.kubernetes.io/name: orders-rmq
          topologyKey: kubernetes.io/hostname
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 100
          podAffinityTerm:
            labelSelector:
              matchLabels:
                app.kubernetes.io/name: orders-rmq
            topologyKey: topology.kubernetes.io/zone
```

`requiredDuringScheduling...` on `kubernetes.io/hostname` keeps Pods off the same node; on a cluster with only two schedulable worker nodes, the third Pod stays **`Pending`** rather than breaking the rule. `preferred...` on zone is only a **preference**, not a hard guarantee of three distinct AZs. If RPO/RTO mandates single-AZ survivability, enforce stricter constraints using `topologySpreadConstraints` or Operator-supported scheduling policies and verify actual Pod placement afterward.

Do not paste required anti-affinity onto a single-node test cluster and blame the Operator when Pods stay `Pending`. Check `kubectl describe pod` to see insufficient nodes, taints, resources, or PV zones.

### 10.3. What Does a `PodDisruptionBudget` Protect?

A Kubernetes **`PodDisruptionBudget` (PDB)** caps how many Pods can be stopped concurrently during **voluntary disruptions** like `kubectl drain`. Example for `orders-rmq`:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-rmq-pdb
  namespace: messaging
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-rmq
```

```bash
kubectl apply -f rabbitmq-pdb.yaml
kubectl -n messaging get pdb orders-rmq-pdb
kubectl -n messaging describe pdb orders-rmq-pdb
```

**Do not misunderstand PDB limits:**

- PDB **does not save** Pods from host crashes, disk failures, network partitions, or `kubectl delete pod --force` bypassing the Eviction API.
- PDB does not replace **quorum queue replication**; three Running Pods do not ensure a queue has three members.
- PDB can make `kubectl drain` **wait**, which is how it protects voluntary maintenance.
- PDB tracks **Pod readiness**, unaware whether queue leaders/metadata quorum are healthy. Always check `quorumStatus` and quorum queues before maintenance.
- If the Cluster Operator/StatefulSet is rolling, coordinate all other Pod stops; never drain two worker nodes in parallel.

### 10.4. Quorum Queue Membership vs. Node Count

A three-node RabbitMQ cluster should pair with three-member quorum queues for critical data, explicitly declaring **queue type** and verifying members. Spring AMQP example:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;

@Bean
Queue billingQuorumQueue() {
    return QueueBuilder.durable("orders.billing.q")
            .quorum()
            .build();
}
```

**Create only in the right vhost when the queue does not yet exist.** If a classic queue already exists with that name, redeclaring `quorum` throws a precondition error; use a dedicated migration runbook. Replica placement, `x-quorum-initial-group-size`, and auto-grow/membership management depend on RabbitMQ version and are not automatically inferred from `RabbitmqCluster.spec.replicas`.

## 11. Storage, Resource Limits, and Data Recoverability

### 11.1. Each Pod Gets Its Own PersistentVolumeClaim

`RabbitmqCluster.spec.persistence.storage: 20Gi` requests one PVC per RabbitMQ node, not one volume shared across three Pods. The StatefulSet creates identity-bound claims and reattaches them when the matching Pod returns.

```text
RabbitMQ server-0 → PVC-0 → PV-0
RabbitMQ server-1 → PVC-1 → PV-1
RabbitMQ server-2 → PVC-2 → PV-2
```

**`PVC Bound` does not equal safe data:** disks can fail, reclaim policies can wipe volumes on release, crash-consistent snapshots may miss cluster-wide consistency, or a zonal PVC cannot mount in another AZ.

### 11.2. What Storage Planning Must Include

- Capacity for message bodies, Raft logs/segments, metadata, disk indexes, and overhead.
- Peak backlog: ingress exceeding consumer ACK rates, multiplied by **copies across quorum members**.
- Volume IOPS, p95/p99 latency, and throttling behavior (e.g., cloud block storage).
- StorageClass `volumeBindingMode`, zone topology, reclaim policy, and online expansion support.
- Retention/TTL/DLX; never let poison queues grow endlessly just because PVCs exist.
- Disk free alarm thresholds and headroom, since RabbitMQ blocks publishers when free disk drops.
- Restore tests: snapshots/backups must have a **verified restore procedure** in an isolated environment.

### 11.3. Never Confuse Replicas with Backups

Quorum queue replication tolerates member failures yet **is not a backup**. Deleting a queue, deleting a vhost, publishing corrupt data, overly short TTLs, or bad policies can affect every replica at once. Separate data protection into:

1. **RabbitMQ definitions:** exchanges, queues, bindings, vhosts, and users/policies versioned via GitOps/Topology Operator.
2. **Message recovery:** for critical business data, maintain an independent **outbox/event store/replay source**; RabbitMQ is not the "sole permanent copy."
3. **Infrastructure state:** VolumeSnapshots/backups supported by RabbitMQ and your storage backend, coordinated across cluster state if needed.
4. **Recovery drills:** simulate Pod/PVC loss in a lab and verify data consistency/quorum—do not treat a "Backup Job Succeeded" screenshot as proof.
5. **RPO/RTO:** measured for both broker availability and business event processing.

**Specifically:** never copy/graft Mnesia/Raft folders from an arbitrary PVC onto a different cluster as a default "recovery." Node IDs, Erlang cookies, cluster membership, and version compatibility matter; getting them wrong loses data or prevents startup.

### 11.4. CPU/RAM: Why Not Cap Right Against Container Limits?

RabbitMQ runs on the Erlang VM with its own memory accounting, garbage collection, and buffering; resident memory can exceed internal estimates during bursts. The Cluster Operator computes **memory headroom** per Operator version. Setting memory limits too tightly lets Kubernetes `OOMKilled` fire before broker flow control can throttle publishers.

Measure:

| Metric | Consequence When Exceeded | Intervention |
| --- | --- | --- |
| Container RSS / memory limit | OOM kill / restart loop | Increase RAM with justification, drain backlog, tune watermark |
| CPU saturation / throttling | Confirm/ACK latency spikes, slow scheduler | Tune resource requests/limits, workload, and topology |
| Disk free / disk alarm | Publishers blocked | Expand capacity, drain valid backlog, audit TTL/DLQ |
| Volume IOPS latency | Slow Raft commits/confirms | Upgrade storage class, reduce write pressure |
| Network RTT/loss | Frequent leader elections/reconnects | Inspect CNI/AZ, adjust network topology |
| Queue Ready/Unacked | Producer outpaces consumer capacity | Apply backpressure, scale consumers within downstream headroom |

**Never blindly tweak** `vm_memory_high_watermark` or `disk_free_limit` to silence warnings. They protect the broker; address the pressure source and inspect Operator-generated configs before overriding.

## 12. Startup/Readiness/Liveness, Graceful Shutdown, and Maintenance

### 12.1. `Pod Running` Differs from Actually Ready

Kubernetes probes determine when Pods turn Ready or restart:

- **Startup probe:** grants RabbitMQ time to boot/recover the cluster before liveness kicks in.
- **Readiness probe:** lets Kubernetes decide whether the Pod takes traffic via Services.
- **Liveness probe:** detects broken processes, yet overly sensitive configs create restart loops during slow disk or quorum recovery.

Operator-generated checks and behavior evolve across releases. For instance, Operator 2.22+ defaults to a startup probe hitting Management API `/api/health/checks/reached-target-cluster-size` when the RabbitMQ version supports it. Older RabbitMQ versions use the documented legacy startup probe annotation—**never copy that annotation blindly onto every cluster**. <https://www.rabbitmq.com/kubernetes/operator/using-operator>

**Never assume a passing TCP ping on 5672 proves quorum is healthy.** A Pod can accept TCP connections while a specific queue lacks a leader or majority.

### 12.2. Graceful Termination and Quorum-Critical Nodes

The Cluster Operator configures `lifecycle/preStop` hooks on RabbitMQ Pods; check whether stopping a node is safe for quorum queues via:

```bash
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics check_if_node_is_quorum_critical
```

If the node is **quorum critical** for any queue, stopping it makes that queue unavailable. This matters during `kubectl drain`, K8s node upgrades, RabbitMQ rolling upgrades, or storage migrations.

`spec.terminationGracePeriodSeconds` is supported by the Operator, yet **never slash it arbitrarily to a few seconds** in production: graceful shutdown may need time for quorum checks, state flushes, and member catch-up. Overly long periods can also stall rollouts when quorum is already lost; keep an Operator-version-specific runbook.

### 12.3. Controlled Lab Node Drain Procedure

1. Check `status.quorumStatus` and `rabbitmq-queues quorum_status` for critical queues.
2. Check PDB has adequate `disruptionsAllowed` and no other rolling restart is underway.
3. Confirm the remaining two RabbitMQ Pods run on separate hosts/AZs with enough queue members for majority.
4. **In the lab only**, run `kubectl drain <worker-node> --ignore-daemonsets` with proper privileges; watch PDB/eviction.
5. Verify publisher confirms resume/recover after leader election and consumer redelivery/idempotency holds.
6. Run `kubectl uncordon <worker-node>`, then inspect Pod placement and Raft catch-up.

Never run drains in production merely to experiment; wait for a maintenance window with a rollback plan. If the PDB blocks drain to protect quorum, **never bypass PDB and force-delete Pods** without evaluating data impact.

## 13. Observability in Kubernetes: Monitor Both Broker and Operator

The RabbitMQ Cluster Operator typically enables `rabbitmq_prometheus`, `rabbitmq_management`, and `rabbitmq_peer_discovery_k8s` by default. Yet **enabled plugins** do not mean Prometheus is already scraping them.

### 13.1. Separate Metric Streams

```mermaid
flowchart LR
    N0["RabbitMQ Pod 0<br/>:15692/metrics"] --> PROM["Prometheus"]
    N1["RabbitMQ Pod 1<br/>:15692/metrics"] --> PROM
    N2["RabbitMQ Pod 2<br/>:15692/metrics"] --> PROM
    OP["Cluster Operator<br/>metrics"] --> PROM
    APP["Spring Boot Actuator<br/>:8080/actuator/prometheus"] --> PROM
    PROM --> G["Grafana"]
    PROM --> A["Alertmanager / on-call"]
```

Prometheus should scrape **each RabbitMQ Pod/node**, not a single load-balanced Service hitting random nodes. Monitor Operator metrics/logs for reconciliation errors and broker metrics for true RabbitMQ health.

### 13.2. Prometheus Operator (If Installed)

If your Kubernetes cluster runs Prometheus Operator, it provides `ServiceMonitor`/`PodMonitor` CRDs. Check first:

```bash
kubectl get crd servicemonitors.monitoring.coreos.com
kubectl get crd podmonitors.monitoring.coreos.com
```

RabbitMQ publishes an official ServiceMonitor manifest:

```bash
# Run only in labs/clusters with Prometheus Operator and
# using an admin-approved pinned release/version.
kubectl apply -f \
  https://raw.githubusercontent.com/rabbitmq/cluster-operator/main/observability/prometheus/monitors/rabbitmq-servicemonitor.yml
```

**Production:** pin the manifest to a commit/tag and check namespaces/selectors/RBAC before applying. If your Prometheus CR uses `serviceMonitorSelector` or `serviceMonitorNamespaceSelector`, labels/namespaces on the ServiceMonitor must match or Prometheus **will not scrape** even after creation.

### 13.3. Minimum Dashboards and Alerts

| Dashboard / Metric | Operational Question |
| --- | --- |
| `RabbitmqCluster.status.quorumStatus` | Is it safe to modify/restart a node? |
| Pod ready/restarts/`OOMKilled`/PVC `Pending` | Are there K8s scheduling/storage/lifecycle failures? |
| RabbitMQ `messages_ready`, `messages_unacked`, `messages` | What are backlog and in-flight delivery counts? |
| Publisher confirms/returns/NACKs/timeouts | Are messages accepted and routed properly? |
| Consumer ACK/redelivery rate | Are handlers progressing or stuck in retry loops? |
| Quorum leader/member status and Raft metrics | Do critical queues have majority? |
| Node memory, disk alarms, flow control | Is the broker blocking publishers? |
| Operator reconcile errors | Is desired state applying cleanly? |
| Spring handler p95/p99/outbox oldest age | Are business SLOs met or lagging? |

**Never use a single gauge like Pods Ready=3/3 to conclude the system processes work properly.** Publishes can be unroutable, classic queues un-replicated, or consumers crashing between DB commit and ACK. Combine application metrics with event ID reconciliation.

## 14. Config Updates, Upgrades, and Scaling

### 14.1. Update the `RabbitmqCluster` CR Instead of Editing StatefulSet

When updating resources/replicas/image/config:

```bash
# Edit rabbitmqcluster.yaml in GitOps source.
kubectl apply -f rabbitmqcluster.yaml

# Observe reconciliation and rollout.
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
kubectl -n messaging rollout status statefulset/orders-rmq-server
kubectl -n messaging get pods -o wide
```

Some fields cannot change safely once the cluster holds data. Never treat `kubectl apply` success as proof RabbitMQ finished upgrading or migrating; watch Pods, cluster status, quorum, and applications.

### 14.2. Upgrading Operator vs. Upgrading RabbitMQ Server

| Task | Primary Action | Risks and Verification |
| --- | --- | --- |
| **Upgrade Cluster Operator** | Apply pinned manifest for new Operator version | CRDs/controller change; some releases trigger rolling restarts of server Pods |
| **Upgrade RabbitMQ server** | Update `spec.image` or follow Operator version flow | Check upgrade path, feature flags, rolling order, compatibility |
| **Update RabbitMQ config** | `spec.rabbitmq.additionalConfig` | Some keys need restarts; avoid clashing with operator-generated settings |
| **Update resources** | `spec.resources` | Alters Pod template → rolling rollout; tight limits cause OOM |
| **Update storage** | `spec.persistence` and StorageClass/PVC policies | Check PVC resize support, zone binding; StorageClass rarely changes in-place |

RabbitMQ's "Upgrading Operators" guide notes that Operator upgrades usually update manifests cleanly, yet **certain releases trigger rolling restarts of `RabbitmqCluster` Pods**. Read release notes beforehand, pick a maintenance window, and watch quorum. <https://www.rabbitmq.com/kubernetes/operator/upgrade-operator>

### 14.3. Rolling Upgrades Need Readiness/Quorum Gates

A sound procedure:

1. Snapshot app/broker state: queues, members, lag, confirmations, running versions.
2. Verify backups/definitions/outbox and rollback plan are usable.
3. Check `status.quorumStatus`, PDB, and verify zero network partitions.
4. Follow a **supported upgrade path** per RabbitMQ and Operator release notes; never skip required intermediate versions.
5. Apply one change at a time via GitOps; do not scale/drain other nodes concurrently.
6. Monitor StatefulSet rollout, RabbitMQ logs, queue leader elections, and member catch-up.
7. Verify publisher confirm latency, mandatory returns, consumer ACK/redelivery, and business SLOs.
8. Proceed only after applications and queue quorum stabilize.

**Never assume an image downgrade is always a safe rollback.** RabbitMQ metadata/log formats, feature flags, or internal schemas may have upgraded; roll back via documented procedures and backups—never mount an older image onto upgraded PVCs blindly.

### 14.4. Scaling RabbitMQ vs. Scaling Consumers

**Scaling RabbitMQ nodes** via `RabbitmqCluster.spec.replicas` impacts cluster metadata, peer discovery, storage, and quorum membership. **Scaling consumers** via app `Deployment/HPA` only adds delivery workers; those are two completely separate layers.

The Cluster Operator restricts **scaling down** depending on version; current docs emphasize you cannot arbitrarily shrink `replicas` (some versions allow scaling to zero and back to the previous count). Shrinking 5 broker nodes down to 3 **must not** be done by dropping `replicas` and deleting PVCs. Follow cluster membership/queue-member shrink runbooks evaluating quorum loss and Operator support.

Adding new nodes **does not automatically** increase replica counts on existing quorum queues. Inspect `rabbitmq-queues quorum_status` and membership docs before assuming fault tolerance actually increased.

### 14.5. When to Choose Multiple RabbitMQ Clusters Over One Cross-Region Cluster

A RabbitMQ cluster needs reliable, low-latency inter-node links; stretching one cluster across a WAN risks Raft leader churn, network partitions, and confirm p99 spikes. Across independent network regions, prefer **Federation** or **Shovel** between separate RabbitMQ clusters, combined with durable outboxes, idempotency, and eventual consistency. Federation/Shovel **are not** cross-region quorum replication.

## 15. Troubleshooting: From Kubernetes Down to RabbitMQ

When a RabbitMQ instance on Kubernetes becomes unavailable, investigate in order: **Kubernetes scheduling/storage → Operator reconciliation → RabbitMQ cluster → queue/quorum → application**. Never stare only at Pod logs or open the Management UI alone.

| Symptom | Common Causes | Check | Controlled Fix |
| --- | --- | --- | --- |
| `no matches for kind RabbitmqCluster` | CRD missing or wrong cluster/context | `kubectl get crd rabbitmqclusters.rabbitmq.com` | Install matching Operator, check permissions and context |
| Operator Pod `CrashLoopBackOff` | Config/RBAC/cert-manager/webhook/dependency | `kubectl -n rabbitmq-system logs deployment/rabbitmq-cluster-operator` | Follow release notes/dependencies; never delete CRD blindly |
| `RabbitmqCluster` creates no StatefulSet | Operator not reconciling, namespace/RBAC error, or invalid CR | `kubectl describe rabbitmqcluster`, events | Fix CR validation, operator permissions |
| RabbitMQ Pod `Pending` | Lack of CPU/RAM/nodes, tight anti-affinity, taints | `kubectl describe pod`, nodes/taints | Provision nodes/resources or tune placement intentionally |
| PVC stuck `Pending` | No default StorageClass, PV provisioning failed, quota full | `kubectl get pvc,sc`, `describe pvc` | Pick valid StorageClass, inspect CSI/storage quota |
| Pod stuck `ContainerCreating` | Image pull/volume attach/DNS/secret | `describe pod`, events, `imagePullSecrets` | Fix registry access, CSI/secret issues |
| Pod `CrashLoopBackOff` | OOM, invalid RabbitMQ config, disk state, TLS/cookie, node name | `kubectl logs --previous`, `describe pod` | Fix config/resources; keep PVC to recover |
| `OOMKilled` | Low memory limit, huge backlog, VM overhead | Pod `lastState`, node RAM, memory metrics | Tune resources/flow/backlog; never lower memory watermark blindly |
| Pod Ready yet `cluster_status` shows one node | Peer discovery broken, DNS/network policy/Erlang ports | `cluster_status` across Pods, logs, DNS | Fix headless Service/DNS/NetworkPolicies |
| Node names changed after restart | Hostname/cluster domain/PVC identity or bad override | StatefulSet/Pod DNS, logs, cluster membership | Restore proper identity; never default to `force_reset` |
| `ACCESS_REFUSED` on app connect | Bad user/vhost/permissions/Secret | Broker auth logs, topology CR status, app config | Grant least-privilege permissions, verify secret ref |
| Client timeouts despite ready Service endpoints | Queue lacks leader/quorum, TLS/cert issue, broker blocked | Queue quorum, disk/memory alarms, client logs | Restore majority, fix TLS/alarms instead of hot retries |
| TLS handshake fails | Certificate lacks Service DNS SAN, untrusted CA | Client TLS logs, Secret SAN, Service DNS | Reissue cert with right SAN; never disable verification |
| Topology CR `Ready=False` | Topology Operator cannot reach Management API or queue args conflict | `describe queue/exchange`, operator logs | Fix permissions, TLS, queue contract; never delete queue holding data |
| `PRECONDITION_FAILED` declaring queue | Durable/type/x-arguments mismatch existing queue | `list_queues name type arguments` | Plan explicit migration; do not force redeclare |
| PDB blocks `kubectl drain` | Insufficient healthy Pods/`disruptionsAllowed` | `kubectl describe pdb`, `quorumStatus` | Recover Pod/quorum first; never force-delete |
| Rolling upgrade hangs | Pod unready, quorum-critical check, slow disk | StatefulSet rollout, logs, `quorumStatus` | Pause other actions, resolve root cause |
| Metrics missing | Prometheus plugin/ServiceMonitor selector/network access | `curl :15692/metrics` from monitoring network, Targets | Fix scraping; never open public ports |
| Quorum queue unavailable while 2/3 Pods `Running` | Queue members not across all three Pods, partition, or other leader | `rabbitmq-queues quorum_status` | Inspect members and Raft, restore network/quorum |
| Ready backlog rises after rolling restart | Consumer reconnects, redeliveries, broker failover | Ack/redelivery rates, app retries, quorum status | Backoff, idempotency, inspect DB/throttling |
| Messages "disappeared" after queue CR deletion | Default Topology Operator deletion policy deletes resource | GitOps diff, Queue CR status/events | Halt changes, reconcile outbox/backups |

### 15.1. Safe Diagnostic Command Bundle

```bash
# 1. K8s: desired vs. actual state.
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
kubectl -n messaging get pods,sts,svc,pvc -o wide

# 2. Scheduling/PVC/events.
kubectl -n messaging describe pod orders-rmq-server-0
kubectl -n messaging get events --sort-by='.lastTimestamp'
kubectl -n messaging describe pvc

# 3. RabbitMQ boot logs, including prior restart.
kubectl -n messaging logs orders-rmq-server-0 --tail=200
kubectl -n messaging logs orders-rmq-server-0 \
  --previous --tail=200

# 4. Operator logs / reconciliation.
kubectl -n rabbitmq-system logs \
  deployment/rabbitmq-cluster-operator --tail=200

# 5. RabbitMQ cluster/quorum.
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics cluster_status
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics alarms
```

`--previous` may return an error if the Pod has never restarted; that is normal. `rabbitmq-diagnostics alarms` checks the queried node; in a cluster you may need to inspect multiple nodes. Never leak secrets when sharing logs.

### 15.2. Four Easily Confused Failure Categories

**Category 1 — Kubernetes failed first:** Pod `Pending`/PVC `Pending`, image pull failures, node taints. RabbitMQ never even had a chance to start; do not debug exchanges/bindings yet.

**Category 2 — RabbitMQ runs, yet cluster cannot form:** headless DNS, Erlang cookie mismatch, blocked inter-node ports, peer discovery permissions. Port 5672 might respond on one node without having a healthy cluster.

**Category 3 — Cluster healthy, yet queue unavailable:** queue missing/unroutable, quorum queue member set lacks majority, DLQ/policy, queue type mismatch. Inspect queue-specific status.

**Category 4 — Broker/queue healthy, yet business flow fails:** producer disabled mandatory returns, confirm timeout `UNKNOWN`, consumer commit errors, ACK before DB commit, retry loops. Inspect outbox/inbox metrics and app logs.

## 16. Hands-On Labs on a Kubernetes Lab Cluster

> Perform fault injection and delete/stop actions strictly on **lab clusters/namespaces**, never directly in production. On a single-node lab cluster, complete deployment/observability exercises first; HA, AZ failures, and quorum labs require multiple real worker nodes.

### Exercise 1 — Install the Operator and Verify the CRD

**Task:** install a compatible Cluster Operator release; check Deployment `rabbitmq-cluster-operator` in `rabbitmq-system` and CRD `rabbitmqclusters.rabbitmq.com`.

**PASS:** Operator Pod healthy, `kubectl explain rabbitmqcluster.spec` prints fields. Explain why installing the Operator alone does not create a broker instance yet.

### Exercise 2 — Create a One-Node Then Three-Node `RabbitmqCluster`

Create lab CR `orders-rmq` with persistence. Observe the StatefulSet, Pod names, and Services. Where three worker nodes and storage exist, start with `replicas: 3` for the HA lab; do not "scale down from 3 to 1" to revert to single-node because scale-down has restrictions.

**PASS:** CR reconciliation finishes, three Pods get stable identities, PVCs are `Bound`, and `cluster_status` lists the nodes.

### Exercise 3 — Compare Client Service and Headless Service

```bash
kubectl -n messaging get svc orders-rmq orders-rmq-nodes -o wide
kubectl -n messaging get endpointslices \
  -l kubernetes.io/service-name=orders-rmq
```

Explain why clients connect to `orders-rmq.messaging.svc.cluster.local` while the headless Service provides stable node names/peer discovery. EndpointSlice selector labels may vary by Kubernetes version; inspect live resources.

### Exercise 4 — Create Exchange, Queue, and Binding with the Topology Operator

Install the **Messaging Topology Operator separately** (if lab permits) and apply the three CRs from section 9. Publish `orders.created` through exchange `orders.events` and consume from `orders.billing.q`.

**PASS:** Queue CR `Ready=True`, broker holds the queue/binding, and delivery succeeds. Intentionally try altering an existing queue/exchange with an incompatible definition to observe `PRECONDITION_FAILED` (only on lab resources containing no real data).

### Exercise 5 — Java/Spring Boot Client Using Service DNS

Run producer/consumer apps in an authorized namespace using an app-specific Secret and `SPRING_RABBITMQ_HOST`. Enable publisher confirms, mandatory returns, and consumer ACK after processing.

**PASS:** producer receives confirm with valid routing, consumer processes then ACKs, and default admin is unused at runtime. Reconcile `eventId` across retries.

### Exercise 6 — Anti-Affinity and Pod Placement

Add `podAntiAffinity` from section 10, apply the CR, and check:

```bash
kubectl -n messaging get pods -o wide
kubectl get nodes --show-labels
```

**PASS:** each RabbitMQ Pod runs on an independent host; zone preference takes effect on multi-AZ clusters. Explain why required hostname anti-affinity leaves a Pod `Pending` when only two worker nodes exist.

### Exercise 7 — PDB and Voluntary Disruption

Create PDB `maxUnavailable: 1`, verify `disruptionsAllowed` while Pods are ready, and in the lab drain one worker node hosting a RabbitMQ Pod. Observe Pod rescheduling, quorum, and Service endpoints; never force-delete when PDB blocks.

**PASS:** two RabbitMQ nodes are never evicted simultaneously during the same voluntary maintenance; publishers/consumers recover properly.

### Exercise 8 — Restarting a Pod and Verifying PVC Retention

In the **lab**, delete one Pod via standard API so StatefulSet recreates it:

```bash
kubectl -n messaging delete pod orders-rmq-server-1
kubectl -n messaging get pod orders-rmq-server-1 -w
```

**PASS:** Pod recreates with the **same identity** and attaches the existing PVC. Never delete the PVC "to test restart," as that tests unrecoverable data loss instead.

### Exercise 9 — Quorum Queue Leader Failover

Create a three-member quorum queue on the lab cluster and check `quorum_status`. Stop the Pod holding the leader per runbook; verify 2/3 majority remains, a new leader is elected, and publish/consume resumes after a reasonable pause.

**PASS:** confirmed messages are not counted as business successes before consumer commit, and redeliveries produce zero duplicate side effects thanks to inbox/idempotency.

### Exercise 10 — Losing Majority in the Lab

On an isolated three-member cluster/quorum queue, isolate two members or sever inter-node networking. Observe publisher timeout/NACK/`UNKNOWN` and queue leader/quorum unavailability. Restore networking and check members catch up.

**PASS:** never declare success while the queue lacks majority; outbox retains unconfirmed events. Never use `reset`, `force_reset`, `forget_cluster_node`, or delete PVCs to force the broker up.

### Exercise 11 — TLS and SANs

Create a lab certificate with SANs for `orders-rmq.messaging.svc.cluster.local` and required Pod DNS names. Apply `spec.tls.secretName`; verify AMQPS with client CA/hostname validation. Enable `disableNonTLSListeners: true` **after** switching clients to TLS.

**PASS:** AMQPS connects and publishes/consumes cleanly; non-TLS AMQP is rejected once disabled.

### Exercise 12 — Controlled NetworkPolicy

In a lab with known RabbitMQ ports, allow the app namespace to access AMQPS and monitoring namespace to scrape metrics while preserving inter-node EPMD/distribution and DNS/Kubernetes API traffic.

**PASS:** authorized app works, unauthorized apps are blocked, RabbitMQ nodes stay clustered, and `cluster_status` remains stable.

### Exercise 13 — Prometheus/Grafana Monitoring Pods & Queues

Enable RabbitMQ plugin/Operator scraping and build panels for Ready/Unacked/Total, consumer counts, ACK/redelivery, disk/RAM, `quorumStatus`, Pod Ready/`OOMKilled`. Stop a consumer in the lab to build a backlog.

**PASS:** dashboard clearly reflects consumer downtime; `up=1` is never mistaken for business health.

### Exercise 14 — Controlled Operator and RabbitMQ Upgrades

Read target release notes, check compatibility and `quorumStatus`, and pin Operator and RabbitMQ image manifests. Make one change at a time, wait for StatefulSet rollout and queue catch-up, and compare metrics before/after.

**PASS:** cluster and apps remain operational, zero event IDs missing after rolling update, and a realistic rollback/restore plan exists instead of banking on image downgrades.

### Exercise 15 — Pending PVC and Pending Resource Constraints

In the lab namespace, reference a nonexistent StorageClass or excessive CPU requests, then inspect Pod/PVC `Pending` states and Events. Restore valid manifests.

**PASS:** clearly separate scheduler/CSI errors from RabbitMQ startup errors without deleting real volumes to "fix" it.

### Exercise 16 — Investigating Topology Operator Errors

Create a `Queue` CR pointing to an invalid `rabbitmqClusterReference.name` or broken policy/credentials. Inspect `kubectl describe queue` and **Messaging Topology Operator** logs instead of Cluster Operator logs.

**PASS:** distinguish the two controllers and fix the CR/credentials without resetting the RabbitMQ broker.

### Exercise 17 — Backup/Restore Drill

Record definitions, outbox source, and queued event IDs in the lab. Take a storage/RabbitMQ-supported snapshot/backup and rehearse **restoring into an isolated environment** per a reviewed runbook. Verify queue/metadata compatibility and business completeness.

**PASS:** documented restore proof, measured RTO/RPO, and a plan for missing/duplicate events. **Never** test backups by running `delete pvc` on a live cluster.

### Exercise 18 — Testing SLOs Across a Broker Node Failure

In a three-node lab, run continuous producer confirms + consumer ACKs. Take one node offline, measure confirm p95/p99, consumer lag, redeliveries, `UNKNOWN` events, and recovery duration. Verify idempotent side effects after reconnect.

**PASS:** real measurements recorded—not just "Pods returned to Ready." Record RTO, RPO, duplicate physical deliveries, and oldest outbox pending age.

## 17. Incident and Rollback Runbook

### A. Before Changes

1. Verify exact **Kubernetes context**, namespace, Operator/RabbitMQ image versions, and owners.
2. Inspect `RabbitmqCluster.spec/status`, `quorumStatus`, PDB, and actual queue member sets.
3. Confirm Services/Secrets/PVCs, monitoring, and cluster DNS work.
4. Check app publisher confirms, consumer ACKs, DLQ/backlog, and outbox lag; record baseline.
5. Verify backups/definitions/replay sources, maintenance window, and tested rollback strategy.
6. Review GitOps diff/CRD compatibility; apply one group of changes at a time.

### B. During Rollout / Incident

1. Watch Operator logs/CR status and StatefulSet rollout; never hand-edit child resources.
2. If Pods stay `Pending`: inspect scheduler/StorageClass/CSI/anti-affinity first.
3. If RabbitMQ node fails boot: inspect logs/config/cookie/DNS/PVC and TLS.
4. If quorum is lost: recover network/members/volumes per runbook; **never force a minority to accept writes**.
5. If publishers time out: mark `UNKNOWN`, keep in durable outbox, avoid retry storms.
6. If consumers see redeliveries: process idempotently by `eventId`, ACK after DB commit.
7. If PDB blocks drain: restore healthy state or adjust maintenance plan—never force-delete.

### C. After Stabilization

1. `cluster_status` consistent across nodes, `quorumStatus` healthy for your version, and queue member majorities intact.
2. PVCs remain `Bound` with zero unexpected recreations/data resets.
3. Producer confirms/mandatory returns/consumer ACKs working; zero client `ACCESS_REFUSED` or TLS errors.
4. Ready/Unacked/DLQ/outbox lag back to baseline; oldest event age within SLO.
5. Reconcile business `eventId` between source outbox and downstream inbox/DB, separating duplicate physical deliveries from duplicate side effects.
6. Document duration, lost/unknown/duplicate attempts, root causes, and resources; update dashboards/alerts/runbooks.

### D. Actions That Must Never Be Treated as Default Rollbacks

- `kubectl delete rabbitmqcluster orders-rmq`: deletes Operator-managed Kubernetes resources causing outage; volume impact depends on storage/ownerReferences/reclaim policies.
- `kubectl delete pvc`: can destroy persisted data, especially with `Delete` reclaim policies.
- `rabbitmqctl reset/force_reset/forget_cluster_node`: modifies/wipes cluster state, risking lost messages/metadata and broken quorum.
- Force-deleting a Pod holding node identity/PVC or bypassing PDB: risks multi-node outages and split-brain assumptions.
- Downgrading the RabbitMQ image to an older version: may fail to read upgraded metadata/log formats.
- Deleting a queue/topology CR just because `Ready=False`: can trigger the Topology Operator to delete the real resource and all its messages.
- Disabling TLS, lowering memory/disk alarms, or opening public ports "to restore connectivity": creates security/data-safety hazards.

In a real disaster with permanent loss of multiple quorum members, follow a specialized recovery runbook with approved data-loss tolerances; standard deployment runbooks **never** automate destructive emergency recovery.

## 18. Production Deployment Checklist

- [ ] Clear ownership: Platform owns `RabbitmqCluster`, Topology Operator/IaC owns exchanges/queues/bindings, apps own business logic.
- [ ] Kubernetes/Operator/RabbitMQ/cert-manager compatibility verified; **images/tags and manifests pinned**.
- [ ] Operator CRDs/RBAC and controllers healthy with zero reconcile errors.
- [ ] Odd RabbitMQ replica count across enough nodes/AZ failure domains to meet RPO/RTO.
- [ ] Anti-affinity/topology spread configured; **actual Pod placement** checked after every rollout.
- [ ] PDB protects voluntary disruptions; maintenance never drains two nodes simultaneously.
- [ ] Each RabbitMQ Pod has its own PVC; StorageClass/PV/CSI matches zones, IOPS, capacity, and reclaim policy.
- [ ] Backups/definitions/source outbox exist; restore rehearsed on an isolated cluster.
- [ ] Resource requests/limits leave Erlang memory headroom; disk/flow-control alarms monitored.
- [ ] Apps use internal `ClusterIP` Service; headless Service handles peer discovery; zero hardcoded Pod IPs.
- [ ] TLS certificate SANs match Service/Pod DNS; client hostname verification enabled.
- [ ] Non-TLS listeners disabled where policy requires after migrating clients first.
- [ ] Secrets/credentials reside in secret store/K8s Secrets with RBAC and encryption at rest; runtime apps never use admin user.
- [ ] NetworkPolicies permit AMQP(S) from authorized apps, metrics/management from monitoring/admin, and inter-node Erlang traffic.
- [ ] Critical queues have exact **quorum queue member sets** and online leaders/quorum, not just Pod replica counts.
- [ ] Publishers enable confirms and mandatory returns; timeouts treated as `UNKNOWN`; outbox/consumer idempotency active.
- [ ] Consumers ACK after commit with retry/backoff, DLX/DLQ, and bounded prefetch.
- [ ] Topology Operator (if used) installed separately, CRs `Ready`, vhosts/permissions/queue types aligned.
- [ ] No dual declaration sources with mismatched durable/type/arguments causing `PRECONDITION_FAILED`.
- [ ] `status.quorumStatus`, `rabbitmq-queues quorum_status`, and node readiness checked before rolling changes.
- [ ] Prometheus scrapes all RabbitMQ Pods and the Operator; Grafana covers queue depth, ACK/redelivery, Raft, resources, and app SLOs.
- [ ] Rolling upgrades follow supported version paths with maintenance windows and tested rollback/restore strategies.
- [ ] No arbitrary scale-down of nodes or deleting PVCs/queues/`RabbitmqCluster` to "reset."
- [ ] Single-node fault injection, PDB drain, TLS failure, consumer redelivery, and recovery tested in lab.
- [ ] Runbooks include on-call contacts, alerts, decision gates, `eventId` reconciliation, and RTO/RPO targets.

## Self-Check Questions

1. Why doesn't `Deployment replicas: 3` ensure three RabbitMQ instances form one cluster?
2. How does a `RabbitmqCluster` CR differ from the `StatefulSet` the Cluster Operator creates from it?
3. How do the responsibilities of the RabbitMQ Cluster Operator differ from the Messaging Topology Operator?
4. Why are StatefulSet stable Pod names and a headless Service needed for peer discovery?
5. What happens if there is no default StorageClass and the CR omits `persistence.storageClassName`?
6. Does `persistence.storage: 20Gi` mean 20Gi total across three nodes or 20Gi per node?
7. Why is a three-Pod cluster insufficient to guarantee every quorum queue has 3 members?
8. Define majority for 3-member and 5-member queues; how many failed members can each tolerate?
9. Which disruptions does `PodDisruptionBudget.maxUnavailable: 1` protect against, and which does it not?
10. Why can required hostname anti-affinity leave the third Pod `Pending` on a cluster with only two worker nodes?
11. Why must you pay attention to Pod/AZ placement specifically for **members of the same quorum queue**?
12. What distinct purposes do client Service `orders-rmq` and headless Service `orders-rmq-nodes` serve?
13. Should business applications use Secret `orders-rmq-default-user` directly? Why?
14. Does `tls.secretName` automatically disable non-TLS listeners? Which field turns them off?
15. What symptom appears when a TLS cert lacks the Service DNS SAN while Java Client enables hostname verification?
16. Is a NetworkPolicy allowing only TCP 5672 between clients and RabbitMQ enough for RabbitMQ nodes to form a cluster?
17. Why are both `RabbitmqCluster.status.quorumStatus` and `rabbitmq-queues quorum_status` useful before maintenance?
18. Does scaling up RabbitMQ nodes automatically add replicas to existing quorum queues?
19. Why must RabbitMQ image upgrades and Cluster Operator upgrades be distinguished?
20. If `RabbitAdmin` and the Topology Operator declare the same queue with different types, what error occurs?
21. How do you distinguish Pod `Pending` due to PVC, anti-affinity, or insufficient CPU/RAM?
22. Why can deleting a Topology Operator `Queue` CR lose messages inside RabbitMQ?
23. Beyond `Pods Ready`, what must be measured to confirm an application recovered after a node failure?
24. Why isn't a PVC snapshot of a single node enough to prove a consistent cluster-wide backup?
25. When a publisher loses connection before confirm, how do you avoid duplicate side effects after reconnecting?

## References

- [RabbitMQ — Kubernetes Operators Overview](https://www.rabbitmq.com/kubernetes/operator/operator-overview)
- [RabbitMQ — Install Cluster Operator](https://www.rabbitmq.com/kubernetes/operator/install-operator)
- [RabbitMQ — Cluster Operator Quickstart](https://www.rabbitmq.com/kubernetes/operator/quickstart-operator)
- [RabbitMQ — Using Cluster Operator: CRD, PVC, TLS, Resource Limits](https://www.rabbitmq.com/kubernetes/operator/using-operator)
- [RabbitMQ — Upgrade RabbitMQ Kubernetes Operators](https://www.rabbitmq.com/kubernetes/operator/upgrade-operator)
- [RabbitMQ — Monitoring Operator-Deployed Clusters](https://www.rabbitmq.com/kubernetes/operator/operator-monitoring)
- [RabbitMQ — Quorum Status Monitoring](https://www.rabbitmq.com/kubernetes/operator/quorum-status)
- [RabbitMQ — Install Messaging Topology Operator](https://www.rabbitmq.com/kubernetes/operator/install-topology-operator)
- [RabbitMQ — Using Messaging Topology Operator](https://www.rabbitmq.com/kubernetes/operator/using-topology-operator)
- [RabbitMQ — Messaging Topology Operator API CRDs](https://github.com/rabbitmq/messaging-topology-operator/blob/main/docs/api/rabbitmq.com.ref.asciidoc)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Clustering and Peer Discovery](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Network Partitions](https://www.rabbitmq.com/docs/partitions)
- [RabbitMQ — Reliability and Publisher Confirms](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Consumer ACK and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl)
- [RabbitMQ — Monitoring with Prometheus/Grafana](https://www.rabbitmq.com/docs/prometheus)
- [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes — Pod Disruptions and PodDisruptionBudgets](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [Kubernetes — Assigning Pods to Nodes (Affinity)](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/)
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Spring Boot — AMQP Messaging Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
