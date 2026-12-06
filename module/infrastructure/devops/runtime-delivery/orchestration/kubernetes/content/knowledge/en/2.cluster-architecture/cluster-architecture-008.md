# Role of CNI, CSI, DNS, and Cloud/Infrastructure Integration

> **Chapter:** Cluster Architecture  
> **Context:** In Kubernetes, Pods, Deployments, and Services declare workloads and desired state, yet an operational cluster also requires **Pod networking**, **name resolution**, **durable storage**, and **integration with underlying infrastructure**. These layers are typically implemented by CNI, DNS, CSI, and cloud controllers or equivalent solutions. Understanding their boundaries enables deploying, updating, monitoring, and troubleshooting based on evidence, avoiding mistaking application errors for infrastructure failures.

## Learning Objectives

After this lesson, you can:

1. Distinguish **CNI (Container Network Interface)**, **CSI (Container Storage Interface)**, **in-cluster DNS**, and **infrastructure provider integration** by purpose, executing components, and related resources.
2. Explain the journey of a Pod from scheduling until it receives an IP, accesses Services, resolves names, and mounts volumes.
3. Describe the roles of `kubelet`, container runtime, CNI plugins, CoreDNS, kube-proxy or alternative dataplanes, CSI drivers, `cloud-controller-manager`, and supporting controllers.
4. Analyze the impact of `NetworkPolicy`, `StorageClass`, `PersistentVolumeClaim`, `VolumeSnapshot`, and `LoadBalancer` Services, along with environment-dependent limitations.
5. Practice `kubectl` commands to observe, verify, and isolate networking, DNS, storage, and infrastructure load-balancing issues.
6. Assess manifest portability and division of responsibility across application teams, cluster operations teams, and providers.

---

## 1. Four distinct capabilities in one cluster

A Pod typically needs at least four capabilities:

- **Connectivity:** Obtaining an IP address and communicating with other Pods or external services. This layer involves CNI and network infrastructure.
- **Service discovery:** Finding the target address from a name such as `orders.default.svc.cluster.local`. This layer involves DNS, usually provided by CoreDNS.
- **Storage:** Mounting a volume into a container so data can persist past Pod replacement. This layer typically involves Kubernetes volume controllers and CSI drivers.
- **Infrastructure resources:** Provisioning or managing nodes, routes, load balancers, and corresponding cloud services. This layer may involve `cloud-controller-manager`, node provisioners, or provider-specific integrations.

| Technology/mechanism | Question it solves | Related inputs/objects | What it does **not** solve on its own |
| --- | --- | --- | --- |
| **CNI** | How is a Pod connected to the network? | Pod sandbox, network configuration, and CNI plugin | DNS names, valid HTTP traffic, Service API functioning automatically |
| **In-cluster DNS** | What address does a Service/Pod name resolve to? | Service, EndpointSlice, Pod DNS policy, CoreDNS | Routing, firewalls, ensuring the target application is healthy |
| **CSI** | How are volumes provisioned, attached, and mounted? | StorageClass, PV, PVC, Pod volume, CSI driver | Transaction-consistent backups, application-level replication |
| **Cloud/infrastructure integration** | Who provisions nodes, external IPs, load balancers, and infrastructure links? | Node, Service `LoadBalancer`, cloud controller, provider API | Business logic, every type of autoscaling, or data management |
| **Service dataplane** | Which endpoint receives traffic sent to a Service IP? | Service, EndpointSlice, kube-proxy or equivalent | CNI, DNS, or HTTP load balancing substituting for one another |

These layers **coordinate**, not replace one another. For instance, `nslookup` returning the right IP does not prove a Pod can open TCP to that IP; a `Bound` PVC does not prove data is backed up; a Service with an `EXTERNAL-IP` does not prove TLS certificates and the application work.

### 1.1. Layered architecture diagram

```mermaid
flowchart TB
    C["External client"] --> LB["Infrastructure Load Balancer / Gateway"]
    LB --> SVC["Service and dataplane"]
    subgraph CLUSTER["Kubernetes cluster"]
        API["API server / controllers / scheduler"]
        subgraph NODE["Worker node"]
            K["kubelet + container runtime"]
            CNI["CNI plugin and Pod network"]
            APP["Pod: application"]
            K --> APP
            CNI <--> APP
        end
        DNS["CoreDNS / cluster DNS"]
        CSI["CSI controller + CSI node plugin"]
        STORE["Volume / storage backend"]
        API --> K
        API --> DNS
        API --> CSI
        CSI --> STORE
        STORE --> APP
        SVC --> CNI
        APP -. name query .-> DNS
    end
    CLOUD["Provider API / cloud controller / infrastructure"] -. provisions LB, nodes, storage .-> LB
    CLOUD -. integrates .-> API
```

This diagram is conceptual: lines do not depict every packet or API call. Many add-ons run as Pods; DNS, CSI controllers, or LoadBalancers can also be managed externally to the cluster.

### 1.2. Remember three key boundaries

1. **Control plane declares and orchestrates; dataplane executes.** Service objects are stored via the API server, yet packets flow through the active forwarding mechanism; PV/PVCs are declared via the API, yet actual I/O is handled by filesystems, drivers, and storage systems.
2. **An interface standard does not equal a specific implementation.** CNI and CSI are integration specifications/conventions; plugins/drivers such as specific networking or storage products implement the functionality. Different implementations vary in capabilities and limits.
3. **Managed clusters do not share identical configurations.** Providers may manage the control plane, CNI, CSI, or load balancers depending on the offering. Never assume identical capabilities simply because a cluster runs in the cloud.

---

## 2. CNI: connecting Pods to the cluster network

### 2.1. What is CNI?

The **Container Network Interface (CNI)** is a specification enabling container runtimes to invoke plugins to configure and tear down networking. In Kubernetes, kubelet coordinates with a **CRI-compatible container runtime**; the runtime and network integration use CNI configs/plugins to create the network namespace, interfaces, IP addresses, and routes needed for the Pod sandbox.

CNI is not the name of a single product. Kubernetes networking solutions can use CNI to connect Pods while implementing routes, overlays, NetworkPolicy, or Service dataplanes through additional components. Common examples include Calico, Cilium, Flannel, and provider plugins; **do not assume** they share identical security capabilities or Service mechanisms.

### 2.2. Kubernetes Pod networking model

Core networking assumptions commonly relied upon:

- Each Pod receives an IP address in the Pod network at a given time; containers **in the same Pod** share a network namespace, IP, and ports, and can communicate over `localhost`.
- Different Pods can communicate by IP under the cluster's networking model, provided routing and policies allow it. Exact mechanics depend on CNI, firewalls, routes, and infrastructure settings.
- Pods can be deleted and recreated with **different IPs**; clients should use Services or stable discovery rather than hardcoding Pod IPs.
- NetworkPolicy, firewalls, service meshes, or other network controls can restrict traffic. Having an IP address does not guarantee all connections succeed.

Do not confuse **Pod IP** with **Service ClusterIP**:

