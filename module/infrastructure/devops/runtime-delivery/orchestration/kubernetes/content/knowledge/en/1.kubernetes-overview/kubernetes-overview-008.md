# Responsibility Boundaries Between Kubernetes, Applications, and Supporting Components

> **Chapter:** Kubernetes Overview  
> **Lesson Scope:** When deploying workloads, Kubernetes is responsible for orchestrating resources and maintaining declared state; the **application** is responsible for business behavior and correct operation; **supporting components (add-ons)** provide networking, storage, observability, scaling, and automation capabilities depending on how they are installed. Separating these three groups is essential for designing, updating, monitoring, and troubleshooting clusters effectively and safely.

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain the **technical responsibility boundaries** among Kubernetes core, add-ons/controllers, infrastructure, and application engineering teams.
2. Distinguish **Kubernetes managing Pod objects and lifecycles** from the **application delivering real user-facing functionality**.
3. Recognize which capabilities must be installed/integrated additionally: CNI, DNS, Ingress/Gateway controller, CSI, Metrics Server, HPA, node autoscaling, monitoring, cert-manager, backups, and GitOps.
4. Explain who owns availability, networking, storage, security, scheduling, scaling, rollouts, and observability in a real system.
5. Use manifests, `kubectl` commands, and incident symptoms to identify which boundary owns a failure before taking action.
6. Draft a clear responsibility matrix between platform and application teams, avoiding the false expectation that “Kubernetes handles everything automatically.”

---

## 1. Kubernetes Orchestrates Applications Without Understanding Business Logic

Kubernetes is a container orchestration platform built on the **desired state** model. Operators declare intent through API objects such as Deployment, Pod, Service, StatefulSet, PersistentVolumeClaim (PVC), or HorizontalPodAutoscaler (HPA). Controllers, the scheduler, and kubelet coordinate to drive actual state toward desired state.

For example, when you declare:

```yaml
spec:
  replicas: 3
```

on a Deployment, Kubernetes works to maintain three matching Pod replicas. Kubernetes **does not know** whether those three replicas calculate orders accurately, update balances successfully, send an email exactly once, or respond to users in under 200 ms. Those requirements belong to the application's logic and operational contract.

Separate three questions:

| Question | Primary responsible party | Example |
| --- | --- | --- |
| **How many Pods must exist and where do they run?** | Kubernetes core and workload config supplied by the app team | Deployment requests 3 replicas; scheduler picks nodes |
| **What must containers inside Pods do to serve business needs?** | Application engineering / ops team | Order-processing API, transactions, retries, user authentication |
| **What implements networking, persistent storage, certs, metrics, and ingress paths?** | Infrastructure and supporting components; owner depends on environment | CNI, CSI, Ingress controller, external load balancer, Prometheus |

**Golden rule:** Kubernetes supplies *mechanisms*; system builders must choose **policies, configurations, supporting controllers, and integration patterns**. Availability, security, and performance result from end-to-end system design—not automatically from “putting containers on Kubernetes.”

### 1.1. Responsibility layers diagram

```mermaid
flowchart TB
    U["Users / external systems"] --> E
    subgraph ADDON["Connectivity and supporting services layer"]
        E["External DNS / Load balancer / Ingress or Gateway"]
        NET["CNI / Service dataplane / cluster DNS"]
        STORE["CSI / storage backend"]
        OBS["Metrics / logging / tracing / alerting"]
    end
    subgraph CORE["Kubernetes core"]
        API["API server / RBAC / admission"]
        CTR["Controllers and scheduler"]
        K["kubelet / container runtime on nodes"]
        API <--> CTR
        CTR --> K
    end
    subgraph APP["Application layer"]
        W["Application Pods and containers"]
        LOGIC["HTTP API / business logic / health endpoints"]
        DATA["Database, cache, broker, and business data"]
        W --> LOGIC
        LOGIC --> DATA
    end
    E --> NET
    NET --> W
    K --> W
    STORE --> W
    W -. telemetry .-> OBS
```

The diagram shows **logical responsibilities**, not exact packet flows or startup ordering. For example, databases can run inside or outside the cluster; load balancers may be cloud-managed; several add-ons themselves run as Pods inside Kubernetes.

### 1.2. Distinguishing API resources, controllers, and runtime software

- **API objects** represent declarations/state: `Deployment`, `Service`, `Ingress`, `PVC`, `NetworkPolicy`, `Role`...
- **Controllers** watch the API and act on declarations: Deployment controller, HPA controller, Ingress controller, CSI external provisioner...
- **Execution / data plane components** turn decisions into runtime behavior: `kubelet`, container runtime, CNI plugin, kube-proxy or eBPF-based dataplane, load balancers...
- **Applications** are processes executing business code inside containers, consuming networking, storage, environment variables, and dependencies.

Therefore, **creating an API resource does not guarantee the underlying capability is implemented**. Creating an `Ingress` will not accept HTTP traffic if the cluster lacks an Ingress controller; creating a PVC yields no volume without a matching StorageClass/provisioner; creating an HPA guarantees no CPU metrics without a metrics pipeline.

---

## 2. What Kubernetes Core Guarantees vs. What It Does Not

### 2.1. Responsibilities of Kubernetes core

