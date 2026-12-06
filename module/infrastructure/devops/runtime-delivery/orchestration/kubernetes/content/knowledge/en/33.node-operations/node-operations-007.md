# Inspecting Kubelet, Runtime, and Node Certificates

## 1. Objectives and Operational Context

A Kubernetes node can reliably accept and sustain workloads only when **kubelet**, the **container runtime**, and the **authentication path to the API server** are functioning properly. When a node turns `NotReady` or `Unknown`, Pods fail to initialize, images fail to pull, or `kubectl logs/exec` errors out, you must pinpoint which component failed before performing recovery actions.

After this lesson, you will be able to:

- Read node status, `NodeCondition`, events, and Node Lease signals to scope the incident.
- Inspect the kubelet process, related configuration, and logs on a `systemd`-based Linux machine.
- Inspect the container runtime via the **CRI** interface, distinguishing runtime, kubelet, CNI, and registry errors.
- Identify **kubelet client certificates**, **kubelet serving certificates**, and control-plane certificates; inspect validity periods, rotation mechanisms, and CSRs.
- Perform safe remediation, verify recovery, and avoid changes that unnecessarily disrupt workloads.

**Illustrative scope:** Kubernetes clusters running Linux nodes, `systemd`, containerd, and potentially bootstrapped with **kubeadm**. Paths, service names, SSH access, and certificate management can differ on managed clusters, custom node images, or CRI-O runtimes. Always verify actual configuration before running sample commands.

## 2. How Do Kubelet, CRI, and the API Server Work Together?

Kubelet is the agent running on every node. It receives PodSpecs from the API server, instructs the runtime to create and manage Pods/containers, executes probes, monitors resources, and reports node/Pod status back to the API server. The runtime (such as containerd or CRI-O) executes container lifecycles through the **Container Runtime Interface — CRI**. Pod networking also typically depends on **CNI** plugins.

~~~mermaid
flowchart TD
    A["API server: PodSpec, Node, CSR"] -->|"watch / register / update status"| B["kubelet on node"]
    B -->|"CRI via Unix socket"| C["container runtime"]
    C --> D["Pod sandbox and containers"]
    C --> E["CNI plugin: configure Pod networking"]
    B -->|"TLS client"| A
    F["kubectl logs / exec / port-forward"] -->|"API server proxies via corresponding mechanism"| B
~~~

Critical communication paths:

| Connection path | Function | Failure symptoms |
| --- | --- | --- |
| **kubelet → API server** | Register node, watch Pods, report status, submit CSRs. | Node `Unknown/NotReady`; `x509`, `Unauthorized`, `connection refused`, or `timeout` errors in kubelet logs. |
| **kubelet → CRI socket** | Create sandboxes/containers, query runtime status. | `container runtime is down`, `container runtime not ready`, inaccessible socket. |
| **runtime → registry** | Pull images and verify TLS/credentials. | `ImagePullBackOff`, `ErrImagePull`, registry DNS/TLS/auth errors. |
| **runtime/CNI → Pod network** | Set up network namespaces, interfaces, and routes for Pods. | `NetworkPluginNotReady`, `FailedCreatePodSandBox`, missing/broken CNI plugin. |
| **API server → kubelet** | Serves node interactive operations, subject to config and network path. | `kubectl logs`, `exec`, or node metrics fail even while containers continue running. |

Some symptoms can originate at multiple layers. For example, `kubectl logs` failures can stem from a stopped kubelet, serving certificate issues, kubelet authorization, or firewalls; never blame the runtime from a single error message alone.

## 3. Observing from the Control Plane Before Accessing the Node

Run these commands from a machine with `kubectl` and appropriate permissions. Replace `<node>` with the actual node name.

~~~bash
kubectl get nodes -o wide
kubectl describe node <node>
kubectl get node <node> -o jsonpath='{.status.conditions}'
kubectl get node <node> -o jsonpath='{.status.nodeInfo.containerRuntimeVersion}{"\n"}'
kubectl get pods -A --field-selector spec.nodeName=<node> -o wide
kubectl -n kube-node-lease get lease <node> -o yaml
kubectl get events -A --sort-by=.lastTimestamp
~~~

Signals to interpret together:

- **Ready=True:** kubelet reports the node meets Kubernetes readiness criteria; does not guarantee all apps are healthy.
- **Ready=False:** kubelet explicitly reported the node is not ready, possibly due to runtime, network plugin, or system conditions.
- **Ready=Unknown:** the controller did not receive status/heartbeat updates within the allowed window; check reachability, kubelet, and node health first. Never assume the machine powered off.
- **MemoryPressure, DiskPressure, PIDPressure:** resource shortages affecting scheduling, eviction, or container execution.
- **NetworkUnavailable:** updated depending on network provider/CNI; not every cluster populates it identically.
- **Node Lease:** object in namespace `kube-node-lease` with `spec.renewTime` providing lightweight heartbeat observation. Node Lease does not replace reading `NodeCondition`.

