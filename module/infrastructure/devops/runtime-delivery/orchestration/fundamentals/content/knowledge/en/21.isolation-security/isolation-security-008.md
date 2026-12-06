# Reducing the Attack Surface of Workloads and Control Plane Components

A Kubernetes cluster has multiple layers susceptible to exploitation: application containers, Pods, API access, networking, nodes, container runtimes, and the control plane. Even a workload running a single tiny process can pose severe risk if it runs as root, holds `privileged` rights, mounts the host filesystem, or retains a broadly scoped token. Likewise, a well-hardened application can still suffer data exposure if the API server or etcd is reachable from untrusted networks.

Attack surface reduction starts by identifying which privileges and access paths a workload genuinely needs. Each layer should provide only minimal permissions, restrict communication, isolate resources, and log activity sufficient to detect anomalous behavior. These settings must be applied consistently across manifests, admission policies, RBAC, network policies, and cluster administration workflows.

In the **DevOps Orchestration Fundamentals** module, learners explore how Kubernetes orchestrates workloads, manages identities, authorizes access, and handles resource lifecycles across clusters. This lesson focuses on reducing the attack surface of workloads and control components while distinguishing protection layers across Pods, namespaces, nodes, and the control plane.

## Learning Objectives

After this lesson, learners will be able to:

- Identify the attack surface of workloads, nodes, and the control plane.
- Explain the isolation limits of containers and namespaces.
- Apply the principle of least privilege to ServiceAccounts and RBAC.
- Harden Pods using `securityContext`, seccomp, Linux capabilities, and read-only filesystems.
- Use Pod Security Admission to enforce namespace security standards.
- Restrict traffic with `NetworkPolicy` and verify CNI policy enforcement.
- Protect the API server, etcd, kubelet, nodes, and Secret data.
- Establish image controls, admission policies, auditing, and runtime monitoring.

## 1. Identifying the Attack Surface

The attack surface is the set of points through which users, workloads, or external actors can interact to impact the system. In Kubernetes, examine at least these layers:

| Layer | Exploitable Points | Potential Consequences |
|---|---|---|
| Images and dependencies | Malicious images, vulnerable packages, untrusted builds | Malicious code execution inside containers |
| Containers | Running as root, excessive capabilities, writable filesystems | Privilege escalation or runtime environment tampering |
| Pods | `privileged`, `hostPath`, `hostNetwork`, `hostPID` | Access to host resources or other workloads |
| Namespaces/API | ServiceAccount tokens, overly broad RBAC | Reading Secrets, modifying workloads, or controlling resources |
| Network | Overly exposed Services, unrestricted egress, missing policies | Lateral movement and data exfiltration |
| Nodes | Unpatched kubelet/runtime/OS, broad SSH access | Node compromise affecting co-located Pods |
| Control plane | API server, etcd, administrative credentials | Cluster takeover or reading sensitive data |
| Supply chain | Registries, pipelines, signing keys | Introducing untrusted artifacts into production |
| Observability | Missing audits/logs or logs containing sensitive data | Delayed incident detection or information leakage |

No single setting solves all of these risks. For example, running a container non-root reduces the impact of certain in-container flaws but does not replace RBAC, `NetworkPolicy`, or node hardening.

### Starting from a Threat Model

Before choosing configurations, determine:

1. Who is permitted to create workloads and edit manifests?
2. Which data does the workload need to read or write?
3. Does the workload need to call the Kubernetes API or external services?
4. If a container is compromised, can an attacker access the host, other Pods, or metadata services?
5. Which components share nodes, networks, storage, or credentials?
6. Who manages the control plane, node OS, CNI, CSI, and registry?

A threat model distinguishes risks addressed within application manifests from risks owned by the platform or cloud provider.

## 2. Properly Understanding Isolation Boundaries

### Containers Are Not Independent Virtual Machines

