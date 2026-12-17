# Malicious Image and Registry Account Takeover Scenarios

> **Module context:** **DEVSECOPS_CONTAINER_SECURITY** builds container security thinking from image design and build, vulnerability scanning, and SBOM generation, through registry distribution, to workload execution. This lesson in the **Threat Modeling** chapter focuses on two supply chain risks: **malicious behavior introduced into an image** and **compromise of identities holding registry privileges**. These risks connect directly to Linux privilege controls, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response.

An image can be completely valid per the OCI format, stored in a private registry, and show zero critical CVEs, yet still contain code that steals data or performs unauthorized actions. A registry account can have a strong password and still be abused if CI/CD tokens leak, push permissions are overly broad, or release workflows are hijacked. **Image trustworthiness depends on the chain of identities, permissions, and evidence from source to deployment**, not merely where the image is stored.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Identify assets to protect, actors, entry points, trust boundaries, and attacker objectives in the container supply chain.
2. Interpret malicious-image scenarios originating from base images, dependencies, build pipelines, registries, and deployment workflows; distinguish **malicious behavior** from **accidental vulnerabilities**.
3. Model how registry account or token compromise leads to tag tampering, forged artifact distribution, sabotage, or data theft, and cascading impact on Kubernetes.
4. Place controls across multiple boundaries: CI identities, push/pull scopes, digest pinning, signatures and provenance, admission policies, runtime sandboxing, and audit logs.
5. Plan detection, containment, recovery, and evidence preservation upon signs of image replacement or unauthorized registry access.

## 2. Hypothetical Environment and Threat Model Scope

Suppose a team operates the `orders-api` application via this workflow:

- Developers modify code in Git, open pull requests, and merge into a release branch.
- CI/CD reads source, fetches base images and dependencies, builds the image, generates an SBOM, scans for vulnerabilities, and pushes artifacts to `registry.example.org`.
- A deployment tool updates the Deployment in Kubernetes. Nodes pull the image and run Pods with granted service accounts, secrets, and network permissions.
- Audit logs from Git/CI/registry/cluster and runtime telemetry are collected centrally.

The registry hosts repositories `team/orders-api` and `team/base`. Assumed roles include developer, release job, registry administrator, cluster deployer, and read-only workload puller. This is an **illustrative system**, not a specific vendor's configuration.

~~~mermaid
flowchart LR
    Dev["Developer / Git"] -->|PR / commit| CI["CI build runner"]
    Base["Base image + packages"] --> CI
    CI -->|"Push image, SBOM, attestations"| Reg[("Container registry")]
    CI -->|"Release metadata"| GitOps["GitOps / CD"]
    GitOps -->|"Image reference"| K8s["Kubernetes API + admission"]
    Reg -->|"Pull by digest"| Node["Worker node / runtime"]
    K8s --> Node
    Node --> Pod["orders-api Pod"]
    Pod -->|"API token / secrets"| Secrets["Kubernetes + external services"]
    IdP["Identity provider / CI credentials"] --> CI
    IdP --> Reg
    Reg -. "Audit events" .-> Mon["Security monitoring"]
    CI -. "Build evidence" .-> Mon
    K8s -. "Audit events" .-> Mon
    Pod -. "Runtime signals" .-> Mon
~~~

### 2.1. Assets and Consequences to Protect

| Asset | Value to protect | Consequence if compromised |
|---|---|---|
| Source, dependency lockfiles, build recipes | Integrity of content entering the build | Malware integrated before or during build |
| Build runners, credentials, and signing identities | Ability to produce trusted artifacts/attestations | Forged artifacts appear validly released |
| Image manifests, layers, digests, and tags | Release integrity and traceability | Workloads receive unexpected content |
| Registry accounts, tokens, repositories, and policies | Read/write/delete rights and image distribution availability | Images swapped/deleted; private artifacts pulled without authorization |
| SBOM, provenance, signatures/attestations | Ability to verify components and origin | Trust decisions rely on forged or missing evidence |
| Deployments, service accounts, secrets, nodes | Workload integrity and operational secrets | Secret theft, unauthorized API actions, lateral movement |
| Audit logs, CI and registry events | Incident detection and post-incident investigation | Inability to determine scope and time of compromise |

### 2.2. Actors and Assumed Capabilities

- **External actors:** can publish public images/packages, submit pull requests, or phish users for credentials; initially have **no** access to the internal registry.
- **Holders of leaked credentials:** possess leaked tokens or sessions; action scope is **bounded by the actual permissions of that credential**.
- **Insiders or over-privileged accounts:** hold build, push, tag-edit, artifact-delete, or policy-change permissions.
- **Compromised supply sources:** base images, libraries, build plugins, runners, or signing systems can produce malicious artifacts without developer intent.