| Address | Who creates/manages it | Properties |
| --- | --- | --- |
| **Pod IP** | Pod network/CNI and IPAM integration | Tied to Pod lifecycle; changes when a Pod is replaced |
| **Service ClusterIP** | Allocated to a Service via Kubernetes API; forwarded by dataplane | Stable logical address while Service exists; not bound to one container |
| **External IP / LoadBalancer address** | Provider, LB controller, or external network per config | Enables access via external infrastructure; not automatic on all clusters |
| **Node IP** | Node network and infrastructure | Address of host running kubelet/runtime; distinct from Pod network |

CNI primarily addresses Pod networking; implementing Service IPs usually belongs to **kube-proxy or an alternative dataplane**. Some CNI solutions also provide the Service dataplane, which is a capability **of that specific product**, not a universal requirement of the CNI interface.

### 2.3. When does a Pod receive networking?

A typical sequence:

1. Deployment/ReplicaSet controller creates the Pod object.
2. Scheduler chooses an eligible node; API server writes the binding.
3. Kubelet on that node sees the assigned Pod and asks the runtime to prepare a sandbox.
4. The runtime invokes CNI components to create the network namespace, attach interfaces, assign an IP, and configure routes.
5. The runtime creates application containers in the Pod environment; kubelet runs probes and reports status.
6. When the Pod is deleted, runtime/CNI cleans up network configuration appropriately.

```mermaid
sequenceDiagram
    participant API as API server
    participant SCH as Scheduler
    participant K as Kubelet
    participant CRI as Container runtime
    participant CNI as CNI / network plugin
    participant P as Pod container
    SCH->>API: Bind Pod to node
    K->>API: Watch assigned Pod
    K->>CRI: Create Pod sandbox
    CRI->>CNI: Configure sandbox network
    CNI-->>CRI: Interface, IP, routes
    CRI->>P: Create and start container
    K->>API: Update Pod status
```

This represents a conceptual flow for common CRI/CNI setups; exact call ordering or sandbox management varies by version and plugin.

**If CNI fails, a Pod may never get past sandbox creation**, emitting Events like `FailedCreatePodSandBox` or node network-unavailable conditions. This differs from an application container in `CrashLoopBackOff`, where the sandbox succeeded while the app process repeatedly exits or gets restarted.

### 2.4. Same-node vs. cross-node networking

Within a node, plugins may use virtual Ethernet (`veth`) pairs, bridges, or other mechanisms to attach Pods to the network. Across multiple nodes, implementations may use:

- **Overlay/tunneling:** e.g., encapsulating traffic via VXLAN or equivalent.
- **Underlay/native routing:** physical/virtual network routes natively know Pod subnets/IPs via routing and route advertisement.
- **eBPF and kernel integrations:** altering packet processing and policy enforcement depending on the product.

All three are broad categories. Choosing among them involves MTU, latency, observability, IP address space, firewalls, multi-zone connectivity, and security requirements. Installing a CNI does not automatically guarantee cross-node/cross-zone routes work.

**Cross-node failure example:** two Pods on the same node can connect, while two Pods on different nodes cannot reach each other. Primary suspects include blocked tunnels, missing routes, MTU mismatches, inter-node firewalls, overlapping IP CIDRs, or CNI agent failures. DNS is not the first thing to change if **direct Pod IP** connections also fail.

### 2.5. Where does NetworkPolicy fit?

`NetworkPolicy` is a **Kubernetes API object** declaring which Pods are allowed to communicate, by supported ingress/egress directions, sources/destinations, and ports. Policies are **enforced only when the CNI/network implementation supports and enables NetworkPolicy**.

Example restricting ingress to Pods labeled `app: orders` on port 8080, allowing only Pods labeled `app: frontend` **in the same namespace**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-orders
  namespace: demo-architecture
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
```

**Key behavior:** Once a Pod is selected by a policy with `policyTypes: [Ingress]`, ingress traffic to that Pod is restricted to allowed ingress rules, combined additively with any other NetworkPolicies selecting the Pod. The example above does not restrict egress. `NetworkPolicy` uses **allow rules** rather than ordered deny/allow firewall rule chains.

Do not apply example policies straight to real apps before verifying CNI policy support, namespaces/labels, ports, internal dependencies, and test coverage. NetworkPolicy also **does not replace** application-level API authentication and authorization.

### 2.6. Common CNI errors

| Symptom | What to distinguish | Inspection path |
| --- | --- | --- |
| Node `NotReady`, reporting network plugin not ready | Network agent or runtime/CNI on node | `kubectl describe node`, CNI Pods, agent/runtime logs if permitted |
| `FailedCreatePodSandBox` | Failed to create Pod network environment | Pod Events, CNI health on node, available Pod IPs |
| Pod IP works on same node, fails across nodes | Cross-node routing/tunnel/firewall/MTU | Pod placement, packet path, inter-node infrastructure |
| Pod IP works, Service IP fails | Service dataplane/EndpointSlice/NetworkPolicy | `get service,endpointslice`, kube-proxy or equivalent |
| IP connections succeed, hostname fails | DNS/resolver | `/etc/resolv.conf`, CoreDNS, `nslookup` |
| Only specific flows are blocked | NetworkPolicy, firewall, or app | Policy selectors, ingress/egress rules, actual listening ports |

**Inference boundary:** A `FailedCreatePodSandBox` message can also stem from runtime or other node failures. Always read specific Events and logs before concluding.

---

## 3. DNS: from Service name to target address

### 3.1. What does DNS do in Kubernetes?

Pods and Services are dynamic. A name like `orders.demo-architecture.svc.cluster.local` lets applications discover Services without hardcoding backend Pod IPs.

Most clusters run **CoreDNS** as internal DNS, commonly exposed via a Service named `kube-dns` in namespace `kube-system`. This is a **common convention**, not a requirement that every cluster use that exact name, IP, image, or domain.

During Pod creation, kubelet writes resolver settings based on `dnsPolicy` and cluster configuration. Applications send DNS queries to the configured nameserver. CoreDNS watches Service/EndpointSlice resources via the Kubernetes API and returns corresponding records.

```mermaid
sequenceDiagram
    participant APP as Application in Pod
    participant RES as Resolver in Pod
    participant DNS as CoreDNS
    participant API as Kubernetes API
    participant NET as Network / Service dataplane
    participant SVC as Service backend
    APP->>RES: Resolve orders
    RES->>DNS: DNS query using search domains
    DNS->>API: Watch/cache Service and EndpointSlice
    DNS-->>RES: Service IP or endpoint IPs
    RES-->>APP: Return address
    APP->>NET: TCP/HTTP connect to address
    NET->>SVC: Forward to backend as applicable
