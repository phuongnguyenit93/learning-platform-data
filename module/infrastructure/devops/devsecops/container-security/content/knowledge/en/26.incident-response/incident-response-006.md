# Tracing Image Digests, Provenance, and Deployment History

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chapter:** Incident Response  
> **Direct topic:** Tracing image digests, provenance, and *deployment history* to investigate, scope, recover, and prove the security posture of container/Kubernetes workloads.  
> **Scope:** From source code, build, SBOM, signatures, registry, and release to actual running containers; preserving evidence, distinguishing confirmed facts from inference; applicable across Docker, Kubernetes, and managed container services.

## 1. Learning Objectives and Introductory Incident

After this lesson, learners can:

1. Distinguish **image reference**, tag, OCI image index digest, image manifest digest, image config digest, image layer digest, and the `imageID` reported by the container runtime.
2. Explain accurately why a multi-architecture release can have an **index digest differing from the manifest digest on a node**, while a tag can change without altering old digests.
3. Construct an evidence chain: **source commit → build run/builder → provenance/attestation → OCI artifact digest → registry event → deploy/revision → Pod UID/container ID/`imageID` → runtime behavior**.
4. Verify signatures/provenance against a **trust policy** (key, certificate identity, issuer, builder/source/subject) rather than treating "attestation present" as trustworthy.
5. Use the Kubernetes API in **read-only** mode to inspect images in PodSpec and status for regular/init/sidecar/ephemeral containers; walk `ownerReferences` up to Deployments and Jobs/CronJobs.
6. Understand why `kubectl rollout history`, Helm history, and Git history are helpful sources yet **not complete forensic ledgers by themselves**, especially when history is capped or pruned.
7. Build an evidence-based timeline of deploys, tag updates, image pulls, container starts, admission decisions, and security events; handle clock skew, gaps, and conflicting evidence.
8. Execute runbooks for blast-radius scoping, **preserving evidence before changes**, properly authorized containment, and approved digest-based rebuilds/redeploys/rollbacks.
9. Practice **offline or read-only** labs with JSON/`jq`, Docker metadata, Kubernetes, sample OCI manifests, and signature verification workflows requiring no write-privileged accounts.
10. Report findings using **VERIFIED / PARTIAL / AMBIGUOUS / UNKNOWN / CONFLICT** levels, tying every conclusion to evidence sources, timestamps, and accountable owners.

**Scenario:** At 09:05 UTC, SOC receives an alert that a container for `billing-api` spawned a shell and connected to an out-of-baseline destination. CI reports image tag `release-7` was scanned and signed; someone checks the registry right away and sees that tag currently points to a newly patched digest. The Kubernetes Deployment is also at a new revision because SRE rolled out at 09:10. However, the alert originated from an older Pod deleted at 09:08; a sidecar inside that Pod carried its own image; and the 08:50 deployment record used an OCI index digest differing from the container's `imageID` on the node.

If the team looks solely at the **current tag**, **current Pod**, or **main app image signature**, they will misanswer three critical questions:

- Exactly **which container instance** caused the event?
- **Which artifact was it running at that moment**, and was that artifact built/released by a trusted source?
- **Who deployed it**, who approved it, and are other instances still running the affected digest?

**Incident Response chapter principle:** preserve original data, trace from immutable identifiers and timestamps, and never rewrite history to fit a hypothesis. Image digests identify **content**; provenance and signatures evaluate **source/build chain**; deployment history and runtime state show whether **the artifact actually executed**. All three layers must be checked separately before concluding.

## 2. Preparing the Investigation Model and Trust Scope

### 2.1. Assets to Protect

| Asset | Evidence to trace | Risk |
|---|---|---|
| Source repository | Commit SHA, PR, branch/tag protection, signer/reviewer | Malicious code entering source or code altered post-review |
| Build system | Workflow/run ID, builder identity, inputs, permissions, logs | CI runner/workflow hijacked, secret leaked, non-reproducible build |
| OCI artifact | Index/manifest/config/layers, registry repository and digest | Tag overwritten, unauthorized registry push, unapproved artifact |
| Provenance/attestation | Subject digest, builder, materials, invocation/metadata | Forged provenance, unverified, untrusted builder |
| Signing trust | Key/certificate/issuer/identity, trust roots, and rotation | Valid signature yet compromised signer or out-of-policy signer |
| Deployment | GitOps application, Helm release, Deployment/ReplicaSet/Job UID, revision | Console/`kubectl` hotfix, rollback, drift from Git |
| Runtime container | Pod UID, full CRI container ID, `imageID`, and startup window | Deleted Pod, name reuse, container restart, unexpected `imageID` |
| Workload privilege/data | SecurityContext, ServiceAccount, IAM, network/storage | Impact persists even with a signed image |
| Incident evidence | Time-aligned logs, audits, registry events, detection alerts | Unable to prove timeline or determine blast radius |

### 2.2. Permitted vs. Prohibited Lab Practices

**Permitted** in an authorized lab environment:

- Reading manifest metadata, Pods, controllers, rollout history, Kubernetes Events, and audit logs where authorized.
- Reading registry metadata/provenance/signatures of a lab image or approved public artifact.
- Using `jq`, `docker inspect`, sample OCI spec JSON, and offline tests to verify reasoning.
- Checking server-side dry-run when viewing policy behavior **without creating/modifying Pods**, after verifying cluster/context.
- Building timelines and incident reports from synthetic data containing zero real tokens.

**Prohibited without authorization:**

- Pulling/running a suspected compromised image to "see what it does" on workstations/production clusters.
- Logging into registries with admin tokens, retagging, deleting images, deleting Pods/Jobs, or editing GitOps releases during investigation.
- Accessing containerd/CRI sockets, host filesystems, or node processes without dedicated privileges and specialized runbooks.
- Running `kubectl exec` into suspected compromised workloads or installing broad-privilege debug agents without Incident Commander approval.
- Disabling admission/signature verification or switching policies to Audit merely to let a failing deployment run.
- Recording Secret values, OIDC tokens, private signing keys, or customer data in lab logs.

This lesson **is instructional guidance only**; example commands were not executed while authoring the document. In real incidents, prioritize **system safety and ongoing containment** per the Incident Commander while preserving feasible evidence.

## 3. End-to-End Map: From Source to Runtime and Impact

```mermaid
flowchart TD
    SRC["Source commit / PR"] --> BUILDER["Build workflow + builder identity"]
    BUILDER --> PROV["Provenance / attestations"]
    BUILDER --> ART["OCI index / manifest digest"]
    ART --> REG["Registry push / tag mapping / audit"]
    PROV --> TRUST["Signer/issuer/subject/builder verification"]
    ART --> TRUST
    REG --> DEP["CI/CD + GitOps/Helm release"]
    DEP --> API["Kubernetes controller / service revision"]
    API --> POD["Pod UID + container lifecycle / CRI"]
    POD --> IMG["Runtime imageID per container"]
    IMG --> EVT["Process/network/runtime event"]
    EVT --> CORR["Timeline + impact + ownership"]
    TRUST --> CORR
    DEP --> CORR
    CORR --> RESP["Contain / recover / verify / learn"]
```

The diagram shows the **chain of evidence to connect**, not a guarantee that every tool emits identical artifacts. Cloud Run, ECS Fargate, Kubernetes, and standalone Docker expose different deployment APIs, yet the mindset of **artifact identity + provenance + deploy intent + runtime truth + time** applies universally.

### 3.1. Three Questions Mapping to Three Sources of Truth

| Question | Priority source | Do not substitute |
|---|---|---|
| "What is this artifact?" | OCI digest with media type and registry manifest/index bytes | Current tag or image name |
| "Who created/approved this artifact, via which process?" | Provenance + signature verification + CI/build/audit records | Digest alone or builder name in plain JSON text |
| "Which artifact ran on the Pod at alert time?" | Historical Pod/CRI container ID + raw `imageID` + time window | Current Deployment template or current registry tag |

### 3.2. Do Not Conflate Three Identity Concepts

- **Content identity:** cryptographic digest of the OCI object's bytes; carries no built-in "approved" status.
- **Build identity:** who/what built the artifact, commit/materials, workflow, and trust policy; must cryptographically/controllably bind to the subject digest.
- **Execution identity:** container instance, Pod UID, node, workload identity, `imageID`, and active time interval.

An app built by a trusted pipeline can still harbor an RCE bug; an image lacking provenance is not automatically malware; a policy-compliant digest can still run with `privileged` or excessive IAM.

## 4. OCI Image Digests: Exactly Which Object Is Hashed?

### 4.1. Layers of an OCI Image

```mermaid
flowchart TD
    IDX["OCI Image Index: digest I"] --> AMD["Manifest linux/amd64: digest M1"]
    IDX --> ARM["Manifest linux/arm64: digest M2"]
    AMD --> C1["Image config: digest C1"]
    AMD --> L1["Filesystem layer(s): digests L1..."]
    ARM --> C2["Image config: digest C2"]
    ARM --> L2["Filesystem layer(s): digests L2..."]
```

For multi-architecture images, a release may reference **index digest** `I`, while the container runtime on an amd64 node pulls **manifest digest** `M1` inside that index. Config digest `C1` describes image metadata (entrypoint, env, rootfs diffIDs, history...) and differs from the manifest/index. Every digest is the SHA-256 of **its specific object's bytes**, not an arbitrarily interchangeable identifier.

### 4.2. Identifier Types to Record Separately

| Value | Conceptual example | Valid conclusion |
|---|---|---|
| Image tag | `repo.example/api:stable` | Mutable reference name |
| Repo + index digest | `repo.example/api@sha256:<index>` | Pins an index holding platform manifests |
| Per-platform manifest digest | `sha256:<manifest>` | Pins manifest for a specific architecture/OS |
| Config digest | `sha256:<config>` | Identifies image config, not manifest |
| Layer digest | `sha256:<layer>` | Identifies a single layer blob, not the whole image |
| Container runtime `imageID` | `repo@sha256:...` or runtime-specific format | Runtime-reported identity per engine/version |
| Runtime container ID | `containerd://<id>` | Identifies a container instance, **not an image digest** |
| Kubernetes Pod UID | Kubernetes object UID | Identifies a Pod lifetime, **not a container** |

Placeholders like `<index>` and `<manifest>` are not 64-character hex digests; they illustrate logic and cannot be used to pull/deploy.

### 4.3. A Digest Does Not Authenticate Its Publisher

An attacker can build a malicious image and compute a valid SHA-256 for it. A digest provides **content-based integrity/identification**, not who built it, who signed it, source security, or release approval. Verification against trusted signatures/attestations and release policy is required.

### 4.4. Using "Digest Mismatch" Precisely

Scenario:

```text
CI release: repo.example/api@sha256:INDEX-APPROVED
Pod spec:  repo.example/api@sha256:INDEX-APPROVED
Runtime:   repo.example/api@sha256:MANIFEST-AMD64
Registry:  INDEX-APPROVED → MANIFEST-AMD64 (linux/amd64)
```

This **can be** a valid mapping once bytes/membership are verified. Conversely, if the runtime digest does not belong to the approved index and lacks valid resolution metadata, that is a **discrepancy requiring investigation**, not immediate proof of attacker exploitation.

**Standard labeling:** save `declaredDigest`, `runtimeImageIDRaw`, `digestType`, `platform`, `membershipVerificationResult`, plus source and timestamp. Never normalize by stripping prefixes to blindly compare arbitrary SHA-256 strings.

## 5. Mutable Tags, Repositories, and Registry History

### 5.1. Why Tags Alone Fail Forensics

```text
08:50  repo/app:prod → sha256:A
09:00  Pod UID=P1 created; container CID=C1 uses imageID=A
09:10  repo/app:prod → sha256:B
09:20  Pod UID=P2 created; container CID=C2 uses imageID=B
10:00  Analyst queries repo/app:prod → B
```

Looking up the tag at 10:00 does not prove `P1` ran `B`; `P1` could have run `A` even if `P1` was later deleted from the Kubernetes API. Moreover, tag mutations/pull policies/node caches can cause **two Pods declaring the same tag** to run two different digests in certain scenarios. Read the **point-in-time runtime truth of each container**.

### 5.2. Sources for Reconstructing Tag History

- Registry audit logs: pushes, tag/manifest reference updates, deletes/retention, principal, and timestamps per provider features.
- CI/CD job logs: artifact digest emitted after build/push, signer/attestation records, release approvals.
- GitOps/Helm release values: image references and commit/config snapshots per revision.
- Kubelet/CRI image pull records, Pod status `imageID`, and container lifecycle snapshots.
- Stored registry manifest API/OCI artifact metadata/historical backups.
- Cloud image repository events and access logs where supported.

**Registries do not guarantee retaining full tag history** or deleted manifests. Registry retention, GC, IAM audit settings, and log TTLs must be checked **before incidents**.

### 5.3. Limitations of "Immutable Tags"

A registry configured to block tag overwrites reduces retagging risk, yet still requires:

1. Auditing who holds rights to delete tags/repos/artifacts, alter registry policies, or disable immutability.
2. Pinning digests in releases and retaining release metadata.
3. Independent signature/provenance verification decoupled from registry location.
4. Retaining audit logs and alerting on tag/permission changes.
5. Verifying **runtime `imageID`**, not solely registry policy state.

An immutable tag **is not proof of a CVE-free image**, and high-privilege accounts can disable or delete it in certain governance models.

## 6. Provenance: Where and by Whom Was the Artifact Created?

### 6.1. Accurate Terminology

**Build provenance** is structured information describing the **subject artifact**, **builder/build system**, **source/materials**, **build process/invocation**, and related metadata. SLSA defines models and assurance levels to evaluate provenance and mitigate supply-chain risks.

An **Attestation** is a statement pairing a *subject* with a defined predicate, typically wrapped in in-toto/DSSE or tool-supported formats. A **Signature** verifies integrity and identity under a trust model; holding an **unverified** attestation file provides zero assurance.

An **SBOM** lists components/dependencies of an artifact (completeness depends on tooling and build stage); an SBOM **is not provenance**, and provenance **does not replace SBOMs/vulnerability scans**.

### 6.2. Questions When Reading a Provenance Statement

| Field/concept | Investigation question |
|---|---|
| Subject name/digest | Exactly which artifact does the attestation describe? Index or manifest? |
| Predicate type/schema | Is this SLSA provenance, SBOM, vulnerability scan, or custom statement? |
| Builder ID | Is the builder within the organization's trust policy? |
| Build type | Is the execution workflow/process controlled? |
| Materials/source | Which commit/source repo, with pinned source digest? |
| Invocation parameters | Which inputs/flags/environments are permitted? Are secrets leaked? |
| Build start/end | Consistent with CI, push, and release timelines? |
| Signer identity | Which OIDC principal/certificate subject/key signed the attestation? |
| Signature bundle/transparency | Verification proof via accepted method/version? |
| Policy verdict | Did signer/build/source/subject conditions match and PASS at release time? |

### 6.3. Illustrative Statement (Unsigned)

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.invalid/payments/api",
      "digest": {
        "sha256": "<artifact-digest>"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.invalid/build-types/container-v1",
      "externalParameters": {
        "sourceRef": "refs/tags/v3.1.0"
      },
      "resolvedDependencies": [
        {
          "uri": "git+https://example.invalid/team/payments-api",
          "digest": {
            "gitCommit": "<full-commit-id>"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://example.invalid/approved-ci/builder"
      },
      "metadata": {
        "invocationId": "build-run-12345"
      }
    }
  }
}
```

**Note:** this example illustrates structure only, lacking a signature or DSSE envelope, and placeholders cannot be verified. SLSA predicate schemas are versioned; do not infer every tool's serialization from one example. A compromised CI job can emit a self-declared statement crafted by the attacker; **trust must stem from builder/signature/materials policy**, not self-asserted JSON text.

### 6.4. Provenance Trust Boundary

An attestation with a technically valid signature whose signer identity lies outside the trusted set **must FAIL policy**. A statement whose subject digest mismatches the investigated artifact is likewise **unusable**. Even a build signed by the right CI using an unprotected source ref or unreviewed commit violates release governance.

**Minimum requirement:** verify signature/attestation + subject digest + builder/source identity + policy conditions, and only then record `PROVENANCE_VERIFIED` in the incident report.

## 7. Signatures, Sigstore/Cosign, and Trust Decisions

### 7.1. Key-Based vs. Keyless Signing Models

- **Key-based:** organizations manage public/private signing keys, protecting private keys in KMS/HSM/CI with rotation/revocation; verifiers require the right environment's trusted public key.
- **Keyless/OIDC:** CI/workload identities sign using short-lived certificates bound to OIDC issuer/subject identities, depending on Sigstore/Fulcio and transparency/bundle verification.
- **Registry-attached signatures/attestations:** signature artifacts can live as OCI artifacts/related references per tool/registry support; never infer validity from tag naming or artifact presence alone.
- **Policy engines:** can verify in CI, admission, deploy gates, or registries; each has distinct scopes and version compatibility.

**Never place private keys in Dockerfiles, sample Kubernetes Secrets, or logs**, and never pass `--insecure-ignore-tlog` or skip certificate identity checks merely to force production validation to pass.

### 7.2. Read-Only Verification Reference Commands (Do Not Sign/Push Images)

Use only with **artifacts you are authorized to access**, on a machine with a version-pinned `cosign` and a **public key** obtained via a trusted channel:

```bash
# May require read-only network access to registry. DO NOT sign or modify artifacts.
cosign version

# Replace with actual 64-char digest and approved public-key path.
cosign verify \
  --key ./trusted-public-key.pem \
  registry.example.invalid/team/api@sha256:<64-hex-digest>
```

Under keyless mode, pin exact identity and issuer:

```bash
# Certificate identity/issuer paths are placeholders; production configs
# must match the organization's trusted CI.
cosign verify \
  --certificate-identity 'https://example.invalid/approved-workflow' \
  --certificate-oidc-issuer 'https://token.actions.githubusercontent.com' \
  registry.example.invalid/team/api@sha256:<64-hex-digest>
```

**Version/identity warning:** CI certificate identity formats (e.g., GitHub Actions workflow identities) and `cosign` flags evolve across releases; `example.invalid` is not a real production identity. Pin CLI versions, docs, and trust conditions rather than copying placeholders. Running `cosign verify` may query registries/transparency logs over the network; if prohibited, stick to offline labs rather than probing private registries.

### 7.3. Attestation Verification Does Not Stop at "Signature Valid"

Workflows may use `cosign verify-attestation` or similar engines to check DSSE/SLSA provenance. CLI flags/outputs vary by version, so verify installed documentation before drafting production commands. Even after verifying the envelope/signature, **you must still**:

1. Parse the statement's subject digest.
2. Match that digest against the artifact/release **at the right index/manifest level**.
3. Verify the predicate type/schema and trusted builder identity.
4. Verify source repository/commit, build workflow/run, and materials against release policy.
5. Check signing/attestation timestamp, signer trust changes, revocations, or key compromise windows.
6. Record **verification policy version, key/cert identity, result, timestamp, and evidence ref**.

A signature proves a specific signer signed an artifact; **it does not prove all dependencies are safe or that the workload won't suffer RCE post-deploy**.

## 8. From Kubernetes PodSpec to Actual Image: Two Layers to Record

### 8.1. PodSpec Is "Intent", Pod Status Is a Runtime Observation

```yaml
# Pod fragment: image intent
spec:
  containers:
    - name: api
      image: registry.example.invalid/payments/api:release-7
    - name: proxy
      image: registry.example.invalid/platform/proxy@sha256:<approved-digest>
  initContainers:
    - name: init-schema
      image: registry.example.invalid/payments/migrate@sha256:<approved-digest>
```

```json
{
  "metadata": {
    "uid": "pod-uid-placeholder",
    "name": "payments-api-abc"
  },
  "status": {
    "containerStatuses": [
      {
        "name": "api",
        "containerID": "containerd://CID-API",
        "image": "registry.example.invalid/payments/api:release-7",
        "imageID": "registry.example.invalid/payments/api@sha256:<api-imageid-digest>",
        "restartCount": 0
      },
      {
        "name": "proxy",
        "containerID": "containerd://CID-PROXY",
        "imageID": "registry.example.invalid/platform/proxy@sha256:<proxy-imageid-digest>",
        "restartCount": 1
      }
    ],
    "initContainerStatuses": [
      {
        "name": "init-schema",
        "containerID": "containerd://CID-INIT",
        "imageID": "registry.example.invalid/payments/migrate@sha256:<init-imageid-digest>",
        "restartCount": 0
      }
    ]
  }
}
```

**Notes:**

- Pod name is not an immutable identifier; **Pod UID** identifies a single Pod creation.
- `status.containerStatuses[].imageID` reflects what kubelet/CRI reports, with no single fixed encoding standard; preserve the raw field and understand runtime/platform formatting.
- `containerID` identifies one container run; on restart, the ID changes even though Pod UID/container name stay the same.
- Init containers/restartable sidecars report in `initContainerStatuses` per Pod semantics. Ephemeral debug containers, if present, appear in `ephemeralContainerStatuses`.
- While a Pod is Pending or a container hasn't started, status/`imageID` may be empty: mark **UNKNOWN**, never copy PodSpec's image as the actual running image.
- A container started from a mutable tag can resolve to a different digest upon re-pull; review `imagePullPolicy`/node cache and tag semantics.

### 8.2. Point-in-Time Incident Record

```text
cluster=prod-a
eventTimeUtc=2026-12-14T09:05:22Z
podUid=U-PAYMENTS-001
containerName=proxy
fullRuntimeContainerID=containerd://CID-PROXY
containerStart=2026-12-14T08:51:10Z
containerStop=2026-12-14T09:07:50Z
runtimeImageIDRaw=repo/proxy@sha256:...
imageIDFormat=CRI_SOURCE_UNVERIFIED
declaredImage=repo/proxy@sha256:...
source=historical-pod-status-and-lifecycle-cache
confidence=PARTIAL
```

If no `imageID` snapshot was captured before a Pod was deleted, **do not** fill it in with the image running on a replacement Pod. Use historical telemetry/CRI/logs/registry release evidence and note confidence.

## 9. Linking Pods to Deployment History and Actual Owners

### 9.1. Kubernetes `ownerReferences` Differ from Accountable Humans

```mermaid
flowchart TD
    DEP["Deployment UID"] --> RS["ReplicaSet UID"]
    RS --> POD["Pod UID"]
    STS["StatefulSet UID"] --> POD2["Pod UID"]
    DS["DaemonSet UID"] --> POD3["Pod UID"]
    CJ["CronJob UID"] --> JOB["Job UID"]
    JOB --> POD4["Pod UID"]
    POD --> CAT["Service catalog / GitOps release / approved on-call"]
    POD2 --> CAT
    POD3 --> CAT
    POD4 --> CAT
