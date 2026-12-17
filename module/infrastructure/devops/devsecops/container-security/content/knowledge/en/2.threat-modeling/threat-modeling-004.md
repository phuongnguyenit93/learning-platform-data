# Attack Surface of Images, Registries, Runtime, and Hosts

Containers enable consistent packaging and deployment of applications, yet a workload never exists in isolation: an image is built from source code and dependencies, transferred through a registry, orchestrated by Kubernetes, and ultimately executed by a container runtime on a host. Each stage has its own **interfaces**, **identities**, **access permissions**, **data**, and **trust boundaries**. An attacker can start at one stage and leverage configurations or privileges at another stage to reach their objective.

Within the **Threat Modeling** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module, this lesson guides identifying and analyzing the attack surface across four layers: **image → registry → runtime → host**. This serves as the foundation for deciding where to apply image hardening, vulnerability scanning, SBOMs, registry protection, Linux privilege restrictions, secrets management, Pod/Kubernetes policies, runtime monitoring, and incident response. The goal of threat modeling is to pinpoint *what can be affected, which preconditions make an attack path viable, and what the consequences are*, then gather evidence to test those assumptions.

## Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish between **assets**, **attack surface**, **entry points**, **vulnerabilities**, **attack paths**, **trust boundaries**, and **risk**.
2. Identify exposure points to untrusted entities across images, registries, runtime, and hosts; specify identities and privileges at each point.
3. Describe cross-layer attack paths, such as from CI/registry to the cluster, or from an application inside a Pod to host resources.
4. Apply STRIDE or questions framed around confidentiality, integrity, and availability to formulate verifiable threat hypotheses.
5. Safely collect configuration evidence and build an **attack surface register** with owners, priorities, and control plans.

## 1. Understanding the Attack Surface Correctly

An **attack surface** is the set of interfaces, resources, and mechanisms through which a principal can interact with a system to impact the confidentiality, integrity, or availability of assets. Not every component in the attack surface currently contains a vulnerability.

Concepts that are frequently confused:

| Concept | Defining question | Example in container systems |
| --- | --- | --- |
| **Asset** | What needs protection? | Production images, registry tokens, order data, kubelet credentials |
| **Attack surface** | Where can assets or related privileges be acted upon? | Registry API, Pod HTTP endpoints, runtime sockets, `hostPath` mounts |
| **Entry point** | Where can a subject initiate interaction? | Public API, CI webhook, registry login, admin endpoints |
| **Trust boundary** | Where do identity, privilege, or governance handoffs occur? | CI → registry; registry → cluster; Pod → node; Pod → cloud API |
| **Vulnerability / misconfiguration** | What weakness allows bypassing security assumptions? | Over-privileged token; application RCE bug; Pod running privileged |
| **Attack path** | Which conditional steps link an entry point to a target asset? | Compromise CI credential → push image → workload deploys image → access secrets |
| **Risk** | What are the likelihood and consequences in the real context? | Loss of release integrity; customer data leakage; node compromise |

**Example:** Port `443/TCP` on a registry is an exposure point. An open port is not automatically a vulnerability; risk depends on authentication, authorization, protocol, token management, artifact update rules, and deployment workflows. Similarly, running a process as `root` inside a container **does not equate to compromising the host**; however, it can amplify impact when combined with kernel privileges, mounts, or other vulnerabilities.

A solid threat model statement must specify **preconditions** and **consequences**, such as:

> If a compromised CI account has push access to a production repository, and the cluster automatically deploys a tag that this account is allowed to update, then an attacker can introduce unapproved artifacts into the workload.

This statement **does not claim an incident has occurred**. It identifies the preconditions to verify: token permissions, release mechanics, tag rules, digests, and provenance checks at deploy time.

### 1.1. Distinguishing the Four Layers and Their Scopes

| Layer | What it contains | Core concerns |
| --- | --- | --- |
| **Image** | Manifests, layers, filesystem, binaries, packages, default config, build metadata | **Content and provenance:** what code runs, are secrets/weaknesses packaged inside? |
| **Registry** | Repositories, tags/digests, pull/push/delete APIs, policies, tokens, metadata, replication | **Distribution and publishing rights:** who can upload, swap, delete, or fetch artifacts? |
| **Runtime** | Container processes, namespaces, capabilities, Pod spec, network, mounts, active identities and secrets | **Execution-time privileges:** what does the application interact with, and where can it reach? |
| **Host** | Kernel, node OS, kubelet, container runtime daemon/CRI, sockets, filesystem, devices, host credentials | **Host boundary:** if an actor reaches the host, which workloads are affected? |

The layers are related but do not substitute for one another: **a clean image scan does not prove Pod configuration is secure**; **an unprivileged Pod does not prove the registry is protected**; **a valid registry signature does not automatically fix application vulnerabilities**.

## 2. Mapping the Supply Chain and Trust Boundaries

Consider a hypothetical example: developers push code to Git; CI builds the `orders-api` image, generates an SBOM, and pushes to a registry; a pipeline deploys the image to Kubernetes; Pods serve HTTP and call a database. The cluster runs on Linux nodes.

~~~mermaid
flowchart LR
    DEV["Developer / Git"] --> BUILD["CI / builder"]
    DEP["Base image / dependencies"] --> BUILD
    BUILD -->|"push + metadata"| REG["Registry"]
    REG -->|"pull artifact"| K8S["Kubernetes / admission"]
    K8S -->|"create Pod"| RUN["Workload / container"]
    CLIENT["Client / API"] --> RUN
    RUN --> DB["Database / secrets / APIs"]
    RUN --> HOST["Node / runtime / kernel"]
    HOST --> CLOUD["Node IAM / cloud services"]
    MON["Monitoring / audit"] --- K8S
    MON --- RUN
    MON --- HOST
    classDef trust fill:#f4f6ff,stroke:#6676a8,stroke-dasharray: 6 4
    class BUILD,REG,K8S,RUN,HOST trust