**Reasoning example:** if `Lease.renewTime` stops updating, `Ready=Unknown`, and existing apps still serve traffic while new Pods cannot start, prioritize checking connectivity and kubelet. If the Lease keeps renewing while `Ready=False` shows `container runtime network not ready`, check CRI/CNI first.

When evaluating blast radius, check whether Pods on the affected node belong to a Deployment, StatefulSet, DaemonSet, or Job; check available replicas, Service endpoints, PDBs, and remaining node capacity. A `NotReady` node can shrink serving endpoints or trigger Pod replacement per controller and taint/eviction policies.

## 4. Inspecting the Kubelet Service on a Linux Node

Requires node access and permission to read system logs. On a `systemd`-based node:

~~~bash
sudo systemctl status kubelet --no-pager -l
sudo systemctl is-active kubelet
sudo journalctl -u kubelet --since "30 minutes ago" --no-pager
sudo systemctl cat kubelet
sudo ss -lntp
~~~

Correlate **when kubelet changed state**, the first error log entry, and when the node missed heartbeats. An `active` process does not guarantee it can reach the API server or CRI; logs provide stronger evidence than process state alone.

Common log message categories:

| Kubelet log message | Initial interpretation | Next check |
| --- | --- | --- |
| `failed to run Kubelet`, `failed to load kubelet config` | Cannot read config or invalid startup flags. | Unit/drop-in files, config path, file permissions, CLI flags. |
| `container runtime is down`, `CRI ... unavailable` | Cannot connect to runtime or runtime not ready. | containerd/CRI-O service, Unix socket, `crictl info`, runtime logs. |
| `NetworkPluginNotReady` | CNI or Pod networking is not ready. | Runtime status, CNI configs/binaries, network plugin DaemonSet, Pod events. |
| `x509: certificate has expired or is not yet valid` | Time or certificate validity error on a TLS connection. | Node clock, relevant certificate, TLS endpoint, and trusted CA. |
| `certificate signed by unknown authority` | CA chain is untrusted by the connecting side. | CA and server endpoint; avoid disabling TLS verification. |
| `Unauthorized` or `Forbidden` | Authentication/authorization issue, not necessarily an expired cert. | Kubelet identity, Node authorizer, RBAC, cluster configuration. |
| `failed to register node` | Kubelet cannot register/update the Node. | API server URL, DNS/routing, TLS, auth, and permissions. |
| `eviction manager` citing `DiskPressure` | Disk space/inodes crossed threshold. | `df -h`, `df -i`, eviction logs, image/log directories. |

In kubeadm installations, kubelet config is commonly at `/var/lib/kubelet/config.yaml`, kubeconfig at `/etc/kubernetes/kubelet.conf`, along with kubelet systemd unit/drop-in flags. Non-secret fields can be inspected:

~~~bash
sudo grep -E '^(rotateCertificates|serverTLSBootstrap|cgroupDriver|containerRuntimeEndpoint):' /var/lib/kubelet/config.yaml
sudo grep -E '^[[:space:]]*(server:|certificate-authority:|client-certificate:)' /etc/kubernetes/kubelet.conf
sudo systemctl show kubelet -p ExecStart -p EnvironmentFiles
~~~

These paths **are not universal across all distributions**. Kubeconfig files may contain base64-encoded certificates/private keys; never share entire files or private keys in tickets or chats. Verify configs through mechanisms supported by your cluster distribution.

## 5. Inspecting the Container Runtime and CRI

Check the actual service name and Unix socket before running commands. For **containerd**, for example:

~~~bash
sudo systemctl status containerd --no-pager -l
sudo journalctl -u containerd --since "30 minutes ago" --no-pager
sudo ls -l /run/containerd/containerd.sock
sudo crictl --runtime-endpoint unix:///run/containerd/containerd.sock info
sudo crictl --runtime-endpoint unix:///run/containerd/containerd.sock pods
sudo crictl --runtime-endpoint unix:///run/containerd/containerd.sock ps -a
sudo crictl --runtime-endpoint unix:///run/containerd/containerd.sock images
~~~

For **CRI-O**, the service is usually `crio` and the socket is usually `/var/run/crio/crio.sock`; verify against actual kubelet configuration. `crictl` is the proper CRI diagnostic tool to see what kubelet sees. containerd's `ctr` tool is a low-level containerd interface and is not strictly equivalent to CRI; when cross-checking Kubernetes Pod state, start with `crictl`.

