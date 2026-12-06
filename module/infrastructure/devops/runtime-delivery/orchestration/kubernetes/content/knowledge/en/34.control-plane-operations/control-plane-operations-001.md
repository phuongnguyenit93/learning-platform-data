# High-Availability Control Plane Design and API Access Path

## 1. What problem does a high-availability control plane solve?

The control plane is the set of components that decides and reconciles the **desired state** of Kubernetes. When an operator updates a Deployment, kube-scheduler selects a Node for a new Pod, a controller adjusts replicas, kubelet reports Node status, or HPA changes the replica count, all of these operations depend on the Kubernetes API to varying degrees.

If there is only a single control plane machine and that machine stops functioning, the Kubernetes API may become unreachable. Containers already running on workers **do not necessarily stop immediately**, but operations requiring the control plane—such as creating new Pods, scheduling, updating configurations, and reconciling objects—can be disrupted. A user-serving system might temporarily sustain traffic yet lose the ability to recover when another Pod or Node fails.

In the **Control Plane Operations** chapter of the Kubernetes module, the focus is on designing a fault-tolerant control path and operating it safely, ensuring the orchestration components remain capable of enforcing the desired state when infrastructure changes or a component fails.

**High availability (HA)** aims to prevent the failure of *a single component* from rendering the entire control path unavailable. A sound HA design must simultaneously consider:

- **A stable API access path:** `kubectl`, kubelet, controllers, and automation have a consistent endpoint when an API Server fails.
- **Multiple API Server replicas:** enough healthy backends remain available to handle requests and watches.
- **etcd durability and quorum:** Kubernetes state data can still be read and written when a member is lost within the design tolerance.
- **Controllers and scheduler continue operating:** leader election allows a surviving instance to take over the control role.
- **Independent failure domains:** losing a machine, a zone, or a network component must not bring down all replicas at the same time.
- **Safe operational capability:** backups, rolling upgrades, monitoring, failover drills, and certificate/access control.

**Lesson objectives:** design an HA architecture suited to kubeadm and managed Kubernetes environments; understand the API request flow, etcd quorum, and leader election; analyze failure scenarios, inspect health with read-only tools, and plan failover verification without introducing unnecessary risk to production.

## 2. Understanding component responsibilities accurately

### 2.1. Control plane and workload data path

| Component | Role | What happens when unavailable? |
| --- | --- | --- |
| **kube-apiserver** | Kubernetes API gateway; handles authentication, authorization, admission, and state access | Clients cannot interact with the API through that backend |
| **etcd** | Consistent key-value store holding API state data | Losing quorum can prevent the API from performing operations that require etcd |
| **kube-controller-manager** | Runs multiple control loops to converge toward desired state | Until an active leader is available, the corresponding control loops are disrupted |
| **kube-scheduler** | Finds a suitable Node for unassigned Pods | New Pods may remain pending scheduling |
| **Cloud controller manager** (if used) | Synchronizes cloud resources, nodes/load balancers/routes according to platform capabilities | Corresponding cloud control loops may slow down or be disrupted |
| **Load balancer / API endpoint** | Distributes client connections to usable API Servers | If the endpoint itself is a single point of failure, multiple API Servers still will not help clients connect |

Pods already running on workers are maintained by kubelet and the container runtime. **Control plane HA does not equal application HA**: workloads still need their own replicas, readiness, topology spread, Service routing, storage, and recovery mechanisms. Conversely, even a multi-replica application struggles to self-heal if the control plane cannot provision new Pods.

### 2.2. API Servers operate concurrently; scheduler/controller elect a leader

Multiple **kube-apiserver** replicas can serve requests simultaneously. They do not need a single "leader" API Server to accept HTTP requests. Therefore, API Servers are typically placed behind a load balancer with appropriate health checks.

By contrast, multiple **kube-scheduler** and **kube-controller-manager** replicas typically use **leader election** based on coordination `Lease` objects so that at any given time only the active instance in each group performs the corresponding control work. When the leader is lost, another instance can take over after a detection and election period. Leader failover is not guaranteed to have zero delay.

Do not confuse controller/scheduler leader election with **etcd Raft quorum**. etcd requires a majority of members to agree on and persist state, whereas controller/scheduler require a valid leader to execute control tasks.

## 3. How does a request flow through the control plane?

For example, an operator runs `kubectl apply` to update a Deployment.

```mermaid
flowchart LR
    CLI["kubectl / GitOps / kubelet<br/>/ automation"] --> DNS["DNS: api.k8s.example.internal"]
    DNS --> LB["API load balancer<br/>VIP / managed endpoint"]
    LB --> A1["kube-apiserver 1"]
    LB --> A2["kube-apiserver 2"]
    LB --> A3["kube-apiserver 3"]
    A1 <--> E["etcd quorum"]
    A2 <--> E
    A3 <--> E
    A1 -. "Watch / API" .-> CM["Controller manager"]
    A2 -. "Watch / API" .-> SC["Scheduler"]
```

