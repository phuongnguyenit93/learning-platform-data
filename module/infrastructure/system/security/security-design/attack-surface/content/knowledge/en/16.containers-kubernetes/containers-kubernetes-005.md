# Pod: inventorying and securing the Kubernetes Pod attack surface

A **Pod** is the smallest deployable unit that Kubernetes schedules and manages. A Pod contains one or more containers running together, sharing an IP address and network namespace; they can share volumes declared in the Pod spec. A Pod has its own lifecycle, is bound to one node at a time, and is typically created and replaced by controllers such as Deployment, StatefulSet, DaemonSet, Job, or CronJob.

In container and Kubernetes attack surface management, a **Pod** is the deployment boundary and part of the workload security boundary. A Pod connects images, the container runtime, service accounts, volumes, network policies, nodes, namespaces, and API access privileges. A Pod can receive traffic from a Service/Ingress, call internal services, read Secrets, write data to volumes, or interact with the Kubernetes API. Therefore, both running Pods and the templates of the workload controllers that create them must be inventoried.

A Pod is not an absolute isolation boundary. Containers within the same Pod share a network namespace; if configured, they can share a process namespace and volumes. All containers on a node still rely on the node's kernel and the container runtime's isolation mechanisms. Configurations such as `privileged`, host namespaces, `hostPath`, dangerous capabilities, or overly broad service account permissions can extend impact beyond the container. Securing Pods requires combining workload configuration, IAM/RBAC, network segmentation, image supply chain, node hardening, and runtime monitoring.

## 1. Pods in Kubernetes architecture

A Pod groups one or more tightly coupled containers operationally into a single unit. Kubernetes schedules Pods onto nodes; kubelet on the node instructs the container runtime to create the sandbox and run the containers. A Pod has its own IP address in the cluster network, and containers in the same Pod can communicate over `localhost`.

Key components:

- **Pod spec:** describes containers, images, commands, ports, volumes, service account, security context, resource requests/limits, and scheduling attributes.
- **Container:** application or sidecar process running inside the Pod.
- **Pod sandbox:** network and runtime environment required for containers in the same Pod to operate.
- **Volume:** storage area mounted into one or more containers in the Pod.
- **Service account:** Kubernetes identity a workload can use when calling the Kubernetes API or integrating with workload identity.
- **Node:** physical or virtual machine running Pods and providing the kernel, kubelet, and container runtime.
- **Controller:** object managing Pod count and lifecycle, such as a Deployment or StatefulSet.

### 1.1. Pods and containers are not the same

| Component | Scope | Security significance |
|---|---|---|
| Container | A process/process group with its own filesystem view | Must restrict user, capabilities, filesystem, and resources |
| Pod | One or more containers sharing a network namespace and lifecycle | Must evaluate interactions among containers, volumes, and service accounts |
| Node | Kernel, kubelet, runtime, and Pods scheduled on the machine | Isolation flaws or host privileges can affect multiple Pods |
| Namespace | Organizational scope and certain Kubernetes policies/RBAC | Not an automatic kernel or network boundary |
| Cluster | Control plane, nodes, API, and cluster resources | Cluster-wide permissions or control-plane compromise have broad scope |

Containers in the same Pod do not have independent network namespaces like two separate Pods. They share an IP and port space, so two containers cannot bind the same address/port in the same network namespace. They can call each other over `localhost`. Volumes are shared only when the Pod spec mounts the same volume into multiple containers; each container's root filesystem remains configured separately.

The process namespace is not necessarily shared by default. The `shareProcessNamespace` attribute allows containers to see each other's processes in the Pod; enable it only with clear justification and evaluate `/proc` data as well as signal/debug permissions.

### 1.2. Pods are ephemeral objects

Pods can be deleted and recreated during rollouts, rescheduling, node failures, or autoscaling. Pod names and IPs can change; the UID identifies a specific instance. Therefore, an inventory should not record only a Pod name at a single point in time. Link Pods to owner references, workload controllers, namespaces, labels, revisions, image digests, and nodes.

Assess all of the following:

- Pod templates in Deployments/StatefulSets/DaemonSets/Jobs/CronJobs.
- Actual running Pod instances.
- Init containers, sidecars, and ephemeral debug containers.
- One-off Jobs or Pods that may no longer exist during later inspection.
- Old Pods or old ReplicaSet revisions that could still be scaled or re-launched.

## 2. Pods as part of the attack surface

A Pod can be impacted from multiple directions: application requests, events, volume data, images, runtime configuration, API permissions, and nodes. A flaw in one layer can create an attack path to another layer.

Examples of impact paths:

- A malicious request exploits an application vulnerability inside a container and reads a mounted service account token.
- A compromised container accesses a volume shared with a sidecar or init container.
- A Pod with `hostPath` pointing to a runtime socket or sensitive directory escalates privileges to the node.
- A Pod using `hostNetwork` or host namespaces interacts more directly with node resources.
- A workload running with a service account that has broad RBAC reads Secrets or modifies Kubernetes resources.
- A compromised image or dependency introduces malicious code into a Pod despite an apparently valid manifest.
- A Pod without an appropriate `NetworkPolicy` connects to databases, metadata endpoints, or administrative services unnecessarily.
- Missing resource limits allow a workload to exhaust node CPU, memory, PIDs, or ephemeral storage.