With a specific container ID:

~~~bash
sudo crictl --runtime-endpoint unix:///run/containerd/containerd.sock inspect <container-id>
sudo crictl --runtime-endpoint unix:///run/containerd/containerd.sock logs <container-id>
sudo crictl --runtime-endpoint unix:///run/containerd/containerd.sock stats
~~~

Inspect `RuntimeReady` and `NetworkReady` in `crictl info` alongside runtime logs. An `active` runtime service can still return `NetworkReady=false` if CNI is not properly installed or lost its configuration.

Common verification steps:

1. **Does the socket exist and is it accessible?** A wrong CRI endpoint path or socket permissions breaks kubelet-to-runtime communication.
2. **Is the runtime healthy?** If the service crashes repeatedly, inspect logs and recent package/config changes.
3. **Is CNI present and consistent?** Check network DaemonSet Pods via `kubectl`, `FailedCreatePodSandBox` events, and on-node CNI directories actually used by the runtime.
4. **Are disk/inodes and resources sufficient?** Image unpack and sandbox creation errors can stem from running out of space.

~~~bash
df -h
df -i
sudo journalctl -u kubelet --since "15 minutes ago" --no-pager
sudo journalctl -u containerd --since "15 minutes ago" --no-pager
~~~

Image pull errors typically call for checking registry URL, DNS, **registry** TLS, `imagePullSecrets`, quotas, and network access. Registry TLS certificates are separate from the kubelet client certificate used for the API server.

**Never manually delete** `/var/lib/containerd`, `/var/lib/kubelet`, or CNI directories as a generic "reset." Those directories store runtime, Pod, and volume state; deleting them causes disruptions and destroys diagnostic evidence.

## 6. Three Certificate Groups to Distinguish

Kubernetes relies on TLS and X.509 identities across multiple links. Within node scope:

| Certificate group | Where used? | Operational notes |
| --- | --- | --- |
| **Kubelet client certificate** | Kubelet authenticates to the API server. | Typically carries `CN=system:node:<node-name>`, `O=system:nodes`; can auto-rotate via CSR when configured properly. |
| **Kubelet serving certificate** | Kubelet accepts HTTPS connections to its own endpoint, typically port 10250. | May be self-signed by kubelet or issued via CSR depending on config; client verification and CSR approval depend on cluster policy. |
| **Control-plane certificates** | API server, etcd, and inter-control-plane communication. | Issued/renewed differently from kubelet certificates; do not assume control-plane cert renewal fixes a kubelet client certificate. |

Clusters also use **trusted cluster CAs**, certificates between the API server and other components, and private registry CAs. Any `x509` error must be tied to **its target endpoint and client/server role** before deciding which certificate is broken.

### 6.1. Inspecting Kubelet Client Certificates

On a kubeadm node with client certificate rotation enabled, a common path is:

~~~bash
sudo ls -l /var/lib/kubelet/pki/kubelet-client-current.pem
sudo openssl x509 \
  -in /var/lib/kubelet/pki/kubelet-client-current.pem \
  -noout -subject -issuer -dates
timedatectl status
~~~

Verify:

- **Subject:** does `system:node:<node-name>` match the actual node name? A mismatch causes authentication/authorization errors.
- **Issuer:** is it issued by a CA trusted by the API server?
- **notBefore / notAfter:** does the current UTC time fall within the valid window?
- **System clock:** clock skew makes valid certificates look `not yet valid` or expired.
- **Symlink:** does `kubelet-client-current.pem` point to an existing, current certificate? Do not manually modify symlinks without checking your distribution's bootstrap/rotation flow.

If certificates are embedded in kubeconfig or stored at another path, verify via kubelet config; never assume missing `kubelet-client-current.pem` proves kubelet lacks a certificate.

### 6.2. Inspecting CertificateSigningRequests (CSRs)

From a cluster administration workstation:

~~~bash
kubectl get csr
kubectl describe csr <csr-name>
kubectl get csr <csr-name> -o yaml
~~~

Inspect `spec.signerName`, `spec.username`, `spec.groups`, `spec.request` (encoded CSR), `Approved`/`Denied`/`Failed` conditions, and whether a certificate was issued.

Two common signers:

- `kubernetes.io/kube-apiserver-client-kubelet`: issues **client certificates** for kubelet access to the API server.
- `kubernetes.io/kubelet-serving`: issues **serving certificates** for kubelet; approving this CSR type typically requires dedicated policy/validation and should never be assumed auto-approved.

