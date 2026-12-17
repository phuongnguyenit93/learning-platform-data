# Retiring End-of-Support Images and Managing Emergency Exceptions

An image that has run reliably for years is not guaranteed to still receive security updates. The application may keep meeting SLOs, scanners may report zero new CVEs, and Pods may stay `Ready`, yet **the base OS, language runtime, libraries, or upstream image reached end of life**. Without a trusted source of security patches, accumulated risk cannot be mitigated merely by restarting containers or turning up runtime monitoring. During an urgent hotfix, organizations sometimes must **accept a scoped, time-bound emergency exception**—yet that is a governed risk decision, never a switch to turn off every control gate.

This lesson belongs to the **Updates and Remediation** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. It connects build, SBOM, vulnerability scanning, image signing/provenance, registry promotion, Kubernetes admission, least-privilege runtime, and incident response into one lifecycle: **detect unsupported images → analyze blast radius → replace with verification → block reuse → govern emergency exceptions → retire and audit**.

> **Principle:** `No known CVEs` does not mean `supported`. An image can show zero findings because scanner databases or coverage lack data while upstream stopped issuing patches. Conversely, a supported image can still carry an unpatched critical CVE. Check both signals **independently**.

## Learning objectives

After this lesson, you can:

1. Explain EOL/EOS (*end of life / end of support*) across base OS, runtime, framework, dependency, and image publisher layers; distinguish support lifecycles from image age and CVE scores.
2. Build a real image inventory capturing workload, namespace, OCI digest, SBOM, provenance, owner, environment, and authoritative support status.
3. Define policies blocking new deployments of unsupported images, including handling **UNKNOWN** states and registry/scanner outages.
4. Design safe migration paths covering new base images, rebuilds, scans, signing, promotion, rollouts, observability, and rollbacks for Docker/Kubernetes.
5. Account for multi-arch manifests, mutable tags, pull caches, `imageID`s, controller templates, init containers, and CronJobs when confirming old image retirement.
6. Author emergency exception records with **narrow scope, immutable digests, independent approvers, TTLs, compensating controls, rollbacks, and evidence**.
7. Execute three safe labs: read-only Kubernetes inventory, simulated allow/deny policy gating on synthetic data, and lab-manifest rollout/rollback drills without touching production.
8. Prove exceptions expired and old images **are no longer deployed**, rather than trusting a green pipeline or a Deployment with a new image tag alone.

## 1. Why are end-of-support images a distinct risk from CVEs?

### 1.1 Independent lifecycle layers

```mermaid
flowchart TD
    S["Source code + dependencies"] --> B["Builder / CI"]
    O["Base OS + package repositories"] --> B
    R["Language runtime / framework"] --> B
    B --> I["OCI image + manifest/digest"]
    I --> REG["Registry"]
    REG --> K["Kubernetes Deployment/Job/Pod"]
    L["Support status from vendor/upstream"] -.-> O
    L -.-> R
    L -.-> I
    SB["SBOM + CVE intelligence"] -. "Separate evidence" .-> I
    SIG["Signature / provenance"] -. "Integrity evidence" .-> I
```

| Layer | Example condition to verify | Why one passing layer is insufficient |
| --- | --- | --- |
| Distribution/base OS | OS release or package repo stopped receiving security updates | App may use a supported runtime while the OS goes unpatched |
| Language runtime | Runtime version passed its security maintenance window | A fresh OS image does not make an EOL runtime supported again |
| Framework/dependencies | Framework version no longer gets patches | Scanners do not know every undisclosed flaw |
| Image publisher | Image repo was archived, transferred, or stopped publishing | Base OS isn't EOL yet, but vendor image delivers no updates |
| Builder/toolchain | Compiler/BuildKit/CI base dropped from support | New artifacts still build on a weak toolchain |
| Deployment artifact | Old digest keeps running despite updated repo tags | Tags are not immutable identifiers of running code |

**EOL** has no single global definition across every image: vendors use *general availability*, *maintenance*, *security support*, *extended support*, *end of maintenance*, *EOS*, and *EOL* differently. Organizations need a **support policy** defining mandatory upgrade cutoffs; where extended support applies, prove active entitlements, patch feeds, and expiration dates. Never call an image "supported" merely because it remains pullable from a registry.

### 1.2 Common misconceptions

| Misconception | Problem |
| --- | --- |
| "Scanner reports 0 CVEs, so the image is supported." | Absence of findings differs from active vendor maintenance |
| "Built yesterday, so it can't be EOL." | Fresh builds can still sit on old bases/runtimes |
| "A recent OCI `created` label proves security support." | Build timestamps are not vendor lifecycle statements |
| "Retagging `old` to `stable` means it's patched." | Mutable tags can keep the same digest or point to unvetted artifacts |
| "Pinning a digest keeps it updated." | Digests are immutable; patching requires switching to a rebuilt/verified digest |
| "Blocking new deploys removes all old Pods." | Admission gates new requests; existing Pods/Deployments keep running |
| "It's EOL, but Falco monitoring suffices." | Detection neither produces upstream patches nor shrinks attack surface |
| "An app image only has one base OS." | Multi-stage builds, distroless, static binaries, and embedded runtimes create layered components |

## 2. Types of support evidence and reliability

### 2.1 Never infer EOL from image tags

An image may be referenced by:

```text
registry.example.invalid/payments/api:stable       # Mutable tag; not support proof
registry.example.invalid/payments/api@sha256:...   # Immutable digest reference
```

A **digest** checksums an OCI manifest or image index (manifest list) per reference; for multi-architecture images, index digests and platform-specific manifest digests differ. `.spec.containers[].image` is the **requested reference**, while `.status.containerStatuses[].imageID` is the **runtime-reported image identity**, formatted differently by CRI/runtime. Normalize references and platforms before reconciling rather than declaring mismatches from literal string diffs.

Fields like `org.opencontainers.image.created`, `revision`, `source`, or `version` are publisher-declared metadata—**never** substitutes for lifecycle support or security updates. Connect metadata to **repos/commits, image digests, SBOMs, provenance, signers, and vendor support matrices**.

### 2.2 Preferred evidence by source

| Source | Question answered | Reliability and limits |
| --- | --- | --- |
| Vendor/upstream lifecycle notice | Until when is the OS/runtime supported? | Prefer official docs matched to exact edition/support tier |
| Security advisories/repositories | Are fixes issued for packages in this branch? | Check vendor backports; version strings may not track upstream |
| Registry image publisher | Is the repo maintained, renamed, or archived? | New tags do not prove older branches still get patches |
| SBOM (SPDX/CycloneDX) | Which components/versions live in the artifact? | Verify SBOM quality and completeness |
| Vulnerability scanner | Which findings match current DB/rules? | `unknown` or stale DB ≠ "0 CVEs" |
| Image signature/provenance | Which trusted pipeline/signer created it? | Signed images can still use EOL bases |
| Runtime inventory | Which digest actually runs in which namespace/node? | Pod statuses shift with restarts/scaling; timestamp snapshots |
| GitOps/deployment repo | Which controllers will keep spawning Pods from which image? | Repos can lag behind drift/out-of-band resources |

**Example:** A vendor may backport a CVE fix into a package whose version string does not match the upstream "patched" version expected by a scanner. Triage using vendor advisories/OVAL/distro feeds rather than semantic version strings alone. However, **backporting one CVE** does not turn an end-of-support branch into an indefinitely supported one.

### 2.3 Three-verdict model for support status

| Verdict | Meaning | New production deployments |
| --- | --- | --- |
| `SUPPORTED` | Valid evidence of active support and security maintenance for critical components | Must still clear scan, signature, and policy gates |
| `UNSUPPORTED` | Upstream/vendor confirmed end of security support or no valid patch channel | HOLD/BLOCK; allow only scoped approved exceptions |
| `UNKNOWN` | Missing SBOM, missing mapping, ambiguous vendor notice, or unavailable source | HOLD to gather evidence; never default to supported |

Never treat `UNKNOWN` and `UNSUPPORTED` as identical: the first means **unverified**, while the second means **confirmed unsupported**. Both may block promotion, yet triage and remediation differ.

## 3. Defining an enforceable retirement policy

A sound policy specifies targets, conditions, reasonable grace periods, owners, gate behavior, exceptions, and verification methods. Recommended baseline:

1. **Policy scope:** all app images, init/sidecar containers, Jobs/CronJobs, DaemonSets/StatefulSets, and organizational infrastructure images.
2. **Support sources:** map base OS/runtime/framework/publishers to approved lifecycle sources, storing `checkedAt`, `sourceVersion`, `supportUntil`, and support entitlements.
3. **Migration SLAs:** tier by criticality and impact; avoid identical deadlines for sandboxes and sensitive services.
4. **Enforcement:** at CI/promotion and Kubernetes admission, block new production workloads using unapproved digests; track separate remediation deadlines for already-running workloads.
5. **Unknown handling:** HOLD without trusted evidence; outages require a dedicated degraded workflow—**never** treat offline checkers as `SUPPORTED`.
6. **Exceptions:** rule ID, digest, namespace, workload, TTL, reviewer, compensating controls, owner, and auto-revocation.
7. **Inventory and reconciliation:** continuously reconcile artifact references, Pod runtime `imageID`s, and controller desired states.
8. **Evidence:** retain policy decisions/versions/approvals alongside positive and negative test outputs.

### 3.1 Acceptance flow for new images

```mermaid
flowchart TD
    A["Image digest candidate"] --> B{"Source + SBOM verified?"}
    B -- "No" --> U["UNKNOWN → HOLD"]
    B -- "Yes" --> C{"Lifecycle support verified?"}
    C -- "SUPPORTED" --> D{"Scan + signature + provenance + runtime policy PASS?"}
    C -- "UNSUPPORTED" --> E{"Scoped and unexpired exception?"}
    C -- "UNKNOWN" --> U
    E -- "No" --> F["BLOCK"]
    E -- "Yes" --> G["Conditional allow + audit + compensating controls"]
    D -- "No" --> F
    D -- "Yes" --> H["Promote → Deploy → Observe"]
```