Inventorying must view a Pod in context: who created it, where the image came from, which node runs it, which identity is attached, whom it communicates with, and what data is mounted.

## 3. Inventorying Pods and workload controllers

Maintain records for workload controllers and observe the Pod instances they create. The controller template is usually the durable configuration source; the Pod instance shows the actual runtime state.

| Group | Fields to record | Questions to answer |
|---|---|---|
| Identification | Cluster, namespace, Pod name, UID | Which cluster and namespace does the Pod belong to? |
| Ownership | Owner reference, controller, workload revision | Which object creates and replaces the Pod? |
| Scheduling | Node, node pool, zone, taints/tolerations, affinity | Which infrastructure does the Pod run on? |
| Container | Container name, image, digest, command, args | Which code is running and from which source? |
| Lifecycle | Init, app, sidecar, ephemeral containers | Which containers exist and for what purpose? |
| Identity | Service account, automount token, workload identity | Which principal can the Pod represent? |
| Security context | `runAsUser`, capabilities, seccomp, `privileged` | What privileges does the process have in the container/host? |
| Host integration | `hostNetwork`, `hostPID`, `hostIPC`, `hostPath`, `hostPort` | Does the Pod share host resources? |
| Storage | Volume type, source, `mountPath`, `readOnly` | Which data is read/written? |
| Network | Pod IP, labels, Services, ingress/egress policies | Whom can the Pod communicate with? |
| Secrets | Secret references, projected tokens, env vars | Which secrets are passed into runtime? |
| Resources | Requests, limits, ephemeral storage, QoS | How many resources can the Pod consume? |
| Runtime | `RuntimeClass`, container runtime, node version | Which isolation mechanism is used? |
| Policy | Pod Security Admission, admission policies, `NetworkPolicy` | Does the Pod pass the security baseline? |
| Operations | Probes, restarts, termination, rollout strategy | Does operational behavior introduce risk? |
| Observability | Audits, logs, events, runtime alerts | Can activity be detected and traced? |
| Ownership | Team, application, criticality, lifecycle | Who is responsible and is the Pod still needed? |

### 3.1. Inventory data sources

Combine:

- Kubernetes API and deployed workload manifests.
- GitOps/IaC repositories and release pipelines.
- Container registry, image digests, signatures, and SBOMs.
- Admission controllers and Pod Security Admission configuration.
- RBAC, service accounts, `RoleBinding`, and `ClusterRoleBinding`.
- `NetworkPolicy`, Services, Ingress/Gateway, and CNI configuration.
- Node inventory, kubelet, container runtime, and `RuntimeClass`.
- Cloud IAM, workload identity, and secret managers.
- Audit logs, runtime detection, metrics, and cluster events.

Do not read only YAML in the repository. Manifests can differ from applied configurations; mutating admission webhooks can inject sidecars or volumes; controllers can produce Pods differing from observed instances. Reconcile desired state against live state and record changes caused by admission/mutation.

### 3.2. Read-only inspection commands

Within an in-scope cluster and namespace, the following commands can inspect Pods:

```bash
kubectl get pods -A -o wide
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl describe pod <pod-name> -n <namespace>
```

To inspect workload controllers:

```bash
kubectl get deployments,statefulsets,daemonsets,jobs,cronjobs -A
kubectl get rs -n <namespace>
```

These commands read cluster state; visible output depends on RBAC. Output may include Secret reference names, image registries, annotations, or internal information. Do not paste full output into public tickets/logs. Do not run `kubectl exec`, `debug`, `port-forward`, or create test Pods without approval, as those actions can alter state or open access paths.

## 4. Pod isolation boundaries

Kubernetes relies on Linux namespaces, cgroups, capabilities, seccomp, LSMs, and the container runtime to isolate workloads. These mechanisms reduce the ability of a container to affect the host or other workloads, but do not turn a container into a virtual machine with its own kernel.

### 4.1. Sharing within the same Pod

- Containers share a network namespace, Pod IP, and port space.
- Containers can communicate over `localhost`.
- Declared volumes can be mounted into one or more containers.
- The process namespace is shared only when configured, e.g., `shareProcessNamespace: true`.
- Containers still have separate root filesystems and security contexts, though access to shared volumes depends on mounts and permissions.

A sidecar can read or write application data if both mount the same volume. A compromised container can call localhost ports of another container in the Pod. Therefore, avoid placing containers with different trust levels in the same Pod if they do not need to share networking/volumes or could impact one another.

### 4.2. Boundary between Pod and node

Containers share the node's kernel. A kernel or runtime vulnerability can affect multiple workloads. Host namespaces, privileged mode, device access, and `hostPath` can sharply degrade isolation effectiveness.

For multi-tenant workloads or workloads processing highly sensitive data, consider:

- Separating node pools or clusters by trust level.
- Using `RuntimeClass` with a sandbox runtime such as gVisor or Kata Containers when compatible and properly operated.
- Restricting untrusted workloads from sharing nodes with privileged workloads.
- Preventing ordinary workloads from running on control-plane nodes.
- Using node taints/labels and admission policies to restrict placement.

Runtime sandboxes do not replace patching, RBAC, network policies, and least privilege. Verify that the runtime class is genuinely supported by nodes and used by the Pod.

### 4.3. Namespaces are not complete security boundaries

A Kubernetes Namespace helps organize resources and scope quotas, policies, and RBAC. However, a Namespace does not automatically create an isolated kernel, network isolation, or Secret isolation. Pods in different namespaces can communicate if network policies allow; service accounts and cluster-scoped permissions can still create cross-boundary paths.

For multi-tenancy, combine namespace isolation, RBAC, Pod Security Admission, `NetworkPolicy`, quotas, node separation, and storage/secret policies. For tenants with large trust differences, separate clusters or separate cloud accounts may be more appropriate.

## 5. Service accounts and Kubernetes API privileges

Each Pod can run under a Kubernetes service account. If a token is mounted and the Pod can reach the API server, processes in the container can use that token to perform actions permitted by RBAC.

### 5.1. Service account principles

- Use a dedicated service account per workload or functional group sharing the same permissions.
- Do not use the `default` service account with broad permissions.
- Disable automatic token mounting if the application does not need to call the Kubernetes API:

```yaml
spec:
  automountServiceAccountToken: false
```

- If API access is needed, use short-lived projected service account tokens with an appropriate audience and expiration supported by the platform.
- Grant `Role`/`RoleBinding` only in required namespaces; avoid broad `ClusterRoleBinding`.
- Do not grant `create pods`, `pods/exec`, `pods/attach`, `pods/portforward`, `secrets`, `serviceaccounts/token`, or RBAC modification rights unless needed by the workload.
- Inspect effective permissions of the service account and inherited bindings.

Permission to create Pods in a namespace can open access to resources the user cannot read directly—for example, by creating a workload that mounts a Secret or uses an already privileged service account in that namespace. Consequently, `create` permissions on Pods/Deployments must be evaluated as permissions that can lead to workload execution, not just ordinary object creation.

### 5.2. Workload identity for cloud services

If a Pod needs to access cloud APIs, prefer workload identity or platform-supported federation over static access keys. Bind the identity to a specific service account, namespace, and workload; limit audience, resources, and actions. Do not mount shared credentials across an entire node or cluster.

Also review paths to the cloud VM metadata service. If a Pod can call the node's metadata endpoint, it may obtain node credentials depending on configuration. Use metadata protection mechanisms, network policies/egress controls, and proper workload identity rather than relying on the application "not knowing the metadata URL."

### 5.3. Checking service account permissions

Questions to answer:

- Which service account does the Pod use and is a token mounted?
- Does the token have an appropriate audience and expiry?
- Which `RoleBinding` or `ClusterRoleBinding` applies to the service account?
- Can it read Secrets, create Pods, exec into Pods, or modify other workloads?
- Can it modify `NetworkPolicy`, `RoleBinding`, admission configs, or node resources?
- Which principal does the cloud workload identity map to, and what permissions does it hold?

## 6. Security context and container privileges

The security context defines part of the privileges and security attributes of a Pod/container. Some attributes exist at the Pod level and others apply only per container. Inspect both levels because a container can override certain settings.

### 6.1. Running as an unprivileged user

Prefer running processes under a non-root UID/GID. Set `runAsNonRoot: true`, `runAsUser`, and `runAsGroup` at the Pod or container level. The image must be built to support that user, and application directories and volumes must have suitable permissions.

Do not assume `runAsNonRoot` automatically solves all host privilege issues. Standard container root is not equivalent to host root, yet can still pose risk if combined with capabilities, privileged mode, `hostPath`, or runtime/kernel vulnerabilities.

### 6.2. Disabling privilege escalation and dropping Linux capabilities

For containers not requiring special privileges:

- Set `allowPrivilegeEscalation: false`.
- Drop all Linux capabilities via `capabilities.drop: ["ALL"]`.
- Add back only specific capabilities with approved justification.
- Avoid `CAP_SYS_ADMIN`, `CAP_SYS_PTRACE`, `CAP_NET_ADMIN`, and broad capabilities unless genuinely required.
- Do not set `privileged: true` for ordinary workloads.

`allowPrivilegeEscalation: false` prevents certain elevation paths via setuid/setgid or file capabilities, but does not replace dropping capabilities and running non-root.

### 6.3. Read-only root filesystem

`readOnlyRootFilesystem: true` helps prevent an application from modifying the container's root filesystem at runtime. If the application needs to write temporary files, mount a dedicated `emptyDir` at the exact directory needed and set a size limit. Do not make the entire root filesystem writable just for one temporary directory.

### 6.4. Seccomp and Linux Security Modules

Prefer `seccompProfile: RuntimeDefault` when supported by the runtime. Seccomp restricts which syscalls a process may invoke. AppArmor or SELinux can add filesystem/process operation policies per node configuration. Availability and declaration syntax depend on Kubernetes version, runtime, and OS; verify against the actual cluster.

