# Mapping Data Flows and Trust Boundaries

> **Chapter:** Threat Modeling  
> **Module:** DEVSECOPS_CONTAINER_SECURITY

## Learning Objectives

After completing this lesson, learners will be able to:

1. Define the scope, assets, actors, entry points, and security assumptions of a container system.
2. Draw a Data Flow Diagram (DFD) illustrating processes, data stores, information flows, and trust boundaries.
3. Identify where identities, privileges, or trust levels change across the build, distribution, and workload execution lifecycle.
4. Use STRIDE to identify threats on each component and data flow, then link threats to controls and verification methods.
5. Produce a threat model suitable for handover to developers, platform teams, and security teams for joint action.

## 1. Threat Modeling Starts with Data Flows

Threat modeling is the systematic activity of describing how a component or system operates, which assets need protection, who can affect the system, which paths can be abused, and which controls reduce risk. The goal is to find issues **before** they become production incidents.

With containers, looking only at a single Pod or Dockerfile is rarely enough. A workload traverses many systems and identities:

- Developers create source code, configurations, and dependency changes.
- Source control receives commits and triggers pipelines.
- CI runners download dependencies, invoke build tools, and produce images and SBOMs.
- Registries store images, signatures, and build provenance information.
- Deployment systems send requests to the Kubernetes API; admission validates requests before workloads are created.
- The container runtime on a node pulls images and starts containers.
- Applications read secrets, call internal services or external APIs, write logs, and emit telemetry.
- Monitoring tools and response teams receive signals to detect anomalous behavior.

Whenever data, artifacts, credentials, or control commands move from one component to another, an attack path can emerge. Therefore, a solid model must answer:

1. **What data is moving?** Source code, dependencies, images, SBOMs, signatures, tokens, secrets, configurations, business data, logs, or control commands?
2. **Who sends and who receives?** Users, CI jobs, registries, the control plane, kubelet, containers, or external services?
3. **Which identities and permissions are used?** Who authenticates, where are permissions granted, and are they bounded in time and scope?
4. **What changes when crossing a boundary?** Is data validated, encrypted, signed, authenticated, filtered, or audited?
5. **If a component or flow is compromised, what is the impact?** Can an attacker replace images, obtain secrets, compromise a node, access data, or conceal activity?

A DFD is a visual tool to answer these questions. It is not merely a network diagram: it depicts **data and control**, even when two components reside on the same network or within the same cluster.

## 2. Elements of a Data Flow Diagram

A basic DFD consists of four element types plus one additional overlay:

| Element | Meaning | Example in container security |
|---|---|---|
| External Entity | A person, organization, or system outside the modeled scope that interacts with it | Developer, end user, dependency provider, payment API |
| Process | A component that receives, processes, transforms data, or makes decisions | CI build job, image scanner, admission controller, application in a Pod |
| Data Store | A place where data is stored and can be read/written | Git repository, registry, secret manager, database, logging system |
| Data Flow | Data or messages traveling from one element to another | Commit, token, image layer, manifest, API query, audit event |
| Trust Boundary | A point where assumptions about identity, privileges, controls, or trust level change | Developer workstation to CI, CI to registry, Pod to data services |

In a DFD, arrows must show the **direction of flow**. A bidirectional connection should be split into two flows if the two directions carry different data or privileges. For instance, CI pushing an image to a registry and a node pulling an image from a registry are two separate flows with different identities and permissions.

### 2.1. Describing Data Flows in Enough Detail to Assess Risk

Labeling an arrow is not enough. For each critical flow, record:

- **Source and destination:** which process/data store sends, and which component receives.
- **Content:** data type, format, sensitivity, and required integrity level.
- **Protocol/channel:** HTTPS, Kubernetes API, registry protocol, volume mount, message queue, socket, or internal channel.
- **Identity:** user, service account, workload identity, CI token, certificate, or machine identity.
- **Permissions:** read, write, push, pull, deploy, execute, administer, or specific data access rights.
- **Protections:** mutual authentication, encryption in transit, signature/digest verification, input validation, authorization, audit.
- **Lifecycle:** how long the data persists, whether copies/caches/logs exist, who can delete or rotate it.
- **Failure behavior:** deny, retry, fallback, temporarily open access, or proceed with unverified data.

For example, the **CI → registry** flow must specify which CI job can push to which repository, how long credentials are valid, whether images are referenced by tag or digest, and whether the registry audits write events. These details reveal whether an unrelated job could replace a production image.

### 2.2. Trust Boundaries Are Not Only Network Boundaries

A trust boundary appears whenever a flow crosses a junction where **different security assumptions** meet. Examples include:

- From a developer's personal device to source control.
- From a repository to a runner permitted to read source and use credentials.
- From a build environment to a release registry.
- From a registry to a cluster accepting images to run.
- From the Kubernetes control plane to nodes and the container runtime.
- From one namespace/workload to another namespace, service, or tenant.
- From a container to the host kernel, filesystem, sockets, or node devices.
- From an internal workload to a secret manager, database, or external API.
- From a cluster to logging/monitoring systems permitted to read sensitive data.

