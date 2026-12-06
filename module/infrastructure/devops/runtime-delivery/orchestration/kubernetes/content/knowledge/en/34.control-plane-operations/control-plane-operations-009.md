# Assessing Residual Operational Responsibilities in Managed Kubernetes

> **Chapter:** Control plane operations
>
> **Scope:** Evaluating the shared responsibility model when running Kubernetes on a cloud provider's managed service. Focuses on platform, security, and application team duties across the Kubernetes API, cluster config, nodes, Pods, Deployments, Services, networking, storage, scheduling, RBAC, autoscaling, observability, upgrades, and incident recovery under desired-state principles.

## 1. What does managed Kubernetes offload, and what remains?

When self-managing Kubernetes, an organization typically installs, maintains, and secures core **control plane** components: API server, etcd, scheduler, controller-manager, certificates, HA setup, version upgrades, and control plane recovery.

With **managed Kubernetes**, the provider operates part or most of the control plane. Common examples include managed Kubernetes offerings on cloud platforms; **actual SLAs and scope vary by provider, version, cluster tier, and operating mode**. Provider-managed control planes do not automatically make workloads, data, or the overall system highly available or secure to enterprise standards.

Two illustrative situations:

- **The cluster's API server is ready**, yet the `checkout` Deployment's Pods repeatedly hit **OOMKilled**, or its Service lacks healthy EndpointSlices. The provider may be fulfilling its control plane obligation while users still cannot place orders.
- **Applications continue serving on existing Pods**, while the Kubernetes API becomes temporarily unreachable. Some user requests may still succeed across existing datapaths, yet Deployment edits, new Pod scheduling, controller loops, and self-healing are impacted.

**Operational conclusion:** separate **API/control plane availability**, **workload execution infrastructure availability**, and **user-perceived service quality**. These are three distinct SLI groups; none guarantees the other two.

### Responsibility diagram

~~~mermaid
flowchart TB
    P["Managed Kubernetes provider"] --> CP["Managed control plane<br/>API server, etcd, and control-plane components"]
    C["Platform / cluster owner team"] --> CFG["Cluster configuration, versions, node pools,<br/>identity, add-ons, policies, capacity"]
    S["Security team"] --> SEC["Access reviews, security baselines,<br/>key management, audit, and response"]
    A["Application team"] --> W["Images, Pods, Deployments, Services,<br/>probes, SLOs, data, and runbooks"]
    CP --> K["Kubernetes API / desired state"]
    CFG --> K
    SEC --> K
    K --> DP["Data plane: nodes, runtime, CNI, CSI"]
    W --> DP
    DP --> U["End-user service"]
~~~

This diagram shows **logical** responsibilities; it does not mean providers never operate the data plane. Some services also manage worker nodes or restrict infrastructure knobs. Always verify the **specific product and cluster mode** before locking down ownership.

## 2. Managed Kubernetes modes and why no single matrix fits all

"Managed Kubernetes" spans several management levels:

| Model | Provider typically operates | Cluster team must still define |
| --- | --- | --- |
| **Managed control plane + customer-managed worker nodes** | Control plane, API endpoint, and control components per contract | Node OS, runtime, patching/lifecycle, node pools, Kubernetes add-ons, workloads, networking, and storage |
| **Managed control plane + managed node groups/pools** | Control plane and parts of node provisioning/replacement/upgrades | Upgrade policies, capacity, allowed node configs, workloads, quotas, disruptions, security |
| **Autopilot/automatic/serverless Pod mode** | Most node provisioning, placement, and runtime hidden from direct customer access | Resource requests, Pod specs, images, permissions, workload health, networking/data, cost, SLOs, and product limits |
| **Clusters delivered via internal platform** | Internal platform team sits between provider and app teams | Support/platform ownership boundaries, manifests, CI/CD, alert routing, backups, and escalation paths |

**Difference between "managed" and "fully automatic":** a managed node pool may still require the customer team to trigger upgrades, pick node images, or set maintenance windows. Conversely, automatic modes may abstract nodes away and disallow host-level commands. Never copy self-managed node runbooks verbatim into environments prohibiting node access.

### Mandatory questions when adopting a service

1. Who owns, patches, and monitors the **control plane**, including etcd, scheduler, and API server?
2. Who selects **Kubernetes minor versions** and approves upgrade timing? When can the provider auto-upgrade or end support?
3. Who deploys, upgrades, and debugs **CNI, CSI, CoreDNS, metrics-server, ingress controllers, and admission controllers**?
4. Who manages **node OS/images, runtime, kubelet configs, IP capacity, and node autoscaling**?
5. Who configures **cloud IAM, Kubernetes RBAC, pod/workload identity, network policies, secrets, and encryption keys**?
6. Who backs up and restore-tests **Kubernetes object state, application data, PVs/PVCs, and external dependencies**?
7. Which **logs/metrics/audits** does the provider supply, with what retention, who can read them, and who enables/routes them?
8. When the API fails, Pods stall Pending, or an AZ drops, **which team gets paged first, who has fix authority, and when do you escalate to provider support**?

