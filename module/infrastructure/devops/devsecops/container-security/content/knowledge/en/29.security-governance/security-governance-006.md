# Policy Versioning Alongside Audit Evidence

An organization may declare that "every production container must run non-root, use signed images, apply seccomp, and hold no special privileges." Yet six months later, an audit question is harder than finding a YAML file: **which policy was active on deployment day, which version evaluated which workload, who approved the exception, what did the controller allow or deny, and where is the intact evidence?** A "PASS" screenshot or a single Git commit cannot reconstruct the full decision.

The lesson **"Policy Versioning Alongside Audit Evidence"** belongs to the **Security Governance** chapter of module `DEVSECOPS_CONTAINER_SECURITY`. The module builds end-to-end container security across build, distribution, and runtime: image design, vulnerability/SBOM scanning, registries, Linux privileges, secrets, Kubernetes/Pod policies, runtime monitoring, and incident response. This lesson turns those controls into a **system of versioned policies, accountable owners, traceable evidence, retention limits, exceptions, and controlled change workflows**.

**Core message:** verification is not merely "this rule PASSES today," but proving an unbroken chain: **requirement → policy → approved version → actual deployment → decision on exact target → inspection/runtime evidence → exception/remediation → state at time T**. Evidence must preserve integrity, source authenticity, completeness, timeliness, and scope. Every missing link must be marked `UNKNOWN`, never turned into a default safe verdict.

Example paths, digests, accounts, clusters, and policy IDs use synthetic data or placeholders. Labs use only a **learner-owned sandbox Git repository**, synthetic log samples, Secret-free manifests, and **read-only or dry-run** Docker/Kubernetes commands where authorized. Never modify production admission, audit configurations, RBAC, registries, or nodes; never access Secret payloads or others' kubeconfigs, and never alter any real policy to complete exercises. Illustrative Git/JSON write operations belong solely to your sandbox, never to project files.

## Learning Objectives

After this lesson, learners can:

1. Distinguish requirement/control, policy specification, implementation, rule, release version, policy decision, audit record, and evidence package.
2. Design a container security policy catalog with IDs, owners, scope, severity, lifecycle states, change history, and exceptions.
3. Manage policy-as-code via Git reviews, immutable release identifiers, artifact digests, approvals, test fixtures, signing, and promotion.
4. Link policy versions to image digests/SBOMs/scans/provenance, Pod UIDs, Kubernetes audit events, admission controllers, and runtime evidence.
5. Avoid confusing Git SHAs, semantic versions, Kubernetes `metadata.resourceVersion`, image digests, Pod Security Standards versions, and policy bundle digests.
6. Distinguish **admission decision logs**, **Kubernetes audit logs**, **CI evidence**, and **runtime telemetry**, knowing what each source can prove.
7. Establish evidence manifests, hashing/signing, retention, access controls, chain of custody, and handling of log/evidence gaps.
8. Govern policy exceptions by scope, risk acceptance, approvers, compensating controls, expiration, and renewal.
9. Assess drift/rollbacks and reconstruct **policy effective at time T**, never using today's configuration to assert the past.
10. Practice safe labs and build checklists for traceability, testing, incident response, and audit readiness.

## 1. Why Does Container Security Need Versioned Policy Governance?

### 1.1. Containers Change Fast, and Policies Change Too

A workload may be recreated dozens of times a day; `repo:release` can point to a new digest; Kubernetes controllers generate fresh Pod UIDs; nodes update kernels/CRIs; admission webhooks upgrade; scan databases add new CVEs; exceptions expire. A report listing only "current policy" cannot answer whether **release X on day T actually complied with the policy active at T**.

### 1.2. Problems When Versioning Is Absent

- New policies reject legacy apps without a migration or exception plan.
- Reviewers approve a PR, yet the deployed policy artifact differs from the approved commit.
- A namespace runs `enforce=baseline` while dashboards report `restricted`.
- Registry scan PASSES, yet the node's image has a different child digest or scanned against an outdated DB.
- An admission controller goes offline and fails open, allowing noncompliant Pods while dashboards still read "rules healthy."
- An audit log records `allow` without a policy version, failing to distinguish "policy approved" from "webhook never called."
- A three-month-old exception lingers because it lacks expiration and ownership.
- Logs rotated before audit day; only a screenshot remains with no traceable source.

### 1.3. Governance Goals

**Correctness:** policies reflect approved risk/controls. **Feasibility:** tested against real workloads without breaking SLOs. **Integrity:** artifacts cannot change post-approval. **Enforceability:** enforced at the right points with clear failure behavior. **Traceability:** decisions and evidence bind to exact policy versions and resources. **Accountability:** clear owners, approvers, exceptions, and retention.

### 1.4. What to Avoid

Never chase "100% compliance" by deleting findings, disabling rules, merging `UNKNOWN` into `PASS`, or saving self-attested `PASS` files from the audited team without verifying sources. Pretty dashboards do not replace an evidence chain.

## 2. From Governance Requirements to Enforced Decisions

### 2.1. Standard Concepts

| Component | Example | Function |
| --- | --- | --- |
| **Requirement** | Production workloads must minimize Linux privileges | Governance/risk/security mandate |
| **Control** | Non-root containers, seccomp, drop ALL, no `privileged` | Control design |
| **Policy ID** | `CTR-PRIV-001` | Durable rule identifier |
| **Policy implementation** | Rego, CEL, Kyverno, PSA label, CI rule | Checking code/engine config |
| **Policy release** | `ctr-policy-v2.3.1` + SHA-256 | Approved immutable packaged version |
| **Policy deployment** | Which release each engine/namespace/webhook runs | Actual deployment state |
| **Decision** | `allow`/`deny`/`warn`/`audit`/`not-evaluated` | Result for a specific object/context |
| **Resource identity** | Pod UID, Deployment revision, image digest | Evaluated target object |
| **Evidence** | Signed decision logs, audit events, test outputs, runtime state | Proof supporting audits |
| **Exception** | `EXC-2026-014` for a specific workload | Time-bound risk acceptance; does not delete control |

### 2.2. From "Policy PASS" to an Auditable Assertion

An auditable statement should follow this structure:

> "For image digest D, Pod UID P in namespace N, admission request A at UTC T was evaluated by policy release R, rule `CTR-PRIV-001`, decision `deny` because container C lacked `capabilities.drop: ALL`; the original log has evidence ID E and hash H."

Having only "namespace N compliant" cannot tell which source backed it, at what timestamp, or whether init/sidecar containers were covered.

### 2.3. Policy-as-Code Is a Tool, Not All of Governance

Git reviews check source; admission checks workload declarations; kernel/runtime enforce seccomp, mounts, and capabilities; scanners inspect images/packages; audit/telemetry provide operational evidence. Each layer has its own version and owner and must link via metadata. Valid Rego code on a fail-open webhook proves no Pod was blocked.

## 3. Container Policy Catalog to Manage

### 3.1. Grouping Controls by Lifecycle

| Group | Example Control | Primary Enforcement Point | Evidence |
| --- | --- | --- | --- |
| Source/build | Branch protection, trusted builders, pinned dependencies | SCM/CI | PR approvals, build provenance, CI runs |
| Image | Base image, non-root `USER`, minimal packages | Build/CI | Build manifests, SBOMs, image digests |
| Vulnerability | Severity/exploitability thresholds, fixed-by SLAs | Scanner/promotion | Scan reports bound to child digests, DB timestamps |
| Supply chain | Signatures, provenance, trusted registries | Registry/admission | Signed attestations, verification decisions |
| Pod privileges | Non-root, seccomp, capabilities, host namespaces | PSA/VAP/Kyverno/Gatekeeper + runtime | Admission events, Pod specs, kernel status |
| Secrets/identity | Least-privilege SA, no implicit tokens, external secrets | RBAC/admission/secret manager | Binding history, API audits, Secret access metadata |
| Networking | Default deny, least-privilege egress, DNS, ingress | `NetworkPolicy`/CNI/gateway | Policy versions, flow verdicts, configs |
| Node/host | Kernel/runtime patches, OS hardening, agent coverage | Node platform/EDR | Node image/patch versions, agent evidence |
| Runtime/IR | Process/file/network anomalies, event triage | Falco/EDR/SIEM/on-call | Alert IDs, triage decisions, evidence custody |
| Audit governance | Retention, immutable storage, access control, integrity checks | Logging/SIEM/storage | Policy revisions, export hashes, access logs |

### 3.2. One Control Can Have Multiple Implementations

For example, `CTR-PRIV-001` ("no privileged"):

- Docker/Compose review: no `privileged: true`.
- Kubernetes admission: reject `securityContext.privileged: true`.
- Runtime: observe capabilities/host mounts/CRI metadata within scope.
- Audit: record admission denials and monitor drift on running Pods.

Implementations must link back to the **same control ID** while keeping separate releases/versions; never equate one CI rule `PASS` with all layers passing.

### 3.3. Minimum Catalog Entry

~~~yaml
# Sample policy catalog record; not a Kubernetes API object.
id: CTR-PRIV-001
title: Block privileged application containers
description: Production application containers must not be privileged
owner: platform-security
control_family: runtime-privilege
risk_level: high
scope:
  environments: [production]
  operating_systems: [linux]
enforcement:
  stage: admission
  mode: enforce
tests:
  positive_fixture: allowed-pod.json
  negative_fixture: privileged-pod.json
evidence:
  required: [approval, policy-artifact, admission-decision, runtime-coverage]
exception_policy: time-bound-approval-required
status: active
~~~

This schema is an **illustrative design**, not an official OPA/Kubernetes schema. Real systems require schema validation, versioning, and keeping owner/exception catalogs isolated from workload-supplied inputs.

## 4. Six "Versions" Commonly Confused

| Type | Example | What It Means | What It Does Not Prove |
| --- | --- | --- | --- |
| Git commit | `e3f4…` | Repository content snapshot | Deployed artifact actually came from that snapshot |
| Release tag | `policy-v2.3.1` | Release label, optionally SemVer | Not immutable if Git/tag protections are weak |
| Artifact SHA-256 | `sha256:<64 hex>` | Exact bytes of the policy bundle | Authorship/trust or whether the engine loaded it |
| Engine/policy package revision | `bundleRevision=…` | Version the engine reports running | Per-request evaluation outcome |
| Kubernetes `metadata.resourceVersion` | `"108493"` | Optimistic-concurrency token for an object | Business policy release or immutable policy history |
| Kubernetes Pod Security version | `enforce-version=v1.3x` | Pinned PSS check version supported by cluster | Custom admission rules or org rootfs policies |

Additionally, **image digest** identifies image/index/child content, not a policy release. **Audit event ID** identifies a request/response event, not a rule version. **Vulnerability DB timestamp** reflects scanner knowledge at scan time, not an image release.

### 4.1. SemVer and Compatibility Changes

An internal `MAJOR.MINOR.PATCH` convention:

- **MAJOR:** breaking changes or major scope/enforcement shifts (e.g., switching to default deny).
- **MINOR:** new rules or expanded coverage with a migration plan.
- **PATCH:** bug/doc/test fixes preserving stated semantics, or minor policy fixes.

This is an **internal policy-as-code convention**, not a mandatory OPA/PSA standard. Any change that can flip `allow`/`deny` outcomes demands impact analysis, even for a `PATCH` bump.

### 4.2. `latest` Is Not Historical Truth

If a PSA namespace uses `pod-security.kubernetes.io/enforce-version: latest`, enforcement semantics can shift upon control-plane upgrades. To reconstruct decisions pre/post-upgrade, store cluster version, effective PSS version, and namespace labels at each timestamp. For policy releases, avoid mutable `latest` as a source of truth.

### 4.3. Policy Releases Need Separate Hashes

Separate `sourceCommit`, `bundleDigest`, `testReportDigest`, and `approvalRecordId`. These objects have distinct bytes; never collapse them into a single "version hash." Bundle builds may add generated artifacts or tool metadata; linking source to output requires provenance.

## 5. Policy Lifecycle: Design, Review, Release, Enforcement, Retirement

### 5.1. Suggested State Machine

~~~mermaid
flowchart LR
  D["Draft / Threat model"] --> R["Peer review + security review"]
  R --> T["Schema + unit + negative tests"]
  T --> A["Approval"]
  A --> S["Signed immutable release"]
  S --> C["Canary in audit/warn mode"]
  C --> E["Enforce + verify runtime"]
  E --> M["Monitor + evidence + exceptions"]
  M -->|change request| D
  M -->|retirement plan| X["Retired / archived"]
  C -->|unexpected rejects| Q["Rollback decision + review"]
  Q --> D
~~~

A policy must never jump straight from an unreviewed pull request to production simply because its YAML applies cleanly. Verify **release gates**, rollback paths, and side effects: webhook latency, API availability, fail-open/fail-closed behavior, namespace selectors, and policy conflicts.

### 5.2. Change Request Schema

| Field | Example |
| --- | --- |
| Change ID | `POL-CHG-2026-0042` |
| Requirement/control IDs | `CTR-PRIV-001`, `CTR-IMG-002` |
| Previous → target release | `2.3.0 → 2.4.0` |
| What changed | Enforce drop ALL on init containers |
| Why | Detection gap from runtime audit |
| Risk if applied | Some init containers may fail to start |
| Risk if not applied | Privileges retained outside main app process |
| Impacted scope | Namespaces/workloads/node pools/OSes |
| Tests and evidence | Unit fixtures, server dry-run, canary, admission metrics |
| Rollback | Prior signed bundle digest and owner |
| Approvers | Control owner + platform/SRE as required |
| Rollout plan | Monitor/audit → canary → enforce |
| Exception/migration | Explicit affected workloads, ticket, expiry |

### 5.3. Reviews Look Beyond Code

Reviewers must verify:

1. Underlying requirement/risk and which attacker action is constrained.
2. Rule scope: namespace selectors, `CREATE`/`UPDATE` operations, Pod vs. template, OS/arch, resource kinds/subresources.
3. Input schema and missing/null handling; fail-closed vs. fail-open.
4. Negative fixtures catching bypasses, not only positive fixtures.
5. Policy engine permissions and data trust sources; no self-declared `PASS`.
6. Performance/availability, webhook timeouts/`failurePolicy`.
7. Logging/decision IDs, evidence retention, and sensitive data exposure.
8. Rollback behavior and approved policy exceptions.

### 5.4. Two Layers of Approval

**Content approval** checks whether the rule fits the risk and scope. **Deployment approval** checks rollout timing, change windows, SLOs, and rollback readiness. A merged PR alone does not prove the live cluster runs that version; check deployment records, controller readiness, and observed policy revisions.

### 5.5. Immutable and Signed Releases

Recommended flow:

~~~text
Reviewed commit
  -> validated schema/unit tests
  -> deterministic build of policy bundle
  -> SHA-256 hash of bundle
  -> signed attestation (source commit, build tool, approver, test report)
  -> publish to immutable artifact repository
  -> approve promotion by digest
  -> deploy canary by digest
  -> verify engine loaded exact digest/revision
  -> enable enforce and record effective-from timestamp
~~~

SHA-256 verifies byte-level integrity; **signatures verified against a trust policy** establish origin/trust identity. Signatures do not prove policy logic is sound, so test reviews remain mandatory.

## 6. Architecture Linking Policies and Evidence

~~~mermaid
flowchart TD
  REQ["Control catalog / requirement ID"] --> SRC["Policy-as-code Git commit"]
  SRC --> CI["Tests + review + policy bundle"]
  CI --> ART["Immutable signed bundle digest"]
  ART --> ENF["Deployed enforcement engine + revision"]
  WORK["Workload declaration + image digest"] --> ENF
  ENF --> DEC["Decision allow / deny / warn / error"]
  DEC --> AUD["Audit or decision event + request identity"]
  WORK --> RUN["Runtime process / node / image evidence"]
  AUD --> EV["Evidence collector + metadata + hash"]
  RUN --> EV
  ART --> EV
  EV --> STORE["Controlled evidence store / retention"]
  STORE --> AUDITOR["Audit package / as-of-time reconstruction"]
  EXC["Time-bound exception approval"] --> ENF
  EXC --> EV
~~~

### 6.1. Trust Boundaries

Policy sources reside in branch-protected source control. Release builders use isolated identities/credentials. Admission engines hold read access to bundles/cluster resources needed—**never** default admin or Secret-edit privileges. Evidence collectors hold scoped read-only access and write-only/append-only access to evidence stores where feasible. Auditors read appropriately redacted data. Never let workloads write `approved=true` and have engines trust it.

### 6.2. Three Data Planes to Keep Separate

- **Control plane:** policy declarations/releases, admission configs, namespace labels.
- **Decision plane:** request/bundle evaluations, allow/deny/error outcomes, rule IDs.
- **Evidence plane:** immutable logs, artifact hashes, runtime observations, approval/exception records.

A log event does not replace a control implementation; a policy artifact does not replace decision evidence.

### 6.3. Mapping Controls to Workloads and Evidence

Example for control `CTR-ROOTFS-003`:

~~~text
Requirement: Linux app container root filesystem must be read-only
Policy release: ctr-bundle-v2.4.0; digest sha256:<POLICY_BUNDLE>
Implementation: custom admission rule (not built-in PSS Restricted)
Resource: Pod UID <POD_UID>, container app
Admission request: auditID <AUDIT_ID> at UTC <TIME>
Decision: allow, fields passed
Runtime evidence: readOnlyRootFilesystem declared + mount evidence + write negative test
Exception: none
Evidence: EV-001/EV-002; original hash and collector identity
Scope: Linux amd64 node pool <POOL>, image digest sha256:<IMAGE>
Limitation: ARM/Windows not tested; all other containers separately checked
~~~

Never write "read-only rootfs checked by PSS Restricted" because upstream PSS does not require this field. Always map rules to the actual enforcing engine, and claim runtime compliance only with runtime evidence.

## 7. Five Evidence Groups and Their Strength

### 7.1. Design and Approval Evidence

Control catalogs, threat models, policy sources/releases, PR approvals, change tickets, and exception approvals. They prove **intent and approval**, not that workloads obeyed.

### 7.2. Configuration/Deployment Evidence

Namespace labels, admission webhooks/VAP/OPA bundle revisions, Docker daemon settings, Pod/Deployment manifests, `NetworkPolicy`/PSA configs, and current `resourceVersion`. They prove declared/deployed configuration at a moment in time, not that requests traversed the engine or kernel enforcement.

### 7.3. Decision Evidence

Admission decision logs, CI gate results, scanner evaluations, signature verification events, and Kubernetes audit events (per audit policy). Record **decision input identity**, policy release/version, result, request ID, and response status. Distinguish admission denials from RBAC denials or image pull failures.

### 7.4. Runtime Evidence

Pod/container IDs, node OS/arch/CRI, `imageID`/digest mappings, `/proc/self/status` seccomp/capability states, `mountinfo`, runtime security alerts, egress flow verdicts, and application logs. Runtime data validates effective enforcement yet still needs scope, trusted collection, and boundaries; one process does not represent the entire Pod/fleet.

### 7.5. Integrity and Operational Evidence

Hashes/signatures/evidence manifests, UTC timestamps, collector identities, secure storage, audit access trails, and retention/legal holds. Hashes prove files **did not change since hashing**, not that the initial event was genuine. Audit evidence gains value when collected from independent systems with verified origins and tamper protection.

### 7.6. Source-to-Claim Matrix

| Source | Supports Claiming | Insufficient to Claim |
| --- | --- | --- |
| Git PR + commit | Rule written/reviewed in source | Production engine runs that rule |
| Signed bundle | Artifact bytes carry verified signer/trust identity | Runtime policy operates or logic is sound |
| Deployment/controller status | Bundle configured/ready per reporting | Every request was enforced |
| Admission decision | Specific request allowed/denied by engine | Container actually ran and kernel profile took effect |
| Kubernetes audit | API request/response identity/result per policy | Every syscall/file write inside container |
| Pod manifest | Desired configuration state | Effective kernel/file mount behavior |
| Runtime telemetry | Actual process/mount/IO/network in observed scope | Valid approvals/exceptions or cluster-wide compliance |
| CI scan/SBOM | Findings/inventory on digest per scanner capability | Zero exploits or CVE-free host kernel |
| Evidence hash | File unchanged since hashing | Original source/log accuracy |

### 7.7. "No Logs" Does Not Mean "No Violations"

If audit policy records only `Metadata` for certain resources, a `get secrets` won't log a body; if a collector disconnects, decision logs vanish; if a runtime agent supports only Linux amd64, Windows/arm64 lacks telemetry. Always record **coverage gaps** with owners and time windows.

## 8. Identifying Objects to Re-Audit the Exact Same Event

### 8.1. Workloads and Containers

Store cluster ID, namespace, Pod **UID**, `ownerReferences`/Deployment revision, container name/`containerID`, node, and image digest. Pod names get reused; mutable tags do not pin contents. For multi-arch image indexes, record root index digest and selected child digest where verifiable.

### 8.2. Policy Identity

At minimum: `controlId`, `policyId`, `policyRelease`, `bundleDigest`, `engineId`, `engineRevision`, `effectiveFromUTC`, and `evaluationMode`. Never replace `bundleDigest` with a Git branch name or `resourceVersion`.

### 8.3. Request/Decision Identity

Kubernetes audit events include `auditID`, `stage`, `user`, `sourceIPs`, `verb`, `requestURI`, `objectRef`, and `responseStatus` per audit level/policy. Admission engines/vendors may emit their own decision/request IDs. These two IDs **are not automatically identical**; link via audit annotations or correlation fields where supported, noting uncertainty when correlation is ambiguous.

### 8.4. Time

Record at least UTC event time, server receive/response time, policy deployment effective-from/effective-to, and node time offset if known. When checking "which policy applied at 10:02," use when the engine loaded and enforced the policy—not PR merge time—accounting for asynchronous rolling propagation windows.

### 8.5. Identity

Record human/CI actor, service account, workload/cloud principal, signer identity, approver, and collector identity at minimal necessary scope. Never embed tokens/private keys in evidence. Usernames or IPs alone do not prove actors: require authentication context and protected logs.

## 9. Kubernetes: Audit Policy, Admission Policy, and Pod Security Policy Are Not the Same

### 9.1. Three Easily Confused Concepts

**Kubernetes audit policy** configures what level of events the API server logs. **Admission policy** decides whether a request is accepted/rejected after authentication/authorization and matching admission steps. **Pod Security Standards (PSS)** define Baseline/Restricted/Privileged profiles; **Pod Security Admission (PSA)** is the built-in component applying them via namespace labels.

The legacy `PodSecurityPolicy` API was deprecated and removed in Kubernetes v1.25; never use it on modern clusters. Use PSA/`ValidatingAdmissionPolicy`/Kyverno/Gatekeeper or appropriate mechanisms by version and policy catalog.

### 9.2. Kubernetes Audit Levels

| Level | Representative Content | Considerations |
| --- | --- | --- |
| `None` | Skips matching audit events | Never infer no request occurred |
| `Metadata` | Request metadata (actor, verb, resource, response...) | Useful, lower payload exposure |
| `Request` | Metadata + request body if present and captured | May expose sensitive data |
| `RequestResponse` | Metadata + request/response bodies | High Secret/data leak risk, high cost |

Audit levels/stages follow the **`kube-apiserver` policy**, not an ordinary Namespace YAML. Managed clusters may expose only export/provider controls; do not assume permission to read/edit audit backends.

### 9.3. Sample Audit Policy for Reading Comprehension (Do Not Apply to Clusters)

~~~yaml
# Academic example; do not replace existing audit policies.
apiVersion: audit.k8s.io/v1
kind: Policy
omitStages:
  - RequestReceived
rules:
  # Avoid logging Secret bodies.
  - level: Metadata
    resources:
      - group: ""
        resources: ["secrets"]
  # Log metadata for workload and authorization changes.
  - level: Metadata
    verbs: ["create", "update", "patch", "delete"]
    resources:
      - group: ""
        resources: ["pods", "serviceaccounts"]
      - group: "rbac.authorization.k8s.io"
        resources: ["roles", "rolebindings", "clusterroles", "clusterrolebindings"]
  # Catch-all rule reduces coverage blind spots; requires tuning/retention.
  - level: Metadata
~~~

Rules match in order; real policies must be designed by platform owners balancing coverage, performance, and privacy. Even `Metadata` can reveal internal resource names and identities; restrict evidence-store access.

### 9.4. PSA Modes and Version Pinning

~~~yaml
# Illustrative namespace metadata labels; DO NOT apply to production.
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.30
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.30
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.30
~~~

`v1.30` is merely an example supported cluster version; never copy blindly to another cluster. `enforce` blocks violating Pods per PSA; `warn` warns and `audit` records annotations/signals without denying. Namespace mode or exemption changes must be versioned, reviewed, and logged.

### 9.5. One Policy Layer Can PASS While Another FAILS

PSA Restricted does not require `readOnlyRootFilesystem: true` by default; custom policies may mandate it. A Pod can pass PSA yet fail custom admission, or pass admission yet fail runtime seccomp due to node config. Reports must name each engine/control version rather than a vague `K8s policy PASS`.

### 9.6. Decision Failure vs. Rejection

Distinguish:

- **Policy deny:** engine evaluated and returned violation reason.
- **Failure/timeout:** engine returned no decision; `failurePolicy` may `Fail` or `Ignore` depending on webhook config.
- **Not evaluated:** selector/exemption/policy scope didn't match, or request bypassed path.
- **RBAC unauthorized:** API server rejected for lack of permissions, not a policy denial.
- **Runtime failure:** admission allowed, yet Pod hit `ImagePullBackOff`, kernel/CRI error, or app crash.

An `HTTP 200` in audit logs does not prove every policy engine evaluated and approved; verify engine logs/controller evidence per scope.

## 10. Managing Policy Artifacts with Git and Signed Releases

### 10.1. Sample Repository Structure

~~~text
policy-repository/
  controls/
    catalog.yaml
  policies/
    kubernetes/
      privilege.rego
      image-trust.rego
  tests/
    allow-pod.json
    deny-privileged.json
    deny-missing-seccomp.json
  schemas/
    decision-record.schema.json
    policy-catalog.schema.json
  releases/
    release-manifest.yaml
  docs/
    rollout-plan.md
    evidence-privacy.md
~~~

This is an illustrative layout only; **never create directories/files outside the assigned Markdown/YAML deliverables**. Learners may use personal sandboxes for labs described below.

### 10.2. Repository Protection Requirements

- Protected main/release branches, no arbitrary force-pushes.
- Pull requests require independent reviewers and code-owners for sensitive policies.
- CI checks schemas, unit fixtures, negative tests, formatting, dependency versions, and policy regressions.
- CI runners use scoped/short-lived identities; tests never touch production secrets.
- Artifact builds separate signing/promotion rights from developer push rights.
- Never point production directly at raw unreviewed Git branches.
- Protect release tags, deploy by digest, and log applied digests.
- Prevent break-glass abuse via auditing and approval time windows.

### 10.3. Illustrative Release Manifest

~~~yaml
releaseId: ctr-sec-policy-v2.4.0
sourceCommit: "<GIT_COMMIT_SHA>"
policyBundleDigest: "sha256:<BUNDLE_DIGEST>"
bundleMediaType: "application/vnd.example.policy-bundle.v1+tar"
buildProvenanceRef: "attestation:<REFERENCE>"
testReportDigest: "sha256:<TEST_REPORT_DIGEST>"
controlIds:
  - CTR-PRIV-001
  - CTR-IMG-002
  - CTR-ROOTFS-003
approvedBy:
  - security-control-owner
  - platform-release-owner
approvedAtUtc: "2026-12-01T12:00:00Z"
targetEnvironments:
  - production
