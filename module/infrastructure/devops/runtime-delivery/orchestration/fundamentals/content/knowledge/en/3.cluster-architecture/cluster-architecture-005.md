# Managing Node Identity, Registration, and Health Reporting

In a Kubernetes cluster, a **node** is a physical or virtual machine that provides resources to run Pods. The control plane needs to know which machines are part of the cluster, what identity each machine uses, whether it qualifies to receive workloads, and what its latest health status is. The kubelet on each node communicates with the Kubernetes API to register the node, report status, and maintain liveness signals.

These three concerns are closely related but have distinct meanings:

- **Node identity** identifies which node the kubelet process connecting to the API server represents and which resources it is authorized to access.
- **Node registration** creates or updates the Node object in the API so the cluster can manage that machine.
- **Node health reporting** indicates what conditions the node reports, whether it is still sending heartbeats, and whether it is fit to accept workloads.

Understanding these three parts helps operators distinguish a machine that has not joined the cluster, a registered node that is not yet ready, and a previously healthy node that has lost communication.

## 1. Nodes in Cluster Architecture

A node is the compute unit the scheduler can select to run Pods. Each node typically runs a kubelet, a container runtime, and any networking or storage components needed for workloads. The kubelet is the agent responsible for registering the node, accepting Pods bound to the node, and reporting status to the control plane. The container runtime runs containers as instructed by the kubelet.

In the Kubernetes API, each participating machine is represented by a **Node** object. This object holds the machine's metadata, configuration, and status. A Node object is a management record in the API; it is not the physical or virtual machine itself. Deleting a Node object does not automatically power off or delete the underlying machine.

A high-level flow:

~~~mermaid
flowchart TD
    A["Physical or virtual machine provisioned"] --> B["Kubelet starts with configuration and credentials"]
    B --> C["Authenticate to Kubernetes API"]
    C --> D["Register or update Node object"]
    D --> E["Kubelet sends Node Status and renews Lease"]
    E --> F["Control plane monitors conditions and heartbeats"]
    F --> G["Scheduler evaluates resources, labels, and taints"]
    G --> H["Pods bound to suitable nodes"]
~~~

A node can exist in the API without yet accepting workloads. For instance, a node may be marked **unschedulable**, not yet report **Ready**, lack resources, or carry taints that Pods do not tolerate. Therefore, merely seeing a node name in **kubectl get nodes** output is not enough to conclude the node is ready to serve applications.

## 2. Node Identity

### 2.1. Node Name and Kubelet Identity

Each node must have a unique name within the cluster. This name is typically used as the Node object name and tied to the identity the kubelet uses when calling the Kubernetes API.

In common authentication setups, the kubelet uses a client certificate with a Common Name of the form:

- **system:node:&lt;nodeName&gt;** is the kubelet's user identity.
- **system:nodes** is the group that node identities belong to.

For example, the kubelet on machine **worker-a** may authenticate with the identity **system:node:worker-a**. That identity must match the Node object name the kubelet is permitted to represent. If the certificate identifies **worker-a** while the kubelet attempts to register as **worker-b**, authentication or authorization may fail.

Node names should remain stable throughout a machine's cluster membership lifecycle. If a machine is replaced by a new one, operations teams should handle the identity and Node object under a clear replacement procedure so two machines never share the same identity.

### 2.2. Certificates and the Authentication Process

The Kubernetes API server must authenticate connections from kubelets before allowing them to register or update node status. Cluster setups typically use client certificates signed by a CA trusted by the API server.

A common initialization method is **TLS bootstrapping**:

1. A new machine has the kubelet installed and configured with the API server endpoint.
2. The kubelet uses initial bootstrap credentials, such as a scoped bootstrap token, to connect.
3. The kubelet submits a CertificateSigningRequest (CSR) requesting a client certificate for the node identity.
4. The CSR is approved by a valid approval process and the certificate is signed.
5. The kubelet uses that client certificate to authenticate in subsequent connections.