```

DNS **only provides name-to-address resolution**. Subsequent connectivity depends on CNI, routing, Service dataplane, NetworkPolicy, and the application process.

### 3.2. Common DNS names

For a Service named `orders` in namespace `demo-architecture` with default cluster domain `cluster.local`:

| Name used by client | Condition / meaning |
| --- | --- |
| `orders` | Typically resolves as a Service in the same namespace via Pod DNS search domains |
| `orders.demo-architecture` | Can resolve via search suffixes in Pod DNS configuration |
| `orders.demo-architecture.svc.cluster.local` | Full name following the default cluster domain convention |
| `orders.demo-architecture.svc.cluster.local.` | Absolute name; trailing dot skips appending DNS search suffixes |

`cluster.local` **can be customized** at cluster creation. Inspect `/etc/resolv.conf` rather than hardcoding one cluster domain across all environments.

A Pod's `/etc/resolv.conf` typically looks similar to:

```text
nameserver 10.x.y.z
search demo-architecture.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
```

Nameserver addresses and options vary; when using NodeLocal DNSCache, `nameserver` may point to a local cache IP. `ndots` controls when the resolver tries a name directly vs. walking search suffixes first, which can affect query volume and latency for external domains. Not all DNS client libraries behave identically.

### 3.3. `ClusterIP`, headless Services, and `ExternalName`

**`ClusterIP` Service:** querying the Service name typically returns the ClusterIP (A for IPv4, AAAA for IPv6 where applicable). The Service dataplane picks an eligible endpoint per connection.

**Headless Service (`clusterIP: None`):** no ClusterIP is allocated. DNS can return matching endpoint/Pod addresses directly for the client to choose from, depending on selector, readiness, and configuration. This is common for stateful workload discovery and does not go through ClusterIP forwarding.

**`ExternalName`:** Kubernetes DNS returns a CNAME-style alias pointing to a configured external DNS name; it creates no proxy or port mapping like normal endpoint-backed Services. With HTTP/TLS, beware that the request's Host header and server TLS certificates may not match the internal Service alias.

Example headless Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: database-headless
  namespace: demo-architecture
spec:
  clusterIP: None
  selector:
    app: database
  ports:
    - name: tcp
      port: 5432
      targetPort: 5432
```

A Service with named ports can also publish SRV DNS records. For example, with port name `tcp`, the SRV record follows `_tcp._tcp.database-headless.demo-architecture.svc.cluster.local` (first part is **port name**, second is **TCP protocol**). Verify which record types your client/application supports; most ordinary applications only require A/AAAA records.

### 3.4. Pod DNS policies

Common `dnsPolicy` values:

| Policy | Main effect | When used |
| --- | --- | --- |
| `ClusterFirst` | Prioritizes cluster DNS for internal names, forwards others per cluster config | Typical default for normal Pods |
| `Default` | Inherits DNS settings from the node per kubelet behavior | When using the node's resolver directly |
| `None` | Explicitly specifies Pod DNS configuration using `dnsConfig` | When custom DNS settings are needed |
| `ClusterFirstWithHostNet` | Uses cluster DNS even when the Pod uses `hostNetwork: true` | When a hostNetwork Pod needs to resolve internal Service names |

`dnsConfig` allows adding nameservers, searches, and options within supported limits. Changing DNS arbitrarily can break Service discovery, so validate requirements and test thoroughly.

### 3.5. Caching, readiness, and common pitfalls

- **DNS caching:** CoreDNS or NodeLocal DNSCache may cache records; clients and runtimes can cache too. When IPs change, queries may not update everywhere immediately depending on TTLs and caches.
- **Pod readiness:** endpoints exposed by headless Services generally reflect readiness unless overridden by settings such as `publishNotReadyAddresses`. Having a DNS record does not guarantee backends are accepting requests.
- **Changing Service selectors:** if a Service matches no Pods, its ClusterIP may still resolve in DNS even though no backends exist to forward traffic to.
- **DNS broken while IP works:** if direct IP access succeeds and hostname fails, check DNS policy, DNS server, search suffixes, caching, and network paths to DNS. Do not re-run `kubectl apply` or touch CSI without evidence.

### 3.6. DNS verification commands

On a cluster where you have permission to run debug Pods:

```bash
# Common DNS Service name; may differ per cluster
kubectl -n kube-system get service kube-dns
kubectl -n kube-system get pods -o wide

# Create a debug Pod in an existing namespace (e.g., default)
kubectl -n default run dns-check \
  --image=busybox:1.36 \
  --restart=Never --command -- sleep 3600

kubectl -n default wait --for=condition=Ready pod/dns-check --timeout=90s
kubectl -n default exec dns-check -- cat /etc/resolv.conf
kubectl -n default exec dns-check -- nslookup kubernetes.default.svc
kubectl -n default exec dns-check -- nslookup kubernetes.default.svc.cluster.local

kubectl -n default delete pod dns-check
```

If `cluster.local` was customized, adjust the FQDN check to match the actual cluster domain. If the debug Pod does not reach `Ready`, troubleshoot CNI/scheduling/runtime before blaming DNS. If Service `kube-dns` does not exist, verify which DNS solution the cluster uses.

---

## 4. CSI: bringing persistent storage into Pods

### 4.1. What is CSI?

The **Container Storage Interface (CSI)** is a standard interface allowing Kubernetes to integrate external storage systems through pluggable drivers. Drivers can back onto cloud block storage, network filesystems, data-center arrays, or distributed storage products.

CSI introduces clean separation:

- **Kubernetes API** expresses storage requests: `StorageClass`, `PersistentVolumeClaim` (PVC), `PersistentVolume` (PV).
- **CSI controller and helper components** handle control operations as needed—provisioning, deletion, attach/detach, or snapshots depending on driver capabilities.
- **CSI node plugin and kubelet** coordinate staging, publishing, and mounting volumes for Pods on the node.
- **Storage backend** stores actual data and provides throughput, durability, replication, and product-specific limits.

CSI is not a database. CSI has no awareness of open application transactions to guarantee consistent recovery by itself.

### 4.2. Related storage objects

| Object | Role | Who declares/manages it |
| --- | --- | --- |
| `StorageClass` | Describes storage tier, provisioner, parameters, `reclaimPolicy`, `volumeBindingMode`, etc. | Typically provided by platform/storage admins |
| `PersistentVolumeClaim` (PVC) | Requests capacity, access modes, and StorageClass | Typically created by applications or StatefulSets |
| `PersistentVolume` (PV) | Volume resource known to Kubernetes with backend metadata | Pre-provisioned or dynamically created by a provisioner |
| `CSIDriver` / `CSINode` | Advertises driver and CSI integration info | CSI driver and cluster management components |
| `VolumeAttachment` | Tracks volume attachment to a node when the driver uses attach | Volume/CSI controllers |
| `VolumeSnapshotClass` / `VolumeSnapshot` | Requests snapshots if cluster has Snapshot APIs/controllers | Admins provide class; apps/backups create snapshot requests |

Existence of an API object does not guarantee the backend is ready. A PVC can stay `Pending`; a Pod can be blocked in `ContainerCreating` if attach/mount fails even after the PVC is `Bound`.

### 4.3. Volume provisioning and consumption flow

```mermaid
sequenceDiagram
    participant APP as PVC / Pod manifest
    participant API as API server
    participant PROV as CSI external-provisioner
    participant BACK as Storage backend
    participant SCH as Scheduler
    participant ATT as Attach/detach controller + CSI
    participant K as Kubelet + CSI node plugin
    APP->>API: Create PVC and Pod
    API-->>PROV: PVC needs provisioning
    PROV->>BACK: Request volume creation
    BACK-->>PROV: Volume provisioned
    PROV->>API: Create/update PV-PVC binding
    SCH->>API: Pick node per constraints
    ATT->>BACK: Attach volume if required
    K->>BACK: Stage/publish or mount volume
    K->>API: Pod running status
```