| Mechanism | What Kubernetes does | Limits to understand |
| --- | --- | --- |
| **API and declarative state** | Accepts valid resources, supports read/watch, persists cluster state, provides shared control plane | Does not validate business logic correctness inside images |
| **Reconciliation** | Controllers compare `spec` with observed state and continuously adjust | Converges asynchronously; resource shortages or bad configs can block convergence |
| **Scheduling** | Picks suitable nodes for Pods based on requests and constraints | Does not automatically provision nodes in every cluster; cannot forecast future load |
| **Pod/container lifecycle** | Kubelet and runtime create, run, monitor, and restart containers per spec | Cannot fix code bugs, deadlocks, or database failures |
| **Workload controllers** | Deployment/ReplicaSet, StatefulSet, DaemonSet, Job... maintain their workload models | Do not replace sound stateless/stateful application design |
| **Service API** | Defines backend groups, logical access addresses, and endpoint records | Actual forwarding relies on dataplane; Service does not verify successful app responses |
| **Volume API** | Declares and orchestrates volume lifecycle, attachment/mounting via integrations | Does not automatically ensure backups, replication, or business data consistency |
| **RBAC for Kubernetes API** | Permits or denies operations against Kubernetes API resources | Not an end-user authentication system for your application |
| **Probes** | Kubelet invokes configured endpoints/checks and reacts to results | Probes measure only signals defined by the app; cannot detect silent business corruption |

**Scope of desired state:** `spec` represents **requests**, `status` reflects **observations**, and `conditions`/`events` help explain why the two do not yet match. Kubernetes strives to converge within system constraints, without instant guarantees.

### 2.2. Expectations that exceed Kubernetes' boundaries

| False expectation | Actual boundary |
| --- | --- |
| “A Deployment with 3 replicas means the app is always available.” | Pods can be `Pending`, unready, missing nodes/volumes, or crashing; apps need HA design and end-to-end checks |
| “Creating a Service automatically exposes it to the Internet.” | `ClusterIP` defaults to internal cluster access; external reachability requires gateway/ingress/load balancer/networking |
| “Adding HPA automatically creates new cluster nodes.” | HPA scales replicas; node autoscalers/provisioning are separate capabilities requiring installation and config |
| “Attaching a PVC means data is safely backed up.” | PVC provides a storage abstraction; backup/restore, resilience, and consistency belong to storage/app design |
| “RBAC protects user login endpoints.” | RBAC governs Kubernetes API access; application APIs need their own authentication/authorization |
| “Pod `Running` means business features are healthy.” | `Running` is a Pod phase; readiness, business logic, and dependencies may still be broken |
| “Kubernetes detects bugs automatically and rolls back.” | Rollouts detect some progress stalls; rollbacks usually require operators or explicitly configured controllers |
| “Running Kubernetes gives centralized logs, traces, and alerts.” | Metrics/log collection, retention, alerting, and tracing require dedicated stacks and processes |

The right mindset is asking: **Which API declares intent; which controller implements it; which component executes it; and does the application emit the required signals and behavior?**

---

## 3. Application Responsibilities: Kubernetes Cannot Write Business Logic

Kubernetes can start containers and replace failed Pods, yet it cannot verify whether payment calculations are accurate, data stays consistent, or APIs honor contracts.

### 3.1. Image builds and version control

The application team must ensure:

- Source code is built and tested properly; images execute cleanly in containers and include needed dependencies.
- Images carry clear versioning; in production consider **pinning by digest** so tags cannot silently shift content.
- Applications handle shutdown signals (`SIGTERM`), close connections cleanly, and finish or safely reject in-flight work.
- Critical business data is never stored on container ephemeral filesystems if it must survive Pod replacement.
- ConfigMaps, Secrets, and environment configs are managed cleanly; real credentials are never baked into images or repositories.

Kubernetes injects environment variables, volumes, and startup commands into containers per declaration. **The application itself** must parse and validate configuration properly.

### 3.2. Defining meaningful health signals

Kubelet supports three common probe types:

| Probe | Question checked | Kubernetes reaction |
| --- | --- | --- |
| `startupProbe` | Has the application finished startup initialization? | While failing, delays liveness/readiness; exceeding threshold can restart container |
| `readinessProbe` | Can the Pod currently accept normal Service traffic? | Updates `Ready` status, controlling whether endpoints receive traffic |
| `livenessProbe` | Is the container healthy enough to keep running without a restart? | Exceeding failure threshold causes kubelet to restart the container per lifecycle policy |

Kubernetes **only executes the exact check you specify**. A `/healthz` endpoint returning HTTP 200 even when the app cannot process requests will falsely pass probes. Conversely, overloading liveness checks with external dependencies can trigger cascading restarts during brief database blips.

Example layered probe design for an API:

```text
/startup   → configuration and server finished initializing
/live      → main process and event/worker loop are responsive
/ready     → API can reasonably accept new requests
/checkout  → business transaction behavior; monitor separately via SLI/SLO
```

This is an **illustrative design**; each application must define appropriate `/ready` criteria. Readiness may need to check critical dependencies, while avoiding hair-trigger cascading outages.

### 3.3. Stateless/stateful architecture and resilience

- **Stateless:** sessions, uploads, or per-user state belong in shared stores or stateless mechanisms; keeping them on a single Pod loses state upon Pod replacement.
- **Stateful:** applications/databases must design consistency, replication, leadership/failover, migrations, and recovery. StatefulSet provides stable Pod identity and dedicated volume plumbing; it **does not perform database replication**.
- **Retries/idempotency:** clients or workers must use timeouts, backoff retries, and idempotency to avoid double-charging or duplicate notifications. Kubernetes does not know which requests are safe to replay.
- **Shutdown:** during rolling updates or scale-downs, apps must stop accepting new requests, drain active work promptly, and release resources. Kubernetes supplies `terminationGracePeriodSeconds`; the app must actively cooperate.

For instance, if a queue-processing worker terminates mid-message, safe reprocessing or duplicate prevention relies on **consumer, broker, and acknowledgment design**—not Deployment automation.

### 3.4. Sizing and quality indicators

Application teams must measure actual CPU/RAM usage to choose sensible `resources.requests` and `resources.limits`. The scheduler uses **requests** when fitting Pods onto nodes; CPU limits can trigger throttling, and exceeding memory limits can trigger `OOMKilled`. Replica counts should reflect real throughput capacity, latency targets, peak traffic, and dependency limits.

Similarly, Kubernetes does not automatically define:

- **SLIs:** request success rate, p95/p99 latency, queue backlog.
- **SLOs:** committed service thresholds and evaluation windows.
- **Business metrics:** valid orders, duplicate payments, failed transactions.
- **Data and recoverability:** RPO/RTO, retention, backup consistency.

The platform can provide shared observability tools, yet the application-owning team must decide **which signals represent real user experience**.

---

## 4. Supporting Components: Where Kubernetes Relies on Ecosystem Implementations

Add-ons typically integrate with the Kubernetes API, run as Pods/DaemonSets, or connect to external cluster infrastructure. **Not every cluster installs every add-on**, and managed offerings may hide some implementation details.

| Component | Problem solved | What it does not guarantee |
| --- | --- | --- |
| **CNI / network plugin** | Provides Pod networking, routing/overlay, and sometimes NetworkPolicy | Apps listening on correct ports, external DNS correctness, or universal policy support across plugins |
| **Service dataplane** (`kube-proxy` or alternative) | Forwards Service traffic to backends | HTTP/TLS handling, business logic, API auth |
| **CoreDNS or equivalent DNS** | Resolves Service/Pod names inside cluster DNS | Reachability of target endpoints or application health |
| **Ingress/Gateway controller** | Translates supported HTTP/TCP routing specs into proxy/gateway config | Controller presence, public DNS, or valid certificates if unconfigured |
| **External Load Balancer / cloud controller / MetalLB** | Exposes external ingress paths depending on infrastructure | WAF, rate limiting, domain ownership, or app security |
| **CSI driver / provisioner / snapshotter** | Provisions, attaches, mounts, snapshots volumes per storage capabilities | Application-consistent backups or tested restores |
| **Metrics Server / metrics adapter** | Supplies resource or custom metrics to consumers like HPA | APM, long-term metrics retention, log aggregation, business SLOs |
| **Prometheus / log stack / tracing** | Collects, stores, and queries system/app telemetry | Knowing which alerts reflect business errors without instrumentation |
| **Cluster Autoscaler / node provisioning** | Adjusts node capacity when integrated properly | Infinite capacity independent of quotas, cost, or instance availability |
| **cert-manager / external secrets integration** | Automates certificate lifecycles or syncs external secrets | Designing API auth, right-sized permissions, or testing secret rotation |
| **GitOps controller / CI-CD** | Applies managed manifests from source repositories into Kubernetes | Artifact quality, safe migrations, or business success of rollouts |
| **Policy engine / admission webhook** | Enforces resource governance policies | Replacing code reviews, testing, or full app security |
| **Service mesh (if used)** | Provides inter-service traffic controls like mTLS/traffic policies | Fixing API bugs, data accuracy, or traffic outside the mesh |

### 4.1. Network boundaries: Service, Ingress, and DNS

Suppose an application team creates:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-api
spec:
  type: ClusterIP
  selector:
    app: checkout-api
  ports:
    - port: 80
      targetPort: 8080
```

Step-by-step responsibilities:

1. **Application team** sets matching selectors and ensures containers actually listen on port `8080`.
2. **Kubernetes** persists the Service object, and controllers update EndpointSlices with matching ready backends.
3. **Cluster dataplane** forwards traffic to eligible Pod IPs.
4. **Cluster DNS** lets in-cluster clients resolve the Service by name.
5. **Ingress/Gateway controller and external infra**, if configured, provide external HTTP ingress paths.
6. **Application** authenticates callers, executes business logic, and returns proper HTTP responses.

`Service.type: LoadBalancer` expresses a request for an external load balancer, **not a guarantee every environment can allocate a public IP**. Bare-metal clusters usually need extra integration; cloud clusters depend on provider support, permissions, quotas, and configuration.

Likewise, a `NetworkPolicy` object takes effect only if **the network plugin enforces it**. A valid policy manifest on an unsupported CNI can create a false sense of security.

### 4.2. Storage boundaries: PVC is a resource request, not a backup

Consider the manifest:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-data
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 10Gi
  # storageClassName: <available-storage-class>
```

- **Application/workload** requests the volume, mounts the expected path, understands data format, and handles I/O errors.
- **Kubernetes and CSI/storage controllers** bind or provision a PV if an eligible StorageClass and provisioner exist.
- **Storage infrastructure** delivers persistence per service guarantees: availability zones, throughput, failure domains, and reclaim policies.
- **Data/app teams** design backups, restores, transaction logs, RPO/RTO, and restore verification.

`ReadWriteOnce` describes node-level volume access capability, **not necessarily single-Pod exclusivity in every situation**. Actual mounting behavior depends on driver, topology, and config. Even with CSI `VolumeSnapshot`, storage-level snapshots are not automatically transaction-consistent application backups.

### 4.3. Scaling boundaries: HPA, scheduler, and node autoscaler

```mermaid
flowchart LR
    M["Valid metrics"] --> H["HPA controller"]
    H --> D["Updates Deployment replicas"]
    D --> R["ReplicaSet creates Pods"]
    R --> S["Scheduler finds eligible node"]
    S -->|Resources available| K["Kubelet runs Pod"]
    S -->|Insufficient capacity| P["Pod Pending"]
    P -. "If installed and supported" .-> N["Node autoscaler"]
    N -. "Provisions node when possible" .-> S
    K --> A["App serves traffic if Ready"]
```

There are **three separate decisions** here:

1. **Do we need more Pods?** HPA or an operator sets target replicas. HPA needs a valid metrics source; CPU-based HPA normally needs meaningful `requests.cpu`.
2. **Which node hosts each Pod?** The scheduler picks from eligible nodes.
3. **Are there enough nodes and downstream capacity?** Node provisioning (if configured) handles compute capacity; the app and backends handle throughput, connection pools, and downstream limits.

For example, HPA scaling from 2 to 10 replicas does not guarantee 10 simultaneous `Ready` Pods. If the cluster only has room for 4 Pods, others remain `Pending`; if the database maxes out at 100 connections, extra replicas may simply overwhelm the database.