```

Pods owned by a Deployment typically carry `ownerReferences.controller=true` pointing to a **ReplicaSet**, not directly to the Deployment. Jobs created by a CronJob usually point to the CronJob; standalone Jobs do not. StatefulSet/DaemonSet Pods typically point directly to their controller. Operators can build custom resource chains; never guess owners from name prefixes.

Kubernetes object ownership does not identify which human team owns the service. Link **controller UID/release ID → service catalog/GitOps → technical owner/on-call + risk/data owner** at event time. If owner labels can be arbitrarily edited by deployers, never rely on them solely when sharing sensitive incident details or triggering containment.

### 9.2. Metadata Must Contain UIDs, Not Names Alone

A StatefulSet Pod named `db-0` can be deleted and recreated with the **same name, different UID**. Deployments or Jobs can similarly be recreated with identical names and fresh UIDs. Therefore record:

```text
clusterIdentity: prod-cluster-a
namespace: payments
podName: payments-api-7c9-xyz
podUid: <immutable pod UID>
directOwner: ReplicaSet/<name>/<UID>
topLevelOwner: Deployment/<name>/<UID>
releaseId: <GitOps/Helm/CI revision ID>
ownerAtEventTime: <trusted catalog team ID>
currentOnCall: <current verified route>
source: <Kubernetes snapshots + catalog version>
```

**Never use** `ownerReferences.name` in place of UIDs for historical joins. Replaced/recreated controllers can bear identical or nearly identical names over time.

### 9.3. Workloads Requiring Special Inspection

| Workload | Specific concern for image digest investigation |
|---|---|
| Deployment/ReplicaSet | Multiple revisions/ReplicaSets coexist during rollouts, canaries, rollbacks |
| StatefulSet | Pod ordinal/name reused; Pod UID/`imageID` changes on recreate |
| DaemonSet | Pods across multiple nodes/architectures; one index digest resolves multiple platform manifests |
| Job/CronJob | Pods/Jobs may disappear due to TTL; batch side effects remain in DB/object storage |
| Standalone Pod | No owning controller; requires API audit of creator and service catalog/namespace owner |
| Operator-managed Pod | Parent CRD/operator controller can create/alter Pods outside obvious GitOps manifests |
| Ephemeral debug | Introduces a new image into an existing Pod; `pods/ephemeralcontainers` audit critical |
| Managed container service | Cloud Run revisions/ECS task definitions/ACA revisions replace Kubernetes `ownerReferences` |

## 10. Deployment History Sources: Each System Sees One Piece

### 10.1. Kubernetes Deployment Rollout History

Kubernetes Deployments retain old ReplicaSets per `revisionHistoryLimit` and track rollout annotations/conditions. `kubectl rollout history` displays revisions, yet:

- History is bounded; controllers garbage-collect old ReplicaSets.
- Revisions display PodTemplate versions, not an immutable release ledger holding full OCI provenance, registry push events, approvers, or container runtime history.
- A rollout might keep the same image tag while changing other configs; cross-check PodSpec/status and GitOps records.
- `kubectl rollout undo` is a **production-altering command**; documented here only, **never run in read-only labs**.
- A Deployment can have multiple ReplicaSets/Pods running concurrently during canaries or progressive rollouts.

### 10.2. Helm and GitOps

Helm release history/values provide evidence of **packaged/applied manifests**, yet:

- Release history can be pruned or altered via Helm/K8s API permissions.
- Values may reference tags while nodes actually run different digests.
- Users may run `kubectl patch` post-deploy, causing drift from Helm/GitOps.
- Git commit history is a solid input yet **does not prove the cluster is running that exact commit**.
- Flux/Argo CD or other CD controllers keep separate reconciliation/audit trails; check exact API/version and sync history.
- If a release executes multi-step actions (DB migrations, Jobs, image rollouts), preserve IDs/timestamps of each step.

### 10.3. Registry/Build/Audit

| Source | Can answer | Limitations |
|---|---|---|
| Git PR/commit/signature | Who changed source, review status | Does not prove the build actually used that source |
| CI run artifacts/logs | Build inputs, run identity, output digest, scan/attestation | Logs may expire/be missing, runner could be compromised |
| SLSA/in-toto provenance | Linked subject, builder/source/materials once verified | Does not prove admission/runtime enforced it |
| Registry audit | Who pushed/tagged/deleted/pulled and when, per features | Retention/completeness varies by provider |
| Helm history | Revisions/manifests/values per release | Not an immutable ledger; subject to pruning/drift |
| GitOps sync history | Deployment intent and synchronization events | May miss manual changes and node pulls |
| Kubernetes Audit | Who created/patched/deleted/exec'd Pods/controllers/RBAC | Depends on audit policy levels; may omit/sensitive payloads |
| Kubernetes Events | Pull/start/failure/restart reasons, object UIDs | TTL/aggregation limits, insufficient for forensics |
| Kubelet/CRI status | `imageID`/`containerID` per instance, start/stop | Live Pods get deleted; requires historical capture |
| Runtime detection | Process/network behavior at incident time | May lack Pod UID/digest/owner |
| Cloud service revision logs | Deploy revisions/task IDs/traffic weights | Not Kubernetes ReplicaSet history |

### 10.4. Which Evidence Must Be Captured Immediately?

If an incident is active and collection does not impede containment:

1. Raw alert and sensor metadata.
2. Pod UID, full container IDs, per-container `imageID`s, node, start/stop times.
3. Current PodSpec and controller owner chain/corresponding ReplicaSet/Job snapshot.
4. Active controller rollout/config and traffic splits/canary weights.
5. Registry/CI signer/SBOM/provenance/approval references.
6. K8s API audit and deployment change events for the relevant time window.
7. App/CNI/IAM logs for impact; avoid collecting Secret values.
8. Timestamped owner/on-call and incident command decisions.

If the Pod is already deleted, mark the live resource unavailable and prioritize historical caches/CRI/audits; **never recreate a Pod with a suspected malicious image merely to read metadata**.

## 11. Timeline: Distinguishing Build, Deploy, Pull, Start, Event, Rollback

### 11.1. Illustrative Timeline

```text
2026-12-14T08:30:00Z  CI build run B101, source commit S101
2026-12-14T08:37:00Z  Registry push index I101 and platform manifests
2026-12-14T08:39:00Z  Attestation/signature issued for subject I101
2026-12-14T08:45:00Z  GitOps merge/reconcile, desired image I101
2026-12-14T08:50:00Z  Deployment D1 creates ReplicaSet RS1
2026-12-14T08:51:10Z  Pod P1, container C1 started, imageID M101
2026-12-14T09:05:22Z  Runtime alert E1 on C1 (P1)
2026-12-14T09:08:00Z  Pod P1 deleted during rollout/containment
2026-12-14T09:10:00Z  New release I102, ReplicaSet RS2, Pod P2
2026-12-14T09:20:00Z  Analyst queries current Pod P2 (not P1)
```

**Synthetic example**—all IDs are placeholders. The difference between index `I101` and platform manifest `M101` can only be deemed valid once the registry mapping is verified. A release signature issued after push does not retroactively exist prior to Pod start; admission/deploy verification must use **point-in-time decision evidence**.

### 11.2. Timestamps to Retain

| Timestamp | Where | Why |
|---|---|---|
| Source merge/approval | SCM | Identify change set and reviewers |
| Build start/end | CI/build system | Check builder/materials and suspicious reruns |
| Artifact pushed/tag updated | Registry | Reconstruct reference → digest history |
| Signature/attestation created | Signing system | Assess trust/compromise window |
| CI/Helm/GitOps deployment approved | Release management | Distinguish intent from runtime |
| Deployment/ReplicaSet creation | Kubernetes Audit/API | Owner graph over time |
| Pod/container creation/start/stop | Kubernetes + CRI | Image actually executing in window |
| Runtime event occurred | Sensor | Pinpoint exact container instance |
| Sensor ingest time | SIEM/log pipeline | Detect latency and out-of-order arrival |
| Containment/rollback | IR/change records | Confirm mitigation effective time |
| Verified clean state | Post-incident readback | Prove affected digest is gone |

### 11.3. Do Not Infer Causation from Unaligned Order

- Source timestamps can suffer clock/timezone skew; save UTC alongside original time source.
- K8s Events may be aggregated by count/series rather than independent individual events.
- A `pods/exec` API audit at 09:10 cannot explain a 09:05 process event absent clear clock skew/replay evidence.
- A 09:10 registry tag update does not mean all running Pods immediately switched images.
- Starting a rollback at 09:10 does not prove completion at 09:10; verify rollout readback/traffic/Pod `imageID`.
- Provenance signing timestamps can differ from build end times under async signing; check policy at release time.

## 12. Evidence Preservation and Chain of Custody

### 12.1. Preserve Before Data-Destroying Operations

Kubernetes Pods and container overlay filesystems vanish on delete/restart; registry GC deletes manifests; CI jobs/logs expire; cloud audits follow configured retention. Prior to modifications—when **safe and not delaying urgent containment**—prioritize:

- Saving raw runtime event payloads/driver versions unmodified.
- Saving Pod/controller JSON (selectively avoiding env/secret leaks), status `imageID`, and `containerID`.
- Saving events/audit event IDs and time windows, release IDs, and registry digests.
- Saving original verified provenance/signature bundles/CI run refs and trust policy versions.
- Recording collector, collection time, command/version/source, and bytes/hashes of snapshots per procedure.
- Placing artifacts in an evidence store with ACLs, encryption, retention/immutability, and access auditing.
- Separating **raw** (when authorized to retain) from **sanitized copies** used in tickets.

**You do not need to SSH onto nodes or mount runtime sockets for all evidence.** Use read-authorized sources; when host/guest forensic snapshots are needed, let Incident Commanders/Platform/forensic teams operate via approved workflows.

### 12.2. Sample Chain-of-Custody Record

```yaml
# Record template only, not a Kubernetes resource for kubectl apply.
evidence:
  incidentId: IR-CONTAINER-2026-1201
  itemId: EVIDENCE-POD-STATUS-01
  source: "Kubernetes API: Pod UID <uid>"
  observedAtUtc: "2026-12-14T09:06:10Z"
  collectedAtUtc: "2026-12-14T09:06:15Z"
  collectorRole: "authorized-incident-responder"
  collectionMethod: "kubectl get pod -o json (redacted export)"
  originalHashSha256: "<hash-of-original-evidence-if-retained>"
  sanitizedCopyRef: "secure-evidence-store://incident/item"
  sensitivity: "internal-restricted"
  accessPolicy: "incident-team-only"
  immutableStorage: "subject-to-organizational-policy"
  notes: "No live-container exec performed"
```

This example uses placeholders and fake URIs; never write hashes unless computed from actual bytes. Sensitive evidence requires classification/retention aligned with organizational policy and applicable law—never upload to external tools.

### 12.3. Distinguishing Independent Evidence from Inference

| Statement | Classification |
|---|---|
| "CRI reported `imageID` X for container C1 at 09:01" | Runtime-source observation (needs source/timestamp) |
| "Index I referenced manifest M per verified registry snapshot" | Sourced membership verification result |
| "PodSpec requested `image:tag`, therefore C1 ran digest D" | **Insufficient** inference unless backed by runtime evidence |
| "Signer belongs to approved CI and subject digest matches" | Cryptographic + policy verification result |
| "Image is signed, so attackers cannot exploit the app" | **Invalid** conclusion |
| "Pod was deleted, so no consequences remain" | **Invalid** conclusion |
| "GitOps merge succeeded, so all replicas run the new version" | Invalid without rollout/runtime readback |

## 13. Investigation Process: Formulate Hypotheses and Test Every Link

### 13.1. Decision Tree

```mermaid
flowchart TD
    A["Runtime event/CVE/supply-chain alert"] --> B{"Have Pod UID and full container ID?"}
    B -- "Yes" --> C["Join historical container lifecycle + imageID"]
    B -- "No" --> D["Query cache/CRI/Audit, mark partial/ambiguous"]
    C --> E["Parse raw imageID, determine digest type"]
    D --> E
    E --> F{"Digest in approved release/index?"}
    F -- "Yes/proven" --> G["Verify signer/provenance trust + CI source"]
    F -- "No/unknown" --> H["Preserve evidence, investigate unapproved artifact"]
    G --> I["Walk Pod owner chain + deploy history"]
    H --> I
    I --> J["Scope blast radius across Pods/jobs/revisions"]
    J --> K["Authorized containment + rebuild/rollback"]
    K --> L["Readback runtime truth + monitor + close"]