~~~

Paths capable of transferring **trust or privileges** should be included in the model:

1. **Developer → CI:** from code-edit rights to executing build tasks and using release credentials.
2. **Dependencies/base image → builder:** from externally or externally-team-controlled content into organizational artifacts.
3. **CI → registry:** from pipeline rights to creating, modifying, or deleting distributable artifacts.
4. **Registry → cluster:** from a stored artifact to **executable code** on production infrastructure.
5. **Application/Internet → runtime:** from untrusted data or requests to a process holding data-read and service-call privileges.
6. **Container → host/API/cloud:** from workload privileges to broader-impact resources if tokens, mounts, or isolation flaws exist.

When modeling a real system, add secondary paths such as registry mirrors, build caches, artifact signing services, GitOps controllers, admission webhooks, service meshes, log pipelines, backups, and node pools. **Unmapped paths can still exist**; reconcile against configurations, operational diagrams, and owners.

## 3. Image Layer: Packaged Content and Code Provenance

Images are assembled by a builder from a Dockerfile/Containerfile, build context, base image, packages, source code, scripts, and externally fetched components. Images can harbor exploitable software, planted malware, insecure defaults, or accidentally packaged secrets.

### 3.1. Exposure Points to Inventory

| Exposure point | Risk-creating conditions | Potential consequences | Evidence to inspect |
| --- | --- | --- | --- |
| **Base image** | Unclear publisher, untrusted source, mutable tag, unmaintained base image | Pulls in unwanted libraries/behavior, hinders origin tracing | `FROM`, digest, image source, update mechanism |
| **Dependencies** | Packages from uncontrolled repos, typosquatting, compromised releases, unresolved CVEs | Runs untrusted dependency code or vulnerable libraries | Lockfiles, SBOMs, package sources, scan reports |
| **Dockerfile/build scripts** | Fetching and executing network content at build time; broad build rights | Code execution on runner or image built with wrong contents | `RUN`, `ADD`, download URLs, CI policy |
| **Build context and cache** | Copying `.env`, keys, internal files into context/layers or shared caches | Credential/data leakage when artifacts or caches are accessed | `.dockerignore`, Dockerfile, cache type, read permissions |
| **Image layers and metadata** | Secret COPYed then deleted in a later layer; tokens printed in build history/logs | Secret remains in prior layers/metadata or logs | Layer inspection, history, sanitized build logs |
| **Default executables/config** | Process running as root, unneeded debug tools, overly writable files | Increases post-compromise abuse options | `USER`, `ENTRYPOINT`, `CMD`, permissions, package inventory |
| **Image provenance** | Unknown origin or inability to verify against an approved build | Hard to distinguish forged artifacts or out-of-band builds | Digest, signatures, attestations, build identity |

A `.dockerignore` file reduces data entering the build context; **it cannot fix secrets already committed to Git** and does not control leaks via scripts or logs. Likewise, deleting a sensitive file in a later layer **does not remove it from earlier layers**.

Instructions like `RUN curl ... | sh`, fetching artifacts from dynamic URLs, or installing unpinned packages extend your dependency chain to external servers and content. Not all such commands are vulnerabilities, yet **whoever controls the executed content** must appear in the threat model.

### 3.2. How Tags, Digests, SBOMs, and Scans Help

- **Tags** are convenient reference names (e.g., `v2.3.1` or `stable`). Depending on registry configuration and policy, tags can be reassigned; never assume a tag is immutable by default.
- **Digests** (e.g., `sha256:...`) identify artifact content when verified against the exact manifest. Pinning digests prevents silent tag swaps, yet **does not prove an image is clean or built by a trusted party**.
- **SBOMs** list software components recorded in a build, aiding impact lookup when new advisories emerge. An SBOM does not guarantee detecting all malware, dynamic dependencies, or operational hazards.
- **Vulnerability scanning** flags weaknesses known to the tool/database. Results depend on scan timing, coverage, configuration, actual exploitability, and triage. “Zero CVEs reported” does not mean “zero attack paths”.
- **Signatures/provenance/attestations** bind artifacts to a publishing identity, build metadata, or declared workflow. Security value depends on **enforcing verification along the deployment path**, binding the publisher identity, and protecting signing systems/keys.

To reduce image-layer risk, consider choosing maintained base image sources; pinning dependencies per policy; keeping build contexts small; using proper build secret mechanisms; separating build and runtime via multi-stage builds where suitable; omitting unneeded runtime tools; running as an unprivileged identity if supported; generating SBOMs and provenance evidence; and scanning on changes and new advisories.

### 3.3. Illustrative Dockerfile Example

The snippet below emphasizes separating the build environment from runtime and executing under an unprivileged UID. **This is a hypothetical example**; adjust application paths, CA certificates, write permissions, and **pin a verified base image digest** for real systems.

~~~dockerfile
# Illustrative: in production, select and pin base images by trusted digest.
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/orders-api ./cmd/orders-api

FROM scratch
COPY --from=build /out/orders-api /orders-api
USER 10001:10001
ENTRYPOINT ["/orders-api"]
~~~

**Items to verify:** is `scratch` suitable for this static binary? Does the app need CA certificates, timezone data, or temp files? Does the build job access secrets at any step? Are CI push permissions restricted to the right repository? Is the final binary traced back to approved source, SBOM, and digest?

Adding `USER 10001` reduces default container privileges, yet effective workload privileges also depend on `securityContext`, mounts, capabilities, user namespaces, and node permissions. Image hardening is one layer in defense in depth.

## 4. Registry Layer: Artifact Distribution Rights Can Become Code Execution Rights

A container registry stores and distributes images and metadata. Its attack surface spans network APIs, login endpoints, credentials, repository permissions, tag/digest operations, admin UIs, replication, webhooks, mirrors, and retention policies.

