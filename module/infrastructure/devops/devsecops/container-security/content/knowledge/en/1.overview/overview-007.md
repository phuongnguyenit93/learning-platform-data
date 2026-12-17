# Defense in Depth and Principle of Least Privilege in Container Security

## Learning objectives

After this lesson, you will be able to:

1. Explain why container security must span the entire chain of **build → image distribution → deployment → operations → incident response**, rather than focusing only on a vulnerability scanner.
2. Distinguish **defense in depth** from the **principle of least privilege** and show how the two principles reinforce each other.
3. Identify trust boundaries across source code, CI/CD systems, registries, Kubernetes, hosts, processes, and data.
4. Design least-privilege controls at the image, Linux process, service account, network, secret, and pipeline layers; recognize risks when granting excessive permissions.
5. Apply an illustrative container/Pod configuration, test policy enforcement, and rehearse response when a defensive layer is bypassed.

**Module context:** `DEVSECOPS_CONTAINER_SECURITY` builds a container security mindset spanning image design, vulnerability scanning, SBOMs, and registry protection to Linux privileges, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. This lesson establishes the conceptual framework linking those techniques into a coherent control system.

## 1. Why is a single layer of protection not enough?

Containers package applications and dependencies, yet they typically **share the host kernel**. Namespaces isolate certain process views (PID, mount, network, user...), and cgroups regulate resource consumption; these mechanisms do not automatically turn a container into an independent virtual machine. An application flaw, runtime misconfiguration, exposed Kubernetes token, or overly broad registry access can still create attack paths.

Example of an Internet-facing API service:

1. A vulnerable library lets an attacker execute commands inside the API process.
2. The process runs as `root`, holds extra Linux capabilities, and mounts a sensitive host directory.
3. The Pod automatically receives a service account token; that service account can read Secrets across multiple namespaces.
4. The Pod allows outbound egress everywhere, letting the attacker fetch additional tools and exfiltrate data.

In this chain, CVE scanning only addresses step 1. When immediate patching isn't possible, **running as an unprivileged user, dropping capabilities, avoiding host mounts, and restricting RBAC and egress** can still prevent or constrain downstream steps. Conversely, tightening runtime privileges alone will not detect a malicious image pushed into the registry from a compromised pipeline.

Three control categories must work together:

| Type | Core question | Examples in container security |
| --- | --- | --- |
| **Preventive** | How do we make dangerous actions hard or impossible? | Minimal images, signature verification, `runAsNonRoot`, seccomp, RBAC, NetworkPolicy |
| **Detective** | How do we know when vulnerabilities, unauthorized changes, or anomalous behavior occur? | SCA/image scans, SBOM matching, audit logs, unexpected process alerts, network flows |
| **Responsive/recovery** | When an incident occurs, how do we isolate and recover safely? | Revoking tokens, isolating workloads, preserving evidence, redeploying verified images |

Defense in depth does not mean buying multiple tools that do the same thing. **Layers must protect distinct boundaries**, carry clear responsibilities, and be independently verified. A single shared misconfiguration or compromised admin account can disable multiple layers at once, so tool count is never proof of safety.

## 2. Two foundational principles

### 2.1. Defense in depth

This is the placement of multiple controls at different points along an attack path. If an earlier layer is bypassed, downstream layers still have opportunities to **block privilege escalation, shrink blast radius, detect behavior, or support recovery**.

```mermaid
flowchart LR
    A[Source & dependencies] --> B[CI / Build]
    B --> C[Registry]
    C --> D[Admission / Deployment]
    D --> E[Pod & Container]
    E --> F[Node / Kernel]
    E --> G[Network / Data / APIs]
    A -. Review, SCA .-> A
    B -. Isolated builder, signed artifacts .-> B
    C -. Immutable digest, restricted push .-> C
    D -. Policy & signature checks .-> D
    E -. Non-root, seccomp, no privilege escalation .-> E
    F -. Hardened node, patches, monitoring .-> F
    G -. RBAC, network policy, secret protection .-> G
```