Conceptual flow:

1. `kubectl` reads `clusters[].cluster.server` from kubeconfig, for example `https://api.k8s.example.internal:6443`.
2. DNS and the network route the connection to the **stable address**; the load balancer selects a healthy API Server backend.
3. The API Server authenticates the client identity, evaluates authorization/admission, and processes the request. State-mutating operations are written to etcd when appropriate.
4. Controllers/scheduler observe changes via the Kubernetes API and reconcile the Deployment, ReplicaSet, and Pods.
5. Kubelet on the worker observes the assigned Pod via the API and instructs the container runtime to deploy it; status is updated back.

The actual path may traverse a private endpoint, proxy, or cloud provider network infrastructure. In a managed cluster, users typically only see the stable endpoint, while API Server replicas, load balancers, and etcd are managed by the provider.

**Key takeaway:** multiple API Servers provide no HA value if every client still connects to the IP of a single control plane machine. DNS/VIP names, certificates, and load balancer infrastructure must be designed up front.

## 4. Two common HA control plane topologies

### 4.1. Stacked control plane: etcd co-located on control plane machines

```mermaid
flowchart TB
    C["Clients → API load balancer"] --> CP1["CP-1<br/>API / controller / scheduler<br/>etcd-1"]
    C --> CP2["CP-2<br/>API / controller / scheduler<br/>etcd-2"]
    C --> CP3["CP-3<br/>API / controller / scheduler<br/>etcd-3"]
    CP1 <-->|"Raft peer"| CP2
    CP2 <-->|"Raft peer"| CP3
    CP3 <-->|"Raft peer"| CP1
```

In the **stacked** topology, each control plane machine typically runs an etcd member alongside the API/controller/scheduler components. With a three-member etcd cluster, losing one control plane machine simultaneously removes one API Server and one etcd member; the two remaining machines can still maintain etcd quorum if the network and remaining components are healthy.

Advantages: fewer machines, convenient deployment with many kubeadm setups. Drawbacks: CPU/disk/network resources are shared on the host between control plane components and etcd; a host failure impacts multiple components at once.

### 4.2. External etcd: etcd cluster separated from control plane machines

```mermaid
flowchart TB
    C["Clients → API load balancer"] --> CP["3 API Servers<br/>+ controller/scheduler"]
    CP --> E1["etcd-1"]
    CP --> E2["etcd-2"]
    CP --> E3["etcd-3"]
    E1 <-->|Raft| E2
    E2 <-->|Raft| E3
    E3 <-->|Raft| E1
```

In the **external etcd** topology, etcd members run on dedicated hosts/storage platforms. API Servers connect to the configured etcd endpoints. This architecture creates clearer administrative and resource boundaries, but requires more hosts/VMs, stable networking, and certificate, backup, and upgrade procedures for two separate clusters.

| Criterion | Stacked etcd | External etcd |
| --- | --- | --- |
| Components per host | Control plane and etcd on the same host | Etcd separated from API/controller/scheduler |
| Typical minimum infrastructure footprint | 3 control plane machines | 3 control plane machines + 3 etcd machines |
| Loss of one control plane host | Loses one API Server and one etcd member | Loses API Server; etcd may remain unaffected |
| Operational complexity | Usually lower | Higher: more hosts and connections |
| Failure domains | Must place hosts independently | Must design failure domains for both groups |
| Load isolation | Etcd shares the host with control plane | Etcd has dedicated resources |

Both topologies can achieve HA if designed properly. **External etcd does not automatically eliminate all single points of failure**, because load balancers, DNS, networking, certificate authorities, and host power sources may still be concentrated in one place.

## 5. Etcd quorum determines fault tolerance

Etcd uses the Raft consensus protocol. With `N` voting members, maintaining quorum requires:

```text
quorum = floor(N / 2) + 1
number of members that can be lost while retaining quorum = N - quorum
```

| Voting etcd members | Quorum | Maximum tolerable losses |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

Typically **3 or 5 members** are chosen based on fault-tolerance requirements; odd numbers achieve better fault tolerance on the same or fewer machines than increasing to the next even number. **Three control plane nodes do not always mean three etcd members**: always verify the deployed topology.

### 5.1. Why is losing quorum severe?

Suppose etcd has three members `e1`, `e2`, `e3`. When `e1` loses connectivity, `e2` and `e3` still hold a 2/3 quorum, can elect/maintain a leader, and continue processing required consistent operations.

If `e2` also loses communication with `e3`, neither side has a majority. In that case, even if the API Server still listens on TCP port 6443, API operations that depend on etcd may fail, time out, or fail to complete. **An open TCP port does not prove the control plane is healthy**.