### 6.5. Host attributes to avoid

| Attribute | Impact | Remediation direction |
|---|---|---|
| `privileged: true` | Grants near-host privileges and broad device/capability access | Do not use for standard applications; isolate privileged workloads |
| `hostNetwork: true` | Pod uses the node's network namespace | Use only for specific operational reasons and restrict nodes/sources |
| `hostPID: true` | Pod can see host processes | Avoid; if needed for a privileged agent, enforce a dedicated policy |
| `hostIPC: true` | Shares the host's IPC namespace | Avoid for standard workloads |
| `hostPath` | Mounts a node filesystem path | Avoid; if mandatory, restrict path, read-only, and node pool |
| `hostPort` | Binds a port directly on the node | Avoid if Service/Ingress can satisfy the requirement |
| `shareProcessNamespace: true` | Containers in the Pod can see each other's processes | Enable only when sidecars must coordinate and after evaluation |

## 7. Pod Security Standards and admission policies

Pod Security Standards (PSS) define common levels of Pod configuration controls. Pod Security Admission (PSA) is Kubernetes's built-in admission mechanism to enforce these levels per namespace. The three standard levels are:

- **Privileged:** applies no PSS restrictions; intended for workloads requiring broad privileges that must be tightly governed.
- **Baseline:** prevents common known privilege escalation configurations while still allowing configurations needed by typical workloads.
- **Restricted:** applies a stricter set of restrictions, encouraging non-root, seccomp, dropped capabilities, and safe defaults.

Namespace labels can be configured for `enforce`, `audit`, and `warn` at the desired level. Illustrative example:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: payments
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

Before enforcing, review existing workloads and address exceptions. Label versions can be pinned to a Kubernetes version to avoid unexpected behavior changes during cluster upgrades. PSA/PSS provides a baseline for the Pod spec; it does not cover all risks in applications, RBAC, images, networks, secrets, or nodes.

### 7.1. Additional admission controls

Policy engines such as ValidatingAdmissionPolicy, Gatekeeper, or Kyverno can enforce custom requirements: approved image registries, image digests, signature verification, forbidding `hostPath`, forbidding `privileged`, requiring resource limits, specific service accounts, or read-only volumes. Choose a mechanism with a clear owner and change process; avoid overlapping policies where nobody owns accountability.

Admission policies should be tested on both create and update, and also evaluated against subresources or controllers that create Pods. If a policy checks only Deployments without checking actual Pods, another workload type could bypass it.

## 8. Images and the container supply chain

A Pod runs the image referenced in the Pod spec. If the image is altered, pulled from an untrusted registry, or contains malicious dependencies, even a well-configured Pod can run unsafe code.

Controls to have:

- Use organization-managed registries and repository allowlists.
- Pin images by digest (`@sha256:...`) to specify immutable content; avoid the `latest` tag for production workloads.
- Verify image signatures and provenance per organizational process.
- Generate SBOMs and scan images/base images for vulnerabilities.
- Use build pipelines with dedicated identities, least privilege, and artifact protection.
- Restrict push permissions to production repositories.
- Manage `imagePullSecret` securely when registries require authentication; do not embed credentials in public manifests.
- Update base images and runtime dependencies with a rebuild/redeploy process.
- Verify the Pod's actual running image matches the approved digest.

`imagePullPolicy: Always` does not replace digest pinning or signature verification. A tag can point to different content between pulls; a digest binds the workload to specific content. Registry, admission, and runtime must work together to ensure the approved image is what actually runs.

### 8.1. Init containers and sidecars

Init containers run before application containers in declared order and can prepare data, permissions, or configurations. Sidecars run alongside the Pod to support logging, proxying, telemetry, or service mesh. Both execute code and must have their images, privileges, networking, volume mounts, and resource limits inventoried.

Do not grant a sidecar broader privileges than the application unless necessary. If a sidecar mounts a volume containing sensitive data, examine whether it truly needs to read/write all contents. Init containers can leave behind files or file permissions used by the main container; evaluate the entire initialization flow.

### 8.2. Ephemeral containers and debugging

Ephemeral containers assist with debugging running Pods and can be added via the `ephemeralcontainers` subresource. This permission is sensitive because someone can inject debugging tools into a workload, observe processes, or access volumes depending on configuration. Restrict `update` permission on `pods/ephemeralcontainers`, log audits, and use time-bound break-glass procedures.

## 9. Volumes, filesystems, and Secrets

Volumes can be `emptyDir`, `ConfigMap`, `Secret`, `PersistentVolumeClaim`, CSI volumes, projected volumes, or `hostPath`. Each type has different sources, permissions, and lifecycles.

