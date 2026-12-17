# Dividing Work Between Container Security and Infrastructure Security

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chapter:** Kubernetes Boundaries  
> **Focus:** Partitioning and coordinating responsibilities to protect **images, applications, running containers, Pods, Kubernetes clusters, nodes, networks, storage, identities, and cloud**. Clearly define **who configures, who enforces, who verifies, and who responds** for each risk.

## 1. Learning Objectives and Opening Scenario

After this lesson, learners will be able to:

1. Distinguish **container security**, **workload security**, **Kubernetes platform security**, **host/infrastructure security**, and **cloud provider responsibility** without creating artificial silos.
2. Locate any control along the chain **source → build → registry → admission → kubelet/CRI → runtime/kernel → network/storage/cloud**.
3. Build a **RACI** matrix spanning application teams, platform/SRE, Security/IAM, and service providers.
4. Explain why a single risk may require **multiple owners**: the party declaring Pod policy differs from the party ensuring CNI, admission, or runtime enforcement.
5. Triage incidents involving image CVEs, `privileged` Pods, leaked Kubernetes ServiceAccount tokens, metadata credentials, CNI/CSI failures, node kernel CVEs, and exposed runtime sockets.
6. Verify configurations and **actual enforcement** via safe, least-privilege steps without unnecessarily relying on node root.
7. Design exception workflows, operations, verification, upgrades, and cross-layer incident response.

**Scenario:** a Pod in namespace `payments` runs an image scanned for CVEs and signed, yet the Deployment allows a writable `hostPath` to a node directory. The next day, a host file is found modified. Developers say: “This is an infrastructure bug because the file sits on the node.” Platform says: “The app requested the mount, so it's a container issue.” Security points out admission policy failed to block `hostPath` in the production namespace.

Neither side can settle responsibility by pointing at the file's location: Developers own **the mount request and manifest**, Platform owns **nodes/runtime and admission enforcement**, Security owns **risk thresholds and controls**, and data operations owns **restoring host state** per runbook. This incident shows why ownership must follow **actionable control and evidence**, not simplistic “container” vs. “infrastructure” labels.

Within `DEVSECOPS_CONTAINER_SECURITY`, this lesson connects image design, scanning, SBOMs, registries, Linux privileges, secrets, Pod policies, runtime monitoring, and incident response into an operational ownership model.

## 2. Defining the Boundaries: Not Two Isolated Boxes

### 2.1. What Does Container Security Typically Cover?

**Container security** covers protecting artifacts and workloads packaged and run as containers:

- **Source/build:** dependencies, base images, multi-stage builds, pipeline secrets, reproducibility, and provenance.
- **Artifacts:** vulnerability scanning, SBOMs, signatures, digests, registry IAM, tag immutability, and retention.
- **Workload runtime:** non-root UID/GID, capabilities, requested seccomp profiles, read-only root filesystems, secret mounts, health/readiness probes, and network egress needs.
- **Deployment:** digest-pinned images, PodSpec `securityContext`, RuntimeClass, `volumeMounts`, ServiceAccounts, and admission compliance.
- **Behavioral monitoring:** detecting anomalous processes, privilege escalation attempts, and unauthorized network/file access.

Application teams typically **define requirements and own their product**. Yet enforcing seccomp, kernel isolation, CNI policies, or secret storage depends on infrastructure; container security must therefore be verified **jointly with Platform and Security**.

### 2.2. What Does Infrastructure/Kubernetes Platform Security Cover?

**Infrastructure security** focuses on the execution platform and shared boundaries:

- Kubernetes control plane and API authentication/authorization/auditing.
- Cluster/node bootstrap, kubelet, CRI/containerd/CRI-O, OCI runtimes, kernel, and OS patching.
- Network infrastructure, CNI enforcement, firewalls, egress gateways, and cloud IMDS restrictions.
- CSI/storage backends, KMS, encryption, backup/restore, and host filesystem integrity.
- Node pools, tenant isolation, Pod Security Admission settings, and policy controllers.
- Runtime sockets, node credentials, privileged agents, and `hostPath` exceptions.
- IAM/cloud roles, trust boundaries across tenants/projects/accounts, and cluster access.
- Log collection, SIEM plumbing, SLOs/availability, capacity, upgrades, and disaster recovery.

In managed Kubernetes, the **provider** operates part of this; the remainder belongs to the cluster-owning team. Never equate a managed control plane with having every node/Pod configuration protected for you by the provider.

### 2.3. A Better Framing Than “Where Does It Live?”

Ask along four axes:

| Question | Example |
|---|---|
| **Who declares/designs?** | Developer specifies `runAsNonRoot: true` and an image digest |
| **Who enforces technically?** | Kubelet/CRI/OCI runtime/kernel enforce UID and capabilities |
| **Who secures the execution platform?** | Platform patches the kernel, runtime, and node/policy settings |
| **Who verifies and owns failures?** | CI checks images/manifests; Platform tests runtime; Security reviews policies; incident commander coordinates |

**Governance boundaries** and **technical enforcement boundaries** differ. A YAML field may be declared by the app team while enforced by the node; security policy and verification generally require multiple teams.

## 3. Layered Diagram and Path of an Image

```mermaid
flowchart TD
    A["Source / developer: code, dependencies"] --> B["CI build: image, SBOM, provenance"]
    B --> C["Registry: digest, signing, access control"]
    C --> D["Kubernetes API / admission policy"]
    D --> E["Scheduler / kubelet"]
    E --> F["CRI: containerd or CRI-O"]
    F --> G["OCI runtime: runc/crun"]
    G --> H["Linux kernel: namespace, cgroup, LSM"]
    E --> N["CNI / network datapath"]
    E --> S["CSI / volume node driver"]
    H --> W["Workload process"]
    N --> W
    S --> W
    W --> O["Runtime logs, audit, detections"]
    O --> P["Incident response / remediation"]
```

### 3.1. Handoff Points Across Layers

| Handoff | App / Release Team Scope | Platform / Security Scope |
|---|---|---|
| **Image → registry** | Clean builds, scan, sign, pin digests, no committed secrets | Registry IAM, trust roots, replication, retention, scanning policies |
| **Registry → admission** | Publish evidenced artifacts, declare valid image refs | Admission verifies signatures/issuers and enforces policy; monitors fail-open |
| **PodSpec → kubelet** | Request minimal privileges, proper probes/resources | Node/kubelet and validating admission enforce rules |
| **CRI → kernel** | Avoid relying on root/privileged, test app compatibility | Patch CRI/OCI runtime/kernel, seccomp/LSM baselines, runtime sockets |
| **Pod → network** | Specify business ingress/egress, avoid opening Internet | CNI, firewalls, DNS, NetworkPolicy enforcement, cloud metadata |
| **Pod → volume** | Use strictly needed paths/modes and classify sensitive data | CSI, ACLs, encryption, snapshots, `hostPath` restrictions |
| **Pod → IAM** | Specify concrete K8s/cloud API needs, select ServiceAccount | Workload identity federation, least-privilege RBAC/IAM, secrets/KMS |
| **Alerts → incident** | App logs, reproduction, and fixes | Runtime/node/cloud evidence, platform containment, forensics, policy fixes |