The diagram shows **control placement**, not a guarantee that every layer stops every attack. For example, a signature proves an image matches a signing identity trusted under policy; it **does not prove the code inside has no vulnerabilities**. An SBOM reveals image components for risk assessment; it **does not block malicious execution on its own**.

### 2.2. Principle of least privilege

Each subject is permitted to perform **only the exact actions required on the exact resources, within the exact scope and timeframe** needed for its job. Subjects may be users, Linux processes, Pods, Kubernetes service accounts, CI bots, or registry accounts.

A consistent way to ask questions:

| Permission component | Verification question | Example |
| --- | --- | --- |
| **Who?** (*subject*) | Which identity genuinely needs the privilege? | Dedicated `catalog-api` service account, not a default admin account |
| **What?** (*action*) | Does it need `get`, `list`, `update`, or `delete`? | API reads one needed ConfigMap, not all Secrets |
| **Where?** (*resource/scope*) | On which resource, namespace, node, or network path? | Only namespace `app-prod`; only to the designated database |
| **When?** (*time*) | How long must the privilege remain valid? | Short-lived CI token expiring after the build/deploy run |
| **How proven?** | Are there tests and logs verifying the limits? | Testing RBAC, Pod admission, and denied connections |

The design mindset is **start from zero permissions**, then grant each permission with justification. Permissions require periodic review as app features and architecture evolve; previously valid privileges can become excessive over time.

### 2.3. How do the two principles work together?

Defense in depth answers **"where do we place barriers, and how do we respond when one fails?"** Least privilege answers **"how much is each component allowed to do?"** Least privilege applies across many layers: CI tokens push only to one repository; images run under an unprivileged UID; Pods lack Kubernetes API rights; network traffic reaches only dependent services. This shortens attack paths and shrinks the *blast radius* when any single component is compromised.

## 3. Identifying assets, trust boundaries, and attack paths

Before picking tools, establish a baseline threat model for a workload:

| Asset / boundary | What needs protection | Common attack vectors | Control questions |
| --- | --- | --- | --- |
| Source code and dependencies | Integrity of source, dependencies, and build recipes | Poisoned dependencies, forged pull requests | Who can merge? Are changes reviewed and versions/dependencies locked? |
| Runners and build system | Credentials, signing rights, output artifacts | Compromised shared runners, secrets leaked in logs | Are builds isolated? Are credentials short-lived and tightly scoped? |
| Images / registry | Authenticity, integrity, and distribution rights | Overwritten tags, compromised push accounts | Are images verified by digest/signature before deploy? |
| Kubernetes control plane | Rights to create/edit workloads and read resources | Service accounts with overbroad Roles/ClusterRoles | Who can create privileged Pods, mount volumes, or read Secrets? |
| Nodes and container runtime | Kernel, runtime sockets, host filesystem | Container escape, mounting Docker/containerd sockets | Are nodes patched? Do containers hold any host-level rights? |
| Workload, network, and data | App data, tokens, internal traffic | RCE, SSRF, lateral movement, Secret leaks | Which destinations and resources may the Pod access? |
| Monitoring and recovery | Attack trails, detection/recovery readiness | Tampered logs, silent compromises | Are logs shipped off-workload, and is an incident process ready? |

Example of mapping an attack path step by step: **untrusted request → app vulnerability → container execution → token theft → Kubernetes API call → Secret read → data access**. At each arrow, place one or more preventive/detective controls; wherever a control is missing, flag it as a priority risk.

## 4. Implementing defense in depth across the container lifecycle

### 4.1. Before and during build: reducing untrusted image risk