An etcd member on the minority side of a network partition must not independently claim write authority. Attempting to "force" an isolated member into a new cluster without a proper recovery procedure can cause data loss or inconsistent state.

### 5.2. Choosing failure domains and etcd storage

- Place members across **independent hosts/failure domains**, accounting for zones/racks and shared network failure modes.
- Ensure network latency between members suits control-plane workloads; spreading across excessive geographic distance can slow down or destabilize Raft.
- Use storage with **low and consistent fsync latency** for etcd; free disk capacity alone is insufficient to prove performance.
- Keep clocks, certificates, routes, DNS, and firewalls accurate across members.
- Reserve resources for `kube-apiserver` and etcd; co-locating monitoring or heavy workloads on the same host can cause CPU/I/O contention.

A network partition can leave more machines physically running without **forming a reachable majority**. When evaluating fault tolerance, consider network paths and failure domains, not just VM counts.

### 5.3. Backups do not replace quorum

Etcd snapshots enable recovery after data loss or during disaster recovery, but **they do not allow control operations to continue immediately once the cluster has lost quorum**. An operational plan requires both active HA and tested backup/restore procedures.

Snapshots may contain Kubernetes objects and **Secrets** (depending on storage encryption configuration). Backups must therefore be encrypted, access-restricted, integrity-checked, and retained under an appropriate retention policy. Restoring etcd must follow procedures compatible with the specific version, membership, kube-apiserver, and topology.

## 6. Designing the API endpoint: DNS, load balancer, and TLS

### 6.1. A stable address shared by all clients

An example endpoint:

```text
api.k8s.example.internal:6443
```

This address should be referenced in user/automation kubeconfigs and kubelet configurations. DNS may point to a VIP or a load balancer service with multiple replicas/redundant infrastructure. Decide whether the endpoint is **private** or **public**; for production, widen access scope only when truly necessary and protect it with network and authentication policies.

**Avoid:** having clients connect directly to `https://cp-1:6443` and then having to edit kubeconfigs when `cp-1` fails. Designing a stable endpoint from the start means backend failover usually does not require reconfiguring every client.

### 6.2. Layer-4 LB and backend health checks

A straightforward approach is a TCP load balancer forwarding connections to port `6443` of the API Servers. With **TLS passthrough**, the TLS session travels directly from the client to kube-apiserver, allowing Kubernetes to preserve client certificate authentication and API Server certificates.

However, a **TCP health check only proves TCP connectivity**; it does not confirm the API Server is truly ready. A backend might accept TCP connections while unable to read/write etcd or while shutting down. Use a health check aligned with API Server readiness (such as HTTPS `/readyz`) if the LB type supports it, with clear authentication/trust and least-privilege access.

| Check | What it detects | What it cannot conclude |
| --- | --- | --- |
| TCP `:6443` | Port accepts connections | API can process operations requiring etcd |
| HTTPS `/livez` | Process shows signs of liveness | API is ready to serve normal requests |
| HTTPS `/readyz` | API Server readiness checks pass at check time | All controllers/workloads are healthy; backup and failover are assured |
| Authenticated API request | The client → LB → API path can execute an operation | Every individual API backend is healthy |
| Per-backend monitoring | Identifies which CP is failing/slow | External LB/DNS infrastructure itself is fully redundant |

When configuring LB HTTP health checks, do not introduce TLS termination/proxying that skips identity verification or inadvertently strips client authentication credentials. Approaches using client certificates, TLS passthrough, and readiness checks must match the LB and cluster policy; never enable `--insecure-skip-tls-verify` routinely in operational kubeconfigs.

### 6.3. The LB itself must be HA

Three API Servers behind **a single VM running HAProxy** still have a single point of failure at that VM. Options include:

- A managed load balancer with fault tolerance provided by the service.
- Multiple LB instances combined with properly operated VIP/failover mechanisms, health checks, and IP conflict prevention.
- A private endpoint capable of failing over across zones depending on the infrastructure provider.

DNS is only an address-lookup mechanism; lowering TTL does not guarantee that clients holding existing connections will switch IPs immediately. Verify client retry/reconnect behavior, DNS caching duration, and how the LB drains unhealthy backends from the pool.

### 6.4. Certificate SANs must match the endpoint name

When clients access `https://api.k8s.example.internal:6443`, the API Server's TLS certificate must be signed by a trusted CA and include a **Subject Alternative Name (SAN)** matching the accessed DNS name or IP. If the certificate is only valid for `cp-1.internal` while clients use `api.k8s.example.internal`, hostname verification will fail.

A kubeconfig typically contains:

```yaml
apiVersion: v1
kind: Config
clusters:
  - name: prod-cluster
    cluster:
      server: https://api.k8s.example.internal:6443
      certificate-authority-data: <BASE64_CA_CERT>
```