| Volume type | Purpose | Risks/controls |
|---|---|---|
| `emptyDir` | Temporary data for the Pod lifecycle | Set size limits; can be memory-backed but counts toward memory |
| `ConfigMap` | Non-secret configuration | Do not store passwords/tokens; restrict permissions and contents |
| `Secret` | Credentials, keys, or sensitive data | RBAC, encryption at rest, minimal mounts, and rotation |
| `PVC/PV` | Persistent data | Access modes, storage class, encryption, snapshots, and tenant separation |
| `CSI` | Storage or secret integration via driver | Check driver, node plugin, privileges, and supply chain |
| `Projected` | Combines service account tokens/configs/downward API | Restrict audience, expiry, and projected fields |
| `hostPath` | Accesses node filesystem | Host compromise risk; avoid or restrict tightly |

### 9.1. Secrets in Pods

Kubernetes Secrets should not be considered secure merely because values appear Base64-encoded in manifests. Base64 is encoding, not encryption. Enable encryption at rest for the datastore per cluster capabilities, restrict RBAC to read Secrets, protect etcd/backups, and audit access operations.

Mount only required Secrets into the containers that need them. Avoid injecting secrets into all containers via `envFrom`; environment variables can be exposed through debugging, crash dumps, or diagnostic tools. When using volumes, mount to a specific path and read-only. Never write secrets to logs or image layers. Consider an external secret manager/CSI provider with workload identity and rotation.

### 9.2. Mounts and filesystem permissions

- Mount volumes read-only when the application only needs to read.
- Do not mount the same sensitive volume into a sidecar unless needed.
- Avoid mounting `/`, `/etc`, `/var/run`, or host runtime sockets.
- Verify `fsGroup`, UID/GID, modes, and actual write permissions.
- Limit `emptyDir` with `sizeLimit` and appropriate resource quotas.
- Do not use broad mount propagation without clear justification.

## 10. Network exposure and NetworkPolicy

A Pod has a Pod IP in the cluster network. `containerPort` in the manifest mainly describes the application port and supports certain configuration mechanisms; declaring `containerPort` alone does not expose the port to the Internet. Exposure depends on Services, Ingress/Gateway, load balancers, `hostPort`, and network routing.

Inventory must identify:

- Which Services select the Pod via label selectors.
- Which Ingress/Gateway or load balancers route to those Services.
- Whether `hostPort`, `hostNetwork`, `NodePort`, or `LoadBalancer` are used.
- Which namespaces, workloads, or external sources the Pod receives traffic from.
- Which databases, DNS, metadata endpoints, and internal APIs the Pod is permitted to call.
- Whether `NetworkPolicy` is actually enforced by the CNI.

### 10.1. Default deny and allowlists

`NetworkPolicy` can restrict ingress/egress at L3/L4 by Pod/namespace selector and IP block. A common strategy is default-deny per namespace/workload, then explicitly opening required flows. Verify the CNI supports and enforces `NetworkPolicy`; creating the resource alone does not guarantee dataplane enforcement.

Illustrative example policy allowing only the gateway to call the API Pod on TCP 8080 and allowing the API to call DNS and the database. Label selectors and namespace labels must match the real cluster:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-restricted-traffic
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: payments-api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge
          podSelector:
            matchLabels:
              app: api-gateway
      ports:
        - protocol: TCP
          port: 8080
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
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: postgres
      ports:
        - protocol: TCP
          port: 5432