**Not every trust boundary aligns with a firewall.** Two Pods in the same cluster can still belong to different owning teams, different data classifications, or different privilege domains. Conversely, an external service may be trusted for a specific function without being granted cluster administration rights.

A TLS connection only protects certain properties of the transport channel. It does not by itself prove that the sender is authorized to perform the operation, that an image is safe, that input data is valid, or that the receiving process has not been compromised.

## 3. Preparing Before Drawing

### 3.1. Lock Down Scope and Security Questions

Do not start by drawing every service in the enterprise. Select a workload, a release flow, or a change with clear boundaries. Record:

| Item | Questions to answer |
|---|---|
| Goal | What do we want to protect, or which change are we evaluating? |
| Scope | Which components are drawn? Which systems are treated purely as external dependencies? |
| Environment | Local, CI, staging, production, or multiple environments? |
| Owners | Who understands the application, who operates the platform, who handles security? |
| Assets | Source code, artifacts, secrets, business data, cluster privileges, logs, or signing keys? |
| Assumptions | Which controls are assumed to be effective? Is there evidence? |
| Out of scope | Which components are not being assessed and why? |

Example scope: “Evaluate the path of the `inventory-api` image from pull request to execution in the production namespace, focusing on image replacement, credential leakage, and privilege escalation.” This scope is more actionable than “assess Kubernetes security”.

### 3.2. Inventory Assets and Criticality

Assets are not limited to business data. In the container supply chain, key assets include:

| Asset | Properties to protect | Consequences of losing control |
|---|---|---|
| Source code and build config | Confidentiality, integrity, provenance | Malicious code injection or altered build behavior |
| Dependencies and base images | Provenance, integrity, updatability | Introducing compromised components into the image |
| CI runners and credentials | Integrity, confidentiality, least privilege | Hijacking builds or publishing unauthorized artifacts |
| Container images and digests | Integrity, provenance, availability | Running a replaced image or losing traceability |
| SBOM and provenance | Accuracy, binding to artifact | Inability to identify components and build origin |
| Signing keys / signing identities | Confidentiality, integrity, revocability | Forging artifact signatures or losing verification capability |
| Kubernetes API and RBAC | Authentication, authorization, audit | Unauthorized workload creation, Secret reads, or config tampering |
| Secrets and workload identities | Confidentiality, permission scope, lifecycle | Unintended database/API access |
| Nodes, kernel, and runtime | Integrity, isolation, observability | Container escape, node compromise, or multi-workload impact |
| Business data and logs | Confidentiality, integrity, auditability | Data leakage or inability to investigate incidents |

Classify data according to organizational policy. A CI token may not be customer data, yet it remains a high-criticality asset because it has permission to write production images.

### 3.3. Identify Threat Actors and Their Capabilities

Actors are not solely external hackers. Consider:

- Legitimate users who may act beyond their intended permissions.
- Compromised developer or contractor accounts.
- Pull requests from forks or untrusted contributors.
- Compromised dependencies, base images, or CI actions/plugins.
- Attackers who already have execution inside a Pod or namespace.
- Leaked service accounts, tokens, or signing keys.
- Administrators who misconfigure settings or buggy pipelines.
- Compromised internal components used as pivot points into other systems.

Model realistic capabilities: can the actor send requests from the Internet, open a pull request, read CI logs, push images, create Pods in a namespace, or access a node? Do not assign identical privileges to every actor.

## 4. Drawing the DFD in Layers

A practical method is drawing from high-level context down to detail. You can use paper, Mermaid, modeling tools, or existing architecture diagrams. What matters is that the team shares an understanding of the symbols and preserves links between the diagram and flow descriptions.

### 4.1. Context Layer: Who Exchanges Data with the System?

Start with a process representing the workload or release pipeline. Surround it with users, source control, registries, clusters, secret managers, data services, and observability systems.

At this layer, show only:

- System scope.
- External actors/systems.
- Primary inbound and outbound flows.
- Key trust boundaries.

There is no need to put every container, port, or API into the context diagram. The objective is to spot trust domains and dependencies that can expand risk.

### 4.2. Process and Data Store Layer

Decompose high-level processes into components with distinct security responsibilities. For instance, “CI/CD” can be split into source checkout, dependency resolution, build, scan, SBOM generation, signing, and publish. “Kubernetes” can be split into API server/admission, scheduler, kubelet/runtime, and workload.

Split a component whenever any of the following differ:

- Identity or privileges used.
- Operational owner.
- Type of data processed.
- Trust level or exposure to tampering.
- Controls and impact if compromised.

Do not split into hundreds of tiny boxes until data paths disappear. A good DFD helps the team uncover attack paths, not replicate every detail of a deployment diagram.

### 4.3. Detailed Flow Layer

For each arrow, document the data and associated privileges. Example:

| Flow ID | Source → Destination | Data / Operation | Identity and Permissions | Security Questions |
|---|---|---|---|---|
| F1 | Developer → Git | Commit, pull request, pipeline config | User account, branch write access | Are reviews, branch protection, and contributor verification enforced? |
| F2 | Git → CI runner | Source, commit metadata, trigger | CI workload identity, checkout access | Can untrusted PRs read secrets or run high-privilege jobs? |
| F3 | CI → dependency registry | Package requests, dependency metadata | Read token or authorized identity | Are dependencies pinned and source-verified? |
| F4 | CI → image registry | Image, SBOM, provenance, signature | Build identity with repo-scoped push | Can images be overwritten or artifacts published from the wrong source? |
| F5 | Deployment system → Kubernetes API | Manifest, image digest, Pod config | Service account / deployer role | Who can create Pods, swap images, mount Secrets, or grant privileges? |
| F6 | Node/runtime → image registry | Pull image by digest | Node/workload credential with pull-only access | Can nodes pull images outside approved repositories? |
| F7 | Pod → Secret manager | Secret retrieval request | Workload identity, specific secret read access | Can a Pod impersonate another workload or read beyond its scope? |
| F8 | Pod → database/API | Queries, business data, tokens | Service identity, resource-scoped access | Are network paths, permissions, and returned data restricted? |
| F9 | Pod/node → telemetry | Logs, events, metrics, audit | Agent/collector identity, write access | Do logs expose secrets? Who can read or modify logs? |

If a flow carries both data and control authority, record both. For example, a manifest contains `image`, `securityContext`, `serviceAccountName`, and `volumes`; it is configuration data, yet it can also instruct the cluster to perform privileged actions.

## 5. Identifying and Placing Trust Boundaries

### 5.1. Deciding Whether a Boundary Must Be Shown

Place a boundary whenever a flow crosses a significant change in:

1. **Identity:** from human account to service account, build job to node identity, or one workload to another.
2. **Privileges:** from read to write, application namespace to cluster scope, container to host.
3. **Governance:** from a system managed by one team to a system managed by another provider/team.
4. **Input trust level:** from contributor-submitted source to reviewed source; from an arbitrary image to an artifact with verified provenance.
5. **Data classification:** from public data to secrets, personal data, or sensitive business data.
6. **Exposure:** from internal network to Internet, or private workload to public endpoint.

Do not draw a boundary solely because two processes sit on different machines. Conversely, two containers on the same node may still require a boundary if they belong to different tenants or one container has host access.

### 5.2. Reference Trust Zones for Containers

| Zone | Typical components | Assumptions to verify |
|---|---|---|
| Z0 — Untrusted input | Internet, users, forks, external dependencies | Content may be malicious, spoofed, or malformed |
| Z1 — Developer devices & accounts | Laptops, IDEs, developer credentials | Devices/accounts can be compromised; source write rights must be bounded |
| Z2 — Source control | Git repositories, branch protection, webhooks | Only reviewed/authorized changes enter release branches |
| Z3 — Build zone | Runners, build services, ephemeral secrets, caches | Jobs may execute code; runners and credentials must be isolated |
| Z4 — Artifact zone | Registries, SBOMs, signatures/attestations | Artifacts must be traceable; push and pull permissions differ |
| Z5 — Cluster control plane | API server, admission, RBAC, deployment controller | Requests must be authenticated, authorized, and policy-checked |
| Z6 — Runtime zone | Nodes, kernel, runtime, Pods, volumes | Containers are not implicitly trusted; privilege limits and isolation are required |
| Z7 — Data/secret services | Secret manager, databases, queues | Workloads may only read/write explicitly granted resources |
| Z8 — Observability & response | Logs, audit, metrics, SIEM, alerting | Evidence requires integrity, adequate retention, and restricted readers |

Codes Z0–Z8 are merely a convenient naming convention for exercises, **not a mandatory zoning standard**. An organization may merge or subdivide zones according to its architecture, tenancy, and responsibility model.

### 5.3. Explicitly Defining Boundary Crossing Conditions

A boundary is meaningful when the team can answer “what must be true before data or operations are allowed across?”. Use the following table to capture this:

| Boundary | Minimum conditions to consider |
|---|---|
| Contributor → source control | User authentication, branch/repo permissions, code review, webhook controls |
| Source control → CI | Only appropriate jobs run; distinguish internal PRs from forks; no secrets exposed to untrusted jobs |
| CI → registry | Verified build identity; repo-scoped push access; digest-tagged images; linked SBOM/provenance |
| Registry → deployment | Approved sources only; signature/identity/provenance verification; digest-bound policy |
| Deployment → Kubernetes API | Least-privilege RBAC; admission checks image, security context, and Pod configuration |
| Pod → host/node | No privileged mode, host namespaces, hostPath, or extra capabilities without justification and special controls |
| Pod → Secret Manager | Dedicated workload identity; per-secret read rights; audit and rotation |
| Pod → other services | Workload authentication, least-privilege API rights, network policy / egress control |
| Runtime → observability | Logs contain no secrets; authenticated shipping channel; appropriate read access and retention |

This is a checklist of questions, not an assertion that every organization has these controls in place. Record status as **verified**, **unverified**, or **not applicable** alongside evidence.