- **Source and dependencies:** review security-relevant changes, restrict merge rights, pin dependencies using ecosystem-appropriate mechanisms, and vet untrusted packages. Use SCA/image scanning to discover CVEs, prioritizing fixes by exploitability, exposure, impact, and available patches rather than CVSS numbers alone.
- **Minimal images:** use multi-stage builds, copy only required runtime artifacts into the final image, and exclude compilers, package managers, and shells when unneeded. Fewer components shrink attack surface and patching burden.
- **No embedded secrets:** never put tokens, private keys, or passwords in `ARG`, `ENV`, `RUN`, `COPY`, or files inside the build context. Deleting a secret in a later layer **does not guarantee** it vanishes from earlier layers and caches. When builds need auth, use the builder's secret-mount mechanism and short-lived credentials.
- **Trusted builders:** isolate runners, limit repo/registry access, keep builders updated, govern plugins/actions, and generate provenance/attestations where supported.
- **Component inventory:** generate an SBOM tied to the exact image/digest. Use SBOMs to assess new CVEs and compare components across releases; SBOMs do not replace scans or reviews.

Example Dockerfile for a Go service needing only to run a compiled binary (base image versions are illustrative; use supported, vetted versions and pin digests in production):

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.26-alpine AS build
WORKDIR /src

COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/api ./cmd/api

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build --chown=65532:65532 /out/api /api
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/api"]
```

With this Dockerfile, confirm the binary needs no shell or dynamic libraries and can read every required file. `USER` is one protection layer; when running on Kubernetes, still configure `securityContext`, admission policies, and network permissions. Use `.dockerignore` to keep files such as `.git`, sensitive docs, and local build artifacts out of the build context.

### 4.2. Distribution via registry: preventing tampering and unauthorized image use

- Separate **pull** and **push** permissions per repository and identity; runners push only to assigned targets, and clusters pull only needed images. Never grant registry admin rights to build jobs.
- Enforce encrypted connections, credential governance, and rotation; favor workload identities/short-lived tokens over shared long-lived passwords.
- Treat tags (`v1`, `stable`, `latest`) as **mutable names**; digests (`sha256:...`) identify exact image content. Deploying by digest locks down the exact artifact and aids investigation/rollbacks.
- Sign artifacts/attestations and **verify at deployment time** against trust policies. Signing without admission/deployment verification creates no actual enforcement barrier.
- Scan images periodically, including older images still in use; define workflows to block or require time-bound exception approvals for critical risks. Retain push/pull logs and registry policy audit trails.

### 4.3. At deployment: turning principles into mandatory policies

- **Admission policies:** use Pod Security Admission (PSA), alongside policy engines like Kyverno/Gatekeeper when needing checks on digests, allowed registries, image signatures, volumes, labels, or custom rules. PSA only validates relevant Pod Security Standards criteria; it does not verify image signatures on its own.
- **Kubernetes privileges:** dedicated service account per workload; use Role/RoleBinding granting only needed verbs/resources/namespaces. Avoid binding `cluster-admin`, wildcards `*`, or relying on the `default` account unnecessarily. If the app does not call the API, disable automatic token mounting.
- **Linux privileges:** run non-root; forbid privilege escalation; drop capabilities; add a capability only when proven necessary; apply default seccomp and AppArmor/SELinux if supported by runtime/nodes. Avoid `privileged: true`, `hostPID`, `hostNetwork`, arbitrary `hostPath`, and runtime socket mounts.
- **Filesystem:** read-only root filesystem; open only required writable paths (e.g., `/tmp` via `emptyDir`/tmpfs), and mount volumes read-only where possible. Avoid granting containers write access to system or host directories.
- **Networking:** default-deny unnecessary ingress/egress, then allowlist dependent services. Kubernetes NetworkPolicy requires a network plugin supporting enforcement; standard NetworkPolicies mainly govern Pod/namespace/IP/port flows and do not provide domain-name filtering or full application-layer inspection out of the box.
- **Resources:** set appropriate requests/limits, PID limits, and quotas to mitigate resource exhaustion. CPU/RAM caps do not replace security controls, yet they help contain rogue workloads.

### 4.4. At runtime: observing behavior, limiting escalation

At runtime, monitor process and file changes, anomalous syscalls, new network connections, unexpected `exec` calls, and inappropriate access to tokens or metadata APIs. Some sensors use kernel auditing, eBPF, or runtime hooks; collection methods and detection coverage vary by environment.

When writing alert rules, baseline against **valid workload behavior**. A distroless API-only container spawning a shell or `curl` is suspicious, whereas in an approved debug environment that behavior might be expected. Alerts need owners, response runbooks, log retention, and false-positive triage channels.

## 5. Least privilege by domain

| Domain | Excessive rights to avoid | Least-privilege configuration |
| --- | --- | --- |
| Container user | Unnecessary UID 0 | Unprivileged UID/GID; matching file ownership and permissions |
| Linux capabilities | `CAP_SYS_ADMIN`, unneeded default capabilities | `drop: ["ALL"]`, `add` only proven-necessary capabilities |
| Privilege escalation | Setuid/setgid or mechanisms enabling privilege gain | `allowPrivilegeEscalation: false`; pair with `no_new_privs` where supported |
| Syscalls/kernel | Ability to call unnecessary syscalls | `seccompProfile: RuntimeDefault`; suitable LSM profiles; kernel patching |
| Filesystem/host | Arbitrary root FS writes, host mounts, or runtime sockets | `readOnlyRootFilesystem`; minimal volumes, narrowly scoped mounts |
| Kubernetes API | Auto-mounted tokens and RBAC reading all Secrets | Disable automount when unused; narrow Role/Binding by namespace/resource/verb |
| Network | Pods reaching anywhere ingress/egress | Default-deny plus allowlists for needed flows; flow visibility |
| Secrets | Secrets in images, logs, or overly shared env vars | Secret manager, per-workload scoping, TTL/rotation, read-only mounts |
| CI/CD and registry | Shared admin tokens with push rights to all images | Per-job identities, short-lived tokens, push/pull scoped to needed repos |
| Operators | Standing cluster-admin access | Role-based RBAC, time-bound privilege elevation, audit sensitive actions |

**Common pitfalls:** `runAsNonRoot` does not guarantee no kernel escalation paths; `readOnlyRootFilesystem` does not make mounted volume data read-only; `drop: ["ALL"]` does not make a container safe if a runtime flaw or dangerous mount exists. Each setting guards a distinct class of behavior and must be tested together.

## 6. Lab: securing a Kubernetes API service

**Scenario:** Service `catalog-api` listens on HTTP port `8080`, does not call the Kubernetes API, needs no root rights, writes temporary files only to `/tmp`, and connects only to designated dependencies. The goal is reducing privileges prior to production.

### 6.1. Enforcing namespace and Pod policies

The manifest below shows a starting configuration. Substitute the image path and a **valid digest** from a tested release before deploying; pair with organizational admission policies and artifact attestations for official enforcement.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: app-prod
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-api
  namespace: app-prod
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: app-prod
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      serviceAccountName: catalog-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/team/catalog-api@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 32Mi
```

Explanation of key choices:

1. `restricted` enforces strict Pod Security Standards rules on Pod create/update; `warn` and `audit` surface violations via warnings and audit events. Exact rules can vary across Kubernetes versions, so check against your cluster version.
2. `runAsUser: 10001` and `runAsGroup: 10001` assume the image and its files work with this UID/GID; `fsGroup: 10001` grants group ownership on supported volumes. Verify `/tmp` write permissions on the target cluster; fix UID/GID and file permissions rather than switching back to `root`.
3. `allowPrivilegeEscalation: false`, `drop: [ALL]`, and `RuntimeDefault` constrain escalation paths and unnecessary kernel calls. If a legitimate feature breaks, pinpoint the specific syscall/capability and evaluate a tightly controlled minimal exception.
4. `readOnlyRootFilesystem: true` keeps the image's root FS read-only; `emptyDir` supplies a dedicated writable `/tmp`. `emptyDir` is tied to the Pod lifecycle and is not durable storage. Size limits do not replace node resource monitoring and quotas.
5. `automountServiceAccountToken: false` reduces risk of Kubernetes tokens being harvested from the Pod filesystem. Attach no RoleBindings to this service account if the app does not call the API; never confuse "having a named service account" with "having API permissions."