### 3.2. Example: Signed Image in an Unsafe Pod

Image `payments/api@sha256:<valid-digest>` carries a valid signature from the right signer and passes the CVE gate, yet its manifest specifies:

```yaml
# RISK ILLUSTRATION - DO NOT DEPLOY
apiVersion: v1
kind: Pod
metadata:
  name: payments-unsafe
spec:
  containers:
    - name: api
      image: registry.example.invalid/payments/api@sha256:<valid-digest>
      securityContext:
        privileged: true
      volumeMounts:
        - name: host
          mountPath: /host
  volumes:
    - name: host
      hostPath:
        path: /
        type: Directory
```

This configuration is **dangerous**: `privileged` plus mounting the host root filesystem disables many isolation layers. A signature proves **artifact origin**, not runtime flags or mounts granted at deployment.

Who must fix it? Developers remove unnecessary privileges; Platform blocks `privileged`/`hostPath` via Pod Security Admission and policy; Security manages exceptions and testing. **Never apply this manifest to a real cluster.**

## 4. Responsibility Matrix Across the DevSecOps Lifecycle

### 4.1. RACI Rules

- **R — Responsible:** executes the task or operates the control.
- **A — Accountable:** ultimate decision-maker/owner—ideally one clear owner per task.
- **C — Consulted:** provides input.
- **I — Informed:** notified of decisions/outcomes.

Avoid making “everyone A”: during an incident, nobody knows who decides. The RACI below is a **hypothetical organizational template**; adapt it to your structure and managed/self-managed model rather than treating it as a Kubernetes default.

### 4.2. Reference Assignment Table

| Activity | App / Release | Platform / SRE | Security / IAM | Cloud / Managed |
|---|---|---|---|---|
| Patch CVEs in app libraries | **A/R** | I | C | I |
| Update base image and rebuild app | **A/R** | C (image baseline) | C | I |
| Change CI CVE/SBOM gates | R | C | **A** | I |
| Image signing / release provenance | **A/R** | R (integration) | C | I |
| Registry IAM, retention, trust roots | C | **A/R** | R (policy) | R/C if managed |
| PodSpec `securityContext`, probes | **A/R** | C | C | I |
| Pod Security Admission / policy controller | C | **A/R** | R (baseline) | I |
| Kubelet, CRI/containerd/CRI-O, node OS patches | I | **A/R** | C | R if provider manages nodes |
| Kernel CVEs on self-managed nodes | I | **A/R** | C | I |
| Declaring app NetworkPolicy flows | **A/R** | R (review) | C | I |
| Enforcing CNI/egress datapaths | C | **A/R** | C | R/C if managed |
| Pod IAM roles and trust mapping | R (needs) | R (integration) | **A/R** | R/C (IAM service) |
| PVC/CSI, KMS, infra backups | C (data RPO/RTO) | **A/R** | C | R if managed |
| Secrets in code/builds | **A/R** | R (secret store) | C | I |
| Platform audit/telemetry & retention | R (app logs) | **A/R** | R (detection policy) | C |
| Cross-layer incident triage | R | R | **A** (IR coordination) | C per scope |

**Distinguish infrastructure “A” from data/app “A”:** Platform may be accountable for the backup service, yet data owners remain responsible for defining RPO/RTO and validating business data restoration. Split RACI rows whenever responsibilities cannot fit cleanly on one line.

### 4.3. Do Not Grant Permissions Exceeding Role Duties

RACI does not mean developers get node root or Security edits production Deployments bypassing change management. For every activity, specify **required permissions, approval flow, evidence storage, and escalation path**.

## 5. Image and Supply-Chain Responsibility Boundaries

### 5.1. Primarily App / Release Duties

- Select security-supported base images and pin digests where appropriate.
- Write minimal Dockerfiles without unnecessary packages/tools, tokens, or private keys.
- Monitor dependencies, patch vulnerabilities, and rebuild images.
- Generate SBOMs/provenance per workflow, sign artifacts, and follow tag/digest policies.
- Declare UID/GID, entrypoints, ports, writable filesystem paths, and probes properly.
- Ensure CI jobs lack permission to publish production images outside approved workflows.

### 5.2. What Infrastructure and Security Must Provide

- Patched private/managed registries with tight IAM and auditing.
- Availability of scanners, signers, attestation services, storage, and mirrors.
- Policies verifying image digests, signatures, certificate identities, and OIDC issuers tied to releases.
- Quarantine/denylist capabilities and revocation for compromised signing keys/workflow identities.
- Log ingestion, anomaly alerting, and admission enforcement.

**Never outsource image signing to “the registry.”** Registries store and serve artifacts, whereas publishers sign them and verifiers/admission/CI enforce acceptance policies. A valid signature never guarantees zero CVEs or safe mount configurations.

### 5.3. CVE Triage Example

A scanner flags a CVE in a Linux library inside a runtime image:

1. **App owner** identifies the image/digest, whether the package is used, impact, and rebuild plan—never trying to patch an image library by editing the host kernel.
2. **Platform** inspects golden base images, dependencies, and registry/CI pipelines, potentially issuing an updated baseline image.
3. **Security** evaluates severity, exploitability, and deadlines, or grants a time-bound exception if justified.
4. **Release** builds/scans/signs the new image, rolls out by digest, and checks Pod `imageID`.
5. **Platform/Security** verifies gates block the old image from reappearing via admission/registry policies.

Conversely, when a CVE lies in the **host kernel or container runtime**, rebuilding app images **does not patch the host**; Platform/vendors must patch or reprovision nodes under change control.

## 6. Runtime Partitioning: PodSpec vs. Node/Kernel

### 6.1. Separating Declaration from Enforcement

| Control | Where Declared? | What Enforces It? | Who Verifies? |
|---|---|---|---|
| `runAsUser/runAsGroup` | Pod/container `securityContext` | Kubelet/CRI/OCI runtime/kernel | App tests process; Platform checks baseline |
| `runAsNonRoot` | Pod/container `securityContext` | Kubelet/runtime per user resolution support | App + Platform/admission |
| `allowPrivilegeEscalation: false` | Container `securityContext` | Runtime/kernel via `no-new-privileges` when supported | App lab test; Platform audit |
| `capabilities.drop: ["ALL"]` | Container `securityContext` | OCI runtime and Linux capabilities | App + Platform inspect `CapEff` |
| `seccompProfile: RuntimeDefault` | Pod/container `securityContext` | Runtime seccomp policy and kernel | Platform verifies profile; App tests compatibility |
| AppArmor/SELinux | Host policies, matching Pod/container `securityContext` | Linux Security Modules | Platform/Security |
| `readOnlyRootFilesystem: true` | Container `securityContext` | Runtime rootfs mount | App verifies write paths; Platform verifies enforcement |
| `RuntimeClass` | Pod/runtime handler | Node CRI and runtime handler | Platform configures; App tests workload |
| Node kernel/systemd/cgroups | Node image and runtime config | OS/kernel | Platform or managed provider |

**Note:** declaring `runAsNonRoot` on a Pod does not mean every container/process inside complies. Container-level settings can override, init/ephemeral containers may differ, and processes can switch IDs within permitted bounds. Conclude only after inspecting live processes and runtime rights.