---

## 5. Security Responsibilities Divided Across Layers

Saying “Kubernetes has RBAC and Secrets” is **not enough** to claim a system is secure.

| Layer | Example controls | Typical responsible party |
| --- | --- | --- |
| **Infrastructure / node** | OS and runtime patching, management network protection, node segmentation, disk encryption | Platform/infra team or managed provider per contract |
| **Kubernetes API** | Authentication, RBAC, admission, audit logging, control plane hardening, ServiceAccount permissions | Platform team; app team proposes needed permissions |
| **Workload / Pod** | Non-root user, capabilities, seccomp, read-only root filesystem where viable, image provenance | App team aligned with platform policies |
| **Pod network** | NetworkPolicy/mesh policy, ingress, egress, mTLS between services by design | Platform provides enforcement; app defines required flows |
| **Secrets** | Secret access control, encryption at rest, external secret stores, rotation, avoiding credential logs | Shared responsibility; app knows how to consume and rotate |
| **Business interface** | User auth, sessions, tokens, per-resource authorization, rate limiting, input validation | Application team |
| **Business data** | Database access permissions, PII protection, backup/restore, retention | Application, database/data platform, and security teams |

### 5.1. RBAC protects only Kubernetes API operations

A permission check like:

```bash
kubectl auth can-i get secrets -n payments
```

checks whether the current identity can call the Kubernetes API to read Secrets in that namespace. It **does not** verify whether an end user is allowed to issue refunds or view customer data via `POST /refunds`. Business-level authorization must be enforced by the application.

An overly privileged ServiceAccount or leaked token can let attackers call APIs unexpectedly. Applying least privilege for workloads is a joint design duty of both app and platform teams.

### 5.2. Secret is a sensitive config object, not a complete vault

Kubernetes Secrets distribute sensitive values to Pods with API access controls. Base64-encoded values inside YAML manifests **are not encrypted simply because they are Base64**. You must consider:

- Which users and ServiceAccounts have RBAC rights to read Secrets.
- Encryption at rest in `etcd` per cluster configuration.
- External secret management, rotation, auditing, and revocation workflows.
- Whether the app reloads updated Secrets or needs a rollout/restart; environment variables populated from Secrets generally do not update live inside running processes.

Never put real tokens or passwords in labs or logs. Test key rotation inside your application because Kubernetes cannot force a running process to reload credentials.

### 5.3. NetworkPolicy does not replace application authentication

NetworkPolicy can restrict TCP/UDP traffic between Pods or entering/leaving the cluster when supported by the CNI. It narrows network reachability, yet does not inspect whether HTTP payloads are valid or users are authorized. TLS, JWT/OIDC, permission checks, and API abuse protection remain necessary at upper layers.

An application protected by strict NetworkPolicies whose `DELETE /users/:id` endpoint lacks authorization checks is still a critical security vulnerability.

---

## 6. Operational Responsibilities: Managed vs. Self-Managed Kubernetes

**Kubernetes core, applications, and add-ons** define technical boundaries; **who operates each layer** depends on organizational structure and service offerings.

### 6.1. Common division of duties

| Area | Self-managed cluster | Managed Kubernetes | What the app team still must do |
| --- | --- | --- | --- |
| Control plane and `etcd` | Platform team installs, upgrades, backs up, and secures | Provider typically operates a large share; SLA scope varies | Use APIs properly, manage manifests, understand constraints |
| Worker nodes and runtime | Platform team manages | Customer-managed, managed node pools, or serverless depending on service | Provide accurate requests/limits, avoid node assumptions |
| CNI, DNS, Service routing | Platform selects/installs/maintains | Provider may supply partially or require add-on setup | Declare Services/NetworkPolicies cleanly and test connectivity |
| Ingress, certificates, WAF | Platform deploys per architecture | May integrate cloud LBs or need custom controllers | Specify hosts/paths, TLS requirements, API auth, and test |
| CSI, StorageClass, backups | Platform/storage team | Provider may supply CSI/storage services | Understand access modes, durability, app backup/restore |
| Observability and alerting | Platform builds shared stack | Provider offers optional or paid services | Instrument code, business dashboards, SLI/SLO, meaningful alerts |
| Build, release, migrations | Platform may provide pipelines | Managed cluster does not replace app pipelines | Test, verify artifacts, run rollouts and database migrations |

**Never assume** a managed Kubernetes service includes feature X simply because its name contains “managed.” Check actual documentation and settings: control plane, workers, upgrade policies, load balancers, network policies, storage, add-ons, backups, and quotas vary across providers and tiers.

### 6.2. Sample cross-team responsibility matrix

To avoid incident ping-pong across teams, clarify who is **Owner (Lead)** and who **Collaborates**, then tailor to your organization.

| Task | Platform / SRE | Application team | Data / Security team (if separate) |
| --- | --- | --- | --- |
| Upgrade control plane, CNI, node pools | **Lead** | Test workload compatibility | Advise on high-risk changes |
| Author Deployments, Services, probes, resources | Provide templates/policies | **Lead** | Advise on quotas and controls |
| Configure Ingress controller, base DNS | **Lead** | Specify domains, routes, test APIs | Participate in TLS/security |
| Design retries, timeouts, idempotency | Advise on standards | **Lead** | Advise on transactional integrity |
| Size HPA and capacity | Provide metrics / node autoscaling | **Lead on app parameters** | Advise on cost and limits |
| Database backups and business recovery | Provide tooling/infra | Co-test restores | **Lead** if a data team owns DBs |
| Incident: wrong transactions or business bugs | Assist with infra/logs/traces | **Lead** | Coordinate data and security checks |
| Incident: cluster API / worker / CNI outage | **Lead** | Assess user impact | Support as needed |