If these answers remain unclear, a project has not finished its operational responsibility review even if the cluster provisioned cleanly.

## 3. Practical responsibility matrix

Labels below serve as a **starting proposal for discussion**:

- **Provider:** managed Kubernetes vendor.
- **Platform:** customer-side infrastructure/cluster operations team.
- **Security:** identity and security governance team.
- **App:** service development/operations team.

Never treat this table as a substitute for **service contracts, official product documentation, or internal processes**. For each row, explicitly assign **Accountable, Responsible, verification evidence, and escalation paths**.

| Activity | What provider typically handles | What customer must own or verify |
| --- | --- | --- |
| API server/etcd control plane | HA operations, patching, monitoring, and platform recovery per SLA | Choosing configs/endpoints, user-perspective monitoring, support path; managing API access controls |
| Scheduler/controller-manager | Running and maintaining managed components | Declaring requests, affinities, taints, topology, replicas, and application controllers |
| Kubernetes versions | Publishing support calendars, upgrade mechanisms, and upgrading managed parts | Planning upgrades, auditing deprecated APIs, add-on and application compatibility |
| Node pools & runtime | May provision, replace, and patch nodes in managed node modes | Capacity sizing, maintenance windows, labels/taints, disruption budgets, model-appropriate node monitoring |
| CNI / cloud networking | Platform integrations and optionally certain managed add-ons | Subnets/IP sizing, routing, egress, firewalls, NetworkPolicies, private access, and quotas |
| CSI / persistent storage | Disk/file/object services, drivers, or packaged add-ons | StorageClasses, PVCs, permissions, topology, encryption, snapshots, data backups, and failover |
| IAM & Kubernetes RBAC | Platform authentication and cloud identity services | Mapping users/groups, role bindings, least privilege, access reviews, revocations |
| Secrets / keys | May supply KMS, encryption-at-rest, and integrations | Secret classification, access policy, key/credential rotation, secret distribution, app data handling |
| Workloads | Orchestration environment as documented | Images, manifests, probes, resources, autoscaling, rollouts, patching, SLOs, dependencies |
| Backup/DR | May maintain internal control plane recovery as part of the service | Designing and testing backup/restore for app data, Kubernetes objects, GitOps configs, and DR |
| Observability | Exposes selected logs/metrics/APIs or integrations | Enabling collection, retention, dashboards, alerts, tracing, runbooks, and response |
| Incidents | Fixing managed component outages, providing support | Triage, blast-radius assessment, workload mitigation, gathering evidence, and coordination |

From this general table, build a **cluster-specific RACI**: **Responsible**, **Accountable**, **Consulted**, **Informed**. Every row needs a single clear **Accountable** owner; "provider support exists" never makes the vendor Accountable for your application's SLOs.

### Abbreviated RACI example for checkout-api

| Decision / action | Provider | Platform | Security | App |
| --- | --- | --- | --- | --- |
| Choosing Kubernetes upgrade window within allowed schedule | Consulted | **Accountable / Responsible** | Consulted | Consulted |
| Checking CRDs, webhooks, API manifests before upgrade | Informed | **Accountable** | Consulted | **Responsible** for app parts |
| Cluster user permissions and Pod cloud-API identity | Informed | Responsible for platform config | **Accountable** for policy | Consulted |
| Fixing OOMKilled Pods due to code or sizing | Informed | Consulted on capacity | Informed | **Accountable / Responsible** |
| Managed API server outage | **Responsible** for provider side | **Accountable** for customer incident coordination | Informed | Responsible for checking service impact |
| Backing up checkout database data | Depends on DB service | Consulted on infra | Consulted on policy | **Accountable** for data & recovery |

This RACI is an **illustrative template** to tailor to your organization. "Accountable for customer incident coordination" does not grant permission to repair the provider's control plane. For support tickets, record **ticket IDs, escalation timestamps, and SLA status**.

## 4. Identity, RBAC, and cluster security responsibilities

A managed control plane does not decide who may edit Deployments, read Secrets, create ClusterRoleBindings, or pull from private registries. Those decisions require explicit policies from the cluster-owning teams.

### Distinct permission layers

1. **Cloud IAM:** who can create/delete clusters, alter node pools, view provider logs, call cloud APIs, or retrieve endpoint credentials.
2. **Kubernetes API authentication:** how caller identities are verified through managed cluster auth integrations.
3. **Kubernetes RBAC:** which API resources and namespaces an authenticated identity may access.
4. **Workload identity:** how Pods/ServiceAccounts obtain cloud API permissions via platform-supported mechanisms.
5. **Network/data access:** even with RBAC, apps remain governed by NetworkPolicies, firewalls, database credentials, and filesystem/storage rights.