rollbackReleaseId: ctr-sec-policy-v2.3.1
~~~

Never treat a self-declared `approvedBy` field as proof of approval: verify PR signatures/change approvals and signed artifacts/provenance via trusted systems. Placeholder digests **are not valid hashes** and must never be used as real releases.

### 10.4. Ensuring Reproducibility

Pin policy engine/compiler versions, package dependencies, build args, schemas, and input fixtures. A bundle built from the same commit can differ byte-for-byte if the build is non-deterministic or embeds timestamps; record provenance and compare artifact hashes. Until CI reproducibility is proven, never equate "same source commit" with "identical bytes."

### 10.5. Version Rollback Is a Release Decision

Rolling back to an older signed bundle can restore availability while reopening a gap fixed by the newer release. Workflows must document accepted risk, approver, duration, compensating controls, and a forward-fix plan. Rollbacks must never erase audit logs/approvals or rewrite version history to look "clean."

## 11. Policy Decision Record: Reconcilable Format

### 11.1. Minimum Fields

An ideal decision record contains:

~~~json
{
  "recordType": "policy-decision",
  "eventId": "DEC-2026-0042-0007",
  "eventTimeUtc": "2026-12-01T12:05:43.512Z",
  "clusterId": "demo-cluster",
  "policyId": "CTR-PRIV-001",
  "policyRelease": "ctr-sec-policy-v2.4.0",
  "policyBundleDigest": "sha256:<BUNDLE_DIGEST>",
  "engineId": "admission-policy-engine",
  "engineRevision": "ctr-sec-policy-v2.4.0",
  "mode": "enforce",
  "request": {
    "auditID": "<K8S_AUDIT_ID>",
    "operation": "CREATE",
    "apiVersion": "v1",
    "kind": "Pod",
    "namespace": "payments",
    "name": "api-canary",
    "principal": "system:serviceaccount:ci:deployer"
  },
  "resource": {
    "podUid": null,
    "deploymentRevision": "<REVISION>",
    "imageDigest": "sha256:<IMAGE_DIGEST>"
  },
  "result": "deny",
  "reasonCode": "PRIVILEGED_CONTAINER",
  "evaluationStatus": "completed",
  "matchedExceptions": [],
  "sourceLogEvidenceId": "EV-2026-0042-17"
}
~~~

This is a **normalized instructional schema**, not native Kubernetes/Kyverno/OPA output. For a denied `CREATE` request, no Pod was created so `podUid` can be `null`; never invent a Pod UID. `auditID` must correlate with the API server/engine log rather than assuming every engine supplies it.

### 11.2. Source Record vs. Normalized Record

Keep references to both the **original log** and its hash. Normalized records enable unified queries yet risk parser field loss or misinterpretation. Never delete originals. If a parser turns `"deny"` into `"allow"` or drops `namespace`, catch it via data validation and reconciliation.

### 11.3. Result Taxonomy

States to distinguish:

| Result | Meaning | How to Aggregate |
| --- | --- | --- |
| `allow` | Engine decided to permit a request | `PASS` strictly for the evaluated rule |
| `deny` | Engine rejected per rule | Evidence policy enforced on that request |
| `warn` / `audit` | Detection/warning only | Never count as `deny`/enforce |
| `error` / `timeout` | Evaluation incomplete | Unknown/no decision, per `failurePolicy` |
| `not-evaluated` | Rule skipped or path unmatched | Scope gap, not `PASS` |
| `exception-applied` | Decision relaxed via exception | Must cite exception ID, owner, expiry, control/impact |

### 11.4. Decision Logs Are Sensitive Data

Logs can expose resource names, principals, private registry hosts, namespaces, and paths; some engines log input/patch payloads containing Secrets unless configured otherwise. Retain only required metadata, restrict input logging, redact exports, and follow org PII retention rules.

## 12. Audit Evidence: Completeness, Integrity, and Privacy

### 12.1. Six Quality Criteria

1. **Source authenticity:** logs/evidence originate from trusted systems and verified collectors.
2. **Integrity:** files/artifacts unaltered post-collection, backed by hashes/signatures or immutable storage.
3. **Completeness:** required sources and time windows present with zero unexplained gaps.
4. **Timeliness:** UTC event/collection times, ingestion lag, and time drift recorded.
5. **Reproducibility:** queries/methods/tools/versions/inputs documented to reproduce outcomes given access.
6. **Appropriate confidentiality:** zero exposed tokens/Secret values; proper read ACLs and retention.

### 12.2. Evidence Lifecycle

~~~mermaid
flowchart LR
  C["Collect least-privilege source"] --> N["Normalize + source link"]
  N --> H["Hash/sign manifest + timestamps"]
  H --> S["Encrypted access-controlled retention"]
  S --> V["Independent verifier"]
  V --> A["Audit report with caveats"]
  S --> L["Legal hold / retention decisions"]
  L --> P["Approved disposal and disposition record"]
~~~

### 12.3. Tamper-Evident Differs from Tamper-Proof

Hashing each file inside a signed manifest detects tampering **provided manifests/trust keys stay intact**. WORM/object lock restricts overwrites/deletes as configured, yet cannot prevent all risks (misconfigured retention, compromised admins, pre-ingestion data loss). Enforce account separation, key rotation, access audits, and backups/DR. Never call a file "forensic-proof" merely because it has a SHA-256 hash.

### 12.4. Hashing and Custody

For evidence exported by an authorized collector into a protected folder, generate hashes:

~~~sh
# Linux/macOS IR/auditor workstation; file path is illustrative.
sha256sum ./evidence/admission-decisions.jsonl

# Windows PowerShell:
Get-FileHash -Algorithm SHA256 -LiteralPath .\evidence\admission-decisions.jsonl
~~~

Hashes confirm files did not change after hashing; you still need original bytes, source queries/times, collection tools, collector identities, secure storage, and transfer logs. Never edit original evidence to redact; create a separate redacted copy, hash both, and store an access-controlled mapping.

### 12.5. Retention and Legal Hold

Set retention by data type, risk, and regulations: build/policy releases may need different retention than raw Kubernetes audit logs carrying principals or Secret metadata. Never hardcode one universal year count across all organizations. On incidents/legal holds, suspend deletion per procedure and release holds only with authorized signoff. Post-retention, delete controllably and keep a disposition record.

### 12.6. Data Minimization Rule

Prefer `Metadata` for Kubernetes audits per use case; capture request/response bodies only with justification and controls. Never dump `kubectl get secrets -o yaml`, `/proc/self/environ`, access tokens, private keys, or customer payloads into routine compliance evidence. If evidence captures sensitive data, isolate it, redact audit copies, and rotate compromised credentials.

## 13. Evidence Manifests and Chain of Custody

### 13.1. Why Manifests Matter

A folder holding hundreds of JSON/CSV/log files does not prove which sources were collected, what is missing, which policy applied, or whether anything was edited. An evidence manifest maps sources, timestamps, hashes, tools, collectors, policies/versions, access controls, and scope.

### 13.2. Sample Manifest

~~~yaml
evidencePackageId: EVPKG-2026-0042
scope:
  controlIds: [CTR-PRIV-001, CTR-IMG-002]
  clusterId: prod-cluster-a
  namespaces: [payments]
  fromUtc: "2026-12-01T00:00:00Z"
  toUtc: "2026-12-02T00:00:00Z"
policyRelease:
  releaseId: ctr-sec-policy-v2.4.0
  bundleDigest: "sha256:<POLICY_BUNDLE_DIGEST>"
  deployedRevisionEvidenceId: EV-001
sources:
  - id: EV-001
    kind: policy-engine-status
    filename: policy-status.json
    sha256: "<FULL_HEX_DIGEST>"
    collector: governance-collector
    collectedAtUtc: "2026-12-02T00:10:00Z"
    tool: approved-exporter-v1
    queryRef: "query://approved/effective-revision"
    redacted: true
  - id: EV-002
    kind: kubernetes-audit
    filename: audit-events.jsonl
    sha256: "<FULL_HEX_DIGEST>"
    collector: audit-platform
    collectedAtUtc: "2026-12-02T00:12:00Z"
    tool: approved-audit-exporter-v2
    queryRef: "query://approved/cluster-payments-window"
    redacted: true
gaps:
  - source: windows-runtime-telemetry
    status: NOT_AVAILABLE
    reason: no Windows node in selected scope
    owner: platform-security
custody:
  storeRef: "evidence://restricted/EVPKG-2026-0042"
  retentionClass: approved-security-audit
  accessGroup: restricted-security-auditors
  signedManifestRef: "signature://EVPKG-2026-0042"
~~~

This is an **illustrative schema, not a signed artifact**; placeholder digests/URLs are non-functional. In deployment, validate hash formats, referential integrity, and mandatory fields, and sign manifests using an approved identity. The `gaps` section informs auditors what was uncollected and why; never scrub gaps from reports.

### 13.3. Chain of Custody

| UTC Time | Action | Actor/Identity | Evidence | Verification |
| --- | --- | --- | --- | --- |
| 00:10 | Export | Read-only collector | `EV-001` | Source query and hash |
| 00:12 | Export | Audit platform | `EV-002` | Hash and ingestion time |
| 00:20 | Sign manifest | Security evidence service | `EVPKG-2026-0042` | Signature verification |
| 08:00 | Auditor read | Audit reviewer | Redacted package | Access log |
| Post-retention | Dispose/legal hold | Authorized governance role | Package ref | Disposition/hold record |

Never edit filenames/hashes after signing a manifest. When creating normalized/redacted derivatives, assign a new evidence ID referencing the parent source and a new hash.

### 13.4. Integrity Tests Are Insufficient Without Origin Validation

Suppose an app generates `policy-decision.json` reading `"result":"allow"` and hashes it; the hash checks out yet the evidence lacks a trusted origin. Verify collector account, event source, policy engine identity, timestamp/signature, matching request ID, and independent audit correlation.

## 14. Deployment Tracking: Policy Source Is Not Effective State

### 14.1. Desired → Applied → Effective

Policy in Git can diverge from the running bundle because:

- GitOps sync is incomplete or failed.
- Multi-replica controllers roll out slowly.
- A cluster/namespace uses an exception policy or older version.
- Webhook `failurePolicy`/`namespaceSelector`/operations differ across environments.
- PSA labels were modified by an operator or manual override.
- Admission engines cache rules and propagate with lag.
- Node/kubelet runtime defaults vary when checking Linux conditions.

### 14.2. Bidirectional Audit Traceability

**Forward traceability:** from control release `R`, query where `R` is deployed, which requests it evaluated, which workloads it allowed, and their runtime evidence. **Backward traceability:** from Pod UID/image digest, trace controller revision, decision/audit IDs, policy release, and approval. Both directions are essential; a policy-only dashboard misses unevaluated workloads.

### 14.3. Rollout by Cluster or Node Pool

A policy release needs a target inventory:

~~~text
Policy release ctr-sec-policy-v2.4.0
Cluster A admission engine 1/1 replicas: revision R
Cluster B admission engine 3/4 replicas: revision R, 1 old
Cluster C policy not installed
Namespace payments: enforce for A
Namespace sandbox: audit-only for A
Linux amd64 runtime conformance: PASS in A
Linux arm64 runtime conformance: UNKNOWN
Windows baseline: separate policy, not tested in A
~~~

Never report "global PASS" when one stale replica could return a different decision or an entire cluster lacks the policy. If an engine lacks per-replica revision telemetry, record the gap and verify via deployment/tracing systems.

### 14.4. Label Changes Are Policy Changes Too

If a namespace drops `pod-security.kubernetes.io/enforce` from `restricted` to `baseline`, enforcement changed even if Rego files are untouched. Log namespace object changes, actor, old/new `resourceVersion`, effective PSS version, and approval. Apply the same rigor to mutating/validating webhook selectors and admission `failurePolicy`.

### 14.5. Image and Workload Release Correlation

A Pod referencing `registry.example/app:1.2` could resolve to digest `D1` yesterday and `D2` today. When auditing policy versions, reconcile:

- GitOps Deployment revision/Pod `ownerReferences`.
- Pod UID/`containerID` and node.
- Image reference, `imageID`, resolved immutable digest (root index/child where available).
- SBOM/signature/scan evidence bound to the digest.
- Admission decision request ID/time and deployed policy revision.

An image tag and namespace name cannot reconstruct historical state.

## 15. Querying "Which Policy Was Effective at Time T?"

### 15.1. The Timing Problem

Suppose:

~~~text
09:00Z PR policy v2.4 merged
09:02Z Bundle signed and published
09:05Z Admission replica #1 loaded v2.4
09:06Z Admission replica #2 still v2.3
09:08Z All replicas loaded v2.4
09:09Z Namespace enforcement changed from warn to enforce
09:12Z Pod CREATE request A was accepted
~~~

For a request at **09:06Z**, relying solely on the Git PR merge is wrong. Per-replica decision logs may be needed to know which replica handled it. For 09:12Z, inspect admission path matching, response/decision, and namespace enforce mode. If logs omit engine revision, mark `VERSION_UNCERTAIN` for 09:06Z.

### 15.2. Six-Step Reconstruction

1. Identify the exact request/workload via `auditID`, Pod UID, or resource identity.
2. Determine UTC event time, audit stage, and final response.
3. Retrieve approvals + signed policy releases and effective-from/effective-to windows.
4. Retrieve engine deployment status/replica revisions and exceptions/modes/namespace labels at that time.
5. Inspect original decision logs, rule verdicts, matched scopes, and errors/timeouts.
6. Correlate with image digest/runtime evidence, stating conclusions and unverified items.

### 15.3. Never Treat Current API Objects as Historical Evidence

`kubectl get namespace -o yaml` returns **current state**, not last week's namespace labels. `metadata.resourceVersion` supports concurrency/watches rather than acting as an immutable queryable archive of all past revisions. Rely on GitOps history + Kubernetes audit logs or retained snapshots per retention/accuracy policies.

### 15.4. Audit Timing Differs from Ingestion Timing