```

This is a selector-based policy example; DNS label names and CNI handling must be verified in the cluster. Some DNS setups run outside standard Pod selectors or use node-local DNS. This policy also does not create TLS, application authentication, or data authorization. Combine with mTLS/service identity and application-layer controls where appropriate.

### 10.2. Egress and metadata services

Pods can call internal addresses or metadata endpoints if routing permits. In particular, applications with URL fetching, webhook proxying, or image importing require SSRF protection. Restrict egress to needed destinations; block loopback/link-local/private ranges if not legitimate targets; validate DNS resolution and redirects. Prevent ordinary Pods from accessing the node metadata endpoint unnecessarily.

## 11. Scheduling, node placement, and runtime classes

A Pod spec can control placement via `nodeSelector`, node affinity, pod affinity/anti-affinity, taints/tolerations, and topology spread. These attributes affect trust boundaries because a Pod could be scheduled onto nodes with different hardware, privileges, or co-located workloads.

Points to check:

- Which node pools can the Pod be scheduled onto?
- Are there node labels that workloads or tenants can self-assign?
- Can taints/tolerations be used to place untrusted workloads onto privileged nodes?
- Do workloads run on control-plane nodes or nodes holding sensitive data?
- Is `RuntimeClass` supported and actually applied?
- Are node pools separated for privileged, storage, ingress, or multi-tenant workloads?
- Could Pod disruption, eviction, or rescheduling cause execution on a node of a different trust level?

Do not trust labels controlled by workload users to make security placement decisions. Sensitive node labels should be managed by privileged control-plane/operator identities and protected by admission/RBAC. For sensitive workloads, use dedicated node labels/taints and policies preventing unauthorized edits to scheduling constraints.

## 12. Resource limits and availability

Pods without proper requests/limits can affect the node and co-located workloads. A container can exhaust CPU, memory, PIDs, ephemeral storage, or generate excessive logs/connections.

Controls to have:

- CPU and memory requests so the scheduler accounts for resources.
- CPU and memory limits aligned with the application profile.
- Ephemeral storage requests/limits for temporary data and logs on the node.
- PID limits at the runtime/node level when supported by the platform.
- Namespace `ResourceQuota` and `LimitRange`.
- Limits on concurrency, queue depth, and downstream connections.
- Timeouts, retries, and circuit breakers to prevent error amplification.
- Properly designed readiness/liveness/startup probes.

CPU limits set too low can cause throttling; memory limits set too low can trigger `OOMKilled`. Conversely, absent limits can allow one workload to degrade the node. Set thresholds based on observation and expected load rather than copying identical values for every Pod.

### 12.1. Probes and lifecycle hooks

Readiness probes determine whether a Pod receives traffic via a Service; liveness probes detect stalled processes; startup probes protect slow-starting applications. Misconfigured probes can cause restart loops or route traffic to unready Pods. Review lifecycle hooks and termination grace periods to avoid dropping in-flight requests, losing data, or skipping cleanup steps.

## 13. Observability and runtime detection

Kubernetes audit logs record requests to the API server, while container logs and runtime telemetry capture workload activity. Combine them to trace who created a Pod, who modified the spec, which image ran, and what actions occurred inside the container.

Events to monitor:

- Create, update, delete of Pods and workload controllers.
- Changes to service accounts, `RoleBinding`, `ClusterRoleBinding`, and Secret references.
- Pods running `privileged`, `hostNetwork`, `hostPID`, `hostPath`, or unusual capabilities.
- New image registries/digests or images lacking signatures/provenance.
- Adding ephemeral containers, `exec`, `attach`, or `port-forward`.
- Pods scheduled onto sensitive node pools or unexpected nodes.
- Anomalous network connections, strange DNS queries, and egress to metadata/private admin endpoints.
- Anomalous processes, files, binaries, or syscalls per runtime detection policies.
- `OOMKilled`, restart loops, evictions, and anomalous CPU/memory/ephemeral storage spikes.
- Pod Security Admission or admission policy rejections.

Logs should correlate Pod UID, namespace, owner workload, node, container ID, image digest, and request/audit identity. Do not log service account tokens, Secret values, or sensitive payloads. Protect centralized logs against deletion by privileges inside Pods.

## 14. Common attack paths

| Entry point | Weak condition | Potential impact path |
|---|---|---|
| Application receives malicious request | App vulnerability and mounted service account token | Compromise process → use token → call Kubernetes API per RBAC |
| Container in Pod compromised | Shared volume holds sensitive data or socket | Access sidecar data or control another component in the Pod |
| Arbitrary Pod creation allowed | Weak admission and namespace holds sensitive Secrets/SAs | Create new Pod → mount Secret or use privileged service account |
| Privileged container | Broad host namespaces/devices/capabilities | From container, impact node or other workloads |
| `hostPath` mounts runtime socket | Container has access to socket | Send commands to container runtime and affect workloads on node |
| Compromised image | Unprotected registry/build pipeline | Malicious code executes with Pod's privileges and network |
| Missing `NetworkPolicy` | Pod can reach unnecessary internal services | Lateral movement to databases, admin APIs, or metadata endpoints |
| Weak node kernel/runtime | Pod exploits runtime/kernel flaw | Escape container boundary to node and other workloads |

These are conditional attack paths, not automatic consequences of running a Pod. When assessing, verify each link: workload creation rights, admission, tokens/Secrets, runtime, network routes, node placement, and resource reachability.

## 15. Example Pod with baseline security configuration

The following example illustrates an application Pod that does not need to call the Kubernetes API, runs non-root, drops capabilities, uses default seccomp, has a read-only root filesystem, and sets resource limits. Image digest, UID/GID, probes, and paths must be replaced with values fitting the real application.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: payments-api
  namespace: payments
  labels:
    app: payments-api
spec:
  serviceAccountName: payments-api-runtime
  automountServiceAccountToken: false
  hostNetwork: false
  hostPID: false
  hostIPC: false
  shareProcessNamespace: false
  terminationGracePeriodSeconds: 30
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.com/payments/api@sha256:REPLACE_WITH_APPROVED_DIGEST
      imagePullPolicy: IfNotPresent
      ports:
        - name: http
          containerPort: 8080
          protocol: TCP
      securityContext:
        runAsNonRoot: true
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
          ephemeral-storage: 64Mi
        limits:
          cpu: 500m
          memory: 512Mi
          ephemeral-storage: 256Mi
      startupProbe:
        httpGet:
          path: /health/startup
          port: http
        periodSeconds: 5
        failureThreshold: 24
      readinessProbe:
        httpGet:
          path: /health/ready
          port: http
        periodSeconds: 5
      livenessProbe:
        httpGet:
          path: /health/live
          port: http
        periodSeconds: 10
      volumeMounts:
        - name: tmp
          mountPath: /tmp
  volumes:
    - name: tmp
      emptyDir:
        sizeLimit: 128Mi
```

Points to verify:

- Service account `payments-api-runtime` lacks broad privileges; token is not auto-mounted since the app does not need the Kubernetes API.
- Image is pinned by approved digest from a trusted registry.
- Image genuinely supports UID/GID `10001` and can write to `/tmp` volume.
- No `privileged`, host namespaces, `hostPath`, or `hostPort`.
- Runtime supports `RuntimeDefault` seccomp and admission policy permits the configuration.
- Resource limits/probes match the actual profile; health endpoints do not expose sensitive data.
- `NetworkPolicy` restricts ingress/egress to intended business flows.

## 16. Pod attack surface record example

Inventory should capture both desired configuration and runtime state. The following YAML illustrates key attributes of a workload:

```yaml
pod_attack_surface:
  id: POD-PAYMENTS-API-001
  cluster: production-cluster
  namespace: payments
  workload:
    kind: Deployment
    name: payments-api
    revision: approved-release
  pod:
    labels:
      app: payments-api
    service_account: payments-api-runtime
    automount_service_account_token: false
    node_pool: application-pool
    runtime_class: default
  containers:
    - name: api
      image: registry.example.com/payments/api
      image_digest: sha256:approved-digest
      run_as_non_root: true
      privileged: false
      allow_privilege_escalation: false
      read_only_root_filesystem: true
      capabilities_drop_all: true
      seccomp: RuntimeDefault
  host_access:
    host_network: false
    host_pid: false
    host_ipc: false
    host_path: none
    host_port: none
  storage:
    secret_mounts: none
    writable_volumes:
      - /tmp
    persistent_data: application-managed-pvc
  network:
    ingress_policy: gateway-only
    egress_policy: dns-and-approved-data-service
    network_policy_enforced: true
  resources:
    requests_and_limits: configured
    ephemeral_storage_limit: configured
  controls:
    pod_security_standard: restricted
    image_signature_verification: required
    admission_policy: enforced
    runtime_monitoring: enabled
  ownership:
    owner_team: payments-platform
    criticality: high
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
```

Values illustrate inventory structure only. Verify `network_policy_enforced` from the actual CNI, `image_signature_verification` from admission/runtime policy, and `pod_security_standard` from namespace labels/admission configuration rather than relying solely on declared inventory fields.

## 17. Scoped Pod security testing

Testing must be restricted to approved clusters, namespaces, workloads, node pools, and accounts. Start by reading manifests, admission policies, and RBAC; only perform runtime operations or workload modifications in test environments.

Appropriate verification steps:

1. Reconcile Pod instances against controller templates, revisions, and image digests.
2. Check service accounts, token automounting, `RoleBinding`, and effective permissions.
3. Verify Pod Security Admission and admission policies block out-of-policy `privileged`/`hostPath` configs.
4. Check `runAsNonRoot`, user/group, capabilities, privilege escalation, seccomp, and read-only root filesystem.
5. Check `hostNetwork`, `hostPID`, `hostIPC`, `hostPath`, `hostPort`, devices, and runtime sockets.
6. Review volume mounts, Secret references, projected tokens, `fsGroup`, and write permissions.
7. Verify image registry, digest, signature, SBOM, and scan results.
8. Verify Services, Ingress/Gateway, `NetworkPolicy`, and Pod egress within scope.
9. Verify resource requests/limits, quotas, probes, retries, and OOM/eviction behavior.
10. Check node placement, `RuntimeClass`, and isolation appropriate to the workload type.
11. Review `exec`/`attach`/`port-forward`/`ephemeralcontainers` permissions and audit logs.
12. Verify logs contain no Secrets, tokens, or sensitive payloads.

Do not create privileged Pods, mount host filesystems, or attempt container escape exploits in production. Use fixtures and approved lab clusters to verify admission, runtime isolation, and `NetworkPolicy`. Do not run `kubectl exec` or debug containers on another tenant's workload without explicit authorization and purpose.

## 18. Prioritizing findings and remediation direction

| Finding | Potential impact | Initial remediation direction |
|---|---|---|
| Container runs `privileged` | Can deeply impact node and devices | Remove; isolate privileged workloads with dedicated policy |
| `hostPath` points to host root or runtime socket | Access to node filesystem/runtime | Replace with appropriate volume; if mandatory, restrict path and rights |
| Unnecessary `hostNetwork`, `hostPID`, or `hostIPC` | Reduces isolation between Pod and node | Disable and use dedicated Service/volume/network |
| Service account token auto-mounted unnecessarily | Increases token theft opportunity on container compromise | `automountServiceAccountToken: false` or minimal projected token |
| Service account holds cluster-wide permissions | Pod compromise can impact multiple namespaces/resources | RBAC least privilege, narrow `RoleBinding`, and identity separation |
| Users can create arbitrary Pods | Can mount Secrets or pick service accounts in the namespace | Restrict workload creation and enforce admission policies |
| Writable root filesystem, running as root, broad capabilities | Increases ability to modify environment and post-exploit impact | Non-root, read-only rootfs, drop capabilities, and seccomp |
| Image uses mutable tag or untrusted registry | Running code can change or be compromised | Pin digest, signature/provenance, and registry allowlist |
| Missing `NetworkPolicy` or CNI does not enforce | Pod can connect broadly to internal resources | Default deny, allowlist, and dataplane verification |
| Secrets mounted into every container | Sidecar or helper container can read unneeded credentials | Minimal per-container mounts and rotation |
| Missing resource limits | One Pod can exhaust node resources | Requests/limits, quotas, and monitoring |
| Uncontrolled ephemeral containers/`exec` | Can observe or tamper with workloads | Narrow RBAC, approvals, audits, and time limits |
| Untrusted workloads co-located on sensitive nodes | Amplifies impact of kernel/runtime bugs | Separate node pools or use appropriate sandbox runtime |