**Never conflate Cloud IAM with Kubernetes RBAC.** Having read access to a cluster in the cloud console does not guarantee Kubernetes RBAC to read Secrets via the API. Conversely, broad Kubernetes role bindings can enable severe impact even for someone lacking cloud infrastructure admin privileges.

### Least-privilege principles

- Never grant **cluster-admin** by default to all developers or pipelines.
- Use **group- and namespace-scoped role bindings**, review periodically, and remove stale permissions.
- Separate human operator accounts, controller automation, and workload ServiceAccounts.
- Use workload identity or short-lived credentials per platform capabilities; avoid embedding long-lived cloud keys in Secrets.
- Protect Kubernetes Secrets with **RBAC, encryption at rest, and access controls**. Plain Kubernetes Secrets are not end-to-end encrypted by default for applications; base64 in YAML is encoding, not encryption.
- Enable **audit logs** for sensitive operations per requirements and retention policies; protect audit log access as well.
- Audit **admission policies**, Pod Security Admission, or policy engines; never assume the provider enables every policy automatically.

Example permission checks from current kubeconfig:

~~~bash
kubectl auth can-i get deployments -n shop
kubectl auth can-i update deployments -n shop
kubectl auth can-i get secrets -n shop
kubectl auth can-i create clusterrolebindings
~~~

These are **permission-evaluation queries**, not mutating actions. Results reflect only the **current identity/context**, not all users.

Example ServiceAccount for a Pod that does not need to call the Kubernetes API:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout-api
  namespace: shop
automountServiceAccountToken: false
~~~

This suppresses automatic mounting of Kubernetes API tokens into Pods using that ServiceAccount unless overridden. It does not replace NetworkPolicies, cloud IAM, registry credentials, or Secret controls. If an app does need API access, grant least-privilege RBAC with proper short-lived token mechanisms rather than copying permanent tokens.

## 5. Networking, Services, and storage still require design

### 5.1. Networking

Even with a managed control plane, platform/app teams must still plan:

- **Pod CIDR, Service CIDR, subnet IP capacity**, and node/Pod scaling headroom under cloud network limits.
- **Ingress/Gateway/LoadBalancer**: failure domains, health checks, TLS, WAF, public/private exposure, and zone fault tolerance.
- **Service/EndpointSlice**: selectors, readiness, ports, network policies, and Pod → Service → Pod path verification.
- **Egress**: SNAT/NAT gateways/proxies, DNS, routes, firewalls, external allowlists, and cross-AZ/region costs.
- **CNI add-ons**: versions, upgrade policies, and NetworkPolicy enforcement capabilities.
- **Recovery after node/zone outages**: routing traffic to healthy backends with sufficient capacity and avoiding single-gateway SPOFs.

A Running Pod behind a Service with no Ready endpoints or blocked by NetworkPolicy will still return 503/timeouts to users. That is normally workload/platform responsibility unless evidence points to provider-managed networking.

### 5.2. Storage and data

**Control plane etcd** and **PersistentVolume/DB data** are two separate layers. Providers may back up etcd internally for managed service recovery, yet that **does not automatically let customers restore individual Deployments, ConfigMaps, or databases at arbitrary points in time**.

Customer teams must own:

- Choosing appropriate **StorageClasses**, access modes, volume binding, encryption, snapshot capabilities, and retention.
- Defining **RPO** (acceptable data loss) and **RTO** (target recovery time) for every critical system.
- Verifying stateful service replication/quorum, zone-bound volume constraints, and failover behavior.
- Backing up **both Kubernetes configurations and application data**; GitOps manifests restore resource definitions, not data inside PVCs or databases.
- Testing restores independently in isolated environments, confirming data integrity and post-restore access permissions.

For example, a three-replica StatefulSet spread across three zones will not automatically achieve data HA if all replicas rely on a single-zone volume or application replication is misconfigured.

### 5.3. Node pools and scheduling

Where customers still manage nodes/pools, they remain responsible for:

- Selecting machine types, node OS/images, capacity, zone distribution, and quotas.
- CPU/memory/ephemeral-storage requests, taints/tolerations, topology spread, and Pod anti-affinity.
- Reserving capacity for **rolling updates, Pod surge, HPA scale-up, and losing one node/zone**.
- Monitoring `DiskPressure`, `MemoryPressure`, container runtime, image pulls, inodes, and log growth.
- Planning node patching/draining alongside PodDisruptionBudgets and Pod replacement headroom.

Even with managed nodes, **workload compatibility, probes, disruption tolerance, and target capacity** remain customer responsibilities. Read the exact product mode to see who applies OS patches, when nodes recycle, and whether deferrals exist.

## 6. Responsibilities for desired state, Deployments, scheduling, and autoscaling

The control plane runs **reconciliation**, yet cannot tell whether your declared desired state is good or bad. If a critical API Deployment declares **replicas: 1**, controllers faithfully maintain that single Pod while the service still cannot survive a node loss.