This illustrates **one common case**. Provisioning and node-selection order can shift under `volumeBindingMode`; not every driver requires an attach phase; filesystem vs. block volumes follow different preparation steps. Do not view the diagram as a fixed synchronous RPC chain.

### 4.4. `volumeBindingMode`: why can a PVC wait without being broken?

Two common modes in a StorageClass:

- **`Immediate`:** provisions/binds the volume as soon as the PVC is created, without waiting for a Pod using it.
- **`WaitForFirstConsumer`:** delays binding/provisioning until a Pod uses the PVC so the scheduler can jointly evaluate node constraints, topology, zones, affinity, and storage.

For instance, a cluster uses zonal storage volumes. If a volume is provisioned prematurely in zone A while the scheduler places the Pod in zone B, the Pod cannot mount it. `WaitForFirstConsumer` lets Pod placement inform volume creation/selection.

When using `WaitForFirstConsumer`, a `Pending` PVC **before a consuming Pod exists** is expected behavior. Check `kubectl describe pvc`, StorageClass, Events, and the Pod before calling it an error. Exact behavior also depends on the scheduler and driver.

### 4.5. Access modes and common misconceptions

| Mode | Main meaning | Keep in mind |
| --- | --- | --- |
| `ReadWriteOnce` (RWO) | Mounted read-write by one node at a time | Not necessarily restricted to a single Pod on that node |
| `ReadOnlyMany` (ROX) | Can be mounted read-only by multiple nodes | Requires storage driver/backend support |
| `ReadWriteMany` (RWX) | Can be mounted read-write by multiple nodes | Not supported by most block storage |
| `ReadWriteOncePod` (RWOP) | Restricts a PVC to read-write access by a single Pod where supported | Requires CSI/version support and does not replace application locking |

Do not pick `ReadWriteMany` simply to scale out replicas: a shared filesystem does not magically make an application or database safe for concurrent multi-writer access. Conversely, RWO does not automatically forbid multiple Pods on the same node from mounting. Check both access mode **and** driver limits.

### 4.6. Volume lifecycle, deletion, and expansion

A PV has a **reclaim policy** such as:

- `Delete`: deletes the backend storage volume when the PV is reclaimed per the provisioner's mechanism.
- `Retain`: preserves the backend resource for manual cleanup after the claim is released.

Actual behavior depends on the StorageClass, PV, and driver. **Deleting a PVC can trigger deletion of physical data** if the PV uses `Delete`. Verify reclaim policies and backups before deleting storage-related resources.

Some StorageClasses set `allowVolumeExpansion`; PVC expansion depends on the driver and filesystem and may require extra steps. Never assume every PVC can shrink or expand instantaneously.

### 4.7. Snapshots vs. backups

If a cluster installs the **VolumeSnapshot API, snapshot-controller, and CSI snapshot support**, operators can request snapshots via `VolumeSnapshot`. However:

- A snapshot may only capture point-in-time storage state, **not guaranteeing transaction consistency** for databases.
- Snapshots often depend on the underlying storage backend or parent volume lifecycle; they are not automatically independent offline copies.
- Recovery must be tested, covering schemas, secrets/keys, data formats, access permissions, and RPO/RTO.

Databases may require quiescing, logical dumps, WAL/binlog shipping, or application-level coordination—design requirements beyond PVC/CSI alone.

### 4.8. Illustrative YAML for PVC and Pod mounting a volume

The example below relies on a **default StorageClass** if the cluster has one. If there is no default, pick a real name from `kubectl get storageclass` and set `storageClassName` in the PVC before applying.

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: sample-data
  namespace: demo-architecture
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
---
apiVersion: v1
kind: Pod
metadata:
  name: storage-check
  namespace: demo-architecture
spec:
  restartPolicy: Never
  containers:
    - name: writer
      image: busybox:1.36
      command: ["sh", "-c"]
      args:
        - |
          echo "Kubernetes CSI storage test" >> /data/check.txt
          sleep 3600
      volumeMounts:
        - name: persistent-data
          mountPath: /data
  volumes:
    - name: persistent-data
      persistentVolumeClaim:
        claimName: sample-data