How CSRs are approved depends on cluster configuration and policy. Some clusters run controllers that automatically approve requests matching predefined rules; others require administrator review. For pending CSRs, verify the requester, signer, group, and purpose before approving. Never blindly approve CSRs in bulk just to make a node turn Ready.

The kubelet can also be configured to rotate its client certificate as it nears expiration. Rotation reduces the risk of a long-lived certificate being used indefinitely, provided the certificate issuance and approval mechanism works reliably.

In managed Kubernetes services, the provider may automate part or all of bootstrapping and rotation. Operators still need to understand the desired end state: each kubelet has a unique identity, a valid certificate, and least-privilege permissions.

### 2.3. Authorization for Nodes

Authentication establishes who the kubelet is; authorization determines what the kubelet can do. Kubernetes includes the **Node authorizer** to restrict a node identity's permissions to only the resources needed for Pods assigned to that specific node. The **NodeRestriction admission** mechanism adds limits on the changes a kubelet can make to Node objects and Pods.

These mechanisms help prevent a compromised kubelet from arbitrarily reading workload data on every node or altering other nodes' information. Clusters must enable and configure these mechanisms properly; merely naming a user **system:node:...** does not automatically establish the full protection boundary.

Node identity also differs from an application ServiceAccount:

| Identity | Represents | Example Scope of Use |
|---|---|---|
| Kubelet/node identity | Agent managing a machine in the cluster. | Registering the node, reporting status, and accessing resources needed for Pods assigned to that node. |
| ServiceAccount | A process or workload running in the cluster. | Pods calling the Kubernetes API or other services using permissions granted to the ServiceAccount. |
| Administrative user or group | Operator or cluster management system. | Creating resources, approving CSRs, labeling nodes, or performing maintenance per RBAC. |

Never share a kubelet's client certificate or private key across multiple machines. If multiple machines use the same identity, the control plane cannot tell which machine performed an action, and revoking one machine's credentials affects the others.

## 3. Registering a Node into the Cluster

### 3.1. Self-Registration and Pre-Registration

When the kubelet starts, it can self-register its Node object with the API server if node registration is enabled and it has sufficient permissions. In standard kubelet configuration, this behavior is controlled by the **--register-node** flag (typically enabled by default). The kubelet can send the node name, addresses, initial labels, initial taints, and hardware or software metadata.

Some environments pre-create Node objects via administrative tools or infrastructure provisioning systems. The kubelet then connects and updates status on the existing object. Both approaches require the node name and kubelet identity to match.

Registration typically proceeds in this sequence:

1. Provision the machine and install the kubelet and container runtime.
2. Configure the API server address, node name, network settings, and bootstrap credentials.
3. The kubelet authenticates with the API server; if needed, it completes the CSR workflow to obtain a client certificate.
4. The kubelet creates the Node object or begins updating a pre-created Node object.
5. The kubelet sends Node Status and renews its Lease so the control plane knows the node is reachable.
6. Control components evaluate node conditions; the scheduler selects the node only when constraints and status allow.

**Successful registration does not equal Node Ready.** A Node object may be created before the container runtime works properly, Pod networking is ready, or the kubelet reports healthy conditions. When troubleshooting, separate authentication, Node object creation, and transition to Ready.

### 3.2. Key Fields of the Node Object

A Node object has three main sections:

- **Metadata**: name, UID, labels, annotations, and creation timestamp.
- **Spec**: control configuration such as **providerID**, **podCIDR**, taints, and **unschedulable**.
- **Status**: information reported by the kubelet or integrations, such as addresses, resources, software versions, and conditions.

Commonly used operational fields:

| Field | Meaning | How It Is Used |
|---|---|---|
| **metadata.name** | Unique name of the node in the API. | Matched against kubelet identity and administrative commands. |
| **metadata.labels** | Labels describing node attributes or groups. | Used in **nodeSelector**, node affinity, and grouping rules. |
| **spec.providerID** | Machine identifier in the provider's infrastructure, if any. | Links the Node object to its underlying VM or instance. |
| **spec.taints** | Constraints on placing Pods onto the node. | Prevents unsuitable workloads from scheduling without a matching toleration. |
| **spec.unschedulable** | Indicates whether the node is marked not to accept new Pods via normal scheduling. | Used in cordon and maintenance workflows. |
| **status.addresses** | Addresses such as Hostname, InternalIP, or ExternalIP. | Verifies which addresses the cluster recognizes for the node. |
| **status.capacity** | Total resource capacity reported by the node. | Reflects overall capacity, such as CPU, memory, and maximum Pods. |
| **status.allocatable** | Resources available to workloads after reserving capacity for system needs. | Used by the scheduler to evaluate Pod placement capacity. |
| **status.conditions** | Health and operational conditions. | Indicates Ready, resource pressure, or networking issues. |
| **status.nodeInfo** | OS, architecture, kernel, kubelet, and container runtime versions. | Supports compatibility checks, version audits, and diagnostics. |

Labels are metadata for classification and scheduling, not proof of identity. Do not place tokens, secret addresses, personal information, or sensitive data into labels or annotations, because these objects can be read by many users or workloads with API read access.

### 3.3. Labels, Taints, and Workload Eligibility

Labels describe nodes—for example, hardware groups, deployment zones, or workload roles. Pods can request nodes with specific labels via **nodeSelector** or node affinity.

Taints express constraints from the node side. When a node has a taint, Pods must declare a matching toleration to be scheduled onto that node. A toleration only allows a Pod to tolerate a taint; it does not guarantee the scheduler will choose that node or that the node has enough resources.

For example, operations teams can label compute nodes with **workload=compute** and configure Pods to require that label. A node pool reserved for specialized workloads can be protected with a taint so regular Pods are not automatically placed there.

Distinguish these three concepts:

- Labels describe a node and aid node selection.
- Taints create scheduling or eviction barriers per the specified effect.
- **unschedulable** prevents the scheduler from placing new Pods via normal scheduling, typically enabled with **kubectl cordon**.

Do not use labels in place of taints when the goal is to keep unsuitable Pods off a node. Pods without a **nodeSelector** can still be scheduled onto labeled nodes; taints are what enforce a barrier requiring a toleration.

## 4. Node Health Reporting and Heartbeats

### 4.1. Node Status and Conditions

The kubelet periodically updates the **status** of the Node object. Within status, **conditions** reflect the checks the control plane uses to evaluate the node. Common conditions include:

| Condition | Meaning When Status Is **True** |
|---|---|
| **Ready** | The node is reported by the kubelet as ready to accept workloads based on node operating conditions. |
| **MemoryPressure** | The node is experiencing memory pressure. |
| **DiskPressure** | The node is experiencing disk space or inode pressure. |
| **PIDPressure** | The node is experiencing process ID pressure. |
| **NetworkUnavailable** | Node networking is not properly configured or is reported unavailable by the corresponding integration. |

Each condition typically includes **status**, **lastHeartbeatTime**, **lastTransitionTime**, **reason**, and **message**. These fields identify the reported state, update timestamp, and cause provided by the reporting component.

**Ready=True** is a node-level signal. It does not prove every Pod on the node is Ready, that every application processes business logic correctly, or that every dependency works. Likewise, **Ready=False** does not point to a single cause by itself; inspect **reason**, **message**, events, and kubelet or runtime logs for the exact root cause.

### 4.2. Leases and Heartbeats

To track whether a node remains reachable, Kubernetes uses **Lease** objects in the **kube-node-lease** namespace. Each node normally has a Lease named after the node. The kubelet renews the Lease periodically; the latest renewal time tells the control plane the node is still sending heartbeats.

Node Status and Leases complement each other:

- Node Status contains detailed information about resources, addresses, versions, and conditions.
- A Lease is a lightweight heartbeat signal updated frequently so the control plane detects unresponsive nodes quickly.