These are assumptions for defensive design, **not assertions of an actual breach**. Risk levels vary with registry, authentication mechanism, pipeline design, and runtime privileges.

### 2.3. Trust Boundaries

| Boundary | Questions the system must answer |
|---|---|
| Internet → source/packages/base image | Who can produce input content? How are source, version, and digest verified? |
| Source → build runner | Which commits can trigger releases? Who can edit workflows and build scripts? Can runners leak state or secrets across jobs? |
| Build runner → registry | Which identity can push to which repo? Can it overwrite tags or delete images? When and by whom are artifacts signed? |
| Registry → CD/Kubernetes | Does the cluster enforce the **exact digest** inspected/approved? Who can alter image references? |
| Kubernetes → Pod → internal services | Which secrets, APIs, and systems can the workload access? If malware runs, what is the blast radius? |
| Systems → audit/monitoring | Are logs independent of compromised identities? Is evidence sufficient to trace artifact and identity changes? |

**Direct scope of this lesson:** two incident families leading to malicious images being distributed or run. Scenarios like Kubernetes API compromise, node ransomware, or Git intrusion act as **entry or propagation paths** in the model; each system requires its own deeper threat model if analyzed extensively.

## 3. Threat Modeling Methodology for the Image Supply Chain

A useful threat model specifies **who performs which action, across which boundary, affecting which asset**, then links verifiable controls. STRIDE serves as a questioning framework:

| STRIDE Category | Manifestation in registry/image scenarios |
|---|---|
| **S — Spoofing** | Using a CI credential, registry token, or signing identity not belonging to the caller |
| **T — Tampering** | Retargeting a tag to another digest, editing build workflows, planting malware in dependencies |
| **R — Repudiation** | Insufficient audit logs to identify which actor pushed, re-tagged, or altered policy |
| **I — Information disclosure** | Unauthorized pull of private images, reading secrets in layers, or stealing runtime data |
| **D — Denial of service** | Deleting images/tags, blocking pulls, leaving repositories without valid release artifacts |
| **E — Elevation of privilege** | A token needing push to one repo granted admin across many repos; Pod code exploiting overly broad RBAC or mounts |

Walk through these questions for each scenario:

1. **Preconditions:** does the attacker need push rights, workflow edit access, tag-swap rights, or merely publishing a public dependency?
2. **Attack path:** what steps lead from input to runtime behavior? Which are mandatory, and which are optional possibilities?
3. **Choke points:** who verifies source, artifacts, signers, provenance, and digests? Do checks actually block releases?
4. **Signals:** do logs capture before/after states and attribute the acting identity?
5. **Residual impact:** if one defense layer is bypassed, what limits workload privileges to contain damage?

Example of a strong threat statement:

> A release token with push access to repository `team/orders-api` leaks. The attacker uses this token to reassign the digest behind the `prod` tag. If CD deploys by tag without verifying signatures/digests, a new Pod rollout can pull an unapproved artifact and execute under a service account permitted to call internal APIs.

This statement clearly specifies **actor, preconditions, boundary, impact, and control placement**. Saying “the registry is insecure” is too vague to test.

## 4. Scenario 1 — Malicious Image Entering the Pipeline via Dependencies

### 4.1. Conceptual Attack Path

Suppose a dependency or base image trusted by the project is altered by an untrusted source, or a maintainer with publish rights has their account compromised. The pipeline still builds cleanly and pushes the image under the official name.

~~~mermaid
flowchart LR
    X["Compromised dependency/base source"] --> A["CI fetches version with payload"]
    A --> B["Image builds successfully"]
    B --> C["Scanner misses malicious code"]
    C --> D["Registry accepts artifact"]
    D --> E["CD deploys"]
    E --> F["Payload executes in Pod"]
    F --> G["Abuses secrets / network / APIs per granted privileges"]
~~~

This is a **behavioral model** for placing controls, not instructions for building payloads.

A malicious image can perform normal application work while simultaneously executing unapproved logic, such as exfiltrating environment variables to an unfamiliar destination, downloading another executable at startup, or polling internal services. CVE scanners detect **cataloged vulnerabilities**, not necessarily malicious intent. An image with an SBOM likewise does not guarantee every component or behavior is safe.

### 4.2. Variants to Consider

| Insertion point | Enabling conditions | Investigation indicators | Mitigations |
|---|---|---|---|
| Base image | Mutable tags used; unverified source | Base digest changes without a corresponding version upgrade decision | Pin base by digest; governed update and source verification process |
| Dependencies | Unpinned versions, fetched from untrusted registries | Unexpected lockfile/dependency graph changes; package published by unfamiliar actor | Lockfiles/hashes, source allowlists, reviews, and SBOMs |
| Build scripts/plugins | Broad permissions to edit workflows | Builds run unreviewed extra jobs/scripts; provenance mismatches expectations | Branch protection, independent reviewers, ephemeral runners, restricted secrets |
| Image layers | Copying entire context or unintended files into the image | Files/entrypoints differ from review; scanner flags leaked secrets or unexpected binaries | Minimal build context, multi-stage builds, final image inspection |
| Runtime bootstrap | Container permitted to download new code at startup | Outbound connections or new processes deviating from baseline | Egress restrictions, read-only rootfs, non-root, runtime monitoring |