### Who owns each decision?

| Kubernetes mechanism | What the platform provides | What the customer team must define |
| --- | --- | --- |
| **Deployment / ReplicaSet** | Controller maintaining Pods per spec | Replica counts, rollout strategy, images, probes, resources |
| **Service / EndpointSlice** | API and supporting controllers | Selectors, ports, readiness, routing, and reachability checks |
| **Scheduler** | Schedules Pods onto eligible nodes | Requests, limits, affinities, topology, taints, quotas, and capacity |
| **HPA** | Scales replicas from provided metrics | Min/max replicas, target metrics, reliable metric sources, and capacity bounds |
| **Cluster/node autoscaler** | Adds/removes nodes if integrated | Node pool setup, quotas, IPs, scale bounds, placement, disruptions |
| **PDB** | API limiting voluntary evictions via Eviction API | `minAvailable`/`maxUnavailable` values compatible with node maintenance |
| **RBAC/Admission** | Access and configuration control APIs | Roles, policies, governance, validation, and change testing |

**HPA cannot fix insufficient capacity in a zone** if node pools cannot scale, and PDBs cannot stop physical failures from taking down nodes. Scaling replica counts via autoscaling must be verified against **real capacity and SLOs**, not just controller status.

### Minimal Deployment example with availability policy

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: shop
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: checkout-api
      containers:
        - name: checkout-api
          image: registry.example.org/shop/checkout-api:v1
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "300m"
              memory: "256Mi"
            limits:
              memory: "768Mi"
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
~~~

This is an **illustrative snippet**, not a complete production config. Container images, probes, resource specs, and replicas must be measured in practice; prefer pinning images by digest. **`ScheduleAnyway`** only prefers zone balance and does not guarantee Pods in every zone. **`maxUnavailable: 0`** cannot prevent Pod loss from node/zone failures, while **`maxSurge: 1`** requires spare capacity for new Pods during rollouts.

## 7. Lifecycle and Kubernetes upgrades: an often-overlooked duty

A managed cluster does not automatically keep application manifests, CRDs, or webhooks compatible with newer Kubernetes releases. Changes in **Kubernetes APIs, controller behaviors, admission webhooks, CNI/CSI add-ons, and node runtimes** can break workloads during upgrades.

### Owned upgrade workflow

~~~mermaid
flowchart LR
    A["Provider publishes version and support scope"] --> B["Platform schedules and assesses risk"]
    B --> C["App + Security audit APIs/CRDs/webhooks/add-ons"]
    C --> D["Test in comparable staging"]
    D --> E["Approve and prepare rollback/mitigation"]
    E --> F["Upgrade via service workflow"]
    F --> G["Verify API, nodes, controllers, workloads"]
    G --> H["Confirm SLOs and close change"]
~~~

**Checklist before every upgrade:**

1. Confirm **current version, target version, and control plane/node upgrade order** per provider docs; never assume you can skip minor versions.
2. Scan for **deprecated/removed APIs** across Helm manifests, GitOps repos, operators, CRDs, custom controllers, and webhooks.
3. Verify **version compatibility** for CoreDNS, CNI/CSI, metrics-server, ingress, policy engines, service meshes, and CRDs.
4. Review **admission webhooks**: timeouts, certificates, endpoint readiness, and `failurePolicy`; broken webhooks can reject or stall API calls.
5. Test **node rotation/drain**, PDBs, topology spread, rollout `maxSurge`, volume detach/attach, and Pod startup times.
6. Prepare backups/restores and **mitigation** plans if workloads fail; never assume a control plane upgrade can roll back directly.
7. Watch API and application SLIs throughout the upgrade window, logging events and change timestamps.

Some providers enforce **auto-upgrades, mandatory support windows, or downgrade restrictions**. Check official documentation/contracts for the specific cluster, especially before irreversible changes.

### Admission webhooks are user-side extensions that can impact the control plane

Suppose a `ValidatingWebhookConfiguration` deployed by the platform team sets **`failurePolicy: Fail`**. When the webhook backend becomes unavailable, the API server rejects matching mutations. The managed API server itself is healthy, yet customer Pod/Deployment creation is blocked.

Clarify:

- Who owns the webhook's Deployment, Service, and Certificates?
- Does the webhook have adequate **replicas, PDBs, topology spread, readiness, timeouts**, and monitoring?
- Which request types get blocked if the webhook goes down?
- Who holds authority to run an approved **break-glass** procedure to restore resource creation?

**Never flip `failurePolicy` to `Ignore` across the board during an incident** without understanding security consequences. That is a risk decision requiring an accountable owner and approval audit trail.

## 8. Observability: measuring control plane and service at two layers

Providers may offer metrics, logs, audit logs, or health statuses for the control plane; depth and detail vary by service. Customers must verify **what is actually observable** and what they must collect themselves.