```

Save as `storage-demo.yaml`, then:

```bash
kubectl get storageclass
kubectl -n demo-architecture apply -f storage-demo.yaml
kubectl -n demo-architecture get pvc,pod
kubectl -n demo-architecture describe pvc sample-data
kubectl -n demo-architecture describe pod storage-check
kubectl -n demo-architecture exec storage-check -- cat /data/check.txt
```

Once the PVC is provisioned and mounted, the file is written to the volume. If the Pod stays `Pending` or `ContainerCreating`, check Events, StorageClass, CSI driver, attach/mount, and topology. **Never use critical data** in this test; confirm the reclaim policy before deleting the PVC.

---

## 5. Infrastructure provider integration: bridging Kubernetes and external resources

### 5.1. Cloud controller model

In cloud-integrated architectures, `cloud-controller-manager` (CCM) connects Kubernetes with underlying infrastructure APIs to implement relevant features. Depending on provider and deployment, CCM may handle:

- **Node lifecycle:** retrieving addresses, zones, instance types, or node health from infrastructure.
- **Service load balancers:** creating/updating/deleting load balancers for `type: LoadBalancer` Services.
- **Route controller:** configuring network routes in providers/models that still rely on it.
- Other provider-implemented control loops.

Not every provider implements every loop above. In modern architectures, storage typically belongs to **CSI drivers**, Pod networking to **CNI**, and external DNS to separate tools; CCM does not absorb all cloud integrations.

### 5.2. How does a `LoadBalancer` Service work?

When declared:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-public
  namespace: demo-architecture
spec:
  type: LoadBalancer
  selector:
    app: orders
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Kubernetes creates the Service object. A controller capable of handling `LoadBalancer` Services contacts the external load balancer system or equivalent mechanism to provision an address and configure forwarding. Upon success, the controller updates `status.loadBalancer.ingress`, and `kubectl get svc` can show a value in the `EXTERNAL-IP` column.

**Creating the Service does not guarantee an external IP will appear.** In local, bare-metal, or unintegrated/unprivileged clusters, `EXTERNAL-IP` may remain `<pending>`. Some clusters use `loadBalancerClass` or a specialized controller instead of the default mechanism. Creating cloud LoadBalancers can incur monetary cost; only do so in labs when authorized.

Details requiring coordination include subnets, firewalls/security groups, internal vs. public IP types, health checks, routing, quotas, IP retention policies, and provider API permissions. Applications still remain responsible for HTTP semantics, TLS, and authentication at the appropriate layer.

### 5.3. Cloud integration does not mean all add-ons are preinstalled

The following capabilities are typically provided by **separate** components:

| Capability | Typical component | Why it is distinct from CCM |
| --- | --- | --- |
| Pod networking | Provider or third-party CNI | Handles dataplane/routing/NetworkPolicy, not merely cloud APIs |
| Storage | Provider CSI controller/node plugin | Handles volume provisioning, attach/mount |
| In-cluster DNS | CoreDNS or equivalent | Resolves Service/Pod names; not public DNS |
| Public DNS | DNS provider and tools like ExternalDNS if installed | Manages external domains from declared sources |
| TLS certificates | cert-manager/CA and Ingress/Gateway integration | CCM does not issue/manage app certificate policies |
| Pod autoscaling | HPA and metrics sources | HPA adjusts workload replicas |
| Node autoscaling | Cluster Autoscaler, Karpenter, or provider-specific provisioning | Adds/removes node capacity; distinct from scheduler and HPA |
| Observability | Metrics, logs, traces, alerting stack | Policies and behavior configured by organization/provider |

Whether a managed Kubernetes offering preinstalls a given add-on must be verified for the exact version and service tier. Never assume "using cloud means auto-backups, autoscaling, and security policies are ready out of the box."

### 5.4. Managed, self-managed, and bare-metal

| Deployment style | Typically included | Still requires confirmation |
| --- | --- | --- |
| **Managed Kubernetes** | Provider-operated control plane, certain node/network/storage/LB integrations | API permissions, node pools, network policies, storage classes, LB types, quotas, SLA, and costs |
| **Self-managed on cloud VMs** | VMs, virtual networking, and cloud APIs | CCM, CNI, CSI, LB integration, DNS, control plane HA, backups/upgrades |
| **Bare-metal/on-premises** | Organization-owned hardware and network | Pod networking, Service external IPs, BGP/L2 LB if used, CSI/NFS/SAN, routing/firewalls |
| **Local cluster** | Convenient setup for learning | Does not faithfully simulate multi-zone topology, production networking, storage, or LBs |

A solution like MetalLB can assign addresses to `LoadBalancer` Services in certain bare-metal setups, yet still requires compatible IP pools and network configuration. It does not replace all CCM responsibilities or every network layer.

### 5.5. Portability and provider lock-in

Manifests using `Deployment`, `Service`, and PVC share a common structure, yet items like the following can tie them to a specific environment:

- `StorageClass.provisioner`, backend parameters, topology, and supported access modes.
- Service annotations, `loadBalancerClass`, load balancer types, IP policies, internal vs. external exposure.
- CNI plugins and support for NetworkPolicy, egress control, multi-network, or dual-stack.
- `nodeSelector`, region/zone labels, taints, and volume topology.
- IAM/workload identity mechanisms, Secret management, and cloud API permissions.
- Public DNS, TLS certificates, data-transfer costs, and cross-zone routing.

When migrating across clouds or between on-premises and cloud, review the **capability contract** (what capabilities the app actually requires), not merely whether the YAML passes schema validation.

---

## 6. Four layers working together in a real request

Suppose you deploy an `orders` API with an internal Service and a PVC for persistent data:

```text
External user / system
  → Public DNS (if used) → Load balancer / Gateway / Ingress
  → Service routed by dataplane
  → CNI / Pod network → orders Pod (IP may change)
                            │
                            ├── Cluster DNS resolves database/cache name
                            │      → database Service → database endpoint
                            │
                            └── Volume mounted via CSI → storage backend
```

Each leg relies on an **independent contract**:

1. **External provisioning:** cloud or LB controller establishes the external entry path; without a controller, a `LoadBalancer` Service is merely a declaration.
2. **Service discovery:** Pods use DNS to look up names. DNS returns an address; it creates no network route.
3. **Packet delivery:** Service dataplane and CNI carry traffic to the Pod. NetworkPolicy, firewalls, and the app decide whether connections are accepted.
4. **Storage:** CSI ensures the volume is ready before container use; the database/app remains responsible for consistency, locking, backups, and handling I/O failures.
5. **Desired state:** Kubernetes controllers create/replace Pods as declared. New Pods can receive new IPs, need volumes attached/mounted on another node, and join Service endpoints once eligible.
6. **Observability and troubleshooting:** logs, probes, Events, and metrics from each layer provide evidence showing which link failed.

### 6.1. Why is a `Running` Pod not enough?

`Pod.phase=Running` does not prove:

- The name `database` resolves via DNS.
- A network route exists to the database Pod or external APIs.
- The Service has `Ready` backends.
- The volume delivers the durability required by the business.
- The public load balancer has a valid address and TLS certificate.
- Application transactions return accurate results.

A Pod can run fine and respond over ClusterIP while Internet clients fail due to public DNS or the LB. Conversely, a public URL can return HTTP 200 while database writes fail. Verification must cover **actual request and data paths**, not just replica counts.

### 6.2. Pod replacement and continuity

When a Deployment rolling update creates a new Pod:

1. Controller creates the new Pod from the Pod template.
2. Scheduler evaluates resources, nodes, and volume/topology constraints.
3. Kubelet/runtime coordinates with CNI for Pod networking; CSI mounts volumes if configured.
4. Kubelet runs readiness checks; EndpointSlice controller tracks eligible backends.
5. Service DNS keeps the name; the dataplane routes traffic to eligible backends.
6. External LBs/Gateways continue forwarding per configuration.

Old Pods may still be finishing in-flight requests while new Pods boot. Applications need **graceful shutdown**, proper readiness probes, connection draining where needed, and safe data compatibility when multiple versions run concurrently. Kubernetes does not verify database schema or API contract compatibility for you.

---

## 7. Lab 1: verifying CNI, DNS, and Services

> Use a **test cluster** where you can create Namespaces, Deployments, Services, and Pods. Some inspection steps may require read permissions in `kube-system`. Check your context before applying to avoid targeting the wrong cluster.

### 7.1. Create a sample workload

Save as `architecture-network-demo.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: demo-architecture
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo-architecture
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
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
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: demo-architecture
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
```

`nginx:stable-alpine` works for testing yet is a **mutable tag**. In production, pin images by digest and verify artifacts from your pipeline. Do not create an external LoadBalancer in this exercise to avoid infrastructure dependencies or costs.

```bash
kubectl config current-context
kubectl apply -f architecture-network-demo.yaml
kubectl -n demo-architecture rollout status deployment/web
kubectl -n demo-architecture get deployment,pod,service -o wide
kubectl -n demo-architecture get endpointslices \
  -l kubernetes.io/service-name=web
```

**Observations:**

- Pods get IPs, and the `NODE` column shows scheduler placement. Both Pods may land on the same node; the example does not enforce multi-node spread.
- The Service receives a ClusterIP distinct from Pod IPs.
- EndpointSlice holds backend entries; readiness determines endpoint readiness.
- If Pods are `Pending`, check scheduler/capacity; if sandbox creation fails, check runtime/CNI; if containers crash, check images/app.

### 7.2. Query DNS and call the Service

Create a debug Pod:

```bash
kubectl -n demo-architecture run network-check \
  --image=busybox:1.36 \
  --restart=Never --command -- sleep 3600

kubectl -n demo-architecture wait \
  --for=condition=Ready pod/network-check --timeout=90s