**Note on the example:** This is a reference blueprint missing Service, probes, `imagePullSecrets`, specific ingress/egress rules, and secret/datastore configs; add them per real requirements. `REPLACE_WITH_REAL_DIGEST` is a placeholder, not a valid runnable digest.

### 6.2. Default-denying ingress and egress traffic

The following NetworkPolicy selects Pods in `app-prod` and blocks ingress/egress by default. Apply it only after mapping application, health-check, and DNS flows, then create separate **allow policies** for each valid destination.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: app-prod
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Effective NetworkPolicies are **additive for permitted flows**: a default-deny policy does not override other existing allow policies. Meanwhile, if the CNI does not enforce NetworkPolicies, the API server may accept the YAML without actually blocking traffic. Test both permitted and denied connections and inspect dataplane flows/logs. DNS usually needs an explicit allow rule; do not assume `kube-dns` uses identical namespaces/labels across clusters.

### 6.3. Verifying actual configuration and permissions

Example verification commands after replacing the digest and applying manifests in a test environment with appropriate rights:

```bash
# Check namespace policy labels
kubectl get namespace app-prod --show-labels

# Inspect rollout status and why Pods fail admission/scheduling
kubectl -n app-prod rollout status deployment/catalog-api
kubectl -n app-prod describe deployment catalog-api
kubectl -n app-prod get events --sort-by=.lastTimestamp

# Inspect declared security settings on the Pod
kubectl -n app-prod get pods -l app=catalog-api -o yaml

# Verify service account lacks Secret read permissions
kubectl auth can-i get secrets \
  --as=system:serviceaccount:app-prod:catalog-api \
  -n app-prod

# List active network policies
kubectl -n app-prod get networkpolicy
```

A `no` response from `kubectl auth can-i` is expected **if** the workload does not need Secret read access; however, it does not prove every resource type or every namespace is locked down. Check other critical verbs/resources/namespaces and existing bindings. In a lab, use an authorized client Pod to verify **legitimate app connections succeed** and **disallowed connections fail**; never rely solely on `apply` succeeding.

### 6.4. Running standalone Docker

Without Kubernetes, the same thinking applies to container run flags:

```bash
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  --pids-limit=128 \
  --memory=256m \
  --tmpfs /tmp:rw,nosuid,noexec,size=32m \
  --publish 127.0.0.1:8080:8080 \
  registry.example.com/team/catalog-api:v1.2.3
```

This command assumes the image runs under the chosen UID/GID and only needs to write `/tmp`. Publishing to `127.0.0.1` binds the port solely to the host loopback interface; exposing externally requires an appropriate ingress/proxy layer. The example uses a tag for readability; real deployments should substitute a verified image digest. Access to the Docker daemon/host must also be restricted since users controlling the daemon can often spawn containers with very high host privileges.

## 7. Secrets, identities, and network paths: three common escalation vectors

### 7.1. Secrets

Secrets are assets requiring scoping to **the exact workload, scope, and lifecycle**. Keep secrets out of source, images, and logs. A Kubernetes Secret is an API object; it does not automatically equate to a full secret manager with rotation and fine-grained access control. For sensitive data, evaluate etcd encryption at rest, tighten RBAC, audit access, and integrate external secret stores where suitable.

Avoid granting an entire namespace's secrets because an app needs one credential. When using secret volumes, restrict files/paths and mount read-only; factor in rotation updates and application reload behavior. Environment-variable secrets can be convenient yet rarely update dynamically upon rotation and risk leaking through diagnostics or unmanaged logs.