This diagram expresses **organizational logic**, not native Kubernetes behavior. Even with a valid EOL exception, failures in **image signatures, Secret exposure, or privileged Pods** must continue to DENY. An "EOL exception" does not make an image supported.

### 3.2 Time windows must be explicit

An alert saying "support ends in 30 days" requires a different workflow from an image **already EOL today**. Notify owners early, open migration PRs, enforce SLAs, and block at the announced cutover. For extended-maintenance branches, record entitlements and patch feeds; when contracts expire, recalculate verdicts automatically.

Never invent EOL dates from tag names or old blog posts. Verify dates against official vendor sources **at decision time**, matching the exact vendor edition.

## 4. Finding where EOL images are still hiding

### 4.1 Look beyond Deployments

Workloads running images dropped from CI may include:

- Standalone Pods and Pods managed by **Deployments/ReplicaSets**; existing Pods do not self-update when templates change.
- **StatefulSets, DaemonSets**, Jobs, and CronJobs (CronJob templates can spawn new Jobs months later).
- **Init containers** and **ephemeral containers** attached for debugging/incidents (often older images).
- Sidecars and webhook-injected containers whose effective images differ from Git manifests.
- Test namespaces connected to production, CI runners/builders, and privileged host-access Pods.
- Node image caches: cached layers on disk **do not prove** a Pod runs them, yet remain part of cache hygiene.

### 4.2 Reconciling desired state and observed state

| Data facet | What to capture | Purpose |
| --- | --- | --- |
| GitOps/Helm | Image refs, pinned digests, chart revisions, Helm values, templates | Discover **what controllers will spawn next** |
| Kubernetes spec | Pod/Deployment/Job/CronJob container refs | Identify requested images |
| Kubernetes status | Container `imageID`, restarts/Pod UID/node | Identify runtime-reported running artifacts |
| Registry | Digest availability, signatures/attestations, lifecycle proof | Confirm artifact remains pullable and trusted |
| SBOM/scanner | OS/runtime/framework/packages | Verify support and CVEs |
| Runtime/cluster audit | Running workloads, un-updated nodes, policy bypasses | Catch drift, canaries, and exceptions |

**Never** run `grep old:tag` and delete images from the registry: tags shift, running images have different digests, and CronJob/ReplicaSet templates pointing at purged digests break rollouts.

## 5. Prioritizing remediation by risk

Priority is not simply "EOL first vs. CVE first," but **exploitability + impact + recoverability + patchless exposure duration**.

| Factor | Question | Priority impact |
| --- | --- | --- |
| Internet-facing/egress | Can Pods reach or be reached from untrusted networks? | Raises priority for open attack surface |
| Linux/host privileges | `privileged`, `hostPath`, runtime sockets, root? | Raises container → node escalation risk |
| Workload identity | What can the SA/cloud IAM access? | Widens compromise blast radius |
| Data | Secrets/PII/business-critical data? | Increases impact and IR needs |
| Known exploited vulns | Active exploitation advisories and reachable paths? | Immediate patch/isolation priority |
| Support window | Approaching expiry vs. quarters without patches? | Shrinks tolerable wait time |
| Replaceability | Compatible newer image exists vs. refactor needed? | Shapes migration and compensating controls |
| Dependencies | Many services share one base image? | Fixing shared base pipelines reduces broad risk |

**Principle:** Never "wave through EOL" because scanner CVSS looks low, and never try exploiting workloads to justify replacement. Prioritize via evidence and policy, applying exposure-reducing controls **before swapping images** in urgent cases.

## 6. Planning image retirement step by step

### 6.1 Remediation lifecycle

```mermaid
flowchart LR
    INV["Inventory + EOL verification"] --> OWNER["Assign owner + deadline"]
    OWNER --> NEW["Choose maintained base/runtime"]
    NEW --> BUILD["Rebuild reproducibly + SBOM"]
    BUILD --> VERIFY["Scan + sign + verify provenance"]
    VERIFY --> TEST["Compatibility/security tests"]
    TEST --> PROMOTE["Promote digest via registry"]
    PROMOTE --> ROLL["Canary/rolling update"]
    ROLL --> OBS["SLO + runtime monitoring"]
    OBS --> CHECK["Reconcile desired & live digests"]
    CHECK --> RETIRE["Block old digest + remove references"]
    CHECK -->|Error| REPAIR["Rollback to approved digest or fix and roll out"]
    REPAIR --> TEST
```

**Never delete old images from registries or prune node caches before planning rollbacks**: doing so breaks Pod startups if other nodes must pull during recovery. Yet **never default rollbacks to an EOL image**: prefer a prior **still-supported, verified** digest. If an incident forces reverting to an EOL build, treat it as a separate **approved, time-bound emergency exception**, never automatic `kubectl rollout undo` behavior.

### 6.2 Five migration branches

| Branch | When to use | Additional verification |
| --- | --- | --- |
| Rebuild on maintained base image | App remains compatible with current runtime | OS packages, CA roots, UID/permissions, glibc/musl, provenance |
| Upgrade language runtime | Node/Python/Java/.NET runtime branch hit EOL | Runtime API/ABI, lockfiles, TLS, test suites, startup/GC |
| Switch image publisher/vendor | Upstream repo ceased releases | Trust roots, image provenance, package policies, registry creds |
| Minimal/architecture shift | Moving old distro to distroless/UBI/minimal | No shell/package manager, certs, UID, debug/forensic workflows |
| Service migration/re-architecture | No supported upgrade path exists | Stateful data migration, compatibility, downtime, fallbacks, monitoring |

Never "fix a scanner" by stripping package metadata or blinding scanners to libraries. When static/distroless images lack package databases, combine build-time SBOMs, runtime version introspection, provenance, and vendor advisories to assess embedded components.

### 6.3 Auditable remediation plan template

```yaml
# Governance template, NOT a Kubernetes object for kubectl apply.
remediationId: REM-2026-014
workload:
  cluster: staging-cluster
  namespace: invoice-staging
  kind: Deployment
  name: invoice-api
  currentImageDigest: "sha256:<old-digest>"
  targetImageDigest: "sha256:<signed-reviewed-new-digest>"
detected:
  status: UNSUPPORTED
  component: "example-runtime"
  branch: "example-EOL-branch"
  source: "vendor-life-cycle-link-reviewed-in-ticket"
owner: "invoice-team"
securityReviewer: "supply-chain-security"
plan:
  - "Choose maintained runtime and base"
  - "Rebuild + SBOM + scan + attestation"
  - "Run contract tests and compatibility tests"
  - "Stage canary, observe SLO and runtime alerts"
  - "Switch GitOps ref to verified digest"
  - "Block old digest after all controller references are removed"
targetDeadlineUtc: "2026-12-20T00:00:00Z"
rollback:
  approvedFallbackDigest: "sha256:<still-supported-fallback>"
  condition: "New release fails agreed SLO"
evidence:
  - "vendor lifecycle notice"
  - "signed SBOM/provenance + scan report"
  - "rollout status and imageIDs"
  - "policy negative test for retired digest"
```

Never enter synthetic digests in production; both target and fallback images need clear origins matching trust policy. Dates/branches above are completely **synthetic** and assert no real runtime's EOL status.

## 7. Safe rebuilds: why not patch images in-place?

### 7.1 Dockerfiles and update chains

Container images are build-time artifacts; Kubernetes image updates **replace Pods/containers**, not run `apt upgrade` inside running Pod filesystems. Running `apt upgrade` via `kubectl exec` in a production Pod:

- mutates runtime state outside GitOps/attestations;
- writes to an ephemeral writable layer lost on Pod replacement;
- fails to update sibling replicas;
- bypasses SBOM generation, image signing, and security tests;
- breaks reproducibility and complicates rollback investigations.

Instead, update Dockerfiles/lockfiles and pipelines; build an artifact yielding a new digest, generate SBOMs/scans, sign, promote, and redeploy.

**Illustrative Dockerfile — placeholders only, not buildable:**

```dockerfile
# syntax=docker/dockerfile:1
# CI must verify this digest holds active maintenance support at build time.
FROM registry.example.invalid/approved/runtime@sha256:<approved-base-digest>

WORKDIR /app
COPY --chown=10001:10001 app /app
USER 10001:10001
ENTRYPOINT ["/app/server"]
```

This is a review template—**do not build directly**, as digests, paths, and binaries are missing. Minimal images are not automatically safe if artifacts embed EOL libraries, secrets, or run with host privileges. Verify `COPY --chown`, users, cert stores, runtime ABIs, scripts, and write permissions on upgrades.

### 7.2 BuildKit and image provenance

A baseline pipeline requires:

1. Checking out a reviewed commit with locked dependencies and approved base digests.
2. Using supported builder and build-environment versions.
3. Reproducible builds as required; zero tokens in `ARG`/`ENV`/layers.
4. Generating SBOMs (SPDX or CycloneDX) and verifying package/runtime versions.
5. Scanning against vendor distro advisories and fresh CVE DBs; recording scanner version and DB update time.
6. Signing image digests/provenance or creating attestations using trusted workload identities.
7. Promoting the verified **digest**; never retagging a different digest post-scan.
8. Linking `source commit → build ID → image digest → SBOM/scan/signature → deployment`.

**A signed image can still be EOL.** Signatures/provenance answer **who built it, from where, and how**, whereas support evidence answers **whether it still receives security patches**.

### 7.3 Ensuring multi-architecture images are verified accurately

Across `linux/amd64` and `linux/arm64`, manifests can carry different packages or runtimes. Scanners/builders may emit an SBOM for only one platform; if clusters run both, require per-platform evidence. During rollout, node-reported `imageID`s may match child manifests rather than the index digest; never automatically treat string mismatches against the index digest as errors.

Explicitly record `architecture`, `os`, parent OCI index digest, child manifests, and per-architecture policy coverage.