**What makes registries distinct:** an account authorized solely to write to a repository trusted by the cluster can create massive impact even without Kubernetes admin rights. If deployment pipelines automatically trust registry contents, **artifact push rights can translate into control over production code**.

### 4.1. Breaking Down Permissions and Abusable Actions

| Action / surface | Key questions | Risk without controls |
| --- | --- | --- |
| **Authentication** | Who logs in? Where do tokens live, how long do they live, can they be revoked? | Leaked credentials grant valid-identity access |
| **Pull** | Which images are pulled publicly, internally, or per namespace/tenant? | Exposure of private images, metadata, dependencies |
| **Push** | Who can write to production repos/tags? Are CI and developers separated? | Unauthorized image releases, replacing intended artifacts |
| **Tag management** | Can tags be mutated post-release? Are digests pinned at deploy? | A tag silently points to different content unnoticed |
| **Delete/retention** | Who can delete images/digests or alter lifecycle rules? | Unavailability during pulls, rollbacks, or investigations |
| **Admin/API/webhooks** | Are admin accounts and endpoints network- and privilege-restricted? | Policy tampering, privilege grants, distribution outage |
| **Replication/mirrors/caches** | Where are artifacts and tokens replicated, and who administers them? | Expanded exposure surface, stale data lingering across locations |
| **Metadata/signatures** | Where are SBOMs, signatures, and provenance stored and how are they verified? | Deployers cannot tell approved artifacts from unknown ones |

A pull-only **robot account** does not need push/delete permissions. A build pipeline needs no registry admin rights if it only publishes to one repository. Separate build, release, scanner, runtime pull, and administrator identities; document **permission scopes, token storage, lifetimes, and rotation owners**.

### 4.2. Typical Attack Paths

**Path A — Manipulating release artifacts.** An attacker compromises a credential with push access, publishes an unapproved image, or retargets a tag used by deployment pipelines. Preconditions to inspect: write rights, tag rules, digest selection, signature/provenance verification, and GitOps/CD behavior.

**Path B — Information disclosure via pulls/metadata.** Repositories or metadata endpoints have overly broad read access; private images or SBOMs revealing internal packages are accessed out of scope. Preconditions: public/private visibility, access policies, and actual artifact contents.

**Path C — Availability disruption.** Deleting images or disrupting the registry prevents new Pods from pulling, especially when nodes lack cached images or during scaling/rollouts. Preconditions: retention/delete policies, repository replication, caching, recovery capabilities, and rollback plans.

**Path D — Trust substitution.** Signatures exist yet the cluster fails to verify them; or verification checks signature validity without binding the expected identity, repository, and release workflow. Merely having a signature file does not stop unauthorized images.

### 4.3. Multi-Layered Registry Protection

1. **Secure transport:** enforce valid TLS for clients/registry and protect administrative endpoints.
2. **Least privilege:** restrict pull/push/delete by repository, environment, identity, and actual need; avoid shared high-privilege tokens.
3. **Credential lifecycle:** prefer short-lived/federated credentials where supported; protect CI secrets; maintain rotation/revocation and audit processes.
4. **Artifact integrity:** consider tag immutability, digest pinning, signing, and provenance checks at deployment gates.
5. **Availability:** maintain retention sufficient for rollbacks, appropriate backup/replication, restore drills, and pull-failure monitoring.
6. **Monitoring:** track anomalous logins, out-of-band pushes to production repos, tag changes, artifact deletions, permission changes, auth failures, and pull spikes.

Do not conflate **registry authentication** with **Kubernetes admission**. The registry controls who can act on artifacts; admission or deployment policies decide which artifacts may run on the cluster. Controls are needed on both sides of this boundary.

## 5. Runtime Layer: Container Processes Interacting with the Running System

Runtime is where an image becomes a process allocated CPU, memory, network, filesystem, and identity. In Kubernetes, the Pod spec, ServiceAccount, admission, CNI, volumes, and Linux settings govern real interaction capabilities. At this layer, the attack surface can expand from an HTTP app to sensitive data and cluster control systems.

### 5.1. Exposure Points by Category

| Runtime category | Targetable points | Conditions worth investigating |
| --- | --- | --- |
| **Application/API** | HTTP, gRPC, queue consumers, file parsers, webhooks | Untrusted input, app bugs, exposed admin functions |
| **Process and identity** | UID/GID, capabilities, `allowPrivilegeEscalation`, setuid binaries | Processes running with excessive privileges |
| **Kernel interface** | System calls, namespaces, procfs/sysfs, devices | Unrestricted syscalls, unnecessary capabilities or device access |
| **Filesystem/mounts** | Writable root filesystem, `emptyDir`, PVCs, `hostPath`, runtime sockets | Ability to overwrite files, read other data, or touch host resources |
| **Network** | Ingress, egress, DNS, internal APIs, metadata services | Workload communicating with out-of-scope destinations |
| **Workload identity** | ServiceAccount tokens, cloud workload identity, mounted/env credentials | Tokens present and granted broader rights than needed |
| **Control plane/API** | Kubernetes API, CRDs/controllers, admission, exec/debug rights | Identity able to modify resources, create Pods, or read secrets |
| **Availability** | CPU/memory, forked processes, I/O, storage quotas | One Pod exhausting shared resources or disrupting services |
| **Observability** | stdout/stderr, traces, audit events, debug/session dumps | Sensitive data written to channels readable by many users |

Pod privileges and application privileges are **two separate layers**. A Pod with `runAsNonRoot: true` can still leak data if an endpoint has an authorization flaw; an application free of known HTTP bugs still faces risk if the Pod is granted host mounts or an over-privileged ServiceAccount.

### 5.2. Namespaces, Capabilities, Seccomp, and LSMs

Linux containers rely on multiple mechanisms:

- **Namespaces** isolate views of resources such as PID, mount, network, IPC, and user (if configured). They do not inherently block every access path.
- **Cgroups** limit/manage resources, mitigating CPU/memory exhaustion; they do not replace data access control.
- **Linux capabilities** partition privileges traditionally tied to root. Granting excessive capabilities expands the impact of a compromised process.
- **Seccomp** filters system calls per profile, narrowing the exposed kernel interface. `RuntimeDefault` is a practical baseline when supported by runtime and app; overly strict profiles can break functionality.
- **SELinux/AppArmor** enforce mandatory access control via host mechanisms; effectiveness depends on config, profiles, runtime, and distribution.
- **User namespaces/rootless** map container identities to lower-privilege host identities. Never assume this feature is enabled on every node and runtime by default.

In threat modeling, determine **which mechanisms are actually enabled**, **who administers them**, **what scope they cover**, and what exceptions exist.

### 5.3. Pod Spec Fields Directly Affecting Attack Surface

| Field / feature | Surface aspect altered | Analysis points |
| --- | --- | --- |
| `securityContext.privileged` | Container privilege level toward host/kernel | Permit only with clear justification and dedicated nodes/namespaces |
| `allowPrivilegeEscalation` | Process ability to gain additional privileges | `false` activates kernel no-new-privileges controls where supported |
| `capabilities.add/drop` | Permitted kernel operations | Consider defaulting to `drop: ["ALL"]`, adding back only required rights |
| `seccompProfile.type` | Usable syscalls | Use an appropriate profile and test compatibility; `Unconfined` widens surface |
| `runAsNonRoot`, `runAsUser` | Process identity | Reduces post-compromise risk; insufficient alone without other controls |
| `readOnlyRootFilesystem` | Root filesystem writability | Limits tampering with image files; requires separate volumes for writable paths |
| `hostNetwork`, `hostPID`, `hostIPC` | Sharing namespaces with host | Expands observation/interaction ability; requires specific justification |
| `hostPath`, device mounts | Node resources attached to Pod | Risk of accessing files, sockets, or devices beyond workload scope |
| `automountServiceAccountToken` | Injecting API tokens into Pods | Consider disabling auto-mount if app does not call Kubernetes API |
| `resources.requests/limits` | CPU/memory allocation | Bounds resource exhaustion impact; must match app behavior |

**Note:** Kubernetes Pod Security Standards define *Privileged*, *Baseline*, and *Restricted* profiles with varying requirements. Enforcing admission against these reduces misconfigurations; they **do not replace** RBAC, NetworkPolicy, secret management, runtime monitoring, and node hardening.

### 5.4. Illustrative Manifest Showing Runtime Surface Reduction

The manifest below explains configuration fields; image and hostnames are examples, **not a production-ready workload**. Verify read-only filesystem compatibility, UID permissions, and Kubernetes API needs before applying.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api-example
  namespace: demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.test/platform/orders-api:example
      ports:
        - containerPort: 8080
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 256Mi
~~~

Evaluating this sample from a threat model perspective:

- **Surface reduced:** process runs non-root, cannot escalate privileges, drops capabilities, applies runtime default syscall profile, and does not auto-mount a ServiceAccount token.
- **Not yet guaranteed:** whether the image comes from a trusted origin; whether the app has request-handling bugs; what ingress/egress policies apply; whether nodes, CNI, and control plane are hardened.
- **Practical dependencies:** a token may be required if the app intentionally calls the Kubernetes API; the app may need an `emptyDir` for `/tmp`; CPU/memory values must be measured under real load; production deployments should use digests and artifact verification policies.

### 5.5. Network, Secrets, and Kubernetes API Permissions

**NetworkPolicy** restricts Pod-to-endpoint communication according to the CNI/network plugin's enforcement capabilities. Kubernetes does not guarantee every cluster blocks ingress/egress by default. A NetworkPolicy created without proper plugin support will not achieve the expected protection. When evaluating, record **traffic direction**, **source/destination**, DNS, external services, and actual plugin behavior.

**Secrets** can enter Pods via environment variables or volumes; both expose values in the execution environment. Tokens can leak via app bugs, debugging, filesystem reads, env dumps, or logs. Referencing a `Secret` in a manifest says nothing by itself about how well the secret value is protected. Inspect RBAC, delivery mechanisms, appropriate encryption at rest, node permissions, rotation/revocation policies, and backups.

**ServiceAccount** represents a workload's identity; its token and RBAC permissions govern how the workload interacts with the Kubernetes API. Permissions like creating Pods, reading Secrets, or editing Deployments can produce impacts larger than their names suggest depending on cluster config and policies. Analyze direct grants, role bindings, and cloud IAM links where applicable.

### 5.6. Runtime Observability and Response

Useful signals include unexpected child processes spawned inside containers, out-of-band file modifications, network connections to unexpected destinations, unnecessary API calls, repeated auth failures, Pods turning privileged, or anomalous mounts. Monitor across Kubernetes audit, runtime, network, and application layers for context.

An alert saying “shell spawned in Pod” is only valuable against a baseline: a minimal production app normally needs no shell, whereas an authorized debug Pod might. Define baselines, owners, and exception approvals; protect logs/telemetry from tampering and avoid over-logging secrets or personal data.

## 6. Host Layer: The Shared Security Boundary Across Containers

Linux containers share the host kernel (aside from sandboxed/virtualized runtimes adding extra isolation). Consequently, the **kernel and node management services** are high-impact shared assets. A misconfigured mount or a runtime/node flaw can alter the boundaries deployers assumed containers had.

### 6.1. Notable Host Exposure Points