### 7.2. Kubernetes and cloud identities

A Pod can often use a service account token to call the Kubernetes API if mounted. Some environments also attach cloud IAM identities to Pods or nodes. Evaluate **both in-cluster rights and external infrastructure rights**: disabling the Kubernetes token does not automatically revoke cloud permissions granted by another workload-identity mechanism. Every identity requires explicit action/resource lists, access logs, and revocation procedures on compromise.

### 7.3. Network connectivity

Wide-open networking can turn a constrained RCE into lateral movement or data exfiltration. Build a network flow matrix by source, destination, protocol, port, and purpose—e.g., `catalog-api → database:5432` and `catalog-api → DNS` if genuinely needed. For Internet egress, add controls like egress proxies/gateways, DNS policies, firewalls, or a service mesh where suitable. **Do not equate NetworkPolicy with a web application firewall (WAF) or URL filter.**

## 8. Building verifiable controls

A security policy is only valuable when you can prove it is taking effect. Distinguish three levels:

1. **Declared:** YAML, Dockerfile, and policy repositories holding desired settings.
2. **Enforced:** admission controllers, container runtimes, kernel, CNI, and RBAC actually enforcing those settings.
3. **Observed:** active tests, audit events, logs, metrics, and alerts confirming valid behavior succeeds while out-of-scope behavior is rejected.

Example verification matrix in a controlled test environment:

| Security assumption | Positive test | Negative (denial) test | Evidence to retain |
| --- | --- | --- | --- |
| API runs non-root | Service serves port 8080 normally | Pod requesting root is rejected by admission policy | Pod spec, admission event, test results |
| Read-only root FS | App writes temp files to `/tmp` | Attempting writes to unmounted root FS paths fails | Filesystem test logs/output |
| Service account cannot read Secrets | API starts without token | `get secrets` under that identity is denied | `kubectl auth can-i`, corresponding audit log |
| Allowlist networking | API reaches permitted database | Connection to disallowed destination fails | Test output from Pod, CNI flow logs |
| Verified image | Approved image passes admission | Image violating trust/digest policy is rejected | Admission decision and release record |

Whenever modifying seccomp profiles, networking, or privileges, run functional regression tests. If an app breaks after hardening, pinpoint the exact missing permission and why; document any exception with owner, scope, and review date. Never disable entire protection layers as a quick workaround for a localized error.

## 9. Incident model: what happens when one layer is bypassed?

Suppose monitoring detects an anomalous process inside the `catalog-api` Pod. A sound response balances **rapid containment** with **preserving investigative evidence**:

| Phase | Actions to take | Security objective |
| --- | --- | --- |
| **Detect and confirm** | Correlate runtime alerts, app logs, Kubernetes audits, image digest, deployment changes, and network flows | Confirm genuine anomaly and identify involved Pod/node |
| **Contain impact** | Based on urgency, block risky egress, revoke credentials, isolate workload/node per approved playbook | Stop lateral movement and ongoing exfiltration |
| **Preserve evidence** | Collect Pod metadata, image digest, events, off-node logs, and forensic data per platform capability and policy | Avoid losing ephemeral data if the Pod is deleted/replaced |
| **Determine root cause** | Inspect CVEs/app flaws, privilege configs, exposed secrets, pipeline/registry changes, accessed resources | Identify initial entry vector and abused privileges |
| **Safe recovery** | Patch flaws, build fresh image from trusted pipeline, verify artifact, rotate affected tokens/secrets, redeploy | Remove root cause and compromised credentials |
| **Lessons learned** | Add controls/tests/alerts with clear owners and due dates | Reduce recurrence probability and shorten detect/contain times |

Deleting a Pod right away can destroy ephemeral data or runtime evidence; conversely, delaying containment during active exfiltration worsens damage. Decide per playbook, severity, and platform evidence-capture capability. Never treat "the Pod restarted" as resolved if credentials, images, or nodes remain compromised.