This snippet illustrates only the `clusters` section, **not a complete kubeconfig** for running `kubectl`. `certificate-authority-data` is the Base64-encoded CA certificate; the client must verify the TLS trust chain and endpoint identity. Do not confuse the **public CA certificate** with the CA **private key**.

When changing endpoints or certificates, consider kubelet clients, automation, admission webhooks, aggregated APIs, and related kubeconfigs. A DNS/LB change does not necessarily require updating every kubeconfig if the endpoint name was stable from the outset; conversely, changing the endpoint name may require updating certificate SANs and client configurations.

## 7. Example HA bootstrap with kubeadm

### 7.1. Prerequisites before running

For a **self-managed kubeadm** cluster with a three-control-plane stacked etcd topology, prepare:

1. Three distinct control plane hosts (`cp-1`, `cp-2`, `cp-3`) with compatible OS/CRI/kubelet.
2. A stable API load balancer `api.k8s.example.internal:6443` forwarding to port `6443` on healthy control planes.
3. DNS, certificate trust, and routes/firewalls verified from both control plane and worker hosts.
4. A compatible Pod network/CNI with a planned CIDR that avoids conflicts with infrastructure networks.
5. Procedures for bootstrap credentials, rotation, etcd backups, and join failure handling.

Illustrative example on the **first control plane**, executed only in an approved new cluster:

```bash
sudo kubeadm init \
  --control-plane-endpoint "api.k8s.example.internal:6443" \
  --apiserver-cert-extra-sans "api.k8s.example.internal" \
  --upload-certs
```

`--control-plane-endpoint` declares the stable name/address for the control plane. `--apiserver-cert-extra-sans` illustrates adding the required name to the API Server certificate; verify the actual configuration and SANs since kubeadm may automatically include related names.

**Do not copy and run verbatim in production:** actual bootstrapping also requires compatible versions, Pod network configuration, CRI socket, advertise address, CA/certificates, access control, and runbook-specific parameters. Use `kubeadm init --config ...` when the system requires complex configuration, matching the kubeadm version's schema. Fully managed clouds do not use this customer-side operation at all.

### 7.2. Joining additional control planes

After initialization, kubeadm outputs a join command containing a token, CA hash, and (for control planes) a certificate key if certificate sharing via `--upload-certs` is used. General syntax:

```bash
sudo kubeadm join api.k8s.example.internal:6443 \
  --token <bootstrap-token> \
  --discovery-token-ca-cert-hash sha256:<ca-public-key-hash> \
  --control-plane \
  --certificate-key <certificate-key>
```

`<...>` values are placeholders to be supplied by the system/bootstrap process, not values to put into public operational documentation. Certificate keys and bootstrap tokens are sensitive; do not record them in logs, tickets, or repositories. The certificate upload key has a limited lifetime and may need to be re-uploaded if expired.

Join hosts one at a time, verifying API and etcd health before adding the next host. When using external etcd, the sequence and configuration files differ; do not run stacked-etcd commands assuming an external etcd cluster is automatically integrated.

### 7.3. Control plane static Pods and upgrades

In typical kubeadm clusters, `kube-apiserver`, `kube-controller-manager`, `kube-scheduler`, and local etcd (if stacked) run as **static Pods** managed by kubelet. Static Pod manifests on the host typically reside in `/etc/kubernetes/manifests`.

When a static Pod manifest file is edited, kubelet may recreate the corresponding Pod; that action directly affects the control plane. Therefore, do not edit static Pod files for quick troubleshooting fixes without confirming backups, upgrade order, certificates, and a rollback plan.

In managed clusters, the provider may use its own deployment/upgrade architecture; do not expect access to static Pods or control plane hosts.

## 8. Networking and security for the control plane path

Typical connections to review:

| Flow | Common port/transport | Purpose |
| --- | --- | --- |
| Client/kubelet/controller → API endpoint | HTTPS TCP `6443` | Kubernetes API |
| API Server → etcd | mTLS TCP `2379` (default) | etcd data access |
| Etcd member ↔ etcd member | mTLS TCP `2380` (default) | Raft peer traffic |
| API Server → kubelet | HTTPS TCP `10250` (common) | API features related to logs/exec/port-forward by design |
| Control plane ↔ admission/aggregated API | Per specific webhook/APIService | Admission, aggregation, service discovery |

These are **common ports** and may differ in customized clusters. Do not open all ports to the Internet or to every namespace. Design firewalls/security groups/NetworkPolicies by **specific source–destination**, traffic type, and responsibility boundaries.

Principles to uphold:

- Client identity authentication and end-to-end TLS for the Kubernetes API; enforce mTLS and certificate rotation for etcd.
- Appropriate RBAC, admission, audit logging, API Priority and Fairness (APF), and rate limiting to reduce risk from misbehaving clients or overly broad access.
- Protect client credentials, kubeconfigs, bootstrap tokens, and certificate private keys. `cluster-admin` should not be the default choice for monitoring.
- Restrict access to metrics, audit logs, and etcd snapshots; they can expose resource names, configurations, or Secrets.
- Separate private API access from public API access, and design emergency access paths without breaking authentication mechanisms.