SIEMs may ingest logs seconds or minutes post-event; never use ingestion time to determine the active bundle when event timestamps differ. When clock drift is observed, record offsets and uncertainty bounds without altering original timestamps.

### 15.5. Interval Evidence Snapshots

For an audit covering month M, retain:

- Policy release transitions and per-environment effective intervals.
- Namespace/mode/exception change histories.
- Decision log coverage summaries and raw references.
- CI/admission/runtime conformance reports by release/digest.
- Missing-source gaps, collection delays, and open incidents.

An end-of-month snapshot cannot capture mid-month changes.

## 16. Policy Exceptions: Versioned, Specific, and Expiring

### 16.1. Why Exceptions Matter

Legacy apps may need migration time to non-root; sidecars might need `NET_BIND_SERVICE`; init containers may write temp files. If operators edit rules to allowlist an entire namespace with no exception record, audits cannot tell legitimate needs from unauthorized bypasses.

### 16.2. Well-Structured Exception

~~~yaml
exceptionId: EXC-2026-014
controlId: CTR-PRIV-001
policyRelease: ctr-sec-policy-v2.4.0
status: approved
reason: "Temporary migration of legacy init container"
riskOwner: payments-service-owner
approvers:
  - security-control-owner
  - platform-owner
scope:
  cluster: prod-cluster-a
  namespace: payments
  workload: invoices-worker
  containerName: init-permission-fix
  imageDigest: "sha256:<APPROVED_IMAGE>"
allowedDeviation: "CAP_CHOWN only; no privileged or SYS_ADMIN"
compensatingControls:
  - "No external egress"
  - "Runtime alerting for capability use"
  - "Migration to pre-chowned volume"
approvedAtUtc: "2026-12-01T12:00:00Z"
expiresAtUtc: "2026-12-14T12:00:00Z"
renewalRequiresReview: true
evidenceRef: EV-EXC-2026-014
~~~

This is a **governance template**, not a Kubernetes API. Allowing `CAP_CHOWN` requires verifying the engine enforces scope rather than trusting workload-declared attributes. An exception carrying a placeholder digest has zero validity.

### 16.3. Approval Rules

- Risk owner states business rationale and alternatives tried.
- Security owner assesses privilege/data/host blast radius.
- Platform/SRE owner assesses availability and migration plans.
- `expiresAtUtc` and review triggers are mandatory; expires automatically unless renewed via workflow.
- Minimal scope: cluster, namespace, workload/controller, container, image digest, rule ID.
- Exceptions are logged on every invocation with a decision ID, not merely a ticket.
- Emergency break-glass has time bounds, dedicated auditing, and post-approval review.

### 16.4. Do Not "Except Into Compliance"

Never invent exceptions or broaden policies just to show `PASS` for an audit. Report `COMPLIANT_WITH_APPROVED_EXCEPTION` (if used by your framework) alongside residual risk rather than "no findings." Expired or out-of-scope exceptions are **violations**, not permanent privileges.

### 16.5. Versioning Exceptions

Changing an exception's expiration, scope, or allowed deviation must create a new revision/approval while preserving history. Never edit old timestamps in place. When policy releases change, re-verify exception validity—never auto-port across major releases.

## 17. Drift Detection and Reconciliation

### 17.1. Types of Drift

| Drift | Example | What to Reconcile |
| --- | --- | --- |
| Source vs. artifact | Bundle hash differs from build off approved commit | Build provenance/bundle digest |
| Artifact vs. deployed engine | Engine still runs old release | Deployment/controller status |
| Policy scope | Namespace label altered or selector widened | Cluster audit + GitOps expected state |
| Decision behavior | Deny rate drops to 0 due to bypassed webhook | Decision volume vs. API requests |
| Workload state | Running Pod lacks runtime limits despite fixed manifest | Pod status/CRI evidence |
| Image trust | Deployed digest differs from signed release digest | Registry/CRI/GitOps release |
| Exception | Expired exception still matches | Exception catalog + decision logs |
| Evidence pipeline | Collector dropped, audit logs missing window | Ingestion/coverage metrics |

### 17.2. Avoiding False Positives

Multi-replica rollouts temporarily exhibit mixed versions; new releases may reorder volume mounts. Define reasoned, owned grace periods and target windows rather than disabling drift alerts. Measure both **desired version** and **observed applied version**, not just commits.

### 17.3. Responding to Drift

1. Collect current state read-only and audit change events.
2. Verify policy ID/version/mode and affected scope.
3. Assess security impact; preserve evidence before auto-remediating if compromise is suspected.
4. Record change/incident ID and owner.
5. Reconcile via approved GitOps/promotion pipelines or restore signed bundles.
6. Re-verify CI/admission/runtime tests and monitoring post-fix.
7. Document timeline and findings with gaps.

### 17.4. Suggested Metrics

- Coverage: % of clusters/namespaces/workloads within desired policy scope.
- Effective revision coverage: % of engine replicas running approved digests.
- Decision log completeness: share of admitted requests with evaluation records per policy.
- Exception expiry breaches and overdue days.
- Time to detect/reconcile drift.
- Evidence ingestion gaps/failed integrity checks.
- Repeat violations by control ID and owner.

Every metric needs an explicit denominator; "100% policy coverage" is meaningless if agentless clusters or Windows/ARM nodes are silently excluded.

## 18. Binding Policy Versions to SBOMs, Scanners, and Registry Image Trust

### 18.1. Image Evidence Evolves Across Builds and Time

A fixed image digest scanned at two different times with different advisory DBs can yield different findings. Record:

- Image digest/index and child platform digests.
- SBOM digest/format, creation time, and builder/scanner identity.
- Scanner version, vulnerability DB timestamp, and policy threshold.
- Exceptions/VEX/waivers with subject digest and expiry.
- Signature/provenance verification results and trust roots.
- CI run/release record and the policy version issuing the decision.

### 18.2. Example Trace Chain

~~~text
CTRL: CTR-IMG-002 trusted signed images only
Policy release: img-trust-v1.8.0, bundle sha256:<POLICY>
Admission request: auditID <AUDIT_ID>, CREATE Pod
Pod image: registry.example.invalid/payments/api@sha256:<INDEX_DIGEST>
Selected platform: linux/arm64, child sha256:<CHILD_DIGEST>
Signature verification: PASS against trusted issuer identity
SBOM subject: child sha256:<CHILD_DIGEST>
Vulnerability report: scanner vX.Y; DB time UTC; decision PASS with approved exceptions
Result: ALLOW; exception IDs: none
Runtime: Pod UID, node arch, imageID correlation
Evidence store: EVPKG ID, source references, hashes
~~~

Never assume an index signature automatically covers scanning every child; make subject-digest mappings and OS/architecture scanner coverage explicit. An image digest alone tells nothing about which policy decision was active at deploy time.

### 18.3. Never Store SBOM/Scans Keyed Only by Mutable Tags

If a dashboard keys solely on `repo:1.2`, rebuilds/re-pushes attach old evidence to new bytes. Key on immutable digests, platforms, and policy releases; when a tag moves, re-validate and record a fresh decision.

### 18.4. Signed Policy vs. Signed Image

These are **two separate trust objects**. Signing a policy bundle proves policy bytes/producer under policy verification; signing an image proves image bytes/producer. One signature does not validate the other. Provenance/approval/evaluation evidence must join both chains through CI/admission decisions and workload identity.

## 19. Lab A — Inventorying and Comparing Policy Versions Offline

### 19.1. Objective

Build a table of **source commit → policy release → bundle digest → change approval** from synthetic data. Distinguish Git history from live deployment and catch missing approvals or hash mismatches. This lab never touches production containers/clusters/registries.

### 19.2. Preparation

- Git installed, or use the synthetic data below directly if Git is unavailable.
- A **separate authorized sandbox repository**, isolated from company repos and holding zero credentials.
- Sample YAML content provided by the instructor. Never run `git init` inside module paths or production environments.

### 19.3. Sample Data

~~~text
Control ID: CTR-PRIV-001

Change A
  source commit: <COMMIT_A>
  policy release: ctr-sec-policy-v2.3.1
  bundle digest: sha256:<DIGEST_A>
  review: APR-1001 approved
  enforcement: audit in staging

Change B
  source commit: <COMMIT_B>
  policy release: ctr-sec-policy-v2.4.0
  bundle digest: sha256:<DIGEST_B>
  review: APR-1002 approved
  enforcement: production at 2026-12-01T09:08:00Z

Change C
  source commit: <COMMIT_C>
  policy release: ctr-sec-policy-v2.4.1
  bundle digest: sha256:<DIGEST_C>
  review: MISSING
  enforcement: unknown
~~~

`<COMMIT_X>` and `<DIGEST_X>` are placeholders, not valid hashes. Never use as production evidence.

### 19.4. Read-Only Git Inspection Commands (In Sandbox Repo)

~~~sh
git status --short
git log --oneline --decorate --max-count=10
git rev-parse HEAD
git show --stat HEAD
git diff --name-status HEAD~1 HEAD
~~~

Run `git diff HEAD~1 HEAD` only if your sandbox repo has at least two commits. Git read commands **do not** prove a bundle was signed or deployed. If Git is unavailable, analyze the sample table directly.

### 19.5. Tasks

1. For Change C, what evidence is missing prior to release?
2. Can you prove production runs B solely from `git log`?
3. If the bundle digest differs from the digest in the approval record, what is the decision?
4. If release tag `v2.4.0` was moved to a new commit, what evidence detects it?
5. List at least five fields required in a release manifest.
6. Describe how to store signed artifacts and evidence of when the engine actually loaded them.

### 19.6. Expected Conclusions

Change C is ineligible for promotion: missing approval and deployment evidence. Git history supports source traceability only. Bundle digest mismatches require investigation—never edit reports to match. Protected tags, release signatures, immutable artifact digests, deployment status, and engine revisions are separate evidence layers.

**PASS:** learner identifies gaps accurately, never marks C as `PASS`, and modifies no real project/module files.

## 20. Lab B — Testing Policy-as-Code with Offline OPA and Fixtures

### 20.1. Objective

Write a simple **Linux Pod** rule: no `privileged`, drop `ALL` capabilities, seccomp `RuntimeDefault`, and org-mandated read-only rootfs. Run allow/deny fixtures via OPA in an **offline** sandbox, recording policy source commit, rule tests, and outputs. This lab proves **input-fixture evaluation logic**, not production admission/kernel enforcement.

### 20.2. Before Running

OPA CLI must be pre-installed supporting Rego v1. Keep sample files in a dedicated lab directory. Use no kubeconfig, Docker socket, or network permissions. Input JSON schema is instructor-validated; real CI must validate schemas before Rego.

### 20.3. Illustrative Rego v1

Save in your sandbox as `policy.rego`:

~~~rego
package ctr_governance

import rego.v1

# This policy is for a normalized Linux Pod input from a trusted harness.
# Unknown/invalid schemas must be rejected by the harness and gate.
deny contains "missing or non-Pod request" if {
    object.get(input, "kind", "") != "Pod"
}

deny contains "missing Linux OS declaration" if {
    object.get(input, "os", "") != "linux"
}

deny contains "no application containers" if {
    count(object.get(input, "containers", [])) == 0
}

deny contains msg if {
    some c in object.get(input, "containers", [])
    sc := object.get(c, "securityContext", {})
    object.get(sc, "privileged", false) == true
    msg := sprintf("%s: privileged forbidden", [c.name])
}

deny contains msg if {
    some c in object.get(input, "containers", [])
    sc := object.get(c, "securityContext", {})
    object.get(sc, "allowPrivilegeEscalation", true) != false
    msg := sprintf("%s: allowPrivilegeEscalation must be false", [c.name])
}

deny contains msg if {
    some c in object.get(input, "containers", [])
    sc := object.get(c, "securityContext", {})
    caps := object.get(sc, "capabilities", {})
    not "ALL" in object.get(caps, "drop", [])
    msg := sprintf("%s: drop ALL required", [c.name])
}

deny contains msg if {
    some c in object.get(input, "containers", [])
    sc := object.get(c, "securityContext", {})
    object.get(sc, "readOnlyRootFilesystem", false) != true
    msg := sprintf("%s: rootfs must be read-only", [c.name])
}

deny contains msg if {
    some c in object.get(input, "containers", [])
    sc := object.get(c, "securityContext", {})
    object.get(sc, "seccompProfileType", "") != "RuntimeDefault"
    msg := sprintf("%s: seccomp must be RuntimeDefault", [c.name])
}
~~~

This is demo logic on **normalized input** where `seccompProfileType` has been resolved by a trusted harness across Pod/container precedence; it **does not** directly parse raw Kubernetes Pod schemas, init/ephemeral containers, OS branches, or `Localhost` profiles. Never deploy this as a production gate without adding input schema validation, all container types, exceptions, and bundle identity checks. `readOnlyRootFilesystem` is a custom org rule, not a built-in PSS Restricted requirement.

### 20.4. Valid Fixture

~~~json
{
  "kind": "Pod",
  "os": "linux",
  "containers": [
    {
      "name": "app",
      "securityContext": {
        "privileged": false,
        "allowPrivilegeEscalation": false,
        "capabilities": { "drop": ["ALL"] },
        "readOnlyRootFilesystem": true,
        "seccompProfileType": "RuntimeDefault"
      }
    }
  ]
}
~~~

Save this fixture as `pod-allowed.json` in your lab folder. Create `pod-denied.json` by flipping **only** `readOnlyRootFilesystem` to `false` to isolate that rule. Create another changing `drop:["ALL"]` to `drop:[]`, and another with `privileged: true`—mutating one factor at a time.

### 20.5. Run Tests

~~~sh
# In the sandbox folder holding OPA and files from Sections 20.3–20.4.
opa version
opa eval -f pretty -d policy.rego -i pod-allowed.json 'data.ctr_governance.deny'
opa eval -f pretty -d policy.rego -i pod-denied.json 'data.ctr_governance.deny'
~~~