| Host component | How it can be reached | Consequence if controlled |
| --- | --- | --- |
| **Linux kernel** | Syscalls from containers, modules/drivers, network stack | Breaks isolation, affects multiple processes/workloads |
| **Container runtime / CRI** | Daemon sockets/endpoints, runtime shims, configs | Create/control containers, access images, mounts, or host rights per endpoint |
| **Kubelet / node API** | Node management interface, credentials, access configs | Access workload info or control workloads on the node per permissions |
| **Host filesystem** | `hostPath`, shared mounts, logs, configs, credential files | Read/modify host files, erase trails, or access secrets |
| **Node identity / cloud IAM** | Metadata service, tokens on node, provider integrations | Exercise node's cloud rights if network path and permissions allow |
| **Node network** | `hostNetwork`, service ports, CNI, DNS, egress | Observe/communicate outside intended application boundaries |
| **Devices and kernel facilities** | `/dev`, procfs/sysfs, capabilities, privileged mode | Impact host resources or boundaries |
| **Node administration systems** | SSH, patch agents, remote commands, backup, monitoring agents | Hijack admin path, disrupt or compromise node integrity |

A Pod with a `hostPath` mount to a sensitive directory can read or write host data **within its granted filesystem/mount permissions**. A Pod mounted with a runtime socket can wield broad node control depending on socket type, policies, and daemon setup. This is why **paths from workloads to nodes** must be identified, rather than checking only whether containers run as root.

### 6.2. Distinguishing Levels of Compromise

Avoid calling every Pod incident a “container escape”:

1. **Application compromise:** actor controls service requests or logic and can read data accessible to the service.
2. **Process/container compromise:** actor executes commands under the container process's privileges; scope still depends on namespaces, capabilities, filesystem, and tokens.
3. **Abuse of granted privileges:** actor leverages an over-privileged ServiceAccount, `hostPath`, or runtime socket already configured for the Pod. No isolation escape exploit is required.
4. **Isolation bypass / node compromise:** actor crosses designed boundaries via kernel/runtime flaws or host access, potentially affecting other workloads.
5. **Cluster/cloud lateral movement:** actor uses discovered credentials or privileges; this depends on RBAC, cloud IAM, networking, and specific policies.

**Root inside a container is not automatically root on the host.** However, container root combined with privileged mode, powerful Linux capabilities, host namespaces, device/socket mounts, or kernel vulnerabilities can dramatically expand damage. In multi-tenant systems, pay special attention to co-located workloads sharing nodes.

### 6.3. Reducing the Host Attack Surface

- Keep kernel, OS, kubelet, runtime, and network plugins patched; track unpatched nodes via change control.
- Restrict humans, systems, and workloads able to reach kubelet APIs, runtime sockets, SSH, and the node management plane.
- Avoid granting `privileged`, `hostPID`, `hostNetwork`, `hostPath`, or unnecessary device access; govern exceptions with owners and expiration dates.
- Protect node credentials and cloud identities; scope node roles to need and consider restricting metadata access.
- Segment node pools by trust level and workload type; consider sandboxed runtimes such as gVisor or Kata Containers when isolation needs and compatibility allow.
- Deploy anomaly monitoring at the node/runtime layer and ship audit logs to independently protected storage; prepare procedures to **cordon, isolate, collect evidence, and replace nodes** when necessary.

Sandboxing strengthens isolation in certain architectures, yet **does not eliminate the need** for patching application vulnerabilities, securing registries, RBAC, or managing secrets.

## 7. Building Attack Paths Across the Four Layers

Individual surfaces pinpoint where to place controls. **Attack paths** explain why minor weaknesses can escalate into major incidents when privileges chain together.

~~~mermaid
flowchart TD
    A["CI credential leaked"] --> B{"Has production push access?"}
    B -->|No| S1["Bounded at CI / registry"]
    B -->|Yes| C["Push unapproved image"]
    C --> D{"Does cluster verify artifacts?"}
    D -->|Yes and rejects| S2["Blocked at deploy / admission"]
    D -->|No or bypassed| E["Image runs inside Pod"]
    E --> F{"Does workload hold sensitive privileges/secrets?"}
    F -->|No| S3["Blast radius limited"]
    F -->|Yes| G["Potential impact to data or privileges"]
~~~

This diagram shows **conditional hypotheses**: each branch must be verified before concluding a path is viable. Never jump from “has push rights” to “can run arbitrary code” because approval gates, digest pinning, signature verification, or other policies may exist.

### 7.1. Four Event Chains for Threat Modeling Practice

**Scenario 1 — Compromising the Image Supply Chain**

- **Starting point:** dependency or build script controlled by a less-trusted source.
- **Preconditions:** builder fetches unverified content; pipeline still outputs and releases the artifact.
- **Threatened assets:** production artifacts, build credentials, data accessible to the workload.
- **Verification methods:** source and lockfiles, dependency diffs, runner permissions, build provenance, scan results, and deploy-time artifact checks.
- **Mitigation layers:** trusted dependency sources, review policies, build isolation, least-privilege CI rights, SBOMs, scanning, and provenance verification.

**Scenario 2 — Replacing an Image via the Registry**

- **Starting point:** registry token or repository management account is abused.
- **Preconditions:** pushing/mutating tags is permitted; deployment pipeline consumes changed content without adequate checks.
- **Threatened assets:** release integrity and secrets/privileges of the running Pod.
- **Verification methods:** registry audit events, token scopes, tag immutability rules, digests in manifests, signing/verification rules at admission.
- **Mitigation layers:** separated permissions and identities, token rotation, digest pinning, artifact verification, alerts on out-of-band pushes.

**Scenario 3 — From Vulnerable API to Pod Privileges**

- **Starting point:** crafted input exploits an application/logic bug or exposed admin feature.
- **Preconditions:** compromised process can read credentials, write data, open network connections, or use an over-broad ServiceAccount.
- **Threatened assets:** business data, internal APIs, Kubernetes API, secrets.
- **Verification methods:** endpoints and app permissions; Pod spec; RBAC; secret mounts; egress connections; runtime logs and traces.
- **Mitigation layers:** fix application flaw, least-privilege identity, secret scoping, NetworkPolicy, seccomp/capabilities, detection.