Blocking solely on “CRITICAL CVEs” will not stop this entire class of scenarios. You must measure the integrity of **inputs and the build process**, not just library vulnerability counts.

### 4.3. Are Signatures and Provenance Sufficient?

- **Image signatures** bind an artifact (typically by digest) to a key/identity. They prove a cryptographic tie to a trusted identity, **not that the software is non-malicious**.
- **Provenance/attestations** describe source, workflow, and build environment. Their value depends on builder trustworthiness, release workflow integrity, and **verifiers matching all expected fields**.
- If a compromised pipeline is still permitted to sign, a malicious image can carry a valid organizational signature. Investigation must then examine **build origin and signing identity scope**, not merely “signature verified” status.
- SBOMs provide component visibility and CVE lookup, not complete detection of malicious logic.

Therefore, combine source review, dependency controls, builder identity, artifact provenance, signatures, admission checks, and runtime least privilege.

## 5. Scenario 2 — Registry Account Takeover to Replace Release Images

### 5.1. Possible Starting Points

An identity with registry privileges can be compromised via phishing, credential reuse, tokens leaked in CI logs, committed secrets, compromised runners, or unrevoked shared rights after staff departures. **2FA protects human interactive logins** but does not replace scoping and protecting **already-issued access tokens**.

Permission types to distinguish:

- **Pull/read:** download authorized images, metadata, and artifacts. If private repos hold sensitive code or mistakenly embedded secrets, this constitutes information disclosure.
- **Push/write:** upload new images/tags/artifacts to permitted repositories; can tamper with releases if deployment trusts those references.
- **Delete/administration:** delete artifacts, alter access rights, create/revoke tokens, or change registry configuration depending on the provider.

Compromising a **read-only** token does not grant image push rights. Impact scope can only be confirmed after inspecting the leaked credential's **scope, resources, expiration, audience, and observed events**.

### 5.2. Attack Chain and Blocking Points

~~~mermaid
flowchart TD
    A["Registry credential leaked/compromised"] --> B{"Effective permissions?"}
    B -->|"Read-only"| C["Pull private images / metadata"]
    B -->|"Push to release repo"| D["Push artifact or reassign tag"]
    B -->|"Admin/delete"| E["Alter policy / delete artifacts"]
    D --> F{"Does CD verify digest + signer + build origin?"}
    F -->|"No or misconfigured"| G["Workload may receive unapproved image"]
    F -->|"Yes, properly enforced"| H["Reject non-compliant image"]
    G --> I{"Are runtime privileges restricted?"}
    I -->|"Weak"| J["Impact on secrets / APIs / network can expand"]
    I -->|"Strong"| K["Impact bounded, investigation still required"]
~~~

A tag like `orders-api:prod` is a **mutable pointer to a digest**. If an actor can update tags and new Pods launch using that tag reference, those Pods may run different content than before. Exact behavior depends on `imagePullPolicy`, node caches, and how CD creates Pods. Kubernetes recommends **digests** to fix image content; `imagePullPolicy: Always` neither makes a tag immutable nor verifies signatures. Once an exact digest is pinned, moving a tag **does not alter the bytes** a Pod fetches for that digest.

### 5.3. Timeline Walkthrough

| Illustrative timestamp | Event | What is observable | Cautious interpretation |
|---|---|---|---|
| T0 | CI releases approved digest `sha256:A...` | Build logs, attestation, tag/digest mapping | Preserve evidence of **approved** artifacts |
| T1 | Registry logs activity from release identity at unusual hour | Audit event, source IP/identity/session if logged | Anomaly is a signal, **not standalone proof of compromise** |
| T2 | Tag `prod` now points to digest `sha256:B...` | Registry event or tag resolution snapshot | Reconcile with release tickets and signer |
| T3 | Several new Pods use digest B | Pod spec/status, image ID, admission logs | Blast radius depends on nodes, policies, and rollout window |
| T4 | Runtime emits previously unseen outbound traffic | Network logs, DNS, process events | Verify destination, process, purpose; do not assume exfiltration automatically |
| T5 | Security team confirms unauthorized change | Correlated evidence from CI, registry, GitOps, and runtime | Trigger incident response and hunt everywhere digest B ran |