In smaller organizations, one person or team may cover multiple columns. What matters is having **clear ownership, detection signals, and authority to act** rather than team count.

---

## 7. Responsibility Boundaries in Tricky Scenarios

### 7.1. Availability: multiple replicas are not enough for service uptime

Suppose a Deployment has `replicas: 3`. Kubernetes works to create/maintain three Pods. Yet all three Pods could:

- Land on the same node or failure domain without spread policies.
- Stay `Running` while failing `Ready`.
- Depend on a single-point-of-failure database.
- Crash together due to a bad image or config just released.
- Starve for resources or hit upstream limits.

App and platform teams must jointly design topology spread/affinity, readiness, disruption budgets, rolling updates, capacity, and dependency HA. **PodDisruptionBudget (PDB)** limits voluntary disruptions through the Eviction API per its spec; PDBs **do not prevent** unexpected node failures or guarantee zero downtime in all scenarios.

**Example:** three API replicas all call the same unavailable database. Kubernetes may view all three Pods as `Ready` if readiness ignores dependencies; users still receive HTTP 500s. This is a dependency or app-behavior issue, not a controller “forgetting to create Pods.”

### 7.2. Rollouts: Kubernetes swaps Pods; the app must handle version compatibility

When updating a Deployment image:

1. Deployment controller coordinates ReplicaSets and rolling-update pace per strategy.
2. Scheduler/kubelet launch new Pods; readiness controls when endpoints become eligible.
3. Service and dataplane route traffic to matching backends.
4. The application must ensure API contracts, sessions, database schemas, consumers, and protocols remain compatible between old and new versions during transition.
5. CI/CD, GitOps, or operators must validate release quality and trigger rollbacks when needed.

`kubectl rollout status` tracks Deployment progress against rollout conditions; it **is not an end-to-end test** for checkout or payment flows. A release can pass probes while still breaking business logic.

Safe database migrations often use **expand → migrate → contract**: introduce backward-compatible schema changes first, roll out new code, migrate data, and remove legacy columns only once no clients depend on them.

### 7.3. Scheduling: having raw cluster capacity differs from fitting workload demands

Example: Pod `Pending` with `Insufficient cpu`:

- Kubernetes scheduler reports it **cannot place the Pod** given current requests and constraints.
- Platform checks node allocatable capacity, quotas, node scaling options, and policies.
- App team evaluates whether requests are realistic, whether node affinity/taints/tolerations need changes, or whether workloads can be split.

Lowering requests artificially just to force scheduling can starve the app under load. Balance real measurements with capacity rather than merely chasing away `Pending`.

### 7.4. Storage: successful mounts do not guarantee safe data

Example: a StatefulSet has a `Bound` PVC and `Running` Pod, yet the database corrupts after power loss.

- Kubernetes/CSI manages volume lifecycle according to storage driver specs.
- The storage system delivers its promised durability guarantees.
- The database manages WAL, transactions, crash recovery, and replication.
- Data operations designs backups, validates restores, and verifies RPO/RTO.

Having an existing PV proves neither that backups can restore cleanly nor that pre-crash writes remained consistent.

### 7.5. Observability: having metrics does not ensure actionable alerts

- Kubernetes provides status, Events, and built-in metrics endpoints; `kubectl logs` fetches container logs via nodes according to cluster setup.
- Metrics Server, Prometheus, OpenTelemetry Collector, Loki/Elastic, and similar systems must be deployed, configured, and operated if needed.
- Application teams must emit meaningful metrics/traces, correlation IDs, and redacted logs, and design alerts tied to user-visible errors.
- SRE defines dashboards, SLOs, triage workflows, and runbooks matched to product risk.

An alert like `CPU > 80%` may indicate load without proving users see errors. Conversely, payment failures can spike while cluster CPU/RAM look completely normal.

---

## 8. Hands-On: Verifying Boundaries in a Small System

This lab uses an **isolated namespace on a test cluster**. You need permissions to create Namespaces, Deployments, Services, and test Pods. The NGINX example illustrates orchestration and access boundaries only; NGINX serving its default page **does not prove** business application correctness.

### 8.1. Create the manifest

Save as `boundary-demo.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: boundary-demo
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: frontend
  namespace: boundary-demo
spec:
  replicas: 2
  revisionHistoryLimit: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: frontend
  template:
    metadata:
      labels:
        app: frontend
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: frontend
  namespace: boundary-demo
spec:
  type: ClusterIP
  selector:
    app: frontend
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Who owns each part of the manifest?**

| Field | Why it exists | Boundary |
| --- | --- | --- |
| `replicas: 2` | Requests two replicas | App chooses replica count; controller maintains it |
| `selector`, labels | Links Deployment/Pods and Service/backends | App declares; Kubernetes/controllers watch |
| `resources.requests` | Guides scheduler node selection | App estimates; scheduler evaluates |
| `resources.limits` | Sets runtime resource caps | App specifies; kubelet/runtime/OS enforce |
| `readinessProbe` | Determines readiness for traffic | App exposes signal; kubelet checks |
| `livenessProbe` | Detects restart-worthy failures | App picks check criteria; kubelet acts |
| `Service.type: ClusterIP` | Stable internal access path | Kubernetes API, EndpointSlice controller, and dataplane |
| `image` | Identifies container software | App provides image; kubelet/runtime pulls and runs |

Here, `nginx:stable-alpine` is a tag whose content can change over time. For real deployments, substitute tested builds and pin by digest per your release pipeline.

### 8.2. Deploy and observe who is doing what

```bash
# Verify cluster/context before acting
kubectl config current-context

kubectl apply -f boundary-demo.yaml
kubectl -n boundary-demo rollout status deployment/frontend
kubectl -n boundary-demo get deployment,replicaset,pod,service -o wide
kubectl -n boundary-demo get pods -o wide
kubectl -n boundary-demo get endpointslices \
  -l kubernetes.io/service-name=frontend