**HA and security are interconnected:** an endpoint that is always reachable yet allows unauthorized clients to mutate the cluster is not a safely operated control plane.

## 9. Read-only verification of the API endpoint and backends

### 9.1. Check which path kubeconfig uses

```bash
kubectl config current-context
kubectl config view --minify \
  -o jsonpath='{.clusters[0].cluster.server}{"\n"}'
kubectl cluster-info
```

`clusters[0].cluster.server` illustrates extracting the first entry of the minified kubeconfig view for the active context. If multiple clusters or complex configurations exist, verify the output rather than assuming defaults.

The displayed address should be the organization's intended endpoint, such as `https://api.k8s.example.internal:6443`. Internal component kubeconfigs may use different addresses depending on the architecture; what matters is that clients requiring HA do not depend on a single failure-prone host.

### 9.2. Check readiness from the client path

```bash
kubectl get --raw='/livez'
kubectl get --raw='/readyz?verbose'
kubectl get --raw='/version'
```

`kubectl get --raw` uses the current kubeconfig to send an API request to the configured endpoint. `/livez` and `/readyz` are API Server health endpoints; whether access is permitted and what details are returned depend on the cluster, version, and authentication/authorization configuration.

A single successful check through the LB proves **at least one path** is working, not that all backends are healthy. To verify each control plane individually, use per-API-Server monitoring/health checks or controlled administrative access to each backend.

### 9.3. Observe control plane components and leader Leases

```bash
kubectl -n kube-system get pods -o wide
kubectl -n kube-system get leases
kubectl get nodes -o wide
```

On kubeadm clusters, static component Pods may appear in the `kube-system` namespace with names like `kube-apiserver-<node>`, `kube-controller-manager-<node>`, and `kube-scheduler-<node>`. In managed Kubernetes, they may **not be visible** to customer accounts.

Controller-manager/scheduler Leases allow observing the holder identity and renewal time when the deployment/version uses Lease-based leader election. Verify the exact resource names from the live cluster rather than assuming identical names across all distributions.

**Do not treat `kubectl get pods` as the sole control plane check**: if the API is severely degraded, that command itself may not respond; combine LB metrics, endpoint checks, host metrics, or out-of-band management channels.

### 9.4. Verify TLS and DNS

From an administrative host with appropriate permissions and tools:

```bash
# DNS: confirm the endpoint name resolves to the expected address.
nslookup api.k8s.example.internal

# Inspect TLS certificate details from the endpoint; check SANs,
# issuer, expiration, and certificate chain against the trusted CA.
openssl s_client \
  -connect api.k8s.example.internal:6443 \
  -servername api.k8s.example.internal \
  -showcerts
```

`s_client -showcerts` prints the certificate, while SAN/CA validation and verification results must be checked against the cluster's trust store/CA. Simply seeing a certificate returned does not prove the certificate is valid. Never disable TLS verification to "fix" API endpoint hostname errors.

## 10. Monitoring availability, latency, and etcd

An HA dashboard should include **signals from outside the API**, from each API Server, and from etcd. If dashboards can only be queried through the very API that is failing, incident investigation becomes difficult.

| Component | Observable signals | Operational value |
| --- | --- | --- |
| API endpoint LB | TCP/TLS reachability, HTTP readiness, healthy backend count | Is there a client access path and how many backends are ready? |
| Per kube-apiserver | Request rate, 5xx, latency, in-flight requests, readiness | Is one backend failing/slow or is the whole cluster affected? |
| Etcd | Leader/quorum, disk fsync latency, request/commit latency, DB size, backend errors | Is control plane data still consistent and responsive? |
| Controller/scheduler | Leader election, queue depth, workqueue latency, scheduling failures | Are reconciliation loops making progress? |
| Network/DNS/TLS | DNS resolution, certificate expiry, LB errors, network loss | Is an endpoint that looks stable on paper actually reachable? |
| Workload | Pending Pods, available replicas, node health, application 5xx/p95 | To what extent is a control plane issue impacting end users? |

PromQL examples, **meaningful only when Prometheus is scraping each kube-apiserver** and labels match:

```promql
# 5xx error rate per API Server instance, requests/second
sum by (instance) (
  rate(apiserver_request_total{code=~"5.."}[5m])
)
```

```promql
# p95 request duration by API Server instance (seconds)
histogram_quantile(
  0.95,
  sum by (instance, le) (
    rate(apiserver_request_duration_seconds_bucket[5m])
  )
)
```

```promql
# Whether an etcd member has a leader, if the metric is exported/collected
etcd_server_has_leader
```