## 8. Docker: inspecting and replacing images in dev/staging

### 8.1 Read-only metadata inspection commands

```bash
# First verify Engine/context is authorized:
docker context show
docker context ls

# Inventory on assigned Docker Engine without printing environment secrets:
docker ps -a --format 'ID={{.ID}} IMAGE={{.Image}} STATUS={{.Status}} NAME={{.Names}}'

# Query ID/image for an authorized container only:
docker container inspect \
  --format 'ID={{.Id}} IMAGE_ID={{.Image}} CREATED={{.Created}}' \
  APPROVED_CONTAINER_ID
```

Do not rely on `docker images` to infer "in use," as caches retain unused artifacts. Full `docker inspect` can expose env vars, labels, and mount paths; use restricted format strings and store evidence securely. Some clusters run `containerd`/`CRI-O` **without** Docker Engine on nodes.

### 8.2 Controlled replacement in Compose

**Review example only** — uses synthetic `registry.example.invalid`:

```yaml
services:
  invoice-api:
    image: registry.example.invalid/invoice-api@sha256:<approved-new-digest>
    user: "10001:10001"
    read_only: true
    cap_drop: ["ALL"]
    security_opt: ["no-new-privileges:true"]
    pids_limit: 128
    mem_limit: 256m
    ports:
      - "127.0.0.1:18080:8080"
    restart: "unless-stopped"
```

Never run files containing placeholders. Once a real approved image exists, verify Compose settings, image identity, health/latency, mount permissions, and app compatibility. On rollback, use only an **approved fallback digest**—never run `docker image prune -a` or delete unrelated projects' volumes.

## 9. Kubernetes: updating an image does not mean every Pod updated

### 9.1 Updating desired state via manifests/GitOps

Controlled Deployment example for **staging**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-api
  namespace: invoice-staging
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: invoice-api
  template:
    metadata:
      labels:
        app: invoice-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.invalid/invoice-api@sha256:<approved-new-digest>
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

**Do not apply verbatim**: namespace/image/digest are placeholders; real readiness probes, Services, secrets, storage, network policies, and SLOs must be designed per workload. For production, use GitOps/change management instead of ad-hoc `patch` commands that create drift.

### 9.2 Rollout verification checkpoints

| Checkpoint | What to inspect | Why |
| --- | --- | --- |
| Desired template | All `containers` and `initContainers` hold the new digest | Templates govern newly spawned Pods |
| Observed Pods | Spec and status `imageID` by Pod UID/node | Rollouts may leave old Pods behind |
| ReplicaSets | Any older ReplicaSet holding replicas? | Controller history and scale/rollback tracking |
| StatefulSet/DaemonSet | Did Pods update per strategy? | `OnDelete`/partitions/surge/taints can retain old Pods |
| CronJob/Job | `jobTemplate` and active Jobs | Next schedule could respawn the EOL image |
| Ephemeral containers | Any old debug image attached? | Never overlook debug workloads |
| Nodes/architecture | `imageID`/child digest per platform | Catch multi-arch mismatches |
| Admission | Old digest/unsupported verdicts blocked for **new requests** | Policies do not retroactively kill running Pods |
| Availability | Readiness, SLOs, HPA, PDBs, resources, storage compatibility | Security updates must not trigger unguarded outages |

### 9.3 Scoped rollout inspection commands

```bash
# Only in an authorized namespace and verified context:
kubectl config current-context
kubectl get deployments -n invoice-staging
kubectl get replicasets -n invoice-staging
kubectl get pods -n invoice-staging -o wide
kubectl rollout status deployment/invoice-api -n invoice-staging --timeout=120s
```

`rollout status` monitors progress rather than applying new images; timing out when Pending does not prove EOL policy blocked it. Inspect events, HPA/quota/scheduler logs, registry pulls, and admission rejections to pinpoint the cause.

### 9.4 Conditional rollback

`kubectl rollout undo` can restore a ReplicaSet pointing to an **end-of-support image**. Require an **approved fallback digest** passing security gates rather than grabbing the previous revision blindly. When no valid fallback exists, follow incident/change governance to evaluate isolation or time-bound exceptions—never silently reopen old digests permanently.

## 10. Blocking retired images at control gates

### 10.1 CI/promotion is the primary gate; admission is the last line of defense

- **CI/build:** detect EOL early, produce SBOMs and lifecycle mappings, fail pipelines on `UNSUPPORTED`/`UNKNOWN` per policy.
- **Registry promotion:** push only gate-passing digests into production repos; lock down push permissions, signed attestations, and trust roots.
- **GitOps/release approvals:** reject PRs referencing disallowed digests or expired exceptions.
- **Kubernetes admission:** verify digests, signers, and workload policies **at matching API CREATE/UPDATE requests**; watch that controller templates and Pod CREATE paths differ.
- **Continuous audit:** monitor existing Pods and drift; admission never retroactively kills running EOL workloads.

### 10.2 Never turn an unavailable checker into a PASS

| Verdict | Meaning | New release |
| --- | --- | --- |
| `PASS_SUPPORTED` | Source, lifecycle, signature, and scan valid | Proceed if remaining gates pass |
| `DENY_EOL` | Image unsupported with no valid exception | BLOCK |
| `DENY_OTHER_POLICY` | Wrong signer, missing provenance, or privileged Pod | BLOCK even with an EOL exception |
| `CHECK_ERROR` | Vendor API/scanner/verifier timed out or errored | HOLD, bounded retry, open availability incident |
| `UNKNOWN` | Insufficient support/SBOM/digest evidence | HOLD, gather evidence |
| `APPROVED_EOL_EXCEPTION` | Specific EOL risk formally approved and bounded | Conditional allow only within scope/TTL |

Never configure broad `failurePolicy: Ignore` on image-trust validating webhooks simply to "keep deploying when the checker is down." In Kubernetes webhooks, `Ignore` governs call/timeout failures—it **does not** flip a valid `allowed: false` denial; design around HA, recovery, and compensating gates. Kubernetes `ValidatingAdmissionPolicy` `Deny`/`Warn`/`Audit` actions and webhook `failurePolicy` are distinct mechanisms.

### 10.3 Selectors and bypass paths

If policy matches only namespaces labeled `security.example.invalid/image-policy=enforced`, anyone permitted to edit namespace labels can opt out. Protect namespace edits, policy bindings, webhook configs, image allowlists, CI verifiers, exceptions, and approvals from ordinary app-deploy permissions. Never honor self-assigned `security-exempt=true` labels without trust/approval validation.

## 11. Emergency exceptions: purpose, limits, and acceptance criteria

An **emergency EOL exception** is a governed risk acceptance when business operations genuinely cannot finish migration on time or must restore a critical service under bounded controls. It **does not** make old images safe, create patches, replace remediation, or waive unrelated security policies.

### 11.1 When can it be considered?

| Scenario | Consider? | Additional requirements |
| --- | --- | --- |
| Must restore critical service with no supported fallback and incident commander engaged | Yes, very short-term | Impact analysis, exposure reduction, owner, and hard end date |
| Vendor provides contracted active extended support | Not an "EOL exception" if branch genuinely gets security patches under entitlement | Document support tier, contract/patch source, and expiry |
| Unpatched CVE on low-exposure workload with feasible mitigations | Separate **CVE** exception; does not cover EOL automatically | Finding, reachability, digest, TTL, review |
| Scanner/lifecycle API temporarily unavailable | **Never auto-approve EOL exception** over unknown status | HOLD; restore verifier or invoke separate emergency workflow |
| Keep EOL image because "it ran fine for years" | Insufficient justification | Schedule migration and firm cutoff date |
| Image contains live exposed secrets or wrong signer | EOL exception never bypasses these | Revoke secrets and block image under dedicated policy |
| Container demands `privileged`/`hostPath` out of policy | Never inferred from an EOL exception | Separate host/node-risk approval process |

### 11.2 Minimum required constraints

An exception must **match all simultaneously**:

1. Specific `exceptionId` and `policyId`, e.g., `IMG-SUPPORT-EOL`.
2. **Immutable image digest**, optionally listing platform/manifest index to prevent multi-arch confusion—never wildcard tags.
3. Cluster, environment, namespace, resource kind/name, and (where needed) ServiceAccount.
4. Authorized release revision; never apply one digest exception across every workload.
5. `validFrom`/`expiresAt` in UTC, capped by risk-tier maximum TTLs.
6. Requester, app owner, risk owner, and **independent approver**.
7. Rationale, vendor EOL data, SLO/impact, and replacement plan.
8. Verifiable **compensating controls**—e.g., egress locks, minimal SA, rate limits, network segmentation, runtime monitoring.
9. **Auto-expire/revoke** conditions, accountable owner, and follow-up deadline.
10. Gate/rule/version evidence, audit trail, and post-exception revalidation plan.

**Never rely on Pod labels alone** to self-exempt. Workload-owner-editable labels/annotations are **not** security approvals. Enforcement must check records in a separate trust store or RBAC-isolated policy parameters/CRDs with valid signatures/approvals and active TTLs.

### 11.3 Sample exception record — NOT a Kubernetes CRD

```yaml
# Synthetic governance/ticket record; do not kubectl apply.
exceptionId: "EOL-EMERGENCY-2026-017"
policyId: "IMG-SUPPORT-EOL"
scope:
  environment: "staging"
  cluster: "staging-cluster"
  namespace: "invoice-staging"
  resourceKind: "Deployment"
  resourceName: "invoice-api"
  imageDigest: "sha256:<verified-old-digest>"
  architectures: ["linux/amd64"]
condition:
  supportStatus: "UNSUPPORTED"
  vendorNotice: "https://vendor.example.invalid/lifecycle-reviewed"
  businessReason: "Restore processing capability during incident with assigned owner"
requestedBy: "invoice-team"
riskOwner: "payments-risk-owner"
approvedBy:
  - "security-duty-officer"
  - "incident-commander"
validFromUtc: "2026-12-14T09:00:00Z"
expiresAtUtc: "2026-12-16T09:00:00Z"
compensatingControls:
  - "Egress restricted to approved endpoints with verified enforcement"
  - "Minimal ServiceAccount with zero cloud admin roles"
  - "Heightened Falco/network/IAM monitoring and alerting"
  - "Exposure minimized; replicas and rollout capped"
remediation:
  owner: "invoice-team"
  targetDigest: "sha256:<signed-maintained-fallback-or-new-image>"
  deadlineUtc: "2026-12-16T08:00:00Z"
  rollback: "Stop conditional promotion, migrate to approved digest"
audit:
  ticket: "https://tickets.example.invalid/IR-2026-017"
  approverEvidence: "signed-approval-reference"
  revalidation: "positive+negative admission tests and runtime inventory"
```