```

Interpreting results:

1. **Deployment and ReplicaSet controllers** create Pods to meet two replicas.
2. **Scheduler** records the chosen node onto Pod objects; check the `NODE` column.
3. **Kubelet/runtime** launches NGINX containers and reports status.
4. **Probes** flip Pods to `Ready` once checks succeed.
5. **EndpointSlice controller** updates Service-associated endpoints.
6. **Dataplane and CNI/DNS** coordinate so internal clients reach the Service when networking is healthy.

This pipeline is asynchronous. If capacity is missing or image/network errors occur, Kubernetes records status and Events; never assume all steps finished merely because `kubectl apply` returned success.

### 8.3. Test the Service inside the cluster

```bash
kubectl -n boundary-demo run http-check \
  --rm -it --restart=Never \
  --image=curlimages/curl -- \
  curl -fsS http://frontend
```

If interactive Pods are restricted in your environment, test via port-forward from an authorized machine:

```bash
kubectl -n boundary-demo port-forward service/frontend 8080:80
# In another terminal:
curl -fsS http://localhost:8080/
```

An HTTP 200 NGINX page proves **basic internal connectivity** works. It does not prove public Ingress, TLS, autoscaling, databases, user security, or real business logic.

### 8.4. Observe a desired-state change

```bash
kubectl -n boundary-demo scale deployment/frontend --replicas=3
kubectl -n boundary-demo rollout status deployment/frontend
kubectl -n boundary-demo get pods -o wide
kubectl -n boundary-demo describe deployment frontend
```

Kubernetes now attempts to create an additional Pod. If a Pod stays `Pending`, run:

```bash
kubectl -n boundary-demo get pods
kubectl -n boundary-demo get events --sort-by=.lastTimestamp
kubectl get nodes
```

Conclude only after reading specific messages: it could be resource shortages, quotas, unsatisfied node constraints, or another issue. **Increasing replicas** never adds CPU or memory to nodes.

### 8.5. Verify add-ons exist before depending on them

These commands are primarily **read-only**, subject to RBAC permissions:

```bash
# Ingress/gateway and storage classes (if present)
kubectl get ingressclass
kubectl get storageclass

# Sign of metrics API for CPU/memory HPA
kubectl get apiservices v1beta1.metrics.k8s.io

# Inspect declared network resources and policies
kubectl -n boundary-demo get service,endpointslice,networkpolicy

# Check current identity permissions
kubectl auth can-i create deployments -n boundary-demo
```

- Having an `IngressClass` does not prove its controller, DNS, and TLS are working.
- Having a `StorageClass` does not guarantee PVCs will provision; check storage drivers and real volumes.
- Having the metrics APIService does not prove metrics are flowing; verify status and returned values.
- Having no `NetworkPolicy` in a namespace does not guarantee other network layers aren't filtering traffic.

### 8.6. Example declaration needing a supporting controller

**Illustrative example; do not apply verbatim** if the cluster lacks an Ingress controller:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: frontend
  namespace: boundary-demo
spec:
  ingressClassName: nginx
  rules:
    - host: demo.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: frontend
                port:
                  number: 80
```

The Ingress object only declares routing intent. For external user requests to reach the app, you need: an Ingress controller supporting class `nginx`, an endpoint/load balancer accepting traffic, DNS resolving `demo.example.test` to the right address, permissive network/firewalls, and TLS setup if HTTPS is required. That draws a crisp boundary between the **Kubernetes API** and **infrastructure/add-on capabilities**.

### 8.7. Clean up test resources

After verifying the context and that `boundary-demo` holds only this lab's resources:

```bash
kubectl delete namespace boundary-demo
```

Deleting a namespace deletes all resources inside it. Never run this on a shared namespace or one holding data you need to keep.

---

## 9. Troubleshooting Incidents Along Responsibility Boundaries

Investigation should move **from concrete symptoms to the owning component**. A user-facing outage may span several layers, yet starting at the right layer avoids editing the wrong controller, Pod, or network config.

| Symptom | Primary lead to inspect | Suggested objects/commands | Misconception to avoid |
| --- | --- | --- | --- |
| `kubectl apply` returns `Forbidden` | Kubernetes API, RBAC, and current identity | `kubectl auth can-i`, API message | Fixing app code won't solve RBAC rejections |
| Deployment exists yet lacks replicas | Controller, quotas, scheduler, node capacity | `get deploy,rs,pod`, `describe`, Events | Don't blame app bugs before Pods even launch |
| Pod `Pending`, `FailedScheduling` | Scheduler, requests, taints/affinity, capacity | `describe pod`, `get nodes` | Services don't decide Pod placement |
| `ImagePullBackOff` | Image, registry, credentials, node runtime/network | Pod Events, image reference | Not always an app Service DNS bug |
| `CrashLoopBackOff` | App, config, probes, runtime | `logs --previous`, Events, exit code | Repeated restarts won't fix code bugs |
| Pod `Running` yet not `Ready` | Readiness probe, port/health endpoint, dependencies | `describe pod`, logs | Don't assume NetworkPolicy is the culprit |
| Service has selector yet no usable endpoints | Labels, readiness, EndpointSlice controller | `get svc,pod,endpointslice` | Services don't create Pods |
| Endpoints exist yet client times out | CNI/dataplane/NetworkPolicy/app port | DNS test, connectivity test, policies | Kubernetes RBAC doesn't filter app TCP/HTTP requests |
| Ingress unreachable via domain | Controller, LB, DNS, TLS, route, app | `get ingress`, controller logs, DNS | Having an Ingress object doesn't prove public ingress works |
| PVC `Pending` or mount error | StorageClass, CSI, topology, quotas, node | `get pvc,pv,sc`, Pod Events | Restarting Pods won't force storage to bind |
| HPA scales replicas, new Pods stay `Pending` | Scheduler and capacity/node provisioning | `describe hpa`, `describe pod` | HPA doesn't add worker nodes |
| HPA reports missing metrics | Metrics Server/adapter, metrics API, requests | `describe hpa`, APIService, metrics | Not necessarily an app code bug |
| HTTP 200 yet wrong business outcome | App, database, message broker, dependencies | Traces, business logs/metrics, synthetic tests | Passing probes doesn't guarantee valid logic |
| Lost data or duplicate transactions after rollout | App, state management, migrations, retries | Logs, DB audit, queue offsets, release history | Kubernetes doesn't understand business transactions |