### 6.2. Relatively Safe Pod Example to Clarify Ownership

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: app-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsUser: 10001
        runAsGroup: 10001
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.invalid/team/api@sha256:<approved-digest>
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 200m
              memory: 256Mi
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 64Mi
```

**Illustrative sample—do not apply verbatim:** image/digest and namespace are placeholders. Production needs signed images, apps supporting port 8080 and read-only rootfs, proper volume rights, probes, and matching ServiceAccounts. `emptyDir` counts against node limits and is not persistent storage.

**Who owns what?** Developers verify the app runs as UID 10001 and writes only to `/tmp`; Platform ensures runtime/cgroups/volumes and policy enforcement; Security sets baselines and exception workflows; SRE/Release monitors startup errors post-rollout.

### 6.3. Why You Cannot “Patch Runtime CVEs via Dockerfile”

A Dockerfile updates packages inside an image, not the host kernel, kubelet, containerd/CRI-O, or node CNI plugins. For OCI runtime/kernel CVEs:

- Platform/node owners assess OS/runtime distro advisories and patch via controlled node image/updates.
- App/Release can lower container privileges and avoid risky features like `privileged`, `hostPath`, and extra capabilities.
- Security evaluates blast radius, applies compensating controls, and monitors.
- With managed nodes, cluster owners must know which parts the vendor patches vs. which node pool upgrades they trigger themselves.

## 7. Container Networking: App Declares, CNI/Host Enforces

### 7.1. Who Owns Egress?

Developers know the app must call `payments-db:5432`, DNS, and one external API. Platform owns the CNI/network policy implementation and gateways; Security defines cross-namespace/tenant segmentation, Internet/metadata boundaries, and exceptions.

```mermaid
flowchart LR
    A["App specifies egress needs"] --> B["NetworkPolicy / GitOps review"]
    B --> C["Kubernetes API"]
    C --> D["CNI / eBPF / host networking"]
    D --> E{"Actual traffic allowed/denied?"}
    E --> F["Connection tests + CNI audit"]
    F --> G["App + platform + security sign off"]
```

**Never confuse API config with live enforcement:** Kubernetes NetworkPolicy works only when supported/enforced by the CNI. Multiple policies on one Pod form the **union** of allowed flows, not deny-overrides. Link-local/node traffic, `hostNetwork`, NAT, DNS, and service meshes behave differently by plugin.

### 7.2. Single-Application Default-Deny Policy Example

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-api-egress
  namespace: app-lab
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Egress
  egress: []
```

**Never apply directly to production:** if the workload needs DNS, service discovery, cloud workload identity, or external APIs, this policy can break connectivity. Apps must supply flow lists; Platform adds scoped allow rules and tests the CNI; Security confirms rules are not overly broad.

### 7.3. SSRF and Cloud Metadata: Overlapping Responsibilities

A URL-fetching app can suffer SSRF from user-controlled URLs—that is an **app** design flaw. Yet cloud node IMDS, egress firewalls, and IAM roles are configured by **Platform/Security/cloud**. Overly broad node roles amplify impact.

- Apps use resource IDs, fixed origins, or restricted fetch proxies with redirect/DNS checks.
- Platform/CNI blocks unnecessary egress and accounts for link-local/`hostNetwork` exceptions.
- Cloud/IAM owners use platform workload identity, separating node roles from Pod roles.
- Security monitors anomalous API calls and requires controlled tests.
- Never query real metadata credentials just to prove NetworkPolicy blocks them; use mocks and authorized config/telemetry checks.

## 8. Container Storage: Image Filesystem vs. Host Data

### 8.1. Volume Types and Impact Scope

| Mechanism | Primary Risks | Priority Ownership |
|---|---|---|
| Image root filesystem | Secrets/package CVEs in image; app writes to wrong paths | App builds, Platform runtime baseline |
| `emptyDir` | Ephemeral Pod-lifetime data, disk exhaustion | App scope/sizing, Platform node capacity |
| PVC/CSI | Permissions, encryption, availability, snapshots, backups, isolation | App data RPO/RTO; Platform/Storage drivers and backups |
| Docker bind mounts | Direct host file writes per UID/GID/ACLs | App requests mount; Host admin vets source; Security reviews |
| Kubernetes `hostPath` | Reading/editing node files, sockets, or other tenants' data | App/agent requests; Platform enforces deny-by-default |
| Secret/ConfigMap/projected volumes | Sensitive leaks if over-granted; not for arbitrary writes | App design; Platform secret delivery; Security policy |

### 8.2. Read-Write `hostPath` Is Not Blocked by Read-Only Rootfs

```yaml
# FLAW PSEUDOCODE - DO NOT DEPLOY
containers:
  - name: app
    securityContext:
      readOnlyRootFilesystem: true
    volumeMounts:
      - name: host-data
        mountPath: /data
        readOnly: false
volumes:
  - name: host-data
    hostPath:
      path: /srv/shared
      type: Directory
```

Here `readOnlyRootFilesystem` only protects the container's root filesystem; `hostPath` remains a separate writable mount if host ACLs/UIDs permit. Modifying host files **does not change the image digest** and persists after Pod deletion. Redeploying a clean image alone cannot restore tampered host data.

When apps need reads, prefer `readOnly: true`, mount a narrow directory, forbid privileged sockets, and test actual permissions. When writes are needed, design dedicated volumes, UID/GID/ACLs, backups, and auditing.

### 8.3. CSI Does Not Automatically Make an App Safe

A CSI driver mounts and provisions storage for Kubernetes; it does not decide which data an app may read/write or what RPO backups must meet. `fsGroup` helps on some volumes depending on CSI/driver/policy; never run `chmod -R 777` to fix permissions. Division:

- App owns data classification, write paths, schemas/migrations, and business recovery tests.
- Platform/Storage owns drivers, PV/PVC lifecycle, encryption, snapshots, and restore infrastructure.
- Security/Compliance defines retention, ACLs, cryptography, and auditing.
- Vendors fulfill managed storage SLAs under contract, without guaranteeing app data logic.

## 9. Identity and Secrets: Three Distinct Privilege Sets

### 9.1. Namespace, ServiceAccount, and Linux UID/GID Are Not Interchangeable

| Identity | Corresponding Privileges | Protected By |
|---|---|---|
| **Container Linux UID/GID** | Filesystem, processes, and certain kernel permissions | App `securityContext`, OCI runtime/kernel/LSM, host ACLs |
| **Kubernetes ServiceAccount** | Kubernetes API calls per RBAC | Kubernetes API auth, RoleBindings/ClusterRoleBindings, token mounts |
| **Cloud IAM / workload identity** | Cloud resources/APIs | IAM/federation, cloud metadata/credential agents, provider |
| **Registry robot / publisher identity** | Pull/push/delete OCI artifacts | Registry auth, token scopes, and release policies |
| **CI signing / workflow identity** | Artifact signing and release provenance | CI OIDC, signers/trust roots, approvals, and auditing |

A UID 10001 process can still call the Kubernetes API if it reads a mounted ServiceAccount token with broad RBAC; non-root does not shrink RBAC. A Pod with no mounted Kubernetes token can still receive cloud credentials via platform agents/workload identity.