| Layer | Signals to watch | Impact and action |
| --- | --- | --- |
| **API server** | Request error rate, latency, throttling/429s, endpoint reachability | Affects admin actions, controllers, and reconciliation |
| **Controller/scheduler** | Pending Pods, `FailedScheduling`, non-progressing Deployments, reconciliation delays | Workloads fail to reach desired state |
| **Node/data plane** | Node Ready, pressures, runtime errors, allocatable/requests, CNI/DNS/CSI | Pods fail to start, network/storage errors |
| **Workload** | Ready/available replicas, restarts, OOMKilled, saturation, rollout events | Whether backends can serve traffic |
| **User experience** | 5xx/gRPC errors, success rate, latency, synthetic probes, business KPIs | True service SLIs/SLOs |
| **Security/governance** | API audit logs, role/policy edits, admission failures | Risk changes and investigation evidence |

### Do not confuse the two SLA/SLO types

- **Provider control plane SLA** is a contractual commitment. It may measure API endpoint availability under specific conditions; read definitions, exclusions, and regional terms carefully.
- **`checkout-api` SLO** measures transaction completion, 5xx rates, latency, and business behavior experienced by users.

The control plane meeting SLA does not prove `checkout-api` meets its SLO. Conversely, brief API server downtime does not immediately kill serving Pods; yet if new nodes must schedule, Pods must be replaced, or configs updated, risk climbs rapidly.

### When the provider does not expose internal metrics

Do not assume you can scrape all API server, etcd, or scheduler metrics directly. In managed Kubernetes, internal endpoints are often locked down or unexposed. Use authorized signals instead:

- Metrics and health checks provided via the cloud service.
- External API probes from a trusted source at controlled intervals.
- Kubernetes events and Pod/Deployment/HPA/Pending statuses.
- Provider status pages/support tickets and enabled logs.
- Application synthetic checks to measure customer impact.

Surface **No data** explicitly; never display missing data as 100% healthy. Alerts need dedicated **on-call rotations, severities, runbooks, and escalation paths** for platform vs. application layers.

### Read-only inspection commands

~~~bash
# Check context and Kubernetes API reachability
kubectl config current-context
kubectl cluster-info
kubectl get --raw /version

# Workload and node status
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get deployments -A
kubectl get events -A --sort-by=.lastTimestamp
~~~

`kubectl get --raw /version` and cluster-wide queries may be blocked by RBAC; an authorization denial does not mean the API server is down. Avoid pasting kubeconfigs or tokens into logs/tickets; capture only minimal, redacted diagnostic info.

## 9. Backups, recovery, and disaster recovery (DR)

Common fallacy: "the managed control plane backs up etcd, so we don't need backups." Provider-internal backups usually serve **provider service recovery**, not customer-downloadable, point-in-time, per-resource restoration.

### Three layers to protect

| Layer | Examples | Required recovery mechanism |
| --- | --- | --- |
| **Cluster definition** | Terraform/IaC, policies, node pool configs, cluster add-ons | Versioned config code, cluster provisioning permissions, environment rebuild runbooks |
| **Kubernetes application state** | Namespaces, Deployments, Services, ConfigMaps, CRDs/CRs, RBAC, GitOps manifests | Restore from Git/IaC/Kubernetes backups respecting CRD and controller ordering |
| **Persistent business data** | Databases, queue data, PVC snapshots, object storage | Consistent backups, replication/failover, restore testing, and RPO/RTO validation |

Backups stored inside the same cluster/region/account may fail during regional outages or account compromises. Evaluate **storage isolation, deletion permissions, immutability, encryption keys, and recovery steps when original cluster access is lost**.

### Illustrative RPO/RTO

Suppose checkout requires:

- **RPO = 5 minutes**: target maximum data loss of 5 minutes.
- **RTO = 30 minutes**: target restoration of essential functions within 30 minutes.

To meet these, operations must demonstrate:

1. Data replicates/backs up frequently enough and restores cleanly with transaction consistency.
2. Standby clusters or regions can access container images, secrets, configs, and dependencies.
3. Cloud resources, DNS, LBs, routing, and quotas for failover are planned ahead.
4. Detection, decision-making, and recovery steps fit inside the 30-minute RTO.
5. Drills measure **incident start, recovery data point, and time transactions resume**.

Deployment manifests in Git alone do not prove RPO; database backups alone do not prove RTO. **Provider internal control plane recovery** also does not restore business data.

## 10. Runbook: when a managed control plane shows instability

### Scenario A — Kubernetes API unreachable

**Symptoms:** multiple operators or automation pipelines hit timeouts/5xx calling the API; running Pods may keep serving.