kubectl -n demo-architecture exec network-check -- cat /etc/resolv.conf
kubectl -n demo-architecture exec network-check -- nslookup web
kubectl -n demo-architecture exec network-check -- nslookup web.demo-architecture.svc
kubectl -n demo-architecture exec network-check -- wget -qO- http://web
```

Observe three distinct layers:

1. `nslookup` succeeds → **DNS discovery** has valid records.
2. `wget http://web` succeeds → **DNS + Service dataplane + Pod networking + app** all work along this test path.
3. `kubectl get pods -o wide` and testing a Pod IP directly (if policy permits) → isolates **direct Pod connectivity**; note this does not fully test cross-node routing if both Pods share one node.

To test direct Pod IP access, record an actual Pod IP first:

```bash
kubectl -n demo-architecture get pods -l app=web -o wide
# Replace <pod-ip> with an observed address without angle brackets
kubectl -n demo-architecture exec network-check -- wget -qO- http://<pod-ip>/
```

If `nslookup web` succeeds yet `wget` to the Service name fails, check EndpointSlice, dataplane, policies, and the app. If direct Pod IP succeeds while ClusterIP fails, focus on Service/dataplane; if even Pod IP fails, check CNI and policies first.

### 7.3. Verify full names and the real cluster domain

```bash
kubectl -n demo-architecture exec network-check -- cat /etc/resolv.conf
kubectl -n demo-architecture get service web -o wide
kubectl -n demo-architecture get pods -l app=web --show-labels
kubectl -n demo-architecture get endpointslices \
  -l kubernetes.io/service-name=web -o wide
```

If your cluster domain is not `cluster.local`, adjust FQDNs to match the observed search suffixes. Short names within the same namespace are convenient, while cross-namespace clients should use namespace-qualified names to avoid resolving a same-named Service in the local namespace.

### 7.4. Clean up only the debug Pod

```bash
kubectl -n demo-architecture delete pod network-check
```

Keep the Deployment/Service if you plan to continue with storage observation and verify Service routing after updates. Avoid deleting the workload mid-lab so you still have comparison objects.

---

## 8. Lab 2: observing CSI and StorageClasses

Run this section **only if your cluster has a working storage provisioner**. Reuse the `demo-architecture` namespace from the previous lab or ensure it exists.

### 8.1. Discover available storage capabilities

```bash
kubectl get storageclass
kubectl get csidrivers
kubectl get csinodes
kubectl get persistentvolumes
```

If cluster-wide reads are restricted, ask your platform team for the StorageClass name and properties. An empty `kubectl get csidrivers` output does not automatically mean no volumes work: the cluster might use another driver/mechanism; verify actual capabilities and support.

Confirm beforehand:

- Whether a **default StorageClass** exists; if not, the PVC must explicitly set a valid `storageClassName`.
- Whether the provisioner/CSI driver supports the requested access mode, size, and topology.
- What the actual `reclaimPolicy` is; test only with disposable data.
- Whether the Pod's node/zone aligns with the provisioned volume.

### 8.2. Apply the PVC and Pod

Use the manifest from **section 4.8**, saved as `storage-demo.yaml`. Its namespace is `demo-architecture`. If a specific StorageClass is needed, edit the PVC:

```yaml
spec:
  storageClassName: TEN_STORAGECLASS_DA_XAC_NHAN
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
```

This snippet is a **replacement `spec` section**, not a standalone manifest. Replace `TEN_STORAGECLASS_DA_XAC_NHAN` with the verified name before applying.

```bash
kubectl -n demo-architecture apply -f storage-demo.yaml
kubectl -n demo-architecture get pvc,pod -o wide
kubectl -n demo-architecture describe pvc sample-data
kubectl -n demo-architecture describe pod storage-check
kubectl -n demo-architecture exec storage-check -- cat /data/check.txt
```

If the PVC stays `Pending`, do not immediately blame the Pod: inspect `volumeBindingMode`, StorageClass, provisioner, capacity, and Events. With `WaitForFirstConsumer`, waiting is expected until the scheduler has enough information to place the Pod.

If the PVC is `Bound` yet the Pod remains `ContainerCreating`, check `FailedAttachVolume`, `FailedMount`, the CSI node plugin, node zone, and backend API permissions. Binding a PVC solves only **part** of getting a volume ready for use.

### 8.3. How does data survive Pod replacement?

When reusing the same PVC, a new Pod on an eligible node can mount and read previously written data. However, attach/mount eligibility depends on the driver, access mode, and topology. Never delete a PVC just to "test" persistence: **deleting a PVC can trigger deletion of the backing volume**.

For real workloads, extend validation to backups and restores in a separate test environment, confirming RPO/RTO and application consistency. Seeing a file in `/data` after one write only proves the mount path worked at that moment.

---

## 9. Lab 3: observing infrastructure integration without provisioning paid external resources

These read-only commands reveal what the cluster supports; some may require cluster-wide read permissions.

```bash
# Inspect Nodes and topology labels (if provided)
kubectl get nodes -o wide --show-labels

# Inspect Services with special addresses/types
kubectl get services --all-namespaces

# Locate running controllers (names/namespaces vary by installation)
kubectl get pods --all-namespaces -o wide

# Inspect StorageClasses and IngressClasses if present
kubectl get storageclass
kubectl get ingressclass
```

**Verify from evidence:**

- Which `LoadBalancer` Services have an external IP/hostname, and which controller provisioned them?
- Which CNI model is running; are NetworkPolicies enforced?
- Which CSI drivers provide volumes, and what zone constraints apply?
- Does the cluster use node autoscaling and automatic external DNS, or manual management?
- Which load balancers/volumes incur usage or per-resource charges?

If you need to test creating a `LoadBalancer` Service, ensure an authorized environment, permissions, and budget approval. For this foundational lesson, observing existing objects suffices to understand the split between Kubernetes APIs and external infrastructure.

### 9.1. Clean up lab resources

After verifying your context and confirming `demo-architecture` holds only your test resources:

```bash
kubectl -n demo-architecture get all
kubectl -n demo-architecture get pvc
# Run only once you confirm no data needs to be kept:
kubectl delete namespace demo-architecture
```

Deleting the namespace also deletes PVCs and can trigger PV/volume deletion per reclaim policy; never run cleanup if the namespace is shared or storage must be retained.

---

## 10. Troubleshooting: identify the right layer before acting

### 10.1. Symptom → component table