### 9.2. Dividing Secret Responsibilities

- **App:** declares required secrets, never hard-codes or logs them, rotates clients on updates, and requests narrow scopes.
- **Platform:** provides secret delivery, mounts/volumes, secret-manager/KMS integrations, and backup/availability.
- **Security/IAM:** sets issuance/access/revocation policies, auditing, incident runbooks, and secret scanning.
- **Cloud vendor:** provides managed IAM/KMS/Secret Manager; usage/config rights remain under shared responsibility.

**When a secret is discovered inside an image**, App/Release must rebuild and scrub it from source/artifacts; Security/IAM revokes the credential; Registry/Platform can quarantine the artifact and audit pull history. Simply deleting a tag does not revoke already-pulled copies or active sessions.

## 10. Kubernetes API, RBAC, and Multi-Tenant Boundaries

### 10.1. A Namespace Is Not Complete Isolation

Kubernetes namespaces organize resource naming and scope many API objects—they **do not create isolated kernel sandboxes** or stop Pods in namespace A from talking to namespace B. Multi-tenancy requires combining:

- Least-privilege RBAC and independent identity groups.
- Enforced namespace-scoped policies/admission.
- CNI-enforced network segmentation.
- ResourceQuotas/LimitRanges, priority/scheduling controls, and trust-tiered node pools where needed.
- Storage isolation, KMS, secrets, auditing, and backups.
- Runtime hardening restricting `hostNetwork`/`hostPID`/`hostPath`/`privileged`.
- Depending on trust level, separate nodes or compatible sandbox runtimes.

### 10.2. Pod Security Admission and Policy Engines

Pod Security Admission (PSA) provides `privileged`, `baseline`, and `restricted` levels with namespace modes `enforce`, `audit`, and `warn`. **Setting `warn`/`audit` alone does not block dangerous Pods.**

| Task | Role |
|---|---|
| Define Pod Security standards and exceptions | Security + Platform |
| Configure PSA labels/controllers on namespaces | Platform |
| Update PodSpecs to satisfy Restricted | App/Release |
| Verify apply/admission and negative tests | App + Platform; Security reviews results |
| Govern policy-as-code, exceptions, and expirations | Security/Platform per process |

Never assume PSA Restricted handles enterprise rules such as egress FQDNs, fixed UID ranges, image provenance, workload IAM, or Secret access; supplemental policy engines and testing may be needed.

### 10.3. Runtime Sockets: Why This Is an Infrastructure Privilege

Unix sockets like `/run/containerd/containerd.sock` or `/run/crio/crio.sock` let permitted clients talk to the runtime daemon with major impact on containers and nodes. Mounting a socket into a Pod—even with `readOnly: true`—**does not make the API read-only**, as processes can still send control requests over the socket.

- Apps must never mount the socket just to “list containers” when lower-privilege APIs/agents exist.
- Platform manages socket permissions, node access, patching, and observability agents.
- Security reviews `privileged`/`hostPath` exceptions, access alerts, and response workflows.
- Operators never manually delete CRI objects on production to fix incidents without approval and rollback.

## 11. Handoff Points in Incident Response

### 11.1. Classifying by **Root Cause** and **Fix Location**

| Scenario | Initial Triage Lead | Collaborating Teams | What to Check |
|---|---|---|---|
| App dependency CVE in image | App/release | Security, base-image owner | SBOM, package distro advisory, image digest |
| Node kernel/CRI CVE | Platform/node SRE | Security, vendor | Node image/kernel/runtime versions and patch status |
| Overly broad Kubernetes SA RBAC | IAM/Platform | App, Security | RoleBindings, token exposure, and API audit |
| Validly signed image pushed improperly | Registry/release + Security | Platform | Signer identity, issuer, CI release, and registry audit |
| Pod admitted `privileged` against policy | Platform + Security | App | Admission mode, PodSpec, controller templates, exceptions |
| CNI failed to block egress | Platform/network | App, Security | NetworkPolicy selection, datapath, and live traffic |
| App SSRF reaching metadata | App + Platform | Cloud IAM, Security | URL logic, routes, role rights, and cloud audit |
| PVC mount failure or missing data | Storage/Platform | App/data owner | CSI, ACLs, RPO/RTO, backups, and app integrity |
| Runtime socket/`hostPath` exposed | Platform + Security | App/agent owner | Host logs, PodSpec, node containment, and evidence |
| Node `NotReady` during runtime rollout | Platform | App/SRE, vendor | Kubelet/CRI, cgroups, CNI/CSI, node conditions |

### 11.2. Coordination Workflow

```mermaid
flowchart TD
    A["Alert / incident"] --> B{"Classify: artifact, app, Kubernetes API, node, or cloud?"}
    B --> C["Assign incident commander"]
    C --> D["App owner: code, image, user behavior"]
    C --> E["Platform: node, CRI, CNI, CSI, cluster policy"]
    C --> F["Security/IAM: identities, detection, scope, revocation"]
    C --> G["Vendor: managed platform if relevant"]
    D --> H["Correlate timestamps, Pod UID, digest, node, identity"]
    E --> H
    F --> H
    G --> H
    H --> I["Approved containment + recovery"]
    I --> J["Validate end-to-end and update RACI"]
```

**Never assume every Pod failure is Platform's fault, or every image CVE belongs solely to App.** Initial triage routes to the party with matching access and visibility, expanding as evidence arrives. Never wait for ownership debates to finish before revoking a leaked credential.

### 11.3. Cross-Layer Evidence to Correlate

- **Application:** source revision, release ID, request ID, app logs, dependencies/SBOM.
- **Image/registry:** repository, tag, immutable digest, signatures, provenance, pull/push audit.
- **Kubernetes:** namespace, Pod UID, `nodeName`, ServiceAccount, `securityContext`, Events, Pod `imageID`.
- **Node/runtime:** kubelet, CRI/containerd/CRI-O, kernel audit, mount/network namespaces, and cgroups.
- **Network/storage:** CNI verdicts, DNS, NetworkPolicy, CSI/PVCs, volume snapshots, file integrity.
- **Cloud/IAM:** roles, sessions, API audits, IMDS/workload identity config, KMS events.
- **Coordination:** UTC timeline, owners, approvals, containment, recovery/rollback, residual risks.

Never put tokens, secrets, or raw credential-bearing runtime inspect output into tickets. Store evidence in restricted vaults and share minimal redacted fields.

## 12. Exercise A — Checking Responsibility Boundaries (Read-Only)

**Objective:** use the **read-only** Kubernetes API to distinguish workload configuration from platform evidence. Requires no node root or CRI socket.

**Prerequisites:** an observable lab/staging cluster, admin workstation with `kubectl` and `jq`. If RBAC denies listing Nodes or multiple namespaces, stay within granted scope and document limits—never ask for `cluster-admin` just for a lab.

### 12.1. Node Runtimes and Ready State