`rotateCertificates: true` in KubeletConfiguration enables kubelet to request **client** certificate rotation when provisioning is configured. `serverTLSBootstrap: true` triggers **serving** certificate requests; issuance still depends on signers/approvers and cluster policy. `Pending` CSRs may indicate a missing approval workflow or an invalid CSR.

**Never bulk-approve Pending CSRs.** Before approving, verify the requester, signer, identity, SANs/IPs/DNS, relationship to the node, and PKI policy. Approving the wrong CSR can issue credentials to an unauthorized identity.

### 6.3. Distinguishing kubeadm Workflows from Kubelet Certificates

On a kubeadm-managed control plane, the command:

~~~bash
sudo kubeadm certs check-expiration
~~~

checks certificates managed by kubeadm on the control plane; **it is not a complete report for all worker-node kubelet certificates**, nor does it validate external PKIs. `kubeadm certs renew` belongs to control-plane certificate management and should be used only with full understanding of deployment method, impact, and documentation. Never treat `kubeadm certs renew all` as a universal fix for a `NotReady` node.

## 7. Symptom-Based Diagnosis

| Symptom | Verify first | Avoid jumping to conclusions |
| --- | --- | --- |
| Node `Unknown`, stale Lease, kubelet `inactive` | Process/service, journal, machine resources, boot or node outage. | Blaming "expired cert" purely from lost heartbeats. |
| Node `Unknown`, kubelet running yet logs show connection timeouts | Node → API server: DNS, routes, firewall, LB, API server health. | Restarting the runtime when API server connectivity is broken. |
| Node `NotReady`, `ContainerRuntimeNotReady` | CRI endpoint, runtime service/logs, socket, disk. | Deleting runtime state to "clean up." |
| `NetworkPluginNotReady`, sandbox creation failed | CNI DaemonSet, network config, plugin binaries, runtime network status. | Reissuing kubelet certs when CRI reports network errors. |
| `x509: certificate has expired or is not yet valid` in kubelet logs calling API server | Node clock, kubelet client cert, CA, URL/hostname, TLS logs. | Renewing all control-plane certs without pinpointing the failing cert. |
| Kubelet client CSR Pending near/past cert expiry | CSR approval per policy, bootstrap/rotation, controller-manager signer. | Approving without verifying identity. |
| `kubectl logs` or `exec` fails with TLS error to kubelet | Serving certificate, API server → kubelet:10250 path, authorization, network. | Concluding the Pod container stopped. |
| Pod `ImagePullBackOff` on one node | Registry DNS/TLS/auth, runtime logs, imagePullSecrets, node egress. | Blaming the API server kubelet client certificate. |
| `DiskPressure`, heavy images/logs | Disk/inodes, kubelet eviction, garbage collection policies. | Directly deleting runtime/kubelet-managed directories. |

Read error messages with **surrounding context**, timestamps, and target endpoints. An identical TLS error string may come from the API server, a private registry, a proxy, or an external webhook.

## 8. Safe Troubleshooting Workflow on a Traffic-Serving Node

Before changing anything on a production node, assess available replicas, ability to relocate Pods, and PodDisruptionBudgets. On a node that lost heartbeats, `drain` may be limited; never force-delete Pods or volumes without evaluating impact, especially for StatefulSets.

### Step 1 — Isolate the Scope

~~~bash
kubectl get node <node> -o wide
kubectl describe node <node>
kubectl get pods -A --field-selector spec.nodeName=<node> -o wide
kubectl get pdb -A
kubectl -n kube-node-lease get lease <node>
~~~

If multiple nodes fail together, look for shared causes: API server, LB, DNS, CNI, PKI, or a centralized config change.

### Step 2 — Collect Evidence Before Restoring

Record incident timestamps, kubelet/runtime logs, `systemd` status, `crictl info`, CSR errors, and recent deployments. Avoid exposing sensitive data in kubeconfigs, private keys, bootstrap tokens, or registry secrets.

### Step 3 — Fix Only the Identified Root Cause

- **Kubelet not running:** fix broken config or dependencies, then run `sudo systemctl restart kubelet` if operational procedures permit. Restarting kubelet normally does not stop running containers while the runtime remains healthy, though temporary Pod management/status gaps can occur.
- **Unhealthy runtime:** resolve config, disk, or binary errors; weigh blast radius before restarting `containerd`/`crio`, since Pod impact depends on runtime and configuration.
- **No API server connectivity:** restore DNS, routing, firewall/LB, or endpoint configuration; valid certificates cannot help if the network path is broken.
- **Client certificate failure:** check bootstrap kubeconfig, rotation, CSRs, and approvers per cluster docs; reissue through the authoritative management mechanism.
- **CNI not ready:** inspect network agents, configs, and node permissions; verify new sandboxes can be created and Pods return to Ready after fixing.

