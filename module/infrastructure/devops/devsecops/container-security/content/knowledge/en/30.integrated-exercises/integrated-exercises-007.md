# Deploying a Restricted-Compliant Pod with Network Policies

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — container security from image design, build, registry, SBOM, and vulnerability scanning to Linux privilege restrictions, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response.  
> **Chapter:** Integrated Exercises.  
> **Exercise:** Deploy a least-privilege Linux application in a Kubernetes namespace enforcing **Pod Security Admission (PSA) with Pod Security Standards (PSS) Restricted**, then isolate the network using a **default-deny NetworkPolicy** and allow only the necessary DNS, gateway ingress, and database egress flows.  
> **Scope:** Practice in an authorized sandbox cluster. Namespace names, registries, image digests, labels, and figures are examples. Do not apply default-deny, change PSA labels, or modify production NetworkPolicies without approval and a rollback plan. No privileged Pods, hostPath, Docker socket, cluster-admin, or real data/Secrets are needed to complete this lab.

## 1. Context: A Healthy Pod Is Not Necessarily Protected

The development team deploys the `orders-api` service on Kubernetes. The image has been built and scanned, but the Pod is running as UID 0, automatically mounts a ServiceAccount token even though it does not call the Kubernetes API, and can connect to any destination over egress. NetworkPolicies have not been verified, so the team does not know whether the CNI enforces the rules.

The goal is to bring the service into a verifiable state:

- The namespace enforces PSS Restricted according to the approved Kubernetes version.
- The Pod uses an image from a trusted registry, pinned by digest, running non-root with reduced Linux capabilities.
- Root filesystem is read-only when supported by the application; writable paths are bounded.
- Do not automount the Kubernetes API token if not needed.
- CPU/memory have requests/limits, appropriate probes, and no host namespaces/hostPath are used.
- Network ingress/egress is isolated by default.
- Only DNS, gateway, and database are opened according to the dependency map.
- The CNI actually enforces NetworkPolicy; positive and negative connectivity tests have recorded results.
- CI/admission/runtime have evidence linking source, image digest, Pod UID, Node, and container imageID.

### 1.1. Four Independent Outcomes

1. **Admission compliant:** Kubernetes accepts the PodSpec under PSS Restricted and supplementary policies.
2. **Runtime hardened:** the container actually runs with the expected identity, capabilities, seccomp, filesystem, and resource controls.
3. **Network isolated:** allowed traffic works; traffic outside the allowlist is blocked by the CNI.
4. **Supply-chain verified:** the image is approved, scan/SBOM/signature are bound to the exact digest, and the runtime imageID matches the verified artifact.

If a layer has not been verified, record `UNKNOWN` or `NOT VERIFIED`; do not automatically conclude the entire lab is PASS.

## 2. Learning Objectives

After this exercise, learners can:

1. Distinguish between PSS Restricted, PSA admission, and NetworkPolicy.
2. Create a lab namespace with appropriate enforce/warn/audit labels and version pinning.
3. Prepare a Linux image running non-root with an explicit UID and minimal writable paths.
4. Write a Restricted-compliant Deployment/Service for a stateless application.
5. Use `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`, and RuntimeDefault seccomp.
6. Create default-deny ingress/egress policies and selectively open DNS, gateway, and database flows using selectors.
7. Explain why DNS requires an explicit rule when egress is default-deny.
8. Understand standard NetworkPolicy limitations with FQDNs, hostNetwork, node traffic, and CNI behavior.
9. Test positive connectivity and negative connectivity in a sandbox.
10. Distinguish API admission PASS from actual network enforcement.
11. Read effective PodSpec, Pod UID, Node, container imageID, and events.
12. Create CI policy tests for PSS, image identity, and NetworkPolicy manifests.
13. Troubleshoot PSA denials, DNS timeouts, app filesystem write failures, and blocked egress.
14. Collect evidence with timestamps, policy versions, image digests, and test outcomes.
15. Design rollback/mitigation without opening the entire network or dropping the Restricted standard.

## 3. Lab Architecture and Data Flows

We use three logical namespaces in the same sandbox cluster:

| Namespace | Component | Role |
|---|---|---|
| `baseline-lab` | orders-api Deployment/Pods/Service | Protected application |
| `edge-lab` | gateway Pods | Allowed ingress source |
| `data-lab` | database Pods/Service | Allowed egress destination |

Namespace labels are examples; before using selectors, verify the actual labels from the platform-provisioned namespaces/Pods.

### 3.1. Flow Diagram

```mermaid
flowchart LR
    Client["Client / test source"]
    GW["Gateway Pods\nedge-lab"]
    API["orders-api Pods\nbaseline-lab\nPSS Restricted"]
    DB["Database Pods\ndata-lab"]
    DNS["Cluster DNS"]
    Ext["External partner API"]
    Client --> GW
    GW -->|"Ingress allow"| API
    API -->|"Egress allow"| DB
    API -->|"DNS allow"| DNS
    API -.->|"Blocked by default"| Ext
```

In the basic lab, the external partner API is blocked. If the application needs an external API, design an egress gateway or a CNI extension capable of domain-based destination filtering; do not assume standard NetworkPolicy supports FQDN selectors.

### 3.2. Trust Boundaries and Threat Model

- The gateway is a trusted ingress source by selector/policy; verify who can create Pods carrying those labels.
- Orders API does not have permission to access arbitrary Pods in the cluster.
- The database accepts traffic only from the app selector and defined port.
- DNS is opened only to CoreDNS/NodeLocal DNS according to the actual cluster architecture.
- Other workloads do not automatically have permission to access orders-api.

| Threat | Impact | Primary Control |
|---|---|---|
| Container compromise via request | Attacker runs code in the process | Image patching, non-root, seccomp, capabilities |
| Lateral movement | Pivot to database/cluster services | Default-deny NetworkPolicy, scoped identity |
| Token theft | Use Kubernetes API after compromise | Disable automount when unneeded, least-privilege RBAC |
| Malicious/unsigned image | Unapproved code runs in the cluster | Digest pinning, signature/provenance, scanner |
| DNS/egress abuse | C2, exfiltration, or internal access | DNS allow, egress allowlist, monitoring |
| Resource exhaustion | DoS/noisy neighbor | Requests/limits, quotas, probes |
| Policy false assurance | Manifest looks secure but CNI does not enforce | Connectivity tests, runtime evidence |

## 4. Environment Preparation and Safety Rules

### 4.1. Minimum Requirements

- Sandbox Kubernetes cluster supporting PSA and having a CNI that supports NetworkPolicy.
- Operations scoped to the lab namespaces granted by the platform owner.
- Registry containing an approved sample Linux image with an immutable digest.
- Application image listens on port 8080 and runs with a non-root UID.
- Gateway, database, and CoreDNS/NodeLocal DNS identified by the platform.
- Tools for reading Kubernetes objects and testing connectivity appropriate for the environment.
- CI/policy fixtures or offline validator to run positive/negative tests.