| Observed symptom | Priority layer | Evidence/commands to inspect | Appropriate remediation |
| --- | --- | --- | --- |
| Node `NotReady`, Pod lacks network sandbox | CNI/runtime/node | `kubectl describe node`, Pod Events, plugin logs | Check CNI agent, network config, IPAM, node networking |
| `FailedCreatePodSandBox` | Runtime/CNI | `kubectl describe pod`, node and runtime Events | Distinguish plugin timeouts from other sandbox errors |
| Cross-node Pod IPs cannot communicate | CNI/routing/firewall/MTU | Pod placement, direct IP tests, routes/infra | Check tunnels/underlay/firewalls before DNS |
| Pod IP works, ClusterIP fails | Service dataplane, EndpointSlice | Service selector, EndpointSlice, proxy/eBPF mechanism | Check dataplane rules, policies, and ports |
| Service has ClusterIP, empty endpoints | Workload selector/readiness | Pod labels, `get endpointslices`, readiness | Fix selector or app readiness failure |
| `nslookup` returns NXDOMAIN | DNS name/namespace, Service, resolver | `/etc/resolv.conf`, Service name, CoreDNS | Check spelling, namespace, FQDN, search domains |
| DNS queries time out / SERVFAIL | DNS server, network to DNS, upstream | CoreDNS logs/health, DNS Service, network policies | Isolate in-cluster vs. upstream DNS paths |
| PVC `Pending`, Pod waiting | StorageClass/provisioner/binding | `describe pvc`, SC, Events, topology | Check provisioner, binding mode, quota/capacity |
| PVC `Bound`, Pod `FailedMount` | CSI/node/storage backend | `describe pod`, VolumeAttachment if any, CSI logs | Check attach, mount, filesystem, node permissions |
| Volume writes fail while Pod stays `Running` | Storage backend or application | App logs, mounts, filesystem, latency/IO errors | Check storage health and app I/O handling |
| `LoadBalancer` Service stays `<pending>` | Cloud/LB controller/provider/quota | `describe svc`, controller logs, API permissions | Check LB integration and infrastructure limits |
| External IP exists, domain unreachable | Public DNS, firewall, TLS, LB, gateway, app | External DNS, request path, controller logs | Test hop by hop from outside into the Pod |
| HPA scales replicas, new Pods `Pending` | Scheduler, node capacity, autoscaler | Pod Events, requests, node allocatable | Distinguish scaling replicas from adding nodes |

Do not treat the table as mutually exclusive: for instance, `DNS timeout` can also be caused by CNI or a NetworkPolicy blocking traffic to CoreDNS. **Actual error messages and connectivity tests** dictate the next step.

### 10.2. Bottom-up verification order

1. **API and objects:** Does `kubectl get` work? Are resources in the right namespace with matching selectors?
2. **Nodes and Pods:** Is the Pod scheduled, assigned an IP, sandbox running, and container `Ready`?
3. **IP connectivity:** Test direct Pod IP (where allowed) to separate CNI/routing from Service/DNS.
4. **Service dataplane:** Inspect Service, EndpointSlice, port, targetPort, and policies.
5. **DNS:** Query short names, namespace-qualified names, and FQDNs; inspect nameservers and CoreDNS.
6. **Storage:** PVC/PV, StorageClass, attach/mount, node topology, and storage backend.
7. **External path:** LoadBalancer/Ingress/Gateway, public DNS, firewalls/security groups, and TLS.
8. **Application:** Request logs, tracing, business metrics, dependencies, retries, schemas, and transactions.

This order helps **narrow hypotheses** cleanly; it is not mandatory when an explicit error like `FailedMount` or `Forbidden` already points straight to the failing layer. Focus immediately on direct evidence when available.

### 10.3. Diagnostic reference command set

```bash
# Pods and nodes
kubectl get nodes -o wide
kubectl -n demo-architecture get pods -o wide
kubectl -n demo-architecture describe pod <pod-name>
kubectl -n demo-architecture get events --sort-by=.lastTimestamp

# Services and endpoints
kubectl -n demo-architecture get services
kubectl -n demo-architecture get endpointslices
kubectl -n demo-architecture describe service web

# In-cluster DNS (depends on deployment)
kubectl -n kube-system get service kube-dns
kubectl -n kube-system get pods -o wide

# Storage
kubectl get storageclass
kubectl get csidrivers
kubectl -n demo-architecture get pvc
kubectl -n demo-architecture describe pvc <pvc-name>

# LoadBalancer Service if present
kubectl -n demo-architecture describe service <loadbalancer-service>
```

Replace `<pod-name>`, `<pvc-name>`, and `<loadbalancer-service>` with real names without typing angle brackets into the shell. RBAC may restrict reading nodes, storage, or `kube-system`. On managed clusters, control plane and certain controller logs are typically accessed through provider observability tools.

---

## 11. Capstone diagnostic scenarios

### Scenario A: Service name resolves, yet API calls time out

**Context:** An app calls `http://orders.demo-architecture.svc` and times out, while `nslookup` returns the ClusterIP.

Reasoning steps:

1. DNS returned an address, so there is **no evidence yet of a DNS failure**.
2. Inspect `Service.selector`, EndpointSlice, and Pod `Ready` status.
3. If no ready endpoints exist, investigate readiness, images, containers, and app dependencies.
4. If endpoints exist, test direct Pod IP connectivity and check `port/targetPort`; compare against ClusterIP behavior.
5. If Pod IP succeeds while ClusterIP fails, focus on the Service dataplane, NetworkPolicy, or NAT/forwarding paths.
6. If Pod IP also fails, check CNI, policies, and whether the app is actually listening on the right address/port.

**Lesson:** DNS resolution and network connectivity are two separate checks.

### Scenario B: PVC is `Bound`, yet the Pod waits in `ContainerCreating`

**Context:** `kubectl get pvc` shows `Bound`, and Pod Events report `FailedMount`.

Steps:

1. Read the `FailedMount` message, CSI driver name, and node assigned to the Pod.
2. Check whether the driver is running on that node, whether the volume is still attached elsewhere, or whether topology/access modes are violated.
3. Check storage backend status, credentials, quotas, and attach/mount timeouts.
4. If it occurs only when a Pod moves nodes, check zones and `WaitForFirstConsumer` vs. a pre-provisioned zonal volume.
5. Only after mounting succeeds should you inspect filesystem permissions and application I/O errors.

**Lesson:** PVC/PV binding and volume mounting are **two distinct phases**.

### Scenario C: Local cluster has no `EXTERNAL-IP`

**Context:** A `type: LoadBalancer` Service stays `<pending>` indefinitely.

Steps:

1. Check whether the cluster runs a controller supporting `LoadBalancer`; bare-metal/local clusters usually do not allocate external IPs automatically.
2. Check Service Events and `loadBalancerClass` configuration (if used).
3. On cloud, check the controller, cloud IAM permissions, subnets, quotas, and provider error messages.
4. In a learning cluster, use `kubectl port-forward` to test the app or deploy a supported LB solution if that is your lab objective.

**Lesson:** The Service API does not conjure an external load balancer without underlying integration.

### Scenario D: Stateful workload runs in zone A, yet a new Pod stays `Pending` in zone B

**Context:** A PV is bound to zone A's topology, while nodes with free CPU/memory only remain in zone B.

Steps:

1. Read `FailedScheduling` conditions and PV/PVC constraints.
2. Inspect `StorageClass.volumeBindingMode`, node affinity/zone, and Pod topology constraints.
3. Check node capacity in the matching zone, or plan data replication/restoration to a new volume.
4. Never casually delete a PV/PVC just to make a Pod "run," as you risk losing data.

**Lesson:** Scheduling and storage topology cooperate; free CPU is not enough if the volume cannot be accessed from that node.

---

## 12. Safe design and resilient operations

### 12.1. Networking