If a node is still `Ready` and requires planned maintenance, the standard path is:

~~~bash
kubectl cordon <node>
# Check PDBs, replicas, and capacity on other nodes before draining
kubectl drain <node> --ignore-daemonsets
# After maintenance and verifying node health
kubectl uncordon <node>
~~~

`drain` can be blocked by PDBs, local-storage Pods, or unmanaged Pods. **Never mechanically add force flags, ephemeral data deletion, or eviction bypasses.** On an already `NotReady` node, evaluate data protection and real VM/host status before replacing it.

### Step 4 — Verify Recovery Across All Three Layers

~~~bash
# Control plane
kubectl get nodes -o wide
kubectl describe node <node>
kubectl -n kube-node-lease get lease <node> -o yaml
kubectl get pods -A --field-selector spec.nodeName=<node> -o wide

# On the node
sudo systemctl is-active kubelet
sudo systemctl is-active containerd
sudo crictl --runtime-endpoint unix:///run/containerd/containerd.sock info
sudo journalctl -u kubelet --since "10 minutes ago" --no-pager
~~~

Consider the incident resolved only when the node stays `Ready=True`, the Lease keeps renewing, runtime/CNI stay stable, new Pods can start and become Ready, and certificate/connection errors no longer recur. For live workloads, also verify Service endpoints, 5xx rates, latency, and request/queue flow.

## 9. Practice: Investigating a Node Transitioning to NotReady

**Context:** in a cluster running an API via a 3-replica Deployment, node `worker-b` turns `NotReady` after a runtime config update. One Pod on that node stops receiving traffic, and its replacement Pod stays Pending.

**Task:** gather enough evidence to distinguish three hypotheses: (a) kubelet is not running, (b) CRI socket is wrong/unavailable, (c) kubelet client certificate is invalid.

Follow the cycle:

1. From the control plane, capture `kubectl describe node worker-b`, Events, and `Lease`; determine `Ready=False` vs. `Ready=Unknown`.
2. On the node, check `systemctl status kubelet` and 30 minutes of logs; locate the first error matching the update timestamp.
3. Check `systemctl status containerd`, the socket path configured in kubelet, and `crictl info`; compare `RuntimeReady`/`NetworkReady`.
4. Only if logs show TLS/authentication errors, inspect time sync, certificate subject/expiry, and related CSRs.
5. Make one targeted change in an authorized lab environment; observe Lease, Node Ready, new Pods, and Service endpoints afterward.

**Example evidence-based finding:**

> `kubelet` remains active, with logs repeating `dial unix ...: connect: no such file or directory`; `containerd` is active yet listening on a different socket; `crictl` also fails against kubelet's configured endpoint. This supports a CRI endpoint configuration mismatch. Reissuing certificates will not fix the root cause. Align kubelet and runtime on the same valid socket path per supported configuration, then verify recovery.

**Completion criteria:** learners must present log/event evidence for the root cause, describe the planned change and its risks, and demonstrate verification of Node Ready/Lease/CRI/Pod Ready. Never treat a single successful `systemctl restart` as sufficient proof.

## 10. On-Call Shift Checklist

| Question | Minimum evidence |
| --- | --- |
| Is the issue isolated to one node or multiple nodes? | `kubectl get nodes`, start timestamp, shared events. |
| Is the node sending heartbeats? | `Ready`, `Lease.renewTime`, kubelet logs. |
| Is kubelet running and reading the right config? | `systemctl status`, `journalctl -u kubelet`, unit/drop-ins. |
| Are runtime and CRI socket responsive? | `systemctl status containerd/crio`, `crictl info`. |
| Is Pod networking / CNI ready? | CRI `NetworkReady`, sandbox events, CNI DaemonSet. |
| Which certificate is actually failing? | TLS endpoint, subject/issuer/notBefore/notAfter, CSR, and clock. |
| Will the fix disrupt other workloads? | Replicas, Service endpoints, PDBs, StatefulSets/volumes, capacity. |
| Is recovery sustained? | Stable Node Ready, renewing Lease, new Pods running/Ready, clean metrics/logs. |

**Remember:** **Node `NotReady` is a symptom**. Inspect cluster state first, trace **kubelet → CRI/CNI** and **kubelet → API server/TLS**, confirm the fault with evidence, and only then intervene. Kubernetes operations aim to return both nodes and workloads to a **verifiable desired state** while keeping live traffic and data safe.