1. Confirm failure scope across **multiple clients or networks**, separating DNS/private endpoints/VPN/IAM from actual API health.
2. Record **timestamps, cluster identifier per org policy, private/public endpoint type, error codes, latency, and request IDs if provided**; redact tokens and sensitive data.
3. Check provider status dashboards and cloud control plane logs/metrics if authorized.
4. Assess app SLIs immediately: 5xx, latency, Ready Pods via still-working observability. Never assume apps are down just because `kubectl` times out.
5. If evidence points to the provider-managed API, open a prioritized support ticket with sufficient observations.
6. Meanwhile, pause unnecessary changes that depend on the API. App teams focus on mitigations in layers still controllable per runbooks.
7. Once the API recovers, check reconciliation backlogs, Pending Pods, rollouts, HPAs, controllers, and resource drift before closing the incident.

**Never run commands targeting provider etcd or control plane static Pods**, because customers lack ownership and safe access to those components.

### Scenario B — API healthy yet rollouts do not finish

**Symptoms:** `cluster-info` works; the `checkout` Deployment never reaches Available, with Pods Pending or `ImagePullBackOff`.

1. Inspect rollout status, Pod events, node conditions, requests/limits, and scheduling constraints.
2. Categorize into **scheduler capacity**, registry/image pulls, CNI/DNS, CSI volumes, readiness, PodDisruptionBudgets, or admission webhooks.
3. Separate platform-installed add-ons from provider-managed components.
4. Fix within **owned manifests, node pools, or add-on configs**. Never escalate to the provider merely saying "Kubernetes won't run Pods" without evidence.
5. If logs/runtime point to node images or managed components, coordinate with provider support supplying versions, node pools, timestamps, and events.
6. Monitor checkout Available count, error rate, and latency post-mitigation rather than stopping at `rollout status`.

~~~bash
kubectl -n shop get deployment checkout-api
kubectl -n shop rollout status deployment/checkout-api
kubectl -n shop get pods -l app=checkout-api -o wide
kubectl -n shop describe deployment checkout-api
kubectl -n shop get events --sort-by=.lastTimestamp
kubectl get nodes -o wide
~~~

### Scenario C — Control plane upgraded, now new Pods fail creation

**Symptoms:** API works, yet creating new Pods or updating resources is rejected while existing workloads keep running.

1. Capture a **sample create/update error**, noting HTTP status and Kubernetes Status reason.
2. Check against **CRDs, admission webhooks, removed APIs, RBAC, and new policies**.
3. Verify webhook Services have Ready endpoints, valid certificates, appropriate timeouts, and check `failurePolicy`.
4. Verify API/resource versions used by apps are still served; review operators/add-ons.
5. If a customer-owned webhook blocks critical operations during a severe outage, follow an **approved break-glass runbook** with auditing, minimal scope, and rollback; never mass-delete admission controls.
6. Test creating/updating a **safe resource in staging or a test namespace**, then observe controller reconciliation and applications.

### Scenario D — Zone outage

**Symptoms:** multiple nodes go `NotReady`, Services lose endpoints, and latency climbs after an infrastructure event.

- Check Pod placement across nodes/zones, remaining Ready replicas, and whether traffic shifts to healthy zones.
- Check remaining capacity, autoscalers, IP/resource quotas, and Pod topology constraints.
- Verify data, volumes, and dependencies are truly multi-zone rather than merely running Pods across zones.
- Cross-check provider events and file a ticket if managed infrastructure is impaired.
- Recover using approved app/platform procedures; monitor SLIs throughout.
- Afterward, reassess **N−1 zone capacity**, RTO, and Pod rebalancing needs.

## 11. Practice exercise: mapping shared responsibility for a cluster

This lab focuses on **read-only inspection and decision-making**. Perform it against a staging cluster or authorized information without altering the control plane, permissions, or production services.

### Part A — Collect technical inventory

Use only an authorized context:

~~~bash
kubectl config current-context
kubectl version --client
kubectl get --raw /version
kubectl get nodes -o wide
kubectl get namespaces
kubectl get deployments -A
kubectl get pods -A -o wide
kubectl get storageclasses
kubectl get ingressclasses
kubectl get horizontalpodautoscalers -A
kubectl get poddisruptionbudgets -A
~~~

**Record:** managed service name and cluster mode per platform docs; Kubernetes version; how node pools are provisioned; node/zone counts; system namespaces; active add-ons and controllers; key Services/Ingresses/StorageClasses/HPAs/PDBs.

Do not infer solely from **node names** or Pod labels that the provider manages a given add-on. Verify against cluster documentation and internal ownership records. Some cluster-wide commands require broader RBAC; if denied, record **RBAC limitation** rather than requesting admin privileges just to complete the lab.

### Part B — Inventory extension components

~~~bash
kubectl get apiservices
kubectl get customresourcedefinitions
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get networkpolicies -A
~~~

From results, fill in:

| Component | Who installs? | Who upgrades? | Who receives alerts? | What breaks if it fails? |
| --- | --- | --- | --- | --- |
| CNI / NetworkPolicy engine | Unverified | Unverified | Unverified | Pod networking, Services, and egress |
| DNS/CoreDNS or DNS add-on | Unverified | Unverified | Unverified | Service discovery, external lookups |
| CSI driver | Unverified | Unverified | Unverified | Volume attach, mount, PVCs |
| Ingress/Gateway controller | Unverified | Unverified | Unverified | User request path |
| Admission webhook/policy engine | Unverified | Unverified | Unverified | May block API object creation/updates |
| Metrics/observability | Unverified | Unverified | Unverified | Monitoring and autoscaling |

Any **"Unverified"** cell is an **action item**, not proof that the provider owns it.

### Part C — Verify permission boundaries

~~~bash
kubectl auth can-i list pods -A
kubectl auth can-i get secrets -n shop
kubectl auth can-i create deployments -n shop
kubectl auth can-i update validatingwebhookconfigurations
kubectl auth can-i delete nodes
~~~

Record the **checked context and identity**, yes/no outcomes, and permission owner. Do not perform real create/delete actions. If a sensitive permission returns **yes** against policy, open an RBAC review proposal via security workflows; never edit production role bindings just for a lab.

### Part D — Build RACI and incident flow

For each scenario below, fill in **Accountable, Responsible, alert receiver, diagnostic tools, SLA/SLO, and escalation path**:

| Scenario | Roles to identify | Minimum evidence |
| --- | --- | --- |
| API endpoint times out across multiple networks | Provider support + Platform on-call | Timestamps, responses/errors, provider metrics/status |
| Pods Pending due to insufficient node IPs/capacity | Platform + workload owner | `FailedScheduling`, node allocatable, subnet/IP quotas |
| New Deployment blocked by admission webhook | Webhook/policy owner + Platform + App | API error, webhook health/config, upgrade timeline |
| HPA fails to scale as expected | App + Platform metrics/autoscaler owner | HPA conditions, metric sources, requests and quotas |
| PVC fails to mount | CSI/storage owner + App | PVC events, PV topology, provider storage errors |
| Checkout service returns 503 while API stays healthy | App + Platform per signals | HTTP SLIs, EndpointSlice, Pod Ready, networking |
| Cluster disaster recovery | Platform + App + Security | IaC, backups, restore drills, RPO/RTO |

**Final lab deliverable:** a responsibility matrix with concrete owners, escalation runbooks, gap remediation list, and recovery verification plan. The lab succeeds when on-call engineers immediately know **who can actually fix what** during an incident, rather than just knowing the cluster uses managed Kubernetes.

## 12. Production readiness checklist for a managed cluster

Use this table as a review checklist across platform, application, security, and business owners. Missing evidence must be resolved before taking critical traffic.

| Check area | Acceptance question | Evidence |
| --- | --- | --- |
| **Service contract** | Are control plane SLA, support tier, deployment regions, and maintenance policies understood? | Contract docs, support contacts, decision records |
| **Ownership** | Does every add-on, node pool, webhook, storage driver, and platform policy have an owner? | RACI, on-call rotas, config repos, runbooks |
| **Identity/RBAC** | Have admin, user, CI/CD, and ServiceAccount permissions been reviewed? | RoleBinding inventory, access reviews, audit |
| **Network/Storage** | Have ingress, egress, DNS, CNI, CSI, encryption, and data durability been tested? | Test results, policies, diagrams, backup/restore |
| **Workload** | Are probes, replicas, PDBs, HPA, resource sizing, rollouts, and rollbacks verified? | Manifests, load tests, rollout tests, SLOs |
| **Upgrade** | Are schedules/version matrices, deprecation scans, add-on/webhook tests, and staging ready? | Upgrade plans, checklists, change approvals |
| **Backup/DR** | Are RPO/RTO measured via restore drills, including PVs/DBs and cluster config? | Backup reports, drill logs, recovery timings |
| **Monitoring** | Can alerts distinguish control-plane outages from user-impacting incidents? | Dashboards, alert routing, synthetic checks |
| **Security** | Are Secrets/keys, admission, network policies, and audit retention assigned? | Policies, KMS config, audit controls |
| **Incident** | Is there a path from app on-call to platform and provider support? | Runbooks, escalation contacts, incident drills |
| **Capacity/cost** | Are zone/node headroom, IP quotas, scale limits, and budgets planned? | Capacity model, quota checks, cost reviews |

### Operational quality metrics worth tracking

- **Time to detect** API loss vs. time to detect user transaction failures.
- **Incidents reassigned due to unclear ownership** or missing required permissions.
- **Upgrade success rate** after API/CRD/webhook/add-on compatibility checks.
- **Recovery time** of Deployments/Services after node or zone loss.
- **Percentage of backups restore-tested**, not merely backup job success rates.
- **Workloads lacking SLOs, readiness probes, or runbooks** upon entering production.
- **Remaining `cluster-admin` grants and long-lived credentials** after each access review.

These metrics do not replace service SLIs; they expose operational risks that a managed control plane does not solve on its own.

## 13. Case study: control plane healthy, users still cannot check out