```bash
kubectl get nodes -o json | jq -r '
  .items[]
  | [
      .metadata.name,
      (.status.nodeInfo.containerRuntimeVersion // "unknown"),
      (.status.nodeInfo.kubeletVersion // "unknown"),
      ([.status.conditions[]?
        | select(.type == "Ready") | .status][0] // "Unknown")
    ]
  | @tsv
'
```

This is the starting point for **Platform/node SRE**. Runtime version and Node Ready do not prove the kernel is fully patched or that Pod images are signed.

### 12.2. Inspect All Containers in Each Pod

```bash
ns="app-lab"

kubectl -n "$ns" get pods -o json | jq -r '
  .items[] as $p
  | (
      ($p.spec.containers // [])
      + ($p.spec.initContainers // [])
      + ($p.spec.ephemeralContainers // [])
    )[] as $c
  | [
      $p.metadata.name,
      $c.name,
      ($c.securityContext.runAsUser
       // $p.spec.securityContext.runAsUser
       // "unset"),
      (if ($c.securityContext // {}) | has("privileged")
       then ($c.securityContext.privileged | tostring)
       else "unset" end),
      (if ($c.securityContext // {}) | has("allowPrivilegeEscalation")
       then ($c.securityContext.allowPrivilegeEscalation | tostring)
       else "unset" end)
    ]
  | @tsv
'
```

Replace the namespace with an authorized one. `unset` only means not declared in those fields; it does not prove whether the container runs root or non-root. Check image `USER`, Pod-level defaults, admission mutations, and live process state if needed.

### 12.3. Inspect `hostPath` per Container

```bash
kubectl -n "$ns" get pods -o json | jq -r '
  .items[] as $p
  | ($p.spec.volumes // [])[]
  | select(.hostPath != null) as $v
  | (
      ($p.spec.containers // [])
      + ($p.spec.initContainers // [])
      + ($p.spec.ephemeralContainers // [])
    )[] as $c
  | ($c.volumeMounts // [])[]
  | select(.name == $v.name)
  | [
      $p.metadata.name, $c.name,
      $v.hostPath.path, .mountPath,
      (if has("readOnly") then (.readOnly | tostring)
       else "unset" end)
    ]
  | @tsv
'
```

**Finding handoff:** Developer/agent owner explains why the mount is needed; Platform verifies source permissions and node path; Security evaluates exceptions; teams jointly verify live mounts. Read-only on a Unix socket never makes the daemon API read-only.

### 12.4. Pod UID, `imageID`, and ServiceAccount

```bash
kubectl -n "$ns" get pods -o json | jq -r '
  .items[]
  | [
      .metadata.name, (.metadata.uid // "-"),
      (.spec.nodeName // "UNSCHEDULED"),
      (.spec.serviceAccountName // "default"),
      ([.spec.containers[]?.image] | join(",")),
      ([.status.containerStatuses[]?.imageID] | join(","))
    ]
  | @tsv
'
```

`imageID` can be a platform-specific manifest digest rather than the image index digest; never compare blindly for multi-arch images. ServiceAccount name alone does not reveal RBAC or cloud IAM permissions.

### 12.5. Passing Criteria

| Check | Required Outcome |
|---|---|
| Node inventory | Distinguish image/kubelet/runtime versions and identify maintainer |
| SecurityContext | Read Pod-level defaults and per-container overrides accurately |
| `hostPath` | Locate RW mounts per Pod/container with assigned verifier |
| Image | Record tag/digest/`imageID` and verifier boundaries |
| IAM | Identify ServiceAccounts needing RBAC/cloud IAM follow-up |
| Lab safety | Never modify Nodes, Pods, or Secrets, and never print tokens |

**PASS:** every finding has an action owner and an acceptance reviewer; never declare runtime safe based on “looks right in config.”

## 13. Exercise B — Verifying Pod Security Admission in a Lab Namespace

**Objective:** observe the boundary between **the application proposing a PodSpec** and **the platform enforcing policy**. This exercise tests a dangerous Pod **strictly via server-side dry-run**, without starting a privileged Pod.

**Prerequisites:** a `kind` or isolated lab cluster with permissions to create namespaces and set Pod Security Admission labels. Never alter production/shared namespaces or weaken cluster policies just to force a lab to run.

### 13.1. Namespace with Restricted Enforce

```bash
# Run ONLY on a LAB cluster you control.
kubectl create namespace boundary-lab

kubectl label namespace boundary-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  --overwrite

kubectl get namespace boundary-lab --show-labels
```

Use `--overwrite` only when you just created this namespace; if it already exists, pick another lab namespace rather than overwriting someone else's labels. In production, pin an approved Restricted version so Kubernetes upgrades do not unexpectedly shift policy.

### 13.2. Non-Compliant Pod (Dry-Run Only)

Save as `unsafe-pod.yaml` in the lab directory:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: unsafe-pod
  namespace: boundary-lab
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
```

```bash
kubectl apply --dry-run=server -f unsafe-pod.yaml
```

**Expected:** rejected for failing Restricted, including `privileged: true`. If accepted by the API, **do not apply for real**—investigate PSA config, namespace labels, exemptions, and admission webhooks. Remediation spans both sides: App removes dangerous rights from the manifest, Platform ensures proper enforcement, and Security reviews the baseline.

### 13.3. Reduced-Privilege Pod

Save as `safer-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: safer-pod
  namespace: boundary-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 8Mi
        limits:
          cpu: 50m
          memory: 32Mi
```

```bash
kubectl apply --dry-run=server -f safer-pod.yaml
```

**Expected:** manifest accepted by PSA Restricted in a properly configured lab cluster. Clusters with extra policies on image digests, signatures, registries, quotas, or ResourceLimits may still reject it; never lower protections to make it pass.

To verify the process on a **dedicated lab cluster** once dry-run passes:

```bash
# OPTIONAL, DEDICATED LAB CLUSTER ONLY:
kubectl apply -f safer-pod.yaml
kubectl -n boundary-lab wait \
  --for=condition=Ready pod/safer-pod --timeout=120s

kubectl -n boundary-lab exec safer-pod -- \
  sh -c 'id; grep -E "^(Uid|Gid|CapEff|NoNewPrivs):" /proc/1/status'

kubectl -n boundary-lab delete pod safer-pod --ignore-not-found
```

Passing admission checks **API policy**; runtime process identity and capabilities must be cross-checked separately. If the image lacks `sh`/`grep`, use approved telemetry/debug tools without escalating production rights.

### 13.4. Responsibility Table

| Step | Responsible Team |
|---|---|
| Developer fixes insecure manifest | App/Release |
| Configures and maintains PSA enforcement | Platform |
| Sets baselines, exceptions, and negative tests | Security |
| Post-deploy runtime smoke test | App + Platform |
| Closes finding with evidence | Designated accountable owner |

Delete the namespace **strictly if you created it yourself and are sure no other users' resources exist**:

```bash
# kubectl delete namespace boundary-lab
```

## 14. Exercise C — Classifying Findings with Mock Data

**Objective:** practice assigning owners by root cause and ability to remediate rather than “container” vs. “infra” labels. Offline lab; requires no cloud/cluster access.

**Prerequisites:** Bash and `jq`.

### 14.1. JSONL Dataset

```bash
set -euo pipefail
umask 077
lab_dir="$(mktemp -d)"