**Crucial point:** looking only at “the tag currently points to digest B” does not tell you how B was pushed previously, by whom, or which Pods ran it. Investigation requires **retaining historical data** correlated by identity, repository, digest, timestamp, and workload.

### 5.4. Variants Within the Same Threat Family

| Variant | Potential impact | Key defenses |
|---|---|---|
| Leaked CI token with push to one repo | Push/re-tag artifacts within that repository | Job/repo-scoped short-lived tokens, pre-deploy image verification |
| Compromised registry admin account | Alter permissions, delete tags, change policies, access multiple repos | MFA/SSO for humans, separate admin roles, approvals, independent audit |
| Altered release pipeline | Can push **and sign** malicious images using trusted identity | Workflow/branch protection, trusted builders, provenance and identity/source checks |
| Compromised signing key or identity | Trusted identity's signatures can be abused | Protect keys/identities, bind to repo/ref/workflow, rotation and trust revocation |
| Registry outage / artifact deletion | New deployments fail pulls, slow recovery | Retention/backups, controlled artifact mirrors, recovery plans |
| Leaked read-only rights | Private images pulled; IP/secrets exposed if mispackaged | Limit pull access, artifact inventory, keep secrets out of images |

## 6. Comparing the Two Scenario Families: “Malicious Image” vs. “Registry Takeover”

These two scenarios can occur independently or combine:

| Dimension | Malicious image from inputs/build | Registry account takeover |
|---|---|---|
| Initial compromised asset | Source, packages, base image, scripts, or builder | Credentials, tokens, sessions, roles, or admin rights |
| Point of tampering | During artifact creation | At distribution store or access rules |
| Can artifact carry valid signature? | Yes, if legitimate pipeline builds/signs bad content | Yes, if attacker also compromises signer or pipeline; not automatically from push rights alone |
| Caught by CVE scanning? | Not guaranteed because malicious code is not necessarily a CVE | No: CVE scanners do not detect token misuse |
| Strongest evidence | Commits, dependencies, build provenance, SBOM/diffs, signatures | Registry audits, IAM/token scopes, tag/digest mappings, event timelines |
| Choke points | Source review, dependency trust, builder integrity, signing/admission | IAM, least privilege, short-lived auth, tag immutability, digest/signature policies |
| Runtime aftermath | Runtime secrets, network, APIs, application data | Depends on distributed artifact and Pod rights; plus potential artifact loss |

**Causal relationship:** registry takeover is **one pathway** to distribute a malicious image, yet a malicious image can also emerge from a legitimate pipeline with zero unauthorized registry logins.

## 7. Context-Driven Risk Matrix and Prioritization

Instead of assigning arbitrary probabilities, assess qualitatively using known data: **available attack path** (e.g., existing overly broad credentials), **observability**, **blockability**, and **reasonable maximum impact**. The table below is an **illustrative discussion aid**, not a real system assessment.

| Threat ID | Assumptions and events | Primary impact | Illustrative priority | Data to verify |
|---|---|---|---|---|
| T-01 | Long-lived release PAT pushing to all repos leaks on a runner | Widespread artifact tampering | High | Scope, storage, expiration, audit, critical repos |
| T-02 | Public dependency modified outside review workflow | Malware enters image signed by standard pipeline | High if app handles critical secrets/data | Lockfiles, provenance, fetch scope, runtime behavior |
| T-03 | Mutable `prod` tag and CD does not enforce digests | Drift between approved and running artifacts | High if push access is unsegregated | Tag history, admission, Pod image IDs |
| T-04 | Read-only token leak on a public repo | Lower if no private data exists | Low/medium | Whether repo is truly public, effective rights, sensitive metadata |
| T-05 | Registry admin can delete everything with no recovery | Loss of deploy/recovery capability | High | Retention, backups, blast radius, break-glass procedures |

**How to use:** in workshops, replace “illustrative priority” with ratings grounded in real architecture and rationale. Risk rises when one credential holds broad rights, runtime holds high-value secrets, or audit and isolation are absent.

## 8. Designing Defenses at Each Boundary

### 8.1. Pre-Build: Input Governance

- Accept only reviewed source via branch protection; restrict workflow editors and release approvers.
- Pin base images by **trusted digests**; update proactively for patches rather than freezing digests forever.
- Manage lockfiles, avoid unapproved dependency sources, and diff dependencies/SBOMs between releases.
- Restrict build job network/secrets; use ephemeral runners and isolate workloads of differing trust levels.
- Monitor for anomalous build behavior (unexpected remote code execution, altered output files, artifact-to-provenance mismatches).

### 8.2. Inside CI/CD: Segregating Release Privileges