Metric names and labels may vary by version, scrape configuration, and backend. `etcd_server_has_leader` reflects each member's perspective; read it alongside membership, connectivity, and quorum information rather than treating a single sample as proof the entire cluster is healthy. `up==1` only proves Prometheus scraped the target, not that all API requests are succeeding.

**SLO objectives to distinguish:**

- *API availability*: proportion of eligible API operations completing within the target time.
- *API latency*: request latency by verb/resource; do not lump all operations under the same expectation.
- *Control-plane convergence*: time from desired state update to effective execution by controller/scheduler.
- *Etcd health*: ability to maintain quorum and latency of consistent operations.

Alerts should avoid noisy paging simply because a rolling upgrade temporarily takes one backend down. However, quorum loss, all backends failing `/readyz`, or nearing certificate expiration should be prioritized based on actual impact.

## 11. Failure scenarios and blast radius

| Scenario | Observable consequence | Why HA helps or does not help |
| --- | --- | --- |
| Loss of one API Server host | One backend times out/NotReady | LB removes backend; other API Servers keep serving if etcd is healthy |
| Single LB fails | All clients using that endpoint fail | Multiple API Servers **do not help** if the LB is a SPOF |
| API DNS fails to resolve | New clients cannot find the endpoint | Requires proper DNS HA/caching behavior, not just more API replicas |
| One etcd member lost | 3-member cluster keeps 2/3 quorum | Control operations can continue; performance may be affected |
| Two etcd members of a 3-member cluster lost | Quorum lost | Surviving API Servers may still fail on operations requiring etcd |
| One control plane loses controller leader | Brief pause in control loops | Remaining instance elects a new leader if API/etcd are available |
| API TLS certificate expires | Clients reject connections | More replicas do not help if all backends share the bad cert |
| One zone loses power | Components in that zone are lost | Tolerated only if LB, API, and etcd are distributed across failure domains |
| CNI or worker network fails | Pod traffic or worker/API communication impacted | Control plane HA does not automatically fix workload data plane networking |
| Client/API request overload | 429, 5xx, latency, slow watches | Requires client control, appropriate APF/capacity, and scaling |

Placing three VMs under three different names does not automatically achieve HA: if all share the same storage backend, network switch, rack, or a misconfigured security group, a common failure will still impact them simultaneously.

## 12. Runbook for troubleshooting API path incidents

### 12.1. Clients receive timeouts or `connection refused`

**Symptoms:** `kubectl get nodes` times out, CD/GitOps cannot reach the API, kubelet reports communication errors.

Sequence:

1. Verify the kubeconfig/context and endpoint URL; confirm the error from **multiple clients on different networks** if available.
2. Check DNS resolution, routes, firewalls, and whether the VIP/LB exists.
3. Inspect LB backend health and logs; distinguish "LB not accepting connections" from "LB accepts connections but no API backend is ready."
4. Through an authorized administrative channel, check each API Server, kubelet/static Pod, or managed service health.
5. If an API Server process is alive but `/readyz` fails, investigate etcd/connectivity and detailed readiness checks.
6. Verify after remediation with an authenticated API operation and observe workloads awaiting reconciliation.

**Do not rush to point kubeconfig to a single control plane host** and consider the cluster stable; doing so can mask a shared endpoint failure while other clients continue failing.

### 12.2. HTTP responds, but requests are slow or 5xx increases

**Symptoms:** `kubectl` works intermittently; `/livez` succeeds, while `/readyz` or API operations requiring etcd fail.

Priorities:

- Compare individual API backends; inspect error rates, latency, CPU/memory, and in-flight requests.
- Check etcd leader, member connectivity, disk/fsync latency, quorum, and storage status.
- Check API Priority and Fairness, request/watch counts, clients doing continuous list/watch, and admission webhook timeouts.
- Review timestamped logs of `kube-apiserver`, controller/scheduler, and LB infrastructure during the error window.
- Correlate recent changes to certificates, config, API Server version, webhooks, and topology around the incident time.

An unresponsive admission webhook can cause object creation/update operations to time out even while API Server `/readyz` passes. Investigation must examine request verbs/resources and dependencies rather than blaming etcd for every HTTP 5xx.

### 12.3. Etcd loses quorum or latency spikes

If direct etcd access and appropriate tools/certificates are authorized, for example **reading status** with `etcdctl`:

```bash
# Illustrative only. Substitute appropriate endpoints and certificate paths,
# and run from an authorized host/administrative station.
ETCDCTL_API=3 etcdctl \
  --endpoints=https://etcd-1.example.internal:2379,https://etcd-2.example.internal:2379,https://etcd-3.example.internal:2379 \
  --cacert=/secure/path/etcd-ca.crt \
  --cert=/secure/path/etcd-client.crt \
  --key=/secure/path/etcd-client.key \
  endpoint status --write-out=table
```