Prioritize Pods with host privileges, powerful service accounts, sensitive Secrets, broad network reachability, or placement on nodes holding critical workloads. A non-root setting alone is insufficient to judge safety; review the entire Pod spec, RBAC, image, network, and node boundary.

## 19. Lifecycle and exception management

Pods change frequently, so controls must bind to templates and pipelines rather than checking only a single instance. Re-evaluate the attack surface whenever a workload changes images, service accounts, volumes, ports, security contexts, or node placement.

A reference lifecycle:

1. **Registration:** identify owner, namespace, workload controller, data, and criticality level.
2. **Design:** select image, service account, security context, volumes, network, and resource profile.
3. **Review:** check RBAC, admission, supply chain, node placement, and downstream access.
4. **Approval:** review exceptions for `privileged`, `hostPath`, host namespaces, tokens, or broad permissions.
5. **Deployment:** apply manifests via controlled pipeline/GitOps and store revisions.
6. **Operations:** monitor Pod runtime, image digests, nodes, networking, and audit events.
7. **Periodic review:** reconcile desired/live state and remove obsolete permissions/volumes.
8. **Decommissioning:** scale down/delete workload, revoke service accounts/Secrets/RBAC, and clean up related resources.

Exceptions must specify the exact Pod/workload, technical justification, owner, node/namespace scope, compensating controls, expiration date, and auditing. Avoid cluster-wide policies allowing `privileged` or `hostPath` merely because a single DaemonSet needs host access.

Changes that should trigger a review include adding containers/sidecars, new image registries or digests, new service accounts, expanded RBAC permissions, new volume/Secret mounts, enabling host namespaces, `NetworkPolicy` changes, `RuntimeClass` changes, and new node pools.

## 20. Pod inventory checklist

- [ ] Inventoried Pod instances and the workload controllers that create them.
- [ ] Recorded cluster, namespace, owner, UID, revision, node, and image digest.
- [ ] Listed app containers, init containers, sidecars, and ephemeral containers.
- [ ] Understood which containers share network namespace, volumes, and process namespace.
- [ ] Dedicated service account, minimal RBAC, and token not auto-mounted when unneeded.
- [ ] Pod creation, `exec`, `attach`, `port-forward`, and `ephemeralcontainers` rights restricted.
- [ ] Cloud workload identity narrowly mapped without broad static credentials.
- [ ] Containers run non-root when possible, privilege escalation disabled, and capabilities dropped.
- [ ] `readOnlyRootFilesystem` enabled when supported; writable paths mounted separately.
- [ ] Seccomp `RuntimeDefault` and LSM policies applied per runtime capability.
- [ ] No `privileged`, `hostNetwork`, `hostPID`, `hostIPC`, `hostPath`, or `hostPort` outside exceptions.
- [ ] Pod Security Admission/PSS and admission policies enforced in appropriate namespaces.
- [ ] Images from permitted registries, pinned by digest, with signature/SBOM/scan processes.
- [ ] Volumes and Secret mounts follow least privilege; encryption at rest and RBAC checked.
- [ ] Services, Ingress/Gateway, and `NetworkPolicy` restrict ingress/egress; CNI actually enforces.
- [ ] Node placement and `RuntimeClass` match workload trust level.
- [ ] CPU, memory, ephemeral storage, PIDs, and concurrency have appropriate limits.
- [ ] Probes, retries, termination, and lifecycle hooks do not cause disruption or mishandling.
- [ ] Audit logs, runtime monitoring, and alerts cover spec changes and anomalous behavior.
- [ ] Testing conducted within approved cluster/namespace/node scope.
- [ ] Exceptions have owners, justification, compensating controls, and expirations.

## Conclusion

The Pod is Kubernetes's core deployment unit and connects multiple security boundaries: image, container, service account, volume, network, node, and control plane. Inventorying must track both workload templates and Pod instances, distinguish invoke/API permissions from execution permissions, understand shared resources, and verify live configuration. Non-root execution, minimal capabilities, seccomp, read-only filesystems, Pod Security Admission, image digests/signatures, minimal Secret mounts, `NetworkPolicy`, and resource limits shrink the attack surface. For privileged or multi-tenant workloads, separate nodes/runtimes appropriately and manage exceptions across the lifecycle. When every Pod has a clear owner, identity, network path, image origin, and control evidence, organizations reduce the risk of a compromised container becoming a path to nodes, namespaces, or other cloud resources.