## 6. Example DFD for the Image and Workload Lifecycle

Suppose a team develops the `inventory-api` service. Source code is stored in Git, CI builds the image, a registry stores the artifact, and Kubernetes runs the workload. Pods retrieve credentials from a secret manager to access a database and ship logs to an observability platform.

### 6.1. High-Level Diagram

```mermaid
flowchart LR
  subgraph Z0["Z0 - Untrusted input"]
    Dev["Developer / Contributor"]
    Dep["Dependencies and base images"]
    User["User / API client"]
  end

  subgraph Z2["Z2 - Source control"]
    Git[("Git repository")]
  end

  subgraph Z3["Z3 - Build zone"]
    CI["CI runner / Build job"]
    Scan["Image and dependency scan"]
    SBOM[("SBOM / Provenance")]
    Sign["Sign artifact"]
  end

  subgraph Z4["Z4 - Artifact zone"]
    Registry[("Container registry")]
  end

  subgraph Z5["Z5 - Cluster control plane"]
    Deploy["Deployment controller"]
    API["Kubernetes API / Admission"]
  end

  subgraph Z6["Z6 - Runtime zone"]
    Node["Node / Container runtime"]
    Pod["inventory-api Pod"]
  end

  subgraph Z7["Z7 - Data services"]
    Secrets[("Secret manager")]
    DB[("Inventory database")]
    External["External API"]
  end

  subgraph Z8["Z8 - Observability"]
    Logs[("Log / Audit / SIEM")]
  end

  Dev -->|"Commit / Pull request"| Git
  Git -->|"Source / Trigger"| CI
  Dep -->|"Package / Base image"| CI
  CI -->|"Build output"| Scan
  Scan -->|"Scan result"| SBOM
  CI -->|"Image digest"| Sign
  SBOM -->|"Metadata"| Sign
  Sign -->|"Signed image + evidence"| Registry
  Deploy -->|"Manifest + digest"| API
  API -->|"Approved workload"| Node
  Node -->|"Pull request: digest"| Registry
  Registry -->|"Image manifest / layers"| Node
  Node -->|"Start container"| Pod
  User -->|"HTTPS request"| Pod
  Pod -->|"Workload identity request"| Secrets
  Secrets -->|"Scoped credential"| Pod
  Pod -->|"Authenticated query"| DB
  Pod -->|"Authorized API call"| External
  Pod -->|"Application events"| Logs
  Node -->|"Runtime / audit events"| Logs
```

The diagram above illustrates the main zones. In an actual diagram, clearly mark boundaries between subgraphs and add protocols, identities, and permissions. For example, CI → Registry uses a build identity with push rights; Node → Registry uses a pull identity. These two flows should not be merged because their permissions and impacts differ.

### 6.2. Describing Critical Flows

| Flow | Details to record | Verification points |
|---|---|---|
| Commit → Git | Code, Dockerfile, charts, pipeline config | Review, branch protection, write permissions, and contributor origin |
| Git → CI | Source, commit ID, trigger, PR metadata | Does the job run untrusted code? Which secrets are injected? |
| Dependency → CI | Packages, base images, plugins/actions | Source, version, checksum/digest, substitutability |
| CI → registry | Image, SBOM, provenance, signature | Could the runner be compromised? Is the signing identity right? Can push rights be reused? |
| Deployment → API | Manifest, digest, service account, security context | Who can deploy? Which conditions does admission check? |
| Node → registry | Image pull by digest | Does the node only have pull rights? Are source and digest verified? |
| Pod → secret manager | Secret retrieval request | Can workload identity be spoofed? Are permissions overly broad? |
| Pod → database | Queries and returned data | Role-based permissions, network path, encryption, audit |
| Pod/node → log | Events, processes, network, request metadata | Do logs leak secrets/PII? Can trails be modified/deleted? |

### 6.3. Distinguishing Data Flows from Control Flows

In container platforms, some operations look like “configuration” yet carry control impact:

- A CI trigger can cause a runner to execute code supplied by a contributor.
- A manifest can instruct Kubernetes to create a Pod with a specific service account or volume mount.
- An admission policy can accept or reject a deployment.
- A Deployment controller can swap replicas and images.
- A Pod can request a token to access the API or secret manager.

Therefore, beyond the payload transmitted, explicitly record **the action the receiver executes**. A validly submitted manifest can still request excessive privileges if admission does not inspect it.

## 7. Using STRIDE to Identify Threats on a DFD

STRIDE classifies threats into six categories:

| Category | Question | Example in container security |
|---|---|---|
| **S — Spoofing** | Can an attacker impersonate a user, service, node, or build identity? | A job impersonates a build identity permitted to sign/push images |
| **T — Tampering** | Can code, images, manifests, SBOMs, logs, or data be modified without authorization? | An image tag's content is swapped after scanning |
| **R — Repudiation** | Can an action be denied due to missing evidence or untrustworthy logs? | Inability to link a deployment to a commit and approver |
| **I — Information Disclosure** | Can secrets, tokens, data, or sensitive metadata be read without authorization? | A CI token appears in logs or image layers |
| **D — Denial of Service** | Can CPU, RAM, storage, connections, or control capacity be exhausted? | A Pod spawns unbounded workloads or requests exhaust node resources |
| **E — Elevation of Privilege** | Can an identity or process obtain higher privileges? | A container can access the Docker socket or holds an overly broad service account |