**Expected results:** allowed fixture returns an empty `deny` set; denied fixture returns the rootfs message. **Critical note:** `opa eval` can exit 0 even when `deny` is non-empty (because evaluation succeeded). CI must check **output values/decisions**, not just exit codes. Syntax depends on OPA version: if your runner lacks Rego v1 support, mark `NOT EXECUTED` and upgrade the sandbox toolchain rather than pushing untested code to production.

### 20.6. Security Checks on the Test Harness Itself

1. Input missing `kind` must fail closed.
2. Input missing `containers` must be rejected.
3. Input with a privileged init container that the harness **omits** from the normalized list is a **coverage gap**, not a rule `PASS`.
4. Input self-declaring `"policyRelease":"approved"` must be ignored; the engine must load signed artifacts.
5. A passing fixture does not prove webhooks are invoked when workloads deploy.

### 20.7. Sample Evidence Record

~~~text
LAB B RESULT
Control IDs: CTR-PRIV-001, CTR-ROOTFS-003
Policy source commit: <GIT_SHA>
Policy source SHA-256: <HASH>
OPA version: <VERSION>
Fixtures: pod-allowed.json, pod-denied.json
Expected allow: no deny
Actual allow: <OUTPUT>
Expected deny: rootfs message
Actual deny: <OUTPUT>
Policy released/deployed to production? NO
Gaps: raw Pod schema, init/sidecar/ephemeral, OS branch, runtime
Decision: PASS / FAIL / UNKNOWN
~~~

**PASS:** learner executes/interprets fixtures on a valid toolchain, avoids confusing evaluation success with policy compliance, and claims no runtime validation.

## 21. Lab C — Reading Policy Versions and Resource Identity on a Kubernetes Sandbox

### 21.1. Objective

Collect **current configuration** for Namespace PSA labels, Pod/controller revisions, images, and ServiceAccounts using read-only commands. Explicitly mark which data reflects **current state** only rather than historical policies. No `cluster-admin`, Secrets, or app data needed.

### 21.2. Prerequisites

Instructor-provided cluster context, existing `container-governance-lab` namespace, and demo workloads. Run under read-only RBAC after checking context; if namespace/nodes are missing or unauthorized, record `NOT AVAILABLE` and use the offline track.

### 21.3. Inspect Context and Namespace Policy

~~~sh
kubectl config current-context
kubectl get namespace container-governance-lab \
  -o jsonpath='{.metadata.uid}{"\n"}{.metadata.resourceVersion}{"\n"}{.metadata.labels.pod-security\.kubernetes\.io/enforce}{"\n"}{.metadata.labels.pod-security\.kubernetes\.io/enforce-version}{"\n"}'

kubectl -n container-governance-lab get pods -o wide
kubectl -n container-governance-lab get deployments -o wide
~~~

Label output may be empty; PSA policies might come from admission defaults/exemptions or other engines, so never infer "no enforcement" from missing labels. `resourceVersion` is an object concurrency token, not a policy release.

### 21.4. Read-Only Record for One Pod

~~~sh
# Replace <POD_NAME> with a valid lab Pod name; never use production names.
kubectl -n container-governance-lab get pod <POD_NAME> \
  -o jsonpath='{.metadata.name}{"\t"}{.metadata.uid}{"\t"}{.metadata.resourceVersion}{"\n"}{.spec.serviceAccountName}{"\n"}{range .spec.containers[*]}{.name}{"\t"}{.image}{"\n"}{end}{range .status.containerStatuses[*]}{.name}{"\t"}{.containerID}{"\t"}{.imageID}{"\n"}{end}'
~~~

Do not dump entire `env`, `SecretRefs`, or annotations into reports needlessly. `imageID` formatting varies by runtime/CRI and may not equal the selected child digest; mark unverified if registry runtime mapping is unavailable.

### 21.5. Do Not Assume Policy Releases from PSA Labels Alone

PSA labels reveal profile/version, yet omit custom VAP/OPA/Kyverno bundle digests or registry admission rules. For those, ask platform owners for controller status, bundle revisions, and authorized decision logs. Never read CRDs/cluster secrets outside scope.

### 21.6. Questions

1. Does today's namespace output prove yesterday's label value?
2. Can `resourceVersion` substitute for a signed policy bundle digest?
3. Why does Pod UID replace Pod name when joining audit logs?
4. Does a Pod with `image: repo:tag` uniquely identify exact image bytes?
5. Why does a current Pod spec still not prove kernel enforcement?

**PASS:** tabulates declared/current state with limitations without inventing policy revisions or historical decisions.

## 22. Lab D — Verifying Admission via Server-Side Dry-Run (Sandbox Only)

### 22.1. Objective

Submit **one safe Pod manifest and one intentionally violating manifest**, recording allow/deny/warn and admission context where the API server supports server-side dry-run. Persist no resources, start no containers, and modify no namespace policies or webhooks. If dry-run `CREATE` is unauthorized in the namespace, use static review and mark `NOT EXECUTED`.

### 22.2. Conditions

- Test namespace has PSS/admission rules confirmed by admin and instructor.
- Learner holds sufficient permissions for dry-run requests; no `cluster-admin`.
- Webhooks support dry-run per compatible `sideEffects` configs; incompatible webhooks may fail dry-run before returning policy verdicts.
- Image references are placeholders or approved images; dry-run pulls no images and starts no Pods.
- Test manifests hold zero Secrets/`env`/tokens.

### 22.3. Restricted Linux Pod Manifest

~~~yaml
# Lab file only if approved by instructor.
apiVersion: v1
kind: Pod
metadata:
  name: policy-check-good
  namespace: container-governance-lab