- Separate **build/test** jobs from **release/push** jobs; grant push rights only to approved release jobs.
- Use workflow-bound, short-lived identities where supported (e.g., OIDC federation). If using long-lived tokens, scope per repo and minimal actions with expiration and rotation.
- Never grant registry admin rights to runners or developers who only need push/pull.
- Never store tokens in source, Dockerfile `ARG`/`ENV`, image layers, or logs; use secret managers and proper injection.
- Protect signing keys/identities from anyone able to alter workflows or jobs; constrain signing scope to repo/ref/workflow where possible.

### 8.3. At the Registry: Integrity and Forensic Readiness

- Scope **pull**, **push**, **delete**, and **manage policy** by repository/team; keep service accounts separate from human accounts.
- Enable strong auth/SSO for administrators; periodically review unused tokens, anomalous sessions, departed staff accounts, and excess privileges.
- Where supported, enable **tag immutability** for release tags, retention rules, and deletion protection; test product-specific behavior.
- Store digests, signature subjects, build provenance, SBOMs, and version-to-digest mappings in an auditable manner.
- Enable audit logging for pushes, tag mutations, deletions, token create/revoke, access, and policy changes; forward logs to independently administered storage.
- Protect released artifacts and test backups/replication, especially for systems needing recovery during registry outages.

### 8.4. At CD and Admission: Verifying Content *Before* Execution

A strong policy set can require:

1. Images must originate from approved registries/repositories.
2. Pods must specify valid **digests**; digests must belong to the approved release set.
3. Signatures must be valid **and** match the expected signer identity/trust root; for keyless signing, also verify issuer and subject/workflow.
4. Attestations must match expected build source, builder, commit/ref, and approved release workflow; document trust bounds for any unverified fields.
5. Enforce policy in **enforce** mode across critical namespaces; cover both standalone Pods and Pods created by Deployments/Jobs/CronJobs per admission design.

Running `cosign verify` on a laptop only yields **point-in-time check evidence**. To stop a cluster from pulling non-compliant images, enforce verification at admission/deployment and define handling when the verifier or registry is unreachable.

### 8.5. At Runtime: Assuming a Malicious Image Might Still Slip Through

- Run as an unprivileged UID, `allowPrivilegeEscalation: false`, drop unneeded Linux capabilities, `seccompProfile: RuntimeDefault`, restrict mounts, and avoid `privileged`/host sockets.
- Mount only required secrets and grant least-privilege RBAC; for Pods not calling the Kubernetes API, consider `automountServiceAccountToken: false`.
- Restrict ingress/egress as needed alongside DNS/network telemetry; verify CNI enforces NetworkPolicy.
- Enable process, syscall, file, DNS, and network monitoring per node/tooling capabilities; investigate anomalies against baselines and context.
- Note: read-only filesystems, seccomp, and network policies **shrink blast radius**; they do not guarantee blocking all malware.

### 8.6. Defense-in-Depth Control Summary

| Layer | Prevention | Detection | When a control fails |
|---|---|---|---|
| Source/dependencies | Reviews, locking/pinning, trusted sources | Diffs, SCA, SBOMs | Pinpoint offending commit/package |
| Build/CI | Workflow protection, isolated runners, short-lived identity | Build logs, provenance, token issuance logs | Halt releases, revoke credentials |
| Registry | Least privilege, immutable release tags, retention | Push/tag/delete/access audits | Lock sessions/tokens, quarantine digest |
| Deploy/admission | Digest pinning, allowlists, signature/provenance policies | Admission failures/successes, GitOps diffs | Block further rollouts and isolate workloads |
| Runtime | SecurityContext, RBAC, NetworkPolicy, secret discipline | Process/network/API audits | Isolate Pods, rotate secrets, investigate data |

## 9. Safe Verification Examples: Tags, Digests, Signatures, and Pods

The examples below are **strictly for verification/defense** and use placeholders. Substitute verified addresses, digests, and identities from your lab environment; never use production accounts in labs.

### 9.1. Tags Are Just Names; Digests Pin Content

~~~text
registry.example.org/team/orders-api:prod         # Tag can be retargeted
registry.example.org/team/orders-api@sha256:...   # Digest references fixed content
~~~

With authorized registry read access, you can **inspect** manifest or tag details:

~~~bash
# Requires Docker Buildx; reads image metadata only
docker buildx imagetools inspect registry.example.org/team/orders-api:prod
~~~

Record the observed digest alongside timestamp, release ticket, and Pod digest. For multi-platform images, distinguish the **image index / manifest list digest** from the platform-specific digest chosen by the runtime; verification rules must align with the executed artifact and architecture.

### 9.2. Verifying an Image Signed with Keyless Identity

Conceptual example using Sigstore Cosign; the identity pattern below is **not a live account**:

~~~bash
cosign verify \
  --certificate-identity "https://github.com/example-org/orders-api/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  "registry.example.org/team/orders-api@sha256:<real-digest>"