Not every element is equally susceptible to every STRIDE category. Apply them by element and flow:

- **External Entities:** can be spoofed, abuse permissions, or repudiate actions.
- **Processes:** can suffer spoofed inputs, tampering, data disclosure leaks, resource exhaustion, or privilege escalation.
- **Data Stores:** can be read without authorization, modified/deleted, made unavailable, or lack audit trails.
- **Data Flows:** can be eavesdropped on, spoofed, altered, replayed, or redirected.

### 7.1. Example Analysis of One Flow

The CI runner → registry flow carries production images, SBOMs, and provenance. The CI identity has push access to the `apps/inventory-api` repository.

| STRIDE | Scenario | Investigation questions |
|---|---|---|
| S | Runner/job is impersonated or credentials are stolen | Which identity does the registry authenticate? Is it bound to the repository and workflow? |
| T | Image or metadata is altered during publish | Where is the digest computed? Does the signature bind the right digest? Can tags be overwritten? |
| R | Unable to determine which job pushed the image | Are audit logs, commit ID, build ID, and provenance present? |
| I | Push token or internal information leaks | Do credentials appear in logs, caches, layers, or artifacts? |
| D | Job pushes massive images/layers filling up the registry | Are quotas, storage limits, and safe cleanup mechanisms enforced? |
| E | Build job holds registry or cluster admin rights | Do push rights extend to delete/admin/deploy? |

Each finding requires a clear description of **exploit preconditions, affected assets, consequences, existing controls, and gaps**. Writing merely “registry is insecure” is insufficient for assigning remediation work.

## 8. From Threats to Controls

Threats must be translated into verifiable actions. The table below gives examples for paths in the DFD:

| Path / Boundary | Typical Threat | Controls to Consider | Verification Evidence |
|---|---|---|---|
| Contributor → Git → CI | Malicious PR triggers a job with secrets | Separate fork/untrusted pipelines; withhold secrets from untrusted jobs; ephemeral/isolated runners; review pipeline changes | Test PR from fork; confirm job receives no credentials |
| Dependency → CI | Package/base image replaced or compromised | Pin versions/digests; verify sources; scan dependencies/images; restrict download sources | Lockfiles, allowlists, scan reports, digests |
| CI → Registry | Build credentials stolen or image replaced | Short-lived identities; repo-scoped push rights; separate read/write access; audit; sign images and provenance | IAM policy, push logs, signatures and attestations |
| Registry → Cluster | Forged or wrong-source image deployed | Deploy by digest; admission verifies signature, identity, and attestation per policy | Test unsigned/badly signed image rejected; admission logs |
| Control plane → Pod | Manifest requests excessive privileges | Least-privilege RBAC; Pod Security Admission; admission policies; exception reviews | Test privileged/hostPath manifest blocked |
| Pod → Host | Container exploited to break isolation | Do not run privileged; drop unnecessary capabilities; seccomp; read-only filesystem; patch node/runtime | Security context, node baseline, policy tests |
| Pod → Secret manager | Workload reads another service's secrets | Dedicated workload identity; per-secret permissions; short-lived tokens; audit and rotation | Test identity A cannot read secret B |
| Pod → Database/API | Privilege abuse or lateral movement | Network policy / egress control; service auth; least-privilege data access; rate limiting | Test allowed/blocked connections; audit |
| Runtime → Observability | Attacker deletes logs or exposes data | Ship logs outside workload; separate read/write access; integrity protection; secret redaction | Verify log redaction, permissions, and retention |

### 8.1. Layered Controls Do Not Replace One Another

- **Transport encryption** protects data in flight but does not determine whether the recipient is authorized to read that data.
- **Image scanning** helps detect known problematic components but does not guarantee zero-day safety or secure runtime configuration.
- **Image signatures** verify signing origin and artifact integrity by digest; a signature does not prove the code is benign.
- **SBOMs** reveal packaged components; an SBOM does not patch dependencies on its own and must be bound to the exact digest.
- **PSA restricted** sets a baseline for Pod configuration; it does not replace signature checks, secret managers, network controls, RBAC, and runtime monitoring.
- **NetworkPolicy** restricts parts of Pod/endpoint traffic according to CNI capabilities; it does not replace API authentication and authorization.
- **Logs/alerts** enable observation and response; they do not block unauthorized actions without preventive controls.

A threat model must show how control layers work together along an attack path and pinpoint gaps if one layer fails.

## 9. Deep Dive Example: Over-Privileged Pod Access

Suppose `inventory-api` runs in the `inventory-prod` namespace. The Pod receives requests from a gateway, reads a database connection secret, and queries the database. A manifest configuration accidentally binds a service account authorized to read all Secrets in the namespace and leaves automatic token mounting enabled.