When the control plane does not receive heartbeats within the configured timeout, the node controller may set the Ready condition to **Unknown** and add taints indicating the node is unreachable. If the kubelet is still communicating but reports an operational failure, the node may have **Ready=False** with an explanatory reason.

Lost heartbeats can stem from many causes: machine shutdown, stopped kubelet, unreachable API server, network partition, or expired credentials. Thus, Unknown status means the control plane has not received fresh reliable information; it does not prove the hardware has failed.

### 4.3. Node Pressure and Eviction

The kubelet monitors resource pressure on the node. When memory, disk space, inodes, or process count approach configured eviction thresholds, the kubelet can report pressure conditions and perform eviction to protect the node.

Kubernetes also applies corresponding taints, such as **node.kubernetes.io/memory-pressure** or **node.kubernetes.io/disk-pressure**, so the scheduler avoids placing additional unsuitable workloads onto stressed nodes. Exact effects depend on taint type, tolerations, and cluster policies.

**capacity** and **allocatable** also need to be understood accurately. Capacity is the total resources reported by the node; allocatable is the portion available for Pods after reserving what the system needs. Pods declaring overly large requests may fail to schedule even when physical capacity looks free. Conversely, overly low requests can cause the scheduler to pack too many workloads onto the same node, increasing contention and eviction risk.

Eviction is a node-protection mechanism under pressure, not an application bug-fixing tool. Applications still need appropriate requests/limits, graceful shutdown signal handling, durable state storage, and safe restart behavior.

## 5. From Node Status to Cluster Decisions

The scheduler uses multiple node attributes to decide where a Pod can run:

1. **Readiness state**: the node is not marked NotReady or unreachable.
2. **Resources**: allocatable capacity is sufficient to meet Pod requests.
3. **Labels and affinity**: the node satisfies selection or spreading requirements.
4. **Taints and tolerations**: the Pod tolerates active taints.
5. **Scheduling status**: the node is not cordoned or marked unschedulable.

A cordoned node can still host already-running Pods. Cordoning only prevents the scheduler from placing new Pods via normal scheduling. For maintenance and draining workloads, operators typically use drain to evict eligible Pods before working on the machine.

A typical maintenance workflow looks like:

~~~mermaid
flowchart TD
    A["Check node and running workloads"] --> B["Cordon: stop accepting new Pods"]
    B --> C["Drain: evict movable Pods"]
    C --> D["Maintain or replace machine"]
    D --> E["Verify kubelet, runtime, networking, and heartbeats"]
    E --> F["Uncordon: allow scheduling again"]
~~~

Illustrative commands:

~~~bash
# View node status and addresses
kubectl get nodes -o wide

# Inspect node details
kubectl describe node worker-a

# Stop the scheduler from placing new Pods on the node
kubectl cordon worker-a

# Evict eligible Pods before maintenance
kubectl drain worker-a --ignore-daemonsets

# After maintenance, allow the node to accept new workloads
kubectl uncordon worker-a
~~~

**kubectl drain** can be blocked by PodDisruptionBudgets, DaemonSet-managed Pods, Pods using local storage, or other constraints. Review which Pods will be evicted beforehand and verify workloads still have enough replicas on other nodes. Depending on the environment, drain may need specific flags; do not add flags that bypass data protection or disruption budgets just to force the command through.

## 6. Diagnosing Common Scenarios

When a node does not behave as expected, identify which step failed: authentication, registration, heartbeat, resources, or scheduling.