### 9.1. Core observation command set

```bash
# Kubernetes objects and controller progress
kubectl -n <namespace> get deployments,replicasets,pods,services
kubectl -n <namespace> describe deployment <deployment-name>
kubectl -n <namespace> describe pod <pod-name>
kubectl -n <namespace> get events --sort-by=.lastTimestamp

# Container logs (--previous data exists only if a prior container ran)
kubectl -n <namespace> logs <pod-name> -c <container-name> --tail=100
kubectl -n <namespace> logs <pod-name> -c <container-name> --previous --tail=100

# Service paths and storage
kubectl -n <namespace> get endpointslices
kubectl -n <namespace> get pvc

# Nodes and resource usage (requires appropriate permissions)
kubectl get nodes -o wide
kubectl top nodes
kubectl top pods -n <namespace>
```

`kubectl top` requires an active Metrics API. Events have finite retention, and log/metric permissions vary across clusters; correlate with application traces, external metrics, and API errors when needed.

### 9.2. Isolating failures along the dependency chain

```mermaid
flowchart TD
    S["User reports error"] --> A{"Did the request reach the endpoint/app?"}
    A -->|No| N["External DNS, LB, ingress, CNI, Service, NetworkPolicy"]
    A -->|Yes| B{"Is the Pod Ready?"}
    B -->|No| P["Deployment, scheduler, kubelet, image, probes, volumes"]
    B -->|Yes| C{"Is the app returning errors or slow?"}
    C -->|Yes| D["App logs, traces, database, cache, broker, SLOs"]
    C -->|No| E["Inspect client path, auth, and business data"]
```

This diagram shows an **isolation order**, not a rigid fault mapping. A network issue can still break readiness checks; an application bug can still manifest as an HTTP timeout. Real evidence guides each next step.

---

## 10. End-to-End Scenario: Deploying an Ordering System

Suppose a product needs an `orders` API and a transaction worker consuming from a message queue. Plan for three API replicas, a worker scaling with backlog, and order records persisted in a database.

### 10.1. Splitting tasks before release

**Application team** must:

1. Design endpoints, authentication, authorization, validation, and error contracts.
2. Build tested images; manage versioning and backward-compatible rollbacks/migrations.
3. Configure readiness/liveness/startup probes, `requests`/`limits`, graceful shutdown, and worker idempotency.
4. Instrument metrics such as order success rate, order completion latency, and queue backlog.
5. Define timeouts, retries/backoff, duplicate-transaction protection, and database connection limits.
6. Test recovery after Pod replacement and temporary dependency disconnects.

**Platform team** must:

1. Provide clusters, node pools, CNI, DNS, dataplane, API/RBAC, and operational policies.
2. Deploy/integrate Ingress/Gateway, TLS, certificates, and external DNS/LB as designed; ensure proper routing and network policies.
3. Provide storage or managed database connectivity per agreement, plus metrics/logging/tracing and baseline alerts.
4. Provide node autoscaling if needed, quotas/capacity, and cluster upgrade/recovery runbooks.
5. Provision permissions and Secrets safely, avoiding cluster-wide admin rights on application service accounts.

**Data/security team** (if separate) verifies backup/restore policies, data retention, access controls, and transaction recovery drills.

### 10.2. Four illustrative incidents

**Incident A — API scales from 3 to 8 Pods yet latency stays high.**  
HPA or an operator changed replicas, controllers created Pods, and scheduler/kubelet ran them. If the database is hitting connection pool limits, adding Pods worsens database contention. Measure the bottleneck and downstream caps; do not blame the autoscaler wholesale.

**Incident B — Deploy succeeds, users still see HTTP 500s.**  
The rollout may have passed readiness probes, yet the new API version issues queries incompatible with the database schema or has flawed business logic. The app team must investigate traces, logs, and end-to-end tests; rollback/migration decisions must verify data compatibility.

**Incident C — Node fails; worker reprocesses a message and creates two transactions.**  
Kubernetes can create a replacement Pod via controllers; the broker redelivers unacknowledged messages per consumer semantics. Safe reprocessing depends on idempotency keys, transactions, and broker ack semantics. **Pod self-healing does not equal exactly-once processing.**

**Incident D — Kubernetes reports Pods `Ready`, yet customers cannot reach the domain.**  
Trace along the request path: external DNS, Load Balancer, Ingress/Gateway controller, TLS, NetworkPolicy, Service, endpoints, and containers. `Ready` proves only the declared health condition, not the entire external ingress chain.

### 10.3. “Definition of Ready” before production operations

Useful joint checklist for both teams:

- **Workload:** controlled image source/version; probes reflecting real readiness; load-tested requests/limits; graceful shutdown; controlled rollouts.
- **Capacity and HA:** replicas aligned with failure domains, scheduling/topology; capacity and autoscalers operating inside quotas with exhaustion plans.
- **Networking:** Service selectors, ports, DNS, TLS, ingress/egress, and policies tested from realistic client locations.
- **Security:** least-privilege ServiceAccount, app-enforced end-user authorization, managed/rotated credentials, appropriate container security context.
- **Storage/data:** verified StorageClass/CSI, tested backups & restores, agreed RPO/RTO, safe migrations.
- **Observability:** dashboards, SLIs/SLOs, correlated traces/logs, routed alerts, actionable runbooks.
- **Release:** post-rollout smoke tests, rollback criteria, schema/protocol compatibility, safeguards against data loss or duplication.