~~~

This illustrates requiring **both exact subject and issuer** in keyless verification. In real projects, align subject/issuer with actual signing workflows and tool versions, then check provenance policy, approved release status, and identity governance/revocation. “Signature valid” is insufficient if an attacker could invoke the legitimate signing identity.

If your organization signs with keys instead of keyless, fetch the public key from an **organization-managed trusted source**. Do not download an unverified public key from the same source suspected of compromise and treat the verification as independent.

### 9.3. Pod Example Limiting Impact if an Image Is Compromised

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.org/team/orders-api@sha256:<approved-digest>
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            privileged: false
            capabilities:
              drop: ["ALL"]
            readOnlyRootFilesystem: true
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
~~~

This manifest illustrates privilege reduction, **not a complete deployment**. Replace the placeholder digest and ensure the image runs under UID 10001 with a read-only root filesystem; if the app must write, provision a dedicated least-privilege volume. Additionally design NetworkPolicy, secret access, registry pull identity, and **independent admission signature/provenance checks**. Digest pinning alone does not prove an image is safe.

### 9.4. Reading Pod Details for Scoping (Read-Only)

~~~bash
kubectl get pods -A -o wide
kubectl get deployment orders-api -n demo -o yaml
kubectl get pod -n demo -l app=orders-api -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.containers[*].image}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'
~~~

Compare the **image reference** in the spec against the **imageID** reported by the runtime, approved release records, and registry events. Some runtimes format `imageID` differently, so normalize digests/manifests instead of comparing strings naively. To trace deleted Pods, rely on historical logs/inventories; `kubectl get` only shows objects currently in the API server.

## 10. Detection and Investigation: Which Trails Do Evidence Follow?

| Data source | Events to collect | Why it matters | Limitations to remember |
|---|---|---|---|
| Identity provider | Logins, MFA, sessions, token issuances, device/location anomalies | Links identities to suspicious timeframes | Tokens do not always map to a single human or IP |
| CI/CD | Commits, actors, workflows/refs, runners, secret usage, build logs, attestations | Shows **how the artifact was created** | A compromised pipeline may still report build success |
| Registry audit | Pushes, tag updates, deletions, permission/token changes, repo/digest | Shows **who distributed and altered artifacts** | Not every registry logs all event types or retains logs long |
| GitOps/deployment | Manifest commits, sync operations, admission decisions, rollout history | Shows **deployment intent** and accepted changes | Does not fully prove what the running process actually executes |
| Kubernetes/node | Pod specs, image IDs, service accounts, events, audits, runtime logs | Scopes **which workloads ran the suspect digest** | Short-lived deleted Pods may leave no live API state |
| Runtime/network | Exec/processes, filesystem, syscalls, DNS, egress, API requests | Observes **post-startup behavior** | Missing telemetry or ingestion lag can create blind spots |

### 10.1. Alerting Signals to Configure

- Push or tag mutation to a release repository outside release windows or unlinked to an approved CI identity.
- New registry token created, privilege escalated, used from an unexpected environment, or pushing shortly before an unexpected rollout.
- One release tag resolving to **two different digests** without a change ticket.
- Admission rejection due to missing signature, wrong signer, wrong provenance, or unallowlisted image.
- Pod running an image digest absent from approved release catalogs, especially with sensitive service account privileges.
- Container exhibiting outbound endpoints, executables/processes, or filesystem/API activity deviating from baseline.
- Mass artifact deletions, retention/permission edits, or sudden spikes in private image pulls.

Correlate every signal with **legitimate changes**, maintenance windows, CI migrations, and policy exceptions. A single off-hours push does not prove intrusion; multiple correlated signals raise confidence.

### 10.2. Investigation Questions You Must Not Skip

1. By **which digest** and for which architecture is the suspect image identified? Which tags ever pointed to it?
2. Which humans or machine identities can push, sign, or alter policies? When were those permissions granted?
3. Is there CI evidence building that digest from an approved commit? Do signer identity and provenance match the expected workflow?
4. Which namespaces, workloads, nodes, and time windows ran that digest? Are terminated/replaced replicas captured in logs?
5. To what extent could those Pods read secrets, call the Kubernetes API, or reach datastores, internal services, or the Internet?
6. Which credentials resided in runners, images, Pods, or config files during the suspect window?
7. Is there evidence of data exfiltration? If not, what is our confidence in **no exfiltration having occurred**?
8. Which evidence must be preserved intact for analysis, and who is authorized to access it?

## 11. Incident Response Playbook: Assuming Registry Token or Image Compromise

Exact steps depend on organizational playbooks and severity; below is a decision framework for drills.

### Phase A — Verify and Bound Scope