cat > "$lab_dir/findings.jsonl" <<'EOF'
{"id":"F01","signal":"app dependency CVE","owner":"app"}
{"id":"F02","signal":"node kernel CVE","owner":"platform"}
{"id":"F03","signal":"privileged Pod admitted","owner":"platform"}
{"id":"F04","signal":"unnecessary hostPath requested","owner":"app"}
{"id":"F05","signal":"CNI failed to enforce egress","owner":"platform"}
{"id":"F06","signal":"workload IAM role too broad","owner":"security"}
{"id":"F07","signal":"release image missing signature","owner":"app"}
{"id":"F08","signal":"CSI backup missing","owner":"platform"}
EOF

wc -l "$lab_dir/findings.jsonl"
```

Expected: **8 findings**. This mapping is hypothetical training data; organizations must define their own RACI.

### 14.2. Group by Owner

```bash
jq -sr '
  group_by(.owner)
  | .[]
  | [
      .[0].owner,
      (length | tostring),
      (map(.id) | join(","))
    ]
  | @tsv
' "$lab_dir/findings.jsonl"
```

Expected output:

```text
app       3   F01,F04,F07
platform  4   F02,F03,F05,F08
security  1   F06
```

F03 belongs to Platform for **failed admission enforcement**, yet App must still remove the `privileged` request and Security must review exceptions. If F07 occurred not because the pipeline forgot to sign, but because signatures were stripped during registry replication, investigation ownership shifts to Platform/Registry; never substitute mock CSV/JSONL outputs for real root-cause analysis.

### 14.3. Clean Up the Lab

```bash
test -n "$lab_dir" && test -d "$lab_dir"
rm -r -- "$lab_dir"
```

## 15. Drill D — SSRF Crossing App/Network/IAM Boundaries

**Facts:** `invoice-preview` accepts external URLs and fetches data. The Pod runs non-root, yet lacks an egress NetworkPolicy. The node cloud role has overly broad read access to object storage; the ServiceAccount has `list secrets` even though the app needs none. An alert flags the Pod attempting to call a link-local address, without yet proving metadata returned credentials.

### 15.1. Roles and Mandatory Questions

| Role | Question That Must Be Answered |
|---|---|
| Developer | Can it accept resource IDs and fixed origins instead of arbitrary URLs? |
| Platform/CNI | Is there a path to the node/metadata? How far does egress policy enforce? |
| Security/IAM | Which excessive rights were granted to the node role and ServiceAccount? |
| Cloud/managed owner | Which IMDS/workload identity protections and limits apply on this node pool? |
| SRE/IR | How do we separate a blocked attempt from confirmed credential misuse? |

### 15.2. Coordinated Plan

1. App fixes URL validation, redirect/DNS handling, or routes fetches through a low-privilege proxy/fetcher.
2. App lists required network flows; Platform/CNI enforces and tests live paths; Security approves scope.
3. IAM assigns a dedicated least-privilege workload role and trims the node role and Kubernetes RBAC.
4. Platform verifies cloud metadata protections and workload identity agents, avoiding blind blocks that break SDKs or system agents.
5. SRE/Security gathers redacted logs, Pod UID, egress verdicts, IAM API audits, and timeline.
6. Test with a mock metadata endpoint—**never call real credential endpoints just to prove denial**.

**Conclusion:** passing non-root and image scans does not cure SSRF; NetworkPolicy YAML does not prove CNI enforcement; workload identity bounds privileges without replacing code fixes. Every control needs its own owner and PASS evidence.

## 16. Drill E — `hostPath` and Warn-Only Policy

**Hypothetical scenario:**

- 10:00 Image is signed and passes the CVE gate.
- 10:20 A sidecar is updated with a read-write `hostPath`.
- 10:30 A host file checksum changes; a node service fails.
- 10:35 Audit shows namespace PSA is set to `warn` only, not `enforce`.
- 10:40 Runtime telemetry logs a UID 0 sidecar process writing the file.
- Who altered the manifest and why `hostPath` was added remain unconfirmed.

### 16.1. Responsibility Surface Analysis

| Finding | Root Cause to Verify | Action |
|---|---|---|
| Image validly signed | Artifact provenance; does not govern runtime mounts | Never conclude the image itself is malware solely because a host file changed |
| Sidecar requested RW `hostPath` | Whether the app/agent genuinely needs it | Remove mount or use a lower-privilege volume |
| PSA set to `warn` only | Platform did not enforce; any exemptions? | Check admission config and enforce appropriately |
| UID 0 wrote host file | Live runtime/mount/ACLs | Preserve evidence and revoke write access |
| Host file lost integrity | Backups/snapshots and blast radius | Restore host data from a clean baseline |
| IAM/RBAC allowed dangerous Pod | Who has deploy and policy-edit rights? | Narrow permissions and audit |

### 16.2. IR Sequence

1. Designate an incident commander; stop further writes per runbook without waiting for blame debates.
2. Preserve GitOps changes, Pod UID, image digest, node, host file hashes, Kubernetes audits, and runtime logs.
3. App/agent owner fixes the manifest and confirms RW `hostPath` is unnecessary.
4. Platform enables PSA `enforce`/`hostPath` policies and checks node permissions and read-write paths.
5. Security assesses exceptions, exposed credentials/sessions, and lateral risk to co-resident workloads.
6. Data/node owner restores clean files, tests dependent services, and monitors file integrity.
7. Re-run negative admission tests and verify runtime state before closing the incident.

**Never simplify to “50% app fault, 50% infra fault.”** There are at least **two distinct control failures** with separate owners: the manifest requested improper privileges, and admission failed to reject it. Each finding needs an action, deadline, evidence, and regression check.

## 17. Managed Kubernetes and Shared Responsibility

A cluster with a managed control plane does not automatically have its worker nodes, CNI, CSI, IAM, and applications protected by the vendor on the cluster owner's behalf.

| Item | Self-Managed | Managed Control Plane | Autopilot / Serverless Nodes |
|---|---|---|---|
| Control-plane patches | Organization | Vendor usually manages | Vendor usually manages |
| Node OS/kernel | Organization | Depends on node group & management mode | Vendor may manage more |
| Kubelet/CRI | Organization | Depends on managed node images/upgrade contract | Vendor usually manages more |
| CNI/NetworkPolicy | Platform | Shared per plugin/provider | Subject to service limits |
| CSI/storage | Platform and storage vendor | Shared | Shared per SLA |
| IAM/ServiceAccounts | Organization | Organization | Organization |
| Image CVEs, SBOM, signing | App/Release | App/Release | App/Release |
| PodSpec, secrets, app data | Organization | Organization | Organization |
| Incident evidence | Organization | Organization + vendor support | Organization + vendor support |

This table is **directional**, not a product-specific contract. Read the actual shared-responsibility model for your EKS/GKE/AKS/managed platform. For example, a managed control plane with self-managed node pools still requires the organization to upgrade node images proactively.

**Verification questions:** who patches runtime/kernel; what node update SLAs apply; who configures PSA and CNI; how do etcd backups differ from app data backups; are host audit logs accessible; who can isolate/reprovision nodes; and who owns data RPO/RTO?

## 18. Exceptions Must Be Narrow, Owned, and Expiring

A log collector occasionally needs to read host logs. That is never justification to allow `privileged`, mount the full rootfs, or mount the runtime socket across all namespaces.

```yaml
# EXCEPTION RECORD TEMPLATE; not an enforceable Kubernetes policy.
exception:
  id: EXC-LOG-042
  workload: node-log-collector
  namespace: system-observability
  serviceAccount: log-collector
  allowedHostPath:
    path: /var/log/approved-service
    readOnly: true
  privileged: false
  reason: "Read approved node log files"
  requestedBy: platform-observability
  riskOwner: security-owner
  expiresAt: "2027-03-01"
  evidence:
    - signed-change-review
    - runtime-mount-verification
    - admission-negative-test