| Symptom | Possibilities to Check | Troubleshooting Direction |
|---|---|---|
| New machine does not appear in **kubectl get nodes** | Kubelet not running, wrong API endpoint, DNS/network issue, bootstrap credentials, or unhandled CSR. | Check kubelet logs, API connection config, CSRs, and control plane events. |
| Node object exists but **Ready=False** | Container runtime, kubelet, node networking, disk/memory pressure, or OS configuration. | Run **kubectl describe node**, inspect conditions, events, and kubelet/runtime logs. |
| Node transitions to **Unknown** | Lease or Node Status not renewed; possible network loss or kubelet stopped. | Check Lease, bidirectional connectivity to API server, heartbeat timestamp, and machine health. |
| CSR in Pending state | Request has not been processed by the approval workflow. | Verify requester, signer, subject, and certificate issuance policy before approving. |
| Node Ready yet Pod Pending | Insufficient allocatable capacity, untolerated taint, affinity, or quota. | Read Pod events and compare requests against node labels/taints. |
| Node reports MemoryPressure or DiskPressure | High-usage workloads, logs or images filling disk, eviction thresholds. | Check metrics, filesystem space, inodes, requests/limits, and processes on the machine. |
| Old node still exists after machine replacement | Old Node object not cleaned up or new machine used an improper name/process. | Cross-check providerID, UID, addresses, and infrastructure inventory before deleting the old object. |

Useful commands:

~~~bash
# List CSRs and approval status
kubectl get csr

# View renewed Leases in the node lease namespace
kubectl get leases -n kube-node-lease

# View Pods assigned to a specific node
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-a

# View recent cluster events
kubectl get events -A --sort-by=.lastTimestamp
~~~

On Linux machines, operators can inspect the kubelet and container runtime services using the OS service manager, such as **systemctl status kubelet** and its corresponding logs. Service names or log commands may vary across distributions and managed Kubernetes environments.

### 6.1. Distinguishing Ready, Running, and Serving Readiness

Three signals are commonly confused:

- **Node Ready**: the control plane considers the node fit for operation based on kubelet-reported conditions.
- **Pod Running**: the Pod has been assigned to a node and has at least one container running or starting per lifecycle status.
- **Pod Ready**: the Pod's readiness conditions pass, allowing the Pod to be added to corresponding serving endpoints.

A Ready node can contain Pending Pods due to insufficient resources or unready Pods due to application errors. A Running Pod may not yet be serving traffic. Always check the appropriate state layer instead of inferring application health from node health.

## 7. Secure Node Management Practices

Reliable node management requires clear identities and verifiable health reporting:

- Issue a dedicated identity and certificate per kubelet; protect private keys and restrict bootstrap credential lifetimes.
- Maintain stable, unique node names that match the certificate identity.
- Enable proper authorization and admission mechanisms so kubelets only manipulate resources within their own node's scope.
- Monitor Leases, Node conditions, events, and resource utilization; alert when heartbeats stop or nodes enter pressure conditions.
- Use clear conventions for labels and taints; never store secrets in metadata.
- Use planned cordon and drain during maintenance; verify PodDisruptionBudgets, replicas, and local data before eviction.
- When replacing machines, cross-check Node objects against inventory or providerID so a new machine is not confused with an old one.
- Delete old Node objects after the corresponding machine is decommissioned per infrastructure procedures. If a machine remains running and its kubelet still holds registration permissions, it may recreate the Node object.

For CSRs, approve only requests whose origin and identity have been verified. Automatically approving all CSRs can allow an unauthorized machine to join the cluster or impersonate another node.

## 8. Self-Check Questions

1. Why is the existence of a Node object in the API insufficient to conclude a machine is Ready?
2. How must the node name in a kubelet's certificate relate to **metadata.name** on the Node object?
3. Which step in joining the cluster does TLS bootstrapping solve using CSRs?
4. How do the Node authorizer and NodeRestriction help limit a kubelet's permissions?
5. How do Node Status and Lease differ in providing health information and heartbeats?
6. When a node transitions to Unknown, which components should be checked before concluding the hardware failed?
7. Why is cordon different from drain, and why must drain consider PodDisruptionBudgets?
8. Does Node Ready guarantee every Pod on that node is ready to serve users?

Effective node management requires an unbroken chain: authenticating the right identity, registering the right machine, maintaining heartbeats, reporting health conditions, and applying appropriate scheduling or maintenance decisions. When one link fails, operators need to identify which signal was lost and which component is responsible for updating it. This forms the basis for a cluster to schedule workloads only onto fit nodes and handle node disconnects or maintenance in a controlled way.