**Scenario 4 — From Workload to Host**

- **Starting point:** actor controls a process inside a container.
- **Preconditions:** Pod is granted `hostPath`/socket mounts, `privileged`, host namespaces, strong kernel privileges, or an applicable isolation flaw exists.
- **Threatened assets:** node files/identity and potentially co-located workloads on the same node.
- **Verification methods:** deployed Pod spec, admission rights, node/runtime config, patch status, Linux security profiles, workload-to-node mapping.
- **Mitigation layers:** appropriate Pod Security Standards, node hardening, isolated node pools, socket/mount restrictions, host monitoring, and node replacement procedures.

Every scenario must end by asking: **“which preconditions are verified, and which remain assumptions?”** Clearly separate hypotheses, evidence, and confirmed findings to avoid inaccurate reporting.

### 7.2. Difference Between an Attack Path and a Bug List

For example, observations like “image contains a package with a CVE”, “ServiceAccount can create Pods”, and “host is running an older kernel” are **three separate observations**. To form an attack path, verify whether an actor can invoke the vulnerable code path, whether the process can obtain the ServiceAccount token, whether Pod creation reaches desired resources, and whether nodes or other workloads are exposed. If a critical link fails, update or discard the chain.

This mindset prevents two biases:

1. **Exaggerating risk:** chaining unrelated findings as if they connect automatically.
2. **Missing risk:** fixing a single CVE while ignoring how CI credentials, image publishing, and Pod privileges combine into a high-impact chain.

## 8. Layer-by-Layer STRIDE Analysis

STRIDE is a structured questioning tool, not an automated proof of vulnerabilities. Apply it to components and data paths:

| STRIDE Category | Image | Registry | Runtime | Host |
| --- | --- | --- | --- | --- |
| **S — Spoofing** | Spoofed package/build source | Using stolen credentials or forged publisher identity | Abusing workload identity | Unauthorized node admin identity |
| **T — Tampering** | Altering code/layers/manifests | Re-tagging, replacing images, altering metadata | Modifying config or mounted files | Modifying host files, kubelet config, or node agents |
| **R — Repudiation** | Missing build/approval logs | No audit of pushes/deletions | Cannot attribute who exec'd or altered Pods | Missing host admin audits |
| **I — Information disclosure** | Secrets in layers or sensitive SBOMs | Unauthorized pull of private images | Exposing secrets, PII via logs/network | Reading files, tokens, or data on the node |
| **D — Denial of service** | Broken artifact failing startup | Deleting images / registry outage | Exhausting Pod resources or endpoints | Resource exhaustion, kernel/kubelet disruption |
| **E — Elevation of privilege** | Privileged binaries/setuid/configs | Push token abused beyond scope | RBAC, capabilities, privileged, hostPath | Kernel/runtime flaws, stealing node credentials |

STRIDE is effective only when anchored to a **specific object** and **specific boundary**. For instance, “Tampering in registry” must state which repository, who can push, what changes, where evidence comes from, and whether the cluster accepts tampered artifacts.

## 9. Prioritizing by Reachability, Privileges, and Blast Radius

Do not rank purely by CVE counts or raw scanner severities. Weigh concurrently:

1. **Reachability:** is the entry point exposed to the Internet, internal networks, other tenants, or only authenticated pipelines?
2. **Preconditions:** does it require login, repo edit rights, or merely sending a request? Do those preconditions actually hold?
3. **Privilege gained:** moving from read-only on one image to production push rights, or from app rights to node admin.
4. **Blast radius:** one Pod, one namespace, multiple workloads on a node, the entire cluster, or a cloud account.
5. **Impact:** loss of confidentiality, integrity, availability, forensic evidence, or recoverability.
6. **Detectability/recovery:** do audits and rollbacks exist, can credentials be rotated, and are clean images available to redeploy?

Qualitative prioritization template:

| Priority | Example situation | Rationale |
| --- | --- | --- |
| **Critical** | Production push credential leaked and auto-deploy lacks artifact verification; Pod with runtime socket mount reachable from public API | Easy to chain surfaces into an attack path against high-value assets |
| **High** | Overly broad ServiceAccount; privileged container without exception governance; long-unpatched host affecting runtime | High privilege or large blast radius if an incident occurs |
| **Medium** | Mutable tags used with manual approval and strong monitoring; internal artifacts lacking owners | Controls need improvement; exploitability depends on preconditions |
| **Monitor** | Read-only/non-sensitive component, restricted network, verified artifacts, complete audits | Still requires re-evaluation when the environment changes |

These are **illustrative examples**, not audit results of a real system. Specifically, a scanner finding in an unreachable package carries a different priority than an actively exploitable flaw on a public endpoint. Never infer “no CVEs reported” equals low risk.

## 10. Process for Building an Attack Surface Register

A useful inventory separates **surface location**, **entry point**, **privileges**, **boundaries**, **assets**, **assumptions**, and **evidence**.

### Step 1 — Pick a Workload and Sketch Its Lifecycle

Lock the application, environment, image repository, build source, pipeline, registry, namespace, node pool, and off-cluster data systems. Assign owners per zone. Do not assume CI and Kubernetes share the same administrative team.

### Step 2 — Locate Entry Points and Identities

List HTTP endpoints, webhooks, registry APIs, package channels, workflows with push rights, Kubernetes API, operators/controllers, debug/exec interfaces, and kubelet/host management. For each entry point, record **who can reach it**, **whether authentication is required**, and **how authorization is enforced**.

### Step 3 — Draw Boundaries and Untrusted Data Sources

Map source/build → registry → cluster → runtime → host, adding network/secrets/datastores/logging. Flag where external data or new artifacts are **trusted for execution** or **granted privileges**.