Read leader info, Raft index/term, DB size, and per-endpoint response errors. Do not run membership changes, compaction, defrag, snapshot restore, or `force-new-cluster` just to "see if it clears the error." Those operations can affect consistency, responsiveness, and recoverability; they require a backup runbook and an understanding of current quorum.

When quorum is lost, focus on identifying **which members still have valid data/network paths** and whether majority can be restored via formal procedures. Restoring from a snapshot is a distinct disaster recovery operation requiring RPO/RTO and data consistency evaluation, not a routine restart.

### 12.4. Kube-scheduler/controller makes no progress despite live API

Observe:

```bash
kubectl get pods -A --field-selector=status.phase=Pending -o wide
kubectl -n kube-system get leases
kubectl -n kube-system get pods -o wide
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

If a Pending Pod shows `Insufficient cpu`, untolerated taints, or PVC constraints, that is a resource/constraint scheduling failure and **does not prove kube-scheduler is down**. If many Pods lack `spec.nodeName`, Events stop progressing, the scheduler leader is not maintained, and logs/metrics show watch/API errors, investigate control plane election/communication.

For controller-manager, compare Deployment `spec.replicas`, `status.availableReplicas`, ReplicaSets, and Events; a mismatch between desired and observed state may be caused by Pods failing to start rather than a broken controller.

## 13. Designing upgrades and maintenance without losing HA

A three-control-plane cluster can tolerate one independent failure, but **has no margin to lose an additional member while one machine is under maintenance** if using three-member stacked etcd. Therefore:

1. Pre-flight checks: API endpoint, all three backends, etcd quorum, backups, certificate expiry, critical workloads, spare capacity, and monitoring health.
2. Set a maintenance window and rollback plan; clarify who owns LB, control plane, etcd, networking, and storage.
3. Upgrade **one control plane at a time**, following the distribution's order/method; never restart all API Servers/etcd members simultaneously.
4. After each machine, verify Node/host health, API readiness, LB backend status, etcd membership/quorum, leader election, and controller activity.
5. Proceed to the next machine only after fault tolerance has been restored as planned.
6. Upon completion, verify key API operations, test Pod scheduling in a permitted environment, and check workload SLIs.

In a kubeadm stacked cluster, Node maintenance actions (`cordon`/`drain`) **do not automatically stop or manage control plane static Pods like ordinary Pods**; plans must explicitly account for kubelet/static Pod lifecycles and etcd members. PodDisruptionBudgets protect certain voluntary evictions of managed workloads and **do not guarantee** control plane static Pods will preserve quorum when a host is shut down.

If the cluster is provider-managed, use the provider's supported control plane upgrade process, paying attention to maintenance windows, supported versions, API deprecations, and admission/CNI/CSI changes.

### 13.1. Certificates and API compatibility

Monitor certificate expiration for the API Server, etcd peer/client, kubelet clients, webhooks, and self-managed kubeconfigs. A set of certificates expiring simultaneously can cause an outage across all replicas despite an HA machine layout. Certificate rotation must account for trust overlap windows, component reloads/restarts, and client compatibility.

HA also cannot fix **software bugs or globally deployed configuration errors**. Updating an incompatible admission policy, webhook, RBAC, or API version can leave the entire control plane accepting requests while failing to execute desired changes.

## 14. Backup, restore, and recovery objectives

Key concepts:

- **RPO (Recovery Point Objective):** acceptable data loss measured in time when recovery is needed.
- **RTO (Recovery Time Objective):** target time to restore service after an incident.
- **HA failover:** continuing service when a single component fails within fault-tolerance bounds.
- **Disaster recovery:** recovering when failures exceed HA scope, such as losing a majority of etcd members or losing an entire infrastructure zone.

A practical design must specify:

| Capability | Questions that must have answers |
| --- | --- |
| Etcd snapshots | What frequency, where stored, who has access, and is encryption enabled? |
| Restore testing | Has recovery been tested in an isolated environment with compatible versions? |
| Certificate/CA recovery | Are copies and private-key protection procedures in place? |
| Control plane bootstrap | Can hosts, LB/DNS, networking, manifests, and configurations be reprovisioned? |
| Workload recovery | After the API returns, do Deployments/PVCs/Services reach desired state and SLOs? |
| Total zone/cluster loss | Is there a runbook when an entire zone, LB, or etcd cluster is lost? |

An etcd snapshot captures Kubernetes state at the time of the snapshot; it **does not replace backups of application data in PVs/PVCs or databases**. Restoring etcd can roll desired state back to an earlier point while data in external storage, cloud resources, and current workers has moved forward. Restored control plane state must therefore be reconciled against external state.

## 15. Safe HA drill in lab/staging

**Prerequisites:** a three-control-plane lab/staging cluster with a clear LB and etcd topology; authorized operational access; health observability and a way to bring the host back. This exercise can be completed **read-only** if no dedicated lab is available for fault injection.

### Step 1 — Identify the topology

Record:

```text
API endpoint: api.k8s.example.internal:6443
LB: single or multiple instances? Managed or self-operated?
API backends: cp-1 / cp-2 / cp-3
Etcd: stacked or external? 3 or 5 voting members?
Failure domains: host, zone, rack, network, storage
Clients: kubelet, kubectl, GitOps, controllers, automation
```

Calculate quorum from the number of voting members. With three members, the system tolerates only **one member failure** while retaining quorum.

### Step 2 — Verify baseline state before the drill

```bash
kubectl config view --minify \
  -o jsonpath='{.clusters[0].cluster.server}{"\n"}'