Containers rely on kernel isolation mechanisms such as namespaces, cgroups, and Linux security modules. Containers on the same node still share the host kernel. If a kernel or runtime vulnerability allows container escape, multiple workloads on that node can be impacted.

Virtual machines typically establish a separate kernel boundary between guest and host; standard containers do not. Therefore, workloads executing untrusted code or adversarial tenants may require sandboxed runtimes such as gVisor or Kata Containers, or dedicated nodes/clusters, depending on requirements and platform support. In Kubernetes, `RuntimeClass` can select a runtime handler configured on nodes to run Pods inside the corresponding sandbox environment.

### Namespaces Organize Resources; They Do Not Form Complete Security Boundaries

Namespaces partition Kubernetes resources by naming scope, helping organize workloads, quotas, and policies. However, namespaces do not automatically block all access between workloads. API permissions depend on RBAC; networking depends on CNI and `NetworkPolicy`; node access depends on Pod, runtime, and OS configurations.

A Pod in another namespace can still communicate over the network unless blocked by policy. Users allowed to create `privileged` Pods or mount `hostPath` within a namespace can bypass many isolation assumptions. Thus, namespaces must be paired with admission controls, RBAC, `NetworkPolicy`, quotas, and security contexts.

### Nodes Are Critical Trust Domains

Pods on the same node share the kernel, container runtime, and portions of networking infrastructure. If one workload compromises a node, it can affect other Pods on that node. For high-risk multi-tenancy, consider dedicated node pools, sandboxed runtimes, or separate clusters.

Taints, tolerations, and node affinity guide workload placement but do not independently enforce security isolation. Users allowed to modify Pod specs can alter tolerations or placement unless restricted by admission policies.

## 3. Applying Least Privilege to ServiceAccounts

Every Pod runs under a ServiceAccount. Kubernetes can supply tokens to Pods to authenticate against the API server. If an application does not need to call the Kubernetes API, disable automatic token mounting.

Automatic token mounting can be disabled at the Pod level:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: catalog
  namespace: shop
spec:
  automountServiceAccountToken: false
  containers:
    - name: catalog
      image: registry.example.com/shop/catalog:2.4.1
~~~

It can also be set on the ServiceAccount to apply by default for Pods using that account:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog
  namespace: shop
automountServiceAccountToken: false
~~~

If an application needs to call the Kubernetes API, create a dedicated ServiceAccount and grant only the required permissions. Do not share a broad default ServiceAccount across all workloads.

### Minimal RBAC Example