### 9.1. Redrawing the Relevant DFD Portion

```mermaid
flowchart LR
  Client["API client"]
  Gateway["Gateway"]
  DB[("Inventory DB")]
  subgraph WORKLOAD["Workload zone: inventory-prod"]
    Pod["inventory-api Pod"]
  end
  subgraph CONTROL["Kubernetes control plane"]
    KAPI["Kubernetes API"]
    SecretStore[("Kubernetes Secrets")]
  end
  Client --> Gateway
  Gateway --> Pod
  Pod -->|"Service account token"| KAPI
  KAPI -->|"List / Get Secrets"| SecretStore
  Pod -->|"Database credential"| DB
```

The trust boundary lies between the workload and the Kubernetes control plane; the service account token and RBAC determine which API operations the Pod can invoke. This diagram prompts a crucial question: **the Pod needs database access, so why does it need permission to read every Secret via the Kubernetes API?** Retrieving credentials and accessing business data are two separate concerns. Credentials can be delivered directly via a secret manager or narrowly mounted secrets without granting Secret-listing permissions to the service account.

### 9.2. STRIDE Analysis and Consequences

| Category | Specific Scenario | Impact |
|---|---|---|
| S | Service account token is stolen and used from another process | Impersonates the workload to call the API |
| T | Attacker modifies a Secret if the service account has write access | Replaces credentials or application config |
| R | Audit logs do not capture the proper subject or request | Difficult to trace Secret read operations |
| I | Compromised Pod lists other Secrets in the namespace | Exposes credentials of other services |
| D | Pod floods the API or spawns workloads exhausting resources | Impacts control plane/application availability |
| E | Secret read access combined with another token creates an escalation path | Expands scope from one Pod to other services |

### 9.3. Reducing the Risk

1. **Developers** confirm whether the application actually calls the Kubernetes API. If not, set `automountServiceAccountToken: false`; do not request list/get Secret permissions in the app.
2. **Platform team** creates a dedicated service account per workload instead of reusing a broad default account; injects secrets through approved mechanisms; configures RBAC and admission to block inappropriate privileges.
3. **Security team** reviews the permission model, assesses blast radius if the Pod is compromised, and specifies audit and test criteria.
4. **All three teams** verify the Pod cannot read Secrets of other services, tokens are not mounted when unnecessary, and logs/audits identify the accessing principal.

Example baseline security context for a workload needing no special privileges:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: inventory-api
  namespace: inventory-prod
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65532
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.com/apps/inventory-api@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

This is an illustrative snippet, not a complete production manifest. Replace the digest with a real value; the application must support running under an unprivileged UID and a read-only filesystem. If Kubernetes tokens or secrets are needed, design a dedicated provisioning flow and verify corresponding policies.

## 10. Risk Assessment and Prioritizing Work

Not all threats carry the same priority. A finding should be evaluated across:

- **Impact:** which assets, data, services, and tenants could be affected?
- **Likelihood:** which actors can reach it? Do realistic exploit preconditions exist?
- **Path:** can an actor traverse from the Internet to a workload, Pod to node, or CI to registry?
- **Privilege and scope:** does the action require special credentials? If successful, where can the attacker pivot?
- **Existing controls:** do they prevent, detect, or limit damage? Have the controls been verified?
- **Detection and recovery:** do inventory, audit logs, rollback, backups, and on-call owners exist?

A qualitative scale can align discussion:

| Level | Reference characteristics | Suggested handling |
|---|---|---|
| Critical | Viable exploit path leading to high privilege compromise, widespread sensitive data exposure, or multi-workload impact | Contain and remediate urgently per incident procedures |
| High | Critical assets threatened under realistic exploit conditions; weak compensating controls | High priority, assigned owner, short remediation SLA per policy |
| Medium | Meaningful impact but constrained by permissions, scope, or active controls | Plan remediation and track via ticket |
| Low | Minor impact or unlikely exploit path in the current context | Record and address in an appropriate cycle |

This is a discussion reference scale, not a replacement for your organization's risk rating methodology. Similarly, a CVE's CVSS score alone does not dictate workload priority: evaluate exploitability, exposure, data sensitivity, and effective privileges.

### 10.1. From Findings to a Risk Register Entry

Each risk should follow this structure:

> **Because of** [condition/weakness], **an actor capable of** [action across flow/boundary], **can** [impact on asset], **leading to** [business consequence]. **Existing controls** are [evidence]; **the gap** is [what remains unprotected]. **Next action** is [specific task], executed by [owner] before [due date].

Example:

> Because pull requests from forks can trigger a build job with access to the registry token, an untrusted contributor could cause the job to leak the token or push a forged image, leading to replacement of the deployed artifact. The current pipeline checks build success but does not segregate credentials by PR origin. The platform team needs to separate untrusted jobs from release jobs and test using a fork pull request; the security team will validate the no-secret criterion.