1. Activate the incident lead, start a timeline, and **classify finding confidence** (suspected / unverified / confirmed).
2. Capture snapshots of key facts: digests, manifests/indexes, signatures/provenance, tag mappings, token/scope metadata, CI/registry logs, Kubernetes audits, and affected Pods.
3. Inspect what permissions the suspect identity/account holds; identify other repositories, environments, and identities exposed to lateral impact.
4. If threat activity is ongoing, coordinate with owners to **suspend suspect tokens/sessions or push rights**, preserving read access for forensics where safe. Do not bulk-delete evidence before capturing it.

### Phase B — Isolate Distribution Paths and Workloads

- Pause releases/rollouts from suspect pipelines or repositories until identities and artifacts are verified.
- Tighten admission to verified digests/signers and block unapproved digests; never choose “skip signature verification to ship faster”.
- Quarantine workloads running the suspect digest; choose network isolation, scale-down, or clean replacement based on availability needs and impact. For high-risk workloads, prioritize protecting secrets/data and halting spread.
- Audit credentials inside **every** Pod/runner potentially exposed, not just the initial registry credential.

### Phase C — Restore the Trust Chain

1. Revoke/rotate affected credentials, sessions, API tokens, and signing keys/identities; fix IAM, MFA/SSO, secret storage, and leak sources.
2. Identify the last known-good build via **source + provenance + digest**, not merely the “previous” tag. If builder or signing identity was compromised, **rebuild in a clean environment and re-establish trust roots**.
3. Publish a clean image with a new digest, SBOM, and compliant signatures/attestations; verify independently prior to admission.
4. Deploy under control, inspect running Pods, and monitor application and runtime signals post-recovery.
5. Verify registry and distributed data integrity; conduct secret/data exposure assessments and organizational notification duties if applicable.

### Phase D — Learn from the Incident

- Update threat models, approved digest catalogs, and credential lifecycles; narrow token scopes and tighten runner/workload behaviors.
- Add alerts for observed detection gaps, audit log retention, and release reproducibility.
- Re-run tabletop/drill scenarios against historical evidence to measure detection, containment time, and recovery readiness.
- Write a postmortem grounded in facts, decisions, and control gaps; focus on systemic fixes rather than individual blame.

**Two things never to equate:** (1) revoking a registry token does not stop a malicious image **already pulled and running**, (2) changing a Deployment's digest does not prove no leaked secrets remain or no prior Pods/Jobs/CronJobs executed that artifact.

## 12. Threat Modeling Exercises (No Live Attack Execution)

Practice in teams using simulated documentation and hypothetical logs, **without stealing tokens, pushing unknown images, or altering real registries**.

### Exercise A — Release Tag Swaps Digest

**Given data:**

~~~text
09:00  CI release #184 approved: orders-api:prod -> sha256:AAAA...
10:15  Registry audit: tag orders-api:prod -> sha256:BBBB...
10:16  No matching release ticket or build job found.
10:22  Production namespace creates additional Pod orders-api-...
10:25  One Pod reports imageID referencing sha256:BBBB...
10:27  Runtime alert: DNS query to domain outside baseline.
~~~

Answer:

1. Which items are **observed facts**, and which are still **hypotheses**?
2. Which assets may be affected? Which additional logs verify who mutated the tag?
3. Which choke points should have prevented digest B from running? List at least one control each at registry, admission, and runtime.
4. If image A was validly signed, what does that imply about image B? If B also holds a valid signature, what must be investigated next?
5. Which Pods/Jobs beyond currently running Pods must be traced?

**Answer hint:** the tag change and `imageID` warrant investigation; an unfamiliar DNS query does not prove exfiltration by itself. Check registry audits, signing identity, CI provenance, GitOps history, Pod image states, service account rights, and network logs. Admission digest pinning/allowlists paired with trusted signatures could block deployment; runtime hardening reduces impact if a bad image slips through.

### Exercise B — Overly Broad Release Token

**Given data:** an automation token has push/delete permissions across `team/*`, has a 180-day TTL, is shared across three pipelines without clear workflow mapping, and appeared in an old CI log snippet.

Build a threat statement table covering: probable actor, assets, preconditions, action scope, trust boundaries, urgent containment, durable controls, and verification evidence. Prioritize answering: **can forged image distribution be blocked even if the token is compromised?**

**Answer hint:** disable and rotate the exposed token per incident process, audit activity during the token's valid window, split permissions per pipeline, adopt short-lived job-bound identities where supported, restrict delete/admin rights, and enforce digest/identity/provenance at admission. Where audit depth is lacking, explicitly document the gap instead of claiming “never abused”.

### Exercise C — Valid Signature Yet Anomalous Image Behavior

**Given data:** a workload runs a digest signed by the official CI identity. Post-deploy, the app spawns a non-baseline child process and connects to a new domain. The commit includes an auto-merged transitive dependency update.