An organization migrated `checkout-api` from self-managed Kubernetes to managed Kubernetes. Assuming the provider owned "keeping Kubernetes working," the project assigned no owner for the CNI add-on, admission webhooks, or upgrade schedule. After a cluster upgrade:

1. The API server kept accepting requests, and provider status showed no control plane outage.
2. A customer-installed admission webhook failed readiness due to a certificate issue and dependency version mismatch.
3. With **`failurePolicy: Fail`**, the webhook blocked new Pod creation matching its rules.
4. A Deployment rollout stalled; some older Pods kept running, while Ready endpoints dropped due to a concurrent error.
5. Checkout HTTP 503s spiked. HPA attempted to scale up replicas, yet no new Pods could be created.
6. The app team opened a ticket with the provider thinking managed Kubernetes owned Pod creation; meanwhile, the webhook had no on-call owner.

**Lessons from the evidence:**

- The provider may have been meeting its **API/control plane health** responsibility.
- Webhook configuration and its dependencies are **risks of customer-operated extensions** unless contracts explicitly state otherwise.
- Resolving the incident required webhook/platform owners and the app team coordinating: restoring the webhook, applying controlled changes, and verifying Pod readiness, EndpointSlices, and checkout SLOs.
- Before the next upgrade, the organization needed an **add-on ownership inventory, admission compatibility checks, staging rollouts, and a break-glass runbook**.
- Even if a provider genuinely caused a managed-layer failure, complete evidence is still necessary for escalation and contractual attribution.

This scenario shows why **"API server healthy" is never the final measure of operational success**, and why ownership reviews must cover every extension deployed by your own teams.

## 14. Common pitfalls

| Misconception | Resulting problem | Accurate assessment |
| --- | --- | --- |
| Managed means provider handles every Kubernetes incident | Unclear who fixes RBAC, CNI, workloads, PVCs, and add-ons | Build a product- and mode-specific RACI |
| Control plane SLA equals checkout SLO | Apps can return 503 while API stays available | Track API and user-facing SLIs separately |
| Managed Kubernetes automatically backs up all app data | PVs/DBs or Kubernetes objects cannot be restored | Design dedicated backup/restore with RPO/RTO |
| Cloud IAM removes the need for RBAC governance | Overly broad privileges or abused ServiceAccounts | Review IAM, Kubernetes RBAC, and workload identity |
| Provider upgrades guarantee apps stay compatible | Deprecated APIs/webhooks/add-ons break rollouts | Use staging, version matrices, and upgrade plans |
| HPA guarantees zone fault tolerance | Exhausted nodes/IPs, Pending Pods, or dead dependencies | Reserve N−1 capacity and test failovers |
| Running Pods prove the service works | Unready Pods, broken Service endpoints, or HTTP 5xx | Check readiness, EndpointSlices, and SLOs |
| No need to monitor the API since provider monitors it | Slow to notice impacts on your controllers/pipelines | Combine provider telemetry with client-side checks |
| Opening a support ticket ends investigation | Root cause may sit in customer-managed components | Triage across layers; escalate with proper evidence |
| Provider manages every add-on | Platform-installed add-ons break after upgrades | Track owners, install method, versions, and lifecycles |
| GitOps manifests alone suffice for DR | Persistent data, keys, DNS, and capacity do not self-restore | Test full restores of both config and persistent data |
| Kubernetes versions can always roll back | Many upgrades lack simple downgrades | Read official limits; prepare mitigations and restores |

## 15. Pre-handover operational checklist

Before declaring a managed Kubernetes cluster "production-ready," accountable owners must be able to answer:

1. **Boundaries:** which parts does the provider operate and which does our team operate under the chosen service mode?
2. **Permissions:** who creates/edits clusters, node pools, RBAC, admission policies, and workloads; is a documented break-glass process in place?
3. **Lifecycle:** who approves version upgrades, add-on compatibility, maintenance, node rotation, and deprecation fixes?
4. **Services:** do Pods, Deployments, Services, autoscaling, probes, topology, quotas, and rollouts meet SLOs?
5. **Data:** are cluster state, PVCs, DBs, secrets/keys, and IaC configs backed up, secured, and restore-drilled?
6. **Observability:** who receives alerts for API server, nodes/CNI/CSI, workloads, and HTTP SLIs with timely data?
7. **Remediation:** do runbooks and escalation paths exist from app → platform → provider support with clear owners and mitigations?
8. **Resilience:** have node/zone outages, webhook failures, API unreachability, and egress/storage incidents been rehearsed?
9. **Evidence:** are ownership decisions, product limits, final checks, and drill outcomes recorded for review?

**Core principle:** Managed Kubernetes reduces control plane operational burden within contractual bounds, yet **never transfers final accountability for data, workload configuration, or user experience**. A well-run cluster has clear owners, permissions, metrics, change workflows, and verified recovery across every layer while safely driving workloads back to desired state during disruptions.