```

Also specify node pool scope, UID/GID/ACLs, and periodic reviews per your live environment. **This record enforces nothing** until integrated into an admission/policy engine and supporting approval workflow.

App/agent owners justify the need; Platform verifies host paths and permissions; Security approves the risk; change approvers sign off; operators review and revoke expired exceptions. Never grant wildcard exceptions across arbitrary Pods.

## 19. Acceptance: Passing Config Checks Does Not Equal Passing Runtime Checks

| Layer | Configuration Check | Effectiveness Check |
|---|---|---|
| Image/build | Dockerfile, scan, SBOM, signer policy | Digest/provenance verification, vulnerability gate |
| Registry | Publisher roles, immutable tag policy | Push/pull audit, reject untrusted publishers |
| Admission | PSA enforce, signature policies | Positive + negative server-side admission tests |
| Container runtime | `runAsNonRoot`, caps, seccomp, RO rootfs | Live UID/GID, `CapEff`, `NoNewPrivs`, mount flags |
| CNI/network | Egress policies, DNS/proxy configs | Live traffic allow/deny on real CNI, not API objects alone |
| Storage | `hostPath` restrictions, PVC/CSI encryption | Safe write-deny tests, ACLs, and restore rehearsals |
| IAM | RBAC, cloud workload roles, key policies | Authorization tests and cloud audits |
| Node | Kubelet/CRI/kernel patch baseline | Node inventory, advisory match, runtime health |
| Monitoring | Log/event rules, SIEM pipelines | Synthetic detections, ingest latency, and on-call |
| Recovery | RPO/RTO and runbooks | Backup integrity, restore drills, and app validation |

A production release should pass **artifact gates, workload gates, platform gates, end-to-end runtime gates, and recovery readiness**. Never use an image scan report as a substitute for NetworkPolicy, node patching, or PVC recovery evidence.

## 20. Pre-Production Responsibility Partition Checklist

Use this checklist during architecture reviews or application handoffs to Kubernetes. Never treat a checked box as evidence without matching documentation or test output.

- [ ] Every control from source/build, registry, admission, Pod, CRI, kernel, CNI, CSI to IAM/cloud has an owner, accountable lead, and verifier.
- [ ] Approved RACI exists, never assigning “everyone” across all actions.
- [ ] Developer/Release manages Dockerfiles, dependencies, SBOMs, provenance, image digests, and in-image vulnerabilities.
- [ ] Platform manages runtime/node image/kernel patches, kubelet/CRI compatibility, and canary upgrades.
- [ ] Registry publisher permissions, signature trust roots, and admission gates have clear owners.
- [ ] PodSpecs reviewed across init/sidecar/ephemeral containers; no unneeded `privileged`/`hostPath`.
- [ ] Pod Security Admission runs in **`enforce`** mode with positive/negative tests.
- [ ] Custom image policies tested to reject untrusted signers/unsigned digests with audited results.
- [ ] Live processes checked for UID/GID, supplementary groups, `CapEff`, and `NoNewPrivs` where runtime supports.
- [ ] Seccomp/AppArmor/SELinux, read-only rootfs, capabilities, and mounts verified at runtime.
- [ ] Runtime/containerd/CRI-O/Docker sockets never exposed to normal workloads; exceptions governed.
- [ ] Apps declare needed ingress/egress; Platform/CNI tests allow/deny on the live datapath.
- [ ] `hostNetwork`/link-local/metadata service and CNI exceptions evaluated rather than relying solely on NetworkPolicy YAML.
- [ ] Workload identity separated from node roles; Kubernetes RBAC and cloud IAM follow least privilege.
- [ ] Secrets kept out of images, repos, CLI args/logs, and tickets; rotation/revocation procedures exist.
- [ ] PVCs/CSI/`hostPath` have ACLs, encryption, backups, restore plans, and data owners.
- [ ] Application data has its own documented RPO/RTO; infra backups do not replace app restore verification.
- [ ] App, registry, Kubernetes, CNI/CSI, node, and cloud IAM logs have appropriate retention and read ACLs.
- [ ] Incidents have a designated coordinator, escalation channels, and per-layer containment authority.
- [ ] Node/kernel patching workflows are distinct from image rebuilds, both under change management.
- [ ] Managed Kubernetes shared responsibility checked against exact active services and node modes.
- [ ] Exceptions scoped by namespace/ServiceAccount/node/path/action with owner, expiry, audit, and revocation.
- [ ] Zero control gaps between “what App declared” and “what Platform enforced”; two-sided evidence exists.
- [ ] Release gate requires artifact, workload, platform, runtime, and recovery checks to pass together.

### 20.1. Handoff Decision Record Template

```text
Workload: <deployment / namespace>
Environment: <cluster / node pool / region>
Image digest: sha256:<approved digest>
App owner / release owner: <team>
Platform owner: <team>
Security / IAM owner: <team>
Data owner: <team>
Provider responsibility reference: <document + version>

Artifact/SBOM/signature gate: PASS/FAIL + evidence
Pod Security Admission: PASS/FAIL + negative test
Pod runtime verification: PASS/FAIL + UID/GID/caps evidence
CNI/egress enforcement: PASS/FAIL + network test
RBAC/workload IAM: PASS/FAIL + policy audit
Storage/backups/RPO/RTO: PASS/FAIL + restore test
Node CRI/kernel baseline: PASS/FAIL + inventory
Monitoring/IR handoff: PASS/FAIL + on-call