### Step 4 — Map Actual Privileges and Target Assets

At each point, record identities, pull/push/delete rights, RBAC, capabilities, mounts, networking, secrets, and host access, alongside assets that can be read/modified/deleted. Never place real secret values in the table.

### Step 5 — Formulate Threat Hypotheses

Use the format: **“If [subject] can [act on entry point] and [precondition], then [cross-boundary action] will impact [asset/consequence].”** Separate verified facts from assumptions.

### Step 6 — Check Controls and Missing Evidence

Cross-check CI/registry policies, digests/signatures and admission; Pod security, RBAC/NetworkPolicy, secret handling, node patches, audits, and monitoring. Mark “controlled” only after verifying the control is **enabled and enforced** in the relevant environment.

### Step 7 — Assign Priorities and Owners

Prioritize attack paths with easy reachability, broad privileges, multi-asset impact, and weak recovery. Each action item needs an owner, acceptance evidence, due date, and non-disruptive test method.

### Step 8 — Review Upon Changes

Repeat when base images, registry policies, CI workflows, Kubernetes versions, node pools, ServiceAccounts, CNI, volumes, vendors, or logging paths change. The attack surface **evolves with the architecture** and cannot be closed once for all time.

### 10.1. Attack Surface Register Template

| Field | How to record |
| --- | --- |
| `ID`, `owner`, `environment` | Who confirms and owns the control |
| `layer`, `object`, `entry point` | Image/registry/runtime/host; specific endpoint or resource |
| `principal/privileges` | Who can touch it, required permissions, current permissions |
| `trust boundary` | From which zone to which zone, what is trusted across the transition |
| `asset/consequence` | Data, artifacts, credentials, availability, tampering potential |
| `preconditions` | Prerequisites for the attack path to work |
| `controls/evidence` | Verified configs, audits, policies, reports |
| `gaps/priority` | Unknowns, urgency level, and rationale |
| `action/status` | Remediation/check method, assignee, review date |

## 11. Practice Scenario: `orders-api`

**Hypothetical context:** `orders-api` receives orders from the Internet and runs in namespace `demo` on Kubernetes. A Git repo triggers CI to build images and push to `registry.example.test`. The Deployment uses the `release` tag; Pods call PostgreSQL and a payment system, shipping logs to a centralized platform. The team does not yet know whether tags are locked, whether CI push rights are overly broad, whether Pods mount ServiceAccount tokens, or which node pool runs the workload.

### 11.1. Preliminary Inventory

| ID | Layer | Exposure point / asset | Threat hypothesis | Evidence to gather |
| --- | --- | --- | --- | --- |
| AS-01 | Image | `FROM`, dependencies, build context | Untrusted dependencies or secrets baked into image | Dockerfile, lockfiles, SBOM, build config |
| AS-02 | Registry | CI push token, `release` tag | Account with write access can swap deployed artifact | Repo permissions, tag immutability, push audit, digest |
| AS-03 | Runtime | Public endpoint, container process | Crafted input yields process control, then abuses Pod privileges | App config, Pod security context, logs |
| AS-04 | Runtime | ServiceAccount, Secret, egress | Process misuses credentials or opens unneeded outbound connections | RBAC, secret refs, egress policies |
| AS-05 | Host | `hostPath`, CRI socket, kubelet, node identity | Pivot from Pod privileges to host or cloud | Pod spec, node hardening, admin permissions |
| AS-06 | Runtime/host | CPU, memory, registry and node capacity | Accidental or intentional exhaustion disrupts availability | Quotas, requests/limits, pull events, SLOs |

**Pitfall to avoid:** never declare AS-02 or AS-05 “exploitable” without evidence. They are **hypotheses to verify**. Scoped push rights, digest-pinned deployments, absence of `hostPath`, and proper admission controls can render hypothesized chains infeasible.

### 11.2. Inspecting Configuration via Read-Only Commands Without Printing Secrets

In an authorized environment, use the following commands to collect **metadata**. None of these retrieve Kubernetes Secret values.

~~~bash
# Declared Deployment names, image references, and ServiceAccounts.
kubectl -n demo get deployments \
  -o custom-columns='NAME:.metadata.name,IMAGE:.spec.template.spec.containers[*].image,SA:.spec.template.spec.serviceAccountName'

# Pod names, nodes, and host network/PID namespace sharing status.
kubectl -n demo get pods \
  -o custom-columns='NAME:.metadata.name,NODE:.spec.nodeName,HOST_NETWORK:.spec.hostNetwork,HOST_PID:.spec.hostPID'

# Declared network policies in the namespace (does not prove CNI enforcement).
kubectl -n demo get networkpolicies

# Inspect namespace labels, including Pod Security Admission labels if present.
kubectl get namespaces --show-labels

# Verify permissions of the CURRENT kubectl identity in the namespace.
kubectl auth can-i create pods -n demo
~~~

**Limitations of this evidence:**

- Image reference shows declared config; it does not prove the image was signed, scanned, or matches the running digest.
- Host namespace fields may display empty/`<none>` when defaults are used; interpret against the actual API and manifest.
- `kubectl auth can-i` checks the caller's current CLI identity, **not** the workload's ServiceAccount permissions.
- The presence of NetworkPolicy or Pod Security Admission labels does not guarantee policies are strict enough or actively enforced; check the plugin, mode (`enforce`, `audit`, `warn`), and exceptions.
- Even metadata-only output can reveal internal architecture. Store and share per organizational access rules.

Avoid putting raw `Secret.data`, tokens, private keys, production env vars, or customer request bodies in reports. To document secret provisioning, record **reference names, owners, provisioning sources, and permission scopes**.

### 11.3. From Observations to Decisions

Suppose you observe:

1. Deployment uses the `release` tag, and push rights belong to a shared CI token.
2. Pod runs as root and auto-mounts a ServiceAccount token even though the app never calls the Kubernetes API.
3. Another operational Pod on the same node requires `hostPath` for maintenance.
4. Registry logs pushes, yet there is no reconciliation between artifacts and approved releases.

Based on these assumptions, do not state “cluster is compromised”. Frame them as **conditional risk chains**, for example: *If the CI token is abused and deployment accepts mutable tags without verification, an unauthorized actor could alter code running in the cluster*. For root, ServiceAccount, and `hostPath`, evaluate each workload and boundary individually rather than assuming one Pod's `hostPath` grants `hostPath` to every other Pod.

Priority actions could include: separating and scoping CI rights; pinning deployed artifacts by digest with provenance verification; disabling ServiceAccount token auto-mounting where unneeded; updating UID and `securityContext` after testing; reviewing `hostPath` exceptions and segmenting node pools. **Final sequencing** must reflect actual permissions, reachability, impact, and safe rollout feasibility.

### 11.4. Deliverable Exercise

Create a table covering **at least 8 surfaces**: at least 2 for image, 2 for registry, 2 for runtime, and 2 for host. Each row must include entry point, principal/privileges, related assets, boundary, consequences, preconditions, and evidence sources. From the table, draw at least **2 cross-layer attack paths**, each with a blocking control point. List unverified assumptions separately; never rely on a single scan result to conclude risk.

## 12. Control Map by Threat Location

Threat modeling should yield actions tied to **attack preconditions** rather than generic tool lists:

| Scenario to reduce | Primary controls | Effectiveness evidence |
| --- | --- | --- |
| Untrusted dependencies/images entering build | Trusted sources, change reviews, lockfiles, SBOMs, scanning, build isolation | Source change detection, provenance, scan and triage results |
| Secrets packaged into images/caches | Limit build context, proper secret mounts, inspect layers/logs/caches | Artifact and log inspection via safe procedures without copying secrets |
| Unauthorized image pushes | CI/registry least privilege, strong auth, short-lived/rotated tokens, audits | Valid push history, repo ACLs, anomaly alerts |
| Registry artifact swapped before cluster execution | Digest pinning, signing and identity/provenance checks, deploy policy | Verification matching deployed artifacts to approved releases |
| Pod process holds excessive privileges | Non-root, capability drops, seccomp, LSMs, read-only filesystem | Deployed Pod specs, admission results, compatibility tests |
| Pod accesses unneeded resources | RBAC, NetworkPolicy, secret scoping, disable auto-mount token where appropriate | Effective permissions, network flows, enforced policies |
| Container impacts host | Block unneeded privileged/`hostPath`/sockets, node hardening, isolation | Policy exceptions, node/runtime configs, audits |
| Missing investigation trails | Registry/CI/Kubernetes audits, runtime events, time sync, log protection | Correlated events, ability to trace changes and timelines |
| Slow/unreliable incident recovery | Artifact retention, backups/rollbacks, clean images, credential rotation, node replacement | Restore drills and approved incident playbooks |

Effective defense normally relies on **multiple independent choke points**. For example: a leaked CI credential cannot push to production repos; even if a repo is altered, deployment still accepts only approved digests; even if malicious code runs in a Pod, its Kubernetes rights and egress remain constrained. Together, these layers reduce the chance that a single failure compromises the whole system.

## 13. Self-Check Questions

**1. Why doesn't a clean image scan prove a containerized application is secure?**  
*Answer:* scanners have finite coverage and signatures; application bugs, supply chain risks, Pod configs, network rights, Secrets, host exposure, and unobserved paths still exist.

**2. How do tags and digests differ in threat modeling?**  
*Answer:* tags are mutable names subject to registry policy; digests identify specific artifact content. Digest pinning helps prevent content swaps via tags, while origin still requires separate evidence and verification.

**3. Does a Pod running as root mean the attacker is root on the node?**  
*Answer:* no. Effective privileges still depend on namespaces, capabilities, `privileged`, mounts, user namespaces, kernel protections, and applicable vulnerabilities/misconfigurations.

**4. Why can a registry push token be just as critical as Kubernetes credentials?**  
*Answer:* if the cluster deploys artifacts from a repository the token can modify, registry write access can influence code executed in production. Verify the actual release pipeline.

**5. Does an existing NetworkPolicy prove unintended Pod egress is blocked?**  
*Answer:* no. You must verify selectors, policy directions, CNI enforcement, and exceptions.

**6. Is “has `hostPath`” sufficient to conclude a container will take over the host?**  
*Answer:* no. Inspect the mounted path, read/write mode, UID/filesystem permissions, target contents, and actual reachability.

**7. When does a finding become an actionable attack path?**  
*Answer:* when entry point, preconditions, identity/privileges, crossed boundaries, impacted assets, evidence, and mitigating controls are clearly defined.

## 14. Completion Criteria for an Attack Surface Threat Model

Before proceeding to deep attack-scenario analysis or selecting controls, confirm:

- Application scope, environments, clusters, registries, CI, and respective owners are documented.
- Surfaces across **image, registry, runtime, and host** are inventoried, including non-Internet-facing points.
- Artifact/data flow diagrams and trust boundaries capture where privilege transfers happen.
- Identities with pull/push rights, ServiceAccount/RBAC, secrets, capabilities, mounts, networking, and node rights are identified and bounded.
- Each scenario includes **preconditions, path, impact, and evidence**; assumptions are not conflated with proven vulnerabilities.
- Preventive, detective, and recovery controls map to each attack path, with enforcement verified in reality.
- Gaps, priorities, owners, and re-evaluation triggers upon system changes are listed.

**Deliverables to hand over:** trust boundary diagrams, attack surface register, cross-layer attack paths, and a verification/mitigation backlog with accountable owners. With this foundation, DevSecOps teams can decide precisely **what to protect, at which layer, and with what verification evidence** across the entire container lifecycle.