kubectl get --raw='/readyz?verbose'
kubectl -n kube-system get leases
kubectl get nodes -o wide
kubectl get pods -A -o wide
```

In addition to API commands, check independent dashboards for individual LB/API backends and etcd health. Record UTC timestamps, request latency, Pending Pod counts, and test application health.

### Step 3 — Simulate losing one API backend in lab

Only in a recoverable environment and per an approved runbook, remove **one** API backend from the LB or put one lab control plane host into maintenance. **Do not intentionally stop multiple etcd members simultaneously** just to test quorum.

Observe:

- Does the LB remove the NotReady backend from the pool?
- Do authenticated API requests continue succeeding against the stable endpoint?
- Do kubelets and CD/GitOps stay connected and retry properly?
- Does etcd retain quorum, and does scheduler/controller leader election work when needed?
- Can workloads still create new Pods and reach Ready/Available when Node resources permit?

Restore the backend before attempting the next scenario. If any critical health signal fails, stop the drill and restore a safe state.

### Step 4 — Review evidence after recovery

Compare metrics before–during–after: HTTP API success/latency, when the LB removed the backend, etcd quorum, Node/Pod status, controller progress, and application error rate. If API requests fail for a few seconds while existing TCP connections close, record the interruption duration and client retry behavior; **HA does not automatically mean zero failed requests**.

### Step 5 — Document the results

Report template:

```text
Objective: API endpoint remains usable when 1 control-plane backend is lost
Cluster: <cluster-id>, environment: staging
Topology: 3 API Servers, 3 etcd voting members, LB: <type>
Required quorum: 2/3
Start/end time (UTC): <timestamps>
Lab action: <authorized action>
LB health check result: <which backend was removed, after how long>
API result: <success rate, latency, errors/reset connections>
Etcd result: <leader/quorum/latency>
Controllers/scheduler result: <leader and reconciliation activity>
Workload impact: <Pending Pods, ready replicas, SLI>
Improvements needed: <runbook/monitoring/network/TLS/retry>
Rollback/recovery: <evidence that backend and quorum returned>
```

Do not include bootstrap tokens, certificate keys, kubeconfigs containing private keys, or Secrets in the report. Store only reference paths to evidence systems with appropriate access control.

## 16. HA control plane design checklist

| Check item | Expected outcome |
| --- | --- |
| Which API endpoint do clients use? | Stable DNS/VIP, not tied to a single host |
| Is the LB fault-tolerant and checking backends properly? | Failover and readiness health checks configured |
| How many kube-apiservers actually serve traffic? | Multiple independent backends, each monitored |
| How many voting etcd members and what is quorum? | Fault tolerance calculated, membership verified |
| Are etcd failure domains and disks properly distributed? | No unintended shared single points of failure |
| Does controller/scheduler leader election work? | Leader Leases/metrics and failover verified |
| Do endpoint TLS certificate SANs match? | Kubeconfig trusts the right CA and access name |
| Are network/firewall rules restricted for API and etcd? | Only required sources–destinations, TLS/mTLS, and audit |
| Do health indicators cover every layer? | LB, API readiness/latency, etcd, controller, scheduler |
| Are etcd backups and restore drills in place? | Secret protection, RPO/RTO, isolated restore testing |
| Do upgrades preserve quorum and capacity? | Executed sequentially with checkpoints between steps |
| Can workloads recover if one component is lost? | API usable, controller progressing, Pods scheduling, app SLI |

## 17. Summary

Control plane HA is the **architecture of a complete control path**: clients use a stable API endpoint, the LB routes connections to multiple ready kube-apiservers, controllers/scheduler take over via leader election, and etcd maintains quorum to persist consistent state. Three API Server replicas are not fully effective if a single load balancer fails, DNS/certificates are misconfigured, or etcd loses majority.

When designing and operating Kubernetes, monitor **API availability**, **etcd health**, **desired-state reconciliation progress**, and **actual workload impact** together. Proper failure-domain placement, backup/restore, rolling upgrades, and controlled failover drills reduce disruption risk when deploying, updating, monitoring, and troubleshooting clusters.