Suppose an application needs only to read a ConfigMap named `catalog-settings` in the `shop` namespace. Grant `get` on that exact resource:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-reader
  namespace: shop
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-settings-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["catalog-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-settings-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: catalog-reader
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: catalog-settings-reader
~~~

A `Role` applies only within the `shop` namespace. If a workload does not need to read ConfigMaps via the API, provide configuration through volumes or a suitable mechanism and disable tokens. If reading resources across multiple namespaces is required, evaluate the exact scope rather than reflexively granting a broad `ClusterRoleBinding`.

### Checking Effective Permissions

The following commands inspect identities and permissions:

~~~bash
kubectl get serviceaccount -n shop
kubectl get role,rolebinding -n shop
kubectl get clusterrolebinding
kubectl auth can-i get configmaps/catalog-settings --as=system:serviceaccount:shop:catalog-reader -n shop
kubectl auth can-i list secrets --as=system:serviceaccount:shop:catalog-reader -n shop
~~~

The expected result is allowing only actions the application requires. Also audit inherited permissions from `ClusterRoleBinding` objects, groups, and other bindings.

## 4. Hardening Pods with `securityContext`

Security contexts control several privileges and security attributes of processes/containers. Common settings:

- **`runAsNonRoot`:** requires processes to run with a non-zero UID.
- **`runAsUser`/`runAsGroup`:** specifies explicit UID/GID when needed.
- **`allowPrivilegeEscalation: false`:** prevents processes from gaining privileges via mechanisms such as setuid.
- **`capabilities.drop: ALL`:** removes default Linux capabilities; add back only genuinely needed capabilities.
- **`seccompProfile`:** restricts syscalls a process can invoke.
- **`readOnlyRootFilesystem: true`:** mounts the container's root filesystem read-only.
- **`privileged: false`:** disables privileged mode for the container.

Example hardened Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      serviceAccountName: catalog
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.4.1
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 64Mi
~~~

UID `10001` is illustrative; the image must be built so required directories grant access to the chosen UID/GID. With a read-only root filesystem, applications need dedicated volumes for `/tmp`, caches, or runtime directories that truly require writes. Do not mount a volume broader than necessary.

Tags in examples keep manifests readable; in production, replace them with digests verified for signatures and provenance to pin exact deployment artifacts.

Test these settings against real applications. Some legacy apps write to system paths or require a specific capability; fix the image and file permissions rather than enabling `privileged` as a default workaround.

### Linux Capabilities

Linux capabilities divide traditional root power into smaller privilege groups. Containers generally do not need all capabilities. For example, standard web applications do not need `NET_ADMIN`, `SYS_ADMIN`, or `SYS_PTRACE`.

If binding a low port is required, configure the application to listen on a high port and let the Service forward from port 80/443. If a capability is genuinely required, add only that exact capability and assess the risk. `SYS_ADMIN` is particularly broad and can significantly weaken container boundaries.

### Seccomp and Syscalls

Seccomp filters restrict which syscalls processes can invoke. `RuntimeDefault` uses the container runtime's default profile; `Localhost` allows using a node-managed profile. Profiles must be compatible with both the application and runtime. Seccomp reduces the syscall surface but does not replace kernel patching or other isolation layers.

AppArmor or SELinux can add policy-based access controls on supporting nodes. Configuration capabilities and enforcement depend on OS, runtime, and Kubernetes version. Verify policies are actively enforced rather than merely present in manifests.

## 5. Restricting Pod Features with Host Access

Certain Pod spec fields extend privileges from containers to the host or other workloads:

| Configuration | Risk | Control Guidance |
|---|---|---|
| `privileged: true` | Container holds broad host privileges | Deny by default; grant only approved exceptions |
| `hostPath` | Mounts host files or sockets into containers | Avoid; if mandatory, restrict paths and use read-only |
| `hostNetwork` | Uses the host's network namespace | Grant only to required infrastructure components |
| `hostPID`/`hostIPC` | Observes or interacts with host processes/IPC | Deny for standard application workloads |
| `hostPort` | Opens ports directly on the node | Prefer Service/Ingress/Gateway |
| `SYS_ADMIN` or broad capabilities | Expands kernel/namespace manipulation powers | Drop `ALL` and add only minimal privileges |
| Mounting container runtime socket | Can control the runtime and other containers | Never mount runtime sockets into application workloads |

System workloads such as CNIs, CSIs, node monitoring, or security agents sometimes require host privileges. Deploy them in dedicated namespaces, use dedicated ServiceAccounts and policies, restrict nodes via placement policies, tightly govern images, and periodically audit permissions.

## 6. Using Pod Security Admission to Enforce Standards

Pod Security Standards define `Privileged`, `Baseline`, and `Restricted` levels. Pod Security Admission is Kubernetes's built-in admission mechanism to enforce these standards per namespace.

- **Privileged:** applies none of the Pod Security Standards restrictions; reserved for system workloads truly needing high privileges.
- **Baseline:** blocks several risky configurations while allowing broader legitimate use cases.
- **Restricted:** enforces stricter hardening, including non-root execution, disallowing privilege escalation, capability drops, and seccomp.

Example applying `Restricted` to an application namespace:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: shop
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
~~~

In production, attach version labels to pin the applied Pod Security Standards version once compatibility with the cluster is confirmed. Before turning on `enforce`, use `audit` and `warn` to uncover incompatible manifests, fix workloads, and then enforce.

Pod Security Admission validates Pods at admission time. It does not replace RBAC, `NetworkPolicy`, image verification, or node protection. A `restricted` namespace still requires governing who can create Pods, edit ServiceAccounts, and access data.

## 7. Restricting Communication with `NetworkPolicy`

`NetworkPolicy` describes allowed ingress and egress flows for Pods based on selectors, namespace selectors, IP blocks, and ports. When a policy selects a Pod and specifies a direction, that Pod becomes isolated in that direction; only connections permitted by policies are allowed.

You can begin with default deny for ingress and egress in an application namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: shop
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

Then add policies for exact required flows. Example allowing `frontend` Pods to call `catalog` Pods on TCP port 8080:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-catalog
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: catalog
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
~~~

The selector above matches only `frontend` Pods within the `shop` namespace. If `frontend` runs in another namespace, add an appropriate `namespaceSelector` and manage namespace labels securely.

Because the default-deny example above also blocks egress, add a policy for outbound traffic from `frontend` to `catalog`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-egress-to-catalog
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: catalog
      ports:
        - protocol: TCP
          port: 8080
~~~

These two policies cover both directions: `catalog` accepts ingress from `frontend` and `frontend` can egress to `catalog`. If `frontend` calls DNS, databases, or telemetry, add corresponding egress rules; default-deny continues blocking any unpermitted flows.

### Limitations of `NetworkPolicy`

- `NetworkPolicy` is effective only if the cluster's CNI plugin enforces it. API server acceptance does not prove dataplane enforcement.
- Standard Kubernetes policies do not provide DNS name or URL path rules.
- `NetworkPolicy` is not a complete firewall for all node, control plane, or non-Pod traffic.
- Policies combine additively as the union of permitted flows; one allow policy does not override another by priority order.
- Default-deny egress can break DNS, telemetry, external APIs, or metadata access unless required rules exist.

Before enforcing default deny, inventory all legitimate flows: DNS, ingress/gateway, databases, brokers, identity, telemetry, and external endpoints. Test from source Pods to destinations to verify enforcement.

## 8. Protecting Secrets and Configuration Data

Kubernetes Secrets store data as base64 in API manifests; base64 is not encryption. Without encryption at rest configured, Secrets can be stored unencrypted in etcd at the storage layer.

Required measures:

- Enable encryption at rest for Secrets in the datastore or use a KMS provider as supported by the platform.
- Restrict `get`/`list`/`watch` on Secrets via RBAC; avoid granting `list secrets` to workloads that do not need it.
- Never commit real Secrets to Git, logs, or pipeline outputs.
- Use an external secret manager where appropriate; govern identities and workload access permissions.
- Bound credential lifetimes, enforce rotation, and limit scope.
- Mount Secrets only into containers that use them; avoid injecting all secrets into every container in a Pod.
- Avoid printing environment variables or Secret contents in logs and crash reports.

Environment variables can appear in process inspections or diagnostic outputs depending on privileges and environment. For sensitive data, consider file mounts with tight permissions or fetching secrets directly via SDK from a secret manager.

Encryption at rest protects data stored in the datastore or backups per configuration; it does not stop users who have API permissions from reading Secrets. RBAC and credential protection remain essential.

## 9. Reducing the Attack Surface of the API Server and Control Plane

The control plane manages cluster state and accepts API operations. If an attacker gains administrative control over the API server, they can create workloads, read data, alter policies, or modify security settings.

### API Server

Key controls:

- Allow API server access only from management networks, VPNs, private endpoints, or controlled IP ranges.
- Enforce strong authentication; prefer an identity provider/OIDC or centrally managed identity mechanisms.
- Use appropriate authorization modes and least-privilege RBAC.
- Enable necessary admission controls, including Pod Security Admission and workload validation policies.
- Protect admin credentials, client certificates, and bootstrap tokens.
- Enable audit logging to record who performed which action, on which resource, and when.
- Restrict `impersonate`, `bind`/`escalate`, and permissions to create `ClusterRoleBinding` objects.

Never share admin kubeconfigs across users or pipelines. Use distinct identities, role-scoped permissions, bounded credential lifetimes, and revocation workflows when users or workloads no longer require access.

### etcd

etcd stores cluster state, including sensitive resources like Secrets and RBAC configurations. You should:

- Restrict network access to etcd strictly to required control plane components.
- Enable TLS for client and peer communications per deployment architecture.
- Encrypt Secrets at rest with proper encryption configuration.
- Protect snapshots/backups with encryption, access controls, and retention policies.
- Monitor health, latency, disk capacity, and quorum errors.
- Never expose etcd endpoints to user networks or regular workloads.

API server encryption at rest and TLS in transit mitigate distinct risks; both are needed when required by architecture.

### Admission and Auditing

Admission control inspects or mutates requests before persisting resources. Use Pod Security Admission, `ValidatingAdmissionPolicy`, or policy engines like Kyverno/Gatekeeper to block:

- Images from unapproved registries.
- `privileged` containers or containers running as root.
- Disallowed `hostPath`, `hostNetwork`, or `hostPID`.
- Missing resource requests/limits or security contexts.
- Unnecessary ServiceAccount token mounting.
- Workloads missing labels, owners, or traceability metadata.

Audit policies should log administrative operations and access to sensitive resources. Balance detail against storage cost and data protection; avoid logging request bodies containing Secrets or unnecessary personal data.

## 10. Protecting Kubelet, Nodes, and Container Runtimes

Kubelet manages Pods on nodes and exposes APIs for node administration. If kubelet endpoints are exposed or weakly authenticated, attackers can access Pod information or perform high-impact actions.

Protective measures:

- Disable anonymous authentication on kubelet and use appropriate webhook authentication/authorization.
- Disable the kubelet read-only port.
- Restrict kubelet management ports so only the control plane or required components can access them.
- Protect node certificates and TLS bootstrap workflows.
- Prevent regular workloads from accessing container runtime sockets.
- Patch the kernel, OS, kubelet, container runtime, and CNI/CSI on a maintenance schedule.
- Restrict SSH and node administrative privileges; use audited management channels.
- Enable host firewalls and configure network segmentation for nodes.

Nodes should be configured minimally: install only required components, remove unused packages and daemons, manage users/SSH keys, monitor file integrity, and apply OS hardening baselines.

For low-trust workloads, use dedicated node pools or sandboxed runtimes. Separating nodes via taints/tolerations is only part of the design; RBAC/admission must prevent tenants from scheduling onto sensitive nodes, and real runtime boundaries must be verified.

## 11. Controlling Images and the Software Supply Chain

Images are the direct inputs to the container runtime. If the pipeline or registry is compromised, malicious images can be deployed even if manifests look valid.

An image control process should include:

1. Using minimal, actively updated base images from clear origins.
2. Scanning dependencies and packages for vulnerabilities in CI.
3. Generating SBOMs to trace packaged components.
4. Producing immutable images and referencing them by digest for production workloads.
5. Signing images and storing build provenance/attestations.
6. Verifying signatures or provenance at admission before allowing deployment.
7. Restricting registry push/pull permissions and protecting signing keys.
8. Maintaining procedures to rebuild, patch, and revoke compromised images.

Pinning image digests ensures referencing a specific artifact, yet does not automatically prove the artifact is safe or trustworthy. Verify build origin, signatures, policies, and vulnerability status. Tags like `latest` hinder traceability and can cause different deployments to pull different content.

`imagePullPolicy` also does not replace supply chain controls. It determines how kubelet fetches images relative to tags/caches, without validating publisher identity or provenance.

## 12. Runtime Detection and Security Observability

Preventive controls lower compromise likelihood yet do not eliminate every vulnerability. Monitor anomalous behavior across the control plane, nodes, and workloads.

Signals to watch:

- Creation of `privileged`, `hostPath`, or host-namespace Pods.
- Modifications to `Role`, `ClusterRole`, `RoleBinding`, and `ClusterRoleBinding`.
- ServiceAccount tokens used from unusual sources.
- Out-of-process `exec` or `attach` into Pods.
- Spikes in Secret or sensitive resource access.
- Unusual processes, unexpected shells, or new executables inside containers.
- Egress connections to unapproved domains/IPs.
- Image digest or registry changes outside pipelines.
- Nodes showing unfamiliar processes, kernel modules, or network listeners.

Combine Kubernetes audit logs, runtime security events, network telemetry, image scanning, and alerting. When alerts fire, correlate events with namespace, workload, ServiceAccount, node, image digest, and actor.

## 13. Example Application Namespace Policy

An application namespace can start with these principles:

- Pod Security Admission set to `Restricted`.
- Dedicated ServiceAccount per workload; token auto-mounting disabled unless API calls are needed.
- RBAC granting only required resources and verbs.
- `NetworkPolicy` default-deny ingress/egress, then opening explicit flows.
- Images sourced only from trusted registries and pinned by digest.
- Containers running non-root, dropping capabilities, using seccomp `RuntimeDefault`, and read-only root filesystems where supported.
- Quotas/`LimitRange` to bound resources and reduce internal DoS risk.
- Auditing and monitoring scoped by namespace, workload, and identity.

Never apply a single template manifest blindly to all workloads without functional testing. Components such as CNI, CSI, ingress controllers, or node agents may need different permissions than regular applications; document, scope, and periodically review exceptions.

## 14. Security Review Checklist

| Layer | Question | Evidence |
|---|---|---|
| Image | Does the artifact have verified origin, digest, scan, and signature? | Registry metadata, SBOM, scan, attestation |
| Process | Does the container run non-root and drop capabilities? | Pod `securityContext`, runtime inspection |
| Syscall | Are seccomp/AppArmor/SELinux applied appropriately? | Node/runtime policies and events |
| Filesystem | Is the root filesystem read-only and are writable volumes bounded? | Pod spec, `volumeMounts`, file permissions |
| Host access | Are `privileged`, `hostPath`, `hostNetwork`, `hostPID`, or runtime sockets present? | Admission audits, Pod spec |
| Identity | Does the Pod need a token and is RBAC minimal? | ServiceAccount, Role/Binding, `auth can-i` |
| Network | Are ingress/egress restricted and enforced by the CNI? | `NetworkPolicy`, connectivity tests, CNI telemetry |
| Secrets | Do Secrets have encryption at rest, RBAC, and rotation? | Encryption config/KMS, audits, secret manager |
| API server | Are endpoints, authentication, authorization, and admission protected? | API config, identity provider, policies |
| etcd | Are network, TLS, backups, and encryption protected? | etcd config, backup policy, access logs |
| Node | Are kubelet, OS, runtime, and admin permissions hardened? | Node baseline, patch status, kubelet config |
| Detection | Are audits and runtime alerts active for sensitive actions? | Audit policy, alert rules, incident records |

Apply this checklist during manifest reviews, CI pipelines, and periodic audits. Items marked not applicable must have technical justification and an accountable approver.

## 15. Diagnosing Admission Rejections or Connectivity Failures

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Pod rejected on creation | Pod Security Admission or validating policy | Namespace labels, admission message, audit events |
| Container fails to start as non-root | Image requires UID 0 or directory lacks permissions | `runAsUser`, file ownership, image entrypoint |
| App fails with read-only root filesystem | App writes to root filesystem | Logs, `volumeMount`, tmp/cache paths |
| Process blocked on syscall | Incompatible seccomp profile | Runtime events, profile, syscall requirements |
| Pod cannot reach DNS/API | Egress policy blocks required flow | `NetworkPolicy`, CNI enforcement, DNS path |
| Pod cannot call API server | Token not mounted or RBAC lacks permission | ServiceAccount, automount, `auth can-i` |
| Cannot pull image | Registry auth, invalid digest, or policy rejection | `ImagePullSecret`, image digest, admission logs |
| Node or multiple Pods show anomalies | Kubelet/runtime/host compromise | Node events, runtime telemetry, audit trail |

Useful commands:

~~~bash
kubectl get namespace shop --show-labels
kubectl get pods -n shop
kubectl describe pod <pod-name> -n shop
kubectl get serviceaccount,role,rolebinding -n shop
kubectl auth can-i list secrets --as=system:serviceaccount:shop:catalog -n shop
kubectl get networkpolicy -n shop
kubectl get events -n shop --sort-by=.lastTimestamp
kubectl get pods -n shop -o custom-columns=NAME:.metadata.name,SA:.spec.serviceAccountName,NODE:.spec.nodeName
~~~

Do not rely solely on `Running` or `Ready` status to conclude a workload is secure. Verify actual configurations, effective permissions, network paths, and runtime behavior.

## 16. Common Misconceptions

**Namespaces are complete security boundaries.** Namespaces only partition resource scope; RBAC, `NetworkPolicy`, admission, and node isolation govern actual access.

**Non-root containers are secure enough.** Non-root reduces process privileges but does not replace seccomp, capability drops, network restrictions, patching, or host protection.

**Secrets are encrypted because of base64.** Base64 is merely encoding. Configure encryption at rest and restrict Secret read permissions.

**Creating a `NetworkPolicy` guarantees traffic is blocked.** The CNI must support and enforce policies; test the dataplane.

**Pod Security `Restricted` replaces all other policies.** `Restricted` focuses on Pod specs; it does not replace RBAC, image verification, network controls, or auditing.

**Taints and tolerations create node isolation.** They control scheduling; users with Pod edit rights can alter placement without proper admission/RBAC controls.

**Pinning digests proves an image is trustworthy.** Digests identify artifacts, yet you must still verify origin, signatures, provenance, and vulnerabilities.

**Provider-managed control planes need no security effort.** Responsibility is shared; customers still must protect identities, RBAC, networking, workloads, Secrets, and auditing within their scope.

## 17. Operational Principles

- **Default least privilege:** run non-root, drop `ALL` capabilities, disable privilege escalation, and grant extra rights only with justification.
- **Defense in depth:** combine namespaces, admission, RBAC, `NetworkPolicy`, node hardening, and sandboxed runtimes when needed.
- **Avoid unnecessary credentials:** disable ServiceAccount token auto-mounting when apps do not call the API.
- **Bound API permissions:** use dedicated ServiceAccounts and minimal Role/RoleBindings.
- **Restrict network paths:** default deny, open exact ingress/egress, and verify CNI enforcement.
- **Protect sensitive data:** encryption at rest, RBAC, secret managers, rotation, and auditing.
- **Protect the control plane:** restrict API endpoints, protect etcd, kubelet, and admin credentials.
- **Control the supply chain:** scanning, SBOMs, digests, signatures, provenance, and admission verification.
- **Detect anomalies:** combine audits, runtime events, and network telemetry.
- **Continuously verify:** review manifests, policy exceptions, node baselines, and effective permissions after every change.

Reducing the attack surface is the continuous process of narrowing the privileges, data, and communication paths available to workloads and control components. Container hardening protects processes; RBAC protects APIs; `NetworkPolicy` restricts communication; node and control plane hardening protect the foundation; and supply chain controls plus auditing guard inputs and detect anomalous activity. When these layers work together and are verified against effective permissions and live testing, clusters can contain impact if a workload is compromised.