spec:
  os:
    name: linux
  nodeSelector:
    kubernetes.io/os: linux
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: "registry.example.invalid/sandbox/demo@sha256:<IMAGE_DIGEST>"
      command: ["/bin/sh", "-c", "true"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests: {cpu: 10m, memory: 16Mi}
        limits: {memory: 64Mi}
~~~

Image/digest are placeholders and unrunnable; substitute an approved image only if required by the lab. Use `kubectl --dry-run=server` exclusively—**never** run standard `kubectl apply`.

### 22.4. Commands and Negative Fixture

~~~sh
kubectl config current-context
kubectl apply --dry-run=server -f good-pod.yaml -o name

# bad-pod.yaml is a lab copy with
# securityContext.capabilities.drop removed from the container.
kubectl apply --dry-run=server -f bad-pod.yaml -o name
~~~

If the namespace genuinely enforces `restricted`, omitting `drop: ["ALL"]` should be rejected by PSA. Yet if the namespace uses `warn`/`audit`, server dry-run may succeed with warnings/audit annotations. If a custom policy targets only `CREATE` while `kubectl apply` issues a server-side dry-run `PATCH` on an existing object, behavior may differ; use a fresh object name and log the exact operation in evidence.

### 22.5. Recording Exact Outcomes and Limits

| Observation | Possible Explanation | Must Not Conclude |
| --- | --- | --- |
| Good dry-run accepted | Manifest satisfied active admissions on that request | Image can pull / runtime seccomp active |
| Bad dry-run denied with rule ID | Admission blocked request under that rule | All Pods/namespaces are protected |
| Bad accepted with warning | `warn`/`audit` mode or unenforced custom rule | "Blocked" |
| Both fail on webhook `sideEffects`/timeout | Dry-run/admission infra issue | Rule logic `PASS`/`FAIL` |
| API RBAC 403 | Caller lacks permission | Policy inactive |

### 22.6. Evidence

Record UTC timestamp, context, namespace, manifest hashes, policy/PSA version if known, exact operation, responses/errors/warnings, engine/controller logs if supplied by platform, and request/correlation IDs. **Server-side dry-run `PASS` never substitutes for runtime/cluster-wide proof.**

## 23. Lab E — Docker/OCI: Linking Image Identity to Policy Versions

### 23.1. Objective

Inspect **image config ID, `RepoDigests`, and index/child manifest metadata** using Docker CLI or read-only OCI tools. Bind those digests to synthetic policy evaluation records **without running untrusted images**, pushing to registries, or creating files outside the sandbox.

### 23.2. Prerequisites

Docker context pointing to an authorized sandbox host with an approved image available. Docker daemon access is host-sensitive; do not use outside scope. Read-only demo/private registries may require instructor-supplied authentication; never print tokens/credentials in logs.

### 23.3. Inspect Local Image Metadata

~~~sh
docker context show
docker image ls --digests --no-trunc

# Replace <APPROVED_IMAGE_ID> with a real image ID in the sandbox.
docker image inspect <APPROVED_IMAGE_ID> \
  --format '{{json .Id}} {{json .RepoDigests}} {{json .Os}} {{json .Architecture}}'
~~~

`.Id` is typically the image config content digest, **not automatically the manifest digest or root OCI index digest**; `.RepoDigests` shows digest references known to the local engine. Never claim multi-platform child verification from this single output.

### 23.4. Inspect Remote Index Read-Only (When Authorized)

~~~sh
# Demo registry, read-only; never run the image.
docker buildx imagetools inspect \
  registry.example.invalid/lab/demo@sha256:<APPROVED_INDEX_DIGEST>

docker buildx imagetools inspect --raw \
  registry.example.invalid/lab/demo@sha256:<APPROVED_INDEX_DIGEST>
~~~

If the registry is absent/inaccessible, use instructor-provided synthetic OCI fixtures rather than inventing credentials. For Linux amd64/arm64/Windows images, verify **child digests/platforms** and separate scans/SBOMs/provenance—never let an index-level policy `PASS` imply every child was scanned.

### 23.5. Evidence Mapping Exercise

~~~text
Approved policy:
  controlId: CTR-IMG-002
  policyRelease: img-trust-v1.8.0
  bundleDigest: sha256:<POLICY_HASH>

Approved image:
  repository: registry.example.invalid/lab/demo
  indexDigest: sha256:<INDEX_HASH>
  linux/amd64 childDigest: sha256:<CHILD_A>
  linux/arm64 childDigest: sha256:<CHILD_B>
  signatureVerifier: approved-verifier
  provenanceRef: EV-BUILD-001

Runtime observation:
  Pod UID: <POD_UID>
  node: linux/arm64 node
  observed imageID: <RUNTIME_REFERENCE>
  selected child digest verified?: UNKNOWN
~~~

### 23.6. Questions

1. Are policy bundle digest and image digest the same thing?
2. Is `RepoDigests` sufficient to determine the selected child across all runtimes?
3. If the selected child digest is unverified, what verdict applies?
4. When a scan report is keyed by mutable tag and the tag shifts, does the old verdict stay valid?
5. If signature verification PASSES yet the scanner does not support arm64, what is the safe release decision?

### 23.7. PASS

Accurately distinguishes artifact identities, avoids claiming registry/runtime proof from local image configs alone, marks missing coverage `UNKNOWN`, and records source/time/owner for evidence.

## 24. Lab F — Reconstructing Decisions from Synthetic Audit/Decision Logs

### 24.1. Objective

Using a **synthetic** log table, identify the active policy at each timestamp, expose confusion between release rollout and request evaluation, and detect an unprovable gap.

### 24.2. Synthetic Dataset (UTC)

~~~text
09:00:00  GIT   PR-51 merged commit C2: policy release v2.4.0
09:02:00  CI    bundle B2 digest sha256:<H2> signed
09:04:00  DEP   engine replica r1 loaded B2 (v2.4.0)
09:04:30  DEP   engine replica r2 still B1 (v2.3.1)
09:05:00  AUDIT request A auditID A1 CREATE Pod payments/api-canary
09:05:01  DEC   request A handled by r2, policy v2.3.1, allow
09:06:00  AUDIT request B auditID A2 CREATE Pod payments/api-canary-2
09:06:01  DEC   request B handled by r1, policy v2.4.0, deny, rule CTR-PRIV-001
09:08:00  DEP   all replicas loaded B2 (v2.4.0)
09:09:00  NS    PSA namespace payments enforce=restricted
09:11:00  AUDIT request C auditID A3 CREATE Pod payments/api-canary-3
09:11:01  DEC   request C result=allow, engineRevision=MISSING
09:14:00  SIEM  request C ingested in evidence store
~~~

### 24.3. Tasks

1. Does the 09:00 PR merge prove request A used v2.4.0?
2. Why was A allowed while B was denied within the same cluster?
3. Which engine revision can be assigned to request C, and with what certainty?
4. Should ordering follow event time or SIEM ingestion time?
5. At 09:06, can the cluster be described as "fully deployed on B2"?
6. What evidence shows whether request C was evaluated by PSA vs. custom admission?
7. Can a dashboard screenshot reading "all green at 09:15" reconstruct A and B?
8. Where must evidence gaps and owners be recorded?

### 24.4. Answers

**A** used `v2.3.1` per replica `r2` decision log; **B** used `v2.4.0` on `r1`. Only at 09:08 does deployment claim "all replicas loaded B2"—still not proof that every request matched policy. **C** likely hit B2, yet `engineRevision` is missing; mark `VERSION_UNCERTAIN` for request C absent independent corroboration. SIEM ingesting C at 09:14 does not mean the event occurred at 09:14. PSA `restricted` from 09:09 is a separate layer from the custom engine. Post-hoc screenshots never replace source logs.

### 24.5. Reconstruction Sheet

~~~text
REQUEST: A1 / A2 / A3
Event UTC:
Audit event source/ID:
Kubernetes API request, principal, resource:
Admission engine/revision:
Approved signed policy release and digest:
Namespace PSA mode/version at that time:
Decision / reason / matched exception:
Ingestion/retention evidence:
Confidence: CONFIRMED / PROBABLE / UNKNOWN
Missing evidence and responsible owner:
~~~

### 24.6. PASS Criteria

Learners avoid projecting current policy versions onto history, spot rolling-deployment windows, and never convert `engineRevision=MISSING` into `PASS`.

## 25. Lab G — Tabletop: Expired Exception and Fail-Open Webhook

### 25.1. Scenario

A SaaS production cluster has:

- Policy `CTR-PRIV-001` release `v2.4.0` forbidding privileged app containers.
- Exception `EXC-2026-014` allowing only the init container of `payments/invoices-worker` to use `CAP_CHOWN` until 12:00 UTC on Dec 14.
- At 11:45 UTC webhook latency spikes and logs show timeouts; the webhook uses `failurePolicy: Ignore` on one cluster.
- At 12:01 UTC a different workload submits a privileged Pod and the API returns success.
- At 12:03 UTC the dashboard shows "policy healthy" because denial counts are near zero.
- At 12:10 UTC the audit collector fails; 15 minutes of events are not centrally stored.

Timestamps and systems are **hypothetical**.

### 25.2. Roles

**Policy owner:** checks scope/version and exception expiry. **Platform/SRE:** reviews webhook/PSA health, `failurePolicy`, availability risk. **IR:** assesses the privileged Pod and exploitation risk. **Evidence lead:** logs missing-data gaps and preserves remaining sources. **IC:** decides incident/severity/containment on compromise indicators.

### 25.3. Mandatory Questions

1. What does "policy healthy" mean when webhook timeouts occur?
2. What enforcement gap does `failurePolicy: Ignore` create?
3. Does the expired exception still apply after 12:00?
4. Can a privileged Pod from another workload reuse `invoices-worker`'s exception?
5. If the API response succeeded yet no admission decision log exists, what verdict applies?
6. How must the 12:10–12:25 log gap be reported?
7. Should you immediately disable all webhooks or blindly set `failurePolicy: Fail` in production?
8. Can you roll back to policy `v2.3.1` without risk/availability review?
9. Who must approve remediation, restarts/canaries/traffic changes?
10. Which evidence must be preserved and which fields redacted?

### 25.4. Resolution Guide

Webhook `failurePolicy: Ignore` allows API requests through on webhook errors—meaning zero proof the control enforced on those requests. Expired exceptions must fail matching and never bleed across workloads. The 12:01 creation succeeded with no trustworthy decision source: this is a **suspected enforcement bypass/control gap**, high risk because of `privileged`; escalate per incident policy if unauthorized actor/host indicators appear.

Platform owners must preserve admission configs, controller logs, `kube-apiserver` audits, policy releases, Pod specs/images/nodes, and rollout timelines, verify whether requests bypassed checks, and balance mitigations with availability. `failurePolicy: Fail` can cause API outages if webhooks go down; switching modes requires HA/canary/change approvals rather than impulsive toggling. The collector gap is **missing evidence**, never 100% log completeness. Never expand exceptions across scopes/workloads.

### 25.5. Rubric

| Criterion | Points |
| --- | ---: |
| Identifies fail-open and avoids confusing "healthy" with enforcement | 2 |
| Verifies exception expiry/scope | 2 |
| Separates log gaps from true allows | 2 |
| Triage/containment decisions include owners/authority | 2 |
| Evidence/custody/rollback plans included | 2 |
| **Total** | **10** |

## 26. Securing the Evidence Pipeline Itself

### 26.1. Threat Model for Audit/Evidence

Attackers may:

- Overload admission/logging so logs drop.
- Disable agents/collectors or alter namespace selectors.
- Delete/edit logs via overly broad storage IAM.
- Inject fake records into SIEM to fabricate `PASS` without a source.
- Skew node clocks or exploit ingestion delays.
- Access logs containing credentials/customer data.
- Swap signing keys/manifests or alter retention/legal holds.

Design defense-in-depth for evidence pipelines like critical workloads.

### 26.2. Recommended Controls

- Separate collector source-read rights from evidence-append rights; auditors get read-only.
- Enable access auditing on evidence stores; alert on deletes/retention edits.
- Signed manifests or tamper-evident append sequences, storing trust roots/verification paths.
- Monitor heartbeats, queue lag, failed exports, retries/dead-letters, and per-source coverage.
- Synchronize UTC clocks and record client/server/ingestion timestamps.
- Encrypt at rest/in transit with short-lived credentials and scoped identities.
- Redact and minimize in pipelines; keep originals strictly secured.
- Test backups/restores/drills for evidence stores, legal holds, and retention lifecycles.
- Enforce schema validation, deduplication, and referential integrity checks.

### 26.3. Completeness Is More Than Line Counts

An audit export with 100,000 lines missing the 15 minutes when policy was bypassed has a **critical gap**. Maintain coverage manifests:

~~~text
source=kube-apiserver-audit
cluster=prod-cluster-a
window=2026-12-01T00:00Z..2026-12-02T00:00Z
expected=event stream from approved audit backend
observed=continuous except 12:10Z..12:25Z
gap=15 minutes
cause=collector failure, under investigation
owner=platform-observability
decision=UNKNOWN for actions during gap
~~~

### 26.4. Never Store Credentials to "Prove No Leak"

Evidence should store Secret references, principals, access events, audiences/scopes, and rotation status—never actual tokens/passwords. If a log accidentally captures a token, restrict access, redact derivative copies, and notify the credential owner to rotate; raw evidence still follows IR/retention policy.

## 27. Ten Governance Failure Scenarios and Verification Steps

### 27.1. Scenario A — Git Merged Yet Production Runs Old Rules

**Signal:** PR approved and CI green, yet controller deployment didn't sync. **Risk:** audit reports treat the new commit as enforced policy. **Check:** signed bundle digest, per-cluster/replica deployment status, decision log engine revision, and rollout timestamp. **Action:** complete promotion/rollout, preserve exact time windows, and re-run negative conformance without altering historical evidence.

### 27.2. Scenario B — Uneven Policy Rollout Across Replicas

**Signal:** identical manifests alternately allowed and denied. **Risk:** enforcement depends on which replica answered. **Check:** admission engine instance ID/version, request `auditID`, rollout convergence, webhook service endpoints. **Action:** halt/finish rollout controllably, audit affected requests, keep per-replica events, and engineer HA/atomic promotions.

### 27.3. Scenario C — PSA Version `latest` After Cluster Upgrade

**Signal:** Pods rejected post-Kubernetes upgrade despite unchanged Rego. **Risk:** cannot reproduce pre-upgrade behavior. **Check:** Kubernetes version, namespace `enforce-version`/warn/audit labels, PSS policy changes, admission responses. **Action:** pin appropriate versions, test compatibility/migration, and log upgrade policy impacts.

### 27.4. Scenario D — Webhook Uses `failurePolicy: Ignore` While Dashboard Stays Green

**Signal:** deny events drop to 0 while webhook errors climb. **Risk:** requests skip policy evaluation. **Check:** API admission errors, webhook timeouts, request/decision ratios, `failurePolicy`, controller readiness. **Action:** triage incident/control gap, plan transition of `failurePolicy` under HA/SLO, and audit workloads accepted during the gap.

### 27.5. Scenario E — Non-Expiring Exception

**Signal:** policy uses a broad namespace allowlist for years. **Risk:** excess privilege becomes default and un-auditable. **Check:** exception ID/approval/scope/expiry, decision logs, and owner. **Action:** enforce time-bound scope, migration plan, and compensating controls; remove expired exceptions via change control.

### 27.6. Scenario F — Evidence Records Only Image Tags

**Signal:** scan dashboard reads `payments:1.2 PASS` after tag rebuild. **Risk:** report describes different bytes than running Pods. **Check:** immutable image/index/child digests, SBOM/scanner subjects, CI release records, runtime `imageID`. **Action:** rebind reports to exact digests; re-scan/re-validate whenever digests change.

### 27.7. Scenario G — Linux `arm64` Runtime Lacks Telemetry

**Signal:** all `amd64` tests PASS while some `arm64` nodes lack agents. **Risk:** system falsely reports 100% coverage. **Check:** node/workload OS/arch denominators, DaemonSet selectors, CI runner coverage, node/CRI versions. **Action:** mark `UNKNOWN` with an owner for `arm64`; deploy agents/tests rather than omitting `arm64`.

### 27.8. Scenario H — Hashed Log Originated from Self-Reporting Workload

**Signal:** app emits JSON `"policyPassed":true` with SHA-256. **Risk:** post-creation integrity without authenticity. **Check:** collector identity, source event provenance, signed engine decisions, audit correlation. **Action:** reject self-attested evidence from untrusted sources; use independent collection.

### 27.9. Scenario I — Namespace Label Downgraded from Restricted

**Signal:** `pod-security.kubernetes.io/enforce` changed from `restricted` to `baseline` outside change control. **Risk:** namespace allows wider-privilege Pods; existing Pods aren't re-evaluated. **Check:** namespace `UPDATE`/`PATCH` audits, principal, `resourceVersion`, prior labels, timeline, Pods created during window. **Action:** notify security/platform/IR if tampering suspected, preserve evidence before reconciling, restore mode controllably, and test denials.

### 27.10. Scenario J — Evidence Storage Lost 20 Minutes of Data

**Signal:** collector queue lag and missing timestamps coinciding with registry credential abuse. **Risk:** concluding zero unauthorized pushes due to missing logs. **Check:** primary source audits/backends, storage ingestion/retention, access logs, independent logs. **Action:** document the coverage gap, escalate IR on active indicators, recover from trusted sources, and mark unverifiable slices `UNKNOWN`.

### 27.11. Common Synthesis

Every scenario must answer: **which control, which release, which engine/namespace, which decision/request, which object and image digest, which time window, which evidence source, whether exceptions apply, and impact/owner**. If unknown, keep the field explicitly `UNKNOWN` with a collection/remediation plan.

## 28. Troubleshooting: Version, Decision, and Evidence Failures

| Symptom | Failure Layer | Safe Evidence to Read | Appropriate Action |
| --- | --- | --- | --- |
| PR merged, engine still v1 | Release/promotion drift | Git commit, signed bundle, controller revision | Complete promotion, verify effective revision |
| Bundle digest differs from approval | Integrity/provenance mismatch | Signed release manifest, artifact bytes/hash | Halt promotion, investigate build/signing |
| Decision log lacks policy ID | Traceability gap | Native logs, engine config, audit metadata | Normalize records, add controlled fields |
| Pod allowed despite deny rule | Scope/exception/fail-open/old version | Selectors, exceptions, `failurePolicy`, request ID | Trace individual evaluations and audit windows |
| Namespace now Restricted yet previously Baseline | Historical snapshot gap | Namespace audit history, GitOps change records | Reconstruct as-of-time; avoid current-state bias |
| Dashboard green with zero denies | Monitoring metric ambiguity | Traffic/admission request counts, webhook health | Track coverage ratios and errors, not just denies |
| `resourceVersion` changes continuously | Kubernetes object lifecycle | Audit history and object metadata | Never treat as policy release |
| PSA `latest` shifts behavior post-upgrade | Version pinning | Cluster version, PSS labels/upgrade notes | Pin versions, test migration/conformance |
| Secret values in audit logs | Privacy/evidence pipeline | Access logs, logging levels/policies | Restrict/redact, assess credential rotation |
| Scan report PASS yet child digest missing | Scan coverage | Index/child digests, scanner support, DB time | Scan exact platform or block release |
| `opa eval` exits 0 yet `deny` non-empty | CI gate bug | Query output/fixtures, exit code semantics | Gate on decision values, add regression tests |
| Webhook timeout with `failurePolicy: Ignore` | Availability vs. enforcement | API events, webhook config/metrics | Evaluate incident/control gap, plan HA/fail mode |
| Audit event lacks decision engine revision | Correlation gap | Controller logs, `auditID`, timestamps, replicas | Reconstruct if evidenced; else `UNKNOWN` |
| Timestamps out of order | Clock/ingestion drift | Source event time, offsets, ingest time | Normalize UTC and document uncertainty |
| Hash verification fails | Integrity failure | Original bytes, manifests/signatures, transfer logs | Quarantine evidence, preserve, escalate |
| Evidence expires before review | Retention failure | Retention policy, object lifecycle, audit logs | Log gap, fix policy/legal holds |
| Expired exception still allows | Exception lifecycle bug | Policy, exception revision, decision logs | Revoke exception, audit affected decisions |
| Windows nodes lack Linux seccomp | Incorrect OS branch | OS/arch/node inventory, PSS/admission rules | Apply Windows-specific controls; avoid false `FAIL` |
| Runtime checked only on main container | Scope gap | PodSpec init/sidecars/ephemeral, telemetry | Expand coverage across all containers |
| Hashed evidence lacks source identity | Unverified origin | Collector account, log backend, signatures | Never rely on hash alone; verify source |
| Rollback restores uptime yet reopens flaw | Security regression | Old/new policy diff, approved risk/exception | Time-bound rollback, compensating controls |

### 28.1. Never "Fix" by Editing Results

If tests lack data, report `UNKNOWN`. If artifact hashes mismatch, never copy the observed bytes into the approval record to make them match. If deny logic breaks apps, examine fixtures/impact and plan migrations/exceptions—never disable rules across all namespaces just to turn dashboards green.

### 28.2. Verifying Audit Report Correctness

Reports can be wrong even when logs are right, e.g., joining Pod name to image tag after Pod recreation. Check correlation keys (Pod UID, `containerID`, digest), time-window boundaries, deduplication, and stage semantics. Every metric needs a denominator: eligible/observed/evaluated requests, not denials alone.

### 28.3. Tracking "Not Evaluated" Outcomes

Policies may not evaluate due to unmatched selectors, namespace exemptions, webhook timeouts, unregistered operations, or version mismatches. Separate `not-evaluated` due to **approved out-of-scope** from **bypass/availability failures**. Missing decision logs must never imply policy approval.

## 29. Runbook: Governing Policies and Audit Evidence

### 29.1. When to Trigger?

- New policy release or rollback capable of shifting allow/deny semantics.
- Engine revision mismatch, drift, or unauthorized namespace label changes.
- Signing/bundle digest mismatch, or unapproved trust-policy edits.
- Webhook fail-open, unreachable controller, or decision coverage gaps.
- Exception expiry, renewal, or mis-scoped exceptions.
- Evidence integrity hash mismatch, lost logs, collector outages, or suspected tampering.
- Audit requests to reconstruct historical policies for a workload/timestamp.
- Incidents involving `privileged` Pods, image substitution, SA/RBAC abuse, or registry compromise.

### 29.2. Step 1 — Define Scope, Owner, and Priority

Record control IDs, policy releases, environments/clusters, namespaces/workloads/node pools, time windows, and accountable owners. Separate policy-compliance findings from suspected security incidents. On active compromise/credential misuse/data impact, engage IR/Incident Commander per policy before mutating the environment.

### 29.3. Step 2 — Preserve Evidence

- Export approved source releases/bundle digests, signatures, and PR/approvals.
- Collect controller versions/readiness/per-replica revisions, webhook configs, and namespace label histories.
- Collect admission decisions, Kubernetes audit events, CI/registry, and runtime evidence.
- Record both source and ingestion timestamps with access-controlled immutable references.
- Generate evidence manifests/hashes/signatures; redact shared copies.
- When source logs are missing, record gap start/end/owners rather than fabricating records.

### 29.4. Step 3 — Reconstruct and Assess Impact

Cross-check control requirements, policy versions effective at each timestamp, request identities, scopes, engine decisions, exceptions, and object contents. Identify workloads allowed while policies failed open or remained undeployed. For container images, verify digests, scans/signatures/provenance. For Kubernetes Pods, check UIDs/containers/nodes/runtime constraints. Classify as benign version lag, policy bug, logging issue, unauthorized change, or actual compromise.

### 29.5. Step 4 — Choose Controlled Remediation

| Issue | Possible Remediation | Check Before Acting |
| --- | --- | --- |
| Wrong bundle deployed | Re-promote signed approved digest | Service availability, rollout order, per-replica checks |
| Overly strict policy rule | Update code/review or time-bound exception | Blast radius, business case, tests/approval |
| Fail-open | Improve HA/observability, consider `failurePolicy: Fail` | API outage risk, canary, and fallback |
| Expired exception | Block/revoke scoped exception, migrate | Owner, still-dependent workloads |
| Namespace PSA drift | Restore approved labels via GitOps | Existing Pod exposure, maintenance impact |
| Evidence loss | Repair collector, pull independent sources | Retention, authenticity, incident preservation |
| Signature/hash mismatch | Quarantine artifact/evidence, investigate identity | Never overwrite original source |

Never edit cluster-wide policies, webhooks, IAM, or retention in production from a lab. Live operational changes require IC/platform owner approvals.

### 29.6. Step 5 — Verify Recovery and Close

1. Schema and positive/negative policy fixtures PASS on approved toolchains.
2. Signed artifacts/release digests verified.
3. Per-environment/replica engine revisions converged.
4. Admission negative/positive canaries return expected results with zero SLO regressions.
5. Audit decision logs contain expected fields and coverage windows.
6. Runtime security constraints verified by OS/arch/node pool.
7. Exceptions/expirations remain intact post-promotion with zero broad bypasses.
8. Evidence package hashes/permissions/retention verified.
9. Monitoring/rollout/rollback references complete; finding/incident owner signs off closure.

### 29.7. Post-Incident Improvements

After a governance/policy-bypass incident, ask why monitoring watched only denial counts, why per-replica revisions were missing, who changed namespace labels, why exceptions did not expire, and why audit backends missed retention/collector heartbeats. Assign action items with owners, priorities, deadlines, and verification metrics rather than merely "retraining operators."

## 30. Forty-Five Review Questions and Answers

**1. What problem does policy versioning solve?**  
It lets teams prove which controls/rules were reviewed, packaged, deployed, enforced, and evidenced at each timestamp, rather than knowing only current config.

**2. How does a policy ID differ from a release ID?**  
A policy ID tracks one control/rule across edits; a release ID names a packaged release potentially bundling multiple policies.

**3. Does a Git commit prove production runs that policy?**  
No. You need signed bundles, promotion/deployment records, engine revisions, and decision evidence.

**4. What does a policy bundle's SHA-256 prove?**  
Byte content identity/integrity against that hash; it proves neither authorship/trust nor that engines loaded it.

**5. Why sign bundles?**  
To verify artifacts against trusted signing identities and release policies; logic review and testing remain required.

**6. Are Git release tags immutable by default?**  
Not if governance/permissions allow moving/overwriting tags; enforce protected tags and immutable artifact references.

**7. Is SemVer mandatory for OPA policies?**  
No. It is a helpful internal convention requiring explicit migration/breaking-change definitions.

**8. Why is Kubernetes `resourceVersion` not a policy release?**  
It supports optimistic concurrency/watches on a Kubernetes object, not source bundles or approval histories.

**9. What risk does PSA `enforce-version=latest` carry?**  
Policy checks can shift across Kubernetes upgrades, hindering historical decision reconstruction; record effective versions and upgrades.

**10. What is Kubernetes audit policy used for?**  
Defining which API events are logged at which levels; it does not allow or deny admission.

**11. How does PSA differ from audit policy?**  
PSA enforces/warns/audits Pod Security Standards; API audit policy configures event logging levels/stages.

**12. Is `PodSecurityPolicy` still recommended on modern Kubernetes?**  
No. That legacy API was removed in v1.25; use PSA and supported admission policies.

**13. Do PSA `warn` and `audit` block Pods?**  
Not under enforcement mechanics; `enforce` is the blocking mode under PSA.

**14. Does PSS Restricted always enforce `readOnlyRootFilesystem`?**  
No; organizations add custom rules if read-only rootfs is mandatory.

**15. Does an admission denial prove the runtime kernel enforces seccomp?**  
No. Denials prove only request rejection under policy; runtime enforcement requires live Pod evidence.

**16. Why include policy engine revisions in decision logs?**  
Rolling deployments and caches can cause simultaneous requests to hit different rule versions.

**17. Why record `auditID`/decision IDs?**  
To correlate API requests/responses with engine evaluations and avoid misattributing decisions.

**18. Are Kubernetes `auditID` and policy decision ID always identical?**  
No, it depends on integration; join only via reliable correlation fields/timestamps/metadata.

**19. Is Pod name enough to link evidence?**  
No. Pod names get reused; use Pod UID/`containerID` and timestamps.

**20. Is an image tag sufficient as a source of truth?**  
No. Tags are mutable; use immutable index/child digests per platform.

**21. Why must scan results include the scanner DB timestamp?**  
Vulnerability intelligence evolves; findings for the same image digest change over time.

**22. Does a passing image signature prove a complete SBOM?**  
No. Signatures and scanner/SBOM coverage are distinct controls.

**23. What risk arises from admission webhook timeouts with `failurePolicy: Ignore`?**  
API requests can proceed unevaluated, creating decision coverage gaps.

**24. Is `failurePolicy: Fail` always risk-free?**  
No; webhook outages can block API operations. Engineer HA, SLOs, canaries, and change approvals.

**25. Is `not-evaluated` the same as `allow`?**  
No. It may indicate approved out-of-scope, selector bypasses, or non-functioning engines.

**26. Does `opa eval` exit code 0 mean the policy PASSED?**  
No. Evaluation succeeds even when `deny` contains violations; CI must check output values.

**27. Why do test fixtures need negative controls?**  
To verify rules actually reject specific bad inputs rather than merely allowing good ones.

**28. Can a workload's self-declared `"approved": true` serve as evidence?**  
No; verify source trust, artifact approvals, and engine-emitted decisions.

**29. What fields does a valid policy exception need?**  
Control ID, scope, risk/owner, approver, reason, allowed deviation, compensating controls, expiry, and audit refs.

**30. How should expired exceptions be handled?**  
Permissions lapse per policy, requiring renewal review or migration—never auto-extend.

**31. Why not allowlist an entire namespace for one legacy Pod?**  
Overbroad scope lets other workloads bypass rules; restrict to workload/container/image digest/rule.

**32. Does "rollback" mean returning to a risk-free version?**  
No. Older releases may lack newer protections; require time-bound risk acceptance and forward-fix plans.

**33. How does an evidence manifest differ from a directory of logs?**  
Manifests document source, timestamps, collectors, methods, hashes, gaps, access, and retention for every item.

**34. Does a log's SHA-256 prove the API server generated the original log?**  
No. Hashes bind bytes post-collection; source/collector and audit backend authenticity remain essential.

**35. What comprises chain of custody?**  
Collector, collection time/method, evidence ID/hash, storage, transfer/access logs, and redaction/disposal records.

**36. When is a legal hold needed?**  
When incidents/audits/legal duties require retaining evidence beyond standard schedules, per authorized roles.

**37. Does zero audit events prove zero actions occurred?**  
No. Could reflect audit policies, retention, collector outages, or missing scope.

**38. Can SIEM ingestion time substitute for event time?**  
No; track event timestamps, ingest times, and offsets/uncertainty for timeline reconstruction.

**39. To find the policy at time T, can you just check `kubectl get namespace` today?**  
No. Current objects lack full history; use audits/snapshots/approvals/effective intervals.

**40. Is monitoring denial counts dropping to 0 always good news?**  
Insufficient. Webhooks may be bypassed; compare eligible/evaluated requests, errors, latency, and engine health.

**41. Can you claim 100% policy coverage if some ARM/Windows nodes lack agents?**  
No. Use proper denominators and report gaps by OS/architecture.

**42. What does a passing server-side admission dry-run prove?**  
The simulated request passed/failed admission in that context without creating workloads or proving runtime.

**43. Does a signed policy release still need a canary?**  
Yes, because fixture-valid logic can still disrupt real workloads, SLOs, or controller interactions.

**44. What should you do upon detecting a log hash mismatch?**  
Preserve the original, quarantine evidence, investigate trust/custody/transfers, and escalate—never alter hashes to match.

**45. What closes a trustworthy policy audit period?**  
Approved control catalog/versions, signed artifacts and live deployment evidence, complete in-scope request/runtime coverage, valid exceptions, hashed/custodied logs, owned gaps/residual risks, and approved final signoff.

## 31. Production Checklist: End-to-End Policy Release and Evidence Audit

### 31.1. Control Inventory and Accountability

- [ ] Every key requirement for images/builds/registries/Pods/Secrets/RBAC/network/nodes/runtime has a control ID.
- [ ] Each control defines owner, business/risk rationale, severity, environments, OS/arch scope, and target enforcement stage.
- [ ] Every control maps to its Rego/CEL/PSA/Kyverno/CI/registry/runtime implementation.
- [ ] Catalog has a validated schema source of truth rather than unverified personal spreadsheets.
- [ ] Dependencies and owners exist for policy engines and evidence platforms.
- [ ] Roles separate authors, reviewers, approvers, deployers, evidence collectors, and auditors.
- [ ] All overrides/exceptions/break-glass paths have owners and approval chains.
- [ ] Zero undocumented policy bypasses across clusters/users/namespaces.
- [ ] Catalog explicitly notes `N/A` items for Windows or out-of-scope platforms.
- [ ] Criteria define when a security validation finding escalates to an incident.

### 31.2. Policy-as-Code Source and Release

- [ ] Repositories enforce branch protection, `CODEOWNERS`, and author-independent reviews.
- [ ] Change requests/tickets include risk impact analysis and rollback plans.
- [ ] Source commit SHA links to release ID, code-review approvals, and test evidence.
- [ ] Dependencies/tools/OPA/Kyverno/Kubernetes API versions are pinned.
- [ ] Unit tests cover positive, negative, missing-data, and bypass fixtures.
- [ ] Malformed/schema-invalid inputs fail closed; tool errors never become `PASS`.
- [ ] All containers/init/sidecar/ephemeral and controller templates are covered per policy scope.
- [ ] Policy bundles build from reviewed sources with digests and verified provenance/identities.
- [ ] Signed release manifests list approvers, timestamps, control IDs, and target environments.
- [ ] Artifacts promote by immutable digest rather than mutable branches/tags.
- [ ] CI/promotion credentials follow least privilege, separating build/push/sign/release roles.
- [ ] Even `PATCH` bumps altering decisions undergo impact reviews.
- [ ] Prior approved releases/digests remain retained for risk-reviewed rollbacks.

### 31.3. Enforcement Deployment and Runtime

- [ ] Policy releases deploy to the exact target clusters/environments/namespaces.
- [ ] Per-engine/per-replica revisions/digests and UTC effective-from timestamps are recorded.
- [ ] Webhook match rules, namespace/object selectors, and operations/subresources are reviewed.
- [ ] `failurePolicy`/`sideEffects`/timeouts have risk/HA plans; no accidental fail-open.
- [ ] PSA namespace labels (enforce/audit/warn/version pins) and exemptions are inventoried.
- [ ] `latest`/cluster-upgrade shifts in PSS are audited by effective version.
- [ ] Kubernetes `metadata.resourceVersion` is never confused with policy releases.
- [ ] Positive/negative admission dry-runs or canaries run under authorized contexts/permissions.
- [ ] Runtime conformance checks Pod privileges/seccomp/rootfs/identity across node OS/arch/CRI.
- [ ] Dedicated validators enforce `readOnlyRootFilesystem` if mandatory rather than relying on PSS Restricted.
- [ ] Windows/Linux policies branch properly, checking HostProcess/ContainerUser/ACLs separately.
- [ ] CNI/`NetworkPolicy`/SA/registry controls are verified at their respective enforcement layers.
- [ ] Exceptions cannot bypass unrelated controllers or out-of-scope resources.
- [ ] Monitoring detects drift, engine unavailability, and denial-volume anomalies.

### 31.4. Request/Decision Traceability

- [ ] Log schemas include policy ID, release, bundle digest, engine/revision, and evaluation mode.
- [ ] Request identity/`auditID`/operation/resource/user/time/result/reason code captured where supported.
- [ ] Separates `allow`, `deny`, `warn`, `audit`, `error`, `timeout`, `not-evaluated`, and `exception-applied`.
- [ ] Never fabricates Pod UIDs for denied `CREATE` admissions.
- [ ] Procedures correlating engine decision IDs and Kubernetes `auditID`s are documented/tested.
- [ ] Pod UID/`containerID`/node/image digest retained where needed for runtime linkage.
- [ ] Every decision links to a source log evidence ref, timestamp, and collector.
- [ ] Share of eligible requests carrying decision records is tracked against an explicit denominator.
- [ ] Logs during rolling version changes track per-replica correlation or flag uncertainty.
- [ ] Policy effective at time T is reconstructible without substituting current objects for history.
- [ ] `not-evaluated`/`UNKNOWN` outcomes never collapse into `PASS` on dashboards.

### 31.5. Image/SBOM/Scan Trust

- [ ] Production image references use immutable digests, not mutable tags alone.
- [ ] Multi-platform images record index/child mappings and OS/arch scan coverage.
- [ ] Signature/provenance trust roots and subject digests are retained.
- [ ] SBOM/scan reports bind to exact immutable image/child digests.
- [ ] Scanner version/DB timestamp/severity policy/VEX/exception expirations are recorded.
- [ ] Unsupported OS/arch scanners are never reported as "zero findings."
- [ ] Registry push/pull/delete logs capture principals/times/digests with proper retention.
- [ ] CI/release/registry image identities correlate with runtime Pod `imageID`/CRI evidence.

### 31.6. Exception Governance

- [ ] Every exception carries ID, control ID, policy release, scope, justification, and owner.
- [ ] Security/platform/risk approvals match impact tier.
- [ ] Allowed deviations are narrowly bound (container/capability/image digest/namespace), no broad allowlists.
- [ ] Every exception sets an expiration and review schedule.
- [ ] Compensating controls, migration deadlines, and pre-expiry notifications exist.
- [ ] Engine decision logs record exception IDs whenever invoked.
- [ ] Expired exceptions are blocked per policy and impacts assessed.
- [ ] Rollbacks from newer to older releases do not silently inherit exceptions.
- [ ] Exceptions/renewals preserve full history without altering past approvals.

### 31.7. Evidence Integrity, Privacy, and Retention

- [ ] Collects minimal necessary source logs without dumping Secrets/tokens/customer payloads.
- [ ] Records evidence package ID, source event references, collector/method/time.
- [ ] Files hashed and verified; manifests signed with trust roots where required by policy.
- [ ] Evidence stores enforce encryption, access control, separation of duties, and access audits.
- [ ] Originals stay intact; normalized/redacted copies receive distinct IDs/hashes/source links.
- [ ] UTC event/collection/ingestion times and clock-skew assumptions documented.
- [ ] Retention/legal holds align with data class and legal/internal contractual rules.
- [ ] Evidence pipelines monitor heartbeats, lag, drops, retries/dead-letters, and gaps.
- [ ] Integrity mismatches or suspected tampering escalate rather than editing logs/hashes to match.
- [ ] Backup/restore tests, key rotation, and disposition approvals maintained.
- [ ] Auditors receive strictly authorized scope with field-level redaction.

### 31.8. Reporting and Audit Closure

- [ ] Reports tie control IDs to release digests, live deployments, decisions, and runtime evidence.
- [ ] Coverage includes denominators per cluster, namespace, node OS/arch, and workload type.
- [ ] Every source/policy unknown lists owner, timeframe, and residual risk.
- [ ] Findings specify severity, remediation plan, deadline, and retest evidence.
- [ ] Audit time windows/versions are explicit; current policies never evaluate past decisions.
- [ ] Exceptions remain valid, fully approved, with zero unapproved bypasses.
- [ ] Control owner/audit reviewer/IC sign-offs captured for security incidents.
- [ ] Report artifacts follow retention/immutability rules like evidence.
- [ ] Re-review triggers set for policy, cluster, runtime, image, or audit-system changes.

### 31.9. Conditions When `PASS` Must Never Be Recorded

Never mark "compliant" if live engines have not been verified running the policy release, critical audit/decision log sources are missing, fail-open webhooks remain uninvestigated, image digests mismatch sources, exceptions expired, or reports omit in-scope OSes/architectures/workload types. Record **`PASS` strictly within verified scope** and explicitly state **`UNKNOWN`** slices.

## 32. Audit-Ready Report Template

### 32.1. Minimum Executive Summary

~~~text
CONTAINER POLICY GOVERNANCE — AUDIT PACKET

Audit package ID:
Period (UTC):
Audit owner / reviewer:
Business services and environments covered:
Excluded clusters/platforms with approval:
Control catalog version:
Policy release version(s) and signed digests:
Kubernetes/API/CRI versions (per relevant cluster):

CONTROL COVERAGE
  Controls in scope:
  Controls with approved implementations:
  Clusters/namespaces with effective release evidence:
  Eligible requests:
  Decisions logged:
  Decision log coverage:
  Runtime conformance sampling scope:
  Missing source/OS/arch coverage:

ARTIFACT AND EXECUTION
  Source commit + approval references:
  Signed bundle/provenance verification:
  Engine revision by environment/replica:
  PSA labels and version history:
  Sample admission decisions and audit IDs:
  Pod UID / containerID / image digest mapping:
  Image signature/SBOM/scan coverage:

EXCEPTIONS AND INCIDENTS
  Active exceptions with owners/expiry:
  Expired/overbroad exceptions:
  Fail-open/errors/drift periods:
  Security incidents and findings:
  Risk acceptance/remediation decisions:

EVIDENCE INTEGRITY
  Evidence manifest / signed hash:
  Collector and timestamps:
  Retention/legal hold:
  Redaction/access controls:
  Gap statement with owner:

FINAL DECISION
  PASS / FAIL / UNKNOWN (scope-specific):
  Justification and limitations:
  Remediation owners/deadlines:
  Sign-off / UTC timestamp:
~~~

### 32.2. Control Evidence Matrix

| Control | Policy Version | Enforcement Status | Test | Runtime Evidence | Exception | Result |
| --- | --- | --- | --- | --- | --- | --- |
| `CTR-PRIV-001` | `v2.4.0` / digest D | Engine per-replica R observed | Deny privileged Pod | Cap/privileged status on sampled workload | None | `PASS` in sampled scope |
| `CTR-ROOTFS-003` | `v2.4.0` / digest D | Custom rule loaded | Deny writable rootfs manifest | `mountinfo` + write test on Linux amd64 | EXC for legacy app | `PASS` with documented exception |
| `CTR-IMG-002` | `v1.8.0` / digest I | Registry/admission trust engine loaded | Reject unsigned image | `imageID` matches signed digest | None | `PASS` for verified digest |
| `CTR-AUD-010` | `v1.2.0` / digest A | Audit collector active in cluster A | Query event coverage | Missing Windows source in cluster B | Gap open | `UNKNOWN` |

This is an **illustrative hypothetical table**, not executed test results. Any `PASS` row requires evidence IDs, real values, and scope. `PASS with exception` never means "zero remaining risk"; exceptions require deadlines and owners.

### 32.3. Verdict Aggregation Rules

**`PASS`** when in-scope mandatory controls hold approved versions, effective enforcement, matching test/decision/runtime evidence, and governance-accepted gaps. **`FAIL`** on confirmed policy bypasses, expired exceptions, mandatory control violations, or evidence integrity failures. **`UNKNOWN`** when tools/access/telemetry are missing, as-of-time engine revisions cannot be verified, CI/admission did not run, or sampling is insufficient. If your organization uses "Compliant with approved exception," report it separately without masking deviations.

### 32.4. Sample Reports Must Not Be Self-Filled

Never populate `policy=PASS` from user-entered strings. Report generators must verify signed releases, source log refs, hash manifests, credential-safe collection, and control ID mappings. Missing evidence must appear visibly in outputs rather than being filtered out to improve compliance scores.

## 33. References and Version-Specific Verification Points

The references below come from **official documentation of the respective technologies/standards** for deeper verification prior to production adoption. This lesson presents design knowledge, not live cluster test results. Match exact environment versions and record versions/refs in evidence manifests.

| Source | What to Cross-Check |
| --- | --- |
| [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) | Audit policy levels/stages, event sources, audit backends, and sample rules |
| [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) | Baseline/Restricted, Linux-only fields, Pod Security version changes |
| [Kubernetes Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) | Namespace enforce/audit/warn labels, policy versions/exemptions |
| [Kubernetes Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) | Admission ordering, built-in controllers, and API request flow |
| [Kubernetes Extensible Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) | Webhook match/`sideEffects`/`failurePolicy`, request/response and dry-run semantics |
| [Kubernetes ValidatingAdmissionPolicy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) | CEL validation, bindings/actions, and version-specific support |
| [Kubernetes RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) | Least privilege, permissions enabling workload/cluster escalation |
| [Kubernetes Security Checklist](https://kubernetes.io/docs/concepts/security/security-checklist/) | Layered security, workloads, nodes, control plane, and policy governance |
| [OPA Policy Language](https://www.openpolicyagent.org/docs/policy-language) | Rego rules, deny sets, schema behavior, unit tests |
| [OPA Bundles](https://www.openpolicyagent.org/docs/management-bundles) | Bundle packaging/distribution, revisions/status, and policy update management |
| [OPA Decision Logs](https://www.openpolicyagent.org/docs/management-decision-logs) | Decision evidence fields, logging, and data-handling considerations |
| [Kyverno Policy Reports](https://kyverno.io/docs/policy-reports/) | Policy evaluation and reporting model; reports do not replace all runtime evidence |
| [OCI Image Specification](https://github.com/opencontainers/image-spec) | Image index/manifest/config/digest for platform-specific artifact identity |
| [Sigstore Cosign Verification](https://docs.sigstore.dev/cosign/verifying/verify/) | Artifact signature verification and trust-root considerations |
| [in-toto](https://in-toto.io/) | Supply-chain attestations and provenance concepts |
| [SLSA Specification](https://slsa.dev/spec/v1.1/) | Build provenance, trust levels/requirements, and artifact integrity |
| [Docker Engine Security](https://docs.docker.com/engine/security/) | Docker daemon, privileges, and container security boundaries |
| [NIST SP 800-53](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) | Security and privacy control families, audit/accountability, config and change management |
| [NIST SP 800-92](https://csrc.nist.gov/pubs/sp/800/92/final) | Log management concepts, collection, retention, and operational considerations |
| [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) | Incident-response planning, governance, detection, and improvement |

### 33.1. What Must Never Be Assumed from Docs Alone

- Kubernetes releases/features vary across versions, APIs, feature gates, and cloud providers. Check `kubectl version`/cluster version against vendor support matrices.
- PSA labels are not all of admission; custom webhooks/VAP/Gatekeeper/Kyverno or provider policies still need inventorying.
- Sample Rego rules here expect normalized input; raw Kubernetes Pods/controllers require schema/precedence reviews.
- OPA/Kyverno native log formats, bundle metadata, signatures, and retention vary by config/version; normalized schemas here are not vendor-mandated formats.
- Docker image `.Id` is not automatically an OCI index digest; registry/CRI resolution can differ.
- Managed cloud/provider audit backends differ in retention/log levels from self-hosted clusters.
- No single legal retention period fits every data type, country, or industry; policy owners/legal/privacy must decide.

### 33.2. What to Review During System Upgrades

Verify Kubernetes/PSA/VAP versions, admission engines, OPA bundle protocols, audit log schemas, runtimes/CRIs, node OS/arch, registry signatures, scanners, SBOM/attestation tooling, and evidence stores. Every upgrade needs changelogs, replay/fixture tests, canaries, per-replica revision verification, evidence completeness checks, and rollback decisions. Never replace version traceability with `latest`.

### 33.3. Reading Sources Pragmatically

For any specific finding, start from the **control ID and accountable engine**. Check upstream docs for field semantics, then check internal policy sources/bundle releases, deployment status, and decision evidence. If logs/runtime data are insufficient, mark `UNKNOWN` and request evidence from owners rather than claiming "compliant" from a feature reference page.

## 34. Conclusion: Right Version, Right Target Evidence, Right Timestamp

**Policy versioning** is not merely adding `v1`, `v2` to filenames. An effective control requires a mandate and owner; reviewed/tested policy-as-code; immutable releases signed under trust policy; deployment to the right engines/clusters/namespaces; decisions logged with rules/revisions; and evidence reconciled with workloads, Pod UIDs, container IDs, image digests, OS/architecture, and UTC time windows.

**Audit evidence** must be layered. Git commits/signatures prove source and artifacts within scope, not engine enforcement; admission allow/deny proves one request's evaluation, not kernel/runtime state across all Pods; Kubernetes audits log API operations per logging policy, not container logs/syscalls/registry telemetry; hashes verify unaltered files post-capture, not honest origin. Each claim needs its proper source and must never stretch past the evidence.

Trustworthy policy governance answers **"which policy was genuinely effective at time T?"** via approved releases, per-engine revisions, namespace labels, request IDs, exceptions, and audit history. If a webhook fails open, a replica lags versions, an exception expires, a registry tag shifts digests, or a collector drops 15 minutes of logs, record the gap and assess impact—never substitute a green dashboard for forensics or signoffs.

The labs in this lesson use only repository/OPA sandboxes, read-only Docker/Kubernetes commands or admission dry-runs, synthetic audit logs, and tabletops; never disable policies, read Secrets, elevate privileges, or mutate production. Exercises verify both **positive and negative decisions**, as well as the gap between manifest compliance and runtime enforcement. In practice, remediation/rollout/rollback require owners, migration plans, canaries, recovery readiness, and evidence preservation on suspected incidents.

In **`DEVSECOPS_CONTAINER_SECURITY`**, governance connects the build–registry–Kubernetes–runtime–incident-response lifecycle into one continuous traceability chain. The goal is not "100% PASS all the time," but **risk-appropriate controls, immutable versions applied in the right places, accountable time-bound exceptions, independently re-verifiable evidence, and openly tracked/resolved `UNKNOWN` gaps**. Only then do security reports hold real value for engineering, operations, auditing, and the organization.