This phrasing explicitly specifies **condition, flow, asset, consequence, controls, and owner**. The receiving team can act immediately without guessing what the finding means.

## 11. Verifying the Model Through Questions and Safe Tests

A DFD is a model of the system, not proof that the real system behaves like the diagram. After drawing, verify each flow against actual configurations and behavior.

### 11.1. DFD Review Checklist

- [ ] Scope, environments, owners, and assumptions are documented.
- [ ] External entities, processes, data stores, and directed arrows are present.
- [ ] Critical flows specify data content, protocol, identity, and permissions.
- [ ] Boundaries are marked wherever identity, privileges, governance, or trust levels change.
- [ ] Paths for source, dependencies, CI secrets, images, SBOMs, signatures, manifests, and logs are represented.
- [ ] Relationship from image digest to running workload is shown.
- [ ] Paths from Pods to the Kubernetes API, host, secret manager, databases, and Internet are examined.
- [ ] Assumptions about TLS, signatures, RBAC, NetworkPolicy, admission, and audit have supporting evidence.
- [ ] STRIDE has been applied to critical processes, data stores, and flows.
- [ ] Each risk has impact, owner, mitigation, and closure criteria.
- [ ] Out-of-scope and unverified items are explicitly noted.

### 11.2. Verification via Safe Testing

Tests that can prove controls are working:

| Modeled control | Verification test |
|---|---|
| Fork PRs cannot read secrets | Open a test PR in a sandbox repo and inspect variables/mounts/credentials available to the job |
| Registry only permits build identity to push | Attempt pushing to a test repository using an unauthorized identity; confirm denial and audit entry |
| Deployment only accepts verified images | Attempt deploying a test image lacking a signature or with wrong identity; admission must reject it |
| Workload cannot read other Secrets | Use a test service account to query unauthorized API resources; confirm rejection |
| Pods cannot use privileges outside baseline | Apply a test manifest with privileged, host namespace, or forbidden capabilities; policy must warn/deny in the intended mode |
| NetworkPolicy restricts paths | Test connectivity from source Pod to both allowed and disallowed endpoints |
| Logs do not contain secrets | Send test data containing dummy tokens; confirm logs/traces/alerts are redacted and sensitive values are not stored |

Test only in authorized environments and accounts. Never use real credentials or production-impacting payloads to prove a hypothesis.

### 11.3. Updating the Model When Architecture Changes

The threat model should be reviewed whenever:

- A new registry, runner, builder, CI plugin, or dependency source is added.
- Signing methods, SBOM storage, credential issuance, or provenance verification change.
- Workloads move to a new cluster, cloud account, namespace, or tenant.
- Service accounts, RBAC, admission policies, CNI, runtime, or node configurations change.
- New data flows, external APIs, or secret types are introduced.
- A severe CVE, security incident, or unmodeled attack path emerges.

You do not need to redraw the entire system for every minor change. Identify the affected portion of the DFD, re-evaluate related trust boundaries, and update dependent risks.

## 12. Collaboration Across Three Teams

A threat model is only useful if it produces concrete decisions and work items:

| Role | Contribution when building the DFD | Post-assessment responsibility |
|---|---|---|
| Developers | Describe business flows, dependencies, secrets, app permissions, input/output data | Fix code, Dockerfiles, manifests, and workload permissions; add tests |
| Platform team | Describe CI, runners, registry, Kubernetes API, nodes, runtime, identities, and logging | Configure guardrails, RBAC, registry, admission, networking, telemetry, and operational evidence |
| Security team | Challenge actors, trust boundaries, assets, STRIDE threats, and risk levels | Define standards, review threat models, validate controls, track exceptions, and coordinate response |

Hold a review session with representatives from all three teams. The diagram author walks through the paths; each owner confirms their section; security challenges assumptions and attack paths. If nobody confirms a flow or permission, mark it **unverified** and create an investigation task.

### 12.1. Threat Model Record Template

Use the following concise template per workload:

```markdown
# Threat Model: <workload-name>

## Scope
- Goal:
- Environment:
- Owners:
- Out of scope:

## Assets
| Asset | Classification | Owner | Impact if compromised |
|---|---|---|---|

## Actors and assumptions
| Actor | Capabilities | Access points |
|---|---|---|

## DFD and trust boundaries
- Diagram version:
- Trust zones:
- Critical flows:
- Identities/privileges across each boundary:

## Risk register
| ID | STRIDE | Flow/boundary | Preconditions | Impact | Severity | Owner |
|---|---|---|---|---|---|---|

## Remediation and verification
| ID | Control | Evidence | Owner | Due date | Status |
|---|---|---|---|---|---|

## Exceptions and residual risk
- Rationale:
- Scope:
- Compensating controls:
- Approver:
- Expiration date:

## Sign-off
- Application representative:
- Platform representative:
- Security representative:
- Review date:
```

This template can be expanded to fit organizational workflows. Never put real tokens, passwords, private keys, or secret values in diagrams or records.

## 13. Common Pitfalls When Drawing Data Flows and Trust Boundaries