```

This chart illustrates **evidence investigation**, not a mandate to wait for complete data before containment in high-severity incidents. When active loss threatens, the Incident Commander can run containment in parallel with evidence collection.

### 13.2. Every Hypothesis Needs a Refutation Check

| Hypothesis | Check to perform | Conclusion when evidence missing |
|---|---|---|
| Image swapped post-review | CI output digest ↔ registry tag audit ↔ runtime `imageID` | `POSSIBLE`, never self-declare proven |
| Manifest digest differs due to multi-arch | OCI index membership, node architecture | `UNKNOWN` until mapping verified |
| Pipeline signer impersonated | Signature certificate issuer/identity, CI run, key trust history | `HIGH RISK/UNKNOWN`, escalate |
| Old Pod still runs CVE version | Live/historical `imageID` by Pod UID/container ID | `UNKNOWN` if Pod deleted/cache missing |
| Sidecar spawned suspicious process | Full CID/name + status list, runtime event time | Do not attribute event to app image |
| Rollout eliminated affected digest | Inventory all regular/init/ephemeral + Jobs/stale replicas | `PARTIAL` if only reading current Deployment |
| Attestation is forged | Verify DSSE/signature/subject/predicate/builder trust | `UNVERIFIED`, do not use as proof |
| DB/cloud accessed from suspect workload | App/CNI/Cloud IAM audit, request IDs | Do not conclude exfil from permissions alone |

### 13.3. Standardized Conclusion Statuses

- **VERIFIED:** supporting observations and proof align, with matching identity/time/scope keys.
- **PARTIAL:** chain contains real evidence yet lacks an important link.
- **AMBIGUOUS:** multiple artifacts/Pod/controller candidates could fit.
- **UNKNOWN:** no data supporting or refuting.
- **CONFLICT:** trustworthy sources contradict each other; investigate with priority.
- **REJECTED:** sufficient data exists to refute the hypothesis.
- **EXCEPTION:** approved exception with scope, expiry, and owner; does not replace runtime evidence.

Never treat "CI GREEN" as an independent artifact/Pod status without knowing whether that CI run published the **exact subject digest**.

## 14. Incident Drill A — Tag Overwritten After Deployment

### 14.1. Hypothetical Scenario

- 08:30: CI signs/pushes `repo/api@sha256:A`; tag `prod` points to `A`.
- 08:40: Deployment spec uses `repo/api:prod`; Pod `P1` starts with raw `imageID` `A`.
- 08:55: Registry audit logs an unknown actor updating tag `prod` to point to `B`.
- 09:05: Pod `P2` starts after a restart; raw `imageID` `B`.
- 09:10: Sensor alerts on a process inside `P2`/`CID2`.
- 09:15: Analyst checks tag `prod` (currently `B`) and sees the Deployment still specifies `image:repo/api:prod`.

**Prohibited conclusion:** "All Pods use `B` because the Deployment points to `prod`." `P1` may still run `A` while `P2` runs `B`; prove each instance individually.

### 14.2. Facts to Confirm

1. Does the registry audit event match repository/tag/principal/time? Did the actor hold tag/policy permissions?
2. Which signature/provenance subject digest belonged to CI release `A`?
3. Did artifact `B` come from an approved build run or an out-of-pipeline push?
4. Do `P1`/`P2` have distinct Pod UIDs, container IDs, and corresponding `imageID`s?
5. What is the release's `imagePullPolicy`, and how did node cache/architecture behave?
6. Which IAM/secrets/network/data access did container `P2` hold?
7. Does registry retention still retain `A`/`B` manifests, signatures, and logs?
8. Could other Deployments/Jobs/CronJobs/sidecars referencing tag `prod` have pulled `B`?

### 14.3. Response and Recovery

- Block unauthorized push/tag permissions and preserve audit logs per runbook; never delete `B` before collecting evidence.
- Point the new release to a **verified and approved digest**, not merely retagging `prod`.
- If `B` is suspected malicious and running, contain per risk level: isolate traffic, narrow IAM, roll out approved digest/scale per Incident Commander plan.
- Re-scan/re-sign artifacts after rebuilding if needed; check subject/provenance/CI run.
- Read back **every Pod/container `imageID`** and related jobs/revisions to confirm `B` is gone.
- Record the window when `B` could have been pulled/run, exact containers that ran `B`, egress/IAM/data activity, and owners.

### 14.4. Process Flaw Lessons

Releases using mutable tags can change runtime images **without changing the Deployment spec** when new Pods pull. Mitigate by pinning digests, keeping signed release manifests, enforcing registry IAM/immutability, alerting on retags, and tracking runtime `imageID` inventories—while retaining vulnerability scanning and runtime monitoring.

## 15. Incident Drill B — Valid Signature Yet Signer or Builder Suspected Compromised

### 15.1. Hypothetical Scenario

- CI runner/token used by a build workflow in repo `payments-api`.
- Artifact digest `X` carries a valid signature under the previously used signing key/identity.
- Security detects suspicious activity on the CI runner during `X`'s release window.
- `X`'s provenance records source commit `S` and builder `B`, yet build logs/materials were not preserved.
- Kubernetes Pod status shows `X` (or a manifest inside index `X`) running in production.

**Trap:** "Signature valid" answers cryptographic validity against a key/certificate; it does not prove the signer wasn't hijacked when signing, that build outputs are clean, or that the source commit was properly reviewed.

### 15.2. Questions to Check

| Question | Evidence |
|---|---|
| Could private key/OIDC token have leaked? | KMS/HSM access logs, CI token/identity audit, support advisories |
| When was the signature created, and by which identity/issuer? | Signature/cert/tlog/bundle verification |
| Which builder/runner ran the build? | Provenance builder ID, CI run and infrastructure logs |
| Was source commit `S` approved? | SCM PR/reviews, protected branch and commit lineage |
| Were build materials altered? | Resolved dependencies, lockfiles, base image digests |
| Was artifact `X` altered or published outside the job? | Registry push audit, OCI digests, CI artifact records |
| Which Pods/tasks/revisions are running `X`? | Runtime `imageID` + history + platform mapping |
| Are there behavioral alerts or data/IAM abuse? | Sensor/CNI/cloud audits, app logs |
| Which signer must trust policy suspend? | Security owner, blast radius, and key rotation plan |

### 15.3. Authorized Actions

1. Security/IR temporarily isolates the CI builder/signing identity, revoking/rotating keys/tokens per provider semantics while preserving the audit chain.
2. Mark artifact `X` **SUSPECT** in the internal trust registry; do not immediately delete artifacts/evidence.
3. Locate all runtime deployments of `X` and dependent manifest/index references.
4. Assess impact; contain workloads per risk tier rather than wiping the entire cluster.
5. Rebuild from verified commit/materials using a **clean trusted builder**, sign with new identities/keys per policy, and store provenance.
6. Deploy the new approved digest; post-deploy verify runtime `imageID` and signer/source/build IDs.
7. Review detection of compromised signers, OIDC subject constraints, ephemeral credentials, approvals, and registry write roles.
8. Even though the old signature still validates mathematically, never mark it "trusted" until the **trust-policy compromise window** is resolved.

### 15.4. Distinguish Three Findings

- **Cryptographic signature verification PASS:** signature matches key/cert/trust validation checks.
- **Provenance policy FAIL/UNKNOWN:** builder/source/identity/compromise conditions failed.
- **Runtime exposure VERIFIED/PARTIAL:** Pod/container `X` actually ran during a specific window.

All three statuses can diverge. Incident reports must keep them separate instead of collapsing into `"image secure=true"`.

## 16. Incident Drill C — CVE in Multi-Architecture Image and Short-Lived Workloads

### 16.1. Hypothetical Scenario

CI published a multi-architecture image with **index digest `I1`**, containing `M-amd64` and `M-arm64`. A scanner detects an affected package in `M-amd64` while `M-arm64` is inconclusive; image tag `stable` now points to patched `I2`. A CronJob ran last week on an amd64 node and its Pod was deleted by TTL. A DaemonSet runs the same image name across arm64/amd64 nodes.

You cannot determine impact scope by querying current Pods with `imageID=I1`: runtime status may record **`M-amd64`** instead of `I1`, and old CronJob Pods are gone.

### 16.2. Procedure to Find Affected Workloads

1. Identify the CVE/affected packages by **artifact/media type/platform**, not tag alone.
2. Verify `I1 → M-amd64/M-arm64` mapping from OCI index evidence; preserve bytes and digests.
3. Link scanner/SBOM findings to exact manifests/configs/layers; avoid assuming both platforms are affected equally.
4. Query historical runtime `imageID`s of DaemonSets/Jobs/Deployments (including completed/deleted Pods) within the vulnerability window.
5. Classify affected/candidate/unknown based on node architecture + manifest membership.
6. Walk Pod UID → Job UID → CronJob UID, or Pod → DaemonSet UID; identify service/data owners.
7. Check whether past Jobs read/wrote critical data or invoked the vulnerable code path; package presence does not prove exploitation.
8. Rebuild/pin new index, check every platform manifest, signature/provenance, and scan.
9. Read back new Pods/DaemonSet rollouts, checking **all architectures**, subsequent Jobs, and stale instances.
10. If historical `imageID`s are lost, record **`FORENSIC_GAP`** rather than concluding "unaffected."

### 16.3. Lessons Learned

- Index digests, manifest digests, and config digests cannot be blindly equated 1-to-1.
- `status.imageID` is a critical runtime source yet requires understanding CRI formatting.
- Ephemeral Jobs/Pods make live Kubernetes API queries insufficient for historical investigation.
- CVE remediation requires **scoping by artifact + runtime placement + business impact**, not merely changing tags.
- Image signatures and SBOM provenance trace builds, yet **do not replace behavioral logs** when assessing exploitation/impact.

## 17. Serverless Containers and Environments Without Node Access

### 17.1. Same Problem, Different Verification APIs

On self-managed or node-accessible Kubernetes, you can inspect PodSpec/status/`ownerReferences` and (with permissions) CRI metadata. On managed/serverless container platforms, there may be no Pod API or node shell; instead, rely on provider **service/revision/task/execution identities**.

| Platform | Deployment history to trace | Runtime artifact to reconcile |
|---|---|---|
| Self-managed/managed-node Kubernetes | Deployment/ReplicaSet/Job/Helm/GitOps + Audit | Pod UID, container ID, `imageID` per container |
| Cloud Run | Service/job/revision/traffic history and Cloud Audit | Revision image reference/digest per service API, provider startup/instance telemetry |
| Azure Container Apps | App/job revisions, traffic weights, deployment audit | Revision container image refs and provider telemetry |
| ECS Fargate | Task definition revisions, ECS service deployments, running/stopped task descriptions | Image/container runtime metadata in ECS task description per API support |
| EKS Fargate | Pod/controller history and Fargate scheduling/profiles | Kubernetes Pod status/CRI-exposed `imageID`; host evidence provider-limited |

**Do not treat** `kubectl get pod` as a prerequisite on Cloud Run/Azure Container Apps/ECS Fargate: they do not expose the same Kubernetes API surface to customers. Revision/task API fields also evolve by version. Investigating what image ran in a stopped task requires historical task/audit/log snapshots, not assuming it stays in the live API.

### 17.2. Shared Responsibility

- Providers typically operate host compute/hypervisor/runtime infrastructure within service boundaries.
- Customers retain ownership of container images/source/builds/SBOMs/provenance, registries/IAM, secrets, ingress/egress, workload identity, deploy configs, and application-side incident response.
- A cloud-deployed image **is not proven signed** without an enforced deploy gate/policy verifier.
- Lack of host access is no excuse to skip historical image/revision mapping; design logging/capture around available APIs.
- If host compromise/isolation failure is suspected, coordinate with provider support per contract and chain of custody; never attempt to bypass managed compute boundaries.

### 17.3. Sample Serverless Forensic Record

```text
servicePlatform: <Cloud Run | ACA | ECS Fargate>
cloudAccountOrProject: <approved identifier>
region: <region>
serviceOrJob: <resource ID>
revisionOrTaskDefinition: <revision ID>
executionOrTaskId: <execution ID>
startStopWindowUtc: <times>
declaredImage: <repo/image:tag or @digest>
resolvedImageDigest: <source-specific value or UNKNOWN>
digestType: <index/manifest/config/UNKNOWN>
runtimeIdentity: <service account / task role reference>
provenanceEvidence: <verified/partial/unknown + policy version>
auditEvidence: <deployment and registry event IDs>
owner: <trusted service catalog / on-call>
confidence: <VERIFIED/PARTIAL/...>
```

## 18. Registry Metadata and Historical Image Data

### 18.1. Prepare Non-Mutating Lookup Sources

- Read-only registry permissions to pull manifests/metadata or approved audit logs; **no push/delete/admin needed**.
- Access logs capturing which user/service principal manipulated tags/manifests, source IP/context, time, and outcome.
- CI artifact records pinning digests and build runs; avoid relying solely on screenshots of green pipelines.
- Retention for manifests, image indexes, signatures, attestations, SBOMs, and audits across the incident window.
- Scenario where registry GC'd/deleted artifacts: historical digests/metadata and signature bundles should still reside in an evidence store per policy.
- Protect audit logs from modification/deletion by principals holding image push rights; without immutable log stores, document the trust limitation.

### 18.2. Comparing Manifests and Multi-Arch Platforms

An OCI index contains `manifests[]`, each entry holding `digest`, `mediaType`, `platform.os`, `platform.architecture`. When CI signs the index digest, an amd64 runtime pulls the AMD64 manifest; reconcile the chain as follows:

1. Verify the byte-level digest of the index against the release record.
2. Read index descriptors to identify the manifest digest for `linux/amd64` or the actual node platform.
3. Verify manifest bytes served by the registry match the digest if needed.
4. Check the raw runtime `imageID` format and verify it corresponds to manifest/config/index per available evidence.
5. If status lacks `imageID` or runtime formatting is unclear, never convert hashes by guessing.
6. Verify whether signature/attestation subjects pin the index or manifest, and confirm policy verified that path.

In OCI registries, Docker manifest list and OCI index media types can differ; never hardcode a single `mediaType` string if both formats are supported. Tools like `skopeo`, `crane`, or `regctl` can inspect **authorized** artifacts, yet do not replace CI provenance/signature verification.

### 18.3. Read-Only Metadata Commands (Environment-Dependent)

```bash
# Run on a LAB MACHINE with an authorized artifact.
# Reads local Docker cache without pulling/pushing images.
docker image inspect <approved-local-image-reference> \
  --format '{{json .RepoDigests}}'

# If crane is installed and registry read access is permitted:
# crane digest registry.example.invalid/team/api:release-7
# This returns the CURRENT TAG mapping, NOT tag history.
```

`RepoDigests` in a local Docker cache can contain manifest/list digests depending on pull source/engine; never treat those strings as signer identities or guaranteed per-platform manifests. Never run `docker pull` on a suspected malicious image just to inspect without safe isolation procedures, and never `docker run` it.

## 19. Practice A — Read-Only Inspection of Pod UID, Runtime `imageID`, and `containerID`

**Objective:** collect current evidence for all container types in a lab namespace without shelling into containers or mounting host paths/sockets.

**Prerequisites:** `kubectl` and `jq`; RBAC requires only `get/list pods` in the authorized namespace. Do not use `cluster-admin`. If the namespace does not exist or has no Pods, record `UNKNOWN` and move to offline labs.

### 19.1. Verify Cluster Context and Scope

```bash
kubectl config current-context

# Replace with your authorized LAB namespace.
ns="ir-lab"

kubectl -n "$ns" get pods \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase'
```

Exact Pod UID is a far stronger key than Pod name. Pod names can be reused (e.g., StatefulSets) after Pod recreation; UIDs do not stay the same.

### 19.2. Print Regular/Init/Ephemeral Statuses Separately

```bash
ns="ir-lab"