Dates/digests/tickets are purely **illustrative**; writing this YAML grants no real exception. Organizations must **programmatically verify records** at gates (CI/GitOps/admission), protect against tampering, evaluate TTLs against trusted clocks, and reject deployer-supplied bypass flags.

### 11.4 Separation of duties and break-glass

| Role | Permitted actions | Must not self-execute |
| --- | --- | --- |
| Application owner | Justify need, impact, and migration plan | Self-approve own exceptions |
| Security/risk approver | Evaluate EOL risk, controls, and TTL | Arbitrarily alter image signers or bypass GitOps |
| Platform/on-call | Enforce approved exceptions, verify controls, revoke | Flip entire cluster fail-open without approval |
| Release/CI owner | Enforce digests, gate PASS/DENY/UNKNOWN, logging | Turn `continue-on-error` into silent bypass |
| Audit/IR | Track scope, events, TTLs, incident records | Approve via untracked chat messages |

**Break-glass** applies strictly to emergencies via JIT access, MFA where supported, audit logs, expiries, owners, and post-incident reviews. If an outage forces cluster-scoped policy changes, document risk trade-offs and rollback plans—prioritizing restoring checker/policy services over cluster-wide waivers.

## 12. Time-bound exceptions must be enforced at gates, not merely expire on paper

### 12.1 Gate logic

```mermaid
flowchart TD
    A["Gate receives release digest"] --> B{"Verified support verdict exists?"}
    B -- "No / error" --> HOLD["HOLD: UNKNOWN or CHECK_ERROR"]
    B -- "Yes, supported" --> SEC["Check remaining policies"]
    B -- "Yes, unsupported" --> E{"Valid exception record?"}
    E -- "No" --> D["DENY_EOL"]
    E -- "Yes" --> F{"Scope/digest/time/approval/controls all pass?"}
    F -- "No" --> D
    F -- "Yes" --> P["CONDITIONAL_EOL_ALLOW + audit"]
    P --> SEC
    SEC --> G{"Signature/scan/Pod policy PASS?"}
    G -- "No" --> D2["DENY_OTHER_POLICY"]
    G -- "Yes" --> OK["Allow scoped release/cluster/namespace"]
```

An EOL exception **never** converts `CHECK_ERROR` to `SUPPORTED` and never waives signature/provenance/CVE/host-access rules. Separate incident policies may address image-trust events through distinct risk approvals and evidence.

### 12.2 Exception design anti-patterns

| Anti-pattern | Problem | Fix |
| --- | --- | --- |
| `skipSecurityCheck=true` in Helm values | Developer controls bypass directly | Trust only security-admin-governed exception records |
| Allowlist `latest`/`old-*` tags | Matches shifting digests | Pin immutable digest and platform |
| Exempt entire production namespace | Any legacy image slips through | Scope by resource + digest + policy |
| Missing `expiresAt` | Indefinite bypass | Mandatory TTL; deny after expiry |
| App owner acts as approver | Zero separation of duties | Independent reviewer |
| `failurePolicy: Ignore` on EOL checker | Outage becomes bypass window | HA/fail-closed or separate audited compensating gate |
| Ticket-only exception with no policy hook | Cannot enforce scope/expiry | Automated authorization + audit |
| Ticket closed while old Pods remain running | Existing workloads stay untouched | Continuous reconciliation, rollout/containment plan |

### 12.3 Why evaluate both desired and running state?

Suppose an EOL digest exception expires at 09:00 UTC. Admission can **block new Pod CREATE requests** after 09:00, yet Pods created at 08:59 **do not vanish automatically**. If the Deployment still specifies the old digest, a node failure causing Pod replacement triggers admission denial and an outage. Therefore:

- alert well before exception expiry and require owners to finish migration;
- audit **both GitOps templates and live Pods**;
- plan service-safe revocation workflows;
- detect lingering old images rather than calling them retired simply because the exception expired;
- escalate as an incident if EOL hits with no migration/rollback path.

Never let an automated controller kill expired-exception Pods without assessing SLOs/PDBs/stateful data; policy enforcement and containment are distinct steps.

## 13. Alerting, auditing, and exception automation

### 13.1 Signals to monitor

| Signal | What it detects | Recipient |
| --- | --- | --- |
| Image `supportUnknown` rate | Missing vendor/SBOM/metadata mappings | Supply-chain team |
| Unsupported digests in production | Artifacts past remediation deadline | Workload owner + Security |
| Days until EOL | Branches nearing end of security maintenance | App/platform maintenance owners |
| Active/expiring exceptions | Live risk acceptances and upcoming expiries | Security/incident commander |
| Exception scope mismatch attempts | Ticket reused on wrong digest/namespace | SOC/CI platform |
| Expired exception usage | Bypass still accepted past TTL | Security incident/change team |
| Admission failures during EOL gate outage | Checker errors/availability gaps | Platform on-call |
| Old `imageID` in live Pods | Incomplete rollouts or lingering Jobs | SRE/workload owner |
| Registry pulls of old digests | Workloads/builders still fetching retired artifacts | Registry team |
| Policy/trust-root edits | Potential gate tampering | Platform security/SOC |

Keep this crystal clear: **missing logs ≠ zero EOL images**; metrics pipelines fail too. Timestamp and source-tag all registry, Kubernetes, and GitOps data; prioritize immutable IDs in alerts.

### 13.2 Check cadence

- **Pre-EOL:** early warnings per support calendar and dependency upgrade plans.
- **At cutoff:** enforce gate blocking and list incompatible repos/workloads.
- **During exceptions:** verify compensating controls, owners, remaining hours, and migration progress; never auto-renew.
- **Post-expiry:** block new releases, inspect remaining Pods/digests, revoke JIT access, and close audit gaps.
- **Post-remediation:** run negative policy tests blocking the old digest, positive tests for the new digest, and verify live node state.

### 13.3 Preventing checker errors from bypassing CI/GitOps gates

**Structural** GitHub Actions example—**not a real verifier** (internal script must exist and pin dependencies):

```yaml
name: Image support and trust gate
on:
  workflow_dispatch:
jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout vetted source
        uses: actions/checkout@v4 # Pin full SHA in production
      - name: Verify image digest and lifecycle
        id: gate
        continue-on-error: true
        env:
          IMAGE_DIGEST: ${{ vars.APPROVED_CANDIDATE_DIGEST }}
        run: |
          set -euo pipefail
          ./ci/verify-image-support-and-trust.sh "$IMAGE_DIGEST"
      - name: Enforce a non-skippable gate
        if: always()
        env:
          GATE_OUTCOME: ${{ steps.gate.outcome }}
        run: |
          set -euo pipefail
          if [ "$GATE_OUTCOME" != success ]; then
            echo "HOLD: unsupported, unknown, verifier unavailable or job skipped" >&2
            exit 1
          fi
```

This illustrates the danger of `continue-on-error`, which should not be enabled casually. In GitHub Actions, `steps.gate.outcome` reflects status before `continue-on-error` masking, whereas checking `conclusion` can mislead into seeing success. Promote/deploy jobs must depend on a **genuinely succeeded** verify job, prevent swapping artifacts/approvals post-gate, and stop deployers from editing trust sources with deploy permissions.

Also verify:

- the verifier script itself is reviewed/signed with positive and negative tests;
- exception registries verify server-side in a trust store rather than reading developer-supplied `APPROVED=true`;
- logs distinguish `UNSUPPORTED` blocks from `UNKNOWN`/`CHECK_ERROR`;
- CI verifies base images, app runtimes, SBOM validity, and provenance for the **exact digest** promoted;
- stale scanner DBs or vendor APIs never emit `PASS_SUPPORTED`.

## 14. Response workflow when EOL arrives before migration finishes

### 14.1 Seven decision steps

1. **Verify EOL:** exact vendor/version/edition/extended support, source, and effective date.
2. **Scope impact:** image digests, SBOMs, workload owners, clusters/namespaces, SA privileges, data, ingress/egress.
3. **Evaluate fixes:** supported base image, upgraded runtime, previously approved fallback, feature degradation, or pausing releases.
4. **Assess immediate risk:** known exploited vulns, internet exposure, credential paths, data classification, telemetry coverage.
5. **If an exception is needed:** open incident/risk ticket with independent approvers, short TTL, scope, and verifiable compensating controls.
6. **Monitor conditional deployment:** allow exact digest/scope; verify runtime policies, SLOs, and alerts without relaxing signatures/Secrets/host-privileged rules.
7. **Revoke/remediate:** finish migration, test blocking old digest, verify live Pod `imageID`s and rollback policies, and close with evidence.

### 14.2 Handling verifier outages during urgent releases

If vendor lifecycle APIs or registry verification fail to respond, image status is **unknown**—never treat a past exception for another digest as permission for a new release. Prioritize:

1. checking timeout/network/TLS/certificate/availability faults;
2. consulting signed cached evidence still valid under trust-source policy **where permitted**;
3. deploying a **previously verified digest** via approved recovery paths rather than pushing un-scanned artifacts to production;
4. in true emergencies, having the incident commander/security owner separate **checker outage** from **EOL exception** with scoped, logged decisions and revalidation backlogs;
5. re-scanning/lifecycle-checking every artifact shipped during the degraded window once tools recover, preserving all logs.