## 10. Mistakes to avoid

| Misconception | Why it is wrong | Correct approach |
| --- | --- | --- |
| "Image has 0 CVEs so it's secure." | Scanning misses runtime configs, secrets, cloud rights, and logic flaws | Pair scanning with hardening, policies, monitoring, and exception governance |
| "Running non-root is enough." | Kernel, capabilities, host volumes, and RBAC remain attack paths | Control process rights, filesystem, APIs, and networking together |
| "Signed image means no malware." | Signatures bind artifacts to a trusted signer, which could itself be breached | Protect signing identities, build provenance, verify policies, and inspect artifacts |
| "RBAC only matters for admins." | Pods and CI often hold tokens capable of calling APIs | Review RBAC for all human, workload, and automation identities |
| "Having NetworkPolicy YAML means traffic is blocked." | The CNI might not enforce it, or another allow policy may apply | Verify CNI support, enforcement state, and actual traffic behavior |
| "Locking down everything is most secure." | Unusable configs invite broad exceptions or disabled controls | Start default-deny, permit exact required functions, and test valid flows |
| "Every runtime alert is an intrusion." | Legitimate builds/debugging/maintenance can produce similar signals | Baseline per workload, verify context, and tune policies |

## 11. Case exercise and completion criteria

**Prompt:** A team deploys a payment service to Kubernetes. Currently, the container runs as `root`, uses the `latest` tag, auto-mounts the default service account token, has RBAC rights to read Secrets namespace-wide, permits egress everywhere, and writes logs inside the container filesystem. Daily image scanning is already enabled.

**Practice tasks:**

1. Diagram an attack path of at least three steps from an application flaw to a critical asset; mark preventive/detective controls at each step.
2. Build a permission matrix covering the container, Kubernetes service account, CI runner, and registry. Specify which rights are eliminated entirely versus scoped by resource/namespace/time.
3. Propose Dockerfile/Pod/NetworkPolicy and image-distribution changes to minimize privileges while keeping payment features working. Identify dependencies, write paths, and network flows to allowlist.
4. Design at least **one allowed test** and **one denied test** for each boundary: Linux/filesystem, Kubernetes API, network, and image admission.
5. Draft an incident playbook for anomalous Secret access covering detection, containment, credential revocation, log preservation, and redeploying a valid image.

**Expected deliverables:** attack-path diagram; subject–action–resource permission table; reference manifests; test matrix with actual results; response plan with owners and execution order. Completion succeeds when you demonstrate the workload **still serves business traffic** while **failing to perform out-of-scope actions** in a test environment.

## 12. Project adoption checklist

- [ ] Workloads, assets, trust boundaries, and plausible attack paths are identified.
- [ ] Images have clear provenance, minimal components, scan/SBOM bound to digest, and a patching cadence.
- [ ] Registry/CI permissions are scoped per repository and job; artifacts are verified at deployment.
- [ ] Containers run non-root, drop unnecessary capabilities, block privilege escalation, and use appropriate seccomp.
- [ ] No host privileges, dangerous mounts, or broad writable filesystems exist without approved justification.
- [ ] Service accounts and cloud identities hold only needed permissions; tokens and secrets have bounded lifetimes/scopes.
- [ ] Network policies match business flows, with verified CNI enforcement and documented exceptions.
- [ ] Logs/audits/runtime alerts are collected off-workload with assigned responders and playbooks.
- [ ] Both positive (allowed) and negative (denied) tests exist, alongside troubleshooting paths for post-hardening failures.

## Conclusion

**Defense in depth** lowers the chance that a single weakness causes a severe incident; **least privilege** bounds what an attacker can do after compromising one component. In container security, both principles must be applied continuously from source/build and registry through Pods, kernel, networking, secrets, and incident response. The decisive standard is **enforced actual privileges, detected behavioral anomalies, and evidence-backed recovery**—not merely a manifest packed with security flags or a scan table showing few CVEs.