### 4.2. Verify Context Before Any Command

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespaces
kubectl auth can-i create namespaces
kubectl auth can-i create deployments -n baseline-lab
```

The first commands are read-only; `auth can-i` only checks permissions. If the context or permissions are wrong, stop the lab and request a sandbox from the platform owner. Do not switch to a production context to test.

### 4.3. Do Not Introduce Sensitive Data into the Lab

Use test credentials or fake values. Do not dump Kubernetes Secrets, do not print environment variables or `/proc/*/environ`, and do not put production tokens into manifests/CI logs. If authentication simulation is needed, use a mock endpoint and synthetic data.

### 4.4. Distinguish Dry-Run from Actual Deployment

`kubectl apply --dry-run=server` sends a validation request to the appropriate API server/admission chain; it does not create Pods, does not pull images, and does not prove the CNI blocks traffic. Connectivity tests require actual test workloads in an authorized lab namespace.

## 5. PSS Restricted, PSA, and NetworkPolicy Solve Three Different Problems

| Mechanism | Controls | Does Not Replace |
|---|---|---|
| PSS Restricted | A set of Pod configuration privilege reductions | Image scanning, IAM, network isolation |
| PSA | Enforce/warn/audit PSS when the API receives Pod requests | Runtime vulnerability scanning, CNI policy |
| NetworkPolicy | Ingress/egress by selectors, IP blocks, and ports within API scope | PSS, signature verification, app-layer authorization |
| Supplementary admission policy | Organizational rules like digest pinning, signer, read-only root, resources | Runtime health/actual network tests |
| Runtime monitoring | Observe Pod/process/network behavior | Comprehensive prevention or replacing patching |

### 5.1. PSS Restricted Does Not Mean an "Absolutely Secure Container"

A Pod can satisfy Restricted while still running an image with CVEs, calling a database with overly broad credentials, sending data out over uncontrolled egress, or logging secrets. It must be combined with supply-chain, identity, network, and monitoring controls.

### 5.2. Restricted Has OS-Specific Behavior

This lab focuses on Linux Pods. Some PSS controls are Linux-specific and have applicability exceptions for Windows depending on the standard version. Do not apply Linux seccomp/capabilities rules to a Windows Pod and mark it FAIL; Windows requires its own profile.

### 5.3. readOnlyRootFilesystem Is Supplementary Hardening

PSS Restricted does not require every organization to use `readOnlyRootFilesystem: true`. This lab includes it in the supplementary baseline to reduce writes to the root layer; if an app is not yet compatible, identify bounded writable paths and test, rather than claiming this field is a core PSS requirement.

## 6. Key Requirements of PSS Restricted for Linux Pods

Read the documentation for the exact Kubernetes version in use; PSS details can vary by version.

Linux requirement groups typically checked:

- Do not run privileged containers.
- Do not use `hostPID`, `hostIPC`, and `hostNetwork` against the profile.
- Do not mount `hostPath`.
- Do not allow privilege escalation.
- Run non-root and declare appropriate user/group settings.
- Use `RuntimeDefault` or an approved `Localhost` seccomp profile.
- Drop Linux capabilities; Restricted allows adding very few, typically only `NET_BIND_SERVICE` when genuinely needed.
- Do not use volume types prohibited under PSS.
- Restrict unsafe sysctls and other host-level fields.

### 6.1. What Does Restricted Not Check?

PSS does not verify image signatures, SBOMs, CVE state, ServiceAccount RBAC, NetworkPolicy/CNI, resource budgets, logging redaction, or data classification. These controls require separate policies/tests.

### 6.2. Do Not Add Capabilities If the App Does Not Need Them

The application in this lab listens on port 8080, so it does not need `NET_BIND_SERVICE`. Do not add a capability simply because it appears in a sample manifest.

### 6.3. UID in the Image Must Be Compatible

If a Pod sets `runAsNonRoot: true` but the image metadata lacks a user or the entrypoint requires root, the container may be rejected by the runtime or the app may crash. Prefer building images with an explicit numeric UID and test filesystem permissions before deployment.

## 7. Applying PSA Labels to the Lab Namespace

### 7.1. Check Namespace Existence and Owner

`baseline-lab` is a hypothetical name. Create/edit the namespace only if it is a new sandbox provisioned for the learner; do not add labels to shared or production namespaces.

### 7.2. Illustrative Manifest

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: baseline-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.32
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.32
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.32
```

`v1.32` is an example. Choose a version appropriate for the cluster and upgrade process. Enforce/warn/audit version pinning helps control semantic changes; periodically upgrade the version after testing.

### 7.3. Verification Commands

```bash
kubectl get namespace baseline-lab --show-labels
kubectl get namespace baseline-lab \
  -o jsonpath='{.metadata.labels.pod-security\.kubernetes\.io/enforce}{"\t"}{.metadata.labels.pod-security\.kubernetes\.io/enforce-version}{"\n"}'
```

### 7.4. Meaning of the Three Modes

- `enforce`: API requests creating/updating a Pod that violates the profile are rejected.
- `warn`: the client receives a warning; warnings do not block the request.
- `audit`: violations are added to the audit context if audit logging is configured; this does not automatically guarantee logs are forwarded and retained in a SIEM.
- Version pin: locks PSS semantics during Kubernetes upgrade cycles, though versions should be reviewed for upgrades after compatibility testing.

### 7.5. Do Not Confuse a Label with Enforcement Proof

A namespace having a Restricted label only proves the configuration is declared; a violating test Pod fixture must be submitted in the sandbox to confirm admission actually returns DENY. There is no need to run an actual privileged container; server-side dry-run is sufficient to test admission.

## 8. Preparing a Non-Root Application Image

### 8.1. Image Requirements

- From an approved registry/repository.
- Pin the base image and production output by digest.
- Built by protected CI; do not fetch arbitrary scripts from the Internet at startup.
- Has an SBOM, vulnerability scan, signature, and provenance bound to the exact output digest per policy.
- Numeric non-root user, e.g., UID/GID 10001.
- No unnecessary shell/debug utilities where attack surface can be reduced.
- No credentials/private keys in image layers.
- The application only needs the listed writable paths.

### 8.2. Illustrative Dockerfile

```dockerfile
# Example structure; replace placeholders with approved base digests.
FROM registry.example.invalid/build/runtime-builder@sha256:<approved-builder> AS build
WORKDIR /src
COPY . .
RUN ./build.sh --output /out/orders-api

FROM registry.example.invalid/runtime/minimal@sha256:<approved-runtime>
COPY --from=build --chown=10001:10001 /out/orders-api /app/orders-api
USER 10001:10001
WORKDIR /
ENTRYPOINT ["/app/orders-api"]
```

This is a skeleton, not an immediately runnable Dockerfile: the build command, binary path, CA certificates, and base image must fit the application. Do not copy source credentials or secret files into the build stage or final image.

### 8.3. Build Args and Secret Mounts

Do not pass passwords/private keys via `ARG`/`ENV` or shell `echo`. Use the builder's secret mechanism with appropriate scope/lifetime, ensuring secrets are not copied to the final stage or printed to logs. After building, run a secret scan on the repository/layers/artifacts per policy.

### 8.4. Verifying the UID in the Image

In the pipeline or sandbox image scan, check user metadata and smoke-test with the actual UID. Do not infer purely from `USER` in the Dockerfile if an entrypoint wrapper or script later invokes `sudo`/setuid unexpectedly.

## 9. Pod securityContext: Reducing Privileges at Pod and Container Levels

### 9.1. Pod Level

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  seccompProfile:
    type: RuntimeDefault
```

### 9.2. Container Level

```yaml
securityContext:
  privileged: false
  allowPrivilegeEscalation: false
  capabilities:
    drop:
      - ALL
  readOnlyRootFilesystem: true
```

### 9.3. Why Are Both Needed?

Pod-level `securityContext` provides defaults for containers where fields are supported; container-level settings can override certain attributes. Therefore, inspect the effective PodSpec of each container, including init/sidecar containers, not just the top-level block.

### 9.4. Writable Paths

If the app needs `/tmp`, mount an `emptyDir` with `sizeLimit`. If it needs to store uploaded data, mount a PVC or object storage path according to the data policy. Do not leave rootfs writable just to bypass permission errors.

### 9.5. ServiceAccount Token

The app in this lab does not call the Kubernetes API, so set `automountServiceAccountToken: false`. If an app needs the API, create a dedicated ServiceAccount with least-privilege RBAC and run negative permission tests (e.g., unable to list Secrets).

## 10. Sample Restricted-Compliant Deployment and Service

Manifest illustrating the Pod template. Replace registry placeholders, digest, namespace, labels, probes, and resources with actual lab parameters.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: baseline-lab
  labels:
    app: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: orders-api
        app.kubernetes.io/name: orders-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        fsGroupChangePolicy: OnRootMismatch
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.invalid/orders/api@sha256:<approved-image-digest>
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
            readOnlyRootFilesystem: true
          volumeMounts:
            - name: tmp
              mountPath: /tmp
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 3
            failureThreshold: 20
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 15
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 64Mi
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: baseline-lab
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
  type: ClusterIP
```

### 10.1. Conditions for the Manifest to Work

- The app actually listens on `0.0.0.0:8080` in the Pod network namespace; if it binds only to localhost, the Service cannot reach it.
- Probe paths exist and return appropriate statuses.
- The app does not need to write to rootfs outside `/tmp`.
- Image UID 10001 has read permission on binaries/certs and write permission on the right scratch directory.
- The digest points to an approved image with the right architecture; placeholders cannot be pulled.
- Resource requests/limits fit workload sizing and namespace quotas.

### 10.2. Why Doesn't a Service Open Ingress Automatically?

A ClusterIP Service creates an internal access abstraction; it does not guarantee NetworkPolicy allow/deny. NetworkPolicy selectors and CNI enforcement govern IP/port flows; Service routing and NetworkPolicy must be tested together.

### 10.3. Do Not Add NET_BIND_SERVICE

The application uses port 8080, so it does not need this capability. If an app is designed to bind a low port, consider switching to a high internal port or adding a narrow capability only when policy allows and tests verify it.

### 10.4. Write Permissions on emptyDir and fsGroup

The Pod template sets `fsGroup: 10001` so the process group can write to supported volumes, including `emptyDir` per Kubernetes volume ownership behavior. `fsGroupChangePolicy: OnRootMismatch` can avoid unnecessary recursive ownership changes when the volume already has the right group; behavior also depends on the volume type/CSI driver and whether the driver handles `fsGroup` itself. Verify UID/GID and mount permissions in an actual sandbox. Do not use `chmod -R 777` to fix permission errors.



## 11. Resources, Probes, and Lifecycle Are Also Part of the Baseline

- **Requests:** used by the scheduler for placement/capacity planning.
- **Limits:** constrain resources per CPU/memory semantics; hitting the memory limit can trigger an OOM kill.
- **Startup probe:** gives slow-starting applications time to initialize before liveness checks begin.
- **Readiness probe:** determines whether the Pod receives traffic through a Service.
- **Liveness probe:** determines whether kubelet restarts the container when health checks fail.
- **RollingUpdate:** requires sufficient capacity and readiness checks to avoid downtime.
- **Termination:** the app should handle SIGTERM/graceful shutdown and drain connections.

Do not configure liveness probes to continuously check external dependencies if a database outage would cause all Pods to restart simultaneously. Health endpoints must have sound semantics and must not publicly expose stack traces, secrets, or internal diagnostics.

## 12. Namespace Selector and Pod Selector: Understand Correctly Before Writing NetworkPolicy

NetworkPolicies typically select Pods in the same namespace using `podSelector` and can combine `namespaceSelector` to select source/destination namespaces.

- `from: - namespaceSelector: ... podSelector: ...` inside the **same peer object** is typically AND: the Pod must belong to the matching namespace and carry the labels.
- Two separate peer objects in the `from` list are typically OR.
- `podSelector: {}` in a policy selects all Pods in the policy's namespace.
- `namespaceSelector: {}` selects all namespaces; this easily creates overly broad rules.

### 12.1. Namespace Labels Must Be Platform-Managed

For example, the gateway namespace has label `security.example.invalid/role: edge` and the database namespace has `security.example.invalid/role: data`. If a tenant can set trusted labels themselves, the selector ceases to be a trust boundary. Protect permissions to edit Namespace labels/RBAC.

### 12.2. Choose Stable Labels

Use platform-managed labels with a governed lifecycle. Avoid overly broad selectors based on user-recreatable namespace names, or selectors based on easily spoofed labels.

### 12.3. Policies Are Additive

NetworkPolicies selecting the same Pod have additive semantics for allowing traffic. One allow policy does not override other allow rules. During audits, inventory **all** policies selecting a Pod and examine the union of allowed flows.

## 13. Default-Deny Ingress and Egress

This is the first isolation layer. For selected Pods, no ingress/egress is permitted until a matching allow policy exists, assuming the CNI supports and enforces it properly.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-default-deny
  namespace: baseline-lab
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
    - Egress
```

### 13.1. Meaning

- Selects only Pods with label `app=orders-api` in namespace `baseline-lab`.
- Contains no ingress rules or egress rules.
- When enforced by the CNI, traffic to/from the selected Pods is isolated for those policy types.
- DNS, gateway, and database are also blocked until corresponding allow policies exist.

### 13.2. Why Create Default-Deny First?

If allow rules are added first, the app might retain unintended connectivity while configuration is incomplete. However, applying default-deny to a running app can cause immediate disruption; deploy in a sandbox or follow a rollout/change plan. For production, map dependencies/allow rules, test in staging, and define rollback before enforcing.

### 13.3. Do Not Use Overly Broad Selectors

`podSelector: {}` in a namespace selects all Pods; this can be a valid namespace-wide default-deny pattern, but only after namespace boundaries and workload dependencies have been evaluated. This lab narrows the selector to `orders-api` to avoid accidentally blocking gateway/database Pods if placed differently.

### 13.4. Default-Deny Is Not a Cluster-Wide Ingress Firewall

A policy only selects Pods in its own namespace. It does not automatically isolate node processes, `hostNetwork` traffic, or traffic outside CNI enforcement scope. Confirm behavior with your specific CNI.

## 14. Allowing DNS Egress

After enabling default-deny egress, the application generally cannot resolve Service DNS unless the DNS path is opened. CoreDNS typically runs in `kube-system` with labels such as `k8s-app=kube-dns`, though labels/ports may vary across clusters; NodeLocal DNSCache may route traffic to a node-local address.

### 14.1. Example Allowing DNS UDP/TCP 53

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-allow-dns
  namespace: baseline-lab
spec:
  podSelector:
    matchLabels:
      app: orders-api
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

### 14.2. Placeholder Labels Must Be Verified

Before applying, check actual DNS Pod/namespace labels using read-only commands. If the cluster uses NodeLocal DNSCache, a custom DNS namespace, a service mesh DNS proxy, or CNI-specific DNS handling, the sample rule may be insufficient or incorrect.

### 14.3. DNS TCP Should Also Be Considered

DNS primarily uses UDP but can fall back/truncate/retry over TCP. If only UDP is opened, some large responses may fail. Test both protocols when the architecture supports them.

### 14.4. DNS Egress Does Not Mean Internet Egress

The rule above only permits traffic to DNS Pods/port 53 matching the selector. It does not let the app reach arbitrary domains/addresses outside the cluster. Successful DNS resolution does not mean a TCP connection to a partner API is allowed.

## 15. Allowing Ingress from the Gateway

For example, gateway Pods in namespace `edge-lab` have namespace label `security.example.invalid/role=edge` and Pod label `app=gateway`. Replace with labels verified in the actual lab.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-allow-gateway
  namespace: baseline-lab
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              security.example.invalid/role: edge
          podSelector:
            matchLabels:
              app: gateway
      ports:
        - protocol: TCP
          port: 8080
```

### 15.1. Selectors Inside the Same Peer Object

Putting `namespaceSelector` and `podSelector` together in one peer object specifies Pods carrying label `app=gateway` inside a namespace with role `edge`. Separating them into two peer entries would allow all Pods in the edge namespace **or** all Pods with label `gateway` in any namespace — broader than intended.

### 15.2. Ingress Source Does Not Authenticate the Application

NetworkPolicy filters network identity by selectors/IP/ports. It does not replace authentication/authorization, mTLS, or gateway route policies. If an attacker can create a Pod labeled `gateway` in a trusted namespace, RBAC/namespace controls are needed to protect trust labels. If gateway Pods are also egress-isolated, the gateway namespace needs an egress rule permitting traffic to `orders-api` TCP 8080; an ingress allow on `orders-api` does not open egress on the gateway.

### 15.3. Health Probes and Node-Origin Traffic

Kubelet/node-origin probes and CNI implementations have platform-specific behavior that must be verified; do not assume all probe paths are either blocked or bypassed by policy. If readiness probes fail after applying NetworkPolicy, consult kubelet/CNI documentation and test empirically in a sandbox before opening broad allow rules.

## 16. Allowing Egress to the Database

Assume database Pods in namespace `data-lab` have namespace label `security.example.invalid/role=data`, Pod label `app=orders-db`, and listen on TCP 5432.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-allow-db
  namespace: baseline-lab
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              security.example.invalid/role: data
          podSelector:
            matchLabels:
              app: orders-db
      ports:
        - protocol: TCP
          port: 5432
```

### 16.1. Policy Applies to the Source Pod

The policy resides in namespace `baseline-lab` and selects `orders-api` Pods, so it permits egress from the app to the DB. If the database also has ingress isolation, the database namespace needs an ingress policy allowing the source app by namespace/pod selectors.

### 16.2. Both Sides Must Align

If DB ingress is default-deny, allowing egress from the app alone is insufficient. An ingress allow in the DB namespace is also required. NetworkPolicy is not a unilateral stateful rule that bypasses peer policy: the destination Pod may also be ingress-isolated.

### 16.3. Do Not Open the Entire Data Namespace

Select only the target DB app and defined port. Do not use `namespaceSelector` `role=data` without `podSelector` if multiple sensitive services live in that namespace.

## 17. External Egress: Standard NetworkPolicy Does Not Filter FQDNs

The core Kubernetes NetworkPolicy API has no native field to allow `api.partner.example` by domain name. It can select Pods/namespaces/IPBlocks/ports. Domains may resolve to changing IPs; allowlisting a static IP is error-prone or overly broad.

Options requiring platform/security review:

- **Egress gateway/proxy:** the app connects only to an internal gateway; the gateway enforces FQDN/TLS/auth and auditing.
- **CNI extension:** use a specific CNI's FQDN policy feature if available; test version, DNS cache/TTL, IPv4/IPv6, and failure modes.
- **Service mesh egress gateway:** if a mesh is deployed and its policies/identities are governed.
- **Static IP allowlist:** only when endpoint IP ranges are published as stable by the vendor and have an update lifecycle.

Do not add `ipBlock: 0.0.0.0/0` or allow-all egress just to fix a partner connection error. If external egress is required, create an explicit rule with owner, destination scope, port, DNS behavior, and evidence.

## 18. Database Ingress Policy: Protecting the Destination Side as Well

If the database in `data-lab` is ingress-isolated, a policy accepting traffic only from `orders-api` can be used:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-db-allow-orders-api
  namespace: data-lab
spec:
  podSelector:
    matchLabels:
      app: orders-db
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: baseline-lab
          podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 5432
```

### 18.1. Does the DB Need a Separate Egress Policy?

If the DB has default-deny egress, replication, backup, DNS, or metrics traffic may require separate allow rules. Do not copy full default-deny without mapping dependencies first. The main lab configures DB ingress; expanding DB egress is an advanced exercise.

### 18.2. Network Paths May Differ from Pod-to-Pod

A service mesh, node routing, external database endpoint, cloud security groups, or NAT can cause source identity/IP to differ from assumptions. Test the actual traffic path and read CNI/managed Kubernetes documentation. Do not hardcode source CIDRs from another cluster.

## 19. Applying in Order and Checking API Admission

In a new sandbox, practice order:

1. Confirm context/namespace ownership.
2. Create the namespace with PSA Restricted labels if authorized.
3. Server-side dry-run Deployment/Service.
4. Create the default-deny policy for `orders-api`.
5. Create DNS allow.
6. Create gateway ingress allow.
7. Create database egress allow.
8. Create DB ingress allow if the DB is also isolated.
9. Deploy the Deployment and inspect Pod state.
10. Run positive/negative connectivity tests.
11. Collect image identity, effective `securityContext`, policy version, and CNI evidence.

If the application is already running, do not enable default-deny before preparing the DNS/DB/gateway allowlist and rollback plan, as it may disrupt traffic.

### 19.1. Check Permissions and Namespaces First

```bash
kubectl config current-context
kubectl get namespace baseline-lab edge-lab data-lab
kubectl auth can-i create networkpolicies -n baseline-lab
kubectl auth can-i create deployments -n baseline-lab
```

Do not use namespace creation or apply commands in production per these examples; create a new namespace only if authorized in the sandbox.

### 19.2. Server-Side Dry-Run

```bash
kubectl apply --dry-run=server -f namespace-baseline.yaml
kubectl apply --dry-run=server -f orders-api.yaml
kubectl apply --dry-run=server -f orders-network-policies.yaml
```

Dry-run requires proper API authorization and admission behavior. Note that server-side dry-run of a Namespace does not persist the object; if the lab namespace does not yet exist, create/provision it via an approved sandbox step before dry-running namespaced resources. Dry-run is not runtime verification.

### 19.3. Testing PSA Denial with a Fixture

Use an insecure PodSpec fixture (e.g., `privileged` or `hostPath`) with server-side dry-run in the Restricted-enforced lab namespace. Expect the API to return an admission error. **Do not create a real Pod** and do not weaken the policy to let the fixture pass.

### 19.4. Record Policy Identity

Record Kubernetes version, namespace labels, policy manifest revision, CNI name/version, cluster context, UTC timestamp, and test fixture hash. If CNI details are missing, NetworkPolicy enforcement status is UNKNOWN until verified.

## 20. CNI Is Required for NetworkPolicy to Take Effect

The Kubernetes API allows storing NetworkPolicy objects, but **enforcement depends on the CNI/network plugin**. If the CNI does not support NetworkPolicy or is misconfigured, the object may exist while traffic is not filtered as expected.

### 20.1. Questions to Ask the Platform Owner

- Which CNI is in use and what version?
- Does that version support standard ingress/egress NetworkPolicies?
- Does it support combined `namespaceSelector`/`podSelector` and named ports?
- How do NodeLocal DNSCache, `hostNetwork`, service mesh, kube-proxy replacement, or egress gateways alter traffic paths?
- Are other policies selecting the same Pods?
- What logging/flow visibility or connectivity test harness is available?
- Do CNI upgrades change semantics, policy propagation delay, or failover behavior?

### 20.2. Unsupported CNI Must Not Be Recorded as PASS

If the cluster only accepts the object without enforcing it, the control status is `NOT_SUPPORTED` or `UNKNOWN`. Do not use YAML existence as proof of enforcement. Escalate to adopt an appropriate CNI, cloud firewall/egress gateway, or another platform-approved control plane.

### 20.3. Policy Propagation and Eventual Behavior

Some implementations update rules via an agent/dataplane; delays can occur on apply, node join, or agent restart. Tests run immediately after apply should check propagation/convergence and repeat across node cohorts, not just one Pod on one node.

### 20.4. HostNetwork and Node Traffic

Pods using `hostNetwork` have different or implementation-dependent NetworkPolicy behavior. PSS Restricted also restricts `hostNetwork`. Do not rely on NetworkPolicy to protect host processes; node firewalls, host security controls, and CNI documentation are separate layers.

## 21. Connectivity Testing: Verifying Positive and Negative Paths

### 21.1. Expected Traffic Matrix

| Source | Destination | Expected |
|---|---|---|
| Gateway Pod in edge-lab | orders-api TCP 8080 | ALLOW |
| orders-api | CoreDNS UDP/TCP 53 | ALLOW |
| orders-api | orders-db TCP 5432 | ALLOW |
| Non-gateway Pod | orders-api TCP 8080 | DENY |
| Other Pod in cluster | orders-db TCP 5432 | DENY if DB ingress policy allows only app |
| orders-api | arbitrary external IP/domain | DENY in basic lab |
| orders-api | unrelated Pod/port | DENY |

### 21.2. Use an Approved Testing Image

If the cluster has a scanned/signed network diagnostic image permitted in the sandbox, use a pinned digest to run the test Pod under PSS Restricted. Do not pull arbitrary debug images from the Internet or create privileged Pods.

### 21.3. Example Testing from the Application Pod

If the app image has a suitable health endpoint/client, use read-only commands or synthetic requests approved by the app owner. Avoid installing packages/tools into a running production container just to test.

```bash
# Example only in sandbox namespace and if the binary already exists in the image.
kubectl -n baseline-lab exec deploy/orders-api -- \
  /app/orders-api --check-dependency dns

kubectl -n baseline-lab exec deploy/orders-api -- \
  /app/orders-api --check-dependency database
```

The arguments above are illustrative, not default Kubernetes flags. If the app does not support them, use an approved diagnostic Pod and clearly record source identity.

### 21.4. Negative Testing Is Not Exploitation

To test DENY, use a test Pod outside the gateway selector and attempt to connect to the service port in the lab. Expect timeout/refused depending on CNI/routing; correlate with CNI flow evidence or controlled test results rather than relying solely on a single client error.

### 21.5. Testing DNS Separately

Test resolving internal service names over UDP and, if needed, TCP DNS. If DNS fails, distinguish egress policy, CoreDNS readiness, NodeLocal DNS path, resolver config, and cluster DNS health.

### 21.6. Do Not Attempt Broad Port Scanning

Test only destinations/ports defined in the lab plan. Do not scan the entire cluster, node subnets, or external networks looking for bypass paths.

## 22. Checking Pod Status, Effective securityContext, and imageID

### 22.1. Read-Only Inventory

```bash
kubectl -n baseline-lab get deploy,rs,pods,svc,networkpolicy -o wide
kubectl -n baseline-lab describe deployment orders-api
kubectl -n baseline-lab get pods -l app=orders-api -o wide
```

### 22.2. Pod Identity and imageID

```bash
kubectl -n baseline-lab get pods -l app=orders-api \
  -o jsonpath='{range .items[*]}{.metadata.uid}{"\t"}{.spec.nodeName}{"\t"}{.status.phase}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'
```

This is a summary output; when multiple containers exist, join by container name and inspect `initContainerStatuses` and sidecars separately. The Pod template digest may be an OCI index while runtime `imageID` reflects the platform child manifest/CRI format. Resolve the mapping via registry metadata.

### 22.3. Inspecting Effective securityContext

Read the actual Pod object after admission mutation/defaulting, not just Deployment source YAML. Inspect each container:

- `runAsNonRoot`/`runAsUser`/`runAsGroup`.
- `allowPrivilegeEscalation`/`privileged`.
- Capabilities add/drop.
- `seccompProfile` and AppArmor if org policy applies.
- Volume mounts, `hostPath`/host namespaces.
- `automountServiceAccountToken` and ServiceAccount identity.
- Resources, probes, writable volumes.
- Injected init/sidecar containers.

### 22.4. Verifying Image Trust

Link `imageID`/digest to scanner report, SBOM subject, signer identity, and provenance. If `imageID` is empty because the Pod has not started or is in `ImagePullBackOff`, the status is `NOT VERIFIED`, not PASS.

## 23. Checking NetworkPolicy Objects and Selector Coverage

### 23.1. Listing Policies

```bash
kubectl -n baseline-lab get networkpolicy
kubectl -n baseline-lab describe networkpolicy orders-api-default-deny
kubectl -n baseline-lab describe networkpolicy orders-api-allow-dns
kubectl -n baseline-lab describe networkpolicy orders-api-allow-gateway
kubectl -n baseline-lab describe networkpolicy orders-api-allow-db
```

### 23.2. Verify Selectors Match the Intended Pods

- Deployment labels must match the policy's `podSelector`.
- Gateway namespace labels and Pod labels must match the peer.
- Database namespace/Pod labels must match egress and ingress rules.
- Check label ownership: who can modify Namespace/Pod labels?
- Check whether other policies add extra allowed traffic.

### 23.3. Service Selectors and NetworkPolicy Selectors Are Distinct

A Service selector determines endpoint Pods; a NetworkPolicy selector determines which Pods are governed by the policy. If the two selectors diverge, requests may not reach endpoints or the policy may not cover the right Pod. Verify both.

### 23.4. Named Ports

NetworkPolicy ports can use port numbers or named ports per API semantics. In the examples, TCP 8080 and 5432 are used to avoid ambiguity; if using named ports, verify container port names/numbers and CNI support.

## 24. CI Policy Gate: Checking Manifests Before Deployment

An integrated pipeline can split into steps:

1. YAML/schema validation.
2. Render Helm/Kustomize overlays for the target environment.
3. PSS Restricted compatibility tests for the Pod template.
4. Organization-specific `securityContext` tests.
5. Image digest/registry/signature/provenance/SBOM checks.
6. Vulnerability scan and policy triage.
7. NetworkPolicy selector/ports/expected flow tests.
8. Positive/negative test fixtures.
9. Server-side dry-run on a staging cluster.
10. Release approval and canary rollout.

### 24.1. Example Intent-Level Control Rules

```yaml
# PSEUDOCODE, not a Kyverno/Gatekeeper schema.
required_controls:
  linux_application:
    run_as_non_root: true
    allow_privilege_escalation: false
    drop_capabilities_all: true
    seccomp: RuntimeDefault
    privileged: false
    host_path: false
    service_account_token: false
  image:
    require_digest: true
    require_approved_registry: true
    require_sbom_subject_match: true
    require_signature_and_provenance: true
  network:
    require_default_deny: true
    require_dns_allow: true
    require_declared_app_dependencies: true
    require_positive_and_negative_tests: true
```

### 24.2. Positive and Negative Fixtures

- Restricted-compliant app Pod + approved image digest → expected PASS.
- Privileged Pod or `hostPath` → expected DENY.
- Image with only a mutable tag in a production release → expected FAIL per org policy.
- NetworkPolicy without default-deny → expected FAIL per profile.
- Egress allow-all → expected DENY/review.
- Missing DNS allow when egress is isolated → manifest may pass API checks but functional integration test FAILS.
- Missing CNI support → policy enforcement UNKNOWN/NOT SUPPORTED, not PASS.
- Scanner ERROR or SBOM subject mismatch → HOLD/FAIL; do not treat empty findings as clean.

### 24.3. Separating PSA Tests and NetworkPolicy Tests

PSA checks Pod admission. NetworkPolicy is an API resource whose enforcement behavior is implemented by the CNI; server-side dry-run does not prove traffic is blocked. CI needs policy syntax/selector tests plus a network integration test in staging.

### 24.4. Checking Rendered/Admitted State

Mutating webhooks or sidecar injectors can add containers, volumes, and capabilities after render. CI source linting must be supplemented with admission integration/effective PodSpec checks and runtime inventory.

## 25. Supply-Chain Evidence Must Bind to the Exact Image Digest

- Source commit/reviewed PR.
- Builder identity and provenance.
- Base image digest and dependency lockfile.
- Output OCI digest/index and platform child digests.
- SBOM (SPDX/CycloneDX) with subject digest.
- Scanner version/database timestamp and findings triage.
- Signature verification and trusted signer identity.
- Registry promotion record.
- Deployment GitOps revision.
- Runtime Pod UID/Node/container `imageID` mapping.

### 25.1. Why Is an Image Tag Not Enough?

Tags can be mutable. Scanning `orders-api:stable` and deploying that tag after the registry tag is moved to another digest creates a TOCTOU gap. Pin digests and verify exact artifacts across CI/admission/runtime.

### 25.2. Re-Scanning Over Time

An image deployed yesterday may have new CVEs disclosed today. Re-scan deployed digests, link findings to workload owners, set SLAs/exceptions, and track patch rollouts.

### 25.3. Do Not Confuse a Signature with Content Security

Signatures/provenance help verify origin/integrity/build chain; they do not prove an image has no vulnerabilities or that runtime network policies are enforced.

## 26. Case Study 1 — PSA Restricted Rejects a Pod Because the Image Runs as Root

**Scenario:** A Deployment fails admission with a Restricted violation message. The Dockerfile did not declare `USER`, so the process runs as root by default. A developer proposes changing the namespace label to Baseline or Privileged to unblock.

### 26.1. Analysis

- A root process is an image/app design issue, not a reason to downgrade the entire namespace policy.
- If the app needs to write cache data, a bounded `emptyDir` can be used.
- If file ownership is wrong, build the image with a tested UID/GID or volume permission strategy.
- Both init containers and injected sidecars must be checked.

### 26.2. Fixing at the Right Layer

1. Fix the Dockerfile/image `USER` to a numeric non-root UID.
2. Fix ownership only on the binary and necessary writable directories.
3. Keep `runAsNonRoot`, no privilege escalation, `drop: ALL`, and seccomp.
4. Rebuild the image, then scan/SBOM/sign the exact digest.
5. Run non-root and read-only filesystem smoke tests in CI.
6. Dry-run manifests and test Restricted admission.
7. Canary in sandbox/staging, verifying the actual UID and `imageID`.

### 26.3. Lesson Learned

A policy denial is a signal surfacing technical debt. Never resolve it by lowering the security baseline for all Pods.

## 27. Case Study 2 — Pod Ready but Both DNS and Database Are Unreachable

**Scenario:** The team applies default-deny egress to `orders-api`. The Deployment still shows two Pods Ready, but the API returns 500 when querying the DB. DNS lookups fail.

### 27.1. Possible Causes

- UDP/TCP 53 to CoreDNS was not allowed.
- The cluster uses NodeLocal DNSCache, so the selector to CoreDNS misses the traffic path.
- Database egress allow has incorrect namespace/Pod selectors.
- The DB namespace has ingress default-deny without allowing `orders-api`.
- The CNI does not support/enforce policies or policies have not propagated yet.
- The app calls an external dependency while the profile lacks an egress gateway.

### 27.2. Investigation

1. Inspect namespace labels, DNS Pod labels, and Pod selectors using read-only commands.
2. Inspect all NetworkPolicies selecting source and destination Pods.
3. Confirm CNI/version and NetworkPolicy support with the platform owner.
4. Test DNS/DB connectivity from an approved sandbox diagnostic Pod.
5. Inspect Service endpoints/ports and sanitized app logs.
6. Add the allow rule for the exact dependency/port, then retest positive/negative flows.
7. Do not add allow-all egress as a workaround.

### 27.3. Lesson Learned

Readiness may only reflect that the process started; it does not guarantee downstream dependencies are reachable. Health semantics and network tests must be designed accurately.

## 28. Case Study 3 — Gateway Selector Spoofed Because a Tenant Can Edit Labels

**Scenario:** A NetworkPolicy allows ingress only from namespaces labeled `role=edge` and Pods labeled `app=gateway`. A tenant has permission to patch Namespace labels, assigns `role=edge` to their own namespace, and their Pod gains access to `orders-api`.

### 28.1. Root Cause

NetworkPolicy selectors rely on metadata; if an untrusted actor can assign trusted metadata to themselves, the boundary breaks. Policy YAML remains valid, but the source of trust is unprotected.

### 28.2. Remediation

- Namespace role labels are managed solely by platform identities.
- RBAC/authorization tests block tenants from modifying protected labels.
- Admission policies validate label ownership/classification.
- Gateway namespaces are separated from tenant namespaces.
- Use mTLS/workload identity and app authorization for sensitive data.
- Audit label changes and alert when trust labels are modified.
- Negative test: a tenant attempting to assign `role=edge` must receive DENY.

### 28.3. Lesson Learned

A selector is only as trustworthy as the permissions governing its labels.

## 29. Case Study 4 — Default-Deny NetworkPolicy Exists but Traffic Still Leaves the Cluster

**Scenario:** The NetworkPolicy object exists and selects `orders-api` accurately. However, a test Pod can still reach an external endpoint.

### 29.1. Possibilities to Check

- The CNI does not support or enforce NetworkPolicy.
- Another policy selects the same Pods and permits broad egress; policies are additive.
- The Pod uses `hostNetwork` or a traffic path outside expected policy enforcement.
- Traffic goes through an egress gateway/proxy or node-level path.
- The test did not actually execute from the selected Pod.
- Policy selectors do not match the runtime Pod labels.
- CNI-specific/managed service networking behavior differs from assumptions.

### 29.2. Remediation

1. Identify Pod UID/labels/node and policy selectors.
2. Inventory all policies applying to the Pod.
3. Check CNI agent health/version and platform documentation.
4. Test from a selected lab Pod and an unselected Pod for comparison.
5. Collect CNI flow/policy logs if available.
6. Fix the policy or CNI configuration through the platform owner.
7. If unenforceable, record `UNKNOWN`/`NOT SUPPORTED` and use an approved alternative control.

### 29.3. Lesson Learned

The existence of an API object does not prove dataplane enforcement. Connectivity evidence is a mandatory acceptance criterion.

## 30. Case Study 5 — App Is Compliant but an Injected Sidecar Was Not Checked

**Scenario:** CI scans on the `orders-api` image and Restricted manifest both PASS. After admission mutation, the Pod also contains a mesh proxy sidecar and an init container. The proxy image contains a newly disclosed CVE; policy inventory only counted the app image.

### 30.1. Investigation and Fix

- Read the effective admitted PodSpec and list all containers/init containers.
- Map every image reference and actual `imageID` to registry artifacts/SBOMs/scanners.
- Identify the owner of the sidecar injector and its release version.
- Patch the proxy image, verify signer/provenance, and test mTLS/cert rotation and network flows.
- Check all new Pods and CronJob templates using the same injection.
- Update CI/admission/runtime inventories to account for all containers.

### 30.2. Lesson Learned

Pod-level PSS compliance and per-image supply-chain compliance are two separate types of evidence. A sidecar can fail the workload's image baseline even when the app image itself is clean.

## 31. Lab A — Restricted Namespace: Testing Positive and Negative Admission

> **Objective:** Confirm the sandbox namespace enforces PSS Restricted. Use only server-side dry-run with fixtures; do not create real privileged Pods.

### 31.1. Preparation

- A new or platform-owner-dedicated `baseline-lab` namespace.
- Confirmed Kubernetes version and PSA support.
- Permission to read the namespace and submit dry-run requests.
- Namespace manifest from Section 7 and a compliant app Pod fixture.

### 31.2. Positive Test

The `baseline-lab` namespace must exist and have PSA labels applied in the sandbox. Server-side dry-run of a new Namespace only validates the request and does not create the namespace for subsequent Pod/Deployment dry-runs to reference.

Use the Deployment/PodSpec from Section 10 with a real approved digest in the lab environment. Run:

```bash
kubectl config current-context
kubectl apply --dry-run=server -f namespace-baseline.yaml
kubectl apply --dry-run=server -f orders-api.yaml
```

Expectation: the API request is accepted if schema, PSA, and other admission policies pass. If the namespace already exists, follow the platform-approved update workflow.

### 31.3. Negative Test

Create a PodSpec fixture file with `privileged: true` or `hostPath`. Run server-side dry-run in the Restricted-enforced namespace; expect admission denial. Do not apply a real Pod.

### 31.4. Evidence

- Cluster context/Kubernetes version.
- Namespace PSA labels and version pin.
- Fixture hash and sanitized dry-run outputs.
- Policy/admission denial reason.
- Positive/negative results and UTC timestamp.

### 31.5. PASS/FAIL

**PASS:** positive fixture accepted, negative fixture denied by PSA with the expected reason.  
**FAIL:** negative fixture accepted in a namespace supposed to enforce Restricted; inspect PSA labels/admission config.  
**SETUP_FAIL:** missing permissions/namespace/API backend; do not record PASS.

## 32. Lab B — Building Default-Deny NetworkPolicy and Inspecting Selector Scope

> **Objective:** Verify the policy selects only `orders-api` in `baseline-lab`, without affecting gateway/database namespaces.

### 32.1. Tasks

1. Read the policy in Section 13.
2. Explain which Pods are selected by `app=orders-api`.
3. If `matchLabels` is removed leaving an empty `podSelector`, how does the scope change?
4. Verify `policyTypes` includes both `Ingress` and `Egress`.
5. List which flows are blocked as soon as the policy starts enforcing.
6. Check whether any other policies also select `orders-api`.
7. Write expected results for DNS/gateway/DB/external API.
8. Define rollback/cleanup in the sandbox namespace.

### 32.2. Verification Commands

```bash
kubectl -n baseline-lab get networkpolicy
kubectl -n baseline-lab describe networkpolicy orders-api-default-deny
kubectl -n baseline-lab get pods -l app=orders-api --show-labels
```

### 32.3. Answer

The policy selects only `app=orders-api` Pods in namespace `baseline-lab`; ingress/egress traffic of selected Pods is isolated by the CNI. Other Pods are not selected by this policy. Other allow policies can add permissions.

### 32.4. PASS

Selector scope, `policyTypes`, expected traffic matrix, and other policies inventory are documented. Do not record PASS if the CNI has not been verified.

## 33. Lab C — Opening DNS and Checking the Resolver Path

> **Objective:** Prove DNS works over the allowed path without opening Internet egress.

### 33.1. Preparation

Platform owner confirms DNS architecture: CoreDNS service/Pods or NodeLocal DNSCache, namespace, labels, UDP/TCP ports. Do not infer from the `k8s-app=kube-dns` example if the cluster does not use those labels.

### 33.2. Tasks

1. Read the DNS allow policy in Section 14.
2. Check `namespaceSelector` and `podSelector` within the same peer object.
3. Confirm the app needs DNS UDP/TCP 53.
4. Test resolving an internal Service name in the sandbox.
5. Test resolving an external domain if cluster DNS recursion is permitted; state clearly that the result does not prove external TCP is permitted.
6. Test that connections to an external IP/port are blocked by the egress policy.
7. If using NodeLocal DNS, design a policy fitting the implementation rather than opening all node IPs.
8. Record resolver configuration, CNI version, and evidence.

### 33.3. Answer

Allowing DNS to CoreDNS Pod selectors does not grant external egress. If NodeLocal DNSCache is used, packet paths may differ; platform-specific verification is required.

### 33.4. PASS/FAIL

**PASS:** Service DNS resolution succeeds, the rule permits only the approved DNS endpoint/port, and external connections remain blocked.  
**HOLD:** DNS path/labels/CNI not yet verified.

## 34. Lab D — Allowing Ingress from Gateway and Checking AND/OR Selectors

> **Objective:** Only gateway Pods in the trusted edge namespace can connect to `orders-api` TCP 8080.

### 34.1. Logic Fixture

```text
Trusted namespace label: security.example.invalid/role=edge
Trusted gateway Pod label: app=gateway

Expected:
  edge-lab + app=gateway -> ALLOW
  edge-lab + app=debugger -> DENY
  untrusted-lab + app=gateway -> DENY
  baseline-lab + app=orders-api -> not treated as gateway source
```

### 34.2. Tasks

1. Explain why `namespaceSelector` + `podSelector` inside one peer object means AND.
2. How does splitting them into two peer entries expand to OR?
3. Who has permission to modify the trusted namespace label?
4. Run positive/negative tests from authorized source Pods.
5. Verify TCP port 8080 is the actual container target port.
6. Test mTLS/application authorization separately from NetworkPolicy.
7. Check whether other ingress policies broaden traffic.

### 34.3. Answer

Only `app=gateway` Pods belonging to a `role=edge` namespace are selected as peers in the example. Protecting namespace labels and Pod labels is part of the trust boundary. NetworkPolicy does not replace app auth.

### 34.4. PASS

Trusted source connects successfully, both negative sources are blocked, and selectors plus label ownership have evidence.

## 35. Lab E — Allowing Egress to the Database and Verifying Both Sides

> **Objective:** The app reaches only the target database TCP 5432 without opening other Pods/ports in the data namespace.

### 35.1. Tasks

1. Read `orders-api-allow-db` in Section 16.
2. Verify DB namespace label `role=data` and Pod label `app=orders-db`.
3. Verify app egress TCP 5432.
4. If DB ingress is default-deny, verify `orders-db-allow-orders-api`.
5. Attempt a positive connection from `orders-api` to the database service.
6. Attempt a negative connection from an unallowed Pod.
7. Attempt app connection to another port on the database Pod; expect DENY.
8. Verify database Service `targetPort` and Pod listener.
9. Record data owner approval and port dependency.
10. Do not use real database credentials; use a synthetic account if authentication testing is needed.

### 35.2. Answer

Both source egress allow and destination ingress allow may be required. NetworkPolicy controls only the IP/port path; application/database DB auth, TLS, and RBAC remain necessary.

### 35.3. PASS

App-to-DB on the allowed port succeeds; other sources or ports are blocked; CNI enforcement is tested.

## 36. Lab F — Understanding FQDN Limitations and Designing an Egress Gateway

> **Objective:** Handle external dependencies without opening allow-all egress.

### 36.1. Scenario

Orders API needs to call `api.partner.example` over HTTPS. DNS may return multiple IPs and change over time. Standard NetworkPolicy supports only peer selectors/IPBlocks/ports and has no FQDN selector.

### 36.2. Exercises

1. Why can allowlisting an IP resolved today cause an outage or open the wrong destination tomorrow?
2. Design the app so it only has egress to an internal gateway.
3. How does the gateway enforce FQDN/TLS/auth, logging, and policy ownership?
4. If using a CNI FQDN extension, what TTL/cache/IPv4/IPv6/version behaviors must be tested?
5. Why does allow-all egress defeat least privilege?
6. Test proxy bypass/direct egress via a negative test in the sandbox.
7. Record exceptions/destination scope and monitoring.
8. Define behavior when the egress gateway is unavailable.

### 36.3. Answer

Prefer a platform-supported egress gateway/proxy or CNI extension with integration tests and explicit failure behavior. Do not claim vanilla NetworkPolicy checks FQDNs.

### 36.4. PASS

Enforced destination control exists, direct-egress negative tests are blocked, and monitoring/audit evidence is collected.

## 37. Lab G — Reconciling PodSpec, Runtime Identity, and Image Evidence

> **Objective:** Link admission decisions to the actual running container.

### 37.1. Read-Only Commands

```bash
kubectl -n baseline-lab get pods -l app=orders-api -o wide
kubectl -n baseline-lab describe pods -l app=orders-api
kubectl -n baseline-lab get pods -l app=orders-api \
  -o jsonpath='{range .items[*]}{.metadata.uid}{"\t"}{.spec.nodeName}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'
```

### 37.2. Tasks

- Reconcile Deployment desired image digest with runtime `imageID`.
- Resolve OCI index→child digest by Node architecture.
- Inspect each container, init container, and injected sidecar.
- Confirm Pod UID, namespace, node, phase, and Ready condition.
- Read effective `securityContext` and ServiceAccount token automount setting.
- Confirm scanner/SBOM/signature/provenance subjects match the exact artifact.
- If `imageID` is empty because the Pod is Pending/`ImagePullBackOff`, record `NOT VERIFIED`.
- Inspect sanitized events/logs; do not dump environment/Secrets.

### 37.3. Answer

Admission PASS does not guarantee the image was pulled/running; desired spec and actual runtime identity are distinct pieces of evidence. A Ready Pod whose `imageID` cannot be mapped to an approved digest is UNKNOWN.

### 37.4. PASS

All containers in scope have Pod UID, Node/architecture, desired/actual image identity, image trust evidence, and effective `securityContext`.

## 38. Lab H — Testing Positive/Negative NetworkPolicy End-to-End

> **Objective:** Prove the allowlist works and out-of-policy flows are blocked. Run only in a sandbox whose CNI supports NetworkPolicy.

### 38.1. Test Matrix

| ID | Source | Destination | Expected |
|---|---|---|---|
| NET-01 | edge-lab/gateway | baseline-lab/orders-api:8080 | ALLOW |
| NET-02 | baseline-lab/orders-api | kube-system/CoreDNS:53 UDP | ALLOW |
| NET-03 | baseline-lab/orders-api | kube-system/CoreDNS:53 TCP | ALLOW when DNS path supports |
| NET-04 | baseline-lab/orders-api | data-lab/orders-db:5432 | ALLOW |
| NET-05 | untrusted-lab/debugger | baseline-lab/orders-api:8080 | DENY |
| NET-06 | untrusted-lab/debugger | data-lab/orders-db:5432 | DENY if DB ingress isolated |
| NET-07 | baseline-lab/orders-api | unrelated Pod:arbitrary-port | DENY |
| NET-08 | baseline-lab/orders-api | arbitrary external IP:443 | DENY in basic lab profile |

### 38.2. How to Run

1. Use a test source Pod with an approved image digest, non-root execution, and resource limits.
2. Record the source Pod UID/namespace/labels/node before testing.
3. Test each flow in the table without scanning IP ranges or cluster subnets.
4. Collect results from the client, CNI flow logs/policy observability if available, and sanitized destination logs.
5. Re-run after policy propagation and across multiple node cohorts.
6. Check an unselected Pod to confirm the policy did not inadvertently apply to other workloads.
7. Save timestamp, CNI version, policy revision, and test IDs.

### 38.3. Interpreting Results

- Positive flow fails: policy may be too restrictive, selector/port wrong, service/endpoint broken, or app not listening.
- Negative flow succeeds: policy not enforced, wrong selector, another policy allows it, traffic path bypassed, or wrong test source.
- Both positive and negative fail: CNI/network/namespace/service infrastructure may be broken; do not conclude policy is secure.
- Results vary by node: check policy propagation, CNI agent health, and routing differences.

### 38.4. PASS

All positive flows work, negative flows are blocked, results are consistent across cohorts, and CNI evidence proves enforcement. Do not use a single timeout as the sole proof.

## 39. Lab I — Integrated Troubleshooting When a Pod Is Denied or Loses Connectivity

> **Objective:** Distinguish admission, image, runtime, DNS, Service, and CNI issues. Read/inspect only within lab namespaces.

### 39.1. Scenario 1: PSA Denial

Pod request is rejected due to privileged setting or incompatible `runAsNonRoot`.

**Task:** read the denial reason; identify the field; fix the Dockerfile/PodSpec or UID; keep Restricted enforced; re-run positive/negative dry-runs.

### 39.2. Scenario 2: Pod ImagePullBackOff

Placeholder digest/wrong registry credentials, or signer/admission policy denial.

**Task:** check Pod events, registry access, image digest/platform, pull identity, and signature verification. Do not switch to a mutable tag or unapproved public registry to bypass.

### 39.3. Scenario 3: Pod Ready but Service Times Out

**Task:** check app bind address/port, Service selector/endpoints, NetworkPolicy ingress allow, gateway namespace labels, and CNI enforcement.

### 39.4. Scenario 4: DNS Timeout

**Task:** check resolver config, DNS namespace/Pod labels, UDP/TCP 53, NodeLocal DNSCache, CNI policy logs, and CoreDNS health. Do not open all egress.

### 39.5. Scenario 5: DB Egress Timeout

**Task:** check app egress allow, DB ingress allow, namespace/Pod selectors, TCP 5432, Service `targetPort`, database listener, TLS/auth, and CNI routing. NetworkPolicy allow does not replace DB credentials.

### 39.6. Scenario 6: Policy YAML Exists but External Traffic Still Flows

**Task:** inventory all policies, selectors, `hostNetwork`/egress gateway paths, CNI support/version, and source Pod identity. Record `NOT SUPPORTED`/`UNKNOWN` if proof is lacking.

### 39.7. Scenario 7: Read-Only Root Filesystem Crashes the App

**Task:** identify the writable path from sanitized app logs; add a dedicated `emptyDir` with `sizeLimit`/PVC; do not make the entire rootfs writable unnecessarily.

### 39.8. Scenario 8: Sidecar Has a CVE

**Task:** read the effective PodSpec, scan the exact sidecar digest, identify the injector owner, and patch the image; do not inspect only the main app.

### 39.9. PASS

Each symptom is mapped to the right layer with read-only evidence and a narrow fix; no privileged settings, cluster-admin, secret dumps, or allow-all networking shortcuts were used.

## 40. Lab J — End-to-End Integrated Practice from Source to Runtime

> **Type:** capstone exercise in an authorized sandbox. If no sandbox cluster is available, perform the manifest/policy parts offline and mark runtime tests `NOT RUN`. Do not use production.

### 40.1. Context

The team needs to deploy `orders-api` receiving traffic from the gateway, calling the database and DNS. External egress is not required in the baseline profile. The cluster runs Linux nodes, PSA supports Restricted, and the CNI supports NetworkPolicy.

### 40.2. Ordered Tasks

1. Record context, Kubernetes version, CNI/version, and namespace ownership.
2. Classify workload, data sensitivity, ingress/egress dependencies, and owner.
3. Select an approved base/runtime image digest.
4. Build a non-root image; scan secrets/dependencies, generate SBOM, provenance, and signature.
5. Verify final image UID/GID, writable paths, CA bundle, and app listen port.
6. Create the lab namespace with PSA Restricted enforce/warn/audit and version pin.
7. Create sample Deployment/Service, `automountServiceAccountToken: false`, resource requests/limits, and probes.
8. Server-side dry-run manifests; negative dry-run of a privileged/`hostPath` fixture must DENY.
9. Create default-deny ingress/egress selecting `orders-api`.
10. Open DNS UDP/TCP 53 to the exact DNS path.
11. Open ingress TCP 8080 from gateway namespace+Pod selector.
12. Open egress TCP 5432 to database namespace+Pod selector.
13. If DB ingress is isolated, open DB ingress only from `orders-api`.
14. Check all policies selecting the Pod and verify no allow-all exists.
15. Inspect the admission-mutated effective PodSpec, init/sidecars.
16. Deploy/canary in the sandbox and check Pod readiness/events.
17. Run NET-01..NET-08 positive/negative tests.
18. Verify Pod UID/Node/architecture/container `imageID`.
19. Map `imageID` back to OCI digest/child manifest and SBOM/scanner/signature.
20. Check runtime monitor/alert canary and save evidence.
21. Evaluate availability/data integrity after NetworkPolicy enforcement.
22. Collect a cleanup plan for sandbox resources and evidence retention.
23. Record PASS/FAIL/UNKNOWN/NOT RUN for each control.
24. Have an independent reviewer confirm evidence and decide acceptance.

### 40.3. Expected Deliverables

- Source commit/PR and Dockerfile.
- Output image digest + platform child digests.
- SBOM, scanner report, signature/provenance verification.
- Namespace PSA labels/version and admission outputs.
- Deployment/Service manifests and effective PodSpec.
- Default-deny + DNS + gateway + DB NetworkPolicies.
- CNI name/version and connectivity test matrix.
- Pod UID/Node/`imageID` inventory.
- SLO/readiness/events and runtime monitor canary.
- Cleanup/change record, reviewer, and residual risks.

### 40.4. Acceptance Criteria

**PASS:** all applicable controls have evidence; PSA positive/negative tests behave properly; CNI actually enforces; all positive/negative network flows behave properly; runtime `imageID` maps to an approved artifact; no unknown critical gaps.

**HOLD:** missing CNI evidence, unclear DNS path, missing `imageID`, scanner error, DB ingress untested, or a negative flow still succeeds.

**FAIL:** unauthorized privileged/`hostPath` Pod, unsigned/unapproved image deployed, egress/ingress outside allowlist proven to work, or secrets appear in image/logs.

**NOT RUN:** no sandbox/permission or no diagnostic image available. Never equate `NOT RUN` with `PASS`.

### 40.5. Reflection Questions

- If the gateway namespace label changes, who has permission and which policy test detects it?
- If CoreDNS moves to NodeLocal DNS, which rules must be updated?
- If the app begins calling a payment partner API, how does the egress profile change?
- If a sidecar is injected after CI render, what source proves image trust?
- If the CNI is upgraded, which connectivity suite gets re-run?
- If the PSA version pin is older than the cluster, how is the version upgrade planned and tested?

## 41. Troubleshooting Runbook in Order from API to Dataplane

When a flow fails, do not modify multiple layers simultaneously. Collect evidence first, classify the layer, change one factor, and re-run the same test ID.

### 41.1. PSA/Admission Denial

1. Read the error/warning from the API server.
2. Identify PSS version, namespace labels, and the violating Pod field.
3. Inspect the effective PodSpec including mutation/defaulting.
4. Fix the image UID/`securityContext`/volume root cause.
5. Re-run positive/negative dry-runs.
6. Do not switch the namespace to Privileged to bypass the error.

### 41.2. Image Pull or Signature Denial

1. Check exact digest, registry/repository, and platform child.
2. Check Pod events and registry authentication metadata.
3. Verify SBOM/scanner/signature/provenance subject.
4. Determine whether the denial comes from registry IAM, admission, TLS trust, or image availability.
5. Do not use a mutable tag or unapproved public image as a workaround.

### 41.3. Pod Starts but Readiness Fails

1. Inspect sanitized container logs and probe definitions.
2. Check UID/GID, writable paths, filesystem permissions.
3. Check Service port/`targetPort`, app bind address, and endpoint.
4. Check DNS/DB connectivity in the sandbox.
5. Check CPU/memory throttling/OOM and startup timing.
6. Do not loosen privileges before identifying the root cause.

### 41.4. NetworkPolicy Behaves Unexpectedly

1. Check Pod labels/namespace labels selected by the policy.
2. Check `policyTypes` and rules/ports/protocols.
3. Inventory all NetworkPolicies selecting source/destination.
4. Confirm CNI/version/enforcement support.
5. Check service routing, node paths, `hostNetwork`, and mesh/egress gateway.
6. Collect connectivity evidence by source Pod UID and destination.
7. Fix rules narrowly and repeat positive/negative tests.

### 41.5. Insufficient Evidence

Record `UNKNOWN`/`NOT VERIFIED` and create a follow-up for the platform owner. Do not fabricate CNI names, Pod `imageID`s, signers, or DNS labels. A test setup failure is not a security control PASS.

## 42. Safe Rollback and Cleanup in the Sandbox

### 42.1. Before Applying

- Save the current manifest/revision of the exact lab namespace.
- Record resources created by the lab and their owner.
- Ensure no production/shared namespace is selected.
- Check that Service dependencies and traffic do not traverse real workloads.
- Determine how to revert policies/manifests and who holds permissions.

### 42.2. If NetworkPolicy Blocks a Necessary Flow

- Keep default-deny intact in the sandbox if tests are verifying isolation.
- Cross-check the dependency map and CNI flow evidence.
- Fix the allow rule for the exact source/destination/port.
- If sandbox service restoration is needed, revert only the specific policy resource created by the lab; do not delete all NetworkPolicies.
- Re-run the positive/negative suite after rollback.
- Document the unpassed policy test explicitly; do not delete the finding simply because traffic flows again.

### 42.3. Cleanup

Clean up only resources created by the lab in the authorized namespace. Verify context and manifest files before deleting by specific file. Do not delete shared Namespaces, PVCs, registry artifacts, Secrets, or non-lab resources.

### 42.4. Production Changes Differ from Lab Changes

Production rollouts require a change record, owner, staged rollout, SLO/abort criteria, communication, and rollback strategy. Do not copy sample manifests directly to prod; replace selectors/ports/digests/labels per the reviewed architecture.

## 43. Monitoring and Runtime Verification After Applying Standards

### 43.1. Signals to Observe

- Pod UID, namespace, workload owner, Node/architecture.
- Container desired image, actual `imageID`, and OCI child mapping.
- Effective `securityContext` and ServiceAccount identity.
- Pod phase, readiness, restarts/OOMs, admission denials.
- NetworkPolicy/CNI drops and allowed/denied flow observations if provided by the CNI.
- DNS errors, DB connection failures, ingress error rate.
- Unexpected egress destinations and traffic spikes.
- Runtime events such as exec, privilege changes, or suspicious process behavior per sensor capabilities.
- New scanner findings on deployed digests.

### 43.2. Runtime Monitoring Does Not Replace Connectivity Testing

A Ready DaemonSet does not prove NetworkPolicy correctness. Use periodic synthetic positive/negative tests, policy audits, and CNI observability to detect drift.

### 43.3. Alert Examples

- New Pod appears with an image digest outside approved registries.
- Container runs as UID 0 in a Linux app profile.
- Privileged/`hostPath` Pod created against policy.
- `orders-api` egresses to a destination outside the allowlist.
- DNS/DB allow flow suddenly fails on one node cohort.
- CNI agent loses health or policy enforcement telemetry stops.
- NetworkPolicy deleted/modified or trusted namespace label changed.
- Sidecar image digest changes outside an approved release.
- Pod `imageID` cannot be verified after startup.

### 43.4. Separate Alerts from Incident Conclusions

A deny event may be a test or legitimate traffic misconfiguration; correlate with change windows, source identity, policy revision, and request context. Do not log secrets or raw customer payloads to explain an event.

## 44. Evidence Pack and Chain of Verification

Each control needs **target inspected, evidence source, timestamp, expected result, observed result, reviewer, and status**.

### 44.1. Evidence Template

```text
LAB-ID:
Service/workload:
Cluster context and Kubernetes version:
Namespace and PSA enforce/warn/audit labels:
PSS profile and pinned version:
CNI name/version and policy support:
Namespace/Pod labels and label owner:
Source commit and manifest revision:
Dockerfile/base image digest:
Final image/index digest and platform children:
SBOM subject/checksum:
Scanner/version/database timestamp/findings:
Signature/provenance verification:
Pod UID / Node / architecture:
Container name / desired image / actual imageID:
Effective runAsUser/runAsNonRoot:
privileged/allowPrivilegeEscalation/capabilities:
seccompProfile/readOnlyRootFilesystem:
ServiceAccount/automount token/RBAC evidence:
NetworkPolicy names/revisions/selectors/ports:
Positive test IDs and observed outcomes:
Negative test IDs and observed outcomes:
DNS resolver path and results:
Gateway ingress source identity and result:
Database egress/ingress results:
CNI flow/policy evidence:
Pod Ready/SLO/restarts/events:
Runtime monitoring canary and alert result:
Unknowns/exceptions/residual risks:
Owner/reviewer/approval:
Timestamp UTC and evidence references:
Overall status: PASS / FAIL / HOLD / UNKNOWN / NOT RUN
```

### 44.2. Do Not Collect Sensitive Data

Evidence must not contain Kubernetes Secret values, service tokens, private keys, customer payloads, full process environments, or unredacted traces. Store references pointing to an evidence store with RBAC/retention and access auditing.

### 44.3. Evidence Must Be Version-Bound

Record Kubernetes version, PSS version pin, CNI/version, admission policy revision, image digest, and scanner DB timestamp. If any component changes, old test evidence may no longer be representative.

### 44.4. Chain from Source to Runtime

`source commit → build identity → image digest → SBOM/scan/signature → deployment manifest → admission → Pod UID/imageID → connectivity/runtime tests`. Missing any link must be reported as an evidence gap, never assumed.

## 45. Restricted Pod Acceptance Checklist

### 45.1. Namespace and Admission

- [ ] Correct cluster context/namespace owner, not production outside change scope.
- [ ] PSA enforce/warn/audit labels match profile and version pin.
- [ ] Positive PodSpec fixture accepted by admission.
- [ ] Privileged/`hostPath` fixture denied by admission in the Restricted namespace.
- [ ] Effective PodSpec after admission mutation checked.
- [ ] Init/sidecar images and `securityContext` not overlooked.
- [ ] No namespace/subject exemptions outside approved scope.

### 45.2. Image and Runtime

- [ ] Image from approved registry, pinned by digest.
- [ ] SBOM subject digest matches output artifact.
- [ ] Scanner report has version/DB timestamp and findings triage.
- [ ] Signature/provenance verified per trust policy.
- [ ] Numeric non-root UID matches image.
- [ ] `privileged: false`, `allowPrivilegeEscalation: false`.
- [ ] Capabilities `drop: ALL`, no unnecessary additions.
- [ ] Seccomp `RuntimeDefault`/`Localhost` profile verified.
- [ ] Read-only rootfs per org baseline; writable paths bounded.
- [ ] ServiceAccount token disabled if Kubernetes API is unneeded.
- [ ] Resources/probes fit app; Pod Ready and SLO met.
- [ ] Actual `imageID` maps to approved digest/platform child.

### 45.3. Do Not Count as PASS When

- Scanner errors or SBOM is missing.
- `imageID` is empty/unmapped.
- Namespace only has labels without admission verification.
- Injected sidecars were not inspected.
- Any Pod runs as root or privileged outside approved exceptions.
- Unreviewed unknown controls remain.

## 46. NetworkPolicy and CNI Acceptance Checklist

### 46.1. Dependency Map

- [ ] Ingress/egress diagram exists by source namespace/Pod, destination, protocol, and port.
- [ ] DNS architecture identified: CoreDNS, NodeLocal DNSCache, or custom resolver.
- [ ] Gateway selectors and trusted namespace labels are platform-managed.
- [ ] Database selectors/ports match Service and Pod listener.
- [ ] External egress has reviewed gateway/CNI extension or IP allowlist.
- [ ] Health probes, service mesh, node traffic, and `hostNetwork` behavior evaluated.
- [ ] All policies selecting source/destination Pods inventoried.

### 46.2. Policy and Enforcement

- [ ] Default-deny policy selects exact Pod scope and `policyTypes`.
- [ ] DNS UDP/TCP allow permits only required resolver path.
- [ ] Ingress allow permits only gateway selector and app port.
- [ ] Egress allow permits only database selector/port.
- [ ] DB ingress policy aligned if DB is also ingress-isolated.
- [ ] No allow-all rule exists outside risk approvals.
- [ ] CNI name/version and NetworkPolicy support verified.
- [ ] Policy propagation/convergence tested across multiple node cohorts.
- [ ] Positive flows work.
- [ ] Negative flows are blocked.
- [ ] CNI logs/flow evidence or test evidence suffices to prove enforcement.
- [ ] Trusted labels cannot be spoofed by tenants.

### 46.3. Runtime and Operations

- [ ] Pod UID/Node/container/`imageID` map accurately to artifact.
- [ ] Runtime monitoring and alert canary operate properly.
- [ ] DNS/DB/ingress SLOs do not regress.
- [ ] CNI upgrades have a regression suite.
- [ ] Policy changes have owner, change record, rollout/rollback plan.
- [ ] Cleanup removes only sandbox-owned resources.
- [ ] `UNKNOWN`/`NOT RUN` is never labeled `PASS`.

## 47. Common Misconceptions

| Misconception | Reality |
|---|---|
| PSS Restricted means the container has no CVEs | PSS checks Pod security fields, not image vulnerabilities |
| PSA labels mean all old Pods were checked | Admission mainly handles new/updated API requests; runtime inventory is separate |
| NetworkPolicy object exists means CNI enforces it | CNI support and connectivity tests must be verified |
| Default-deny still allows DNS | Egress is isolated; an explicit DNS allow path is needed |
| DNS allow means Internet egress is allowed | DNS and TCP to external endpoints are separate flows |
| One ingress allow overrides a deny rule | NetworkPolicies have additive semantics |
| Separate-peer `namespaceSelector` + `podSelector` equals same-peer | Same-peer is AND; separate peer entries are typically OR |
| Service selector defines NetworkPolicy scope | The two selectors serve different purposes |
| Standard NetworkPolicy supports FQDN | Core API has no native FQDN selector |
| NetworkPolicy replaces authentication | Separate app auth/mTLS/workload identity is still needed |
| Readiness PASS means database is reachable | Probe may check only local process/endpoint |
| `runAsNonRoot` automatically fixes image `USER` | Image UID and filesystem permissions must still be compatible |
| `readOnlyRootFilesystem` is mandatory in PSS Restricted | It is typically supplementary organizational hardening |
| Dropping ALL capabilities leaves the container with no permissions | Identity, syscalls, mounts, kernel, and runtime still apply |
| Disabling ServiceAccount token mount deletes RBAC | RBAC grants still exist; token mount is one credential path |
| Signed image means safe image | Signatures do not replace vulnerability scans/provenance review |
| Scanning a tag then deploying the tag is safe | Tags are mutable; pin digest and verify exact subject |
| One Pod equals one image | Init/sidecar/injected containers have their own images |
| Admission dry-run tests CNI | Dry-run neither creates Pods nor sends network traffic |
| Ready Pod proves `imageID` is approved | Actual `imageID` must be mapped to a registry artifact |
| NetworkPolicy denies all node traffic | Host/node paths depend on the CNI and architecture |
| Testing on one node covers the whole cluster | Check cohorts, architectures, and policy propagation |
| Allowing egress `0.0.0.0/0` is a reasonable quick fix | Loses least privilege; use an egress gateway or scoped rule |
| Deleting policies is a harmless rollback | May reopen all traffic; requires change approval |
| No deny logs means no violating traffic | Logging/telemetry may be disabled or dropped |
| `UNKNOWN` can be counted as compliant | Unknown means missing evidence, not PASS |

## 48. Self-Assessment Questions and Answers

**Q1.** How do PSS and PSA differ?  
**A:** PSS defines Pod security levels; PSA is the admission mechanism applying enforce/warn/audit according to namespace configuration.

**Q2.** Does PSS Restricted scan CVEs in images?  
**A:** No. Scanner/SBOM/advisories and supply-chain evidence are required.

**Q3.** Why does an app on port 8080 not need `NET_BIND_SERVICE`?  
**A:** It is an unprivileged port; unnecessary capabilities should not be added.

**Q4.** Is `readOnlyRootFilesystem` a mandatory PSS Restricted requirement?  
**A:** Not a core PSS requirement; it can be org-specific hardening.

**Q5.** Why set `automountServiceAccountToken: false`?  
**A:** Reduces credentials inside the Pod when the app does not call the Kubernetes API; does not delete RBAC grants.

**Q6.** How does default-deny egress affect DNS?  
**A:** DNS traffic may also be blocked; the exact resolver/port/protocol must be allowed.

**Q7.** Why allow both UDP and TCP port 53?  
**A:** DNS normally uses UDP but can fall back/truncate/retry over TCP.

**Q8.** What logic applies to `namespaceSelector` and `podSelector` inside the same peer object?  
**A:** AND logic: the Pod must match the selector and belong to a matching namespace.

**Q9.** What logic applies to two separate peer entries in `from`?  
**A:** Usually OR; this can broaden permitted sources.

**Q10.** Why do trusted labels need RBAC protection?  
**A:** Tenants could assign labels themselves if permitted to edit, spoofing trusted gateway/database sources.

**Q11.** Are NetworkPolicies additive?  
**A:** Yes. Multiple policies selecting the same Pod accumulate permitted traffic.

**Q12.** Does standard Kubernetes NetworkPolicy have an FQDN selector?  
**A:** No; use an egress gateway/proxy or a supported CNI extension.

**Q13.** The CNI does not support NetworkPolicy, though the object exists. Does that PASS?  
**A:** No; policy enforcement is `NOT SUPPORTED`/`UNKNOWN`.

**Q14.** What does server-side dry-run prove?  
**A:** API schema/authorization/admission behavior for the request; it neither creates Pods nor tests the network dataplane.

**Q15.** Why might a DB ingress policy be needed even when app egress allow exists?  
**A:** The DB Pod may be ingress-isolated; the source app must be allowed on the destination side.

**Q16.** Is a Service selector the same as a NetworkPolicy selector?  
**A:** No. Services select endpoints; NetworkPolicies select Pods governed by the policy.

**Q17.** App is Ready but DB connections fail—what should be checked?  
**A:** Probe semantics, DNS, Service/endpoints, egress/ingress policies, CNI, ports, and the database listener.

**Q18.** Is image tag pinning sufficient to prevent TOCTOU?  
**A:** No if the tag is mutable; use immutable digests and map OCI index/child manifests.

**Q19.** Can a runtime `imageID` differing from the OCI index digest be valid?  
**A:** Yes; the runtime may report a platform child digest/CRI-specific format, requiring mapping resolution.

**Q20.** Does a sidecar injected after render need scanning?  
**A:** Yes; check the effective PodSpec and actual `imageID` of every container.

**Q21.** A default-deny policy is applied, yet traffic still goes out. What are possible causes?  
**A:** CNI not enforcing, wrong selector, another allowing policy, `hostNetwork`/node path, or egress gateway.

**Q22.** Why not allow `0.0.0.0/0` egress to fix a partner timeout?  
**A:** It overly broadens egress; identify the destination and use a gateway/CNI-specific control.

**Q23.** Does a non-root UID guarantee the app can write to `emptyDir`?  
**A:** No; volume ownership, permissions, `fsGroup`/CSI semantics, and actual UID must be verified.

**Q24.** When a scanner reports ERROR with empty findings, what is the status?  
**A:** `UNKNOWN`/`FAIL` per the gate; it must never be treated as zero vulnerabilities.

**Q25.** NetworkPolicy PASSES, but the app lacks mTLS/auth—is it secure?  
**A:** Not yet. NetworkPolicy filters IP/port paths and does not replace application-layer authentication and authorization.

**Q26.** If NodeLocal DNSCache replaces the CoreDNS path, what must be done?  
**A:** Confirm DNS path/CNI behavior with the platform, narrow the policy accurately, and re-run DNS/negative tests.

**Q27.** Why must tests run across multiple node cohorts?  
**A:** Policy propagation, routing, CNI agents, OS/architecture, and node-local services may differ.

**Q28.** If `imageID` is empty because the Pod is Pending, can it be marked PASS?  
**A:** No; `NOT VERIFIED` until runtime artifact identity is verified.

**Q29.** When a new NetworkPolicy causes an outage, should all policies be deleted?  
**A:** No. Identify the missing rule and apply a narrow fix; production rollback requires approval and exposure assessment.

**Q30.** What are the combined criteria to conclude the lab is PASS?  
**A:** PSS positive/negative tests pass, Pod runtime hardening achieved, image trust verified, CNI enforces, positive/negative flows behave properly, health/SLO met, and evidence is complete.

## 49. Key Terminology

- **Container image:** artifact containing filesystem/config/metadata used by the runtime to create a container.
- **Image digest:** content-addressed identity of an OCI manifest or index.
- **OCI image index:** object referencing multiple platform manifests.
- **Platform child manifest:** image manifest specific to an OS/architecture.
- **SBOM:** inventory of a software artifact's components, typically in SPDX or CycloneDX format.
- **Vulnerability scan:** matching packages/artifacts against an advisory database at scan time.
- **Provenance:** information about source, builder, inputs, and how an artifact was built.
- **Signature/attestation:** evidence of integrity/issuer or claims bound to an artifact subject.
- **PSS:** Pod Security Standards, defining Privileged/Baseline/Restricted levels.
- **PSA:** Pod Security Admission, mechanism applying enforce/warn/audit for PSS.
- **Restricted:** PSS profile imposing stricter Pod configuration limits than Baseline.
- **SecurityContext:** configuration of user/group, capabilities, seccomp, and security attributes for a Pod/container.
- **runAsNonRoot:** requires the container to run as a non-root user.
- **allowPrivilegeEscalation:** controls certain process privilege-escalation paths.
- **Linux capability:** fine-grained privilege split from traditional root privileges.
- **seccomp:** filters Linux system calls according to a profile.
- **readOnlyRootFilesystem:** mounts the container's root filesystem in read-only mode.
- **NetworkPolicy:** API describing ingress/egress rules for Pod traffic.
- **CNI:** plugin/network implementation connecting Pods and optionally enforcing NetworkPolicy.
- **Default-deny:** policy isolating traffic of selected Pods until matching allow rules exist.
- **podSelector:** selects Pods by labels within the policy namespace.
- **namespaceSelector:** selects namespaces by labels.
- **Peer:** source/destination in a NetworkPolicy rule.
- **Additive semantics:** multiple NetworkPolicies selecting the same Pod accumulate permitted traffic.
- **Ingress:** traffic entering a Pod.
- **Egress:** traffic leaving a Pod.
- **CoreDNS:** common DNS service in Kubernetes clusters.
- **NodeLocal DNSCache:** DNS cache running on nodes, which can alter network paths.
- **FQDN:** fully qualified domain name, e.g., `api.partner.example`.
- **Egress gateway:** proxy/gateway controlling external destinations.
- **Service selector:** labels used to determine Service endpoints.
- **ServiceAccount:** Kubernetes identity bound to Pods/API requests.
- **RBAC:** authorization of verbs/resources for users/groups/service accounts.
- **Workload identity:** identity issued to a workload to access external services.
- **Admission:** API server phase processing requests prior to persistence.
- **Effective PodSpec:** Pod configuration after mutation/defaulting/admission.
- **Pod UID:** unique identifier of a Pod instance.
- **imageID:** image identity reported by the container runtime in Pod status.
- **TOCTOU:** gap between checked artifact and used artifact if a reference changes.
- **Positive test:** verifies legitimate traffic/behavior is permitted.
- **Negative test:** verifies policy-violating traffic/behavior is blocked.
- **Runtime verification:** inspects actual Pod/container identity and behavior.
- **Cohort:** group of nodes/workloads by OS, architecture, runtime, or trust tier.
- **UNKNOWN/NOT VERIFIED:** insufficient evidence to conclude compliance.
- **Policy drift:** live configuration diverging from the approved baseline/source of truth.
- **Defense in depth:** combining multiple prevention, detection, and response layers.

## 50. Official References

The links below help cross-check semantics for actual Kubernetes, CNI, container runtime, and tool versions. Always read documentation matching your running cluster version; do not assume all managed Kubernetes/CNI platforms share identical behavior.

### 50.1. Pod Security Standards and Kubernetes Security

- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Pod Security Admission: https://kubernetes.io/docs/concepts/security/pod-security-admission/
- Kubernetes — Enforce Pod Security Standards by Namespace Labels: https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/
- Kubernetes — Security Context: https://kubernetes.io/docs/tasks/configure-pod-container/security-context/
- Kubernetes — Service Accounts: https://kubernetes.io/docs/concepts/security/service-accounts/
- Kubernetes — Secrets: https://kubernetes.io/docs/concepts/configuration/secret/
- Kubernetes — RBAC: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes — Admission Controllers: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Kubernetes — Dynamic Admission Control: https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/
- Kubernetes — Auditing: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/

### 50.2. NetworkPolicy and Networking

- Kubernetes — Network Policies: https://kubernetes.io/docs/concepts/services-networking/network-policies/
- Kubernetes — Services: https://kubernetes.io/docs/concepts/services-networking/service/
- Kubernetes — DNS for Services and Pods: https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/
- Kubernetes — Debugging DNS Resolution: https://kubernetes.io/docs/tasks/administer-cluster/dns-debugging-resolution/
- Cilium Network Policy: https://docs.cilium.io/en/stable/security/policy/
- Calico NetworkPolicy: https://docs.tigera.io/calico/latest/network-policy/
- Kubernetes — Network Plugins: https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/network-plugins/

Cilium/Calico docs describe features of specific implementations; do not carry over selector/FQDN behavior from one CNI to another cluster without confirming version/support.

### 50.3. Workloads, Probes, and Resources

- Kubernetes — Deployments: https://kubernetes.io/docs/concepts/workloads/controllers/deployment/
- Kubernetes — Jobs: https://kubernetes.io/docs/concepts/workloads/controllers/job/
- Kubernetes — CronJobs: https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/
- Kubernetes — Init Containers: https://kubernetes.io/docs/concepts/workloads/pods/init-containers/
- Kubernetes — Sidecar Containers: https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/
- Kubernetes — Probes: https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/
- Kubernetes — Resource Management: https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/

### 50.4. Image, SBOM, Scanner, and Provenance

- OCI Image Specification: https://github.com/opencontainers/image-spec
- OCI Distribution Specification: https://github.com/opencontainers/distribution-spec
- Dockerfile Best Practices: https://docs.docker.com/build/building/best-practices/
- Docker Build Secrets: https://docs.docker.com/build/building/secrets/
- SLSA Specification: https://slsa.dev/spec/
- in-toto: https://in-toto.io/
- Sigstore Cosign: https://docs.sigstore.dev/cosign/
- SPDX: https://spdx.dev/
- CycloneDX: https://cyclonedx.org/
- Trivy: https://trivy.dev/
- Grype: https://github.com/anchore/grype
- NIST SP 800-190 — Application Container Security Guide: https://csrc.nist.gov/pubs/sp/800/190/final
- CISA Kubernetes Hardening Guidance: https://www.cisa.gov/resources-tools/resources/kubernetes-hardening-guidance

## 51. Summary: A Restricted Pod Is Only Half; NetworkPolicy Must Be Proven

This exercise connected two control groups often handled in isolation: **Pod security admission/runtime hardening** and **network isolation**. PSS Restricted reduces container privileges; default-deny NetworkPolicy narrows traffic; CNI connectivity tests prove the dataplane actually enforces rules; supply-chain evidence proves the running image is an approved artifact.

Ten principles to remember:

1. **Right context before acting:** confirm sandbox cluster/namespace, owner, and permissions.
2. **Pin PSS version:** enforce/warn/audit must specify versions and be upgraded with testing.
3. **Build non-root images:** explicit UID/GID, scanned dependencies/base, and signed output digest.
4. **Reduce Pod/container privileges:** no privileged, no escalation, drop capabilities, seccomp; bounded writable paths.
5. **Do not mount unneeded tokens:** disable ServiceAccount automount if the app does not call the Kubernetes API; least-privilege RBAC when needed.
6. **Map traffic before default-deny:** identify DNS, gateway, database, probes, service mesh, and external dependencies.
7. **Open narrow rules:** accurate selectors/ports/protocols, protected namespace labels, no allow-all egress.
8. **Verify CNI enforcement:** a NetworkPolicy object is not dataplane proof; positive/negative tests are mandatory.
9. **Verify runtime:** effective PodSpec, Pod UID, Node, architecture, and actual `imageID` per container; map back to SBOM/scanner/signature.
10. **Keep status honest:** PASS only with sufficient evidence; UNKNOWN/NOT RUN/HOLD must be recorded and assigned to an owner.

### 51.1. End-to-End Verification Chain

```mermaid
flowchart LR
    Source["Reviewed source + Dockerfile"]
    Build["Trusted build + non-root image"]
    Artifact["Digest + SBOM + scan + provenance + signature"]
    Manifest["Deployment + PSA Restricted"]
    Policy["Default-deny + DNS/gateway/DB allow rules"]
    Admission["API admission positive/negative tests"]
    CNI["CNI connectivity positive/negative tests"]
    Runtime["Pod UID + Node + imageID + securityContext"]
    Evidence["SLO + monitoring + evidence review"]
    Source --> Build --> Artifact --> Manifest --> Policy --> Admission --> CNI --> Runtime --> Evidence
```

### 51.2. Final Questions

**Is the Pod accepted by admission?** **Does the process run non-root with the expected securityContext?** **Which traffic is allowed and which is blocked?** **Does the CNI enforce?** **Does the actual running image match the scanned/signed digest?** **Are runtime and health evidence recorded?**

If these cannot be answered, the status is `UNKNOWN`/`NOT VERIFIED`. Do not use a single Restricted label, a NetworkPolicy object, or a Pod Ready condition to represent overall security.

**Core message:** A Restricted Pod only has value when the image and runtime identity are trustworthy, and a NetworkPolicy only has value when the CNI actually enforces the intended flows. Secure deployment is a reproducible chain: **build the right artifact → admit with the right profile → open only necessary traffic → verify the dataplane → verify runtime → archive evidence and monitor drift**.