Never flip `failurePolicy` to `Ignore` cluster-wide or delete image admission webhooks just to hit a deadline.

### 14.3 Options when safe rollback is impossible

Rolling back to an old EOL image can reopen vulnerabilities, while leaving a broken new build up causes outages. Weigh options by **security and SLO impact**:

- **Fix and roll forward** with a new digest whenever feasible (preferred).
- **Roll back to an older still-supported, verified digest** if valid.
- **Feature freeze / traffic shift** toward safe regions, throttling load and exposure.
- **Time-bound emergency EOL exception** when no alternative exists and security/incident command approves; heighten monitoring with a firm exit plan.
- **Suspend functionality** if data/host risks cannot be mitigated.

Never run `kubectl rollout undo` blindly only to discover it restored an unsupported image.

## 15. Lab A — Read-only Kubernetes image inventory

**Objective:** Locate requested Pod image references, runtime-reported `imageID`s, controller templates, and CronJob schedules. This lab **creates/edits zero Pods, reads zero Secrets, requires zero `cluster-admin`**, and never infers EOL from tag names.

### 15.1 Prerequisites and scope

- A **lab/staging** cluster and namespace with owner confirmation (`image-inventory-lab` is an example name).
- Account holding `get`/`list pods`, plus optionally `get`/`list deployments,replicasets,daemonsets,statefulsets,jobs,cronjobs` in the namespace.
- `kubectl` pointed at the right cluster; Bash on Linux/macOS/WSL (adapt variable syntax for PowerShell).
- A **vetted** lifecycle table for components/digests under review; if absent, mark `UNKNOWN`.
- Never publish raw `kubectl get pod -o yaml`, as it can expose literal env values and internal names.

### 15.2 Context and permission guard

```bash
set -euo pipefail
kubectl config current-context

# Replace with your assigned namespace verified via ticket/inventory.
NS="image-inventory-lab"

kubectl auth can-i list pods -n "$NS"
kubectl auth can-i list deployments.apps -n "$NS"
kubectl auth can-i list cronjobs.batch -n "$NS"
```

**STOP** if context is wrong or ownership unverified. `can-i=no` means missing permissions, not zero workloads. Never escalate privileges, switch to production, or request `cluster-admin`. If the API does not respond, mark **INCONCLUSIVE** rather than assuming safe state.

### 15.3 Positive test — Pod inventory of image refs and IDs

Only after verifying Pod read permissions:

```bash
kubectl get pods -n "$NS" \
  -o custom-columns='POD:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase,IMAGE:.spec.containers[*].image'

# Separate init/regular/ephemeral image references; preserve Pod UID for correlation.
kubectl get pods -n "$NS" -o jsonpath='
{range .items[*]}
{"POD="}{.metadata.name}{" UID="}{.metadata.uid}{" NODE="}{.spec.nodeName}{"\n"}
{range .spec.initContainers[*]}{"INIT="}{.name}{" IMAGE="}{.image}{"\n"}{end}
{range .spec.containers[*]}{"APP="}{.name}{" IMAGE="}{.image}{"\n"}{end}
{range .spec.ephemeralContainers[*]}{"DEBUG="}{.name}{" IMAGE="}{.image}{"\n"}{end}
{range .status.containerStatuses[*]}{"RUNTIME="}{.name}{" IMAGEID="}{.imageID}{"\n"}{end}
{range .status.initContainerStatuses[*]}{"RUNTIME_INIT="}{.name}{" IMAGEID="}{.imageID}{"\n"}{end}
{end}'
```

**Expected result:** List of Pod UIDs, spec image refs, and runtime `imageID`s for running/started containers. New Pods pending image pull may lack `imageID`—that is **missing runtime evidence**, not EOL status. Pods without init/ephemeral containers omit INIT/DEBUG lines.

**Do not infer:** `image: myapp:stable` is supported, or `imageID` differing from the raw index digest string is tampered; normalize multi-arch runtime/`imageID` formats against registry attestations.

### 15.4 Desired-state inventory across controllers

Query only resource kinds your role can list:

```bash
kubectl get deployments,statefulsets,daemonsets,replicasets,jobs \
  -n "$NS" \
  -o custom-columns='KIND:.kind,NAME:.metadata.name,UID:.metadata.uid,CREATED:.metadata.creationTimestamp'

# CronJob image paths live under jobTemplate, distinct from Deployment templates.
kubectl get cronjobs -n "$NS" -o jsonpath='
{range .items[*]}
{"CRONJOB="}{.metadata.name}{"\n"}
{range .spec.jobTemplate.spec.template.spec.containers[*]}{"APP_IMAGE="}{.image}{"\n"}{end}
{range .spec.jobTemplate.spec.template.spec.initContainers[*]}{"INIT_IMAGE="}{.image}{"\n"}{end}
{end}'
```

The first command lists owners/UIDs only, not container images across all controllers. Checking **Deployment/StatefulSet/DaemonSet/Job images** requires querying `spec.template.spec.{containers,initContainers}` per kind or collecting redacted manifests via approved inventory tools. Never claim "all controllers checked" without doing so.

### 15.5 Required evidence table

| Field | What to record | Why |
| --- | --- | --- |
| Context, cluster identity, UTC time | Verified source | Prevent wrong-cluster confusion and stale inventories |
| Namespace + owner | Ticket, owner | Confirm authorized scope |
| Resource kind/name/UID | Controller + Pod UID | Prevent name collisions and missed recreations |
| Requested image | Full registry/path/tag/digest | Spot legacy references |
| Runtime `imageID` | Raw string + normalized digest if available | Identify actual artifact |
| Platform | Node arch/OS, index/child digest | Handle multi-arch |
| SBOM/lifecycle source | URL/source version/`supportUntil` | Verify `SUPPORTED`/`UNSUPPORTED`/`UNKNOWN` |
| Exceptions | ID, scope, TTL, reviewer | Track accepted risk |
| Confidence | `PASS`/`GAP`/`INCONCLUSIVE` | Never hide coverage gaps |

**Positive PASS** requires real inventory data from the exact namespace/context capturing image refs across permitted scope. **Negative control** is **never claiming lifecycle PASS** without vendor evidence: classify `UNKNOWN`. If a namespace has zero workloads, record `EMPTY SCOPE` rather than inferring production has no EOL images.

## 16. Lab B — Simulating policy gates and expired exceptions without a cluster

**Objective:** Test fail-closed logic across `SUPPORTED`/`UNSUPPORTED`/`UNKNOWN`/`CHECK_ERROR` and exceptions valid only under **exact digest, namespace, approval, and TTL**. All values are **synthetic**; no registry/CI/API calls, no Docker, no production exceptions.

### 16.1 Simulation boundaries

The script below accepts `approval=true` as a learner-supplied argument **solely to exercise logic branches**. In real systems, that input is **untrusted**: verifiers must validate approvals signed/stored in a separate trust store, independent approvers, scopes, and server-side clocks. This script **does not** verify vendor support, digest validity, signatures, SBOMs, CVEs, or IAM.

Save `gate-sim.sh` in the **learner's lab directory**, never adding files into module folders:

```bash
#!/usr/bin/env bash
set -euo pipefail

status="${1:?status required}"
digest="${2:?synthetic digest required}"
namespace="${3:?namespace required}"
now_utc="${4:?UTC time required}"
approval="${5:-false}"

# Fake data, NOT actual OCI digests or verified approvals.
EX_DIGEST="sha256:SYNTHETIC_OLD_DIGEST"
EX_NS="image-eol-lab"
EX_FROM="2026-12-14T00:00:00Z"
EX_UNTIL="2026-12-16T00:00:00Z"

# All timestamps in this simulator use the same fixed UTC string format.
# Lexical comparison is valid ONLY under this identical canonical format.
if [[ ! "$now_utc" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$ ]]; then
  echo "ERROR: noncanonical UTC time"
  exit 64
fi

case "$status" in
  SUPPORTED)
    echo "ALLOW: simulated support evidence was supplied"
    exit 0
    ;;
  UNSUPPORTED)
    if [[ "$approval" == "true" &&
          "$digest" == "$EX_DIGEST" &&
          "$namespace" == "$EX_NS" &&
          ( "$now_utc" == "$EX_FROM" || "$now_utc" > "$EX_FROM" ) &&
          "$now_utc" < "$EX_UNTIL" ]]; then
      echo "CONDITIONAL_ALLOW: synthetic EOL exception matched"
      exit 0
    fi
    echo "DENY_EOL: no valid, scoped, unexpired synthetic exception"
    exit 42
    ;;
  UNKNOWN|CHECK_ERROR)
    echo "HOLD: support could not be verified"
    exit 75
    ;;
  *)
    echo "ERROR: unexpected support state" >&2
    exit 64
    ;;
esac
```

In production, **never let users pass `SUPPORTED` or `approval=true`**. Replace this simulator with a policy evaluator backed by trusted lifecycle registries/verifiers, signed evidence, canonical 64-hex OCI digests, server clocks, audits, and access controls. Even `SUPPORTED` does **not** clear other supply-chain checks.

### 16.2 Positive and negative tests

Run inside the **same directory containing `gate-sim.sh`**:

```bash
set -euo pipefail

# expect_exit|status|digest|namespace|now_utc|approved
while IFS='|' read -r expected state digest ns now approved; do
  [ -n "$expected" ] || continue
  set +e
  message="$(bash gate-sim.sh "$state" "$digest" "$ns" "$now" "$approved" 2>&1)"
  actual=$?
  set -e
  printf '%s | %s | expected=%s actual=%s\n' "$state" "$message" "$expected" "$actual"
  if [ "$actual" -ne "$expected" ]; then
    echo "FAIL: policy simulator did not match expected result" >&2
    exit 1
  fi
done <<'LAB_CASES'
0|SUPPORTED|sha256:SYNTHETIC_NEW_DIGEST|image-eol-lab|2026-12-15T12:00:00Z|false
42|UNSUPPORTED|sha256:SYNTHETIC_OLD_DIGEST|image-eol-lab|2026-12-15T12:00:00Z|false
0|UNSUPPORTED|sha256:SYNTHETIC_OLD_DIGEST|image-eol-lab|2026-12-15T12:00:00Z|true
42|UNSUPPORTED|sha256:SYNTHETIC_OTHER_DIGEST|image-eol-lab|2026-12-15T12:00:00Z|true
42|UNSUPPORTED|sha256:SYNTHETIC_OLD_DIGEST|other-namespace|2026-12-15T12:00:00Z|true
42|UNSUPPORTED|sha256:SYNTHETIC_OLD_DIGEST|image-eol-lab|2026-12-16T00:00:00Z|true
42|UNSUPPORTED|sha256:SYNTHETIC_OLD_DIGEST|image-eol-lab|2026-12-13T23:59:59Z|true
75|UNKNOWN|sha256:SYNTHETIC_NEW_DIGEST|image-eol-lab|2026-12-15T12:00:00Z|false
75|CHECK_ERROR|sha256:SYNTHETIC_NEW_DIGEST|image-eol-lab|2026-12-15T12:00:00Z|true
LAB_CASES

echo 'PASS: all synthetic gate cases matched expected exit codes'
```

**Expected:** All 9 cases match expected exit codes: `0` = allow, `42` = EOL deny, `75` = hold. At the **exact expiration timestamp**, it must DENY (`[validFrom, expiresAt)` half-open interval). `UNKNOWN`/`CHECK_ERROR` remain HOLD even when `approved=true`. This is **not** evidence that any real-world image was accepted or blocked.

### 16.3 Stop criteria and extensions

| If observed | Meaning | Action |
| --- | --- | --- |
| 9 cases match exit codes | Simulation logic PASS | Record results; do not deploy |
| Exception allowed wrong digest/namespace | Scope **FAIL** | Fix condition, add regression test |
| Expired/pre-start exception allowed | TTL **FAIL** | Fix time handling, verify server clock |
| `UNKNOWN`/`CHECK_ERROR` returns 0 | Critical **FAIL**: silent bypass | Reject this policy |
| Command error / Bash incompatibility | `INCONCLUSIVE` | Use valid Bash; never alter expected outcomes |

Real systems also need **calendar validation of UTC dates**, clock synchronization, signed approvals, 64-hex OCI `sha256` digests, support evidence provenance, and all companion policies. Never deploy this mock script to production; it tests branch logic only and **has no trust anchor**.

## 17. Lab C — Illustrative image rollout in a dedicated Kubernetes namespace

**Objective:** Observe what changes when a Deployment image updates and distinguish desired Deployment state from live Pods. **This is not a real EOL lab**: the two BusyBox tags are sample app versions only, **making no claims** about which is supported/unsupported or CVE-free. EOL policy logic was exercised in Lab B; production requires **signed immutable digests backed by support and scan evidence**.

### 17.1 Safety prerequisites

- An owner-authorized **test** cluster, never production or shared namespaces.
- `kubectl` with create/delete rights scoped to your own namespace and least-privilege Deployments.
- `busybox:1.36.1` and `busybox:1.37.0` permitted and pullable from your organization's registry/mirror; if blocked, **never substitute unverified random tags**.
- Fresh namespace `image-eol-rollout-lab`, zero host/Secret/PVC mounts, zero public Services/Ingress/ports.
- Cluster Pod Security Admission Restricted and resource quotas respected; if admission or registry policy denies, **never loosen policies** to force the lab through.
- Commands serve as learner instructions and **have not been executed** against a live cluster.

### 17.2 Namespace and context guard

```bash
set -euo pipefail
kubectl config current-context

NS="image-eol-rollout-lab"

# Must verify context/cluster identity and ownership with platform team.
# Require permission to verify namespace first; never mistake Forbidden/API errors for NotFound.
if [ "$(kubectl auth can-i get namespaces)" != "yes" ]; then
  echo "STOP: cannot verify namespace ownership/existence" >&2
  exit 1
fi

if NS_LOOKUP="$(kubectl get namespace "$NS" -o name 2>&1)"; then
  echo "STOP: lab namespace exists; do not overwrite" >&2
  exit 1
fi
if ! printf '%s\n' "$NS_LOOKUP" | grep -q '(NotFound)'; then
  echo "INCONCLUSIVE: namespace check failed for reason other than NotFound" >&2
  exit 1
fi

# Create only after platform confirms namespace does not exist
# and your account is authorized to create it in the lab cluster.
kubectl create namespace "$NS"
kubectl label namespace "$NS" \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted
```

If `kubectl get namespace` fails from API/permission errors rather than `NotFound`, **stop creation** and check with the cluster owner. Never alter `pod-security.kubernetes.io/enforce` on shared namespaces.

### 17.3 Baseline Deployment manifest

Save `deployment-baseline.yaml` **in the learner's practice directory**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: image-update-demo
  labels:
    app: image-update-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: image-update-demo
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: image-update-demo
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: demo
          image: busybox:1.36.1
          command: ["sh", "-c", "sleep 3600"]
          resources:
            requests:
              cpu: "20m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

Manifest uses no `privileged`, host namespaces, `hostPath`, ServiceAccount tokens, Secrets, or public ports. Image tags demonstrate version switches in the lab only—never use as a production release pattern.

### 17.4 Preview admission first, then create if approved

```bash
kubectl create --dry-run=server \
  -n "$NS" -f deployment-baseline.yaml -o name

# Continue only if dry-run PASSes, images are approved, and namespace is lab-owned.
kubectl apply -n "$NS" -f deployment-baseline.yaml
kubectl rollout status -n "$NS" \
  deployment/image-update-demo --timeout=120s

kubectl get deployments,replicasets,pods \
  -n "$NS" -l app=image-update-demo -o wide
```

**Expected:** One Deployment/ReplicaSet and a `Running/Ready` Pod. If quota, image policy, scheduling, or pulls fail, do not assume EOL policy blocked it; inspect permitted events, fix the real cause, or mark `INCONCLUSIVE`.

### 17.5 Switch to candidate image — lab namespace only

```bash
# In production: update via GitOps PR with pinned digests + approvals.
# Here this is solely a lab image tag switch inside a newly created namespace.
kubectl set image deployment/image-update-demo \
  demo=busybox:1.37.0 -n "$NS"

kubectl rollout status -n "$NS" \
  deployment/image-update-demo --timeout=120s

kubectl get deployment image-update-demo -n "$NS" \
  -o jsonpath='{.spec.template.spec.containers[0].image}{"\n"}'

kubectl get pods -n "$NS" -l app=image-update-demo \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,IMAGE:.spec.containers[*].image,IMAGEID:.status.containerStatuses[*].imageID'
```

**Expected:** Deployment template shows `busybox:1.37.0`, a new ReplicaSet spawns the new Pod, and the old Pod terminates per rolling update. `kubectl rollout status` PASSes for **availability/rollout**—it **does not prove** the candidate is supported, CVE-free, or signed.

### 17.6 Positive/negative check of live Pod state

Run only once rollout completes and old Pods finish terminating:

```bash
POD_IMAGES="$(kubectl get pods -n "$NS" \
  -l app=image-update-demo \
  -o jsonpath='{range .items[*]}{.spec.containers[0].image}{"\n"}{end}')"

if [ -z "$POD_IMAGES" ]; then
  echo "INCONCLUSIVE: no live lab Pods reported" >&2
  exit 1
fi

if printf '%s\n' "$POD_IMAGES" | grep -v '^busybox:1.37.0$'; then
  echo "NOT YET PASSED: older/other Pod references still exist" >&2
  exit 1
fi

echo "PASS: every currently listed lab Pod uses the candidate reference"
```

**Positive:** template and lab Pods all reference the candidate. **Negative:** any Pod still carrying the old tag fails the check, as rolling updates take time. In production, also reconcile `imageID`/OCI digests. Even when PASS, the old image can remain in **ReplicaSet history**, CronJob templates, other namespaces, or node caches—never claim the image is retired **cluster-wide** from this test alone.

### 17.7 Rollback — inspect only, never auto-undo to an EOL image

In the lab, inspect history:

```bash
kubectl rollout history deployment/image-update-demo -n "$NS"
kubectl get replicasets -n "$NS" -l app=image-update-demo
```

**Do not run `kubectl rollout undo` in this exercise.** In production, an old revision may reference an EOL or unsigned image. Verify any fallback digest **remains supported and passes gates** before changing templates/rolling back; emergency exceptions must follow Sections 11–14.

### 17.8 Scoped cleanup

```bash
# Check context and exact namespace ownership before deleting.
kubectl config current-context
kubectl get deployment image-update-demo -n "$NS" -o name

kubectl delete deployment image-update-demo -n "$NS" --ignore-not-found

# ONLY if you created this isolated namespace in 17.2 and verified
# it contains zero resources/data from other teams:
kubectl delete namespace image-eol-rollout-lab
```

Never delete shared namespaces, run `kubectl delete pods -A`, delete PVCs/volumes, or modify cluster-wide admission. If unfamiliar resources exist in the namespace, stop and contact the owner.

### 17.9 Results matrix

| Test | Expected | Evidence | Limitations |
| --- | --- | --- | --- |
| Dry-run | Admission accepts valid lab manifest | API response | Does not prove runtime pull/startup |
| Baseline rollout | Baseline Pod Ready | Deployment/Pod state | Does not prove baseline supported |
| Candidate rollout | New revision Ready, candidate template | Rollout status, controller template | Does not prove signer/SBOM |
| Live Pod refs | Zero old tags left on lab Pods | Pod UID/ref/`imageID` | Excludes CronJobs and other namespaces |
| Old digest gate negative | `DENY_EOL` from Lab B or approved staging gate | Policy test evidence | Cannot be inferred from `kubectl rollout status` |
| Cleanup | Only lab namespace/workload removed | `get`/`NotFound` post-delete | Leaves shared resources untouched |