This is a baseline checklist; every organization must tailor it to product risk, compliance, and platform maturity.

---

## 11. Misconceptions to Correct Immediately

**“Kubernetes has health checks, so the app needs no monitoring.”**  
Probes only give signals for kubelet and Services to react. User-facing latency, error budgets, business KPIs, and silent data corruption require dedicated telemetry.

**“Kubernetes restarts containers, so apps don't need retries.”**  
Restarts do not rescue dropped connections or in-flight requests. Timeouts, sensible retries, backoff, circuit breakers, and idempotency must be built into communicating services.

**“Using StatefulSet makes a database highly available.”**  
StatefulSet manages stateful identities, ordering, and volumes. Database replication, leader election, failover, and consistency rely on the database software/operator and sound configuration.

**“Using Secrets means sensitive data is always encrypted and rotated.”**  
Secrets are Kubernetes objects with access controls; encryption at rest, external secret managers, rotation, and credential reloading in apps are additional responsibilities.

**“Kubernetes automatically places Pods optimally for business latency.”**  
The scheduler evaluates declared constraints, resources, and configured policies. It does not inherently know user locations, data locality, or database query costs without explicit constraints.

**“Creating an Ingress manifest opens access to all networks.”**  
You need a supporting controller, healthy endpoints, DNS, TLS, routing, firewalls, and containers listening on the right ports. The Ingress API declares intent; controllers and infrastructure realize it.

**“NetworkPolicy locks down the network, so the app needs no authorization.”**  
Policies govern network-layer connections via the CNI; app authorization determines which user can invoke business actions. Both layers complement each other.

**“Backing up a PVC is enough to restore a system.”**  
Apps may require transaction-consistent backups, logs, encryption keys, schemas, configuration, and tested restore procedures. The goal is restoring services and data within real RPO/RTO targets.

---

## 12. Self-Assessment Questions and Suggested Answers

**1. If a Deployment targets 3 replicas, all three Pods report `Ready`, yet users still cannot complete payments, where does responsibility lie?**

`Ready` only reflects probe checks; investigate the ingress path or business logic, database, payment gateway, and other dependencies. Use HTTP metrics, traces, business logs, and end-to-end tests to pinpoint the cause rather than blaming the control plane by default.

**2. Why is installing HPA alone insufficient to autoscale when traffic spikes?**

HPA needs valid metrics and sensible min/max bounds. Deployment/ReplicaSet create Pods, and the scheduler needs nodes with capacity; without node autoscaling or when blocked by quotas, Pods stay `Pending`. The app and backends must also withstand higher load.

**3. When a valid Ingress is created yet its domain is unreachable, what should you inspect?**

Verify a controller handles that `ingressClassName`, routes/Services/backends match, DNS resolves properly, load balancers/firewalls allow traffic, TLS/certificates are valid, and finally check application responses.

**4. Can a `Bound` PVC count as a database backup strategy?**

No. PVC/PV supplies storage volumes; backups, restores, consistency, RPO/RTO, and recovery testing must be engineered separately.

**5. How do RBAC and end-user business authorization differ?**

RBAC determines which identity can call Kubernetes APIs to act on cluster resources. Applications must independently check user permissions against business resources and actions on their own APIs.

**6. Why can passing probes still coincide with a broken release?**

Probes only check configured conditions. They may miss API contracts, schema migrations, performance regressions, critical request paths, or dependency failures. Add post-release smoke tests and business metrics.

**7. Since Kubernetes can recreate Pods, does a queue-processing worker still need idempotency?**

Yes. Pod replacement and broker message redelivery can both trigger duplicate processing. Workers must handle acknowledgments and duplicate protection safely using transactions/idempotency.

---

## 13. Summary of the Responsibility Assignment Model

| When asking “who is responsible?” | Short answer |
| --- | --- |
| **Who maintains Pod counts and orchestrates them?** | Kubernetes controllers, scheduler, kubelet, and runtime, based on declarations |
| **Who defines whether a Pod can serve business traffic?** | App team defines health semantics, instrumentation, and tests; Kubernetes executes probes |
| **Who delivers traffic to a Service?** | Kubernetes API/EndpointSlice with CNI, DNS, dataplane, and networking add-ons |
| **Who provides HTTPS from the Internet?** | Ingress/Gateway controller, certificates/DNS/LB, and integrated infra; app owns routes and business security |
| **Who scales under heavy load?** | Metrics/HPA decide replicas; scheduler and node autoscaler/infra supply capacity; app and backends process load |
| **Who ensures data is neither lost nor corrupted?** | App/database/storage/backups together with tested recovery procedures |
| **Who authenticates and authorizes app API calls?** | The application itself or an integrated identity/gateway layer |
| **Who leads when an incident spans multiple layers?** | Designated incident lead, collaborating with each layer's owners using evidence to isolate faults |

**Core principle:** Kubernetes manages **where and how workloads are orchestrated** per declaration; the application manages **correct behavior, data, and user experience**; supporting components and infrastructure deliver **operational capabilities Kubernetes core does not provide completely by itself**. Strong production design verifies contracts between layers, establishes clear ownership, and validates every link using real telemetry.

### References

- [Kubernetes Components](https://kubernetes.io/docs/concepts/overview/components/) — Roles of cluster components and add-ons.
- [Kubernetes Controllers](https://kubernetes.io/docs/concepts/architecture/controller/) — Reconciliation loops and desired state.
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Managing rollouts and replicas.
- [Service](https://kubernetes.io/docs/concepts/services-networking/service/) — Service API, endpoints, and access types.
- [Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/) — Declaring inbound routing and controller requirements.
- [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PV/PVC and storage abstractions.
- [Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/) — Scaling workloads via metrics.
- [Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — Startup, liveness, and readiness probes.
- [RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Permissions on the Kubernetes API.