| Pitfall | Why it is dangerous | How to fix |
|---|---|---|
| Drawing only subnets, firewalls, and ports | Fails to show who sends data, under which identity, and with what privileges | Add processes, data stores, flow directions, and identities |
| Drawing one giant box labeled Kubernetes | Obscures API, admission, nodes, runtime, Pods, and distinct permissions | Decompose along administrative and privilege boundaries |
| Drawing only business requests, omitting images/secrets/metadata | Misses supply chain attack paths and control privileges | Include source, CI, registry, SBOM, tokens, manifests, and audit |
| Treating every component inside the cluster as trusted | A compromised Pod can move laterally or touch the host | Treat each workload as its own identity; control egress, RBAC, and runtime |
| Marking TLS as “already secure” | TLS does not solve application authorization, malicious inputs, or forged images | Specify authentication, authorization, integrity, and policy at the destination |
| Treating signatures as proof of zero vulnerabilities | Signatures only verify artifacts against a signing identity/policy | Combine scanning, SBOMs, provenance, policy, and runtime checks |
| Ignoring logs, caches, and secret copies | Sensitive data can persist in unexpected places | Map temporary stores, logs, backups, and rotation flows |
| Omitting owners or assumptions | Findings go unverified and nobody remediates them | Assign an owner, evidence, and due date to each risk |
| Drawing the diagram once and letting it go stale | Architecture and permissions drift, invalidating conclusions | Tie threat model updates to architecture reviews and release workflows |

## 14. Practice Exercises

### Exercise 1 — Draw a DFD for an Image

**Context:** A team receives pull requests, CI builds an image, scans for CVEs, generates an SBOM, and pushes the image to a registry. A deployment controller deploys the image by tag into Kubernetes. Nodes pull the image and start Pods.

Requirements:

1. Draw external entities, processes, data stores, and flows.
2. Mark at least four trust boundaries.
3. For each flow, note data, identity, and permissions.
4. Propose how to link commits, SBOMs, signatures, digests, and workloads.

**Hint:** Focus on boundaries between PR and CI, CI and registry, registry and deployment, and control plane and runtime. Ask whether tags can be overwritten and whether nodes verify the right artifact.

### Exercise 2 — Find Attack Paths from a Pod

**Context:** A Pod runs as root, has `privileged: true`, mounts `hostPath`, automatically receives a service account token, and is allowed egress to the Internet. The application reads secrets to access a database.

Requirements:

1. Draw the DFD from the Pod to host, Kubernetes API, secrets, database, and Internet.
2. Mark Pod/host, workload/API, and workload/data-service boundaries.
3. Apply STRIDE to find at least four threats.
4. Pick three priority controls and describe verification tests.

**Hint:** Do not just write “container has high privileges”. Describe which assets those privileges let the process touch, under what conditions an attacker exploits them, and how far impact can spread.

### Exercise 3 — Challenging Trust Assumptions

An existing diagram states:

- CI is trusted because it runs inside the internal network.
- Registry is trusted because it requires login.
- Image is trusted because it has a signature.
- Pod is trusted because it runs in the production namespace.

For each assumption, state:

1. A scenario that invalidates the assumption.
2. Evidence needed to verify it.
3. Controls to reduce risk if the assumption fails.

**Hint:** An internal network does not guarantee runners cannot be compromised; login does not prove credentials have minimal scope; a signature does not prove content is benign; a namespace does not isolate every resource automatically.

## 15. Completion Criteria for a Threat Model

A threat model is ready for architecture or release review when:

- Scope and assumptions are agreed upon.
- Critical assets, actors, processes, data stores, and flows are identified.
- Trust boundaries reflect changes in identity, privileges, governance, and data classification.
- Flows for build, artifacts, deployment, secrets, business data, and observability are examined.
- Threats are described via STRIDE or an equivalent method, tied to specific flows/boundaries.
- Risks include impact, priority, owner, mitigations, and verification evidence.
- Exceptions list an approver, bounded scope, and expiration date.
- Application, platform, and security teams have reviewed their respective areas.
- Triggers exist to update the model when flows, permissions, or components change.

## References

- [OWASP — Threat Modeling](https://owasp.org/www-community/Threat_Modeling): threat modeling processes and approaches.
- [Microsoft — Threat Modeling Tool overview](https://learn.microsoft.com/en-us/azure/security/develop/threat-modeling-tool): modeling concepts, DFDs, and STRIDE analysis.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): baseline and restricted profiles for Pod configuration.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): controlling network flows between workloads.
- [Kubernetes — Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): authorization and protection of Secrets.
- [Sigstore — Verifying Signatures](https://docs.sigstore.dev/cosign/verifying/verify/): verifying artifact signatures and signing identities.
- [SLSA](https://slsa.dev/): software artifact provenance and supply chain assurance concepts.

**Core takeaway:** DFDs show how data, artifacts, and privileges travel through a system; trust boundaries show where identities, permissions, and trust levels must be re-verified. Combining these two views with STRIDE enables teams to uncover attack paths across build, distribution, and runtime, and assign clear ownership for remediation.