## 18. Enterprise scenario: service needs a hotfix while base runtime is EOL

**Synthetic scenario:** An orders API runs on a runtime past security maintenance across 3 clusters, two node architectures, and 1,200 autoscaled Pods. Mid-upgrade, a traffic surge forces a rollback consideration and the release manager proposes reverting to the old EOL digest.

### 18.1 Questions the IR/security team must answer

| Question | Evidence needed | Accountable role |
| --- | --- | --- |
| What image is actually running? | Pod UIDs, `imageID`s, OCI index/platform digests, registry audits | Platform/SRE |
| Since when has the runtime branch been EOL? | Vendor support matrix, edition/entitlement, patch repos | Security/Supply chain |
| Does a compatible replacement exist? | Candidate build, SBOM, contract/integration tests | Application owner |
| Which digest would we roll back to? | Approved still-supported fallback, provenance, test history | Release + Security |
| Impact of not rolling back? | SLO, revenue/data impact, alternate traffic/failover | Incident commander |
| Which compensating controls apply? | CNI policy semantics, IAM least privilege, ingress/rate limits, Falco coverage | Platform/SOC |
| Does a valid exception exist? | Record with digest/cluster/namespace/TTL, independent approvers | Risk owner |
| Post-expiry, do old Pods remain? | Desired template refs, live Pods, HPA, CronJobs/jobs, `imageID` | SRE/Compliance |

### 18.2 Illustrative decision

Never default to "just roll back to be fast." Compare roll-forward with a fresh build, supported fallback, degraded features/traffic splitting, or a bounded emergency EOL exception. Where unmitigated security risk is too high, **pausing a feature** can be safer than running an EOL image with host/cloud admin rights.

An exception for an old digest in staging **does not** permit it in production; an exception for `linux/amd64` does not cover `linux/arm64`'s SBOM/vulnerability profile. Once the incident closes, revalidate every release from the exception window and revoke temporary bypasses.

## 19. Collecting evidence confirming image retirement

A thorough remediation report goes beyond "green build":

```yaml
# Synthetic evidence record; not a CRD to apply.
retirementRecord: RET-2026-019
recordedAtUtc: "2026-12-14T12:00:00Z"
scope:
  clusters: [staging-a, staging-b]
  environments: [staging]
  namespaceOwners: [invoice-team]
old:
  digest: "sha256:<retired-digest>"
  supportStatus: UNSUPPORTED
  vendorSource: "official-lifecycle-evidence-reference"
new:
  digest: "sha256:<approved-maintained-digest>"
  sbom: "signed-sbom-artifact-reference"
  provenance: "signed-build-provenance"
  scannerReport: "scan-id-and-vuln-db-version"
  supportEvidence: "runtime/base-maintenance-window-reference"
verification:
  desiredControllersChecked: true
  livePodsChecked: true
  initAndCronjobImagesChecked: true
  architectureCoverageChecked: true
  imageTrustPolicyTest: "ALLOW new + DENY old"
  rolloutSlo: "within-approved-threshold"
  exceptionRevoked: true
  registryCleanup: "after-reconciliation-and-retention-review"
owners:
  application: "invoice-team"
  securityReviewer: "supply-chain-security"
  platform: "staging-platform"
residualRisks: []
```

Every boolean `true` in the sample **must be backed by real evidence**; never copy templates and sign off blindly. Verification records must also state **which clusters/namespaces lie outside scope**: cleaning staging does not prove production is clean.

### 19.1 Three-phase evidence timeline

| Phase | What to preserve | Purpose |
| --- | --- | --- |
| **Before change** | Old digest, support notice, inventory, exposure, active exceptions | Establish initial risk and scope |
| **During change** | Build/attestation, image promotion, approvals, rollout events, health/SLOs | Detect target drift and ensure rollback readiness |
| **After change** | Live `imageID`s, GitOps refs, old-digest policy denials, exception revocations, stable alerts | Prove actual retirement |

Record UTC timestamps, cluster/namespace, collector/tool versions, status, raw evidence locations, and owners. If logs hold Secrets/PII, store raw copies in governed stores and attach redacted summaries to reports.

## 20. Retiring an image does not mean deleting it from the registry immediately

### 20.1 Distinguishing retirement states

| State | Meaning | Permitted actions |
| --- | --- | --- |
| `DEPRECATED` | Replacement exists; end-of-support announced | Warn and prioritize migration; may not yet enforce blocks |
| `BLOCK_NEW_DEPLOYS` | Artifact cannot spawn new workloads outside exceptions | Retain evidence and policy-compliant recoverability |
| `NO_LIVE_WORKLOAD` | Inventory confirms zero in-scope workloads run old digest | Does not prove registry/caches were purged |
| `NO_DESIRED_REFERENCES` | GitOps/controllers/`jobTemplate` hold zero old refs | Prevents controllers from respawning old images |
| `QUARANTINED` | Registry policy restricts pulls/promotions/visibility per design | Assess Pod restarts/recovery and image retention first |
| `RETIRED` | Gate blocks new deploys, zero active uses/refs, exceptions revoked | Eligible for archival/cleanup per retention policy |
| `DELETED` | Artifact removed from specific storage after review | Does not guarantee node caches/backups/other registries are clear |

**Define "retired" via workload + controller + gate verification**, not simply blob deletion from registries. Deleting a digest while a StatefulSet still pulls it on new nodes causes outages. Unless retention/forensics/legal holds/approved rollbacks require keeping it, schedule registry cleanup under retention policy with owner approval.

### 20.2 Recommended retirement sequence

1. Inventory all environments authorized to pull/deploy the old image.
2. Enable promotion/new-deploy blocks; finish replacing controller templates and all live workloads.
3. Confirm EOL exceptions for the old digest expired or were revoked and **gates no longer accept them**.
4. Run **positive** policy tests for the new digest and **negative** tests for the old digest in staging.
5. Verify the new digest passes trust evidence, SLOs, startup/health, and runtime telemetry.
6. Audit Jobs/CronJobs/scheduled tasks, HPA/ReplicaSets, and non-GitOps-managed namespaces.
7. Review backups, rollback plans, forensic retention, and registry replication before deleting/quarantining.
8. Record the retirement record with scope, timestamps, approvals, and residual risks.

### 20.3 Deletion and tag-reuse hazards

- **Deleting a tag** differs from **deleting digests/blobs**: registries track multiple tags, retention rules, and garbage collection separately.
- Registries retaining layers/digests via references or replication **do not** prove artifacts still run.
- Reassigning an old tag to a new digest tricks reviewers into thinking things updated; conversely, direct digest references to the old build may linger.
- `imagePullPolicy: IfNotPresent` combined with node caches and mutable tags yields inconsistent outcomes; **digest pinning** enforces artifact consistency while requiring active update workflows.
- Never run `docker system prune` on shared hosts/nodes or trigger registry GC without inventory, retention, and capacity reviews.

## 21. Observability and SLOs for the retirement lifecycle

### 21.1 Metrics to maintain

| SLI / metric | Usage | Interpretation notes |
| --- | --- | --- |
| `unsupported_live_pods` | Count Pods confirmed running EOL digests in scope | Requires `imageID`/digest mapping, not tag names |
| `unsupported_desired_controllers` | Count templates still referencing EOL | Include CronJobs, init containers, sidecars |
| `unknown_support_status` | Gaps in SBOM/vendor mappings/scanners | Never report as zero CVEs |
| `days_to_eol` | Prioritize upgrades before cutoff | Keep vendor lifecycles/extended support current |
| `remediation_lead_time` | Detection to deployed maintained digest | Do not stop measuring at PR merge |
| `exception_count_by_policy` | Track accepted risk volume | Separate emergency exceptions from grace periods |
| `expired_exception_active` | Catch overdue bypasses still honored | High-priority security investigation |
| `old_digest_pull_requests` | Trace apps/builders still pulling old images | Pull ≠ running; verify source |
| `rollout_failure_rate` | Measure compatibility/availability across base upgrades | Separate app bugs, image pulls, and admission denials |
| `gate_checker_error_rate` | Catch verifier/vendor feed outages | Separate check failures from policy denials |
| `image_provenance_coverage` | Share of release digests holding signed evidence | Signatures do not replace support status |
| `time_to_revoke_exception` | Measure TTL enforcement | Verify both gate blocking and workload reconciliation |

### 21.2 When to page on-call

- EOL image running in workloads handling sensitive data or elevated host/cloud privileges without a valid exception.
- Expired exception still accepted by gates for new workloads.
- Registry/CI admission verification goes down during an urgent release lacking a recovery path.
- Missing scan/SBOM data or trusted vendor lifecycle feed fails validation.
- Rollout reports success yet old `imageID`s linger on target nodes/namespaces.
- Edits to namespace selectors, policy exceptions, signer trust roots, or CI gates bypass controls.

Route alerts to accountable owners with clear remediation steps. A chart reading `0 unsupported images` while `support_unknown` spikes **is not a security win**.

## 22. Common troubleshooting errors