kubectl -n "$ns" get pods -o json |
jq -r '
  .items[] as $p
  | (
      (($p.status.containerStatuses // [])
        | map(. + {"_type":"regular"}))
      + (($p.status.initContainerStatuses // [])
        | map(. + {"_type":"init"}))
      + (($p.status.ephemeralContainerStatuses // [])
        | map(. + {"_type":"ephemeral"}))
    )[]
  | [
      $p.metadata.namespace,
      $p.metadata.name,
      $p.metadata.uid,
      ($p.spec.nodeName // "UNSCHEDULED"),
      ._type,
      .name,
      (.containerID // "UNKNOWN_CONTAINER_ID"),
      (.image // "UNKNOWN_IMAGE"),
      (.imageID // "UNKNOWN_IMAGE_ID"),
      (.restartCount // 0 | tostring)
    ] | @tsv
'
```

**Observations:**

- Regular containers appear in `containerStatuses`; init/restartable sidecars in `initContainerStatuses` per Pod semantics; ephemeral debug containers in `ephemeralContainerStatuses` when present.
- A sidecar's `imageID` must never be replaced by the main app's `imageID`.
- If a container hasn't started yet, `containerID`/`imageID` may be absent—record `UNKNOWN`, never fabricate.
- Container restarts change runtime container IDs; Pod UID can remain unchanged.
- These commands report **current state**. Joining historical events requires snapshots captured during the container's lifetime.

### 19.3. Extract Selected Pod Metadata

```bash
ns="ir-lab"
pod="YOUR_POD_NAME"

kubectl -n "$ns" get pod "$pod" -o json |
jq '{
  name: .metadata.name,
  uid: .metadata.uid,
  creationTimestamp: .metadata.creationTimestamp,
  nodeName: .spec.nodeName,
  declaredImages: [.spec.containers[]? | {name,image}],
  ownerReferences: .metadata.ownerReferences,
  runtimeImageIds: [
    (.status.containerStatuses // [])[]
    | {name,image,imageID,containerID,restartCount}
  ]
}'
```

Note that metadata/owner fields can still expose sensitive workload names; share only through authorized IR channels. Neither `kubectl exec` nor `get secrets` is needed.

### 19.4. PASS Criteria

| Check | PASS when | UNKNOWN/FAIL |
|---|---|---|
| Pod identity | Includes namespace, cluster context, Pod UID | Relies solely on Pod name |
| Container identity | Per-container full CRI ID if available | Treats short/missing ID as full |
| Artifact identity | Raw `imageID` stored separately from spec image | Uses current tag instead of `imageID` |
| Lifecycle | Pod creation/start/stop evidence recorded if available | Infers past events from live Pod |
| Multiple containers | Accurately lists regular/init/ephemeral | Omits sidecar or init |
| Safety | Read-only `get`/`list`, zero resource changes | Runs `exec`/delete/restart just to "check image" |

## 20. Practice B — Walking `ownerReferences` and Rollout History Without Cluster Mutation

**Objective:** connect the identified Pod to controller/release history and recognize what history omits.

### 20.1. Retrieve Direct `ownerRef`

```bash
ns="ir-lab"
pod="YOUR_POD_NAME"

kubectl -n "$ns" get pod "$pod" -o json |
jq -r '
  (.metadata.ownerReferences // [])[]
  | select(.controller == true)
  | [.apiVersion, .kind, .name, .uid] | @tsv
'
```

If `kind=ReplicaSet`, inspect the ReplicaSet and compare UIDs:

```bash
ns="ir-lab"
rs="YOUR_REPLICASET_NAME"

kubectl -n "$ns" get rs "$rs" -o json |
jq '{
  replicaSetUid: .metadata.uid,
  name: .metadata.name,
  controllerOwners: [
    (.metadata.ownerReferences // [])[]
    | select(.controller == true)
    | {apiVersion, kind, name, uid}
  ],
  templateImages: [
    .spec.template.spec.containers[]?
    | {name, image}
  ]
}'
```

If the owner is a Job, follow the same pattern:

```bash
ns="ir-lab"
job="YOUR_JOB_NAME"

kubectl -n "$ns" get job "$job" -o json |
jq '{
  jobUid: .metadata.uid,
  name: .metadata.name,
  controllerOwners: [
    (.metadata.ownerReferences // [])[]
    | select(.controller == true)
    | {kind, name, uid}
  ]
}'
```

### 20.2. Read Deployment Revision History

```bash
# READ-ONLY command; do not use rollout undo/restart.
kubectl -n ir-lab rollout history deployment/YOUR_DEPLOYMENT_NAME

# Inspect only ReplicaSets and images currently remaining in the API.
kubectl -n ir-lab get rs \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,REV:.metadata.annotations.deployment\.kubernetes\.io/revision'
```

**Caveat:** `kubectl` JSONPath/custom-columns can handle annotation keys with dots and slashes differently across versions. If the `REV` column is blank or errors, use JSON/`jq` safely:

```bash
kubectl -n ir-lab get rs -o json |
jq -r '
  .items[]
  | [
      .metadata.name,
      .metadata.uid,
      (.metadata.annotations["deployment.kubernetes.io/revision"] // "UNKNOWN")
    ] | @tsv
'
```

**Do not assume:** remaining rollout history/ReplicaSet objects capture all historical deployments. `revisionHistoryLimit`/GC and manual edits drop records; supplement with historical GitOps/Helm/audit data.

### 20.3. Helm History Per Permissions and Environment

```bash
# Only if the lab namespace holds a Helm release and you hold metadata read rights:
helm history YOUR_RELEASE -n ir-lab

# Never run mutating commands like helm rollback/upgrade in this lesson.
```

Helm history shows deployment revisions yet cannot replace raw runtime `imageID`. Never export full Helm values/manifests containing secret references/credentials into public tickets. If Helm history was pruned or release Secrets are unreadable, log the evidence limitation.

### 20.4. Exercise

Complete the form:

```text
Pod UID: ...
Direct owner kind/name/UID: ...
Top-level owner kind/name/UID: ...
Controller revision annotation: ...
Helm/GitOps release identifier (if verified): ...
Image in controller template: ...
Raw imageID of event container: ...
Trusted service catalog owner: ...
Historical evidence source: ...
Confidence: VERIFIED / PARTIAL / UNKNOWN
```

**PASS:** UIDs present at every tier, never substituting a new template revision for an older container's `imageID`.

## 21. Practice C — Building an Offline Timeline from Synthetic Event Data

**Objective:** practice joining on **cluster + full container ID + timestamp**, avoiding tags or Pod names as join keys. Learners create all files in a **personal lab directory**, never writing into module repos or cloud environments.

### 21.1. File `containers.json`

```json
[
  {"cluster":"lab-a","podUid":"P-001","podName":"app-0","containerId":"CID-01","container":"app","imageDigest":"DIGEST-A","start":100,"end":199},
  {"cluster":"lab-a","podUid":"P-001","podName":"app-0","containerId":"CID-02","container":"app","imageDigest":"DIGEST-A","start":200,"end":299},
  {"cluster":"lab-a","podUid":"P-002","podName":"app-0","containerId":"CID-03","container":"app","imageDigest":"DIGEST-B","start":300,"end":399},
  {"cluster":"lab-b","podUid":"P-999","podName":"app-0","containerId":"CID-01","container":"app","imageDigest":"DIGEST-Z","start":100,"end":399},
  {"cluster":"lab-a","podUid":"P-002","podName":"app-0","containerId":"SIDECAR-03","container":"proxy","imageDigest":"DIGEST-PROXY","start":300,"end":399}
]
```

Digests formatted as `DIGEST-X` are **synthetic symbols**, not valid SHA-256 hashes.

### 21.2. File `events.json`

```json
[
  {"eventId":"E1","cluster":"lab-a","containerId":"CID-01","time":150,"action":"process_start"},
  {"eventId":"E2","cluster":"lab-a","containerId":"CID-02","time":250,"action":"file_open"},
  {"eventId":"E3","cluster":"lab-a","containerId":"CID-03","time":350,"action":"process_start"},
  {"eventId":"E4","cluster":"lab-a","containerId":"MISSING","time":350,"action":"network_connect"},
  {"eventId":"E5","cluster":"lab-b","containerId":"CID-01","time":150,"action":"process_start"},
  {"eventId":"E6","cluster":"lab-a","containerId":"SIDECAR-03","time":350,"action":"process_start"}
]
```

Timestamps `100..399` are monotonic synthetic ticks on a shared clock, not Unix epoch/UTC.

### 21.3. Execute the Join with `jq`

```bash
# On the lab machine inside the directory containing both synthetic files.
jq -n \
  --slurpfile events events.json \
  --slurpfile containers containers.json '
  $events[0][] as $e
  | [
      $containers[0][]
      | select(
          .cluster == $e.cluster
          and .containerId == $e.containerId
          and .start <= $e.time
          and .end >= $e.time
        )
    ] as $matches
  | {
      eventId: $e.eventId,
      matchCount: ($matches | length),
      podUid: (
        if ($matches | length) == 1
        then $matches[0].podUid
        else "UNKNOWN_OR_AMBIGUOUS" end
      ),
      containerName: (
        if ($matches | length) == 1
        then $matches[0].container
        else "UNKNOWN" end
      ),
      imageDigest: (
        if ($matches | length) == 1
        then $matches[0].imageDigest
        else "UNKNOWN" end
      )
    }
'
```

### 21.4. Expected Output

| Event | Pod UID | Container | Image |
|---|---|---|---|
| E1 | P-001 | app | DIGEST-A |
| E2 | P-001 | app | DIGEST-A |
| E3 | P-002 | app | DIGEST-B |
| E4 | UNKNOWN_OR_AMBIGUOUS | UNKNOWN | UNKNOWN |
| E5 | P-999 | app | DIGEST-Z |
| E6 | P-002 | proxy | DIGEST-PROXY |

**Tricky cases:** `P-001`/`P-002` share Pod name `app-0` yet have different UIDs; `E5` has `CID-01` like `E1` yet is in a **different cluster**; `E6` belongs to the sidecar, not the app image.

### 21.5. Negative Tests

1. Drop the `cluster` condition → `E1`/`E5` can falsely match multiple records.
2. Drop `containerId` and join only on Pod name → confuses `P-001` with `P-002` and `app` with `sidecar`.
3. Edit one container lifetime to overlap CID/time → `matchCount=2` must return `UNKNOWN_OR_AMBIGUOUS`, never pick the first record.
4. Move event time outside all lifetimes → `matchCount=0`.
5. Assume tag `stable` now points to `DIGEST-B` → **does not alter** `E1`/`E2`'s conclusion of `DIGEST-A`.
6. Add `eventIngestTime` after Pod deletion → still joins on event occurred time if the snapshot is trustworthy.

**PASS:** exact 6 results, never assigning an image when unmatched or ambiguous.

## 22. Practice D — Inspecting OCI Index and Platform Manifests Offline

**Objective:** understand index membership **without pulling an image from any registry**. Learners save synthetic JSON into `oci-index-lab.json` in their lab folder; lacking real descriptor bytes/digests, this is a **structural exercise**, not cryptographic verification.

### 22.1. Illustrative OCI Index JSON

```json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.index.v1+json",
  "manifests": [
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:AAA-SYMBOLIC-AMD64",
      "size": 1000,
      "platform": {"architecture": "amd64", "os": "linux"}
    },
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:BBB-SYMBOLIC-ARM64",
      "size": 1100,
      "platform": {"architecture": "arm64", "os": "linux"}
    }
  ]
}
```

Values `sha256:AAA-...` and `sha256:BBB-...` are **invalid** as real OCI descriptors. They are readable symbolic labels; cryptographic verification requires real manifest/index bytes hashed with the proper algorithm.

### 22.2. Select Manifest by Architecture

```bash
jq -r '
  .manifests[]
  | select(.platform.os == "linux")
  | [
      .platform.os,
      .platform.architecture,
      .mediaType,
      .digest
    ] | @tsv
' oci-index-lab.json

jq -r '
  .manifests[]
  | select(
      .platform.os == "linux"
      and .platform.architecture == "amd64"
    )
  | .digest
' oci-index-lab.json
```

The second command should output `sha256:AAA-SYMBOLIC-AMD64`. On an arm64 node, the corresponding digest is B. **Never conclude the index digest is signed** simply because a manifest is listed in unverified JSON.

### 22.3. What Additional Steps Does Real Verification Require?

1. Read OCI index **bytes** from an authorized registry/artifact and verify the bytes' SHA-256 matches the release index digest.
2. Verify the descriptor for platform OS/architecture/variant (if present), digest + mediaType/size.
3. Read the corresponding manifest bytes and verify the manifest digest.
4. Reconcile raw runtime `imageID` against the exact digest type per CRI/platform docs.
5. Verify signature/attestation subjects and policies, not just the index file.
6. Record registry/source/timestamps and uncertainties.

**PASS offline exercise:** understands why one approved OCI index maps to multiple platform manifests; never mistakes synthetic JSON structure for production security proof.

## 23. Practice E — Read-Only Signature/Provenance Verification Workflow

**Objective:** understand that a verification verdict must state **subject, signer, policy, result, and timestamp**, not a screenshot showing "Verified."

### 23.1. Preflight Trust

Execute only if you have an authorized lab image digest, a pinned `cosign` version, and a public verification key/approved keyless identity:

```bash
cosign version

# Do not run below without public key, valid artifact digest,
# registry read access, and approved signer policy.
cosign verify --key ./trusted-public-key.pem \
  registry.example.invalid/team/lab@sha256:<64-hex-digest>
```

The command **reads and verifies** without signing/pushing. However, it may make network calls to registry/transparency infrastructure; obey network policies. For keyless verification, specify exact certificate identity/issuer matching the approved CI—never use overly broad regexes like `.*` in production.

### 23.2. Provenance Verification Checklist

| Component | Verification | Fail if |
|---|---|---|
| Artifact subject | Digest/type/repo matches inspected release | Matches only image name/tag |
| Signature | Signed by right key/cert per trust root | Signature missing/invalid/untrusted |
| Certificate identity | Matches exact allowed workflow/service identity | Signer outside organization/workflow |
| OIDC issuer | Matches expected issuer | Untrusted issuer |
| Predicate type | SLSA provenance version/predicate per policy | Arbitrary JSON mistaken for provenance |
| Builder/source | Approved builder ID, source repo/commit | Built from untrusted fork/source |
| Materials | Dependencies/base images resolved and policy-compliant | Mutable/unreviewed inputs |
| Build time | Within reasonable workflow/CI audit window | Unresolved signer compromise window |
| Outcome | Policy version + verdict + evidence ref | Only checks `cosign exit=0` while skipping other claims |

### 23.3. When Unable to Verify Online

Never swap trust roots or skip tlog/identity checks. Record:

```text
Artifact digest: <exact digest>
Signature evidence: AVAILABLE / MISSING
Cryptographic verification: NOT_RUN (reason: no authorized registry access)
Provenance predicate: UNVERIFIED
Builder trust: UNKNOWN
Runtime deployment: <from Pod/CRI evidence>
Next owner: Security/Release to verify with approved tooling
Decision: PARTIAL, not TRUSTED
```

**PASS:** demonstrates reasoning separating an authorized signature check from approved provenance/subject/source checks.

## 24. Practice F — Docker Image Metadata and Local Evidence Limitations

**Objective:** read image metadata from the **personal lab machine's** Docker cache without running untrusted images or altering registries.

### 24.1. Inspect Locally Cached Images

```bash
# Show only local images you are authorized to inspect.
docker image ls --digests

# Read-only inspect; do not pull/run/push images.
docker image inspect <approved-local-image-reference> \
  --format '{{json .RepoDigests}}'

docker image inspect <approved-local-image-reference> \
  --format '{{.Id}}'
```

### 24.2. Distinguish Docker Fields

| Field | Common meaning | Does not prove |
|---|---|---|
| `Id` | Local image identifier; usually tied to image config digest in Docker's image model | That this is the signed manifest/index digest |
| `RepoDigests` | Digest references stored by the engine for the local image | That past Kubernetes Pods ran that exact digest |
| `RepoTags` | Tags currently attached in Docker cache | Historical tag mappings in the registry |
| `Created` | Image build/creation metadata per image source | Registry push time or Pod start time |
| `Config.User` | Default user in image config | Actual runtime user in Pod after `securityContext` overrides |
| `Config.Entrypoint/Cmd` | Startup defaults | Actual runtime process (can be overridden by PodSpec) |

### 24.3. Exercise

Write an assessment block:

```text
Docker image local ID: ...
RepoDigests: ...
Digest type confidently known?: ...
Evidence the local image was signed?: ...
Evidence this was running in Pod UID X?: ...
Sources still required: Pod/CRI snapshot, OCI index mapping, CI provenance
Conclusion: LOCAL_METADATA_ONLY / VERIFIED_WITH_MORE_EVIDENCE
```

**PASS:** avoids using local Docker image IDs as complete proof of Kubernetes runtime images or provenance.

## 25. Practice G — Kubernetes Audit and Events: Building Deployment Milestones Safely

**Objective:** distinguish object-level Kubernetes Events from API audits; retrieve only metadata permitted to the lab account. This exercise **does not** require editing Kubernetes Audit policy or reading secret values.

### 25.1. Kubernetes Events Bound to Object UIDs

```bash
ns="ir-lab"

kubectl -n "$ns" get events -o json |
jq -r '
  .items[]
  | [
      (.involvedObject.kind // .regarding.kind // "-"),
      (.involvedObject.name // .regarding.name // "-"),
      (.involvedObject.uid // .regarding.uid // "UNKNOWN_UID"),
      (.reason // "-"),
      (.message // .note // "-"),
      (.lastTimestamp // .eventTime // .metadata.creationTimestamp // "-")
    ] | @tsv
'
```

Across Kubernetes versions, `core/v1` Event and `events.k8s.io/v1` Event have differing field semantics. Never treat `Pulled`, `Created`, or `BackOff` Events as full immutable evidence of image digests; Events undergo aggregation/TTL expiry.

### 25.2. Filter Events by Pod UID

```bash
ns="ir-lab"
pod="YOUR_POD_NAME"

pod_uid="$(kubectl -n "$ns" get pod "$pod" \
  -o jsonpath='{.metadata.uid}')"

kubectl -n "$ns" get events -o json |
jq -r --arg uid "$pod_uid" '
  .items[]
  | select((.involvedObject.uid // .regarding.uid // "") == $uid)
  | [
      (.reason // "-"),
      (.message // .note // "-"),
      (.lastTimestamp // .eventTime // .metadata.creationTimestamp // "-")
    ] | @tsv
'
```

Once a Pod is deleted, fetching its UID from the live API fails; use the historical Pod UID stored in SIEM/evidence vaults rather than grabbing the replacement Pod's UID. Absence of Events after TTL **does not prove** no image pull or container start occurred.

### 25.3. Kubernetes Audit Requires Separate Admin Configuration

Timeline-relevant actions include `create/update/patch/delete` on Deployments, ReplicaSets, Jobs, Pods; `pods/exec`, `pods/ephemeralcontainers`; and admission policy/RBAC/namespace label edits. However:

- Audit logs live in cloud provider/service audits or Platform-managed log sinks, usually **not accessible via `kubectl get auditlogs`** like a standard API object.
- Depending on audit level/stage, records may contain namespace/name/verb yet omit Pod UID or `requestObject`.
- `RequestResponse` level on Secrets/sensitive resources can expose payloads; **never** enable globally in production just for labs.
- A create admission request can fire before the server assigns a UID; use response/audit/object snapshots when present.
- `pods/exec` events record the API call, yet **do not automatically capture all shell commands** typed inside the exec session.
- API audit logging can suffer drops or expired retention; record source/coverage gaps.

**PASS:** distinguishes an API deployment mutation, a Pulling/Pulled Event, and a sensor process alert without conflating all three into an un-sourced conclusion.

## 26. Practice H — Comparing GitOps/Helm/Kubernetes History Against Runtime Truth

**Objective:** use tables or synthetic data to spot a release that was **approved yet not fully rolled out**. Do not apply/rollback any objects.

### 26.1. Scenario Data

```text
GitOps approved release R7: index digest I7, commit G7, signed by CI-A
GitOps approved release R8: index digest I8, commit G8, signed by CI-A

09:00 Deployment current template: image I8
09:02 ReplicaSet RS7: Pod P7, runtime imageID M7, Running, ready
09:02 ReplicaSet RS8: Pod P8, runtime imageID M8, Running, not Ready
09:05 Runtime alert E7: container C7 in P7
09:06 On-call reads Deployment image I8 only
```

Given proofs `I7 → M7` and `I8 → M8` via OCI index mapping, evidence shows **R7 was still running** at `E7`'s timestamp; the new template `I8` does not negate that.

### 26.2. Reasoned Answers

1. Which artifact triggered event `E7`?  
   **`M7`** per Pod `P7`/`C7`; requires index mapping to verify membership in `I7`.
2. Can we claim `R8` has rolled out completely?  
   **No**; `P7` is still Running and `P8` is not Ready.
3. Does `I8`'s signature explain the shell in `C7`?  
   **No**; inspect provenance/signatures of `I7`/`M7` and `P7`'s behavior.
4. Who is responsible?  
   Find the trusted service owner via controller UID/release catalog; the last Git committer is not automatically the on-call.
5. Should `P7` be deleted immediately?  
   Depends on risk/severity, preservation/containment runbooks, and Incident Commander authority; the lab runs no deletes.
6. If `P7` was deleted at 09:10, how do we investigate?  
   Use historical `C7→P7→M7` mappings, registry/CI logs, and the IR evidence store.
7. If `I7`'s signer key is suspected leaked, can a PASS signature verification be treated as trusted?  
   Not yet; requires trust/compromise-window policy assessment.

### 26.3. Release Evidence Table Exercise

| Field | R7 | R8 |
|---|---|---|
| Commit/CI build | G7 | G8 |
| Approved index digest | I7 | I8 |
| Resolved platform manifest | M7 | M8 |
| Signature/provenance verdict | Under investigation | Under investigation |
| Controller/ReplicaSet UID | RS7 | RS8 |
| Pod UID/container ID | P7/C7 | P8/C8 |
| Effective status | Running/Ready | Running/Not Ready |
| Suspected incident impact | Event E7 | Insufficient data |
| Owner/route | From catalog | From catalog |
| Release decision | Investigate/contain R7 | Do not assume R8 clean without evidence |

**PASS:** avoids concluding "all Pods patched" merely because a new Deployment spec/GitOps revision appeared.

## 27. Incident Drill D — Old Managed Container Revision Still Receiving Traffic

### 27.1. Scenario

A Cloud Run or Azure Container Apps service ran image digest `I-OLD` containing a vulnerability. The team deploys a signed revision `I-NEW` and updates the release record. The console shows `I-NEW` as the latest revision, yet traffic splitting still routes a portion of requests to `I-OLD`. On ECS Fargate, tasks from an older service deployment may still be running; on EKS Fargate, older Pods may persist mid-rollout.

**Risk:** latest revision does not equal **all active instances** running the new digest. A service may simultaneously run traffic splits and background jobs/tasks.

### 27.2. Evidence to Review

- Current revision/task/Pod images **per instance or execution** as exposed by provider APIs.
- Traffic weights/routing/ingress, background job/task triggers.
- Deploy/reconcile/start/stop timestamps and statuses of older revisions/tasks.
- Image digest subjects of signed artifacts and scanners/SBOMs.
- Cloud audit actor who created/modified traffic weights or triggered rollbacks.
- IAM/service identities, secret versions, and outbound permissions of both old and new revisions.
- Alerts/HTTP traces/CNI/cloud resource accesses during the vulnerability window.
- Registry retention/manifest provenance of `I-OLD` even after tags moved to `I-NEW`.

### 27.3. Decision

If an old revision still serves traffic and the image holds an unaccepted critical CVE, Security/Service owners may request shifting traffic, disabling the old revision, or fixing task rollouts. **Execute under authorized runbooks**, using zero mutating commands in the lab. After mitigation, **read back effective traffic + active revisions/tasks + digests**; never rely solely on a "deploy succeeded" message.

### 27.4. Differences from Standard Kubernetes

- Kubernetes exposes Pod UID/`containerID`/ReplicaSets; managed app services typically expose revision/execution IDs instead.
- Lacking node-shell/CRI access is not a flaw to bypass; collect evidence from provider APIs/audits/telemetry and official support.
- Shared responsibility: providers manage the host per product terms; customers own **image provenance, release mapping, traffic/config, IAM, and app/data impact**.

## 28. Incident Response Runbook: Containment, Eradication, Recovery

### 28.1. Four Streams That Can Run in Parallel

```mermaid
flowchart TD
    DET["Detection + incident commander"] --> PRES["Preserve evidence"]
    DET --> SCOPE["Scope artifacts / Pods / owners / impact"]
    DET --> CONT["Authorized containment: traffic/IAM/isolation"]
    PRES --> REB["Trusted rebuild and signer/source verification"]
    SCOPE --> REB
    CONT --> REB
    REB --> DEP["Controlled deployment of approved immutable digests"]
    DEP --> VALID["Runtime imageID/traffic/roles readback"]
    VALID --> MON["Elevated monitoring + incident closure"]
```

You do not have to preserve every file prior to containment if delay causes severe damage; the Incident Commander weighs evidence against harm mitigation and logs the decision.

### 28.2. Initial Triage

1. Identify source alert, event time/ingest time, severity/confidence, and rule/sensor version.
2. Record cluster/account/region/namespace/Pod UID/full container ID, `imageID`, and all related containers.
3. Reconstruct release evidence: source commit, CI run/builder, OCI index/manifest/config, signer/attestation, registry audit, deploy/revision history.
4. Pinpoint the **suspected affected artifact** and all workloads currently/historically running it across Pods/runtimes/revisions/tasks, including short-lived jobs.
5. Assess privileges/secrets/network/data to estimate blast radius; never assert exfil from granted permissions alone.
6. Identify owner, Incident Commander, approvers, and coordination lines across Platform/Release/IAM/SOC/Data.
7. Collect and safeguard logs/artifacts/snapshots over the relevant time window.
8. Formulate hypotheses and document verified/unknown items; never report "artifact clean" due to missing alerts.

### 28.3. Containment Options by Risk Type

| Identified risk | Containment options to consider | Notes |
|---|---|---|
| Suspected malicious image running | Isolate workload/network, stop traffic, roll out clean digest | Avoid deleting evidence beforehand if safe |
| Registry token leaked | Revoke/rotate credential, lock push/tag permissions | Audit all artifacts pushed during compromise window |
| Signing identity suspected hijacked | Suspend signer trust/rotate, check attestations | Mathematical signatures may still validate |
| Runtime IAM overly broad | Narrow roles, revoke/rotate sessions/keys per provider | Other apps sharing the role may be affected |
| Critical CVE in index manifest | Rebuild, scan/sign per platform, deploy new digest | Inspect all architectures/sidecars/Jobs |
| Unauthorized GitOps drift/rollback | Restore desired state and audit actor | Verify DB/schema compatibility |
| Old public revision active | Update traffic weights or disable old revision | Never infer from latest revision |
| Missing metadata | SOC fallback, increase log retention/historical capture | Never suppress high-severity events |

Options represent **decisions for authorized teams**, not automated lab commands. Deleting Pods can wipe forensic evidence and fails to eliminate compromised state/credentials.

### 28.4. Eradication Is More Than "Deleting the Image from Registry"

For supply-chain incidents, eradication may require:

- Fixing source/PRs/workflows or base images/dependencies.
- Rebuilding on verified-clean runners/build environments.
- Rotating keys/signing identities/push credentials and updating trust policies.
- Updating manifest/release pinned digests, CI policy checks, and registry IAM.
- Scanning/verifying provenance/reviewing images across **all platforms and containers**.
- Auditing app/cloud IAM, secrets, network, and data for anomalies.
- Deliberately quarantining suspect artifacts and retaining forensic copies per legal/IR policy.
- Resolving root cause rather than merely moving the `latest` tag or restarting workloads.

### 28.5. Recovery and Incident Closure Criteria

A system is considered fully recovered only when:

1. Approved source/build/provenance/signing policies verify the **new immutable artifact digest**.
2. GitOps/Deployments/revisions/task definitions reflect the right digest/config.
3. **All in-scope active containers/tasks/revisions** have been read back with zero remaining affected digests outside approved exceptions.
4. Old traffic weights, background jobs, CronJobs, and delayed queue executions are checked.
5. IAM/secrets/egress and related data exposures are evaluated/remediated.
6. SOC telemetry/alerts are healthy with no unaddressed critical enrichment gaps.
7. Evidence is preserved; timelines/owners/decisions/residual risks are approved.
8. Lessons learned yield regression tests, key rotation/registry/policy improvements, and assigned owners/deadlines.

**Never treat "Pod Running/Ready" as sufficient proof.** Pods can report healthy while running the wrong digest, serving traffic on an old revision, or holding excessive runtime roles.

## 29. Designing CI/CD to Prevent Similar Incidents

### 29.1. Release Gates Along the Trust Chain

```mermaid
flowchart LR
    COMMIT["Protected source commit"] --> BUILD["Trusted builder / pinned dependencies"]
    BUILD --> SBOM["SBOM + CVE/secret scan"]
    SBOM --> SIGN["Sign artifact by immutable digest"]
    SIGN --> PROV["Attestation subject/build/source verification"]
    PROV --> REG["Registry protected publish + audit"]
    REG --> POLICY["Admission/deployment policy gates"]
    POLICY --> ROLLOUT["Canary + progressive rollout"]
    ROLLOUT --> READ["Runtime imageID/revision readback"]
    READ --> IR["Historical evidence + runtime monitoring"]
```

### 29.2. What Must CI Policies Check?

| Gate | FAIL if | Notes |
|---|---|---|
| Source provenance | Unreviewed commit/branch, unsafe build inputs | Repo/commit/workflow identity per policy |
| Build provenance | Missing/untrusted builder/materials | Provenance must be verified |
| SBOM | Missing required SBOM or subject mismatch | SBOM does not prove runtime state |
| Vulnerability | CVE exceeds risk threshold without exception | Scanner findings evolve over time |
| Signature | Missing/invalid/untrusted signer | Use pinned identity/issuer/key |
| Digest matching | Artifact subject mismatches release | Account for OCI index/manifest mapping |
| Deployment manifest | Mutable tag or unknown unpermitted digest | Pin image refs, including sidecars/init |
| Kubernetes admission | Privileged/hostPath/unsafe IAM/secrets per policy | Test admission API/version/scope |
| Release approval | GitOps/Helm values lack proper review | Post-deploy drift detection |
| Runtime readback | Old digest still running outside canary/exception | Check Pods/jobs/tasks/revisions |
| Telemetry | Fails to capture `imageID`/Pod UID/owner when needed | Historical capture for ephemeral Pods |
| Registry governance | Overly broad push/tag/delete IAM, missing audit | Prevent tag/manifest history sabotage |

### 29.3. What Policies Do Not Automatically Replace

An image signature verification policy protects the supply chain, yet does not guarantee:

- Abnormal shell commands won't occur (apps/sidecars can still be exploited).
- `hostPath`/runtime sockets won't be mounted without Pod policies.
- Over-privileged IAM/cloud API roles won't be abused to exfiltrate data.
- Complete tag/digest mapping in historical runtime telemetry.
- Absence of public ingress/old revisions.
- User data backed up/restored and proper post-incident notifications.

Therefore combine **registry security, admission, Pod securityContext, secrets, IAM, runtime detection, CNI/CSI, and IR**—the core goal of `DEVSECOPS_CONTAINER_SECURITY`.

## 30. Measuring Forensic Readiness and Evidence History Quality

### 30.1. SLIs to Track

| SLI | Question it answers |
|---|---|
| Pod/container metadata coverage | % of runtime events carrying full container ID + Pod UID in window |
| Per-container `imageID` coverage | How many regular/init/ephemeral instances have saved raw `imageID`s |
| Digest type resolution | % of `imageID`s verified resolved to index/manifest/config |
| Provenance verification coverage | % of releases with subject/signer/builder/source policy verdicts |
| Registry audit completeness | Are push/tag/delete events and principals present within retention? |
| Deploy→runtime verification lag | Time from rollout to actual `imageID`/traffic evidence |
| Historical deletion recovery | Can deleted Pods/Jobs be resolved when incidents surface late? |
| Ownership routing completeness | % of alerts carrying trusted event-time catalog/owner |
| Event ingestion/clock skew | Event time → ingest time, out-of-order/dropped events |
| False join rate | How many alerts were previously misjoined to wrong Pod/digest/owner |
| Mean time to identify affected digest | Time from alert/CVE to verified artifact and scope |
| Time to verified clean state | Time from containment to readback confirming affected digest gone |
| Trust-policy drift detection | Whether signers/CI builders/registry permissions changed unapproved |

**Never invent SLO targets like 99.99%** if unmeasured or unsupported by sensors/platforms. State baselines, risk acceptance, coverage per runtime/namespace, degradation alerts, and fallback plans.

### 30.2. What Should Historical Snapshots Contain?

For ephemeral workloads or deleted Pods:

- Cluster identity + Pod UID/namespace/name/creation/deletion timestamps.
- `ownerReferences` UID graph and release/revision identifiers.
- Full CRI container ID, container name/type, start/stop window, raw `imageID`/digest type.
- Source event/CRI/kubelet/Pod status snapshot collection time.
- CI build/provenance/signature/registry record references.
- Event-time managed service catalog owner and current on-call route.
- Evidence retention/immutability/access policies and sensitive data classification.

Avoid collecting entire env blocks or Secret volumes indiscriminately. Metadata needed to establish artifact/lifecycle history does not require capturing user data contents. Retention must span the incident detection window while obeying privacy/data policies.

### 30.3. Replay and Late-Arriving Data

Events can reach SIEM after Pod deletion or delayed by source log lag. Pipelines should support:

1. Initial metadata list + Kubernetes watch/informers.
2. Historical snapshots instead of caching only current Pods.
3. Joining container lifetimes using event occurred time.
4. Re-enrichment/replay when provenance/registry/catalog evidence arrives later.
5. Marking `PARTIAL/AMBIGUOUS/CONFLICT` when data disagrees.
6. Retaining raw event references and auditing analyst conclusion edits.
7. Alerting if metadata capture drops during node/CRI/sensor upgrades.
8. When historical data is gone, recording **`FORENSIC_GAP`** instead of filling in current state.

## 31. Checklist for Closing an Investigation Chain

### 31.1. Confirming Artifact and Build

- [ ] Image references stored in original tag/digest form; tags never treated as immutable.
- [ ] Registry repository and index/manifest/config digest types identified where evidence exists.
- [ ] Proof of OCI index membership obtained if runtime manifest differs from CI index.
- [ ] CI run, builder identity, source commit, materials, and build timestamps saved.
- [ ] SBOM/CVE scans tied to **subject digest**, not solely image tag.
- [ ] Signatures/attestations cryptographically verified against trust policy version.
- [ ] Signer/issuer/workflow/source identities matched against trusted allowlist.
- [ ] Key/signing compromise windows assessed, not just signature validity.
- [ ] Registry push/tag/delete audits have adequate retention, principals, and timestamps.
- [ ] Missing evidence never flipped to an unsubstantiated PASS.

### 31.2. Confirming What the Workload Ran

- [ ] Cluster/account/region, Pod UID, or equivalent execution/revision ID identified.
- [ ] Full container ID and time window captured for relevant events.
- [ ] `imageID` recorded for the **exact container** (app/init/sidecar/ephemeral).
- [ ] `ownerReferences`/controller UIDs or managed service revision/task mappings present.
- [ ] Deployment/Helm/GitOps history distinguished from runtime truth.
- [ ] Rollouts/canaries/old ReplicaSets/Jobs/CronJobs/revisions audited.
- [ ] Current image tags never retroactively assigned to deleted Pods.
- [ ] Historical snapshots present or `FORENSIC_GAP` explicitly recorded.
- [ ] Where multi-platform nodes exist, all manifest/index mappings verified.
- [ ] Current owner and `ownerAtEventTime` identified from trusted sources.

### 31.3. Evidence and Response

- [ ] Raw alerts, audit logs, and manifest/registry evidence preserved per access policy.
- [ ] Every claim records source, UTC time, confidence, and verifier.
- [ ] Clock skew/late events/deduplication did not misjoin Pods.
- [ ] Sensitive logs/Secrets redacted; evidence store has ACL/retention/immutability.
- [ ] Containment holds Incident Commander/change approval matching risk level.
- [ ] Suspected infected images never pulled/run on trusted hosts solely to "test."
- [ ] Signing/CI/registry IAM rotated/reviewed if trust compromise suspected.
- [ ] Clean new image built from trusted source/builder, scanned/signed/published by digest.
- [ ] Effective `imageID`s and traffic/tasks read back across the **entire scope**.
- [ ] No affected digests/revisions remain outside approved exceptions.
- [ ] IAM/secrets/network/data impact evaluated beyond image layers.
- [ ] Regression tests, monitoring, and lessons-learned owners/deadlines created.
- [ ] Report clearly states `VERIFIED/PARTIAL/UNKNOWN/CONFLICT/EXCEPTION` for remaining items.

## 32. Roles, Approvals, and Communications in Supply-Chain Incidents

### 32.1. Responsibility Matrix

| Activity | Responsible | Accountable | Consulted |
|---|---|---|---|
| Confirm runtime alert/time window | SOC, Runtime Monitoring | Incident commander | Platform/App |
| Historical Pod/CRI `imageID` mapping | Kubernetes Platform/Telemetry | Platform owner | SOC |
| Build/source/provenance review | Release/Build Engineering | Release owner | Security/App |
| Signer/key/builder trust compromise | Supply-chain Security | Security lead | CI/KMS/Provider |
| Registry push/tag/delete audit | Registry/Cloud Platform | Platform owner | Release/Security |
| Controller/release/service owner mapping | Service Catalog/App Platform | Service owner | SOC |
| CVE impact and data assessment | Security/App/Data | Incident commander | SRE/IAM |
| Containment, traffic/IAM isolation | SRE/Platform/IAM | Incident commander | App/Security |
| Clean rebuild and signing new release | App/Release | Release owner | Security |
| Readback active `imageID`s/revisions | Platform/SRE | Service owner | SOC |
| Evidence preservation/legal hold | IR/Forensics | Incident commander | Legal/Privacy |
| Postmortem, policy improvements | App/Platform/Security | Service/Security owner | Relevant teams |

Organizations may organize differently, yet still need **one Incident Commander**, production change approvers, evidence custodians, and risk-acceptance decision makers. Kubernetes `ownerReferences` describe API objects, **not** service catalogs or accountable owners.

### 32.2. Incident Notification Template (Zero Secrets)

```text
INCIDENT_ID: IR-CONTAINER-...
STATE: INVESTIGATING / CONTAINED / RECOVERING / CLOSED
SEVERITY: ...             UTC_WINDOW: ...
OBSERVATION: <raw sensor fact, not speculative cause>
CLUSTER_OR_CLOUD_SERVICE: ...
POD_UID / EXECUTION_ID: ...
FULL_CONTAINER_ID / CONTAINER_NAME: ...
RAW_IMAGE_ID / DIGEST_TYPE: ...
OCI_INDEX_MEMBERSHIP: VERIFIED / PARTIAL / UNKNOWN
CI_BUILD / SOURCE_COMMIT / BUILDER: ...
PROVENANCE / SIGNER_POLICY: ...
DEPLOYMENT / CONTROLLER_UID / REVISION: ...
AFFECTED_ACTIVE_AND_HISTORICAL_WORKLOADS: ...
OWNER_AND_VERIFIED_ONCALL: ...
POTENTIAL_DATA/IAM/NETWORK_IMPACT: ...
CONTAINMENT_AND_CHANGE_ID: ...
EVIDENCE_STORAGE_REFERENCE: <restricted access, no raw secrets>
MISSING_EVIDENCE_OR_CONFLICTS: ...
NEXT_ACTION_AND_OWNER: ...
```

Never send CI tokens, keys, registry pull secrets, or unnecessary personal data over broad chat/tickets. If a digest is missing, record `UNKNOWN`—**never guess** the digest from the current tag.

## 33. Common Misconceptions

**"A SHA-256 digest is a signature."** No. A digest identifies bytes; signatures/provenance verify source and trust policy.

**"Image index digest must equal manifest digest."** No. An index and a platform manifest are separate objects.

**"Config digest in local Docker cache is definitely the signed manifest digest."** No. Verify media type and identity source.

**"Image tag `stable` never changes."** Not by default. Tags are mutable; inspect registry history.

**"When a tag updates, all running containers automatically switch digests."** No. Running Pods/containers execute their already-pulled image; only new Pods may pull the new digest.

**"Green CI means production is running that exact artifact."** No. Requires per-container `imageID`/revision/traffic readback.

**"Provenance JSON with a `builder` field is trustworthy."** Not yet. Verify signature, subject, source, and builder policy.

**"A valid signature means the signer was never compromised."** No. Trust may be revoked/adjusted post-compromise.

**"SBOM PASS means the image has zero vulnerabilities."** No. Findings depend on scanners, timing, and SBOM completeness.

**"Presence of a CVE package proves successful exploitation."** No. Requires behavioral, exposed-code-path, and impact evidence.

**"`imageID` starting with `sha256` means it's the signed OCI index."** No. It may be a manifest/config/runtime-specific ID.

**"A Pod has only one digest."** No. App, init, sidecar, and debug containers each have their own images.

**"Pod name suffices for correlation."** No. Pod UID and container ID have distinct lifecycles; names get reused.

**"Container restarts keep the same container ID."** No. New container instances usually receive new IDs.

**"Changing the Deployment spec image means no old Pods remain."** No. Old ReplicaSets/canaries/Jobs/revisions may persist.

**"Helm/GitOps revisions are an immutable full forensic ledger."** No. Subject to drift, retention/GC, and lack runtime coverage.

**"Deleted Pod means no evidence or consequences remain."** No. Historical logs/registry/CI/IAM/DB and side effects persist.

**"Kubernetes Event `Pulled` proves image signature verification."** No. Image pull lifecycle differs from signing trust.

**"Kubernetes Audit `pods/exec` logs all shell commands."** Not automatically. Requires dedicated process/session telemetry.

**"`cosign verify` PASS proves the running app won't suffer RCE."** No. Still requires Pod security, IAM, network, and runtime monitoring.

**"Deleting an image from the registry makes all Pods running it vanish."** No. Registries, caches, and runtime containers have separate lifecycles.

**"A new Fargate/Cloud Run revision stops all old tasks immediately."** Not by default. Requires traffic/task/revision readback.

**"Without host-root access in serverless, investigation is impossible."** No. Use provider APIs/audits/runtime identities/revision logs and support.

**"No additional runtime events means the attacker did nothing."** No. Sensor coverage, drops, and time windows have limits.

**"Can join on SIEM ingestion timestamp instead of event time."** Insufficient. Events can arrive late after Pod replacement.

**"When `matchCount=2`, picking the newest record is correct."** No. Keep `AMBIGUOUS` until evidence resolves it.

**"Rolling back to an old image is always safe."** No. Old versions may harbor CVEs or break DB/signing policies.

**"Deleting the Pod right away is the best preservation."** No. It can destroy overlay/runtime evidence; balance containment and preservation.

**"Just sign images and skip admission/runtime scanning."** No. Supply chain is only one layer of DevSecOps.

**"After updating a tag, no need to check runtime `imageID`."** No. Runtime truth proves the patch actually took effect.

## 34. Review Questions and Answers

1. **How do tags and digests differ?**  
   A tag is a mutable reference; a digest identifies exact OCI object bytes.
2. **How do OCI image indexes and manifests differ?**  
   An index references platform manifests; a manifest references config/layers.
3. **Why can a CI index digest differ from a runtime digest?**  
   The runtime typically selects a platform manifest from the index; verify membership.
4. **Can an image config digest replace a manifest digest?**  
   No; it is a separate blob with its own media type and role.
5. **Does a digest prove who built an artifact?**  
   No; trusted provenance, signing identity, and policy verification are required.
6. **Which attestation fields must be verified?**  
   Subject digest, predicate/schema, builder/source/materials, signer trust, and policy.
7. **Does an SBOM replace provenance?**  
   No; SBOM focuses on components, whereas provenance documents build origin and process.
8. **What if a signature is valid yet the CI signer is suspected compromised?**  
   Hold risk as `UNKNOWN`/`SUSPECT`, examine compromise window, rotate keys, and check source/build evidence.
9. **Can you query a current tag to confirm what artifact ran yesterday?**  
   No; historical `imageID`s/registry audit logs are needed.
10. **How does Pod UID differ from Pod name?**  
    UID binds to one API object lifetime; names can be reused.
11. **Does a container restart change Pod UID?**  
    Not necessarily; however, container ID normally changes.
12. **What should be used to join runtime events?**  
    Cluster identity, full container ID, Pod UID, and event occurred time.
13. **In a multi-container Pod, which digest must be checked?**  
    The digest of the container producing the event, including init/sidecars/ephemerals.
14. **Owner chain of a Deployment Pod?**  
    Pod → ReplicaSet → Deployment.
15. **Owner chain of a CronJob Pod?**  
    Pod → Job → CronJob when the Job was spawned by the CronJob.
16. **Can `ownerReferences` identify the on-call engineer?**  
    No; requires a trusted service catalog/release mapping.
17. **Does Helm history capture full runtime `imageID`s?**  
    No; it mainly reflects release metadata.
18. **Does GitOps sync success guarantee all Pods run the new image?**  
    No; requires rollout/traffic/`imageID` readback.
19. **Where do you find `imageID` if the Pod was already deleted?**  
    Historical Pod/CRI/telemetry snapshots and CI/registry mappings if retained.
20. **How do Kubernetes Events and Audits differ?**  
    Events describe resource lifecycle; Audits record API requests per audit policy.
21. **Does Kubernetes Audit `pods/exec` capture every command?**  
    Not automatically.
22. **Do build, push, sign, deploy, and start share the same timestamp?**  
    No; record each milestone in UTC.
23. **How do late-arriving events affect correlation?**  
    Must join by occurred time, not SIEM ingestion time.
24. **What if only a short container ID exists without the full ID?**  
    Gather more evidence, keep status `PARTIAL`/`AMBIGUOUS`.
25. **Does overwriting a registry tag automatically switch running Pods' images?**  
    Not by default; running containers continue executing their already-pulled image.
26. **How must multi-arch CVEs be evaluated?**  
    Resolve index/platform manifests, SBOM/scanner findings, and runtime nodes/platforms.
27. **Why investigate already-finished Jobs?**  
    Data/IAM side effects can persist long after Pod deletion.
28. **Who owns image trust in serverless containers?**  
    Customer/Release/Security per product contract; provider manages the host within service scope.
29. **When can an affected digest be declared eradicated?**  
    After readback across all active workloads/tasks/revisions/traffic in scope.
30. **Should you roll back without reviewing DB schema compatibility?**  
    No; requires data/service owners and a recovery plan.
31. **Can missing evidence be marked `VERIFIED`?**  
    No; mark `PARTIAL`/`UNKNOWN`/`CONFLICT` with a next action.
32. **Key controls against tag mutation?**  
    Digest pinning, registry IAM/immutability/audit, and signing/provenance gates.
33. **How should raw evidence be protected?**  
    Secure store/ACL, provenance/hash/custody as needed, redacted copies in tickets.
34. **Who approves production-impacting containment?**  
    Incident Commander/authorized owner per runbook.
35. **What is the goal of the trace chain?**  
    Verify the exact artifact built/released/executed where and when, blast radius, owner, and clean recovery state.

## 35. Official References

Verify against the **exact versions** of Kubernetes, container runtime, registry, CLI, and trust policies in use; field names/signing formats can evolve.

### 35.1. OCI Images and Registries

- [OCI Image Specification](https://github.com/opencontainers/image-spec) — Index, manifest, config, and layer digests.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — Registry/manifest APIs.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — Tags, digests, `imagePullPolicy`.
- [Kubernetes — Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/) — Kubelet/CRI.
- [Docker — Image Inspect](https://docs.docker.com/reference/cli/docker/image/inspect/) — Local image metadata.
- [Skopeo](https://github.com/containers/skopeo) — Read OCI image metadata per authorization.

### 35.2. Provenance, Signing, SBOM

- [SLSA Framework](https://slsa.dev/) — Supply-chain assurance.
- [SLSA Provenance v1](https://slsa.dev/spec/v1.0/provenance) — Builder, materials, subject.
- [in-toto Attestation](https://github.com/in-toto/attestation) — Predicate statements and DSSE.
- [Sigstore Documentation](https://docs.sigstore.dev/) — Artifact signing/verification.
- [Cosign Verification](https://docs.sigstore.dev/cosign/verifying/verify/) — Signature policies/CLI.
- [SPDX](https://spdx.dev/) — Software Bill of Materials.
- [CycloneDX](https://cyclonedx.org/) — SBOM metadata.

### 35.3. Kubernetes and Deployment History

- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod UID and container statuses.
- [Kubernetes — Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/) — `ownerReferences`.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Rollouts/ReplicaSets.
- [Kubernetes — Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/) — Job lifecycle.
- [Kubernetes — CronJobs](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/) — Scheduling/batch.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit events.
- [Kubernetes — Events API](https://kubernetes.io/docs/reference/kubernetes-api/cluster-resources/event-v1/) — Object lifecycle Events.
- [Helm — History](https://helm.sh/docs/helm/helm_history/) — Helm revision metadata.

### 35.4. Runtime Detection, IR, and Shared Responsibility

- [Falco Documentation](https://falco.org/docs/) — Runtime detection rules/events.
- [Tetragon Documentation](https://tetragon.io/docs/) — Kernel/process observability.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/) — Correlation attributes.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — Application Container Security Guide.
- [NIST SP 800-61](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — Incident response guidance.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — Defense in depth.

## 36. Capstone Exercise and Conclusion

**Exercise:** pick a scenario involving tag overwrite, compromised signer, multi-arch CVE, or an old revision still serving traffic. Using **synthetic JSON data or a read-authorized environment**, complete this worksheet:

```text
Incident ID / severity / commander: ...
Raw event source + eventTime/ingestTime UTC: ...
Cluster/namespace/Pod UID or managed task/revision: ...
Full container ID + app/init/sidecar name: ...
Container start/stop + raw runtime imageID: ...
Declared reference + index/manifest/config digest type: ...
Verified OCI index membership: ...
Registry push/tag/delete audit event IDs: ...
Source commit + CI build run + builder identity: ...
Provenance subject/predicate + signature/trust policy: ...
SBOM/CVE affected artifact and platform: ...
Deployment/ReplicaSet/Job/CronJob UIDs or revision/traffic: ...
Historical/active affected workloads: ...
OwnerAtEventTime + current verified on-call route: ...
IAM/secrets/network/data impact evidence: ...
Containment/approval/changeId/time: ...
Evidence store refs, redaction and custody: ...
Clean rebuild/release + rollback compatibility: ...
Post-recovery runtime digest and traffic readback: ...
Remaining gaps + VERIFIED/PARTIAL/UNKNOWN/CONFLICT: ...
```

**Passing criteria:** identify the **exact container instance, exact digest type, exact build/approval chain, and exact rollout history at incident time**, state owners/impact, demonstrate clean recovery, or explicitly document unverifiable gaps. Never run suspected infected images, delete Pods/registry artifacts, or modify production just to complete the lab.

**Key takeaway:** *Never let a current tag substitute for the executed image, never let a signature substitute for verifying builder/source, and never let a new Deployment template substitute for historical runtime `imageID`.* An incident-ready DevSecOps chain ties together **OCI digest + provenance/trust + CI/registry audit + deployment/Pod UID/`containerID` + event time + verified owner**, preserves evidence, and confirms recovery via actual running artifacts.