Analyze at least **two distinct hypotheses** (legitimate app change, malicious dependency, compromised builder, etc.), specify evidence distinguishing them, and outline impact containment during verification. A valid signature verifies **the signing identity**; it does not exempt source, builder, dependencies, and runtime from investigation.

## 13. Completion Criteria and Common Pitfalls

### Design and Verification Checklist

- [ ] Lifecycle diagram maps source/dependencies through build, registry, deploy, and Pod with trust boundaries.
- [ ] **All identities** permitted to push, pull, delete, sign, or deploy are inventoried; token scopes and TTLs are audited.
- [ ] Releases maintain a reproducible, searchable mapping **commit → build/provenance → digest → signature → deployment**.
- [ ] Verification enforces expected signer/issuer, trusted builder, and provenance; verification errors do not silently turn into PASS.
- [ ] Registry detects and logs pushes, tag mutations, artifact deletions, IAM edits, and credential anomalies; logs reside in independent storage.
- [ ] Release tags are protected where supported; production deploys approved digests matching target platforms.
- [ ] Admission validates image source and supply-chain evidence within required scopes; policies are tested with valid and invalid artifacts.
- [ ] Pods apply `securityContext`, service account limits, secrets hygiene, NetworkPolicy, and runtime monitoring matching real needs.
- [ ] Inventory tracks both running and **previously executed** digests, including Jobs/CronJobs and deleted workloads within log retention.
- [ ] Playbooks exist to revoke credentials, isolate workloads, preserve evidence, restore clean images, and assess data exposure.

### Misconceptions to Avoid

| Misconception | Accurate understanding |
|---|---|
| “A private registry guarantees only safe images.” | Access control does not guarantee integrity of builders, source, pushers, or artifacts. |
| “Having an SBOM and zero CVEs means zero malware.” | An SBOM is a component inventory; CVE scans do not prove absence of malicious behavior. |
| “MFA stops every type of registry takeover.” | Leaked tokens or authorized workflows can still be misused depending on auth mechanisms. |
| “A validly signed image should always be deployed.” | You must trust the right signer, identity/issuer, provenance, and signing authorization; a valid signer can still publish bad artifacts. |
| “`imagePullPolicy: Always` locks a tag.” | It triggers policy checks/pulls at startup, **without freezing tag content**. A digest is the immutable content reference. |
| “Pinning digests prevents all supply chain risks.” | It stops tag drift on the pinned artifact, yet the pinned image itself can still be malicious. |
| “Rotating the token ends the incident.” | Assess artifacts, Pods, sessions, secrets, and data potentially impacted while the token was valid. |
| “No exfiltration logs means no exfiltration occurred.” | Conclusions depend on telemetry coverage and integrity; explicitly state unobserved gaps. |

## 14. Conclusion

**Malicious images** are a **software integrity** problem; **registry account takeover** is an **identity, privilege, and distribution path** problem. Both can combine: a leaked push token can swap deployed artifacts if systems trust mutable tags without verifying provenance. Conversely, malicious images can still emerge from legitimate releases if dependencies or builders are compromised.

A secure architecture preserves the evidence chain **source → builder → artifact digest → signer/provenance → admission policy → running Pod**, while bounding privileges at both registry and runtime. When anomalies arise, evaluate **compromised identities**, **distributed artifacts**, and **executed workloads** together. This is the threat modeling mindset required throughout DevSecOps container security.

## References and Technical Cross-Checks

1. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): tags, digests, `imagePullPolicy`, and image pull behavior.
2. [Docker — Access tokens](https://docs.docker.com/security/access-tokens/): distinguishing PATs/OATs, scopes, and automation authentication per service plan features.
3. [Docker — Secure accounts and organizations](https://docs.docker.com/security/): authentication, roles, and registry access management.
4. [Sigstore Cosign](https://github.com/sigstore/cosign): signing/verifying container images by digest, subject/issuer, and signing identity considerations.
5. [Sigstore — Policy Controller](https://docs.sigstore.dev/policy-controller/overview/): example admission mechanism verifying signatures and attestations; verify version and actual enforcement scope.
6. [Kubernetes — Verify Signed Kubernetes Artifacts](https://kubernetes.io/docs/tasks/administer-cluster/verify-signed-artifacts/): example signature and provenance verification for Kubernetes artifacts.
7. [SLSA — Supply-chain Levels for Software Artifacts](https://slsa.dev/): trust model for builds and provenance.
8. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container security control domains.

**Practical note:** CLI syntax, OIDC support, token mechanics, immutable tags, audit logs, and admission features vary across providers and versions. Before applying in production, verify documentation for your **actual registry, Kubernetes version, and tools**, test policies in non-production environments, and retain enforcement evidence.