| Symptom | Likely cause | Right action |
| --- | --- | --- |
| Scanner reports "0 CVEs" on a years-old image | DB fails to recognize EOL distro or missing SBOM | Verify distro/runtime lifecycle, source/DB age |
| Newly built image flagged EOL | Old base OS/runtime/framework | Rebuild on maintained branch, update deps |
| Scanner false positive on vendor-backported package | Ignores vendor package versions/advisories | Check distro advisory and build provenance |
| `docker image inspect` shows recent `Created` | Freshly built atop an EOL base | Never treat build timestamp as support proof |
| New Deployment manifest, Pods still on old image | Rollout Pending/`OnDelete`/partition/old ReplicaSet | Inventory desired+observed, events, HPA/PDB |
| `kubectl rollout status` PASS yet EOL gate fails | Availability ignores lifecycle checks | Run support/signature gates and reconcile `imageID`s |
| CronJob keeps spawning Jobs with EOL digest | `jobTemplate` not updated | Update CronJob via GitOps, inspect active Jobs |
| Sidecar/init container still EOL | Scanned main container only | Inventory full PodSpec and injected containers |
| OCI index digest differs from runtime `imageID` | Multi-arch child manifest/CRI formatting | Normalize digest and platform; reconcile registry |
| New image fails startup | ABI/runtime/framework/UID/certs/volume shift | Stage tests, readiness/events, fix and roll forward |
| Admission webhook timeout | Checker TLS/service/network failure | Fix HA/CA/service; never disable trust gates |
| Image support verdict `UNKNOWN` | Missing vendor notice/SBOM or stale data | HOLD, gather evidence; never guess Supported |
| Exception ticket exists yet gate denies | Scope, TTL, policy ID, or approval mismatch | Read denial; never self-edit bypass labels |
| Exception expired, old Pods stay Running | Admission evaluates new requests only | Reconcile existing workloads; plan safe containment |
| `kubectl rollout undo` denied | Old revision uses EOL/unsigned image | Choose supported fallback digest or separate incident approval |
| Deleting registry digest causes `ImagePullBackOff` | New Pods/nodes still need to pull that digest | Plan retention/rollbacks before registry cleanup |
| HPA fails to scale up after EOL block | Admission rejects new Pods | Fix desired image/exception per policy rather than raising quotas |
| `docker context` points to another Engine | Wrong local/remote CLI target | Check ownership/context before editing images/pruning |
| No logs for old `imageID` | Missing telemetry or container deleted | Mark `INCONCLUSIVE`; check audits/registry/CRI rather than guessing clean |

### 22.1 Four questions when evidence is incomplete

Distinguish clearly among four statements:

1. **No EOL images observed** inside the inventoried namespaces.
2. **Proven zero EOL images remain** across full scope, with clear sources and timestamps.
3. **Cannot verify support** because lifecycle metadata/sources are missing.
4. **A scoped, unexpired exception exists**, awaiting migration.

Only statement (2) permits reporting retirement PASS across defined scope. Statement (1) depends on coverage, (3) is `UNKNOWN`, and (4) is **temporarily accepted risk**, not finished remediation.

## 23. Checklist before retiring EOL images and approving exceptions

### Inventory and lifecycle

- [ ] Inventoried image **spec references** and **runtime `imageID`s** by cluster/namespace/Pod UID/node.
- [ ] Covered Deployments, StatefulSets, DaemonSets, Jobs, CronJobs, init/sidecars, and ephemeral containers in scope.
- [ ] Verified OS/runtime/framework/publisher support via official sources, editions, entitlements, and UTC `checkedAt`.
- [ ] Recorded `UNKNOWN` for missing SBOMs/sources rather than assuming supported.
- [ ] Mapped image digests/platforms across amd64/arm64 and OCI manifests.
- [ ] Verified scanner DB, SBOM quality, signatures, and provenance independently.
- [ ] Assigned owners and remediation deadlines calibrated by blast radius (host access, data, cloud IAM, internet exposure).

### Rebuild and migration

- [ ] Replacement base/runtime/image publisher confirmed **actively maintained** with evidence.
- [ ] Builders/dependencies reviewed; zero secrets embedded via `ARG`/`ENV`/layers.
- [ ] Candidate image built, scanned, SBOM-generated, signed, and promoted by **exact immutable digest**.
- [ ] Tested API/ABI, certs, UIDs, writable paths, health checks, app behavior, and performance/SLOs.
- [ ] Rolled out via canary/rolling strategies with resource headroom, PDB/HPA checks, and rollback/roll-forward plans.
- [ ] Any fallback digest is also supported/approved—never auto-undo to EOL revisions.
- [ ] Controller desired states reconciled against live Pods; zero old images remain on target workloads.
- [ ] Registry retention/backups/legal holds reviewed prior to purge/quarantine.

### Emergency exceptions

- [ ] Exception waives **only the specific EOL rule**—never image signatures, secret leaks, or Pod Security.
- [ ] Record specifies policy ID, immutable digest, cluster/namespace/workload/platform, and environment.
- [ ] Includes justification, risk owner, independent security approver, UTC `validFrom`/`expiresAt`, and migration plan.
- [ ] Compensating controls (egress, SA, runtime monitoring, isolation) tested with evidence.
- [ ] Deployers cannot self-control bypasses via labels/Helm values/env vars/trust stores.
- [ ] Negative tests cover wrong digest/namespace/TTL, `UNKNOWN`, checker errors, and exact expiration boundaries.
- [ ] Exceptions revoked automatically or procedurally alongside checks for lingering old Pods.
- [ ] JIT break-glass access, logging/auditing, and post-incident reviews enforced.

### Monitoring, verification, and handoff

- [ ] CI fails closed on `UNKNOWN` support or checker errors; promote jobs depend on genuinely passing gates.
- [ ] Admission policies enforce HA/timeouts/recovery without failing open cluster-wide during verifier outages.
- [ ] Tested **ALLOW candidate** and **DENY retired digest** in staging without loosening production policies for labs.
- [ ] Recorded UTC timestamps, scan versions, vendor evidence, image digest/index/child platforms, and GitOps revisions.
- [ ] Monitoring tracks `unsupported_live_pods`, exception expiries, old-digest registry pulls, and rollout SLOs.
- [ ] Cleaned up **lab-only** namespaces/Docker artifacts without deleting shared volumes/namespaces.
- [ ] Reports clearly separate `PASS`, `FAIL`, `UNKNOWN`, `INCONCLUSIVE`, and `CONDITIONAL_ALLOW`.
- [ ] Never declares "zero EOL images remaining" after merely shifting a tag or inspecting one namespace.

## 24. Self-check questions

1. If an image was built yesterday and shows zero scanner CVEs, is it guaranteed upstream-supported? Why?
2. When must support statuses of the base OS, runtime, framework, and image publisher be checked independently?
3. Does "the image tag still pulls" prove the image is maintained?
4. How do OCI index digests and platform manifest digests differ when clusters run amd64/arm64 nodes?
5. What distinct evidence do `image` in Pod spec vs. `imageID` in Pod status provide?
6. Why inventory CronJobs, init containers, and DaemonSets in addition to Deployments?
7. Can a signed image be EOL? Can a supported image still contain unpatched CVEs?
8. When a scanner/lifecycle source fails to respond, why must gates not return `SUPPORTED`?
9. Should EOL exceptions bind to tags or immutable digests? Why?
10. Which fields are mandatory in emergency exception records to prevent unintended reuse?
11. Why aren't tickets or `skipSecurityCheck` annotations sufficient proof of approval?
12. Once an exception's TTL expires, what happens to Pods created before expiration?
13. Does `kubectl rollout status` PASS prove scanner/signature/lifecycle gates passed?
14. When can `kubectl rollout undo` increase security risk?
15. Why can deleting a registry digest before updating CronJob/StatefulSet templates trigger outages?
16. In the policy simulation lab, what must happen for wrong digests, wrong namespaces, pre-start times, and expired times?
17. Can `APPROVED_EOL_EXCEPTION` waive Secret leaks or `privileged` Pods?
18. How do you verify old images are absent from scope **beyond** checking Deployment templates?
19. What must be verified on a new image if the app depends on CA bundles, UID mappings, or ABIs?
20. How does remediation priority shift when an EOL image holds cloud admin identity?
21. Why isn't `unsupported_live_pods=0` safe when `unknown_support_status` is high?
22. How should an expired exception still permitted by a policy gate be classified?
23. When a registry verifier loses network access during an urgent hotfix, what safer alternatives exist to flipping fail-open cluster-wide?
24. What three pieces of evidence prove an old digest was **retired** rather than merely retagged?

## References

- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image references, digests, pull policies, and artifact lifecycle responsibilities.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rolling updates, revisions, and rollback semantics.
- [Kubernetes — CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/): `jobTemplate` and scheduled jobs.
- [Kubernetes — StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): update strategies and conditions retaining old Pods.
- [Kubernetes — DaemonSet](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/): Pod lifecycles across nodes.
- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/): webhook matching, `failurePolicy`, and timeouts.
- [Kubernetes — Admission Webhook Good Practices](https://kubernetes.io/docs/concepts/cluster-administration/admission-webhooks-good-practices/): availability, fail-open behavior, and validating final state.
- [Docker — Build best practices](https://docs.docker.com/build/building/best-practices/): image rebuilds, base selection, and supply-chain improvements.
- [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/): SBOM/provenance attestations.
- [Docker — Container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): inspecting artifact metadata in Docker environments.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): digests, image manifests, image indexes, and annotations.
- [Sigstore Cosign](https://docs.sigstore.dev/cosign/): image signing, verification, and attestation workflows.
- [SLSA Framework](https://slsa.dev/): software supply-chain provenance and integrity.
- [NIST SP 800-40 Rev. 4](https://csrc.nist.gov/pubs/sp/800/40/r4/final): enterprise patch management and preventive maintenance.
- [CISA — Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog): active exploitation signals for prioritization, not a source for EOL status.

**Application notice:** Vendor EOL dates and entitlements can change, including extended-support offerings or image repository maintainer transfers. Never make production decisions from **synthetic** dates, digests, tickets, or namespaces in this lesson. Verify official lifecycle feeds for the exact **OS/runtime/framework/publisher you run**, alongside your Kubernetes/CRI versions, CI policies, CNI, registries, and data classifications. Labs in this lesson are documented exercises **not yet run on live Docker/Kubernetes clusters**.

**Remember:** Retiring an end-of-support image is **a risk-termination workflow**, not retagging or deleting an image from a registry. It requires support-status proof, SBOMs, signatures/provenance, immutable digests, desired/live workload inventories, rollout testing, and policies that **ALLOW the new build and DENY the old build**. Emergency exceptions accept risk **temporarily, for an exact digest and scope, under independent approval and compensating controls**; they must actually expire and must never turn checker failures into a PASS.