Exceptions: <scope, owner, approval, expiry>
Residual risks: <owner, mitigation, due date>
Decision: APPROVE / BLOCK / CONDITIONAL
Approved at UTC: <timestamp>
```

Never include credentials or sensitive data in the record. If `CONDITIONAL`, state clearly why the exception is accepted, who owns the risk, and the expiration criteria.

## 21. Common Misconceptions

**“Every error inside a Pod is the Developer's fault.”** False. Kubelet/CRI, CNI, CSI, kernel, cloud IAM, or admission may be at fault; App owns the product yet normally lacks permission to fix nodes.

**“Any tampered file on the host is Platform's fault.”** Incomplete. The PodSpec may have requested RW `hostPath`; App must drop invalid requests and Platform must enforce and restore the host.

**“Security does all the hardening.”** False. Security sets baselines, governs risk, policies, and coordination; App and Platform implement controls within their respective domains.

**“A signed, scan-passing image means the workload is safe.”** Insufficient. Misconfigured `privileged`, `hostPath`, IAM, or CNI still creates major exposure.

**“A Namespace is a strong sandbox like a separate VM.”** No. Namespaces scope APIs/resources and do not automatically isolate networking, kernels, or storage.

**“RBAC controls PVC file read permissions inside a container.”** Not directly. RBAC governs Kubernetes API authorization; filesystems depend on UID/GID, ACLs, mounts, CSI, and the kernel.

**“Once the API accepts a NetworkPolicy, the CNI blocks traffic.”** No. Verify CNI support, policy selectors, and live traffic including link-local/node exceptions.

**“Managed cluster means the vendor patches all nodes and owns image CVEs.”** No. Check node modes/SLAs; workloads and images usually remain the organization's duty.

**“`runAsNonRoot` guarantees no special privileges.”** No. Processes may hold capabilities, supplementary groups, or host mounts; inspect actual runtime state.

**“`readOnlyRootFilesystem` makes all volumes read-only.”** No. `hostPath`, PVCs, and `emptyDir` carry independent mount flags.

**“A `:ro` runtime socket mount allows only inspection.”** False. Unix sockets still accept mutating admin calls if the client has connection rights.

**“Rebuilding the image patches a kernel/CRI CVE.”** False. Node images/runtimes must be patched or reprovisioned per runbook.

**“CC'ing multiple people on a ticket means there is an Accountable owner.”** No. You need a designated decision-maker, deadline, and concrete acceptance evidence.

**“Running one healthy test Pod proves the cluster is secure.”** No. Negative policy tests, CNI/CSI, node pools, admission, IAM, and recovery must all be verified.

## 22. Self-Check Questions and Answers

1. Why divide responsibility by declarer, enforcer, and verifier rather than file location?
2. Who fixes dependency CVEs inside an image?
3. Who handles kernel/CRI vulnerabilities on worker nodes?
4. A developer declares `runAsNonRoot`; which components enforce the actual UID?
5. Why do image signatures not replace Pod Security Admission?
6. Does `PodSecurityAdmission warn` block Pods violating Restricted?
7. Why does Node `Ready=True` not prove workload security PASS?
8. If a NetworkPolicy exists yet egress stays open, which teams must investigate?
9. Why does a namespace not stop traffic to another namespace automatically?
10. How do ServiceAccount RBAC and cloud IAM workload roles differ?
11. Does UID 10001 prevent SSRF by itself?
12. When RW `hostPath` appears in a Pod, which roles must engage?
13. Does a read-only root filesystem automatically make a RW `hostPath` mount read-only?
14. Does mounting the Docker/containerd socket `:ro` guarantee inspect-only access?
15. If infra backups meet their SLO yet app data fails to restore, who is responsible?
16. Why do both App and Platform need negative admission tests?
17. If a server-side dry-run of a `privileged` Pod succeeds, what must be checked?
18. When an image scanner reports package CVEs while the node runtime also has CVEs, how should both be handled?
19. In a managed cluster, which duties normally remain with the workload owner?
20. What limits and governance fields should a `hostPath` exception contain?
21. During an incident investigation, which identifiers should be correlated?
22. Can you conclude credentials leaked solely because a Pod attempted to call cloud metadata?
23. If the app fixed URL validation yet the CNI still fails to enforce egress, can the SSRF finding be closed?
24. What is required to certify end-to-end release security?

**Suggested Answers:**

1. Declaration and enforcement sit across different teams; actionable, measurable ownership is required.
2. App/Release, coordinating with Security and base-image owners.
3. Platform/Node SRE or the vendor under node management contracts.
4. Kubelet/CRI/OCI runtime/Linux kernel per configuration.
5. Signatures verify artifacts; admission governs Pod policies and deployment permissions.
6. No; `warn` emits warnings, unlike `enforce`.
7. Nodes can still face app CVEs, broad IAM, broken CNI/CSI, `privileged`/`hostPath`, and misconfigurations.
8. Platform/CNI owners, collaborating with App (flow policies) and Security.
9. A namespace is not a firewall; CNI segmentation and runtime controls are needed.
10. One grants Kubernetes API permissions; the other grants cloud resource/API permissions.
11. No; network egress and fetcher policies govern outbound requests.
12. App/agent owner, Platform/node, Security, and data owners if the host was impacted.
13. No; individual mounts have separate flags.
14. No; a read-only filesystem mount does not restrict socket API methods.
15. App/data owners define/test business RPO/RTO and Platform/Storage runs restore infra; close the gap between them.
16. One side fixes PodSpecs while the other proves enforcement blocks bypasses.
17. PSA enablement, labels, exemptions, version, policy engine, and admission scope.
18. Rebuild images and patch nodes/runtimes in parallel, coordinating deadlines, risk, and security.
19. Images, PodSpecs, RBAC/IAM, and data protection per shared responsibility.
20. Exact path, namespace/SA/node, access mode, owner, approval, expiration, auditing, and tests.
21. Pod UID, image digest, `nodeName`, namespace, ServiceAccount/role, request ID, and UTC timestamp.
22. Not yet; check evidence of responses, credential/session usage, and cloud audits.
23. Not completely if the risk model requires egress enforcement; both layers must be proven.
24. Artifact, workload, platform, runtime, network/storage/IAM, and recovery controls must all pass.

## 23. Official References

Consult policies matching your live Kubernetes/cloud/runtime versions:

- [Kubernetes — Cluster Architecture](https://kubernetes.io/docs/concepts/architecture/) — Control plane, kubelet, and node responsibilities.
- [Kubernetes — Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/) — CRI/kubelet boundary.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — Enforce/warn/audit and namespace labels.
- [Kubernetes — Configure Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — Runtime UID/GID/caps/seccomp.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Isolation semantics and CNI.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Kubernetes API authorization.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Cluster workload identities.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — `hostPath`, `emptyDir`, PVCs.
- [Kubernetes — Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API auditing/forensics.
- [Docker — Build Best Practices](https://docs.docker.com/build/building/best-practices/) — Image build hygiene.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — Image digests and OCI artifacts.
- [Sigstore](https://docs.sigstore.dev/) — Image signing, identities, and provenance.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — Multi-layered hardening.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — Application Container Security Guide.
- [CIS Kubernetes Benchmark](https://www.cisecurity.org/benchmark/kubernetes) — Versioned security baseline auditing.
- [AWS Shared Responsibility Model](https://aws.amazon.com/compliance/shared-responsibility-model/) — Customer vs. cloud provider responsibilities.
- [Azure Shared Responsibility](https://learn.microsoft.com/en-us/azure/security/fundamentals/shared-responsibility) — Management scopes in Azure.
- [Google Cloud Shared Responsibility](https://cloud.google.com/architecture/framework/security/shared-responsibility-shared-fate) — Shared responsibility/shared fate.

**Takeaway:** Container security does not end at the image, nor does infrastructure security begin only when a Pod is scheduled. **App owns requirements and artifacts; Platform operates the execution layer; Security/IAM sets limits and verifies; vendors deliver managed portions under contract.** Clear responsibility means **every control has an owner, every handoff has evidence, and every incident has a cross-layer runbook**, rather than shifting blame back and forth between teams.