- Manage Pod CIDRs and Service CIDRs to avoid overlapping provider networks or VPN-connected networks.
- Verify cross-node/cross-zone routing and MTU with real tests; never assume all plugins behave identically.
- Test NetworkPolicies thoroughly, starting with required flows; remember DNS egress and downstream dependencies.
- Distinguish infrastructure firewalls/security groups, NetworkPolicies, and application authorization; each protects a different layer.
- Monitor packet loss, connection resets, DNS timeouts, endpoint counts, CNI logs, and node events.

### 12.2. DNS

- Prefer namespace-qualified Service names when clients span namespaces.
- Never hardcode Pod IPs into app configs; avoid hardcoding `cluster.local` if cluster domains can be customized.
- Monitor CoreDNS availability, query latency, error rates, and capacity; evaluate caching where genuinely needed.
- Understand TTLs, `ndots`, search domains, and client language/library DNS caching behavior.
- A DNS record existing does not prove a backend is `Ready`; combine probes, endpoints, and request tests.

### 12.3. Storage

- Pick StorageClasses according to durability, availability zones, IOPS/throughput, latency, access modes, and cost.
- Verify reclaim policies, PVC deletion procedures, backups, restores, and encryption policies before storing critical data.
- For databases, design transaction consistency, WAL/log shipping, replication, RPO/RTO, and tested recovery; CSI does not replace these.
- Request storage sizes deliberately, monitoring volume/backend capacity and attach/mount errors.
- Avoid assuming mounting the same filesystem across multiple Pods makes concurrent writes safe if the application does not coordinate them.

### 12.4. Infrastructure and permissions

- Grant least-privilege infrastructure permissions to cloud controllers, CSI controllers, CNI agents, and other integrations.
- Control external resource creation triggered by Services, PVCs, snapshots, and node autoscalers to prevent surprise bills or quota exhaustion.
- Track managed control plane SLAs/backups **separately** from responsibility for protecting application data.
- Follow version/support matrices across plugins and Kubernetes during upgrades; avoid upgrading multiple layers simultaneously without a rollback plan.
- Maintain layered runbooks: DNS, CNI, Service dataplane, CSI, provider APIs—documenting ownership and where logs live.

---

## 13. Knowledge check

**Question 1.** Why can `nslookup payments.default.svc` succeed while `curl` to the Service still times out?

*Hint:* DNS only resolves names. Check EndpointSlice, readiness, Service dataplane, CNI, NetworkPolicy, ports, and the application.

**Question 2.** A `NetworkPolicy` was created successfully, yet traffic still passes through. What could be the reasons?

*Hint:* Does the CNI support and enforce policies? Do label selectors and `policyTypes` match the target Pods and direction? Is another policy permitting the traffic?

**Question 3.** When can a `Pending` PVC alongside a waiting Pod be completely valid behavior?

*Hint:* Check `StorageClass.volumeBindingMode: WaitForFirstConsumer`, topology constraints, and the scheduler's node selection flow.

**Question 4.** Distinguish `ReadWriteOnce` from `ReadWriteOncePod`.

*Hint:* RWO limits read-write mounting to one node; RWOP restricts it to a single Pod where supported. Neither automatically ensures application data consistency.

**Question 5.** Why might creating `Service type: LoadBalancer` on bare-metal remain `<pending>` indefinitely?

*Hint:* Missing an infrastructure controller/solution to allocate external IPs or unconfigured networking; a valid Kubernetes API object alone is not enough.

**Question 6.** If Pods on different nodes cannot reach each other by Pod IP even though DNS works, which layer should you inspect first?

*Hint:* CNI, routing/tunnels, firewalls, MTU, node networks, and policies; there is no reason to modify CoreDNS first.

**Question 7.** Does having a `VolumeSnapshot` guarantee exact, consistent database recovery?

*Hint:* Snapshots may not be transaction-consistent and can depend on the backing store. Tested restores and proper database backup procedures are required.

**Question 8.** HPA scales up replicas, yet many Pods stay `Pending` while PVCs are zone-constrained. Which layers may be involved?

*Hint:* The scheduler needs nodes with sufficient resources matching the volume's topology; node autoscalers (if any), CSI/StorageClass, and workload constraints must align.

**Question 9.** How do CCM and CSI drivers differ?

*Hint:* CCM integrates cloud features like nodes and load balancers; CSI implements volume operations. A single provider may ship both as separate components.

**Question 10.** If you change CNI, StorageClass, and LoadBalancer implementations when moving clouds, what must be tested even if Deployment YAML stays unchanged?

*Hint:* IPs/routing/policies, Service reachability, DNS, volume topology/access modes, data/backups, IAM, external IPs/TLS, and load behavior.

---

## 14. Quick-reference cheat sheet

| Operational question | Which layer to inspect first? |
| --- | --- |
| Pod has no IP or fails creating network sandbox | CNI, runtime, and node networking |
| Pod IP works, Service IP fails | Service selector, EndpointSlice, kube-proxy/dataplane |
| Name `orders` fails to resolve | Pod DNS, CoreDNS, Service/namespace |
| Name resolves, TCP times out | CNI, Service dataplane, policies, application |
| PVC stuck `Pending` | StorageClass, provisioner, topology, CSI |
| PVC `Bound`, cannot mount | Kubelet, CSI node/controller, storage backend |
| Want data to persist across Pod replacements | Suitable PVC/PV, CSI, app durability; separate backups needed |
| `LoadBalancer` Service gets no external IP | Cloud/LB controller, provider API, quotas, external network |
| Want safe cluster/provider migration | Verify capability contract of CNI, DNS, CSI, LB, and security |

**Conclusion:** CNI connects Pods to the network; DNS turns names into addresses; the Service dataplane directs traffic to endpoints; CSI brings volumes into Pod lifecycles; infrastructure integration provisions the external resources the cluster needs. Each layer has its own **declarative objects, execution components, error signals, and operational owners**. When operating Kubernetes under desired-state principles, incidents resolve faster when you first trace **the path of packets or data**, then verify state at the exact matching layer.

### References

- [Kubernetes Cluster Networking](https://kubernetes.io/docs/concepts/cluster-administration/networking/) — Cluster networking requirements and scope.
- [Kubernetes Components](https://kubernetes.io/docs/concepts/overview/components/) — Control plane, node, and add-on components.
- [Service](https://kubernetes.io/docs/concepts/services-networking/service/) — Service IPs and traffic distribution.
- [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Ingress/egress policies.
- [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — Service and Pod DNS naming.
- [Debugging DNS Resolution](https://kubernetes.io/docs/tasks/administer-cluster/dns-debugging-resolution/) — Observing DNS inside a cluster.
- [Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/) — Provisioners, reclaim, and binding.
- [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PV/PVC, access modes, and lifecycles.
- [Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/) — Snapshots via CSI.
- [Cloud Controller Manager](https://kubernetes.io/docs/concepts/architecture/cloud-controller/) — Integrating Kubernetes with cloud APIs.
- [Container Storage Interface (CSI) documentation](https://kubernetes-csi.github.io/docs/) — CSI architecture and supporting components.
